# Chuyển câu hỏi nghiên cứu thành giả thuyết và phép so sánh

Trong module **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Để biết một thay đổi có thực sự cải thiện mô hình hay không, ta cần bắt đầu bằng **câu hỏi nghiên cứu rõ ràng**, chuyển nó thành **giả thuyết có thể kiểm tra**, rồi thiết kế **phép so sánh có kiểm soát**.

Một thí nghiệm tốt không chỉ là chạy hai mô hình và xem con số nào lớn hơn. Ta phải xác định chính xác điều muốn ước lượng, đơn vị dữ liệu độc lập, baseline phù hợp, metric chính, ngân sách huấn luyện, cách chia dữ liệu, nguồn ngẫu nhiên và quy tắc lựa chọn mô hình. Nếu các yếu tố này thay đổi đồng thời, kết quả có thể không trả lời được câu hỏi ban đầu.

Bài học thuộc chương **Thiết kế thực nghiệm** trình bày một quy trình từ câu hỏi nghiên cứu đến báo cáo kết quả, dùng ví dụ deep learning xuyên suốt và một khung mã PyTorch để quản lý các lần chạy. Trọng tâm là tạo ra bằng chứng **có thể diễn giải, tái lập và đủ sức phân biệt hiệu ứng thực với biến thiên ngẫu nhiên**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt chủ đề nghiên cứu, câu hỏi nghiên cứu, giả thuyết, mục tiêu đo lường và kết luận.
2. Chuyển một câu hỏi rộng thành một giả thuyết cụ thể, có thể bác bỏ hoặc không được dữ liệu ủng hộ.
3. Xác định **estimand** (đại lượng cần ước lượng), đơn vị phân tích, population, điều kiện so sánh và khoảng thời gian áp dụng.
4. Chọn baseline, đối chứng và ablation phù hợp với câu hỏi; tránh thay đổi nhiều yếu tố khiến kết quả không thể quy nguyên nhân.
5. Thiết kế cách chia train/validation/test phù hợp với dữ liệu có nhóm, thời gian, phiên ghi nhận hoặc cấu trúc đồ thị.
6. Chọn metric chính và metric phụ theo chi phí sai lầm, đồng thời định trước cách tổng hợp và xử lý trường hợp thiếu lớp.
7. Kiểm soát seed, ngân sách tính toán, số bước cập nhật, tuning và quy trình checkpoint để phép so sánh công bằng.
8. Đọc kết quả qua effect size, khoảng tin cậy, biến thiên giữa seed và ý nghĩa thực tế; tránh kết luận chỉ từ một lần chạy.
9. Nhận diện các nguồn sai lệch như data leakage, multiple comparisons, test-set overfitting và p-hacking.
10. Viết protocol và báo cáo thí nghiệm đủ chi tiết để người khác có thể kiểm tra hoặc tái lập.

## 2. Từ chủ đề đến câu hỏi nghiên cứu

### 2.1. Bốn cấp độ cần phân biệt

| Cấp độ | Ý nghĩa | Ví dụ trong AI_DEEP_LEARNING |
|---|---|---|
| Chủ đề | Miền quan tâm rộng | Tăng cường dữ liệu cho phân loại ảnh |
| Câu hỏi nghiên cứu | Điều cụ thể cần biết | Mixup có cải thiện macro-F1 trên tập ảnh mất cân bằng so với baseline augmentation hiện tại không? |
| Giả thuyết | Dự đoán có thể kiểm tra | Với cùng dữ liệu và ngân sách, Mixup làm macro-F1 validation tăng so với baseline |
| Kết luận | Điều dữ liệu thực nghiệm hỗ trợ | Trong điều kiện đã thử, mức chênh lệch ước lượng là ..., khoảng tin cậy là ... |

“Mixup có tốt không?” là câu hỏi quá rộng. Kết quả phụ thuộc dataset, kiến trúc, mức mất cân bằng, cách chọn cặp, hệ số Beta, loss, ngân sách huấn luyện và metric. Một câu hỏi có thể kiểm tra cần nêu **phương pháp nào, so với phương pháp nào, trên dữ liệu nào, theo metric nào và trong điều kiện nào**.

### 2.2. Khung câu hỏi có cấu trúc

Có thể dùng mẫu:

> Trên **[population/dataset và giao thức chia dữ liệu]**, khi **[can thiệp hoặc yếu tố thay đổi]** được áp dụng cho **[mô hình/nhóm đối tượng]**, so với **[baseline/đối chứng]**, kết quả **[metric chính]** thay đổi bao nhiêu trong **[ngân sách hoặc khoảng thời gian]**, khi giữ cố định **[các yếu tố quan trọng]**?

Ví dụ:

> Trên tập ảnh phân loại có chia theo đối tượng để tránh ảnh gần trùng lặp giữa các tập, khi huấn luyện cùng một CNN với Mixup, macro-F1 trên validation thay đổi thế nào so với augmentation cơ bản, nếu giữ cố định kiến trúc, split, số bước cập nhật và ngân sách tuning?

Câu hỏi này xác định được phép so sánh, metric và các yếu tố cần kiểm soát. Nó cũng không giả định trước Mixup chắc chắn tốt hơn.

### 2.3. Dùng PICO/PECO như một khung kiểm tra

Trong thực nghiệm mô hình, có thể điều chỉnh khung PICO (Population, Intervention, Comparator, Outcome) hoặc PECO:

- **Population:** dữ liệu, thực thể hoặc tình huống mà ta muốn kết luận.
- **Intervention/Exposure:** thay đổi được nghiên cứu, ví dụ thêm momentum, thay loss, dùng Mixup.
- **Comparator:** baseline hoặc phương pháp đối chứng.
- **Outcome:** metric chính và các chỉ số an toàn/phụ.
- **Context:** điều kiện triển khai, phần cứng, ngân sách, thời gian, giao thức đánh giá.

Khung này không thay thế mô tả kỹ thuật. Nó giúp phát hiện câu hỏi thiếu nhóm so sánh, metric hoặc population trước khi viết mã.

## 3. Chuyển câu hỏi thành giả thuyết kiểm tra được

### 3.1. Giả thuyết định hướng và giả thuyết thống kê

Giả thuyết nghiên cứu là phát biểu về hiệu ứng mà ta mong đợi. Ví dụ:

- **Hướng nghiên cứu:** thêm momentum có thể giảm số bước cần để đạt một ngưỡng validation loss.
- **Giả thuyết thống kê:** chênh lệch trung bình macro-F1 giữa hai cấu hình trên các lần chạy được ghép cặp có kỳ vọng khác 0.

Trong một kiểm định thống kê, ta thường xác định:

\[
H_0:\Delta=0,\qquad H_1:\Delta\ne0,
\]

trong đó `\Delta` là hiệu ứng cần ước lượng, chẳng hạn `F1_{\mathrm{Mixup}}-F1_{\mathrm{Baseline}}`. Nếu câu hỏi có hướng định trước, có thể đặt `H_1:\Delta>0`, nhưng chỉ nên dùng kiểm định một phía khi hướng và lý do đã được xác định **trước khi xem kết quả**.

Không bác bỏ `H_0` không chứng minh hai phương pháp tương đương. Kết quả có thể do hiệu ứng nhỏ, dữ liệu ít, độ biến thiên lớn hoặc thiết kế thiếu power. Nếu mục tiêu là chứng minh không thua kém hoặc tương đương trong một biên thực tế, cần định nghĩa **non-inferiority/equivalence margin** và thiết kế kiểm định tương ứng.

### 3.2. Một giả thuyết tốt phải có thể sai

Ví dụ chưa đủ cụ thể:

> Transformer tốt hơn CNN.

Ví dụ có thể kiểm tra:

> Trên tập dữ liệu ảnh có cấu trúc và quy mô đã xác định, với cùng giao thức chia tập và ngân sách tính toán được quy định, mô hình Transformer đạt macro-F1 validation cao hơn CNN ít nhất `\delta` điểm phần trăm trung bình qua các seed ghép cặp.

