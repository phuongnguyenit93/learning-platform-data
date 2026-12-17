# Phân tích posterior collapse và các biện pháp kiểm soát

## 1. Posterior collapse trong Variational Autoencoder

Variational Autoencoder (VAE) học một mô hình sinh bằng cách mã hóa dữ liệu thành biến tiềm ẩn (latent variable), sau đó giải mã biến tiềm ẩn để tái tạo hoặc sinh dữ liệu. Với một mẫu đầu vào \(x\), encoder ước lượng phân phối hậu nghiệm xấp xỉ \(q_\phi(z\mid x)\); decoder mô hình hóa \(p_\theta(x\mid z)\).

Một vấn đề thường gặp là **posterior collapse**: phân phối hậu nghiệm do encoder dự đoán gần như không phụ thuộc vào dữ liệu đầu vào và tiến gần prior \(p(z)\). Khi đó latent variable mang rất ít thông tin về \(x\), dù mô hình vẫn có thể tái tạo dữ liệu tương đối tốt nhờ decoder.

Vấn đề này đặc biệt rõ khi decoder đủ mạnh để mô hình hóa dữ liệu mà không cần dựa nhiều vào \(z\), chẳng hạn decoder autoregressive có khả năng khai thác ngữ cảnh dài. Nếu latent bị bỏ qua, VAE có thể đạt reconstruction tốt nhưng biểu diễn tiềm ẩn không còn hữu ích cho nội suy, điều khiển hoặc sinh có điều kiện.

Trong chương **Autoencoder** của module **AI_DEEP_LEARNING**, bài học này kết nối mục tiêu ELBO, thông tin mà latent mang theo, động lực tối ưu encoder-decoder và các kỹ thuật kiểm soát KL divergence. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; vì vậy các biện pháp cần được chọn theo cấu trúc dữ liệu, sức mạnh decoder và mục tiêu biểu diễn.

> **Nguyên tắc:** KL nhỏ không tự động là lỗi, và KL lớn không tự động là biểu diễn tốt. Cần kiểm tra latent có mang thông tin hữu ích hay không, đồng thời đánh giá chất lượng tái tạo và khả năng sinh.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Viết ELBO và giải thích vai trò reconstruction term cùng KL regularization.
- Nhận biết posterior collapse toàn phần, collapse một phần và inactive latent units.
- Phân biệt posterior collapse với mode collapse trong GAN.
- Giải thích vai trò của decoder mạnh, lagging inference network và lịch tối ưu.
- Chẩn đoán bằng KL theo chiều, active units, mutual information và kiểm tra phụ thuộc latent.
- Áp dụng KL warm-up, cyclical annealing, free bits và capacity control.
- Đánh giá trade-off của việc thay đổi decoder, encoder và prior.
- Xây dựng thí nghiệm VAE bằng PyTorch và báo cáo kết quả có kiểm soát.

## 2. Mô hình xác suất và ELBO

### 2.1. Generative model

VAE giả định dữ liệu \(x\) được sinh qua latent variable \(z\):

\[
p_\theta(x,z)=p(z)p_\theta(x\mid z).
\]

Trong đó:

- \(p(z)\): prior, thường là Gaussian chuẩn \(\mathcal N(0,I)\).
- \(p_\theta(x\mid z)\): likelihood do decoder tham số hóa.
- \(p_\theta(x)=\int p(z)p_\theta(x\mid z)\,dz\): marginal likelihood.

Mục tiêu lý tưởng là tối đa hóa \(\log p_\theta(x)\), nhưng tích phân theo \(z\) thường khó tính trực tiếp.

### 2.2. Variational posterior

Encoder tạo phân phối xấp xỉ:

\[
q_\phi(z\mid x).
\]

Với Gaussian diagonal:

\[
q_\phi(z\mid x)
=\mathcal N\left(
\mu_\phi(x),
\operatorname{diag}(\sigma_\phi^2(x))
\right).
\]

Encoder dự đoán hai vector \(\mu\) và \(\log\sigma^2\). Dùng log variance giúp mô hình tối ưu tham số không bị ràng buộc trực tiếp bởi điều kiện variance dương.

### 2.3. Evidence Lower Bound

ELBO cho một mẫu:

\[
\boxed{
\mathcal L_{\mathrm{ELBO}}(x)
=\mathbb E_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]
-D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
}
\]

Ta có:

\[
\log p_\theta(x)
=\mathcal L_{\mathrm{ELBO}}(x)
+D_{\mathrm{KL}}(q_\phi(z\mid x)\|p_\theta(z\mid x)).
\]

Vì KL không âm, ELBO là cận dưới của log evidence. Huấn luyện VAE thường tối đa hóa ELBO, tương đương tối thiểu hóa negative ELBO:

\[
\boxed{
\mathcal J
=\mathcal L_{\mathrm{recon}}
+\mathcal L_{\mathrm{KL}}.
}
\]

Reconstruction term đo mức độ decoder giải thích dữ liệu khi biết \(z\); KL term khuyến khích posterior gần prior để latent space có cấu trúc thuận tiện cho sampling.

### 2.4. Reparameterization trick

Với Gaussian diagonal, lấy mẫu:

\[
z=\mu+\sigma\odot\epsilon,
\qquad \epsilon\sim\mathcal N(0,I).
\]

Việc tách nhiễu ngẫu nhiên \(\epsilon\) khỏi tham số \(\mu,\sigma\) cho phép gradient truyền qua phép lấy mẫu:

\[
\nabla_\phi\mathbb E_{q_\phi(z\mid x)}[f(z)]
\approx\nabla_\phi f(\mu_\phi(x)+
\sigma_\phi(x)\odot\epsilon).
\]

Đây là cách VAE Gaussian thường dùng để huấn luyện bằng backpropagation.

### 2.5. KL đóng dạng cho Gaussian diagonal

Nếu prior \(p(z)=\mathcal N(0,I)\), KL có công thức:

\[
\boxed{
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z))
=-\frac12\sum_{j=1}^{D}
\left(1+\log\sigma_j^2-\mu_j^2-\sigma_j^2\right).
}
\]

Với \(v_j=\log\sigma_j^2\), ta có \(\sigma_j^2=\exp(v_j)\):

\[
D_{\mathrm{KL}}
=-\frac12\sum_j
\left(1+v_j-\mu_j^2-\exp(v_j)\right).
\]

