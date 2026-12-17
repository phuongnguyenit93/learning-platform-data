# Thiết kế phân phối hành động liên tục với giới hạn đầu ra và tính log probability nhất quán sau phép biến đổi

Trong deep reinforcement learning (DRL), policy liên tục thường dự đoán một phân phối xác suất trên vector hành động, sau đó lấy mẫu để tương tác với môi trường. Nhưng nhiều môi trường chỉ chấp nhận hành động trong một khoảng hữu hạn, chẳng hạn lực điều khiển trong \([-1,1]\), góc lái trong \([-0.5,0.5]\) radian hoặc tốc độ motor trong \([0,10]\). Vì vậy, policy cần vừa tạo hành động hợp lệ vừa tính đúng log probability của chính hành động đã gửi tới môi trường.

Một cách phổ biến là lấy mẫu latent action từ Gaussian, áp dụng hàm \(\tanh\) để đưa từng chiều về \((-1,1)\), rồi affine-scale sang giới hạn thực tế. Phép biến đổi này làm thay đổi mật độ xác suất. Nếu chỉ lấy Gaussian log probability của mẫu trước \(\tanh\), hoặc clip hành động sau khi lấy mẫu nhưng vẫn giữ log probability cũ, thuật toán sẽ dùng xác suất của một biến ngẫu nhiên khác với hành động thực tế.

Bài học tập trung vào change of variables, Jacobian determinant, xử lý giới hạn bất đối xứng, numerical stability và cách dùng log probability nhất quán trong PPO, SAC cùng các policy gradient methods. Ngoài tanh-squashed Gaussian, bài cũng so sánh truncated Gaussian, Beta policy và clipping để làm rõ trade-off khi thiết kế policy bounded.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài thuộc chương **Học tăng cường sâu**, trình bày cách thiết kế phân phối hành động liên tục có giới hạn đầu ra và tính log probability nhất quán sau phép biến đổi.

Sau bài học, người học có thể:

- Giải thích vì sao Gaussian policy không tự bảo đảm action nằm trong giới hạn môi trường.
- Phân biệt latent action, normalized action và environment action.
- Suy ra log density sau phép biến đổi bằng change-of-variables.
- Tính Jacobian của tanh và affine scaling theo từng chiều.
- Viết công thức log probability ổn định về số học.
- Nhận diện sai lệch khi clip action nhưng giữ log probability trước clip.
- Dùng cùng quy ước action/log probability trong PPO và SAC.
- So sánh tanh Gaussian, truncated Gaussian và Beta distributions.
- Triển khai bounded continuous policy bằng PyTorch.
- Thiết kế unit tests và thí nghiệm để xác nhận bounds, density và gradient.

## 1. Bài toán hành động liên tục có giới hạn

### 1.1. Continuous action space

Trong Markov decision process (MDP), policy \(\pi_\theta(a\mid s)\) ánh xạ state \(s\) thành phân phối trên action \(a\). Với action liên tục, \(a\) thường là vector:

\[
a=(a_1,\ldots,a_d)\in\mathbb R^d.
\]

Ví dụ robot có thể điều khiển lực ở ba trục, còn hệ thống giao dịch mô phỏng có thể chọn nhiều tỷ lệ phân bổ liên tục. Policy stochastic cần mô tả xác suất/density của vector hành động để lấy mẫu và tối ưu objective.

### 1.2. Giới hạn từ môi trường

Nhiều action spaces là hộp giới hạn:

\[
\mathcal A=
\{a\in\mathbb R^d:
\ell_i\leq a_i\leq h_i,\;i=1,\ldots,d\}.
\]

Trong đó \(\ell_i\) và \(h_i\) là lower/upper bounds của chiều \(i\). Các chiều có thể có scale và center khác nhau. Ví dụ:

| Chiều | Lower bound | Upper bound | Ý nghĩa |
| --- | ---: | ---: | --- |
| Motor 1 | -1.0 | 1.0 | Công suất chuẩn hóa |
| Góc lái | -0.6 | 0.6 | Radian |
| Kẹp robot | 0.0 | 0.08 | Mét |
| Tốc độ băng tải | 0.0 | 2.5 | Mét/giây |

Giới hạn phải lấy từ action space/interface thực tế và dùng đúng đơn vị. Không giả định mọi dimension đều có bounds đối xứng quanh 0.

### 1.3. Vì sao Gaussian trực tiếp chưa đủ?

Gaussian policy:

\[
u\sim\mathcal N(\mu_\theta(s),\Sigma_\theta(s))
\]

có support trên toàn bộ \(\mathbb R^d\). Vì vậy, luôn có xác suất dương lấy được giá trị ngoài \([\ell_i,h_i]\). Nếu gửi thẳng mẫu đó tới môi trường, môi trường có thể từ chối hoặc xử lý theo quy tắc riêng.

### 1.4. Ba cách xử lý thường gặp

1. **Squashing transform:** biến latent Gaussian qua \(\tanh\), rồi scale vào bounds. Đây là cách phổ biến trong stochastic continuous policies.
2. **Truncated distribution:** lấy mẫu Gaussian đã điều kiện hóa để chỉ nằm trong bounds.
3. **Bounded base distribution:** dùng Beta hoặc một phân phối có support hữu hạn, rồi affine-scale.

Một lựa chọn khác là clip Gaussian sample. Cách này dễ triển khai nhưng làm phân phối thực tế có khối xác suất tại biên; log density và gradient không còn là Gaussian density ban đầu.

### 1.5. Phân biệt ba không gian hành động

Để tránh nhầm lẫn, dùng ba ký hiệu:

- \(u\): latent/pre-squash action, thường thuộc \(\mathbb R^d\).
- \(v\): normalized bounded action, thuộc \((-1,1)^d\).
- \(a\): action thực gửi tới environment, thuộc \(\prod_i[\ell_i,h_i]\).

Policy có thể được định nghĩa trên \(u\), nhưng môi trường nhận \(a\). Log probability cần được xác định rõ là density theo biến nào. Trong bài này, khi nói **environment-action log probability**, ta tính density của \(a\) theo đơn vị hành động thực tế.

### 1.6. Luồng xử lý

~~~mermaid
flowchart TD
    S["State s"] --> P["Policy network"]
    P --> M["Gaussian parameters mu, log_std"]
    M --> N["Sample latent u"]
    N --> T["Tanh: v = tanh(u)"]
    T --> A["Affine scale: a = bias + scale * v"]
    N --> LP["Gaussian log density"]
    T --> J1["Tanh log-Jacobian"]
    A --> J2["Affine log-Jacobian"]
    LP --> C["Change-of-variables log probability"]
    J1 --> C
    J2 --> C
    A --> E["Environment"]
    C --> R["PPO / SAC objective"]
~~~

Log probability ở cuối phải tương ứng chính xác với biến \(a\) mà environment nhận, hoặc phải dùng một quy ước normalized-action density nhất quán xuyên suốt thuật toán.

## 2. Gaussian policy cơ sở

### 2.1. Diagonal Gaussian

Một policy thường dùng dự đoán mean và log standard deviation theo state:

\[
\mu_\theta(s)\in\mathbb R^d,\qquad
\log\sigma_\theta(s)\in\mathbb R^d.
\]

Đặt \(\sigma_i=\exp(\log\sigma_i)>0\). Nếu giả định các chiều độc lập có điều kiện theo state:

\[
\pi_U(u\mid s)=
\prod_{i=1}^{d}
\mathcal N(u_i;\mu_i(s),\sigma_i^2(s)).
\]

Diagonal covariance giảm số tham số và đơn giản hóa sampling/log density. Nó không mô hình hóa tương quan giữa các action dimensions.

### 2.2. Gaussian log probability

Với một chiều:

\[
\log\mathcal N(u_i;\mu_i,\sigma_i^2)
=-\frac12\left[
\frac{(u_i-\mu_i)^2}{\sigma_i^2}
+2\log\sigma_i+\log(2\pi)
\right].
\]

Với diagonal Gaussian nhiều chiều, cộng log density theo action dimensions:

\[
\log\pi_U(u\mid s)=
\sum_{i=1}^{d}
\log\mathcal N(u_i;\mu_i(s),\sigma_i^2(s)).
\]

