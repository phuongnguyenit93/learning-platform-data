# Giới thiệu mô hình acoustic, vocoder và đánh giá tổng hợp giọng nói

Text-to-Speech (TTS) biến văn bản thành lời nói có thể nghe được. Một hệ thống TTS chất lượng phải làm tốt nhiều việc cùng lúc: hiểu cách đọc văn bản, xác định âm vị và ngữ điệu phù hợp, dự đoán diễn tiến âm học theo thời gian, rồi tạo waveform rõ ràng và tự nhiên. Hai thành phần học sâu thường được nhắc đến là **acoustic model** và **vocoder**.

- **Acoustic model** nhận biểu diễn văn bản cùng các điều kiện như speaker, style hoặc emotion, rồi dự đoán biểu diễn âm học trung gian, thường là Mel spectrogram hoặc chuỗi audio token.
- **Vocoder** chuyển biểu diễn âm học trung gian thành waveform.
- **Text frontend** chuẩn hóa văn bản, xử lý số, viết tắt, dấu câu và có thể chuyển grapheme thành phoneme trước khi đưa vào acoustic model.

Một mô hình end-to-end có thể gộp hoặc thay đổi các thành phần trên, nhưng việc phân chia này giúp phân tích lỗi: phát âm sai có thể bắt nguồn từ frontend, acoustic model hoặc dữ liệu căn chỉnh; âm thanh rè và có artifact có thể do vocoder hoặc đặc trưng đầu vào.

Bài thuộc chương **Mạng cho giọng nói** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Mô tả luồng dữ liệu từ văn bản đến waveform trong một hệ thống TTS.
- Phân biệt vai trò text frontend, acoustic model và vocoder.
- Giải thích Mel spectrogram, duration, pitch, energy và speaker conditioning.
- So sánh Tacotron 2, FastSpeech 2, VITS và các hướng diffusion TTS.
- Phân biệt vocoder autoregressive, GAN-based và các bộ giải mã neural khác.
- Hiểu các loss phổ biến cho acoustic model và vocoder.
- Đánh giá naturalness, intelligibility, speaker similarity, prosody và tốc độ tổng hợp.
- Thiết kế tập test, listening test và benchmark có thể tái lập.

## 1. Kiến trúc tổng thể của hệ thống TTS

Pipeline TTS hai giai đoạn điển hình:

~~~text
Văn bản đầu vào
      |
      v
Text normalization
      |
      v
Grapheme / phoneme / linguistic features
      |
      v
Acoustic model
      |
      v
Mel spectrogram hoặc acoustic tokens
      |
      v
Vocoder / neural audio decoder
      |
      v
Waveform
      |
      v
Phát âm thanh
~~~

Trong hệ thống multi-speaker, thông tin speaker có thể được đưa vào text encoder, acoustic decoder hoặc cả hai. Style/emotion, speaking rate và prosody controls cũng có thể được đưa vào như điều kiện.

### 1.1. Text frontend

Text frontend biến văn bản thô thành biểu diễn phù hợp cho mô hình. Các công việc thường gồm:

1. Chuẩn hóa Unicode và khoảng trắng.
2. Chuẩn hóa số, ngày tháng, giờ, đơn vị, tiền tệ và ký hiệu.
3. Mở rộng viết tắt hoặc xử lý từ ngoại ngữ theo quy tắc.
4. Tách câu, cụm từ và xử lý dấu câu.
5. Tokenize thành grapheme, subword hoặc phoneme.
6. Bổ sung thông tin ngôn điệu hoặc linguistic features nếu kiến trúc cần.

Với tiếng Việt, frontend cần chú ý dấu thanh, cách đọc số, chữ viết tắt, tên riêng, từ mượn và ranh giới từ. Cùng một chuỗi chữ số có thể được đọc theo nhiều cách tùy ngữ cảnh: số điện thoại, ngày tháng, số lượng hoặc mã định danh.

Nếu frontend mở rộng văn bản sai, acoustic model có thể tạo âm thanh rất tự nhiên nhưng đọc sai nội dung. Do đó, cần đánh giá frontend riêng bằng bộ test chứa số, tên riêng, từ viết tắt và câu có cấu trúc đặc biệt.

### 1.2. Acoustic representation

Acoustic model thường dự đoán một trong các biểu diễn:

- Mel spectrogram.
- Linear-frequency spectrogram.
- Codec tokens hoặc neural audio codes.
- Waveform trực tiếp trong một số kiến trúc end-to-end.

Mel spectrogram phổ biến vì biểu diễn gọn hơn waveform và giữ thông tin thời gian-tần số hữu ích cho giọng nói. Vocoder học ánh xạ từ Mel spectrogram sang waveform.

### 1.3. Vocoder

Vocoder nhận acoustic features và tạo waveform:

$$
\hat{x}=G_\phi(\hat{M}),
$$

trong đó \(\hat{M}\) là acoustic representation do acoustic model dự đoán, G là vocoder và \(\hat{x}\) là waveform tổng hợp.

Vocoder thường được huấn luyện trên cặp Mel/waveform được trích xuất từ cùng một bản ghi. Nếu Mel và waveform lệch thời gian, vocoder học ánh xạ sai và tạo âm thanh méo hoặc thiếu ổn định.

### 1.4. TTS hai giai đoạn và end-to-end

**Hai giai đoạn:** acoustic model và vocoder có thể huấn luyện riêng. Ưu điểm là dễ thay vocoder hoặc phân tích lỗi; nhược điểm là sai số của acoustic model truyền sang vocoder.

**End-to-end:** một mô hình có thể học trực tiếp từ văn bản đến waveform hoặc audio tokens, giảm một số ranh giới module nhưng thường phức tạp hơn về huấn luyện, căn chỉnh và debug.

