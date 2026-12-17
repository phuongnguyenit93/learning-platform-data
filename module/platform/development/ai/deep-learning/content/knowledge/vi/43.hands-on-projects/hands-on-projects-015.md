# Hoàn thiện nghiên cứu so sánh với ablation, nhiều seed và model card

> **Chương:** Dự án thực hành  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu dự án

Dự án này hướng dẫn hoàn thiện một nghiên cứu so sánh mô hình từ kết quả thử nghiệm ban đầu thành một báo cáo có thể kiểm tra và tái lập. Người học sẽ kiểm tra thành phần nào tạo ra cải thiện, đo độ biến thiên giữa các lần chạy, phân tích khác biệt có ý nghĩa thực tiễn và viết model card mô tả phạm vi sử dụng cùng giới hạn của mô hình.

Sau khi hoàn thành, người học có thể:

1. Chuyển câu hỏi nghiên cứu thành giả thuyết và phép đo có thể kiểm chứng.
2. Đóng băng protocol trước khi chạy các thí nghiệm xác nhận.
3. Thiết kế ablation để tách đóng góp của kiến trúc, loss, dữ liệu, augmentation và preprocessing.
4. Phân biệt ablation đơn yếu tố, factorial experiment và interaction effects.
5. Chạy nhiều random seeds theo cùng split và protocol.
6. Tổng hợp mean, standard deviation, confidence interval và paired differences đúng cách.
7. Phân biệt biến thiên giữa seeds với bất định do lấy mẫu dữ liệu.
8. Tránh test-set reuse, p-hacking, cherry-picking và multiple-comparison errors.
9. Báo cáo quality, robustness, calibration và deployment cost.
10. Lưu cấu hình, mã nguồn, dữ liệu, checkpoint và kết quả để tái lập.
11. Viết model card gồm intended use, out-of-scope use, data, evaluation, limitations và monitoring.
12. Đưa ra kết luận có giới hạn, gắn với bằng chứng và bối cảnh triển khai.

## 1. Bối cảnh: từ kết quả tốt đến nghiên cứu đáng tin

Một thí nghiệm ban đầu có thể cho thấy mô hình B tốt hơn mô hình A. Nhưng chỉ một lần chạy không trả lời được:
- Cải thiện có ổn định qua random seeds không?
- Thành phần mới nào tạo ra cải thiện?
- Cải thiện đến từ kiến trúc, augmentation, loss, preprocessing hay tuning?
- Kết quả có phụ thuộc vào một split hoặc một nhóm dữ liệu không?
- Mô hình có cải thiện đủ lớn để biện minh cho latency, memory và chi phí không?
- Mô hình có thể dùng trong phạm vi nào và không nên dùng ở đâu?

Một nghiên cứu hoàn chỉnh cần ba lớp bằng chứng:

1. **Ablation:** kiểm tra thành phần nào đóng góp vào kết quả.
2. **Repeated runs:** đo biến thiên do randomness và độ ổn định của kết luận.
3. **Model card:** ghi rõ model được thiết kế cho ai, trong điều kiện nào, đã được đánh giá ra sao và còn giới hạn gì.

Ba lớp này bổ sung cho nhau. Ablation không thay thế nhiều seeds; nhiều seeds không thay thế đánh giá trên population phù hợp; model card không biến một thí nghiệm yếu thành bằng chứng mạnh.

### 1.1. Tình huống dự án minh họa

Giả sử nhóm nghiên cứu so sánh hai hệ thống phân loại tín hiệu:
- Model A dùng encoder cơ sở.
- Model B dùng encoder mới, augmentation mạnh hơn và loss có trọng số theo lớp.

Kết quả ban đầu cho thấy B có macro-F1 cao hơn. Vì có ba thay đổi cùng lúc, chưa thể biết cải thiện đến từ đâu. Nhóm cần:
- Chạy ablation từng thành phần.
- Giữ cùng data split và tuning budget.
- Chạy nhiều seeds.
- Kiểm tra các nhóm dữ liệu.
- Đo latency và memory.
- Viết model card nêu rõ phạm vi đánh giá.

Các con số trong ví dụ ở bài này chỉ để minh họa phương pháp; chúng không phải kết quả benchmark của một model thực tế.

## 2. Chốt câu hỏi nghiên cứu và giả thuyết

Bắt đầu bằng một câu hỏi hẹp, có thể trả lời bằng thí nghiệm.

Ví dụ:
- H1: Augmentation theo miền dữ liệu cải thiện macro-F1 trên dữ liệu nhiễu.
- H2: Loss có trọng số cải thiện recall lớp hiếm nhưng có thể giảm precision.
- H3: Encoder mới tăng chất lượng nhưng tăng p95 latency.
- H4: Lợi ích của encoder mới tập trung ở nhóm có input dài.
- H5: Cải thiện quan sát được vẫn tồn tại qua nhiều seeds và data splits.

Mỗi giả thuyết cần chỉ rõ:

| Thành phần | Câu hỏi |
|---|---|
| Population | Kết luận áp dụng cho nhóm dữ liệu/người dùng nào? |
| Intervention | Thành phần nào được thay đổi? |
| Comparator | So với baseline nào? |
| Outcome | Metric chính là gì? |
| Analysis unit | Sample, subject, series, graph hay group? |
| Protocol | Split, seeds, tuning và stopping rule ra sao? |
| Practical threshold | Cải thiện tối thiểu nào đáng quan tâm? |

### 2.1. Chọn primary metric trước

Chọn một metric chính phù hợp với mục tiêu sản phẩm hoặc khoa học. Ví dụ:
- Macro-F1 khi các lớp cần trọng số tương đương.
- PR-AUC khi positive class hiếm.
- MAE/RMSE cho regression.
- WER/CER cho speech recognition.
- mAP/mIoU cho vision.
- MRR/Hits@K cho ranking hoặc link prediction.

Có thể báo nhiều secondary metrics, nhưng không nên xem tất cả metric là primary rồi chỉ nhấn mạnh metric cho kết quả thuận lợi.

### 2.2. Định nghĩa practical significance

Một khác biệt có ý nghĩa thống kê chưa chắc có ý nghĩa thực tiễn. Trước thí nghiệm, hãy xác định:
- Cải thiện metric tối thiểu có giá trị.
- Mức tăng latency tối đa chấp nhận được.
- Memory budget.
- Chi phí inference hoặc training.
- Mức giảm false negative/false positive cần đạt.
- Các subgroup không được suy giảm quá ngưỡng.

Nếu không định nghĩa trước, nhóm dễ chọn ngưỡng sau khi đã xem kết quả.

## 3. Đóng băng experimental protocol

Trước khi chạy confirmatory experiments, lưu một protocol version.

Protocol nên ghi:
- Dataset version và data manifest.
- Train/validation/test split IDs.
- Group/time split policy.
- Preprocessing và augmentation.
- Model architectures và parameter ranges.
- Primary/secondary metrics.
- Random seeds.
- Hyperparameter search budget.
- Optimizer, schedule, batch size và stopping rule.
- Checkpoint selection rule.
- Statistical analysis plan.
- Hardware/software versions.
- Exclusion criteria.
- Quy tắc xử lý failed runs.