Đầu ra log probability thường có shape `[batch]` hoặc `[batch, 1]`; phải thống nhất shape khi kết hợp với reward, advantage hoặc Q-value.

### 2.3. Reparameterization trick

Lấy \(\epsilon\sim\mathcal N(0,I)\), rồi:

\[
u=\mu_\theta(s)+\sigma_\theta(s)\odot\epsilon.
\]

Việc biểu diễn mẫu theo noise độc lập cho phép gradient truyền qua \(\mu,\sigma\) trong pathwise-gradient methods như SAC. Phương thức `rsample()` của PyTorch Normal thực hiện dạng sampling có thể reparameterize.

### 2.4. Vì sao dự đoán log standard deviation?

Mạng thường dự đoán \(\log\sigma\) vì standard deviation phải dương:

\[
\sigma=\exp(\log\sigma).
\]

Trong code, có thể clamp log standard deviation vào khoảng hữu hạn để tránh variance quá nhỏ hoặc quá lớn. Khoảng clamp là hyperparameter phụ thuộc bài toán; không có một cặp giới hạn phù hợp cho mọi environment.

### 2.5. State-dependent và state-independent variance

Có thể:

- Dự đoán \(\mu(s)\) và \(\log\sigma(s)\) từ network.
- Dự đoán \(\mu(s)\), còn \(\log\sigma\) là vector tham số học độc lập với state.

State-dependent variance linh hoạt hơn nhưng có thể dao động hoặc collapse. State-independent variance đơn giản hơn và thường là baseline hữu ích.

### 2.6. Gaussian entropy

Entropy của diagonal Gaussian:

\[
H(U\mid s)=
\sum_i\left[
\log\sigma_i+\frac12\log(2\pi e)
\right].
\]

Đây là entropy trong latent space \(u\). Sau squashing và scaling, entropy của environment action thay đổi theo Jacobian; không được mặc định Gaussian entropy bằng entropy của action bounded.

## 3. Tanh-squashed Gaussian policy

### 3.1. Squashing transform

Lấy latent sample \(u\) từ Gaussian rồi biến đổi từng chiều:

\[
v_i=\tanh(u_i).
\]

Vì \(\tanh:\mathbb R\rightarrow(-1,1)\), vector \(v\) nằm trong \((-1,1)^d\). Sau đó scale sang action bounds thực tế.

### 3.2. Affine scaling sang bounds

Định nghĩa scale và bias theo từng chiều:

\[
c_i=\frac{h_i-\ell_i}{2},\qquad
b_i=\frac{h_i+\ell_i}{2}.
\]

Environment action:

\[
a_i=b_i+c_i v_i
=\frac{h_i+\ell_i}{2}
+\frac{h_i-\ell_i}{2}\tanh(u_i).
\]

Viết dạng vector:

\[
a=b+c\odot\tanh(u).
\]

Với \(h_i>\ell_i\), phép biến đổi ánh xạ \(\mathbb R^d\) vào phần trong của action box. Trong số học floating-point, \(\tanh(u)\) có thể làm tròn thành đúng \(\pm1\) khi \(|u|\) rất lớn; khi đó action có thể bằng bounds do saturation.

### 3.3. Bounds bất đối xứng

Ví dụ action dimension có \(\ell=-2\), \(h=6\):

\[
c=\frac{6-(-2)}2=4,\qquad
b=\frac{6+(-2)}2=2.
\]

Nếu \(u=0\), \(\tanh(0)=0\), nên action là \(a=2\), đúng center của khoảng. Nếu chỉ dùng \(2\tanh(u)\), action sẽ nằm trong \([-2,2]\), không đúng environment bounds.

### 3.4. Vì sao không chỉ clamp mean?

Clamp mean vào bounds không giới hạn các samples từ Gaussian; variance vẫn có thể tạo action vượt giới hạn. Clamp sample sau khi lấy mẫu lại làm thay đổi distribution và tạo xác suất tập trung ở biên. Squashing transform giới hạn mọi sample ngay trong policy mapping và cho phép tính density qua Jacobian.

### 3.5. Inverse transform

Trong lý thuyết, nếu \(v\in(-1,1)\):

\[
u=\operatorname{atanh}(v)
=\frac12\log\frac{1+v}{1-v}.
\]

Nếu biết environment action \(a\), normalized action:

\[
v_i=\frac{a_i-b_i}{c_i},
\qquad
u_i=\operatorname{atanh}(v_i).
\]

Trong rollout PPO, nên lưu pre-squash \(u\) cùng action và old log probability để tránh phải invert một action đã bị làm tròn sát biên. Nếu buộc phải tính từ action có sẵn, clamp \(v\) vào khoảng mở gần \((-1,1)\) trước atanh; thao tác này tạo sai số nhỏ và không thể khôi phục chính xác latent sample đã saturation.

### 3.6. Sampling deterministic và stochastic

Stochastic action dùng \(u=\mu+\sigma\odot\epsilon\). Deterministic evaluation thường lấy:

\[
a_{\mathrm{det}}=b+c\odot\tanh(\mu).
\]

Không nên lấy \(\tanh(\mathbb E[U])\) rồi gọi đó là kỳ vọng chính xác của bounded action: nói chung \(\mathbb E[\tanh(U)]\ne\tanh(\mathbb E[U])\). Đây chỉ là một lựa chọn deterministic action phổ biến, không phải mean chính xác của transformed distribution.

## 4. Change of variables và Jacobian determinant

### 4.1. Công thức mật độ sau phép biến đổi

Với biến ngẫu nhiên liên tục \(U\) có density \(p_U(u)\), và phép biến đổi khả nghịch \(A=g(U)\), density mới là:

\[
p_A(a)=p_U(g^{-1}(a))
\left|\det J_{g^{-1}}(a)\right|.
\]

Tương đương:

\[
\log p_A(a)=
\log p_U(u)-\log|\det J_g(u)|,
\qquad a=g(u).
\]

Jacobian determinant đo hệ số thay đổi thể tích cục bộ. Nếu transform co một vùng latent space lại thành vùng action nhỏ hơn, density theo action coordinates tăng tương ứng.

### 4.2. Jacobian của tanh

Vì:

\[
\frac{d}{du_i}\tanh(u_i)
=1-\tanh^2(u_i),
\]

Jacobian của phép biến đổi \(v=\tanh(u)\) là ma trận diagonal:

\[
J_{\tanh}(u)=
\operatorname{diag}
\left(1-\tanh^2(u_1),\ldots,
1-\tanh^2(u_d)\right).
\]

Do đó:

\[
\left|\det J_{\tanh}(u)\right|
=\prod_{i=1}^{d}(1-\tanh^2(u_i)).
\]

Log absolute determinant:

\[
\log|\det J_{\tanh}(u)|
=\sum_i\log(1-\tanh^2(u_i)).
\]

### 4.3. Jacobian của affine scaling

Với \(a=b+c\odot v\):

\[
J_{\mathrm{scale}}=
\operatorname{diag}(c_1,\ldots,c_d),
\qquad
|\det J_{\mathrm{scale}}|=\prod_i c_i.
\]

Vì \(c_i=(h_i-\ell_i)/2>0\):

\[
\log|\det J_{\mathrm{scale}}|
=\sum_i\log c_i.
\]

### 4.4. Jacobian của toàn phép biến đổi

Phép biến đổi tổng hợp:

\[
g(u)=b+c\odot\tanh(u).
\]

Jacobian:

\[
J_g(u)=
\operatorname{diag}
\left(c_i(1-\tanh^2(u_i))\right)_{i=1}^{d}.
\]

Và:

\[
\log|\det J_g(u)|
=\sum_i\left[
\log c_i+\log(1-\tanh^2(u_i))
\right].
\]

### 4.5. Environment-action log probability

Thay vào change-of-variables:

\[
\boxed{
\log\pi_A(a\mid s)=
\log\pi_U(u\mid s)
-\sum_i\log c_i
-\sum_i\log(1-\tanh^2(u_i))
}
\]

