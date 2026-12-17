# Phân tích kết quả không như giả thuyết và kiểm tra yếu tố gây nhiễu

Một thí nghiệm học máy có thể cho kết quả khác dự đoán ban đầu: mô hình mới kém hơn baseline, cải thiện chỉ xuất hiện ở một nhóm dữ liệu, metric tăng nhưng trải nghiệm triển khai xấu đi, hoặc kết quả không lặp lại giữa các random seeds. Đây không phải lý do để bỏ kết quả hay lập tức đổi giả thuyết. Đó là tín hiệu cần kiểm tra xem điều gì thực sự đã được đo, độ bất định lớn đến đâu và liệu có yếu tố nào ngoài biến đang nghiên cứu giải thích chênh lệch.

Phân tích kết quả bất ngờ là một phần của thiết kế thực nghiệm. Người nghiên cứu cần phân biệt bốn khả năng: khác biệt do ngẫu nhiên; sai sót dữ liệu hoặc triển khai; yếu tố gây nhiễu làm hai nhóm không còn so sánh tương đương; và giả thuyết ban đầu thực sự không đúng trong phạm vi đã thử. Mỗi khả năng đòi hỏi cách kiểm tra khác nhau.

Bài học thuộc chương **So sánh thực nghiệm** của mô-đun **AI_DEEP_LEARNING**, tập trung vào phân tích kết quả không như giả thuyết và kiểm tra yếu tố gây nhiễu. Các ví dụ dùng so sánh mô hình học sâu, nhưng quy trình áp dụng được cho ablation, benchmark, so sánh optimizer, kiến trúc, preprocessing và chiến lược huấn luyện.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại các dạng kết quả không như giả thuyết và diễn giải đúng phạm vi của chúng.
2. Chuyển một giả thuyết chung thành estimand, metric chính và protocol có thể kiểm tra.
3. Xác minh dữ liệu, code, split, metric, checkpoint và runtime trước khi giải thích kết quả.
4. Phân biệt biến thiên do random seed với biến thiên do dữ liệu, thời gian hoặc phần cứng.
5. Nhận diện confounder, mediator, selection bias và leakage trong thí nghiệm ML.
6. Thiết kế thí nghiệm có kiểm soát, matched comparison, blocking và randomization.
7. Dùng ablation và factorial design để tìm yếu tố gây ra thay đổi.
8. Phân tích effect size, confidence interval, statistical significance và practical significance.
9. Thực hiện paired comparison, bootstrap theo block và điều chỉnh multiple comparisons.
10. Phân tích sai số theo lớp, horizon, source, subgroup và điều kiện input.
11. Kiểm tra robustness, sensitivity và khả năng tái lập.
12. Viết báo cáo trung thực khi kết quả trái giả thuyết, không che giấu lần chạy thất bại hoặc đổi metric sau khi xem test.

## 2. Kết quả không như giả thuyết có những dạng nào?

### 2.1. Hướng tác động ngược dự đoán

Giả thuyết dự đoán phương pháp A tốt hơn B, nhưng kết quả cho thấy A kém hơn. Ví dụ, Transformer được kỳ vọng cải thiện dự báo chuỗi dài nhưng GRU lại có MAE thấp hơn trên test.

Có ít nhất ba cách giải thích cần kiểm tra:

- A thực sự không phù hợp với dataset hoặc protocol hiện tại.
- So sánh bị lệch bởi capacity, tuning budget, preprocessing, seed hoặc implementation.
- Chênh lệch quan sát được nằm trong biến thiên ngẫu nhiên.

Không được chọn cách giải thích thuận tiện nhất nếu chưa có bằng chứng phân biệt chúng.

### 2.2. Không thấy khác biệt

Hai phương pháp có metric gần nhau. Điều này không tự động chứng minh chúng tương đương. Có thể:
- Tác động thật sự rất nhỏ.
- Cỡ mẫu hoặc số lần chạy chưa đủ để phát hiện tác động.
- Metric quá nhiễu.
- Khoảng tin cậy còn rộng.
- Protocol làm mất khác biệt mà giả thuyết muốn kiểm tra.

Nếu muốn kết luận hai phương pháp tương đương trong một biên thực tiễn, cần thiết kế equivalence test hoặc non-inferiority test với biên được xác định trước. Không thể suy ra tương đương chỉ từ p-value lớn hơn 0.05.

### 2.3. Metric chính và metric phụ mâu thuẫn

Ví dụ:
- Accuracy tăng nhưng recall của lớp hiếm giảm.
- MAE giảm nhưng p95 latency tăng.
- F1 tăng nhưng calibration error xấu đi.
- Validation loss giảm nhưng test loss tăng.
- Tổng thể tốt hơn nhưng một subgroup bị suy giảm.

Đây có thể là trade-off thật, khác biệt trong phân phối lỗi hoặc vấn đề metric. Cần quay lại mục tiêu sử dụng và xác định metric nào phản ánh chi phí lỗi thực tế.

### 2.4. Kết quả chỉ xuất hiện ở một seed hoặc một split

Một cấu hình có thể đạt kết quả rất tốt ở một seed nhưng không ổn định ở các lần chạy khác. Hoặc một model thắng ở một giai đoạn thời gian nhưng thua ở giai đoạn khác.

Đây là dấu hiệu kết luận phụ thuộc điều kiện thí nghiệm. Cần báo phân phối kết quả qua seeds/splits và xác định phạm vi mà tác động còn tồn tại.

### 2.5. Kết quả không tái lập

Khi chạy lại cùng cấu hình nhưng metric khác đáng kể, cần kiểm tra:
- Seed và trạng thái random generators.
- DataLoader order và worker seeding.
- Phiên bản thư viện, CUDA, driver và backend.
- Nondeterministic kernels.
- Checkpoint selection và early stopping.
- Data snapshot hoặc preprocessing thay đổi.
- Distributed training và reduction order.
- Hardware, precision và batch size.

Reproducibility không chỉ là ghi một con số seed. Cần ghi toàn bộ điều kiện có thể làm thay đổi kết quả.

## 3. Bắt đầu bằng cách xác định chính xác giả thuyết

### 3.1. Giả thuyết phải nêu rõ đối tượng so sánh

Một câu như “Transformer tốt hơn RNN” quá rộng. Cần chỉ rõ:

- Dataset/domain nào?
- Dùng biến thể nào: GRU, LSTM hay vanilla RNN?
- Input context/lookback là bao nhiêu?
- Target và forecast horizon là gì?
- Metric chính là gì?
- So sánh trên cùng forecast origins hay không?
- Model capacity và training budget được kiểm soát ra sao?
- Điều kiện triển khai nào được quan tâm?

Ví dụ có thể kiểm tra:

> Trên dataset chuỗi đa biến D, với cùng forecast origins, lookback L và horizon H, Transformer encoder làm giảm MAE trung bình so với GRU trong khi p95 inference latency không vượt ngưỡng đã định.

Câu này vẫn cần protocol chi tiết, nhưng xác định được outcome, đối chứng và ràng buộc.

### 3.2. Xác định estimand

Estimand là đại lượng mục tiêu mà thí nghiệm muốn ước lượng. Ví dụ:
- Chênh lệch MAE trung bình giữa A và B trên cùng test origins.
- Chênh lệch F1 macro trên một tập class cố định.
- Mức thay đổi latency p95 ở batch size và hardware xác định.
- Chênh lệch expected calibration error trên cohort có nhãn đã trưởng thành.

