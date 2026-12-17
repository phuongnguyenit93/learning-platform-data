# Noise schedule, timestep embedding và ảnh hưởng đến huấn luyện

Trong mô hình khuếch tán (diffusion model), quá trình sinh dữ liệu được xây dựng bằng cách học đảo ngược một quá trình thêm nhiễu. Hai thành phần điều khiển cách mô hình học phép đảo ngược là **noise schedule** và **timestep embedding**.

Noise schedule quy định lượng nhiễu được thêm vào dữ liệu ở từng bước thời gian. Timestep embedding truyền thông tin về bước nhiễu hiện tại vào mạng khử nhiễu, để cùng một kiến trúc có thể xử lý mẫu từ gần sạch đến gần như nhiễu Gaussian thuần. Hai thành phần này ảnh hưởng trực tiếp đến độ khó của các ví dụ huấn luyện, phân bố signal-to-noise ratio (SNR), gradient và chất lượng mẫu sinh.

Bài học thuộc chương **Mô hình khuếch tán** của mô-đun **AI_DEEP_LEARNING**. Nội dung tập trung vào noise schedule, timestep embedding và ảnh hưởng đến huấn luyện, với các công thức DDPM và ví dụ PyTorch có thể dùng làm nền tảng cho một denoiser dạng U-Net.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả forward diffusion process và vai trò của beta, alpha, alpha-bar.
2. Suy ra phân phối trực tiếp của \(x_t\) theo \(x_0\).
3. Giải thích signal-to-noise ratio và log-SNR theo timestep.
4. Phân biệt linear beta schedule, cosine schedule và các cách thiết kế lịch nhiễu khác.
5. Giải thích noise schedule ảnh hưởng đến độ khó và phân bố ví dụ huấn luyện như thế nào.
6. Phân biệt số bước diffusion khi huấn luyện với số bước sampling khi suy luận.
7. Giải thích sinusoidal, learned và Fourier timestep embeddings.
8. Đưa timestep embedding vào residual blocks hoặc U-Net bằng phép cộng hay scale-shift conditioning.
9. Kết nối schedule và embedding với epsilon-prediction, x0-prediction và v-prediction.
10. Cài đặt schedule, q-sampling và timestep embedding bằng PyTorch.
11. Nhận diện lỗi thường gặp về indexing, broadcasting, normalization và loss weighting.
12. Thiết kế thí nghiệm so sánh schedule và embedding có kiểm soát.

## 2. Bài toán khuếch tán và ký hiệu

### 2.1. Forward process

Giả sử dữ liệu sạch là \(x_0\), được lấy từ phân phối dữ liệu \(q(x_0)\). Forward process thêm nhiễu Gaussian từng bước:

\[
q(x_t\mid x_{t-1})
=
\mathcal{N}
\left(
x_t;\sqrt{\alpha_t}x_{t-1},\beta_t I
\right).
\]

Trong đó:

\[
\beta_t\in(0,1),\qquad \alpha_t=1-\beta_t.
\]

- \(\beta_t\): variance của nhiễu được thêm ở bước \(t\).
- \(\alpha_t\): phần tín hiệu được giữ lại ở bước đó.
- \(I\): ma trận đơn vị có kích thước phù hợp với dữ liệu.

Khi lặp qua nhiều bước, tín hiệu ban đầu giảm dần và nhiễu tích lũy. Nếu chọn lịch phù hợp, ở bước cuối \(x_T\) gần với Gaussian noise chuẩn, giúp quá trình sinh bắt đầu từ một phân phối đơn giản.

### 2.2. Tích lũy alpha

Định nghĩa tích lũy:

\[
\bar{\alpha}_t=\prod_{s=1}^{t}\alpha_s.
\]

Khi \(t\) tăng, \(\bar{\alpha}_t\) thường giảm. Đại lượng này cho biết phần tín hiệu ban đầu còn lại sau nhiều bước khuếch tán.

Với lịch chỉ số bắt đầu từ \(t=1\):

\[
\bar{\alpha}_0=1.
\]

Trong code, nhiều implementation lưu tensor beta có chỉ số Python từ 0 đến \(T-1\), tương ứng với các bước toán học từ 1 đến \(T\). Cần thống nhất quy ước này để tránh lệch một bước khi lấy hệ số.

### 2.3. Phân phối trực tiếp từ dữ liệu sạch

Từ tính chất của Gaussian, có thể viết phân phối \(x_t\) trực tiếp theo \(x_0\):

\[
q(x_t\mid x_0)
=
\mathcal{N}
\left(
x_t;
\sqrt{\bar{\alpha}_t}x_0,
(1-\bar{\alpha}_t)I
\right).
\]

Dùng reparameterization, ta lấy:

\[
\boxed{
x_t=
\sqrt{\bar{\alpha}_t}x_0
+
\sqrt{1-\bar{\alpha}_t}\epsilon,
\qquad
\epsilon\sim\mathcal{N}(0,I)
}
\]

Đây là công thức quan trọng trong huấn luyện DDPM. Thay vì mô phỏng toàn bộ \(t\) bước thêm nhiễu cho mỗi mẫu, ta có thể lấy trực tiếp một timestep \(t\), lấy noise \(\epsilon\), rồi tính \(x_t\) từ \(x_0\).

### 2.4. Signal và noise trong \(x_t\)

Trong công thức:

\[
x_t=
\underbrace{\sqrt{\bar{\alpha}_t}x_0}_{\text{signal}}
+
\underbrace{\sqrt{1-\bar{\alpha}_t}\epsilon}_{\text{noise}},
\]

hệ số \(\sqrt{\bar{\alpha}_t}\) điều khiển biên độ tín hiệu gốc, còn \(\sqrt{1-\bar{\alpha}_t}\) điều khiển biên độ nhiễu.

- Khi \(t\) nhỏ, \(\bar{\alpha}_t\) thường gần 1: \(x_t\) còn nhiều cấu trúc của \(x_0\).
- Khi \(t\) lớn, \(\bar{\alpha}_t\) nhỏ: \(x_t\) bị nhiễu mạnh.
- Khi \(\bar{\alpha}_t\) rất gần 0, \(x_t\) gần Gaussian noise và ít thông tin về mẫu gốc.

Mô hình khử nhiễu cần hoạt động trên toàn dải mức nhiễu mà nó được huấn luyện để xử lý.

## 3. Noise schedule

