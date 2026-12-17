# Phân biệt nhận dạng giọng nói, nhận diện người nói và tổng hợp giọng nói

Âm thanh lời nói chứa ít nhất hai loại thông tin quan trọng: **nội dung ngôn ngữ** và **đặc điểm của người phát âm**. Một hệ thống có thể cần chuyển lời nói thành văn bản, xác định người đang nói, xác định thời điểm từng người tham gia hội thoại, hoặc tạo lời nói từ văn bản. Các nhiệm vụ này cùng xử lý tín hiệu giọng nói nhưng có mục tiêu và đầu ra khác nhau.

Ba bài toán cần phân biệt:

- **Nhận dạng giọng nói (Automatic Speech Recognition - ASR):** trả lời câu hỏi “người nói đã nói gì?” bằng cách chuyển tín hiệu âm thanh thành chuỗi từ hoặc ký tự.
- **Nhận diện người nói (Speaker Recognition):** trả lời câu hỏi “ai đang nói?” bằng cách xác minh hoặc phân loại danh tính người nói dựa trên đặc trưng giọng.
- **Tổng hợp giọng nói (Text-to-Speech - TTS):** trả lời câu hỏi “làm thế nào tạo lời nói?” bằng cách chuyển văn bản thành tín hiệu âm thanh.

Một hệ thống hội thoại có thể dùng cả ba: ASR nhận câu người dùng nói, speaker recognition xác minh hoặc phân biệt người nói, còn TTS đọc câu trả lời thành tiếng. Tuy nhiên, không thể dùng metric của ASR để kết luận chất lượng nhận diện người nói hoặc chất lượng âm thanh tổng hợp.

Bài thuộc chương **Mạng cho giọng nói** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Phân biệt ASR, speaker verification, speaker identification, diarization và TTS.
- Mô tả pipeline xử lý âm thanh từ waveform đến feature và đầu ra.
- So sánh các kiến trúc ASR như CTC, attention encoder-decoder và RNN-T.
- Giải thích speaker embedding, metric learning và cách so khớp người nói.
- Mô tả pipeline TTS gồm text frontend, acoustic model và vocoder.
- Chọn loss, metric và dữ liệu phù hợp cho từng bài toán.
- Nhận diện các yếu tố ảnh hưởng như sample rate, nhiễu, accent, tốc độ nói và điều kiện thu âm.

## 1. Ba câu hỏi, ba đầu ra khác nhau

| Bài toán | Câu hỏi cần trả lời | Đầu vào | Đầu ra điển hình |
|---|---|---|---|
| ASR | Nội dung lời nói là gì? | Âm thanh | Văn bản, token hoặc chuỗi ký tự |
| Speaker verification | Hai đoạn âm thanh có cùng người nói không? | Hai đoạn âm thanh | Điểm tương đồng hoặc quyết định same/different |
| Speaker identification | Đoạn âm thanh thuộc người nào trong danh sách? | Một đoạn âm thanh và tập danh tính đã biết | Nhãn người nói hoặc unknown |
| Speaker diarization | Ai nói ở thời điểm nào? | Âm thanh hội thoại | Các đoạn thời gian gắn speaker label |
| TTS | Văn bản này được đọc thành âm thanh như thế nào? | Văn bản và tùy chọn giọng | Waveform hoặc codec/audio tokens |

### 1.1. Ví dụ một câu nói

Giả sử một người nói câu: “Ngày mai tôi sẽ đến lúc tám giờ.”

- ASR tạo văn bản: “Ngày mai tôi sẽ đến lúc tám giờ.”
- Speaker verification so đoạn này với mẫu giọng đã đăng ký và ước lượng hai đoạn có cùng người nói hay không.
- Speaker identification chọn một danh tính trong tập người nói đã biết, hoặc trả về unknown nếu không đủ bằng chứng.
- Diarization xác định đoạn thời gian nào thuộc speaker_1, speaker_2... trong một cuộc họp.
- TTS nhận văn bản trên và tạo waveform đọc câu đó theo giọng, tốc độ, ngữ điệu được cấu hình.

ASR có thể nhận đúng từng từ mà không biết người nói là ai. Speaker recognition có thể nhận ra người nói ngay cả khi câu nói khác hoàn toàn. TTS có thể phát âm câu đúng nhưng giọng đọc không tự nhiên hoặc không giống giọng được yêu cầu.

## 2. Tín hiệu lời nói và biểu diễn âm thanh

### 2.1. Waveform

Âm thanh số được biểu diễn bằng chuỗi mẫu:

$$
x[n],\quad n=0,1,\ldots,N-1.
$$

Sample rate \(f_s\) cho biết số mẫu được ghi trong một giây. Thời lượng tín hiệu:

$$
T=\frac{N}{f_s}.
$$

Ví dụ, một tín hiệu có 160.000 mẫu ở 16.000 Hz có thời lượng:

$$
T=\frac{160000}{16000}=10\text{ giây}.
$$

