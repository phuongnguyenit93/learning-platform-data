# Đánh giá mô hình khuếch tán theo chất lượng, độ đa dạng và chi phí

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xây dựng protocol đánh giá diffusion model theo ba trục: chất lượng mẫu, độ đa dạng và chi phí sinh.
2. Phân biệt fidelity, coverage, diversity và mức độ tuân thủ điều kiện sinh.
3. Giải thích FID, KID, precision/recall và LPIPS, đồng thời nhận biết giới hạn của từng metric.
4. Đánh giá text-to-image/conditional generation bằng metric tự động và human evaluation có kiểm soát.
5. Phân biệt likelihood/VLB với sample quality và hiểu khi nào có thể báo bits per dimension.
6. Định nghĩa đúng number of function evaluations (NFE), sampler steps và chi phí classifier-free guidance.
7. Đo latency, throughput, peak memory và chi phí theo từng độ phân giải/batch size bằng PyTorch.
8. So sánh sampler và checkpoint bằng quality-cost curves, confidence intervals và Pareto frontier.

Bài thuộc chương **Mô hình khuếch tán** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Diffusion model và flow model có thể tạo dữ liệu chất lượng cao nhưng chi phí sinh thường phụ thuộc số lần đánh giá mạng, solver, guidance, kích thước đầu ra và phần cứng. Vì vậy, đánh giá chỉ bằng một metric chất lượng hoặc chỉ bằng thời gian chạy đều không đủ để chọn mô hình triển khai.

> **Ý chính:** Một đánh giá đáng tin cậy phải đo đồng thời chất lượng/fidelity, độ bao phủ/diversity và chi phí. Giữ cố định dataset, feature extractor, preprocessing, số lượng mẫu, điều kiện sinh và phần cứng; báo cả sampler steps lẫn NFE thực tế. Không kết luận một mô hình tốt hơn chỉ từ một con số FID hoặc từ số bước sampling.

## 1. Ba trục đánh giá chính

Một hệ sinh ảnh sinh nên được xem xét ít nhất theo ba trục:

| Trục | Câu hỏi | Ví dụ phép đo |
|---|---|---|
| Chất lượng/fidelity | Mẫu sinh có giống phân phối thật và có lỗi nhìn thấy không? | FID, KID, precision, human preference |
| Độ đa dạng/coverage | Mô hình có bao phủ nhiều kiểu mẫu của dữ liệu thật không? | Recall, coverage, LPIPS, phân tích theo lớp |
| Chi phí | Cần bao nhiêu thời gian, bộ nhớ và phép tính để sinh? | NFE, latency, throughput, peak memory, energy |

Với conditional generation còn có trục thứ tư: **condition fidelity** — ảnh có thực hiện đúng prompt, class, layout hoặc điều kiện đầu vào hay không. Một ảnh đẹp nhưng không đúng prompt vẫn là kết quả kém cho tác vụ có điều kiện.

### 1.1. Chất lượng không đồng nghĩa với độ đa dạng

Generator có thể tạo ra một số ảnh rất đẹp nhưng lặp đi lặp lại cùng một kiểu. Khi đó fidelity của các ảnh được chọn có thể cao, nhưng coverage thấp. Ngược lại, generator có thể tạo nhiều hình thức khác nhau nhưng có nhiều ảnh méo, nhiễu hoặc sai ngữ nghĩa.

Vì vậy, cần báo metric fidelity và coverage riêng, xem grid ảnh sinh và phân tích theo điều kiện. Không dùng một điểm tổng hợp để che mất trade-off.

## 2. Xác định tác vụ và protocol trước khi đo

Trước khi chạy metric, xác định mô hình đang được đánh giá:

- Unconditional generation: sinh mẫu không có condition.
- Class-conditional generation: sinh theo nhãn lớp.
- Text-to-image: sinh ảnh từ prompt.
- Image-to-image/inpainting: sinh ảnh có điều kiện từ ảnh đầu vào hoặc vùng mask.
- Video/audio generation: cần metric theo modality và temporal/audio quality.

Định nghĩa rõ input, output, candidate/reference distribution, condition distribution và cách lấy mẫu. Ví dụ, với class-conditional model, nếu real set cân bằng lớp nhưng generated set lấy class theo tần suất train, FID tổng có thể phản ánh cả khác biệt class prior. Nên báo thêm FID theo lớp hoặc kết quả với class distribution được kiểm soát.

