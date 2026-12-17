# So sánh mô hình dùng flow matching với diffusion về chất lượng mẫu và thời gian sinh khi thay đổi số bước lấy mẫu

Flow matching và diffusion đều là những hướng tiếp cận mạnh cho mô hình sinh. Chúng có thể tạo ra mẫu chất lượng cao bằng cách biến đổi một phân phối đơn giản thành phân phối dữ liệu, nhưng cách học trường vector/score và cách lấy mẫu khác nhau. Khi giảm số bước lấy mẫu, thời gian sinh thường giảm; đồng thời sai số tích phân hoặc sai số xấp xỉ có thể tăng và làm chất lượng mẫu suy giảm. Vì vậy, so sánh hai họ mô hình cần trả lời đồng thời: **mẫu tốt đến đâu, cần bao nhiêu lần đánh giá mạng và mất bao lâu để sinh**.

Không thể kết luận flow matching nhanh hơn diffusion chỉ bằng cách so số bước được ghi trong cấu hình sampler. Một bước Euler có thể cần một lần gọi mạng; Heun thường cần hai lần đánh giá trường vector cho mỗi khoảng; solver bậc cao có thể tái sử dụng hoặc bổ sung evaluations; diffusion sampler có thể gọi mạng một hoặc nhiều lần tùy predictor-corrector, guidance và cách triển khai. Số lần đánh giá mô hình thực tế (NFE), chi phí mỗi lần gọi và overhead của runtime mới quyết định thời gian.

Bài học này xây dựng một protocol so sánh từ nguyên lý đến thực nghiệm: hiểu flow matching và diffusion, phân biệt solver steps với NFE, chọn các mức ngân sách lấy mẫu, đo chất lượng bằng nhiều metric, đo latency/throughput trên cùng phần cứng, kiểm soát guidance và seed, rồi dựng quality-time curves và Pareto frontier. Các ví dụ tập trung vào mô hình sinh ảnh nhưng nguyên tắc có thể áp dụng cho âm thanh, video, chuỗi thời gian và các modality khác trong **AI_DEEP_LEARNING**.

> **Nguyên tắc:** So sánh tại cùng NFE, cùng thời gian thực tế và cùng điều kiện chất lượng; báo riêng training budget, sampler, guidance, precision, phần cứng và số mẫu. Một con số “steps” đơn lẻ không đủ để kết luận mô hình nào hiệu quả hơn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích trực giác và mục tiêu huấn luyện của diffusion và flow matching.
2. Phân biệt score field, velocity field, reverse SDE và probability flow ODE.
3. Giải thích cách số bước lấy mẫu ảnh hưởng sai số và chất lượng mẫu.
4. Phân biệt solver steps, function evaluations (NFE) và wall-clock time.
5. Nhận diện khác biệt giữa Euler, Heun, Runge–Kutta và diffusion samplers.
6. Thiết kế benchmark ở nhiều sampling budgets.
7. Chọn FID, KID, precision/recall và metrics theo task.
8. Đo latency, throughput và peak memory một cách công bằng.
9. Kiểm soát classifier-free guidance, stochasticity và precision.
10. Phân tích quality-time curves, quality-NFE curves và Pareto frontier.
11. Đánh giá variance qua model seeds và generation seeds.
12. Tách chi phí huấn luyện khỏi chi phí sinh mẫu.
13. Viết benchmark harness để đo sampler và đếm model evaluations.
14. Trình bày kết quả cùng giả định, uncertainty và giới hạn.

## 2. Bài toán sinh và sampling budget

Một mô hình sinh học cách tạo mẫu x có phân phối gần với phân phối dữ liệu p_data(x). Khi inference, mô hình bắt đầu từ noise hoặc một phân phối đơn giản p_0, sau đó thực hiện một chuỗi biến đổi để tạo mẫu.

### 2.1. Sampling budget

Sampling budget có thể được biểu diễn theo nhiều cách:

- **Solver steps:** số khoảng thời gian/timestep mà solver đi qua;
- **NFE:** số lần gọi neural network để tính score, noise hoặc velocity;
- **Wall-clock latency:** thời gian thực tế để sinh một batch hoặc request;
- **Compute budget:** FLOPs hoặc accelerator time;
- **Memory budget:** bộ nhớ cần trong quá trình lấy mẫu.

Các budget này liên quan nhưng không đồng nhất.

### 2.2. Vì sao giảm steps?

Ít bước hơn có thể:
- Giảm số lần chạy backbone;
- Giảm latency và năng lượng;
- Tăng throughput khi compute là bottleneck;
- Cho phép triển khai interactive hoặc edge.

Nhưng có thể:
- Tăng sai số rời rạc hóa;
- Bỏ qua các biến đổi quan trọng trên trajectory;
- Làm giảm fidelity, diversity hoặc condition adherence;
- Tăng độ nhạy với solver, schedule và guidance.

### 2.3. Câu hỏi thực nghiệm

Một so sánh có ý nghĩa cần trả lời:

1. Ở cùng NFE, phương pháp nào tạo mẫu tốt hơn?
2. Ở cùng latency, phương pháp nào tạo mẫu tốt hơn?
3. Cần bao nhiêu NFE/thời gian để đạt quality threshold?
4. Chất lượng suy giảm ra sao khi giảm budget?
5. Kết quả có ổn định qua seeds, prompts và input conditions không?

## 3. Diffusion model: nguyên lý tổng quát

Diffusion tạo một quá trình làm nhiễu dữ liệu theo thời gian, rồi học cách đảo ngược quá trình đó để khôi phục hoặc sinh dữ liệu.

### 3.1. Forward noising

Trong mô hình discrete-time đơn giản, dữ liệu x_0 được thêm noise theo các bước:

\[
q(x_t\mid x_{t-1})
=
\mathcal N(\sqrt{1-\beta_t}x_{t-1},\beta_t I).
\]

Khi t tăng, signal dần bị noise lấn át. Với schedule phù hợp, trạng thái cuối gần phân phối Gaussian chuẩn.

### 3.2. Denoising objective

Mô hình thường học dự đoán noise epsilon, score, velocity hoặc một parameterization tương đương. Với noise-prediction objective điển hình:

\[
\mathcal L_{\epsilon}
=
\mathbb E_{x_0,\epsilon,t}
\left[
\|\epsilon-\epsilon_\theta(x_t,t)\|_2^2
\right].
\]

Parameterization cụ thể ảnh hưởng conditioning và sampling, nhưng không tự quyết định chất lượng nếu bỏ qua schedule, architecture và training recipe.

### 3.3. Reverse process

Khi inference, bắt đầu từ noise rồi lần lượt khử nhiễu. Sampler quy định cách chuyển từ timestep hiện tại sang timestep tiếp theo và số lần gọi network.

