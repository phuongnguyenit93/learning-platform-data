# Viết model card thể hiện điều kiện đánh giá và giới hạn sử dụng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục đích của **model card** và phân biệt nó với báo cáo thí nghiệm, tài liệu dữ liệu, system card và hướng dẫn sử dụng API.
2. Mô tả mô hình bằng thông tin có thể truy vết: phiên bản, kiến trúc, đầu vào/đầu ra, dữ liệu, quy trình huấn luyện và các thành phần phụ thuộc.
3. Viết rõ **mục đích sử dụng dự kiến**, nhóm người dùng, bối cảnh triển khai và những trường hợp không được đánh giá hoặc không nên sử dụng.
4. Ghi điều kiện đánh giá đủ chi tiết để người khác hiểu và tái lập kết quả: tập dữ liệu, cách chia, metric, threshold, phần cứng, precision, seed và phiên bản phần mềm.
5. Trình bày kết quả tổng thể cùng phân tích theo nhóm, độ bất định, calibration, robustness và failure modes; không để một chỉ số duy nhất đại diện cho mọi điều kiện.
6. Chuyển các giới hạn kỹ thuật thành hướng dẫn vận hành, giám sát, can thiệp của con người và điều kiện đánh giá lại.
7. Tạo một model card có cấu trúc, phân biệt thông tin đã đo, giả định, chưa biết và khuyến nghị cần kiểm chứng.

Bài thuộc chương **Đánh giá mô hình** của module **AI_DEEP_LEARNING**. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Một mô hình chỉ có ý nghĩa khi kết quả được đặt trong đúng bối cảnh dữ liệu, cách đo, nhóm người dùng và điều kiện triển khai. Model card giúp biến các thông tin đó thành tài liệu rõ ràng để người phát triển, người triển khai, người đánh giá và người chịu ảnh hưởng cùng hiểu phạm vi của mô hình.

> **Nguyên tắc cốt lõi:** Model card phải phản ánh bằng chứng thực tế. Không biến kết quả của một tập test thành lời hứa về mọi môi trường, không điền số liệu chưa đo, và không che giới hạn bằng những câu chung chung như "độ chính xác cao".

## 1. Model card là gì và giải quyết vấn đề nào?

**Model card** là tài liệu mô tả một mô hình học máy, tập trung vào mục đích sử dụng, cách đánh giá, hiệu năng trong những điều kiện cụ thể, giới hạn đã biết và các cân nhắc khi triển khai. Tài liệu thường được lưu cùng phiên bản mô hình hoặc phát hành trong kho mã để người dùng biết mô hình đã được kiểm tra ra sao và có thể dùng trong phạm vi nào.

Một model card tốt trả lời được những câu hỏi:

- Mô hình được tạo ra để giải quyết tác vụ nào?
- Ai là người dùng dự kiến và ai có thể bị ảnh hưởng bởi quyết định của mô hình?
- Đầu vào, đầu ra, score và threshold có ý nghĩa gì?
- Mô hình được huấn luyện và đánh giá trên dữ liệu nào?
- Kết quả được đo bằng metric gì, trong điều kiện nào, với số lượng mẫu và nhóm nào?
- Những trường hợp nào mô hình chưa được đánh giá, hoạt động kém hoặc không nên sử dụng?
- Khi triển khai, cần giám sát gì và khi nào phải dừng, chuyển cho con người hoặc đánh giá lại?

### 1.1. Model card không thay thế các tài liệu khác

| Tài liệu | Trọng tâm | Quan hệ với model card |
|---|---|---|
| **Model card** | Mô hình, mục đích, đánh giá, giới hạn và khuyến nghị sử dụng. | Tóm tắt các bằng chứng quan trọng ở cấp mô hình. |
| **Dataset datasheet / data card** | Nguồn dữ liệu, cách thu thập, nhãn, quyền sử dụng, xử lý và giới hạn dữ liệu. | Cung cấp chi tiết nguồn gốc dữ liệu mà model card tham chiếu. |
| **Experiment report** | Giả thuyết, cấu hình, kết quả từng lần chạy và phân tích thí nghiệm. | Là bằng chứng chi tiết để tổng hợp kết quả vào model card. |
| **System card** | Rủi ro và hành vi của một hệ thống hoàn chỉnh, có thể gồm nhiều mô hình và công cụ. | Phạm vi rộng hơn một model đơn lẻ. |
| **API/user documentation** | Cách gọi, schema, lỗi, xác thực và vận hành kỹ thuật. | Hướng dẫn sử dụng sản phẩm; không thay phần đánh giá và giới hạn của model card. |

Model card có thể liên kết tới các tài liệu chi tiết, nhưng phải tự chứa đủ thông tin để người đọc hiểu các kết luận chính. Không nên yêu cầu người đọc phải mở hàng loạt notebook mới biết metric được tính trên tập nào.

### 1.2. Model card không phải chứng nhận an toàn

Một model card đầy đủ không tự chứng minh mô hình công bằng, an toàn, tuân thủ pháp luật hay phù hợp cho quyết định có ảnh hưởng lớn. Nó làm rõ **đã kiểm tra điều gì, chưa kiểm tra điều gì và bằng chứng có giới hạn ra sao**. Việc đánh giá rủi ro, kiểm thử hệ thống, kiểm soát quyền truy cập và quy trình vận hành vẫn cần thực hiện riêng.

## 2. Nguyên tắc viết model card đáng tin cậy

### 2.1. Cụ thể và có thể kiểm chứng

Thay vì viết:

> Mô hình hoạt động tốt trên nhiều loại ảnh.

Hãy ghi:

> Mô hình được đánh giá trên ảnh màu kích thước 256 × 256 từ các thiết bị thuộc tập đánh giá đã mô tả. Kết quả không đại diện cho ảnh hồng ngoại, ảnh bị che khuất nặng hoặc thiết bị chưa có trong tập kiểm tra.

Thay vì:

> Mô hình có độ chính xác cao.

Hãy ghi:

> Trên test set gồm N mẫu, với prevalence lớp dương là p%, mô hình đạt metric M = giá trị, theo cách tính và threshold được nêu ở mục đánh giá. Khoảng tin cậy và số mẫu của từng lớp được báo riêng.

### 2.2. Phân biệt sự thật, giả định và điều chưa biết

Nên dùng trạng thái thông tin nhất quán:

| Trạng thái | Cách ghi |
|---|---|
| **Đã đo / đã xác minh** | Có kết quả, dữ liệu hoặc log có thể truy xuất; ghi nguồn và phiên bản. |
| **Giả định** | Nêu rõ giả định và lý do; không trình bày như kết quả thực nghiệm. |
| **Chưa đánh giá** | Nói rõ chưa có test hoặc chưa có bằng chứng đủ mạnh. |
| **Không áp dụng** | Giải thích ngắn vì sao mục đó không liên quan đến mô hình. |
| **Không công bố** | Nêu lý do ở mức phù hợp, ví dụ bảo mật hoặc quyền riêng tư; không để trống khiến người đọc đoán. |

