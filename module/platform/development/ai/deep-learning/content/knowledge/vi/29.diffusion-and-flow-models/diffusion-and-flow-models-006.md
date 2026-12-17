# Classifier-free guidance và đánh đổi giữa bám điều kiện với đa dạng

**Classifier-Free Guidance (CFG)** là kỹ thuật điều khiển quá trình lấy mẫu của mô hình khuếch tán bằng cách kết hợp dự đoán có điều kiện và không điều kiện từ cùng một mạng. Thay vì huấn luyện thêm một classifier riêng để hướng ảnh về nhãn hoặc prompt, CFG yêu cầu diffusion model học cả hai chế độ: dự đoán khi có condition và dự đoán khi condition bị bỏ đi. Trong sampling, hiệu của hai dự đoán được dùng để khuếch đại hướng đi phù hợp với condition.

Guidance scale càng lớn thường khiến mẫu bám condition mạnh hơn, nhưng có thể làm giảm đa dạng, tăng độ bão hòa, tạo artifact hoặc làm ảnh kém tự nhiên. Guidance scale thấp thường giữ nhiều biến thiên hơn nhưng có thể không thể hiện rõ prompt. Vì vậy, chọn scale là một bài toán đánh đổi giữa **condition adherence**, **fidelity** và **diversity**, không phải cứ tăng scale là chất lượng luôn tốt hơn.

Bài học thuộc chương **Mô hình khuếch tán** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này trình bày cơ sở toán học của CFG, cách huấn luyện với condition dropout, cách áp dụng guidance trong sampler và protocol đánh giá trade-off giữa bám điều kiện với đa dạng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả quá trình forward noising và reverse denoising trong diffusion model.
2. Phân biệt classifier guidance với classifier-free guidance.
3. Giải thích cách condition dropout giúp một mạng học cả conditional và unconditional predictions.
4. Viết công thức kết hợp dự đoán noise/score và diễn giải guidance scale.
5. Nhận biết quy ước scale khác nhau giữa các implementation.
6. Tích hợp CFG vào DDPM, DDIM hoặc sampler dựa trên ODE/SDE.
7. Giải thích vì sao guidance mạnh có thể tăng adherence nhưng làm giảm diversity hoặc fidelity.
8. Sử dụng guidance rescale và các biện pháp hạn chế over-guidance đúng bối cảnh.
9. Thiết kế thí nghiệm sweep guidance scale với nhiều prompt, seed và metric.
10. Đánh giá riêng prompt adherence, image quality, diversity và chi phí lấy mẫu.

## 2. Bối cảnh: conditional diffusion model

Diffusion model học cách khôi phục dữ liệu từ một trạng thái bị thêm nhiễu dần. Gọi ảnh sạch là $x_0$. Forward process thêm Gaussian noise theo các timestep:

$$
q(x_t\mid x_{t-1})=
\mathcal N(\sqrt{\alpha_t}x_{t-1},
(1-\alpha_t)I),
$$

với $\alpha_t=1-\beta_t$ và noise schedule $\{\beta_t\}_{t=1}^{T}$.

Có thể lấy trực tiếp $x_t$ từ $x_0$:

$$
x_t=\sqrt{\bar\alpha_t}x_0+
\sqrt{1-\bar\alpha_t}\epsilon,
\qquad \epsilon\sim\mathcal N(0,I),
$$

trong đó:

$$
\bar\alpha_t=\prod_{s=1}^{t}\alpha_s.
$$

Neural network học dự đoán noise hoặc một parameterization tương đương từ noisy input và timestep:

$$
\epsilon_\theta(x_t,t).
$$

Với conditional diffusion, mạng còn nhận điều kiện $c$:

$$
\epsilon_\theta(x_t,t,c).
$$

Condition có thể là class label, text prompt được mã hóa thành token embeddings, segmentation map, edge/depth/pose map, ảnh tham chiếu, style/identity embedding, metadata hoặc tín hiệu từ modality khác.

Mục tiêu là sinh mẫu vừa phù hợp với phân phối dữ liệu, vừa phản ánh condition được cung cấp.

### Conditional denoising objective

Với noise prediction, một loss đơn giản:

$$
\mathcal L_{\mathrm{cond}}=
\mathbb E_{x_0,\epsilon,t,c}
\left[
\|\epsilon-
\epsilon_\theta(x_t,t,c)\|_2^2
\right].
$$

Trong đó $x_t$ được tạo từ $x_0$ và $\epsilon$ theo noise schedule. Các biến thể có thể dùng timestep weighting, $v$-prediction hoặc objective khác; nguyên lý CFG vẫn là kết hợp hai dự đoán cùng parameterization.

## 3. Classifier guidance và classifier-free guidance

### Classifier guidance

Classifier guidance dùng một classifier phụ đã học $p_\psi(c\mid x_t)$ để hướng reverse process về condition $c$. Score được điều chỉnh theo gradient log-likelihood của condition:

$$
\tilde s_\theta(x_t,t,c)=
s_\theta(x_t,t)+
\lambda\nabla_{x_t}\log p_\psi(c\mid x_t).
$$

Gradient cho biết hướng thay đổi $x_t$ làm tăng xác suất classifier gán condition $c$. Cách này cần classifier hoạt động trên noisy inputs ở nhiều timestep và có thể nhạy với calibration, adversarial gradients hoặc mismatch giữa classifier và diffusion model.

### Classifier-free guidance

CFG không cần classifier riêng. Một diffusion network được huấn luyện với cả condition thật và condition rỗng (null condition). Khi sampling, chạy mạng ở hai chế độ:

- Unconditional prediction: $\epsilon_u=\epsilon_\theta(x_t,t,\varnothing)$.
- Conditional prediction: $\epsilon_c=\epsilon_\theta(x_t,t,c)$.

Sau đó kết hợp hai kết quả để tăng ảnh hưởng của condition. Vì cùng một network xử lý cả hai chế độ, CFG thường thuận tiện với text-conditioned diffusion và nhiều loại condition khác.

### So sánh

| Tiêu chí | Classifier guidance | Classifier-free guidance |
| --- | --- | --- |
| Mạng phụ | Cần classifier riêng | Không cần classifier riêng |
| Training | Diffusion model và noisy-input classifier | Một diffusion model có condition dropout |
| Sampling | Dùng gradient classifier theo $x_t$ | Chạy conditional và unconditional branches |
| Điều khiển | Gradient của $\log p(c\mid x_t)$ | Hiệu giữa conditional và unconditional predictions |
| Chi phí | Thêm classifier forward/gradient | Thường cần hai prediction branches, có thể batch chung |
| Hạn chế | Phụ thuộc classifier và gradient | Tăng guidance có thể giảm diversity và tạo artifact |