### 3.4. Discrete diffusion và continuous-time diffusion

Có thể mô tả diffusion bằng discrete Markov chain hoặc continuous stochastic differential equation (SDE). Các sampler hiện đại thường dùng timestep schedule thưa hơn training schedule, solver ODE/SDE hoặc solver chuyên biệt.

## 4. Score-based SDE và probability flow ODE

Một biểu diễn continuous-time giúp liên hệ diffusion với các phương pháp giải phương trình vi phân.

### 4.1. Forward SDE

Một quá trình khuếch tán tổng quát có dạng:

\[
dx=f(x,t)\,dt+g(t)\,dW_t,
\]

trong đó f là drift, g là diffusion coefficient và W_t là Wiener process.

### 4.2. Score function

Score của phân phối trạng thái tại thời điểm t:

\[
s_\theta(x,t)\approx\nabla_x\log p_t(x).
\]

Mạng học score để mô tả hướng làm tăng log-density của phân phối ở thời điểm tương ứng.

### 4.3. Reverse-time SDE

Với điều kiện regularity phù hợp, reverse-time SDE sử dụng score để đi từ noise về data. Một dạng biểu diễn là:

\[
dx=
\left[f(x,t)-g(t)^2s_\theta(x,t)\right]dt
+g(t)d\bar W_t,
\]

với thời gian được tích phân theo chiều ngược từ cuối về đầu. Dấu và cách viết drift phụ thuộc quy ước chiều thời gian.

### 4.4. Probability flow ODE

Cùng forward SDE có thể liên hệ với một deterministic ODE có cùng marginal distributions:

\[
\frac{dx}{dt}
=
f(x,t)-\frac12 g(t)^2s_\theta(x,t).
\]

Đây là cầu nối quan trọng: một diffusion model có thể được lấy mẫu bằng stochastic reverse SDE hoặc deterministic probability flow ODE. Do đó, “diffusion” không đồng nghĩa với một sampler duy nhất.

### 4.5. Hệ quả cho so sánh

Nếu so flow matching với diffusion, cần nói rõ diffusion dùng ancestral SDE, DDIM, probability flow ODE hay solver khác. Chỉ ghi “diffusion, 20 steps” là chưa đủ để tái lập.

## 5. Flow matching: nguyên lý tổng quát

Flow matching học một vector field để vận chuyển samples từ phân phối nguồn đơn giản đến phân phối dữ liệu theo một continuous path.

### 5.1. Probability path

Gọi z lấy từ p_0 là noise và x_1 lấy từ p_data là dữ liệu. Một conditional path đơn giản là nội suy:

\[
x_t=(1-t)z+tx_1,\qquad t\in[0,1].
\]

Với path tuyến tính này, conditional velocity là:

\[
u_t(x_t\mid z,x_1)=\frac{d x_t}{dt}=x_1-z.
\]

Các flow matching methods tổng quát có thể dùng probability paths và conditional vector fields phức tạp hơn.

### 5.2. Vector field model

Mạng v_theta(x,t) xấp xỉ velocity field của path. Mục tiêu conditional flow matching cơ bản:

\[
\mathcal L_{\mathrm{CFM}}
=
\mathbb E_{t,z,x_1}
\left[
\|v_\theta(x_t,t)-(x_1-z)\|_2^2
\right].
\]

Mục tiêu này có thể huấn luyện mà không cần tính trực tiếp marginal density của toàn bộ path.

### 5.3. Sampling bằng ODE

Sau training, bắt đầu từ x(0) lấy từ p_0 và giải:

\[
\frac{dx(t)}{dt}=v_\theta(x(t),t),
\qquad x(0)\sim p_0.
\]

Trạng thái cuối x(1) là sample được sinh ra. Solver rời rạc hóa ODE thành một số bước hữu hạn.

### 5.4. Conditional và guided generation

Với điều kiện c, vector field có thể nhận thêm condition v_theta(x,t,c). Classifier-free guidance hoặc các kỹ thuật guidance khác có thể thay đổi field hiệu dụng và số lần đánh giá mạng.

### 5.5. Flow matching không đồng nghĩa một solver

Flow matching định nghĩa mục tiêu học vector field; inference có thể dùng Euler, Heun, Runge–Kutta, adaptive ODE solvers hoặc solver chuyên biệt. Chất lượng ở ít bước phụ thuộc cả vector field, training path và numerical solver.

## 6. Điểm giống và khác giữa diffusion và flow matching

| Khía cạnh | Diffusion / score-based | Flow matching |
|---|---|---|
| Học đại lượng | Noise, score hoặc parameterization tương đương | Velocity/vector field |
| Training view | Denoising trên các mức noise/timestep | Regression vector field dọc probability path |
| Sampling view | Reverse SDE hoặc probability flow ODE | ODE transport từ source đến data |
| Stochasticity | Có trong reverse SDE; có thể deterministic với ODE sampler | ODE sampling thường deterministic khi source noise cố định |
| Numerical solver | DDPM/DDIM, predictor-corrector, ODE/SDE solvers | Euler, Heun, RK và adaptive ODE solvers |
| Main speed factor | NFE, cost/network call, schedule, solver | NFE, cost/network call, path và solver |
| Main quality factors | Score accuracy, noise schedule, solver, guidance | Velocity accuracy, probability path, solver, guidance |

### 6.1. Không phải hai thế giới hoàn toàn tách biệt

Diffusion có probability flow ODE; flow matching cũng học continuous vector field. Một số formulation có quan hệ toán học gần nhau hoặc có thể diễn giải qua probability paths. So sánh cần xác định training objective và sampler cụ thể thay vì chỉ dựa vào nhãn phương pháp.

### 6.2. Không thể kết luận chỉ từ objective

Chất lượng mẫu còn phụ thuộc architecture, dataset, augmentation, training compute, EMA, guidance, solver tuning, precision và evaluation protocol. Muốn quy kết lợi ích cho training objective, cần kiểm soát các yếu tố còn lại.

## 7. Số bước lấy mẫu và sai số số học

### 7.1. ODE discretization

Với ODE dx/dt = v_theta(x,t), Euler explicit cập nhật:

\[
x_{k+1}=x_k+\Delta t_k\,v_\theta(x_k,t_k).
\]

Nếu tăng số intervals và giữ cùng time range, delta t thường nhỏ hơn, có thể giảm local/global discretization error trong điều kiện solver và field đủ regular.

### 7.2. Euler

Euler thường cần một field evaluation cho mỗi step. Nó đơn giản và rẻ, nhưng là solver bậc thấp; với trajectory cong hoặc field thay đổi nhanh, sai số có thể lớn ở số bước ít.