KL bằng 0 khi posterior bằng prior: \(\mu_j=0\) và \(\sigma_j^2=1\) cho mọi chiều.

### 2.6. Beta-VAE

Một biến thể phổ biến đặt trọng số lên KL:

\[
\boxed{
\mathcal J_\beta
=\mathcal L_{\mathrm{recon}}
+\beta D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
}
\]

Khi \(\beta\) tăng, áp lực regularization mạnh hơn và latent thường bị hạn chế thông tin hơn. Khi \(\beta\) giảm, encoder có thể giữ nhiều thông tin hơn nhưng posterior có thể lệch prior và latent space khó sampling hơn. Giá trị phù hợp phụ thuộc scale của reconstruction loss, dữ liệu và kiến trúc; không có một \(\beta\) tối ưu chung.

Chỉ trường hợp \(\beta=1\), với đúng likelihood và cách tính ELBO, tương ứng objective negative ELBO chuẩn. Khi \(\beta\ne1\), đây là objective có trọng số để điều khiển trade-off giữa reconstruction và regularization; không nên mặc định giá trị loss là negative log-likelihood hoặc cận dưới log evidence như ELBO chuẩn.

## 3. Posterior collapse là gì?

### 3.1. Định nghĩa trực quan

Posterior collapse xảy ra khi:

\[
q_\phi(z\mid x)\approx p(z)
\]

cho hầu hết mẫu \(x\). Nếu posterior gần như giống nhau với mọi đầu vào, quan sát \(x\) không giúp dự đoán \(z\) nhiều hơn prior. Decoder vì thế không nhận được tín hiệu latent mang tính cá thể hóa.

Trong trường hợp Gaussian chuẩn:

\[
\mu_\phi(x)\approx0,\qquad
\sigma_\phi^2(x)\approx1.
\]

Khi đó KL gần 0 và latent sample chủ yếu là nhiễu từ prior.

### 3.2. Collapse toàn phần và một phần

- **Collapse toàn phần:** gần như mọi latent dimensions đều không mang thông tin đáng kể về input.
- **Collapse một phần:** chỉ một số dimensions được sử dụng; các chiều còn lại có KL gần 0 hoặc ít biến thiên.
- **Inactive units:** một chiều latent gần như không thay đổi theo dữ liệu, thường được nhận diện qua variance của posterior means rất nhỏ.

Một mô hình có latent dimension 64 nhưng chỉ dùng 5 chiều không nhất thiết thất bại. Nếu 5 chiều đó đủ cho mục tiêu, đây có thể là biểu diễn gọn. Vấn đề là khi mô hình bỏ qua các chiều cần thiết hoặc latent không đóng góp cho tác vụ.

### 3.3. Phân biệt với mode collapse

Posterior collapse và mode collapse là hai vấn đề khác nhau:

| Hiện tượng | Thường gặp ở | Dấu hiệu chính |
| --- | --- | --- |
| Posterior collapse | VAE/latent-variable models | Encoder posterior gần prior; decoder ít dùng latent |
| Mode collapse | GAN và một số mô hình sinh | Generator chỉ tạo một vài mode, thiếu đa dạng |

Posterior collapse nói về việc inference model không truyền thông tin hữu ích qua latent. Mode collapse nói về việc mô hình sinh không bao phủ đủ các mode của phân phối dữ liệu.

### 3.4. Vì sao KL bằng 0 chưa đủ kết luận?

KL thấp có thể là hệ quả hợp lý nếu:

- Dữ liệu có cấu trúc đơn giản và decoder không cần latent nhiều.
- Reconstruction target không đòi hỏi toàn bộ latent dimensions.
- Mô hình có bottleneck hoặc mục tiêu khác khiến biểu diễn dùng ít chiều.

Ngược lại, KL trung bình cao có thể chỉ do một số chiều có KL lớn, trong khi decoder vẫn bỏ qua phần lớn latent. Vì vậy cần xem KL theo chiều, mutual information, độ nhạy của decoder với \(z\), và chất lượng tác vụ downstream.

## 4. Phân tích thông tin: KL và mutual information

### 4.1. Aggregate posterior

Aggregate posterior là phân phối latent khi lấy trung bình posterior trên phân phối dữ liệu:

\[
\boxed{
q_\phi(z)=\mathbb E_{p_{\mathrm{data}}(x)}
[q_\phi(z\mid x)].
}
\]

Đây là phân phối của latent khi trước hết lấy một mẫu dữ liệu \(x\), sau đó lấy \(z\) từ posterior của mẫu đó.

### 4.2. Phân rã KL kỳ vọng

KL trung bình trên dữ liệu có phân rã:

\[
\boxed{
\mathbb E_{p_{\mathrm{data}}(x)}
[D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z))]
=I_q(X;Z)+D_{\mathrm{KL}}(q_\phi(z)\|p(z)).
}
\]

Trong đó:

- \(I_q(X;Z)\): mutual information giữa dữ liệu \(X\) và latent \(Z\) dưới joint distribution do dữ liệu và encoder tạo ra.
- \(D_{\mathrm{KL}}(q_\phi(z)\|p(z))\): độ lệch giữa aggregate posterior và prior.

Đẳng thức cho thấy KL penalty vừa hạn chế lượng thông tin \(z\) mang về \(x\), vừa ép aggregate posterior gần prior.

### 4.3. Ý nghĩa đối với posterior collapse

Nếu \(I_q(X;Z)\approx0\), latent gần như độc lập với input. Đây là chỉ báo trực tiếp hơn cho việc latent không mang thông tin dữ liệu. Tuy nhiên, KL trung bình nhỏ chỉ là dấu hiệu gián tiếp; cần lưu ý aggregate posterior và prior cũng có vai trò trong phân rã.

Một tình huống có thể xảy ra: KL lớn chủ yếu do aggregate posterior lệch prior, trong khi mutual information không lớn. Vì thế, chỉ tăng KL không đảm bảo tăng thông tin hữu ích.

### 4.4. KL theo từng latent dimension

Với Gaussian diagonal và prior factorized:

\[
K_j=\mathbb E_x
\left[
D_{\mathrm{KL}}(q_\phi(z_j\mid x)\|p(z_j))
\right].
\]