### 2.1. Chọn tập dữ liệu tham chiếu

- Dùng held-out validation/test split theo benchmark và mục tiêu generalization.
- Không chọn reference subset sau khi xem kết quả để ưu ái một checkpoint.
- Loại ảnh hỏng/duplicate theo quy tắc công bố trước.
- Giữ cùng reference set cho mọi mô hình được so sánh.
- Với dữ liệu có nhiều domain, speaker, class hoặc condition, báo kết quả theo nhóm nếu cần.

Nếu pretraining hoặc model development đã dùng dữ liệu không nhãn từ test distribution, cần công bố protocol đó. Không sử dụng test labels để tune sampler, guidance hoặc chọn mẫu đẹp.

## 3. FID và KID trong đánh giá diffusion

FID so sánh mean và covariance của feature vectors ảnh thật và ảnh sinh, thường lấy từ một Inception network pretrained. Công thức:

\[
\boxed{
\operatorname{FID}=
\|\mu_r-\mu_g\|_2^2+
\operatorname{Tr}\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r^{1/2}\Sigma_g\Sigma_r^{1/2})^{1/2}
\right).
}
\]

FID thấp hơn thường biểu thị Gaussian feature distributions gần nhau hơn theo extractor và protocol đang dùng.

KID so sánh feature distributions bằng Maximum Mean Discrepancy với kernel, thường là polynomial kernel. KID dạng U-statistic có estimator unbiased theo kỳ vọng, nhưng vẫn có variance và phụ thuộc feature extractor, sample count/subset policy.

### 3.1. Giới hạn khi dùng FID/KID

- Cả hai phụ thuộc feature extractor và domain mà extractor biểu diễn tốt.
- FID chỉ dùng Gaussian approximation qua mean/covariance.
- FID có finite-sample bias; KID vẫn có sampling variance.
- Hai implementation khác preprocessing hoặc weights có thể cho kết quả không so sánh trực tiếp.
- Một điểm FID/KID không chỉ ra lỗi nào xuất hiện trong ảnh.

Với diffusion, nên giữ cố định Inception checkpoint/layer, RGB conversion, resize/interpolation, antialias, pixel range và số lượng ảnh. Báo implementation/version, real reference split và số ảnh sinh.

## 4. Precision, recall, density và coverage

Các metric manifold-based dùng neighborhood trong feature space để tách hai khía cạnh:

- **Precision:** tỷ lệ mẫu sinh nằm trong vùng đặc trưng được dữ liệu thật hỗ trợ; gần với fidelity.
- **Recall:** mức độ các mẫu thật được vùng mẫu sinh bao phủ; gần với coverage.
- **Density/Coverage:** các biến thể mô tả mật độ vùng hỗ trợ và độ phủ trong feature space.

Các metric này bổ sung cho FID vì có thể cho thấy mô hình đạt precision cao nhưng recall thấp — tức tạo ảnh tốt ở một số mode nhưng bỏ sót nhiều phần của phân phối thật.

Kết quả vẫn phụ thuộc feature extractor, k-nearest-neighbor radius, số mẫu và implementation. Phải ghi cách chọn neighborhood/hyperparameters và không so sánh các con số được tính từ protocol khác nhau.

## 5. Đánh giá độ đa dạng bằng LPIPS và feature distances

LPIPS đo perceptual distance giữa hai ảnh bằng khoảng cách giữa activation của các tầng trong một mạng pretrained, với channel-wise calibration. Với một tập ảnh sinh, có thể lấy nhiều cặp latent seeds hoặc nhiều lần sinh cùng condition rồi tính khoảng cách trung bình.

\[
D_{\mathrm{LPIPS}}=
\frac{1}{M}\sum_{i=1}^{M}
\operatorname{LPIPS}(x_i^{(a)},x_i^{(b)}).
\]

LPIPS lớn hơn thường biểu thị khác biệt perceptual lớn hơn giữa cặp ảnh, nhưng **không tự động có nghĩa diversity tốt hơn**. Nhiễu, artifact hoặc ảnh sai prompt cũng có thể làm khoảng cách tăng.

### 5.1. Pairing strategy

Với unconditional model, lấy nhiều latent seeds độc lập. Với conditional model:

- Cố định prompt/class, thay seed để đo variation trong cùng condition.
- Cố định seed protocol, thay prompt/class để đo khác biệt giữa conditions.
- Báo rõ ảnh được ghép cặp thế nào.

Không trộn khoảng cách giữa hai prompt khác nhau vào metric diversity nội tại của cùng một prompt.

### 5.2. Kiểm tra collapse

Nên kết hợp:

- LPIPS hoặc feature distance giữa nhiều lần sinh cùng condition.
- Precision/recall hoặc density/coverage.
- Grid ảnh đủ lớn, không chỉ chọn vài ảnh đẹp.
- Nearest-neighbor analysis để phát hiện lặp hoặc memorization.
- Phân phối class/attribute/object khi có nhãn hoặc detector đáng tin cậy.

## 6. Conditional fidelity và text-image alignment

Với text-to-image, ngoài chất lượng thị giác cần đo ảnh có phản ánh prompt:

- Đúng đối tượng và thuộc tính.
- Đúng số lượng, quan hệ không gian và hành động.
- Đúng màu sắc, phong cách hoặc constraint được yêu cầu.
- Không bỏ sót thành phần quan trọng trong prompt.

### 6.1. CLIPScore và image-text similarity

Một cách tự động là mã hóa ảnh và prompt bằng image/text encoders đã huấn luyện tương phản, rồi tính cosine similarity:

\[
\operatorname{sim}_{\mathrm{IT}}(x,c)=
\frac{f_I(x)^\top f_T(c)}
{\|f_I(x)\|_2\|f_T(c)\|_2}.
\]

Điểm cao hơn thường cho thấy embedding ảnh và văn bản gần nhau hơn theo model đó. Nhưng CLIP-like score có thể bỏ qua đếm số lượng, vị trí, phủ định, quan hệ tinh tế hoặc chi tiết nhỏ. Nó cũng có bias theo dữ liệu huấn luyện và ngôn ngữ.

### 6.2. Prompt suite

Tạo prompt suite trước khi đánh giá, gồm:

- Prompt đơn giản với một đối tượng.
- Nhiều đối tượng và quan hệ không gian.
- Thuộc tính màu/chất liệu/kích thước.
- Hành động và tương tác.
- Prompt dài có nhiều ràng buộc.
- Prompt đa ngôn ngữ nếu sản phẩm hỗ trợ.

Giữ cùng prompt set và cùng số seed trên mỗi prompt cho mọi model/sampler. Báo trung bình, độ phân tán và các nhóm prompt; không chọn riêng prompt có kết quả đẹp.

### 6.3. Human evaluation

Với thuộc tính mà metric tự động không đo tốt, tổ chức đánh giá người:

1. Hiển thị ảnh ẩn tên model và thứ tự ngẫu nhiên.
2. Dùng rubric riêng cho visual quality, prompt adherence và artifact.
3. Thu thập nhiều đánh giá viên cho mỗi mẫu.
4. Báo số người, số mẫu, hướng dẫn, cách xử lý bất đồng và khoảng tin cậy.
5. Không để người đánh giá biết model nào đang được ưu tiên.

Pairwise preference hữu ích khi hỏi người đánh giá chọn ảnh nào tốt hơn theo một tiêu chí cụ thể. Không gộp “đẹp hơn”, “đúng prompt hơn” và “ít artifact hơn” thành một câu hỏi mơ hồ.

## 7. Likelihood, variational bound và sample quality

Một số diffusion models có thể được đánh giá bằng variational lower bound (VLB) hoặc negative log-likelihood bound. Với DDPM rời rạc, objective huấn luyện liên hệ với decomposition của variational bound trên forward/reverse transitions.

Trong một số continuous-time formulation, probability-flow ODE cho phép ước lượng log likelihood bằng tích phân divergence dọc trajectory, nhưng chi phí tính toán có thể lớn và phụ thuộc solver/tolerance.

### 7.1. Bits per dimension

Với ảnh có \(D\) scalar dimensions, negative log likelihood có thể chuẩn hóa:

\[
\operatorname{bpd}=
\frac{-\log_2 p_\theta(x)}{D}.
\]

Nếu dùng VLB hoặc estimate thay cho exact likelihood, phải gọi đúng là bound/estimate và ghi rõ dequantization, preprocessing, data range và quy ước log base.