Nếu không xác định estimand, nhóm có thể vô tình thay câu hỏi sau khi xem kết quả.

### 3.3. Đặt metric chính trước khi chạy

Chọn một metric chính để trả lời giả thuyết và xác định metric phụ để mô tả trade-off. Ví dụ:

| Vai trò | Metric | Mục đích |
|---|---|---|
| Chính | MAE trên test origins | Đo sai số dự báo |
| Phụ | RMSE theo horizon | Nhìn ảnh hưởng lỗi lớn và bước dự báo |
| Phụ | p95 latency | Đo chi phí phục vụ |
| Phụ | Peak memory | Đo giới hạn tài nguyên |
| Chẩn đoán | Error theo series/slice | Tìm nhóm bị ảnh hưởng |

Metric chính phải phù hợp chi phí lỗi của bài toán. Nếu false negative nghiêm trọng hơn false positive, accuracy tổng thể có thể không phải metric phù hợp.

### 3.4. Phân biệt confirmatory và exploratory analysis

Confirmatory analysis kiểm tra giả thuyết đã xác định trước với protocol đã khóa. Exploratory analysis tìm pattern mới sau khi xem dữ liệu.

Cả hai đều có giá trị, nhưng cần gắn nhãn rõ. Nếu phát hiện một subgroup bất ngờ sau khi phân tích hàng chục slice, kết quả đó là giả thuyết mới cần xác nhận trên dữ liệu độc lập hoặc thí nghiệm tiếp theo.

## 4. Kiểm tra tính toàn vẹn trước khi giải thích

Khi kết quả bất ngờ, đừng bắt đầu bằng cách thay kiến trúc hoặc đổi hyperparameter. Trước tiên xác minh pipeline đã đo đúng điều cần đo.

### 4.1. Kiểm tra dataset và split

Xác nhận:
- Dataset version và snapshot có đúng không.
- Train/validation/test IDs có đúng không.
- Có trùng sample hoặc entity giữa split không.
- Temporal split có giữ đúng thứ tự thời gian không.
- Window overlap có tạo leakage không.
- Filtering có loại bỏ dữ liệu ở một nhóm nhiều hơn nhóm khác không.
- Label definition có nhất quán không.
- Missing values và duplicates được xử lý giống nhau không.

Đặc biệt với time series, random split trên các cửa sổ chồng lấp có thể làm test quá giống train. Với dữ liệu nhiều ảnh hoặc nhiều bản ghi của cùng một người/thiết bị, split theo sample có thể rò rỉ entity.

### 4.2. Kiểm tra preprocessing

So sánh các bước:
- Resize, crop, channel order và normalization.
- Tokenizer, vocabulary, padding và truncation.
- Audio sample rate, windowing và feature extraction.
- Scaling, imputation và feature selection.
- Augmentation khi train và inference.
- Feature order và dtype.
- Timezone, timestamp alignment và rolling aggregation.

Một lỗi nhỏ như đảo RGB/BGR hoặc fit scaler trên toàn bộ dữ liệu có thể làm kết quả thay đổi mạnh.

### 4.3. Kiểm tra metric implementation

Xác nhận:
- Metric được tính trên đúng samples và labels.
- Class order cố định giữa các lần chạy.
- Macro/micro/weighted averaging đúng mục tiêu.
- Ignore index và mask được áp dụng giống nhau.
- Metric regression có inverse-transform đúng không.
- Forecast horizon axis không bị nhầm.
- Padding tokens không bị tính vào loss.
- Distributed metric có reduce đúng tổng và số lượng mẫu.
- NaN/Inf có được xử lý và báo cáo minh bạch không.

Một lỗi thường gặp là lấy trung bình metric theo batch không trọng số, khiến batch cuối nhỏ có trọng số ngang batch đầy đủ. Với metric không tuyến tính như F1, nên gom predictions/labels hoặc dùng cách aggregate đúng.

### 4.4. Kiểm tra checkpoint và model selection

Xác minh:
- Checkpoint được load có đúng run/model không.
- Best checkpoint được chọn theo validation metric đã định.
- Không vô tình đánh giá checkpoint cuối thay vì checkpoint tốt nhất.
- Model ở eval mode.
- Dropout và BatchNorm có trạng thái đúng.
- Optimizer state không bị nhầm khi resume.
- EMA/SWA weights có được dùng nhất quán không.

Nếu checkpoint khác nhau, không thể quy kết quả cho kiến trúc.

### 4.5. Kiểm tra training và runtime

Ghi nhận:
- Framework/library versions.
- CUDA, cuDNN, driver và hardware.
- Precision mode: FP32, TF32, FP16, BF16.
- Batch size, gradient accumulation và effective batch size.
- Optimizer, learning rate và scheduler.
- Gradient clipping.
- Number of steps/epochs.
- Early stopping.
- DataLoader workers và random seed.
- Distributed world size và gradient reduction.

Nếu hai model dùng effective batch size khác nhau, cùng số epoch không có nghĩa là cùng số optimizer updates hay cùng compute budget.

### 4.6. Sanity checks

Một số kiểm tra nhanh:
- Chạy một batch cố định qua model hai lần ở eval mode.
- Kiểm tra output shape, dtype và finite values.
- Overfit một tập rất nhỏ để xác nhận model và loss có thể học.
- So sánh prediction với baseline đơn giản.
- Kiểm tra label mapping bằng vài ví dụ được xem thủ công.
- Kiểm tra gradient có tồn tại và có giá trị hữu hạn.
- Chạy một sample qua preprocessing train và serving rồi so sánh tensor.

Sanity check không chứng minh mô hình tổng quát hóa tốt, nhưng giúp loại trừ lỗi cơ bản trước khi diễn giải.

## 5. Hiểu yếu tố gây nhiễu trong thí nghiệm ML

### 5.1. Confounder là gì?

Confounder là biến có liên quan đến cả điều kiện so sánh và outcome, khiến mối liên hệ quan sát được không phản ánh riêng tác động của biến nghiên cứu.

Ví dụ, nhóm so sánh model A trên GPU mới và model B trên CPU cũ. Nếu A nhanh hơn, chưa thể biết lợi thế đến từ kiến trúc hay phần cứng.

Trong thực nghiệm, confounder thường xuất hiện do:
- Hai model được train trên dữ liệu khác nhau.
- Một model được tune nhiều hơn.
- Khác capacity hoặc số optimizer steps.
- Khác preprocessing.
- Khác seed hoặc split.
- Khác hardware/runtime.
- Chọn model hoặc sample dựa trên kết quả quan sát.

### 5.2. Ví dụ sơ đồ quan hệ nhân quả

~~~text
Training budget --------> Model configuration
       |                         |
       v                         v
Optimization quality -------> Measured score
                                 ^
                                 |
Architecture -------------------+
                                 ^
                                 |
Dataset / split ----------------+
                                 ^
                                 |
Random seed / runtime -----------+
~~~

Sơ đồ là minh họa các đường có thể ảnh hưởng outcome. Nếu muốn ước lượng tác động của architecture, cần kiểm soát hoặc cân bằng những điều kiện khác theo protocol.

### 5.3. Các yếu tố gây nhiễu thường gặp