Không có kiến trúc duy nhất tốt nhất. Lựa chọn phụ thuộc dữ liệu, ngôn ngữ, yêu cầu streaming, khả năng điều khiển, compute và chất lượng mong muốn.

## 2. Mel spectrogram và acoustic features

### 2.1. Từ waveform đến STFT

Với waveform x[n], STFT chia tín hiệu thành các frame chồng lấn và biến đổi từng frame sang miền tần số:

$$
X(m,k)=\sum_n x[n]w[n-mH]e^{-j2\pi kn/N_{\mathrm{FFT}}},
$$

trong đó w là cửa sổ, H là hop length và \(N_{\mathrm{FFT}}\) là kích thước FFT.

Magnitude spectrogram:

$$
S(m,k)=|X(m,k)|.
$$

Power spectrogram thường dùng bình phương magnitude. Sau đó, Mel filter bank gộp các bin tần số thành các dải Mel:

$$
M(m,b)=\sum_k H_b(k)|X(m,k)|^p,
$$

với \(H_b(k)\) là Mel filter thứ b, p thường bằng 1 hoặc 2 tùy frontend.

Log-Mel:

$$
\widetilde{M}(m,b)=\log(M(m,b)+\epsilon).
$$

Epsilon tránh log(0). Cần cố định các thông số như sample rate, FFT size, window length, hop length, số Mel bins, f_min, f_max, power và log scaling giữa quá trình huấn luyện và suy luận.

### 2.2. Vì sao dùng Mel spectrogram?

- Kích thước nhỏ hơn waveform ở sample rate cao.
- Tập trung biểu diễn vào dải tần quan trọng cho cảm nhận âm thanh.
- Phù hợp với nhiều kiến trúc acoustic model và vocoder.
- Có thể huấn luyện loss trực tiếp trên đặc trưng phổ.

Hạn chế: Mel spectrogram không giữ đầy đủ pha của STFT. Nhiều waveform khác nhau có thể tương ứng với magnitude spectrogram gần giống nhau. Vocoder phải học cách tái tạo pha và chi tiết waveform hợp lý.

### 2.3. Chuẩn hóa acoustic features

Một số pipeline chuẩn hóa Mel theo mean/std của tập train:

$$
M_{\mathrm{norm}}=\frac{M-\mu}{\sigma+\epsilon}.
$$

Mean và standard deviation phải được tính trên train set và lưu cùng checkpoint. Không tính lại bằng test set vì sẽ đưa thông tin test vào pipeline.

Chuẩn hóa theo từng utterance có thể làm mất thông tin về mức năng lượng tuyệt đối; chuẩn hóa toàn corpus giữ một thang chung nhưng cần dữ liệu train đại diện. Chọn cách nào phải nhất quán khi train và inference.

### 2.4. Các đặc trưng bổ sung

Acoustic model có thể dự đoán hoặc nhận thêm:

- **Duration:** thời lượng của phoneme/token.
- **Pitch/F0:** tần số cơ bản liên quan đến cao độ.
- **Energy:** mức năng lượng của frame hoặc đoạn.
- **Voicing:** trạng thái hữu thanh/vô thanh.
- **Speaker embedding:** biểu diễn danh tính giọng.
- **Style/emotion embedding:** biểu diễn phong cách hoặc cảm xúc.

Các đặc trưng này giúp điều khiển prosody và thời lượng. Tuy nhiên, nhãn pitch/duration tự động có thể sai ở vùng vô thanh, tiếng thở, tiếng cười hoặc giọng nhiễu; cần kiểm tra chất lượng nhãn trước khi huấn luyện.

## 3. Acoustic model: mục tiêu và cấu trúc

Acoustic model học phân phối biểu diễn âm học có điều kiện trên văn bản:

$$
P(M\mid T,s,c),
$$

trong đó T là biểu diễn văn bản, s là speaker condition và c là các điều kiện bổ sung như style hoặc prosody.

Một số mô hình dự đoán Mel spectrogram trực tiếp; mô hình khác dự đoán duration, pitch, energy hoặc latent variables rồi tạo Mel.

### 3.1. Encoder

Text encoder biến chuỗi token hoặc phoneme thành biểu diễn ẩn:

$$
H=\operatorname{Encoder}(T).
$$

Encoder có thể dùng:

- Embedding + convolution.
- Bi-directional LSTM/GRU.
- Transformer encoder.
- Convolutional Transformer hoặc kiến trúc lai.

Encoder cần giữ thông tin âm vị, ngữ cảnh và ranh giới cần thiết cho phát âm.

### 3.2. Decoder

Decoder biến biểu diễn ẩn thành chuỗi acoustic frames:

$$
\hat{M}=\operatorname{Decoder}(H,s,c).
$$

Autoregressive decoder dự đoán frame tiếp theo dựa trên các frame trước. Non-autoregressive decoder dự đoán nhiều frame hoặc toàn bộ chuỗi song song, thường cần duration/alignment để xác định độ dài đầu ra.

### 3.3. Alignment

Văn bản và audio có độ dài khác nhau. Một phoneme có thể kéo dài nhiều frame; nhiều phoneme có duration khác nhau. Acoustic model cần học hoặc nhận alignment giữa đơn vị văn bản và frame.

Các cách phổ biến:

- Attention alignment trong encoder-decoder.
- Forced alignment từ transcript và acoustic model.
- Monotonic alignment search.
- Duration labels được trích xuất từ alignment.

Alignment lỗi có thể dẫn tới bỏ âm, lặp âm, phát âm sai hoặc duration bất thường.

## 4. Tacotron 2: autoregressive acoustic model

Tacotron 2 là kiến trúc encoder-decoder attention dự đoán Mel spectrogram từ văn bản/phoneme.

### 4.1. Pipeline khái quát