`\delta` là **mức cải thiện tối thiểu có ý nghĩa thực tiễn**. Nó không nên được chọn sau khi nhìn thấy kết quả để làm cho giả thuyết “đạt”. Nếu chưa biết `\delta`, cần nêu cách xác định dựa trên yêu cầu ứng dụng hoặc kinh nghiệm vận hành.

### 3.3. Phân biệt câu hỏi xác nhận và khám phá

- **Confirmatory (xác nhận):** giả thuyết, metric chính, phép so sánh và quy tắc phân tích được xác định trước. Kết quả được diễn giải theo protocol đã đặt.
- **Exploratory (khám phá):** tìm hiểu pattern, thử kiến trúc, loss hoặc feature mới. Kết quả giúp hình thành giả thuyết tiếp theo nhưng có nguy cơ chọn lọc theo dữ liệu lớn hơn.

Khám phá không phải hoạt động kém giá trị. Vấn đề là **không trình bày phát hiện sau khi thử rất nhiều phương án như thể đó là giả thuyết đã được xác nhận từ đầu**. Nếu điều chỉnh protocol sau khi thấy dữ liệu, hãy ghi rõ thay đổi và xem phân tích đó là khám phá hoặc xác nhận trên một tập dữ liệu độc lập mới.

## 4. Xác định estimand và đơn vị phân tích

### 4.1. Estimand là gì?

**Estimand** là đại lượng chính xác mà thí nghiệm muốn ước lượng. Ví dụ “mô hình tốt hơn” chưa phải estimand. Một định nghĩa rõ có thể là:

\[
\Delta =
\mathbb E_{s\sim\mathcal S}
\left[
M(\text{phương pháp A},s)
-
M(\text{baseline},s)
\right],
\]

trong đó `s` đại diện seed hoặc lần chạy theo protocol, `M` là metric được định nghĩa trên validation/test. Nếu dùng cùng seed/split cho hai nhánh, ta có thể ước lượng chênh lệch theo cặp:

\[
d_s=M(A,s)-M(B,s),\qquad
\hat\Delta=\frac1K\sum_{s=1}^{K}d_s.
\]

Đây là estimand trung bình qua **các seed được định nghĩa trong protocol**, không tự động là hiệu ứng trên mọi dataset, phần cứng hay môi trường triển khai.

Có nhiều estimand khác nhau:

- Chênh lệch metric tại **cùng số bước cập nhật**.
- Chênh lệch metric tại **cùng thời gian tính toán**.
- Chênh lệch metric sau **ngân sách tuning ngang nhau**.
- Số bước hoặc thời gian để đạt một **ngưỡng chất lượng**.
- Chênh lệch hiệu năng trên các **nhóm đối tượng độc lập**.
- Chênh lệch chi phí suy luận ở cùng mức chất lượng.

Không thể dùng một estimand để trả lời tất cả câu hỏi. Một optimizer có thể đạt metric tốt hơn tại 10.000 bước nhưng chậm hơn theo giờ; một kiến trúc có thể cho accuracy cao hơn nhưng tiêu thụ bộ nhớ gấp nhiều lần.

### 4.2. Đơn vị phân tích và đơn vị lấy mẫu

Đơn vị phân tích là đối tượng mà phép đo/ước lượng được tính. Nó có thể là:

- Ảnh, clip âm thanh, câu văn bản, cửa sổ chuỗi thời gian.
- Người dùng, bệnh nhân, thiết bị, phiên ghi âm, cảnh quay.
- Đồ thị, nút, cạnh hoặc truy vấn.
- Một lần chạy huấn luyện (seed/run).

Các đơn vị này không luôn độc lập. Ví dụ 100 ảnh từ một bệnh nhân không tương đương 100 bệnh nhân độc lập. Nếu chia ngẫu nhiên ảnh, cùng bệnh nhân có thể xuất hiện ở train và test; mô hình có thể nhận ra dấu hiệu riêng của bệnh nhân và tạo kết quả lạc quan.

**Nguyên tắc:** xác định trước đơn vị mà ta muốn tổng quát hóa tới, rồi chia dữ liệu và tính bất định theo đơn vị đó. Với dữ liệu nhiều cửa sổ từ một thiết bị, nếu triển khai trên thiết bị mới, đơn vị độc lập có thể là thiết bị chứ không phải cửa sổ.

### 4.3. Population và phạm vi kết luận

Một kết luận nên nói rõ nó áp dụng cho:

- Một benchmark cố định hay một tập dữ liệu lấy mẫu từ population rộng hơn?
- Một miền thiết bị/ngôn ngữ/bệnh viện hay nhiều miền?
- Một giai đoạn thời gian hay dữ liệu tương lai?
- Một cấu hình phần cứng và framework hay nhiều môi trường?

Một lần chia train/test ngẫu nhiên trên một benchmark không đủ để kết luận mô hình tốt hơn trong mọi miền triển khai. Muốn đánh giá domain generalization, cần thiết kế split theo miền, thiết bị, thời gian hoặc nguồn dữ liệu phù hợp.

## 5. Chọn baseline, đối chứng và ablation

### 5.1. Baseline phải trả lời đúng câu hỏi

Baseline là phương án tham chiếu. Một baseline hữu ích nên:

1. Là phương pháp có ý nghĩa và có thể triển khai đúng.
2. Có cùng dữ liệu đầu vào và giao thức đánh giá.
3. Được huấn luyện/tuning với ngân sách được công bố.
4. Không cố tình yếu đi để tạo lợi thế cho phương pháp mới.
5. Có kết quả đủ rõ để người đọc hiểu điểm xuất phát.

Ví dụ khi nghiên cứu Mixup:

- **Baseline chính:** cùng CNN, cùng augmentation cơ bản, không Mixup/CutMix.
- **Phương pháp thử:** CNN + Mixup.
- **Đối chứng bổ sung:** CNN + CutMix nếu câu hỏi so sánh hai kỹ thuật.
- **Baseline đơn giản:** mô hình tuyến tính hoặc CNN nhỏ để kiểm tra pipeline/dữ liệu có học được tín hiệu cơ bản.

Nếu phương pháp mới sử dụng kiến trúc lớn hơn, nhiều bước hơn hoặc pretrained weights trong khi baseline không có, kết quả không thể quy riêng cho kỹ thuật augmentation.

### 5.2. Ablation study

Ablation tắt/bật từng thành phần để xác định đóng góp. Ví dụ mô hình có:

- Backbone CNN.
- Attention block.
- Mixup.
- Label smoothing.
- Auxiliary loss.

Một thiết kế ablation có thể là:

| Cấu hình | Attention | Mixup | Auxiliary loss | Mục tiêu |
|---|---:|---:|---:|---|
| A — Baseline | Không | Không | Không | Mốc tham chiếu |
| B | Có | Không | Không | Đóng góp attention |
| C | Không | Có | Không | Đóng góp Mixup |
| D | Có | Có | Không | Tương tác attention–Mixup |
| E | Có | Có | Có | Đóng góp thêm auxiliary loss |

Thiết kế này không phải lúc nào cũng đủ để ước lượng mọi tương tác. Nếu cần biết hai yếu tố có **tương tác** hay không, cần thiết kế factorial hoặc mô hình phân tích có chứa hạng tương tác. So sánh A với E chỉ cho biết hiệu ứng của cả gói thay đổi, không tách riêng thành phần.

### 5.3. Factorial design và tương tác

Với hai yếu tố nhị phân A/B, ví dụ optimizer momentum (tắt/bật) và augmentation (tắt/bật), thiết kế 2×2:

| Nhóm | Momentum | Augmentation |
|---|---|---|
| 00 | Tắt | Tắt |
| 10 | Bật | Tắt |
| 01 | Tắt | Bật |
| 11 | Bật | Bật |

Tương tác có thể được biểu diễn bằng:

\[
I=(M_{11}-M_{01})-(M_{10}-M_{00}).
\]

Nếu `I` khác 0 đáng kể, hiệu ứng momentum phụ thuộc việc có augmentation hay không (theo metric và thang đo đã định). Thiết kế factorial hữu ích khi câu hỏi thực sự liên quan nhiều yếu tố; nếu chỉ cần kiểm tra một yếu tố, thiết kế đơn giản thường tiết kiệm dữ liệu và dễ diễn giải hơn.