Không thay trường chưa biết bằng câu khẳng định tích cực. Nếu chưa đánh giá robustness ngoài phân phối, ghi "chưa đánh giá OOD" thay vì "mô hình tổng quát tốt".

### 2.3. Phạm vi và phiên bản phải rõ

Model card gắn với **một phiên bản mô hình cụ thể**. Nếu thay kiến trúc, checkpoint, preprocessing, threshold, tokenizer, dữ liệu huấn luyện hoặc cách hậu xử lý, cần xác định liệu đó là phiên bản mới và cập nhật đánh giá tương ứng.

Không dùng một model card duy nhất cho nhiều checkpoint khác nhau mà không phân biệt phiên bản, nhất là khi chúng có metric, threshold hoặc mục đích triển khai khác nhau.

## 3. Nhận diện mô hình và thành phần của pipeline

Phần đầu model card cần cho người đọc biết chính xác đang nói về thành phần nào.

| Trường | Nội dung nên ghi | Ví dụ loại thông tin |
|---|---|---|
| Tên mô hình | Tên duy nhất trong dự án. | image-defect-detector. |
| Model ID / version | Phiên bản phát hành hoặc commit/checkpoint hash. | v1.3.0, mã checkpoint. |
| Ngày phát hành/cập nhật | Thời điểm model card và mô hình được cập nhật. | Ngày theo chuẩn ISO. |
| Nhóm phát triển | Nhóm chịu trách nhiệm kỹ thuật và liên hệ. | Nhóm ML Platform. |
| Tác vụ | Phân loại, hồi quy, phát hiện, segmentation, xếp hạng, sinh nội dung... | Phân loại nhị phân. |
| Kiến trúc | Họ mô hình và cấu hình quan trọng. | CNN, Transformer, GNN, số tầng/chiều. |
| Đầu vào | Kiểu dữ liệu, shape, đơn vị, preprocessing, giới hạn. | RGB 256 × 256, chuẩn hóa theo train. |
| Đầu ra | Logits, xác suất, nhãn, score, embedding hoặc cấu trúc. | Score lớp dương trong [0,1]. |
| Thành phần phụ | Tokenizer, feature extractor, normalization, decoder, calibration. | Tokenizer phiên bản X, scaler Y. |
| Artifact | Vị trí hoặc định danh trọng số và mã nguồn. | URI nội bộ hoặc commit. |

### 3.1. Mô tả cả pipeline, không chỉ backbone

Hiệu năng thực tế thường phụ thuộc vào toàn bộ chuỗi:

\[
\text{Input}
\rightarrow\text{Preprocessing}
\rightarrow\text{Model}
\rightarrow\text{Postprocessing}
\rightarrow\text{Decision}.
\]

Ví dụ, một mô hình phát hiện âm thanh có thể gồm:

1. Chuẩn hóa sample rate và biên độ waveform.
2. Chia waveform thành cửa sổ, tạo spectrogram/log-Mel.
3. Encoder CNN/Transformer tạo score.
4. Gom score qua nhiều cửa sổ hoặc áp dụng smoothing.
5. So với threshold để tạo cảnh báo.

Nếu model card chỉ mô tả encoder mà không nói cách tạo cửa sổ và gom score, người triển khai có thể tái hiện sai metric. Ghi rõ thành phần nào thuộc model, thành phần nào thuộc pipeline ngoài model và phiên bản của từng phần.

### 3.2. Định nghĩa đầu ra

Phải phân biệt:

- **Logit:** giá trị chưa qua sigmoid/softmax.
- **Score:** đại lượng dùng xếp hạng; không nhất thiết là xác suất.
- **Probability:** xác suất đã được định nghĩa và có thể cần kiểm tra calibration.
- **Prediction:** nhãn sau threshold hoặc quy tắc quyết định.
- **Abstention / defer:** trạng thái mô hình từ chối tự quyết định hoặc chuyển cho người đánh giá.

Nếu mô hình trả score cho nhiều lớp, ghi thứ tự lớp và ý nghĩa từng cột. Với segmentation/detection, ghi định nghĩa mask/box, hệ tọa độ, confidence threshold và cách hậu xử lý.

## 4. Mục đích sử dụng dự kiến và trường hợp không nên dùng

Đây là một trong những phần quan trọng nhất. Model card cần nêu cả **intended use** và **out-of-scope use**.

### 4.1. Intended use

Ghi cụ thể:

- Tác vụ mà mô hình được thiết kế để hỗ trợ.
- Đơn vị đầu vào và đầu ra.
- Người dùng dự kiến: nhà phân tích, nhân viên vận hành, nhà nghiên cứu hay hệ thống tự động.
- Bối cảnh: môi trường phòng thí nghiệm, quy trình nội bộ, thiết bị biên hay dịch vụ trực tuyến.
- Vai trò của dự đoán: gợi ý, sắp xếp ưu tiên, cảnh báo hay quyết định cuối.
- Điều kiện dữ liệu tối thiểu: định dạng, chất lượng, độ dài, sample rate, ngôn ngữ, schema hoặc loại đồ thị.

### 4.2. Out-of-scope use

Nêu các trường hợp chưa được thiết kế hoặc đánh giá, ví dụ:

- Dùng cho một nhóm người, ngôn ngữ, thiết bị hoặc địa lý không có đại diện trong dữ liệu đánh giá.
- Dùng ảnh, âm thanh hoặc chuỗi có chất lượng nằm ngoài miền đã kiểm tra.
- Dùng score như xác suất đã hiệu chuẩn khi chưa kiểm tra calibration.
- Tự động đưa ra quyết định cuối cùng có tác động lớn mà không có quy trình xem xét phù hợp.
- Dùng mô hình để suy luận thuộc tính không thuộc tác vụ được xác định.
- Dùng dữ liệu đầu vào hoặc cách kết hợp nhiều nguồn mà pipeline chưa hỗ trợ.

Không nên chỉ ghi "không dùng sai mục đích". Hãy chỉ rõ tình huống nào nằm ngoài phạm vi và vì sao.

### 4.3. Người dùng và người chịu ảnh hưởng

Người vận hành mô hình không nhất thiết là người chịu tác động từ dự đoán. Ví dụ, hệ thống xếp hạng hồ sơ có thể được dùng bởi nhân viên tuyển dụng nhưng ảnh hưởng tới ứng viên. Model card cần xác định cả hai nhóm và giải thích họ có thể chịu ảnh hưởng như thế nào.

Với các tác vụ có tác động cao, nêu rõ mô hình là công cụ hỗ trợ, điều kiện con người phải xem xét, cách khiếu nại/sửa kết quả nếu có và trách nhiệm của đơn vị triển khai. Không mô tả một bước human review như bảo đảm tuyệt đối nếu chưa có đánh giá về chất lượng và tải công việc của người xem xét.

## 5. Dữ liệu huấn luyện, validation và test

Một model card có giá trị phải mô tả dữ liệu đủ để người đọc đánh giá **tính đại diện và khả năng áp dụng**. Không nhất thiết công bố dữ liệu nhạy cảm hoặc bí mật, nhưng cần mô tả rõ trong phạm vi được phép.

