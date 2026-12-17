# Conditional GAN và điều khiển mẫu sinh theo nhãn

Generative Adversarial Network (GAN) học tạo dữ liệu mới thông qua trò chơi đối kháng giữa **Generator** và **Discriminator**. Conditional GAN (cGAN) mở rộng GAN bằng cách cung cấp thêm điều kiện \(y\), chẳng hạn nhãn lớp, thuộc tính, văn bản hoặc một ảnh đầu vào. Generator nhận nhiễu cùng điều kiện để tạo mẫu phù hợp; Discriminator đánh giá mẫu đó có phải dữ liệu thật và có tương thích với điều kiện đã cho hay không.

Điều kiện cho phép điều khiển nội dung sinh. Ví dụ, cùng một phân phối nhiễu có thể tạo ảnh thuộc các lớp khác nhau khi thay nhãn; hệ thống tổng hợp giọng nói có thể nhận văn bản và speaker ID; mô hình chuyển đổi ảnh có thể nhận ảnh nguồn và bản đồ nhãn. Chất lượng cGAN vì vậy cần được đánh giá trên cả hai mặt: mẫu có đủ chân thực và mẫu có tuân thủ điều kiện hay không.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài thuộc chương **Mạng sinh đối kháng**, tập trung vào Conditional GAN và cách điều khiển mẫu sinh theo nhãn.

Sau bài học, người học có thể:

- Phân biệt GAN không điều kiện với Conditional GAN.
- Viết objective đối kháng có điều kiện và giải thích vai trò của \(y\).
- Thiết kế cách đưa điều kiện vào Generator và Discriminator.
- Huấn luyện cGAN với nhãn categorical và xử lý nhãn sai/thiếu.
- Phân biệt cGAN với Auxiliary Classifier GAN (AC-GAN).
- Chẩn đoán mode collapse, condition leakage và generator bỏ qua điều kiện.
- Đánh giá fidelity, diversity, conditional consistency và coverage.
- Xây dựng một cGAN đơn giản bằng PyTorch.

## 1. GAN không điều kiện và nhu cầu điều khiển

### 1.1. GAN cơ bản

GAN gồm hai mạng:

- **Generator \(G\):** nhận latent noise \(\boldsymbol z\sim p_z\), sinh mẫu giả \(\tilde{\boldsymbol x}=G(\boldsymbol z)\).
- **Discriminator \(D\):** nhận một mẫu và dự đoán mẫu đó đến từ dữ liệu thật hay Generator.

Objective minimax ban đầu:

\[
\min_G\max_D V(D,G)
=\mathbb E_{\boldsymbol x\sim p_{\mathrm{data}}}
[\log D(\boldsymbol x)]
+\mathbb E_{\boldsymbol z\sim p_z}
[\log(1-D(G(\boldsymbol z)))].
\]

Discriminator muốn phân biệt real/fake; Generator muốn tạo mẫu khiến Discriminator nhầm mẫu giả là thật. Hai mạng được tối ưu luân phiên hoặc theo một lịch cập nhật đã chọn.

### 1.2. Hạn chế của GAN không điều kiện

GAN không điều kiện chỉ học phân phối dữ liệu tổng thể. Nếu train set có nhiều lớp, Generator có thể sinh các lớp theo tần suất đã học, nhưng người dùng không thể yêu cầu chắc chắn một lớp cụ thể. Thay latent vector có thể thay đổi mẫu, song không cung cấp một nút điều khiển semantic rõ ràng.

Ví dụ với ảnh chữ số, Generator có thể tạo chữ số bất kỳ. Nếu ứng dụng cần tạo chữ số 3 hoặc 8 theo yêu cầu, cần thêm nhãn vào mô hình và objective.

### 1.3. Điều kiện \(y\)

Điều kiện có thể là:

- Nhãn categorical: lớp ảnh, loại sản phẩm, trạng thái.
- Thuộc tính multi-label: màu sắc, chất liệu, phong cách.
- Continuous condition: góc nhìn, tuổi, cường độ hoặc một tham số vật lý.
- Text embedding: mô tả bằng ngôn ngữ.
- Structured input: segmentation map, pose, depth hoặc ảnh nguồn.

Trong bài này, ví dụ chính dùng nhãn categorical để tạo ảnh theo lớp. Các kiểu điều kiện khác dùng cùng nguyên tắc nhưng cần encoder/conditioning mechanism phù hợp.

### 1.4. Mục tiêu của cGAN

Ta muốn Generator học phân phối có điều kiện:

\[
p_G(\boldsymbol x\mid y)\approx
p_{\mathrm{data}}(\boldsymbol x\mid y).
\]

Khi inference, người dùng chọn \(y\), lấy noise \(\boldsymbol z\), rồi tạo:

\[
\tilde{\boldsymbol x}=G(\boldsymbol z,y).
\]

Nếu đổi \(y\) trong khi giữ \(\boldsymbol z\) cố định, mẫu sinh nên thay đổi theo semantic của nhãn. Nếu giữ \(y\) và đổi \(\boldsymbol z\), Generator nên tạo các biến thể khác nhau nhưng vẫn thuộc điều kiện đó.

### 1.5. Luồng dữ liệu

~~~mermaid
flowchart TD
    Z["Latent noise z"] --> G["Generator G(z, y)"]
    Y["Condition / class label y"] --> G
    G --> XF["Generated sample x_fake"]
    XR["Real sample x_real"] --> D["Discriminator D(x, y)"]
    XF --> D
    Y --> D
    D --> L["Adversarial losses"]
    L --> UP["Update G and D"]
~~~

Điều kiện cần được đưa vào cả hai mạng theo một thiết kế nhất quán. Nếu chỉ đưa \(y\) vào Generator mà Discriminator không xét \(y\), objective không trực tiếp kiểm tra cặp sample-condition có phù hợp hay không.

## 2. Objective của Conditional GAN

### 2.1. Minimax objective có điều kiện

Conditional GAN đưa \(y\) vào cả hai kỳ vọng:

\[
\min_G\max_D V(D,G)
=\mathbb E_{(\boldsymbol x,y)\sim p_{\mathrm{data}}}
[\log D(\boldsymbol x,y)]
+\mathbb E_{\substack{y\sim p_{\mathrm{data}}(y)\\
\boldsymbol z\sim p_z}}
[\log(1-D(G(\boldsymbol z,y),y))].
\]

Discriminator học phân biệt cặp thật \((\boldsymbol x,y)\) với cặp giả \((G(\boldsymbol z,y),y)\). Generator học tạo mẫu vừa đánh lừa Discriminator vừa tương thích với điều kiện thông qua tín hiệu đối kháng.

### 2.2. Ý nghĩa của joint distribution

Discriminator không chỉ xem xét phân phối ảnh \(p(\boldsymbol x)\), mà học phân biệt phân phối cặp \(p(\boldsymbol x,y)\). Một ảnh thật nhưng gắn nhãn sai có thể là negative pair nếu mô hình được huấn luyện với mismatched pairs. Đây là cách tăng tín hiệu buộc Discriminator quan tâm quan hệ giữa ảnh và nhãn.