~~~text
Text / phoneme IDs
       |
       v
Embedding
       |
       v
Convolution + BiLSTM encoder
       |
       v
Attention
       |
       v
Autoregressive LSTM decoder
       |
       v
Mel spectrogram frames
       |
       v
Post-net refinement
       |
       v
Vocoder
       |
       v
Waveform
~~~

Encoder tạo biểu diễn văn bản. Attention xác định phần văn bản cần tập trung tại mỗi bước. Decoder sinh Mel frames theo thứ tự thời gian. Post-net dự đoán residual để tinh chỉnh Mel spectrogram.

### 4.2. Teacher forcing

Trong huấn luyện, decoder thường nhận frame tham chiếu ở bước trước để dự đoán frame tiếp theo (teacher forcing). Khi inference, decoder phải nhận chính output dự đoán trước đó. Sự khác biệt giữa train và inference có thể gây exposure bias: sai số nhỏ ở một bước ảnh hưởng các bước tiếp theo.

### 4.3. Attention alignment và lỗi lặp/bỏ từ

Attention cần tạo alignment gần đơn điệu từ trái sang phải. Nếu alignment không ổn định, mô hình có thể:

- Lặp một từ hoặc cụm từ.
- Bỏ qua từ.
- Kéo dài một âm tiết quá mức.
- Dừng quá sớm hoặc không dừng.

Có thể kiểm tra attention alignment bằng heatmap theo token và frame, nhưng heatmap đẹp không tự bảo đảm phát âm chính xác.

### 4.4. Ưu và nhược điểm

Ưu điểm:

- Kiến trúc dễ hiểu, có alignment attention trực quan.
- Có thể tạo prosody phong phú nhờ decoder tự hồi quy.
- Là nền tảng quan trọng cho TTS neural hiện đại.

Hạn chế:

- Sinh tuần tự nên inference chậm hơn mô hình non-autoregressive.
- Attention có thể lỗi trên câu dài hoặc văn bản khác phân phối train.
- Teacher forcing/inference mismatch cần được xử lý.

## 5. FastSpeech 2: non-autoregressive acoustic model

FastSpeech 2 dùng duration, pitch và energy để điều khiển quá trình mở rộng biểu diễn văn bản thành chuỗi frame. Mục tiêu là tổng hợp nhanh và ổn định hơn bằng cách dự đoán nhiều frame song song.

### 5.1. Kiến trúc khái quát

~~~text
Text / phoneme IDs
       |
       v
Transformer encoder
       |
       v
Phoneme-level hidden states
       |
       +----------------------+
       |          |           |
       v          v           v
 Duration      Pitch        Energy
 Predictor    Predictor    Predictor
       |          |           |
       +------ Embedding / conditioning
                  |
                  v
             Length Regulator
                  |
                  v
          Frame-level hidden states
                  |
                  v
           Transformer decoder
                  |
                  v
           Mel spectrogram
                  |
                  v
               Vocoder
~~~

### 5.2. Duration predictor

Duration predictor ước lượng số frame cho mỗi phoneme/token. Nếu duration của token i là \(d_i\), tổng số frame đầu ra:

$$
T_{\mathrm{mel}}=\sum_{i=1}^{N_{\mathrm{token}}}d_i.
$$

Length Regulator lặp hidden state của token theo duration tương ứng để tạo frame-level sequence.

Duration có thể được lấy từ forced alignment hoặc teacher model. Nếu alignment sai, duration target sai và lỗi truyền sang acoustic model.

### 5.3. Pitch và energy predictor

Pitch predictor dự đoán F0 hoặc biểu diễn pitch đã lượng tử hóa; energy predictor dự đoán năng lượng. Các đặc trưng có thể được nhúng và cộng/ghép vào hidden states.

Nhờ vậy, inference có thể điều chỉnh speaking rate, pitch hoặc energy bằng cách thay đổi các điều kiện. Nhưng điều khiển quá mức có thể làm giọng mất tự nhiên.

### 5.4. Ưu và nhược điểm

Ưu điểm:

- Sinh song song theo frame, thường có latency thấp hơn autoregressive decoder.
- Duration explicit giúp kiểm soát tốc độ nói.
- Pitch và energy tạo khả năng điều khiển prosody.

Hạn chế:

- Phụ thuộc chất lượng duration/alignment.
- Dự đoán duration sai có thể làm nhịp nói không tự nhiên.
- Non-autoregressive generation có thể kém đa dạng nếu các biến ngẫu nhiên/style không được mô hình hóa đủ.

## 6. Các hướng acoustic model khác

### 6.1. VITS

VITS là hệ thống TTS end-to-end kết hợp các thành phần latent-variable, normalizing flow, alignment và adversarial learning. Mô hình học từ văn bản đến waveform thông qua biểu diễn tiềm ẩn và generator.

Các thành phần quan trọng trong kiến trúc gốc:

- Text encoder tạo prior có điều kiện trên văn bản.
- Posterior encoder nhận waveform hoặc spectrogram khi huấn luyện.
- Flow biến đổi giữa các latent representation.
- Stochastic duration predictor mô hình hóa thời lượng.
- Generator tạo waveform.
- Discriminator và adversarial objective giúp waveform tự nhiên hơn.

Monotonic Alignment Search được dùng để tìm alignment phù hợp giữa text và latent acoustic sequence trong huấn luyện. VITS gộp nhiều chức năng vào một mô hình, giảm phụ thuộc vào một vocoder độc lập trong pipeline suy luận.

Đánh đổi là huấn luyện phức tạp, cần cân bằng nhiều loss và kiểm soát alignment. Không nên mô tả VITS đơn giản là “một acoustic model cộng một vocoder tách rời”.

### 6.2. Diffusion-based TTS