### 3.1. Development và confirmation

Có thể chia quy trình thành:
- **Development phase:** thử ý tưởng, debug, chọn cấu hình bằng training và validation data.
- **Confirmation phase:** chạy protocol đã khóa trên seeds/folds đã định, không thay đổi tiêu chí sau khi xem kết quả.
- **Final test:** chỉ mở một lần theo quy tắc đã định để báo cáo cuối cùng.

Nếu phải sửa protocol sau khi xem kết quả xác nhận, ghi rõ thay đổi và xem kết quả đó là exploratory. Cần một evaluation set độc lập mới nếu muốn có xác nhận không bị ảnh hưởng bởi lần xem trước.

### 3.2. Lưu protocol có version

Mỗi thay đổi protocol tạo version mới, ví dụ:
- protocol-v1: baseline và primary metric.
- protocol-v2: bổ sung subgroup analysis.
- protocol-v3: sửa bug data loader.

Không ghi đè protocol cũ. Ghi lý do, ngày thay đổi và thí nghiệm bị ảnh hưởng.

## 4. Ablation study là gì?

Ablation study loại bỏ hoặc thay đổi có kiểm soát một thành phần của hệ thống để ước lượng đóng góp của thành phần đó.

Ví dụ một mô hình có:
- Encoder.
- Attention block.
- Data augmentation.
- Class-weighted loss.
- Pretrained initialization.
- Auxiliary objective.

Ablation có thể:
- Bỏ attention block.
- Tắt augmentation.
- Thay weighted loss bằng standard loss.
- Train từ scratch thay vì pretrained.
- Bỏ auxiliary objective.

Nếu metric giảm khi bỏ thành phần, đó là bằng chứng thành phần có ích trong cấu hình và protocol đã kiểm tra. Nó không chứng minh thành phần luôn hữu ích trong mọi dataset hoặc mọi kiến trúc.

### 4.1. Full model và ablated model

Đặt:
- M_full: cấu hình đầy đủ.
- M_minus_i: cấu hình đầy đủ nhưng bỏ thành phần i.

Với metric càng cao càng tốt:

\[
\Delta_i = S(M_{\mathrm{full}})-S(M_{-i}).
\]

Với loss/error càng thấp càng tốt:

\[
\Delta_i = E(M_{-i})-E(M_{\mathrm{full}}).
\]

Quy ước này làm \(\Delta_i>0\) biểu thị thành phần có lợi. Luôn ghi rõ metric và chiều tốt hơn để tránh đảo dấu.

### 4.2. Ablation không phải luôn là phép đo nhân quả hoàn hảo

Bỏ một thành phần có thể làm thay đổi:
- Số tham số.
- Optimization dynamics.
- Regularization.
- Compute.
- Khả năng hội tụ.
- Tương tác với thành phần khác.

Do đó, kết luận đúng là thành phần có đóng góp trong hệ thống được thử nghiệm. Muốn khẳng định cơ chế, cần thiết kế thêm controls hoặc thí nghiệm phân tích.

## 5. Xây dựng ablation matrix

Bắt đầu bằng bảng liệt kê các thành phần và biến thể.

| ID | Encoder | Attention | Augmentation | Loss | Pretraining |
|---|---|---|---|---|---|
| A0 | Base | Off | Off | Standard | Scratch |
| A1 | Base | On | Off | Standard | Scratch |
| A2 | Base | On | On | Standard | Scratch |
| A3 | Base | On | On | Weighted | Scratch |
| A4 | New | On | On | Weighted | Pretrained |

Bảng trên minh họa một chuỗi thay đổi tích lũy, không tự tách được mọi hiệu ứng. Ví dụ A4 khác A3 ở cả encoder và pretraining. Nếu cần biết riêng đóng góp của hai yếu tố này, phải thêm các cấu hình kiểm soát tương ứng.

### 5.1. Component ablation

So sánh full model với từng biến thể chỉ bỏ một thành phần:
- Full.
- Full minus attention.
- Full minus augmentation.
- Full minus auxiliary loss.
- Full minus pretrained initialization.

Giữ các phần khác giống nhau. Đây thường là cách dễ diễn giải nhất khi số thành phần ít.

### 5.2. Replacement ablation

Thay một thành phần bằng phương án khác:
- Attention pooling thay mean pooling.
- GRU thay Transformer encoder.
- Focal loss thay cross-entropy.
- Frozen encoder thay fine-tuning.
- Quantized inference thay full precision.

Replacement ablation trả lời phương án nào tốt hơn trong một protocol, nhưng không nhất thiết đo đóng góp độc lập của một thành phần.

### 5.3. Capacity control

Nếu bỏ block làm số tham số giảm mạnh, cải thiện có thể liên quan đến capacity hoặc regularization. Có thể bổ sung:
- Parameter-matched baseline.
- Compute-matched baseline.
- Hidden dimension điều chỉnh để gần số tham số.
- Training budget tương đương.

Báo cả số tham số và compute; không cần ép mọi model có cấu trúc giống nhau.

### 5.4. Negative controls

Negative controls giúp phát hiện shortcut hoặc lỗi pipeline:
- Shuffle labels trong train: model không nên đạt metric cao bất thường.
- Shuffle một feature quan trọng: kiểm tra mức phụ thuộc.
- Randomize edges trong graph task: kiểm tra topology.
- Tắt augmentation: kiểm tra contribution.
- Dùng dummy predictor: kiểm tra metric và data alignment.

Negative control cần được chọn theo task; một số phép shuffle có thể tạo phân phối phi thực tế nên chỉ dùng như chẩn đoán.

## 6. Ablation đơn yếu tố và factorial design

### 6.1. One-factor-at-a-time

Thay đổi một yếu tố trong khi giữ các yếu tố khác cố định.

Ưu điểm:
- Dễ hiểu.
- Dễ triển khai.
- Phù hợp khi cần kiểm tra một thành phần cụ thể.

Hạn chế:
- Không phát hiện đầy đủ interaction effects.
- Kết luận có thể phụ thuộc cấu hình nền được chọn.
- Số thí nghiệm tăng nếu nhiều yếu tố.

### 6.2. Factorial experiment

Nếu có hai yếu tố A và B, mỗi yếu tố có hai mức (off/on), chạy bốn cấu hình:

| Cấu hình | A | B |
|---|---:|---:|
| 00 | Off | Off |
| 10 | On | Off |
| 01 | Off | On |
| 11 | On | On |

Với metric S, main effect của A có thể ước lượng bằng:

\[
E_A=\frac{(S_{10}+S_{11})-(S_{00}+S_{01})}{2}.
\]

Main effect của B:

\[
E_B=\frac{(S_{01}+S_{11})-(S_{00}+S_{10})}{2}.
\]

Interaction:

\[
I_{AB}=S_{11}-S_{10}-S_{01}+S_{00}.
\]

Nếu I_AB khác zero đáng kể, tác động của A phụ thuộc trạng thái của B. Công thức là hiệu ứng trên thang metric đã chọn; với metric phi tuyến hoặc bounded, diễn giải cần thận trọng.

### 6.3. Khi nào cần factorial design?