với \(a=b+c\odot\tanh(u)\). Đây là log density theo tọa độ action thực tế. Dấu trừ xuất hiện vì Jacobian của forward transform nằm ở mẫu số của density mới.

### 4.6. Trường hợp chỉ dùng normalized action

Nếu thuật toán định nghĩa action variable là \(v\in(-1,1)^d\), ta chỉ trừ tanh Jacobian:

\[
\log\pi_V(v\mid s)=
\log\pi_U(u\mid s)
-\sum_i\log(1-\tanh^2(u_i)).
\]

Khi environment action được tạo bằng \(a=b+c\odot v\), density theo \(a\) còn phải trừ \(\sum_i\log c_i\). Cả hai quy ước đều dùng được nếu nhất quán trong policy, replay/rollout data, entropy target và objective.

### 4.7. Ví dụ một chiều

Giả sử \(u=0.5\), bounds \([-2,2]\), nên \(b=0,c=2\). Khi đó:

\[
v=\tanh(0.5)\approx0.4621,\qquad
a\approx0.9242.
\]

Jacobian:

\[
\frac{da}{du}
=2(1-\tanh^2(0.5))
\approx1.5729.
\]

Do đó:

\[
\log p_A(a)=\log p_U(0.5)-\log(1.5729).
\]

Density theo environment action nhỏ hơn latent density tại điểm này vì forward transform có hệ số co giãn lớn hơn 1.

### 4.8. Log probability của vector action

Với diagonal Gaussian và transform theo từng dimension độc lập, log density của vector là tổng các thành phần:

\[
\log\pi_A(a\mid s)=
\sum_{i=1}^{d}\left[
\log\mathcal N(u_i;\mu_i,\sigma_i^2)
-\log c_i
-\log(1-\tanh^2(u_i))
\right].
\]

Không lấy mean theo action dimension nếu thuật toán mong đợi joint log probability. Nếu lấy mean, objective sẽ bị scale khác và entropy/temperature hyperparameters không còn cùng ý nghĩa.

## 5. Numerical stability của tanh correction

### 5.1. Vấn đề saturation

Khi \(|u|\) lớn, \(\tanh(u)\) tiến sát \(\pm1\), nên \(1-\tanh^2(u)\) tiến về 0. Tính trực tiếp:

\[
\log(1-\tanh^2(u))
\]

có thể tạo `log(0)`, trả về \(-\infty\), hoặc mất độ chính xác do phép trừ hai số gần nhau.

### 5.2. Công thức ổn định

Có thể dùng đồng nhất thức:

\[
\boxed{
\log(1-\tanh^2(u))
=2\left(\log 2-u-\operatorname{softplus}(-2u)\right)
}
\]

Trong đó \(\operatorname{softplus}(x)=\log(1+\exp(x))\). Công thức này tránh lấy log của một số rất nhỏ được tính bằng \(1-\tanh^2(u)\).

### 5.3. Dạng tổng log determinant

Log Jacobian toàn phép biến đổi:

\[
\log|\det J_g(u)|
=\sum_i\left[
\log c_i+
2(\log2-u_i-\operatorname{softplus}(-2u_i))
\right].
\]

Và:

\[
\log\pi_A(a\mid s)=
\log\pi_U(u\mid s)-\log|\det J_g(u)|.
\]

### 5.4. Không thay bằng epsilon tùy tiện

Một implementation thường thấy là:

\[
\log(1-\tanh^2(u)+\epsilon).
\]

Epsilon tránh `log(0)`, nhưng thay đổi density, đặc biệt ở vùng saturation. Nó có thể là một biện pháp xấp xỉ khi cần, song công thức softplus ổn định thường tốt hơn. Nếu dùng epsilon, phải ghi rõ giá trị và kiểm tra sensitivity.

### 5.5. Log standard deviation bounds

Nếu \(\log\sigma\) quá nhỏ, Gaussian gần deterministic và gradient log density có thể rất lớn; nếu quá lớn, latent samples dễ saturation sau tanh. Clamp hoặc parameterize log standard deviation trong khoảng hữu hạn, theo dõi entropy và fraction action gần bounds. Clamp không thay thế việc kiểm tra policy collapse.

### 5.6. Floating-point precision

FP16 có dynamic range và độ chính xác thấp hơn FP32. Các phép tính Gaussian log density, log standard deviation và log-Jacobian nên được kiểm tra trong dtype thực tế. Có thể tính các correction nhạy số học ở FP32 dù backbone chạy mixed precision.

### 5.7. Shape và broadcasting

Với batch size \(B\), action dimension \(d\):

- \(\mu,\log\sigma,u\): `[B, d]`.
- `action_scale`, `action_bias`: `[d]` để broadcast.
- Per-dimension log density/Jacobian: `[B, d]`.
- Joint log probability: `[B, 1]` hoặc `[B]`.

Không cộng một scalar correction cho toàn batch nếu scale khác nhau theo action dimension; phải cộng log scale theo từng chiều rồi reduce theo action dimensions.

## 6. Các lỗi phổ biến khi giới hạn action

### 6.1. Clip action nhưng giữ Gaussian log probability

Một cách làm sai thường gặp:

1. Lấy \(u\sim\mathcal N(\mu,\sigma^2)\).
2. Clip \(a=\operatorname{clip}(u,\ell,h)\).
3. Lưu \(\log\mathcal N(u;\mu,\sigma^2)\) như log probability của \(a\).

Sau clipping, nhiều giá trị latent khác nhau cùng ánh xạ về đúng bound. Phân phối của action có continuous density bên trong khoảng và có point mass tại hai biên. Nó không còn là Gaussian, cũng không thể mô tả chỉ bằng Gaussian log density của mẫu trước clip.

### 6.2. Tanh action nhưng bỏ Jacobian correction

Nếu action được tạo từ \(a=\tanh(u)\) nhưng log probability vẫn là \(\log p_U(u)\), ta đang dùng latent density thay cho action density. Với policy-gradient ratio, correction có thể triệt tiêu trong một số trường hợp nếu transform cố định và hai log probabilities được tính tại cùng latent sample; tuy nhiên entropy, SAC objective, density reporting và mọi trường hợp dùng action-coordinate density vẫn sai nếu bỏ correction. Nên định nghĩa một quy ước duy nhất và dùng nhất quán.

### 6.3. Quên affine scale correction

Chỉ trừ tanh Jacobian cho normalized action \(v\) nhưng lại gọi kết quả đó là log density của environment action \(a=b+c\odot v\) là không đúng. Density theo \(a\) cần trừ thêm \(\sum_i\log c_i\). Nếu bounds cố định, phần này là hằng số theo policy parameters nhưng vẫn ảnh hưởng entropy theo đơn vị vật lý và các objective có entropy target.

### 6.4. Dùng sai dấu Jacobian

Công thức đúng:

\[
\log p_A(a)=\log p_U(u)-\log|\det J_g(u)|.
\]

Nếu cộng thay vì trừ, density sẽ biến đổi theo hướng ngược. Đây là lỗi dễ phát hiện bằng cách so sánh numerical density với change-of-variables trong một ví dụ một chiều.

### 6.5. Tính log probability từ action đã clip

Nếu action bị clip bởi wrapper/environment sau khi policy phát ra, rollout có thể lưu action khác với action mà policy thực sự sample. Với PPO, old log probability và action lưu trong buffer không còn tương ứng. Cần xác định clipping ở đâu; tốt nhất policy transform trực tiếp vào bounds, và wrapper không thay đổi action ngoài sai số làm tròn.

### 6.6. Dùng bounds khác giữa train và deployment

Nếu training dùng normalized action nhưng deployment dùng scale/bias khác, hành động vật lý thay đổi. Lưu bounds, units và mapping trong checkpoint/config. Không hard-code bounds rời rạc ở nhiều vị trí.

### 6.7. Action dimension cố định

Nếu một chiều có \(h_i=\ell_i\), thì \(c_i=0\) và \(\log c_i\) không xác định. Chiều đó không phải biến ngẫu nhiên cần policy điều khiển; loại khỏi distribution head và gán hằng số theo environment. Mỗi dimension còn lại phải thỏa \(h_i>\ell_i\).

### 6.8. Bounds vô hạn hoặc một phía