### 5.1. Nguồn gốc và thành phần dữ liệu

Ghi:

- Nguồn dữ liệu và cách thu thập ở mức có thể công bố.
- Thời gian thu thập, địa lý, thiết bị, môi trường hoặc domain.
- Số lượng mẫu, số đối tượng/nhóm độc lập và cách định nghĩa một mẫu.
- Định dạng, chất lượng, độ dài, độ phân giải, số kênh hoặc schema.
- Cách gán nhãn, người gán nhãn, hướng dẫn và quy trình giải quyết bất đồng.
- Tỷ lệ lớp, missing data, duplicate, dữ liệu tổng hợp hoặc dữ liệu tăng cường.
- Quyền sử dụng, điều kiện truy cập, hạn chế riêng tư và thời hạn lưu trữ nếu liên quan.

### 5.2. Tách tập và chống rò rỉ

Model card phải nói rõ cách chia train/validation/test và **đơn vị độc lập** được dùng:

| Dữ liệu | Đơn vị chia thường cần cân nhắc | Rủi ro leakage |
|---|---|---|
| Ảnh | Bệnh nhân, đối tượng, phiên chụp, địa điểm hoặc thiết bị. | Ảnh gần trùng của cùng đối tượng nằm ở cả train và test. |
| Âm thanh | Người nói, bản ghi gốc, phiên thu hoặc thiết bị. | Nhiều đoạn cắt từ cùng file xuất hiện ở nhiều tập. |
| Văn bản | Người dùng, hội thoại, tài liệu gốc hoặc thời gian. | Đoạn trùng, template hoặc nội dung nối tiếp lọt sang test. |
| Chuỗi thời gian | Mốc thời gian và thực thể được dự báo. | Cửa sổ chồng lấn hoặc thống kê tương lai đi vào train. |
| Đồ thị | Graph, node, edge và protocol transductive/inductive. | Dùng cạnh hoặc đặc trưng test ngoài quy tắc của protocol. |

Stratified split có thể giữ tỷ lệ lớp, nhưng không thay thế group split/time split khi dữ liệu có phụ thuộc. Hãy ghi cả seed, số fold và quy tắc xử lý mẫu bị loại.

### 5.3. Chất lượng nhãn và bất định

Nêu cách nhãn được tạo ra, độ tin cậy và những vùng nhãn khó. Với tác vụ có thể có nhiều ý kiến chuyên gia, nên mô tả:

- Hướng dẫn gán nhãn và định nghĩa positive.
- Số người gán nhãn hoặc quy trình kiểm duyệt.
- Cách giải quyết bất đồng và nhãn không chắc chắn.
- Có nhãn thiếu, weak labels, pseudo-labels hay nhãn sinh tự động không.
- Metric đánh giá mô hình có bị giới hạn bởi chất lượng ground truth không.

Nếu một mẫu có nhiều nhãn hợp lệ hoặc có mức độ nghiêm trọng, không ép thành nhãn nhị phân mà không giải thích quy tắc chuyển đổi.

### 5.4. Dữ liệu tăng cường và dữ liệu tổng hợp

Ghi loại augmentation/synthetic data quan trọng, mục đích và giới hạn. Ví dụ: xoay ảnh, thêm nhiễu âm thanh, paraphrase văn bản, biến đổi chuỗi thời gian hoặc sinh đồ thị. Dữ liệu tăng cường không được làm rò rỉ thông tin từ validation/test vào train. Nếu dữ liệu tổng hợp được dùng để tăng cường lớp hiếm, cần đánh giá riêng xem nó có làm thay đổi phân phối hoặc tạo artifact dễ bị mô hình học thuộc không.

## 6. Điều kiện huấn luyện và tái lập

Kết quả đánh giá phụ thuộc không chỉ kiến trúc mà cả quy trình tạo checkpoint. Model card nên ghi các yếu tố đủ để tái hiện hoặc giải thích mô hình.

| Thành phần | Thông tin nên ghi |
|---|---|
| Kiến trúc | Backbone, số tầng, hidden dimension, attention heads, graph layers, số tham số. |
| Khởi tạo | Phương pháp initialization, pretrained weights và nguồn nếu có. |
| Objective | Loss, class weighting, masking, auxiliary losses, regularization. |
| Optimizer | SGD/AdamW/optimizer khác, learning rate, schedule, weight decay, gradient clipping. |
| Batch | Micro-batch/GPU, effective batch, gradient accumulation, sampling strategy. |
| Huấn luyện | Epoch/steps, early stopping, checkpoint selection rule. |
| Precision | FP32, FP16, BF16, AMP và loss scaling nếu có. |
| Phần cứng | GPU/CPU, số thiết bị, RAM/VRAM, framework và phiên bản CUDA nếu liên quan. |
| Tái lập | Seed, commit, config hash, checkpoint hash và các nguồn randomness được kiểm soát. |

Không cần đưa mọi hyperparameter vào phần mở đầu, nhưng nên liên kết tới cấu hình có version. Nếu không thể tái lập hoàn toàn do kernel không xác định hoặc dữ liệu thay đổi, ghi rõ giới hạn.

### 6.1. Chọn checkpoint

Ghi tiêu chí chọn checkpoint: validation AP cao nhất, loss thấp nhất, Recall tại FPR mục tiêu, epoch cố định hay một tiêu chí khác. Nêu validation nào được dùng và threshold có được chọn cùng lúc hay không. Nếu chọn checkpoint theo test, kết quả test không còn là đánh giá độc lập.

### 6.2. Phiên bản phần mềm và artifact

Nêu phiên bản framework, thư viện tiền xử lý, tokenizer/feature extractor, mã nguồn hoặc commit, checksum/ID của checkpoint và các file cấu hình quan trọng. Nếu model card được phát hành cùng artifact, nên có định danh để người dùng biết chính xác trọng số nào được đánh giá.

## 7. Điều kiện đánh giá: phải mô tả đủ để diễn giải kết quả

Một bảng metric thiếu điều kiện đánh giá thường gây hiểu lầm. Mỗi kết quả nên đi kèm:

- Tập đánh giá và phiên bản dữ liệu.
- Số mẫu, số lớp và prevalence hoặc phân bố target.
- Cách chia, đơn vị độc lập và thời gian.
- Quy trình preprocessing và postprocessing.
- Metric và cách tính.
- Threshold/top-K hoặc quy tắc quyết định nếu metric phụ thuộc threshold.
- Môi trường chạy, dtype/precision, phần cứng và batch inference.
- Số lần chạy/seed, khoảng tin cậy hoặc độ biến động.

### 7.1. Ranking metric và metric tại threshold

Với phân loại mất cân bằng, ROC-AUC/AP đánh giá xếp hạng qua nhiều threshold; Precision, Recall, FPR, Specificity và confusion matrix mô tả một threshold. Model card cần ghi riêng:

1. ROC-AUC và cách tạo score.
2. AP hoặc PR-AUC hình thang, ghi rõ cách tính.
3. Threshold được chọn ở đâu và theo tiêu chí nào.
4. TP, FP, FN, TN, Precision, Recall, FPR tại threshold đã khóa.
5. Prevalence của tập đánh giá và số cảnh báo trên quy mô vận hành.

Không chỉ ghi "AUC = 0,95". Hãy nói đó là ROC-AUC hay PR-AUC, test set có bao nhiêu positive và score được lấy từ lớp nào.

### 7.2. Metric theo loại tác vụ

| Tác vụ | Metric có thể phù hợp | Điều kiện cần ghi |
|---|---|---|
| Phân loại ảnh/văn bản | Accuracy, macro-F1, per-class recall, ROC-AUC, AP, calibration. | Class support, threshold, split và preprocessing. |
| Phát hiện/segmentation ảnh | mAP, IoU, Dice, sensitivity/specificity. | IoU threshold, confidence threshold, kích thước ảnh, cách ghép box/mask. |
| Nhận dạng âm thanh/tiếng nói | WER, CER, event F1, AP, latency. | Sample rate, độ dài, VAD, ngôn ngữ, điều kiện nhiễu. |
| Dự báo chuỗi thời gian | MAE, RMSE, MAPE/sMAPE khi thích hợp. | Horizon, đơn vị target, baseline, split thời gian và xử lý missing. |
| Đồ thị | Node/edge/graph accuracy, macro-F1, AP hoặc ranking metric. | Transductive/inductive, sampler, graph split và số graph/node. |
| Hồi quy | MAE, RMSE, \(R^2\), quantile loss. | Đơn vị, phân phối target, baseline và phân tích residual. |

Không chọn metric chỉ vì phổ biến. Ví dụ MAPE không phù hợp khi target bằng 0 hoặc gần 0; Accuracy không đủ cho lớp hiếm; WER cần được đọc cùng độ dài và phân bố ngôn ngữ.

### 7.3. Baseline và đối chứng

Nêu baseline đơn giản (dự đoán lớp phổ biến, mô hình tuyến tính, mô hình hiện tại hoặc heuristic), và nếu có thể, mô hình tham chiếu cùng protocol. Một kết quả tuyệt đối không cho biết mô hình có cải thiện so với cách làm đơn giản hay không.

### 7.4. Độ bất định

Nếu tập test nhỏ, lớp positive hiếm hoặc dữ liệu có nhóm phụ thuộc, một điểm metric có thể không ổn định. Ghi confidence interval, bootstrap unit, số seed/fold và phương pháp ước lượng. Với nhiều mẫu từ cùng bệnh nhân, bản ghi hoặc chuỗi, bootstrap từng dòng có thể đánh giá thấp bất định; nên lấy mẫu lại theo nhóm độc lập phù hợp.

## 8. Phân tích theo nhóm và tính đại diện

Metric tổng thể có thể che khuất một nhóm hoạt động kém. Nếu phù hợp và được phép, đánh giá theo các nhóm có ý nghĩa:

- Thiết bị, nguồn dữ liệu, địa điểm, thời gian hoặc điều kiện thu thập.
- Độ phân giải ảnh, độ dài audio, SNR, ngôn ngữ hoặc miền văn bản.
- Nhóm tuổi/nhân khẩu học chỉ khi có cơ sở, quyền sử dụng và quy trình bảo vệ dữ liệu phù hợp.
- Quy mô graph, degree, loại node/edge hoặc mức độ thưa của dữ liệu.
- Mức độ thiếu dữ liệu, chất lượng tín hiệu và tỷ lệ positive.

Với mỗi nhóm, ghi **support, prevalence, metric và khoảng bất định**. Không kết luận nhóm này tốt hơn nhóm kia chỉ từ chênh lệch nhỏ khi một nhóm có rất ít mẫu.

### 8.1. Tránh kết luận từ nhóm quá nhỏ

Ví dụ một nhóm có 5 positive và Recall là 100% chỉ cho biết cả 5 mẫu trong tập đó được phát hiện; khoảng bất định vẫn rộng. Cần nêu số lượng, không chỉ tỷ lệ. Nếu không đủ mẫu để đánh giá, ghi "chưa đủ dữ liệu để kết luận" và đề xuất thu thập thêm theo protocol phù hợp.

### 8.2. Fairness và các nhóm nhạy cảm

Nếu mô hình ảnh hưởng đến con người, cân nhắc đánh giá sai số giữa các nhóm liên quan, nhưng chỉ thu thập và sử dụng thuộc tính nhạy cảm khi có căn cứ, quyền hợp lệ và bảo vệ thích hợp. Các metric fairness có thể xung đột; không có một tỷ lệ duy nhất chứng minh hệ thống công bằng trong mọi ngữ cảnh. Model card nên ghi lựa chọn metric, lý do, giới hạn dữ liệu và quy trình xem xét.

Không suy diễn thuộc tính nhạy cảm từ ảnh, giọng nói hoặc văn bản chỉ để tạo bảng subgroup nếu không có cơ sở và quyền sử dụng phù hợp.

## 9. Robustness, calibration và failure modes

### 9.1. Robustness theo điều kiện đầu vào

Đánh giá xem mô hình thay đổi ra sao khi dữ liệu gặp điều kiện có thể xảy ra:

| Miền | Điều kiện có thể thử |
|---|---|
| Ảnh | Ánh sáng, blur, nén, che khuất, góc chụp, độ phân giải và thiết bị khác. |
| Âm thanh | Nhiễu nền, reverberation, microphone, sample rate, accent/ngôn ngữ và âm lượng. |
| Văn bản | Lỗi chính tả, từ mới, ngôn ngữ pha trộn, độ dài, nội dung ngoài miền và prompt injection nếu mô hình nhận prompt. |
| Chuỗi thời gian | Missing values, sensor drift, thay đổi mùa vụ, tần suất lấy mẫu và đứt đoạn. |
| Đồ thị | Node/edge mới, degree shift, graph size, cạnh thiếu hoặc nhiễu và thay đổi topology. |

Ghi điều kiện nào đã thử, cách tạo perturbation, mức độ, metric trước/sau và điều kiện chưa thử. Không dùng một phép nhiễu tổng hợp để tuyên bố robustness ngoài đời nói chung.

### 9.2. Calibration

Nếu đầu ra được dùng như xác suất, kiểm tra calibration bằng reliability diagram, Brier score hoặc log loss. Nêu phương pháp hiệu chỉnh (nếu có), tập dùng để fit calibrator và phiên bản calibrator. Không fit calibration trên test.

Nếu chỉ dùng score để xếp hạng, hãy ghi score không được đảm bảo là xác suất. Điều này tránh việc người dùng diễn giải score 0,8 thành "80% khả năng đúng" khi chưa có bằng chứng.

### 9.3. Failure modes đã biết

Ghi các trường hợp mô hình thường mắc lỗi hoặc chưa có bằng chứng:

- Đầu vào rỗng, hỏng, quá ngắn/dài hoặc sai định dạng.
- Dữ liệu ngoài phân phối hoặc domain mới.
- Nhãn mơ hồ, positive hiếm, trường hợp biên.
- Mẫu chất lượng thấp hoặc nhiều nguồn nhiễu.
- Nhóm có support thấp.
- Lớp chưa xuất hiện trong huấn luyện.
- Cấu trúc graph/chuỗi khác giả định của mô hình.

Phân biệt **failure mode đã quan sát** với **nguy cơ giả định cần kiểm tra**. Nêu hành động khi gặp: từ chối đầu vào, yêu cầu nhập lại, trả trạng thái không chắc chắn, chuyển chuyên gia hoặc không phát sinh quyết định tự động.

## 10. Giới hạn sử dụng và khuyến nghị vận hành

Model card cần biến giới hạn kỹ thuật thành hướng dẫn rõ ràng.

| Giới hạn | Tác động có thể | Khuyến nghị ghi trong card |
|---|---|---|
| Chỉ đánh giá trên một số thiết bị | Hiệu năng có thể giảm trên thiết bị khác. | Xác minh domain mới trước triển khai rộng. |
| Prevalence test khác môi trường thật | Precision và số cảnh báo có thể thay đổi. | Theo dõi prevalence và metric vận hành có nhãn. |
| Chưa có calibration | Score không thể diễn giải trực tiếp là xác suất. | Không dùng score như xác suất; hiệu chỉnh trên tập riêng nếu cần. |
| Nhóm hiếm có ít mẫu | Kết quả subgroup bất định. | Thu thập thêm và không đưa ra kết luận mạnh. |
| Chưa thử OOD/adversarial | Không có bằng chứng về khả năng chống điều kiện đó. | Giới hạn đầu vào và bổ sung kiểm thử trước khi dùng. |
| Latency/memory vượt giới hạn | Không phù hợp thiết bị hoặc SLA. | Benchmark trên môi trường đích và chọn cấu hình khác. |
| Nhãn có bất đồng | Metric phản ánh cả giới hạn ground truth. | Ghi quy trình nhãn và xem xét chuyên gia. |

### 10.1. Human oversight

Nếu dự đoán ảnh hưởng tới quyết định quan trọng, xác định:

- Khi nào cần người xem xét.
- Người xem xét thấy thông tin nào (score, bằng chứng, uncertainty, input gốc).
- Họ có quyền ghi đè, từ chối hoặc yêu cầu đánh giá lại không.
- Cách ghi nhận lý do và xử lý bất đồng.
- Thời gian phản hồi và tải công việc dự kiến.

Human review không tự động loại bỏ bias hoặc lỗi automation. Cần kiểm tra người dùng có xu hướng chấp nhận dự đoán máy móc hay có đủ thông tin/thời gian để đánh giá độc lập không.

### 10.2. Abstention và ngưỡng không chắc chắn

Một mô hình có thể có vùng score mà hệ thống không tự động quyết định, chuyển sang người đánh giá hoặc yêu cầu dữ liệu bổ sung. Nếu có cơ chế này, model card phải ghi:

- Quy tắc defer/abstain.
- Tỷ lệ mẫu được tự động xử lý và tỷ lệ chuyển người.
- Metric trên mẫu tự động xử lý.
- Chất lượng và thời gian xử lý của nhánh human review.
- Cách xử lý khi hệ thống không thể đưa ra score.

Không chỉ báo metric trên các mẫu mô hình tự tin mà bỏ qua tỷ lệ abstain; điều đó có thể làm kết quả có vẻ tốt hơn thực tế.

## 11. Triển khai, giám sát và điều kiện đánh giá lại

Model card không dừng ở thời điểm phát hành. Mô hình có thể suy giảm khi dữ liệu, thiết bị, quy trình hoặc hành vi người dùng thay đổi.

### 11.1. Monitoring

Các chỉ số vận hành nên cân nhắc:

- Tỷ lệ input hợp lệ, input bị từ chối và lỗi preprocessing.
- Phân phối score, tỷ lệ positive dự đoán, tỷ lệ abstain.
- Prevalence thực tế khi có nhãn đáng tin.
- Precision/Recall/FPR, metric theo nhóm và confusion matrix khi nhãn đã được xác minh.
- Drift của feature, embedding, score hoặc nguồn dữ liệu.
- Latency, throughput, timeout, RAM/VRAM và tỷ lệ lỗi dịch vụ.
- Tỷ lệ cảnh báo được con người ghi đè và lý do.

Không dùng drift score đơn lẻ để kết luận chất lượng giảm. Drift là tín hiệu cần điều tra; chỉ metric trên nhãn phù hợp mới trực tiếp phản ánh lỗi dự đoán, nhưng nhãn có thể đến chậm.

### 11.2. Trigger đánh giá lại

Ghi điều kiện cụ thể có thể kích hoạt đánh giá lại:

- Thay đổi camera, microphone, sensor, tokenizer hoặc nguồn dữ liệu.
- Prevalence thay đổi đáng kể hoặc score distribution dịch chuyển.
- Metric vận hành giảm dưới ngưỡng đã thống nhất.
- Xuất hiện nhóm dữ liệu mới hoặc tác vụ ngoài phạm vi ban đầu.
- Thay checkpoint, preprocessing, threshold hoặc phần mềm.
- Sự cố nghiêm trọng, tỷ lệ khiếu nại/ghi đè tăng hoặc phát hiện leakage.

Ngưỡng và cửa sổ theo dõi phải được định nghĩa theo tác vụ, không sao chép con số tùy ý giữa các dự án.

### 11.3. Rollback và quản lý phiên bản

Nêu người chịu trách nhiệm, cách chuyển về phiên bản đã xác minh, cách lưu log và checkpoint, cách thông báo người dùng bị ảnh hưởng và cách đánh giá lại trước khi phát hành lại. Nếu threshold được lưu ngoài model weights, version threshold cũng phải được quản lý cùng phiên bản model.

## 12. Bảo mật, quyền riêng tư và quản trị dữ liệu

Model card nên nêu các cân nhắc liên quan trực tiếp:

- Dữ liệu huấn luyện/đánh giá có thông tin cá nhân hoặc nội dung nhạy cảm không, và cách giảm thiểu/kiểm soát truy cập.
- Có lưu input, prediction, embedding hoặc log chứa dữ liệu nhạy cảm trong vận hành không.
- Ai có thể tải checkpoint, truy cập API hoặc thay đổi threshold.
- Rủi ro lộ thông tin qua đầu ra, membership inference, model extraction hoặc prompt injection (nếu phù hợp).
- Điều kiện cấp phép và giới hạn tái phân phối của dữ liệu, trọng số và thành phần bên thứ ba.
- Cơ chế xóa, lưu giữ, kiểm toán và phản hồi sự cố.

Không đưa dữ liệu cá nhân, khóa bí mật, token, URL nội bộ nhạy cảm hoặc thông tin nhận diện cá nhân vào model card công khai. Có thể liên kết tới tài liệu nội bộ có phân quyền, nhưng phần công khai vẫn phải mô tả giới hạn quan trọng ở mức không tiết lộ bí mật.