Dùng khi có lý do cho rằng các thành phần tương tác:
- Augmentation có thể chỉ hữu ích với một encoder.
- Weighted loss có thể chỉ cải thiện recall khi sampler được cân bằng.
- Attention có thể chỉ hữu ích khi context dài.
- Quantization có thể ảnh hưởng khác nhau theo batch size.

Nếu có nhiều yếu tố, full factorial có thể tốn kém. Có thể dùng fractional factorial hoặc staged design, nhưng phải nêu hiệu ứng nào không thể tách riêng.

## 7. Ablation cho các modality

### 7.1. Ảnh và video

Có thể ablate:
- Pretrained backbone.
- Multi-scale feature pyramid.
- Attention block.
- Resolution.
- Color augmentation.
- Mixup/CutMix.
- Temporal module cho video.

Giữ train/validation images và augmentation seeds nhất quán. Báo mAP/mIoU theo class và object size. Khi bỏ một block, kiểm tra số tham số, receptive field và inference latency.

### 7.2. Âm thanh và tiếng nói

Có thể ablate:
- Mel-spectrogram settings.
- SpecAugment.
- Convolutional frontend.
- Recurrent/Transformer encoder.
- CTC hoặc attention decoder.
- Language model rescoring.

Giữ sample rate, audio segmentation, transcript normalization và decoding budget nhất quán. Báo WER/CER theo language, accent/noise conditions nếu population cho phép.

### 7.3. Văn bản và language models

Có thể ablate:
- Tokenizer/vocabulary.
- Positional encoding.
- Attention layers.
- Context length.
- Pretraining data.
- Instruction tuning.
- Retrieval augmentation.
- Fine-tuning strategy.

Không dùng cùng test prompts để tune nhiều lần. Kiểm soát contamination, overlap giữa train/evaluation corpora và decoding settings.

### 7.4. Chuỗi thời gian

Có thể ablate:
- Lookback length.
- Calendar features.
- Known-future covariates.
- Decomposition/normalization.
- Recurrent/convolution/attention block.
- Direct vs recursive forecasting.
- Loss function.

Dùng temporal splits và fold-safe preprocessing. Báo error theo horizon, series và regime; không random split overlapping windows.

### 7.5. Đồ thị

Có thể ablate:
- Message-passing layers.
- Neighbor sampling fanout.
- Edge features.
- Self-loops.
- Readout/pooling.
- Positional/structural encoding.
- Graph augmentation.

Loại target edges/labels khỏi message graph theo protocol. Báo transductive/inductive setting, graph size, degree groups và neighbor retrieval cost.

## 8. Thiết kế nhiều random seeds

Một run phụ thuộc vào nhiều nguồn randomness:
- Parameter initialization.
- Data shuffling.
- Dropout.
- Augmentation.
- Negative sampling.
- Neighbor sampling.
- CUDA kernels hoặc distributed execution.

Chạy nhiều seeds giúp ước lượng mức biến thiên do những yếu tố ngẫu nhiên này trong protocol cụ thể.

### 8.1. Chọn số seeds

Không có số seeds phù hợp cho mọi bài toán. Thực tế:
- 3 seeds có thể hữu ích cho smoke test, nhưng thường quá ít cho kết luận chắc chắn.
- 5 seeds thường là điểm khởi đầu tốt hơn cho nghiên cứu nhỏ.
- 10 hoặc nhiều hơn giúp ước lượng variability tốt hơn khi nguồn lực cho phép.

Số seeds cần dựa trên effect size dự kiến, variance, chi phí và mục tiêu inference. Nếu kết quả gần nhau, cần nhiều runs hơn hoặc thiết kế paired/blocked tốt hơn.

### 8.2. Seed không thay thế data split

Nhiều seeds trên cùng một split chỉ đo một phần uncertainty. Nếu population sample có thể thay đổi đáng kể, cần nhiều group splits hoặc resampling phù hợp.

Phân biệt:
- Run-to-run variability: initialization, data order, dropout.
- Split variability: cách chia dữ liệu.
- Sampling uncertainty: dữ liệu test là một mẫu của population.
- Measurement variability: benchmark latency/energy.

Báo rõ nguồn uncertainty nào đã được đo.

### 8.3. Paired seeds

Để so sánh A và B, dùng cùng:
- Data split.
- Seed identifiers.
- Evaluation examples.
- Preprocessing.
- Metric code.

Với mỗi seed k, tính chênh lệch:

\[
d_k=S_{B,k}-S_{A,k}.
\]

Phân tích d_k theo cặp thường dễ diễn giải hơn so sánh hai nhóm run độc lập, vì các yếu tố chung được kiểm soát một phần.

### 8.4. Không chọn seed đẹp nhất

Không loại seed chỉ vì kết quả thấp. Chỉ loại run nếu có tiêu chí lỗi kỹ thuật được định nghĩa trước, ví dụ:
- Job bị kill do infrastructure failure.
- Checkpoint corrupt.
- Data loader lỗi.
- Run không hoàn thành protocol.

Ghi run bị loại, lý do và cách xử lý. Divergence do model/optimizer là kết quả thực nghiệm, không phải lý do tự động để xóa run.

## 9. Thiết lập randomness và reproducibility

Ví dụ hàm seed cho Python, NumPy và PyTorch:

~~~python
import os
import random
import numpy as np
import torch


def set_seed(seed, deterministic=False):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    if deterministic:
        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True
        torch.use_deterministic_algorithms(True)
~~~

Một số thao tác deterministic có thể chậm hoặc không được hỗ trợ. Cần ghi environment variables, CUDA/PyTorch versions và cảnh báo nếu bật deterministic algorithms gây lỗi. Không khẳng định hai máy khác nhau sẽ tạo bitwise-identical results.

### 9.1. Seed cho DataLoader workers

Nếu dùng multiprocessing, cần seed worker để tránh workers sinh cùng random sequence ngoài ý muốn.

~~~python
def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2 ** 32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)


def make_generator(seed):
    generator = torch.Generator()
    generator.manual_seed(seed)
    return generator
~~~

Khi tạo DataLoader, truyền worker_init_fn=seed_worker và generator=make_generator(seed). Với distributed training, cần quy tắc seed riêng theo rank và epoch để đảm bảo sharding đúng.

### 9.2. Seed phải gắn với run

Mỗi run nên có:
- experiment_id.
- model_variant.
- seed.
- split_id.
- config_hash.
- code_commit.
- start/end time.
- status.
- checkpoint path.

Không chỉ ghi seed vào log console rồi bỏ mất mapping giữa seed và artifact.

## 10. Tổng hợp kết quả qua nhiều seeds

Giả sử metric của K runs là \(s_1,\ldots,s_K\).

Mean:

\[
\bar s=\frac1K\sum_{k=1}^{K}s_k.
\]

Sample standard deviation:

\[
SD=
\sqrt{\frac{1}{K-1}\sum_{k=1}^{K}(s_k-\bar s)^2}.
\]

Standard error of the mean:

\[
SEM=\frac{SD}{\sqrt K}.
\]

Mean ± SD mô tả độ phân tán giữa runs. Mean ± SEM mô tả độ chính xác ước lượng mean theo giả định sampling của runs. Chúng không phải cùng một thứ.

### 10.1. Confidence interval cho mean