Sample rate không chỉ là metadata. Nếu diễn giải cùng một dãy mẫu ở sample rate sai, tốc độ phát, cao độ và thời lượng đều thay đổi. Khi resample, phải thực hiện phép biến đổi tín hiệu thực sự, không chỉ đổi nhãn sample rate.

### 2.2. STFT và spectrogram

Lời nói thay đổi theo thời gian. Short-Time Fourier Transform (STFT) phân tích tín hiệu trong các cửa sổ ngắn chồng lấn:

$$
X(m,k)=
\sum_n x[n]w[n-mH]e^{-j2\pi kn/N_{\mathrm{FFT}}},
$$

trong đó w là cửa sổ phân tích, H là hop length và \(N_{\mathrm{FFT}}\) là kích thước FFT.

Spectrogram biểu diễn năng lượng theo thời gian và tần số. Log-magnitude spectrogram hoặc log-Mel spectrogram thường được dùng làm feature:

1. Chia waveform thành các frame.
2. Tính STFT.
3. Lấy magnitude hoặc power.
4. Chiếu qua Mel filter bank nếu cần.
5. Lấy log với một epsilon nhỏ để tránh log(0).

Mel scale có độ phân giải tần số dày hơn ở vùng thấp, phù hợp một số đặc tính cảm nhận âm thanh. Tuy nhiên, mô hình hiện đại cũng có thể học trực tiếp từ waveform hoặc dùng codec/audio representation.

### 2.3. Frame, hop và độ phân giải thời gian

Với frame length L mẫu và hop H mẫu, số frame gần đúng là:

$$
N_{\mathrm{frames}}\approx
1+\left\lfloor\frac{N-L}{H}\right\rfloor
$$

nếu không padding và N không nhỏ hơn L. Hop nhỏ tạo nhiều frame hơn, giữ độ phân giải thời gian tốt hơn nhưng tăng compute và bộ nhớ.

Ví dụ ở 16 kHz:

- Frame 25 ms tương đương 400 mẫu.
- Hop 10 ms tương đương 160 mẫu.

Các giá trị này là cấu hình thường gặp, không phải tiêu chuẩn bắt buộc. ASR, speaker recognition và TTS có thể dùng frontend khác nhau.

### 2.4. Tiền xử lý chung và khác biệt theo nhiệm vụ

Các bước có thể gặp:

- Đọc đúng sample rate, số kênh và encoding.
- Chuyển stereo sang mono khi mô hình yêu cầu, hoặc giữ nhiều kênh nếu thông tin không gian có ích.
- Resample đúng cách về sample rate mục tiêu.
- Loại DC offset hoặc xử lý clipping khi phù hợp.
- Chuẩn hóa biên độ theo quy tắc nhất quán.
- Phát hiện đoạn im lặng hoặc cắt khoảng lặng nếu pipeline cho phép.
- Chia đoạn dài thành chunk và giữ thông tin timestamp.

Không nên áp dụng một pipeline tiền xử lý giống hệt cho cả ba nhiệm vụ. ASR cần bảo toàn âm vị và ranh giới từ; speaker recognition cần giữ đặc trưng giọng, nên các phép biến đổi làm thay đổi pitch/timbre phải được cân nhắc; TTS cần dữ liệu âm thanh sạch và căn chỉnh văn bản chính xác.

## 3. Nhận dạng giọng nói (ASR)

ASR ánh xạ tín hiệu lời nói thành chuỗi ký hiệu ngôn ngữ:

$$
X_{\mathrm{audio}}\longrightarrow
\hat{Y}_{\mathrm{text}}.
$$

Đầu vào có thể là waveform hoặc acoustic features; đầu ra có thể là ký tự, subword token, wordpiece hoặc đơn vị ngôn ngữ khác.

### 3.1. Pipeline ASR

~~~text
Waveform
   |
   v
Resample / channel handling
   |
   v
Acoustic frontend
   |
   v
Encoder (CNN / RNN / Transformer)
   |
   v
Sequence modeling / decoder
   |
   v
Token sequence
   |
   v
Detokenize / text normalization
   |
   v
Transcript
~~~

Các hệ thống end-to-end có thể gộp nhiều thành phần vào một mạng. Pipeline trên giúp phân biệt chức năng và nơi phát sinh lỗi.

### 3.2. CTC: Connectionist Temporal Classification

CTC phù hợp khi có chuỗi frame âm thanh dài hơn chuỗi nhãn và không có căn chỉnh frame-to-token chính xác. Mô hình dự đoán phân phối nhãn ở từng frame, gồm cả blank symbol. Một phép collapse sẽ gộp các nhãn lặp liên tiếp và bỏ blank để tạo chuỗi cuối.

CTC tối ưu xác suất của chuỗi nhãn bằng cách cộng xác suất trên mọi alignment hợp lệ:

$$
P(Y\mid X)=
\sum_{\pi\in\mathcal{B}^{-1}(Y)}P(\pi\mid X),
$$

