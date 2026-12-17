# Đặt tiêu chí loại bỏ thực nghiệm hỏng và tránh chọn báo cáo có lợi

Một thí nghiệm deep learning có thể kết thúc bằng nhiều kết quả: mô hình đạt metric tốt, metric không cải thiện, loss phân kỳ, job bị ngắt do hạ tầng, hoặc dữ liệu và phép đánh giá không đúng protocol. Những trường hợp này **không có cùng ý nghĩa**. Nếu chỉ giữ các lần chạy cho điểm số đẹp, nhóm nghiên cứu có thể tạo ra kết luận lạc quan dù từng phép tính riêng lẻ đều đúng.

Thiết kế thực nghiệm tốt cần xác định trước **khi nào một lần chạy được xem là hợp lệ, khi nào được loại khỏi phân tích chính, cách ghi nhận lỗi và cách báo cáo mọi kết quả đã thử**. Mục tiêu là bảo vệ tính công bằng và khả năng tái lập khi so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu.

Bài học thuộc chương **Thiết kế thực nghiệm** trong module **AI_DEEP_LEARNING**. Các nguyên tắc áp dụng cho nghiên cứu mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, từ thử nghiệm kiến trúc đến so sánh loss, optimizer, normalization và quy trình huấn luyện.

> **Nguyên tắc trung tâm:** Một lần chạy có kết quả xấu vẫn có thể là một thực nghiệm hợp lệ. Chỉ loại khỏi phân tích chính khi có lý do về tính hợp lệ của dữ liệu, cấu hình, quy trình hoặc phép đo đã được xác định và có bằng chứng. Không loại một lần chạy chỉ vì điểm số thấp, không thuận với giả thuyết hoặc làm giảm kết quả trung bình.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thực nghiệm hợp lệ nhưng thất bại về hiệu năng với lần chạy không hợp lệ do lỗi dữ liệu, cấu hình, code hoặc hạ tầng.
2. Xác định tiêu chí đưa vào, loại trừ, dừng và chạy lại trước khi xem kết quả.
3. Ghi lại mọi lần chạy đã lên kế hoạch, đã bắt đầu, bị ngắt, phân kỳ hoặc hoàn tất.
4. Tránh cherry-picking theo seed, epoch, metric, split, threshold hoặc biến thể mô hình.
5. Phân biệt metric chính, metric phụ, phân tích khám phá và các phép so sánh nhiều lần.
6. Báo cáo trung bình, độ phân tán, độ bất định, tỷ lệ hoàn tất và số lượng thực nghiệm.
7. Thiết kế quy trình train/validation/test để lựa chọn mô hình mà không làm rò rỉ test.
8. Tạo manifest, audit log và báo cáo để người khác có thể tái lập quyết định loại trừ.
9. So sánh công bằng các mô hình theo ngân sách dữ liệu, compute, tuning và protocol tương đương.

## 2. Những khái niệm cần phân biệt

### 2.1. Thực nghiệm, lần chạy và phép đo

- **Thực nghiệm (experiment):** câu hỏi nghiên cứu cùng protocol, ví dụ so sánh AdamW và SGD trên cùng CNN, dữ liệu và metric.
- **Lần chạy (run):** một lần thực thi cấu hình cụ thể, thường gắn với seed, split, phiên bản code và môi trường.
- **Checkpoint:** trạng thái mô hình tại một bước hoặc epoch trong một run.
- **Đánh giá (evaluation):** phép tính metric trên một tập dữ liệu theo protocol cụ thể.
- **Phân tích (analysis):** cách tổng hợp các run và đưa ra kết luận.

Một run có thể chứa nhiều checkpoint và nhiều lần đánh giá. **Không được coi mỗi checkpoint của cùng một run là một lần chạy độc lập** để tăng giả tạo số mẫu thống kê. Tương tự, nhiều batch từ cùng một test set không phải các test độc lập.

### 2.2. Bốn trạng thái thường gặp

| Trạng thái | Ví dụ | Xử lý trong báo cáo |
|---|---|---|
| Hợp lệ, kết quả tốt | Chạy đủ protocol, metric cao | Giữ và báo cáo |
| Hợp lệ, kết quả kém | Metric thấp, không hội tụ, overfit, không vượt baseline | Giữ; đây là kết quả thực nghiệm |
| Không hợp lệ về protocol | Sai dataset version, nhãn bị lệch mapping, dùng nhầm test làm validation | Đánh dấu invalid, nêu bằng chứng và cách xử lý |
| Bị gián đoạn kỹ thuật | Máy mất điện, node bị thu hồi, lỗi filesystem trước khi hoàn tất | Ghi interrupted; chạy lại theo quy tắc đã định nếu phù hợp |

Trạng thái **không xác định** cũng cần được giữ riêng. Ví dụ một run dừng mà không có log đủ để biết do code, dữ liệu hay hạ tầng. Không nên tự gán nguyên nhân để làm sạch bảng kết quả.

### 2.3. Kết quả xấu không đồng nghĩa với dữ liệu hỏng

Giả sử một cấu hình learning rate cao làm loss thành NaN sau vài trăm bước. Nếu code, dữ liệu và cấu hình đúng với protocol, đây có thể là **thất bại thuật toán có ý nghĩa**: cấu hình đó không ổn định trong điều kiện đã thử. Không nên xóa run khỏi lịch sử chỉ vì nó không có validation score.

Ngược lại, nếu file validation bị đọc nhầm sang split test do bug trong loader, metric của run không còn đo điều đã định; đây là vấn đề protocol. Cần ghi nhận và xác định phạm vi ảnh hưởng trước khi chạy lại.

## 3. Phân loại lỗi trước khi quyết định loại trừ

Dùng một hệ thống phân loại nguyên nhân nhất quán giúp phân tích sau này không phụ thuộc cảm tính.

| Nhóm lỗi | Ví dụ | Run có hợp lệ cho câu hỏi hiệu năng không? | Hướng xử lý |
|---|---|---|---|
| Lỗi dữ liệu | Checksum không khớp, file hỏng, split manifest sai | Không, nếu làm thay đổi dữ liệu/protocol đã định | Đánh dấu invalid, xác định các run bị ảnh hưởng |
| Lỗi nhãn/tiền xử lý | Mapping lớp sai, chuẩn hóa dùng thông tin test | Không | Sửa pipeline, chạy lại phạm vi bị ảnh hưởng |
| Lỗi cấu hình | Dùng nhầm learning rate, batch size hoặc kiến trúc khác spec | Không cho so sánh theo spec đó | Giữ log, đánh dấu deviation, chạy cấu hình đúng |
| Lỗi triển khai | Bug làm bỏ qua gradient, metric tính sai hoặc cập nhật sai optimizer | Không cho kết luận theo implementation dự kiến | Lưu bằng chứng, sửa version code, chạy lại |
| Phân kỳ thuật toán | NaN do learning rate/precision/loss trong cấu hình hợp lệ | Có, như một thất bại của cấu hình | Giữ trong phân tích ổn định/tỷ lệ thành công |
| Hiệu năng kém | Không vượt baseline, overfit, metric thấp | Có | Giữ và báo cáo |
| Lỗi hạ tầng | Máy bị thu hồi, mất điện, lỗi ổ đĩa ngoài kiểm soát | Thường là interrupted, chưa có kết quả hoàn chỉnh | Giữ bản ghi; retry theo quy tắc |
| Không rõ nguyên nhân | Job chết, log không đủ | Chưa xác định | Báo thiếu thông tin, không tự kết luận |

