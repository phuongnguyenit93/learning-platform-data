# Đánh giá kết quả cuối cùng trên tập test sau khi chọn cấu hình

> **Chương:** Quy trình huấn luyện  
> **Module:** `AI_DEEP_LEARNING` — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vai trò của tập train, validation và test; giải thích vì sao **test chỉ được dùng sau khi đã chọn cấu hình**.
2. Xây dựng quy trình khóa dữ liệu test, mô hình, checkpoint, preprocessing, threshold và metric trước lần đánh giá cuối.
3. Chọn metric phù hợp với phân loại, hồi quy, xếp hạng và các tác vụ đa phương thức; đọc kết quả cùng số lượng mẫu và phân phối nhóm.
4. Ước lượng độ bất định của metric, dùng bootstrap theo đúng đơn vị độc lập và phân biệt biến thiên do dữ liệu với biến thiên do seed huấn luyện.
5. Thực hiện đánh giá cuối bằng mô hình ở chế độ suy luận, kiểm tra dữ liệu và lưu kết quả có thể tái lập.
6. Nhận diện các cách vô tình làm rò rỉ test vào quá trình lựa chọn mô hình, kể cả việc xem kết quả rồi chỉnh threshold, kiến trúc hoặc preprocessing.
7. Viết báo cáo kết quả cuối cùng có metric chính, khoảng tin cậy, phân tích lỗi, giới hạn và điều kiện triển khai.

## 1. Vai trò của test trong quy trình huấn luyện

Một quy trình học có giám sát thường chia dữ liệu thành ba phần:

- **Train:** dùng để tính gradient và cập nhật tham số mô hình.
- **Validation:** dùng để chọn kiến trúc, siêu tham số, checkpoint, threshold, cách tiền xử lý, ensemble và những quyết định phát triển khác.
- **Test:** dùng để ước lượng hiệu năng cuối cùng của quy trình đã chọn trên dữ liệu chưa tham gia vào các quyết định đó.

Sơ đồ tổng quát:

~~~mermaid
flowchart TD
    A["Dữ liệu đã xác định phạm vi"] --> B["Chia train / validation / test"]
    B --> C["Train: cập nhật trọng số"]
    C --> D["Validation: chọn cấu hình và checkpoint"]
    D --> E["Khóa pipeline và quyết định cuối"]
    E --> F["Test: đánh giá cuối"]
    F --> G["Báo cáo metric, độ bất định, lỗi và giới hạn"]
~~~

Điểm mấu chốt: **test không phải một tập validation thứ hai**. Khi người phát triển liên tục nhìn metric test rồi đổi kiến trúc, threshold hoặc cách tiền xử lý, test đã bắt đầu ảnh hưởng đến lựa chọn. Kết quả cuối khi đó có xu hướng lạc quan hơn khả năng tổng quát thực tế.

### 1.1. Một ví dụ về việc dùng sai tập test

Giả sử nhóm thử 40 cấu hình trên train và validation, rồi chọn cấu hình có validation macro-F1 cao nhất. Sau đó, nhóm chạy test và thấy recall lớp hiếm thấp hơn mong đợi. Nếu nhóm chỉnh threshold nhiều lần dựa trên test, chọn threshold cho kết quả tốt nhất rồi báo cáo metric tại threshold đó, test đã trở thành một phần của quá trình tối ưu.

Cách đúng:

1. Chọn threshold trên validation theo tiêu chí đã định trước, ví dụ tối đa F1 hoặc đạt recall tối thiểu.
2. Khóa threshold cùng cấu hình mô hình.
3. Chạy test với threshold đã khóa.
4. Báo cáo kết quả test, kể cả khi thấp hơn kỳ vọng.
5. Nếu test cho thấy vấn đề cần sửa, tạo một vòng phát triển mới và đánh giá phiên bản mới trên **một test độc lập mới** hoặc một thiết kế đánh giá ngoài phù hợp.

### 1.2. Test đánh giá cả quy trình, không chỉ file trọng số

Đối tượng được đánh giá là toàn bộ pipeline suy luận:

\[
\text{raw input}
\rightarrow \text{preprocessing}
\rightarrow f_\theta(x)
\rightarrow \text{calibration/threshold}
\rightarrow \text{decision}.
\]

Nếu mô hình dùng chuẩn hóa, tokenizer, vocabulary, resize, mask, feature selection hoặc postprocessing, các thành phần đó đều phải được khóa và áp dụng giống khi triển khai. Chỉ lưu `state_dict` mà thiếu tokenizer hay thống kê chuẩn hóa có thể khiến kết quả không tái lập.

### 1.3. “Chạy test một lần” có nghĩa gì?

Không nhất thiết chỉ được thực thi chương trình đúng một lần về mặt kỹ thuật. Có thể cần chạy lại do lỗi hạ tầng, kiểm tra định dạng hoặc tái tạo báo cáo. Ý nghĩa là **không dùng thông tin kết quả test để ra quyết định lựa chọn**.

Có thể chạy lại cùng một cấu hình đã khóa để xác minh tính tái lập nếu:

- Dữ liệu test và mã đánh giá không đổi.
- Không thay đổi mô hình, checkpoint, threshold, preprocessing hoặc tiêu chí báo cáo dựa trên kết quả.
- Mọi lần chạy và lý do chạy lại được ghi nhận.

Nếu một lần chạy cho kết quả không như mong đợi và nhóm sửa mô hình theo kết quả đó, lần test tiếp theo không còn là đánh giá độc lập của một lựa chọn chưa từng được nhìn thấy.

## 2. Khóa giao thức đánh giá trước khi mở test

Trước lần đánh giá cuối, cần tạo một **evaluation protocol** rõ ràng. Đây là bản mô tả những gì sẽ được chạy và cách kết quả sẽ được diễn giải.

### 2.1. Các thành phần phải khóa

| Thành phần | Nội dung cần xác định |
|---|---|
| **Dataset** | Phiên bản, nguồn, thời điểm thu thập, phạm vi test và tiêu chí hợp lệ |
| **Đơn vị độc lập** | Mẫu, bệnh nhân, người dùng, sản phẩm, recording, query, chuỗi hoặc đồ thị |
| **Split** | Cách tạo train/validation/test; nhóm hoặc thời gian nào được giữ lại |
| **Model** | Kiến trúc, checkpoint, trọng số tiền huấn luyện, mã commit |
| **Preprocessing** | Resize, tokenizer, chuẩn hóa, feature extraction, padding và mask |
| **Decision rule** | Argmax, threshold, top-K, postprocessing, calibration |
| **Metric** | Metric chính, metric bổ trợ, cutoff, average/macro/micro và quy tắc trường hợp đặc biệt |
| **Loại mẫu** | Cách xử lý mẫu hỏng, thiếu nhãn, duplicate và trường hợp bị loại |
| **Ngân sách suy luận** | Batch size, dtype, thiết bị, số lần lặp và chế độ deterministic nếu cần |
| **Báo cáo** | Nhóm cần phân tích, khoảng tin cậy, confusion matrix, latency và bộ nhớ |