Nếu các runs độc lập và giả định phù hợp, khoảng t-interval:

\[
\bar s\pm t_{1-\alpha/2,K-1}\frac{SD}{\sqrt K}.
\]

Với K nhỏ, interval có thể rộng và nhạy với giả định phân phối. Cần ghi phương pháp, số runs và đơn vị độc lập.

### 10.2. Paired difference

Với chênh lệch d_k giữa hai model trên cùng seed/split:

\[
\bar d=\frac1K\sum_{k=1}^{K}d_k.
\]

Tính SD_d và CI của paired differences. Báo cả:
- Mean score của từng model.
- Mean paired difference.
- Confidence interval của difference.
- Số cặp runs.
- Practical threshold.

### 10.3. Statistical significance và practical significance

P-value nhỏ không cho biết effect có quan trọng về sản phẩm. Cần báo:
- Effect size.
- Confidence interval.
- Practical threshold.
- Chi phí bổ sung.
- Subgroup effects.

Không dùng câu “model tốt hơn” chỉ vì p-value dưới một ngưỡng, nếu effect rất nhỏ hoặc CI vẫn bao gồm các mức không đáng kể.

## 11. Bootstrap và đơn vị lấy mẫu

Bootstrap có thể ước lượng uncertainty bằng cách resample dữ liệu hoặc đơn vị phân tích. Đơn vị resample phải phản ánh cấu trúc phụ thuộc.

Ví dụ:
- Ảnh nhiều ảnh của cùng người: resample theo người, không theo từng ảnh độc lập.
- Audio nhiều đoạn của cùng speaker: resample theo speaker.
- Text nhiều đoạn của cùng document/user: resample theo document/user.
- Time series: block bootstrap hoặc resample theo series phù hợp, tránh phá cấu trúc thời gian.
- Graph: resample theo graph nếu graphs độc lập; node trong cùng graph thường không độc lập.
- Video: resample theo video/subject, không theo frame đơn lẻ nếu frame phụ thuộc.

### 11.1. Paired bootstrap

Nếu hai model dự đoán cùng examples, lấy cùng bootstrap indices cho cả hai rồi tính difference. Cách này giữ pairing và thường giảm variance so với resample độc lập.

### 11.2. Không bootstrap seeds và examples như nhau

Resampling seeds đo variability giữa runs. Resampling test examples đo uncertainty do sample population. Hai nguồn này khác nhau. Nếu cần cả hai, thiết kế hierarchical analysis hoặc báo riêng từng nguồn.

### 11.3. Bootstrap không sửa được leakage

Bootstrap trên test predictions không khắc phục việc test set đã được dùng để tune model. Evaluation protocol phải được bảo vệ trước khi áp dụng thống kê.

## 12. So sánh nhiều model và multiple comparisons

Khi thử nhiều architectures, ablations, seeds và metrics, xác suất tìm thấy một kết quả có vẻ tốt do ngẫu nhiên tăng lên.

Cần:
- Định nghĩa primary comparison.
- Định nghĩa primary metric.
- Hạn chế số hypothesis confirmatory.
- Ghi các phân tích exploratory.
- Dùng correction hoặc hierarchical strategy khi kiểm định nhiều hypotheses.
- Báo tất cả variants đã thử, không chỉ winner.

Một số phương pháp:
- Holm correction cho family-wise error.
- Benjamini-Hochberg để kiểm soát false discovery rate trong một số bối cảnh.
- Pre-registration/protocol lock để giảm lựa chọn sau khi xem dữ liệu.
- Nested validation cho model selection.

Không áp dụng correction máy móc mà không định nghĩa family of tests. Hãy nêu rõ tập so sánh nào được xem là một family.

### 12.1. P-hacking và cherry-picking

Các hành vi cần tránh:
- Chạy seeds đến khi có kết quả đẹp rồi dừng.
- Thử nhiều metrics rồi chỉ báo metric có lợi.
- Thay subgroup definitions sau khi xem kết quả.
- Bỏ run kém mà không có tiêu chí kỹ thuật.
- Điều chỉnh threshold trên test.
- Báo best checkpoint từ test curve.
- Không công bố ablations thất bại.

Lưu log đầy đủ và báo cả kết quả không cải thiện.

## 13. Kiểm soát fairness giữa các ablations

Ablation cần giữ những điều kiện liên quan giống nhau:
- Data splits.
- Feature availability.
- Preprocessing.
- Training budget.
- Seeds.
- Optimizer/schedule khi mục tiêu yêu cầu.
- Early stopping.
- Checkpoint selection.
- Evaluation code.

Nếu một ablation cần hyperparameters khác để train ổn định, có thể tuning nhưng phải áp dụng search budget tương đương và công bố.

### 13.1. Fixed hyperparameters và retuned ablations

Có hai câu hỏi:
- **Fixed-hyperparameter ablation:** thành phần thay đổi ảnh hưởng thế nào khi giữ training recipe cố định?
- **Retuned ablation:** mỗi biến thể đạt mức tốt nhất nào sau tuning hợp lý?

Cả hai có thể hữu ích. Fixed protocol cô lập thay đổi nhưng có thể bất lợi cho variant; retuned protocol phản ánh best feasible performance nhưng thêm tuning variability. Nêu rõ mục tiêu của từng bảng.

### 13.2. Parameter và compute budget

Báo:
- Parameter count.
- Training FLOPs hoặc accelerator-hours nếu đo.
- Epochs/steps.
- Batch size.
- Inference latency.
- Peak memory.

Một ablation bỏ block có thể ít compute hơn. Nếu muốn so quality per compute, đó là một outcome khác với so quality ở cùng training steps.

## 14. Phân tích subgroup và robustness

Metric trung bình có thể che giấu nhóm mà model hoạt động kém.

Phân tích theo:
- Class/label.
- Demographic hoặc domain group khi được phép và có cơ sở.
- Input quality.
- Length/resolution.
- Noise level.
- Time period/regime.
- Graph degree/size.
- Device/source.

### 14.1. Subgroup definitions

Định nghĩa subgroup trước khi mở test results nếu có thể. Tránh tạo nhiều nhóm nhỏ sau đó chỉ chọn nhóm có kết quả thuận lợi.

Báo:
- Sample count.
- Positive/negative counts.
- Metric và CI.
- Missingness.
- Cảnh báo sample size nhỏ.

Không suy luận rộng từ subgroup quá ít mẫu.

### 14.2. Robustness ablations

Thử điều kiện:
- Input noise/corruption.
- Missing features.
- Distribution shift.
- Stale data.
- Long/short inputs.
- Rare classes.
- Edge perturbations.
- Different devices or acquisition sources.

Các perturbations cần phản ánh lỗi thực tế; không chỉ thêm noise tùy tiện.

### 14.3. Calibration và uncertainty

Nếu model score được dùng để quyết định hoặc chuyển review:
- Reliability diagram.
- Brier score/ECE.
- Calibration theo subgroup.
- Abstention coverage-risk curve.
- OOD detection behavior.

Confidence cao không đồng nghĩa dự đoán đúng, nhất là ngoài distribution.

## 15. Đánh giá chi phí và Pareto trade-offs