trong đó \(\pi\) là chuỗi nhãn theo frame và \(\mathcal{B}\) là phép collapse.

Ưu điểm:

- Không cần gán nhãn thời gian chính xác cho từng token.
- Decoder tương đối đơn giản.
- Có thể huấn luyện song song theo frame.

Hạn chế:

- Giả định độc lập có điều kiện giữa các frame đầu ra trong phép phân rã CTC.
- Cần xử lý blank/repeated labels chính xác.
- Đầu ra có thể cần language model hoặc decoder bổ sung để cải thiện tính hợp lý ngôn ngữ.

### 3.3. Attention encoder-decoder

Encoder biến âm thanh thành chuỗi biểu diễn ẩn. Decoder sinh token văn bản từng bước, dùng attention để truy cập các vị trí âm thanh:

$$
P(Y\mid X)=
\prod_{t=1}^{T_y}
P(y_t\mid y_{<t},X).
$$

Ưu điểm:

- Mô hình hóa trực tiếp chuỗi đầu ra có điều kiện trên âm thanh.
- Có thể học alignment mềm giữa token và frame.
- Linh hoạt với tokenization và tác vụ đa nhiệm.

Hạn chế:

- Decoder tự hồi quy có thể tăng latency.
- Attention có thể bỏ sót hoặc lặp đoạn nếu alignment không tốt.
- Sinh token có thể khó streaming nếu kiến trúc cần nhìn toàn bộ tín hiệu.

### 3.4. RNN-Transducer (RNN-T)

RNN-T kết hợp:

- **Encoder:** biểu diễn frame âm thanh.
- **Prediction network:** biểu diễn ngữ cảnh token đã sinh.
- **Joint network:** kết hợp hai nhánh để dự đoán token tiếp theo hoặc blank.

RNN-T hỗ trợ cách sinh tăng dần theo thời gian và thường được dùng trong ASR streaming. Tuy nhiên, triển khai và huấn luyện phức tạp hơn CTC đơn giản; latency còn phụ thuộc chunking, lookahead và chiến lược decode.

### 3.5. Transformer và mô hình ASR hiện đại

Transformer encoder có thể thay CNN/RNN hoặc kết hợp với convolution subsampling để giảm số frame. Một số hệ thống dùng encoder-decoder Transformer; một số dùng kiến trúc streaming hoặc transducer.

Mô hình pretrained trên lượng audio lớn có thể chuyển giao sang nhiều accent, ngôn ngữ và miền. Dù vậy, hiệu năng trên dữ liệu thực tế vẫn phụ thuộc chất lượng audio, miền thu âm, từ vựng chuyên ngành và điều kiện triển khai.

### 3.6. Loss và metric của ASR

Các loss thường gặp:

- CTC loss cho mô hình CTC.
- Cross-entropy teacher-forcing cho attention encoder-decoder.
- RNN-T loss cho transducer.
- Auxiliary loss hoặc multi-task loss để hỗ trợ biểu diễn.

Metric phổ biến nhất là Word Error Rate (WER):

$$
\operatorname{WER}=\frac{S+D+I}{N},
$$

trong đó S là số từ thay thế (substitution), D là số từ bị xóa (deletion), I là số từ chèn (insertion), N là số từ trong transcript tham chiếu.

Character Error Rate (CER) dùng ký tự thay vì từ:

$$
\operatorname{CER}=\frac{S_c+D_c+I_c}{N_c}.
$$

Với tiếng Việt, WER phụ thuộc quy tắc tách từ và chuẩn hóa. Ví dụ “thành phố” có thể được xử lý như hai token theo khoảng trắng, trong khi một số đơn vị ngôn ngữ được viết cách nhau nhưng mang ý nghĩa từ ghép. Khi báo WER, phải mô tả quy tắc chuẩn hóa dấu câu, chữ hoa/thường, số, viết tắt và tokenizer.

## 4. Nhận diện người nói (Speaker Recognition)

Speaker recognition tập trung vào đặc điểm tương đối ổn định của giọng người nói, chẳng hạn cộng hưởng đường thanh, cách phát âm và đặc trưng giọng. Mục tiêu không phải chép lại nội dung câu nói.

Một biểu diễn thường dùng là speaker embedding:

$$
e=f_\theta(X)\in\mathbb{R}^{d},
$$

trong đó f là mạng trích xuất embedding từ đoạn âm thanh. Các đoạn của cùng người nói được kỳ vọng có embedding gần nhau hơn các đoạn của người khác, dù nội dung, microphone hoặc điều kiện thu âm có thể khác.

### 4.1. Speaker verification: xác minh 1:1

Hệ thống nhận:

- Một đoạn giọng đăng ký (enrollment).
- Một đoạn giọng cần xác minh (test).

Mô hình tính điểm tương đồng \(s(e_1,e_2)\), rồi so với threshold:

$$
\text{accept}=
\begin{cases}
1,&s(e_1,e_2)\ge\tau,\\
0,&s(e_1,e_2)<\tau.
\end{cases}
$$

