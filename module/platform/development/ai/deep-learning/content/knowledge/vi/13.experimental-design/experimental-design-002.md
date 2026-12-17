# Xây dựng baseline đủ mạnh và mô hình đối chứng phù hợp

Một kết quả học sâu chỉ có ý nghĩa khi ta biết nó **tốt hơn điều gì, trong điều kiện nào và với mức độ chắc chắn ra sao**. Một mô hình đạt accuracy 92% có thể là tiến bộ lớn nếu baseline phù hợp chỉ đạt 80%, nhưng có thể không tạo thêm giá trị nếu một mô hình đơn giản, được tối ưu đúng cách, đã đạt 93%. Vì vậy, thiết kế thực nghiệm phải bắt đầu từ việc xây dựng **baseline đủ mạnh** và lựa chọn **mô hình đối chứng (comparator)** phù hợp với câu hỏi nghiên cứu.

Bài học thuộc chương **Thiết kế thực nghiệm** của module **AI_DEEP_LEARNING**. Phạm vi module bao gồm thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào cách tổ chức phép so sánh sao cho công bằng, có thể tái lập và hỗ trợ kết luận đáng tin cậy.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt baseline, mô hình đối chứng, ablation, oracle và mô hình hiện hành trong một nghiên cứu.
2. Xây dựng baseline đơn giản nhưng có năng lực cạnh tranh, thay vì chọn một đối thủ yếu để làm nổi bật mô hình mới.
3. Chọn comparator phù hợp với câu hỏi về kiến trúc, loss, biểu diễn, dữ liệu hoặc optimizer.
4. Kiểm soát dữ liệu, chia tập, tiền xử lý, ngân sách huấn luyện và ngân sách tuning giữa các phương pháp.
5. Đánh giá kết quả bằng nhiều seed, độ bất định, effect size và phép so sánh ghép cặp khi thích hợp.
6. Chọn baseline đặc thù cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
7. Viết báo cáo thực nghiệm có đủ thông tin để người khác tái lập và hiểu giới hạn của kết luận.

## 1. Baseline và comparator là gì?

**Baseline** là phương pháp tham chiếu dùng để xác định mức hiệu quả mà một nghiên cứu cần vượt qua hoặc giải thích. **Comparator** là mô hình/phương pháp được đặt cạnh phương pháp đang nghiên cứu để kiểm tra một giả thuyết cụ thể. Một baseline có thể đồng thời là comparator, nhưng không phải mọi comparator đều là baseline chính.

Ví dụ, nghiên cứu đề xuất một kiến trúc Transformer cho dự báo chuỗi thời gian:

- Persistence/last-value là baseline ngây thơ để xác định mức dự báo tối thiểu.
- Seasonal naive là baseline phù hợp hơn nếu dữ liệu có mùa vụ.
- Linear model hoặc mô hình tuyến tính chuyên biệt là baseline đơn giản nhưng có thể rất cạnh tranh.
- Một kiến trúc dự báo đã được công nhận trong cùng thiết lập là comparator mạnh.
- Phiên bản Transformer bỏ attention hoặc bỏ positional encoding là comparator ablation để kiểm tra thành phần mới.

Nếu chỉ so mô hình mới với persistence, kết quả có thể cho thấy mô hình học được điều gì đó, nhưng **chưa đủ để chứng minh kiến trúc mới tốt hơn các phương pháp hiện có**.

### 1.1. Các loại baseline và mô hình đối chứng

| Loại | Mục đích | Ví dụ |
|---|---|---|
| **Baseline ngây thơ (naive)** | Kiểm tra mô hình có vượt một quy tắc đơn giản hay không | Dự báo giá trị cuối cùng; dự đoán lớp phổ biến nhất. |
| **Baseline đơn giản (simple)** | Cung cấp tham chiếu ít tham số, dễ tái lập | Logistic regression, linear regression, TF-IDF + linear classifier. |
| **Baseline mạnh (strong)** | Đối chiếu với phương pháp đã được tối ưu hợp lý và phù hợp bài toán | ResNet được huấn luyện đúng recipe; gradient boosting cho dữ liệu bảng. |
| **Comparator hiện hành (state-of-practice)** | So sánh với phương pháp phổ biến hoặc được triển khai trong lĩnh vực | Kiến trúc, thư viện hoặc hệ thống đang được dùng rộng rãi. |
| **Comparator ablation** | Đo tác động của một thành phần trong mô hình đề xuất | Bỏ residual connection, bỏ augmentation hoặc thay loss. |
| **Comparator chi phí** | Đánh giá trade-off chất lượng với tài nguyên | Mô hình nhỏ hơn, inference nhanh hơn, bộ nhớ thấp hơn. |
| **Oracle / upper bound** | Ước lượng giới hạn trong điều kiện giả định lý tưởng | Dùng nhãn thật hoặc thông tin tương lai để xây giới hạn lý thuyết, không phải đối thủ triển khai thực tế. |

Một nghiên cứu tốt thường dùng **nhiều baseline có vai trò bổ sung**: một mốc đơn giản, một phương pháp mạnh và một comparator sát với giả thuyết. Không cần đưa mọi mô hình từng được công bố vào một bảng nếu chúng không cùng điều kiện hoặc không liên quan đến câu hỏi.

### 1.2. Baseline không có nghĩa là mô hình yếu

Baseline phải được triển khai đúng và được tuning hợp lý. Nếu mô hình tuyến tính được dùng làm baseline, cần chuẩn hóa đặc trưng khi phù hợp, chọn regularization trên validation và kiểm tra mất cân bằng lớp. Nếu dùng CNN baseline, phải huấn luyện đủ lâu, dùng augmentation phù hợp và chọn checkpoint theo cùng quy tắc.

Một baseline cố tình thiếu tuning, dùng split bất lợi hoặc cấu hình lỗi sẽ làm so sánh mất giá trị. Kết luận “mô hình mới tăng 10 điểm” không đáng tin nếu baseline chưa được chạy đúng.

## 2. Bắt đầu từ câu hỏi nghiên cứu

Trước khi chọn comparator, hãy viết một câu hỏi có thể kiểm chứng. Câu hỏi càng rõ, phạm vi so sánh càng dễ xác định.

Ví dụ:

| Câu hỏi chưa rõ | Câu hỏi thực nghiệm có thể kiểm chứng |
|---|---|
| Mô hình A có tốt hơn không? | Trên cùng split và ngân sách huấn luyện, A có giảm MAE dự báo 24 bước tới so với seasonal naive và mô hình tuyến tính không? |
| Loss mới có hiệu quả không? | Khi giữ nguyên kiến trúc, dữ liệu và optimizer, thay cross-entropy bằng loss mới có cải thiện macro-F1 trên nhóm lớp hiếm không? |
| Attention có cần thiết không? | Với cùng backbone, số tham số gần tương đương và cùng ngân sách tuning, nhánh attention có cải thiện metric so với phép trộn tuyến tính không? |
| Augmentation có ích không? | Với cùng kiến trúc và seed, chính sách augmentation mới có cải thiện validation/test performance mà không làm tăng lỗi ở nhóm dữ liệu cụ thể không? |
| Optimizer nào nhanh hơn? | Với cùng phần cứng và điều kiện đo, optimizer nào đạt ngưỡng validation đã định trước trong thời gian ngắn hơn, đồng thời giữ chất lượng cuối cùng? |

Một câu hỏi tốt nêu được:

- **Đối tượng:** kiến trúc, loss, optimizer, biểu diễn hay pipeline nào đang được kiểm tra?
- **Tác động mong đợi:** metric, tốc độ, bộ nhớ, độ bền vững hay khả năng tổng quát hóa?
- **Điều kiện:** tập dữ liệu, split, ngân sách, thiết bị và quy tắc đánh giá.
- **Phạm vi kết luận:** một dataset, một miền dữ liệu hay nhiều miền?

Không nên bắt đầu bằng việc chọn mô hình mới rồi tìm một baseline yếu để so. Hãy bắt đầu từ giả thuyết và xác định những comparator có khả năng bác bỏ giả thuyết đó.

## 3. Quy trình xây dựng baseline đủ mạnh

Một baseline tốt thường được xây theo thứ tự từ đơn giản đến cạnh tranh, để hiểu dữ liệu trước khi mở rộng mô hình.

### 3.1. Bước 1 — Xác định bài toán và metric

Làm rõ:

- Đầu vào và đầu ra thực sự là gì?
- Một mẫu là ảnh, đoạn âm thanh, câu, cửa sổ thời gian, nút hay toàn bộ đồ thị?
- Nhãn là nhị phân, đa lớp, đa nhãn, liên tục hay cấu trúc?
- Dự đoán tại thời điểm nào, với thông tin nào đã có?
- Metric nào phản ánh mục tiêu ứng dụng?

Ví dụ phân loại nhị phân mất cân bằng, accuracy có thể gây hiểu nhầm. Baseline nên được đánh giá bằng precision, recall, F1, PR-AUC hoặc metric chi phí phù hợp. Với dự báo chuỗi thời gian, cần đánh giá đúng horizon và tránh trộn thứ tự thời gian.

### 3.2. Bước 2 — Tạo baseline ngây thơ

Baseline ngây thơ giúp phát hiện lỗi pipeline và xác định mức tham chiếu thấp nhất:

- Phân loại: lớp phổ biến nhất, dự đoán ngẫu nhiên theo tỷ lệ lớp.
- Hồi quy: dự đoán trung bình train hoặc một hằng số phù hợp.
- Dự báo chuỗi thời gian: giá trị gần nhất, seasonal naive.
- Retrieval: xếp hạng theo độ phổ biến hoặc tần suất.
- GNN: dự đoán lớp phổ biến, hoặc một phương pháp chỉ dùng đặc trưng nút mà không message passing.

Nếu mô hình phức tạp không vượt baseline ngây thơ, cần kiểm tra dữ liệu, nhãn, split, loss và huấn luyện trước khi mở rộng kiến trúc.

### 3.3. Bước 3 — Xây baseline đơn giản nhưng có tuning

Baseline đơn giản có thể là mô hình tuyến tính, cây quyết định, gradient boosting hoặc một mạng nhỏ. Hãy chọn phương pháp phù hợp với cấu trúc dữ liệu và xây dựng pipeline đúng.

Ví dụ:

- Logistic regression với chuẩn hóa và regularization cho dữ liệu vector.
- TF-IDF + linear SVM hoặc logistic regression cho phân loại văn bản.
- Linear/MLP với lag features cho chuỗi thời gian.
- MLP chỉ dùng đặc trưng nút cho bài toán node classification.
- CNN nhỏ hoặc ResNet chuẩn cho phân loại ảnh.

Baseline đơn giản có giá trị vì dễ hiểu, dễ chạy nhiều seed và thường tiết lộ liệu độ phức tạp của mô hình mới có thực sự cần thiết.

### 3.4. Bước 4 — Thêm baseline mạnh hoặc phương pháp chuẩn của lĩnh vực

Một baseline mạnh cần được lựa chọn từ những phương pháp:

1. Có cùng mục tiêu dự đoán và giao thức dữ liệu.
2. Được đánh giá trên benchmark hoặc điều kiện có thể đối chiếu.
3. Có triển khai đủ tin cậy và có thể tái lập.
4. Có khả năng cạnh tranh trong bối cảnh hiện tại, không chỉ nổi tiếng về mặt lịch sử.
5. Có ngân sách tuning hợp lý.

Nếu một phương pháp chuẩn đòi hỏi pretrained weights, dữ liệu bổ sung hoặc phần cứng lớn, hãy ghi rõ điều kiện đó. Không so một mô hình được pretrained trên tập rất lớn với một baseline train from scratch rồi kết luận chênh lệch đến từ kiến trúc.

### 3.5. Bước 5 — Kiểm tra baseline đã đủ mạnh chưa

Một baseline được xem là sẵn sàng khi:

- Pipeline dữ liệu và metric đã được xác minh.
- Hyperparameter quan trọng đã được chọn trên validation.
- Đã thử ngân sách huấn luyện hợp lý, không dừng quá sớm.
- Có kết quả qua nhiều seed hoặc ít nhất có kế hoạch đo biến thiên.
- Không có lỗi hiển nhiên như target leakage, sai chuẩn hóa hoặc class imbalance bị bỏ qua.
- Có thể tái tạo lại kết quả từ config, seed, phiên bản dữ liệu và checkpoint.

Không có tiêu chí “đủ mạnh” tuyệt đối. Mức độ cần thiết phụ thuộc mục tiêu nghiên cứu, nhưng tối thiểu phải tránh comparator yếu do lỗi triển khai hoặc thiếu tuning.

## 4. Chọn comparator theo giả thuyết

**Comparator phù hợp** là mô hình mà nếu kết quả thay đổi, ta có thể diễn giải thay đổi đó theo giả thuyết đang kiểm tra.

### 4.1. So sánh kiến trúc

Nếu giả thuyết là “attention cải thiện khả năng kết hợp ngữ cảnh”, hãy giữ càng nhiều yếu tố khác càng tốt:

- Cùng đầu vào, embedding dimension và dữ liệu.
- Cùng loss, optimizer và lịch huấn luyện.
- Thay attention bằng phép trộn đơn giản phù hợp.
- Báo số tham số, FLOPs hoặc throughput để giải thích chênh lệch chi phí.
- Có thể thêm baseline kiến trúc đã được công nhận để đánh giá năng lực cạnh tranh.