Diffusion TTS tạo acoustic representation qua nhiều bước khử nhiễu có điều kiện trên văn bản:

1. Bắt đầu từ nhiễu hoặc latent noisy sample.
2. Dùng mạng denoiser dự đoán noise/residual hoặc score.
3. Cập nhật trạng thái qua lịch sampling.
4. Lặp cho đến khi có acoustic representation.
5. Dùng vocoder hoặc decoder để tạo waveform nếu biểu diễn đầu ra là spectrogram.

Diffusion có thể tạo chất lượng và độ đa dạng tốt, nhưng số bước sampling ảnh hưởng latency. Distillation, accelerated sampling hoặc consistency-style methods có thể giảm số bước nhưng cần đánh giá chất lượng.

### 6.3. Codec-token TTS

Một số hệ thống dự đoán chuỗi audio codec tokens thay vì Mel spectrogram. Neural audio codec nén waveform thành chuỗi mã rời rạc; mô hình ngôn ngữ hoặc Transformer dự đoán các mã có điều kiện trên văn bản và speaker/style.

Codec-token TTS có thể kết hợp với mô hình sequence generation quy mô lớn, nhưng chất lượng phụ thuộc codec, số codebooks, bitrate, alignment và decoder codec.

## 7. Vocoder: từ acoustic features đến waveform

Vocoder là mô hình tái tạo tín hiệu âm thanh từ biểu diễn trung gian:

$$
\hat{x}=G_\phi(M).
$$

Mục tiêu là tạo waveform vừa khớp đặc trưng đầu vào, vừa tự nhiên về phổ, pha, nhịp và chất lượng cảm nhận.

### 7.1. Griffin-Lim: baseline không neural

Griffin-Lim ước lượng pha từ magnitude spectrogram bằng cách lặp giữa miền thời gian và miền tần số. Nó hữu ích như baseline đơn giản nhưng thường tạo âm thanh kém tự nhiên hơn neural vocoder hiện đại.

### 7.2. WaveNet

WaveNet sinh waveform autoregressive:

$$
P(x)=\prod_{t=1}^{T}P(x_t\mid x_{<t},c),
$$

trong đó c là điều kiện như Mel spectrogram hoặc linguistic features.

Dilated causal convolutions mở rộng receptive field để mỗi sample có thể phụ thuộc vào ngữ cảnh dài. WaveNet có chất lượng cao nhưng sinh từng sample hoặc nhóm sample tuần tự khiến inference chậm.

### 7.3. WaveRNN

WaveRNN dùng recurrent network để sinh waveform autoregressive, có thể dùng phân rã output hiệu quả và các kỹ thuật tối ưu để tăng tốc. Dù vậy, tính tuần tự vẫn là hạn chế khi cần throughput cao.

### 7.4. GAN-based vocoder

GAN vocoder dùng generator tạo waveform và discriminator phân biệt waveform thật/giả. Generator học tạo tín hiệu đánh lừa discriminator trong khi giữ sự tương ứng với acoustic condition.

Các ví dụ:

- **Parallel WaveGAN:** generator dựa trên convolution và adversarial training, hướng tới sinh song song.
- **HiFi-GAN:** dùng generator với multi-receptive-field fusion và nhiều discriminator như multi-period discriminator, multi-scale discriminator.
- **UnivNet:** dùng neural vocoder với thiết kế discriminator/feature phù hợp để tái tạo chi tiết âm thanh.

GAN vocoder thường sinh nhanh và có chất lượng tốt, nhưng có thể xuất hiện artifact, mất ổn định hoặc overfit nếu dữ liệu và cân bằng generator/discriminator không phù hợp.

### 7.5. Neural codec decoder

Neural audio codec mã hóa waveform thành chuỗi codebook indices và giải mã trở lại. Khi TTS dự đoán codec tokens, decoder codec đảm nhiệm tái tạo waveform. Chất lượng phụ thuộc bitrate, codec architecture, số codebooks và khả năng mô hình sinh token.

## 8. Loss function cho acoustic model

Không có một loss duy nhất cho mọi acoustic model. Loss được chọn theo biểu diễn đầu ra và kiến trúc.

### 8.1. Mel reconstruction loss

Với Mel spectrogram dự đoán \(\hat{M}\) và tham chiếu M:

$$
\mathcal{L}_{\mathrm{Mel}}=
\frac{1}{TB}
\sum_{t,b}|\hat{M}_{t,b}-M_{t,b}|.
$$

Có thể dùng L1 hoặc L2 loss. L1 thường ít nhạy với outlier hơn L2. Mel loss đo sai khác đặc trưng phổ nhưng không trực tiếp đảm bảo waveform nghe tự nhiên.

### 8.2. Duration loss

Với duration dự đoán \(\hat{d}_i\) và nhãn d_i:

$$
\mathcal{L}_{\mathrm{dur}}=
\frac{1}{N}\sum_i
|\hat{d}_i-d_i|
$$

hoặc MSE trên log-duration tùy cách mô hình hóa. Cần xử lý padding token và duration bằng 0 đúng cách.

### 8.3. Pitch và energy loss

Pitch loss có thể là L1/L2 trên F0 ở vùng voiced, hoặc loss phân loại nếu pitch được lượng tử hóa. Energy loss thường là L1/L2 trên log-energy.

Nếu tính pitch loss trên vùng unvoiced như thể F0 bằng 0 có thể tạo tín hiệu học sai; cần voiced/unvoiced mask hoặc biểu diễn pitch có cờ trạng thái.

### 8.4. Tổng loss acoustic

Một mô hình dự đoán Mel, duration, pitch và energy có thể dùng:

$$
\mathcal{L}=
\lambda_m\mathcal{L}_{\mathrm{Mel}}
+\lambda_d\mathcal{L}_{\mathrm{dur}}
+\lambda_p\mathcal{L}_{\mathrm{pitch}}
+\lambda_e\mathcal{L}_{\mathrm{energy}}.
$$