| Yếu tố | Vì sao gây nhiễu? | Cách kiểm soát |
|---|---|---|
| Dataset snapshot | Các model nhìn thấy dữ liệu khác | Khóa version và sample IDs |
| Split strategy | Mức độ khó giữa các split khác nhau | Dùng cùng split hoặc paired origins |
| Preprocessing | Input distribution thay đổi | Dùng chung pipeline đã version hóa |
| Model capacity | Model lớn có thể biểu diễn mạnh hơn | Matched parameter budget hoặc báo capacity |
| Tuning budget | Model được tune nhiều có lợi thế | Cùng số trials/time budget |
| Training steps | Số cập nhật khác nhau | Ghi optimizer steps và compute |
| Random seed | Initialization và order khác nhau | Nhiều seeds, paired seeds khi phù hợp |
| Hardware/backend | Kernel và precision làm thay đổi speed/score | Cùng target và ghi runtime |
| Label quality | Nhãn sai/không nhất quán | Audit labels và định nghĩa cố định |
| Selection bias | Chỉ giữ run tốt hoặc sample dễ | Ghi quy tắc chọn và mọi lần chạy |
| Time/order effects | Dữ liệu hoặc tải máy thay đổi theo thời gian | Randomize thứ tự và blocking |
| Human intervention | Một model được chỉnh nhiều hơn | Ghi thay đổi và khóa protocol |

### 5.4. Confounder, mediator và collider

Không phải biến nào liên quan outcome cũng nên “control” tùy tiện.

- **Confounder:** nguyên nhân chung của treatment/condition và outcome; cần kiểm soát khi ước lượng tác động.
- **Mediator:** nằm trên đường tác động từ treatment đến outcome. Ví dụ kiến trúc làm thay đổi memory use rồi ảnh hưởng latency. Nếu mục tiêu là tổng tác động kiến trúc lên latency, loại bỏ mediator có thể làm mất một phần tác động cần đo.
- **Collider:** biến là kết quả chung của hai biến khác. Điều kiện hóa vào collider có thể tạo ra association giả.

Ví dụ, số epoch đến early stopping có thể bị ảnh hưởng bởi kiến trúc và độ khó dataset. Nếu chỉ phân tích những run đạt một ngưỡng validation cụ thể, có thể tạo selection bias.

Cần xác định câu hỏi nhân quả trước khi quyết định biến nào đưa vào mô hình phân tích.

### 5.5. Selection bias và survivorship bias

Nếu chỉ báo cáo run hoàn thành hoặc run tốt nhất, kết quả có thể lạc quan. Cần ghi:
- Tổng số run đã khởi chạy.
- Số run thất bại do lỗi hệ thống.
- Số run không hội tụ hoặc NaN.
- Quy tắc loại run.
- Có thay đổi code/config giữa các lần chạy không.

Một run lỗi do lỗi máy có thể được đánh dấu technical failure; một run NaN do cấu hình không ổn định là bằng chứng về độ ổn định của phương pháp và không nên âm thầm loại bỏ.

## 6. Thiết kế so sánh có kiểm soát

### 6.1. Giữ nguyên những gì không phải biến nghiên cứu

Nếu câu hỏi là tác động của kiến trúc, giữ chung:
- Dataset và split.
- Input features và targets.
- Preprocessing.
- Loss và metric.
- Evaluation origins.
- Training/validation protocol.
- Hardware khi đo tốc độ.
- Quy tắc checkpoint selection.

Nếu một thành phần bắt buộc phải khác do đặc thù kiến trúc, ghi rõ khác biệt và lý do.

### 6.2. Matched comparison

Matched comparison ghép các lần đánh giá tương ứng trên cùng điều kiện. Ví dụ:
- Model A và B được đánh giá trên cùng test IDs.
- Hai model dự báo cùng forecast origins.
- Hai cấu hình chạy cùng seed list.
- Latency được đo trên cùng hardware, batch size và input shape.

Khi so sánh cùng sample, phân tích paired differences thường có độ nhạy cao hơn so với so sánh hai mean độc lập.

### 6.3. Randomization

Nếu thứ tự chạy có thể ảnh hưởng outcome, randomize thứ tự:
- Model A/B chạy trên cùng máy.
- Benchmark nhiều cấu hình xen kẽ thay vì chạy tất cả A rồi tất cả B.
- Randomize sample order khi quy trình cho phép.
- Phân bổ seeds và machine slots cân bằng.

Randomization giảm nguy cơ một cấu hình luôn được chạy lúc GPU rảnh còn cấu hình kia chạy lúc hệ thống tải cao.

### 6.4. Blocking

Blocking chia thí nghiệm thành nhóm điều kiện tương đồng rồi so sánh trong từng block.

Ví dụ:
- Mỗi seed là một block; trong block đó chạy A và B.
- Mỗi dataset hoặc series group là một block.
- Mỗi hardware node là một block.
- Mỗi thời điểm benchmark là một block.

Sau đó tổng hợp chênh lệch trong block. Cách này giảm variance do yếu tố block mà không phải giả định mọi block giống nhau.

### 6.5. Matched budget

Có thể so sánh theo hai cách khác nhau:

**Cùng ngân sách huấn luyện:** giới hạn wall-clock, accelerator-hours hoặc optimizer steps tương đương. Cách này đánh giá hiệu quả trong ngân sách cố định.

**Cùng mức tuning:** mỗi model nhận cùng số trial hoặc cùng thời gian hyperparameter search. Cách này giảm lợi thế do một model được tinh chỉnh kỹ hơn.

Cần báo cả parameter count, số bước, thời gian và cấu hình tốt nhất. “Cùng số epoch” không luôn là matched compute.

### 6.6. Khóa protocol trước khi chạy

Một protocol tối thiểu nên ghi:
- Hypothesis và estimand.
- Primary metric và secondary metrics.
- Dataset/split IDs.
- Model configurations.
- Hyperparameter search space.
- Seed list.
- Training budget.
- Early stopping.
- Statistical analysis plan.
- Điều kiện loại run.
- Hardware/runtime.
- Tiêu chí chọn candidate.

Có thể version hóa protocol bằng config file hoặc experiment tracking. Khi thay đổi protocol, ghi lý do và phân biệt kết quả trước/sau thay đổi.

## 7. Dùng ablation để tìm nguyên nhân

### 7.1. Ablation là gì?

Ablation loại bỏ hoặc thay đổi một thành phần để đánh giá đóng góp của nó. Ví dụ:
- Bỏ attention layer.
- Tắt data augmentation.
- Thay optimizer.
- Bỏ feature group.
- Thay normalization.
- Giảm context length.
- Tắt auxiliary loss.

Ablation giúp kiểm tra thành phần nào liên quan đến outcome, nhưng chỉ có giá trị khi các yếu tố khác được kiểm soát đủ tốt.

### 7.2. One-factor-at-a-time

One-factor-at-a-time (OFAT) thay đổi một yếu tố trong khi giữ các yếu tố khác cố định.

Ưu điểm:
- Dễ giải thích.
- Dễ triển khai.
- Hữu ích cho debugging một giả thuyết cụ thể.

Hạn chế:
- Không phát hiện tốt interactions giữa các yếu tố.
- Điểm xuất phát có thể ảnh hưởng kết luận.
- Không cho biết một yếu tố có tác động khác nhau ở cấu hình khác hay không.

### 7.3. Factorial design

Factorial design thay đổi nhiều yếu tố theo tổ hợp có kế hoạch. Ví dụ:
- Architecture: GRU/TCN.
- Augmentation: off/on.
- Context length: short/long.

Thiết kế \(2^3\) có 8 tổ hợp. Nó cho phép ước lượng main effects và interactions nếu số lần lặp, randomization và phân tích phù hợp.