Nếu thay đồng thời attention, số tầng, số tham số, augmentation và optimizer, kết quả không cho biết yếu tố nào tạo khác biệt.

### 4.2. So sánh loss function

Để kiểm tra loss mới:

- Giữ kiến trúc, dữ liệu, split, optimizer và ngân sách giống nhau.
- Kiểm tra reduction, class weights, ignore mask và mẫu số của từng loss.
- Tuning learning rate hợp lý cho từng loss nếu scale gradient khác nhau; ghi rõ đây là tuning cần thiết.
- Đánh giá cả metric mục tiêu, calibration hoặc metric theo nhóm nếu loss thay đổi phân phối xác suất.
- Không thay đổi threshold theo test để làm đẹp kết quả.

Loss có scale khác nhau có thể khiến cùng learning rate không còn công bằng. Điều chỉnh learning rate riêng là hợp lý, nhưng phải có cùng ngân sách tuning.

### 4.3. So sánh optimizer

Với optimizer mới, nên giữ kiến trúc, khởi tạo, split, loss, batch size và ngân sách cố định; tuning learning rate riêng cho từng optimizer. Nếu optimizer có state, lưu và khôi phục state khi resume.

Có thể báo cáo cả:

- Metric sau cùng một số bước cập nhật.
- Metric sau cùng thời gian thực.
- Thời gian đạt một ngưỡng chất lượng đã xác định.
- Bộ nhớ, throughput và độ ổn định.

Các cách so sánh trả lời câu hỏi khác nhau. Cùng số epoch có thể không tương đương nếu batch size khác; cùng số bước có thể không tương đương nếu mỗi bước xử lý số mẫu khác nhau.

### 4.4. So sánh biểu diễn hoặc tiền xử lý

Nếu kiểm tra tokenizer, encoder, spectrogram hoặc feature extractor:

- Tách rõ pretrained encoder và phần head.
- Ghi phiên bản tokenizer/encoder và dữ liệu pretraining nếu biết.
- So sánh cùng tập mẫu và quy tắc chia.
- Phân biệt thay đổi biểu diễn với thay đổi nguồn dữ liệu.
- Kiểm tra liệu baseline có được hưởng lợi từ cùng thông tin đầu vào hay không.

Một mô hình mới nhận thêm metadata hoặc dữ liệu ngoài trong khi baseline không có sẽ không phải so sánh thuần kiến trúc.

### 4.5. Ma trận comparator

| Giả thuyết | Comparator chính | Kiểm soát quan trọng |
|---|---|---|
| Kiến trúc residual mới tốt hơn | Residual backbone chuẩn và phiên bản bỏ thành phần mới | Số tầng, width, tham số, FLOPs, initialization |
| Loss mới tốt hơn | Loss phổ biến trên cùng output head | Reduction, class weight, mask, learning rate |
| Optimizer mới tốt hơn | SGD/AdamW hoặc optimizer chuẩn của lĩnh vực | Tuning budget, số bước, batch size, scheduler |
| Biểu diễn mới tốt hơn | Encoder/feature baseline phù hợp | Dữ liệu pretraining, tokenizer, preprocessing |
| Augmentation mới tốt hơn | Không augmentation và augmentation chuẩn | Dữ liệu, seed, số lần biến đổi, split |
| Model nhỏ hơn nhưng vẫn đủ tốt | Model lớn làm mốc chất lượng và baseline hiệu quả | Latency, throughput, memory, chất lượng trên cùng test |

## 5. Công bằng trong dữ liệu và phép chia

Một comparator chỉ có ý nghĩa khi tất cả mô hình được đánh giá trên **cùng định nghĩa dữ liệu**.

### 5.1. Cố định dataset version và split

Ghi rõ:

- Dataset ID/version hoặc snapshot bất biến.
- Phiên bản nhãn, schema và cách lọc dữ liệu.
- Danh sách hoặc quy tắc split train/validation/test.
- Seed dùng để tạo split nếu có.
- Các ID nhóm hoặc mốc thời gian cần thiết để tránh rò rỉ.
- Phiên bản preprocessing và augmentation.

Với ảnh, có thể phải chia theo bệnh nhân hoặc thiết bị; với âm thanh, theo người nói hoặc phiên ghi; với văn bản, theo tài liệu hoặc nguồn; với chuỗi thời gian, theo thời gian; với đồ thị, theo node/edge/time tùy thiết lập inductive hoặc transductive.

### 5.2. Tránh leakage

Các ví dụ rò rỉ:

- Chuẩn hóa đặc trưng bằng thống kê tính trên cả train và test.
- Cắt nhiều đoạn từ cùng một bản ghi âm rồi để đoạn gần trùng ở cả train và test.
- Dùng cửa sổ thời gian tương lai để tạo feature cho dự báo quá khứ.
- Để nút/cạnh test lộ nhãn hoặc thông tin không được phép trong thiết lập inductive.
- Dùng test để chọn threshold, checkpoint hoặc hyperparameter.

Một baseline yếu vì bị rò rỉ hoặc baseline mới mạnh vì được phép nhìn thông tin test đều làm kết quả không còn đáng tin. Kiểm soát leakage phải giống nhau và phù hợp với mục tiêu triển khai.

### 5.3. Tiền xử lý và augmentation

Không nhất thiết mọi mô hình phải dùng đúng một phép biến đổi đầu vào nếu kiến trúc yêu cầu định dạng khác. Tuy nhiên, cần đảm bảo **thông tin nguồn và điều kiện sử dụng** tương đương.

Ví dụ, CNN nhận ảnh resize 224×224 còn ViT nhận patch embedding từ cùng ảnh gốc; đây là khác biệt kiến trúc hợp lệ. Nhưng nếu ViT nhận ảnh độ phân giải cao hơn hoặc dữ liệu bổ sung không được ghi nhận, so sánh không còn chỉ là kiến trúc.

Ghi rõ mọi bước: resize, normalization, crop, tokenizer, sample rate, spectrogram window, missing-value imputation, graph construction và augmentation. Các tham số học từ dữ liệu phải fit trên train trong giao thức thông thường rồi áp dụng lên validation/test.

## 6. Công bằng trong tuning và ngân sách huấn luyện

Một lỗi thường gặp là dành hàng trăm cấu hình để tuning mô hình mới, nhưng dùng cấu hình mặc định cho baseline. Ngược lại, một phương pháp chuẩn được tuning quá kỹ còn mô hình mới chỉ chạy một lần cũng làm so sánh thiếu cân bằng.

### 6.1. Ngân sách tuning