### 7.2. Vì sao likelihood không thay thế FID?

Likelihood đánh giá xác suất dữ liệu theo mô hình, còn FID đo khoảng cách Gaussian trên feature samples. Hai metric đánh giá những thuộc tính khác nhau. Mô hình có likelihood tốt không nhất thiết tạo ảnh có perceptual quality tốt nhất; ngược lại, một sampler/guidance tối ưu FID có thể không tương ứng với likelihood tốt hơn.

Với guidance scale khác 1 hoặc sampler thay đổi phân phối sampling so với mô hình xác suất gốc, không diễn giải FID của samples như phép đo likelihood của cùng distribution nếu chưa có cơ sở.

## 8. Sampling steps và Number of Function Evaluations (NFE)

Diffusion sampling bắt đầu từ noise và lặp qua reverse process. Có hai khái niệm cần phân biệt:

- **Sampling steps:** số bước thời gian/solver steps mà sampler đi qua.
- **NFE:** số lần gọi denoiser/vector field để tính prediction trong quá trình sinh.

Hai giá trị không luôn bằng nhau. Solver bậc cao, predictor-corrector hoặc adaptive solver có thể gọi mạng nhiều lần trong một step hoặc thay đổi số lần gọi theo trajectory.

### 8.1. Các họ sampler

- DDPM ancestral sampling: thường cần nhiều bước, có stochastic transition.
- DDIM: cho phép sampling với ít bước hơn trong các cấu hình phù hợp.
- DPM-Solver/solver-based methods: khai thác cấu trúc phương trình để giảm NFE.
- Adaptive ODE solvers: số bước có thể thay đổi theo tolerance và sample.

Không xếp hạng sampler chỉ theo số steps. Cần đếm NFE thực tế và đo latency end-to-end.

### 8.2. Classifier-free guidance

Classifier-free guidance kết hợp conditional và unconditional predictions:

\[
\hat\epsilon_\mathrm{cfg}=
\epsilon_\theta(x_t,t,\varnothing)
+w\left[
\epsilon_\theta(x_t,t,c)
-\epsilon_\theta(x_t,t,\varnothing)
\right].
\]

Guidance scale \(w\) thường ảnh hưởng độ bám condition và chất lượng thị giác, đồng thời tăng chi phí tính toán. Nếu unconditional và conditional passes chạy riêng, mỗi step có thể cần hai lần forward. Nếu concatenate hai batch trong một forward, số lời gọi Python có thể là một nhưng số sample-equivalent denoiser evaluations vẫn xấp xỉ hai lần.

Khi báo NFE, ghi rõ đếm forward calls hay sample-equivalent evaluations; đồng thời báo guidance scale và cách batch conditional/unconditional.

## 9. Đo latency, throughput và memory

Các chỉ số triển khai quan trọng:

- **Latency:** thời gian để sinh một batch hoặc một mẫu.
- **Latency per image:** latency chia cho số ảnh; không luôn tuyến tính theo batch size.
- **Throughput:** số ảnh sinh trên giây.
- **Peak memory:** bộ nhớ GPU cao nhất trong sampling.
- **NFE:** số denoiser/vector-field evaluations.
- **Energy/power:** năng lượng hoặc công suất nếu môi trường đo hỗ trợ.
- **Model size:** số tham số và dung lượng weights.

Đo cả warm latency sau khi model/kernel đã khởi tạo và end-to-end latency nếu sản phẩm tính cả preprocessing, text encoder, VAE decode, safety/format conversion và lưu kết quả.

### 9.1. Đồng bộ GPU

CUDA chạy bất đồng bộ. Nếu dùng đồng hồ CPU mà không synchronize trước/sau vùng đo, latency có thể chỉ phản ánh thời gian enqueue kernels. Cần warm-up, đồng bộ CUDA và lặp nhiều lần.

### 9.2. Điều kiện benchmark

Ghi rõ:

- GPU/CPU, driver, CUDA và framework version.
- Precision (FP32, FP16, BF16), attention kernels và compilation.
- Batch size, resolution, channels và sequence length nếu có.
- Sampler, step schedule, NFE, guidance scale và solver tolerance.
- Warm-up iterations, số lần đo và cách tính p50/p95.
- Peak allocated/reserved memory và cách reset peak stats.