Nếu điểm cao hơn ngưỡng, hệ thống chấp nhận giả thuyết hai đoạn thuộc cùng người nói. Ngưỡng \(\tau\) cần được chọn trên validation set theo chi phí của false accept và false reject.

### 4.2. Speaker identification: xác định 1:N

Hệ thống so embedding đầu vào với một tập người nói đã đăng ký và tìm danh tính có điểm cao nhất. Trong closed-set identification, giả định người nói luôn thuộc danh sách. Trong open-set identification, người nói có thể không nằm trong danh sách; hệ thống cần threshold để trả về unknown thay vì buộc chọn một danh tính.

Verification và identification không phải cùng một giao thức:

- Verification kiểm tra một tuyên bố danh tính.
- Identification tìm danh tính phù hợp nhất trong tập ứng viên.

Kích thước gallery, cách tạo enrollment template và số lượng danh tính ảnh hưởng kết quả identification.

### 4.3. Speaker diarization: ai nói khi nào?

Diarization chia bản ghi hội thoại thành các đoạn và gán speaker label:

~~~text
00:00.0 - 00:03.4   speaker_1
00:03.4 - 00:06.1   speaker_2
00:06.1 - 00:08.0   speaker_1
~~~

Diarization không nhất thiết biết tên thật của người nói. Label speaker_1 chỉ là định danh nhất quán trong bản ghi. Hệ thống thường gồm voice activity detection, speaker embedding, segmentation/clustering và xử lý overlap.

Khi hai người nói chồng lấn, diarization có thể cần gán nhiều speaker cùng thời điểm. Nếu hệ thống chỉ cho phép một speaker tại một frame, overlap speech sẽ tạo lỗi.

### 4.4. Speaker embedding và metric learning

Các kiến trúc phổ biến:

- **d-vector:** mạng học embedding từ frame hoặc đoạn âm thanh, thường dùng DNN.
- **x-vector:** kiến trúc TDNN tổng hợp thông tin theo thời gian rồi tạo utterance-level embedding.
- **ECAPA-TDNN:** mở rộng TDNN với channel attention, multi-layer feature aggregation và các thành phần cải thiện biểu diễn speaker.
- **Transformer-based encoder:** dùng self-attention để tổng hợp ngữ cảnh dài hơn.

Loss thường gặp:

- Softmax classification trên speaker ID trong training.
- Additive Angular Margin Softmax (AAM-Softmax) hoặc các margin-based classification loss để tăng phân tách embedding.
- Contrastive loss hoặc triplet loss để kéo gần cặp cùng người và đẩy xa cặp khác người.

Ví dụ triplet loss:

$$
L_{\mathrm{triplet}}=
\max\left(0,
d(e_a,e_p)-d(e_a,e_n)+m
\right),
$$

trong đó a là anchor, p là positive cùng người nói, n là negative khác người nói, m là margin và d là khoảng cách embedding.

### 4.5. Scoring

Cosine similarity:

$$
\operatorname{cos}(e_1,e_2)=
\frac{e_1^\top e_2}{\|e_1\|_2\|e_2\|_2}.
$$

Có thể dùng cosine score trực tiếp hoặc Probabilistic Linear Discriminant Analysis (PLDA) để đánh giá giả thuyết same-speaker/different-speaker. Cần chuẩn hóa embedding và chọn scoring backend phù hợp với dữ liệu triển khai.

### 4.6. Metric của speaker recognition

- **False Acceptance Rate (FAR):** tỷ lệ cặp khác người bị chấp nhận nhầm.
- **False Rejection Rate (FRR):** tỷ lệ cặp cùng người bị từ chối nhầm.
- **Equal Error Rate (EER):** điểm mà FAR và FRR bằng nhau hoặc gần bằng nhau khi thay đổi threshold.
- **Detection Error Tradeoff (DET):** biểu diễn quan hệ giữa lỗi false accept và false reject theo threshold.
- **minDCF:** chi phí phát hiện tối thiểu theo prior và cost đã định.

Không có một threshold tối ưu cho mọi sản phẩm. Hệ thống mở khóa thiết bị, tổng đài và phân tích hội thoại có thể có mức chấp nhận rủi ro khác nhau. Phải báo FAR/FRR tại operating point thực tế, không chỉ báo EER.

## 5. Tổng hợp giọng nói (Text-to-Speech)

TTS ánh xạ văn bản thành tín hiệu lời nói:

$$
Y_{\mathrm{text}}\longrightarrow
\hat{X}_{\mathrm{audio}}.
$$

Đầu ra có thể là waveform trực tiếp hoặc biểu diễn âm thanh trung gian được vocoder/decoder chuyển thành waveform.

### 5.1. Pipeline TTS

~~~text
Text
 |
 v
Text frontend
Normalization / tokenization / phoneme
 |
 v
Linguistic representation
 |
 v