Hai kỹ thuật cùng mục tiêu tăng mức phù hợp condition nhưng không đồng nhất về cách tính gradient hay chi phí.

## 4. Huấn luyện CFG bằng condition dropout

Để mạng dự đoán được cả conditional và unconditional outputs, trong training ta ngẫu nhiên bỏ condition ở một tỷ lệ mẫu. Gọi $p_{\mathrm{drop}}$ là xác suất condition bị thay bằng null condition:

$$
\tilde c=
\begin{cases}
\varnothing,&\text{với xác suất }p_{\mathrm{drop}},\\
c,&\text{với xác suất }1-p_{\mathrm{drop}}.
\end{cases}
$$

Mạng tối ưu cùng một noise prediction objective:

$$
\mathcal L=
\mathbb E
\left[
\|\epsilon-
\epsilon_\theta(x_t,t,\tilde c)\|_2^2
\right].
$$

Các batch có condition bị drop dạy mạng dự đoán theo prior dữ liệu mà không phụ thuộc condition; các batch còn lại dạy mạng sử dụng condition. Từ đó, cùng checkpoint có thể tạo hai predictions ở sampling.

### Chọn null condition

Null condition phụ thuộc modality và kiến trúc:

- **Text:** dùng empty prompt, learned null embedding hoặc một chuỗi token null theo đúng text encoder interface.
- **Class:** dành một class ID riêng cho unconditional/null class.
- **Segmentation/depth/pose:** dùng tensor null hoặc learned embedding; cần xác định representation rỗng có ý nghĩa và không nhầm với một condition hợp lệ.
- **Multimodal:** có thể drop toàn bộ condition hoặc drop từng modality theo policy; cần quyết định rõ model sẽ học unconditional và partially-conditioned modes nào.

Không nên dùng một vector zero tùy tiện nếu zero là một condition hợp lệ hoặc tạo phân phối khác hẳn cách model được huấn luyện.

### Xác suất condition dropout

$p_{\mathrm{drop}}$ điều khiển tần suất model thấy null condition. Nếu quá thấp, unconditional branch có thể học kém; nếu quá cao, số mẫu conditional hữu hiệu giảm và adherence có thể suy yếu. Giá trị phù hợp phụ thuộc dataset, condition encoder, kiến trúc và mục tiêu lấy mẫu.

Nên xem $p_{\mathrm{drop}}$ là hyperparameter cần validation. Không có một xác suất cố định tối ưu cho mọi text-to-image, class-conditional hay multimodal diffusion model.

### Drop condition theo sample

Với batch gồm nhiều examples, mỗi sample có thể được drop condition độc lập. Điều này giúp trong cùng batch có cả conditional và unconditional training cases. Khi condition là token sequence, cần thay đúng phần embedding/mask tương ứng; không làm thay đổi timestep hoặc target noise.

### Condition dropout khác classifier dropout

Condition dropout là thao tác thay condition đầu vào bằng null representation. Nó không phải dropout ngẫu nhiên trên hidden units hoặc attention weights. Các loại dropout khác có thể được dùng đồng thời, nhưng có mục tiêu regularization khác.

## 5. Công thức classifier-free guidance

Với noise prediction, công thức CFG phổ biến:

$$
\boxed{
\epsilon_{\mathrm{cfg}}=
\epsilon_u+w(\epsilon_c-\epsilon_u)
}
$$

trong đó:

- $\epsilon_u$ là unconditional noise prediction.
- $\epsilon_c$ là conditional noise prediction.
- $w$ là guidance scale theo quy ước của công thức này.

Có thể viết tương đương:

$$
\epsilon_{\mathrm{cfg}}=
(1-w)\epsilon_u+w\epsilon_c.
$$

### Ý nghĩa của guidance scale

- $w=0$: chỉ dùng unconditional prediction.
- $w=1$: dùng conditional prediction như model thông thường.
- $0<w<1$: nội suy giữa unconditional và conditional predictions.
- $w>1$: ngoại suy vượt khỏi conditional prediction theo hướng làm tăng khác biệt giữa hai nhánh.

CFG thường được dùng với $w>1$ để tăng adherence. Tuy nhiên, ngoại suy mạnh có thể đưa dự đoán ra khỏi vùng mà mạng học tốt, gây over-saturation, mất chi tiết, artifact hoặc giảm diversity.

### Vì sao gọi là guidance?

Hiệu:

$$
\Delta\epsilon=\epsilon_c-\epsilon_u
$$

biểu diễn phần thay đổi trong noise prediction khi condition được cung cấp. Nhân hiệu này với $w$ rồi cộng vào unconditional prediction sẽ khuếch đại hướng khác biệt liên quan tới condition.

Trong score parameterization, score guided có dạng tương tự:

$$
s_{\mathrm{cfg}}=
s_u+w(s_c-s_u).
$$

Với các quy ước noise/score chuẩn ở cùng timestep, score liên hệ tuyến tính với noise prediction, nên có thể dùng phép kết hợp tương ứng.

### Một ví dụ số

Giả sử một thành phần của hai noise predictions là:

$$
\epsilon_u=0,2,\qquad \epsilon_c=0,6.
$$

Với $w=2$:

$$
\epsilon_{\mathrm{cfg}}=
0,2+2(0,6-0,2)=1,0.
$$

Với $w=3$:

$$
\epsilon_{\mathrm{cfg}}=
0,2+3(0,6-0,2)=1,4.
$$

Giá trị guided vượt qua conditional prediction 0,6. Đây là phép ngoại suy, không phải phép lấy trung bình hai dự đoán.

## 6. Quy ước guidance scale giữa các thư viện

Một nguồn nhầm lẫn phổ biến là tên và định nghĩa guidance scale không giống nhau giữa paper, codebase và giao diện sản phẩm.

### Quy ước A — unconditional làm mốc

Quy ước dùng trong bài:

$$
\epsilon_{\mathrm{cfg}}=
\epsilon_u+w(\epsilon_c-\epsilon_u).
$$

Ở đây $w=1$ tương ứng conditional prediction thuần.

### Quy ước B — conditional làm mốc

Một số implementation viết:

$$
\epsilon_{\mathrm{guided}}=
\epsilon_c+s(\epsilon_c-\epsilon_u).
$$

Hai quy ước tương đương khi:

$$
w=1+s.
$$

Do đó, guidance_scale=3 trong một API có thể không giống guidance_scale=3 trong API khác nếu một bên dùng quy ước A và bên kia dùng quy ước B.

### Quy tắc khi đọc code

Trước khi so sánh guidance scales:

1. Tìm công thức thực tế trong sampler.
2. Xác định unconditional branch và conditional branch nằm ở đâu.
3. Kiểm tra scale nhân hiệu theo hướng nào.
4. Kiểm tra có guidance rescale hoặc clipping sau đó không.
5. Ghi quy ước trong báo cáo và đổi scale về cùng công thức nếu cần.

Không chỉ dựa vào tên tham số hoặc giá trị hiển thị trên UI.

## 7. Áp dụng CFG trong reverse sampling

Trong sampling, diffusion model lặp qua các timestep từ nhiễu gần Gaussian tới ảnh. Ở mỗi timestep $t$, ta cần hai predictions từ cùng trạng thái $x_t$:

$$
\epsilon_u=\epsilon_\theta(x_t,t,\varnothing),
\qquad
\epsilon_c=\epsilon_\theta(x_t,t,c).
$$

Sau đó tính:

$$
\epsilon_{\mathrm{cfg}}=
\epsilon_u+w(\epsilon_c-\epsilon_u)
$$

và đưa $\epsilon_{\mathrm{cfg}}$ vào update rule của sampler để tính trạng thái tiếp theo $x_{t-1}$ hoặc trạng thái ở timestep kế tiếp theo lịch sampler.

### CFG độc lập với loại sampler

CFG là quy tắc kết hợp predictions; sampler là quy tắc chuyển trạng thái. Vì vậy, có thể áp dụng CFG với nhiều sampler:

- DDPM ancestral sampling.
- DDIM deterministic hoặc stochastic sampling.
- Sampler dựa trên probability-flow ODE.
- Sampler dựa trên SDE hoặc solver bậc cao.

Chi tiết update khác nhau, nhưng conditional/unconditional predictions phải được tính tại cùng noisy state, cùng timestep và cùng model parameterization.

### Kết hợp noise prediction hay velocity prediction

Một số model dự đoán $\epsilon$, một số dự đoán $v$ hoặc $x_0$. CFG cần kết hợp hai output trong **cùng một parameterization**:

$$
v_{\mathrm{cfg}}=
v_u+w(v_c-v_u).
$$

Nếu model dự đoán $x_0$, phép kết hợp tương ứng cũng có thể thực hiện trên hai $x_0$ predictions cùng timestep theo sampler convention. Không trộn một unconditional noise prediction với một conditional velocity prediction.

### Batch chung để tiết kiệm chi phí

Hai forward passes có thể được ghép thành một batch lớn gấp đôi:

1. Nhân đôi $x_t$ và timestep theo batch.
2. Ghép null conditions và real conditions theo cùng thứ tự.
3. Chạy model một lần.
4. Tách output thành unconditional và conditional halves.
5. Tính guided prediction.

Cách này giảm overhead kernel/dispatch nhưng vẫn xử lý gần gấp đôi số examples ở mỗi denoising step so với một branch đơn. Memory activation cũng tăng; nếu GPU không đủ bộ nhớ, có thể chạy hai forward passes riêng.

### Pseudocode sampler

~~~python
@torch.no_grad()
def guided_model_prediction(model, x_t, timestep, cond, null_cond, scale):
    # Both branches see the same noisy state and timestep.
    x_pair = torch.cat([x_t, x_t], dim=0)
    t_pair = torch.cat([timestep, timestep], dim=0)
    c_pair = torch.cat([null_cond, cond], dim=0)

    pred_pair = model(x_pair, t_pair, c_pair)
    pred_uncond, pred_cond = pred_pair.chunk(2, dim=0)

    return pred_uncond + scale * (pred_cond - pred_uncond)


@torch.no_grad()
def sample_with_cfg(model, sampler, shape, cond, null_cond, scale, device):
    x = torch.randn(shape, device=device)

    for timestep in sampler.timesteps:
        timestep_batch = torch.full(
            (x.shape[0],), int(timestep), device=device, dtype=torch.long
        )
        model_pred = guided_model_prediction(
            model=model,
            x_t=x,
            timestep=timestep_batch,
            cond=cond,
            null_cond=null_cond,
            scale=scale,
        )
        x = sampler.step(model_pred, timestep, x).prev_sample

    return x
~~~

Đây là pseudocode mô tả luồng điều khiển; API thật phụ thuộc model, scheduler, condition encoder và batching implementation. Một số model nhận text embeddings qua keyword argument riêng; một số scheduler yêu cầu model input được scale trước khi gọi mạng. Cần tuân thủ contract của sampler.

### CFG ở mọi timestep hay một phần timestep?

CFG truyền thống thường áp dụng ở mọi denoising timestep. Một số phương pháp giới hạn guidance ở một số giai đoạn hoặc thay scale theo timestep để giảm over-guidance. Khi thay đổi lịch guidance, cần ghi rõ hàm $w(t)$ và benchmark riêng vì nó thay đổi dynamics của sampler.

## 8. Guidance rescale và kiểm soát over-guidance

Khi scale lớn, guided prediction có thể có standard deviation lớn hơn conditional prediction. Trong một số thiết lập, điều này liên quan tới ảnh quá bão hòa hoặc brightness/contrast bất thường.

### Guidance rescale

Một kỹ thuật rescale điều chỉnh độ lớn guided prediction theo độ lớn conditional prediction. Gọi:

- $\epsilon_{\mathrm{cfg}}$: guided prediction ban đầu.
- $\epsilon_c$: conditional prediction.
- $\operatorname{std}(\cdot)$: standard deviation trên các chiều non-batch của từng sample.

Tạo phiên bản rescaled:

$$
\hat\epsilon_{\mathrm{cfg}}=
\epsilon_{\mathrm{cfg}}
\frac{\operatorname{std}(\epsilon_c)}
{\operatorname{std}(\epsilon_{\mathrm{cfg}})+\varepsilon}.
$$

Sau đó trộn theo hệ số $r\in[0,1]$:

$$
\epsilon_{\mathrm{final}}=
r\hat\epsilon_{\mathrm{cfg}}
+(1-r)\epsilon_{\mathrm{cfg}}.
$$

Với $r=0$, không rescale; $r=1$, dùng hoàn toàn rescaled prediction. Đây là một phép hiệu chỉnh độ lớn, không thay thế việc chọn guidance scale hợp lý.

### Dynamic thresholding

Dynamic thresholding thường được dùng để hạn chế các giá trị $x_0$ prediction quá lớn trong một số pixel-space diffusion models. Có thể tính quantile $s$ của $|x_0|$ theo sample, sau đó:

$$
\tilde x_0=
\frac{\operatorname{clip}(x_0,-s,s)}{s},
\qquad s\ge1.
$$