## 10. Đường cong quality-cost và Pareto frontier

Một sampler có thể tạo mẫu tốt hơn khi tăng NFE, nhưng chi phí cũng tăng. Thay vì báo một cấu hình, đo nhiều operating points:

\[
(\text{FID},\text{NFE}),\quad
(\text{FID},\text{latency}),\quad
(\text{FID},\text{memory}).
\]

Với condition fidelity và diversity, có thể thêm các trục hoặc vẽ nhiều biểu đồ riêng.

Một cấu hình bị Pareto-dominated nếu tồn tại cấu hình khác:

- Chất lượng không kém hơn theo các metric cần tối thiểu hóa/tối đa hóa.
- Chi phí không cao hơn.
- Và ít nhất một tiêu chí tốt hơn rõ rệt.

Chỉ giữ các cấu hình trên Pareto frontier làm ứng viên triển khai. Quyết định cuối cùng còn phụ thuộc latency budget, memory limit và chất lượng tối thiểu chấp nhận được.

## 11. Thiết kế thí nghiệm so sánh sampler

Để so sánh DDPM, DDIM và solver-based samplers:

1. Dùng cùng checkpoint diffusion model.
2. Dùng cùng latent/noise seeds khi có thể để giảm nhiễu so sánh.
3. Dùng cùng prompts/classes và cùng condition distribution.
4. Chọn nhiều NFE/step budgets cho mỗi sampler.
5. Tune guidance scale trên validation, không tune trên test.
6. Sinh cùng số lượng mẫu cho mỗi operating point.
7. Đo FID/KID, precision/recall hoặc condition fidelity theo mục tiêu.
8. Đo latency, throughput, peak memory và NFE trên cùng phần cứng.
9. Lặp nhiều seeds hoặc bootstrap để ước lượng độ bất định.

Nếu sampler dùng schedule/tolerance khác nhau, ghi đầy đủ cấu hình. So sánh cùng số steps nhưng NFE khác nhau không phải so sánh cùng compute budget.

## 12. PyTorch: benchmark latency và throughput

Hàm dưới đây đo một hàm sinh generate_fn(batch_size) đã được chuẩn bị sẵn. Nó chạy warm-up, synchronize CUDA, đo nhiều repetitions và báo latency phân vị, throughput cùng peak allocated memory. Hàm sinh cần trả kết quả sau khi toàn bộ công việc cần tính thời gian đã hoàn tất.

~~~python
import time
import numpy as np
import torch


def benchmark_generation(
    generate_fn,
    batch_size,
    device,
    warmup=3,
    repeats=20,
):
    if batch_size < 1 or warmup < 0 or repeats < 1:
        raise ValueError("batch_size/repeats phải dương, warmup không âm")

    device = torch.device(device)
    is_cuda = device.type == "cuda"

    with torch.inference_mode():
        for _ in range(warmup):
            _ = generate_fn(batch_size)
        if is_cuda:
            torch.cuda.synchronize(device)
            # Chỉ đo peak memory của các lần chạy benchmark, bỏ warm-up.
            torch.cuda.reset_peak_memory_stats(device)

        durations = []
        total_start = time.perf_counter()
        for _ in range(repeats):
            if is_cuda:
                torch.cuda.synchronize(device)
            start = time.perf_counter()
            _ = generate_fn(batch_size)
            if is_cuda:
                torch.cuda.synchronize(device)
            durations.append(time.perf_counter() - start)
        total_seconds = time.perf_counter() - total_start

    latencies_ms = np.asarray(durations) * 1000.0
    result = {
        "batch_size": batch_size,
        "latency_p50_ms": float(np.percentile(latencies_ms, 50)),
        "latency_p95_ms": float(np.percentile(latencies_ms, 95)),
        "latency_per_image_p50_ms": float(
            np.percentile(latencies_ms, 50) / batch_size
        ),
        "throughput_images_per_sec": (
            batch_size * repeats / total_seconds
        ),
    }

    if is_cuda:
        result["peak_allocated_mb"] = (
            torch.cuda.max_memory_allocated(device) / (1024 ** 2)
        )
        result["peak_reserved_mb"] = (
            torch.cuda.max_memory_reserved(device) / (1024 ** 2)
        )
    return result