Quan sát \(K_j\) giúp nhận ra chiều nào đang được sử dụng. Nếu \(K_j\) gần 0, posterior của chiều đó gần prior trung bình. Nhưng KL per-dimension không đo toàn bộ phụ thuộc giữa các dimensions nếu posterior/prior có cấu trúc không factorized.

### 4.5. Active units

Một heuristic thường dùng là tính variance của posterior means theo dữ liệu:

\[
\operatorname{AU}_j=
\operatorname{Var}_{x}[\mu_j(x)].
\]

Nếu variance vượt ngưỡng nhỏ \(\delta\), xem dimension \(j\) là active. Số active units:

\[
\operatorname{AU}=
\sum_{j=1}^{D}
\mathbf1\{\operatorname{Var}_x[\mu_j(x)]>\delta\}.
\]

Ngưỡng phụ thuộc scale và preprocessing; đây là chẩn đoán heuristic, không phải định nghĩa chính thức của mutual information.

## 5. Nguyên nhân thường gặp

### 5.1. Decoder quá mạnh

Decoder autoregressive có thể dự đoán token/giá trị tiếp theo từ ngữ cảnh trước đó. Khi teacher forcing cung cấp các phần tử trước của chuỗi, decoder có thể đạt reconstruction tốt mà không cần latent code toàn cục.

Ví dụ trong mô hình sinh văn bản:

\[
p_\theta(x\mid z)
=\prod_{t=1}^{T}
p_\theta(x_t\mid x_{<t},z).
\]

Nếu thông tin trong \(x_{<t}\) đã đủ để dự đoán \(x_t\), gradient khuyến khích decoder giảm phụ thuộc vào \(z\).

### 5.2. Inference network theo sau quá chậm

Encoder là inference network, phải theo kịp posterior tối ưu đang thay đổi khi decoder cập nhật. Nếu decoder học nhanh, posterior mục tiêu có thể dịch chuyển liên tục; encoder amortized chưa theo kịp và đưa ra posterior kém. Đây là hiện tượng **lagging inference network**.

Decoder khi đó có thể tìm được nghiệm dễ tối ưu bằng cách bỏ qua latent, khiến KL giảm và encoder càng ít nhận được tín hiệu học.

### 5.3. KL pressure quá mạnh từ đầu

Nếu \(\beta\) lớn ngay từ bước đầu, encoder chịu áp lực đưa posterior về prior trước khi latent học được thông tin hữu ích. Decoder có thể thích nghi với việc không dùng latent và duy trì trạng thái đó.

### 5.4. Mismatch giữa posterior và prior

Prior đơn giản như Gaussian chuẩn có thể không phù hợp aggregate posterior nhiều mode hoặc có cấu trúc phức tạp. Điều này có thể làm regularization tốn capacity để ép posterior về prior. Tuy nhiên, prior linh hoạt hơn không tự động giải quyết collapse nếu decoder vẫn không cần \(z\).

### 5.5. Objective và scale không cân bằng

Reconstruction loss có thể được cộng trên pixels/tokens, trong khi KL cộng trên latent dimensions. Nếu không hiểu reduction và scale, một term có thể áp đảo term kia.

Ví dụ, BCE sum trên 784 pixels có scale khác BCE mean trên pixels. Khi đổi cách reduction, \(\beta\) cũ không còn cùng ý nghĩa.

### 5.6. Latent không có đường tác động hiệu quả tới decoder

Nếu latent chỉ được nối vào một vị trí yếu hoặc bị các tầng sau bỏ qua, gradient từ reconstruction đến encoder có thể nhỏ. Decoder có skip connections hoặc input pathway mạnh cũng có thể lấn át latent.

### 5.7. Dữ liệu và preprocessing

Thông tin có thể bị loại bỏ bởi crop, downsampling, normalization hoặc target construction. Nếu target vốn ít biến thiên, mô hình không cần latent nhiều. Hãy xác nhận rằng tác vụ thật sự đòi hỏi thông tin mà latent được kỳ vọng giữ lại.

## 6. Chẩn đoán posterior collapse

Không nên dựa vào một chỉ số duy nhất. Một protocol chẩn đoán nên kết hợp các phép đo sau.

### 6.1. Theo dõi reconstruction và KL riêng

Log ít nhất:

- Reconstruction loss.
- KL trung bình trên batch.
- KL theo từng latent dimension.
- Beta hoặc capacity target theo bước huấn luyện.
- Validation reconstruction và chất lượng sinh.

Nếu reconstruction cải thiện trong khi KL sụp về gần 0, đó là dấu hiệu cần điều tra. Nhưng nếu task không cần latent nhiều, điều này có thể là nghiệm phù hợp.

### 6.2. Kiểm tra active units

Tính variance của \(\mu_j(x)\) trên tập validation. Nếu hầu hết dimensions có variance rất thấp và KL per-dimension cũng thấp, nhiều chiều có thể đang inactive.

### 6.3. Ước lượng mutual information

Với batch samples \(x_i,z_i\), có thể xấp xỉ:

\[
\hat I(X;Z)
=\frac1B\sum_i
\left[
\log q_\phi(z_i\mid x_i)-\log q_\phi(z_i)
\right].
\]

Aggregate posterior \(q_\phi(z)\) có thể xấp xỉ bằng mixture của posteriors trong batch:

\[
\hat q_\phi(z_i)=\frac1B\sum_j q_\phi(z_i\mid x_j).
\]

Ước lượng này phụ thuộc batch size và cách lấy mẫu; log mixture nên tính bằng log-sum-exp để ổn định số học. Dùng nó như diagnostic và so sánh trên nhiều batch, không xem là số tuyệt đối không sai lệch.

### 6.4. Ablation latent

Giữ nguyên decoder và so sánh:

1. Reconstruction với latent bình thường.
2. Reconstruction khi đặt \(z=0\) hoặc dùng prior mean.
3. Reconstruction khi tráo latent giữa các mẫu trong batch.
4. Reconstruction khi thêm nhiễu hoặc nội suy latent.

Nếu output hầu như không đổi, decoder có thể ít phụ thuộc vào latent. Cần kiểm soát để phép ablation không tạo input ngoài phân phối quá mạnh; so sánh nhiều mẫu và metric phù hợp.

### 6.5. Kiểm tra sensitivity