## 13. Mẫu model card có thể điền

Mẫu sau là cấu trúc thực hành. Thay các trường trong ngoặc vuông bằng thông tin đã xác minh; nếu chưa có bằng chứng, ghi **Chưa đánh giá** hoặc **Chưa xác minh** và nêu kế hoạch. Không để dấu chấm lửng trong bản phát hành cuối.

~~~yaml
model_card:
  model_name: "[Tên mô hình]"
  model_version: "[Phiên bản hoặc checkpoint ID]"
  card_version: "[Phiên bản tài liệu]"
  release_date: "[YYYY-MM-DD]"
  owner: "[Nhóm chịu trách nhiệm]"
  task: "[Tác vụ và nhãn mục tiêu]"

  model_details:
    architecture: "[Kiến trúc và cấu hình]"
    input: "[Kiểu, shape, đơn vị, preprocessing]"
    output: "[Logit/score/probability/prediction]"
    dependencies: "[Framework, tokenizer, extractor, calibrator]"
    artifact_reference: "[Commit/checksum/URI được phép công bố]"

  intended_use:
    users: "[Nhóm người dùng dự kiến]"
    use_cases: "[Tác vụ và môi trường được đánh giá]"
    out_of_scope: "[Trường hợp không được đánh giá hoặc không nên dùng]"
    decision_role: "[Hỗ trợ/xếp hạng/cảnh báo/tự động]"

  data:
    training_data: "[Nguồn, thời gian, số mẫu, nhãn]"
    validation_data: "[Nguồn, thời gian, số mẫu]"
    test_data: "[Nguồn, thời gian, số mẫu]"
    split_unit: "[Patient/recording/user/time/graph/other]"
    prevalence_or_target_distribution: "[Phân bố]"
    known_data_gaps: "[Nhóm thiếu đại diện, chất lượng, missing]"

  training:
    objective: "[Loss và reduction]"
    optimizer: "[Tên, learning rate, schedule, regularization]"
    batch_and_sampling: "[Micro-batch, effective batch, sampler]"
    precision_and_hardware: "[dtype, AMP, thiết bị]"
    checkpoint_selection: "[Quy tắc dùng validation]"
    reproducibility: "[Seed, commit, config hash]"

  evaluation:
    protocol: "[Split, preprocessing, postprocessing, thời điểm]"
    metrics: "[Định nghĩa metric và cách tính]"
    threshold_policy: "[Threshold chọn trên validation theo tiêu chí]"
    overall_results: "[Kết quả, support, confidence interval]"
    subgroup_results: "[Nhóm, support, metric, bất định]"
    calibration: "[Đã đo/chưa đo; phương pháp và tập]"
    robustness_tests: "[Điều kiện đã thử và kết quả]"
    baseline: "[Mô hình hoặc quy tắc đối chứng]"

  limitations:
    known_failure_modes: "[Lỗi đã quan sát]"
    untested_conditions: "[Điều kiện chưa đánh giá]"
    distribution_shift: "[Rủi ro khi đổi domain/prevalence]"
    operational_constraints: "[Latency, memory, throughput, capacity]"

  deployment:
    human_oversight: "[Vai trò, điều kiện chuyển người]"
    monitoring: "[Metric, nguồn nhãn, tần suất]"
    reevaluation_triggers: "[Điều kiện đánh giá lại]"
    rollback_plan: "[Phiên bản dự phòng và người chịu trách nhiệm]"

  governance:
    data_and_model_rights: "[Quyền sử dụng và giới hạn]"
    privacy_and_security: "[Kiểm soát và rủi ro]"
    contact: "[Đầu mối hỗ trợ]"
    change_log: "[Ngày, thay đổi, lý do]"
~~~

### 13.1. Hướng dẫn hoàn thiện từng trường

- **Model details:** dùng đúng checkpoint và pipeline; không chỉ ghi tên kiến trúc chung chung.
- **Intended use:** nêu tác vụ, người dùng, đầu vào và mức tự động hóa được phép.
- **Data:** ghi đơn vị split và support; không công bố thông tin nhạy cảm.
- **Training:** ghi cấu hình có ảnh hưởng tới khả năng tái lập.
- **Evaluation:** nêu metric, threshold, prevalence, nhóm và bất định.
- **Limitations:** phân biệt lỗi đã thấy với trường hợp chưa thử.
- **Deployment:** gắn metric giám sát với người chịu trách nhiệm và hành động.
- **Governance:** nêu quyền sử dụng, quyền truy cập và cách liên hệ khi phát hiện sự cố.

## 14. Ví dụ minh họa: model card cho bộ phát hiện âm thanh bất thường

Ví dụ này minh họa cách diễn đạt cho một hệ thống giả định. **Không có số liệu benchmark thực tế được cung cấp**, nên các trường kết quả được ghi là chưa đo. Đây là cách viết trung thực khi tài liệu đang ở giai đoạn trước đánh giá, không phải một card đã sẵn sàng phát hành.

### 14.1. Tóm tắt

| Trường | Nội dung minh họa |
|---|---|
| Tên | Audio Event Alert Model |
| Tác vụ | Xếp hạng đoạn âm thanh theo khả năng chứa sự kiện bất thường đã định nghĩa. |
| Đầu vào | Đoạn waveform hoặc đặc trưng log-Mel theo preprocessing được version hóa. |
| Đầu ra | Score liên tục cho lớp bất thường; threshold được cấu hình riêng. |
| Người dùng dự kiến | Nhân viên vận hành xem xét cảnh báo. |
| Vai trò | Hỗ trợ ưu tiên nghe lại; chưa được đánh giá để tự động kết luận sự cố. |

### 14.2. Dữ liệu và điều kiện đánh giá

- Train/validation/test phải được chia theo **bản ghi gốc** hoặc nhóm độc lập phù hợp để các đoạn cắt chồng lấn không rơi vào nhiều tập.
- Cần ghi sample rate, thiết bị, môi trường thu, ngôn ngữ/nguồn âm thanh, độ dài đoạn và cách xử lý im lặng.
- Cần báo số đoạn và số bản ghi độc lập, số positive/negative và prevalence.
- Threshold phải được chọn trên validation theo giới hạn số cảnh báo mà nhân viên có thể xử lý.
- Test chỉ dùng sau khi mô hình và chính sách threshold đã được khóa.

### 14.3. Kết quả và giới hạn

| Nội dung | Trạng thái trong ví dụ |
|---|---|
| ROC-AUC và AP | Chưa đo; cần score liên tục trên test độc lập. |
| Precision/Recall/FPR tại threshold | Chưa đo; threshold chưa được chọn trên validation. |
| Calibration | Chưa đánh giá; không diễn giải score như xác suất. |
| Nhiễu nền và thiết bị mới | Chưa đánh giá; cần test theo từng điều kiện. |
| Người nói/nguồn âm thanh ít đại diện | Chưa đủ bằng chứng; cần support và phân tích nhóm. |
| Latency và số cảnh báo/ngày | Chưa benchmark trên môi trường triển khai. |

