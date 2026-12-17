# Lựa chọn checkpoint tiền huấn luyện và kiểm tra điều kiện sử dụng

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Học chuyển giao  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cách chọn checkpoint phù hợp với tác vụ đích, xác minh tính tương thích và kiểm tra quyền sử dụng trước khi tích hợp.

Một checkpoint tiền huấn luyện có thể giúp giảm thời gian huấn luyện và nhu cầu nhãn downstream. Tuy nhiên, checkpoint có điểm benchmark cao nhất chưa chắc là lựa chọn tốt nhất. Nó có thể được huấn luyện trên miền dữ liệu khác, dùng preprocessing không tương thích, có kiến trúc hoặc tokenizer khác, thiếu thông tin provenance, hoặc đi kèm điều khoản không cho phép mục đích triển khai dự kiến.

Chọn checkpoint vì vậy gồm hai nhóm quyết định. Nhóm thứ nhất là **phù hợp kỹ thuật**: mô hình có đúng modality, kiến trúc, input representation, pretraining objective và khả năng chuyển giao sang tác vụ đích hay không. Nhóm thứ hai là **đủ điều kiện sử dụng**: nguồn gốc weights có xác minh được không, license và điều khoản có cho phép mục đích dự kiến không, dữ liệu/đầu ra có ràng buộc gì, và artifact có an toàn để nạp vào môi trường hay không.

Bài học xây dựng quy trình từ việc xác định yêu cầu downstream, lập danh sách ứng viên, kiểm tra model card và license, xác minh file weights, thử tải và đánh giá trên validation, đến lưu hồ sơ checkpoint đã chọn. Các ví dụ PyTorch minh họa cách kiểm tra hash, nạp state dict và thực hiện smoke test.

Sau bài này, người học có thể:

1. Phân biệt checkpoint, kiến trúc, pretrained weights và model package.
2. Chọn ứng viên theo modality, domain, task, objective và input representation.
3. Đọc model card, provenance, training data disclosure và benchmark claims.
4. Kiểm tra license của weights, code, dữ liệu và thành phần phụ trợ.
5. Phân biệt open weights với open-source model và quyền sử dụng thương mại.
6. Xác minh artifact, checksum, định dạng và rủi ro khi nạp checkpoint.
7. Kiểm tra kiến trúc, tensor shapes, tokenizer, preprocessing và config.
8. Thiết kế smoke test và downstream validation để quyết định checkpoint.
9. Lưu manifest đủ thông tin để tái lập và kiểm toán lựa chọn.

## 1. Checkpoint là gì?

### 1.1. Phân biệt kiến trúc và checkpoint

**Kiến trúc** mô tả cấu trúc tính toán của mạng: các layer, kích thước hidden state, attention blocks, convolution, graph message passing hoặc decoder. **Checkpoint** là một trạng thái đã lưu của mô hình tại một thời điểm huấn luyện, thường chứa tham số weights và đôi khi có thêm optimizer state, scheduler state, epoch, config hoặc metadata.

Một checkpoint có thể chỉ là state dict, nhưng cũng có thể là một package gồm:

- Model weights.
- Kiến trúc hoặc config.
- Tokenizer/vocabulary.
- Feature extractor hoặc preprocessing config.
- Label mapping.
- Normalization statistics.
- Model card và license.
- Optimizer/scheduler state nếu phục vụ tiếp tục huấn luyện.

Chỉ có file weights chưa đủ để tái tạo hành vi mô hình nếu thiếu config hoặc preprocessing tương ứng.

### 1.2. Pretrained weights và training checkpoint

- **Pretrained weights:** weights sau giai đoạn pretraining, thường dùng để khởi tạo mô hình downstream.
- **Fine-tuned checkpoint:** weights sau khi đã thích nghi với một tác vụ cụ thể.
- **Training-resume checkpoint:** có thể chứa cả optimizer, scheduler, gradient scaler và trạng thái training để tiếp tục đúng tiến trình.
- **Inference package:** thường chỉ giữ những thành phần cần cho suy luận, kèm config và preprocessing.

Khi chuyển giao, cần xác định mình cần khởi tạo backbone, tiếp tục huấn luyện hay triển khai inference. Không nên nhầm checkpoint phục vụ resume với gói inference tối giản.

### 1.3. Một checkpoint không chỉ là weights

Hành vi mô hình phụ thuộc vào toàn bộ chuỗi:

\[
\text{Input}
\rightarrow \text{Preprocessing}
\rightarrow \text{Architecture}
\rightarrow \text{Weights}
\rightarrow \text{Postprocessing}
\rightarrow \text{Output}.
\]

Ví dụ, cùng một bộ weights có thể cho kết quả khác nếu ảnh dùng crop/resolution khác, tokenizer khác, thứ tự feature khác hoặc normalization không khớp. Vì vậy, lựa chọn checkpoint phải kiểm tra cả pipeline.

## 2. Bắt đầu từ yêu cầu của tác vụ đích

### 2.1. Viết rõ downstream specification

Trước khi tìm checkpoint, mô tả:

- Modality: ảnh, văn bản, âm thanh, chuỗi thời gian hay đồ thị.
- Input schema: kích thước, số kênh, sample rate, sequence length, node/edge features.
- Output: classification, regression, detection, segmentation, retrieval, forecasting, generation hoặc ranking.
- Domain: loại dữ liệu và môi trường triển khai.
- Dữ liệu nhãn: số lượng, phân phối lớp, chất lượng và độ trễ.
- Ràng buộc: latency, memory, throughput, thiết bị, quyền riêng tư và chi phí.
- Mục đích sử dụng: nghiên cứu, nội bộ, thương mại, phân phối sản phẩm hoặc dịch vụ.

Nếu chưa xác định rõ tác vụ và cách sử dụng, rất khó kết luận checkpoint có phù hợp hay được phép dùng.

### 2.2. Kiểm tra modality và input representation