### 7.3. Heun / explicit trapezoidal

Một dạng Heun:

\[
k_1=v_\theta(x_k,t_k),
\]
\[
\tilde x_{k+1}=x_k+\Delta t_k k_1,
\]
\[
k_2=v_\theta(\tilde x_{k+1},t_{k+1}),
\]
\[
x_{k+1}=x_k+\frac{\Delta t_k}{2}(k_1+k_2).
\]

Một step Heun cơ bản thường cần hai evaluations, nên cùng số solver steps không đồng nghĩa cùng NFE với Euler.

### 7.4. Higher-order solvers

Runge–Kutta và các solver bậc cao dùng nhiều stage/evaluations để đạt sai số thấp hơn với ít intervals hơn trong một số trường hợp. Chúng có thể có overhead lớn hơn và không phải lúc nào cũng tốt hơn khi field model có error.

### 7.5. Solver error và model error

Tăng steps chỉ giảm một phần sai số số học. Nếu vector/score field học chưa tốt hoặc model đã mất mode, tăng NFE không khôi phục hoàn toàn chất lượng. Cần phân biệt discretization error với model approximation error.

## 8. Solver steps, NFE và effective compute

### 8.1. Solver steps

Là số intervals hoặc cập nhật trạng thái của thuật toán. Một step có thể gọi network một hoặc nhiều lần.

### 8.2. NFE

NFE là số lần neural network được đánh giá trong quá trình sinh. Với các sampler dựa trên vector field/score, NFE là proxy quan trọng cho compute nhưng chưa phản ánh mọi chi phí.

### 8.3. Guidance cost

Classifier-free guidance dạng hai nhánh có thể cần conditional và unconditional predictions. Cài đặt có thể gọi model hai lần hoặc ghép thành một batch lớn trong một lần gọi. Vì vậy cần báo cả:
- Số forward invocations;
- Số effective examples/branches được xử lý;
- Tổng batch-equivalent hoặc FLOPs nếu đo được.

### 8.4. Adaptive solvers

Adaptive solver tự điều chỉnh step size theo error tolerance. Số intervals và NFE có thể thay đổi theo sample hoặc batch. Báo NFE distribution (mean, median, p95, max), không chỉ một con số cố định.

### 8.5. NFE không phải wall-clock

Một model call có thể khác chi phí vì shape, batch, precision, attention implementation, provider và memory layout. Đo wall-clock trên hardware mục tiêu để kết luận tốc độ thực tế.

## 9. Sampling schedule và timestep placement

### 9.1. Uniform time steps

Chia đều thời gian solver là baseline dễ hiểu. Nhưng dynamics có thể khó hơn ở một số vùng thời gian, do đó uniform schedule không luôn tối ưu.

### 9.2. Non-uniform schedule

Một số samplers đặt nhiều evaluations ở vùng noise/time mà model dynamics thay đổi nhanh hoặc ảnh hưởng chất lượng lớn. Schedule phải được tuning trên validation set và giữ cố định trước test.

### 9.3. Diffusion noise schedule

Noise schedule quyết định signal-to-noise ratio theo timestep. Khi lấy mẫu thưa, cách chọn timestep subset có thể quan trọng ngang số lượng steps.

### 9.4. Flow path và time parameterization

Flow matching phụ thuộc probability path và time parameterization. Một path có thể tạo vector field dễ tích phân hơn path khác; điều này ảnh hưởng chất lượng ở NFE thấp.

### 9.5. Fair schedule tuning

Nếu một phương pháp được tune schedule kỹ hơn, lợi thế quan sát có thể đến từ tuning. Báo số trial, search space và validation budget cho sampler schedule.

## 10. Chọn sampler cho diffusion

Các tên sampler thường gặp:

- **DDPM ancestral:** reverse stochastic chain; số bước có thể lớn và có stochastic noise injection;
- **DDIM:** có thể lấy mẫu deterministic hoặc stochastic tùy tham số, thường cho phép timestep spacing thưa;
- **Probability flow ODE:** giải ODE liên hệ với diffusion score model;
- **Predictor-corrector:** kết hợp bước dự đoán và hiệu chỉnh, có thể tăng NFE;
- **DPM-Solver family:** solver chuyên dụng khai thác cấu trúc diffusion để giảm số network evaluations trong nhiều thiết lập.

Không phải sampler nào cũng tương đương về stochasticity, quality và NFE. Ghi chính xác algorithm, order, schedule, noise/churn settings và guidance.

## 11. Chọn solver cho flow matching

### 11.1. Euler baseline

Dùng Euler để tạo baseline đơn giản, dễ đếm NFE và dễ so sánh.

### 11.2. Heun

Heun dùng thêm evaluation để cải thiện integration accuracy trong nhiều trường hợp. So ở cùng NFE, Heun sẽ có ít intervals hơn Euler; so ở cùng intervals, Heun thường tốn nhiều model calls hơn.

### 11.3. Runge–Kutta

RK methods dùng nhiều stages. Cần báo order, stages, NFE thực tế và solver implementation.

### 11.4. Adaptive ODE solver

Solver điều chỉnh step size theo tolerance. Có thể tiết kiệm evaluations ở trajectory dễ và dùng nhiều hơn ở trajectory khó; thời gian và NFE biến thiên giữa samples.

### 11.5. Solver stability

Nếu vector field có vùng thay đổi nhanh hoặc trajectory stiff, solver bước lớn có thể tạo sai số hoặc instability. Tăng NFE, đổi schedule hoặc dùng solver phù hợp có thể cải thiện, nhưng cần kiểm tra bằng validation.

## 12. Thiết kế câu hỏi so sánh theo nhiều ngân sách

Không có một cách so sánh duy nhất đủ cho mọi deployment scenario. Nên dùng ít nhất ba góc nhìn bổ sung.

### 12.1. Cùng solver steps

Giữ cùng số intervals/cập nhật để hiểu behavior khi cấu hình sampler có cùng step count. Tuy nhiên, NFE có thể khác; đây không phải so sánh compute công bằng.

### 12.2. Cùng NFE

Giữ số model evaluations hoặc effective compute tương đương. Đây là cách tốt hơn để so chất lượng trên ngân sách network calls, nhưng vẫn cần đo latency vì model-call costs có thể khác.

### 12.3. Cùng wall-clock latency

Đo chất lượng ở các giới hạn thời gian thực tế, ví dụ 50 ms, 100 ms, 250 ms hoặc 1 giây tùy hệ thống. Đây là góc nhìn trực tiếp cho serving, nhưng phụ thuộc hardware/runtime.

### 12.4. Cùng training budget

Để so training methods, giữ compute/training data/tuning budget tương đương hoặc báo riêng best-achievable results. Không trộn kết luận về training efficiency với sampling efficiency.