Tanh-affine mapping phù hợp với bounds hữu hạn ở cả hai phía. Với dimension không bị giới hạn hoặc chỉ có lower/upper bound, cần chọn transform khác (ví dụ softplus cho biến dương) hoặc phân phối phù hợp. Không đưa \(\pm\infty\) vào affine scale.

### 6.9. Clip để chống numerical overflow

Clip latent \(u\) trước tanh làm thay đổi policy distribution và có thể tạo saturation/gradient behavior khác. Ưu tiên stable log-Jacobian, log_std bounds hợp lý và kiểm tra NaN/Inf. Nếu buộc phải clip latent để bảo vệ hệ thống, phải xem đó là một phần policy mapping và xử lý density tương ứng.

## 7. Ảnh hưởng đến policy-gradient algorithms

### 7.1. Policy gradient

Policy-gradient methods dùng log probability của action đã thực hiện:

\[
\nabla_\theta J(\theta)
\approx
\mathbb E\left[
\nabla_\theta\log\pi_\theta(a_t\mid s_t)
\hat A_t
\right].
\]

Nếu action được biến đổi từ latent sample, log probability cần mô tả đúng policy trên action mà environment nhận hoặc một biến normalized đã được định nghĩa rõ. Dùng nhầm density có thể làm sai entropy term và các thành phần phụ thuộc absolute log probability.

### 7.2. PPO likelihood ratio

PPO dùng:

\[
r_t(\theta)=
\frac{\pi_\theta(a_t\mid s_t)}
{\pi_{\theta_{\mathrm{old}}}(a_t\mid s_t)}
=\exp\left(
\log\pi_\theta(a_t\mid s_t)
-\log\pi_{\theta_{\mathrm{old}}}(a_t\mid s_t)
\right).
\]

Với transform \(g\) cố định, khả nghịch và giống nhau ở old/new policies, log-Jacobian tại cùng action/latent sample là như nhau và triệt tiêu trong log ratio. Tuy nhiên, khi recompute log probability, phải đánh giá old và new Gaussian densities tại cùng pre-squash latent \(u_t\), với cùng transform/bounds. Lưu \(u_t\) giúp việc này chính xác và tránh inverse tanh từ action bị saturation.

### 7.3. PPO rollout storage

Một rollout buffer hữu ích có thể lưu:

- State \(s_t\).
- Environment action \(a_t\).
- Pre-squash latent \(u_t\).
- Old log probability theo một quy ước cố định.
- Reward, value, done và advantage.

Nếu implementation lưu normalized action thay environment action, phải ghi rõ và đảm bảo action gửi environment được tái tạo bằng cùng affine mapping. Không lưu action đã bị wrapper clip rồi tính lại likelihood như thể policy đã sample trực tiếp nó.

### 7.4. PPO entropy bonus

PPO có thể thêm entropy bonus:

\[
\mathcal L_{\mathrm{PPO}}=
-\mathcal L_{\mathrm{clip}}
-\beta H(\pi_\theta(\cdot\mid s)).
\]

Entropy của transformed distribution không bằng entropy Gaussian latent. Có thể ước lượng Monte Carlo:

\[
H(A\mid s)=
-\mathbb E_{a\sim\pi_A}[
\log\pi_A(a\mid s)].
\]

Nếu entropy được tính trong normalized action space thay vì physical action space, phải giữ cùng convention giữa training runs và target entropy.

### 7.5. SAC objective

Soft Actor-Critic (SAC) tối ưu reward kết hợp entropy:

\[
J_\pi=
\mathbb E_{s\sim\mathcal D,\;a\sim\pi_\theta}
\left[
\alpha\log\pi_\theta(a\mid s)
-Q_\phi(s,a)
\right].
\]

SAC cần log probability đã hiệu chỉnh của squashed action vì nó đi trực tiếp vào entropy/temperature term. Bỏ tanh correction sẽ làm policy entropy estimate sai, nhất là khi action gần bounds.

### 7.6. SAC target entropy và action units

Trong thực hành, nhiều implementation dùng normalized action \(v\in(-1,1)^d\) làm biến policy và gửi \(a=b+c\odot v\) tới environment. Khi đó log probability/target entropy thường được định nghĩa trong normalized coordinates. Nếu thay sang physical-action density, log probability dịch thêm hằng số \(-\sum_i\log c_i\); entropy dịch tương ứng \(+\sum_i\log c_i\). Temperature tuning có thể thay đổi theo quy ước. Không trộn target entropy theo normalized space với log probability theo physical units.

### 7.7. Deterministic policy gradients

DDPG/TD3 thường dùng deterministic actor:

\[
a(s)=b+c\odot\tanh(\mu_\theta(s)).
\]

Actor không cần log probability nếu thuật toán không dùng stochastic policy density. Tuy nhiên, action mapping vẫn phải đảm bảo bounds và đúng scale. Exploration noise nếu cộng sau tanh có thể đẩy action ra ngoài bounds; noise nên được thêm/clip theo một policy exploration được xác định rõ. Noise ngoài transform không tự có density correction của tanh policy.

### 7.8. Entropy trong transformed distributions

Với \(A=g(U)\) là transform khả nghịch:

\[
H(A)=H(U)+
\mathbb E_U[\log|\det J_g(U)|].
\]

Tanh có Jacobian nhỏ gần biên, nên entropy action có thể thấp hơn latent entropy; affine scaling đóng góp hằng số \(\sum_i\log c_i\). Đây là lý do Gaussian entropy không thể thay trực tiếp cho squashed-policy entropy trong mọi objective.

### 7.9. Khi transform phụ thuộc tham số

Nếu bounds hoặc transform \(g_\theta\) phụ thuộc policy parameters, Jacobian không còn là hằng số theo \(\theta\); gradient của log determinant cũng cần được tính. Trong các environment có bounds cố định, \(b,c\) thường là constants và chỉ tanh Jacobian phụ thuộc latent sample.

## 8. Các phân phối bounded thay thế

### 8.1. Truncated Gaussian

Truncated Gaussian lấy Gaussian có điều kiện nằm trong \([\ell,h]\). Một chiều:

\[
p(a)=
\frac{\mathcal N(a;\mu,\sigma^2)}
{\Phi((h-\mu)/\sigma)-\Phi((\ell-\mu)/\sigma)}
\mathbb 1[\ell\leq a\leq h],
\]

với \(\Phi\) là standard normal CDF. Log density phải trừ log normalization constant:

\[
\log p(a)=
\log\mathcal N(a;\mu,\sigma^2)
-\log Z(\mu,\sigma)
\]

trong đó \(Z=\Phi((h-\mu)/\sigma)-\Phi((\ell-\mu)/\sigma)\).

Ưu điểm là density support đúng bounds và không có tanh saturation mapping. Nhược điểm là sampling/reparameterization và tính ổn định của CDF difference có thể phức tạp, nhất là tail probabilities.

### 8.2. Beta distribution

Beta distribution có support \((0,1)\):

\[
x\sim\operatorname{Beta}(\alpha,\beta),
\qquad \alpha,\beta>0.
\]

Affine-scale:

\[
a=\ell+(h-\ell)x.
\]

Log density theo environment action:

\[
\log p_A(a)=
\log p_X\left(\frac{a-\ell}{h-\ell}\right)
-\log(h-\ell).
\]

Beta có thể mô hình hóa phân phối lệch và tập trung về một phía. Nhưng parameterization \(\alpha,\beta\), numerical behavior gần biên và reparameterized sampling cần được kiểm tra. Với \(\alpha<1\) hoặc \(\beta<1\), density có thể tăng mạnh gần biên.

### 8.3. Logistic-normal / sigmoid transform

Có thể dùng sigmoid:

\[
x=\operatorname{sigmoid}(u),\qquad
a=\ell+(h-\ell)x.
\]

Jacobian một chiều:

\[
\frac{da}{du}
=(h-\ell)x(1-x).
\]

Log correction:

\[
\log(h-\ell)+\log x+\log(1-x).
\]

Sigmoid phù hợp cho interval bounded nhưng cũng saturation gần hai biên. Tanh thường tiện khi normalized interval đối xứng quanh 0.