### 3.1. Noise schedule là gì?

Noise schedule là quy tắc chọn dãy \(\beta_1,\ldots,\beta_T\), hoặc tương đương chọn dãy \(\bar{\alpha}_t\). Schedule quyết định tốc độ tín hiệu bị phá hủy và SNR thay đổi theo timestep.

Hai lịch có cùng số bước \(T\) vẫn có thể tạo ra quá trình huấn luyện khác nhau đáng kể nếu lượng nhiễu được phân bổ khác nhau theo thời gian.

### 3.2. Linear beta schedule

Linear schedule chọn beta tăng tuyến tính từ \(\beta_{\min}\) đến \(\beta_{\max}\):

\[
\beta_t
=
\beta_{\min}
+
\frac{t-1}{T-1}
(\beta_{\max}-\beta_{\min}).
\]

Ví dụ thường gặp trong một cấu hình DDPM cơ bản là:

\[
\beta_{\min}=10^{-4},
\qquad
\beta_{\max}=0.02,
\qquad T=1000.
\]

Đây là một điểm khởi đầu, không phải giá trị tối ưu phổ quát. Cấu hình cần được xét cùng dữ liệu, số bước, cách chuẩn hóa và prediction parameterization.

Đặc điểm của linear beta schedule:

- Beta tăng đều theo timestep.
- Noise variance mỗi bước tăng dần.
- Tích lũy \(\bar{\alpha}_t\) không tuyến tính.
- Với một số dữ liệu ảnh độ phân giải nhỏ, lịch tuyến tính là baseline hữu ích.

Một hạn chế là signal có thể suy giảm tương đối nhanh ở một phần dải timestep. Với dữ liệu hoặc cấu hình khác, lịch này có thể phân bổ mức nhiễu chưa tối ưu.

### 3.3. Cosine schedule

Cosine schedule thường định nghĩa trực tiếp đường cong \(\bar{\alpha}_t\), sau đó suy ra beta:

\[
f(t)=
\cos^2
\left(
\frac{t/T+s}{1+s}\frac{\pi}{2}
\right),
\]

\[
\bar{\alpha}_t=
\frac{f(t)}{f(0)},
\]

và:

\[
\boxed{
\beta_t=
1-\frac{\bar{\alpha}_t}{\bar{\alpha}_{t-1}}
}
\]

Sau khi tính, beta thường được clip để tránh giá trị quá gần 1 gây vấn đề số học. \(s\) là offset nhỏ để tránh vùng đầu lịch có thay đổi quá gắt.

Cosine schedule phân bổ sự suy giảm tín hiệu theo đường cong cosine. Trong nhiều thiết lập, nó giữ được nhiều thông tin ở một phần đầu quá trình và tạo chuyển tiếp mượt hơn so với linear beta. Hiệu quả thực tế vẫn phụ thuộc dữ liệu và cách huấn luyện.

### 3.4. Quadratic, sigmoid và các lịch khác

Ngoài linear và cosine, có thể thiết kế beta hoặc log-SNR bằng các hàm khác:

- Quadratic: beta tăng theo một đường cong bậc hai.
- Sigmoid: thay đổi chậm ở hai đầu và nhanh hơn ở vùng giữa.
- Log-SNR schedule: thiết kế trực tiếp quỹ đạo log signal-to-noise ratio.
- Learned schedule: một số phương pháp cho phép học hoặc tối ưu tham số của lịch nhiễu.

Không có schedule nào luôn tốt nhất. Cần so sánh trên cùng dữ liệu, cùng kiến trúc denoiser, cùng ngân sách huấn luyện và cùng protocol sampling/evaluation.

### 3.5. So sánh trực giác

| Đặc điểm | Linear beta | Cosine alpha-bar | Schedule khác |
|---|---|---|---|
| Đại lượng thiết kế trực tiếp | Beta | Tích lũy alpha | Beta, alpha-bar hoặc log-SNR |
| Hình dạng | Beta tăng tuyến tính | Signal decay theo cosine | Phụ thuộc hàm chọn |
| Ưu điểm | Đơn giản, dễ tái lập | Điều chỉnh tiến trình signal decay | Có thể phù hợp với miền cụ thể |
| Lưu ý | Không đảm bảo SNR phân bổ tối ưu | Cần discretize và clip beta | Cần kiểm tra tính ổn định và hiệu quả |

### 3.6. Điều kiện hợp lệ của schedule

Một lịch beta dùng trong DDPM cần bảo đảm:

\[
0<\beta_t<1,\qquad 0<\alpha_t<1.
\]

Khi đó:

\[
1\geq\bar{\alpha}_1>\bar{\alpha}_2>\cdots>\bar{\alpha}_T>0
\]

với lịch có beta dương. Trong thực tế, giá trị có thể được clip để tránh underflow hoặc phương sai gần 0.

Nếu beta vượt ngoài miền hợp lệ, alpha có thể bằng 0 hoặc âm, làm căn bậc hai và phân phối Gaussian không còn hợp lệ. Nếu beta quá nhỏ ở mọi bước, cuối quá trình có thể vẫn còn quá nhiều tín hiệu và \(x_T\) chưa gần prior noise như mong muốn.

## 4. Signal-to-noise ratio và log-SNR

### 4.1. SNR theo timestep

Với công thức forward process, SNR có thể định nghĩa:

\[
\boxed{
\operatorname{SNR}(t)
=
\frac{\bar{\alpha}_t}
{1-\bar{\alpha}_t}
}
\]

Biểu thức này dùng quy ước signal có phương sai chuẩn hóa xấp xỉ 1. Nếu dữ liệu đầu vào có phương sai khác đáng kể, SNR theo năng lượng thực tế còn phụ thuộc phương sai của \(x_0\); vì vậy preprocessing và cách định nghĩa SNR cần được ghi rõ.

SNR cao nghĩa là tín hiệu gốc chiếm ưu thế; SNR thấp nghĩa là nhiễu chiếm ưu thế.

- Timestep đầu: SNR thường cao.
- Timestep giữa: signal và noise cùng có ảnh hưởng.
- Timestep cuối: SNR thấp, mẫu gần noise.

SNR giúp diễn giải schedule dễ hơn chỉ nhìn beta. Beta là lượng nhiễu từng bước, còn SNR thể hiện tỷ lệ signal/noise tích lũy đến timestep đó.