## 6. Xác định biến, yếu tố kiểm soát và nhiễu

### 6.1. Bốn nhóm biến

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| Biến độc lập/can thiệp | Yếu tố được thay đổi có chủ đích | Optimizer, kiến trúc, loss, augmentation |
| Biến phụ thuộc/kết quả | Đại lượng được đo | Macro-F1, MAE, mIoU, latency |
| Biến kiểm soát | Yếu tố giữ ổn định hoặc được cân bằng | Split, preprocessing, số bước, batch size |
| Biến nhiễu/đồng biến | Yếu tố có thể ảnh hưởng kết quả nhưng không phải mục tiêu chính | Seed, thứ tự batch, phiên bản CUDA, phần cứng, nguồn dữ liệu |

Không phải mọi yếu tố đều phải cố định tuyệt đối. Một số yếu tố cần được **thiết kế để cân bằng hoặc đo lường**. Ví dụ seed có thể thay đổi để ước lượng độ biến thiên; ta dùng cùng danh sách seed cho hai phương pháp để tạo so sánh ghép cặp.

### 6.2. Kiểm soát không đồng nghĩa với làm mọi thứ giống nhau

Khi so sánh hai optimizer, giữ kiến trúc và dữ liệu giống nhau là hợp lý. Nhưng nếu mục tiêu là “optimizer nào đạt hiệu năng tốt nhất sau tuning”, ép cùng một learning rate có thể không công bằng vì hai optimizer có vùng hyperparameter tốt khác nhau.

Vì vậy phải xác định câu hỏi:

- **Ablation cơ chế:** cùng learning rate để xem việc bật momentum thay đổi quỹ đạo thế nào.
- **So sánh hiệu năng sau tuning:** mỗi optimizer được tuning trong cùng ngân sách tìm kiếm và chọn bằng validation.
- **So sánh hiệu suất triển khai:** cùng giới hạn thời gian, bộ nhớ hoặc năng lượng; metric được đo trong điều kiện triển khai đã định.

Không có một giao thức duy nhất trả lời tất cả ba câu hỏi.

## 7. Chia dữ liệu và phòng tránh data leakage

### 7.1. Vai trò của train, validation và test

| Tập | Dùng để làm gì? | Có được dùng để cập nhật gradient? |
|---|---|---|
| Train | Học tham số, fit preprocessing, augmentation | Có |
| Validation | Chọn checkpoint, kiến trúc, hyperparameter, threshold | Không dùng trực tiếp để cập nhật tham số trong pipeline chuẩn |
| Test | Ước lượng hiệu năng cuối trên dữ liệu chưa dùng quyết định | Không |

Validation có thể được xem nhiều lần để điều chỉnh thiết kế. Vì vậy nếu thử quá nhiều cấu hình trên cùng validation, ta có thể **overfit vào validation**. Test độc lập giúp đánh giá lại phương án đã chốt, nhưng nếu xem test rồi sửa phương pháp nhiều lần, test cũng dần trở thành validation.

### 7.2. Chia theo cấu trúc dữ liệu

| Loại dữ liệu | Rủi ro nếu chia ngẫu nhiên từng mẫu | Cách chia nên cân nhắc |
|---|---|---|
| Ảnh y tế | Nhiều ảnh/cắt lớp từ cùng bệnh nhân ở cả hai tập | Group split theo bệnh nhân |
| Âm thanh | Các đoạn cùng phiên/người nói trùng giữa train/test | Group split theo người nói/phiên/thiết bị |
| Văn bản | Bản sao, tài liệu cùng tác giả hoặc chủ đề xuất hiện ở hai tập | Deduplication và split theo nguồn/nhóm khi phù hợp |
| Chuỗi thời gian | Cửa sổ trượt chồng lấn hoặc dùng dữ liệu tương lai | Temporal split, embargo/gap nếu cần |
| Đồ thị | Cạnh/nút test bị lộ qua message passing hoặc feature | Chọn protocol transductive/inductive và mask đúng |
| Video | Frame gần nhau từ cùng clip ở cả train/test | Split theo video/scene/subject |

Với chuỗi thời gian, mọi preprocessing có dùng thống kê toàn chuỗi như mean, standard deviation hoặc imputation phải được fit trong train hoặc theo cửa sổ quá khứ hợp lệ. Với dữ liệu đồ thị, phải xác định rõ **transductive** (có thể biết cấu trúc các nút test nhưng không dùng nhãn) hay **inductive** (đánh giá trên nút/đồ thị mới). Hai giao thức trả lời câu hỏi khác nhau.

### 7.3. Leakage từ preprocessing và augmentation

Các nguồn leakage phổ biến:

- Fit scaler, tokenizer vocabulary, PCA hoặc feature selection trên toàn bộ dữ liệu trước khi chia.
- Dùng nhãn validation/test để chọn ngưỡng, class weight hoặc sampling strategy.
- Tạo bản augmentation rồi chia bản gốc và bản biến đổi sang hai tập khác nhau.
- Chọn checkpoint bằng test loss.
- Dùng đặc trưng được tạo từ tương lai cho dự báo thời gian.
- Dùng cạnh hoặc thông tin hàng xóm test ngoài giao thức cho phép trong GNN.

Cách an toàn: chia theo đơn vị độc lập trước, fit preprocessing trên train, áp dụng cùng transform xác định lên validation/test, và chỉ tạo augmentation ngẫu nhiên trong train.

## 8. Chọn metric chính và tiêu chí thành công

### 8.1. Metric phải phản ánh mục tiêu sử dụng

| Nhiệm vụ | Metric thường dùng | Câu hỏi cần nêu rõ |
|---|---|---|
| Phân loại cân bằng | Accuracy, macro-F1, CE | Chi phí hai loại lỗi có ngang nhau không? |
| Phân loại mất cân bằng | Macro-F1, per-class recall, PR-AUC/AP | Lớp hiếm quan trọng đến đâu? |
| Hồi quy | MAE, RMSE, R² | Phạt lỗi lớn thế nào, đơn vị là gì? |
| Phân đoạn | mIoU, Dice, per-class IoU | Lớp vắng mặt và vùng nhỏ được xử lý ra sao? |
| Nhận dạng chuỗi | WER, CER, token NLL/perplexity | Chuẩn hóa văn bản và đơn vị đếm lỗi thế nào? |
| Retrieval/embedding | Recall@k, mAP, nDCG | Negative và tập candidate được tạo thế nào? |
| Hệ thống thời gian thực | Accuracy/F1 cùng latency/throughput | Đo trên phần cứng và batch size nào? |

Chọn **một metric chính** trước khi chạy. Các metric còn lại là phụ để giải thích trade-off. Nếu có nhiều metric chính, cần nói rõ mục tiêu kết hợp hoặc cách điều chỉnh kiểm định cho nhiều so sánh.

### 8.2. Đặt ngưỡng thành công có ý nghĩa thực tế

Một thay đổi tăng accuracy từ 98.00% lên 98.05% có thể có ý nghĩa thống kê trên bộ dữ liệu rất lớn nhưng không tạo giá trị vận hành đáng kể. Ngược lại, tăng recall của một sự kiện hiếm có thể rất quan trọng dù accuracy tổng chỉ thay đổi nhỏ.

Trước khi chạy, xác định:

- Mức cải thiện tối thiểu `\delta` có ý nghĩa.
- Giới hạn suy giảm chấp nhận được ở metric phụ (ví dụ precision, latency).
- Ngưỡng tài nguyên (GPU memory, inference time).
- Điều kiện triển khai hoặc nhóm dữ liệu không được suy giảm nghiêm trọng.

Có thể phát biểu tiêu chí thành công dạng:

> Chấp nhận phương pháp mới nếu macro-F1 tăng ít nhất `\delta` so với baseline, khoảng tin cậy của chênh lệch không cho thấy suy giảm vượt biên đã định, và latency không vượt giới hạn triển khai.

Cần chọn biên trước khi xem kết quả. Nếu biên được đặt sau khi quan sát dữ liệu, nó không còn là tiêu chí xác nhận độc lập.

## 9. Seed, lần chạy và độ biến thiên