Các hệ số lambda cân bằng độ lớn và vai trò từng thành phần. Không nên mặc định đặt mọi hệ số bằng 1 mà không kiểm tra scale loss và gradient.

## 9. Loss function cho vocoder

Vocoder thường kết hợp nhiều loss để vừa khớp waveform/spectrogram vừa tạo âm thanh tự nhiên.

### 9.1. Multi-resolution STFT loss

Tính STFT ở nhiều độ phân giải để đánh giá sai khác phổ ở các frame/window khác nhau:

$$
\mathcal{L}_{\mathrm{STFT}}=
\sum_{r=1}^{R}
\left(
\frac{\|\,|S_r(x)|-|S_r(\hat{x})|\,\|_F}
{\|\,|S_r(x)|\,\|_F+\epsilon}
+
\|\log(|S_r(x)|+\epsilon)
-\log(|S_r(\hat{x})|+\epsilon)\|_1
\right).
$$

Các độ phân giải ngắn bắt chi tiết thời gian; độ phân giải dài bắt cấu trúc tần số tốt hơn.

### 9.2. Adversarial loss

Generator học tạo waveform làm discriminator đánh giá là thật. Dạng least-squares GAN có thể viết:

$$
\mathcal{L}_{G,\mathrm{adv}}=
\mathbb{E}_{\hat{x}}[(D(\hat{x})-1)^2].
$$

Discriminator học phân biệt waveform thật và giả. Công thức cụ thể tùy GAN objective; không phải vocoder nào cũng dùng least-squares loss.

### 9.3. Feature matching loss

So sánh activation trung gian của discriminator trên audio thật và audio sinh:

$$
\mathcal{L}_{\mathrm{FM}}=
\sum_l
\frac{1}{N_l}
\|D_l(x)-D_l(\hat{x})\|_1.
$$

Feature matching giúp generator khớp cấu trúc đặc trưng ở nhiều tầng, không chỉ tối ưu điểm real/fake cuối.

### 9.4. Kết hợp loss

Một vocoder GAN có thể tối ưu:

$$
\mathcal{L}_G=
\lambda_{\mathrm{adv}}\mathcal{L}_{G,\mathrm{adv}}
+\lambda_{\mathrm{fm}}\mathcal{L}_{\mathrm{FM}}
+\lambda_{\mathrm{stft}}\mathcal{L}_{\mathrm{STFT}}.
$$

Các hệ số và thành phần chính xác phụ thuộc kiến trúc. Cần theo dõi generator/discriminator loss, audio samples và metric cảm nhận; loss giảm không bảo đảm âm thanh tốt hơn.

## 10. Đánh giá chất lượng TTS

Chất lượng TTS có nhiều chiều:

- **Naturalness:** âm thanh có tự nhiên như lời nói người thật không?
- **Intelligibility:** người nghe có hiểu đúng nội dung không?
- **Pronunciation:** âm vị, dấu thanh, từ riêng và từ ngoại ngữ có được đọc đúng không?
- **Prosody:** nhịp, ngắt nghỉ, trọng âm và ngữ điệu có phù hợp không?
- **Speaker similarity:** giọng có giữ đúng danh tính/đặc trưng speaker mục tiêu không?
- **Robustness:** chất lượng có ổn định trên câu dài, số, từ hiếm và dấu câu không?
- **Efficiency:** tổng hợp có đủ nhanh, ít bộ nhớ và phù hợp streaming không?

### 10.1. Mean Opinion Score (MOS)

MOS là điểm trung bình từ người nghe theo thang được định nghĩa, thường dùng để đánh giá naturalness hoặc chất lượng tổng thể.

Một protocol MOS nên nêu:

- Thang điểm và hướng dẫn chấm.
- Số người nghe và tiêu chí tuyển chọn.
- Số câu và cách lấy mẫu.
- Thiết bị/nghe thử và môi trường.
- Cách random hóa thứ tự audio.
- Có ẩn danh mô hình hay không.
- Cách tính mean, standard deviation và confidence interval.

MOS chủ quan, phụ thuộc người nghe, ngôn ngữ, thiết bị và protocol. Không so sánh điểm MOS giữa hai nghiên cứu nếu cách chấm và tập câu khác nhau mà không có lưu ý.

### 10.2. CMOS và preference test

Comparative MOS (CMOS) hoặc preference test yêu cầu người nghe so sánh hai hoặc nhiều mẫu audio. Người nghe có thể chọn mẫu tự nhiên hơn, dễ hiểu hơn hoặc phù hợp hơn với speaker mục tiêu.

Paired comparison thường nhạy với khác biệt nhỏ hơn việc chấm điểm độc lập, nhưng cần cân bằng thứ tự phát và tránh người nghe biết tên hệ thống.

### 10.3. Intelligibility bằng ASR

Có thể chạy một ASR độc lập trên audio TTS rồi tính WER/CER giữa transcript nhận dạng và văn bản mục tiêu. Đây là proxy hữu ích để phát hiện lỗi nội dung, nhưng phụ thuộc ASR evaluator:

- ASR có thể nhận sai audio tốt do accent hoặc miền.
- ASR có thể tự sửa lỗi nhờ language model và che lỗi phát âm.
- ASR và TTS có thể chia sẻ dữ liệu/thiên lệch.

Do đó, ASR-based WER không thay thế hoàn toàn listening test.

### 10.4. Speaker similarity

Speaker similarity có thể được đánh giá bởi người nghe hoặc speaker embedding model. Ví dụ cosine similarity:

$$
s(e_{\mathrm{ref}},e_{\mathrm{syn}})=
\frac{e_{\mathrm{ref}}^\top e_{\mathrm{syn}}}
{\|e_{\mathrm{ref}}\|_2\|e_{\mathrm{syn}}\|_2}.
$$

Điểm embedding cao không đồng nghĩa người nghe chắc chắn thấy giọng giống nhau. Embedding model có thể nhạy với nội dung, độ dài, kênh thu hoặc domain shift. Cần kiểm tra bằng human evaluation và các câu có nội dung tương đương.

### 10.5. Objective acoustic metrics

Một số metric tự động:

- **Mel Cepstral Distortion (MCD):** đo khoảng cách giữa Mel-cepstral coefficients của tín hiệu tham chiếu và tổng hợp.
- **F0 RMSE/correlation:** so sánh pitch contour.
- **Duration error:** so thời lượng âm vị/từ hoặc câu.
- **Spectral convergence:** đo sai khác phổ.
- **Log spectral distance:** đo sai khác log magnitude spectrum.
- **PESQ/STOI:** các chỉ số chất lượng/độ rõ tiếng nói được thiết kế cho một số bài toán đánh giá speech signal; cần kiểm tra điều kiện áp dụng và không mặc định chúng phản ánh đầy đủ naturalness của TTS.

Các metric phổ thường hữu ích để debug nhưng tương quan với cảm nhận người nghe không hoàn hảo. Một waveform có spectral distance thấp vẫn có thể nghe thiếu tự nhiên; một waveform nghe tự nhiên có thể khác waveform tham chiếu về pha và chi tiết vi mô.

### 10.6. Real-Time Factor

Real-Time Factor:

$$
\operatorname{RTF}=
\frac{t_{\mathrm{generation}}}
{t_{\mathrm{audio}}}.
$$

RTF nhỏ hơn 1 nghĩa là mô hình tạo audio nhanh hơn thời lượng phát trong điều kiện đo. Cần báo riêng:

- RTF acoustic model.
- RTF vocoder.
- End-to-end RTF gồm frontend, acoustic model, vocoder và overhead.
- Batch size, hardware, sample rate và độ dài câu.

Với streaming TTS, cần đo time-to-first-audio, chunk latency và độ trễ lookahead; RTF toàn câu không phản ánh đầy đủ trải nghiệm tương tác.

## 11. Thiết kế tập đánh giá TTS

### 11.1. Tách train, validation và test

Không chia ngẫu nhiên các đoạn audio gần nhau từ cùng một bản ghi sang cả train và test nếu mục tiêu là đánh giá tổng quát hóa. Có thể split theo utterance, session, speaker hoặc nguồn thu tùy bài toán:

- Single-speaker TTS: test dùng câu chưa thấy, không trùng đoạn train.
- Multi-speaker TTS: cần xác định đánh giá speaker đã thấy hay speaker chưa thấy.
- Zero-shot voice cloning: test speaker và reference utterance phải được tách theo protocol.

Ghi rõ giao thức để người đọc biết mô hình được đánh giá trong điều kiện nào.

### 11.2. Nội dung test

Một tập test nên bao phủ:

- Câu ngắn, câu dài và câu có nhiều mệnh đề.
- Câu hỏi, câu cảm thán, câu kể và dấu câu đa dạng.
- Số, ngày tháng, giờ, tiền tệ, đơn vị và ký hiệu.
- Tên riêng, từ hiếm, từ mượn và thuật ngữ.
- Âm vị hiếm, chuỗi phụ âm/nguyên âm khó.
- Các kiểu ngữ điệu và tốc độ nói.
- Câu chứa từ đồng âm hoặc phụ thuộc ngữ cảnh nếu ngôn ngữ có.

Với tiếng Việt, nên có ví dụ kiểm tra dấu thanh, từ đa âm tiết, số đọc theo ngữ cảnh, chữ viết tắt và tên riêng. Test set phải phản ánh ngôn ngữ và người dùng mục tiêu.

### 11.3. Listening test có kiểm soát

Quy trình gợi ý:

1. Chọn câu test cố định và kiểm tra transcript.
2. Sinh audio từ từng mô hình với cùng điều kiện speaker/style khi có thể.
3. Chuẩn hóa âm lượng theo protocol, tránh clipping; không xử lý làm thay đổi chất lượng tương đối.
4. Ẩn danh và random hóa thứ tự mẫu.
5. Cung cấp cùng thiết bị và hướng dẫn nghe.
6. Thu điểm naturalness, intelligibility hoặc similarity riêng biệt.
7. Có mẫu lặp để phát hiện người chấm thiếu nhất quán.
8. Tính trung bình, độ lệch chuẩn, khoảng tin cậy và phân tích theo câu/người nghe.

Không nên cho người nghe biết model name hoặc thứ tự “baseline/new model” vì kỳ vọng có thể ảnh hưởng điểm.

## 12. Ví dụ tính RTF và thống kê đánh giá

### 12.1. Tính RTF

Giả sử hệ thống tạo 20 giây âm thanh trong 4 giây:

$$
\operatorname{RTF}=\frac{4}{20}=0.2.
$$

Hệ thống tạo nhanh gấp năm lần thời lượng phát trong điều kiện đo. Nếu thời gian đo chỉ tính vocoder mà không tính frontend và acoustic model, phải ghi rõ đây là vocoder RTF.

### 12.2. Code tính RTF

~~~python
import time

def measure_rtf(synthesize, text):
    start = time.perf_counter()
    audio, sample_rate = synthesize(text)
    elapsed = time.perf_counter() - start

    duration = len(audio) / sample_rate
    rtf = elapsed / max(duration, 1e-12)
    return {
        "generation_seconds": elapsed,
        "audio_seconds": duration,
        "rtf": rtf,
    }
~~~