Nó có thể giảm pixel saturation trong một số thiết lập, nhưng không phải giải pháp phổ quát. Đặc biệt, không áp dụng trực tiếp quy tắc pixel range cho latent diffusion nếu latent không có miền giá trị tương ứng; cần theo đúng latent scaling và decoder design.

### Giảm guidance scale

Nếu ảnh có màu gắt, texture bất thường, chi tiết bị cường điệu hoặc diversity thấp, thử giảm $w$ trước khi thay kiến trúc. Đồng thời kiểm tra:

- Condition encoder và prompt formatting.
- Sampler, timestep schedule và số inference steps.
- Prediction parameterization và model input scaling.
- Guidance rescale hoặc thresholding có phù hợp không.
- Model có được train với null condition đúng cách không.

### Guidance schedule

Có thể dùng scale phụ thuộc timestep:

$$
w_t=w(t).
$$

Ví dụ, dùng guidance thấp ở giai đoạn đầu để giữ khả năng khám phá cấu trúc và tăng guidance ở giai đoạn sau để tinh chỉnh condition, hoặc thiết kế lịch ngược lại tùy sampler/model. Không có lịch phổ quát; cần xác định bằng validation và ghi rõ scale theo timestep.

## 9. Vì sao guidance tạo ra đánh đổi fidelity–diversity?

### Bám condition mạnh hơn

Hiệu giữa conditional và unconditional predictions phản ánh thay đổi khi cung cấp condition. Khuếch đại hiệu đó khiến reverse trajectory ưu tiên vùng mẫu phù hợp hơn với condition. Trong text-to-image, điều này có thể giúp:

- Làm rõ đối tượng được yêu cầu.
- Tăng độ nổi bật của thuộc tính hoặc style prompt.
- Giảm khả năng bỏ qua từ khóa quan trọng.
- Cải thiện alignment giữa condition và nội dung sinh trong một khoảng scale.

### Đa dạng có thể giảm

Khi guidance mạnh, nhiều trajectory có thể bị đẩy về các đặc trưng mà conditional branch ưu tiên nhất. Những cách diễn giải khác của cùng prompt có thể ít xuất hiện hơn. Kết quả là samples có thể đồng nhất hơn về bố cục, màu sắc hoặc hình dạng.

Đa dạng cần được hiểu theo nhiều cấp:

- **Within-prompt diversity:** biến thiên giữa nhiều seed cho cùng một prompt.
- **Across-prompt coverage:** khả năng phản ánh các prompt/condition khác nhau.
- **Mode coverage:** mức độ bao phủ các kiểu dữ liệu thật trong phân phối mục tiêu.
- **Attribute diversity:** biến thiên ở các thuộc tính không bị prompt cố định.

Một model có thể giữ diversity giữa prompt nhưng giảm diversity giữa seed của cùng prompt.

### Fidelity không đồng nghĩa adherence

Fidelity là mức mẫu trông tự nhiên hoặc giống phân phối ảnh thật theo metric/đánh giá được chọn. Adherence là mức mẫu thể hiện đúng condition. Hai khía cạnh có liên quan nhưng không giống nhau:

- Ảnh có thể đẹp, tự nhiên nhưng bỏ qua một chi tiết trong prompt.
- Ảnh có thể thể hiện đúng nhiều từ khóa nhưng bị bão hòa hoặc mất tự nhiên.
- Ảnh có thể vừa đẹp vừa bám prompt ở scale trung bình, nhưng diversity giảm khi scale quá cao.

Do đó, chỉ báo một metric đơn lẻ không đủ để chọn guidance scale.

### Một vùng scale hữu ích

Thường có một vùng scale đem lại cân bằng tốt giữa adherence và image quality. Scale quá thấp có thể under-guided; scale quá cao có thể over-guided. Vị trí vùng này phụ thuộc model checkpoint, prompt distribution, sampler, number of steps, condition type và implementation convention.

Không nên chuyển trực tiếp một scale tối ưu từ model hoặc thư viện này sang model khác mà chưa xác minh công thức.

## 10. Đánh giá prompt adherence, fidelity và diversity

Đánh giá CFG cần tách ba câu hỏi:

1. Ảnh có thể hiện đúng condition không?
2. Ảnh có tự nhiên và gần phân phối dữ liệu mục tiêu không?
3. Nhiều lần lấy mẫu có tạo ra các kết quả khác nhau nhưng vẫn hợp lệ không?

### Prompt adherence

Với text-to-image, có thể dùng:

- Text-image similarity từ một mô hình contrastive như CLIP.
- VQA hoặc text-image evaluation model để kiểm tra đối tượng, thuộc tính, số lượng và quan hệ.
- Class/attribute accuracy nếu condition có nhãn kiểm chứng được.
- Human rating với rubric cụ thể cho từng thành phần prompt.

CLIP similarity là một proxy, không phải thước đo hoàn hảo. Nó có thể bỏ qua số lượng đối tượng, quan hệ không gian, phủ định, chữ trong ảnh hoặc chi tiết nhỏ. Nên bổ sung đánh giá theo prompt components hoặc human review.

### Fidelity và phân phối ảnh

FID và KID thường được dùng để so sánh phân phối feature của ảnh sinh với ảnh thật. Chúng đo một khía cạnh của distribution similarity, không trực tiếp xác nhận prompt adherence. Với conditional generation, nên tính metric theo class/condition hoặc dùng conditional protocol thay vì chỉ một số tổng hợp trên toàn bộ samples.

### Diversity và coverage

Có thể đánh giá diversity bằng:

- Pairwise LPIPS hoặc perceptual distances giữa ảnh sinh từ nhiều seeds cho cùng condition.
- Feature-space distances trong một embedding space được xác định trước.
- Generative precision/recall để tách fidelity và coverage.
- Mode coverage theo class/attribute hoặc các nhóm condition.
- Human preference về mức độ khác biệt giữa các kết quả nhưng vẫn đúng prompt.

Pairwise distance lớn không tự động tốt: ảnh khác nhau vì noise/artifacts không phải diversity hữu ích. Cần kiểm tra các mẫu có vẫn hợp condition và tự nhiên hay không.

### Human evaluation

Thiết kế đánh giá người dùng nên:

1. Hiển thị mẫu theo thứ tự ngẫu nhiên và ẩn guidance scale/model identity.
2. Dùng cùng prompt và seed khi so sánh hai scale.
3. Hỏi riêng adherence, realism và preference/diversity.
4. Có rubric cho object presence, attributes, count, relations và style.
5. Báo số người đánh giá, số lượt, cách tổng hợp và mức đồng thuận.

Không gộp tất cả thành một câu hỏi “ảnh nào tốt hơn” nếu mục tiêu nghiên cứu là hiểu trade-off.