Một interaction có nghĩa là tác động của augmentation phụ thuộc architecture. Nếu chỉ thử một thay đổi tại một thời điểm, có thể bỏ lỡ điều này.

### 7.4. Ablation cần có baseline rõ

Mỗi ablation cần so với một cấu hình gốc đã khóa. Không thay baseline liên tục sau khi xem kết quả. Nếu thay nhiều yếu tố cùng lúc, kết quả chỉ cho biết toàn bộ gói thay đổi có tác động, không cho biết thành phần nào gây ra.

### 7.5. Kiểm tra interaction

Ví dụ, tăng context length có thể giúp Transformer nhưng không giúp GRU. Có thể mô hình hóa:

\[
Y=\beta_0+\beta_A A+\beta_C C+\beta_{AC}(A\times C)+\epsilon.
\]

Hệ số \(\beta_{AC}\) mô tả interaction giữa architecture A và context length C trong mô hình đơn giản này. Với dữ liệu phức tạp, cần mô hình phù hợp cấu trúc lặp, split và random effects.

## 8. Quy trình điều tra kết quả bất ngờ

Một quy trình có thể lặp lại:

~~~mermaid
flowchart TD
    A["Kết quả khác giả thuyết"] --> B["Khóa kết quả và protocol đã chạy"]
    B --> C["Kiểm tra data, split, metric, checkpoint, runtime"]
    C --> D{"Có lỗi hoặc mismatch?"}
    D -->|Có| E["Sửa lỗi, version hóa và chạy lại"]
    D -->|Không| F["Ước lượng uncertainty và effect size"]
    F --> G{"Kết quả ổn định qua seeds/splits?"}
    G -->|Không| H["Tăng lặp, phân tích variance và sensitivity"]
    G -->|Có| I["Phân tích slice, residual và confounders"]
    H --> I
    I --> J["Thiết kế ablation/intervention có kiểm soát"]
    J --> K["Xác nhận trên dữ liệu hoặc run độc lập"]
    K --> L["Cập nhật kết luận và báo cáo giới hạn"]
~~~

### 8.1. Bước 1: đóng băng bằng chứng

Lưu:
- Config và source code commit.
- Dataset version và split IDs.
- Logs, checkpoints và metrics.
- Random seeds.
- Hardware/runtime.
- Lịch sử thay đổi.
- Quy tắc metric và checkpoint selection.

Không sửa run cũ để “làm cho kết quả đúng”. Nếu phát hiện bug, giữ lại kết quả gốc, tạo run mới sau khi sửa và liên kết hai run.

### 8.2. Bước 2: tái lập kết quả

Chạy lại đúng config trong điều kiện tương đương. Nếu kết quả không tái lập, kiểm tra nondeterminism và dữ liệu đầu vào trước khi tìm lời giải thích học thuật.

Có thể dùng một batch cố định để kiểm tra forward determinism, sau đó kiểm tra full training reproducibility. Hai mức kiểm tra trả lời hai câu hỏi khác nhau.

### 8.3. Bước 3: lượng hóa độ bất định

Tính:
- Mean và standard deviation qua seeds.
- Confidence interval.
- Paired differences.
- Effect size.
- Variation giữa splits hoặc time windows.

Nếu chênh lệch nhỏ hơn uncertainty, báo kết quả chưa đủ bằng chứng để phân biệt hai phương pháp.

### 8.4. Bước 4: phân rã theo slice

Phân tích theo:
- Class hoặc target range.
- Source/device/domain.
- Sequence length hoặc forecast horizon.
- Input quality.
- Entity/series.
- Time period.
- Model confidence.
- Missingness hoặc noise level.

Chọn slice có lý do trước nếu có thể. Với exploratory slices, điều chỉnh multiple testing hoặc xác nhận trên dữ liệu độc lập.

### 8.5. Bước 5: hình thành giả thuyết nguyên nhân

Viết mỗi giả thuyết dưới dạng có thể bác bỏ:

- “TCN kém do receptive field ngắn hơn chu kỳ dữ liệu.”
- “Model B kém vì normalization mismatch.”
- “Accuracy giảm do class prior thay đổi.”
- “Latency tăng do dynamic shape làm kernel fallback.”
- “Kết quả phụ thuộc seed vì dataset nhỏ và variance initialization cao.”

Tránh lời giải thích không thể kiểm tra như “model chưa đủ thông minh”.

### 8.6. Bước 6: thiết kế intervention

Thay đổi đúng yếu tố cần kiểm tra:
- Tăng receptive field nhưng giữ phần còn lại tương đương.
- Chạy lại cùng model trên preprocessing đã được xác minh.
- Cân bằng class sampling theo protocol đã định.
- Cố định hardware và batch shape.
- Tăng số seeds.
- Dùng cùng tuning budget.

Nếu nhiều thay đổi cùng lúc, không thể quy kết nguyên nhân riêng cho từng thay đổi.

### 8.7. Bước 7: xác nhận độc lập

Nếu phát hiện pattern sau khi xem test, coi đó là exploratory. Xác nhận bằng:
- Validation split mới được giữ lại.
- Test period tương lai.
- Dataset/domain độc lập.
- Repeated experiment với protocol khóa trước.

Không dùng cùng test set để liên tục thử nhiều cách giải thích rồi báo kết quả tốt nhất như một kiểm định xác nhận.

## 9. Phân tích thống kê: không chỉ nhìn một con số

### 9.1. Mean, standard deviation và confidence interval

Với các lần chạy \(s=1,\ldots,S\), metric \(m_s\):

\[
\bar{m}=\frac{1}{S}\sum_{s=1}^{S}m_s,
\]

\[
SD(m)=
\sqrt{\frac{1}{S-1}\sum_{s=1}^{S}(m_s-\bar m)^2}.
\]

Mean mô tả trung tâm; SD mô tả biến thiên giữa các lần chạy. Confidence interval mô tả uncertainty của estimator theo phương pháp và giả định đã chọn.

Không nhầm SD với standard error. Standard error của mean trong điều kiện độc lập là \(SD/\sqrt{S}\), nhưng giả định độc lập có thể không phù hợp nếu các lần chạy chia sẻ split, data order hoặc checkpoint lineage.

### 9.2. Paired difference

Nếu A và B đánh giá cùng samples, tính chênh lệch theo sample hoặc block:

\[
d_i=m_i^{(A)}-m_i^{(B)}.
\]

Sau đó ước lượng mean/median của d và confidence interval. Với metric lỗi như MAE, \(d_i<0\) có nghĩa A có lỗi thấp hơn B nếu định nghĩa là A trừ B.

Paired analysis loại bớt biến thiên chung do độ khó sample, nhưng vẫn cần xử lý phụ thuộc giữa samples hoặc timestamps.

### 9.3. Bootstrap

Bootstrap lấy mẫu lại từ các đơn vị quan sát để ước lượng phân phối của estimator. Đơn vị resampling phải phù hợp:
- Classification độc lập: có thể resample theo sample, nếu giả định độc lập hợp lý.
- Nhiều bản ghi của cùng entity: resample theo entity hoặc cluster.
- Time series: resample theo contiguous blocks.
- Nhiều seeds: resample seed-level results nếu estimand là performance trung bình qua seeds.

Không bootstrap từng timestep độc lập nếu residual có tự tương quan mạnh.

### 9.4. Block bootstrap cho chuỗi thời gian

Với dữ liệu chuỗi, block bootstrap giữ các đoạn liên tiếp để bảo toàn một phần temporal dependence. Chọn block length theo autocorrelation, seasonality và forecast horizon. Cần báo cách chọn block length và sensitivity khi thay đổi độ dài block.