### 9.1. Seed là gì trong thí nghiệm deep learning?

Seed ảnh hưởng đến nhiều nguồn ngẫu nhiên:

- Khởi tạo trọng số.
- Trộn dữ liệu và lấy mini-batch.
- Dropout, stochastic depth và augmentation.
- Lấy mẫu negative, cặp Mixup hoặc vùng CutMix.
- Một số thuật toán GPU hoặc phép toán song song không hoàn toàn xác định.

Một lần chạy với seed duy nhất không cho biết kết quả có ổn định hay không. Nên dùng **nhiều seed** và báo mean, standard deviation hoặc khoảng tin cậy, đặc biệt khi so sánh hiệu ứng nhỏ.

### 9.2. Ghép cặp seed

Khi hai phương pháp A và B cùng chạy trên một danh sách seed, ta có thể tính:

\[
d_s=M(A,s)-M(B,s).
\]

Sau đó báo:

\[
\bar d=\frac1K\sum_{s=1}^Kd_s,\qquad
s_d=\sqrt{\frac{\sum_s(d_s-\bar d)^2}{K-1}}.
\]

Khoảng tin cậy t xấp xỉ 95% cho mean difference trong điều kiện các chênh lệch seed độc lập và phân phối gần phù hợp là:

\[
\bar d\pm t_{0.975,K-1}\frac{s_d}{\sqrt K}.
\]

Ghép cặp có thể giảm nhiễu do một số seed thuận lợi/khó chung cho cả hai nhánh. Tuy nhiên, các seed **không phải** các dataset độc lập và không đại diện cho mọi nguồn bất định. Nếu chỉ có một dataset/split, khoảng tin cậy qua seed mô tả biến thiên của quy trình huấn luyện trên split đó; nó không phản ánh đầy đủ biến thiên khi lấy mẫu population mới.

### 9.3. Phân biệt các nguồn bất định

| Nguồn biến thiên | Cách có thể đánh giá |
|---|---|
| Khởi tạo và stochastic training | Nhiều seed, cùng protocol |
| Lấy mẫu dữ liệu/đối tượng | Bootstrap theo đơn vị độc lập hoặc nhiều split/group |
| Hyperparameter selection | Nested validation/CV hoặc quy trình tuning được định nghĩa |
| Domain/time shift | External test, temporal split hoặc domain-held-out |
| Độ bất định trên test metric | Bootstrap theo mẫu/nhóm phù hợp hoặc phương pháp thống kê tương ứng |

Không gộp các nguồn trên thành một con số mà không giải thích cách lấy mẫu. Đặc biệt, bootstrap theo từng ảnh khi nhiều ảnh thuộc cùng bệnh nhân có thể đánh giá thấp bất định; cần resample theo **bệnh nhân** nếu bệnh nhân là đơn vị độc lập.

## 10. Power, cỡ mẫu và mức cải thiện tối thiểu

### 10.1. Vì sao cỡ mẫu quan trọng?

Một thử nghiệm nhỏ có thể không phát hiện hiệu ứng thật vì khoảng bất định rộng. Một thử nghiệm cực lớn có thể phát hiện chênh lệch rất nhỏ không có ý nghĩa thực tế. Vì vậy nên xác định:

- **Effect size** mong muốn hoặc tối thiểu có ý nghĩa.
- Mức sai lầm loại I `\alpha` (ví dụ 0.05 trong một thiết kế xác nhận).
- Power mong muốn `1-\beta` (ví dụ 0.8 hoặc 0.9).
- Độ biến thiên của metric hoặc chênh lệch paired.
- Đơn vị độc lập và cấu trúc phụ thuộc.

### 10.2. Công thức gần đúng cho chênh lệch trung bình paired

Nếu `d_s` là chênh lệch metric theo cặp giữa hai phương pháp, độ lệch chuẩn của chênh lệch là `\sigma_d` và mức hiệu ứng tối thiểu là `\delta`, một xấp xỉ cho số cặp độc lập:

\[
K\approx
\left(
\frac{z_{1-\alpha/2}+z_{1-\beta}}{\delta/\sigma_d}
\right)^2.
\]

Đây là **xấp xỉ chuẩn** cho kiểm định hai phía về trung bình, không phải công thức cỡ mẫu tổng quát cho mọi metric deep learning. Cần dùng `\sigma_d` từ pilot hoặc dữ liệu trước, và điều chỉnh khi mẫu phụ thuộc, phân phối lệch, nhiều metric hoặc nhiều nhóm. Với metric nhị phân trên dự đoán paired, có thể cần phân tích riêng dựa trên tỷ lệ cặp bất đồng (ví dụ McNemar).

Không nên chọn số seed tùy tiện rồi gọi kết quả “đủ power”. Trong deep learning, ngân sách chạy nhiều seed có giới hạn; hãy báo giới hạn này và dùng kết quả như bằng chứng ở phạm vi tương ứng.

### 10.3. Ví dụ tính cỡ mẫu minh họa

Giả sử một pilot cho độ lệch chuẩn của chênh lệch paired `\sigma_d=0.02` (2 điểm phần trăm), muốn phát hiện `\delta=0.01` (1 điểm phần trăm), dùng `\alpha=0.05` hai phía và power 80%. Với `z_{0.975}\approx1.96` và `z_{0.8}\approx0.84`:

\[
K\approx
\left(\frac{1.96+0.84}{0.01/0.02}\right)^2
=(5.6)^2\approx31.36.
\]

Vậy xấp xỉ cần **32 cặp độc lập** trong thiết kế đơn giản này. Con số chỉ minh họa công thức; trong thực tế, số seed không đồng nghĩa với số dataset độc lập và cỡ mẫu cuối phải phù hợp với đơn vị suy luận. Không dùng ví dụ này để khẳng định mọi thí nghiệm AI cần 32 seed.

## 11. Ngân sách tính toán và tính công bằng

### 11.1. So sánh theo bước, dữ liệu hay thời gian?

Một mô hình có thể có số tham số lớn hơn, thời gian mỗi bước dài hơn hoặc batch size khác. Cần xác định **ngân sách nào là công bằng cho câu hỏi**:

| Cách cân bằng | Phù hợp khi hỏi | Hạn chế |
|---|---|---|
| Cùng số bước optimizer | Hiệu quả học theo update | Số mẫu xử lý có thể khác nếu batch khác |
| Cùng số epoch | Hiệu quả qua lượt dữ liệu | Dataset size/sampler/batch khác có thể làm số bước khác |
| Cùng số mẫu/token đã xử lý | Hiệu quả theo lượng dữ liệu | Chi phí phép tính mỗi mẫu có thể khác |
| Cùng thời gian GPU/wall-clock | Hiệu quả trong giới hạn thời gian | Phụ thuộc phần cứng và tải hệ thống |
| Cùng FLOPs hoặc budget compute ước lượng | Hiệu quả tính toán | FLOPs không luôn phản ánh latency/memory thực |
| Cùng tuning budget | Công bằng khi tìm hyperparameter | Phải định nghĩa số trial và chi phí mỗi trial |

Không thể vừa yêu cầu cùng số epoch, cùng số bước, cùng số token và cùng thời gian trong mọi cặp mô hình. Hãy chọn một tiêu chí chính, báo các tiêu chí còn lại và giải thích trade-off.

### 11.2. Ngân sách tuning

Nếu phương pháp A được thử 100 cấu hình, phương pháp B chỉ được thử 3 cấu hình, so sánh best validation có thể thiên về A do cơ hội tìm cấu hình tốt hơn. Một protocol nên ghi:

- Không gian hyperparameter cho từng phương pháp.
- Số trial tối đa hoặc tổng thời gian tuning.
- Cách chọn trial và checkpoint (grid/random/Bayesian/early stopping).
- Validation metric chính và tie-breaker.
- Có cho phép tuning riêng learning rate, batch size hoặc weight decay không.

Khi so sánh optimizer, cho từng optimizer **ngân sách tuning tương đương** thường trả lời câu hỏi thực dụng hơn. Nếu muốn cô lập tác động của một tham số, giữ các yếu tố khác cố định và gọi đó là ablation, không gọi là benchmark tối ưu tổng thể.