Acoustic model
Mel spectrogram / codec representation
 |
 v
Vocoder / audio decoder
 |
 v
Waveform
~~~

Text frontend xử lý số, ngày tháng, viết tắt, dấu câu, từ ngoại ngữ và chuyển tự vị thành âm vị khi kiến trúc yêu cầu. Lỗi frontend có thể khiến mô hình phát âm sai dù acoustic model tốt.

### 5.2. Acoustic model

Acoustic model dự đoán biểu diễn âm thanh có điều kiện trên văn bản và có thể cả speaker/style:

$$
\hat{M}=g_\theta(\text{text},\text{speaker},\text{style}).
$$

Một số hướng:

- **Tacotron 2:** mô hình encoder-decoder attention dự đoán Mel spectrogram; vocoder tạo waveform.
- **FastSpeech 2:** mô hình non-autoregressive dùng duration, pitch và energy để điều khiển độ dài/đặc trưng phát âm.
- **VITS:** kết hợp các thành phần latent-variable, alignment và adversarial training trong một kiến trúc end-to-end.
- **Diffusion-based TTS:** tạo biểu diễn âm thanh qua nhiều bước khử nhiễu có điều kiện.

Mỗi hướng có đánh đổi giữa chất lượng, tốc độ, khả năng điều khiển và độ phức tạp huấn luyện.

### 5.3. Vocoder

Vocoder chuyển Mel spectrogram hoặc biểu diễn âm thanh khác thành waveform. Một số vocoder neural:

- WaveNet: sinh waveform autoregressive theo mẫu hoặc nhóm mẫu.
- WaveRNN: mô hình autoregressive hiệu quả hơn trong một số cấu hình.
- HiFi-GAN: vocoder GAN tạo waveform nhanh với chất lượng cao trong điều kiện phù hợp.
- Neural codec decoder: tái tạo waveform từ chuỗi audio codes.

Vocoder ảnh hưởng lớn đến độ tự nhiên, nhiễu nền, âm sắc và artifact. Nếu acoustic model tốt nhưng vocoder kém, âm thanh cuối vẫn có thể khó nghe.

### 5.4. Speaker-conditioned TTS và voice cloning

Multi-speaker TTS có thể nhận speaker ID hoặc speaker embedding để điều khiển giọng:

$$
\hat{X}=g_\theta(\text{text},e_{\mathrm{speaker}}).
$$

Voice cloning dùng một lượng mẫu giọng tham chiếu để điều kiện hóa hoặc thích nghi hệ thống nhằm tạo giọng gần với người đó. Chất lượng phụ thuộc độ dài, chất lượng và tính đa dạng của mẫu tham chiếu.

Khả năng tạo giọng giống một cá nhân cần được quản lý theo quyền sử dụng và sự đồng ý của người có giọng. Trong ứng dụng, nên có quy trình xác thực quyền, giới hạn mục đích và ghi nhận nội dung tổng hợp khi phù hợp.

### 5.5. Loss của TTS

Loss tùy kiến trúc, có thể gồm:

- L1/L2 loss giữa Mel spectrogram dự đoán và tham chiếu.
- Duration/pitch/energy prediction loss.
- KL divergence hoặc variational objective cho latent variables.
- Adversarial loss cho generator/discriminator.
- Feature matching loss trong vocoder.
- Alignment hoặc monotonicity-related objective.

Không có một loss duy nhất áp dụng cho mọi TTS. Mô hình end-to-end thường kết hợp nhiều thành phần và cần cân bằng hệ số loss.

### 5.6. Metric của TTS

- **Mean Opinion Score (MOS):** người nghe chấm chất lượng cảm nhận theo thang điểm được định nghĩa, thường đánh giá naturalness.
- **Speaker similarity:** mức độ giọng tổng hợp giống speaker tham chiếu, có thể dùng human rating hoặc speaker embedding score.
- **Intelligibility:** mức dễ hiểu, có thể đánh giá qua người nghe hoặc ASR-based proxy.
- **Word error rate từ ASR:** dùng ASR độc lập để kiểm tra nội dung phát ra, nhưng kết quả phụ thuộc độ chính xác của ASR evaluator.
- **Real-Time Factor (RTF):**

$$
\operatorname{RTF}=
\frac{\text{thời gian tạo âm thanh}}
{\text{thời lượng âm thanh đầu ra}}.
$$

RTF nhỏ hơn 1 nghĩa là tạo âm thanh nhanh hơn thời gian phát trong điều kiện đo. Cần nêu phần cứng, batch, độ dài câu và có tính thời gian tiền xử lý hay không.

MOS cần protocol rõ: số người nghe, thiết bị, âm lượng, câu mẫu, randomization và thang điểm. Điểm MOS từ nhóm người nghe khác nhau không nhất thiết so sánh trực tiếp được nếu protocol khác.

## 6. So sánh dữ liệu cần thiết cho ba bài toán