Một ví dụ đơn giản cho paired error series:

~~~python
import numpy as np


def paired_block_bootstrap_ci(
    errors_a,
    errors_b,
    block_length,
    n_bootstrap=2000,
    confidence=0.95,
    seed=123,
):
    errors_a = np.asarray(errors_a, dtype=float)
    errors_b = np.asarray(errors_b, dtype=float)

    if errors_a.shape != errors_b.shape or errors_a.ndim != 1:
        raise ValueError("Hai vector lỗi phải cùng shape [N]")

    n = errors_a.size
    if n == 0 or not 1 <= block_length <= n:
        raise ValueError("block_length phải nằm trong [1, N]")

    if not np.isfinite(errors_a).all() or not np.isfinite(errors_b).all():
        raise ValueError("Error vectors không được chứa NaN/Inf")

    paired_difference = errors_a - errors_b
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block_length))
    max_start = n - block_length

    estimates = np.empty(n_bootstrap, dtype=float)

    for draw in range(n_bootstrap):
        starts = rng.integers(0, max_start + 1, size=n_blocks)
        indices = np.concatenate([
            np.arange(start, start + block_length)
            for start in starts
        ])[:n]

        estimates[draw] = paired_difference[indices].mean()

    alpha = 1.0 - confidence
    lower, upper = np.quantile(
        estimates,
        [alpha / 2.0, 1.0 - alpha / 2.0],
    )

    return {
        "mean_paired_difference": float(paired_difference.mean()),
        "ci_lower": float(lower),
        "ci_upper": float(upper),
        "bootstrap_replicates": int(n_bootstrap),
        "block_length": int(block_length),
    }
~~~

Đây là circular-free moving block bootstrap đơn giản với các block bắt đầu trong phạm vi hợp lệ; các block có thể chồng lấp. Nó minh họa cách resample các đoạn liên tiếp, không phải lựa chọn tối ưu cho mọi chuỗi. Với seasonality dài, nhiều series hoặc dependence phức tạp, cần thiết kế resampling unit phù hợp hơn.

### 9.5. Effect size và practical significance

Effect size cho biết mức độ chênh lệch. Ví dụ:
- Chênh lệch MAE theo đơn vị gốc.
- Relative improvement so với baseline.
- Cohen's d trong bối cảnh phù hợp.
- Odds ratio hoặc risk difference cho tỷ lệ.
- Latency reduction theo mili giây.

Một kết quả có p-value nhỏ nhưng chỉ cải thiện 0.01% có thể không có ý nghĩa vận hành. Ngược lại, một cải thiện vừa phải ở false negative rate có thể rất quan trọng nếu chi phí lỗi cao.

### 9.6. Statistical significance không phải xác suất giả thuyết đúng

P-value là xác suất quan sát thống kê ít nhất cực đoan như dữ liệu hiện tại dưới giả thuyết null và các giả định của kiểm định. Nó không phải xác suất null đúng, cũng không đo trực tiếp độ lớn tác động.

Báo p-value cùng effect size, confidence interval, sample count và protocol.

### 9.7. Multiple comparisons

Nếu thử nhiều model, seeds, metrics, horizons và slices, cơ hội tìm thấy kết quả “có ý nghĩa” do ngẫu nhiên tăng lên.

Có thể dùng Benjamini-Hochberg để kiểm soát false discovery rate trong một họ kiểm định phù hợp. Cần định nghĩa rõ họ hypothesis tests và không diễn giải FDR-adjusted p-value như bằng chứng nhân quả.

Một metric chính được định trước giúp giảm việc chọn kết quả thuận lợi sau khi phân tích.

### 9.8. Equivalence và non-inferiority

Khi muốn chứng minh A không kém B quá một mức thực tiễn \(\delta\), cần xác định \(\delta\) trước và dùng non-inferiority test phù hợp. Khi muốn chứng minh hai model tương đương trong khoảng \([-\delta,\delta]\), có thể dùng equivalence testing.

Không bác bỏ null trong kiểm định khác biệt không đồng nghĩa với chứng minh tương đương.

## 10. Phân tích sai số để tìm cơ chế

### 10.1. Confusion matrix và class-wise metrics

Với classification, xem:
- False positives và false negatives.
- Precision/recall/F1 theo class.
- Confusion matrix chuẩn hóa theo hàng/cột.
- Error theo confidence bins.
- Class support và label quality.

Một model có accuracy cao hơn có thể chỉ cải thiện class phổ biến trong khi bỏ sót class quan trọng.

### 10.2. Residual analysis cho regression/forecasting

Residual:

\[
e_i=y_i-\hat y_i.
\]

Kiểm tra:
- Mean residual có lệch không.
- Residual variance có thay đổi theo mức target không.
- Autocorrelation còn lại.
- Outliers và heavy tails.
- Error theo horizon/time/series.
- Error theo regime hoặc input quality.

Nếu residual còn chu kỳ rõ, model có thể chưa học được seasonal structure. Nếu error chỉ tăng ở horizon xa, context hoặc uncertainty accumulation có thể là yếu tố cần kiểm tra.

### 10.3. Calibration và uncertainty

Khi model dự đoán xác suất, theo dõi:
- Reliability diagram.
- Brier score.
- Negative log-likelihood.
- ECE với binning được nêu rõ.
- Coverage của prediction intervals.
- Error theo confidence/uncertainty.

Accuracy tốt hơn không bảo đảm confidence tốt hơn. Nếu downstream system dùng threshold, calibration có thể quan trọng ngang metric phân loại.

### 10.4. Error slice

Chọn các slice có ý nghĩa:
- Class hoặc target range.
- Thiết bị, nguồn dữ liệu hoặc domain.
- Độ dài sequence.
- Input corruption/noise.
- Ngày/tuần/mùa.
- Nhóm có missing values.
- Model confidence.
- Subgroup theo tiêu chí hợp lệ và có quyền sử dụng.

Luôn báo sample count. Slice rất nhỏ có thể cho metric cực đoan chỉ do một vài mẫu.

### 10.5. Qualitative review

Xem thủ công một tập ví dụ:
- False positives/false negatives.
- Largest residuals.
- Prediction disagreement giữa model.
- Confidence cao nhưng sai.
- Samples mà metric tổng thể không giải thích được.

Chọn mẫu theo quy tắc minh bạch, giữ cả ví dụ thành công và thất bại. Không chỉ chọn các ví dụ ủng hộ giả thuyết mới.

## 11. Kiểm tra robustness và sensitivity

### 11.1. Sensitivity analysis

Thay đổi một số điều kiện trong phạm vi hợp lý:
- Lookback/context length.
- Batch size.
- Learning rate.
- Weight decay.
- Dropout.
- Input noise.
- Missingness rate.
- Data split/time window.
- Precision mode.

Mục tiêu là xác định kết luận có phụ thuộc một điểm cấu hình hẹp hay không.

### 11.2. Stress test

Tạo stress conditions có kiểm soát:
- Nhiễu đầu vào tăng.
- Một feature bị thiếu.
- Sequence ngắn/dài bất thường.
- Class imbalance tăng.
- Distribution shift.
- Batch size nhỏ.
- Hardware resource hạn chế.

Stress test không thay thế test phân phối thật. Cần nêu rõ perturbation là synthetic hay quan sát từ production.

### 11.3. Robustness không đồng nghĩa với accuracy trung bình