### 14.4. Hướng dẫn sử dụng minh họa

1. Chỉ đưa vào đoạn âm thanh đáp ứng sample rate, định dạng và độ dài đã quy định.
2. Nếu preprocessing phát hiện file hỏng hoặc đoạn không hợp lệ, trả trạng thái lỗi thay vì score mặc định.
3. Dùng score để sắp xếp ưu tiên theo chính sách đã được xác minh.
4. Nhân viên nghe lại và xác nhận; ghi nhận lý do khi bỏ qua hoặc ghi đè cảnh báo.
5. Nếu gặp thiết bị/nguồn âm thanh mới, nhiễu ngoài phạm vi hoặc score bất thường, chuyển sang quy trình thủ công và ghi nhận để đánh giá lại.

Ví dụ cho thấy model card có thể ghi **điều kiện sử dụng cụ thể ngay cả khi chưa có metric**. Trước phát hành, nhóm phải hoàn tất đánh giá và thay trạng thái "chưa đo" bằng kết quả truy xuất được hoặc giới hạn công bố rõ ràng.

## 15. Quy trình tạo và duy trì model card

Một quy trình thực tế có thể gồm:

1. **Chốt đối tượng tài liệu:** model/checkpoint, pipeline và version cụ thể.
2. **Thu thập bằng chứng:** config train, data card, split manifest, logs, evaluation report, subgroup analysis và benchmark.
3. **Xác định người dùng và phạm vi:** intended use, out-of-scope, mức tự động hóa và người chịu ảnh hưởng.
4. **Tổng hợp điều kiện đánh giá:** dataset, sample counts, prevalence, metrics, threshold, hardware, precision và uncertainty.
5. **Viết limitations:** failure modes đã quan sát, điều kiện chưa thử, domain shift và operational constraints.
6. **Rà soát liên chức năng:** người phát triển, người phụ trách dữ liệu, người triển khai và bên vận hành xác nhận phần thuộc trách nhiệm của họ.
7. **Phát hành có version:** lưu model card cùng model ID/checkpoint ID, ngày và change log.
8. **Cập nhật khi thay đổi:** checkpoint, preprocessing, threshold, dữ liệu, môi trường hoặc sự cố mới đều có thể yêu cầu đánh giá lại.

### 15.1. Ai chịu trách nhiệm phần nào?

| Vai trò | Trách nhiệm đóng góp |
|---|---|
| ML/model engineer | Kiến trúc, checkpoint, training config, metric và failure modes kỹ thuật. |
| Data owner | Nguồn, quyền sử dụng, split, nhãn, chất lượng và giới hạn đại diện. |
| Evaluator/QA | Protocol, baseline, uncertainty, subgroup và kiểm tra độc lập. |
| Product/operations | Intended use, năng lực xử lý, SLA, human review và quy trình sự cố. |
| Security/privacy/legal khi phù hợp | Kiểm soát truy cập, quyền dữ liệu, bảo mật và nghĩa vụ liên quan. |
| Model owner | Phê duyệt phiên bản card, thay đổi và kế hoạch giám sát. |

Một người có thể kiêm nhiều vai trò ở dự án nhỏ, nhưng các phần thông tin vẫn cần được kiểm chứng bởi người chịu trách nhiệm tương ứng.

## 16. Lỗi thường gặp khi viết model card

| Lỗi | Vì sao gây hiểu nhầm | Cách sửa |
|---|---|---|
| Chỉ ghi Accuracy hoặc AUC | Không biết prevalence, threshold và chi phí FP/FN. | Báo support, confusion matrix, PR metric và metric vận hành. |
| Không nêu phiên bản checkpoint | Người đọc không biết kết quả thuộc trọng số nào. | Ghi model version, checkpoint hash và pipeline version. |
| Dùng test để chọn threshold | Test không còn độc lập. | Chọn threshold trên validation/calibration split rồi khóa trước test. |
| Ghi "đã kiểm tra công bằng" nhưng không có số liệu | Không biết nhóm nào, metric nào và support bao nhiêu. | Nêu nhóm, metric, số mẫu, CI và giới hạn. |
| Ghi "robust với nhiễu" chung chung | Không biết loại nhiễu, mức độ và protocol. | Liệt kê perturbation đã thử và kết quả theo điều kiện. |
| Không ghi trường hợp chưa đánh giá | Người dùng có thể hiểu nhầm là đã được kiểm tra. | Ghi rõ untested conditions và hạn chế sử dụng. |
| Coi score là xác suất | Có thể dẫn tới quyết định sai nếu chưa calibration. | Định nghĩa score và báo kết quả calibration hoặc nói chưa có. |
| Chỉ mô tả backbone | Bỏ qua preprocessing, threshold và postprocessing. | Mô tả pipeline từ input đến quyết định. |
| Không ghi đơn vị split | Có thể tồn tại leakage giữa các mẫu tương quan. | Ghi group/time/graph split và đơn vị độc lập. |
| Model card không được cập nhật | Tài liệu lệch với mô hình triển khai. | Version hóa card và gắn change log với release. |
| Dùng ngôn ngữ quảng cáo | Che khuất giới hạn và làm người dùng quá tin cậy. | Viết trung tính, gắn từng nhận định với bằng chứng. |

## 17. Bài tập tự kiểm tra

### Bài 1 — Phân biệt model card và experiment report

Một nhóm có notebook ghi 30 lần chạy, bảng hyperparameter, loss theo epoch và ROC-AUC trên test.

1. Thông tin nào nên được tổng hợp vào model card?
2. Thông tin nào nên giữ trong experiment report?
3. Vì sao model card vẫn phải ghi dataset, split và threshold dù notebook đã có?

### Bài 2 — Viết intended use và out-of-scope

Một mô hình phân loại ảnh sản phẩm trên dây chuyền, được đánh giá trên ảnh RGB từ hai camera cố định, ánh sáng ổn định, sản phẩm nằm gần chính giữa ảnh.

1. Viết hai câu intended use cụ thể.
2. Nêu ít nhất bốn trường hợp out-of-scope cần ghi.
3. Ai là người dùng và ai chịu ảnh hưởng từ dự đoán?

### Bài 3 — Kiểm tra tính đầy đủ của kết quả

Một model card chỉ ghi: "Test accuracy 98,7%, ROC-AUC 0,96". Hãy liệt kê ít nhất tám thông tin còn thiếu để diễn giải và tái lập kết quả. Có thể gồm support, prevalence, score, threshold, split, confidence interval, metric theo nhóm và điều kiện phần cứng.

### Bài 4 — Nhận diện leakage

Một hệ thống âm thanh cắt mỗi bản ghi 10 phút thành 100 đoạn. Nhóm chia ngẫu nhiên các đoạn vào train và test.

1. Vì sao kết quả có thể lạc quan?
2. Đơn vị split nào phù hợp hơn?
3. Model card cần ghi chi tiết nào về split và số mẫu độc lập?