Nghiên cứu hoàn chỉnh cần trả lời chất lượng tăng thêm có xứng đáng với chi phí hay không.

Đo:
- Training wall-clock.
- Accelerator-hours.
- Hyperparameter search cost.
- Parameter count.
- Model artifact size.
- Inference p50/p95/p99 latency.
- Throughput.
- Peak memory.
- Energy hoặc monetary cost nếu có phương pháp đo.

### 15.1. Quality-cost table

| Variant | Primary quality | Training cost | p95 latency | Peak memory | Params |
|---|---:|---:|---:|---:|---:|
| Baseline | ... | ... | ... | ... | ... |
| Full model | ... | ... | ... | ... | ... |
| Minus component A | ... | ... | ... | ... | ... |
| Minus component B | ... | ... | ... | ... | ... |

Không điền số liệu giả định như kết quả thật. Mỗi số phải gắn với run IDs và measurement protocol.

### 15.2. Pareto frontier

Một variant bị dominate nếu có một variant khác chất lượng không thấp hơn và cost không cao hơn, đồng thời tốt hơn ít nhất một chiều.

Nếu model mới tăng quality rất nhỏ nhưng làm latency hoặc memory vượt deployment budget, nó có thể không phải lựa chọn phù hợp.

### 15.3. Lifecycle cost

Tách:
- Cost nghiên cứu/training.
- Cost tuning.
- Cost inference theo traffic.
- Cost storage/monitoring.
- Cost human review hoặc fallback nếu có.

Model được train một lần nhưng serve hàng triệu request có thể bị chi phối bởi inference cost.

## 16. Viết model card

Model card là tài liệu mô tả model, mục đích, dữ liệu, evaluation, giới hạn và điều kiện sử dụng. Nó giúp người dùng và người triển khai hiểu bằng chứng hiện có, tránh sử dụng model ngoài phạm vi đã đánh giá.

Model card không chỉ là model architecture summary và không thay thế:
- Dataset documentation.
- Risk assessment.
- Security/privacy review.
- Deployment documentation.
- Monitoring plan.

### 16.1. Model identity

Ghi:
- Model name.
- Version.
- Release date.
- Model owner/maintainer.
- Architecture family.
- Checkpoint identifier/hash.
- License và access conditions.
- Related code/data versions.

### 16.2. Intended use

Mô tả:
- Tác vụ model hỗ trợ.
- Người dùng dự kiến.
- Input/output.
- Deployment setting.
- Ngữ cảnh đã đánh giá.
- Mức độ human oversight cần có.

Không dùng mô tả quá rộng như “dùng cho mọi tác vụ phân loại”.

### 16.3. Out-of-scope use

Nêu rõ:
- Population chưa được đánh giá.
- Input types không hỗ trợ.
- Ngôn ngữ/domain thiếu dữ liệu.
- Quyết định không được tự động hóa.
- Safety-critical use chưa được xác nhận.
- Các mục đích bị cấm theo policy/license.

### 16.4. Training data

Mô tả ở mức đủ để hiểu:
- Nguồn và thời gian dữ liệu.
- Population/domain.
- Quy mô và phân phối labels.
- Inclusion/exclusion criteria.
- Preprocessing/augmentation.
- Known limitations.
- Data rights/consent/license ở mức được phép công bố.

Không tiết lộ dữ liệu cá nhân hoặc bí mật; dùng aggregate descriptions và data access controls.

### 16.5. Evaluation data and protocol

Ghi:
- Dataset versions.
- Splits.
- Group/time separation.
- Leakage controls.
- Metrics.
- Number of seeds.
- Confidence intervals.
- Hyperparameter search budget.
- Hardware/software.
- Model selection rule.

### 16.6. Performance

Báo:
- Overall metrics.
- Subgroup metrics.
- Calibration.
- Robustness.
- Failure examples.
- Latency/throughput/memory.
- Confidence intervals/sample counts.

Không chỉ báo metric cao nhất; nêu rõ điều kiện và độ bất định.

### 16.7. Limitations and risks

Nêu:
- Known failure modes.
- Distribution shift.
- Missing/noisy input sensitivity.
- Bias or uneven performance.
- Calibration limitations.
- Compute/resource needs.
- Human oversight needs.
- Unassessed scenarios.

### 16.8. Monitoring and maintenance

Ghi:
- Input drift monitoring.
- Quality monitoring.
- Incident reporting.
- Rollback owner.
- Retraining triggers.
- Versioning policy.
- Review cadence.
- Contact/feedback channel nếu có.

## 17. Model card template

Mẫu dưới đây có thể sao chép và điền cho một model release. Dùng “Not evaluated” hoặc “Unknown” khi chưa có bằng chứng; không để khoảng trống bị hiểu là đã kiểm tra.

~~~markdown
# Model Card: [Model Name]

## Model Details
- Model name:
- Version:
- Release date:
- Owner/maintainer:
- Architecture:
- Checkpoint/hash:
- Code version:
- License/access conditions:

## Intended Use
- Primary task:
- Intended users:
- Input:
- Output:
- Supported deployment setting:
- Required human oversight:

## Out-of-Scope Use
- Unsupported populations/domains:
- Unsupported inputs:
- Decisions that must not be automated:
- Other prohibited or unvalidated uses:

## Training Data
- Data sources and time range:
- Population/domain:
- Number of examples:
- Label definition:
- Inclusion/exclusion criteria:
- Preprocessing and augmentation:
- Known data limitations:
- Rights/consent/license summary:

## Evaluation
- Evaluation datasets and versions:
- Split strategy:
- Leakage controls:
- Metrics:
- Number of seeds:
- Hyperparameter search budget:
- Hardware/software:
- Checkpoint selection rule:

## Results
- Overall performance:
- Subgroup performance:
- Confidence intervals:
- Calibration:
- Robustness:
- Latency/throughput/memory:
- Failure cases:

## Limitations and Risks
- Known failure modes:
- Distribution shift:
- Missing/noisy input:
- Uneven subgroup performance:
- Unassessed use cases:
- Human review requirements:

## Ethical, Privacy and Security Considerations
- Sensitive data handling:
- Privacy/access controls:
- Misuse risks:
- Security considerations:
- Mitigations:

## Monitoring and Maintenance
- Production metrics:
- Drift/quality triggers:
- Incident response:
- Rollback owner:
- Retraining/revalidation policy:
- Review date:

## Change Log
- Version:
- Changes:
- Evaluation differences:
~~~

## 18. Kiểm tra model card bằng evidence

Mỗi claim trong model card phải liên kết với bằng chứng:
- “Supports Vietnamese speech” cần evaluation trên tập tiếng Việt phù hợp.
- “Robust to noise” cần noise conditions và metric cụ thể.
- “Works for new users” cần split theo user hoặc entity phù hợp.
- “Low latency” cần hardware, batch/concurrency và percentile.
- “Fair across groups” cần định nghĩa groups, sample sizes và uncertainty.

Nếu chưa kiểm tra, ghi “Not evaluated”. Không suy ra khả năng từ kiến trúc hoặc kết quả trên dataset khác.

### 18.1. Phân biệt claim và aspiration