Một model có thể đạt accuracy trung bình cao nhưng sụp đổ dưới một perturbation nhỏ. Báo cả:
- Clean performance.
- Perturbed performance.
- Relative degradation.
- Worst relevant slice.
- Recovery sau preprocessing hoặc mitigation.

### 11.4. Replication trên split hoặc dataset khác

Nếu kết quả được kỳ vọng có tính tổng quát, lặp trên:
- Time period khác.
- Entity holdout.
- Dataset/domain khác.
- Hardware/runtime mục tiêu.

Một kết quả không lặp lại không nhất thiết vô giá trị; nó có thể cho thấy tác động phụ thuộc domain. Khi đó kết luận phải giới hạn trong phạm vi có bằng chứng.

## 12. Ví dụ điều tra: mô hình mới kém baseline

Giả sử nhóm kỳ vọng Transformer cải thiện MAE so với GRU trên dự báo chuỗi dài, nhưng test cho thấy Transformer kém hơn.

### 12.1. Không đổi giả thuyết ngay

Đóng băng:
- Dataset và forecast origins.
- Config hai model.
- Checkpoints.
- Seeds.
- Logs và metrics.
- Hardware/runtime.

Xác nhận kết quả không phải do lỗi load checkpoint hoặc metric axis.

### 12.2. Kiểm tra các giải thích khả dĩ

| Giả thuyết nguyên nhân | Dấu hiệu cần tìm | Thử nghiệm kiểm tra |
|---|---|---|
| Context quá ngắn | Error tăng ở chu kỳ dài | Tăng lookback có kiểm soát |
| Positional encoding không phù hợp | Sai lệch theo vị trí/time pattern | So sánh positional schemes trên validation |
| Overfitting | Train tốt, validation/test kém | Regularization và learning curves |
| Tuning budget lệch | Transformer chưa hội tụ | Cùng ngân sách trials/compute |
| Dataset nhỏ | Variance giữa seeds cao | Tăng seeds, xem CI |
| Normalization lỗi | Feature scale khác giữa model | So sánh input tensors |
| Attention cost | Latency/memory cao | Profile theo context length |
| Test regime khác | Error tập trung ở một giai đoạn | Phân tích theo time slice |

### 12.3. Thiết kế follow-up

Nếu nghi ngờ context quá ngắn:
1. Giữ dataset, split, feature và horizon.
2. Thử hai hoặc ba lookback lengths đã định trước.
3. Tăng context cho các kiến trúc theo protocol tương đương nếu câu hỏi là context effect.
4. Tune trên validation.
5. Chạy nhiều seeds.
6. Đánh giá test sau khi khóa cấu hình.
7. Báo cả MAE theo horizon và latency.

Nếu Transformer vẫn kém, kết luận có thể là kiến trúc này không mang lại lợi ích trong dataset/protocol hiện tại, chứ không phải Transformer nói chung kém.

## 13. Ví dụ điều tra: kết quả rất tốt nhưng không ổn định

Giả sử một model tăng F1 rõ rệt ở một seed nhưng các seed khác gần baseline.

### 13.1. Kiểm tra variance

Tạo bảng theo seed:

| Seed | Baseline F1 | Candidate F1 | Chênh lệch |
|---:|---:|---:|---:|
| 11 | ... | ... | ... |
| 23 | ... | ... | ... |
| 37 | ... | ... | ... |
| 41 | ... | ... | ... |
| 59 | ... | ... | ... |

Không điền seed tốt nhất làm kết quả đại diện. Tính mean, SD, median và interval qua paired differences.

### 13.2. Tìm nguyên nhân

- Dataset nhỏ khiến initialization có ảnh hưởng lớn.
- Learning rate quá cao làm một số run diverge.
- Class imbalance khiến mini-batch composition khác nhau.
- Augmentation ngẫu nhiên tạo variance.
- Early stopping chọn epoch khác nhau.
- Một số run bị NaN hoặc không hội tụ.

### 13.3. Follow-up

Thử:
- Giảm learning rate hoặc điều chỉnh scheduler theo protocol.
- Tăng seeds.
- Ghi gradient norm và failed runs.
- Dùng stratified sampling nếu phù hợp.
- Kiểm tra variance theo class.
- Đánh giá stability thay vì chỉ score tốt nhất.

Nếu model có mean tương đương baseline nhưng variance thấp hơn, stability có thể là kết quả có giá trị.

## 14. Ví dụ code: phân tích kết quả qua nhiều seeds

Ví dụ dùng NumPy để tổng hợp run-level metrics. Mỗi dòng là một seed được ghép theo cùng điều kiện split/protocol.

~~~python
import numpy as np


def summarize_runs(scores):
    scores = np.asarray(scores, dtype=float)

    if scores.ndim != 1 or scores.size < 2:
        raise ValueError("Cần ít nhất hai run-level scores")

    if not np.isfinite(scores).all():
        raise ValueError("Scores chứa NaN hoặc Inf")

    return {
        "n_runs": int(scores.size),
        "mean": float(scores.mean()),
        "std": float(scores.std(ddof=1)),
        "median": float(np.median(scores)),
        "min": float(scores.min()),
        "max": float(scores.max()),
    }


def paired_seed_differences(scores_a, scores_b):
    scores_a = np.asarray(scores_a, dtype=float)
    scores_b = np.asarray(scores_b, dtype=float)

    if scores_a.shape != scores_b.shape or scores_a.ndim != 1:
        raise ValueError("Scores phải ghép theo cùng seed và có cùng shape")

    if not np.isfinite(scores_a).all() or not np.isfinite(scores_b).all():
        raise ValueError("Scores chứa NaN hoặc Inf")

    differences = scores_a - scores_b

    return {
        "mean_difference": float(differences.mean()),
        "std_difference": float(differences.std(ddof=1)),
        "per_seed_difference": differences.tolist(),
    }
~~~

Ghép seed chỉ có ý nghĩa khi seed đại diện cho điều kiện tương ứng và cách khởi tạo/shuffle được kiểm soát. Nếu các seed không được ghép theo cùng protocol, hãy phân tích như hai nhóm độc lập hoặc dùng thiết kế phù hợp hơn.

## 15. Ví dụ code: paired permutation test

Với một tập paired differences, có thể dùng sign-flip permutation test để kiểm tra giả thuyết trung bình chênh lệch bằng 0 dưới giả định phù hợp về tính trao đổi dấu dưới null.

~~~python
import numpy as np


def paired_sign_flip_test(
    differences,
    n_permutations=10000,
    seed=123,
):
    differences = np.asarray(differences, dtype=float)

    if differences.ndim != 1 or differences.size == 0:
        raise ValueError("differences phải là vector không rỗng")

    if not np.isfinite(differences).all():
        raise ValueError("differences chứa NaN hoặc Inf")

    rng = np.random.default_rng(seed)
    observed = abs(differences.mean())

    signs = rng.choice(
        [-1.0, 1.0],
        size=(n_permutations, differences.size),
    )
    permuted_means = np.abs((signs * differences).mean(axis=1))

    p_value = (
        1 + np.count_nonzero(permuted_means >= observed)
    ) / (n_permutations + 1)

    return {
        "observed_absolute_mean_difference": float(observed),
        "p_value_two_sided": float(p_value),
        "n_permutations": int(n_permutations),
    }
~~~

Phép thử này không tự giải quyết temporal dependence. Nếu differences là chuỗi thời gian tự tương quan, cần dùng block-aware permutation/resampling hoặc phương pháp thống kê phù hợp. P-value cũng không thay thế effect size và confidence interval.