### 3.1. Phân biệt lỗi thuật toán với lỗi hạ tầng

Một lần chạy bị out-of-memory (OOM) cần được diễn giải theo mục tiêu:

- Nếu mục tiêu là đánh giá mô hình có thể chạy trên GPU và batch size quy định, OOM có thể là **kết quả khả thi hệ thống** và cần được báo.
- Nếu một node bị tiến trình khác chiếm bộ nhớ bất thường, làm job bị ngắt ngoài điều kiện dự kiến, có thể ghi nhận là sự cố hạ tầng.
- Nếu cấu hình batch size vượt khả năng phần cứng đã chọn, không được tùy tiện đổi batch sau khi xem kết quả rồi vẫn coi là cùng một run. Đó là một cấu hình khác cần định danh riêng.

Không phân loại chỉ dựa trên tên lỗi trong log; cần bằng chứng về nguyên nhân, điều kiện chạy và mục tiêu nghiên cứu.

### 3.2. Khi phát hiện bug trong code

Nếu bug làm thay đổi kết quả:

1. Ghi ID các run và phiên bản code bị ảnh hưởng.
2. Mô tả bug, thời điểm phát hiện và phép tính bị sai.
3. Xác định phạm vi: tất cả run, một nhánh cấu hình hay một tập dữ liệu.
4. Giữ nguyên log và artifact cũ; không xóa lịch sử.
5. Tạo phiên bản code mới và run ID mới cho lần chạy lại.
6. Báo rõ kết quả cũ bị thay thế, không còn dùng làm bằng chứng cho câu hỏi nào.

Nếu bug được phát hiện sau khi đã xem score, càng cần lưu dấu vết để tránh chỉ sửa những run có kết quả bất lợi.

## 4. Định nghĩa câu hỏi và protocol trước khi chạy

Một protocol có thể kiểm tra phải xác định rõ điều gì đang được so sánh và bằng chứng nào sẽ trả lời câu hỏi.

### 4.1. Câu hỏi nghiên cứu

Ví dụ tốt:

> Với cùng dữ liệu phân loại ảnh lỗi, split theo lô sản xuất, kiến trúc CNN và ngân sách optimizer step, GroupNorm có cải thiện macro-F1 validation so với BatchNorm khi batch mỗi GPU bằng 2 hay không?

Câu hỏi này nêu:

- Đối tượng so sánh: GroupNorm và BatchNorm.
- Dữ liệu và cách chia: ảnh lỗi, split theo lô.
- Điều kiện chính: CNN, batch mỗi GPU = 2.
- Metric chính: macro-F1 validation.
- Phạm vi kết luận: điều kiện đã thử, không phải mọi CNN.

Câu hỏi quá rộng như “normalization nào tốt nhất?” không xác định được phạm vi dữ liệu, kiến trúc, metric và ngân sách.

### 4.2. Các trường cần chốt trước

| Thành phần | Cần ghi |
|---|---|
| Giả thuyết | Dự đoán có thể kiểm chứng, gồm hướng kỳ vọng nếu có |
| Đơn vị thực nghiệm | Run, seed, split, đối tượng, người dùng, đồ thị hay phiên ghi âm |
| Dataset | Version, manifest, checksum, tiêu chí lọc |
| Split | Train/validation/test, group/time split, seed |
| Model | Kiến trúc, số tham số, pretrained source, config |
| Training | Loss, optimizer, learning rate, batch size, scheduler, epochs/steps |
| Compute | GPU/CPU, số GPU, precision, thời gian, giới hạn bộ nhớ |
| Metric chính | Công thức, chiều tối ưu, aggregation, ngưỡng/decoder |
| Metric phụ | Chỉ số chẩn đoán và guardrail |
| Seeds | Danh sách seed hoặc quy tắc sinh seed |
| Inclusion/exclusion | Điều kiện hợp lệ, lỗi kỹ thuật, retry |
| Stopping | Max steps, early stopping, điều kiện dừng an toàn |
| Phân tích | Mean/SD/CI, phép so sánh, xử lý nhiều phép thử |
| Báo cáo | Kết quả cần công bố, kể cả run thất bại và deviation |

Protocol không cần dài dòng, nhưng phải đủ để người khác biết **run nào được đưa vào phân tích chính và vì sao**.

## 5. Đặt tiêu chí đưa vào và loại trừ trước khi nhìn score

### 5.1. Tiêu chí đưa vào (inclusion criteria)

Ví dụ cho một so sánh mô hình ảnh:

- Run dùng đúng dataset version và split manifest đã khóa.
- Model config khớp cấu hình được chỉ định.
- Mọi preprocessing và label mapping khớp phiên bản protocol.
- Training bắt đầu từ initialization/seed đã quy định.
- Evaluation chạy trên đúng validation split, đúng metric implementation.
- Log đủ để xác định epoch, step, checkpoint và trạng thái kết thúc.

### 5.2. Tiêu chí loại khỏi phân tích metric chính (exclusion criteria)

Có thể định nghĩa trước các trường hợp:

- Checksum dataset/manifest không khớp.
- Run dùng nhầm split hoặc có leakage đã xác nhận.
- Model/optimizer config không khớp protocol do lỗi cấu hình.
- Evaluation code không thực thi đúng metric đã định.
- Dữ liệu bị corrupt khiến số mẫu hợp lệ không đạt điều kiện tối thiểu đã nêu.
- Run không có artifact/log cần thiết để xác minh phép đo, và không thể tái tạo đánh giá.

Đây là ví dụ. Mỗi dự án phải chỉ ra tiêu chí cụ thể và bằng chứng kiểm tra. Một ngưỡng như “ít hơn 95% mẫu có thể giải mã” chỉ nên dùng nếu có lý do nghiệp vụ/phương pháp và đã được đặt trước; không tạo ngưỡng sau khi biết run nào bị loại.

### 5.3. Những lý do không đủ để loại run

Các lý do sau **không tự thân là tiêu chí loại trừ hợp lệ**:

- Metric thấp hơn các run khác.
- Kết quả trái giả thuyết.
- Loss cao hoặc hội tụ chậm trong cấu hình hợp lệ.
- Seed tạo ra kết quả xấu.
- Một nhóm dữ liệu làm giảm macro-average.
- Mô hình không vượt baseline.
- Run thất bại do cấu hình optimizer/learning rate thuộc phạm vi nghiên cứu.
- Kết quả không đẹp bằng phiên bản code trước.

Nếu mục tiêu nghiên cứu là tính ổn định hoặc tỷ lệ thành công, những lần phân kỳ chính là dữ liệu quan trọng.

### 5.4. Quyết định loại trừ nên độc lập với score

Khi có thể, đánh giá điều kiện hợp lệ bằng những thông tin không phụ thuộc metric cuối:

- Hash dữ liệu;
- Config diff;
- Log lỗi hạ tầng;
- Kiểm tra split;
- Kết quả unit test của evaluation pipeline;
- Mã trạng thái hoàn tất.

Nếu quyết định có liên quan tới score, cần ghi ai quyết định, quy tắc nào được áp dụng và có phân tích độ nhạy khi giữ lại run đó hay không. Với đánh giá mù, có thể ẩn metric trong lúc xác định tính hợp lệ để giảm thiên lệch.

## 6. Quy tắc xử lý run bị lỗi và chạy lại

### 6.1. Không xóa lần chạy gốc

Mỗi run cần có một ID bất biến và record riêng, kể cả khi nó bị dừng trước khi tạo checkpoint. Nếu retry:

- Tạo run ID mới.
- Lưu trường retry_of trỏ về run gốc.
- Giữ nguyên seed/config nếu mục tiêu là tái thực thi cùng điều kiện.
- Ghi nguyên nhân retry và thời điểm.
- Không thay thế lịch sử run gốc bằng kết quả retry.

Nếu thay seed hoặc batch size để thử lại, đó là **một run khác**; không gọi nó là bản tiếp tục của cùng lần chạy.

### 6.2. Retry kỹ thuật khác retry để tìm kết quả tốt

Ví dụ:

- Job bị mất node sau 100 bước do sự cố cụm: có thể retry cùng seed/config theo quy tắc đã định.
- Loss phân kỳ vì learning rate cao nằm trong grid nghiên cứu: giữ run thất bại; không giảm learning rate rồi xóa run cũ.
- Evaluation script bị lỗi do bug: sửa script, tạo version mới và chạy lại evaluation trên artifact còn nguyên; không cần huấn luyện lại nếu artifact hợp lệ và bug chỉ nằm ở evaluation.
- Dữ liệu train bị đọc sai: phải đánh giá phạm vi ảnh hưởng; có thể cần huấn luyện lại mọi run bị tác động.

### 6.3. Cách báo cáo khi run không tạo được metric

Không điền 0, không tự gán metric xấu nhất và không bỏ run khỏi bảng mà không giải thích. Ghi:

- Trạng thái: interrupted, diverged, invalid protocol, incomplete hoặc unknown.
- Nguyên nhân và bằng chứng.
- Số step/epoch hoàn tất.
- Có được retry không và theo quy tắc nào.
- Có artifact để đánh giá lại không.
- Run có được đưa vào mẫu số tính metric hay chỉ vào tỷ lệ hoàn tất/thất bại.

Với metric trung bình của các run thành công, phải nói rõ đó là **trung bình có điều kiện trên các run hoàn tất hợp lệ**, đồng thời báo tỷ lệ hoàn tất. Nếu một phương pháp thường xuyên phân kỳ, chỉ báo điểm số của những run sống sót có thể tạo ra bức tranh sai.

## 7. Tránh cherry-picking theo seed, epoch và cấu hình

### 7.1. Không chỉ báo seed tốt nhất

Giả sử năm seed cho macro-F1 là:

\[
[0{,}78,\ 0{,}81,\ 0{,}79,\ 0{,}82,\ 0{,}80].
\]

Chỉ báo seed tốt nhất 0,82 làm người đọc không biết mức biến động. Báo cáo tối thiểu nên có:

- Số run được lên kế hoạch;
- Số run hợp lệ và số run thất bại;
- Mean và standard deviation (SD) hoặc median và khoảng phân vị, tùy phân phối;
- Kết quả từng seed hoặc bảng/phụ lục đầy đủ;
- Khoảng tin cậy khi thiết kế phân tích hỗ trợ;
- Quy tắc chọn checkpoint cho từng seed.

Mean của ví dụ:

\[
\bar x=\frac{0{,}78+0{,}81+0{,}79+0{,}82+0{,}80}{5}=0{,}80.
\]

Con số 0,80 mô tả trung bình các run, còn 0,82 là giá trị cao nhất. Hai số trả lời câu hỏi khác nhau.

### 7.2. Không chọn epoch tốt nhất trên test

Nếu đánh giá test ở mọi epoch và chọn epoch có test F1 cao nhất, test đã tham gia quá trình lựa chọn. Cách đúng:

1. Chọn checkpoint theo validation metric đã định.
2. Nếu cần threshold/decoder, chọn trên validation.
3. Khóa checkpoint, threshold và protocol.
4. Đánh giá test theo cấu hình đã khóa.

Việc báo cáo test nhiều lần để quyết định tiếp tục phát triển cũng làm tăng mức độ thích nghi với test. Khi test đã được dùng để lựa chọn, cần một tập kiểm thử mới hoặc thiết kế đánh giá độc lập khác để có ước lượng cuối.

### 7.3. Không chọn báo cáo chỉ từ cấu hình thắng

Nếu thử 40 tổ hợp learning rate, weight decay, augmentation và architecture rồi chỉ công bố tổ hợp có metric cao nhất, kết quả có thể bị **selection bias**. Ngay cả khi mỗi run đều hợp lệ, việc chọn max trong nhiều phép thử có xu hướng làm điểm được báo cáo cao hơn hiệu năng kỳ vọng của cấu hình được chọn trên dữ liệu mới.

Cần ghi:

- Tổng số cấu hình đã thử;
- Quy tắc tìm kiếm (grid, random, Bayesian, manual);
- Ngân sách mỗi cấu hình;
- Tiêu chí chọn từ validation;
- Có điều chỉnh protocol trong quá trình tìm kiếm hay không;
- Test có được giữ riêng đến khi chốt không.

### 7.4. Báo cáo tất cả metric đã định trước

Nếu đã định trước macro-F1 là metric chính và recall, precision, PR-AUC là metric phụ, không được chỉ báo metric phụ nào đẹp nhất rồi bỏ metric chính. Metric khám phá phát sinh sau khi xem kết quả có thể báo, nhưng phải ghi rõ là **exploratory/post hoc**, không trình bày như giả thuyết đã định trước.

## 8. Nhiều phép thử và nguy cơ kết luận quá mức

### 8.1. Multiplicity