Có thể định nghĩa ngân sách tuning bằng:

- Số cấu hình thử (trials).
- Tổng GPU/CPU hours.
- Tổng số phép đánh giá validation.
- Thời gian của chuyên gia hoặc chi phí tính toán.
- Phương pháp tìm kiếm: grid, random, Bayesian, successive halving.

Không phải mọi mô hình phải có đúng cùng số trial nếu chi phí mỗi trial khác nhau; nhưng phải nêu rõ quy tắc phân bổ. Một baseline mạnh cần có cơ hội tuning đủ để tìm được vùng hyperparameter hợp lý.

### 6.2. Ngân sách huấn luyện

Các tiêu chí ngân sách thường gặp:

| Tiêu chí | Khi nào hữu ích | Giới hạn |
|---|---|---|
| Cùng số epoch | Dataset và batch size giống nhau | Không phản ánh chi phí nếu số bước/epoch khác. |
| Cùng số optimizer steps | So sánh tiến trình cập nhật | Mỗi step có thể xử lý số mẫu/token khác nhau. |
| Cùng số mẫu/token đã xử lý | So sánh lượng dữ liệu nhìn thấy | Chi phí mỗi mẫu có thể khác do kiến trúc. |
| Cùng FLOPs hoặc ước lượng compute | So sánh hiệu quả tính toán | FLOPs ước lượng có thể không phản ánh latency thực. |
| Cùng wall-clock time | Đánh giá trong ngân sách triển khai | Phụ thuộc phần cứng, tối ưu kernel, tải hệ thống. |
| Cùng ngân sách tuning + training | So sánh tổng chi phí tìm được mô hình | Cần đo và báo cả hai phần riêng. |

Một nghiên cứu nên chọn tiêu chí chính theo câu hỏi và có thể báo thêm các tiêu chí bổ sung. Ví dụ, nếu quan tâm “mô hình nào học tốt hơn sau cùng lượng dữ liệu”, hãy so theo số token đã xử lý. Nếu quan tâm “mô hình nào đạt yêu cầu trong một giờ”, hãy so wall-clock time trên phần cứng xác định.

### 6.3. Batch size và số bước cập nhật

Nếu batch size là \(B\) và số optimizer step là \(S\), số mẫu xử lý xấp xỉ \(B\times S\) (bỏ qua batch cuối, sampling lặp và augmentation). Hai run có cùng số step nhưng batch size khác nhau đã nhìn thấy lượng mẫu khác nhau.

Gradient accumulation có thể tạo effective batch size lớn hơn, nhưng không phải lúc nào tương đương batch lớn do BatchNorm, in-batch negatives hoặc loss liên kết giữa mẫu. Cần ghi rõ:

- Microbatch size.
- Số bước accumulation.
- Effective batch size.
- Quy tắc reduction của loss.
- Số optimizer step thực tế.

### 6.4. Early stopping và checkpoint selection

Cần định nghĩa trước:

- Metric nào dùng chọn checkpoint?
- Đánh giá validation mỗi bao nhiêu bước/epoch?
- Patience và min_delta là bao nhiêu?
- Có giới hạn số bước hoặc thời gian tối đa không?
- Nếu metric bằng nhau thì chọn checkpoint nào?

Mỗi comparator phải được hưởng cùng quy tắc chọn checkpoint. Không nên chọn checkpoint theo accuracy cho một mô hình và theo loss cho mô hình khác nếu mục tiêu so sánh là cùng metric, trừ khi có lý do đã nêu trước.

## 7. Hyperparameter tuning và validation không thiên lệch

Tập validation được dùng để lựa chọn cấu hình, vì vậy kết quả tốt nhất trên validation có thể lạc quan hơn hiệu năng thật do đã thử nhiều cấu hình.

### 7.1. Quy trình ba tập

- **Train:** dùng để cập nhật tham số mô hình.
- **Validation:** dùng chọn hyperparameter, checkpoint, threshold và quyết định mô hình.
- **Test:** dùng đánh giá cuối cùng sau khi đã chốt quy trình.

Nếu test được dùng nhiều lần để chọn kiến trúc hoặc tuning, nó dần trở thành validation và không còn là ước lượng độc lập cuối cùng.

### 7.2. Nested validation khi tuning nhiều

Với dữ liệu đủ lớn, có thể dùng outer split để đánh giá tổng quát và inner split để tuning. Mỗi outer fold giữ lại dữ liệu chưa tham gia lựa chọn hyperparameter. Cách này tốn compute nhưng giảm thiên lệch do lựa chọn mô hình.

Với chuỗi thời gian, dùng rolling-origin hoặc expanding-window validation; không xáo trộn ngẫu nhiên nếu mục tiêu là dự báo tương lai. Với dữ liệu nhóm, dùng group-aware split để tránh cùng thực thể xuất hiện ở train và validation.

### 7.3. Không nhất thiết tuning mọi tham số như nhau

Một số hyperparameter chỉ tồn tại ở một kiến trúc, chẳng hạn số head của attention. Cần phân bổ ngân sách đủ để tìm vùng hợp lý cho từng mô hình, đồng thời báo:

- Không gian tìm kiếm.
- Số trial thực tế.
- Tiêu chí chọn.
- Thời gian/compute.
- Seed trong quá trình tuning.
- Cách xử lý trial lỗi hoặc hết thời gian.

Công bằng không có nghĩa mọi phương pháp phải dùng cùng một giá trị learning rate. Công bằng nghĩa là **mỗi phương pháp được điều chỉnh phù hợp trong một quy trình có kiểm soát và minh bạch**.

## 8. Độ bất định: nhiều seed, confidence interval và effect size

Một lần chạy có thể khác do khởi tạo, thứ tự minibatch, augmentation, dropout hoặc các phép toán không quyết định. Do đó, một con số duy nhất không mô tả đầy đủ độ ổn định.

### 8.1. Báo cáo nhiều seed

Giả sử metric của một mô hình qua \(n\) seed là \(m_1,\ldots,m_n\). Trung bình mẫu:

\[
\bar m=\frac1n\sum_{i=1}^{n}m_i.
\]

Độ lệch chuẩn mẫu:

\[
s_m=
\sqrt{\frac{1}{n-1}
\sum_{i=1}^{n}(m_i-\bar m)^2}.
\]

Báo cáo thường có dạng:

\[
\boxed{\bar m\pm s_m}
\]

với chú thích rõ \(s_m\) là độ lệch chuẩn giữa các run, không phải sai số chuẩn hoặc confidence interval.

Nếu có ít seed, ước lượng độ biến thiên còn chưa ổn định; hãy nêu số run và không phóng đại độ chắc chắn.

### 8.2. So sánh ghép cặp cùng seed