Hàm giả định synthesize trả waveform một chiều hoặc mảng có chiều đầu là sample. Nếu audio nhiều kênh, phải tính duration theo số frame chứ không nhân số kênh vào số sample. Để benchmark ổn định, warmup trước, lặp nhiều câu, đo percentile và ghi rõ có tính thời gian load model hay không.

### 12.3. Tổng hợp điểm MOS

~~~python
from statistics import mean, stdev

ratings = [4, 4, 5, 3, 4, 4, 5, 4]
mos = mean(ratings)
std = stdev(ratings)

print("MOS:", mos)
print("Sample standard deviation:", std)
~~~

Ví dụ chỉ minh họa cách tính trung bình và độ lệch chuẩn mẫu. MOS chính thức cần nhiều người nghe, nhiều câu, sampling protocol và phân tích khoảng tin cậy; không kết luận chất lượng chỉ từ một nhóm điểm nhỏ.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Đọc sai số hoặc viết tắt | Text normalization/frontend | Kiểm tra normalized text và phoneme sequence |
| Bỏ hoặc lặp từ | Attention/alignment hoặc duration | Xem alignment, duration và audio theo từng câu |
| Nhịp nói đều, thiếu ngữ điệu | Pitch/energy/style modeling yếu | Nghe câu hỏi/câu cảm thán, xem F0 contour |
| Giọng rè hoặc có tiếng kim loại | Vocoder, Mel scaling hoặc dữ liệu | So Mel, waveform và cấu hình frontend |
| Âm thanh bị méo cao độ | Sample rate/resampling hoặc pitch conditioning | Kiểm tra metadata và waveform thực |
| Cuối câu bị cắt | Stop prediction, duration hoặc chunk boundary | Kiểm tra end padding và logic stop |
| Âm thanh có khoảng lặng bất thường | Alignment/duration hoặc silence handling | Xem frame duration và VAD |
| Multi-speaker bị lẫn giọng | Speaker conditioning hoặc speaker labels sai | Kiểm tra speaker embedding và phân bố dữ liệu |
| Train loss thấp nhưng MOS thấp | Objective không phản ánh cảm nhận hoặc overfit | Nghe mẫu, phân tích loss và dữ liệu |
| Vocoder tốt với Mel thật nhưng kém với Mel dự đoán | Exposure/distribution mismatch giữa hai giai đoạn | So sánh phân phối Mel predicted và ground truth |
| TTS tự nhiên nhưng đọc sai từ | Acoustic naturalness không bảo đảm intelligibility | ASR proxy, transcript audit và human listening |
| Inference chậm dù model nhỏ | Autoregressive generation, vocoder hoặc frontend bottleneck | Profile từng stage và đo RTF riêng |

### 13.1. Teacher-forced Mel và predicted Mel

Khi đánh giá vocoder riêng, có thể cấp Mel ground truth để đo khả năng tái tạo. Nhưng khi đánh giá toàn hệ thống, phải cấp Mel do acoustic model dự đoán. Hai kết quả trả lời hai câu hỏi khác nhau:

- Ground-truth Mel: vocoder tái tạo tốt đến đâu khi điều kiện sạch?
- Predicted Mel: hệ thống TTS hoàn chỉnh hoạt động tốt đến đâu?

Nếu chỉ đánh giá vocoder trên ground-truth Mel, lỗi của acoustic model sẽ bị bỏ qua.

### 13.2. Kiểm tra cấu hình frontend nhất quán

Sai lệch giữa train và inference ở các thông số FFT, hop, Mel bins, f_min/f_max, normalization hoặc sample rate có thể làm vocoder tạo audio kém. Nên lưu toàn bộ cấu hình frontend trong checkpoint/config và kiểm tra bằng một audio mẫu qua cả hai pipeline.

## 14. Quy trình xây dựng và đánh giá TTS

1. **Xác định yêu cầu:** ngôn ngữ, speaker, style, streaming/offline, sample rate và latency.
2. **Chuẩn bị dữ liệu:** kiểm tra quyền sử dụng, chất lượng audio, transcript, speaker labels và độ phủ âm vị.
3. **Chuẩn hóa text:** xây frontend cho số, ngày tháng, viết tắt, tên riêng và dấu câu.
4. **Chuẩn hóa audio:** sample rate, channel, clipping, loudness và silence theo một quy tắc.
5. **Tạo alignment/features:** trích Mel, duration, pitch và energy; kiểm tra alignment.
6. **Chọn acoustic model:** autoregressive, non-autoregressive, VITS, diffusion hoặc codec-token tùy yêu cầu.
7. **Chọn vocoder:** waveform autoregressive, GAN-based hoặc neural codec decoder.
8. **Huấn luyện theo loss phù hợp:** Mel/duration/prosody cho acoustic model; STFT/adversarial/feature matching cho vocoder.
9. **Đánh giá module riêng:** acoustic feature error, vocoder reconstruction và latency từng stage.
10. **Đánh giá end-to-end:** MOS, intelligibility, speaker similarity, pronunciation và RTF.
11. **Phân tích nhóm lỗi:** câu dài, số, tên riêng, âm vị khó, speaker, style và điều kiện dữ liệu.
12. **Kiểm tra triển khai:** memory, throughput, streaming delay, concurrency và regression sau cập nhật.

## 15. Bảng so sánh kiến trúc