| Modality | Cần xác minh | Ví dụ sai lệch gây lỗi |
|---|---|---|
| Ảnh | RGB/grayscale, resolution, crop, pixel range, patch size | Model học trên RGB 224×224 nhưng input là grayscale 64×64 |
| Văn bản | Tokenizer, vocabulary, special tokens, max length, normalization | Dùng tokenizer khác làm lệch token IDs và embedding rows |
| Âm thanh | Sample rate, channels, waveform/spectrogram, window/hop | Model cần 16 kHz mono nhưng input là 48 kHz stereo |
| Chuỗi thời gian | Tần suất, thứ tự biến, đơn vị, lookback, missing policy | Đổi thứ tự sensor channels hoặc đơn vị đo |
| Đồ thị | Directedness, edge types, node/edge features, ID mapping | Dùng schema quan hệ khác với graph pretraining |

Hai mô hình cùng tên kiến trúc nhưng dùng input representation khác nhau có thể không thay thế trực tiếp cho nhau.

### 2.3. Xác định tiêu chí thành công

Chọn metric phù hợp với downstream task:

- Classification: Accuracy, Macro F1, AUROC hoặc AUPRC.
- Detection/segmentation: mAP, IoU, Dice hoặc metric theo benchmark.
- Retrieval: Recall@k, MRR, nDCG.
- Regression/forecasting: MAE, RMSE, MASE và metric theo horizon.
- Generative tasks: FID hoặc metric phù hợp miền, kèm đánh giá diversity/quality.

Ngoài metric, xác định ngưỡng latency, memory, kích thước artifact và yêu cầu giải thích/giám sát. Một checkpoint mạnh hơn một chút nhưng vượt giới hạn triển khai có thể không phải lựa chọn phù hợp.

## 3. Tiêu chí kỹ thuật để chọn checkpoint

### 3.1. Mức độ gần nhau giữa source và target domain

Checkpoint thường chuyển giao tốt hơn khi dữ liệu pretraining có cấu trúc liên quan đến dữ liệu đích. Hãy so sánh:

- Loại đối tượng hoặc thực thể.
- Điều kiện thu thập và thiết bị.
- Phân phối độ phân giải, tần số hoặc độ dài.
- Ngôn ngữ, phong cách và loại văn bản.
- Cấu trúc thời gian và mùa vụ.
- Topology và semantics của graph.

Domain gần nhau không bảo đảm hiệu năng cao, nhưng là giả thuyết hữu ích để chọn ứng viên. Một checkpoint pretrain trên dữ liệu rất lớn nhưng khác miền có thể kém hơn checkpoint nhỏ hơn nhưng sát tác vụ.

### 3.2. Pretraining objective

Objective quyết định loại biểu diễn được khuyến khích:

- Supervised classification thường tạo feature hữu ích cho phân loại cùng miền.
- Contrastive/self-supervised learning có thể học embedding cho similarity và transfer.
- Masked prediction học cách khai thác ngữ cảnh còn lại.
- Reconstruction ưu tiên khả năng khôi phục tín hiệu.
- Causal language modeling tối ưu dự đoán token tiếp theo.
- Denoising diffusion học score/noise prediction để sinh dữ liệu.
- Graph objectives có thể dự đoán node/edge attributes hoặc quan hệ neighborhood.

Không nên giả định objective này luôn tốt hơn objective khác. Hãy đối chiếu với downstream task và đánh giá thực nghiệm.

### 3.3. Kiến trúc và khả năng thích nghi

Kiểm tra:

- Có thể thay prediction head không?
- Backbone có hỗ trợ input size hoặc sequence length cần thiết không?
- Có thể mở một phần layer để fine-tune không?
- Có adapter/LoRA hoặc cơ chế parameter-efficient tuning không?
- Có hỗ trợ multi-channel, multi-modal hoặc variable-length input không?
- Chi phí inference có phù hợp không?

Một kiến trúc khó thay head hoặc phụ thuộc vào custom code có thể làm tăng chi phí bảo trì.

### 3.4. Kích thước và compute

Số tham số không phải thước đo duy nhất. Nên kiểm tra:

- Số parameters.
- FLOPs hoặc MACs tại input size dự kiến.
- Peak memory khi inference và fine-tuning.
- Latency p50/p95 trên phần cứng đích.
- Throughput theo batch size.
- Kích thước checkpoint và thời gian tải.
- Chi phí fine-tuning và serving.

Benchmark latency phải chạy trên phần cứng, precision, batch size và preprocessing gần với môi trường triển khai. Số liệu từ model card có thể dùng tham khảo nhưng không thay thế đo thực tế.

### 3.5. Chất lượng và tính phù hợp của benchmark

Khi đọc benchmark, cần biết:

- Dataset và split nào được dùng?
- Metric có cùng định nghĩa với tác vụ của ta không?
- Có overlap giữa pretraining data và benchmark test không?
- Model có được fine-tune trên benchmark đó không?
- Baseline có cùng compute và data budget không?
- Có báo mean/std hoặc nhiều seed không?
- Kết quả có được tái lập bởi nguồn độc lập không?

Một con số đứng riêng không đủ để xếp hạng checkpoint. Hãy đọc protocol và giới hạn của benchmark.

## 4. So sánh checkpoint theo modality

### 4.1. Ảnh

Khi chọn image encoder hoặc vision checkpoint:

- Xác minh kiến trúc backbone và feature dimension.
- Kiểm tra RGB/grayscale, normalization mean/std, crop và resolution.
- Xem pretraining là supervised, contrastive, masked image modeling hay objective khác.
- Kiểm tra domain: ảnh tự nhiên, y tế, vệ tinh, công nghiệp, tài liệu hoặc ảnh nhiệt.
- Với detection/segmentation, kiểm tra backbone có được thiết kế cho dense prediction không.
- Xác minh class mapping nếu dùng checkpoint classifier đã có head.

Một encoder phân loại ảnh tự nhiên có thể làm feature extractor tốt nhưng không tự động là checkpoint tốt nhất cho ảnh y tế hoặc segmentation.