Nếu A và B được chạy với cùng các seed, có thể tính chênh lệch theo từng seed:

\[
d_i=m_i^{(A)}-m_i^{(B)}.
\]

Sau đó báo:

\[
\bar d=\frac1n\sum_i d_i,\qquad
s_d=\sqrt{\frac1{n-1}\sum_i(d_i-\bar d)^2}.
\]

Phân tích chênh lệch ghép cặp có thể giảm ảnh hưởng của biến thiên seed chung, nhưng chỉ có ý nghĩa nếu các run thực sự được ghép theo điều kiện tương ứng. Nếu metric “cao hơn là tốt hơn”, dấu của \(d_i\) cần được diễn giải nhất quán.

### 8.3. Confidence interval không đồng nghĩa độ lệch chuẩn

**Confidence interval (CI)** mô tả bất định của một đại lượng ước lượng theo một thủ tục thống kê và giả định cụ thể. CI trên test samples và CI qua seed trả lời hai câu hỏi khác nhau:

- **Bootstrap trên test examples:** bất định do lấy mẫu test, với mô hình/checkpoint đã cố định.
- **Biến thiên qua seed:** bất định do quá trình huấn luyện ngẫu nhiên và lựa chọn khởi tạo.
- **Nhiều dataset/domain:** độ ổn định qua miền dữ liệu; không thể thay bằng nhiều seed trên cùng một dataset.

Không nên gộp các nguồn bất định này thành một con số mà không giải thích.

### 8.4. Bootstrap ghép cặp cho metric trên test

Khi hai mô hình dự đoán trên **cùng các mẫu test**, có thể bootstrap theo đơn vị độc lập phù hợp:

1. Lấy mẫu lại các ID test có hoàn lại.
2. Tính metric của A và B trên cùng tập ID được lấy.
3. Tính chênh lệch metric A–B.
4. Lặp nhiều lần để tạo phân phối bootstrap.
5. Dùng các quantile thích hợp làm khoảng tin cậy, ví dụ percentile CI 95%.

Nếu dữ liệu có nhiều mẫu thuộc cùng bệnh nhân, người nói, tài liệu hoặc đồ thị, đơn vị bootstrap có thể cần là **nhóm** thay vì từng hàng độc lập. Với chuỗi thời gian, cần cân nhắc block bootstrap hoặc thiết kế phù hợp với phụ thuộc theo thời gian.

Bootstrap không khắc phục leakage, test set không đại diện hoặc thay đổi cách tính metric. Nó chỉ lượng hóa bất định theo thiết kế lấy mẫu đã chọn.

### 8.5. Effect size và ý nghĩa thực tế

Một chênh lệch nhỏ có thể có p-value thấp khi số mẫu rất lớn, nhưng chưa chắc đáng triển khai. Ngược lại, chênh lệch có ý nghĩa thực tế nhưng CI rộng có thể cần thêm dữ liệu.

Hãy báo:

- Chênh lệch metric tuyệt đối (ví dụ +1.2 điểm phần trăm).
- Chênh lệch tương đối nếu có ý nghĩa và mẫu số rõ.
- CI hoặc độ biến thiên.
- Chi phí tăng thêm (latency, bộ nhớ, compute).
- Ngưỡng cải thiện tối thiểu có ý nghĩa với ứng dụng.

Không chỉ báo “p < 0.05” rồi kết luận mô hình tốt hơn trong mọi tình huống.

## 9. Baseline phù hợp theo từng miền dữ liệu

Một baseline tốt phụ thuộc vào **cấu trúc dữ liệu và câu hỏi**. Dưới đây là những lựa chọn khởi đầu; không phải danh sách bắt buộc cho mọi nghiên cứu.

### 9.1. Ảnh và video

| Bài toán | Baseline nên cân nhắc | Comparator mạnh hơn |
|---|---|---|
| Phân loại ảnh | Majority class, linear classifier trên đặc trưng, CNN nhỏ | ResNet hoặc backbone chuẩn được huấn luyện đúng recipe |
| Detection | Detector đơn giản hoặc cấu hình chuẩn của benchmark | Detector hiện đại có cùng protocol và pretrained condition |
| Segmentation | FCN/U-Net cơ bản, metric per-class | U-Net/DeepLab/Transformer segmentation tùy miền |
| Video classification | Frame sampling + CNN/temporal pooling | 3D CNN hoặc video Transformer |

Kiểm soát quan trọng: resize/crop, normalization, augmentation, pretrained weights, độ phân giải, số frame, split theo đối tượng/địa điểm và metric (top-1, macro-F1, mAP, IoU/Dice).

### 9.2. Âm thanh và tiếng nói

| Bài toán | Baseline nên cân nhắc | Comparator mạnh hơn |
|---|---|---|
| Phân loại âm thanh | Log-Mel + linear/MLP hoặc CNN | CNN/CRNN/Transformer audio |
| Nhận dạng tiếng nói | Hệ thống acoustic/language baseline phù hợp, CTC đơn giản | Encoder-decoder hoặc Transformer ASR |
| Speaker recognition | Embedding baseline với metric learning | Kiến trúc speaker embedding chuẩn |

Kiểm soát: sample rate, channel, loudness normalization, segmentation, window/hop, feature extractor, transcript normalization, speaker split và WER/CER hoặc macro-F1. Không để các đoạn cắt từ cùng người nói/bản ghi lọt vào nhiều split nếu mục tiêu là tổng quát hóa sang người nói mới.

### 9.3. Văn bản và ngôn ngữ

| Bài toán | Baseline nên cân nhắc | Comparator mạnh hơn |
|---|---|---|
| Phân loại văn bản | Bag-of-words/TF-IDF + logistic regression hoặc linear SVM | CNN/RNN/Transformer pretrained |
| Semantic retrieval | BM25 hoặc TF-IDF cosine | Dense bi-encoder, reranker |
| Sequence labeling | CRF hoặc BiLSTM-CRF | Transformer token classifier |
| Sinh văn bản | N-gram/decoder baseline phù hợp | Transformer language model |

Kiểm soát: tách theo tài liệu/nguồn khi có trùng lặp, tokenizer, ngôn ngữ, normalization, pretrained corpus, độ dài context, metric (macro-F1, recall@k, MRR, nDCG, perplexity) và cách xử lý câu dài.

### 9.4. Chuỗi thời gian

| Bài toán | Baseline nên cân nhắc | Comparator mạnh hơn |
|---|---|---|
| Dự báo một bước | Last value / persistence | Linear, ARIMA hoặc mô hình học sâu |
| Có mùa vụ | Seasonal naive | Seasonal statistical model, TCN, Transformer |
| Nhiều biến | Linear regression/VAR hoặc MLP lag features | TCN, RNN, Transformer |
| Anomaly detection | Ngưỡng thống kê hoặc detector đơn giản | Autoencoder, forecasting residual, model chuyên biệt |