## 12. Quy trình chọn checkpoint và chống overfitting vào validation/test

### 12.1. Validation dùng để quyết định

Trong một lần chạy, checkpoint có thể được chọn theo validation loss hoặc metric chính. Quy tắc nên được định trước:

- Đánh giá mỗi epoch hay mỗi số bước.
- Metric nào quyết định checkpoint.
- Có dùng early stopping không và patience bao nhiêu.
- Nếu metric bằng nhau, tie-breaker là gì.
- Cách lưu optimizer/scheduler nếu tiếp tục training.

Không chọn checkpoint theo test metric. Nếu thử nhiều kiến trúc và hyperparameter rồi chỉ báo test score của mô hình tốt nhất, test đã tham gia gián tiếp vào lựa chọn và có thể bị overfit.

### 12.2. Nested cross-validation

Khi dữ liệu nhỏ, có thể cần nested cross-validation:

- **Outer loop:** chia dữ liệu thành các fold để ước lượng hiệu năng ngoài mẫu.
- **Inner loop:** chỉ trên phần train của outer fold, chọn hyperparameter, kiến trúc hoặc checkpoint.
- Đánh giá mô hình được chọn trên outer fold chưa dùng cho tuning.

Nested CV tốn tài nguyên nhưng giảm thiên lệch do chọn mô hình trên cùng dữ liệu dùng để báo cáo. Với dữ liệu nhóm hoặc thời gian, cả inner/outer split phải tôn trọng cấu trúc đó; không dùng KFold ngẫu nhiên nếu giao thức yêu cầu group/time split.

### 12.3. Test set là tài nguyên hữu hạn

Mỗi lần xem test và sửa thiết kế dựa trên kết quả đó đều thêm thông tin từ test vào quyết định của người nghiên cứu. Khi điều này xảy ra, test không còn hoàn toàn độc lập. Các giải pháp:

- Giữ một external test mới cho đánh giá cuối.
- Dùng validation hoặc nested CV cho tuning.
- Ghi nhận mọi lần đã xem test và các quyết định tiếp theo.
- Không chọn phương pháp theo test rồi báo nó như đánh giá không thiên lệch.

## 13. Phân tích kết quả: effect size, khoảng tin cậy và ý nghĩa thực tế

### 13.1. Không chỉ báo con số trung bình

Giả sử macro-F1 qua năm seed của baseline và phương pháp mới lần lượt là:

| Seed | Baseline | Phương pháp mới | Chênh lệch paired |
|---|---:|---:|---:|
| 1 | 0.820 | 0.831 | +0.011 |
| 2 | 0.814 | 0.823 | +0.009 |
| 3 | 0.827 | 0.824 | -0.003 |
| 4 | 0.818 | 0.832 | +0.014 |
| 5 | 0.821 | 0.829 | +0.008 |

Trung bình chênh lệch:

\[
\bar d=(0.011+0.009-0.003+0.014+0.008)/5
=0.0078.
\]

Phương pháp mới tăng trung bình **0.78 điểm phần trăm** macro-F1 trong ví dụ giả định này. Nhưng có một seed cho kết quả giảm và chỉ có năm cặp; cần báo độ phân tán/khoảng bất định, không kết luận chắc chắn chỉ từ mean.

### 13.2. Ý nghĩa thống kê khác ý nghĩa thực tiễn

- **Statistical significance:** mức tương thích của dữ liệu với một giả thuyết thống kê dưới mô hình kiểm định.
- **Effect size:** độ lớn của chênh lệch được ước lượng.
- **Practical significance:** chênh lệch có đủ giá trị so với chi phí, độ phức tạp và rủi ro triển khai hay không.

Một chênh lệch rất nhỏ có thể có p-value nhỏ khi số quan sát lớn nhưng không đủ để biện minh cho mô hình chậm hơn nhiều. Ngược lại, hiệu ứng có vẻ đáng kể nhưng khoảng tin cậy rộng có thể cần thêm dữ liệu/run để kết luận.

### 13.3. Bootstrap và đơn vị resampling

Bootstrap tạo nhiều mẫu lặp bằng lấy mẫu có hoàn lại từ đơn vị đánh giá để ước lượng phân phối của metric. Ví dụ, nếu mỗi bệnh nhân có nhiều ảnh, cần lấy mẫu **bệnh nhân**, rồi giữ các ảnh của bệnh nhân đó trong mẫu bootstrap; không lấy từng ảnh độc lập nếu các ảnh tương quan.

Bootstrap trên test không làm test “sạch hơn” nếu ta đã dùng test để chọn mô hình. Nó chỉ ước lượng bất định của metric theo đơn vị resampling và giả định bootstrap phù hợp.

### 13.4. Chọn kiểm định phù hợp

Không có một kiểm định duy nhất phù hợp mọi metric:

| Tình huống | Phương pháp có thể cân nhắc | Lưu ý |
|---|---|---|
| So sánh mean chênh lệch qua seed ghép cặp | Paired t-test hoặc paired permutation test | Cần định nghĩa đơn vị seed và giả định phân phối |
| Dữ liệu chênh lệch lệch mạnh/ít cặp | Wilcoxon signed-rank hoặc bootstrap/permutation | Wilcoxon có giả định về phân phối chênh lệch và tính đối xứng cho một số diễn giải |
| Hai classifier trên cùng mẫu nhị phân | McNemar test trên cặp dự đoán bất đồng | Không thay thế đánh giá nhiều seed hoặc external validity |
| So sánh AUC trên cùng mẫu | DeLong hoặc bootstrap phù hợp | Phải dùng cùng tập và xử lý cấu trúc nhóm |
| Metric phức tạp theo nhóm | Cluster bootstrap hoặc mô hình phân cấp | Resample đúng đơn vị độc lập |

Với ít seed, p-value có độ phân giải hạn chế và kiểm định có thể thiếu power. Hãy ưu tiên báo effect size, khoảng bất định và giới hạn thiết kế; không dùng một ngưỡng p-value như cổng duy nhất quyết định giá trị nghiên cứu.

## 14. Nhiều phép thử, chọn lọc kết quả và tính toàn vẹn nghiên cứu

### 14.1. Multiple comparisons

Nếu thử 20 cấu hình và mỗi cấu hình kiểm định ở mức `\alpha=0.05`, xác suất có ít nhất một kết quả dương tính giả có thể tăng. Nếu các phép thử độc lập, xác suất ít nhất một false positive là:

\[
1-(1-\alpha)^m.
\]

Với `m=20` và `\alpha=0.05`:

\[
1-0.95^{20}\approx0.642.
\]

Đây là minh họa dưới giả định độc lập; các phép thử mô hình thực tế thường có tương quan. Các cách xử lý gồm:

- Định trước **một metric chính** và số so sánh chính.
- Dùng điều chỉnh như Bonferroni hoặc Holm khi phù hợp với family of tests.
- Dùng false discovery rate (FDR) cho một số phân tích khám phá.
- Tách discovery và confirmation trên dữ liệu độc lập.
- Công bố số lượng thử nghiệm, kể cả những thử nghiệm không cải thiện.

### 14.2. P-hacking và researcher degrees of freedom

Những hành vi làm tăng nguy cơ kết luận sai:

- Chạy nhiều seed rồi chỉ báo seed tốt nhất.
- Thử nhiều metric rồi chọn metric có cải thiện.
- Thay split, threshold, epoch hoặc cách tính metric sau khi xem test.
- Loại các lần chạy thất bại mà không có quy tắc đã định.
- Chỉ công bố ablation thành công và bỏ các thử nghiệm không cải thiện.

Cách phòng tránh không phải cấm khám phá, mà là **ghi lại toàn bộ quy trình**, phân biệt phân tích xác nhận với khám phá, và giữ một tập đánh giá độc lập cho kết luận cuối.

### 14.3. Negative results có giá trị

Nếu phương pháp mới không cải thiện, kết quả vẫn có thể hữu ích khi protocol rõ và baseline mạnh. Có thể kết luận:

> Trong điều kiện dataset, kiến trúc, ngân sách và metric đã thử, chưa quan sát thấy cải thiện đủ lớn để vượt biên thực tiễn đã định trước.