Nếu các mục này thay đổi sau khi xem test, cần đánh dấu rõ đó là thay đổi của giao thức và không còn xem kết quả test cũ như một đánh giá hoàn toàn độc lập cho phiên bản mới.

### 2.2. Khóa dữ liệu test và quyền truy cập

Với benchmark nội bộ hoặc dự án nhiều người:

- Giữ nhãn test trong vùng chỉ có người/phần mềm đánh giá cuối được phép truy cập.
- Phân biệt file dữ liệu đầu vào công khai với nhãn hoặc đáp án ẩn.
- Ghi manifest các sample ID và phiên bản dữ liệu.
- Không đưa test vào DataLoader dùng để huấn luyện hoặc chọn checkpoint.
- Không tính thống kê chuẩn hóa, từ điển dữ liệu hay feature selection từ test nếu những thống kê đó được học từ tập dữ liệu.
- Kiểm tra trùng nội dung và trùng thực thể giữa các split theo chính sách đã định trước.

Không cần giấu mọi thông tin thống kê của test khỏi nhóm nghiên cứu trong mọi thiết kế; nhưng nếu các thống kê đó được dùng để thay đổi mô hình, chúng cũng trở thành tín hiệu lựa chọn và cần được xử lý như một phần của quá trình phát triển.

### 2.3. Nếu dữ liệu ít: dùng nested cross-validation

Khi dữ liệu không đủ để dành một test set lớn, có thể dùng **nested cross-validation**:

- Vòng trong (inner folds): chọn kiến trúc và siêu tham số.
- Vòng ngoài (outer folds): ước lượng hiệu năng của quy trình chọn mô hình trên những phần dữ liệu không tham gia chọn cấu hình ở vòng trong.

Ở mỗi outer fold, toàn bộ quá trình lựa chọn chỉ được dùng dữ liệu inner-train/validation của fold đó. Kết quả outer test được gộp theo giao thức phù hợp để ước lượng hiệu năng. Không dùng outer fold để chỉnh tiếp mô hình rồi vẫn báo cáo nó như dữ liệu chưa thấy.

Nested CV tốn tính toán và phức tạp hơn một split cố định, nhưng giảm thiên lệch do chọn mô hình trên cùng tập được dùng để báo cáo. Khi có test ngoài độc lập sau cùng, có thể dùng nó để xác nhận pipeline đã chốt.

## 3. Chọn mô hình và checkpoint hoàn toàn bằng train/validation

### 3.1. Những quyết định phải hoàn tất trước test

Danh sách lựa chọn thường dài hơn việc chọn số tầng:

- Kiến trúc và số tham số.
- Optimizer, learning rate, scheduler, weight decay, batch size.
- Epoch, early stopping và checkpoint tốt nhất.
- Augmentation và preprocessing.
- Loss, class weights, sampling strategy.
- Threshold phân loại, calibration, top-K và postprocessing.
- Ensemble hoặc quy tắc kết hợp nhiều mô hình.
- Các trường đặc trưng được phép sử dụng tại thời điểm suy luận.

Tất cả cần được quyết định bằng train/validation hoặc một tập calibration riêng đã xác định trước, **không dựa trên test cuối**.

### 3.2. Chọn checkpoint theo metric validation

Ví dụ, nếu mục tiêu là macro-F1, không nên mặc định checkpoint có validation loss thấp nhất cũng là checkpoint có macro-F1 cao nhất. Hãy chọn tiêu chí checkpoint theo mục tiêu đã định:

\[
t^\star=\arg\max_{t\in\mathcal T}
\mathrm{MacroF1}_{\mathrm{val}}(f_{\theta_t})
\]

hoặc dùng validation loss nếu đó là tiêu chí được chọn từ trước. Sau khi đã chọn \(t^\star\), lưu checkpoint, cấu hình và mã liên quan.

Không chọn epoch bằng cách xem test loss. Test loss có thể được báo cáo như một kết quả phụ nếu protocol đã định, nhưng không được dùng để quyết định dừng sớm.

### 3.3. Chọn threshold trên validation

Với phân loại nhị phân, mô hình tạo xác suất \(p(y=1\mid x)\). Quy tắc:

\[
\hat y=\mathbf 1[p(y=1\mid x)\geq \tau]
\]

phụ thuộc threshold \(\tau\). Threshold 0,5 chỉ là một lựa chọn mặc định, không luôn tối ưu khi lớp mất cân bằng hoặc chi phí false negative/false positive khác nhau.

Có thể chọn \(\tau\) trên validation:

\[
\tau^\star=\arg\max_{\tau\in\mathcal T}
\mathrm{F1}_{\mathrm{val}}(\tau),
\]

hoặc chọn threshold nhỏ nhất đạt recall mục tiêu. Sau đó khóa \(\tau^\star\) và dùng nguyên trạng trên test.

Nếu có calibration như temperature scaling, isotonic regression hoặc Platt scaling, tham số calibration cũng phải fit trên validation/calibration set, không fit trên test.

### 3.4. Chọn ensemble cũng là model selection

Nếu thử trung bình xác suất của 3, 5, 7 mô hình và chọn cách có test score cao nhất, test đã tham gia lựa chọn. Ensemble size, trọng số kết hợp và cách xử lý bất đồng phải được chọn trước trên validation.

Nếu muốn báo cáo so sánh nhiều phương pháp trên test, hãy xác định trước các so sánh chính và không chọn phương pháp thắng dựa trên test rồi tiếp tục điều chỉnh. Khi mục tiêu cuối là chọn một mô hình tốt nhất, lựa chọn nên hoàn tất trước khi mở test.

## 4. Có nên huấn luyện lại trên train + validation trước khi test?

Đây là một quyết định cần quy định rõ. Có hai giao thức phổ biến:

### 4.1. Giao thức A — Dùng checkpoint đã huấn luyện trên train

- Huấn luyện mô hình trên train.
- Dùng validation để chọn checkpoint và cấu hình.
- Giữ nguyên checkpoint được chọn.
- Đánh giá checkpoint đó trên test.

Ưu điểm: đơn giản, dễ truy vết; test đánh giá đúng checkpoint đã được chọn. Nhược điểm: mô hình cuối không tận dụng toàn bộ dữ liệu train + validation.

### 4.2. Giao thức B — Chọn quy trình bằng validation rồi fit lại trên train + validation

Sau khi đã chọn kiến trúc, optimizer, preprocessing, loss và lịch huấn luyện bằng validation, có thể:

1. Cố định toàn bộ cấu hình.
2. Xác định trước số step/epoch cuối dựa trên kết quả train/validation trước đó.
3. Khởi tạo lại model theo seed hoặc quy tắc đã định.
4. Fit trên train + validation.
5. Không dùng test để early-stop hoặc chọn checkpoint trong lần fit cuối.
6. Đánh giá mô hình cuối trên test.

Điểm cần chú ý: nếu mô hình ban đầu dùng early stopping tại epoch tốt nhất, không có validation trong lần fit cuối để chọn epoch nữa. Có thể dùng số epoch/step đã định từ thí nghiệm trước, ví dụ trung vị epoch tốt nhất qua nhiều seed/fold, hoặc dùng một giao thức cross-validation được xác định trước.

Hai giao thức trả lời những câu hỏi hơi khác nhau. Giao thức A đánh giá checkpoint cụ thể đã chọn; giao thức B đánh giá **quy trình chọn cấu hình rồi huấn luyện lại bằng toàn bộ dữ liệu phát triển**. Phải nêu rõ giao thức nào được sử dụng.

### 4.3. Không thay đổi cấu hình khi fit lại

Nếu sau khi fit train + validation, loss không đẹp như mong đợi rồi thay learning rate, số epoch hoặc kiến trúc dựa trên kết quả test, quy trình đã thay đổi. Cần quay lại vòng phát triển và có dữ liệu đánh giá độc lập cho phiên bản mới.

Với mô hình ngẫu nhiên, một lần fit lại có thể cho kết quả khác checkpoint cũ. Nếu muốn ước lượng biến thiên theo seed, hãy thực hiện các lần chạy theo kế hoạch đã định và báo cáo độ phân tán; không chỉ giữ seed cho kết quả test đẹp nhất.

## 5. Chuẩn bị inference pipeline đúng như khi triển khai

Đánh giá test phải chạy cùng logic với suy luận thực tế:

1. Nạp checkpoint đúng phiên bản.
2. Nạp tokenizer, scaler, vocabulary, feature schema hoặc tài nguyên tiền xử lý đi kèm.
3. Chuyển model sang `eval()`.
4. Dùng `torch.inference_mode()` hoặc `torch.no_grad()` để không lưu graph gradient.
5. Giữ đúng dtype, normalization, padding, mask và thứ tự trường.
6. Áp dụng threshold, calibration, argmax hoặc top-K đã khóa.
7. Thu thập prediction theo đúng sample ID để có thể truy vết.

### 5.1. `eval()` và `inference_mode()` làm hai việc khác nhau

Trong PyTorch:

- `model.eval()` thay đổi hành vi của module như Dropout và BatchNorm.
- `torch.inference_mode()` tắt theo dõi gradient và giảm overhead cho inference.

Chỉ gọi `eval()` không tự động tắt autograd. Chỉ dùng `inference_mode()` mà quên `eval()` có thể để Dropout hoạt động ngẫu nhiên hoặc BatchNorm cập nhật/đọc trạng thái không đúng kỳ vọng nếu code gọi sai mode.

### 5.2. Kiểm tra thứ tự và số lượng prediction

Sau khi suy luận:

- Số prediction phải bằng số mẫu test hợp lệ theo manifest.
- Sample ID và target phải còn ghép đúng hàng.
- Không có mẫu bị lặp hoặc bỏ sót ngoài chính sách đã định.
- Tensor logits/probabilities phải hữu hạn.
- Output phải có shape đúng, ví dụ \((N,C)\) cho phân loại C lớp.
- Không vô tình shuffle prediction mà không áp dụng cùng permutation lên target/ID.
- Ghi lại những mẫu bị loại do dữ liệu hỏng và lý do độc lập với kết quả mô hình.

Một metric đúng trên các prediction bị ghép sai với target vẫn là một con số vô nghĩa. Kiểm tra alignment là bước bắt buộc.

## 6. Chọn metric cuối cùng theo loại bài toán

Không có một metric duy nhất phù hợp với mọi tác vụ. Metric chính cần được định nghĩa trước khi xem test, còn các metric bổ trợ giúp hiểu lỗi và trade-off.

### 6.1. Phân loại

Với confusion matrix:

| | Dự đoán dương | Dự đoán âm |
|---|---:|---:|
| **Thực tế dương** | TP | FN |
| **Thực tế âm** | FP | TN |

Các chỉ số cơ bản:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN},
\]

\[
\mathrm{F1}=
2\frac{\mathrm{Precision}\cdot\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}},
\qquad
\mathrm{Accuracy}=\frac{TP+TN}{TP+FP+TN+FN}.
\]

Với dữ liệu mất cân bằng:

- **Macro-F1:** tính F1 riêng từng lớp rồi trung bình đều; làm nổi bật lớp hiếm.
- **Micro-F1:** cộng TP/FP/FN trước khi tính; thường chịu ảnh hưởng lớn từ lớp phổ biến.
- **Balanced accuracy:** trung bình recall theo lớp.
- **PR-AUC / Average Precision:** hữu ích khi quan tâm lớp dương hiếm; phải nêu định nghĩa/triển khai metric.
- **ROC-AUC:** đo khả năng phân biệt theo các threshold; có thể trông khá cao dù precision ở vùng vận hành thấp khi lớp dương rất hiếm.
- **Calibration:** Brier score, reliability diagram hoặc ECE nếu xác suất được dùng để ra quyết định.

Báo cáo accuracy đơn độc thường không đủ cho tác vụ có lớp hiếm hoặc chi phí sai lầm không cân bằng.

### 6.2. Hồi quy

\[
\mathrm{MAE}=\frac1N\sum_i|\hat y_i-y_i|,
\qquad
\mathrm{RMSE}=\sqrt{\frac1N\sum_i(\hat y_i-y_i)^2}.
\]

- MAE dễ diễn giải theo đơn vị target và ít nhạy với outlier hơn RMSE.
- RMSE phạt lỗi lớn mạnh hơn.
- \(R^2\) so sánh với baseline dự đoán trung bình; có thể âm trên test nếu mô hình kém hơn baseline đó.
- Với dự báo nhiều horizon, báo cáo lỗi riêng theo horizon; một metric trung bình có thể che mất sự suy giảm ở bước xa.
- Nếu target đã được chuẩn hóa hoặc biến đổi log, cần nêu metric được tính trên thang transformed hay thang đơn vị thực tế.

Không dùng MAPE khi target có thể bằng 0 hoặc gần 0 mà không nêu cách xử lý, vì tỷ lệ phần trăm có thể không xác định hoặc rất lớn.

### 6.3. Xếp hạng và truy hồi

Với xếp hạng, metric có thể gồm:

- **NDCG@K:** có xét mức độ liên quan và discount theo vị trí.
- **MRR@K:** vị trí của kết quả liên quan đầu tiên.
- **MAP@K:** precision trung bình tại các vị trí có kết quả liên quan.
- **Recall@K:** tỷ lệ tài liệu liên quan được thu hồi trong top-K.