### Metric phải đi kèm protocol

Kết quả FID, CLIP score, LPIPS hoặc human rating phụ thuộc số ảnh sinh và ảnh tham chiếu, feature extractor/model version, resize/crop/color conversion/normalization, prompt set, seed set, sample budget và cách gộp score theo prompt hoặc class. Khi so sánh guidance scales, giữ các yếu tố này cố định.

## 11. Thiết kế thí nghiệm sweep guidance scale

### Bước 1 — Khóa model và sampler

Chọn checkpoint, condition encoder, sampler, timestep schedule, số inference steps, latent resolution và preprocessing. Không thay các yếu tố này trong sweep đầu tiên.

### Bước 2 — Chọn prompt/condition set

Tạo tập condition đại diện cho nhiều dạng:

- Prompt đơn giản, một đối tượng.
- Nhiều đối tượng và số lượng rõ.
- Quan hệ không gian hoặc tương tác.
- Nhiều thuộc tính cùng lúc.
- Style hoặc domain đặc thù.
- Prompt dài, prompt ngắn và prompt mơ hồ.
- Condition hiếm hoặc out-of-domain nếu ứng dụng cần.

Không chọn prompt chỉ vì chúng tạo kết quả đẹp; tập đánh giá phải đại diện cho workload thực tế.

### Bước 3 — Chọn guidance scales

Thử một dải scale đủ rộng để thấy under-guidance, vùng cân bằng và over-guidance. Ví dụ với quy ước $w=0$ là unconditional và $w=1$ là conditional:

$$
w\in\{0,1,2,3,4,5,7\}.
$$

Đây là dải minh họa, không phải khuyến nghị phổ quát. Nếu model đang dùng một convention khác, đổi về cùng công thức trước khi tạo sweep.

### Bước 4 — Dùng paired seeds

Với mỗi prompt, dùng cùng danh sách seeds cho mọi guidance scale. Điều này tạo so sánh paired: thay đổi quan sát được chủ yếu đến từ scale thay vì khác latent initialization.

Nên dùng nhiều seeds cho mỗi prompt và nhiều prompt cho mỗi nhóm. Báo mean, standard deviation hoặc confidence intervals; không chỉ chọn một ảnh đại diện đẹp nhất.

### Bước 5 — Thu metric theo từng chiều

Mỗi cấu hình cần lưu:

- Prompt adherence score và các component checks.
- Fidelity metric như FID/KID hoặc human realism.
- Within-prompt diversity và coverage.
- Tỷ lệ artifact/oversaturation hoặc lỗi condition cụ thể.
- Sampling latency, peak memory và số forward-equivalent evaluations.

Nếu dùng CFG batch đôi, ghi rõ chi phí thực tế và memory; số scheduler steps giống nhau không có nghĩa compute giống model chạy một branch.

### Bước 6 — Vẽ Pareto frontier

Một scale bị dominated nếu tồn tại scale khác có adherence không thấp hơn, fidelity/diversity không thấp hơn và chi phí không cao hơn, đồng thời cải thiện ít nhất một tiêu chí.

Các scale không bị dominated tạo thành Pareto frontier. Chọn scale dựa trên yêu cầu ứng dụng:

- Tạo ảnh theo prompt chính xác: đặt adherence threshold rồi chọn cấu hình đạt fidelity/diversity tốt nhất.
- Tạo ảnh khám phá sáng tạo: đặt realism threshold rồi ưu tiên diversity.
- Tạo ảnh sản xuất theo template: ưu tiên adherence và consistency, nhưng vẫn kiểm tra artifacts.

### Bước 7 — Xác nhận trên holdout conditions

Sau khi chọn scale bằng validation prompts, kiểm tra trên prompt holdout hoặc một tập condition độc lập. Không liên tục điều chỉnh scale dựa trên cùng test prompts rồi báo kết quả đó như test độc lập.

### Bảng ghi kết quả

| Prompt group | Guidance $w$ | Adherence | Fidelity | Diversity | Latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| Simple objects | 1 | Đo trên validation | Đo trên validation | Đo trên validation | Đo thực tế |
| Simple objects | 3 | Đo trên validation | Đo trên validation | Đo trên validation | Đo thực tế |
| Compositional | 1 | Đo trên validation | Đo trên validation | Đo trên validation | Đo thực tế |
| Compositional | 3 | Đo trên validation | Đo trên validation | Đo trên validation | Đo thực tế |

Bảng là mẫu thiết kế protocol; không điền số giả định rồi trình bày như kết quả benchmark.

## 12. Phân tích lỗi theo guidance scale

### Under-guidance

Dấu hiệu:

- Bỏ qua đối tượng hoặc thuộc tính trong prompt.
- Màu sắc/style không nhất quán với condition.
- Sinh nội dung phổ biến trong dữ liệu nhưng ít liên quan prompt cụ thể.
- Hai prompt khác nhau cho kết quả quá giống nhau.

Kiểm tra condition encoder, prompt tokenization, null branch và scale convention trước khi tăng scale.

### Over-guidance

Dấu hiệu:

- Màu sắc quá bão hòa hoặc tương phản gắt.
- Texture bị cường điệu, chi tiết lặp hoặc cạnh bất thường.
- Bố cục cứng nhắc, thiếu biến thể giữa seeds.
- Ảnh bám một vài từ khóa nhưng bỏ qua quan hệ tổng thể.
- Fidelity giảm dù similarity/adherence proxy tăng.

Giảm scale, thử guidance rescale hoặc kiểm tra timestep schedule. Nếu chỉ một số prompt bị lỗi, phân tích theo prompt type thay vì thay scale toàn cục ngay.

### Condition leakage hoặc null branch kém

Nếu unconditional prediction vẫn phản ứng mạnh với condition, có thể null condition không thực sự tách biệt hoặc condition dropout không được áp dụng đúng. Ngược lại, nếu conditional prediction gần như giống unconditional, model có thể chưa học sử dụng condition.

Có thể kiểm tra bằng cách cố định noisy state và timestep rồi so sánh hai predictions trên nhiều samples/conditions. Hiệu gần bằng zero có thể cho thấy condition ít ảnh hưởng ở timestep đó; hiệu quá lớn bất thường có thể báo mismatch hoặc branch instability.

### Sai lệch giữa train và inference

Các lỗi thường gặp:

- Training drop condition theo một cách nhưng inference dùng null embedding khác.
- Text tokenizer hoặc text encoder version khác giữa training và sampling.
- Conditional và unconditional branches dùng timestep/model input scaling không giống nhau.
- Condition batch bị ghép sai thứ tự khi chạy batch đôi.
- Dùng sai convention của guidance scale.