Không nên kết luận “phương pháp không bao giờ hiệu quả” từ một dataset hoặc một cấu hình duy nhất. Nêu rõ phạm vi, độ bất định và những điều chưa kiểm tra.

## 15. Xây dựng protocol trước khi chạy

Một protocol ngắn nhưng đầy đủ có thể gồm:

| Trường | Nội dung cần điền |
|---|---|
| Experiment ID | Mã duy nhất, ngày tạo, người phụ trách |
| Research question | Câu hỏi cụ thể cần trả lời |
| Hypothesis | Hướng dự đoán và giả thuyết không |
| Estimand | Đại lượng/chênh lệch cần ước lượng |
| Population | Dataset, nguồn, thời gian và đơn vị tổng quát hóa |
| Split protocol | Train/validation/test, group/time/graph split |
| Intervention | Cấu hình thay đổi |
| Comparator | Baseline và lý do chọn |
| Primary outcome | Metric chính, công thức, threshold, reduction |
| Secondary outcomes | Metric phụ, latency, memory, per-class results |
| Controls | Kiến trúc, preprocessing, batch, steps, compute |
| Hyperparameter budget | Không gian tìm kiếm, số trial, early stopping |
| Randomness | Danh sách seed và nguồn RNG |
| Statistical plan | Effect size, CI, kiểm định, multiplicity |
| Success criterion | Biên cải thiện tối thiểu và giới hạn trade-off |
| Checkpoint rule | Metric validation và quy tắc tie-break |
| Test policy | Khi nào được mở test và ai/chương trình nào thực hiện |
| Reproducibility | Code commit, config, package versions, hardware |
| Deviations | Mọi thay đổi so với protocol ban đầu |

### 15.1. Ví dụ protocol đã điền: so sánh optimizer

**Mục tiêu giả định:** kiểm tra Nesterov SGD có đạt macro-F1 validation tốt hơn SGD thường trên một tác vụ phân loại ảnh cụ thể hay không.

- **Population:** tập ảnh có nhãn, split theo nguồn ảnh/đối tượng nếu có nhiều ảnh liên quan.
- **Can thiệp:** SGD với `momentum=0.9, nesterov=True` theo triển khai PyTorch.
- **Comparator:** SGD với `momentum=0`.
- **Kiến trúc:** cùng CNN, cùng trạng thái khởi tạo theo từng seed.
- **Primary outcome:** macro-F1 validation tại ngân sách cập nhật đã định.
- **Secondary outcomes:** validation CE, per-class recall, thời gian, GPU memory.
- **Controls:** cùng preprocessing, batch size, sampler, số bước, weight decay, precision.
- **Tuning:** cùng số trial learning rate trên validation cho mỗi optimizer; không dùng test để chọn.
- **Randomness:** cùng danh sách seed ghép cặp.
- **Analysis:** chênh lệch macro-F1 theo seed, mean difference, CI và độ phân tán.
- **Success criterion:** chênh lệch trung bình vượt biên thực tế định trước và không vi phạm giới hạn latency.
- **Test:** chỉ đánh giá cấu hình được chốt sau khi hoàn thành lựa chọn validation.

Đây là ví dụ về **cấu trúc protocol**, không phải khẳng định Nesterov tốt hơn hoặc một bộ giá trị hyperparameter phù hợp với mọi dataset.

## 16. Khung triển khai thí nghiệm bằng PyTorch

### 16.1. Lưu cấu hình tường minh

Không nên ẩn cấu hình trong các biến toàn cục rải rác. Có thể dùng dictionary để mô tả từng lần chạy:

```python
experiment = {
    "experiment_id": "optimizer_compare_v1",
    "dataset_version": "images_2026_01",
    "split_version": "group_split_seed_17",
    "model": "small_cnn",
    "optimizer": "sgd_nesterov",
    "learning_rate": 0.03,
    "momentum": 0.9,
    "nesterov": True,
    "batch_size": 64,
    "max_steps": 10000,
    "seed": 101,
    "primary_metric": "macro_f1",
    "checkpoint_metric": "validation_macro_f1",
}
```

Mỗi lần chạy nên lưu config đã dùng cùng mã nguồn/commit, phiên bản thư viện, dữ liệu và kết quả. Nếu cấu hình thay đổi, tạo **run ID mới**; không ghi đè kết quả cũ.

### 16.2. Cố định seed ở các nguồn chính

```python
import random
import numpy as np
import torch

def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    # Chỉ bật khi cần tính xác định và chấp nhận giới hạn hiệu năng.
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
```

Các lệnh trên tăng khả năng tái lập nhưng **không bảo đảm tuyệt đối** mọi phép toán đều bitwise deterministic trên mọi thiết bị/phiên bản. Một số phép toán CUDA có thể không có kernel xác định; nếu cần, có thể bật `torch.use_deterministic_algorithms(True)` để PyTorch cảnh báo hoặc báo lỗi với phép toán không đáp ứng, sau khi kiểm tra tương thích.

Khi dùng DataLoader nhiều worker, cần seed worker và generator riêng nếu pipeline có NumPy/random trong worker. Seed model, seed sampler và seed augmentation nên được quản lý có chủ đích; chỉ gọi `torch.manual_seed` ở đầu chương trình không đảm bảo mọi nguồn ngẫu nhiên bên ngoài được kiểm soát.

### 16.3. Chạy nhiều seed theo protocol

Khung dưới đây minh họa điều phối các lần chạy:

```python
SEEDS = [11, 23, 37, 41, 59]
METHODS = ["sgd", "momentum", "nesterov"]

all_results = []

for seed in SEEDS:
    for method in METHODS:
        config = {
            "seed": seed,
            "method": method,
            "batch_size": 64,
            "max_steps": 10000,
            "learning_rate": 0.03,
        }

        # train_one_run phải:
        # 1. Khởi tạo model theo seed.
        # 2. Tạo optimizer theo method.
        # 3. Dùng cùng split và protocol.
        # 4. Chọn checkpoint bằng validation.
        # 5. Trả metric validation và metadata.
        result = train_one_run(config)
        all_results.append(result)

# Phân tích all_results theo seed ghép cặp.
# Không truy cập test trong vòng lặp tuning/selection.
```

`train_one_run` là hàm của dự án cần được cài đặt theo dataset/model cụ thể. Điểm quan trọng của khung là **cùng danh sách seed cho mỗi phương pháp**, cấu hình được lưu và test không nằm trong vòng chọn hyperparameter.

### 16.4. Ghi nhận kết quả có cấu trúc

Một dòng kết quả nên có ít nhất:

```python
result = {
    "experiment_id": "optimizer_compare_v1",
    "run_id": "nesterov_seed_11",
    "seed": 11,
    "method": "nesterov",
    "best_epoch": 24,
    "best_step": 3750,
    "validation_macro_f1": 0.842,
    "validation_loss": 0.391,
    "train_steps": 10000,
    "wall_time_seconds": 812.4,
    "peak_gpu_memory_mb": 4210,
    "code_commit": "abc1234",
    "dataset_version": "images_2026_01",
}
```

Các giá trị số trong ví dụ là **dữ liệu minh họa cấu trúc**, không phải kết quả benchmark thật. Nên lưu thêm per-class metric, confusion matrix, learning rate theo bước, trạng thái checkpoint và thông tin phần cứng nếu chúng quan trọng cho kết luận.

### 16.5. So sánh chênh lệch paired

```python
import numpy as np

# Ví dụ dữ liệu giả định: cùng seed ở hai phương pháp.
baseline = np.array([0.820, 0.814, 0.827, 0.818, 0.821])
candidate = np.array([0.831, 0.823, 0.824, 0.832, 0.829])

differences = candidate - baseline
mean_difference = differences.mean()
std_difference = differences.std(ddof=1)
standard_error = std_difference / np.sqrt(len(differences))

print("Paired differences:", differences)
print("Mean difference:", mean_difference)
print("SD of differences:", std_difference)
print("SE of mean difference:", standard_error)
```