Với một \(x\), cố định các yếu tố khác và thay đổi một chiều latent:

\[
z'=z+\lambda e_j.
\]

Quan sát decoder output thay đổi thế nào khi \(\lambda\) thay đổi. Nếu không có thay đổi đáng kể ở nhiều dimensions, latent có thể không được decoder sử dụng. Sensitivity có thể phụ thuộc decoder và thang latent nên cần diễn giải cùng reconstruction.

### 6.6. Kiểm tra prior samples và interpolation

Sinh mẫu từ \(z\sim p(z)\), và nội suy giữa latent codes của các dữ liệu khác nhau. Nếu reconstruction tốt nhưng prior samples không hợp lý, có thể aggregate posterior lệch prior hoặc decoder chỉ hoạt động ở vùng latent encoder thường tạo ra.

Đây là vấn đề khác với collapse nhưng có thể xuất hiện cùng nhau. Một mô hình không collapse vẫn có thể có prior mismatch.

## 7. Các biện pháp kiểm soát KL

### 7.1. KL warm-up / annealing

Thay vì dùng \(\beta=1\) ngay từ đầu, tăng dần trọng số KL:

\[
\beta(s)=\min\left(1,\frac{s}{S_{\mathrm{warm}}}\right),
\]

với \(s\) là training step và \(S_{\mathrm{warm}}\) là số bước warm-up.

Ở giai đoạn đầu, encoder có thể truyền thông tin qua latent với áp lực KL nhỏ hơn; sau đó regularization tăng dần để đưa posterior gần prior. Lịch này thường giúp giảm nguy cơ collapse sớm, nhưng không bảo đảm decoder sẽ tiếp tục sử dụng latent.

### 7.2. Cyclical KL annealing

Beta được tăng dần rồi reset theo chu kỳ. Một lịch đơn giản:

\[
\beta(s)=
\begin{cases}
\frac{r}{R},&r<R,\\
1,&r\ge R,
\end{cases}
\]

trong đó \(r\) là vị trí tương đối trong chu kỳ và \(R\) là tỷ lệ chu kỳ dành cho pha tăng beta.

Ý tưởng là lặp lại giai đoạn KL pressure thấp để latent có cơ hội được sử dụng, rồi tăng regularization để củng cố phân phối. Cần báo rõ chu kỳ, số lần lặp và thời điểm kết thúc; lịch chu kỳ có thể làm loss dao động và cần validation cẩn thận.

### 7.3. Free bits

Free bits đặt một ngưỡng KL tối thiểu được phép dùng cho mỗi latent dimension hoặc nhóm dimension trước khi tính penalty. Dạng đơn giản:

\[
\boxed{
\mathcal L_{\mathrm{KL,free}}
=\sum_{j=1}^{D}\max(\lambda,K_j),
}
\]

với \(K_j\) là KL trung bình của dimension \(j\) và \(\lambda\) là số nat miễn phí cho chiều đó.

Khi \(K_j<\lambda\), phần penalty theo dimension đó không tăng thêm nếu KL giảm thấp hơn ngưỡng; gradient từ nhánh KL dưới ngưỡng bị chặn theo cách triển khai này. Điều này cho encoder một mức capacity tối thiểu dễ sử dụng hơn.

Free bits có thể làm KL tổng cao hơn và không bảo đảm thông tin hữu ích. Nếu \(\lambda\) quá lớn, latent có thể chứa nhiễu hoặc làm reconstruction kém.

### 7.4. Capacity control

Một cách khác là đặt mục tiêu KL capacity \(C(s)\) tăng dần:

\[
\boxed{
\mathcal J=
\mathcal L_{\mathrm{recon}}
+\gamma|D_{\mathrm{KL}}-C(s)|.
}
\]

Mô hình được khuyến khích dùng một lượng capacity gần \(C(s)\). Có thể đặt capacity tăng từ 0 đến \(C_{\max}\) theo epoch hoặc step.

Capacity control điều chỉnh lượng thông tin latent được phép dùng, nhưng KL đạt mục tiêu không đồng nghĩa latent đã mã hóa thông tin đúng. Cần kiểm tra mutual information, reconstruction và downstream utility.

### 7.5. Chọn kỹ thuật theo triệu chứng

| Triệu chứng | Biện pháp nên thử | Rủi ro cần theo dõi |
| --- | --- | --- |
| KL sụp sớm ngay đầu train | Linear KL warm-up | Posterior có thể lệch prior lâu hơn |
| KL/latent usage dao động theo pha | Cyclical annealing | Loss và validation có thể dao động |
| Một số dimensions luôn gần 0 KL | Free bits theo dimension | Ép dùng capacity không cần thiết |
| Muốn kiểm soát lượng thông tin latent | Capacity schedule | KL target không bảo đảm semantic usefulness |
| Encoder theo sau decoder | Aggressive inference updates | Tốn compute, có thể overfit inference |
| Decoder bỏ qua latent | Giảm sức mạnh/điều chỉnh đường vào decoder | Reconstruction có thể giảm |

## 8. Cải thiện động lực tối ưu encoder-decoder

### 8.1. Aggressive inference network updates

Lagging inference network xảy ra khi encoder không theo kịp decoder. Một cách xử lý là cập nhật encoder nhiều lần trong khi giữ decoder cố định hoặc cập nhật decoder chậm hơn trong giai đoạn nhất định.

Quy trình khái quát:

1. Lấy batch dữ liệu.
2. Cố định decoder parameters.
3. Cập nhật encoder nhiều bước để cải thiện variational posterior.
4. Cập nhật decoder một bước bằng objective hiện tại.
5. Lặp lại và theo dõi KL, reconstruction, mutual information.

Số bước encoder không nên chọn tùy tiện. Quá nhiều inference updates làm tăng chi phí và có thể khiến encoder tối ưu quá mức theo decoder hiện tại.

### 8.2. Giảm sức mạnh decoder có chủ đích

Nếu decoder có thể tái tạo dữ liệu mà không dùng latent, có thể giảm đường tắt:

- Giảm kích thước hoặc độ sâu decoder.
- Giới hạn receptive field/ngữ cảnh autoregressive.
- Dùng dropout hoặc word/input dropout phù hợp.
- Đưa latent vào nhiều tầng decoder thay vì một điểm duy nhất.
- Giảm skip connections trực tiếp từ input đến output nếu chúng làm latent mất vai trò.