Phải xác định đơn vị trung bình là query, quy ước query không có tài liệu liên quan, nhãn tie và candidate set. Khi reranker nhận một danh sách ứng viên do retrieval tạo, NDCG của reranker trên danh sách cố định **không đánh giá** tài liệu liên quan đã bị retrieval bỏ sót.

### 6.4. Phân đoạn và định vị ảnh

- **IoU/Jaccard:** giao chia hợp giữa vùng dự đoán và vùng ground truth.
- **Dice:** hai lần giao chia tổng số phần tử của hai vùng.
- Báo cáo theo lớp và cách aggregate (micro/global hay macro theo ảnh/lớp).
- Với object detection, cần công bố mAP, IoU thresholds, cách matching và quy tắc xử lý ảnh không có đối tượng.
- Cần đánh giá cả trường hợp ảnh không có mask/box hợp lệ theo protocol, không tùy tiện bỏ những trường hợp mô hình dự đoán sai.

### 6.5. Âm thanh và văn bản

- ASR: WER/CER; công bố quy tắc chuẩn hóa văn bản, dấu câu, chữ hoa/thường và ngôn ngữ.
- Phân loại âm thanh: macro-F1, recall theo lớp, AUROC/PR-AUC tùy mục tiêu.
- Text generation: exact match, F1 theo token hoặc metric nhiệm vụ; metric tự động không luôn phản ánh chất lượng ngữ nghĩa.
- Embedding retrieval: Recall@K, MRR hoặc NDCG theo query.
- Cần phân tích theo độ dài, ngôn ngữ, thiết bị, điều kiện nhiễu và nguồn dữ liệu.

## 7. Độ bất định: một metric test không phải chân lý tuyệt đối

Metric tính trên test là một **ước lượng từ mẫu hữu hạn**. Nếu chỉ có 100 bệnh nhân hoặc 40 truy vấn, một vài trường hợp thay đổi có thể làm kết quả dao động đáng kể.

Cần báo cáo số lượng đơn vị độc lập cùng độ bất định, thay vì chỉ ghi một con số đến ba chữ số thập phân.

### 7.1. Khoảng tin cậy và bootstrap

Bootstrap là phương pháp lấy mẫu lại có hoàn lại từ các đơn vị test để ước lượng phân phối của metric:

1. Lấy một mẫu bootstrap cùng số lượng đơn vị với test.
2. Tính metric trên mẫu đó.
3. Lặp lại \(R\) lần, ví dụ vài nghìn lần tùy chi phí.
4. Lấy các phân vị phù hợp (ví dụ 2,5% và 97,5%) làm khoảng bất định bootstrap 95%.

Đơn vị lấy mẫu phải phản ánh **đơn vị độc lập** của nghiên cứu:

- Nếu các hàng độc lập: có thể bootstrap theo hàng.
- Nếu nhiều ảnh thuộc cùng bệnh nhân: bootstrap theo bệnh nhân và giữ toàn bộ ảnh của bệnh nhân được chọn.
- Nếu nhiều đoạn âm thanh thuộc cùng recording: bootstrap theo recording.
- Nếu xếp hạng: bootstrap theo query, không phải từng tài liệu rời rạc.
- Nếu chuỗi thời gian có tự tương quan: dùng block bootstrap hoặc thiết kế lấy mẫu theo thời gian phù hợp thay vì xáo trộn từng timestep độc lập.

Lấy mẫu lại từng hàng khi dữ liệu có cấu trúc nhóm sẽ làm khoảng tin cậy quá hẹp vì giả định độc lập không đúng.

### 7.2. Bootstrap so sánh hai mô hình nên là paired

Khi A và B được đánh giá trên **cùng test units**, nên lấy cùng các đơn vị bootstrap cho cả hai và tính chênh lệch:

\[
\Delta^{(r)}=M_A^{(r)}-M_B^{(r)}.
\]

Khoảng tin cậy của \(\Delta\) cho biết mức độ bất định của khác biệt trên test. Cách này giữ tương quan giữa kết quả của hai mô hình trên cùng mẫu và thường có thông tin hơn việc lấy hai khoảng tin cậy riêng rồi nhìn xem chúng có chồng lấp không.

Nếu khoảng tin cậy của chênh lệch bao gồm 0, dữ liệu hiện có chưa cung cấp bằng chứng rõ rằng một mô hình tốt hơn theo metric đó. Điều này **không chứng minh hai mô hình tương đương**; để kết luận tương đương cần biên tương đương và thiết kế kiểm định phù hợp đã định trước.

### 7.3. Biến thiên do test sample khác với biến thiên do seed

Có ít nhất hai nguồn biến thiên:

- **Test sampling uncertainty:** nếu lấy một tập mẫu mới từ cùng phân phối, metric có thể thay đổi.
- **Training randomness:** seed, khởi tạo, thứ tự batch, augmentation và kernel không xác định có thể tạo các mô hình khác nhau.

Bootstrap trên prediction của **một checkpoint** chủ yếu phản ánh bất định lấy mẫu test có điều kiện trên checkpoint đó. Nó không bao gồm toàn bộ biến thiên do huấn luyện lại với seed khác.

Nếu mục tiêu là so sánh độ ổn định của quy trình huấn luyện, cần chạy nhiều seed theo kế hoạch và báo cáo phân phối metric qua các lần chạy. Không chỉ chọn seed có test score cao nhất.

### 7.4. Cỡ test cần đủ cho câu hỏi nghiên cứu

Không có một số mẫu tối thiểu chung cho mọi metric. Cần cân nhắc:

- Tỷ lệ lớp dương và số ví dụ thuộc lớp hiếm.
- Mức chênh lệch tối thiểu có ý nghĩa thực tế muốn phát hiện.
- Độ biến thiên của metric.
- Số nhóm độc lập (bệnh nhân, recording, query, thiết bị), không chỉ số hàng.
- Mục tiêu báo cáo tổng thể hay theo nhiều nhóm con.

Một test có 10.000 ảnh nhưng chỉ từ 5 sản phẩm độc lập không tương đương 10.000 đơn vị độc lập nếu mục tiêu là dự đoán sản phẩm mới.

## 8. Phân tích lỗi và kết quả theo nhóm

Metric tổng thể là điểm bắt đầu. Để hiểu mô hình thất bại ở đâu, cần phân tích theo các nhóm được định nghĩa hợp lý và đủ dữ liệu.

### 8.1. Confusion matrix và ví dụ lỗi

Với phân loại, xem:

- False positive: mô hình cảnh báo nhầm trường hợp bình thường.
- False negative: mô hình bỏ sót trường hợp thực sự có lỗi.
- Nhầm lẫn giữa từng cặp lớp.
- Các dự đoán có confidence cao nhưng sai.
- Các trường hợp sát decision threshold.