Đoạn mã tính mean, SD và standard error của chênh lệch. Nó **chưa tạo khoảng tin cậy t chính xác**, vì muốn tính cần hệ số phân vị của phân phối t với `K-1` bậc tự do hoặc dùng thư viện thống kê phù hợp. Không lấy các giá trị ví dụ này để tuyên bố significance.

## 17. Báo cáo kết quả để người khác đánh giá

### 17.1. Bảng kết quả tối thiểu

| Phương pháp | Primary metric (mean ± SD qua seed) | Chênh lệch paired | Validation loss | Thời gian | Peak memory |
|---|---:|---:|---:|---:|---:|
| Baseline | Báo số thực nghiệm | — | Báo số thực nghiệm | Báo | Báo |
| Candidate A | Báo số thực nghiệm | Báo so với baseline | Báo | Báo | Báo |
| Candidate B | Báo số thực nghiệm | Báo so với baseline | Báo | Báo | Báo |

Không điền số liệu giả định vào bảng kết quả thật. Nếu số seed ít, báo đầy đủ từng seed hoặc thêm dot plot/box plot thay vì chỉ một mean. Nếu dữ liệu có nhiều lớp, báo per-class metrics và support để người đọc thấy lớp nào được cải thiện hoặc suy giảm.

### 17.2. Cấu trúc phần kết quả và thảo luận

Một báo cáo rõ ràng thường trả lời theo thứ tự:

1. **Câu hỏi và protocol:** phương pháp, baseline, split, metric chính, số lần chạy.
2. **Kết quả chính:** effect size, độ biến thiên, CI/kiểm định nếu phù hợp.
3. **Trade-off:** latency, memory, số bước, calibration, metric phụ.
4. **Ablation:** thành phần nào đóng góp, có tương tác không.
5. **Phân tích lỗi:** nhóm dữ liệu nào cải thiện hoặc suy giảm, ví dụ cụ thể.
6. **Giới hạn:** dataset, số seed, giả định, độ rộng population, nguồn leakage còn có thể tồn tại.
7. **Kết luận trong phạm vi:** điều dữ liệu hỗ trợ và điều chưa thể kết luận.

### 17.3. Viết kết luận có điều kiện

Cách diễn đạt quá mạnh:

> Nesterov luôn tốt hơn SGD.

Cách diễn đạt dựa trên protocol:

> Trên tập dữ liệu và ngân sách đã mô tả, Nesterov đạt macro-F1 validation trung bình cao hơn baseline SGD một mức ước lượng là ..., với độ biến thiên ... qua ... seed ghép cặp. Kết quả cho thấy lợi ích trong cấu hình đã thử; cần đánh giá thêm trên split/miền độc lập trước khi khái quát sang môi trường khác.

Nếu không có cải thiện:

> Trong protocol này, chênh lệch ước lượng nhỏ và khoảng bất định bao gồm cả giá trị gần 0. Chưa có bằng chứng đủ mạnh rằng phương pháp mới cải thiện metric chính; kết quả không chứng minh hai phương pháp tương đương trong mọi điều kiện.

## 18. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao làm kết luận yếu | Cách khắc phục |
|---|---|---|
| Câu hỏi chỉ nói “mô hình nào tốt hơn” | Không xác định metric, population hay ngân sách | Viết câu hỏi theo intervention–comparator–outcome |
| Không định nghĩa baseline | Không biết mức tham chiếu có hợp lý | Chọn baseline mạnh, phù hợp và có thể tái lập |
| Thay nhiều yếu tố cùng lúc | Không tách được nguyên nhân cải thiện | Ablation hoặc factorial design |
| Chia ngẫu nhiên dữ liệu có nhóm | Rò rỉ thực thể/phiên giữa train và test | Group split theo đơn vị tổng quát hóa |
| Fit preprocessing trên toàn bộ dữ liệu | Thông tin validation/test lọt vào train | Fit chỉ trên train |
| Chỉ chạy một seed | Không biết độ nhạy khởi tạo/ngẫu nhiên | Nhiều seed, báo phân tán |
| So sánh số epoch nhưng batch khác | Số update và số mẫu xử lý khác | Chọn ngân sách bước/mẫu/thời gian rõ ràng |
| Cho một phương pháp tuning nhiều hơn | Best validation bị thiên lệch theo cơ hội tìm kiếm | Ngân sách tuning tương đương |
| Chọn checkpoint theo test | Test bị dùng trong quyết định | Chọn trên validation |
| Chỉ báo best seed | Bỏ qua biến thiên và chọn lọc kết quả | Báo mọi seed và thống kê |
| Chỉ báo accuracy | Có thể che lớp hiếm hoặc lỗi quan trọng | Metric theo lớp, confusion matrix, chi phí |
| Kết luận từ p-value duy nhất | Bỏ qua effect size và practical significance | Báo chênh lệch, CI, giả định và phạm vi |
| Không báo thử nghiệm thất bại | Có nguy cơ publication/selective reporting bias | Lưu và báo số lần thử/điều chỉnh |
| Không lưu config/commit | Không tái lập được run | Lưu config, code version, data version |
| Xem test nhiều lần | Test dần thành validation | Giữ external test hoặc nested CV |

## 19. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Viết lại câu hỏi nghiên cứu

Câu hỏi ban đầu: “Transformer có tốt hơn CNN không?” Hãy viết lại thành một câu hỏi cụ thể có population, can thiệp, baseline, metric chính và điều kiện so sánh.

<details>
<summary>Gợi ý đáp án bài 1</summary>

Ví dụ: “Trên tập ảnh thuộc các đối tượng không xuất hiện chéo giữa train/validation/test, Transformer có đạt macro-F1 validation cao hơn CNN dưới cùng ngân sách token/pixel, số bước và tuning budget hay không, khi cả hai dùng cùng preprocessing và giao thức đánh giá?” Cần điền dataset, kiến trúc, metric và budget cụ thể trước khi chạy.

</details>

### Bài 2 — Xác định estimand

Một nhóm chạy baseline và phương pháp mới với cùng năm seed. Macro-F1 lần lượt là baseline `[0.82,0.81,0.83,0.82,0.82]` và candidate `[0.83,0.82,0.82,0.84,0.83]`. Hãy tính các chênh lệch paired và mean difference. Đại lượng đó nói lên điều gì và không nói lên điều gì?

<details>
<summary>Đáp án bài 2</summary>

Chênh lệch là `[0.01,0.01,-0.01,0.02,0.01]`; trung bình `0.008` (0.8 điểm phần trăm). Đây là ước lượng chênh lệch mean metric qua năm seed theo protocol và split đã dùng. Nó không tự đại diện cho mọi dataset, không phản ánh đầy đủ bất định do lấy mẫu population, và chưa đủ để khẳng định significance hoặc practical value nếu chưa xem độ phân tán/CI và tiêu chí ứng dụng.

</details>

### Bài 3 — Chọn đơn vị chia tập

Một bộ dữ liệu có 5.000 cửa sổ tín hiệu, tạo từ 20 thiết bị; mỗi thiết bị sinh 250 cửa sổ tương quan. Mục tiêu là dự đoán trên thiết bị mới. Nên chia theo cửa sổ hay theo thiết bị? Giải thích.

<details>
<summary>Đáp án bài 3</summary>

Nên chia theo **thiết bị**, vì population triển khai là thiết bị mới. Nếu chia ngẫu nhiên theo cửa sổ, cửa sổ của cùng thiết bị có thể xuất hiện trong cả train và test, khiến kết quả lạc quan. Số đơn vị độc lập thực chất gần với 20 thiết bị chứ không phải 5.000 cửa sổ.

</details>

### Bài 4 — Phát hiện thay đổi đồng thời

Một nhóm thay backbone, loss, batch size và augmentation cùng lúc; validation F1 tăng. Có thể kết luận backbone mới gây cải thiện không? Đề xuất thiết kế để trả lời riêng câu hỏi đó.

<details>
<summary>Đáp án bài 4</summary>

Không thể quy nguyên nhân cho backbone vì bốn yếu tố thay đổi đồng thời. Để cô lập backbone, giữ loss, batch size, augmentation, split, số bước và tuning budget cố định; thay backbone duy nhất. Nếu cần tuning riêng từng backbone, đặt ngân sách tuning ngang nhau và ghi đây là so sánh hiệu năng sau tuning. Dùng nhiều seed ghép cặp và metric validation định trước.