### 4.2. Log-SNR

Có thể dùng log-SNR:

\[
\lambda_t=
\log\operatorname{SNR}(t)
=
\log\bar{\alpha}_t
-
\log(1-\bar{\alpha}_t).
\]

Log-SNR biểu diễn dải SNR rất rộng trên một thang dễ phân tích hơn. Nhiều cách tham số hóa diffusion hiện đại dùng log-SNR hoặc biến đổi liên quan để mô tả noise level.

### 4.3. Vì sao SNR ảnh hưởng độ khó?

Ở SNR cao, denoiser quan sát được nhiều cấu trúc gốc. Nhiệm vụ có thể gần với loại bỏ một lượng nhiễu nhỏ.

Ở SNR thấp, tín hiệu gốc bị che mạnh. Mô hình phải suy luận cấu trúc hợp lý từ ít thông tin hơn và prior đã học.

Ở vùng SNR trung bình, mô hình cần kết hợp thông tin còn lại trong \(x_t\) với cấu trúc dữ liệu đã học. Một số chi tiết có thể khó phục hồi chính xác vì nhiều mẫu sạch khác nhau có thể phù hợp với cùng quan sát nhiễu.

### 4.4. Schedule quyết định phân bố độ khó của batch

Trong huấn luyện DDPM phổ biến, timestep được lấy ngẫu nhiên, thường là uniform trên các bước rời rạc:

\[
t\sim\operatorname{Uniform}\{1,\ldots,T\}.
\]

Điều đó không có nghĩa SNR được lấy uniform. Schedule phi tuyến làm cho các timestep phân bố đều nhưng mức SNR tương ứng không phân bố đều.

Do đó, schedule ảnh hưởng:

- Tần suất mô hình gặp các vùng SNR khác nhau.
- Độ khó trung bình của nhiệm vụ dự đoán noise.
- Độ lớn và phương sai gradient.
- Mức đóng góp của từng timestep vào tổng loss.
- Khả năng học chi tiết ở mức nhiễu thấp và cấu trúc tổng thể ở mức nhiễu cao.

Nếu thay schedule mà giữ cách lấy t uniform, phân phối các bài toán denoising mà mạng thấy trong huấn luyện cũng thay đổi.

### 4.5. Noise schedule và loss weighting

Một objective epsilon-prediction cơ bản:

\[
\mathcal{L}_{\mathrm{simple}}
=
\mathbb{E}_{x_0,\epsilon,t}
\left[
\left\|
\epsilon-
\epsilon_\theta(x_t,t)
\right\|_2^2
\right].
\]

Objective này thường lấy trung bình qua timestep. Tuy nhiên, các timestep có SNR khác nhau và có thể đóng góp gradient khác nhau.

Có thể áp dụng trọng số:

\[
\mathcal{L}
=
\mathbb{E}_{x_0,\epsilon,t}
\left[
w(t)
\left\|
\epsilon-
\epsilon_\theta(x_t,t)
\right\|_2^2
\right].
\]

\(w(t)\) điều chỉnh tầm quan trọng của từng noise level. Một số phương pháp dùng SNR-based weighting hoặc clipping để cân bằng các vùng timestep. Không nên chọn trọng số chỉ để giảm một loss log; cần đánh giá chất lượng sinh và độ ổn định.

### 4.6. Số bước T và chất lượng biểu diễn noise

T lớn tạo nhiều mức nhiễu rời rạc hơn, có thể giúp mô tả quá trình liên tục mịn hơn nhưng tăng chi phí lưu schedule và sampling nếu dùng đầy đủ các bước. T nhỏ làm quá trình rời rạc thô hơn, mỗi bước có thể cần thay đổi nhiễu mạnh hơn.

Tăng T không tự động làm mô hình tốt hơn. Cần xét:

- Compute budget khi huấn luyện.
- Số bước sampling khi inference.
- Kiến trúc denoiser và embedding.
- Chất lượng schedule ở từng noise level.
- Cách chọn timestep khi train và khi sample.

## 5. Timestep embedding

### 5.1. Vì sao mạng cần biết timestep?

Denoiser thường học:

\[
\epsilon_\theta(x_t,t)
\]

hoặc một mục tiêu khác như \(x_0\) hay \(v\). Cùng một cấu trúc \(x_t\) có thể cần cách xử lý khác nhau tùy noise level.

Ví dụ:

- Với noise nhẹ, mô hình cần tinh chỉnh chi tiết và loại bỏ nhiễu nhỏ.
- Với noise mạnh, mô hình cần dựa nhiều hơn vào cấu trúc thống kê đã học.
- Ở mức noise trung gian, mô hình cần cân bằng giữa tín hiệu quan sát và prior dữ liệu.

Nếu không truyền timestep, mạng phải suy đoán noise level chỉ từ \(x_t\). Điều này làm bài toán khó hơn và có thể khiến cùng một denoiser không thích nghi tốt với toàn dải nhiễu.

Timestep embedding biến chỉ số \(t\) thành vector đặc trưng, rồi đưa vector đó vào các tầng của denoiser.

### 5.2. Sinusoidal embedding

Một cách phổ biến là sinusoidal embedding, tương tự ý tưởng positional encoding:

\[
e_{2i}(t)=
\sin\left(
\frac{t}{10000^{2i/d}}
\right),
\]

\[
e_{2i+1}(t)=
\cos\left(
\frac{t}{10000^{2i/d}}
\right).
\]

Trong đó \(d\) là embedding dimension và \(i\) là chỉ số tần số. Các thành phần có tần số khác nhau giúp biểu diễn timestep ở nhiều thang.

Ưu điểm:

- Không cần học bảng embedding cho mọi timestep.
- Có cấu trúc liên tục theo t.
- Dễ tính cho timestep chưa thấy trong tập chỉ số rời rạc.
- Chi phí tính toán thấp.

Sau sinusoidal embedding, thường dùng một MLP để biến đổi thành vector có số chiều phù hợp với residual blocks.

### 5.3. Learned timestep embedding

Một cách khác là học một vector riêng cho mỗi timestep:

\[
e_t=\operatorname{Embedding}(t).
\]

Ưu điểm là mạng có thể học representation linh hoạt cho từng noise level. Hạn chế là cần số embedding tương ứng với tập timestep và khả năng nội suy sang timestep mới không tự nhiên như embedding liên tục.