## 16. Ví dụ code: kiểm soát false discovery rate

Khi kiểm tra nhiều feature hoặc subgroup, Benjamini-Hochberg có thể điều chỉnh p-values để kiểm soát false discovery rate theo điều kiện áp dụng.

~~~python
import numpy as np


def benjamini_hochberg(p_values):
    p_values = np.asarray(p_values, dtype=float)

    if p_values.ndim != 1:
        raise ValueError("p_values phải là vector một chiều")

    if (
        not np.isfinite(p_values).all()
        or np.any(p_values < 0)
        or np.any(p_values > 1)
    ):
        raise ValueError("Mỗi p-value phải hữu hạn và nằm trong [0, 1]")

    count = p_values.size
    if count == 0:
        return np.array([], dtype=float)

    order = np.argsort(p_values)
    sorted_p = p_values[order]
    ranks = np.arange(1, count + 1)

    adjusted_sorted = sorted_p * count / ranks
    adjusted_sorted = np.minimum.accumulate(adjusted_sorted[::-1])[::-1]
    adjusted_sorted = np.clip(adjusted_sorted, 0.0, 1.0)

    adjusted = np.empty_like(adjusted_sorted)
    adjusted[order] = adjusted_sorted

    return adjusted
~~~

Cần xác định trước họ kiểm định nào được điều chỉnh. Không gộp các hypothesis không liên quan vào cùng một family chỉ để tạo một con số thuận tiện. Với phụ thuộc phức tạp giữa tests, cần kiểm tra giả định của phương pháp hoặc chọn cách kiểm soát phù hợp hơn.

## 17. Báo cáo kết quả trái giả thuyết

Một báo cáo tốt giúp người đọc phân biệt quan sát, giải thích và kết luận.

### 17.1. Cấu trúc báo cáo

1. **Câu hỏi và giả thuyết:** nêu rõ model/condition, outcome và metric chính.
2. **Protocol:** dataset, split, preprocessing, training budget, seeds và hardware.
3. **Kết quả chính:** point estimate, effect size, confidence interval và sample count.
4. **Kết quả phụ:** latency, memory, subgroup, calibration và horizon metrics.
5. **Kiểm tra integrity:** các sanity checks và phát hiện lỗi.
6. **Phân tích nguyên nhân:** confounders đã kiểm tra, giả thuyết còn mở.
7. **Follow-up:** intervention và cách xác nhận độc lập.
8. **Giới hạn:** phạm vi dataset, seeds, compute và generalization.

### 17.2. Tách observation khỏi interpretation

Observation:
- “Model A có MAE cao hơn B trên test period.”
- “Chênh lệch paired trung bình là ... với CI ...”
- “A chậm hơn ở p95 trên hardware ...”

Interpretation:
- “A có thể overfit với dataset hiện tại.”
- “TCN có thể thiếu receptive field cho chu kỳ dài.”

Conclusion:
- “Trong protocol này, chưa có bằng chứng A cải thiện metric chính.”
- “Cần thí nghiệm tiếp theo để phân biệt context limitation với tuning variance.”

Không viết interpretation như thể đã được chứng minh nếu chỉ có correlation hoặc một lần chạy.

### 17.3. Báo cáo null results

Nếu không thấy khác biệt, hãy báo:
- Point estimate.
- Confidence interval.
- Sample count.
- Power/precision considerations nếu có.
- Biên tác động thực tiễn quan trọng.
- Phạm vi mà dữ liệu có thể loại trừ.

“Không có ý nghĩa thống kê” không có nghĩa là “không có tác động”.

### 17.4. Báo cáo exploratory findings

Nếu phát hiện pattern sau khi xem dữ liệu:
- Ghi rõ exploratory.
- Nêu số lượng slice/metric đã xem.
- Báo effect size và sample count.
- Điều chỉnh multiple comparisons nếu phù hợp.
- Đề xuất validation độc lập.

Không biến phát hiện hậu nghiệm thành giả thuyết tiên nghiệm.

## 18. Quyết định sau khi phân tích

### 18.1. Khi nào giữ kết luận ban đầu?

Giữ kết luận nếu:
- Kết quả tái lập.
- Integrity checks không phát hiện lỗi.
- Effect size và interval hỗ trợ giả thuyết.
- Robustness checks phù hợp.
- Không có confounder chưa xử lý có khả năng đảo chiều kết quả.

### 18.2. Khi nào sửa phạm vi giả thuyết?

Nếu tác động chỉ xuất hiện ở:
- Một loại dữ liệu.
- Một horizon.
- Một nhóm input.
- Một dải model capacity.
- Một chế độ serving.

Kết luận nên thu hẹp phạm vi tương ứng. Ví dụ, “TCN tốt hơn ở horizon ngắn trên nhóm series có seasonality rõ” có thể chính xác hơn “TCN tốt hơn Transformer”.

### 18.3. Khi nào bác bỏ giả thuyết?

Nếu thí nghiệm đủ độ chính xác để loại trừ mức cải thiện thực tiễn đã định trước và kết quả lặp lại, có thể bác bỏ giả thuyết trong phạm vi protocol. Không cần ép kết quả phù hợp với kỳ vọng.

### 18.4. Khi nào cần thí nghiệm mới?

Cần thí nghiệm mới khi:
- Confounder không thể tách bằng dữ liệu hiện có.
- Có lỗi pipeline cần chạy lại.
- Interval quá rộng.
- Một subgroup effect cần xác nhận.
- Có interaction giữa nhiều yếu tố.
- Kết quả phụ thuộc một dataset hoặc thời kỳ.
- Metric chính chưa phản ánh mục tiêu sử dụng.

### 18.5. Khi nào không nên retrain hoặc đổi model ngay?

Không nên thay model chỉ vì một metric phụ dao động trong một window. Xác định nguyên nhân, chi phí lỗi, độ ổn định và tiêu chí deployment trước khi quyết định. Một model phức tạp hơn có thể không đáng triển khai nếu lợi ích nhỏ và chi phí vận hành lớn.

## 19. Các lỗi thường gặp khi diễn giải kết quả

**Chỉ báo cáo seed tốt nhất.** Tạo selection bias và phóng đại performance. Báo tất cả run theo quy tắc đã định.

**Đổi metric sau khi xem test.** Làm giả thuyết trở nên hậu nghiệm. Giữ metric chính đã định trước và ghi rõ phân tích mới là exploratory.

**Coi p-value lớn là hai model tương đương.** Không bác bỏ null không chứng minh equivalence. Dùng equivalence/non-inferiority design khi cần.

**Coi p-value nhỏ là tác động quan trọng.** Sample lớn có thể tạo significance cho effect rất nhỏ. Báo effect size và practical threshold.

**Chỉ kiểm tra mean.** Mean có thể che subgroup, tail latency và variance. Phân tích phân phối, slice và uncertainty.

**Thay nhiều yếu tố cùng lúc.** Không biết yếu tố nào tạo thay đổi. Dùng controlled ablation hoặc factorial design.

**Không kiểm tra preprocessing/split.** Có thể giải thích nhầm bug thành phát hiện học thuật. Audit pipeline trước.

**Bỏ qua failed runs.** Làm model thiếu ổn định trông có vẻ tốt. Ghi failure và quy tắc loại.

**Dùng test set nhiều lần để chọn cấu hình.** Làm test mất tính độc lập. Dùng validation cho model selection và giữ test cuối.