- **Measured result:** đã đo theo protocol.
- **Expected behavior:** giả thuyết chưa xác nhận.
- **Intended use:** mục đích thiết kế.
- **Out-of-scope:** không được dùng hoặc chưa được xác thực.
- **Known limitation:** giới hạn có bằng chứng hoặc đã biết.

Model card cần dùng ngôn ngữ rõ ràng để người đọc không nhầm ý định với kết quả đã đo.

## 19. Code: khai báo ablation variants

Một registry giúp tránh cấu hình thí nghiệm bị phân tán trong script.

~~~python
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass(frozen=True)
class ExperimentConfig:
    name: str
    use_attention: bool = True
    use_augmentation: bool = True
    use_weighted_loss: bool = False
    pretrained: bool = False
    hidden_dim: int = 256
    learning_rate: float = 1e-3


ABLATIONS = [
    ExperimentConfig(
        name="full",
        use_attention=True,
        use_augmentation=True,
        use_weighted_loss=True,
        pretrained=True,
    ),
    ExperimentConfig(
        name="no_attention",
        use_attention=False,
        use_augmentation=True,
        use_weighted_loss=True,
        pretrained=True,
    ),
    ExperimentConfig(
        name="no_augmentation",
        use_attention=True,
        use_augmentation=False,
        use_weighted_loss=True,
        pretrained=True,
    ),
    ExperimentConfig(
        name="standard_loss",
        use_attention=True,
        use_augmentation=True,
        use_weighted_loss=False,
        pretrained=True,
    ),
]


def make_run_record(config, seed, split_id, code_commit):
    return {
        "config": asdict(config),
        "seed": int(seed),
        "split_id": str(split_id),
        "code_commit": str(code_commit),
        "status": "PENDING",
    }
~~~

Mỗi config cần được lưu cùng run record. Không chỉ lưu tên variant vì cùng tên có thể bị sửa nội dung theo thời gian.

## 20. Code: tổng hợp nhiều seeds và paired differences

Ví dụ dùng pandas để tổng hợp run-level scores theo model, metric và split; mỗi nhóm được tổng hợp qua các seeds.

~~~python
import numpy as np
import pandas as pd


def summarize_runs(results):
    required = {"model", "split_id", "seed", "metric"}
    missing = required - set(results.columns)

    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    summary = (
        results
        .groupby(["model", "metric", "split_id"])["score"]
        .agg(["count", "mean", "std"])
        .reset_index()
    )

    summary["sem"] = (
        summary["std"] / np.sqrt(summary["count"])
    )

    return summary


def paired_seed_differences(results, model_a, model_b):
    subset = results[
        results["model"].isin([model_a, model_b])
    ]

    pivot = subset.pivot_table(
        index=["split_id", "seed", "metric"],
        columns="model",
        values="score",
        aggfunc="first",
    )

    if model_a not in pivot or model_b not in pivot:
        raise ValueError("Both models must have paired results")

    paired = pivot[[model_a, model_b]].dropna()
    paired["difference_b_minus_a"] = (
        paired[model_b] - paired[model_a]
    )

    return paired.reset_index()
~~~

Hàm summarize_runs giả định mỗi dòng là một run-level score độc lập theo grouping đã chọn; kết quả được tổng hợp riêng cho từng split_id để không trộn split uncertainty với seed variability. Nếu muốn báo kết quả qua nhiều splits, hãy tổng hợp các split ở bước phân tích riêng và nêu rõ đơn vị resampling. Nếu mỗi run có nhiều examples, trước hết tính metric ở đúng analysis unit.

### 20.1. Paired difference và confidence interval

~~~python
import numpy as np
from scipy import stats


def paired_t_interval(differences, confidence=0.95):
    values = np.asarray(differences, dtype=float)
    values = values[np.isfinite(values)]

    if len(values) < 2:
        raise ValueError("At least two paired runs are required")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be between 0 and 1")

    mean = float(values.mean())
    sd = float(values.std(ddof=1))
    sem = sd / np.sqrt(len(values))

    critical = stats.t.ppf(
        0.5 + confidence / 2.0,
        df=len(values) - 1,
    )

    return {
        "n_pairs": int(len(values)),
        "mean_difference": mean,
        "sd_difference": sd,
        "ci_low": mean - critical * sem,
        "ci_high": mean + critical * sem,
    }
~~~

Khoảng t này mô tả uncertainty của mean paired difference dưới các giả định của paired-run sample. Nếu số seeds ít hoặc phân phối difference bất thường, cần thận trọng và bổ sung runs hoặc phương pháp robust phù hợp. Nó không tự bao gồm uncertainty do lấy mẫu test population.

## 21. Code: paired bootstrap trên evaluation units

Nếu hai model dự đoán cùng examples, bootstrap theo analysis unit và dùng chung indices.

~~~python
import numpy as np