Khi thực hiện nhiều phép kiểm định thống kê, xác suất xuất hiện ít nhất một kết quả có vẻ có ý nghĩa chỉ do ngẫu nhiên tăng lên. Nếu mỗi kiểm định dùng mức sai lầm loại I \(\alpha=0{,}05\), và giả sử độc lập, xác suất có ít nhất một dương tính giả trong \(m\) phép thử là:

\[
P(\text{ít nhất một false positive})
=1-(1-\alpha)^m.
\]

Ví dụ với \(m=20\):

\[
1-(1-0{,}05)^{20}\approx0{,}6415.
\]

Giả định độc lập chỉ dùng để minh họa; các phép thử thực tế thường tương quan. Dù vậy, con số cho thấy việc thử nhiều metric/configuration rồi chỉ báo kết quả đẹp có thể làm tăng rủi ro kết luận sai.

### 8.2. Biện pháp giảm thiên lệch

Tùy mục tiêu và số phép thử, có thể:

- Định trước một metric chính và giả thuyết chính.
- Ghi các metric phụ và exploratory riêng.
- Dùng hiệu chỉnh multiple comparisons phù hợp (ví dụ Holm hoặc Benjamini–Hochberg tùy mục tiêu kiểm soát).
- Dùng nested cross-validation khi cần đánh giá quy trình tuning trên dữ liệu nhỏ.
- Giữ test độc lập hoặc dùng external validation.
- Công bố tổng số cấu hình, seed và phân tích đã thử.

Không phải mọi nghiên cứu đều cần một p-value. Nhưng nếu đưa ra kết luận thống kê từ nhiều phép thử, cần nêu rõ phép kiểm định, giả định và cách xử lý multiplicity.

### 8.3. Tuning và đánh giá là hai giai đoạn khác nhau

Validation được dùng để chọn cấu hình nên điểm validation của cấu hình thắng thường lạc quan hơn điểm của một cấu hình đã được cố định từ trước. Đây là hệ quả của quá trình lựa chọn, không nhất thiết là lỗi code.

Đánh giá cuối cần dữ liệu chưa được dùng để lựa chọn, hoặc một quy trình nested validation/cross-validation phù hợp. Nếu dùng cross-validation để tuning, vòng ngoài (outer fold) đánh giá quy trình; vòng trong (inner fold) chọn hyperparameter. Không dùng kết quả outer fold để tiếp tục điều chỉnh mà vẫn gọi đó là đánh giá độc lập.

## 9. Seed, độ biến thiên và đơn vị thống kê

### 9.1. Seed không phải phép lặp độc lập hoàn toàn của toàn bộ thế giới

Chạy nhiều seed giúp ước lượng độ nhạy với initialization, sampling và randomness trong pipeline. Nhưng năm seed trên cùng một split không đo đầy đủ biến động do thay đổi nguồn dữ liệu, bệnh nhân, người nói, thời gian hoặc nhà máy.

Cần xác định nguồn bất định mà nghiên cứu muốn đo:

- **Seed variability:** thay đổi seed, giữ dữ liệu/split cố định.
- **Split variability:** thay đổi split hoặc fold theo protocol.
- **Domain variability:** thay đổi site, thiết bị, thời gian hoặc nguồn.
- **Sampling uncertainty:** mẫu test có đại diện cho quần thể mục tiêu không?

Không được coi các epoch hoặc batch trong một run là các lần lặp độc lập.

### 9.2. Mean, SD và khoảng tin cậy

Với \(n\) run hợp lệ có điểm \(x_1,\ldots,x_n\):

\[
\bar x=\frac1n\sum_{i=1}^{n}x_i,
\qquad
s=\sqrt{\frac1{n-1}\sum_{i=1}^{n}(x_i-\bar x)^2}.
\]

SD mô tả độ phân tán giữa các run. Standard error của mean là \(s/\sqrt n\), nhưng không phải là độ phân tán của run. Khoảng tin cậy cho mean có thể dùng phân phối t trong những giả định thích hợp; với mẫu nhỏ, lệch hoặc có phụ thuộc, cần phương pháp phù hợp hơn như bootstrap theo đơn vị độc lập.

Báo cáo “mean ± SD” phải nói rõ SD được tính trên **seed, fold, subject, site hay run**. Không trộn các đơn vị khác nhau trong cùng một phép tính.

### 9.3. So sánh cặp khi có cùng seed/split

Nếu A và B dùng cùng các seed và split, có thể xem hiệu số theo cặp:

\[
d_i=M_{B,i}-M_{A,i},
\qquad
\bar d=\frac1n\sum_i d_i.
\]

Thiết kế paired giảm một phần biến động do seed/split chung, nhưng không tự giải quyết các phụ thuộc khác. Cần báo từng cặp, mean/SD của hiệu số và phương pháp suy luận nếu có kiểm định.

Nếu một phương pháp thiếu run ở một số seed, không tùy tiện so sánh hai vector không còn ghép cặp. Hãy báo thiếu hụt, phân tích run hoàn tất và giải thích cách xử lý.

### 9.4. Metric phụ thuộc tập test

F1, AUC, mAP và WER còn chịu biến động do mẫu test. Nhiều seed trên cùng một test set chỉ mô tả biến động huấn luyện có điều kiện trên tập đó; nó không làm test set lớn hơn. Với bài toán ảnh y tế, giọng nói, người dùng hoặc chuỗi thời gian theo nhóm, bootstrap nên resample **đơn vị độc lập thích hợp** (ví dụ bệnh nhân, người nói, khách hàng hoặc chuỗi) thay vì coi mọi crop/frame/cửa sổ là độc lập.

## 10. Quy tắc dừng và lựa chọn checkpoint

### 10.1. Early stopping phải được xác định trước

Cần ghi:

- Metric monitor;
- mode min/max;
- patience;
- min_delta;
- max epochs/steps;
- điều kiện dừng khi NaN/Inf hoặc lỗi;
- checkpoint được chọn theo epoch nào.

Nếu một run dừng sớm vì validation không cải thiện theo đúng quy tắc, đó là run hợp lệ. Không loại nó chỉ vì số epoch ít hơn run khác. Tuy nhiên, so sánh compute phải ghi số optimizer steps, số mẫu đã thấy và thời gian thực tế.

### 10.2. Best checkpoint và latest checkpoint

- **Best:** checkpoint đạt metric validation tốt nhất theo monitor/mode đã định.
- **Latest:** checkpoint gần nhất để resume.
- **Final:** checkpoint ở cuối lịch huấn luyện, nếu có ý nghĩa riêng.
- **EMA/SWA:** nếu đánh giá trên weights đã làm mượt/tổng hợp, phải lưu đúng weights tạo ra metric.

Không thay thế best bằng latest khi kết thúc run. Không dùng test metric để chọn checkpoint. Nếu mỗi seed chọn epoch best riêng trên validation, báo quy tắc đó và số epoch được chọn.