Với timestep rời rạc cố định, learned embedding có thể hoạt động tốt. Nếu cần thay đổi số bước hoặc dùng continuous-time conditioning, cần cân nhắc cách biểu diễn khác.

### 5.4. Fourier features và embedding theo noise level

Thay vì chỉ embed integer timestep, có thể embed đại lượng liên tục như:

- \(t/T\), timestep đã chuẩn hóa.
- \(\sigma_t\), noise standard deviation.
- \(\log \sigma_t\).
- \(\log\operatorname{SNR}(t)\).

Fourier features ánh xạ scalar noise level qua nhiều tần số sin/cos. Cách này có thể giúp mạng mô hình hóa thay đổi theo noise level liên tục.

Điểm quan trọng là embedding phải nhất quán với schedule: nếu thay schedule nhưng vẫn dùng cùng chỉ số t, cùng t có thể tương ứng với SNR khác. Dùng log-SNR hoặc noise scale có thể làm conditioning phản ánh mức nhiễu thực tế trực tiếp hơn, tùy thiết kế.

### 5.5. MLP sau embedding

Timestep embedding thường được đưa qua MLP:

\[
h_t=\operatorname{MLP}(e(t)).
\]

MLP học phép biến đổi phi tuyến từ biểu diễn tĩnh sang conditioning vector phù hợp với các block trong U-Net.

Ví dụ, embedding 128 chiều có thể qua Linear → SiLU → Linear để tạo vector 512 chiều. Kích thước thực tế phụ thuộc base channel và cấu hình U-Net.

### 5.6. Tích hợp timestep vào residual block

Một cách đơn giản là cộng projection của timestep embedding vào hidden feature:

\[
h'=h+W_t h_t.
\]

Với feature map ảnh, vector embedding được chiếu thành số kênh rồi broadcast theo chiều cao/rộng.

Một cách linh hoạt hơn là scale-shift conditioning (FiLM-like):

\[
\operatorname{Norm}(h)\odot(1+\gamma(h_t))+\beta(h_t).
\]

Ở đây \(\gamma\) điều khiển scale và \(\beta\) điều khiển shift của activation. Timestep có thể được đưa vào nhiều residual blocks ở các độ phân giải khác nhau để U-Net thích nghi với noise level trong toàn mạng.

### 5.7. Timestep embedding trong U-Net

~~~text
Timestep t
   │
   ▼
Sinusoidal / Fourier embedding
   │
   ▼
     MLP
   │
   ├──────────────┬──────────────┐
   ▼              ▼              ▼
Down block 1   Middle block   Up block 1
   │              │              │
   ▼              ▼              ▼
Down block 2   Residual block  Up block 2
   │                             │
   └──────── Skip connections ──┘
                 │
                 ▼
            Noise prediction
~~~

U-Net nhận noisy sample \(x_t\) qua nhánh dữ liệu và timestep embedding qua nhánh conditioning. Hai luồng tương tác trong residual blocks.

### 5.8. Embedding không phải là noise schedule

Hai khái niệm có vai trò khác nhau:

- Noise schedule quy định \(x_t\) được tạo ra như thế nào và noise level ứng với từng timestep.
- Timestep embedding biểu diễn timestep hoặc noise level để denoiser biết cách xử lý \(x_t\).

Embedding tốt không thể bù hoàn toàn cho schedule không phù hợp. Ngược lại, schedule tốt cũng không giúp denoiser thích nghi nếu thông tin timestep không được truyền đúng hoặc bị bỏ qua.

## 6. Kết hợp schedule, embedding và prediction target

### 6.1. Epsilon prediction

DDPM thường huấn luyện mạng dự đoán noise đã thêm:

\[
\epsilon_\theta(x_t,t)\approx\epsilon.
\]

Loss đơn giản:

\[
\mathcal{L}_{\epsilon}
=
\mathbb{E}_{x_0,\epsilon,t}
\left[
\|\epsilon-\epsilon_\theta(x_t,t)\|_2^2
\right].
\]

Trong đó \(x_t\) được tạo bằng schedule. Mạng nhận cả \(x_t\) và timestep embedding.

### 6.2. Predict x0

Một số mô hình dự đoán trực tiếp dữ liệu sạch:

\[
x_{0,\theta}(x_t,t)\approx x_0.
\]

Sau đó có thể suy ra noise dự đoán:

\[
\hat{\epsilon}
=
\frac{x_t-\sqrt{\bar{\alpha}_t}\hat{x}_0}
{\sqrt{1-\bar{\alpha}_t}}.
\]

Khi \(\bar{\alpha}_t\) gần 1, mẫu số nhỏ nên phép chuyển đổi có thể nhạy với sai số số học. Cần lựa chọn parameterization và loss phù hợp với dải noise.

### 6.3. v-prediction

Một parameterization khác dự đoán:

\[
v=
\sqrt{\bar{\alpha}_t}\epsilon
-
\sqrt{1-\bar{\alpha}_t}x_0.
\]

Với:

\[
x_t=
\sqrt{\bar{\alpha}_t}x_0+
\sqrt{1-\bar{\alpha}_t}\epsilon,
\]

ta có thể khôi phục:

\[
x_0=
\sqrt{\bar{\alpha}_t}x_t
-
\sqrt{1-\bar{\alpha}_t}v,
\]

\[
\epsilon=
\sqrt{1-\bar{\alpha}_t}x_t
+
\sqrt{\bar{\alpha}_t}v.
\]

v-prediction thay đổi target mà mạng học, có thể tạo đặc tính tối ưu khác qua dải SNR. Không nên đổi target mà giữ nguyên cách diễn giải loss hoặc sampling equations một cách máy móc.

### 6.4. Schedule ảnh hưởng target và loss như thế nào?

Cùng một schedule, epsilon, x0 và v targets có quan hệ toán học nhưng scale và độ nhạy với timestep khác nhau. Cùng một loss MSE cũng có thể nhấn mạnh vùng SNR khác nhau tùy target.

Khi thử nghiệm, phải ghi rõ:

- Schedule và số bước T.
- Prediction target: epsilon, x0 hay v.
- Timestep sampling distribution.
- Loss weighting.
- Embedding type và cách inject vào U-Net.

Nếu chỉ đổi schedule nhưng không xem xét loss weighting, có thể vô tình thay đổi đáng kể đóng góp của từng noise level.

## 7. Phân biệt training schedule và inference sampling