Trong objective cGAN cơ bản, negative pair thường là ảnh giả cùng điều kiện đã dùng để sinh. Có thể bổ sung mismatched real pairs \((\boldsymbol x,y')\), \(y'\ne y\), như một kỹ thuật huấn luyện phụ. Phải kiểm tra nhãn nào thực sự sai; nếu dữ liệu multi-label hoặc class overlap, một nhãn khác không nhất thiết là mismatch.

### 2.3. Non-saturating generator loss

Objective minimax ban đầu có thể cho gradient yếu khi Discriminator phân biệt fake rất tốt. Một generator loss thường dùng là non-saturating loss:

\[
\mathcal L_G
=-\mathbb E_{\boldsymbol z,y}
[\log D(G(\boldsymbol z,y),y)].
\]

Discriminator loss:

\[
\mathcal L_D
=-\mathbb E_{x,y}[\log D(x,y)]
-\mathbb E_{z,y}[\log(1-D(G(z,y),y))].
\]

Đây là dạng logistic GAN loss. Khi dùng logits trong framework, nên dùng `BCEWithLogitsLoss` để kết hợp sigmoid và binary cross-entropy ổn định số học.

### 2.4. Hinge loss

Một lựa chọn khác là hinge adversarial loss:

\[
\mathcal L_D=
\mathbb E_{x,y}[\max(0,1-D(x,y))]
+\mathbb E_{z,y}[\max(0,1+D(G(z,y),y))],
\]

\[
\mathcal L_G=-\mathbb E_{z,y}[D(G(z,y),y)].
\]

Với hinge loss, \(D\) thường xuất raw score, không diễn giải trực tiếp là xác suất. Hinge loss thường được dùng cùng spectral normalization và các kiến trúc GAN hiện đại; không trộn nhầm với BCE loss.

### 2.5. Conditional distribution và class prior

Trong cGAN, điều kiện \(y\) thường được sample theo empirical class prior \(p_{\mathrm{data}}(y)\). Nếu một lớp hiếm, Generator có thể nhận ít update cho lớp đó. Có thể sample class-balanced hoặc reweight condition, nhưng điều này thay đổi phân phối điều kiện khi train.

Nếu inference cần tạo lớp theo tần suất khác train, cần kiểm tra chất lượng từng lớp và tránh giả định model đã học tốt chỉ vì overall metric cao.

### 2.6. Conditional consistency không được bảo đảm chỉ bởi loss đối kháng

Discriminator có thể học tín hiệu chân thực tổng thể mà chưa buộc Generator thể hiện rõ nhãn. Nếu \(D\) bỏ qua \(y\), Generator có thể tạo mẫu đẹp nhưng không đúng lớp. Có thể tăng tín hiệu condition bằng:

- Discriminator projection hoặc condition embedding mạnh hơn.
- Mismatched real pairs.
- Auxiliary classifier loss.
- Contrastive/consistency objective.
- Class-balanced sampling và đánh giá theo lớp.

Các thành phần phụ có thể giúp nhưng cũng tạo trade-off. Ví dụ classifier loss quá mạnh có thể làm giảm diversity hoặc tạo artifact để đánh lừa classifier.

## 3. Đưa điều kiện vào Generator và Discriminator

### 3.1. Concatenation ở Generator

Với categorical label có \(C\) lớp, one-hot vector:

\[
\boldsymbol e_y\in\{0,1\}^{C}.
\]

Concatenate với latent vector:

\[
\tilde{\boldsymbol x}=G([\boldsymbol z\Vert\boldsymbol e_y]).
\]

Đây là cách đơn giản cho MLP generator. Với CNN, có thể chiếu label embedding rồi concatenate theo channel/spatial dimensions hoặc dùng conditional normalization.

### 3.2. Label embedding

Thay vì one-hot, embedding table ánh xạ nhãn thành vector học được:

\[
\boldsymbol c_y=E[y]\in\mathbb R^{d_c}.
\]

Sau đó:

\[
\tilde{\boldsymbol x}=G([\boldsymbol z\Vert\boldsymbol c_y]).
\]

Embedding có thể giảm chiều so với one-hot và học quan hệ giữa các lớp. Với số lớp nhỏ, one-hot cũng có thể rất hiệu quả; không cần embedding phức tạp nếu không có lợi ích thực nghiệm.

### 3.3. Concatenation ở Discriminator

Discriminator có thể flatten ảnh rồi concatenate label embedding:

\[
D(\boldsymbol x,y)=D_{\psi}
([\operatorname{Flatten}(\boldsymbol x)\Vert\boldsymbol c_y]).
\]

Với CNN, nhúng condition thành vector rồi broadcast theo không gian hoặc kết hợp ở feature layer. Điều kiện cần ảnh hưởng tới score của cặp ảnh-nhãn.

### 3.4. Projection discriminator

Một thiết kế phổ biến cho class-conditional image GAN là projection discriminator. Backbone tạo feature \(\boldsymbol h(\boldsymbol x)\), sau đó kết hợp score unconditional với tương tác giữa feature và embedding nhãn:

\[
D(\boldsymbol x,y)
=u^\top\boldsymbol h(\boldsymbol x)
+\boldsymbol v_y^\top\boldsymbol h(\boldsymbol x)
+b.
\]

Thành phần inner product \(\boldsymbol v_y^\top\boldsymbol h(x)\) đo mức tương thích giữa ảnh và class embedding. Projection discriminator thường tích hợp condition hiệu quả hơn việc chỉ nối label vào input, đặc biệt với ảnh độ phân giải cao.

### 3.5. Conditional normalization

Generator có thể điều khiển feature maps bằng label-conditioned scale và bias:

\[
\operatorname{Norm}(\boldsymbol h\mid y)
=\gamma(y)\odot
\frac{\boldsymbol h-\mu}{\sqrt{\sigma^2+\epsilon}}
+\beta(y).
\]

Trong Conditional BatchNorm hoặc FiLM, \(\gamma(y)\) và \(\beta(y)\) được dự đoán từ condition embedding. Mỗi lớp có thể điều chỉnh feature channels theo nhãn. Cần chú ý batch statistics và batch composition khi huấn luyện.

### 3.6. Conditional input ở nhiều tầng

Nếu condition chỉ nối ở đầu Generator, tín hiệu có thể suy yếu qua nhiều layers. Có thể tiêm condition ở nhiều tầng thông qua concatenation, normalization hoặc attention. Tuy nhiên, nhiều đường condition tăng tham số và có thể làm Generator phụ thuộc nhãn quá mạnh, giảm diversity trong cùng lớp.

### 3.7. Điều kiện categorical, multi-label và continuous

| Loại condition | Biểu diễn thường dùng | Lưu ý |
| --- | --- | --- |
| Categorical | One-hot hoặc embedding | Kiểm tra class imbalance và unseen labels |
| Multi-label | Multi-hot/vector thuộc tính | Các nhãn có thể đồng xuất hiện |
| Continuous | Scalar/vector đã chuẩn hóa | Đánh giá interpolation và extrapolation |
| Text | Text encoder embedding | Kiểm tra semantic alignment và prompt distribution |
| Spatial map | CNN encoder/concat channels | Spatial alignment và resolution quan trọng |

Với continuous condition, không nên chỉ đo đúng/sai. Cần kiểm tra output thay đổi có trơn và đúng chiều theo điều kiện hay không.

## 4. Huấn luyện cGAN

### 4.1. Tạo batch có điều kiện

Một minibatch thật gồm \((x_i,y_i)\). Để tạo fake batch, sample noise \(z_i\) và dùng cùng label \(y_i\):

\[
\tilde x_i=G(z_i,y_i).
\]

Ghép đúng thứ tự giữa noise, label và sample. Nếu shuffle labels độc lập với ảnh thật, positive pairs bị sai và Discriminator học tín hiệu nhiễu.

### 4.2. Một bước cập nhật Discriminator

Với logistic loss, Discriminator nhận:

- Real pairs \((x_i,y_i)\) với target 1.
- Fake pairs \((G(z_i,y_i),y_i)\) với target 0.

Khi cập nhật \(D\), cần detach fake samples khỏi graph của Generator để gradient không cập nhật \(G\) trong bước này:

\[
\mathcal L_D=
\operatorname{BCE}(D(x,y),1)
+\operatorname{BCE}(D(G(z,y)_{\mathrm{detach}},y),0).
\]

Có thể dùng trung bình hai thành phần để scale loss ổn định. Một số implementation dùng tổng; cần giữ quy ước nhất quán khi tune learning rate.

### 4.3. Một bước cập nhật Generator

Khi cập nhật \(G\), sinh fake samples với condition \(y\) và muốn Discriminator gán nhãn real:

\[
\mathcal L_G=
\operatorname{BCE}(D(G(z,y),y),1).
\]

Gradient phải đi từ \(D\) qua fake sample về Generator. Không detach fake trong bước này. Có thể tạm đóng băng gradient của tham số Discriminator để tiết kiệm memory, nhưng vẫn giữ đạo hàm theo input.

### 4.4. Số lần cập nhật D và G

GAN thường nhạy với cân bằng giữa hai mạng. Có thể cập nhật D một lần rồi G một lần; một số setup dùng nhiều D steps cho mỗi G step. Không có tỷ lệ tối ưu chung. Nếu D quá yếu, G nhận tín hiệu kém; nếu D quá mạnh, gradient cho G có thể không hữu ích hoặc training dao động.

### 4.5. Initialization và normalization

Initialization, learning rate, optimizer và normalization ảnh hưởng mạnh đến GAN. Các lựa chọn thường gặp:

- Adam với learning rate và \(\beta\) được tune theo kiến trúc.
- Spectral normalization cho Discriminator để kiểm soát Lipschitz behavior.
- BatchNorm hoặc conditional normalization trong Generator.
- LeakyReLU trong Discriminator.
- Tanh output nếu ảnh được scale về \([-1,1]\).

Không áp dụng mọi kỹ thuật cùng lúc mà không có ablation. Ví dụ spectral normalization và gradient penalty là các regularization khác nhau; kết hợp có thể thay đổi dynamics.

### 4.6. Label sampling

Nếu class imbalance lớn, minibatch có thể hiếm khi chứa lớp hiếm. Có thể sample label đồng đều:

\[
y\sim\operatorname{Uniform}\{0,\ldots,C-1\}.
\]

Sau đó lấy real sample tương ứng với label. Cách này thay đổi training condition prior so với dữ liệu gốc; khi đánh giá phải báo rõ. Nếu một lớp có quá ít real samples, oversampling không tạo thêm diversity thực sự.

### 4.7. Data augmentation

Augmentation có thể giúp Discriminator không overfit, đặc biệt với ảnh. Mọi augmentation cần giữ nguyên semantics của label. Ví dụ flip ảnh có thể hợp lệ với một số lớp nhưng làm đổi nhãn với chữ số hoặc hướng đối tượng. Kiểm tra augmentation theo từng condition.

### 4.8. EMA Generator

Exponential Moving Average (EMA) giữ bản sao trọng số Generator được cập nhật chậm:

\[
\theta_{\mathrm{EMA}}\leftarrow
\beta\theta_{\mathrm{EMA}}+(1-\beta)\theta_G.
\]

EMA có thể làm mẫu inference ổn định hơn bằng cách giảm dao động weights. Cần đánh giá EMA và raw Generator trên cùng protocol; không mặc định EMA luôn tốt hơn.

### 4.9. Theo dõi training

Loss GAN không phải metric chất lượng sinh. Nên lưu:

- \(L_D\), \(L_G\), real/fake logits.
- Gradient norms và weight norms.
- Samples theo từng class ở các checkpoint cố định.
- Conditional consistency và diversity theo class.
- FID hoặc metric phù hợp với domain, cùng sample count.

Quan sát ảnh sinh theo cùng latent seeds và labels qua epoch giúp phát hiện mode collapse hoặc condition drift.

## 5. cGAN, AC-GAN và các objective phụ

### 5.1. Conditional GAN chuẩn

Trong cGAN, \(D(x,y)\) trả về một score real/fake có điều kiện. Nhãn là input condition cho cả hai mạng. Objective đối kháng trực tiếp đánh giá tính tương thích của cặp ảnh-nhãn, nhưng chất lượng condition còn phụ thuộc kiến trúc và dữ liệu.

### 5.2. Auxiliary Classifier GAN

AC-GAN dùng Discriminator có hai head:

- Source head dự đoán real/fake.
- Class head dự đoán nhãn lớp của mẫu.

Generator được tối ưu để tạo mẫu có source là real và class prediction khớp nhãn điều kiện. AC-GAN gốc dùng source log-likelihood và class log-likelihood; Discriminator học phân biệt nguồn và phân loại class, còn Generator muốn mẫu giả được xem là real và được phân loại đúng class. Một thành phần class log-likelihood có dạng:

\[
\mathcal L_{\mathrm{class}}
=-\mathbb E_{(x,y)}\log P_D(y\mid x).
\]

Trong AC-GAN đầy đủ, class objective có thể áp dụng cho cả real và generated samples theo cách định nghĩa của paper/implementation. Biểu thức trên minh họa cross-entropy theo cặp có nhãn; khi tái lập cần ghi rõ class head được cập nhật trên tập nào.

Generator có thể tối ưu:

\[
\mathcal L_G=
\mathcal L_{\mathrm{adv}}+
\lambda_{\mathrm{class}}\mathcal L_{\mathrm{class}}.
\]

AC-GAN và cGAN có liên quan nhưng không đồng nhất. cGAN đưa \(y\) trực tiếp vào Discriminator; AC-GAN thêm classifier head dự đoán class từ sample. Có thể kết hợp cả hai trong một kiến trúc, nhưng cần mô tả rõ objective.

### 5.3. Projection discriminator và AC-GAN

Projection discriminator đưa class embedding vào score đối kháng qua inner product. AC-GAN có thêm classifier objective. Projection score hỏi “mẫu có phù hợp với nhãn này trong đánh giá real/fake không?”, còn classifier head học “mẫu thuộc lớp nào?”. Hai tín hiệu có thể bổ trợ nhưng có failure modes khác nhau.

### 5.4. Auxiliary classification loss

Có thể thêm classifier phụ \(C(x)\) và tối ưu:

\[
\mathcal L_G=
\mathcal L_{\mathrm{adv}}+
\lambda_c\operatorname{CE}(C(G(z,y)),y).
\]

Classifier cần được huấn luyện trên dữ liệu phù hợp và kiểm tra độ tin cậy. Nếu classifier yếu hoặc bị adversarially fooled, Generator có thể tạo artifact được classifier nhận nhãn đúng nhưng không chân thực.

### 5.5. Mismatched pairs

Có thể đưa cặp real image với wrong label vào Discriminator như negative condition pair:

\[
(x,y')\quad\text{với }y'\ne y.
\]

Điều này làm rõ nhiệm vụ conditional matching. Tuy nhiên, chỉ tạo mismatched pair khi label thực sự mutually exclusive và metadata đáng tin. Với multi-label, một ảnh có thể đúng với nhiều labels; chọn nhãn khác làm negative sẽ tạo supervision sai.

### 5.6. Reconstruction/cycle consistency

Trong image-to-image translation, có thể thêm reconstruction hoặc cycle-consistency loss để bảo toàn nội dung nguồn. Ví dụ CycleGAN dùng cycle loss trong thiết lập domain translation không ghép cặp; pix2pix dùng paired conditional adversarial learning với reconstruction term. Đây là các bài toán liên quan, nhưng không nên đồng nhất mọi image-to-image model với class-conditional GAN.

### 5.7. Cân bằng các loss

Nếu tổng objective có nhiều thành phần:

\[
\mathcal L_G=
\mathcal L_{\mathrm{adv}}
+\lambda_c\mathcal L_{\mathrm{class}}
+\lambda_r\mathcal L_{\mathrm{rec}},
\]

scale giữa các loss quyết định gradient nào chi phối. Theo dõi từng loss và gradient norm; tune \(\lambda\) trên validation. Loss phụ quá mạnh có thể khiến Generator tối ưu classifier/reconstruction mà giảm realism hoặc diversity.

## 6. Kiểm tra Generator có thực sự tuân thủ điều kiện

### 6.1. Condition ignoring

Generator có thể bỏ qua \(y\) và chỉ dùng \(z\). Khi đó mẫu có thể chân thực nhưng label yêu cầu không kiểm soát được output. Dấu hiệu:

- Classifier độc lập dự đoán cùng một vài lớp bất kể requested label.
- Khi giữ \(z\) và đổi \(y\), ảnh gần như không đổi.
- Conditional metric thấp dù FID tổng thể tốt.

Khắc phục có thể là projection discriminator, auxiliary class loss, mismatched pairs hoặc tăng độ bao phủ dữ liệu. Phải kiểm tra classifier đánh giá không phải classifier đã dùng làm loss duy nhất.

### 6.2. Label leakage

Nếu condition bị mã hóa thành shortcut dễ nhận biết nhưng không liên hệ nội dung mong muốn, Discriminator có thể dựa vào artifact hoặc watermark. Generator học tạo shortcut đó để được chấp nhận. Kiểm tra bằng cách:

- Tìm artifact gắn với từng class.
- Đánh giá trên classifier khác hoặc human review.
- Thử bỏ metadata/shortcut khỏi input.
- Đổi background/style trong khi giữ label.

### 6.3. Mode collapse trong từng class

Mode collapse có thể xảy ra toàn cục hoặc chỉ trong một class. Generator có thể tạo nhiều ảnh khác nhau cho class A nhưng chỉ một kiểu cho class B. Đánh giá diversity riêng theo class và theo latent perturbations.

### 6.4. Inter-class leakage

Mẫu yêu cầu class A nhưng mang đặc trưng class B là lỗi conditional consistency. Với class có semantic gần nhau, ranh giới có thể mơ hồ; cần định nghĩa label taxonomy và annotation policy. Báo confusion matrix của classifier độc lập trên generated samples, đồng thời xem human review.

### 6.5. Latent sensitivity trong cùng condition

Giữ \(y\) cố định, thay \(z\). Mẫu nên thay đổi các yếu tố không bị condition cố định. Nếu mọi mẫu giống nhau, diversity thấp; nếu thay đổi làm nhãn sai, condition control yếu. Có thể định lượng diversity trong feature space, LPIPS cho ảnh hoặc task-specific embedding.

### 6.6. Condition interpolation

Với continuous condition, tạo dãy \(y_1,\ldots,y_n\) và giữ \(z\) cố định. Kiểm tra thuộc tính output thay đổi trơn và đúng hướng. Với categorical labels, nội suy embedding có thể tạo vector nằm ngoài các class IDs hợp lệ; xem đây là latent/embedding interpolation experiment, không phải mẫu có nhãn categorical thật.

### 6.7. Unseen conditions

Embedding table cho categorical labels không tự hỗ trợ class ID chưa thấy. Với class mới, cần dữ liệu/label representation cho phép transfer (ví dụ text/attribute embedding) hoặc fine-tuning. Không tuyên bố inductive generalization sang unseen class nếu training chỉ học lookup embedding theo ID.

### 6.8. Điều kiện thiếu hoặc sai

Pipeline inference cần kiểm tra label range, schema, normalization và mapping class ID. Nhãn sai có thể tạo output hợp lệ nhưng sai ý định. Không âm thầm thay nhãn không hợp lệ bằng class mặc định; trả lỗi validation hoặc trạng thái unknown.

## 7. Đánh giá chất lượng Conditional GAN

### 7.1. Ba trục đánh giá

Đánh giá cGAN cần tách:

1. **Fidelity:** mẫu sinh có giống dữ liệu thật và ít artifact không?
2. **Diversity/coverage:** Generator có tạo nhiều mode khác nhau hay lặp lại một vài mẫu?
3. **Conditional consistency:** mẫu có khớp điều kiện yêu cầu không?

Một model có thể tốt ở một trục và yếu ở trục khác. FID thấp không tự chứng minh nhãn điều kiện được tuân thủ; classifier accuracy cao cũng không chứng minh ảnh chân thực.

### 7.2. FID

Fréchet Inception Distance (FID) so sánh Gaussian approximation của feature distributions từ ảnh real và generated:

\[
\operatorname{FID}
=\|\boldsymbol\mu_r-\boldsymbol\mu_g\|_2^2
+\operatorname{Tr}
\left(\Sigma_r+\Sigma_g
-2(\Sigma_r\Sigma_g)^{1/2}\right).
\]

FID thấp hơn thường được diễn giải là feature distribution gần hơn. Kết quả phụ thuộc feature extractor, preprocessing, resolution và sample count. Với cGAN, nên báo FID tổng thể và FID theo class nếu đủ mẫu; không so FID từ pipeline khác nhau.

### 7.3. Inception Score

Inception Score dùng dự đoán class từ pretrained classifier:

\[
\operatorname{IS}
=\exp\left(
\mathbb E_x D_{\mathrm{KL}}
(p(y\mid x)\Vert p(y))
\right).
\]

IS cao khi từng ảnh có class prediction rõ và phân phối class tổng thể đa dạng. Nhưng metric này phụ thuộc classifier, có thể bị đánh lừa bởi artifact và không đo trực tiếp độ gần với real data. Với conditional generation, requested label cần được so với predicted label riêng.

### 7.4. Conditional accuracy

Dùng classifier độc lập \(C\) để dự đoán class từ generated image:

\[
\operatorname{CondAcc}
=\frac1N\sum_{i=1}^{N}
\mathbf1[C(G(z_i,y_i))=y_i].
\]

Classifier nên được train/evaluate trên real held-out data và không dùng chính model làm auxiliary loss duy nhất. Nếu classifier real accuracy thấp ở một lớp, conditional accuracy của generated class đó khó diễn giải.

### 7.5. Class-wise metrics

Với mỗi class, báo:

- Số generated samples.
- FID hoặc feature distance nếu sample count đủ.
- Conditional accuracy/confusion.
- Diversity metric và visual inspection.
- Failure rate/artifact rate theo rubric.

Metric tổng có thể che lớp hiếm hoặc lớp khó. Class-balanced sampling khi evaluation giúp so sánh class quality, nhưng cần báo thêm kết quả theo deployment class prior nếu prior đó quan trọng.

### 7.6. Precision và recall for generative models

Generative precision ước lượng mức độ generated samples nằm trong manifold của real data; generative recall ước lượng mức độ model bao phủ các modes của real data. Precision cao nhưng recall thấp có thể là model sinh mẫu đẹp nhưng thiếu diversity; recall cao nhưng precision thấp có thể sinh nhiều mẫu ngoài phân phối. Cần dùng implementation và feature space đã được công bố.

### 7.7. Diversity và intra-class diversity

Để đánh giá diversity, cố định class \(y\), sample nhiều \(z\), rồi đo feature-space distances hoặc LPIPS. Có thể so với real intra-class variation. Diversity quá thấp gợi ý mode collapse; diversity quá cao chưa chắc tốt nếu mẫu mất điều kiện hoặc tạo artifact.

### 7.8. Human evaluation

Với output có semantic phức tạp, human evaluation có thể kiểm tra realism, condition match và usefulness. Cần rubric rõ, người đánh giá độc lập, randomize thứ tự và báo số người/mẫu. Không chỉ chọn vài ảnh đẹp nhất để minh họa.

### 7.9. Sample count và uncertainty

FID, IS và class-wise metrics nhạy với số lượng samples. Báo số mẫu, seed, checkpoint, preprocessing và confidence interval nếu có. Khi so hai model, dùng sample counts và evaluation pipeline giống nhau.

### 7.10. Không dùng Discriminator training accuracy làm quality metric

Discriminator accuracy gần 50% không nhất thiết có nghĩa Generator tốt; có thể cả hai mạng đều yếu hoặc D chưa hội tụ. D accuracy cao cũng có thể phản ánh D overfit. Đánh giá bằng held-out generative metrics và visual/semantic audit.

## 8. Ví dụ PyTorch: cGAN tạo ảnh theo nhãn

### 8.1. Bài toán và dữ liệu

Ví dụ dùng ảnh grayscale 28×28 có 10 class. DataLoader trả `(images, labels)`, trong đó ảnh được chuẩn hóa về \([-1,1]\), nhãn là integer từ 0 đến 9. Có thể dùng MNIST để thực hành; ví dụ tập trung vào kiến trúc và vòng lặp cGAN.

### 8.2. Generator và Discriminator

~~~python
import torch
from torch import nn


class Generator(nn.Module):
    def __init__(self, noise_dim=100, num_classes=10, embed_dim=32):
        super().__init__()
        self.label_embedding = nn.Embedding(num_classes, embed_dim)
        self.network = nn.Sequential(
            nn.Linear(noise_dim + embed_dim, 256),
            nn.ReLU(True),
            nn.Linear(256, 512),
            nn.ReLU(True),
            nn.Linear(512, 28 * 28),
            nn.Tanh(),
        )

    def forward(self, z, labels):
        condition = self.label_embedding(labels)
        x = torch.cat([z, condition], dim=1)
        image = self.network(x)
        return image.view(-1, 1, 28, 28)


class Discriminator(nn.Module):
    def __init__(self, num_classes=10, embed_dim=32):
        super().__init__()
        self.label_embedding = nn.Embedding(num_classes, embed_dim)
        self.network = nn.Sequential(
            nn.Linear(28 * 28 + embed_dim, 512),
            nn.LeakyReLU(0.2, inplace=True),
            nn.Linear(512, 256),
            nn.LeakyReLU(0.2, inplace=True),
            nn.Linear(256, 1),
        )

    def forward(self, image, labels):
        image_flat = image.view(image.size(0), -1)
        condition = self.label_embedding(labels)
        pair = torch.cat([image_flat, condition], dim=1)
        return self.network(pair)  # raw logits, no sigmoid
~~~

Generator nối noise với label embedding. Discriminator nối ảnh với label embedding rồi trả raw logit. `BCEWithLogitsLoss` sẽ áp dụng sigmoid nội bộ; không thêm sigmoid vào cuối Discriminator.

### 8.3. Khởi tạo model và optimizer

~~~python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
noise_dim = 100
num_classes = 10

G = Generator(noise_dim, num_classes).to(device)
D = Discriminator(num_classes).to(device)

criterion = nn.BCEWithLogitsLoss()
optimizer_G = torch.optim.Adam(
    G.parameters(), lr=2e-4, betas=(0.5, 0.999)
)
optimizer_D = torch.optim.Adam(
    D.parameters(), lr=2e-4, betas=(0.5, 0.999)
)
~~~

Learning rate và Adam betas là điểm khởi đầu cho ví dụ nhỏ, không phải cấu hình tối ưu cho mọi dataset/GAN.

### 8.4. Training loop

~~~python
for epoch in range(num_epochs):
    for real_images, labels in train_loader:
        real_images = real_images.to(device)
        labels = labels.to(device).long()
        batch_size = real_images.size(0)

        real_targets = torch.ones(batch_size, 1, device=device)
        fake_targets = torch.zeros(batch_size, 1, device=device)

        # Update Discriminator
        optimizer_D.zero_grad(set_to_none=True)
        z = torch.randn(batch_size, noise_dim, device=device)
        fake_images = G(z, labels)

        real_logits = D(real_images, labels)
        fake_logits = D(fake_images.detach(), labels)
        d_real = criterion(real_logits, real_targets)
        d_fake = criterion(fake_logits, fake_targets)
        d_loss = 0.5 * (d_real + d_fake)
        d_loss.backward()
        optimizer_D.step()

        # Update Generator; keep gradient through D to fake_images.
        for parameter in D.parameters():
            parameter.requires_grad_(False)

        optimizer_G.zero_grad(set_to_none=True)
        z = torch.randn(batch_size, noise_dim, device=device)
        generated = G(z, labels)
        generated_logits = D(generated, labels)
        g_loss = criterion(generated_logits, real_targets)
        g_loss.backward()
        optimizer_G.step()

        for parameter in D.parameters():
            parameter.requires_grad_(True)
~~~

Trong D step, `fake_images.detach()` ngăn gradient đi vào Generator. Trong G step, không detach `generated`, vì gradient cần đi xuyên qua Discriminator để cập nhật Generator. Tạm tắt gradient của tham số D vẫn cho phép đạo hàm theo input ảnh.

Ví dụ dùng cùng labels từ real batch cho fake batch. Nếu dùng class-balanced label sampling, hãy lấy real images tương ứng với labels đã sample và ghi rõ sampling policy.

### 8.5. Sinh mẫu theo nhãn

~~~python
@torch.no_grad()
def generate_for_class(generator, class_id, count, noise_dim, device):
    generator.eval()
    labels = torch.full(
        (count,), class_id, dtype=torch.long, device=device
    )
    z = torch.randn(count, noise_dim, device=device)
    return generator(z, labels)


images_class_3 = generate_for_class(
    G, class_id=3, count=16, noise_dim=noise_dim, device=device
)
~~~

Giữ class ID cố định và sample nhiều noise vectors để xem diversity trong class. Giữ noise cố định rồi đổi class ID để kiểm tra condition control.

### 8.6. Lưu checkpoint đầy đủ

~~~python
torch.save(
    {
        "generator": G.state_dict(),
        "discriminator": D.state_dict(),
        "noise_dim": noise_dim,
        "num_classes": num_classes,
        "image_shape": (1, 28, 28),
        "normalization": "[-1, 1]",
        "epoch": epoch,
    },
    "cgan_checkpoint.pt",
)
~~~

Checkpoint cần lưu kiến trúc/config, label mapping, preprocessing và model weights. Nếu chỉ lưu Generator weights mà quên label mapping hoặc normalization, inference có thể tạo output sai điều kiện.

## 9. Failure modes và cách chẩn đoán

### 9.1. Mode collapse

Generator tạo ít mẫu đa dạng dù latent input thay đổi. Trong cGAN, collapse có thể xảy ra toàn bộ hoặc theo từng class. Nguyên nhân có thể gồm:

- Discriminator/Generator mất cân bằng.
- Learning rate quá cao hoặc optimizer dynamics dao động.
- Một số mode/class dễ đánh lừa D hơn.
- Class imbalance làm Generator ít học lớp hiếm.
- Objective phụ quá mạnh hoặc quá yếu.

Kiểm tra grid samples với cùng class và nhiều latent seeds; đo intra-class diversity và coverage. Có thể thử điều chỉnh learning rate, update ratio, batch size, spectral normalization, augmentation hoặc class sampling. Không chỉ dựa vào loss curve.

### 9.2. Generator bỏ qua condition

Nếu G chỉ dùng \(z\), requested label không điều khiển output. Dấu hiệu là classifier độc lập dự đoán phân phối lớp gần như không đổi khi đổi \(y\). Kiểm tra bằng fixed-noise label sweep và conditional accuracy theo class. Có thể tăng condition signal qua projection D, mismatched pairs hoặc auxiliary classifier.

### 9.3. Discriminator bỏ qua condition

Nếu D dựa chủ yếu vào realism và không dùng label, fake ảnh sai class vẫn có thể được đánh giá tốt. Projection discriminator, condition injection ở nhiều tầng và mismatched pairs có thể giúp D học compatibility. Cần tránh mismatched labels sai trong multi-label data.

### 9.4. Class imbalance

Class hiếm có thể bị sinh kém, bị collapse hoặc bị nhầm sang lớp phổ biến. Kiểm tra sample count, real/fake loss và conditional accuracy theo class. Có thể class-balanced batch sampling, reweighting hoặc tăng dữ liệu lớp hiếm. Oversampling một vài real examples có thể gây memorization.

### 9.5. Discriminator overfitting

D có thể ghi nhớ training samples, làm training accuracy cao nhưng generalization kém. Dấu hiệu: real train score khác xa real validation score; G samples không cải thiện dù D loss thấp. Dùng augmentation semantics-preserving, regularization, spectral normalization hoặc giảm capacity.

### 9.6. Gradient saturation/vanishing

Với logistic GAN, D quá tự tin có thể làm tín hiệu gradient cho G yếu. Non-saturating loss giúp cải thiện gradient trong một số tình huống. Hinge loss, spectral normalization hoặc gradient penalty là lựa chọn khác nhưng cần tune và không nên trộn loss tùy tiện.

### 9.7. Artifact hoặc shortcut

Generator có thể tạo watermark, checkerboard hoặc texture lặp để D chấp nhận. Kiểm tra ảnh ở nhiều scale, classifier độc lập và human review. Với deconvolution, thử resize-convolution hoặc kiến trúc upsampling khác nếu có checkerboard artifact.

### 9.8. Label mapping sai

Nếu class IDs bị lệch giữa dataset, training và inference, output sẽ có vẻ hợp lệ nhưng sai nhãn. Lưu mapping tên lớp ↔ ID; kiểm tra batch visualization có nhãn; validate range và dtype của labels.

### 9.9. Conditional leakage qua background

Nếu một class luôn gắn với một background hoặc acquisition source, Generator có thể học shortcut. Khi đánh giá, classifier có thể nhận class từ background chứ không phải object. Tạo split theo source/background, dùng counterfactual backgrounds hoặc human review để kiểm tra.

### 9.10. D loss và G loss không ổn định

Loss dao động là thường gặp trong GAN. Không có một giá trị loss lý tưởng chung. Theo dõi logits, gradient norms, sample grids, FID/conditional metrics theo checkpoint. Nếu chỉ một class suy giảm, xem per-class data coverage và batch sampling thay vì chỉ đổi optimizer toàn cục.

### 9.11. Train collapse sau checkpoint tốt

GAN có thể có checkpoint tốt rồi suy giảm. Lưu định kỳ Generator và Discriminator, cố định latent/label samples để so sánh. EMA Generator có thể ổn định inference; chọn checkpoint theo validation metrics, không chọn theo test.

## 10. Thiết kế thực nghiệm và ablation

### 10.1. Xác định câu hỏi

Một thí nghiệm cGAN nên trả lời rõ:

- Condition representation nào hiệu quả hơn?
- Discriminator có thật sự dùng label không?
- Conditional accuracy tăng có làm giảm diversity không?
- Class balancing cải thiện lớp hiếm tới mức nào?
- Objective phụ có tăng fidelity hay chỉ đánh lừa classifier?
- Kiến trúc nào đạt quality trong compute budget?

### 10.2. Baseline

Nên có:

- GAN không điều kiện trên cùng dataset để so lợi ích điều khiển.
- cGAN với one-hot concatenation làm baseline.
- cGAN với label embedding.
- Projection discriminator hoặc auxiliary classifier nếu phù hợp.
- Một baseline classifier để đánh giá condition consistency.

Giữ Generator capacity, training budget và evaluation protocol gần tương đương khi so sánh conditioning mechanism.

### 10.3. Bảng ablation

| Run | Thay đổi | Câu hỏi |
| --- | --- | --- |
| R0 | Unconditional GAN | Chất lượng nền không có điều kiện |
| R1 | cGAN, one-hot concat | Điều kiện cơ bản có được tuân thủ? |
| R2 | cGAN, learned embedding | Embedding có cải thiện class control? |
| R3 | Projection discriminator | D có học compatibility tốt hơn? |
| R4 | Auxiliary classifier loss | Conditional accuracy tăng thế nào và diversity đổi ra sao? |
| R5 | Uniform vs class-balanced sampling | Lớp hiếm có được cải thiện? |
| R6 | Hinge vs non-saturating loss | Objective ảnh hưởng ổn định và quality thế nào? |

Chỉ thay một yếu tố chính mỗi run. Nếu thêm auxiliary classifier đồng thời đổi kiến trúc D, không thể quy kết cải thiện cho riêng classifier loss.

### 10.4. Cố định evaluation protocol

Giữ cố định:

- Dataset split và class mapping.
- Number of generated samples per class.
- Latent seeds và condition labels dùng để so sánh.
- Image resolution, normalization và feature extractor.
- Checkpoint selection rule.
- Classifier dùng để đánh giá conditional consistency.

Nếu classifier evaluator được thay giữa các run, metric có thể thay đổi do evaluator chứ không phải Generator.

### 10.5. Báo cáo kết quả

Mỗi run nên báo:

- FID tổng thể và class-wise nếu đủ sample count.
- Conditional accuracy/confusion theo class.
- Diversity/coverage và visual grids.
- Số samples, training steps, seeds và compute.
- D/G losses, logits và training stability.
- Latency, memory và throughput khi inference.

Báo mean/std qua nhiều training seeds nếu nguồn lực cho phép. GAN nhạy initialization; một run tốt không chứng minh cấu hình luôn ổn định.

### 10.6. Reproducibility

Lưu:

- Random seeds cho Python/NumPy/PyTorch và data sampler.
- Dataset version, preprocessing và augmentation config.
- Label mapping và condition encoder.
- G/D architecture, loss weights, optimizer và update ratio.
- Checkpoint, EMA state và training step.
- Evaluation code, feature extractor và sample generation seeds.

Để so sánh công bằng, ghi rõ có dùng EMA hay raw Generator khi tính metrics và tạo hình minh họa.

### 10.7. Data split theo source và identity

Nếu nhiều ảnh từ cùng một người, sản phẩm hoặc video, random image split có thể để cùng identity/source ở train và test. Khi mục tiêu là generalize sang identity mới, group split theo identity/source. Với conditional labels, đảm bảo từng split có support đủ cho các lớp cần đánh giá.

### 10.8. Chọn checkpoint

Không chọn checkpoint chỉ vì D/G loss đẹp. Có thể chọn theo validation FID, conditional accuracy dưới constraint diversity, hoặc một scorecard đa tiêu chí. Quy tắc chọn phải được định nghĩa trước khi xem test.

## 11. Ứng dụng và giới hạn

### 11.1. Class-conditional image generation

cGAN có thể tạo ảnh theo class ID, hỗ trợ data augmentation, prototyping hoặc tổng hợp dữ liệu hiếm. Synthetic samples không tự động tương đương real data; cần kiểm tra label fidelity, privacy, memorization và downstream utility trước khi dùng huấn luyện classifier.

### 11.2. Paired image-to-image translation

Trong paired translation, điều kiện có thể là ảnh nguồn \(x\), còn Generator tạo ảnh đích \(G(x)\). Pix2pix kết hợp conditional adversarial loss với reconstruction loss như L1:

\[
\mathcal L_G=
\mathcal L_{\mathrm{cGAN}}+
\lambda\|y-G(x)\|_1.
\]

Điều kiện không còn chỉ là class label; đây là structured input-to-output mapping. Cần cặp dữ liệu alignment đúng và đánh giá cả pixel/semantic quality.

### 11.3. Unpaired domain translation

Với dữ liệu không có cặp tương ứng, CycleGAN dùng hai generator và cycle consistency để học mapping giữa hai domain. Đây là conditional/domain translation có cấu trúc khác class-conditional GAN cơ bản. Cycle consistency không bảo đảm semantic identity trong mọi domain; cần kiểm tra content preservation.

### 11.4. Conditional audio generation

Condition có thể là text, phoneme sequence, speaker ID hoặc emotion/style embedding. Cần đánh giá intelligibility, speaker consistency, prosody và naturalness. Một speaker ID lookup không tự tổng quát hóa sang speaker chưa thấy; cần speaker representation có khả năng transfer.

### 11.5. Synthetic data augmentation

Generated samples có thể bổ sung lớp hiếm nhưng cũng có nguy cơ:

- Lặp lại training examples (memorization).
- Tạo artifact và label noise.
- Làm classifier học shortcut của Generator.
- Thay đổi class prior không phù hợp triển khai.

Đánh giá downstream model trên real held-out test, so real-only với real+synthetic và kiểm tra privacy/memorization.

### 11.6. Giới hạn theo điều kiện

Model chỉ điều khiển được những thuộc tính được biểu diễn và học từ training data. Nếu hai thuộc tính tương quan trong train (ví dụ class và background), cGAN có thể không tách được chúng. Cần dữ liệu đa dạng phá correlation hoặc thiết kế condition disentanglement.

### 11.7. Unseen class và domain shift

Class embedding học từ ID không biết cách biểu diễn class mới. Domain shift về camera, style, resolution hoặc population có thể làm realism và condition accuracy giảm. Đánh giá held-out classes/domains riêng nếu đó là yêu cầu sản phẩm; cân nhắc text/attribute condition hoặc fine-tuning.

### 11.8. Privacy và memorization

GAN có thể ghi nhớ hoặc tái tạo gần giống training samples, nhất là khi dataset nhỏ hoặc có duplicates. Kiểm tra nearest-neighbor similarity giữa generated và training images, membership inference risk và quyền sử dụng dữ liệu. Không coi synthetic data là ẩn danh mặc định.

### 11.9. Bias và misuse

Generated samples phản ánh bias trong training data và label taxonomy. Trước khi dùng trong sản phẩm, audit theo nhóm, nguồn và thuộc tính nhạy cảm phù hợp chính sách. Không dùng conditional generation để tạo dữ liệu giả mạo gây nhầm lẫn hoặc thay thế xác minh nguồn gốc.

## 12. Bài tập thực hành và tự đối chiếu

Các số liệu dưới đây được tạo để luyện tư duy, không phải kết quả benchmark.

### Bài 1 — Kích thước input sau concatenation

Generator nhận noise vector có 100 chiều và one-hot label của 10 lớp. Discriminator nhận ảnh grayscale 28×28 và cùng one-hot label.

1. Tính chiều input của Generator sau concatenation.
2. Tính chiều input của Discriminator sau flatten và concatenation.
3. Nếu thay one-hot bằng embedding 32 chiều, hai kích thước thay đổi thế nào?

### Bài 2 — Conditional objective

Viết cặp real/fake input mà Discriminator nhận trong cGAN. Giải thích tại sao Generator phải dùng cùng label \(y\) khi tạo fake sample và khi gọi Discriminator.

### Bài 3 — Gradient flow

Trong D update, code dùng `D(G(z, y).detach(), y)`. Trong G update, code dùng `D(G(z, y), y)`.

1. Vì sao D step cần detach?
2. Vì sao G step không được detach?
3. Điều gì xảy ra nếu Discriminator parameters bị đóng băng nhưng computation qua D vẫn được giữ?

### Bài 4 — Class-balanced sampling

Dataset có 10.000 ảnh: class A có 9.000 ảnh, class B có 1.000 ảnh. Một batch 100 ảnh được sample theo empirical prior.

1. Số ảnh A/B kỳ vọng trong batch là bao nhiêu?
2. Nếu sample class-balanced, số ảnh mỗi lớp kỳ vọng là bao nhiêu?
3. Nêu một lợi ích và một rủi ro của class-balanced sampling.

### Bài 5 — Conditional accuracy

Classifier độc lập dự đoán đúng 84 trong 100 generated samples theo nhãn yêu cầu. Tính conditional accuracy. Vì sao cần xem thêm confusion matrix theo class và classifier accuracy trên real held-out data?

### Bài 6 — Fidelity và conditional consistency

Model A có FID thấp hơn model B, nhưng conditional accuracy của A thấp hơn đáng kể. Bạn sẽ diễn giải kết quả thế nào? Chọn model chỉ dựa trên FID có hợp lý không?

### Bài 7 — Fixed noise, changed label

Bạn giữ latent vector \(z\) cố định, lần lượt yêu cầu class 0, 1 và 2. Mẫu sinh gần như giống hệt nhau. Hiện tượng này gợi ý vấn đề gì? Nêu hai cách chẩn đoán.

### Bài 8 — Mismatched real pairs

Một dataset multi-label có ảnh chứa cả chó và người. Bạn dùng ảnh có nhãn `dog` làm negative pair với nhãn `person`. Vì sao cách tạo negative này có thể sai? Đề xuất quy tắc tạo mismatched pairs.

### Bài 9 — cGAN hay AC-GAN?

Một Discriminator có source head real/fake và class head dự đoán nhãn ảnh. Đây là thiết kế nào? Khác cGAN chuẩn ở đâu? Generator nhận những tín hiệu loss nào?

### Bài 10 — Mode collapse theo lớp

Grid generated samples cho thấy class A đa dạng nhưng class B chỉ có một kiểu ảnh lặp lại. Nêu ít nhất bốn nguyên nhân có thể và ba phép đo/ablation để xác định nguyên nhân.

### Bài 11 — FID và sample count

Bạn so FID của hai model, nhưng model A được đánh giá bằng 5.000 ảnh còn model B bằng 500 ảnh. Vì sao kết luận có thể không công bằng? Hãy nêu protocol so sánh.

### Bài 12 — Thiết kế ablation

Bạn muốn xác định cải thiện conditional accuracy đến từ label embedding, projection discriminator hay auxiliary classifier. Thiết kế tối thiểu bốn run và nêu các yếu tố cần giữ cố định.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Generator: \(100+10=\boxed{110}\) chiều. Discriminator: \(28\cdot28+10=784+10=\boxed{794}\) chiều. Với embedding 32 chiều, Generator nhận \(100+32=\boxed{132}\), Discriminator nhận \(784+32=\boxed{816}\).

**Bài 2.** Real pair là \((x,y)\), fake pair là \((G(z,y),y)\). Cùng label giúp D đánh giá tính chân thực có điều kiện và G nhận gradient cho đúng yêu cầu. Nếu label dùng lúc sinh và lúc chấm khác nhau, objective không còn kiểm tra mẫu theo condition đã yêu cầu.

**Bài 3.** D step detach để gradient D không cập nhật G khi tối ưu D. G step cần giữ graph để gradient từ D truyền qua fake sample về G. Có thể đóng băng D parameters trong G step nhưng vẫn tính đạo hàm theo input; như vậy chỉ G được cập nhật.

**Bài 4.** Empirical prior: A \(=100(0.9)=90\), B \(=100(0.1)=10\). Balanced: kỳ vọng 50 A và 50 B. Lợi ích là lớp hiếm nhận nhiều update hơn; rủi ro là oversample ít ảnh B, gây memorization và thay đổi condition prior so với dữ liệu triển khai.

**Bài 5.** Conditional accuracy \(=84/100=\boxed{84\%}\). Confusion matrix cho biết lớp nào bị nhầm; real held-out accuracy cho biết evaluator có đủ năng lực phân loại các lớp đó hay không. Một classifier yếu có thể làm conditional metric sai lệch.

**Bài 6.** A có fidelity theo feature distribution tốt hơn theo FID nhưng điều khiển nhãn kém hơn. Chọn model phải xét cả fidelity, diversity, conditional consistency và mục tiêu ứng dụng; FID đơn lẻ không đủ.

**Bài 7.** G có thể bỏ qua condition hoặc condition injection quá yếu. Kiểm tra classifier độc lập trên generated labels; so sánh fixed-z label sweep; đo feature distances giữa outputs khi đổi y; audit label mapping và D condition pathway.

**Bài 8.** Ảnh chứa cả chó và người nên cả hai labels đều đúng; dùng `person` làm negative sẽ gán nhãn sai cho real image. Chỉ tạo mismatch khi metadata xác nhận label loại trừ lẫn nhau hoặc dùng taxonomy/annotation policy đủ rõ.

**Bài 9.** Đây là AC-GAN. cGAN chuẩn đưa \(y\) vào D để chấm real/fake có điều kiện; AC-GAN thêm class head dự đoán nhãn từ ảnh. Generator nhận adversarial source loss và class classification loss (với trọng số đã chọn).

**Bài 10.** Nguyên nhân có thể: class B ít dữ liệu, batch imbalance, D quá mạnh với B, label mapping/conditioning lỗi, class B đa dạng thấp hoặc objective/augmentation không phù hợp. Đo sample counts và conditional accuracy theo class; tính intra-class diversity; thử balanced sampling; ablation condition injection hoặc loss theo lớp.

**Bài 11.** FID có sampling variance và phụ thuộc sample count; 500 mẫu có thể cho estimate nhiễu hơn 5.000 mẫu. Dùng cùng số mẫu đủ lớn cho mọi model, cùng preprocessing/feature extractor, nhiều seeds và báo uncertainty.

**Bài 12.** Ví dụ R0 one-hot concat + baseline D; R1 chỉ thay G label embedding; R2 giữ G embedding và đổi D sang projection; R3 giữ kiến trúc R2 rồi thêm auxiliary classifier loss. Giữ dataset split, G capacity gần tương đương, optimizer budget, class sampling, sample count và evaluator cố định. Báo conditional accuracy, FID, diversity và metrics theo lớp để thấy trade-off.

</details>

## 13. Checklist triển khai Conditional GAN

- [ ] Định nghĩa rõ condition: categorical, multi-label, continuous, text hay structured input.
- [ ] Label mapping và schema được version hóa, kiểm tra range/dtype.
- [ ] Condition được đưa vào Generator và Discriminator theo kiến trúc đã mô tả.
- [ ] Real samples ghép đúng labels; fake samples dùng đúng condition.
- [ ] Mismatched pairs chỉ tạo khi nhãn thực sự loại trừ nhau.
- [ ] D step detach fake; G step giữ gradient qua Discriminator.
- [ ] Loss type (BCE/logistic, hinge hoặc objective khác) nhất quán với output D.
- [ ] Class imbalance và sampling prior được ghi lại.
- [ ] Theo dõi loss, logits, gradient norms và fixed latent/label grids.
- [ ] Đánh giá fidelity, diversity và conditional consistency riêng biệt.
- [ ] Báo FID/IS với sample count, preprocessing và feature extractor rõ ràng.
- [ ] Có classifier độc lập và confusion matrix theo class.
- [ ] Kiểm tra mode collapse theo class, shortcut và label leakage.
- [ ] Split theo identity/source/time nếu dữ liệu có tương quan.
- [ ] So sánh với unconditional GAN và các conditioning baselines.
- [ ] Lưu Generator, Discriminator, EMA (nếu có), optimizer và training config.
- [ ] Lưu label mapping, preprocessing, class prior và checkpoint selection rule.
- [ ] Audit memorization, privacy, bias và downstream utility trước khi dùng synthetic data.

**Kết luận:** Conditional GAN mở rộng GAN bằng cách học phân phối dữ liệu có điều kiện \(p(x\mid y)\), nhờ đó người dùng có thể yêu cầu mẫu theo nhãn hoặc thuộc tính. Hiệu quả phụ thuộc cách đưa condition vào Generator và Discriminator, objective đối kháng, phân phối nhãn và dynamics huấn luyện. Một cGAN tốt phải đồng thời tạo mẫu chân thực, đa dạng và đúng điều kiện. FID hay classifier accuracy riêng lẻ đều chưa đủ; cần đánh giá theo lớp, kiểm tra mode collapse/shortcut, so baseline và giữ quy trình calibration/evaluation độc lập. Khi triển khai, label mapping, preprocessing, checkpoint và điều kiện inference phải được lưu cùng model để kết quả có thể tái lập.