Nên kiểm tra mẫu lỗi với người có chuyên môn miền dữ liệu. Việc phân tích này **không được biến thành vòng chỉnh mô hình dựa trên test** nếu vẫn muốn giữ test làm đánh giá cuối. Nếu phát hiện lỗi pipeline nghiêm trọng, ghi lại, xác định tác động và thiết kế một lần đánh giá mới độc lập sau khi sửa.

### 8.2. Phân tích theo subgroup

Các nhóm có thể gồm:

- Nguồn/camera/thiết bị/địa điểm.
- Thời gian, mùa vụ hoặc phiên bản hệ thống thu thập.
- Nhóm lớp, mức độ hiếm và độ khó.
- Độ dài chuỗi, recording hoặc văn bản.
- Nhóm người dùng hoặc nhóm đối tượng theo tiêu chí hợp pháp và phù hợp mục đích.

Báo cáo metric kèm **số lượng mẫu của mỗi nhóm**. Một subgroup có recall 50% trên 4 mẫu rất không ổn định; không diễn giải như thể nó chính xác ngang nhóm 5.000 mẫu.

Không chọn subgroup sau khi xem test chỉ vì nhóm đó có kết quả thuận lợi. Nếu có nhiều subgroup, nêu rõ đây là phân tích khám phá hay phân tích xác nhận và cân nhắc vấn đề multiple comparisons.

### 8.3. Calibration và độ tin cậy xác suất

Accuracy/F1 chỉ xét quyết định sau threshold; hai mô hình có thể có cùng F1 nhưng xác suất dự đoán khác nhau rất nhiều.

Nếu hệ thống dùng xác suất để ưu tiên kiểm tra hoặc ra quyết định theo rủi ro, xem:

- **Brier score:** trung bình bình phương chênh lệch giữa xác suất và nhãn nhị phân.
- **Reliability diagram:** nhóm dự đoán theo khoảng xác suất, so confidence trung bình với tỷ lệ đúng thực tế.
- **ECE:** sai lệch hiệu chuẩn theo các bin; phụ thuộc cách chia bin và có thể che giấu lỗi trong nhóm nhỏ.

Calibration không thay thế khả năng phân biệt. Fit temperature scaling hoặc calibrator bằng validation/calibration set rồi giữ nguyên khi test. Không fit calibrator trên nhãn test.

### 8.4. Đánh giá độ bền với thay đổi phân phối

Nếu test là một snapshot cùng phân phối, metric chỉ ước lượng hiệu năng trên phân phối đó. Nó không tự bảo đảm mô hình tốt khi đổi camera, codec, ngôn ngữ, thiết bị, thời kỳ hoặc candidate generator.

Có thể cần **external test** hoặc test theo thời gian/nguồn độc lập để kiểm tra khả năng chuyển miền. Báo cáo rõ:

- Test có cùng nguồn với train hay là nguồn mới?
- Có khoảng thời gian tách biệt không?
- Những biến nào thay đổi?
- Mô hình đã từng được tiền huấn luyện trên nguồn dữ liệu có thể trùng test không?

## 9. Ví dụ PyTorch: chạy đánh giá cuối mà không cập nhật mô hình

Ví dụ dưới đây dành cho phân loại nhị phân với **một logit** trên mỗi mẫu, dùng threshold đã chọn trên validation. Nó thu thập nhãn, xác suất và prediction theo thứ tự DataLoader, sau đó tính các metric.

~~~python
import numpy as np
import torch
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

def evaluate_locked_test(model, test_loader, device, threshold):
    """
    threshold phải được chọn trước trên validation/calibration set.
    Không tối ưu threshold bằng nhãn test.
    Mỗi batch trả (inputs, labels); model trả logits shape (B, 1).
    """
    model.eval()
    all_targets = []
    all_probabilities = []

    with torch.inference_mode():
        for inputs, targets in test_loader:
            inputs = inputs.to(device)
            logits = model(inputs)

            if logits.ndim == 2 and logits.shape[1] == 1:
                probabilities = torch.sigmoid(logits[:, 0])
            else:
                raise ValueError(
                    f"Expected one logit per sample, got {tuple(logits.shape)}"
                )

            if not torch.isfinite(probabilities).all().item():
                raise ValueError("Test predictions contain NaN or inf")

            all_targets.append(targets.detach().cpu().reshape(-1))
            all_probabilities.append(probabilities.cpu())

    y_true = torch.cat(all_targets).numpy().astype(np.int64)
    y_prob = torch.cat(all_probabilities).numpy()
    y_pred = (y_prob >= threshold).astype(np.int64)

    if len(y_true) != len(y_prob):
        raise ValueError("Number of predictions and targets differs")
    if not set(np.unique(y_true)).issubset({0, 1}):
        raise ValueError("Expected binary targets 0/1")

    result = {
        "n_test": int(len(y_true)),
        "threshold_locked": float(threshold),
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(
            y_true, y_pred, zero_division=0
        ),
        "recall": recall_score(
            y_true, y_pred, zero_division=0
        ),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "confusion_matrix": confusion_matrix(
            y_true, y_pred, labels=[0, 1]
        ).tolist(),
    }

    # Các metric threshold-free cần cả hai lớp trong test.
    if len(np.unique(y_true)) == 2:
        result["roc_auc"] = roc_auc_score(y_true, y_prob)
        result["average_precision"] = average_precision_score(
            y_true, y_prob
        )
    else:
        result["roc_auc"] = None
        result["average_precision"] = None

    return result
~~~

Sử dụng:

~~~python
# threshold_val là giá trị đã chọn bằng validation và được khóa.
final_result = evaluate_locked_test(
    model=selected_model,
    test_loader=test_loader,
    device=device,
    threshold=threshold_val,
)
print(final_result)
~~~

**Các giả định cần kiểm tra trước khi dùng:**

- Mô hình trả đúng một logit/mẫu; với mô hình hai logits phải dùng softmax và lấy xác suất lớp dương theo mapping đã khóa.
- Test loader không shuffle nếu cần lưu prediction theo sample ID; nếu shuffle, phải trả và lưu ID cùng prediction.
- DataLoader dùng đúng preprocessing đã fit từ train; không fit lại scaler/tokenizer trên test.
- Test chứa cả hai lớp mới tính ROC-AUC/AP theo cách thông thường; nếu chỉ có một lớp, báo metric không xác định thay vì tự gán 0.
- Threshold là hằng số được chọn trước; hàm không tìm threshold tốt nhất trên test.
- Mã không gọi backward, optimizer hoặc cập nhật model.

Đây là mẫu cho phân loại nhị phân. Các tác vụ khác cần thay metric và kiểm tra output phù hợp, nhưng nguyên tắc **không cập nhật tham số trong bước test** vẫn giữ nguyên.

## 10. Ví dụ bootstrap paired để báo cáo chênh lệch metric

Giả sử có hai mô hình A và B, prediction của chúng được tạo trên cùng \(N\) đơn vị test độc lập. Bootstrap paired lấy lại chỉ số hàng giống nhau cho cả hai mô hình:

~~~python
import numpy as np

def paired_bootstrap_delta(
    y_true,
    pred_a,
    pred_b,
    metric_fn,
    n_boot=2000,
    seed=2026,
):
    """
    Dùng khi mỗi hàng là một đơn vị độc lập.
    metric_fn(y_true, prediction) trả một số thực.
    """
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Arrays must have equal length")
    if len(y_true) == 0:
        raise ValueError("Test set is empty")

    rng = np.random.default_rng(seed)
    deltas = []

    for _ in range(n_boot):
        indices = rng.integers(0, len(y_true), size=len(y_true))
        score_a = metric_fn(y_true[indices], pred_a[indices])
        score_b = metric_fn(y_true[indices], pred_b[indices])
        deltas.append(score_a - score_b)

    values = np.asarray(deltas)
    low, high = np.quantile(values, [0.025, 0.975])
    return {
        "delta_a_minus_b": float(
            metric_fn(y_true, pred_a) - metric_fn(y_true, pred_b)
        ),
        "bootstrap_ci_95": [float(low), float(high)],
    }
~~~

Ví dụ với accuracy:

~~~python
def accuracy_metric(y_true, y_pred):
    return np.mean(np.asarray(y_true) == np.asarray(y_pred))

comparison = paired_bootstrap_delta(
    y_true=y_test,
    pred_a=pred_a,
    pred_b=pred_b,
    metric_fn=accuracy_metric,
)
print(comparison)
~~~

**Giới hạn quan trọng:** đoạn mã giả định từng hàng độc lập. Nếu nhiều ảnh của một bệnh nhân, nhiều câu của một tài liệu, nhiều đoạn của một recording hoặc nhiều tài liệu thuộc cùng query, phải bootstrap theo **group/query/recording**. Với dữ liệu chuỗi thời gian tự tương quan, cân nhắc block bootstrap. Nếu metric không xác định ở một mẫu bootstrap (ví dụ AUROC khi mẫu đó chỉ có một lớp), cần quy tắc lấy mẫu/loại mẫu bootstrap được nêu rõ; không âm thầm bỏ những lần làm kết quả kém.

Khoảng bootstrap mô tả độ bất định theo đơn vị lấy mẫu và metric đã chọn; nó không sửa test leakage, không bao gồm biến thiên seed trừ khi mô phỏng cả quy trình huấn luyện, và không tự chứng minh ý nghĩa thực tiễn.

## 11. Những tình huống đánh giá đặc biệt theo dữ liệu

### 11.1. Ảnh

- Kiểm tra sample ID, nhãn và ảnh gốc; resize/crop/color normalization phải giống triển khai.
- Với segmentation, dùng đúng interpolation cho ảnh và mask; tính IoU/Dice theo quy ước đã khóa.
- Nếu có nhiều ảnh một sản phẩm/bệnh nhân, phân tích và bootstrap theo thực thể khi phù hợp.
- Báo cáo theo camera, điều kiện ánh sáng, độ phân giải và nhóm lỗi quan trọng.
- Nếu dùng test-time augmentation, quy định trước các phép biến đổi và cách tổng hợp output.

### 11.2. Âm thanh

- Giữ sample rate, channel, normalization, VAD/cắt đoạn và quy tắc padding giống inference.
- Với ASR, khóa quy tắc chuẩn hóa transcript trước khi tính WER/CER.
- Nhiều đoạn từ cùng recording cần được xem là có liên hệ; không bootstrap từng đoạn như độc lập nếu mục tiêu là recording mới.
- Báo cáo theo ngôn ngữ, giọng/nguồn, môi trường nhiễu, độ dài và thiết bị.
- Với phân loại sự kiện, kiểm tra timestamp và cách gộp dự đoán frame thành event-level decision.

### 11.3. Văn bản

- Dùng đúng phiên bản tokenizer, vocabulary, special tokens và truncation/padding.
- Không điều chỉnh prompt, template hoặc quy tắc hậu xử lý dựa trên đáp án test.
- Nhiều đoạn từ cùng tài liệu có thể làm đơn vị độc lập không còn là từng đoạn; nhóm theo document nếu phù hợp.
- Với generation, lưu seed/decoding config, temperature, top-p, max tokens và số lần sinh; các lựa chọn này phải được khóa.
- Metric tự động như exact match hoặc token F1 cần đọc cùng phân tích lỗi ngữ nghĩa và đánh giá chuyên gia khi nhiệm vụ đòi hỏi.

### 11.4. Chuỗi thời gian

- Test phải nằm sau train/validation theo thời gian nếu mục tiêu là dự báo tương lai.
- Tất cả đặc trưng phải sẵn có tại thời điểm dự báo; không dùng thông tin phát sinh sau horizon.
- Nếu các cửa sổ chồng lấn, cần thiết kế split và bootstrap theo block/series để tránh coi các điểm phụ thuộc là độc lập.
- Báo cáo metric theo horizon, cảm biến, mùa vụ hoặc giai đoạn drift.
- Baseline persistence/seasonal naive cần được đánh giá trên cùng mốc thời gian.

### 11.5. Đồ thị

- Ghi rõ bài toán **transductive** hay **inductive** và những node/edge nào được phép nhìn trong inference.
- Không dùng nhãn test hoặc cạnh tương lai ngoài giao thức đã định.
- Với node classification, đơn vị bootstrap có thể là graph hoặc nhóm node độc lập tùy cấu trúc; không mặc định từng node độc lập.
- Với link prediction, tách positive/negative edge theo thời gian hoặc graph đúng mục tiêu, bảo đảm negative sampling không dùng thông tin bị cấm.
- Báo cáo theo loại node/cạnh, độ bậc, graph nguồn và mức độ dữ liệu thưa.

## 12. Những lỗi thường gặp khi báo cáo kết quả cuối

### 12.1. Chọn threshold sau khi xem test

**Vấn đề:** threshold được thử trên test cho đến khi F1 hoặc recall đẹp nhất.

**Hệ quả:** metric test bị dùng làm tín hiệu chọn cấu hình, gây thiên lệch lựa chọn.

**Cách làm đúng:** chọn threshold trên validation/calibration set, lưu giá trị trước khi test và báo cáo threshold đã khóa.

### 12.2. Chọn checkpoint theo test loss

**Vấn đề:** chạy nhiều checkpoint trên test rồi giữ checkpoint tốt nhất.

**Hệ quả:** test trở thành tập validation, dù không thay đổi kiến trúc.

**Cách làm đúng:** chọn checkpoint bằng validation; test chỉ đánh giá checkpoint đã chọn.

### 12.3. Báo cáo metric mà không có số lượng mẫu

**Vấn đề:** chỉ ghi “F1 = 0,91” mà không nêu test có bao nhiêu mẫu, bao nhiêu mẫu dương và bao nhiêu đơn vị độc lập.