~~~

Không so sánh latency đo ở batch size hoặc precision khác nhau mà không ghi rõ. Nếu pipeline có text encoder, VAE decoder hoặc postprocessing, quyết định đo riêng từng stage hay end-to-end và dùng cùng quy tắc cho mọi model.

## 13. Đếm denoiser evaluations

Một wrapper đơn giản có thể đếm số forward calls và tổng số hàng input đi qua denoiser. Tổng hàng input giúp ước lượng sample-equivalent NFE khi classifier-free guidance ghép unconditional/conditional thành batch lớn hơn.

~~~python
import torch
from torch import nn


class CountedDenoiser(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model
        self.forward_calls = 0
        self.input_rows = 0

    def reset_counts(self):
        self.forward_calls = 0
        self.input_rows = 0

    def forward(self, *args, **kwargs):
        self.forward_calls += 1
        sample = args[0] if args else kwargs.get("sample")
        if sample is None:
            raise ValueError("không tìm thấy sample tensor để đếm batch")
        self.input_rows += int(sample.shape[0])
        return self.model(*args, **kwargs)

    def report(self, generated_batch_size):
        if generated_batch_size < 1:
            raise ValueError("generated_batch_size phải >= 1")
        return {
            "forward_calls": self.forward_calls,
            "input_rows": self.input_rows,
            "sample_equivalent_nfe": (
                self.input_rows / generated_batch_size
            ),
        }
~~~

Đây là instrumentation minh họa. Với model wrapper nhận latent dưới tên tham số khác, cần sửa cách lấy sample tensor. Với CFG, sample_equivalent_nfe phản ánh tổng số dòng được xử lý chia cho batch gốc; hãy báo cùng forward calls để tránh nhập nhằng. Với batch-dependent branching hoặc model chạy nhiều modality, cần định nghĩa đơn vị NFE cụ thể.

## 14. PyTorch: tính FID bằng TorchMetrics

Ví dụ sử dụng TorchMetrics Inception FID; môi trường cần cài TorchMetrics và dependency torch-fidelity tương thích. API có thể thay đổi theo version, vì vậy cần pin version và kiểm tra đúng preprocessing của implementation đang dùng. Với normalize=False, ảnh đầu vào thường là uint8 trong [0,255] có shape [N,3,H,W].

~~~python
import torch
from torchmetrics.image.fid import FrechetInceptionDistance


def evaluate_fid(real_loader, fake_loader, device):
    metric = FrechetInceptionDistance(
        feature=2048,
        normalize=False,
    ).to(device)

    for real_images in real_loader:
        if isinstance(real_images, (tuple, list)):
            real_images = real_images[0]
        metric.update(real_images.to(device, dtype=torch.uint8), real=True)

    for fake_images in fake_loader:
        if isinstance(fake_images, (tuple, list)):
            fake_images = fake_images[0]
        metric.update(fake_images.to(device, dtype=torch.uint8), real=False)

    score = metric.compute()
    return float(score.detach().cpu())
~~~

Đảm bảo real/fake dùng cùng resize, RGB conversion và dải pixel trước khi update. Đoạn code không tự cân bằng số mẫu giữa hai loader; pipeline cần giới hạn cùng số ảnh hoặc dùng sampler/dataloader được định nghĩa trước. Để tái lập benchmark cụ thể, dùng đúng implementation được benchmark yêu cầu.

## 15. Báo cáo theo điều kiện và theo độ phân giải

Một metric trung bình có thể che khuất failure modes. Nên phân nhóm theo:

- Class, prompt category hoặc condition.
- Độ phân giải và aspect ratio.
- Độ dài prompt hoặc số lượng constraint.
- Seed hoặc sampling noise.
- Guidance scale và sampler configuration.
- Domain, thiết bị hoặc nguồn dữ liệu.

Với text-to-image, báo CLIP-like alignment cùng human prompt adherence; với class-conditional generation, báo per-class metrics; với image-to-image, đánh giá thêm consistency với input và vùng cần giữ nguyên.

Không gộp metric từ nhiều resolution hoặc condition distribution khác nhau nếu không nêu rõ cách chuẩn hóa/trọng số.

## 16. Lỗi thường gặp khi đánh giá diffusion model

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ báo FID | Không thấy coverage, condition errors hoặc chi phí | Kết hợp diversity/condition/cost metrics |
| Số ảnh sinh khác nhau giữa models | Finite-sample effects làm so sánh lệch | Giữ sample count và reference set |
| Khác feature extractor/preprocessing | FID/KID không cùng protocol | Cố định weights, layer và transform |
| Chỉ báo sampler steps | Bỏ sót nhiều lần gọi denoiser trong solver | Đếm NFE thực tế |
| Không tính CFG overhead | Ước lượng cost thấp hơn thực tế | Báo guidance scale và sample-equivalent NFE |
| Đo GPU không synchronize | Latency không phản ánh thời gian thực | Warm-up và synchronize trước/sau |
| Chỉ đo một lần | Bị ảnh hưởng bởi initialization/noise hệ thống | Lặp nhiều lần, báo p50/p95 |
| LPIPS cao được coi là tốt | Nhiễu/artifact có thể làm diversity tăng | Kết hợp fidelity và human inspection |
| CLIPScore cao được coi là prompt đúng tuyệt đối | Bỏ sót đếm, quan hệ và phủ định | Prompt suite, VQA/human rubric |
| Tune guidance trên test | Leakage vào đánh giá cuối | Tune trên validation, test một lần |
| Không báo precision/recall riêng | Không phân biệt fidelity và coverage | Báo hai trục cùng nhau |
| Không ghi phần cứng/precision | Không tái lập cost | Công bố environment và cấu hình |

## 17. Bài tập tự kiểm tra

### Bài 1 — Ba trục đánh giá

Một diffusion model tạo ảnh sắc nét nhưng gần như luôn sinh cùng một kiểu đối tượng.

1. Trục nào có thể tốt và trục nào có thể kém?
2. Chọn hai metric để phát hiện vấn đề.
3. Vì sao FID đơn lẻ chưa đủ?

### Bài 2 — FID và KID

1. FID so sánh những thống kê nào trong feature space?
2. KID dùng ý tưởng thống kê nào?
3. Nêu hai yếu tố phải cố định để so sánh FID/KID giữa hai sampler.

### Bài 3 — LPIPS và diversity

Hai sampler có LPIPS trung bình lần lượt 0,42 và 0,61 khi sinh cùng prompt.

1. Có thể kết luận sampler thứ hai tốt hơn không?
2. Nêu hai nguyên nhân LPIPS cao nhưng chất lượng kém.
3. Đề xuất cách kết hợp metric để diễn giải.

### Bài 4 — Conditional fidelity

Prompt yêu cầu “ba chiếc cốc đỏ đặt bên trái một chiếc bình xanh”.

1. CLIP-like similarity có thể bỏ sót loại lỗi nào?
2. Thiết kế rubric human evaluation gồm ít nhất ba tiêu chí.
3. Vì sao cần dùng cùng prompt suite và seed protocol giữa các model?

### Bài 5 — Sampling steps và NFE

Sampler A dùng 25 steps, mỗi step gọi denoiser một lần. Sampler B dùng 10 steps nhưng mỗi step gọi denoiser hai lần.

1. NFE của mỗi sampler là bao nhiêu?
2. Có thể nói sampler B rẻ hơn chỉ vì ít steps hơn không?
3. Nếu CFG ghép conditional/unconditional thành batch gấp đôi, cần báo thêm chỉ số nào?

### Bài 6 — Đo latency

Một benchmark CUDA dùng time.perf_counter nhưng không synchronize.

1. Vì sao latency có thể bị đo thấp?
2. Cần thêm bước nào trước/sau vùng đo?
3. Nêu ba thông số môi trường phải ghi lại.

### Bài 7 — Quality-cost trade-off

Ba cấu hình có kết quả:

| Cấu hình | FID (thấp tốt) | Latency (ms/ảnh, thấp tốt) |
|---|---:|---:|
| A | 8,0 | 120 |
| B | 8,5 | 80 |
| C | 9,0 | 140 |

1. Cấu hình nào bị dominated?
2. A và B có thể cùng nằm trên Pareto frontier không?
3. Nếu latency budget tối đa 90 ms/ảnh, chọn cấu hình nào trong bảng?

### Bài 8 — Thiết kế benchmark

Bạn cần so sánh DDIM và một solver bậc cao trên text-to-image.

1. Những yếu tố nào phải giữ cố định?
2. Chọn quality, diversity, condition fidelity và cost metrics nào?
3. Cần báo steps, NFE, CFG và latency thế nào?
4. Làm sao thể hiện độ bất định và chọn cấu hình triển khai?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Fidelity của một số mẫu có thể tốt nhưng coverage/diversity kém. Có thể xem precision/recall, LPIPS cùng grid ảnh. FID gộp mean/covariance và không chẩn đoán đầy đủ mode collapse.

**Bài 2.** FID so sánh mean và covariance Gaussian approximation; KID dùng MMD với kernel. Cần cố định feature extractor/preprocessing, reference set và sample count.

**Bài 3.** Chưa thể kết luận sampler thứ hai tốt hơn. LPIPS cao có thể do noise, artifact hoặc ảnh sai prompt. Kết hợp precision/recall, condition fidelity và human inspection.

**Bài 4.** CLIP-like score có thể bỏ sót số lượng chính xác, quan hệ trái/phải và thuộc tính gắn nhầm đối tượng. Rubric: đúng ba chiếc cốc, màu đỏ/xanh đúng đối tượng, quan hệ vị trí đúng, chất lượng hình ảnh. Cùng prompt/seeds giúp giảm khác biệt do input sampling.

**Bài 5.** A có 25 NFE; B có 20 NFE nếu mỗi step đúng hai denoiser evaluations. Không thể kết luận cost chỉ từ steps; cần đo latency và compute. CFG ghép batch cần báo input rows/sample-equivalent NFE và batch size.

**Bài 6.** CUDA bất đồng bộ nên CPU timer có thể dừng trước khi GPU hoàn tất. Gọi torch.cuda.synchronize trước và sau vùng đo; warm-up trước khi lấy số. Ghi GPU, driver/CUDA, precision, batch size, resolution và framework.

**Bài 7.** C bị dominated bởi A vì A có FID thấp hơn và latency thấp hơn. A và B cùng Pareto frontier vì A chất lượng tốt hơn còn B nhanh hơn. Với budget 90 ms/ảnh, chọn B.

**Bài 8.** Giữ checkpoint, prompts, seed protocol, resolution, preprocessing, hardware và precision. Metrics: FID/KID, precision/recall, CLIP-like alignment/human adherence, latency/throughput/memory. Báo steps và NFE thực tế, CFG scale, p50/p95 latency. Dùng nhiều seeds/bootstrap CI và chọn từ Pareto frontier theo budget triển khai.

</details>

## 18. Checklist trước khi công bố kết quả

- [ ] Tác vụ được xác định rõ: unconditional, class-conditional, text-to-image hay tác vụ khác.
- [ ] Real reference split và condition distribution được cố định.
- [ ] Feature extractor, checkpoint, layer và preprocessing được công bố.
- [ ] Số ảnh sinh, seed protocol và cách lấy mẫu được giữ nhất quán.
- [ ] Có metric fidelity và metric diversity/coverage riêng.
- [ ] Conditional generation có đánh giá condition fidelity.
- [ ] Human evaluation dùng rubric rõ và blind/randomized khi cần.
- [ ] Likelihood/VLB được phân biệt với sample-quality metrics.
- [ ] Báo sampler steps, NFE thực tế, CFG scale và solver settings.
- [ ] Latency có warm-up, CUDA synchronization và nhiều repetitions.
- [ ] Báo throughput, peak memory và phần cứng/precision.
- [ ] Có quality-cost curve hoặc Pareto analysis khi so sampler.
- [ ] Có seeds/CI hoặc uncertainty analysis cho chênh lệch nhỏ.
- [ ] Không tune hyperparameters hoặc chọn mẫu trên test set.

**Kết luận:** Đánh giá diffusion model cần nhìn đồng thời fidelity, diversity/coverage, condition fidelity và cost. FID/KID, precision/recall, LPIPS và CLIP-like scores cung cấp các góc nhìn khác nhau nhưng đều có giới hạn; human evaluation và kiểm tra mẫu vẫn cần thiết. Về hiệu năng, phải đo NFE thực tế, latency, throughput và memory trong cùng điều kiện phần cứng, rồi dùng quality-cost curves/Pareto frontier để chọn cấu hình phù hợp với yêu cầu triển khai.