### 8.4. Mixture distributions

Nếu action distribution đa mode, có thể dùng mixture of Gaussians trong latent space rồi áp tanh transform. Log density latent cần dùng log-sum-exp:

\[
\log p_U(u)=
\operatorname{logsumexp}_k
\left(\log w_k+\log\mathcal N_k(u)\right).
\]

Sau đó trừ cùng log-Jacobian transform. Mixture tăng expressive power nhưng phức tạp hơn khi sampling, entropy estimation và optimization.

### 8.5. So sánh lựa chọn

| Phân phối | Bounds | Ưu điểm | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Tanh-squashed Gaussian | Qua tanh + affine | Reparameterization đơn giản, phổ biến trong SAC | Jacobian correction và saturation |
| Truncated Gaussian | Trực tiếp trong interval | Density đúng support, không squash | CDF normalization và sampling phức tạp |
| Scaled Beta | Qua affine từ (0,1) | Có thể lệch/skewed, bounded tự nhiên | Shape parameters, boundary behavior |
| Sigmoid-normal | Qua sigmoid + affine | Hợp interval một phía hoặc [0,1] | Jacobian và saturation |
| Clipped Gaussian | Clip sau sample | Rất dễ viết | Point mass ở biên, likelihood sai nếu dùng Gaussian gốc |

Không có distribution tốt nhất cho mọi control task. Chọn theo geometry action space, khả năng reparameterize, yêu cầu density, độ ổn định và kết quả thực nghiệm.

## 9. Triển khai tanh-squashed Gaussian bằng PyTorch

### 9.1. Tạo policy network

Ví dụ dưới đây dùng MLP để dự đoán mean và log standard deviation. Backbone có thể thay bằng encoder phù hợp state vector, image observations hoặc multi-modal inputs.

~~~python
import math
import torch
from torch import nn
from torch.distributions import Normal
import torch.nn.functional as F


class SquashedGaussianActor(nn.Module):
    def __init__(
        self,
        state_dim,
        action_low,
        action_high,
        hidden_dim=256,
        log_std_min=-20.0,
        log_std_max=2.0,
    ):
        super().__init__()
        low = torch.as_tensor(action_low, dtype=torch.float32)
        high = torch.as_tensor(action_high, dtype=torch.float32)
        invalid_bounds = (
            low.shape != high.shape
            or not bool(torch.isfinite(low).all())
            or not bool(torch.isfinite(high).all())
            or bool(torch.any(high <= low))
        )
        if invalid_bounds:
            raise ValueError(
                "Action bounds must be finite and satisfy high > low"
            )

        self.register_buffer("action_scale", (high - low) / 2.0)
        self.register_buffer("action_bias", (high + low) / 2.0)
        self.log_std_min = log_std_min
        self.log_std_max = log_std_max

        action_dim = low.numel()
        self.trunk = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.mu_head = nn.Linear(hidden_dim, action_dim)
        self.log_std_head = nn.Linear(hidden_dim, action_dim)

    def distribution_params(self, state):
        features = self.trunk(state)
        mu = self.mu_head(features)
        log_std = self.log_std_head(features)
        log_std = log_std.clamp(
            self.log_std_min, self.log_std_max
        )
        return mu, log_std

    def log_prob_from_pre_tanh(self, pre_tanh, mu, log_std):
        std = log_std.exp()
        base_dist = Normal(mu, std)
        base_log_prob = base_dist.log_prob(pre_tanh)

        # Stable log(1 - tanh(u)^2), evaluated per action dimension.
        log_det_tanh = 2.0 * (
            math.log(2.0)
            - pre_tanh
            - F.softplus(-2.0 * pre_tanh)
        )
        log_det_affine = torch.log(
            self.action_scale.to(pre_tanh.dtype)
        )
        log_det = log_det_tanh + log_det_affine

        return (base_log_prob - log_det).sum(
            dim=-1, keepdim=True
        )

    def forward(self, state, deterministic=False):
        mu, log_std = self.distribution_params(state)
        std = log_std.exp()
        dist = Normal(mu, std)

        if deterministic:
            pre_tanh = mu
        else:
            pre_tanh = dist.rsample()

        normalized_action = torch.tanh(pre_tanh)
        action = (
            self.action_bias
            + self.action_scale * normalized_action
        )
        log_prob = self.log_prob_from_pre_tanh(
            pre_tanh, mu, log_std
        )
        return action, log_prob, pre_tanh
~~~

`action_low` và `action_high` là bounds theo từng dimension. `action_scale`/`action_bias` là buffers nên được chuyển device cùng model và lưu trong state dict. Ví dụ giả định mọi action dimensions đều có bounds hữu hạn và không có dimension cố định.

### 9.2. Vì sao dùng pre-tanh sample?

`pre_tanh` là biến Gaussian thực sự được sample. Hàm log probability dùng nó để tính base Gaussian density và Jacobian correction mà không cần inverse tanh. Đây là cách ổn định hơn so với lấy action đã squashed rồi tính `atanh`, nhất là khi `tanh` saturation do floating-point rounding.

### 9.3. Tính log probability từ action có sẵn

Nếu chỉ có environment action \(a\), có thể khôi phục latent gần đúng:

~~~python
def inverse_squash_action(action, action_scale, action_bias, eps=1e-6):
    normalized = (action - action_bias) / action_scale
    normalized = normalized.clamp(-1.0 + eps, 1.0 - eps)
    pre_tanh = 0.5 * (
        torch.log1p(normalized) - torch.log1p(-normalized)
    )
    return pre_tanh
~~~

Đây là phép inverse xấp xỉ khi action đã bị làm tròn hoặc đúng bằng bounds. Không dùng nó thay cho việc lưu pre-tanh sample trong rollout nếu có thể kiểm soát buffer.

### 9.4. Sampling một batch

~~~python
actor = SquashedGaussianActor(
    state_dim=24,
    action_low=[-2.0, 0.0, -0.5],
    action_high=[6.0, 0.08, 0.5],
).to(device)

states = torch.randn(32, 24, device=device)
actions, log_probs, pre_tanh = actor(states)

assert actions.shape == (32, 3)
assert log_probs.shape == (32, 1)
assert torch.all(actions >= actor.action_bias - actor.action_scale - 1e-6)
assert torch.all(actions <= actor.action_bias + actor.action_scale + 1e-6)
~~~

Các bounds trong ví dụ chỉ minh họa shape và scale, không đại diện cho một robot hay environment cụ thể.

### 9.5. Recompute log probability cho PPO

Trong rollout, lưu `pre_tanh` và `old_log_prob`. Khi cập nhật policy, dùng latent sample cũ với Gaussian parameters mới:

~~~python
mu_new, log_std_new = actor.distribution_params(states)
new_log_prob = actor.log_prob_from_pre_tanh(
    stored_pre_tanh, mu_new, log_std_new
)

ratio = torch.exp(new_log_prob - old_log_prob)
surrogate_1 = ratio * advantages
surrogate_2 = torch.clamp(
    ratio, 1.0 - clip_eps, 1.0 + clip_eps
) * advantages
policy_loss = -torch.minimum(
    surrogate_1, surrogate_2
).mean()
~~~

Đoạn code giả định `old_log_prob`, `advantages` có shape tương thích `[batch, 1]`. Cùng `stored_pre_tanh` và transform cố định bảo đảm old/new densities được đánh giá tại cùng environment action tương ứng.

### 9.6. Sampling cho SAC

Trong SAC, actor lấy mẫu reparameterized action và trả log probability:

~~~python
actions, log_probs, _ = actor(states)
q1 = critic1(states, actions)
q2 = critic2(states, actions)
min_q = torch.minimum(q1, q2)

actor_loss = (alpha * log_probs - min_q).mean()
~~~

Critic nhận environment action theo cùng scale mà replay buffer lưu. Nếu replay buffer lưu normalized actions, phải đổi critic input và actor objective sang normalized convention một cách nhất quán.

### 9.7. Deterministic evaluation

~~~python
with torch.no_grad():
    eval_actions, _, _ = actor(states, deterministic=True)
~~~