### Bài 5 — Diễn giải giới hạn của score

Mô hình trả score 0,85 cho một mẫu. Chưa có calibration study.

1. Có thể viết "mô hình có 85% xác suất đúng" không?
2. Nên mô tả score thế nào?
3. Nếu muốn dùng score làm xác suất, cần đánh giá và hiệu chỉnh trên dữ liệu nào?

### Bài 6 — Phân tích subgroup

Hai nhóm có kết quả:

| Nhóm | Positive | Recall |
|---|---:|---:|
| A | 500 | 92% |
| B | 8 | 100% |

1. Có thể kết luận mô hình tốt hơn trên nhóm B không?
2. Cần bổ sung thông tin gì?
3. Nên ghi thế nào trong model card?

### Bài 7 — Monitoring và trigger đánh giá lại

Một mô hình dự báo nhu cầu điện được triển khai trên dữ liệu cảm biến. Sau 3 tháng, thiết bị được thay và phân phối đầu vào thay đổi.

1. Nêu ít nhất bốn tín hiệu cần giám sát.
2. Phân biệt drift đầu vào với suy giảm metric có nhãn.
3. Đề xuất trigger đánh giá lại và rollback.

### Bài 8 — Hoàn thiện một model card

Chọn một mô hình trong các miền ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị mà bạn đã biết. Dùng mẫu ở mục 13 và:

1. Điền identity, intended use, input/output và pipeline.
2. Mô tả nguồn dữ liệu và cách split.
3. Chọn metric phù hợp và ghi điều kiện đánh giá.
4. Viết ít nhất ba limitations và ba điều kiện chưa đánh giá.
5. Xác định người chịu trách nhiệm monitoring và trigger đánh giá lại.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Model card tổng hợp model/version, mục đích, dữ liệu và protocol, metric chính, threshold, giới hạn và khuyến nghị sử dụng. Experiment report giữ chi tiết từng run, giả thuyết, hyperparameter sweep và learning curves. Card vẫn cần tóm tắt split/threshold để người đọc hiểu đúng con số mà không phải mở notebook.

**Bài 2.** Intended use có thể là hỗ trợ phát hiện lỗi sản phẩm trên dây chuyền sử dụng đúng hai camera và điều kiện ánh sáng đã đánh giá. Out-of-scope gồm camera khác, ánh sáng thay đổi mạnh, sản phẩm lệch khỏi vùng ảnh, ảnh mờ/che khuất hoặc loại sản phẩm chưa có trong train/test. Người dùng là nhân viên vận hành; người chịu ảnh hưởng có thể là bộ phận kiểm tra/chất lượng và khách hàng nhận sản phẩm.

**Bài 3.** Cần model/checkpoint version, test dataset/version, số mẫu và positive/negative, prevalence, đơn vị split, preprocessing, lớp positive, cách tạo score, threshold, confusion matrix, CI/seed, subgroup, phần cứng/dtype và baseline. Không phải mọi mục đều bắt buộc trong mọi dự án, nhưng card phải đủ để diễn giải kết quả.

**Bài 4.** Các đoạn từ cùng bản ghi có âm nền, người nói và thiết bị chung, nên mô hình có thể nhận ra đặc trưng bản ghi thay vì sự kiện. Split theo bản ghi gốc hoặc người nói/thiết bị tùy mục tiêu tổng quát hóa. Ghi số bản ghi độc lập và số đoạn ở từng split.

**Bài 5.** Không thể khẳng định 85% xác suất đúng. Mô tả đó là score liên tục hoặc score sau một phép biến đổi cụ thể, chưa được calibration. Nếu cần xác suất, dùng calibration split độc lập hoặc validation riêng, kiểm tra reliability/Brier/log loss, rồi đánh giá cuối trên test chưa dùng để fit calibrator.

**Bài 6.** Không thể kết luận B tốt hơn chỉ vì Recall 100% trên 8 positive; bất định rất lớn. Cần CI, support tổng, số nhóm độc lập, Precision/FPR và metric khác. Card nên ghi B có 8 positive, Recall quan sát 100% nhưng chưa đủ bằng chứng để kết luận hiệu năng ổn định.

**Bài 7.** Theo dõi feature/score drift, tỷ lệ input lỗi/missing, prevalence, MAE/RMSE khi có nhãn, latency và tỷ lệ cảnh báo. Drift đầu vào chỉ báo phân phối thay đổi; suy giảm metric có nhãn cho thấy chất lượng dự đoán thay đổi. Thay thiết bị là trigger kiểm tra preprocessing và đánh giá trên giai đoạn mới; rollback về phiên bản đã xác minh nếu metric vượt ngưỡng cảnh báo.

**Bài 8.** Một card tốt phải có thông tin truy vết được; nếu thiếu metric, ghi chưa đánh giá thay vì tự tạo số liệu. Mỗi limitation cần gắn với điều kiện hoặc bằng chứng, và mỗi trigger cần gắn người chịu trách nhiệm/hành động.

</details>

## 18. Checklist trước khi phát hành model card

- [ ] Card gắn với đúng model version, checkpoint và pipeline.
- [ ] Tên, tác vụ, kiến trúc, input/output và các thành phần phụ được mô tả rõ.
- [ ] Intended use, nhóm người dùng, người chịu ảnh hưởng và out-of-scope được nêu cụ thể.
- [ ] Nguồn dữ liệu, nhãn, support, prevalence và đơn vị split được mô tả ở mức phù hợp.
- [ ] Protocol đánh giá, preprocessing, threshold, metric và phần cứng có thể hiểu/tái lập.
- [ ] Kết quả tổng thể đi kèm support, baseline và độ bất định khi phù hợp.
- [ ] Có phân tích nhóm; nhóm ít mẫu được ghi rõ giới hạn kết luận.
- [ ] Calibration, robustness và failure modes được phân biệt giữa đã đo và chưa đánh giá.
- [ ] Score, probability, prediction và abstention được định nghĩa đúng.
- [ ] Có hướng dẫn human oversight, monitoring, trigger đánh giá lại và rollback.
- [ ] Quyền dữ liệu, quyền mô hình, bảo mật và quyền riêng tư được xem xét.
- [ ] Không có số liệu phỏng đoán, câu quảng cáo hoặc tuyên bố vượt quá bằng chứng.
- [ ] Card có ngày, phiên bản, người chịu trách nhiệm và change log.

**Kết luận:** Model card là bản mô tả có cấu trúc về **mô hình nào, dùng cho ai, được đánh giá trong điều kiện nào và còn giới hạn gì**. Một card đáng tin không chỉ đưa ra metric đẹp; nó cho biết số mẫu, prevalence, split, threshold, cách tạo score, nhóm chưa đủ đại diện, điều kiện chưa thử và hành động khi mô hình không phù hợp. Khi được version hóa cùng checkpoint và cập nhật theo giám sát triển khai, model card giúp kết quả nghiên cứu có thể được diễn giải, kiểm tra và sử dụng có trách nhiệm hơn trong các bài toán ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