| Yếu tố | ASR | Speaker recognition | TTS |
|---|---|---|---|
| Tín hiệu đầu vào | Audio và transcript | Audio kèm speaker ID hoặc cặp cùng/khác người | Text căn chỉnh với audio, có thể có speaker/style |
| Nhãn cốt lõi | Nội dung từ/ký tự | Danh tính hoặc quan hệ speaker | Văn bản và audio tham chiếu |
| Đa dạng người nói | Quan trọng cho tổng quát hóa | Rất quan trọng để phân biệt người | Quan trọng nếu multi-speaker |
| Đa dạng nội dung | Từ vựng, câu, miền | Nội dung cần đa dạng để tránh embedding học thuộc câu | Câu, âm vị, dấu câu và ngữ cảnh |
| Điều kiện thu âm | Nhiễu, kênh, accent | Biến thiên kênh/nhiễu phải tách khỏi identity | Âm thanh sạch, nhất quán và căn chỉnh tốt |
| Độ dài mẫu | Câu ngắn đến đoạn dài | Enrollment/test đủ thông tin về speaker | Câu/đoạn đủ để học prosody và căn chỉnh |
| Đánh giá chính | WER/CER | EER, FAR/FRR, minDCF | MOS, intelligibility, similarity, RTF |

### 6.1. ASR cần dữ liệu ghép cặp audio-text

Transcript phải khớp với nội dung âm thanh. Dữ liệu sai dấu, thiếu từ, timestamp không chính xác hoặc transcript được chuẩn hóa không nhất quán tạo nhiễu nhãn.

Các yếu tố cần bao phủ:

- Ngôn ngữ, accent và phương ngữ.
- Tốc độ nói, ngập ngừng, nói chồng lấn.
- Nhiễu môi trường, microphone và codec.
- Từ hiếm, tên riêng, số, viết tắt và thuật ngữ chuyên ngành.
- Cách viết transcript: dấu câu, chữ số, chữ hoa/thường.

### 6.2. Speaker recognition cần nhiều phiên thu của cùng một người

Nếu mỗi speaker chỉ có một bản ghi, mô hình có thể học đặc điểm kênh hoặc nội dung thay vì đặc điểm người nói. Nên có nhiều phiên, câu nói và điều kiện thu khác nhau cho cùng người.

Split train/validation/test phải theo speaker hoặc protocol trial phù hợp. Nếu cùng một người xuất hiện ở train và test, đó có thể là thiết kế hợp lệ cho closed-set classification nhưng không phù hợp để tuyên bố khả năng generalize sang speaker chưa thấy. Phải nêu rõ giao thức.

### 6.3. TTS cần audio-text alignment và chất lượng thu âm

Audio và transcript phải tương ứng chính xác. Cắt sai đầu/cuối câu, transcript sai, clipping, reverb hoặc thay đổi microphone có thể tạo artifact.

Với single-speaker TTS, cần dữ liệu đủ đa dạng về âm vị, ngữ điệu và kiểu câu của speaker. Với multi-speaker TTS, cần speaker labels nhất quán và dữ liệu đủ cho từng người nói.

## 7. Các nhiệm vụ liên quan và cách kết hợp

### 7.1. Voice Activity Detection (VAD)

VAD xác định vùng có tiếng nói và vùng im lặng/âm thanh khác. Nó thường là bước tiền xử lý cho ASR, diarization hoặc speaker recognition. VAD không chép lời và cũng không xác định danh tính.

### 7.2. Speech enhancement và denoising

Speech enhancement giảm nhiễu hoặc tách lời nói khỏi nền. Đầu ra có thể là waveform sạch hơn hoặc mask phổ. Enhancement có thể cải thiện ASR trong môi trường nhiễu, nhưng xử lý quá mạnh có thể làm mất đặc trưng hữu ích cho speaker recognition hoặc làm giọng TTS bị biến dạng.

### 7.3. Spoken language understanding

Sau ASR, hệ thống có thể trích intent, entity hoặc hành động từ văn bản. Một mô hình end-to-end cũng có thể dự đoán intent trực tiếp từ audio. Đây là nhiệm vụ hiểu nội dung, khác với speaker identity.

### 7.4. Speech translation

Speech translation ánh xạ lời nói ngôn ngữ nguồn sang văn bản hoặc lời nói ngôn ngữ đích. Pipeline có thể gồm ASR rồi machine translation rồi TTS, hoặc mô hình speech-to-text/text-to-speech end-to-end.

Nếu đầu ra là tiếng nói dịch, cần đánh giá cả chất lượng dịch, tính đầy đủ, độ trễ và chất lượng tổng hợp.

### 7.5. Speaker diarization kết hợp ASR

Trong hội thoại nhiều người, có thể kết hợp transcript với speaker timestamps để tạo:

~~~text
[00:00.5 - 00:02.1] speaker_1: Xin chào mọi người.
[00:02.2 - 00:04.0] speaker_2: Chúng ta bắt đầu nhé.
~~~