### 7.1. Training schedule

Training schedule xác định các hệ số forward process dùng để tạo noisy training sample \(x_t\). Đây là phân phối bài toán mà denoiser được huấn luyện trên.

### 7.2. Sampling timesteps

Khi sinh dữ liệu, sampler có thể đi qua toàn bộ T bước hoặc chọn một tập con timestep. Ví dụ, mô hình huấn luyện với 1.000 bước có thể được lấy mẫu bằng số bước ít hơn thông qua DDIM hoặc solver phù hợp.

Việc giảm số bước sampling là thay đổi cách giải quá trình đảo ngược khi inference. Nó không có nghĩa training schedule ban đầu đã bị thay đổi.

### 7.3. Vì sao cần phân biệt?

Nếu dùng timestep subset hoặc solver khác, cần ánh xạ đúng các hệ số alpha-bar và noise level của những bước được chọn. Không thể tùy tiện đánh số lại timestep rồi truyền embedding như thể schedule vẫn giống cũ.

Nếu embedding được xây dựng từ integer timestep, cần truyền đúng timestep gốc hoặc đúng noise-level representation mà model đã học. Sai ánh xạ làm conditioning lệch khỏi noisy sample.

## 8. Cài đặt noise schedule bằng PyTorch

### 8.1. Linear beta schedule

~~~python
import torch


def linear_beta_schedule(
    timesteps: int,
    beta_start: float = 1e-4,
    beta_end: float = 2e-2,
):
    if timesteps < 2:
        raise ValueError("timesteps phải >= 2")
    if not (0.0 < beta_start < beta_end < 1.0):
        raise ValueError("Cần 0 < beta_start < beta_end < 1")

    return torch.linspace(
        beta_start,
        beta_end,
        timesteps,
        dtype=torch.float32,
    )


betas = linear_beta_schedule(timesteps=1000)
print(betas.shape, betas[0].item(), betas[-1].item())
~~~

### 8.2. Cosine beta schedule

~~~python
import math
import torch


def cosine_beta_schedule(timesteps: int, offset: float = 0.008):
    if timesteps < 2:
        raise ValueError("timesteps phải >= 2")

    steps = torch.arange(
        timesteps + 1,
        dtype=torch.float64,
    )
    time = steps / timesteps

    alpha_bar = torch.cos(
        ((time + offset) / (1.0 + offset)) * math.pi / 2
    ) ** 2

    alpha_bar = alpha_bar / alpha_bar[0]

    betas = 1.0 - alpha_bar[1:] / alpha_bar[:-1]
    return betas.clamp(min=1e-5, max=0.999).float()


betas = cosine_beta_schedule(timesteps=1000)
print(betas.shape, betas.min().item(), betas.max().item())
~~~

Cosine schedule được tạo từ alpha-bar rồi suy ra beta rời rạc. Clipping giúp tránh beta bằng hoặc quá gần 1. Cần ghi lại offset và clipping khi tái lập thí nghiệm.

### 8.3. Tính alpha và alpha-bar

~~~python
def make_diffusion_coefficients(betas):
    alphas = 1.0 - betas
    alpha_bars = torch.cumprod(alphas, dim=0)
    alpha_bars_prev = torch.cat(
        [torch.ones(1, dtype=alpha_bars.dtype, device=alpha_bars.device), alpha_bars[:-1]]
    )

    return {
        "betas": betas,
        "alphas": alphas,
        "alpha_bars": alpha_bars,
        "alpha_bars_prev": alpha_bars_prev,
        "sqrt_alpha_bars": torch.sqrt(alpha_bars),
        "sqrt_one_minus_alpha_bars": torch.sqrt(1.0 - alpha_bars),
    }


coefficients = make_diffusion_coefficients(
    cosine_beta_schedule(1000)
)
~~~

### 8.4. Lấy hệ số theo batch timestep

Trong một batch, mỗi mẫu có thể có timestep khác nhau. Hàm extract lấy hệ số tương ứng và reshape để broadcast với tensor dữ liệu:

~~~python
def extract(values, timesteps, x_shape):
    """
    values: tensor có shape [T]
    timesteps: tensor long có shape [batch]
    x_shape: shape của noisy input
    """
    selected = values.to(timesteps.device).gather(0, timesteps)
    reshape_dims = (timesteps.shape[0],) + (1,) * (len(x_shape) - 1)
    return selected.reshape(reshape_dims)
~~~

Với ảnh có shape [B,C,H,W], kết quả có shape [B,1,1,1]. Với vector [B,D], kết quả có shape [B,1]. Broadcasting khi đó áp dụng hệ số riêng cho từng mẫu.

### 8.5. Tạo noisy sample x_t

~~~python
def q_sample(x0, timesteps, coefficients, noise=None):
    if noise is None:
        noise = torch.randn_like(x0)

    sqrt_alpha_bar = extract(
        coefficients["sqrt_alpha_bars"],
        timesteps,
        x0.shape,
    )
    sqrt_one_minus_alpha_bar = extract(
        coefficients["sqrt_one_minus_alpha_bars"],
        timesteps,
        x0.shape,
    )

    return sqrt_alpha_bar * x0 + sqrt_one_minus_alpha_bar * noise


# Ví dụ với batch ảnh đã chuẩn hóa.
x0 = torch.randn(8, 3, 32, 32)
t = torch.randint(0, 1000, (8,), dtype=torch.long)

x_t = q_sample(x0, t, coefficients)
print(x0.shape, t.shape, x_t.shape)
~~~

Code dùng chỉ số timestep từ 0 đến T-1. Phần tử index 0 tương ứng bước diffusion đầu tiên, không phải trạng thái sạch \(x_0\). Trạng thái sạch được truyền riêng qua tensor x0.

## 9. Cài đặt timestep embedding

### 9.1. Sinusoidal embedding

~~~python
import math
import torch
import torch.nn.functional as F


def sinusoidal_timestep_embedding(timesteps, embedding_dim, max_period=10000):
    """
    timesteps: tensor [batch], có thể là float hoặc integer
    output: tensor [batch, embedding_dim]
    """
    half_dim = embedding_dim // 2

    denominator = max(half_dim - 1, 1)
    frequencies = torch.exp(
        -math.log(max_period)
        * torch.arange(
            half_dim,
            device=timesteps.device,
            dtype=torch.float32,
        )
        / denominator
    )

    angles = timesteps.float().unsqueeze(1) * frequencies.unsqueeze(0)
    embedding = torch.cat(
        [torch.sin(angles), torch.cos(angles)],
        dim=1,
    )

    if embedding_dim % 2 == 1:
        embedding = F.pad(embedding, (0, 1))

    return embedding