### 12.5. Quality threshold

Tính time-to-quality hoặc NFE-to-quality: lượng compute cần để vượt một ngưỡng chất lượng đã định trước.

## 13. Chọn metric đánh giá chất lượng mẫu

### 13.1. FID

Fréchet Inception Distance so sánh Gaussian approximations của feature distributions giữa real và generated samples:

\[
FID=\|\mu_r-\mu_g\|_2^2+
\operatorname{Tr}\left(
\Sigma_r+\Sigma_g-2(\Sigma_r\Sigma_g)^{1/2}
\right).
\]

FID thấp hơn thường được xem là tốt hơn trong cùng evaluation setup. Kết quả phụ thuộc feature extractor, preprocessing và số lượng samples.

### 13.2. Giới hạn của FID

FID không đo mọi khía cạnh quality, có finite-sample bias, phụ thuộc Inception features và có thể không phù hợp domain khác ảnh tự nhiên. Không so FID từ hai pipelines có preprocessing/feature extractor khác nhau.

### 13.3. KID

Kernel Inception Distance dựa trên MMD trong feature space; có estimator unbiased theo formulation thường dùng. KID bổ sung góc nhìn khác, nhưng vẫn phụ thuộc feature representation và sample size.

### 13.4. Precision và recall cho generative models

Generative precision thường phản ánh fidelity của generated samples; recall phản ánh mức độ bao phủ phân phối dữ liệu. Có thể dùng precision/recall hoặc density/coverage metrics theo implementation. Cần nêu thuật toán, feature space và hyperparameters.

### 13.5. Inception Score

IS kết hợp confidence và diversity theo class predictions của classifier. Nó không trực tiếp so generated distribution với real distribution và có thể bị đánh lừa; không dùng IS một mình.

### 13.6. Human evaluation

Blind pairwise preference, realism rating hoặc task-specific review có thể bổ sung metric tự động. Cần rubric, randomized order, nhiều evaluators và báo agreement/uncertainty.

## 14. Đánh giá chất lượng theo task và modality

Với ảnh có thể dùng FID/KID, precision/recall, human realism và condition adherence. Với modality khác, chọn metric tương ứng:

| Modality | Quality metrics có thể cân nhắc | Lưu ý |
|---|---|---|
| Ảnh | FID, KID, precision/recall, human preference | Feature extractor và preprocessing |
| Văn bản | Perplexity khi phù hợp, diversity, factuality/task success, human evaluation | Không có một metric đơn lẻ đo chất lượng ngôn ngữ |
| Âm thanh | FAD, spectral metrics, intelligibility, human listening | Sample rate, loudness, codec |
| Video | FVD, frame quality, temporal consistency, human review | Temporal coherence và clip sampling |
| Chuỗi thời gian | MMD, predictive utility, marginal/temporal statistics | Preserve autocorrelation và downstream utility |
| Đồ thị | Validity, uniqueness, novelty, distributional statistics, downstream utility | Graph constraints và topology |

### 14.1. Conditional quality

Nếu model sinh theo class/prompt/condition, đo fidelity và condition adherence. Một model có FID tốt nhưng bỏ qua prompt có thể không đáp ứng task.

### 14.2. Diversity

Đánh giá variation giữa samples, mode coverage và duplicate rate. Không xem diversity cao là tốt nếu mẫu mất semantic fidelity.

### 14.3. Safety và validity constraints

Với dữ liệu có ràng buộc, kiểm tra invalid outputs, prohibited content hoặc domain-specific validity. Đây là guardrail metrics, không thay thế quality.

## 15. Sampling-time measurement

### 15.1. Định nghĩa ranh giới đo

Quyết định latency bắt đầu từ khi nào và kết thúc ở đâu:
- Chỉ sampler, inputs đã ở device;
- Bao gồm noise initialization và transfer;
- Bao gồm model loading/session startup;
- Bao gồm decoding/postprocessing;
- End-to-end request bao gồm queue/network.

Ghi rõ ranh giới và dùng cùng cách cho mọi candidate.

### 15.2. Warm-up

Warm-up loại ảnh hưởng context initialization, kernel selection, compilation và cache. Tách cold-start nếu ứng dụng thực tế quan tâm startup.

### 15.3. CUDA synchronization

CUDA chạy bất đồng bộ. Khi đo wall-clock quanh sampler, synchronize trước và sau vùng đo. Không synchronize sau từng model call trong benchmark throughput vì làm thay đổi overlap.

### 15.4. Latency percentiles

Báo median/p50, p95 và p99 qua nhiều batches/runs. Một average duy nhất có thể che biến thiên do dynamic shapes hoặc adaptive NFE.

### 15.5. Throughput

\[
Throughput=\frac{\text{number of generated samples}}{\text{elapsed seconds}}.
\]

Nêu batch size và concurrency. Batch lớn có thể tăng throughput nhưng làm latency mỗi request cao hơn.

### 15.6. Memory

Báo peak allocated/reserved memory và batch size. Sampler nhiều intermediate states hoặc lưu trajectory có thể tiêu thụ memory khác sampler chỉ giữ current state.

## 16. Kiểm soát các yếu tố ảnh hưởng đến sampling time

- **Backbone architecture và parameter count:** mỗi NFE có thể có chi phí khác nhau;
- **Input resolution/sequence length:** ảnh độ phân giải cao hoặc sequence dài tăng compute;
- **Batch size:** ảnh hưởng kernel efficiency, throughput và memory;
- **Precision:** FP32, FP16 và BF16 có tốc độ/độ chính xác khác;
- **Guidance:** conditional/unconditional branches có thể tăng effective compute;
- **Solver order:** solver bậc cao có thể dùng nhiều stages;
- **Schedule:** timestep placement và adaptive tolerance ảnh hưởng NFE;
- **Compilation:** compile time cần tách khỏi steady-state;
- **Memory transfer:** host-device copies và output conversion;
- **Runtime:** PyTorch eager, torch.compile, CUDA Graph hoặc engine chuyên dụng.

Không được gán mọi khác biệt latency cho flow matching/diffusion nếu các yếu tố này chưa được kiểm soát.

## 17. Classifier-free guidance và điều kiện so sánh

### 17.1. Guidance scale

Guidance scale thường điều chỉnh trade-off giữa condition adherence và diversity/fidelity. Scale lớn có thể làm output bám condition hơn nhưng giảm diversity hoặc tạo artifacts.

### 17.2. Compute overhead

CFG có thể cần conditional và unconditional predictions. Một số implementation ghép hai branches thành một batch, nhưng effective compute vẫn tăng. Ghi cách triển khai và effective batch.

### 17.3. So sánh guidance