ASR trả nội dung; diarization trả ranh giới và nhãn speaker. Nếu alignment từ và speaker segment không khớp, transcript có thể bị gán nhầm người nói.

## 8. Ví dụ metric: tính WER và RTF

### 8.1. WER bằng edit distance

WER dựa trên số phép thay thế, xóa và chèn tối thiểu để biến hypothesis thành reference. Ví dụ:

~~~text
Reference: tôi muốn đặt một chuyến xe
Hypothesis: tôi muốn đặt chuyến xe

S = 0, D = 1, I = 0, N = 6
WER = (0 + 1 + 0) / 6 = 0.1667
~~~

Ví dụ này tính token theo khoảng trắng và giả định đã chuẩn hóa văn bản. Nếu chuẩn hóa khác nhau, WER có thể đổi.

### 8.2. Code tính WER đơn giản

~~~python
def edit_distance(ref, hyp):
    prev = list(range(len(hyp) + 1))
    for i, ref_token in enumerate(ref, start=1):
        curr = [i]
        for j, hyp_token in enumerate(hyp, start=1):
            cost = 0 if ref_token == hyp_token else 1
            curr.append(min(
                prev[j] + 1,       # deletion
                curr[j - 1] + 1,  # insertion
                prev[j - 1] + cost,
            ))
        prev = curr
    return prev[-1]

def wer(reference, hypothesis):
    ref = reference.split()
    hyp = hypothesis.split()
    if not ref:
        return 0.0 if not hyp else float("inf")
    return edit_distance(ref, hyp) / len(ref)

print(wer(
    "tôi muốn đặt một chuyến xe",
    "tôi muốn đặt chuyến xe",
))
~~~

Hàm trên chỉ trả tổng edit distance chia cho số token tham chiếu; nó chưa tách riêng S, D, I và chưa thực hiện text normalization. Khi benchmark chính thức, dùng một implementation WER đã kiểm chứng và lưu rõ normalization/tokenization.

### 8.3. Real-Time Factor

Nếu tạo một đoạn audio dài 12 giây trong 3 giây:

$$
\operatorname{RTF}=\frac{3}{12}=0.25.
$$

Mô hình tạo nhanh gấp bốn lần thời lượng phát trong điều kiện benchmark đó. Nếu pipeline còn phải chờ tải model, tạo feature hoặc truyền dữ liệu qua mạng, cần xác định các bước đó có được tính vào latency hay không.

## 9. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng WER để đánh giá speaker recognition | Không đo được độ chính xác danh tính | Dùng FAR/FRR, EER, minDCF hoặc identification accuracy |
| Dùng speaker similarity để đánh giá ASR | Bỏ qua nội dung từ ngữ | Dùng WER/CER và đánh giá transcript |
| Nhầm diarization với identification | Gán speaker label nội bộ thành tên thật | Phân biệt speaker_1 trong bản ghi với danh tính đã xác minh |
| Đổi sample rate bằng cách sửa metadata | Tốc độ và cao độ tín hiệu sai | Resample waveform thực sự |
| Transcript không khớp audio | ASR học nhãn nhiễu | Kiểm tra căn chỉnh và chuẩn hóa transcript |
| Split speaker recognition ngẫu nhiên theo đoạn | Cùng speaker/phiên thu lọt vào hai split không đúng protocol | Split theo speaker/session và nêu rõ closed/open set |
| Chọn threshold trên test set | Ước lượng lỗi bị lạc quan | Chọn threshold trên validation, báo test một lần |
| TTS có transcript đúng nhưng âm thanh kém | Văn bản tốt không phản ánh naturalness | Đánh giá MOS, intelligibility và speaker similarity |
| Chỉ dùng MOS | Không phát hiện nội dung bị đọc sai | Kết hợp ASR-based intelligibility hoặc kiểm tra transcript |
| Không kiểm soát audio clipping/noise | Metric phản ánh chất lượng thu thay vì mô hình | Báo điều kiện thu, SNR và phân tích theo nhóm |
| Cắt audio mất đầu/cuối từ | ASR bỏ âm tiết hoặc TTS bị cụt | Dùng padding/crossfade và kiểm tra chunk boundary |
| Không xử lý overlap speech | Diarization gán sai người nói | Dùng overlap-aware segmentation và đánh giá riêng |
| Dùng giọng tham chiếu thiếu quyền | Rủi ro lạm dụng danh tính giọng nói | Chỉ dùng mẫu có quyền/đồng ý và kiểm soát mục đích |

## 10. Quy trình chọn mô hình theo mục tiêu