**Hệ quả:** người đọc không đánh giá được độ ổn định của con số.

**Cách làm đúng:** báo cáo \(N\), số mẫu mỗi lớp/nhóm, confusion matrix và khoảng bất định khi phù hợp.

### 12.4. Dùng bootstrap sai đơn vị

**Vấn đề:** lấy lại từng ảnh khi nhiều ảnh cùng bệnh nhân hoặc từng tài liệu khi nhiều tài liệu cùng query.

**Hệ quả:** đánh giá thấp tương quan và tạo khoảng tin cậy quá hẹp.

**Cách làm đúng:** lấy mẫu lại theo đơn vị độc lập hoặc nhóm/block thích hợp.

### 12.5. Xem test nhiều lần rồi gọi kết quả cuối là độc lập

**Vấn đề:** sau mỗi lần test, nhóm điều chỉnh model hoặc preprocessing, nhưng vẫn dùng cùng test để báo cáo.

**Hệ quả:** test dần trở thành một phần của quá trình phát triển.

**Cách làm đúng:** nếu test đã ảnh hưởng quyết định, ghi nhận sự việc và dùng test mới/thiết kế đánh giá ngoài cho phiên bản đã thay đổi.

### 12.6. Loại mẫu test vì mô hình dự đoán sai

**Vấn đề:** loại các mẫu khó, outlier hoặc lỗi mô hình sau khi đã xem prediction.

**Hệ quả:** metric được cải thiện bằng cách thay đổi tập đánh giá theo kết quả.

**Cách làm đúng:** tiêu chí loại mẫu phải định trước và độc lập với prediction. Nếu phát hiện tệp hỏng theo quy tắc chất lượng đã có, lưu ID, lý do, số lượng và báo cáo tác động của việc loại.

### 12.7. Chỉ báo cáo metric tổng thể

**Vấn đề:** macro/weighted metric che giấu một nhóm có hiệu năng rất thấp.

**Hệ quả:** mô hình có thể không phù hợp một phần người dùng, nguồn dữ liệu hoặc trường hợp sử dụng.

**Cách làm đúng:** báo cáo các subgroup quan trọng đã định trước, số mẫu của từng nhóm và giới hạn độ tin cậy.

### 12.8. Nhầm “không có ý nghĩa thống kê” với “tương đương”

**Vấn đề:** khoảng tin cậy chênh lệch chứa 0 rồi kết luận hai mô hình giống hệt.

**Hệ quả:** bỏ qua khả năng test quá nhỏ hoặc độ bất định lớn.

**Cách làm đúng:** nói rằng chưa đủ bằng chứng cho khác biệt theo dữ liệu hiện có. Muốn kết luận tương đương cần định nghĩa biên chênh lệch có ý nghĩa thực tế và kiểm tra theo thiết kế tương đương đã định trước.

## 13. Mẫu báo cáo kết quả cuối cùng

Một báo cáo ngắn nhưng có thể kiểm chứng nên có các phần:

### 13.1. Thông tin thí nghiệm

| Trường | Ví dụ nội dung cần ghi |
|---|---|
| Mục tiêu | Phân loại lỗi bề mặt từ ảnh |
| Dataset | Phiên bản, nguồn và thời điểm snapshot |
| Split | Train/validation/test theo `product_id` |
| Mô hình | CNN phiên bản, số tham số và checkpoint |
| Chọn cấu hình | Validation macro-F1, epoch và threshold |
| Preprocessing | Resize, normalization, color channel |
| Test protocol | Manifest test, ngày chạy, mã đánh giá |
| Thiết bị | GPU/CPU, dtype và framework |
| Quy tắc loại mẫu | Định nghĩa trước, số lượng và lý do |

### 13.2. Bảng kết quả

| Metric | Kết quả test | Độ bất định / số lượng |
|---|---:|---|
| Accuracy | 0,941 | CI 95%: 0,927–0,954 |
| Macro-F1 | 0,883 | CI 95%: 0,856–0,907 |
| Recall lớp lỗi | 0,812 | CI 95%: 0,768–0,850 |
| Precision lớp lỗi | 0,861 | CI 95%: 0,824–0,895 |
| Test samples | 2.400 | 360 mẫu lỗi |
| Đơn vị độc lập | 800 sản phẩm | 3 ảnh/sản phẩm trung bình |

**Tất cả số liệu trong bảng là minh họa giả định**, không phải kết quả thực nghiệm thật. Nếu các ảnh trong cùng sản phẩm có liên quan, CI cần được ước lượng theo product group thay vì từng ảnh.

### 13.3. Phân tích lỗi và giới hạn

Một báo cáo cuối nên trả lời:

- Mô hình làm tốt và kém ở lớp/nhóm nào?
- False negative và false positive có ảnh hưởng nghiệp vụ ra sao?
- Có subgroup nào ít mẫu nên kết luận còn bất định?
- Test có đại diện cho thời gian, thiết bị và nguồn triển khai không?
- Mô hình có cần calibration, giám sát drift hoặc đánh giá ngoài trước khi triển khai không?
- Kết quả chỉ áp dụng cho retrieval candidate set, một horizon hoặc một môi trường cụ thể nào?

Không nên viết kết luận “mô hình đạt 94% nên sẵn sàng triển khai” nếu chưa xét latency, memory, dữ liệu mới, quyền sử dụng, an toàn vận hành và tiêu chí chấp nhận của sản phẩm.

### 13.4. Lưu artifact để tái lập

Nên lưu theo run ID:

- Model checkpoint và hash.
- Mã commit, cấu hình và phiên bản thư viện.
- Dataset version và test manifest (theo quyền truy cập phù hợp).
- Preprocessing artifacts: scaler, tokenizer, vocabulary, label mapping.
- Threshold/calibration parameters đã khóa.
- Prediction theo sample ID, metric script và báo cáo.
- Seed, thiết bị, dtype, batch size và thời gian chạy.
- Danh sách mẫu bị loại cùng lý do đã định trước.

Không ghi dữ liệu nhạy cảm, token truy cập hoặc nội dung riêng tư vào log công khai. Artifact cần có quyền truy cập và thời hạn lưu theo chính sách dữ liệu.

## 14. Bài tập tự kiểm tra

### Bài 1 — Test đã bị dùng để chọn threshold?

Một nhóm huấn luyện mô hình, chọn checkpoint bằng validation. Sau đó thử 20 threshold trên test và chọn threshold cho F1 cao nhất để báo cáo.

**Câu hỏi:** Test còn là đánh giá cuối độc lập không? Cần làm gì để sửa quy trình?

### Bài 2 — Chọn metric cho lớp hiếm

Một bộ test có 9.700 mẫu bình thường và 300 mẫu lỗi. Mô hình đạt accuracy 97%, recall lớp lỗi 40%.