Không nên làm decoder yếu đến mức reconstruction không đạt yêu cầu. Mục tiêu là tạo cân bằng để latent mang thông tin cần thiết, không phải hy sinh chất lượng sinh.

### 8.3. Đưa latent vào decoder hiệu quả

Một số thiết kế:

- Concatenate \(z\) với hidden state đầu tiên.
- Dùng \(z\) điều kiện hóa nhiều decoder layers.
- Feature-wise modulation (FiLM): sinh scale/shift từ \(z\).
- Dùng latent riêng cho từng nhóm dữ liệu hoặc từng bước thời gian.

Với sequence VAE, có thể dùng global latent cho chủ đề/structure và local latent cho biến thiên từng bước. Điều này giúp biểu diễn nhiều thang thời gian nhưng tăng độ phức tạp.

### 8.4. Hierarchical latent variables

Một latent duy nhất có thể không đủ biểu diễn dữ liệu nhiều mức. Hierarchical VAE dùng nhiều latent:

\[
p(z_1,z_2,x)
=p(z_1)p(z_2\mid z_1)p(x\mid z_1,z_2).
\]

Latent tầng cao có thể giữ cấu trúc toàn cục, latent tầng thấp giữ chi tiết. Tuy nhiên, từng tầng vẫn có thể collapse; cần đo KL và thông tin riêng theo tầng.

### 8.5. Thay đổi prior

Nếu aggregate posterior phức tạp, có thể dùng prior linh hoạt hơn như mixture prior, VampPrior hoặc flow-based prior. Mục tiêu là giảm mismatch giữa \(q(z)\) và \(p(z)\).

Prior linh hoạt có thể cải thiện chất lượng latent space và sampling, nhưng không giải quyết tận gốc việc decoder bỏ qua \(z\). Nếu mutual information vẫn gần 0, thay prior một mình thường không đủ.

### 8.6. Objective khuyến khích mutual information

Một số biến thể VAE điều chỉnh cách cân bằng reconstruction, KL và mutual information (ví dụ InfoVAE hoặc các objective có MI regularization). Các mục tiêu này có thể khuyến khích latent giữ thông tin hơn, nhưng thường thay đổi tính chất tối ưu và trade-off giữa likelihood, prior matching và representation quality.

Khi dùng objective khác ELBO chuẩn, cần ghi rõ công thức và không so sánh trực tiếp con số ELBO/NLL nếu định nghĩa hoặc estimator khác nhau.

## 9. Chẩn đoán bằng PyTorch

### 9.1. VAE MLP cơ bản

Ví dụ dưới đây dùng ảnh vector hóa. Encoder dự báo mean/log variance; decoder dự báo logits Bernoulli cho pixels. Với dữ liệu ảnh liên tục hoặc đã chuẩn hóa khác, likelihood cần được thay đổi cho phù hợp.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class VAE(nn.Module):
    def __init__(self, input_dim=784, hidden_dim=400, latent_dim=32):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
        )
        self.mu_head = nn.Linear(hidden_dim, latent_dim)
        self.logvar_head = nn.Linear(hidden_dim, latent_dim)

        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, input_dim),
        )

    def encode(self, x):
        h = self.encoder(x)
        mu = self.mu_head(h)
        logvar = self.logvar_head(h).clamp(min=-20.0, max=10.0)
        return mu, logvar

    @staticmethod
    def reparameterize(mu, logvar):
        std = torch.exp(0.5 * logvar)
        eps = torch.randn_like(std)
        return mu + std * eps

    def decode(self, z):
        return self.decoder(z)  # logits, chưa sigmoid

    def forward(self, x):
        mu, logvar = self.encode(x)
        z = self.reparameterize(mu, logvar)
        logits = self.decode(z)
        return logits, mu, logvar


def vae_terms(logits, x, mu, logvar):
    # Sum pixels trước, sau đó mean theo batch.
    recon_per_sample = F.binary_cross_entropy_with_logits(
        logits, x, reduction="none"
    ).sum(dim=-1)

    # KL theo từng latent dimension, shape [B, D].
    kl_per_dim = -0.5 * (
        1.0 + logvar - mu.pow(2) - logvar.exp()
    )
    kl_per_sample = kl_per_dim.sum(dim=-1)
    return recon_per_sample.mean(), kl_per_sample.mean(), kl_per_dim


model = VAE(input_dim=784, hidden_dim=400, latent_dim=32)
x = torch.rand(16, 784)
logits, mu, logvar = model(x)
recon, kl, kl_per_dim = vae_terms(logits, x, mu, logvar)
print(recon.item(), kl.item(), kl_per_dim.shape)
```

Với BCE, target cần nằm trong [0,1]. Nếu dùng ảnh liên tục, likelihood Gaussian hoặc discretized logistic có thể phù hợp hơn. Cách reduction ở đây cộng loss theo pixels rồi trung bình batch; khi thay reduction, scale KL/reconstruction thay đổi và phải tune lại beta.

### 9.2. Huấn luyện với KL warm-up

```python
import torch


def linear_beta(epoch, warmup_epochs=30, max_beta=1.0):
    if warmup_epochs <= 0:
        return max_beta
    return max_beta * min(1.0, (epoch + 1) / warmup_epochs)


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = VAE(input_dim=784, hidden_dim=400, latent_dim=32).to(device)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

for epoch in range(100):
    model.train()
    beta = linear_beta(epoch, warmup_epochs=30, max_beta=1.0)
    total = 0.0
    total_recon = 0.0
    total_kl = 0.0
    batches = 0

    for images, _ in train_loader:
        x = images.to(device).flatten(1)
        logits, mu, logvar = model(x)
        recon, kl, _ = vae_terms(logits, x, mu, logvar)
        loss = recon + beta * kl

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        total += float(loss.detach())
        total_recon += float(recon.detach())
        total_kl += float(kl.detach())
        batches += 1

    print(
        f"epoch={epoch + 1} beta={beta:.3f} "
        f"loss={total / max(batches, 1):.3f} "
        f"recon={total_recon / max(batches, 1):.3f} "
        f"kl={total_kl / max(batches, 1):.3f}"
    )