### 10.3. Metric nhiễu và min_delta

Nếu metric thay đổi rất nhỏ giữa các epoch, đặt min_delta hoặc dùng smoothing cho **quyết định dừng** có thể hợp lý, nhưng phải tách metric gốc dùng báo cáo khỏi metric đã làm mượt dùng điều khiển. Không dùng một cửa sổ smoothing chỉ sau khi xem đường cong để chọn epoch đẹp hơn.

## 11. So sánh công bằng giữa kiến trúc và phương pháp tối ưu

Một kết luận “A tốt hơn B” chỉ có ý nghĩa khi xác định điều kiện công bằng.

### 11.1. Ngân sách dữ liệu

- Cùng dataset version và preprocessing.
- Cùng split, hoặc cùng quy tắc tạo split.
- Cùng đơn vị mẫu/nhãn và quy tắc bỏ mẫu.
- Augmentation phải được ghi rõ; nếu khác nhau có chủ đích, kết luận là so sánh **pipeline đầy đủ**, không phải chỉ riêng kiến trúc.
- Không để một phương pháp nhìn thấy thêm dữ liệu ngoài phạm vi đã định mà không công bố.

### 11.2. Ngân sách tối ưu và compute

Có thể so sánh theo cùng số optimizer steps, cùng số epoch, cùng số mẫu đã thấy, cùng FLOPs, cùng wall-clock time hoặc ngân sách tuning. Không có một định nghĩa công bằng duy nhất cho mọi câu hỏi.

Ví dụ optimizer A hội tụ nhanh hơn B nhưng mỗi step tốn compute gấp đôi. Nếu mục tiêu là hiệu năng với cùng ngân sách thời gian, phải so sánh ở cùng wall-clock hoặc ngân sách compute; nếu mục tiêu là chất lượng sau cùng khi đủ hội tụ, cần mô tả protocol khác.

Ghi:

- Batch size mỗi thiết bị và global batch;
- Gradient accumulation;
- Số optimizer updates;
- Precision;
- GPU model/số GPU;
- Thời gian train và inference;
- Peak memory;
- FLOPs hoặc số token/frame/pixel đã xử lý nếu có thể đo đáng tin cậy.

### 11.3. Ngân sách tuning

Không nên cho model A 100 lần thử hyperparameter còn model B chỉ 5 lần, rồi kết luận khác biệt chỉ do kiến trúc. Nếu ngân sách tuning khác nhau, phải công bố số lần thử và phạm vi tìm kiếm. Một so sánh có thể hợp lý theo ngân sách thực tế triển khai, nhưng câu kết luận phải phản ánh đúng thiết kế đó.

## 12. Xây dựng audit trail cho mọi run

Mỗi run cần một ID bất biến và metadata đủ để trả lời:

- Ai/tiến trình nào khởi chạy?
- Run được tạo theo protocol và config nào?
- Dataset, split và code version là gì?
- Seed và môi trường nào?
- Run bắt đầu/kết thúc khi nào?
- Bao nhiêu step/epoch đã hoàn thành?
- Metric nào được tính, trên split nào, bằng code version nào?
- Có lỗi/deviation/retry nào?
- Quyết định include/exclude do ai, theo tiêu chí nào và bằng chứng gì?

### 12.1. Trường manifest gợi ý

~~~json
{
  "experiment_id": "exp-normalization-01",
  "run_id": "gn-seed-03",
  "method": "GroupNorm",
  "seed": 3,
  "dataset_version": "images-v2",
  "split_manifest_hash": "sha256:...",
  "code_revision": "commit-id",
  "config_hash": "sha256:...",
  "planned": true,
  "started_at": "2026-12-15T08:00:00Z",
  "ended_at": "2026-12-15T09:20:00Z",
  "status": "completed",
  "steps_completed": 12000,
  "primary_metric": "val_macro_f1",
  "primary_metric_value": 0.81,
  "inclusion_decision": "include",
  "exclusion_reason": null,
  "retry_of": null
}
~~~

Đây là schema minh họa; giá trị metric và timestamp phải thay bằng dữ liệu thật. Không ghi thông tin nhạy cảm hoặc đường dẫn bí mật vào manifest công khai. Hash cần gắn với nội dung thực đã kiểm tra, không chỉ một chuỗi tự đặt.

### 12.2. Bảng trạng thái run

Một bảng run registry nên chứa **mọi run dự kiến**, không chỉ run đã có metric:

| run_id | method | seed | status | metric | decision | reason |
|---|---|---:|---|---:|---|---|
| gn-01 | GN | 1 | completed | 0,812 | include | Protocol pass |
| gn-02 | GN | 2 | completed | 0,806 | include | Protocol pass |
| gn-03 | GN | 3 | interrupted | — | retry | Node lost before completion |
| gn-03-r1 | GN | 3 | completed | 0,819 | include | Retry same config/seed |
| gn-04 | GN | 4 | diverged | — | include as failure | NaN under specified LR |
| bn-01 | BN | 1 | completed | 0,804 | include | Protocol pass |

Bảng này chỉ minh họa cách ghi. Run gốc gn-03 vẫn còn trong registry sau khi retry; gn-04 không có metric nhưng không biến mất khỏi tỷ lệ ổn định.

### 12.3. Decision log

Mỗi quyết định loại trừ nên ghi:

~~~text
run_id:
decision: include / exclude_from_primary / interrupted / unknown
rule_id:
evidence:
decided_at:
decided_by:
affected_artifacts:
retry_of / replacement_run:
impact_on_summary:
~~~

Không chỉnh sửa log cũ để xóa lỗi. Nếu cần sửa metadata, ghi revision hoặc audit event mới để có thể xem lại lịch sử.

## 13. Mã Python minh họa kiểm tra registry

Đoạn code dưới đây minh họa việc **phân loại trạng thái** theo các trường đã được ghi trong run registry. Nó không tự quyết định tiêu chí khoa học; quy tắc được nhóm nghiên cứu xác định trước và mã hóa rõ.

~~~python
import csv
from collections import Counter

REQUIRED = {
    "run_id",
    "status",
    "dataset_hash_match",
    "config_match",
    "evaluation_complete",
    "infrastructure_failure",
    "metric_value",
}

def parse_bool(value):
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no"}:
        return False
    raise ValueError(f"Invalid boolean value: {value!r}")

def classify_run(row):
    # Các điều kiện protocol này phải được định nghĩa trước khi xem score.
    if not parse_bool(row["dataset_hash_match"]):
        return "invalid_protocol"

    if not parse_bool(row["config_match"]):
        return "invalid_protocol"

    if row["status"] == "diverged":
        # Phân kỳ trong cấu hình hợp lệ là một kết quả thuật toán.
        return "valid_algorithmic_failure"

    if not parse_bool(row["evaluation_complete"]):
        if parse_bool(row["infrastructure_failure"]):
            return "interrupted_technical"
        return "incomplete_unresolved"

    if row["metric_value"].strip() == "":
        return "metric_missing"

    return "valid_completed"