**Câu hỏi:** Vì sao accuracy chưa đủ? Hãy nêu ít nhất ba chỉ số hoặc phân tích bổ sung cần báo cáo.

### Bài 3 — Bootstrap theo đơn vị nào?

Một bộ dữ liệu có 1.200 ảnh từ 100 sản phẩm, mỗi sản phẩm có 12 góc chụp. Mục tiêu là dự đoán cho **sản phẩm chưa từng thấy**.

**Câu hỏi:** Khi ước lượng CI của NDCG/accuracy trên test, nên bootstrap từng ảnh hay từng sản phẩm? Vì sao?

### Bài 4 — Fit lại trên train + validation

Nhóm chọn cấu hình và epoch tốt nhất bằng validation, rồi fit lại trên train + validation. Sau đó họ dùng test loss để chọn epoch của mô hình fit lại.

**Câu hỏi:** Phần nào đã phá vỡ giao thức test? Đề xuất một cách xác định thời gian huấn luyện cuối mà không xem test.

### Bài 5 — So sánh hai mô hình

Hai mô hình được đánh giá trên cùng 500 bệnh nhân. Chênh lệch AUROC là \(+0,012\) nghiêng về mô hình A. Khoảng tin cậy bootstrap paired 95% của chênh lệch là \([-0,004,\ 0,028]\).

**Câu hỏi:** Có thể khẳng định A tốt hơn không? Có thể kết luận hai mô hình tương đương không? Nên diễn giải ra sao?

### Bài 6 — Test theo thời gian

Một mô hình dự báo nhu cầu ngày kế tiếp được đánh giá trên các cửa sổ test chồng lấn. Mỗi ngày có 24 cửa sổ, các cửa sổ dùng phần lớn cùng quan sát đầu vào.

**Câu hỏi:** Vì sao bootstrap theo từng cửa sổ có thể làm CI quá hẹp? Đơn vị hoặc chiến lược lấy mẫu lại nào phù hợp hơn?

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Không. Threshold là một siêu tham số của decision rule; việc chọn trong 20 giá trị bằng test đã làm test tham gia model selection. Cần chọn threshold bằng validation/calibration set, khóa nó rồi đánh giá trên test mới chưa được dùng cho lựa chọn. Nếu đã dùng test để chọn, phải ghi nhận và tạo đánh giá độc lập mới cho phiên bản đã khóa.

**Bài 2.** Accuracy cao có thể chủ yếu đến từ lớp bình thường. Recall 40% cho thấy còn bỏ sót 60% lỗi. Cần báo cáo precision, recall, F1 lớp lỗi, PR-AUC/AP, confusion matrix, số false negative và chi phí bỏ sót; có thể xem threshold/operating point trên validation nhưng không chỉnh trên test.

**Bài 3.** Bootstrap theo **sản phẩm**, vì sản phẩm là đơn vị độc lập phù hợp mục tiêu tổng quát hóa. Mỗi lần lấy một sản phẩm, giữ toàn bộ ảnh của sản phẩm đó; không coi 12 ảnh cùng sản phẩm là 12 quan sát độc lập.

**Bài 4.** Việc dùng test loss để chọn epoch đã biến test thành validation. Có thể xác định epoch/step cuối từ median/best epoch của các lần train/validation trước, dùng cross-validation trong dữ liệu phát triển hoặc khóa số step trước khi fit train + validation. Sau đó test chỉ đánh giá mô hình cuối.

**Bài 5.** Chưa thể khẳng định A tốt hơn theo bằng chứng này vì CI của chênh lệch chứa 0. Cũng không thể khẳng định tương đương: CI vẫn cho phép A kém hơn hoặc tốt hơn ở mức đáng kể. Cách diễn giải là ước lượng chênh lệch nghiêng về A nhưng chưa đủ chính xác để kết luận; cần thêm dữ liệu hoặc thiết kế kiểm định với biên tương đương nếu đó là câu hỏi nghiên cứu.

**Bài 6.** Các cửa sổ chia sẻ nhiều quan sát nên không độc lập. Bootstrap từng cửa sổ đánh giá thấp tương quan và có thể làm CI quá hẹp. Nên bootstrap theo ngày/chu kỳ/series độc lập hoặc block thời gian với độ dài block phản ánh cấu trúc phụ thuộc; quy tắc cần được xác định trước và phù hợp câu hỏi triển khai.

## 15. Checklist trước khi công bố kết quả test

- [ ] Kiến trúc, siêu tham số, checkpoint và lịch huấn luyện đã được chọn bằng train/validation.
- [ ] Threshold, calibration, ensemble và postprocessing đã được khóa trước test.
- [ ] Dataset version, test manifest và đơn vị độc lập được ghi lại.
- [ ] Không có mẫu trùng hoặc thực thể rò rỉ giữa train/validation/test ngoài giao thức đã định.
- [ ] Preprocessing chỉ dùng thống kê fit từ train hoặc tài nguyên đã được cho phép.
- [ ] Pipeline inference dùng `eval()`, `inference_mode()` và đúng dtype/device.
- [ ] Số prediction, target và sample ID được căn chỉnh; không có NaN/inf.
- [ ] Metric chính, metric bổ trợ, cutoff và quy ước trường hợp đặc biệt đã được định trước.
- [ ] Có số lượng mẫu, số đơn vị độc lập và phân phối lớp/nhóm.
- [ ] Khoảng bất định được tính theo đúng đơn vị lấy mẫu; so sánh hai model dùng paired resampling khi phù hợp.
- [ ] Phân tích subgroup/error không bị diễn giải quá mức ở nhóm ít mẫu.
- [ ] Báo cáo nêu rõ test cùng nguồn, ngoài nguồn hay theo thời gian.
- [ ] Không chỉnh model/threshold dựa trên kết quả test rồi vẫn gọi đó là test độc lập.
- [ ] Lưu checkpoint, code commit, cấu hình, preprocessing, predictions và metric script để tái lập.

## Kết luận

Đánh giá cuối cùng trên tập test là bước **ước lượng khả năng tổng quát của quy trình đã được chọn**, không phải một vòng tối ưu nữa. Mô hình, checkpoint, threshold, calibration, preprocessing và metric cần được quyết định bằng train/validation trước khi mở test. Khi test đã ảnh hưởng lựa chọn, kết quả không còn là ước lượng độc lập cho phiên bản đó.

Một báo cáo có giá trị cần vượt ra ngoài một con số accuracy hoặc loss: nó nêu số lượng đơn vị độc lập, metric gắn với mục tiêu, khoảng bất định, phân tích lỗi theo nhóm, điều kiện dữ liệu và chi phí triển khai. Với ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đơn vị đánh giá và cách lấy mẫu lại phải phản ánh cấu trúc thực của dữ liệu. Quy trình khóa test và báo cáo minh bạch giúp các so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu có thể được diễn giải và tái lập đáng tin cậy.