```

Code giả định train_loader trả về ảnh và nhãn. Chỉ số train cần được bổ sung validation; không chọn warm-up length dựa trên test set.

### 9.3. Cyclical beta schedule

```python
def cyclical_beta(
    step,
    total_steps,
    cycles=4,
    ramp_ratio=0.5,
    max_beta=1.0,
):
    if total_steps <= 0 or cycles <= 0:
        raise ValueError("total_steps và cycles phải dương")
    if not (0.0 < ramp_ratio <= 1.0):
        raise ValueError("ramp_ratio phải thuộc (0, 1]")

    cycle_length = total_steps / cycles
    position = (step % cycle_length) / cycle_length
    return max_beta * min(1.0, position / ramp_ratio)


# Ví dụ:
# beta = cyclical_beta(
#     global_step, total_steps, cycles=4, ramp_ratio=0.5
# )
```

Pha beta thấp nằm ở đầu mỗi chu kỳ, sau đó beta tăng đến max_beta. Cần kiểm tra lịch theo global step thực tế, đặc biệt khi số batch mỗi epoch thay đổi.

### 9.4. Free bits theo latent dimension

```python
def free_bits_kl(kl_per_dim, free_nats=0.05):
    # kl_per_dim: [B, D], KL không âm theo từng dimension.
    mean_kl_by_dim = kl_per_dim.mean(dim=0)
    return mean_kl_by_dim.clamp_min(free_nats).sum()


# Trong training step:
# recon, kl, kl_per_dim = vae_terms(logits, x, mu, logvar)
# kl_free = free_bits_kl(kl_per_dim, free_nats=0.05)
# loss = recon + beta * kl_free
```

Đây là free bits theo dimension, áp dụng ngưỡng lên KL trung bình của batch cho từng chiều. Một số tài liệu triển khai free bits theo nhóm latent hoặc theo mẫu; các cách đó không hoàn toàn tương đương. Ghi rõ đơn vị nat và reduction được dùng.

### 9.5. Capacity control

```python
def capacity_target(epoch, max_capacity=20.0, ramp_epochs=100):
    if ramp_epochs <= 0:
        return max_capacity
    return max_capacity * min(1.0, (epoch + 1) / ramp_epochs)


# recon, kl, _ = vae_terms(logits, x, mu, logvar)
# target_capacity = capacity_target(epoch, max_capacity=20.0)
# gamma = 100.0  # cần tune theo scale của reconstruction loss
# loss = recon + gamma * torch.abs(kl - target_capacity)
```

Capacity target là tổng KL trung bình trên batch, đơn vị nat. Hệ số gamma cần tune theo scale loss; nếu gamma quá lớn, mô hình có thể ưu tiên đạt KL target mà bỏ qua reconstruction.

### 9.6. KL per-dimension và active units

```python
import torch


@torch.no_grad()
def latent_diagnostics(mu, logvar, active_threshold=1e-2):
    # mu, logvar: [N, latent_dim] từ tập validation.
    kl_per_dim = -0.5 * (
        1.0 + logvar - mu.pow(2) - logvar.exp()
    )
    mean_kl_per_dim = kl_per_dim.mean(dim=0)
    mean_variance = mu.var(dim=0, unbiased=False)
    active = mean_variance > active_threshold

    return {
        "kl_per_dim": mean_kl_per_dim.cpu(),
        "mean_variance": mean_variance.cpu(),
        "active_units": int(active.sum()),
    }
```

Thu thập mu/logvar trên nhiều batch validation, ghép lại rồi mới tính variance; không chỉ tính trên một batch nhỏ. Threshold 1e-2 là giá trị minh họa, cần điều chỉnh theo scale dữ liệu và latent.

### 9.7. Ước lượng mutual information gần đúng

Với Gaussian diagonal posterior, có thể xấp xỉ aggregate posterior bằng mixture của các posterior trong batch:

```python
import math
import torch


@torch.no_grad()
def estimate_batch_mutual_information(z, mu, logvar):
    # z, mu, logvar đều có shape [B, D].
    batch_size, latent_dim = z.shape
    log_two_pi = math.log(2.0 * math.pi)

    # log q(z_i | x_i)
    log_q_z_given_x = -0.5 * (
        log_two_pi
        + logvar
        + (z - mu).pow(2) * torch.exp(-logvar)
    ).sum(dim=-1)

    # log q(z_i) ~= log mean_j q(z_i | x_j)
    diff = z[:, None, :] - mu[None, :, :]
    component_log_prob = -0.5 * (
        log_two_pi
        + logvar[None, :, :]
        + diff.pow(2) * torch.exp(-logvar[None, :, :])
    ).sum(dim=-1)
    log_q_z = (
        torch.logsumexp(component_log_prob, dim=1)
        - math.log(batch_size)
    )

    return (log_q_z_given_x - log_q_z).mean()