t = torch.tensor([0, 10, 500, 999])
emb = sinusoidal_timestep_embedding(t, embedding_dim=128)

print(emb.shape)
~~~

Nếu muốn embedding theo normalized timestep hoặc log-SNR, hãy truyền scalar tương ứng thay cho integer timestep và giữ cùng quy ước trong toàn bộ train/inference pipeline.

### 9.2. MLP cho timestep embedding

~~~python
import torch.nn as nn


class TimeEmbedding(nn.Module):
    def __init__(self, embedding_dim=128, hidden_dim=512):
        super().__init__()

        self.embedding_dim = embedding_dim
        self.mlp = nn.Sequential(
            nn.Linear(embedding_dim, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, hidden_dim),
        )

    def forward(self, timesteps):
        base = sinusoidal_timestep_embedding(
            timesteps,
            self.embedding_dim,
        )
        return self.mlp(base)


time_embedding = TimeEmbedding(embedding_dim=128, hidden_dim=512)
time_features = time_embedding(torch.tensor([10, 100, 900]))
print(time_features.shape)
~~~

### 9.3. Tích hợp scale-shift vào residual block

Đây là minh họa cách conditioning vector tạo scale và shift cho feature map:

~~~python
import torch.nn as nn


class TimeConditionedBlock(nn.Module):
    def __init__(self, channels, time_dim):
        super().__init__()

        self.norm = nn.GroupNorm(8, channels)
        self.time_projection = nn.Linear(time_dim, channels * 2)
        self.conv = nn.Conv2d(channels, channels, kernel_size=3, padding=1)
        self.activation = nn.SiLU()

    def forward(self, x, time_features):
        scale, shift = self.time_projection(time_features).chunk(2, dim=1)

        h = self.norm(x)
        h = h * (1.0 + scale[:, :, None, None])
        h = h + shift[:, :, None, None]
        h = self.activation(h)
        h = self.conv(h)

        return x + h
~~~

Trong một U-Net đầy đủ, time embedding có thể được chiếu riêng cho nhiều residual blocks. Số group của GroupNorm phải chia hết số channels; ví dụ trên giả định channels chia hết cho 8.

## 10. Training step cho epsilon prediction

### 10.1. Lấy timestep và noise

Mỗi batch lấy timestep ngẫu nhiên và noise Gaussian:

~~~python
import torch
import torch.nn.functional as F


def diffusion_training_loss(model, x0, coefficients):
    batch_size = x0.shape[0]
    total_steps = coefficients["betas"].shape[0]

    timesteps = torch.randint(
        low=0,
        high=total_steps,
        size=(batch_size,),
        device=x0.device,
        dtype=torch.long,
    )

    noise = torch.randn_like(x0)
    noisy_samples = q_sample(
        x0,
        timesteps,
        coefficients,
        noise=noise,
    )

    predicted_noise = model(noisy_samples, timesteps)
    loss = F.mse_loss(predicted_noise, noise)

    return loss
~~~

Mạng ở đây có giao diện forward nhận noisy sample và timestep. Với ảnh, output noise prediction phải có cùng shape với input noise. Nếu dùng v-prediction hoặc x0-prediction, target và cách diễn giải output phải được thay đổi tương ứng.

### 10.2. Vòng cập nhật optimizer

~~~python
optimizer.zero_grad(set_to_none=True)

loss = diffusion_training_loss(
    model=denoiser,
    x0=clean_batch,
    coefficients=coefficients,
)

loss.backward()
torch.nn.utils.clip_grad_norm_(denoiser.parameters(), max_norm=1.0)
optimizer.step()
~~~

Gradient clipping là một lựa chọn ổn định hóa, không bắt buộc cho mọi mô hình. Cần theo dõi loss, gradient norm và validation metrics để quyết định có nên dùng.

### 10.3. Validation

Validation nên dùng tập dữ liệu độc lập và quy tắc timestep/noise cố định hoặc được lấy mẫu theo protocol có seed để so sánh checkpoint công bằng.

Có thể đánh giá:

- Epsilon-prediction MSE theo từng bin SNR.
- Loss trung bình qua toàn dải timestep.
- Loss theo timestep hoặc log-SNR.
- Chất lượng mẫu sinh bằng sampler đã cố định.
- Độ ổn định giữa nhiều seed nếu ngân sách cho phép.

Một loss trung bình có thể che giấu vùng timestep mà mô hình dự đoán kém. Vì vậy, nên xem breakdown theo SNR thay vì chỉ một scalar.

## 11. Noise schedule và timestep embedding ảnh hưởng đến huấn luyện

### 11.1. Schedule quá nhanh

Nếu signal bị phá hủy quá nhanh ở đầu lịch:

- Một số timestep sớm đã có SNR thấp.
- Mô hình gặp nhiều ví dụ khó khi dữ liệu vẫn cần giữ chi tiết.
- Gradient có thể tập trung vào vùng noise cao.
- Việc học các chi tiết ở vùng SNR cao có thể kém hiệu quả.

Đây không phải kết luận tuyệt đối cho mọi dữ liệu; cần kiểm tra đường cong SNR và metric theo timestep.

### 11.2. Schedule quá chậm

Nếu beta quá nhỏ trong phần lớn bước:

- \(x_T\) có thể vẫn giữ nhiều thông tin của dữ liệu gốc.
- Prior Gaussian ở cuối forward process có thể không khớp tốt với trạng thái cuối.
- Sampling từ noise chuẩn có thể tạo mismatch so với trạng thái mà denoiser thấy trong training.
- Nhiều timestep có thể gần nhau về noise level, làm lãng phí bước.

Cần kiểm tra \(\bar{\alpha}_T\), SNR cuối và chất lượng sample từ prior noise.

### 11.3. Timestep embedding quá yếu

Nếu embedding dimension quá nhỏ hoặc mạng không nhận conditioning ở đủ tầng:

- Denoiser có thể khó phân biệt noise levels.
- Cùng một phép biến đổi bị dùng cho nhiều mức nhiễu.
- Prediction error có thể tăng ở một số dải timestep.
- Mạng có thể học tốt một vùng noise nhưng kém ở vùng khác.