### 4.2. Văn bản

Với language model hoặc text encoder:

- Tokenizer và vocabulary phải khớp với embedding weights.
- Xác minh cased/uncased, normalization, special tokens và maximum context length.
- Kiểm tra objective: masked language modeling, causal language modeling, sentence contrastive hoặc instruction tuning.
- Xem ngôn ngữ và domain pretraining: đa ngôn ngữ, tiếng Việt, pháp lý, y tế, mã nguồn hoặc hội thoại.
- Kiểm tra license của model, tokenizer, corpus và điều khoản sử dụng.
- Xác minh output là token logits, pooled embedding hay hidden states.

Đổi tokenizer mà không chuyển đổi embedding tương ứng có thể làm checkpoint mất ý nghĩa.

### 4.3. Âm thanh

Với audio encoder:

- Sample rate và channel count.
- Waveform hay spectrogram/log-Mel input.
- Window length, hop length, FFT size và normalization.
- Speech, music, environmental sound hay audio tổng hợp.
- Objective: supervised recognition, contrastive audio-text, masked acoustic modeling hoặc reconstruction.
- Có cần decoder hoặc task head riêng không?

Resampling phải thực hiện đúng cách và được kiểm tra bằng audio samples. Chỉ thay metadata sample rate mà không resample waveform sẽ làm sai tốc độ và nội dung tín hiệu.

### 4.4. Chuỗi thời gian

Với time-series checkpoint:

- Tần suất lấy mẫu và độ dài lookback.
- Thứ tự, đơn vị và semantics của các biến.
- Univariate hay multivariate.
- Hỗ trợ missing values và irregular timestamps không?
- Pretraining objective là masked reconstruction, forecasting hay contrastive?
- Có dùng known future covariates hoặc static metadata không?
- Normalization theo từng series hay global?

Một model pretrained trên chuỗi tần suất giờ có thể không chuyển giao trực tiếp sang dữ liệu theo phút nếu dynamics và sampling process khác nhau.

### 4.5. Đồ thị

Với graph checkpoint:

- Node/edge feature schema và dimensions.
- Directed hay undirected.
- Homogeneous hay heterogeneous graph.
- Edge types, relation IDs và self-loop policy.
- Message passing depth và neighborhood sampling.
- Transductive hay inductive pretraining.
- Có phụ thuộc node IDs hoặc graph-specific embeddings không?

Checkpoint phụ thuộc ID của graph nguồn thường khó chuyển sang graph mới. Kiểm tra khả năng dùng shared node/edge encoders và schema mapping.

## 5. Đọc model card và hồ sơ provenance

### 5.1. Model card cần có gì?

Model card là tài liệu mô tả mô hình và cách sử dụng. Tối thiểu nên tìm:

- Tên, phiên bản và chủ sở hữu/phát hành.
- Intended use và out-of-scope use.
- Kiến trúc và pretraining objective.
- Training data: nguồn, phạm vi, thời gian và hạn chế công bố.
- Preprocessing và inference procedure.
- Benchmark results và evaluation protocol.
- Known limitations, failure modes và bias.
- License/terms và thông tin liên hệ hoặc quy trình báo lỗi.

Nếu model card thiếu, hãy ghi nhận khoảng trống. Không suy đoán rằng thông tin không được đề cập đồng nghĩa với không có hạn chế.

### 5.2. Provenance

Provenance trả lời weights đến từ đâu và đã trải qua những bước nào:

1. Ai phát hành checkpoint?
2. Repository hoặc registry chính thức là gì?
3. Revision/tag/commit nào chứa artifact?
4. File có checksum được công bố không?
5. Có bản ghi training recipe và parent checkpoint không?
6. Có thay đổi weights sau phát hành không?
7. Có nguồn độc lập xác nhận artifact không?

Ưu tiên tải từ nguồn chính thức hoặc registry được tổ chức tin cậy quản lý. Nếu checkpoint được mirror, đối chiếu hash với artifact chính thức khi có thể.

### 5.3. Parent checkpoint và lineage

Một fine-tuned checkpoint có thể kế thừa điều khoản và hạn chế của base model. Cần ghi:

- Base checkpoint.
- Revision/hash của base.
- Fine-tuning dataset và objective nếu được công bố.
- Các thay đổi kiến trúc.
- License áp dụng cho derivative weights.

Không giả định việc fine-tune tạo ra một model hoàn toàn độc lập về quyền sử dụng.

### 5.4. Training data disclosure

Hãy xem nhà phát hành có mô tả:

- Dữ liệu công khai, được cấp phép hay do tổ chức tự thu thập.
- Ngôn ngữ, domain, thời gian và quy mô.
- Cách lọc dữ liệu và loại bỏ trùng lặp.
- Có dữ liệu cá nhân hoặc dữ liệu nhạy cảm không?
- Có giới hạn về quyền riêng tư, bản quyền hoặc retention không?

Thông tin training data có thể không đầy đủ. Khi thiếu disclosure, ghi rõ mức độ không chắc chắn và xem đó là một rủi ro trong quyết định.

## 6. Kiểm tra license và điều kiện sử dụng

### 6.1. Open weights không tự động là open source

Việc tải được weights không có nghĩa người dùng được tự do sử dụng cho mọi mục đích. Một mô hình có thể công khai weights nhưng đặt điều khoản riêng cho:

- Mục đích thương mại.
- Dịch vụ hosted/API.
- Redistributing weights.
- Phân phối sản phẩm có tích hợp model.
- Fine-tuning hoặc tạo derivative models.
- Sử dụng trong một số lĩnh vực hoặc tình huống.

Hãy đọc license/terms cụ thể của đúng phiên bản checkpoint.

### 6.2. Không chỉ kiểm tra license của repository

Một repository có thể chứa nhiều thành phần với điều khoản khác nhau:

| Thành phần | Điều cần xác minh |
|---|---|
| Model weights | Quyền tải, dùng, sửa đổi, fine-tune, phân phối |
| Source code | License code và dependency |
| Training data | Quyền sử dụng, bản quyền, privacy và điều kiện nguồn |
| Tokenizer/vocabulary | License và nguồn tạo |
| Config/architecture | Có phụ thuộc code hoặc package riêng không |
| Dataset/benchmark | Có cho phép mục đích nghiên cứu hoặc thương mại không |
| Hosted service | Terms, quota, data retention và quyền gửi dữ liệu |

License của code không nhất thiết áp dụng cho weights hoặc dữ liệu.

### 6.3. Các điều khoản cần đọc

Khi đánh giá license, tìm câu trả lời cho các câu hỏi:

1. Có cho phép sử dụng nội bộ không?
2. Có cho phép mục đích thương mại không?
3. Có cho phép fine-tune và tạo derivative weights không?
4. Có được phân phối weights hoặc sản phẩm chứa weights không?
5. Có yêu cầu attribution, copyright notice hoặc license notice không?
6. Có yêu cầu chia sẻ thay đổi hoặc derivative theo cùng điều khoản không?
7. Có acceptable-use policy hoặc hạn chế lĩnh vực không?
8. Có hạn chế theo khu vực, đối tượng hoặc quy mô người dùng không?
9. Điều khoản có yêu cầu đăng ký, phê duyệt hoặc chấp nhận riêng không?
10. Điều khoản nào áp dụng khi model được gọi qua API?

Không diễn giải tên license thay cho việc đọc văn bản license và điều khoản bổ sung. Một license phổ biến có thể được sửa đổi hoặc kết hợp với policy riêng.

### 6.4. Điều kiện của base model

Nếu checkpoint là derivative của một model khác, kiểm tra cả:

- License của base model.
- Terms đi kèm base model.
- Điều khoản của fine-tuned weights.
- Quy tắc attribution/notice.
- Hạn chế áp dụng cho derivative hoặc redistribution.

Nếu có xung đột hoặc không rõ quyền, chuyển hồ sơ cho bộ phận pháp lý/compliance của tổ chức trước khi đưa vào sản phẩm. Đây là điểm cần xác minh, không phải chỗ để tự suy đoán.

### 6.5. Quyền sử dụng dữ liệu đầu vào và đầu ra

Ngoài license checkpoint, kiểm tra quyền đối với dữ liệu downstream:

- Tổ chức có quyền dùng dữ liệu để fine-tune không?
- Có được gửi dữ liệu lên hosted API hoặc dịch vụ bên ngoài không?
- Có dữ liệu cá nhân, bí mật hoặc thông tin nhạy cảm không?
- Điều khoản dịch vụ có cho phép lưu input/output để cải thiện model không?
- Quyền đối với output có bị giới hạn bởi terms hoặc luật áp dụng không?

Không mặc định rằng người dùng sở hữu toàn bộ output hoặc rằng nhà cung cấp không lưu input. Đọc đúng terms của dịch vụ đang dùng.

### 6.6. Lập bảng quyết định điều kiện sử dụng

| Câu hỏi | Bằng chứng cần lưu | Kết quả |
|---|---|---|
| Đúng phiên bản model? | Revision và hash | Pass/Fail/Unknown |
| Có quyền dùng nội bộ? | License/terms | Pass/Fail/Unknown |
| Có quyền thương mại nếu cần? | Điều khoản thương mại | Pass/Fail/Unknown |
| Có quyền fine-tune? | Điều khoản derivative | Pass/Fail/Unknown |
| Có quyền phân phối? | Redistribution clause | Pass/Fail/Unknown |
| Có đáp ứng acceptable-use policy? | Policy và use case | Pass/Fail/Unknown |
| Có quyền dùng dữ liệu downstream? | Data terms/consent | Pass/Fail/Unknown |
| Có thể tuân thủ attribution/notice? | Notice requirements | Pass/Fail/Unknown |

Unknown không được tự chuyển thành Pass. Nếu điều kiện bắt buộc chưa xác minh, chưa đưa checkpoint vào luồng phát hành.

## 7. An toàn khi tải và nạp checkpoint

### 7.1. Nguồn tải

Chỉ tải từ nguồn chính thức hoặc registry nội bộ đã được phê duyệt. Tránh lấy artifact từ link không rõ nguồn, file đính kèm không xác minh hoặc mirror không có checksum.

### 7.2. Hash và tính toàn vẹn

SHA-256 giúp xác định file đã tải có trùng với artifact được công bố hay không:

~~~python
import hashlib