Những lỗi này có thể khiến sweep scale không có ý nghĩa dù code vẫn chạy.

## 13. CFG trong latent diffusion và các loại condition khác

### Latent diffusion

Trong latent diffusion, encoder của một autoencoder biến ảnh thành latent $z_0$. Diffusion process hoạt động trên latent thay vì pixel:

$$
z_t=\sqrt{\bar\alpha_t}z_0+
\sqrt{1-\bar\alpha_t}\epsilon.
$$

CFG được áp dụng lên predictions của denoiser trong latent space. Sau khi sampling kết thúc, decoder chuyển latent về ảnh.

Do latent distribution và scale khác pixel space, pixel-space clipping hoặc dynamic thresholding không thể áp dụng máy móc. Cần dùng đúng latent scaling và sampler implementation.

### Text conditioning

Text encoder tạo token embeddings hoặc pooled embeddings. Null condition có thể là empty prompt embeddings hoặc learned null representation. Với cross-attention, condition ảnh hưởng tới denoiser qua attention layers; CFG khuếch đại khác biệt giữa dự đoán có và không có text context.

Prompt dài hoặc chứa nhiều thành phần có thể không được model xử lý đồng đều. Tăng guidance không sửa được mọi lỗi hiểu prompt; cần đánh giá từng thành phần và có thể cần prompt engineering hoặc model tốt hơn.

### Class conditioning

Với class-conditional model, condition có thể là class embedding. CFG giúp tăng độ rõ của class nhưng có thể làm giảm biến thiên nội lớp. Nên đo class accuracy và diversity trong cùng class.

### Spatial conditioning

Với segmentation, pose hoặc depth maps, unconditional branch cần một null representation có định nghĩa. Nếu zero map là một bản đồ hợp lệ, có thể dùng learned null map hoặc condition mask riêng. Đánh giá thêm spatial alignment, không chỉ realism.

### Multimodal conditions

Khi có text, image reference, audio hoặc metadata, cần định nghĩa rõ CFG được thực hiện bằng cách drop toàn bộ conditions, drop một modality cụ thể hoặc kết hợp các unconditional/partially-conditioned branches. Mỗi lựa chọn tương ứng một conditional distribution khác. Không thể dùng cùng một null branch cho mọi modality mà không xác định semantics.

## 14. Ví dụ PyTorch: condition dropout và CFG sampling

Ví dụ dưới đây là pseudocode gần với PyTorch cho một model dự đoán noise có conditional embedding. Nó giả định model nhận noisy input, timestep và condition embedding; null embedding có cùng shape với condition embedding.

### Training với condition dropout

~~~python
import torch
import torch.nn.functional as F


def diffusion_training_loss(
    model,
    x0,
    cond_embed,
    null_embed,
    noise_scheduler,
    condition_drop_prob=0.1,
):
    batch_size = x0.shape[0]
    device = x0.device

    timesteps = torch.randint(
        0,
        noise_scheduler.num_train_timesteps,
        (batch_size,),
        device=device,
    )
    noise = torch.randn_like(x0)
    x_t = noise_scheduler.add_noise(x0, noise, timesteps)

    drop_mask = (
        torch.rand(batch_size, device=device)
        < condition_drop_prob
    )
    mask_shape = (batch_size,) + (1,) * (cond_embed.ndim - 1)
    mask = drop_mask.view(mask_shape)
    train_cond = torch.where(mask, null_embed, cond_embed)

    noise_pred = model(x_t, timesteps, train_cond)
    return F.mse_loss(noise_pred.float(), noise.float())
~~~

Đoạn code giả định null embedding đã broadcast được tới batch và model dự đoán epsilon. Nếu model dùng token embeddings, attention mask hoặc condition có nhiều tensors, cần thay phép chọn null condition bằng cách phù hợp với interface. Nếu model dự đoán $v$, target loss phải là velocity target tương ứng chứ không dùng noise như ví dụ.

### Sampling với CFG

~~~python
@torch.no_grad()
def cfg_prediction(model, noisy_input, timesteps, cond_embed, null_embed, scale):
    cond_pair = torch.cat([null_embed, cond_embed], dim=0)
    input_pair = torch.cat([noisy_input, noisy_input], dim=0)
    timestep_pair = torch.cat([timesteps, timesteps], dim=0)

    pred_pair = model(input_pair, timestep_pair, cond_pair)
    pred_uncond, pred_cond = pred_pair.chunk(2, dim=0)

    return pred_uncond + scale * (pred_cond - pred_uncond)
~~~

### Tích hợp với scheduler

~~~python
@torch.no_grad()
def generate(
    model,
    scheduler,
    shape,
    cond_embed,
    null_embed,
    guidance_scale,
    num_inference_steps,
    device,
):
    x = torch.randn(shape, device=device)
    scheduler.set_timesteps(num_inference_steps, device=device)

    for t in scheduler.timesteps:
        t_batch = torch.full(
            (x.shape[0],), int(t), device=device, dtype=torch.long
        )
        model_input = scheduler.scale_model_input(x, t)
        prediction = cfg_prediction(
            model,
            model_input,
            t_batch,
            cond_embed,
            null_embed,
            guidance_scale,
        )
        x = scheduler.step(prediction, t, x).prev_sample

    return x
~~~

Pseudocode này giả định scheduler nhận prediction cùng parameterization mà model xuất ra, và condition/null embeddings đã khớp batch. Một số scheduler dùng scalar timestep thay vì vector; một số model cần encoder hidden states, attention masks hoặc additional conditioning arguments. Cần dùng đúng API của thư viện và không gọi scale-model-input nếu scheduler/model contract không yêu cầu.

## 15. Diễn giải CFG dưới góc nhìn score và phân phối

Với score function:

$$
s_u(x_t,t)=\nabla_{x_t}\log p_t(x_t),
$$

$$
s_c(x_t,t)=\nabla_{x_t}\log p_t(x_t\mid c),
$$

theo Bayes:

$$
s_c-s_u=
\nabla_{x_t}\log p_t(c\mid x_t).
$$

Do đó, guided score:

$$
s_{\mathrm{cfg}}=
s_u+w(s_c-s_u)
=s_u+w\nabla_{x_t}\log p_t(c\mid x_t).
$$

Điều này cho thấy CFG khuếch đại hướng làm tăng mức tương thích của noisy sample với condition.

### Phân phối mục tiêu tương ứng

Nếu các score là chính xác, guided score có thể được diễn giải như score của một phân phối tỷ lệ với:

$$
p_t(x_t)\,p_t(c\mid x_t)^w.
$$

Tương đương, bỏ qua hằng số chuẩn hóa:

$$
p_t(x_t)^{1-w}p_t(x_t\mid c)^w.
$$

Khi $w=1$, phân phối trở về conditional distribution. Khi $w>1$, conditional likelihood được nhấn mạnh hơn so với unconditional prior. Đây là cách hiểu lý tưởng; trong thực tế score được xấp xỉ bởi neural network, sampler rời rạc và model có thể không mô tả chính xác phân phối được viết.

### Vì sao tăng adherence có thể làm giảm coverage?

Khi condition likelihood được nhấn mạnh, vùng mẫu có mức phù hợp cao với condition được ưu tiên. Những mode ít nổi bật nhưng vẫn hợp lệ có thể bị lấy mẫu ít hơn. Nếu model hoặc condition encoder đánh giá sai một số đặc điểm, guidance mạnh còn có thể khuếch đại sai lệch đó.

Vì vậy, CFG không thêm thông tin mới vào model; nó thay đổi cách dùng hai predictions đã học để ưu tiên một vùng của phân phối.

### CFG không thay thế condition encoder tốt

Nếu text encoder không biểu diễn đúng quan hệ, số lượng hoặc phủ định trong prompt, CFG chỉ khuếch đại khác biệt mà model đã học từ condition representation đó. Scale cao không bảo đảm sửa được lỗi semantic parsing. Cần phân tích chất lượng condition encoder và dữ liệu huấn luyện khi adherence kém dai dẳng.

## 16. Case study: chọn guidance scale cho text-to-image

Giả sử một nhóm xây dựng hệ thống tạo ảnh minh họa sản phẩm từ prompt tiếng Việt và tiếng Anh. Người dùng có thể yêu cầu đối tượng, màu sắc, số lượng và bối cảnh. Hệ thống cần bám yêu cầu nhưng vẫn tạo được nhiều bố cục khác nhau.

### Mục tiêu sản phẩm

- Có đủ các đối tượng được yêu cầu.
- Thể hiện đúng màu sắc và thuộc tính chính.
- Giữ ảnh tự nhiên, ít artifact.
- Cùng một prompt có thể tạo nhiều phương án hợp lệ.
- Latency phù hợp với trải nghiệm tương tác.

### Thiết kế validation set

Tạo prompt groups:

1. **Single object:** một vật thể và một thuộc tính.
2. **Multiple objects:** nhiều vật thể và số lượng cụ thể.
3. **Spatial relations:** vật thể ở trước/sau, trái/phải hoặc bên trong/bên cạnh.
4. **Style and scene:** phong cách, ánh sáng và môi trường.
5. **Long compositional prompts:** nhiều thuộc tính và quan hệ trong cùng prompt.
6. **Vietnamese prompts:** có từ ghép, dấu thanh, thứ tự từ và cách diễn đạt tự nhiên.

Mỗi prompt được lấy mẫu bằng cùng một tập seeds ở các guidance scales. Sampler, inference steps, resolution, model checkpoint và preprocessing được cố định.

### Thử nghiệm scale

Với quy ước $w=0$ là unconditional và $w=1$ là conditional, nhóm thử $w=1,2,3,4,5,7$. Các giá trị này chỉ là dải khảo sát cho checkpoint cụ thể.

Với mỗi scale, ghi:

- Prompt component adherence: object, count, color, relation, style.
- Realism/fidelity: metric feature-space và human review.
- Within-prompt diversity: LPIPS hoặc perceptual distance giữa seeds.
- Artifact rate: saturation, repeated texture, malformed objects.
- Latency và peak memory.

### Ví dụ bảng kết quả giả định

Các số dưới đây chỉ minh họa một cách trình bày trade-off, không phải kết quả benchmark thực:

| Guidance $w$ | Adherence (0–1) | Realism (0–1) | Diversity (0–1) | Artifact rate |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0,70 | 0,88 | 0,91 | 0,03 |
| 2 | 0,79 | 0,90 | 0,86 | 0,04 |
| 3 | 0,86 | 0,89 | 0,79 | 0,06 |
| 4 | 0,90 | 0,85 | 0,68 | 0,12 |
| 5 | 0,92 | 0,80 | 0,56 | 0,20 |
| 7 | 0,94 | 0,71 | 0,39 | 0,34 |

Giả sử hệ thống yêu cầu adherence ít nhất 0,85, realism ít nhất 0,85 và diversity ít nhất 0,70. Trong bảng minh họa, scale 3 thỏa cả ba ngưỡng; scale 4 tăng adherence nhưng không đạt diversity threshold. Scale 3 là ứng viên theo constraint đã đặt.

### Kiểm tra theo prompt group

Không chỉ chọn scale từ trung bình toàn bộ prompt. Một scale có thể phù hợp single-object prompts nhưng làm hỏng long compositional prompts. Cần báo subgroup metrics và xem lỗi theo object count, relation và ngôn ngữ.

### Xác nhận holdout

Sau khi chọn scale trên validation, chạy một tập prompt holdout do nhóm khác chuẩn bị hoặc thu thập từ traffic mới. Giữ nguyên scale, sampler và protocol. Nếu holdout adherence giảm mạnh, có thể model/condition encoder không tổng quát hóa tốt; tăng guidance không nhất thiết là giải pháp đúng.

## 17. Các lỗi thường gặp

1. **Nhầm guidance scale convention:** hai API cùng ghi scale 3 nhưng dùng hai công thức khác nhau.
2. **Đổi scale và sampler cùng lúc:** không xác định được nguyên nhân làm metric thay đổi.
3. **Ghép sai conditional/unconditional batch order:** output bị tách nhầm branches.
4. **Dùng hai noisy inputs khác nhau:** hiệu predictions không còn chỉ phản ánh khác biệt condition.
5. **Dùng timestep khác nhau cho hai branches:** guidance không còn là phép kết hợp tại cùng trạng thái.
6. **Null condition không khớp training:** unconditional branch inference khác dữ liệu null branch đã học.
7. **Condition dropout quá thấp hoặc quá cao:** một trong hai chế độ có thể học yếu.
8. **Drop nhầm target hoặc timestep:** làm sai objective training.
9. **Dùng zero condition tùy tiện:** zero có thể là condition hợp lệ hoặc khác null representation.
10. **Kết hợp khác parameterization:** trộn epsilon với velocity hoặc x0 prediction.
11. **Tăng scale vô hạn:** adherence proxy có thể tăng trong khi realism/diversity giảm.
12. **Chỉ xem một ảnh đẹp:** không đo được variation giữa seeds và prompt groups.
13. **Chỉ dùng CLIP score:** có thể bỏ sót count, spatial relations, negation hoặc chi tiết nhỏ.
14. **Dùng FID làm prompt metric:** FID không trực tiếp kiểm tra ảnh có khớp từng prompt hay không.
15. **Dùng LPIPS mà không kiểm tra adherence:** khác biệt lớn có thể chỉ là artifacts.
16. **So sánh khác sample budget:** metric phân phối thay đổi theo số lượng mẫu.
17. **Bỏ qua latent diffusion scaling:** áp dụng clipping/thresholding pixel-space trực tiếp lên latent.
18. **Không kiểm tra condition encoder:** guidance không thể khắc phục hoàn toàn condition representation sai.
19. **Không báo inference cost:** CFG thường cần hai branch predictions ở mỗi timestep.
20. **Tune trên test prompts:** kết quả cuối không còn là đánh giá độc lập.