Tăng embedding dimension không tự động giải quyết vấn đề; cần xem capacity, cách inject và chất lượng gradient.

### 11.4. Embedding quá phụ thuộc timestep index

Khi schedule thay đổi, cùng chỉ số \(t\) có thể ứng với noise level khác. Nếu model chỉ học một embedding gắn chặt với index, việc thay đổi schedule hoặc số bước có thể làm conditioning không còn tương thích.

Các lựa chọn gồm:

- Giữ schedule và timestep mapping nhất quán giữa train/inference.
- Dùng normalized timestep.
- Embed noise scale hoặc log-SNR.
- Huấn luyện trên dải noise levels phù hợp với cách inference sẽ dùng.

### 11.5. Mất cân bằng giữa các vùng SNR

Nếu loss chủ yếu được tối ưu bởi một số vùng timestep, mô hình có thể có metric trung bình tốt nhưng dự đoán kém ở vùng khác. Cần báo cáo loss theo các bin SNR và kiểm tra ảnh hưởng của weighting.

### 11.6. Lỗi do schedule và sampler không khớp

Một mô hình được huấn luyện với một bộ alpha-bar cụ thể. Nếu inference sử dụng hệ số hoặc timestep mapping không nhất quán, denoiser nhận một cặp \((x_t,t)\) khác với phân phối đã học.

Cần lưu schedule, prediction type, timestep indexing và sampler config cùng checkpoint.

## 12. Thiết kế thí nghiệm so sánh schedule và embedding

### 12.1. Câu hỏi nghiên cứu

Một thí nghiệm có thể đặt câu hỏi:

- Cosine schedule có cải thiện chất lượng sinh so với linear beta không?
- Sinusoidal embedding có tốt hơn learned embedding trong cùng U-Net không?
- Embed integer timestep hay log-SNR giúp dự đoán ổn định hơn?
- Scale-shift conditioning có tốt hơn additive conditioning?
- Sự khác biệt có ổn định qua nhiều seed không?

### 12.2. Thiết kế ablation

| Thí nghiệm | Noise schedule | Timestep embedding | Conditioning |
|---|---|---|---|
| A | Linear | Sinusoidal | Additive |
| B | Cosine | Sinusoidal | Additive |
| C | Linear | Learned | Additive |
| D | Cosine | Learned | Additive |
| E | Cosine | Sinusoidal | Scale-shift |
| F | Cosine | Log-SNR/Fourier | Scale-shift |

Không nhất thiết phải chạy toàn bộ tổ hợp nếu compute hạn chế. Có thể bắt đầu bằng A/B để cô lập schedule, sau đó C/D để so embedding, cuối cùng E/F để so cách conditioning.

### 12.3. Những yếu tố cần giữ cố định

Khi so sánh schedule:

- Cùng training dataset và preprocessing.
- Cùng U-Net architecture.
- Cùng số bước T nếu câu hỏi nghiên cứu yêu cầu.
- Cùng optimizer, learning rate và batch size.
- Cùng prediction target và loss weighting.
- Cùng số training updates.
- Cùng sampler và số bước inference khi đánh giá.
- Cùng số lượng mẫu và metric implementation.

Khi so sánh embedding, giữ schedule cố định để không trộn ảnh hưởng của noise level với ảnh hưởng của conditioning.

### 12.4. Metric và báo cáo

Nên báo cáo:

- Training loss và validation loss.
- Epsilon MSE theo timestep hoặc SNR bins.
- FID hoặc metric phù hợp miền nếu sinh ảnh.
- Đa dạng mẫu và coverage.
- Số bước sampling và thời gian inference.
- Bộ nhớ và thời gian huấn luyện.
- Trung bình và độ lệch qua nhiều seed nếu khả thi.

Không dùng duy nhất training loss để kết luận schedule tốt hơn. Mục tiêu cuối là chất lượng và độ ổn định của phân phối sinh.

## 13. Các lỗi thường gặp

**Nhầm beta với alpha-bar.** Beta là noise variance từng bước; alpha-bar là tích lũy signal coefficient. Cosine schedule thường định nghĩa alpha-bar rồi suy ra beta.

**Sai indexing timestep.** Code index 0 thường ứng với bước diffusion đầu tiên, không phải clean sample x0. Ghi rõ quy ước.

**Dùng alpha-bar sai chiều.** Tích lũy alpha thường giảm khi t tăng; nếu tăng bất thường, kiểm tra công thức và thứ tự tích lũy.

**Không clip beta cosine.** Beta có thể tiến gần 1 ở cuối lịch, gây hệ số không ổn định hoặc giá trị cực đoan.

**Lấy hệ số không đúng batch.** Mỗi mẫu có timestep riêng; cần gather theo vector t và reshape để broadcast đúng với input.

**Embedding chỉ được cộng một lần ở đầu mạng.** Tùy kiến trúc, conditioning ở nhiều residual blocks giúp các tầng xử lý noise level nhất quán hơn.

**Dùng integer timestep sai khi đổi sampler.** Nếu sampler chọn timestep subset, phải truyền timestep gốc hoặc noise-level embedding tương ứng với quá trình đã huấn luyện.

**Đổi schedule nhưng quên thay mapping.** Cùng t có thể tương ứng SNR khác sau khi đổi schedule. Ghi lại và đồng bộ train/inference.

**Nhìn loss trung bình mà bỏ qua SNR bins.** Breakdown theo noise level giúp phát hiện mô hình chỉ học tốt một vùng.

**Trộn epsilon, x0 và v targets.** Mỗi parameterization có target và công thức chuyển đổi riêng; không đổi tên output mà giữ nguyên mọi phần khác.

**So sánh schedule với số training updates khác nhau.** Điều này làm kết luận không còn cô lập được ảnh hưởng schedule.

**Nhầm số bước training với số bước sampling.** Training T và inference steps có thể khác nhau; cần báo riêng.

## 14. Bài tập thực hành

### Bài 1. Tính alpha và alpha-bar

Cho ba beta đầu tiên:

\[
\beta_1=0.1,\quad
\beta_2=0.2,\quad
\beta_3=0.3.
\]

1. Tính \(\alpha_1,\alpha_2,\alpha_3\).
2. Tính \(\bar{\alpha}_1,\bar{\alpha}_2,\bar{\alpha}_3\).
3. Giải thích vì sao alpha-bar giảm theo timestep.