def sha256_file(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while True:
            chunk = file.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

checkpoint_path = "artifacts/encoder.safetensors"
print(sha256_file(checkpoint_path))
~~~

So sánh kết quả với checksum lấy từ kênh phát hành đáng tin cậy. Hash chỉ xác nhận tính toàn vẹn so với hash tham chiếu; nó không chứng minh tác giả hoặc license nếu nguồn tham chiếu không đáng tin.

### 7.3. Định dạng weights

Ưu tiên định dạng lưu tensor không cần thực thi object tùy ý, chẳng hạn safetensors, khi nhà phát hành cung cấp. Với PyTorch checkpoint dạng pickle, không nạp artifact không tin cậy bằng chế độ cho phép unpickle tùy ý.

Trong phiên bản PyTorch hỗ trợ, dùng weights-only loading cho state dict thuần:

~~~python
import torch

state = torch.load(
    "trusted_checkpoint.pt",
    map_location="cpu",
    weights_only=True,
)
~~~

Chỉ dùng với artifact từ nguồn đã được xác minh và cấu trúc tương thích. Nếu checkpoint cũ chứa custom Python objects, không tắt cơ chế an toàn chỉ để làm cho nó tải được; hãy lấy bản state dict/safetensors chính thức hoặc xử lý trong môi trường cách ly theo quy trình bảo mật.

### 7.4. Không bật remote code một cách tùy tiện

Một số model package yêu cầu custom code để khởi tạo kiến trúc. Đọc và kiểm tra source, dependency, revision và quyền thực thi trước khi cho phép. Không bật tùy chọn thực thi remote code chỉ vì ví dụ hướng dẫn yêu cầu. Ưu tiên kiến trúc đã có trong thư viện tin cậy hoặc code đã được review.

### 7.5. Kiểm soát dependency và tài nguyên

Artifact không rõ nguồn có thể gây:

- Thực thi code qua serialization hoặc custom loader.
- Cài dependency độc hại hoặc phiên bản bị chiếm quyền.
- Tốn bộ nhớ bất thường khi load tensor.
- Khai thác lỗi parser hoặc thư viện.
- Gửi dữ liệu ra ngoài qua code inference.

Kiểm tra package versions, quyền mạng/file, dung lượng tensor và hành vi load trong môi trường giới hạn trước khi tích hợp vào production.

## 8. Kiểm tra tính tương thích của kiến trúc và weights

### 8.1. Config phải khớp

Đối chiếu:

- Model class và architecture version.
- Hidden dimension, number of layers, attention heads.
- Vocabulary size và embedding dimensions.
- Input channels, patch size, image size.
- Positional embedding length.
- Number of output classes và label mapping.
- Normalization parameters.
- Prediction head hoặc projection head.

Sai một kích thước có thể gây shape mismatch; sai semantics có thể tải thành công nhưng dự đoán vô nghĩa.

### 8.2. State dict keys và tensor shapes

Khi nạp state dict, kiểm tra:

- Missing keys.
- Unexpected keys.
- Shape mismatch.
- Dtype.
- NaN/Inf trong weights.
- Số lượng tham số đã nạp.

Không dùng strict=False để che lỗi một cách máy móc. Chỉ chấp nhận missing/unexpected keys khi đã xác định chính xác đó là head được thay, buffer không cần thiết hoặc prefix khác có chủ đích.

### 8.3. Ví dụ nạp safetensors và kiểm tra keys

~~~python
from safetensors.torch import load_file

state_dict = load_file(
    "artifacts/encoder.safetensors",
    device="cpu",
)

result = model.load_state_dict(
    state_dict,
    strict=True,
)
print(result)
~~~

Nếu chỉ chuyển backbone và thay classification head, có thể lọc đúng các key thuộc head theo kiến trúc đã xác minh rồi nạp phần backbone với strict policy được ghi lại. Không bỏ qua mismatch ngoài dự kiến.

### 8.4. Ví dụ kiểm tra mismatch có chủ đích

~~~python
state_dict = load_file(
    "artifacts/pretrained.safetensors",
    device="cpu",
)

current = model.state_dict()
compatible = {}
skipped = []

for name, tensor in state_dict.items():
    if name in current and tensor.shape == current[name].shape:
        compatible[name] = tensor
    else:
        skipped.append(name)

result = model.load_state_dict(
    compatible,
    strict=False,
)

print("loaded tensors:", len(compatible))
print("skipped:", skipped)
print("missing:", result.missing_keys)
print("unexpected:", result.unexpected_keys)
~~~

Đoạn mã chỉ minh họa cách phát hiện các tensor tương thích theo tên và shape. Trong pipeline thật, cần có allowlist key cụ thể, kiểm tra tỷ lệ tham số được nạp và xác nhận rằng các tensor bị bỏ qua đúng là head/weights không dùng. Không coi việc code chạy xong là bằng chứng checkpoint đã được nạp đúng.

### 8.5. Kiểm tra preprocessing

Preprocessing cần đi cùng checkpoint:

- Image resize/crop/interpolation và channel order.
- Pixel normalization và color space.
- Tokenizer, vocabulary, special tokens và truncation.
- Audio resampling, channel mix, spectrogram parameters.
- Time-series scaling, missing-value policy và feature order.
- Graph node/edge schema, direction và relation mapping.

Nếu model card không cung cấp đủ, cần tái tạo hoặc xác minh bằng nguồn đáng tin trước khi đánh giá.

## 9. Kiểm tra smoke test trước khi fine-tune

### 9.1. Mục tiêu

Smoke test là thử nghiệm nhỏ để xác nhận checkpoint tải được và forward pass hoạt động theo contract. Nó không chứng minh model có chất lượng downstream tốt.

### 9.2. Các bước

1. Nạp config và weights.
2. Đưa model sang eval mode.
3. Tạo một batch đại diện đúng schema.
4. Chạy forward pass không gradient.
5. Kiểm tra output shape, dtype và finite values.
6. Kiểm tra preprocessing/postprocessing.
7. Chạy một batch qua task head nếu có.
8. Ghi lại lỗi, latency và memory.

### 9.3. Ví dụ smoke test

~~~python
import torch

model.eval()
dummy_input = torch.randn(2, 3, 224, 224)

with torch.no_grad():
    output = model(dummy_input)

if isinstance(output, dict):
    tensors = [
        value for value in output.values()
        if torch.is_tensor(value)
    ]
elif isinstance(output, (tuple, list)):
    tensors = [
        value for value in output
        if torch.is_tensor(value)
    ]
else:
    tensors = [output]

for tensor in tensors:
    assert torch.isfinite(tensor).all()
    print(tensor.shape, tensor.dtype)
~~~

Dummy input chỉ phù hợp nếu model nhận trực tiếp tensor ảnh như ví dụ. Với model yêu cầu dictionary, token IDs, attention mask, audio frames hoặc graph object, phải tạo batch theo đúng interface.

### 9.4. Sanity checks theo modality

- Ảnh: hiển thị sau preprocessing, kiểm tra channel order và pixel range.
- Văn bản: decode token IDs, kiểm tra special tokens và truncation.
- Âm thanh: nghe waveform sau resampling, kiểm tra duration và sample rate.
- Chuỗi thời gian: in tên biến, đơn vị, timestamp và vùng missing.
- Đồ thị: kiểm tra edge direction, node count, degree và feature schema.

## 10. Đánh giá checkpoint trước khi chọn

### 10.1. Không chọn chỉ theo model card

Model card giúp sàng lọc ứng viên, nhưng downstream validation mới cho biết mức phù hợp với dữ liệu đích. Hãy dùng một protocol giống nhau cho tất cả checkpoint:

- Cùng train/validation split.
- Cùng label budget.
- Cùng preprocessing đúng với từng checkpoint.
- Cùng downstream head và tuning budget nếu mục tiêu là so sánh encoder.
- Cùng metric và seed policy.

### 10.2. Frozen feature evaluation

Đóng băng encoder và huấn luyện linear probe hoặc k-NN. Cách này đo mức hữu ích của representation có sẵn, hạn chế ảnh hưởng từ việc cập nhật encoder.

### 10.3. Fine-tuning evaluation

Thử partial và full fine-tuning với cùng ngân sách tuning. Checkpoint có linear probe tốt chưa chắc fine-tuning tốt nhất; ngược lại, checkpoint cần thích nghi có thể chỉ thể hiện lợi thế khi mở một số layer.

### 10.4. Label efficiency

Nếu downstream labels ít, đánh giá ở nhiều ngân sách như 1%, 5%, 10%, 25%, 50% và 100% hoặc fixed-shot per class. Tạo subset lồng nhau, dùng cùng sample IDs giữa ứng viên và lặp nhiều seed.

### 10.5. Đánh giá robustness và domain shift

Nếu triển khai trên dữ liệu có biến thiên, kiểm tra:

- Thiết bị hoặc nguồn thu khác.
- Độ nhiễu và chất lượng đầu vào.
- Thay đổi thời gian.
- Nhóm lớp hiếm.
- Ngôn ngữ/địa bàn/domain mới.
- Input thiếu hoặc ngoài phân phối.

Checkpoint có điểm trung bình cao nhưng suy giảm nghiêm trọng ở một nhóm quan trọng có thể không đáp ứng yêu cầu vận hành.

### 10.6. Kiểm tra calibration và failure cases

Với classification, xem reliability diagram, Expected Calibration Error hoặc Brier score nếu confidence được dùng trong quyết định. Phân tích confusion matrix và false positives/false negatives. Với regression, xem residual theo vùng giá trị. Với generative model, xem cả diversity và failure patterns.

## 11. Quy trình chọn checkpoint theo các cổng quyết định

### 11.1. Gate 1 — Phạm vi và quyền sử dụng

Loại ứng viên nếu:

- Không xác định được nguồn phát hành đáng tin.
- Không có quyền sử dụng cho mục đích bắt buộc.
- Terms cấm fine-tuning, thương mại hoặc phân phối theo nhu cầu dự án.
- Không đáp ứng policy nội bộ hoặc yêu cầu dữ liệu.
- Có điều kiện bắt buộc nhưng tổ chức không thể tuân thủ.

Nếu điều khoản chưa rõ, đánh dấu Unknown và yêu cầu xác minh trước khi tích hợp.

### 11.2. Gate 2 — Tương thích kỹ thuật

Loại hoặc đưa vào nhóm cần chuyển đổi nếu:

- Sai modality hoặc input schema.
- Không có kiến trúc/config đáng tin.
- Tokenizer/feature schema không tương thích.
- Không thể nạp weights an toàn.
- Thiếu preprocessing thiết yếu.
- Không đáp ứng phần cứng/latency bắt buộc.

### 11.3. Gate 3 — Chất lượng downstream

Chạy smoke test, frozen evaluation và fine-tuning validation. Giữ lại ứng viên đáp ứng ngưỡng metric và độ ổn định đã xác định.

### 11.4. Gate 4 — Vận hành và bảo trì

Đánh giá:

- Dễ cập nhật và tái lập.
- Tính sẵn có của artifact và dependency.
- Hỗ trợ framework.
- Monitoring và khả năng rollback.
- Model size, latency, memory.
- Tài liệu và cộng đồng/nhà phát hành hỗ trợ.

### 11.5. Bảng so sánh ứng viên

| Tiêu chí | Checkpoint A | Checkpoint B | Checkpoint C |
|---|---|---|---|
| Domain fit | Đánh giá | Đánh giá | Đánh giá |
| Objective fit | Đánh giá | Đánh giá | Đánh giá |
| Architecture/input compatibility | Pass/Fail | Pass/Fail | Pass/Fail |
| Provenance/hash | Verified/Unknown | Verified/Unknown | Verified/Unknown |
| License/use rights | Pass/Fail/Unknown | Pass/Fail/Unknown | Pass/Fail/Unknown |
| Frozen probe | Đo trên validation | Đo trên validation | Đo trên validation |
| Fine-tuning | Đo trên validation | Đo trên validation | Đo trên validation |
| Latency/memory | Đo trên phần cứng đích | Đo | Đo |
| Robustness | Đo | Đo | Đo |
| Kết luận | Giữ/Loại/Cần xác minh | Giữ/Loại/Cần xác minh | Giữ/Loại/Cần xác minh |

Không cộng các tiêu chí pháp lý thành điểm số để bù trừ bằng hiệu năng. Điều kiện bắt buộc phải là cổng pass/fail/unknown; chỉ xếp hạng hiệu năng giữa những ứng viên đã qua các cổng cần thiết.

## 12. Ví dụ hồ sơ lựa chọn cho image encoder

Giả sử nhóm cần phân loại ảnh sản phẩm trong môi trường bán lẻ. Có ba ứng viên:

- A: encoder ảnh tự nhiên, pretraining supervised, có model card và weights được phát hành kèm license rõ.
- B: encoder self-supervised trên tập ảnh sản phẩm gần domain đích, có benchmark retrieval tốt nhưng license ghi rõ chỉ dùng nghiên cứu.
- C: encoder lớn hơn, điểm benchmark cao, nhưng artifact được mirror từ nguồn không xác minh và thiếu preprocessing config.

### 12.1. Sàng lọc

- B có domain fit tốt nhưng nếu dự án cần thương mại thì điều khoản research-only không đạt gate quyền sử dụng.
- C có benchmark tốt nhưng provenance và preprocessing chưa xác minh; chưa đủ điều kiện đưa vào pipeline.
- A có thể là ứng viên khả thi nếu license, preprocessing và điều kiện sử dụng phù hợp.

### 12.2. Đánh giá kỹ thuật

Với A, nhóm cần:

1. Xác minh input RGB, resolution, crop và normalization.
2. Thay classification head bằng head có số lớp sản phẩm.
3. Chạy smoke test.
4. So sánh frozen linear probe và fine-tuning trên cùng label subsets.
5. Đánh giá theo nhóm sản phẩm và nguồn ảnh.
6. Đo latency trên thiết bị triển khai.

### 12.3. Quyết định

Chọn A nếu vượt ngưỡng validation và đáp ứng latency. B chỉ được xem xét nếu có quyền phù hợp hoặc điều khoản được chủ sở hữu cấp phép bổ sung. C cần xác minh nguồn, hash, config và quyền sử dụng trước khi tiếp tục. Ví dụ này cho thấy hiệu năng, domain fit và quyền sử dụng là các điều kiện riêng biệt.

## 13. Lưu manifest và quản lý phiên bản checkpoint

### 13.1. Thông tin cần lưu

Mỗi checkpoint được phê duyệt nên có manifest:

- Model name và version.
- Publisher/source URL hoặc registry path.
- Revision/commit.
- Artifact filename, format, size và SHA-256.
- Base checkpoint/lineage.
- Architecture/config version.
- Tokenizer/feature extractor version.
- Preprocessing/postprocessing.
- License/terms reference và ngày xác minh.
- Intended use và use restrictions.
- Evaluation dataset/split, metrics và seeds.
- Framework/dependency versions.
- Người hoặc nhóm phê duyệt theo quy trình nội bộ.

### 13.2. Ví dụ manifest YAML

~~~yaml
model:
  name: example-vision-encoder
  version: 1.2.0
  publisher: verified-publisher
  revision: release-1.2.0
artifact:
  file: encoder.safetensors
  format: safetensors
  sha256: "<record-verified-digest>"
architecture:
  family: vision-transformer
  config: config.json
preprocessing:
  input_size: [224, 224]
  color_space: RGB
  normalization: "<record-exact-mean-and-std>"
usage:
  license: "<record-exact-license>"
  commercial_use: "<verified-status>"
  fine_tuning: "<verified-status>"
  redistribution: "<verified-status>"
evaluation:
  protocol: frozen-probe-and-finetune
  validation_split: validation-v3
  seeds: [11, 23, 37]
~~~

Các giá trị trong ngoặc nhọn là chỗ cần điền từ nguồn đã xác minh, không phải giá trị mặc định. Không lưu manifest với trạng thái verified nếu chưa có bằng chứng tương ứng.

### 13.3. Versioning

Khi đổi weights, tokenizer, preprocessing hoặc license terms, tạo version mới của manifest. Không ghi đè hash cũ. Điều này giúp tái tạo kết quả và biết chính xác artifact nào đã được dùng trong một lần huấn luyện hoặc phát hành.

## 14. Lỗi thường gặp khi lựa chọn checkpoint

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chọn theo benchmark cao nhất | Bỏ qua domain và protocol | Đọc benchmark details, chạy validation riêng |
| Cho rằng open weights đồng nghĩa commercial use | Vi phạm điều khoản | Kiểm tra license/terms của đúng weights |
| Chỉ đọc license code | Bỏ sót điều kiện weights/data | Kiểm tra từng thành phần |
| Bỏ qua base model license | Không tuân thủ lineage | Lưu parent checkpoint và terms |
| Dùng tokenizer khác | Token IDs không còn khớp embedding | Dùng tokenizer đi kèm checkpoint |
| Bỏ qua normalization | Input distribution sai | Tái tạo preprocessing chính xác |
| Nạp checkpoint không rõ nguồn | Rủi ro code hoặc artifact độc hại | Xác minh publisher, hash và format |
| Bật remote code tùy tiện | Thực thi code không được review | Review source và dependency |
| strict=False để bỏ qua mọi mismatch | Nạp thiếu weights mà không biết | Allowlist mismatch có chủ đích |
| Chọn bằng test score | Test leakage | Chọn bằng validation, khóa test |
| Chỉ đo frozen probe | Không biết khả năng fine-tune | Bổ sung partial/full fine-tuning |
| Không đo latency thực tế | Không đáp ứng deployment | Benchmark trên hardware đích |
| Không lưu revision/hash | Không tái lập được | Lưu manifest và checksum |

## 15. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng tình huống giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Phân biệt checkpoint và kiến trúc

Một file chứa tensor weights nhưng không có config, tokenizer hoặc preprocessing. Vì sao file này chưa đủ để tái tạo chính xác pipeline inference?

### Bài 2 — Chọn image encoder

Tác vụ đích là phân loại ảnh X-quang. Ứng viên A pretrain trên ảnh tự nhiên với nhiều dữ liệu; ứng viên B pretrain trên ảnh y tế nhưng có ít dữ liệu hơn. Nên chọn ứng viên nào ngay lập tức? Cần thêm bằng chứng gì?

### Bài 3 — Tokenizer mismatch

Một language model checkpoint dùng vocabulary 50.000 token. Bạn thay tokenizer bằng vocabulary khác cùng kích thước. Vì sao model vẫn có thể cho output sai dù tensor shapes không đổi?

### Bài 4 — License

Một checkpoint công khai weights nhưng license ghi chỉ dùng cho nghiên cứu phi thương mại. Dự án dự kiến đưa model vào sản phẩm trả phí. Trạng thái gate quyền sử dụng là gì?

### Bài 5 — Provenance và hash

Một mirror cung cấp SHA-256 của file nhưng không có nguồn chính thức để đối chiếu. Hash đó chứng minh điều gì và không chứng minh điều gì?

### Bài 6 — Nạp state dict

Bạn thay classification head nên một số head keys không khớp, còn backbone keys và shapes khớp. Có thể dùng strict=False không? Cần ghi nhận và kiểm tra điều gì?

### Bài 7 — Checkpoint audio

Model card yêu cầu 16 kHz mono. Dữ liệu gốc là 48 kHz stereo. Chỉ sửa metadata sample rate thành 16 kHz có đủ không? Cần xử lý ra sao?

### Bài 8 — Chọn checkpoint bằng test

Bạn thử 5 checkpoint và chọn checkpoint có test F1 cao nhất. Vì sao kết quả test không còn độc lập? Quy trình đúng là gì?

### Bài 9 — Quyết định với thông tin thiếu

Một model có domain fit và validation score tốt nhưng thiếu thông tin license và parent checkpoint. Có nên đưa thẳng vào sản phẩm không? Cần làm gì trước?

### Lời giải tự đối chiếu

**Bài 1.** Weights chỉ có ý nghĩa khi được nạp vào đúng kiến trúc và dùng đúng preprocessing. Thiếu config có thể khiến layer dimensions, input size, tokenizer, normalization hoặc output mapping sai.

**Bài 2.** Chưa thể chọn ngay. B có domain fit gần hơn nhưng cần kiểm tra chất lượng, nguồn dữ liệu, license và benchmark; A có quy mô pretraining lớn nhưng có thể khác domain. Chạy cùng downstream validation, frozen probe và fine-tuning theo protocol công bằng.

**Bài 3.** Token ID là chỉ số gắn với một token cụ thể. Cùng kích thước vocabulary không có nghĩa cùng mapping; embedding row sẽ đại diện token khác nên input semantics bị lệch.

**Bài 4.** Gate quyền sử dụng là Fail đối với mục đích thương mại theo điều khoản đã nêu, trừ khi có cấp phép bổ sung hợp lệ.

**Bài 5.** Hash giúp nhận diện file có khớp với digest được mirror công bố hay không. Nó không xác minh publisher, nguồn gốc, tính hợp pháp hoặc license nếu không có hash tham chiếu đáng tin cậy.

**Bài 6.** Có thể dùng strict=False chỉ khi đã xác định mismatch là head được thay có chủ đích. Ghi lại missing/unexpected keys, kiểm tra backbone được nạp đầy đủ và khởi tạo head mới đúng số lớp; không bỏ qua mismatch ngoài dự kiến.

**Bài 7.** Không. Phải resample waveform thực sự từ 48 kHz xuống 16 kHz và xử lý/mix channels thành mono theo đúng preprocessing; sau đó kiểm tra duration và âm thanh.

**Bài 8.** Test đã được dùng để chọn mô hình nên trở thành một phần của tuning. Dùng validation để chọn checkpoint và hyperparameters, sau đó chỉ đánh giá test một lần theo protocol đã khóa.

**Bài 9.** Không. License và lineage là điều kiện bắt buộc cần xác minh. Tìm tài liệu chính thức, kiểm tra điều khoản của base model và weights; nếu vẫn chưa rõ, yêu cầu chủ sở hữu hoặc bộ phận pháp lý/compliance xác nhận trước khi tích hợp.

## 16. Checklist lựa chọn checkpoint

- [ ] Downstream task, modality, input/output schema và deployment constraints đã rõ.
- [ ] Đã xác minh kiến trúc, config và model version.
- [ ] Domain và pretraining objective phù hợp với giả thuyết chuyển giao.
- [ ] Preprocessing/tokenizer/feature schema được cung cấp và kiểm tra.
- [ ] Model card và benchmark protocol đã được đọc.
- [ ] Publisher, source, revision và lineage có thể xác minh.
- [ ] Artifact hash đã đối chiếu với nguồn tin cậy.
- [ ] Định dạng weights và cách load đáp ứng yêu cầu bảo mật.
- [ ] Dependency và remote code đã được kiểm tra.
- [ ] License của weights, code, data và tokenizer đã được xem xét riêng.
- [ ] Quyền sử dụng nội bộ/thương mại/fine-tune/redistribution phù hợp.
- [ ] Acceptable-use policy và các hạn chế liên quan đã được kiểm tra.
- [ ] Quyền dùng dữ liệu downstream và điều khoản hosted service đã rõ.
- [ ] State dict keys, tensor shapes và số tham số được nạp đã kiểm tra.
- [ ] Smoke test pass với input đúng schema.
- [ ] Frozen probe/k-NN và fine-tuning được đánh giá trên validation.
- [ ] Label budget và seed protocol công bằng giữa ứng viên.
- [ ] Robustness, calibration và failure cases được xem xét.
- [ ] Latency, memory, throughput được đo trên phần cứng đích.
- [ ] Manifest lưu revision, hash, license evidence, config và kết quả đánh giá.
- [ ] Mọi điều kiện bắt buộc có trạng thái Pass; Unknown đã được xử lý trước phát hành.

**Ghi nhớ:** Chọn checkpoint cần đồng thời xác minh độ phù hợp kỹ thuật và điều kiện sử dụng. Hãy bắt đầu từ downstream specification, so sánh domain, objective, architecture, preprocessing và compute; đọc model card, provenance, lineage và license của từng thành phần. Xác minh artifact bằng nguồn tin cậy và checksum, nạp weights theo cách an toàn, kiểm tra tensor compatibility rồi chạy smoke test. Cuối cùng, so sánh frozen representation và fine-tuning trên validation với cùng split, label budget và tuning budget. Không dùng benchmark hoặc tên license thay cho bằng chứng. Một checkpoint chỉ sẵn sàng tích hợp khi **đúng kỹ thuật, có nguồn gốc rõ và đáp ứng các quyền sử dụng bắt buộc**.