## 18. Bài tập tự luyện

### Bài A — Tính guided prediction

Tại một timestep, unconditional prediction là $\epsilon_u=0,1$ và conditional prediction là $\epsilon_c=0,5$. Tính $\epsilon_{\mathrm{cfg}}$ khi $w=0$, $w=1$ và $w=3$. Trường hợp nào là extrapolation?

### Bài B — Quy đổi convention

Một implementation dùng công thức $\epsilon_c+s(\epsilon_c-\epsilon_u)$. Nếu muốn tương đương với công thức unconditional-anchored có $w=4$, cần chọn $s$ bằng bao nhiêu?

### Bài C — Condition dropout

Một model được train với condition dropout probability 0,05. Nêu rủi ro có thể xảy ra với unconditional branch và đề xuất một thí nghiệm kiểm tra. Vì sao không nên tự động tăng dropout lên mức rất cao?

### Bài D — Fidelity và adherence

Một scale làm CLIP similarity tăng nhưng FID và human realism giảm. Hãy giải thích vì sao điều này không mâu thuẫn và đề xuất cách chọn scale theo yêu cầu sản phẩm.

### Bài E — Diversity

Với cùng một prompt, 16 seeds tạo ra ảnh gần giống nhau khi guidance cao. Đề xuất ít nhất hai metric hoặc kiểm tra để đánh giá diversity và nêu giới hạn của chúng.

### Bài F — Batch đôi

Một batch conditional có 8 samples. Khi ghép unconditional và conditional branches để chạy một forward pass, input batch size của model là bao nhiêu? Output được tách như thế nào?

### Bài G — Null condition cho segmentation

Một segmentation map toàn zero biểu thị “không có vùng foreground” và là condition hợp lệ. Vì sao dùng tensor zero làm null condition có thể gây nhầm lẫn? Đề xuất một cách biểu diễn null riêng.

### Đáp án tự đối chiếu

**A.** Với $w=0$, output là $0,1$; với $w=1$, output là $0,5$; với $w=3$, output là $0,1+3(0,5-0,1)=1,3$. Trường hợp $w=3$ là extrapolation vì kết quả vượt conditional prediction.

**B.** Hai công thức tương đương khi $w=1+s$. Với $w=4$, chọn $s=3$.

**C.** Unconditional examples chỉ chiếm 5% nên unconditional branch có thể học chưa đủ tốt. Có thể đo prediction error trên validation samples với null condition và so sánh conditional/unconditional outputs. Tăng dropout quá cao làm giảm số ví dụ được học với condition thật, có thể làm adherence giảm.

**D.** CLIP similarity phản ánh một proxy về text-image alignment, còn FID/human realism phản ánh khía cạnh phân phối và tự nhiên. Scale cao có thể nhấn mạnh từ khóa nhưng tạo ảnh kém tự nhiên. Chọn theo constraint: đặt adherence tối thiểu, rồi tối ưu realism/diversity trong vùng đạt constraint.

**E.** Có thể tính pairwise LPIPS/perceptual distance giữa samples cùng prompt và generative recall/coverage hoặc kiểm tra nearest-neighbor duplicates. LPIPS lớn không đảm bảo diversity hữu ích nếu khác biệt đến từ artifacts; cần kiểm tra adherence và realism cùng lúc.

**F.** Input batch size là 16. Nếu ghép theo thứ tự [unconditional batch, conditional batch], output được chia thành hai nửa bằng chunk theo batch dimension; nửa đầu là unconditional, nửa sau là conditional.

**G.** Tensor zero đã mang semantics của một segmentation condition hợp lệ, nên model không phân biệt “không cung cấp condition” với “condition rỗng foreground”. Có thể dùng learned null embedding hoặc thêm condition-present mask riêng để phân biệt hai trường hợp.

## 19. Checklist triển khai classifier-free guidance

- [ ] Xác định condition type và semantics của null condition.
- [ ] Huấn luyện model với condition dropout theo sample.
- [ ] Kiểm tra unconditional branch bằng validation samples không condition.
- [ ] Cố định noise/velocity/x0 prediction parameterization.
- [ ] Xác minh conditional và unconditional predictions dùng cùng noisy input và timestep.
- [ ] Kiểm tra thứ tự ghép batch và tách output.
- [ ] Đọc công thức thực tế để xác định guidance scale convention.
- [ ] Tích hợp CFG vào sampler mà không thay đổi scheduler contract.
- [ ] Nếu dùng guidance rescale, ghi hệ số và cách tính standard deviation.
- [ ] Không áp dụng pixel-space thresholding trực tiếp lên latent nếu không phù hợp.
- [ ] Sweep guidance scales trên validation prompts và paired seeds.
- [ ] Đo adherence, fidelity, diversity, artifacts và latency riêng.
- [ ] Phân tích theo prompt groups, condition classes hoặc modality.
- [ ] Kiểm tra human evaluation khi metric tự động chưa đủ.
- [ ] Chọn scale theo Pareto frontier và product constraints.
- [ ] Xác nhận trên holdout conditions sau khi khóa lựa chọn.
- [ ] Báo model checkpoint, sampler, inference steps, scale convention và sample budget.
- [ ] Lưu seeds, prompts, metrics, implementation version và generated samples.

**Kết luận:** Classifier-free guidance dùng một diffusion model đã được huấn luyện với condition dropout để tạo conditional và unconditional predictions, rồi khuếch đại hiệu giữa hai predictions trong reverse sampling. Guidance scale cao thường làm mẫu bám condition mạnh hơn nhưng có thể làm giảm fidelity, diversity và độ tự nhiên. Vì thế, CFG cần được đánh giá bằng một protocol tách riêng adherence, image quality, coverage, diversity và chi phí. Trong **AI_DEEP_LEARNING**, lựa chọn guidance scale phải dựa trên validation conditions, paired seeds, sampler convention rõ ràng và yêu cầu ứng dụng, thay vì tối đa hóa một similarity score đơn lẻ.