Kiểm soát: thời điểm split, forecast horizon, covariates có sẵn tại thời điểm dự báo, missing values, timezone, rolling features và metric theo horizon. Một baseline seasonal naive rất quan trọng nếu dữ liệu có chu kỳ; chỉ so với last value có thể tạo lợi thế giả cho mô hình mới.

### 9.5. Đồ thị

| Bài toán | Baseline nên cân nhắc | Comparator mạnh hơn |
|---|---|---|
| Node classification | Majority class, MLP chỉ dùng node features | Label propagation, GCN, GraphSAGE, GAT |
| Link prediction | Common neighbors/Jaccard hoặc heuristic phù hợp | Embedding model, GNN encoder-decoder |
| Graph classification | MLP trên graph-level features hoặc pooling đơn giản | GIN, GCN, Graph Transformer |
| Dynamic graph | Heuristic theo lịch sử và tần suất cạnh | Temporal graph network |

Kiểm soát: graph snapshot, node/edge split, negative sampling, transductive/inductive setting, thời điểm cắt dữ liệu và việc dùng cấu trúc test. Một GNN không nên được so với MLP mà vô tình được cung cấp thêm thông tin nhãn hoặc cạnh tương lai.

## 10. Ví dụ thực hành: lập protocol so sánh ba mô hình

Giả sử mục tiêu là phân loại văn bản thành một trong bốn chủ đề. Ta muốn kiểm tra liệu một Transformer fine-tuned có đáng dùng hơn baseline tuyến tính TF-IDF và một BiLSTM hay không.

### 10.1. Định nghĩa nghiên cứu

- **Dataset:** một phiên bản dữ liệu cố định, 4 lớp, cùng quy tắc loại mẫu lỗi.
- **Split:** train/validation/test cố định, nhóm theo tài liệu nguồn để giảm leakage.
- **Metric chính:** macro-F1 do lớp có thể mất cân bằng.
- **Metric phụ:** accuracy, per-class F1, latency và bộ nhớ.
- **Câu hỏi:** Transformer có cải thiện macro-F1 đủ lớn để biện minh chi phí suy luận cao hơn không?

### 10.2. Các comparator

| Run | Mô hình | Vai trò |
|---|---|---|
| A | Majority class | Baseline ngây thơ |
| B | TF-IDF + Logistic Regression | Baseline đơn giản, có tuning |
| C | BiLSTM với embedding cố định | Baseline neural sequence |
| D | Transformer pretrained fine-tuning | Mô hình đang nghiên cứu |

Tất cả dùng cùng ID split và nhãn. TF-IDF fit vocabulary/IDF trên train; Transformer dùng tokenizer phiên bản đã ghi; không có mô hình nào được phép truy cập test khi tuning.

### 10.3. Ngân sách tuning minh họa

| Run | Tham số cần tuning | Quy tắc ngân sách |
|---|---|---|
| A | Không có hoặc chỉ tỷ lệ lớp | Không cần tuning mô hình |
| B | C, n-gram range, min_df | Số trial validation đã định trước |
| C | Hidden size, dropout, learning rate | Cùng số trial và giới hạn thời gian hợp lý |
| D | Learning rate, batch size, warmup, weight decay | Cùng giới hạn trial/compute đã công bố |

Không nên bắt mọi mô hình dùng cùng learning rate hoặc cùng số epoch nếu điều đó khiến một phương pháp không được huấn luyện đúng. Thay vào đó, công bố **không gian tìm kiếm và ngân sách** rồi báo chi phí tuning.

### 10.4. Bảng kết quả giả định để minh họa cách đọc

Các số dưới đây là **dữ liệu giả định**, chỉ dùng để minh họa cách trình bày:

| Run | Macro-F1 (mean ± SD, 5 seeds) | Latency/mẫu (ms) | Peak memory (GB) |
|---|---:|---:|---:|
| A: Majority | 0.210 ± 0.000 | 0.01 | 0.1 |
| B: TF-IDF + LR | 0.742 ± 0.006 | 0.08 | 0.3 |
| C: BiLSTM | 0.761 ± 0.012 | 0.42 | 1.1 |
| D: Transformer | 0.789 ± 0.008 | 1.80 | 3.2 |

Cách diễn giải thận trọng:

- Transformer có macro-F1 trung bình cao nhất trong bảng giả định.
- Chênh lệch với BiLSTM là \(0.028\), tức 2.8 điểm phần trăm trên thang 0–1.
- Latency và bộ nhớ cao hơn; cần xác định mức tăng đó có phù hợp ứng dụng hay không.
- SD qua 5 seeds mô tả biến thiên giữa run, không phải CI trên test examples.
- Cần xem per-class F1, lỗi theo nhóm, CI của chênh lệch và kiểm tra test theo protocol đã chốt trước khi kết luận.

Không nên diễn giải bảng giả định như bằng chứng Transformer luôn tốt hơn. Với dữ liệu nhỏ, TF-IDF + Logistic Regression có thể cạnh tranh hoặc vượt mô hình lớn nếu tuning và split phù hợp.

## 11. Ablation study: xác định thành phần nào tạo ra cải thiện

Baseline trả lời “mô hình đề xuất có tốt hơn phương pháp tham chiếu không?”. **Ablation study** trả lời “thành phần nào trong mô hình đề xuất tạo ra khác biệt?”.

Giả sử mô hình mới có ba thành phần:

- A: attention block.
- B: residual scaling.
- C: augmentation chuyên biệt.

Một bảng ablation có thể gồm:

| Cấu hình | A | B | C | Mục đích |
|---|---:|---:|---:|---|
| Full model | Có | Có | Có | Mô hình đầy đủ |
| No attention | Không | Có | Có | Đo đóng góp attention |
| No residual scaling | Có | Không | Có | Đo đóng góp residual scaling |
| No augmentation | Có | Có | Không | Đo đóng góp augmentation |
| Simple baseline | Không | Không | Không | Mốc tham chiếu |

Nếu các thành phần tương tác, việc bỏ từng thành phần một có thể chưa đủ. Có thể cần factorial design hoặc các tổ hợp ablation để xem tác động kết hợp. Cần tránh diễn giải “đóng góp độc lập” khi các thành phần có tương tác mạnh.

### 11.1. Ablation phải giữ các yếu tố khác hợp lý

Khi bỏ attention, số tham số và FLOPs có thể giảm. Nếu mục tiêu là đo tác dụng của attention **trong kiến trúc hiện tại**, đó có thể là ablation hợp lệ. Nếu muốn so chất lượng ở cùng compute, có thể thêm comparator có chiều rộng hoặc phép trộn khác để cân bằng ngân sách. Hai thí nghiệm trả lời hai câu hỏi khác nhau:

- **Ablation trực tiếp:** điều gì xảy ra khi xóa thành phần?
- **So sánh compute-matched:** với cùng ngân sách, phương án nào dùng tài nguyên hiệu quả hơn?

Không cần ép mọi ablation có số tham số giống hệt; điều quan trọng là nêu rõ mục tiêu và giới hạn suy luận.

## 12. Phân tích lỗi và kiểm tra tính bền vững

Một baseline mạnh không chỉ là một điểm số; nó là mốc để phân tích **mô hình nào thất bại trong điều kiện nào**.

### 12.1. Phân tích theo phân đoạn

Chia metric theo nhóm có ý nghĩa:

- Lớp hiếm/phổ biến.
- Thiết bị hoặc điều kiện thu thập.
- Độ dài chuỗi hoặc tài liệu.
- Khoảng dự báo.
- Nhóm nút/cạnh hoặc độ lớn đồ thị.
- Miền dữ liệu hoặc thời gian.

Cần kiểm tra số mẫu của từng nhóm và tránh đưa ra kết luận từ nhóm quá nhỏ. Nếu có nhiều nhóm, lưu ý vấn đề kiểm định nhiều lần và nguy cơ chọn ra một nhóm chỉ vì biến động ngẫu nhiên.

### 12.2. Robustness và distribution shift

Nếu mô hình được thiết kế để tổng quát hóa, có thể bổ sung các tập kiểm tra:

- Điều kiện ánh sáng, thiết bị hoặc độ phân giải khác.
- Nhiễu âm thanh, accent hoặc môi trường ghi khác.
- Tài liệu mới, ngôn ngữ hoặc miền chủ đề khác.
- Giai đoạn thời gian tương lai hoặc mùa vụ khác.
- Graph snapshot mới, node/cạnh mới.

Mỗi tập phải có nguồn gốc, quy tắc gán nhãn và metric rõ. Không nên gọi một test set bị thay đổi sau khi nhìn kết quả là “đánh giá độc lập”.

### 12.3. Phân tích lỗi định tính

Chọn ví dụ dự đoán sai theo quy tắc có thể tái lập:

- False positive và false negative.
- Lỗi của lớp hiếm.
- Mẫu độ tin cậy cao nhưng sai.
- Mẫu mới hoặc nằm ngoài phân phối.
- Lỗi do preprocessing, annotation hay mô hình.

Khi hiển thị ảnh, âm thanh, văn bản hoặc đồ thị, cần giữ liên kết với ID và nhãn gốc; không lựa chọn chỉ các trường hợp thuận lợi cho mô hình đề xuất.

## 13. Những sai lầm thường gặp khi chọn baseline

| Sai lầm | Vì sao gây vấn đề | Cách khắc phục |
|---|---|---|
| Chọn baseline quá yếu hoặc lỗi thời không có lý do | Tạo ra mức cải thiện giả | Thêm baseline đơn giản đã tuning và phương pháp mạnh phù hợp lĩnh vực. |
| Dùng cấu hình mặc định cho baseline nhưng tuning kỹ mô hình mới | Cơ hội tối ưu không cân bằng | Công bố và cân bằng tuning budget. |
| So sánh khác dataset split | Metric có thể khác do độ khó dữ liệu | Cố định snapshot, split và seed. |
| Cho một mô hình dùng pretrained data bổ sung mà không ghi | Chênh lệch có thể đến từ dữ liệu ngoài | Ghi nguồn pretraining và tạo comparator điều kiện tương ứng. |
| Dùng test để chọn checkpoint hoặc threshold | Test bị biến thành validation | Chọn trên validation, đánh giá test sau khi chốt. |
| So cùng epoch nhưng batch size khác | Ngân sách dữ liệu/step không tương đương | Báo số mẫu/token, optimizer step và thời gian. |
| Chỉ báo một seed | Không biết độ ổn định | Chạy nhiều seed và báo SD/CI phù hợp. |
| Chỉ báo mean mà không có độ bất định | Che giấu biến thiên | Báo số run, SD, CI hoặc paired differences. |
| Dùng accuracy cho dữ liệu mất cân bằng mà không phân tích thêm | Có thể bỏ qua lớp hiếm | Báo per-class metric, macro-F1, PR-AUC hoặc metric nhiệm vụ. |
| Gộp nhiều thay đổi trong một comparator | Không biết yếu tố nào gây cải thiện | Dùng ablation và kiểm soát từng thành phần. |
| Không báo chi phí inference | Chất lượng có thể đổi bằng chi phí lớn | Báo latency, throughput, peak memory và phần cứng. |
| Gọi oracle là baseline thực tế | So sánh không cùng điều kiện triển khai | Gắn nhãn upper bound và không dùng để tuyên bố superiority thực tế. |
| Dùng baseline từ benchmark khác mà không đối chiếu protocol | Kết quả không cùng thước đo | Tái chạy trong cùng protocol hoặc nêu rõ chỉ so tham khảo. |

## 14. Mẫu protocol và báo cáo thực nghiệm

Trước khi chạy, lập một protocol ngắn và cố định. Có thể dùng cấu trúc sau trong tài liệu thí nghiệm:

~~~text
Research question:
Hypothesis:
Task / prediction target:
Dataset ID and version:
Train / validation / test split:
Leakage controls:
Preprocessing and augmentation:
Primary metric and exact definition:
Secondary metrics:
Naive baseline:
Simple baseline:
Strong baseline / state-of-practice comparator:
Proposed model:
Ablation comparators:
Hyperparameter search space:
Tuning budget per method:
Training budget (steps / samples / tokens / time):
Batch size and effective batch size:
Seeds and checkpoint selection rule:
Hardware / software environment:
Uncertainty analysis:
Inference latency / throughput / peak memory:
Known limitations:
~~~

Sau khi chạy, báo cáo cần thêm:

- Số trial tuning thực tế và các trial thất bại.
- Kết quả theo từng seed hoặc tệp kết quả để truy xuất.
- Mean/SD hoặc CI với đơn vị ước lượng được giải thích.
- Chênh lệch so baseline chính, cùng effect size.
- Kết quả theo phân đoạn và lỗi điển hình.
- Chi phí tính toán và suy luận.
- Checkpoint, code revision và manifest dữ liệu.
- Quy tắc đã dùng để chốt mô hình cuối.

Một kết luận tốt có phạm vi rõ: “Trên dataset phiên bản X, split theo nhóm Y và ngân sách Z, mô hình A đạt macro-F1 cao hơn baseline B trung bình ... qua ... seed; đồng thời latency tăng ...”. Cách viết này hữu ích hơn phát biểu chung “A tốt nhất”.