1. **Xác định đầu ra:** cần transcript, speaker identity, speaker timeline hay waveform tổng hợp?
2. **Xác định giao thức:** ngôn ngữ, số người nói, streaming/offline, closed/open set, single/multi-speaker.
3. **Kiểm tra dữ liệu:** sample rate, channel, transcript, speaker labels, audio quality và split.
4. **Chọn baseline:** CTC/attention/RNN-T cho ASR; embedding + scoring cho speaker recognition; acoustic model + vocoder cho TTS.
5. **Chọn loss:** CTC/sequence cross-entropy, metric learning/classification, hoặc reconstruction/adversarial/objective theo TTS.
6. **Chọn metric:** WER/CER; EER/FAR/FRR/minDCF; MOS/similarity/intelligibility/RTF.
7. **Đánh giá theo nhóm:** accent, giới tính nếu được phép và cần thiết, tuổi/miền giọng, microphone, noise, độ dài câu và speaker/session.
8. **Đo vận hành:** latency, RTF, streaming delay, memory và throughput.
9. **Phân tích lỗi:** từ hiếm, tên riêng, speaker confusion, overlap, phát âm sai, prosody và artifact.
10. **Triển khai có giám sát:** regression test, theo dõi drift và cập nhật dữ liệu có kiểm soát.

## 11. Bài tập tự kiểm tra

1. Một ứng dụng cần biến câu nói thành phụ đề. Bài toán chính là gì và metric nào phù hợp?
2. Một thiết bị cần kiểm tra người đang nói có đúng chủ tài khoản đã đăng ký không. Đây là verification hay identification?
3. Hệ thống ghi biên bản cuộc họp cần biết ai nói ở từng thời điểm. Vì sao diarization không tự cung cấp tên thật?
4. Một hệ thống tạo giọng đọc từ văn bản cần những thành phần chính nào?
5. Vì sao speaker recognition cần nhiều phiên thu của cùng một người?
6. CTC dùng blank symbol và phép collapse để làm gì?
7. RNN-T có những nhánh mạng chính nào và vì sao phù hợp streaming?
8. Phân biệt FAR và FRR. Nếu tăng threshold chấp nhận speaker score, hai tỷ lệ thường thay đổi theo hướng nào?
9. Vì sao EER không đủ để chọn threshold cho một sản phẩm xác minh giọng nói?
10. TTS có MOS cao nhưng ASR trên âm thanh tổng hợp tạo transcript sai. Điều này gợi ý cần kiểm tra điều gì?
11. Một audio 8 giây được tổng hợp trong 2 giây. Tính RTF và diễn giải.
12. Khi đánh giá WER tiếng Việt, vì sao phải cố định quy tắc tách từ và chuẩn hóa văn bản?
13. Nêu một rủi ro khi dùng speaker embedding từ một phiên thu duy nhất cho cả train và test.
14. Thiết kế pipeline cho hệ thống họp trực tuyến có transcript và speaker labels.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. ASR; dùng WER/CER với normalization được định nghĩa rõ.
2. Speaker verification 1:1 vì kiểm tra một tuyên bố danh tính so với mẫu enrollment.
3. Diarization tạo nhãn nhất quán trong bản ghi; speaker_1 không tự động ánh xạ thành tên người thật.
4. Text frontend, acoustic model và vocoder/audio decoder; có thể thêm speaker/style conditioning.
5. Để mô hình học đặc trưng speaker bền vững qua nội dung, phiên thu, microphone và môi trường khác nhau.
6. Blank cho phép alignment giữa frame và token có độ dài khác nhau; collapse bỏ blank và gộp nhãn lặp liên tiếp.
7. Encoder, prediction network và joint network; mô hình phát token tăng dần theo frame/blank transition.
8. FAR là chấp nhận nhầm người khác; FRR là từ chối nhầm cùng người. Tăng threshold thường giảm FAR nhưng tăng FRR.
9. EER là điểm cân bằng lỗi, không phản ánh prior và chi phí sai lầm thực tế; cần chọn operating threshold theo validation và mục tiêu ứng dụng.
10. Có thể có lỗi phát âm/nội dung dù naturalness tốt; cần kiểm tra intelligibility, pronunciation, transcript và metric theo nhóm từ.
11. RTF = 2/8 = 0,25; tạo âm thanh nhanh gấp bốn lần thời lượng phát trong điều kiện đo.
12. WER phụ thuộc đơn vị token; chuẩn hóa khác nhau làm số phép thay/xóa/chèn khác nhau.
13. Mô hình có thể học microphone/channel hoặc nội dung thay vì identity, và kết quả test bị lạc quan do leakage.
14. VAD/chunking, ASR để lấy transcript và timestamp, diarization để gán speaker segments, alignment để ghép từ với speaker, rồi đánh giá WER và diarization error theo protocol.

</details>

**Ghi nhớ:** ASR nhận dạng nội dung lời nói; speaker recognition nhận diện hoặc xác minh người nói; diarization xác định ai nói khi nào; TTS tạo âm thanh từ văn bản. Ba nhiệm vụ chính có dữ liệu, kiến trúc, loss và metric khác nhau. Hãy bắt đầu từ đầu ra cần thiết, kiểm soát chất lượng và điều kiện thu âm, chọn metric đúng mục tiêu rồi đánh giá cả chất lượng lẫn độ trễ trong môi trường sử dụng thực tế.