def paired_bootstrap_metric(
    y_true,
    pred_a,
    pred_b,
    metric_fn,
    n_bootstrap=2000,
    seed=123,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Arrays must have equal length")
    if len(y_true) == 0:
        raise ValueError("At least one evaluation unit is required")

    if n_bootstrap < 1:
        raise ValueError("n_bootstrap must be positive")

    observed_a = metric_fn(y_true, pred_a)
    observed_b = metric_fn(y_true, pred_b)
    observed_difference = float(observed_b - observed_a)

    rng = np.random.default_rng(seed)
    n = len(y_true)
    differences = []

    for _ in range(n_bootstrap):
        indices = rng.integers(0, n, size=n)

        score_a = metric_fn(y_true[indices], pred_a[indices])
        score_b = metric_fn(y_true[indices], pred_b[indices])

        differences.append(score_b - score_a)

    return {
        "observed_difference": observed_difference,
        "ci_low": float(np.quantile(differences, 0.025)),
        "ci_high": float(np.quantile(differences, 0.975)),
        "bootstrap_samples": int(n_bootstrap),
    }
~~~

Đoạn code giả định mỗi hàng độc lập. Với grouped, temporal, video hoặc graph data, thay resampling unit bằng group/series/time block/graph tương ứng. Nếu metric là lower-is-better, đổi thứ tự difference hoặc định nghĩa dấu cho nhất quán.

## 22. Code: kiểm tra ablation registry và lưu artifacts

~~~python
import json
import hashlib
from pathlib import Path


def config_fingerprint(config):
    payload = json.dumps(
        config,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(payload).hexdigest()


def save_run_manifest(run_record, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    config_hash = config_fingerprint(run_record["config"])
    run_record = dict(run_record)
    run_record["config_hash"] = config_hash

    output_path = output_dir / (
        f'{run_record["config"]["name"]}_'
        f'{run_record["split_id"]}_'
        f'{run_record["seed"]}.json'
    )

    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(run_record, handle, ensure_ascii=False, indent=2)

    return output_path
~~~

Trong production experiment tracker, cần xử lý tên file an toàn, tránh ghi đè run record và lưu thêm environment/data manifest. Config hash giúp phát hiện cấu hình khác nhau nhưng không thay thế versioning code và dữ liệu.

## 23. Phân tích kết quả: ví dụ minh họa

Giả sử primary metric là macro-F1, higher is better. Kết quả trung bình qua 5 seeds:

| Variant | Mean macro-F1 | SD | p95 latency |
|---|---:|---:|---:|
| Baseline | 0,812 | 0,012 | 24 ms |
| Full | 0,836 | 0,010 | 37 ms |
| No attention | 0,821 | 0,011 | 29 ms |
| No augmentation | 0,817 | 0,014 | 36 ms |
| Standard loss | 0,828 | 0,009 | 37 ms |

Đây là số giả định để minh họa cách đọc.

Có thể nhận xét:
- Full model có macro-F1 cao nhất trong bảng.
- Bỏ attention làm metric giảm 0,015 so với full.
- Bỏ augmentation làm metric giảm 0,019.
- Dùng standard loss giảm 0,008.
- Full model có p95 latency cao hơn baseline 13 ms.

Nhưng chưa thể kết luận:
- Attention có hiệu ứng độc lập với augmentation.
- Khác biệt có ý nghĩa thống kê.
- Model tốt hơn trên mọi subgroup.
- Latency phù hợp production.
- Năm seeds đủ để khẳng định effect nhỏ.

Cần paired differences, confidence intervals, ablation interaction nếu có, subgroup analysis và deployment constraints.

### 23.1. Kết luận có giới hạn

Một câu kết luận tốt:

“Trong protocol đã khóa trên dataset và split được mô tả, full model đạt macro-F1 trung bình cao hơn baseline qua năm seeds. Ablation gợi ý augmentation và attention đóng góp vào cải thiện; tuy nhiên, interaction giữa các thành phần chưa được tách hoàn toàn. Full model tăng p95 latency, vì vậy lựa chọn triển khai phụ thuộc latency budget và quality requirement.”

Câu này phân biệt kết quả đo được với diễn giải và điều còn chưa biết.

## 24. Từ nghiên cứu sang model release

Trước khi phát hành model:
- Khóa model weights và hash.
- Khóa code commit.
- Gắn data manifest và preprocessing version.
- Kiểm tra model card.
- Kiểm tra intended/out-of-scope use.
- Xác nhận evaluation results.
- Đánh giá privacy/security.
- Xác định monitoring và rollback owner.
- Lưu inference dependencies.
- Tạo release tag và changelog.

Không cập nhật model card chỉ bằng cách thay số metric. Model version mới có thể có intended use, limitations, preprocessing hoặc runtime khác.

## 25. Kế hoạch thực hiện dự án

### Giai đoạn 1 — Audit thí nghiệm ban đầu

- Thu thập run configs và metrics.
- Xác định primary question.
- Kiểm tra split, preprocessing và model selection.
- Tìm các yếu tố đang thay đổi cùng lúc.
- Ghi những điểm chưa thể kết luận.

### Giai đoạn 2 — Khóa protocol

- Chọn primary metric.
- Định nghĩa practical threshold.
- Chọn ablation matrix.
- Chọn seeds/splits.
- Đặt tuning budget.
- Khóa evaluation và statistical plan.

### Giai đoạn 3 — Chạy ablations

- Full model.
- One-component removals.
- Replacement controls.
- Negative controls.
- Factorial experiment nếu cần kiểm tra interaction.
- Lưu run manifest cho từng cấu hình.

### Giai đoạn 4 — Chạy nhiều seeds

- Dùng seed list cố định.
- Dùng cùng split/protocol.
- Không chọn seed đẹp nhất.
- Ghi failed runs và lý do.
- Tổng hợp run-level metrics.

### Giai đoạn 5 — Phân tích

- Paired differences.
- Confidence intervals.
- Subgroup/error slices.
- Robustness.
- Multiple-comparison considerations.
- Quality-cost frontier.

### Giai đoạn 6 — Viết model card

- Model identity.
- Intended/out-of-scope use.
- Training/evaluation data.
- Performance và subgroup results.
- Limitations/risks.
- Monitoring/maintenance.

### Giai đoạn 7 — Đóng gói và báo cáo

- Lưu artifacts và manifests.
- Kiểm tra reproducibility.
- Viết kết luận có giới hạn.
- Ghi changelog.
- Chọn release candidate theo constraints.

## 26. Tiêu chí hoàn thành và rubric

| Hạng mục | Bằng chứng cần nộp |
|---|---|
| Research question | Primary hypothesis và practical threshold |
| Protocol | Versioned config, split và selection rule |
| Ablation | Matrix có full, removals và controls |
| Multi-seed | Seed list, run records và failed-run log |
| Statistics | Mean/SD, paired differences, CI và analysis unit |
| Subgroups | Sample counts, metrics và uncertainty |
| Robustness | Stress/shift tests phù hợp use case |
| Efficiency | Training/inference cost và Pareto analysis |
| Model card | Intended use, data, results, limitations, monitoring |
| Reproducibility | Code/data/config/checkpoint identifiers |
| Report | Findings, limitations và decision rationale |

Rubric gợi ý:
- 15%: câu hỏi, giả thuyết và protocol.
- 20%: ablation design và controls.
- 20%: multi-seed execution và statistics.
- 15%: subgroup, robustness và cost analysis.
- 20%: model card và limitations.
- 10%: reproducibility và báo cáo.

## 27. Bài tập tự kiểm tra

### Bài 1 — Phân rã thay đổi

Model B thay encoder, augmentation và loss cùng lúc rồi đạt F1 cao hơn A.

1. Vì sao chưa thể quy cải thiện cho encoder?
2. Đề xuất ba ablation cần chạy.
3. Khi nào cần factorial design?

### Bài 2 — One-factor ablation

Full model đạt score 0,90; bỏ attention đạt 0,87; bỏ augmentation đạt 0,88.

1. Tính hai ablation deltas theo quy ước higher-is-better.
2. Có thể kết luận attention quan trọng hơn augmentation không?
3. Cần kiểm tra yếu tố nào?

### Bài 3 — Mean và SD

Ba runs có score 0,80; 0,82; 0,84.

1. Tính mean.
2. Tính sample SD.
3. Mean ± SD diễn giải điều gì?

### Bài 4 — Paired comparison

Chênh lệch B trừ A qua 5 paired seeds là 0,01; 0,02; 0,00; 0,03; -0,01.

1. Tính mean difference.
2. Vì sao cần báo từng paired differences?
3. Nếu CI chứa zero, điều đó có chứng minh hai model tương đương không?

### Bài 5 — Seed và split uncertainty

Bạn chạy 10 seeds trên cùng một train/test split.

1. Nguồn variability nào được đo?
2. Nguồn uncertainty nào chưa được đo đầy đủ?
3. Đề xuất một thiết kế bổ sung.

### Bài 6 — Multiple comparisons

Bạn thử 30 variants rồi chỉ báo variant có score cao nhất.

1. Vì sao kết quả winner có thể optimistic?
2. Cần lưu và báo thông tin nào?
3. Có thể dùng phương pháp nào để kiểm soát multiple comparisons?

### Bài 7 — Bootstrap unit

Một dataset ảnh có 20 ảnh cho mỗi subject. Bạn bootstrap từng ảnh độc lập.

1. Giả định nào có thể bị vi phạm?
2. Nên resample theo đơn vị nào?
3. Nếu hai model dự đoán cùng ảnh, bootstrap nên được paired ra sao?

### Bài 8 — Model card claim

Model card ghi “robust to noise” nhưng evaluation chỉ dùng ảnh sạch.

1. Claim này có hợp lệ không?
2. Cần bổ sung evaluation nào?
3. Nếu chưa có dữ liệu, model card nên ghi gì?

### Bài 9 — Ablation và cost

Full model tăng F1 0,01 nhưng p95 latency tăng 60% và memory tăng gấp đôi.

1. Những điều kiện triển khai nào cần biết?
2. Cách trình bày trade-off?
3. Khi nào baseline có thể là lựa chọn tốt hơn?

### Bài 10 — Hoàn thiện nghiên cứu

Thiết kế một protocol cho nghiên cứu so sánh encoder trên dữ liệu âm thanh hoặc ảnh, gồm:
- Primary hypothesis/metric.
- Full model và ablation matrix.
- Seeds/splits.
- Paired comparison và CI.
- Subgroup/robustness.
- Cost measurements.
- Model card.
- Reproducibility artifacts.
- Rule khóa test set và kết luận.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Ba thay đổi đồng thời gây confounding nên không biết encoder tạo cải thiện. Chạy full minus encoder, full minus augmentation và full minus loss, giữ các phần khác cố định. Factorial design cần khi nghi ngờ interaction, ví dụ augmentation chỉ hữu ích với encoder mới.

**Bài 2.** Theo quy ước full minus ablated: attention delta = 0,90 - 0,87 = 0,03; augmentation delta = 0,90 - 0,88 = 0,02. Chưa thể kết luận attention quan trọng hơn nếu chưa có uncertainty, paired seeds và interaction analysis. Cần kiểm tra variance, capacity, compute và tuning fairness.

**Bài 3.** Mean = 0,82. Sample SD = 0,02. Mean ± SD mô tả dispersion giữa ba runs, không phải confidence interval của mean và cũng không phản ánh split uncertainty.

**Bài 4.** Mean difference = (0,01+0,02+0+0,03-0,01)/5 = 0,01. Từng paired difference cho thấy consistency và outliers. CI chứa zero không chứng minh equivalence; muốn kết luận tương đương cần equivalence margin và thiết kế tương ứng.

**Bài 5.** 10 seeds đo variability do initialization, data order, dropout và stochastic operations trong split đó. Chưa đo đầy đủ variability do cách lấy mẫu population/split. Có thể chạy nhiều group splits hoặc bootstrap theo subject, tùy mục tiêu generalization.

**Bài 6.** Chọn winner từ nhiều thử nghiệm làm score có xu hướng optimistic do selection. Cần báo toàn bộ variants, primary metric, search budget, test isolation và protocol. Có thể dùng Holm hoặc Benjamini-Hochberg cho family tests, nested validation hoặc independent confirmation set.

**Bài 7.** Ảnh của cùng subject có thể tương quan, nên bootstrap từng ảnh độc lập đánh giá thấp uncertainty. Resample theo subject. Với paired models, dùng cùng subject indices cho cả hai model rồi tính score difference trong mỗi bootstrap replicate.

**Bài 8.** Claim chưa được hỗ trợ vì chưa test noisy images. Bổ sung noise/corruption levels đại diện và báo quality theo severity. Nếu chưa có dữ liệu, ghi “Robustness to noisy inputs: Not evaluated” và giới hạn intended use ở điều kiện đã kiểm tra.

**Bài 9.** Cần biết latency SLO, memory budget, traffic/concurrency, hardware và mức quality tối thiểu. Báo quality-latency-memory table/Pareto frontier. Baseline có thể tốt hơn nếu đáp ứng quality threshold với cost thấp hơn hoặc full model vượt constraint.

**Bài 10.** Khóa primary hypothesis và metric trước. Dùng full encoder và từng ablation; giữ splits, seeds, preprocessing, budget nhất quán. Chạy paired seeds, báo mean/SD/CI và sample counts. Kiểm tra subgroup, corruption/shift phù hợp. Đo p95 latency, throughput, memory và training cost. Viết model card với intended/out-of-scope use, data, protocol, results, limitations và monitoring. Lưu code commit, config hash, data manifest, checkpoints và predictions; chỉ mở test sau khi model selection rule đã khóa.

## 28. Checklist trước khi công bố nghiên cứu và model card

- [ ] Research question và primary hypothesis được ghi trước.
- [ ] Primary metric và practical threshold được định nghĩa.
- [ ] Dataset, split và analysis unit được version hóa.
- [ ] Protocol và checkpoint selection rule được khóa.
- [ ] Ablation matrix có full model và controls.
- [ ] Interaction effects được kiểm tra khi có giả thuyết phù hợp.
- [ ] Parameter/compute budget và tuning budget được báo.
- [ ] Seed list được xác định trước.
- [ ] Failed runs có lý do và audit trail.
- [ ] Không chọn seed hoặc checkpoint đẹp nhất bằng test.
- [ ] Mean, SD, SEM và CI được gọi đúng.
- [ ] Paired comparisons dùng cùng split/seeds khi phù hợp.
- [ ] Bootstrap unit phản ánh dependence trong dữ liệu.
- [ ] Multiple comparisons và exploratory analyses được công bố.
- [ ] Subgroup sample counts và uncertainty được báo.
- [ ] Robustness tests phản ánh điều kiện thực tế.
- [ ] Quality, calibration và cost được đánh giá.
- [ ] Model card ghi intended và out-of-scope use.
- [ ] Training/evaluation data và limitations được mô tả.
- [ ] Claim trong model card có evidence hoặc ghi Not evaluated.
- [ ] Monitoring, incident response và rollback owner được xác định.
- [ ] Code, config, data manifest và checkpoint được truy vết.
- [ ] Kết luận phân biệt measured results, interpretation và unknowns.
- [ ] Test set được giữ độc lập đến final evaluation.

## Kết luận

Ablation cho biết thành phần nào đóng góp vào hiệu quả trong một cấu hình cụ thể; nhiều random seeds cho biết kết quả biến thiên ra sao dưới randomness của quá trình huấn luyện; model card truyền đạt mô hình đã được kiểm tra ở đâu, phù hợp với mục đích nào và còn giới hạn gì. Không yếu tố nào trong ba yếu tố này có thể thay thế hai yếu tố còn lại.

Một nghiên cứu tốt bắt đầu bằng giả thuyết, primary metric và protocol được xác định trước. Ablation cần có controls và xem xét interaction; repeated runs cần giữ pairing và báo uncertainty đúng; thống kê cần phân biệt variability giữa seeds với uncertainty do population sampling. Test set phải được bảo vệ khỏi việc tune lặp và mọi variants đã thử cần được ghi nhận để tránh cherry-picking.

Model card phải nối các claim với bằng chứng. Nếu một population, modality, corruption condition hoặc deployment setting chưa được đánh giá, hãy nói rõ. Cuối cùng, chọn model dựa trên chất lượng, robustness, latency, memory và chi phí trong phạm vi sử dụng dự kiến. Một kết luận đáng tin không chỉ nêu mô hình thắng, mà giải thích vì sao, trong điều kiện nào, với mức bất định bao nhiêu và người triển khai cần lưu ý điều gì.