```

Đây là ước lượng minibatch, có bias và variance phụ thuộc batch size, sampling và cách xấp xỉ aggregate posterior. Với batch quá nhỏ, mixture estimate kém ổn định; dùng nhiều batch và báo rõ estimator. Không dùng estimator này làm bằng chứng duy nhất về collapse.

## 10. Thiết kế thí nghiệm kiểm soát posterior collapse

### 10.1. Baseline trước khi thay đổi

Trước tiên huấn luyện VAE baseline với:

- Một kiến trúc encoder/decoder cố định.
- Prior và likelihood được xác định rõ.
- Beta cố định.
- Một lịch learning rate và optimizer.
- Cùng train/validation split và preprocessing.

Ghi reconstruction, KL tổng, KL theo chiều, active units, validation likelihood hoặc metric phù hợp, cùng chất lượng mẫu sinh.

### 10.2. Thí nghiệm từng biện pháp

Không thay đồng thời beta, decoder, prior và optimizer trong một lượt nếu muốn hiểu nguyên nhân. Một bảng ablation:

| Experiment | Thay đổi chính | Câu hỏi |
| --- | --- | --- |
| E0 | Baseline beta cố định | Collapse có xảy ra không? |
| E1 | Linear KL warm-up | Collapse sớm có giảm không? |
| E2 | Cyclical annealing | Latent usage có phục hồi theo chu kỳ? |
| E3 | Free bits | Có thêm latent dimensions active? |
| E4 | Capacity schedule | KL có theo mục tiêu mà reconstruction vẫn tốt? |
| E5 | Aggressive encoder updates | Inference network có theo kịp decoder? |
| E6 | Decoder yếu hơn hoặc latent injection nhiều tầng | Decoder có dùng latent nhiều hơn? |

### 10.3. Đánh giá không chỉ nhìn KL

Một biện pháp có thể tăng KL nhưng:

- Reconstruction xấu đi.
- Prior samples kém chất lượng.
- Latent chứa thông tin nhiễu hoặc nuisance factors.
- Downstream representation không cải thiện.

Nên kết hợp:

1. Reconstruction metric phù hợp likelihood.
2. KL tổng và theo dimension.
3. Active units và ước lượng mutual information.
4. Ablation latent và sensitivity.
5. Prior sample quality và interpolation.
6. Downstream task nếu latent dùng làm feature.

### 10.4. Công bằng khi so sánh

- Giữ cùng data split và preprocessing.
- Dùng cùng số epoch/optimizer budget hoặc báo rõ khác biệt.
- Dùng nhiều random seeds khi kết luận nhạy với khởi tạo.
- Chọn checkpoint trên validation, không chọn theo test.
- Báo mean và độ phân tán qua seeds.
- Ghi rõ reduction của reconstruction và KL, beta/free-bits/capacity schedule.

### 10.5. Bảng kết quả mẫu

| Model | Recon ↓ | KL total | Active units ↑ | MI estimate ↑ | Validation utility ↑ |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| KL warm-up | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Free bits | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Aggressive encoder | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |

Đây là mẫu bảng để điền kết quả, không phải số liệu benchmark.

## 11. Chọn biện pháp theo loại dữ liệu

### 11.1. Ảnh

Với ảnh, decoder convolutional thường không autoregressive mạnh như decoder ngôn ngữ, nhưng vẫn có thể bỏ qua latent nếu decoder đủ sức tái tạo cấu trúc cục bộ. Có thể:

- Dùng KL warm-up hoặc free bits làm baseline.
- Đưa global latent vào nhiều tầng decoder.
- Kết hợp global và spatial/local latents nếu ảnh có cấu trúc nhiều mức.
- Kiểm tra latent interpolation và prior samples.

Nếu dùng BCE cho pixels, kiểm tra target range và likelihood assumptions; thay đổi likelihood sẽ làm scale reconstruction term thay đổi.

### 11.2. Văn bản

Decoder autoregressive với teacher forcing có thể dự đoán token từ ngữ cảnh trước mà không cần global latent. Có thể thử:

- Word dropout hoặc input dropout để giảm khả năng dựa hoàn toàn vào token trước.
- KL warm-up/cyclical annealing.
- Aggressive inference updates.
- Đưa latent vào nhiều bước decoder hoặc dùng hierarchical latents.

Các biện pháp làm yếu ngữ cảnh có thể giảm fluency hoặc tăng perplexity; cần đánh giá đồng thời chất lượng sinh và mức latent usage.

### 11.3. Chuỗi thời gian

Latent có thể mã hóa regime, xu hướng, mùa vụ hoặc trạng thái ẩn toàn cục. Nếu decoder có thể suy ra tương lai chỉ từ lịch sử đầu vào, global latent có thể bị bỏ qua.

Thử:

- Global latent cho regime và local latent cho nhiễu theo bước.
- Decoder conditioning ở nhiều horizon.
- KL theo từng latent group.
- Đánh giá downstream forecasting và uncertainty calibration.

### 11.4. Âm thanh

Với âm thanh, latent có thể giữ speaker, timbre, nội dung hoặc môi trường tùy tác vụ. Nếu augmentation loại bỏ thuộc tính cần giữ, mô hình có thể học latent không phù hợp dù KL không collapse.

Xác định rõ latent cần biểu diễn điều gì, kiểm tra latent traversal có thay đổi thuộc tính mục tiêu, và tách các latent groups nếu cần disentanglement.

### 11.5. Đồ thị

Với graph VAE, latent có thể là embedding node hoặc graph-level. Posterior collapse có thể xuất hiện nếu decoder dự đoán adjacency từ structural shortcuts hoặc degree patterns mà không cần latent. Kiểm tra reconstruction của edges, degree distribution, latent sensitivity và khả năng dự báo link trên held-out edges.

## 12. Những sai lầm khi xử lý posterior collapse

### 12.1. Chỉ giảm beta

Giảm beta có thể làm KL tăng nhưng aggregate posterior lệch prior và prior samples kém. Cần đánh giá cả reconstruction, KL, mutual information và sampling.

### 12.2. Ép KL lớn bằng mọi giá

KL cao không đảm bảo latent mang thông tin có ích. Free bits/capacity control cần được tune theo validation; không dùng KL target như mục tiêu cuối cùng.

### 12.3. Đánh đồng active units với MI

Variance của posterior means chỉ là heuristic. Một dimension có variance cao chưa chắc chứa thông tin dự báo hữu ích; một representation có tương quan giữa dimensions cũng làm phân tích per-dimension chưa đầy đủ.

### 12.4. Dùng prior sample để kết luận duy nhất

Prior samples xấu có thể do prior mismatch, decoder chưa được huấn luyện trên vùng prior hoặc likelihood/preprocessing. Chúng không tự chứng minh posterior collapse. Cần kết hợp encoder posterior và latent ablation.

### 12.5. So sánh loss có reduction khác nhau

BCE sum theo pixels và BCE mean theo pixels khác scale. KL sum theo latent dimensions và KL mean theo dimensions cũng khác. Nếu đổi reduction mà giữ nguyên beta, objective thực tế đã đổi.

### 12.6. Chỉ báo cáo một seed

Posterior collapse có thể phụ thuộc initialization, batch order, optimizer và lịch beta. Nhiều seed giúp phân biệt cải thiện ổn định với một lần chạy may mắn.

## 13. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải kết quả benchmark.

### Bài 1 — Nhận diện posterior collapse

Một VAE có reconstruction loss giảm đều. KL trung bình giảm từ 12 nat xuống 0,03 nat; hầu hết posterior means gần 0 và variances gần 1. Nêu hiện tượng có thể xảy ra và hai phép kiểm tra bổ sung trước khi kết luận.

### Bài 2 — Tính KL Gaussian

Với một latent dimension, posterior là \(\mathcal N(\mu=0,\sigma^2=1)\), prior là \(\mathcal N(0,1)\). Tính KL. Nếu \(\mu=1\), \(\sigma^2=1\), KL bằng bao nhiêu?

### Bài 3 — Phân rã KL

Nêu hai thành phần trong phân rã:

\[
\mathbb E_x D_{\mathrm{KL}}(q(z\mid x)\|p(z)).
\]

Giải thích tại sao KL trung bình không chỉ đo mutual information.

### Bài 4 — KL warm-up và annealing

Một mô hình VAE dùng beta tăng từ 0 lên 1 trong 50 epoch. Đây là kỹ thuật gì? Vì sao kỹ thuật này có thể giúp latent được sử dụng sớm hơn?

### Bài 5 — Free bits

Hai latent dimensions có KL trung bình lần lượt là 0,02 nat và 0,20 nat. Free bits là 0,05 nat mỗi chiều. Tính tổng KL term sau khi áp dụng công thức sum max(lambda, K_j).

### Bài 6 — Active units

Một mô hình có 16 latent dimensions. Variance của posterior means vượt ngưỡng ở 5 dimensions. Theo heuristic active units, có bao nhiêu chiều active? Vì sao không thể từ đó kết luận MI chính xác?

### Bài 7 — Decoder mạnh

Một text VAE có decoder autoregressive và teacher forcing. Decoder dự đoán token tốt từ các token trước nên bỏ qua global latent. Nêu hai biện pháp kiến trúc/huấn luyện và một trade-off cần theo dõi.

### Bài 8 — Thiết kế thí nghiệm

Bạn thấy KL gần 0 nhưng reconstruction tốt. Hãy thiết kế một protocol so sánh baseline, KL warm-up và free bits; nêu metric, phép chẩn đoán và cách chọn checkpoint.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Có dấu hiệu posterior collapse hoặc collapse một phần. Kiểm tra KL theo dimension và active units; ablate latent bằng cách zero/shuffle \(z\) rồi so reconstruction; có thể ước lượng mutual information. Không kết luận chỉ từ KL tổng.

**Bài 2.** Với posterior bằng prior, KL = 0. Khi \(\mu=1,\sigma^2=1\):

\[
D_{\mathrm{KL}}
=\frac12(\mu^2+\sigma^2-1-\log\sigma^2)
=\frac12(1+1-1-0)=\boxed{0{,}5\text{ nat}}.
\]

**Bài 3.** Hai thành phần là \(I_q(X;Z)\) và \(D_{\mathrm{KL}}(q(z)\|p(z))\). KL trung bình vừa đo thông tin latent về input vừa phạt aggregate posterior lệch prior.

**Bài 4.** Đây là linear KL warm-up/annealing. KL pressure ban đầu thấp hơn, giúp encoder truyền thông tin qua latent trước khi regularization tăng dần.

**Bài 5.**

\[
\max(0{,}05,0{,}02)+\max(0{,}05,0{,}20)
=0{,}05+0{,}20=\boxed{0{,}25\text{ nat}}.
\]

**Bài 6.** Có 5 active units theo ngưỡng đã chọn. Đây là heuristic dựa trên variance posterior means; nó không đo đầy đủ phụ thuộc giữa \(X\) và \(Z\), nên không phải mutual information.

**Bài 7.** Có thể dùng KL warm-up/cyclical annealing hoặc aggressive encoder updates; về kiến trúc có thể đưa latent vào nhiều tầng decoder hoặc dùng word dropout. Trade-off: fluency/perplexity và reconstruction có thể giảm, đồng thời chi phí huấn luyện tăng.

**Bài 8.** Huấn luyện ba cấu hình với cùng data split, kiến trúc, optimizer budget và nhiều seed. Theo dõi reconstruction, KL tổng/per-dimension, active units, MI estimate, latent ablation, prior sample quality và downstream utility. Chọn checkpoint trên validation theo tiêu chí đã định trước; test chỉ dùng một lần sau khi khóa cấu hình.

## 14. Checklist kiểm soát posterior collapse

### Objective và scale

- [ ] Đã ghi rõ likelihood và reduction của reconstruction loss.
- [ ] KL được tính đúng theo latent dimensions và batch reduction.
- [ ] Beta/free bits/capacity schedule có đơn vị và lịch rõ ràng.
- [ ] Đã kiểm tra scale tương đối giữa reconstruction và KL.

### Chẩn đoán latent

- [ ] Theo dõi KL tổng và KL theo từng dimension.
- [ ] Kiểm tra active units trên validation samples.
- [ ] Ước lượng mutual information nếu phù hợp và ghi rõ estimator.
- [ ] Thử zero/shuffle latent và latent sensitivity.
- [ ] Kiểm tra prior samples và interpolation.

### Biện pháp

- [ ] Có baseline trước khi thay đổi objective/kiến trúc.
- [ ] Thử warm-up hoặc cyclical annealing có kiểm soát.
- [ ] Tune free bits/capacity trên validation.
- [ ] Kiểm tra lagging inference network nếu decoder học nhanh.
- [ ] Chỉ thay đổi sức mạnh decoder khi có bằng chứng decoder bỏ qua latent.
- [ ] Đánh giá prior mới bằng cả prior matching và latent usage.

### Đánh giá và báo cáo

- [ ] So sánh cùng split, preprocessing và training budget.
- [ ] Báo reconstruction, KL, active units và chất lượng sinh.
- [ ] Có nhiều random seeds nếu kết quả nhạy initialization.
- [ ] Chọn checkpoint bằng validation, không dùng test để tune.
- [ ] Ghi trade-off giữa latent information, reconstruction và prior sampling.

**Ghi nhớ:** Posterior collapse là tình trạng encoder posterior gần prior và latent mang ít thông tin về dữ liệu, thường xuất hiện khi decoder có thể tái tạo mà không cần latent hoặc inference network theo sau quá chậm. Chẩn đoán cần kết hợp KL theo chiều, active units, mutual information và phép thử phụ thuộc decoder vào latent. KL warm-up, cyclical annealing, free bits và capacity control điều chỉnh áp lực hoặc lượng thông tin latent; aggressive inference updates và thiết kế decoder xử lý động lực tối ưu. Không biện pháp nào bảo đảm thành công nếu không đánh giá đồng thời reconstruction, latent utility, prior sampling và khả năng tổng quát hóa.