</details>

### Bài 5 — Test leakage

Một nhà nghiên cứu thử 40 cấu hình trên validation, chọn cấu hình tốt nhất, rồi báo test score. Sau khi xem test, họ thay threshold để test F1 tăng thêm. Lần test thứ hai còn là đánh giá độc lập không? Cần xử lý thế nào?

<details>
<summary>Đáp án bài 5</summary>

Không. Lần test đầu đã được dùng trong quyết định đổi threshold, vì vậy test đã tham gia lựa chọn và không còn độc lập cho đánh giá cuối. Cần chọn threshold trên validation hoặc một tập calibration riêng; sau đó dùng một external test chưa xem để đánh giá cuối. Nếu không còn test độc lập, phải công bố giới hạn và thu thập/giữ lại dữ liệu mới cho xác nhận.

</details>

### Bài 6 — Ý nghĩa của p-value

Một phép thử cho p-value 0.03 nhưng candidate chỉ tăng accuracy 0.02 điểm phần trăm, trong khi latency tăng 40%. Có nên kết luận candidate có giá trị triển khai không? Cần xem gì?

<details>
<summary>Đáp án bài 6</summary>

Không thể kết luận chỉ từ p-value. Cần xem effect size, CI, ngưỡng cải thiện tối thiểu có ý nghĩa thực tế, chi phí latency/memory và yêu cầu ứng dụng. Chênh lệch có thể có ý nghĩa thống kê nhưng không đủ giá trị vận hành. Tiêu chí triển khai nên được định trước và đánh giá theo trade-off.

</details>

### Bài 7 — Seed và đơn vị độc lập

Một mô hình chạy 10 seed trên cùng một split, được xem như có 10 tập test độc lập. Nhận định này đúng không? Khoảng bất định qua seed mô tả điều gì?

<details>
<summary>Đáp án bài 7</summary>

Không. Các run dùng cùng split/test nên không tạo ra 10 tập test độc lập. Biến thiên qua seed mô tả độ nhạy của quy trình huấn luyện với ngẫu nhiên trên split đó. Nó không phản ánh đầy đủ bất định do lấy mẫu đối tượng/dataset mới. Muốn ước lượng bất định population cần resampling hoặc split theo đúng đơn vị độc lập, có thể kết hợp nhiều seed trong mỗi split.

</details>

### Bài 8 — Tương tác trong factorial design

Bốn cấu hình có metric: `M_{00}=0.80`, `M_{10}=0.82`, `M_{01}=0.81`, `M_{11}=0.86`. Tính interaction `I=(M_{11}-M_{01})-(M_{10}-M_{00})` và diễn giải.

<details>
<summary>Đáp án bài 8</summary>

`I=(0.86-0.81)-(0.82-0.80)=0.05-0.02=0.03`. Trong ví dụ, hiệu ứng của yếu tố A khi B bật là 0.05, lớn hơn hiệu ứng A khi B tắt là 0.02; hai yếu tố có tương tác dương trên thang metric đã dùng. Cần có lặp và ước lượng bất định để biết tương tác có ổn định không.

</details>

### Bài 9 — Tính công bằng về ngân sách

Mô hình A chạy 50 epoch với batch 32; mô hình B chạy 50 epoch với batch 128. Vì cùng epoch, có thể kết luận ngân sách cập nhật bằng nhau không? Nêu ít nhất hai cách thiết kế lại.

<details>
<summary>Đáp án bài 9</summary>

Không. Với cùng số mẫu, batch nhỏ có số optimizer steps mỗi epoch nhiều hơn; batch lớn xử lý nhiều mẫu mỗi bước. Có thể so sánh theo cùng số bước cập nhật, cùng số mẫu/token xử lý hoặc cùng thời gian compute, tùy câu hỏi. Cần báo cả batch size/effective batch size và tuning budget.

</details>

### Bài 10 — Viết tiêu chí thành công

Một dự án phân loại sự cố muốn tăng recall lớp lỗi nhưng không được để false-positive rate vượt 2%. Hãy viết tiêu chí lựa chọn mô hình và nêu tập dữ liệu nào được dùng để chọn threshold.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Ví dụ: “Chọn checkpoint và threshold trên validation để tối đa recall lớp lỗi, với điều kiện false-positive rate validation không vượt 2%; nếu không cấu hình nào thỏa, báo không đạt tiêu chí. Sau khi chốt mô hình và threshold, đánh giá một lần trên test độc lập và báo recall/FPR cùng khoảng bất định.” Cần nêu rõ FPR tính trên đơn vị nào, prevalence và cách xử lý nhóm/thiết bị.

</details>

## 20. Checklist trước, trong và sau thí nghiệm

### Trước khi chạy

- [ ] Câu hỏi nêu rõ population, can thiệp, baseline, metric và điều kiện.
- [ ] Giả thuyết có thể bị dữ liệu bác bỏ; phân biệt phân tích xác nhận và khám phá.
- [ ] Estimand và đơn vị phân tích được định nghĩa.
- [ ] Primary metric, mức cải thiện tối thiểu và trade-off được chọn trước.
- [ ] Baseline đủ mạnh, phù hợp và có thể tái lập.
- [ ] Split tôn trọng nhóm, thời gian, phiên, đối tượng hoặc cấu trúc đồ thị.
- [ ] Preprocessing chỉ fit trên train; validation/test không tham gia augmentation.
- [ ] Ngân sách bước/mẫu/thời gian và tuning được quy định.
- [ ] Danh sách seed, quy tắc checkpoint và kế hoạch thống kê được ghi.
- [ ] Cấu hình, code version và dataset version được lưu.

### Trong khi chạy

- [ ] Lưu toàn bộ config và run ID.
- [ ] Ghi train/validation metric theo cùng lịch đánh giá.
- [ ] Ghi số bước, số mẫu/token, wall-clock, memory và lỗi.
- [ ] Không chọn checkpoint hoặc hyperparameter bằng test.
- [ ] Không bỏ run thất bại nếu không có quy tắc loại trừ đã định.
- [ ] Ghi mọi thay đổi so với protocol ban đầu.

### Sau khi chạy

- [ ] Tính effect size và độ biến thiên qua seed/run.
- [ ] Dùng khoảng tin cậy/kiểm định phù hợp với đơn vị độc lập.
- [ ] Báo per-class/group metrics và confusion matrix khi cần.
- [ ] Đánh giá trade-off latency, memory và metric ứng dụng.
- [ ] Phân biệt statistical significance với practical significance.
- [ ] Công bố negative results và số lần thử quan trọng.
- [ ] Chỉ mở test sau khi đã chốt lựa chọn trên validation.
- [ ] Kết luận trong đúng phạm vi dữ liệu và protocol đã kiểm tra.

## 21. Ghi nhớ cốt lõi

Một thí nghiệm deep learning có giá trị bắt đầu từ **câu hỏi có thể kiểm tra**, không phải từ việc chọn sẵn kiến trúc đang thịnh hành. Hãy chuyển câu hỏi thành giả thuyết và estimand, chọn baseline hợp lý, xác định đơn vị độc lập, metric chính, cách chia dữ liệu và ngân sách so sánh. Sau đó mới triển khai, chạy nhiều seed phù hợp, phân tích effect size và khoảng bất định, rồi đưa ra kết luận có giới hạn rõ ràng.

Trong **AI_DEEP_LEARNING**, một phép so sánh CNN–Transformer, SGD–Adam, CE–Focal, Mixup–CutMix hay hai cách học biểu diễn chỉ thuyết phục khi **sự khác biệt quan sát được gắn với câu hỏi đã định, các yếu tố gây nhiễu được kiểm soát hoặc ghi nhận, và kết quả được đánh giá trên dữ liệu chưa tham gia lựa chọn**. Thiết kế tốt giúp tiết kiệm compute, tránh kết luận sai và biến mỗi lần huấn luyện thành bằng chứng có thể kiểm tra, thay vì chỉ là một con số trên log.