**Điều chỉnh confounder không đúng.** Control mediator/collider có thể làm sai estimand. Xác định câu hỏi nhân quả trước khi phân tích.

**Bootstrap sai đơn vị.** Resample timestamp độc lập khi có temporal dependence làm CI quá hẹp. Dùng block/cluster resampling phù hợp.

**Kết luận vượt phạm vi.** Một dataset không chứng minh kiến trúc tốt nhất nói chung. Nêu rõ domain, split, budget và hardware.

## 20. Bài tập thực hành

### Bài 1. Kết quả ngược giả thuyết

Một nhóm kỳ vọng Transformer có MAE thấp hơn GRU. Sau một lần chạy, Transformer có MAE cao hơn 4%, nhưng training loss thấp hơn rõ rệt.

1. Nêu ít nhất bốn giả thuyết giải thích kết quả.
2. Những kiểm tra integrity nào cần làm trước?
3. Thiết kế một follow-up để phân biệt overfitting với tuning chưa đủ.
4. Vì sao chưa thể kết luận GRU tốt hơn nói chung?

### Bài 2. Confounder trong benchmark latency

Model A được benchmark vào buổi sáng trên GPU rảnh, batch size 1. Model B được benchmark buổi chiều trên GPU đang chạy nhiều job, batch size 16.

1. Những yếu tố nào gây nhiễu?
2. So sánh hiện tại có thể trả lời câu hỏi nào?
3. Thiết kế lại benchmark với blocking và randomization.

### Bài 3. Null result

Hai model có chênh lệch F1 là 0.2 điểm phần trăm, confidence interval của chênh lệch là từ -0.8 đến +1.2 điểm phần trăm.

1. Có thể kết luận hai model tương đương không?
2. Cần xác định thêm thông tin gì?
3. Khi nào equivalence test phù hợp?

### Bài 4. Nhiều subgroup

Một nhóm kiểm tra 30 subgroup và thấy 2 subgroup có p-value nhỏ hơn 0.05. Overall metric không thay đổi.

1. Vì sao có nguy cơ false discoveries?
2. Cần báo cáo những gì cho mỗi subgroup?
3. Dùng multiple-testing correction và independent validation như thế nào?

### Bài 5. Ablation có interaction

Nhóm muốn kiểm tra tác động của augmentation (on/off) và architecture (GRU/TCN). Họ nghi augmentation chỉ có ích với TCN.

1. Vì sao OFAT có thể bỏ lỡ câu trả lời?
2. Thiết kế factorial 2×2.
3. Nêu main effect và interaction cần ước lượng.
4. Những yếu tố nào phải giữ cố định?

### Bài 6. Phân tích residual

Model dự báo chuỗi có MAE tổng tốt hơn baseline nhưng residual còn autocorrelation theo chu kỳ tuần và error tăng mạnh ở horizon xa.

1. Điều này gợi ý thiếu sót nào?
2. Cần phân tích slice/horizon nào?
3. Đề xuất một ablation để kiểm tra vai trò seasonal features hoặc context length.

### Gợi ý tự đối chiếu

**Bài 1.**

Có thể do Transformer overfit, capacity lớn, tuning budget không tương đương, learning rate chưa phù hợp, preprocessing mismatch, split/metric bug hoặc variance theo seed. Kiểm tra sample IDs, scaler, target alignment, checkpoint, eval mode và metric code. Sau đó so learning curves, tăng regularization hoặc tune trong cùng validation budget, chạy nhiều seeds. Kết luận chỉ áp dụng dataset, horizon và protocol đã thử.

**Bài 2.**

Hardware load, batch size, thời điểm, warm-up và background jobs đều gây nhiễu. Kết quả hiện tại chỉ mô tả hai phép đo trong hai điều kiện khác nhau, không cô lập architecture. Chạy cả A/B trên cùng GPU, cùng batch/shape, warm-up giống nhau, xen kẽ thứ tự theo block thời gian và ghi utilization.

**Bài 3.**

Không thể kết luận tương đương vì interval còn chứa cả tác động có lợi và có hại đáng kể. Cần xác định biên equivalence thực tiễn, sample size, protocol và độ tin cậy mong muốn. Equivalence test phù hợp khi câu hỏi là hai model khác nhau không quá biên đã định trước.

**Bài 4.**

Kiểm tra nhiều subgroup làm tăng cơ hội phát hiện giả do ngẫu nhiên. Báo subgroup definition, sample count, event count, effect size, interval, p-value và số tests. Xác định family, điều chỉnh FDR phù hợp và xác nhận pattern trên cohort/dataset độc lập.

**Bài 5.**

OFAT có thể chỉ đo augmentation ở một architecture nên không thấy tác động phụ thuộc model. Factorial 2×2 gồm GRU/no augmentation, GRU/augmentation, TCN/no augmentation, TCN/augmentation. Ước lượng architecture effect, augmentation effect và architecture×augmentation interaction. Giữ dataset, split, seeds, budget, preprocessing và evaluation protocol cố định.

**Bài 6.**

Residual autocorrelation tuần gợi ý seasonal structure chưa được giải thích; error tăng theo horizon cho thấy forecast uncertainty hoặc context limitation. Báo metric theo horizon, series và season/time slice. Thử thêm calendar/seasonal features hoặc tăng context length theo một ablation có kiểm soát, giữ các yếu tố còn lại tương đương.

## 21. Checklist phân tích kết quả không như giả thuyết

- **Hypothesis:** ghi rõ treatment, comparator, outcome và estimand.
- **Metric:** xác định primary metric và secondary metrics trước khi chạy.
- **Protocol:** khóa dataset, split, preprocessing, budget, seeds và hardware.
- **Integrity:** kiểm tra IDs, labels, tensor shapes, metric code và checkpoint.
- **Reproducibility:** lưu code/config/version, random states và run logs.
- **Variance:** báo mean, SD, confidence interval và failed runs.
- **Pairing:** dùng cùng samples/origins/seeds khi thiết kế cho phép.
- **Confounders:** kiểm tra capacity, tuning, steps, runtime, data quality và selection.
- **Causal roles:** phân biệt confounder, mediator và collider trước khi điều chỉnh.
- **Ablation:** thay đổi có kiểm soát; dùng factorial design khi nghi interaction.
- **Error analysis:** xem residuals, confusion matrix, horizon và subgroup.
- **Robustness:** kiểm tra sensitivity, stress conditions và split khác.
- **Statistics:** báo effect size, sample count, uncertainty và multiple-testing handling.
- **Confirmation:** tách exploratory findings khỏi confirmatory tests.
- **Reporting:** phân biệt observation, interpretation, conclusion và limitations.
- **Decision:** giữ, thu hẹp, bác bỏ giả thuyết hoặc thiết kế thí nghiệm mới dựa trên bằng chứng.

**Ghi nhớ:** Kết quả trái giả thuyết là một quan sát cần được kiểm tra, không phải lý do để chọn ngay lời giải thích thuận tiện. Trước tiên hãy xác minh dữ liệu, split, preprocessing, metric, checkpoint và runtime; sau đó lượng hóa biến thiên, effect size và uncertainty. Confounder có thể làm sai lệch so sánh, còn mediator/collider không nên bị điều chỉnh một cách máy móc. Dùng matched comparison, randomization, blocking, ablation và factorial design để kiểm tra nguyên nhân. Báo cáo cả kết quả không thuận lợi, phân biệt phân tích exploratory với xác nhận độc lập và giới hạn kết luận trong phạm vi thí nghiệm thực sự hỗ trợ.