### Bài 2. Phân tích signal và noise

Cho \(\bar{\alpha}_t=0.64\), dữ liệu sạch \(x_0\) và noise \(\epsilon\).

1. Viết công thức \(x_t\).
2. Tính hai hệ số trước \(x_0\) và \(\epsilon\).
3. Tính SNR tại timestep này.

### Bài 3. So sánh hai noise schedule

Một nhóm thử linear beta và cosine alpha-bar với cùng \(T=1000\).

1. Hai lịch khác nhau ở đại lượng được thiết kế trực tiếp như thế nào?
2. Vì sao cùng uniform timestep sampling không có nghĩa là uniform SNR sampling?
3. Nêu hai metric hoặc biểu đồ nên kiểm tra.

### Bài 4. Chọn timestep embedding

Một denoiser dùng U-Net với nhiều residual blocks. Hãy so sánh sinusoidal embedding, learned embedding và log-SNR/Fourier embedding. Nêu cách đưa conditioning vào residual blocks.

### Bài 5. Kiểm tra code q-sampling

Một hàm q-sampling lấy alpha-bar theo timestep có shape [B], sau đó nhân trực tiếp với ảnh có shape [B,C,H,W].

1. Vì sao phép nhân có thể báo lỗi hoặc broadcast sai?
2. Cần reshape hệ số thành shape nào?
3. Vì sao mỗi mẫu trong batch có thể cần một hệ số khác nhau?

### Bài 6. Thiết kế ablation

Thiết kế thí nghiệm để so sánh hai schedule và hai loại timestep embedding. Nêu yếu tố cần cố định, metric theo SNR và cách đánh giá mẫu sinh.

### Gợi ý tự đối chiếu

**Bài 1.**

\[
\alpha_1=0.9,\quad
\alpha_2=0.8,\quad
\alpha_3=0.7.
\]

\[
\bar{\alpha}_1=0.9,\quad
\bar{\alpha}_2=0.9(0.8)=0.72,
\]

\[
\bar{\alpha}_3=0.9(0.8)(0.7)=0.504.
\]

Mỗi alpha nhỏ hơn 1 nên tích lũy alpha giảm khi thêm bước.

**Bài 2.**

\[
x_t=\sqrt{0.64}x_0+\sqrt{0.36}\epsilon
=0.8x_0+0.6\epsilon.
\]

\[
\operatorname{SNR}(t)=\frac{0.64}{0.36}\approx1.778.
\]

Tín hiệu và nhiễu đều có ảnh hưởng đáng kể, nhưng năng lượng signal lớn hơn noise theo tỷ lệ khoảng 1.778.

**Bài 3.**

Linear schedule thiết kế beta tăng tuyến tính. Cosine schedule thiết kế đường cong alpha-bar rồi suy ra beta. Uniform trên chỉ số t không uniform trên SNR vì quan hệ alpha-bar theo t là phi tuyến. Nên vẽ beta/alpha-bar/SNR theo t và đánh giá prediction loss theo SNR bins.

**Bài 4.**

Sinusoidal embedding không cần bảng học riêng và có biểu diễn liên tục; learned embedding linh hoạt nhưng gắn với tập timestep đã định; log-SNR/Fourier biểu diễn trực tiếp noise level và có thể thuận tiện khi đổi cách lấy timestep. Dùng MLP rồi chiếu thành scale/shift hoặc bias cho các residual blocks ở nhiều độ phân giải.

**Bài 5.**

Tensor [B] không tự broadcast đúng với [B,C,H,W] vì chiều cuối sẽ được căn phải. Cần reshape hệ số thành [B,1,1,1]. Mỗi mẫu có timestep riêng nên hệ số signal/noise cũng riêng.

**Bài 6.**

Chạy ma trận 2×2: linear/cosine × sinusoidal/learned, giữ nguyên U-Net, T, optimizer, batch size, prediction target, số updates và sampler. Báo validation loss theo SNR bins, metric sinh như FID nếu là ảnh, diversity, coverage và thời gian inference. Dùng nhiều seed nếu ngân sách cho phép.

## 15. Checklist noise schedule và timestep conditioning

- **Xác định forward process:** beta, alpha, alpha-bar và số bước T.
- **Kiểm tra miền beta:** mọi beta nằm trong (0,1), alpha-bar hợp lệ và giảm theo timestep.
- **Xem đường cong SNR:** kiểm tra signal decay và noise level ở đầu, giữa, cuối lịch.
- **Chọn schedule:** linear, cosine hoặc cách tham số hóa khác dựa trên dữ liệu và thí nghiệm.
- **Chốt timestep indexing:** quy ước index 0 hay 1 và dùng nhất quán.
- **Chọn timestep representation:** integer, normalized t, sigma hoặc log-SNR.
- **Thiết kế embedding:** sinusoidal, learned hoặc Fourier features; xác định embedding dimension.
- **Tích hợp vào denoiser:** MLP và additive/scale-shift conditioning ở các residual blocks.
- **Chọn prediction target:** epsilon, x0 hoặc v và đồng bộ loss/sampler.
- **Kiểm tra q-sampling:** hệ số được gather theo batch và broadcast đúng shape.
- **Theo dõi loss theo SNR:** không chỉ xem một loss trung bình.
- **Tách training và sampling:** lưu schedule và timestep mapping cùng checkpoint.
- **Ablation công bằng:** thay một yếu tố mỗi lần, giữ compute và evaluation protocol nhất quán.
- **Tái lập:** lưu beta array, alpha-bar, embedding config, prediction type, seed và sampler.

**Ghi nhớ:** Noise schedule quy định tín hiệu bị nhiễu hóa theo timestep; beta mô tả nhiễu từng bước, còn alpha-bar mô tả lượng tín hiệu tích lũy còn lại. SNR và log-SNR giúp hiểu độ khó của từng noise level. Timestep embedding cho denoiser biết mức nhiễu để điều chỉnh phép khử nhiễu, thường thông qua MLP và conditioning trong U-Net residual blocks. Schedule, timestep sampling, embedding, prediction target và loss weighting có quan hệ chặt chẽ; phải được đồng bộ trong huấn luyện và sampling. Khi so sánh, hãy xem metric theo SNR, chất lượng mẫu và độ ổn định, không chỉ nhìn loss trung bình.