Có thể:
1. Giữ guidance scale giống nhau để so cấu hình trực tiếp;
2. Tune guidance trên validation với cùng search budget;
3. Báo cả unguided và guided settings nếu phù hợp.

Không tune guidance trên test set rồi báo kết quả như evaluation độc lập.

### 17.4. Conditional model khác nhau

Nếu một model dùng external classifier/guidance model còn model kia không, tính chi phí guidance model vào latency và compute.

## 18. Sampling randomness và reproducibility

### 18.1. Initial noise

Với cùng initial noise và cùng condition, so sánh paired samples có thể giúp phân tích khác biệt, nhưng hai phương pháp có thể định nghĩa source distribution/path khác nhau. Ghi cách tạo và mapping noise.

### 18.2. Stochastic samplers

Ancestral diffusion có thêm random noise trong reverse steps. Cùng initial noise không bảo đảm cùng random trajectory nếu không kiểm soát generator và noise draws.

### 18.3. Generation seeds

Dùng nhiều generation seeds để đo sample variability. Tách generation randomness khỏi training seed variability.

### 18.4. Model seeds

Nếu so training methods, chạy nhiều independently trained checkpoints khi ngân sách cho phép. Một checkpoint duy nhất không cho biết training variance.

### 18.5. Determinism

Ghi deterministic settings, kernels và library versions. Không tuyên bố bitwise determinism nếu GPU/runtime có nondeterministic operations.

## 19. Protocol benchmark đề xuất

Một protocol tối thiểu:

1. Chọn dataset, split và preprocessing giống nhau;
2. Khóa architecture capacity hoặc công bố khác biệt parameter/FLOPs;
3. Ghi training data, steps, optimizer, EMA và accelerator-hours;
4. Chọn một tập sampling budgets, ví dụ NFE mục tiêu 8, 16, 32, 64, 128;
5. Với mỗi budget, tune solver/schedule chỉ trên validation;
6. Cố định guidance policy, precision, batch size và runtime;
7. Sinh cùng số lượng samples cho mỗi candidate;
8. Tính FID/KID/precision-recall bằng cùng feature pipeline;
9. Đo NFE thực, latency percentiles, throughput và peak memory;
10. Lặp qua generation seeds và model seeds phù hợp;
11. Báo quality-NFE, quality-time curves và uncertainty;
12. Dùng test set độc lập để xác nhận cấu hình đã chọn.

### 19.1. Vì sao cần nhiều budget?

Một phương pháp có thể kém ở 8 NFE nhưng vượt lên ở 64 NFE; phương pháp khác có thể rất tốt ở budget thấp nhưng bão hòa sớm. Một điểm duy nhất không thể mô tả trade-off.

### 19.2. Sampling budget grid

Chọn grid đủ dày ở vùng quality thay đổi nhanh. Có thể dùng log-spaced budgets nếu NFE range rộng. Ghi rõ budgets là steps hay NFE.

### 19.3. Cùng số generated samples

FID/KID thay đổi theo sample count. Sinh cùng số samples và dùng cùng real reference statistics. Nếu sample counts khác, metric comparison có thể không công bằng.

## 20. Tách training quality khỏi sampler quality

### 20.1. Training objective comparison

Muốn so flow matching objective với diffusion objective, giữ architecture, data, training compute, optimizer, augmentation và model selection càng tương đương càng tốt.

### 20.2. Sampler comparison

Muốn so sampler, dùng cùng checkpoint và thay solver/schedule trong cùng model family. Không quy kết sampler gain thành training-objective gain.

### 20.3. Best-per-family comparison

Một so sánh deployment có thể cho mỗi family dùng sampler tốt nhất đã tune. Đây là so sánh best-achievable system, không phải ablation cô lập objective.

### 20.4. Báo hai tầng

Nên trình bày:
- Controlled comparison để hiểu nguyên nhân;
- Best-tuned comparison để hiểu hệ thống nào đạt trade-off tốt hơn trong thực tế.

## 21. Phân tích quality-time và quality-NFE curves

### 21.1. Quality-NFE curve

Trục x là NFE hoặc effective compute; trục y là quality metric. Với FID, thấp hơn tốt hơn; với precision/recall hoặc human preference, chiều tối ưu khác nhau. Ghi hướng tốt hơn trên biểu đồ.

### 21.2. Quality-time curve

Trục x là wall-clock latency hoặc elapsed sampling time; trục y là quality. Đây là biểu đồ gần deployment hơn vì bao gồm khác biệt cost per NFE.

### 21.3. Time-to-quality

Với quality threshold Q_min hoặc FID ceiling F_max, tính NFE/time đầu tiên đạt ngưỡng. Nếu không đạt trong budget, ghi not reached.

### 21.4. Saturation

Đo vùng marginal gain nhỏ:

\[
\Delta Q/\Delta NFE
\quad\text{hoặc}\quad
\Delta Q/\Delta t.
\]

Điểm bão hòa có thể giúp chọn budget thực dụng, nhưng cần định nghĩa threshold theo task.

### 21.5. Pareto frontier

Một cấu hình bị dominate nếu có cấu hình khác chất lượng không kém, thời gian không lớn hơn và memory/cost không cao hơn, với ít nhất một mục tiêu tốt hơn. Các điểm còn lại tạo Pareto frontier.

## 22. Phân tích lỗi và artifacts theo sampling steps

### 22.1. Ít bước quá mức

Có thể thấy cấu trúc méo, texture bất thường, chi tiết không ổn định, màu sắc lệch hoặc condition adherence kém. Với modality khác, lỗi có thể là âm thanh lạo xạo, temporal discontinuity hoặc graph invalidity.

### 22.2. Solver instability

Step size lớn có thể làm trajectory lệch mạnh hoặc tạo artifacts. Kiểm tra solver order, schedule, tolerance và numerical precision.

### 22.3. Guidance quá mạnh

Guidance cao có thể cải thiện prompt alignment nhưng làm diversity giảm hoặc artifacts tăng. Vẽ quality/diversity theo cả guidance và NFE.

### 22.4. Model error

Nếu tăng NFE không cải thiện, giới hạn có thể nằm ở learned field, capacity, data hoặc training. Đừng tiếp tục tăng steps vô hạn mà không kiểm tra model.

### 22.5. Visual inspection có quy tắc

Chọn sample IDs trước hoặc lấy random/stratified sample; trình bày cả success và failure. Không chỉ chọn hình đẹp nhất ở từng method.

## 23. PyTorch — đếm số lần model được gọi

Hook dưới đây đếm forward invocations của model. Nó hữu ích để kiểm tra NFE thực tế khi sampler gọi network nhiều lần trong một step.