## 15. Bài tập tự luyện

**Bài 1 — Phân loại baseline.** Một nghiên cứu phân loại ảnh đề xuất CNN mới. Nhóm dùng majority class, logistic regression trên embedding cố định, ResNet chuẩn được tuning và phiên bản CNN mới bỏ attention. Hãy phân loại vai trò của từng phương pháp.

**Bài 2 — Phát hiện comparator không công bằng.** Mô hình A dùng split theo bệnh nhân và chỉ dữ liệu train. Mô hình B dùng split ngẫu nhiên theo ảnh, có thể chứa ảnh cùng bệnh nhân ở train/test. Accuracy của B cao hơn. Có thể kết luận B tốt hơn không? Cần sửa điều gì?

**Bài 3 — Ngân sách huấn luyện.** Run A xử lý batch 32 trong 1.000 optimizer steps. Run B xử lý batch 128 trong 1.000 steps. Số lượt mẫu xử lý xấp xỉ của mỗi run là bao nhiêu? Nếu câu hỏi nghiên cứu là “chất lượng sau cùng lượng dữ liệu”, nên so sánh theo tiêu chí nào?

**Bài 4 — Tuning budget.** Mô hình mới được thử 100 cấu hình, baseline chỉ dùng default. Nêu vì sao kết luận có thể thiên lệch và đề xuất một protocol tuning phù hợp.

**Bài 5 — Độ bất định.** Hai mô hình có macro-F1 qua 5 seed:
- A: \(0.80, 0.82, 0.81, 0.79, 0.83\)
- B: \(0.78, 0.80, 0.79, 0.77, 0.81\)

Tính mean của từng mô hình và mean chênh lệch ghép cặp A–B. Vì sao ghép cặp theo seed hữu ích? Có thể khẳng định khác biệt có ý nghĩa thống kê chỉ từ mean không?

**Bài 6 — Chọn baseline theo miền.** Đề xuất ít nhất hai baseline cho: (a) dự báo chuỗi có mùa vụ, (b) phân loại văn bản, (c) node classification trên đồ thị. Nêu metric và một nguy cơ leakage cho mỗi trường hợp.

**Bài 7 — Ablation.** Mô hình mới gồm attention, residual scaling và augmentation. Thiết kế các run tối thiểu để kiểm tra đóng góp của từng thành phần. Nếu bỏ attention làm giảm số tham số và FLOPs, điều này có làm ablation vô nghĩa không? Giải thích.

**Bài 8 — Báo cáo kết quả.** Một mô hình mới tăng accuracy 0.5 điểm phần trăm, nhưng latency tăng gấp 4 lần và bộ nhớ tăng gấp 3 lần. Hãy nêu những thông tin bổ sung cần có trước khi quyết định mô hình mới có giá trị triển khai.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Majority class là baseline ngây thơ; logistic regression trên embedding cố định là baseline đơn giản; ResNet chuẩn được tuning là baseline mạnh/comparator state-of-practice; CNN mới bỏ attention là comparator ablation.
2. Không. Split ngẫu nhiên theo ảnh có thể rò rỉ đặc điểm bệnh nhân giữa train và test. Cần dùng cùng split theo bệnh nhân và chạy lại cả hai mô hình trong cùng điều kiện.
3. A xử lý xấp xỉ \(32{,}000\) lượt mẫu; B xử lý \(128{,}000\). Nếu muốn cùng lượng dữ liệu, so theo số mẫu/token đã xử lý, điều chỉnh số steps tương ứng và báo thêm wall-clock/compute.
4. Baseline chưa được tuning nên có thể bị đánh giá thấp. Định trước không gian tìm kiếm, ngân sách trial hoặc compute tương đương, chọn trên validation và báo số trial/chi phí cho cả hai.
5. Mean A \(=(0.80+0.82+0.81+0.79+0.83)/5=0.81\). Mean B \(=0.79\). Chênh lệch từng seed đều \(0.02\), nên mean chênh lệch ghép cặp \(=0.02\). Ghép cặp giảm ảnh hưởng biến thiên chung theo seed nếu điều kiện thực sự tương ứng. Chưa thể kết luận ý nghĩa thống kê chỉ từ mean; cần độ phân tán, số seed và phương pháp suy luận phù hợp.
6. (a) Last value và seasonal naive; metric MAE/RMSE theo horizon; leakage: dùng feature tương lai hoặc chia ngẫu nhiên thời gian. (b) TF-IDF + logistic regression/linear SVM và Transformer; macro-F1; leakage: cùng tài liệu hoặc bản gần trùng ở train/test. (c) MLP node features và GCN/GraphSAGE hoặc label propagation; macro-F1; leakage: dùng nhãn/cạnh tương lai hoặc không phân biệt transductive với inductive.
7. Full model, no-attention, no-residual-scaling, no-augmentation và baseline đơn giản. Ablation trực tiếp vẫn có ý nghĩa để đo tác động của việc bỏ thành phần trong kiến trúc cụ thể; nếu cần so ở cùng compute, thêm comparator compute-matched. Nêu rõ câu hỏi của từng phép so.
8. Cần biết metric chính và CI/biến thiên qua seed, nhóm dữ liệu có cải thiện hay không, mức tăng có ý nghĩa thực tế, latency đo trên phần cứng và batch nào, peak memory, throughput, chi phí triển khai, độ tin cậy và yêu cầu sản phẩm. Accuracy tăng đơn lẻ không đủ quyết định.

</details>

## Ghi nhớ khi áp dụng

- **Baseline mạnh** phải đúng bài toán, được triển khai và tuning hợp lý; baseline yếu do cấu hình lỗi không tạo ra bằng chứng tốt.
- **Comparator được chọn từ giả thuyết**: kiến trúc, loss, optimizer, biểu diễn hay dữ liệu cần có đối chứng tương ứng.
- **Dữ liệu, split, preprocessing, metric và quy tắc checkpoint** phải được cố định hoặc công bố rõ giữa các phương pháp.
- **Tuning và training budget** cần minh bạch; cùng epoch không luôn đồng nghĩa cùng số mẫu, compute hay thời gian.
- **Nhiều seed, độ bất định và effect size** giúp tránh kết luận từ một run may mắn hoặc một chênh lệch không có ý nghĩa thực tế.
- **Ablation** giải thích vai trò thành phần; comparator mạnh đánh giá năng lực cạnh tranh; hai mục tiêu bổ sung cho nhau.
- Kết luận tốt luôn nêu **điều kiện, metric, baseline, chi phí và giới hạn** thay vì tuyên bố một mô hình tốt nhất trong mọi bối cảnh.