Khi đánh giá deterministic policy, không cần dùng log probability để chọn action. Tuy nhiên, vẫn có thể trả log probability của Gaussian latent tại \(\mu\) để diagnostic; giá trị đó không phải entropy hay density của một deterministic point mass.

### 9.8. Tính correction ở FP32

Khi backbone chạy mixed precision, có thể cast các tensor cần tính log density sang FP32:

~~~python
pre_tanh_32 = pre_tanh.float()
mu_32 = mu.float()
log_std_32 = log_std.float()
log_prob_32 = actor.log_prob_from_pre_tanh(
    pre_tanh_32, mu_32, log_std_32
)
~~~

Kiểm tra gradient vẫn truyền về policy parameters qua phép cast. Không detach các tensor nếu log probability là một phần của actor objective.

### 9.9. Lưu ý về optimizer step và EMA

Ví dụ actor không dùng EMA teacher. Nếu thuật toán có target actor/target critic, cập nhật target networks theo rule riêng. Không cập nhật target actor bằng cách áp dụng một EMA khác vào action output; phải cập nhật parameters rồi đánh giá lại policy mapping.

## 10. Kiểm thử density và action bounds

### 10.1. Kiểm tra bounds theo từng chiều

Với random states và nhiều lần sampling, xác nhận:

\[
\ell_i-\varepsilon\leq a_i\leq h_i+\varepsilon.
\]

Tolerance \(\varepsilon\) chỉ xử lý sai số floating-point, không phải cách che giấu action vượt giới hạn do sai mapping. Kiểm tra cả bounds bất đối xứng và dimensions có scale rất khác nhau.

### 10.2. Kiểm tra log probability bằng transformed distribution

PyTorch có `TransformedDistribution` và transforms để kiểm tra implementation change-of-variables. Ví dụ:

~~~python
from torch.distributions import Normal, TransformedDistribution
from torch.distributions.transforms import TanhTransform, AffineTransform

base = Normal(mu, log_std.exp())
reference_dist = TransformedDistribution(
    base,
    [
        TanhTransform(),
        AffineTransform(loc=actor.action_bias, scale=actor.action_scale),
    ],
)

# Tạo reference action qua transform chain; test với latent chưa saturation.
reference_action = reference_dist.transforms[1](
    reference_dist.transforms[0](pre_tanh)
)
reference_log_prob = reference_dist.log_prob(reference_action).sum(
    dim=-1, keepdim=True
)
manual_log_prob = actor.log_prob_from_pre_tanh(
    pre_tanh, mu, log_std
)
assert torch.allclose(
    manual_log_prob, reference_log_prob,
    atol=1e-5, rtol=1e-5,
)
~~~

Trong test này, chọn latent ở vùng chưa saturation để inverse tanh của reference distribution ổn định. Khi kiểm tra vùng saturation, dùng pre-tanh latent trực tiếp với công thức log probability độc lập; không kỳ vọng inverse từ action đã làm tròn có thể khôi phục chính xác latent gốc.

### 10.3. Kiểm tra numerical stability

Thử latent values ở vùng trung tâm và gần saturation, chẳng hạn \(u\in\{-20,-5,0,5,20\}\). Xác nhận:

- Log probability hữu hạn với parameters hợp lệ.
- Log-Jacobian không tạo NaN.
- Action nằm trong bounds trong tolerance.
- Gradient theo mean/log standard deviation không phải NaN/Inf.

Không yêu cầu gradient lớn ở saturation phải giống vùng trung tâm; tanh derivative nhỏ gần biên là đặc tính của transform.

### 10.4. Kiểm tra change-of-variables một chiều

Với \(a=g(u)\), có thể xấp xỉ derivative bằng finite difference:

\[
g'(u)\approx
\frac{g(u+\delta)-g(u-\delta)}{2\delta}.
\]