| Mô hình | Vai trò chính | Cách sinh | Điểm mạnh | Đánh đổi |
|---|---|---|---|---|
| Tacotron 2 | Acoustic model | Autoregressive Mel decoder + attention | Prosody tốt, alignment có thể quan sát | Sinh tuần tự, attention có thể lỗi |
| FastSpeech 2 | Acoustic model | Non-autoregressive, duration-based | Nhanh, kiểm soát duration/pitch/energy | Phụ thuộc alignment và duration |
| VITS | End-to-end TTS | Latent/flow + adversarial waveform generation | Tích hợp nhiều thành phần, chất lượng cao | Huấn luyện và cân bằng loss phức tạp |
| Diffusion TTS | Acoustic generator | Nhiều bước denoising | Chất lượng/đa dạng tốt trong một số cấu hình | Sampling nhiều bước có thể chậm |
| WaveNet | Vocoder | Autoregressive waveform | Chất lượng cao, mô hình hóa tín hiệu chi tiết | Inference tuần tự |
| WaveRNN | Vocoder | Autoregressive waveform | Có thể tối ưu cho inference | Vẫn có nút thắt tuần tự |
| Parallel WaveGAN | Vocoder | GAN, sinh song song | Tốc độ cao hơn autoregressive | Cần ổn định GAN và kiểm soát artifact |
| HiFi-GAN | Vocoder | GAN với multi-period/multi-scale discriminators | Chất lượng tốt, inference nhanh | Nhạy với dữ liệu và cấu hình train |
| Neural codec | Audio decoder | Decode codec tokens | Phù hợp mô hình sinh token âm thanh | Phụ thuộc codec, bitrate và token modeling |

Bảng này mô tả các hướng tiêu biểu; hiệu năng thực tế phụ thuộc implementation, dữ liệu, phần cứng và recipe huấn luyện.

## 16. Bài tập tự kiểm tra

1. Nêu vai trò khác nhau của text frontend, acoustic model và vocoder.
2. Vì sao Mel spectrogram thường được dùng làm biểu diễn trung gian trong TTS?
3. Một hệ thống có sample rate 24 kHz nhưng waveform được phát như 16 kHz. Điều gì có thể xảy ra nếu chỉ đổi metadata?
4. Tacotron 2 dùng attention và autoregressive decoder để giải quyết vấn đề nào?
5. Vì sao FastSpeech 2 cần duration predictor và Length Regulator?
6. Pitch loss nên xử lý thế nào ở frame unvoiced?
7. VITS khác pipeline acoustic model + vocoder tách rời ở điểm nào?
8. Vì sao WaveNet vocoder có thể chậm khi inference?
9. Multi-period discriminator trong HiFi-GAN hỗ trợ học đặc trưng nào của waveform theo trực giác?
10. Tại sao Mel L1 loss thấp không bảo đảm MOS cao?
11. Phân biệt MOS và CMOS.
12. Vì sao ASR-based WER chỉ là proxy cho intelligibility của TTS?
13. Một vocoder có RTF=0,3. Diễn giải ý nghĩa trong điều kiện benchmark.
14. Vì sao phải đánh giá vocoder cả trên ground-truth Mel và predicted Mel?
15. Thiết kế tập test TTS tiếng Việt có kiểm tra số, tên riêng, dấu thanh, câu dài và multi-speaker.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Frontend chuẩn hóa/chuyển văn bản thành biểu diễn ngôn ngữ; acoustic model dự đoán đặc trưng âm học; vocoder tái tạo waveform.
2. Mel gọn hơn waveform, biểu diễn thời gian-tần số hữu ích và thuận tiện để học ánh xạ sang waveform.
3. Thời lượng và cao độ sẽ sai vì cùng dãy mẫu được diễn giải ở tốc độ khác; phải resample waveform thực sự.
4. Attention căn chỉnh text với frame; decoder sinh Mel tuần tự theo ngữ cảnh trước đó.
5. Duration xác định số frame cho mỗi token; Length Regulator mở rộng token-level states thành frame-level states.
6. Dùng voiced mask hoặc biểu diễn voiced/unvoiced riêng, tránh coi F0=0 ở vùng unvoiced là nhãn pitch thông thường.
7. VITS kết hợp latent representation, alignment, flow, duration và adversarial waveform generator trong một mô hình end-to-end.
8. Nó sinh waveform autoregressive, nên các bước phụ thuộc tuần tự vào sample trước.
9. Discriminator nhìn tín hiệu ở các chu kỳ khác nhau để nhận ra cấu trúc tuần hoàn/đặc trưng âm học mà một scale đơn có thể bỏ qua.
10. Mel loss không đo đầy đủ pha, artifact, prosody và cảm nhận tự nhiên của người nghe.
11. MOS chấm chất lượng từng mẫu; CMOS/preference test so sánh tương đối giữa các mẫu/hệ thống.
12. ASR evaluator có thể sai hoặc tự sửa lỗi bằng language model; nó không thay thế người nghe.
13. Thời gian tạo audio bằng 30% thời lượng phát, tức nhanh khoảng 3,33 lần trong cấu hình benchmark.
14. Ground-truth Mel đo riêng khả năng tái tạo của vocoder; predicted Mel đánh giá vocoder dưới phân phối đầu vào thực tế của hệ thống.
15. Tách test theo utterance/session/speaker theo mục tiêu; phân tầng câu thường, số/ngày/giờ, tên riêng, từ ngoại ngữ, âm vị khó, dấu thanh, câu dài và nhiều speaker; chấm MOS, intelligibility, speaker similarity và RTF theo protocol cố định.

</details>

**Ghi nhớ:** Acoustic model quyết định biểu diễn âm học và cách văn bản được hiện thực hóa thành thời gian, cao độ, năng lượng và prosody; vocoder biến biểu diễn đó thành waveform. Tacotron 2 sinh Mel autoregressive, FastSpeech 2 dùng duration để sinh song song, VITS tích hợp latent/alignment/adversarial generation, còn vocoder có thể autoregressive hoặc GAN-based. Đánh giá TTS cần kết hợp nghe người thật, intelligibility, speaker similarity, metric âm học và tốc độ; không dùng một loss hay một metric đơn lẻ để đại diện cho toàn bộ chất lượng.