with open("run_registry.csv", newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    missing = REQUIRED - set(reader.fieldnames or [])
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    rows = list(reader)

decisions = []
for row in rows:
    decisions.append({
        "run_id": row["run_id"],
        "decision": classify_run(row),
        "metric_value": row["metric_value"],
    })

counts = Counter(item["decision"] for item in decisions)

print("Planned/recorded runs:", len(rows))
for status, count in sorted(counts.items()):
    print(f"{status}: {count}")

valid_scores = [
    float(item["metric_value"])
    for item in decisions
    if item["decision"] == "valid_completed"
]

if valid_scores:
    mean_score = sum(valid_scores) / len(valid_scores)
    print("Valid completed runs:", len(valid_scores))
    print("Mean metric among valid completed runs:", mean_score)
else:
    print("No valid completed metric to summarize.")

# Không xóa các run bị loại/gián đoạn khỏi registry.
# Xuất quyết định để reviewer có thể kiểm tra.
with open("run_audit.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["run_id", "decision", "metric_value"],
    )
    writer.writeheader()
    writer.writerows(decisions)
~~~

Code trên chỉ là ví dụ tối giản. Trong dự án thực:

- Cần kiểm tra status và metric có nhất quán không.
- Cần lưu rule_id và evidence cho từng quyết định.
- Cần phân biệt metric thiếu vì run chưa hoàn tất với metric không tính được do bug.
- Không dùng một cột boolean duy nhất để thay cho review dữ liệu phức tạp.
- Cần kiểm tra schema, duplicate run_id và config hash.
- Phân tích thống kê phải biết run nào là retry để tránh đếm cả bản gốc và bản thay thế như hai lần độc lập.

## 14. Ví dụ tổng hợp: báo cáo đầy đủ thay vì chỉ chọn run tốt

Giả định nhóm nghiên cứu lên kế hoạch 8 lần chạy cho một cấu hình CNN:

- 6 run hoàn tất, hợp lệ, có macro-F1 validation:
  \[
  [0{,}812,\ 0{,}806,\ 0{,}819,\ 0{,}801,\ 0{,}815,\ 0{,}809].
  \]
- 1 run bị mất node trước khi hoàn tất do sự cố hạ tầng được ghi log.
- 1 run phân kỳ với NaN do learning rate đã nằm trong cấu hình nghiên cứu.

### 14.1. Tóm tắt các run hợp lệ có metric

Mean:

\[
\bar x=\frac{0{,}812+0{,}806+0{,}819+0{,}801+0{,}815+0{,}809}{6}
\approx0{,}81033.
\]

Median sau khi sắp xếp:

\[
[0{,}801,\ 0{,}806,\ 0{,}809,\ 0{,}812,\ 0{,}815,\ 0{,}819]
\]

\[
\operatorname{median}=(0{,}809+0{,}812)/2=0{,}8105.
\]

Sample SD xấp xỉ \(0{,}0064\). Khoảng quan sát từ 0,801 đến 0,819.

Nếu chỉ báo run tốt nhất, kết quả sẽ là 0,819. Điều đó bỏ qua biến động và làm mất thông tin về các lần chạy còn lại.

### 14.2. Báo cáo trạng thái đầy đủ

| Hạng mục | Số lượng |
|---|---:|
| Run được lên kế hoạch | 8 |
| Run hoàn tất có metric hợp lệ | 6 |
| Run bị gián đoạn kỹ thuật | 1 |
| Run phân kỳ theo cấu hình hợp lệ | 1 |
| Tỷ lệ có metric hợp lệ | \(6/8=75\%\) |
| Mean macro-F1 trong 6 run hợp lệ | 0,8103 |
| Median | 0,8105 |
| Sample SD | 0,0064 |
| Best score (chỉ là thống kê phụ) | 0,819 |

Không gộp hai trường hợp còn lại thành “đã loại” mà không phân biệt nguyên nhân. Sự cố hạ tầng có thể được retry theo protocol; phân kỳ do cấu hình learning rate là một kết quả về độ ổn định và phải giữ trong phân tích.

### 14.3. Cách viết kết luận phù hợp

Có thể viết:

> Trong 8 run được lên kế hoạch, 6 run hoàn tất và tạo metric validation hợp lệ (75%). Macro-F1 trung bình của 6 run này là 0,8103 (SD mẫu 0,0064; khoảng quan sát 0,801–0,819). Một run bị gián đoạn do mất node trước khi hoàn tất; một run phân kỳ trong cấu hình learning rate đã định. Điểm cao nhất là 0,819 nhưng không được dùng làm đại diện duy nhất cho phương pháp. Các kết quả metric được mô tả có điều kiện trên những run hoàn tất; tỷ lệ phân kỳ và gián đoạn được báo riêng.

Đây là số liệu **giả định dùng để minh họa cách báo cáo**, không phải kết quả thực nghiệm của module. Khi so sánh với một phương pháp khác, cần báo cùng dạng thống kê và giải thích nếu tỷ lệ hoàn tất khác nhau.

## 15. Báo cáo âm tính và kết quả không cải thiện

Một thực nghiệm không vượt baseline vẫn có thể trả lời câu hỏi nghiên cứu:

- Một kiến trúc phức tạp hơn không cải thiện metric dưới ngân sách compute đã thử.
- Focal loss làm tăng recall nhưng giảm precision quá nhiều theo tiêu chí vận hành.
- Một normalization layer không ổn định ở batch size hoặc shape nhất định.
- Mô hình có kết quả tốt trên validation nội bộ nhưng giảm trên domain mới.
- Tăng số tham số không cải thiện hiệu năng so với baseline.

Báo cáo nên nêu:

1. Câu hỏi và giả thuyết ban đầu.
2. Protocol và tiêu chí đã định.
3. Số run, số lần thất bại, số lần loại hợp lệ.
4. Kết quả chính và độ biến thiên.
5. Kết quả phụ/khám phá, đánh dấu rõ nếu phát sinh sau.
6. Các deviation và giới hạn.
7. Kết luận trong đúng phạm vi dữ liệu/compute đã thử.

Không dùng cụm “không có khác biệt” chỉ vì p-value lớn hoặc số trung bình gần nhau. Nếu muốn kết luận hai phương pháp tương đương trong một biên độ thực tế, cần thiết kế equivalence/non-inferiority với biên được định trước và độ mạnh thống kê phù hợp.

## 16. Mẫu báo cáo thực nghiệm có thể tái sử dụng

~~~markdown
# Experiment report: [Tên câu hỏi]

## 1. Câu hỏi và giả thuyết
- Research question:
- Primary hypothesis:
- Primary metric:
- Practical effect / guardrail:

## 2. Protocol
- Dataset version / manifest:
- Split protocol:
- Model/config:
- Loss / optimizer / schedule:
- Compute budget:
- Planned seeds / runs:
- Evaluation implementation:

## 3. Inclusion / exclusion rules (định trước)
- Inclusion criteria:
- Exclusion criteria:
- Technical interruption policy:
- Retry policy:
- Missing metric policy:
- Stopping rule:

## 4. Run accounting
- Planned:
- Started:
- Completed:
- Valid metric:
- Interrupted:
- Diverged:
- Invalid protocol:
- Unknown:
- Retry links:

## 5. Results
- Primary metric: mean, SD/CI, n:
- Individual run values:
- Secondary metrics:
- Per-group/slice metrics:
- Runtime / memory / compute:
- Failure rate:

## 6. Deviations and exclusions
- run_id:
- rule_id:
- evidence:
- decision:
- impact / sensitivity analysis:

## 7. Interpretation
- Main finding:
- Negative or inconclusive findings:
- Multiplicity / exploratory analyses:
- Limitations:
- Scope of conclusion:

## 8. Reproducibility
- Code revision:
- Config hash:
- Dataset hash:
- Environment:
- Artifact/checkpoint locations:
~~~

Mẫu này cần được điều chỉnh theo loại nhiệm vụ. Với ASR, thêm tokenizer, text normalization và WER protocol; với detection, thêm IoU thresholds/NMS; với time series, thêm forecast horizon và temporal split; với GNN, thêm node/edge split và negative sampling.

## 17. Các lỗi thường gặp

1. **Xóa run có metric thấp:** làm trung bình tăng giả tạo và che độ bất ổn.
2. **Chỉ báo seed tốt nhất:** không mô tả biến động giữa các lần chạy.
3. **Đổi tiêu chí loại trừ sau khi xem score:** mở cửa cho cherry-picking.
4. **Gộp run phân kỳ vào lỗi hạ tầng:** làm sai tỷ lệ ổn định của thuật toán.
5. **Retry với seed khác nhưng giữ cùng run ID:** mất khả năng truy vết và có thể tạo lựa chọn ngầm.
6. **Không lưu run chưa có metric:** người đọc không biết mẫu số đã lên kế hoạch.
7. **Tính trung bình trên checkpoint:** tạo pseudo-replication vì các checkpoint cùng run phụ thuộc nhau.
8. **Chọn epoch bằng test:** rò rỉ test vào quy trình lựa chọn.
9. **Thử nhiều metric rồi chỉ báo metric đẹp:** tăng nguy cơ multiple comparisons và selective reporting.
10. **Bỏ metric chính khi metric phụ tốt hơn:** làm sai giả thuyết ban đầu.
11. **Không ghi ngân sách tuning:** so sánh hai model có mức tìm kiếm khác nhau như thể công bằng.
12. **Coi nhiều crop/frame là nhiều đối tượng độc lập:** đánh giá thấp độ bất định.
13. **Báo mean mà không nêu n:** không rõ độ tin cậy và mẫu số.
14. **Dùng “không khác biệt” khi chỉ thiếu power:** diễn giải quá mức bằng chứng yếu.
15. **Không giữ log của run invalid:** reviewer không thể kiểm tra lý do loại trừ.
16. **Đổi code rồi trộn kết quả cũ/mới:** không còn một implementation nhất quán.
17. **Chỉ báo metric mà không báo tỷ lệ hoàn tất:** bỏ qua phương pháp thường xuyên thất bại.
18. **Không phân biệt exploratory với confirmatory:** kết quả phát sinh sau bị trình bày như giả thuyết định trước.

## 18. Bài tập thực hành

### Bài 1 — Phân loại trạng thái run

Một nhóm có các trường hợp:

A. Một run dùng đúng dữ liệu/config nhưng loss thành NaN do learning rate được chọn trong grid.  
B. Một run dùng nhầm file nhãn validation cũ, mapping lớp bị đảo.  
C. Một run bị máy chủ tắt trước optimizer step đầu tiên do mất điện.  
D. Một run hoàn tất nhưng macro-F1 thấp hơn baseline.  
E. Một run có metric tốt nhưng thiếu log chứng minh dataset hash.

Với từng trường hợp, hãy phân loại: valid result, valid algorithmic failure, invalid protocol, interrupted technical hoặc unknown/incomplete. Nêu cách xử lý.

### Bài 2 — Tính thống kê và mẫu số

Có 8 run được lên kế hoạch: 6 run hoàn tất có metric hợp lệ, 1 run gián đoạn do node loss, 1 run phân kỳ do cấu hình learning rate. Sáu metric là:

\[
[0{,}812,\ 0{,}806,\ 0{,}819,\ 0{,}801,\ 0{,}815,\ 0{,}809].
\]

1. Tính mean và median.
2. Tính tỷ lệ có metric hợp lệ trên số run được lên kế hoạch.
3. Vì sao không được báo 0,819 như kết quả đại diện duy nhất?
4. Run phân kỳ có nên biến mất khỏi báo cáo không?

### Bài 3 — Phát hiện cherry-picking

Một nhóm thử 30 cấu hình learning rate và 5 seed mỗi cấu hình. Nhóm chỉ báo seed tốt nhất của cấu hình tốt nhất, không báo số lần thử.

1. Có những nguồn selection bias nào?
2. Cần báo cáo thông tin gì?
3. Test set nên được sử dụng ở giai đoạn nào?

### Bài 4 — Tiêu chí loại trừ

Viết ba tiêu chí loại trừ hợp lệ có thể kiểm tra cho một benchmark phân loại ảnh, và ba lý do **không hợp lệ** nếu dùng để loại run. Nêu bằng chứng cần lưu cho mỗi tiêu chí.

### Bài 5 — Paired comparison

Hai optimizer được chạy trên cùng năm seed. Metric A:

\[
[0{,}80,\ 0{,}82,\ 0{,}79,\ 0{,}81,\ 0{,}80]
\]

Metric B:

\[
[0{,}82,\ 0{,}83,\ 0{,}80,\ 0{,}82,\ 0{,}82].
\]

1. Tính hiệu số B-A theo từng seed.
2. Tính mean hiệu số.
3. Vì sao so sánh cặp có ích hơn chỉ chọn max của mỗi phương pháp?
4. Điều gì cần ghi nếu một seed của B bị phân kỳ?

### Bài 6 — Nhiều phép thử

Một nhóm thực hiện 20 kiểm định độc lập ở mức \(\alpha=0{,}05\). Tính xác suất có ít nhất một false positive theo giả định độc lập. Vì sao chỉ công bố kiểm định có p-value nhỏ nhất là không phù hợp?

### Bài 7 — Phân biệt lỗi kỹ thuật và giới hạn phương pháp

Một mô hình detection bị OOM ở batch size 8 trên GPU mục tiêu. Nhóm giảm batch xuống 2 và báo kết quả mới như thể cùng cấu hình. Hãy giải thích tại sao cần tạo run/config mới, và trường hợp nào OOM nên được báo như một kết quả khả thi hệ thống.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.**
- A: valid algorithmic failure; giữ trong tỷ lệ phân kỳ và báo cấu hình không ổn định.
- B: invalid protocol; giữ log, ghi bug mapping, xác định các run bị ảnh hưởng và chạy lại theo protocol sửa.
- C: interrupted technical; lưu sự cố và retry theo quy tắc nếu cần, không tính như metric.
- D: valid result dù hiệu năng kém; giữ.
- E: unknown/incomplete hoặc invalid theo tiêu chí audit đã định; không tự loại chỉ vì score tốt. Cần xác minh hash từ log/manifest hoặc ghi thiếu bằng chứng và quyết định theo protocol.

**Bài 2.** Tổng sáu số là 4,862, mean \(=4{,}862/6\approx0{,}81033\). Sau sắp xếp, median \(=(0{,}809+0{,}812)/2=0{,}8105\). Tỷ lệ có metric hợp lệ \(=6/8=75\%\). 0,819 chỉ là max, không thể hiện độ phân tán. Run phân kỳ phải được báo như một thất bại thuật toán, không xóa.

**Bài 3.** Có lựa chọn trong 30 cấu hình, lựa chọn seed tốt nhất trong mỗi cấu hình, và lựa chọn cấu hình thắng cuối cùng; validation có thể bị overfit qua quá trình tìm kiếm. Cần báo toàn bộ search space/ngân sách, quy tắc chọn, metric chính/phụ, kết quả từng seed và thống kê, số run lỗi. Chọn bằng validation/inner CV; test giữ riêng để đánh giá cấu hình đã khóa.

**Bài 4.** Ví dụ hợp lệ: checksum ảnh/manifest sai; split manifest có trùng subject giữa train/test; evaluation script không chạy đúng label mapping đã khóa. Bằng chứng: hash, danh sách ID/group overlap, log/test của evaluator và version. Lý do không hợp lệ: accuracy thấp; seed xấu; loss không giảm dù protocol đúng. Các trường hợp này là kết quả của phương pháp, không phải lý do loại.

**Bài 5.** Hiệu số B-A là \([0{,}02,\ 0{,}01,\ 0{,}01,\ 0{,}01,\ 0{,}02]\); mean \(=0{,}07/5=0{,}014\). Paired comparison dùng cùng seed để kiểm soát một phần biến động chung. Nếu một seed B phân kỳ, phải ghi failure; không ghép cặp thiếu mà không giải thích, báo cả tỷ lệ hoàn tất và phân tích các cặp có đủ dữ liệu.

**Bài 6.**

\[
1-(1-0{,}05)^{20}=1-0{,}95^{20}\approx0{,}6415.
\]

Chọn p-value nhỏ nhất sau nhiều phép thử làm tăng nguy cơ false positive và selective reporting. Cần định trước giả thuyết chính, báo số phép thử và dùng phương pháp xử lý multiplicity phù hợp.

**Bài 7.** Batch size là thành phần cấu hình ảnh hưởng gradient, số bước, bộ nhớ và có thể metric; batch 2 là một run/config khác. Nếu OOM là giới hạn thực tế trên GPU mục tiêu ở batch 8, đó là kết quả khả thi hệ thống cần báo. Nếu do node bị tiến trình ngoài chiếm bộ nhớ bất thường, cần bằng chứng để phân loại là sự cố hạ tầng và retry theo protocol.

</details>

## 19. Checklist và quy trình đề xuất

Trước khi chạy:

- [ ] Câu hỏi nghiên cứu và metric chính được xác định.
- [ ] Dataset, split, code, config và môi trường có phiên bản/hash.
- [ ] Danh sách seed và số run dự kiến được ghi.
- [ ] Inclusion/exclusion criteria được định nghĩa trước khi xem score.
- [ ] Quy tắc retry, stopping, NaN/Inf và missing metric được nêu.
- [ ] Ngân sách tuning và compute cho từng phương pháp được xác định.

Trong khi chạy:

- [ ] Mỗi lần chạy có run ID riêng và log trạng thái.
- [ ] Lưu config, seed, dataset hash, code revision và checkpoint.
- [ ] Không ghi đè lịch sử khi retry.
- [ ] Ghi rõ run hoàn tất, phân kỳ, interrupted, invalid hoặc unknown.
- [ ] Metric được tính trên đúng split và đúng aggregation.

Khi phân tích:

- [ ] Không loại run chỉ vì metric xấu hoặc trái giả thuyết.
- [ ] Mọi exclusion có rule ID, bằng chứng và decision log.
- [ ] Báo số run dự kiến, bắt đầu, hoàn tất, thất bại và bị loại.
- [ ] Báo mean/SD hoặc thống kê phù hợp cùng n và đơn vị lặp.
- [ ] Phân biệt metric chính, phụ và exploratory.
- [ ] Ghi số cấu hình/kiểm định đã thử và cách xử lý multiplicity.
- [ ] Không chọn checkpoint/threshold bằng test.
- [ ] So sánh theo ngân sách dữ liệu, tối ưu, compute và tuning đã công bố.

Quy trình tổng quát:

~~~mermaid
flowchart TD
    P["Đăng ký câu hỏi, metric và protocol"] --> R["Tạo run registry và danh sách seed"]
    R --> T["Thực thi từng run, lưu log và artifact"]
    T --> V{"Kiểm tra protocol và tính hợp lệ"}
    V -->|"Hợp lệ, có metric"| I["Giữ trong phân tích hiệu năng"]
    V -->|"Phân kỳ theo cấu hình"| F["Giữ là thất bại thuật toán"]
    V -->|"Lỗi kỹ thuật"| H["Ghi interrupted và retry theo quy tắc"]
    V -->|"Sai protocol"| X["Đánh dấu invalid, lưu bằng chứng"]
    I --> A["Tổng hợp mọi run và độ bất định"]
    F --> A
    H --> A
    X --> A
    A --> Q["Báo cáo cả kết quả, thất bại và exclusions"]
    Q --> E["Đánh giá test theo protocol đã khóa"]
~~~

Một báo cáo khoa học tốt không phải báo cáo chỉ có các run thành công. Nó cho người đọc thấy **đã thử điều gì, điều kiện nào được giữ, run nào không tạo được phép đo hợp lệ, kết quả biến động ra sao và kết luận giới hạn đến đâu**. Khi tiêu chí loại trừ được đặt trước, audit trail được giữ nguyên và mọi kết quả đã thử được báo cáo minh bạch, việc so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu trong **AI_DEEP_LEARNING** sẽ đáng tin và có thể tái lập hơn.