So sánh \(\log|g'(u)|\) với công thức:

\[
\log c+\log(1-\tanh^2(u)).
\]

Dùng nhiều \(u\), bounds và \(\delta\) hợp lý. Finite difference ở saturation hoặc \(\delta\) quá nhỏ có thể bị floating-point error.

### 10.5. Kiểm tra normalized và physical densities

Hai density phải liên hệ:

\[
\log\pi_A(a\mid s)=
\log\pi_V(v\mid s)-\sum_i\log c_i.
\]

Nếu bỏ affine correction, sai lệch giữa hai log probabilities phải bằng hằng số \(\sum_i\log c_i\) với bounds cố định. Đây là unit test hữu ích để bắt lỗi quên scale correction.

### 10.6. Kiểm tra gradient flow

Tính actor loss rồi gọi backward. Xác nhận gradient tồn tại ở mean/log_std heads và không bị detach tại sample path. Dùng `rsample()` thay cho `sample()` khi cần pathwise gradients trong SAC. PPO score-function update dùng log probability và advantage nên có cơ chế gradient khác, nhưng vẫn cần lưu/recompute action likelihood đúng.

### 10.7. Kiểm tra log probability joint

Tạo một batch với \(d>1\). Xác nhận output log probability là tổng theo action dimensions, không phải tensor per-dimension vô tình broadcast với advantage hoặc Q-value. Một lỗi shape có thể làm loss được tính mà không báo exception nhưng tối ưu sai objective.

### 10.8. Kiểm tra environment wrapper

Đặt action spy hoặc wrapper ghi lại:

- Action policy trả ra.
- Action sau normalization/scale.
- Action ngay trước khi environment step.
- Action thực sự được simulator áp dụng nếu simulator có clipping nội bộ.

Nếu wrapper thay đổi action, cần đưa transformation đó vào policy mapping hoặc xác định rõ policy density đang được tính theo action nào. Không được lưu một action trong rollout nhưng environment nhận một action khác.

### 10.9. Kiểm tra serialization

Lưu rồi load actor, xác nhận `action_scale`, `action_bias` và output bounds giữ nguyên. Nếu checkpoint chỉ lưu network weights mà không lưu action bounds, policy có thể sinh hành động vật lý khác khi deploy.

## 11. Entropy, exploration và hành vi gần biên

### 11.1. Tanh saturation

Khi \(|u|\) lớn, \(\tanh(u)\) gần \(\pm1\). Hệ quả:

- Action gần bounds.
- Tanh derivative nhỏ.
- Thay đổi latent lớn có thể chỉ tạo thay đổi action rất nhỏ.
- Log-Jacobian correction có magnitude lớn âm, nên action log density được hiệu chỉnh đáng kể.

Nếu policy thường xuyên saturation, kiểm tra mean, standard deviation, reward gradients và action scaling.

### 11.2. Latent entropy không phản ánh đầy đủ exploration

Gaussian latent entropy có thể lớn nhưng action distribution sau tanh tập trung ở biên theo một cách khác. Ngược lại, latent entropy thấp có thể tạo action tập trung quanh center. Theo dõi:

- Latent mean/std.
- Action mean/std theo dimension.
- Tỷ lệ action gần lower/upper bounds.
- Squashed-policy entropy ước lượng.
- State-conditioned action coverage.

### 11.3. Entropy bonus và log density

Entropy của transformed action được ước lượng bằng:

\[
\hat H(A\mid s)=
-\frac1M\sum_{m=1}^{M}
\log\pi_A(a^{(m)}\mid s).
\]

Nếu dùng normalized action \(v\), thay \(\pi_A\) bằng \(\pi_V\). Chọn một convention và giữ nhất quán khi so sánh entropy, target entropy, temperature và báo cáo.

### 11.4. SAC temperature tuning

SAC có thể học entropy temperature \(\alpha\) để policy đạt target entropy. Nếu density theo physical action có affine scale term, entropy target phải ở cùng coordinate convention. Đổi action units từ mét sang centimet có thể dịch differential entropy một hằng số; đây là tính chất của continuous density theo đơn vị đo, không phải policy đột nhiên khám phá khác đi.

### 11.5. Hành động thường xuyên chạm biên

Nhiều samples gần biên có thể hợp lý nếu optimal control cần full throttle hoặc torque saturation. Nhưng cũng có thể do:

- Mean latent quá lớn.
- Standard deviation quá lớn.
- Bounds scale/bias sai.
- Reward khuyến khích hành động cực trị.
- Tanh saturation làm gradient action yếu.

So sánh action histogram với domain constraints và reward decomposition trước khi điều chỉnh policy.

### 11.6. Exploration noise ngoài policy

Trong DDPG/TD3, exploration noise thường được cộng vào deterministic action. Nếu noise được thêm sau tanh/scale rồi clip, phân phối thực tế khác actor output. Với stochastic policy, tránh thêm noise ngoài transform nếu không mô hình hóa noise đó trong density/likelihood. Nếu cần actuator noise, phân biệt policy action với applied action và dùng đúng transition model.

## 12. Thiết kế thí nghiệm và benchmark

### 12.1. Mục tiêu so sánh

Các câu hỏi có thể kiểm tra:

- Tanh-squashed Gaussian có giảm invalid actions so với clipped Gaussian không?
- Bỏ affine Jacobian correction ảnh hưởng entropy/temperature thế nào?
- Action bounds bất đối xứng có được xử lý chính xác không?
- Beta policy có lợi khi action distribution lệch mạnh về một phía không?
- Log_std clamp và entropy target ảnh hưởng saturation ra sao?

### 12.2. Baselines

So sánh ít nhất:

- Gaussian + clipping (baseline chẩn đoán, likelihood được xử lý như một approximation nếu có).
- Tanh-squashed Gaussian với đầy đủ Jacobian correction.
- Beta hoặc truncated Gaussian nếu bài toán phù hợp.

Không gọi clipped Gaussian là baseline xác suất chính xác nếu log probability vẫn tính từ Gaussian trước clip.

### 12.3. Giữ điều kiện thí nghiệm

Giữ nhất quán:

- Environment, reward và action bounds.
- Observation normalization.
- Network capacity và optimizer.
- Training timesteps và evaluation protocol.
- Random seeds và environment seeds.
- Replay buffer/rollout size và update-to-data ratio.
- Deterministic/stochastic evaluation convention.

Nếu thay distribution, cần tune hyperparameters công bằng và báo compute.

### 12.4. Metrics

Báo:

- Episode return trung bình và độ lệch chuẩn.
- Success rate hoặc task completion.
- Action bound violation rate.
- Fraction action gần mỗi bound.
- Action mean/std theo dimension.
- Entropy/log probability theo convention.
- Gradient norm, NaN/Inf count và training stability.
- Wall-clock time và sample efficiency.

### 12.5. Ablation Jacobian

So sánh đúng correction với các biến thể cố ý bỏ tanh/affine terms để minh họa tác động. Biến thể bỏ correction không phải policy density đúng; chỉ dùng như ablation chẩn đoán, không trình bày như phương pháp tương đương.

### 12.6. Bounds scaling ablation

Thử bounds đối xứng, bất đối xứng và scale khác nhau theo dimension. Kiểm tra policy có học được tương đương khi chỉ thay đổi đơn vị action hay không. Nếu objective dùng physical density, affine scale làm entropy dịch hằng số; khi so SAC, giữ target entropy convention tương ứng.

### 12.7. Reproducibility

Lưu:

- Action low/high và units.
- Distribution type và covariance parameterization.
- Log_std bounds.
- Transform và log-Jacobian formula.
- Normalized/physical log-probability convention.
- PPO/SAC entropy target và temperature settings.
- Pre-tanh storage policy.
- Wrapper clipping/normalization behavior.
- Code/library versions, seeds và hardware.

### 12.8. Tiêu chí chọn policy

Chọn policy bounded dựa trên reward, stability, action coverage, density correctness, gradient behavior và độ đơn giản vận hành. Action violation bằng 0 là điều kiện cần khi environment yêu cầu bounds, nhưng không đủ để chứng minh policy có hiệu năng tốt.

## 13. Ví dụ tính toán và tự kiểm tra công thức

### 13.1. Ánh xạ action bất đối xứng

Một action dimension có bounds \(\ell=-2\), \(h=6\). Khi đó:

\[
c=\frac{6-(-2)}2=4,\qquad
b=\frac{6+(-2)}2=2.
\]

Với latent sample \(u=0.5\):

\[
v=\tanh(0.5)\approx0.462117,
\]

\[
a=2+4(0.462117)\approx\boxed{3.84847}.
\]

Action nằm trong \([-2,6]\). Nếu quên bias và chỉ dùng \(4\tanh(u)\), action sẽ là khoảng 1.84847, sai mapping vật lý.

### 13.2. Jacobian và log probability

Đạo hàm toàn phép biến đổi:

\[
\frac{da}{du}
=c(1-\tanh^2(u)).
\]

Với \(c=4,u=0.5\):

\[
\frac{da}{du}
=4(1-0.462117^2)
\approx\boxed{3.1458}.
\]

Nếu latent policy là standard Normal, log density tại \(u=0.5\):

\[
\log p_U(0.5)=
-\frac12(0.5^2+\log(2\pi))
\approx-1.04394.
\]

Environment-action log density:

\[
\log p_A(a)=
-1.04394-\log(3.1458)
\approx\boxed{-2.1899}.
\]

Đây là density theo action units của interval \([-2,6]\). Log density có thể âm; điều đó bình thường với continuous distributions.

### 13.3. Phân biệt normalized và physical density

Normalized action \(v\) có Jacobian tanh:

\[
\log p_V(v)=
-1.04394-\log(1-0.462117^2)
\approx-0.8036.
\]

Do \(a=2+4v\):

\[
\log p_A(a)=\log p_V(v)-\log4
\approx-0.8036-1.3863
=-2.1899.
\]

Hai cách tính khớp nhau. Chênh lệch \(-\log4\) là affine scale correction.

### 13.4. Tính log Jacobian ổn định

Với \(u=5\), \(\tanh(u)\) rất gần 1 và phép tính trực tiếp \(1-\tanh^2(u)\) có thể mất độ chính xác. Dùng:

\[
\log(1-\tanh^2(5))
=2(\log2-5-\operatorname{softplus}(-10)).
\]

Vì \(\operatorname{softplus}(-10)\) rất nhỏ, giá trị xấp xỉ \(2(\log2-5)\approx-8.6137\). Công thức stable giữ được correction hữu hạn ở vùng saturation.

### 13.5. Action clipping tạo point mass

Giả sử \(U\sim\mathcal N(0,1)\) và \(A=\operatorname{clip}(U,-1,1)\). Khi đó:

- Với \(-1<a<1\), density liên tục bằng Gaussian density tại \(a\).
- \(P(A=-1)=P(U\leq-1)=\Phi(-1)\).
- \(P(A=1)=P(U\geq1)=1-\Phi(1)\).

Do có point mass ở hai biên, phân phối của \(A\) không chỉ là một continuous Gaussian density. Điều này giải thích vì sao Gaussian log probability của \(U\) không phải log probability hợp lệ của clipped action.

## 14. Bài tập thực hành và tự đối chiếu

Các số liệu dưới đây là dữ liệu giả định để luyện công thức, không phải kết quả benchmark của một environment.

### Bài 1 — Action bounds bất đối xứng

Một action dimension có \(\ell=-4\), \(h=2\).

1. Tính \(b\) và \(c\).
2. Với \(u=0\), action đầu ra bằng bao nhiêu?
3. Với \(u\to+\infty\), action tiến tới giá trị nào?

### Bài 2 — Tanh transform

Cho \(u=\operatorname{atanh}(0.6)\).

1. Tính \(v=\tanh(u)\).
2. Tính derivative \(dv/du=1-v^2\).
3. Giải thích vì sao derivative nhỏ khi \(|u|\) lớn.

### Bài 3 — Affine Jacobian

Một action có bounds \([-3,5]\). Tính \(c\), \(b\) và affine log-Jacobian \(\log c\).

### Bài 4 — Change of variables

Latent log density là \(-0.7\), tanh log-Jacobian là \(-0.4\), affine log-Jacobian là \(0.8\). Tính environment-action log density.

### Bài 5 — Gaussian log density

Với \(u=1\), \(\mu=0\), \(\sigma=2\), tính:

\[
\log\mathcal N(u;\mu,\sigma^2)
=-\frac12\left[
\frac{(u-\mu)^2}{\sigma^2}
+2\log\sigma+\log(2\pi)
\right].
\]

### Bài 6 — Bỏ affine correction

Một implementation dùng normalized-action log probability nhưng báo cáo đó là physical-action log probability. Bounds mỗi chiều có width 10, action dimension \(d=3\).

1. Hằng số log-density bị bỏ qua là bao nhiêu?
2. Nêu hệ quả khi dùng entropy target theo physical units.

### Bài 7 — PPO ratio

Old và new Gaussian log densities tại cùng latent sample lần lượt là \(-1.2\) và \(-0.9\). Log-Jacobian của transform cố định là \(-0.5\).

1. Tính old/new physical-action log probabilities.
2. Tính log ratio và ratio.
3. Vì sao correction triệt tiêu trong ratio?

### Bài 8 — Clipped Gaussian

Với \(U\sim\mathcal N(0,1)\), \(A=\operatorname{clip}(U,-1,1)\), hãy mô tả phân phối tại vùng trong và hai biên. Vì sao không thể dùng Gaussian density của \(U\) như density duy nhất của \(A\)?

### Bài 9 — SAC entropy convention

Một actor dùng normalized action \(v\in(-1,1)^2\), environment action \(a=b+c\odot v\), với \(c=[2,0.5]\).

1. Tính \(\sum_i\log c_i\).
2. Quan hệ giữa \(H(A)\) và \(H(V)\) là gì?
3. Nếu đổi target entropy từ normalized sang physical convention, cần điều chỉnh thế nào?

### Bài 10 — Numerical stability

Giải thích vì sao tính `log(1 - tanh(u)**2)` trực tiếp có thể tạo \(-\infty\) hoặc sai số khi \(u=20\). Viết lại bằng softplus identity.

### Bài 11 — PPO rollout buffer

Bạn chỉ lưu environment action đã scale và old log probability. Khi PPO update, policy mới cần tính lại log probability. Vì sao lưu pre-tanh latent có lợi? Nếu không còn latent, cần làm gì và giới hạn ra sao?

### Bài 12 — Thiết kế thí nghiệm

Bạn so sánh clipped Gaussian, tanh-squashed Gaussian và Beta policy trong một robot control task. Nêu các biến cần cố định, metrics cần đo và ít nhất ba lỗi density cần kiểm tra.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** \(b=(-4+2)/2=\boxed{-1}\), \(c=(2-(-4))/2=\boxed{3}\). Khi \(u=0\), \(a=b=-1\). Khi \(u\to+\infty\), \(\tanh(u)\to1\), nên \(a\to b+c=2\).

**Bài 2.** \(v=0.6\). Derivative \(=1-0.6^2=\boxed{0.64}\). Khi \(|u|\) lớn, \(|\tanh(u)|\) tiến gần 1 nên derivative tiến về 0, biểu thị saturation.

**Bài 3.** \(c=(5-(-3))/2=\boxed{4}\), \(b=(5+(-3))/2=\boxed{1}\), affine log-Jacobian \(=\log4\approx\boxed{1.3863}\).

**Bài 4.** \(\log p_A=-0.7-(-0.4)-0.8=\boxed{-1.1}\). Trừ tổng log-Jacobian \((-0.4+0.8)=0.4\).

**Bài 5.** \((u-\mu)^2/\sigma^2=1/4=0.25\), \(2\log2\approx1.3863\), \(\log(2\pi)\approx1.8379\). Log density \(=-0.5(3.4742)\approx\boxed{-1.7371}\).

**Bài 6.** Mỗi chiều có \(c=10/2=5\). Hằng số \(\sum_i\log c_i=3\log5\approx\boxed{4.8283}\). Physical-action log density thấp hơn normalized log density đúng hằng số này; entropy physical cao hơn tương ứng. Target entropy và temperature objective phải dùng cùng convention.

**Bài 7.** Old physical logp \(=-1.2-(-0.5)=\boxed{-0.7}\); new physical logp \(=-0.9-(-0.5)=\boxed{-0.4}\). Log ratio \(=0.3\), ratio \(=e^{0.3}\approx\boxed{1.3499}\). Jacobian giống nhau vì cùng latent sample và transform cố định, nên triệt tiêu.

**Bài 8.** Trong khoảng mở \((-1,1)\), density liên tục là Gaussian density tại điểm tương ứng. Tại -1 có point mass \(\Phi(-1)\); tại +1 có point mass \(1-\Phi(1)\). Phân phối là hỗn hợp continuous interior và atoms ở biên.

**Bài 9.** \(\sum\log c_i=\log2+\log0.5=\boxed{0}\), nên trong ví dụ này entropy affine tổng không đổi. Tổng quát \(H(A)=H(V)+\sum_i\log c_i\). Nếu target entropy được đổi convention, cộng cùng hằng số vào target để giữ ý nghĩa entropy error/temperature objective.

**Bài 10.** Tại \(u=20\), tanh làm tròn rất gần 1; \(1-\tanh^2(u)\) có thể thành 0 trong floating point, khiến log là \(-\infty\). Dùng \(2(\log2-u-\operatorname{softplus}(-2u))\).

**Bài 11.** Pre-tanh latent là cùng biến \(u\) được sample, nên policy mới có thể tính Gaussian density tại đúng latent và áp Jacobian transform. Nếu không còn latent, inverse scale rồi atanh với clamp; kết quả chỉ xấp xỉ khi action sát/đúng bounds do saturation hoặc rounding.

**Bài 12.** Giữ environment, reward, bounds, network/optimizer budget, seeds và evaluation protocol. Đo return, success, bound violations, action histograms, entropy convention, stability, sample efficiency và compute. Kiểm tra bỏ tanh Jacobian, bỏ affine scale correction, dùng sai dấu Jacobian, clipping nhưng giữ Gaussian logp, và old/new PPO logp không cùng latent/transform.

</details>

## 15. Checklist triển khai bounded continuous policy

- [ ] Đã đọc đúng lower/upper bounds và units từ environment action space.
- [ ] Mọi dimension có \(h_i>\ell_i\); fixed dimensions đã được xử lý riêng.
- [ ] Đã phân biệt latent, normalized và environment actions.
- [ ] Action mapping dùng đúng \(b=(h+\ell)/2\), \(c=(h-\ell)/2\).
- [ ] Gaussian sampling dùng reparameterization khi thuật toán cần pathwise gradients.
- [ ] Log probability gồm base density, tanh Jacobian và affine Jacobian theo đúng convention.
- [ ] Tanh log-Jacobian dùng công thức ổn định với softplus.
- [ ] Log probability được cộng theo action dimensions và shape nhất quán.
- [ ] PPO lưu pre-tanh latent và old log probability cùng rollout sample.
- [ ] PPO old/new log probabilities dùng cùng action transform và bounds.
- [ ] SAC critic nhận đúng action coordinate; entropy/target entropy dùng cùng density convention.
- [ ] Deterministic evaluation dùng cùng affine action mapping.
- [ ] Không clip action ngoài policy mà vẫn giả định density chưa đổi.
- [ ] Đã kiểm tra wrapper và action thực sự được environment áp dụng.
- [ ] Đã test bounds, log density, Jacobian, finite gradients và serialization.
- [ ] Đã theo dõi saturation, action histograms, entropy và NaN/Inf.
- [ ] Đã ghi distribution type, log_std bounds, action bounds, units và transform config.
- [ ] So sánh policy bằng return, stability, violations, sample efficiency và compute.

**Kết luận:** Với continuous action có bounds hữu hạn, tanh-squashed Gaussian tạo một policy có thể lấy mẫu trực tiếp trong miền hợp lệ. Nhưng phép squashing và affine scaling làm thay đổi density; log probability đúng phải trừ log absolute determinant của Jacobian. Công thức này bao gồm cả tanh correction và scale correction theo từng action dimension. PPO cần old/new likelihood đánh giá tại cùng latent sample và transform; SAC cần log density nhất quán với entropy target. Lưu pre-tanh latent, dùng stable softplus identity và kiểm thử bounds/density là những biện pháp quan trọng để policy bounded hoạt động đúng về xác suất lẫn điều khiển.