~~~python
class ForwardCallCounter:
    def __init__(self, model):
        self.count = 0
        self.handle = model.register_forward_hook(self._hook)

    def _hook(self, module, inputs, output):
        self.count += 1

    def reset(self):
        self.count = 0

    def close(self):
        self.handle.remove()
~~~

Counter này đếm số lần gọi module forward, không tự đo FLOPs. Nếu CFG ghép conditional/unconditional vào batch kép, một forward invocation vẫn có thể xử lý gấp đôi effective batch; cần ghi thêm branch/batch size. Nếu sampler dùng nhiều submodules trực tiếp thay vì gọi root model, đặt hook tại module thực sự được gọi hoặc instrument wrapper phù hợp.

## 24. PyTorch — benchmark sampler latency và throughput

Ví dụ sau giả định hàm sampler nhận model, số steps, generator, batch size và device, rồi trả về samples. Hàm đo latency có synchronize ở ranh giới từng lần chạy; throughput được đo bằng một đoạn riêng chỉ synchronize ở đầu/cuối. Inputs/noise được tạo trong sampler hoặc callback; nếu muốn tính cả preprocessing, đưa nó vào hàm được đo.

~~~python
import time
import numpy as np
import torch

def sync_device(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def benchmark_sampler(
    model,
    sampler_fn,
    num_steps,
    batch_size,
    device,
    warmup=5,
    iterations=30,
    seed=123,
):
    device = torch.device(device)
    model.eval()

    @torch.inference_mode()
    def run_once(run_seed):
        generator = torch.Generator(device=device)
        generator.manual_seed(run_seed)
        samples = sampler_fn(
            model,
            num_steps=num_steps,
            generator=generator,
            batch_size=batch_size,
            device=device,
        )
        return samples

    for index in range(warmup):
        run_once(seed + index)
    sync_device(device)

    # Count NFE in a separate instrumented pass so hook overhead does not
    # contaminate the latency measurement below.
    counter = ForwardCallCounter(model)
    nfe_per_run = []
    try:
        for index in range(iterations):
            counter.reset()
            run_once(seed + 1000 + index)
            nfe_per_run.append(counter.count)
    finally:
        counter.close()
    sync_device(device)

    latency_ms = []
    for index in range(iterations):
        sync_device(device)
        start = time.perf_counter()
        run_once(seed + 1000 + index)
        sync_device(device)
        latency_ms.append((time.perf_counter() - start) * 1000.0)

    # Separate throughput measurement without per-run synchronization.
    sync_device(device)
    start = time.perf_counter()
    for index in range(iterations):
        run_once(seed + 1000 + index)
    sync_device(device)
    elapsed = time.perf_counter() - start

    values = np.asarray(latency_ms, dtype=np.float64)
    return {
        "solver_steps": num_steps,
        "nfe_mean": float(np.mean(nfe_per_run)),
        "nfe_min": int(np.min(nfe_per_run)),
        "nfe_max": int(np.max(nfe_per_run)),
        "latency_p50_ms": float(np.percentile(values, 50)),
        "latency_p95_ms": float(np.percentile(values, 95)),
        "latency_p99_ms": float(np.percentile(values, 99)),
        "throughput_samples_per_sec": (
            iterations * batch_size / max(elapsed, 1e-12)
        ),
    }
~~~

Đây là benchmark harness tổng quát; sampler cần tuân theo signature trong ví dụ hoặc được adapter. NFE được đếm ở một pass riêng để forward hook không cộng overhead vào latency; vì vậy với adaptive solver, dùng cùng seed list cho NFE pass và kiểm tra latency pass, đồng thời báo NFE distribution. Nếu sampler xử lý cả batch cùng trajectory, counter trả NFE theo batch call chứ không phải per-sample NFE. Báo rõ cách đếm. Để so sánh công bằng, giữ batch, shape, precision, guidance và hardware giống nhau.

## 25. Python — quality metrics trên cùng sample budget

Đo FID/KID thường dùng thư viện chuyên biệt và feature extractor cố định. Ví dụ sau là cấu trúc điều phối; hai hàm tính FID/KID được cung cấp bởi evaluation package đã pin.

~~~python
def evaluate_sampling_budget(
    generated_samples,
    real_reference,
    compute_fid,
    compute_kid,
    compute_precision_recall=None,
):
    report = {
        "num_generated": len(generated_samples),
        "fid": float(compute_fid(
            real_reference,
            generated_samples,
        )),
        "kid": float(compute_kid(
            real_reference,
            generated_samples,
        )),
    }

    if compute_precision_recall is not None:
        precision, recall = compute_precision_recall(
            real_reference,
            generated_samples,
        )
        report["precision"] = float(precision)
        report["recall"] = float(recall)

    return report
~~~

Tính metrics ngoài vùng latency measurement để không cộng thời gian evaluation vào sampling time. Dùng cùng real reference set, feature extractor, resize/crop/normalization, sample count và implementation version cho mọi phương pháp.

## 26. Python — tổng hợp quality-time curves

~~~python
import pandas as pd

def build_quality_time_table(records):
    """
    Expected columns:
      method, solver, steps, nfe, latency_ms, fid, kid, seed
    One row per method/configuration/seed.
    """
    frame = pd.DataFrame(records)

    required = {
        "method", "solver", "steps", "nfe",
        "latency_ms", "fid", "kid", "seed",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    summary = (
        frame.groupby(["method", "solver", "steps", "nfe"], as_index=False)
        .agg(
            latency_ms_mean=("latency_ms", "mean"),
            latency_ms_std=("latency_ms", "std"),
            fid_mean=("fid", "mean"),
            fid_std=("fid", "std"),
            kid_mean=("kid", "mean"),
            kid_std=("kid", "std"),
            n_runs=("seed", "nunique"),
        )
    )
    return summary.sort_values(
        ["method", "latency_ms_mean", "nfe"]
    )
~~~

Nếu mỗi seed sinh sample set độc lập, group theo configuration và tổng hợp variance giữa seeds. Nếu mỗi seed chỉ đo latency còn quality được tính trên một pool đã gộp, không được coi metric quality đó là nhiều independent runs. Ghi rõ experimental unit.

## 27. Ví dụ phân tích kết quả

Bảng sau là số liệu giả định để minh họa cách diễn giải, không phải kết quả benchmark thực tế. FID thấp hơn là tốt hơn.

| Phương pháp | Solver steps | NFE | Latency (ms) | FID |
|---|---:|---:|---:|---:|
| Flow matching + Euler | 8 | 8 | 42 | 18,7 |
| Flow matching + Euler | 16 | 16 | 76 | 12,9 |
| Flow matching + Heun | 8 | 16 | 79 | 11,8 |
| Diffusion + DDIM | 8 | 8 | 45 | 20,1 |
| Diffusion + DDIM | 16 | 16 | 82 | 13,7 |
| Diffusion + DPM-Solver | 8 | 12 | 63 | 13,2 |

### 27.1. So cùng solver steps

Ở 8 steps, Flow matching + Euler có FID 18,7, diffusion + DDIM có FID 20,1. Đây là so sánh ở cùng số steps nhưng latency/NFE hơi khác; không nên gọi là equal-compute tuyệt đối.

### 27.2. So cùng NFE

Ở NFE=16, Flow matching + Euler có FID 12,9 và Flow matching + Heun có FID 11,8. Ví dụ này cho thấy solver order có thể thay đổi trade-off trong cùng family; muốn so diffusion cần thêm điểm diffusion có NFE tương đương.

### 27.3. So cùng latency

Ở vùng khoảng 80 ms, Flow matching + Heun đạt FID 11,8; diffusion + DDIM đạt FID 13,7. Nhưng cần repeated runs, uncertainty và cùng runtime settings trước khi kết luận.

### 27.4. Không suy luận quá mức

Bảng minh họa chưa có confidence intervals, training seeds, sample counts, hardware details và guidance settings. Không đủ để khẳng định một family luôn tốt hơn family kia.

## 28. Statistical analysis và uncertainty

### 28.1. Model-seed variance

Chạy nhiều independently trained checkpoints để đo variability do training. Báo mean/std hoặc median/IQR và CI phù hợp.

### 28.2. Generation-seed variance

Giữ model cố định nhưng sinh nhiều sample sets với generation seeds khác nhau. Điều này đo variability do sampling noise và finite sample estimation.

### 28.3. Paired seeds

Khi khả thi, dùng cùng set of source noise seeds/conditions cho hai methods để so sánh paired outputs. Với stochastic samplers, cần kiểm soát noise streams và nêu mapping.

### 28.4. Bootstrap metrics

FID bootstrap có thể tốn kém và phân phối estimator không đơn giản. KID có estimator/variance properties khác. Dùng implementation đã kiểm chứng, báo sample count và cách CI được tính.

### 28.5. Multiple comparisons

Thử nhiều solvers, schedules, guidance scales và budgets làm tăng nguy cơ chọn cấu hình thắng ngẫu nhiên. Tune trên validation, khóa cấu hình rồi xác nhận trên test.

### 28.6. Practical significance

Chênh lệch FID nhỏ có thể không có ý nghĩa cảm nhận hoặc triển khai. Kết hợp metric tự động với human evaluation/task metrics khi cần.

## 29. Training compute và sampling compute

### 29.1. Training cost

Flow matching và diffusion có thể khác về training convergence, number of updates, data passes và compute per update. Báo training accelerator-hours và validation curves.

### 29.2. Sampling cost

Sampling cost phụ thuộc NFE, model-call FLOPs, batch, precision, solver overhead và runtime. Không dùng training loss để suy ra inference efficiency.

### 29.3. Lifecycle cost

Nếu một model được dùng để sinh hàng triệu samples, sampling cost có thể chi phối. Nếu chỉ sinh ít samples sau một lần training rất đắt, training cost có thể quan trọng hơn.

### 29.4. Break-even

Có thể tính tổng cost theo số samples N:

\[
C_{\mathrm{life}}(N)
=
C_{\mathrm{train}}+
N\cdot C_{\mathrm{sample}}.
\]

Điểm break-even giữa hai phương pháp phụ thuộc training cost difference và cost/sample difference. Nêu workload horizon và volume assumptions.

## 30. Các lỗi thường gặp

1. **So số solver steps như thể là compute tương đương:** Heun/RK và CFG có thể cần nhiều evaluations hơn.
2. **Không đếm NFE thực:** adaptive solver và predictor-corrector có số calls biến thiên.
3. **Dùng NFE thay cho latency:** cost mỗi model call khác theo model/shape/provider.
4. **So FID với sample counts khác nhau:** finite-sample effects làm kết quả không công bằng.
5. **Dùng preprocessing/feature extractor khác:** metric không còn cùng thang đo.
6. **Chỉ báo FID:** bỏ qua diversity, condition adherence và artifacts.
7. **Dùng Inception Score làm metric duy nhất:** không so trực tiếp với real distribution.
8. **Tune sampler trên test:** tạo test-set overfitting.
9. **Giữ guidance khác nhau mà không công bố:** quality/compute comparison bị nhiễu.
10. **Bỏ qua effective CFG batch:** một invocation có thể xử lý nhiều branches.
11. **Không warm-up hoặc synchronize:** latency đo sai.
12. **Đo throughput với synchronize mỗi step:** làm mất overlap.
13. **Trộn training và sampling efficiency:** không biết lợi thế nằm ở đâu.
14. **Dùng một seed:** không đo variance.
15. **Chọn visual examples đẹp:** che failure cases.
16. **Không báo hardware/runtime/precision:** latency không tái lập.
17. **Bỏ qua peak memory:** sampler nhanh nhưng không vừa thiết bị.
18. **Giả định tăng steps luôn cải thiện:** model error hoặc solver instability có thể chi phối.
19. **Không báo schedule/order:** cùng NFE nhưng numerical behavior khác.
20. **Gọi một method luôn nhanh hơn:** kết luận vượt phạm vi benchmark cụ thể.

## 31. Bài tập thực hành

### Bài 1 — Steps và NFE

Sampler A dùng Euler 20 steps. Sampler B dùng Heun 10 steps, mỗi step gọi vector field hai lần.

1. NFE của mỗi sampler là bao nhiêu theo giả định cơ bản?
2. Hai sampler có cùng số steps không?
3. So sánh nào phù hợp hơn nếu muốn kiểm soát network calls?

### Bài 2 — FID và latency

Hai cấu hình có kết quả:

- Flow matching: FID 12,5; latency 70 ms;
- Diffusion: FID 13,0; latency 55 ms.

1. Cấu hình nào có FID tốt hơn?
2. Cấu hình nào nhanh hơn?
3. Nếu SLA là 60 ms, phương án nào đáp ứng?
4. Cần thêm thông tin nào trước khi chọn?

### Bài 3 — Guidance overhead

Một CFG sampler gọi model hai lần mỗi step, còn sampler khác ghép conditional/unconditional thành một batch kép và gọi một lần.

1. Forward invocation count khác nhau thế nào?
2. Vì sao không thể kết luận cách thứ hai có compute bằng một nhánh?
3. Cần báo thêm đại lượng nào?

### Bài 4 — Adaptive solver

Hai samples được sinh bởi adaptive solver với NFE lần lượt 18 và 42.

1. Vì sao NFE khác nhau?
2. Nên báo NFE như thế nào trên một tập lớn?
3. Cách so latency và quality phù hợp?

### Bài 5 — Chọn metric

Một image generator có FID thấp nhưng precision cao và recall thấp.

1. Điều này có thể gợi ý điều gì về fidelity/diversity?
2. Vì sao FID đơn lẻ chưa đủ?
3. Đề xuất thêm evaluation.

### Bài 6 — Công bằng trong training comparison

Flow matching được train 500k updates; diffusion được train 200k updates. Flow matching có FID tốt hơn.

1. Có thể quy kết khác biệt cho objective không?
2. Cần báo training compute nào?
3. Thiết kế controlled và best-achievable comparisons.

### Bài 7 — Quality-time curve

Một phương pháp đạt FID 20 ở 20 ms, 14 ở 60 ms, 12 ở 120 ms. Phương pháp khác đạt FID 18 ở 20 ms, 15 ở 50 ms, 14 ở 80 ms.

1. Phương pháp nào tốt hơn ở 20 ms?
2. Phương pháp nào tốt hơn ở 120 ms nếu có điểm đo tương ứng?
3. Vì sao không có một winner ở mọi budget?

### Bài 8 — Thiết kế benchmark

Thiết kế thí nghiệm so flow matching và diffusion trên cùng image dataset. Nêu training controls, sampler/solver grid, NFE budgets, guidance, FID/KID/precision-recall, sample count, latency, throughput, memory, seeds, confidence intervals và test protocol.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Euler 20 steps thường có NFE=20. Heun 10 steps với hai evaluations/step có NFE=20. Cùng NFE nhưng khác solver steps. So theo NFE phù hợp hơn để kiểm soát số network evaluations; vẫn cần đo latency vì solver overhead khác.

**Bài 2.** Flow matching có FID tốt hơn (12,5 < 13,0); diffusion nhanh hơn (55 < 70 ms). Với SLA 60 ms chỉ diffusion đáp ứng trong số liệu này. Cần thêm uncertainty, sample count, hardware/runtime, NFE, guidance, quality threshold và memory.

**Bài 3.** Cách A có hai forward invocations/step; cách B một invocation/step. Cách B xử lý batch lớn gấp đôi nên không có nghĩa compute chỉ bằng một branch. Báo effective batch, FLOPs hoặc accelerator time, memory và NFE convention.

**Bài 4.** Adaptive solver thay đổi step size theo estimated local error và trajectory nên samples có độ khó khác nhau. Báo mean/median/p95/max NFE cùng distribution. So quality theo NFE/latency budgets, không chỉ dùng một fixed step count.

**Bài 5.** Precision cao/recall thấp có thể cho thấy samples có fidelity tốt nhưng mode coverage/diversity hạn chế. FID gộp feature-distribution statistics và không mô tả đầy đủ mọi lỗi. Bổ sung recall/coverage, diversity, condition adherence và human evaluation.

**Bài 6.** Không thể quy kết cho objective vì training updates và có thể compute khác nhau. Báo accelerator-hours, hardware, batch, precision, data passes, optimizer, EMA, tuning trials và convergence. Controlled comparison giữ compute/data/architecture tương đương; best-achievable comparison cho mỗi family được tune với ngân sách công bố.

**Bài 7.** Ở 20 ms, phương pháp thứ hai tốt hơn (FID 18 so với 20). Ở 120 ms chỉ phương pháp thứ nhất có điểm đo đã cho (FID 12); không được ngoại suy phương pháp hai nếu chưa đo ở budget đó. Winner phụ thuộc budget và quality-time curves có thể giao nhau.

**Bài 8.** Dùng cùng dataset/split/preprocessing, architecture capacity gần tương đương và ghi training budgets. Tune sampler/schedule trên validation. So nhiều solver ở nhiều NFE, cố định guidance/precision/batch/runtime; sinh cùng sample count và dùng cùng FID/KID feature pipeline, precision/recall và human review. Đo NFE thực, p50/p95/p99 latency, throughput và peak memory. Lặp model/generation seeds, báo CI; khóa cấu hình trước test holdout và công bố cả failures.

</details>

## 32. Checklist so sánh flow matching và diffusion

**Mô hình và training**

- [ ] Ghi rõ objective: score/noise prediction hay velocity/flow matching.
- [ ] Ghi architecture, parameter count, data và preprocessing.
- [ ] Ghi optimizer, updates, batch, precision, EMA và training compute.
- [ ] Phân biệt controlled comparison với best-achievable comparison.

**Sampler và compute**

- [ ] Ghi sampler, solver order, schedule và stochasticity.
- [ ] Phân biệt solver steps với NFE.
- [ ] Đếm actual forward calls và effective CFG branches/batch.
- [ ] Ghi adaptive NFE distribution nếu dùng adaptive solver.
- [ ] Đánh giá nhiều NFE/time budgets.

**Quality**

- [ ] Dùng cùng sample count và real reference statistics.
- [ ] Ghi feature extractor/preprocessing/version cho FID/KID.
- [ ] Báo precision/recall hoặc diversity/coverage.
- [ ] Đo condition adherence và task-specific quality.
- [ ] Có human evaluation/failure review khi phù hợp.

**Performance**

- [ ] Đo latency với warm-up và synchronization đúng.
- [ ] Báo p50/p95/p99, throughput và batch size.
- [ ] Đo peak memory và hardware utilization khi cần.
- [ ] Giữ precision, runtime, provider và guidance tương đương.
- [ ] Tách sampler time khỏi startup/preprocessing nếu báo riêng.

**Thống kê và báo cáo**

- [ ] Lặp model seeds và generation seeds.
- [ ] Báo mean/dispersion/CI và sample counts.
- [ ] Tune trên validation, xác nhận trên test độc lập.
- [ ] Vẽ quality-NFE và quality-time curves.
- [ ] Báo Pareto frontier, failure cases và giới hạn.
- [ ] Lưu code/config/checkpoint/sampler/runtime versions.

So sánh flow matching với diffusion không chỉ là đếm số bước tích phân. Cần hiểu model học score hay velocity, sampler sử dụng solver nào, mỗi step gọi mạng bao nhiêu lần và mỗi lần gọi tốn bao nhiêu thời gian. Đánh giá ở nhiều NFE và latency budgets bằng cùng sample count, metrics và runtime giúp nhìn rõ trade-off giữa fidelity, diversity và tốc độ. Kết quả đáng tin cần tách training objective khỏi sampler, kiểm soát guidance, lặp seeds, báo uncertainty và chỉ khái quát trong phạm vi benchmark đã kiểm chứng. Đây là cách đánh giá thực nghiệm có thể tái lập cho các mô hình sinh trong **AI_DEEP_LEARNING**.

