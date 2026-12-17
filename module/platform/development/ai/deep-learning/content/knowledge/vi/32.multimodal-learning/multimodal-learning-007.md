# Kết hợp âm thanh, hình ảnh và văn bản theo mốc thời gian

Trong hệ thống đa phương thức, âm thanh, hình ảnh và văn bản thường mô tả cùng một sự kiện nhưng được ghi nhận theo những cách và nhịp thời gian khác nhau. Video có thể gồm các frame với presentation timestamps; audio là chuỗi samples liên tục; transcript gồm token, từ hoặc đoạn câu có thời điểm bắt đầu và kết thúc; caption có thể chỉ mô tả một khoảng thời gian rộng. Muốn kết hợp các nguồn này, mô hình phải hiểu **thông tin nào thuộc cùng một thời điểm hoặc sự kiện**, đồng thời giữ được thứ tự và khoảng cách thời gian giữa chúng.

Đồng bộ (synchronization) và căn chỉnh (alignment) là hai bước có liên quan nhưng khác nhau. Đồng bộ đưa các nguồn về cùng hệ quy chiếu thời gian, xử lý clock offset, drift và timestamp semantics. Căn chỉnh xác định các frame, audio segments và text spans nào tương ứng với nhau về thời gian hoặc ngữ nghĩa. Nếu chỉ ghép các tensor theo index hoặc resize mọi modality về cùng số bước, hệ thống có thể nối nhầm sự kiện, làm mất độ trễ thực hoặc tạo data leakage.

Bài học thuộc chương **Học đa phương thức** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này xây dựng quy trình kết hợp audio, video và text theo mốc thời gian, từ chuẩn hóa timebase đến temporal fusion, huấn luyện và đánh giá.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt đồng bộ timestamp, temporal alignment và semantic alignment.
2. Chuyển audio samples, video frames và text spans về một timebase chung.
3. Phát hiện clock offset, clock drift, variable frame rate và timestamp gaps.
4. Chọn cách chia timeline thành windows mà không làm mất sự kiện ngắn.
5. Trích xuất và giữ timestamp cùng feature vectors của từng modality.
6. So sánh early, intermediate, late và hybrid fusion.
7. Thiết kế temporal embeddings, relative-time bias và cross-modal attention.
8. Xử lý modality bị thiếu, đến trễ hoặc không có dữ liệu trong một window.
9. Chọn objective huấn luyện cho temporal correspondence và multimodal task.
10. Đánh giá alignment, task performance, robustness và latency bằng protocol không leakage.

## 2. Ba khái niệm cần phân biệt

### 2.1. Synchronization — đồng bộ thời gian

Đồng bộ đưa timestamps từ nhiều thiết bị hoặc stream về một timebase chung. Ví dụ, audio recorder và camera có clock riêng; thời điểm 10,0 giây của camera có thể không trùng thời điểm 10,0 giây của recorder nếu có offset hoặc clock drift.

Đồng bộ trả lời câu hỏi: *các mốc thời gian của từng stream tương ứng với thời gian thực nào?*

### 2.2. Temporal alignment — căn chỉnh theo thời gian

Sau khi timestamps đã ở cùng timebase, temporal alignment xác định các phần tử có khoảng thời gian chồng lấp hoặc nằm trong một cửa sổ liên quan:

- Frame video tại thời điểm $t$.
- Audio segment bao phủ khoảng $[t-\Delta,t+\Delta)$.
- Từ hoặc câu có interval bắt đầu/kết thúc quanh $t$.

Temporal alignment trả lời: *những phần tử nào xảy ra trong cùng khoảng thời gian?*

### 2.3. Semantic alignment — căn chỉnh ngữ nghĩa

Hai modality có thể liên quan về ngữ nghĩa dù không trùng timestamp chính xác. Ví dụ, một câu “cánh cửa đóng lại” có thể mô tả âm thanh va chạm xảy ra ngay sau frame cửa bắt đầu khép; caption có thể bao phủ cả một đoạn hành động.

Semantic alignment trả lời: *các phần tử có mô tả cùng đối tượng, hành động hoặc sự kiện hay không?*

### Ví dụ

Một video có frame tại 3,00 giây; audio có tiếng va chạm trong khoảng 2,92–3,18 giây; transcript có từ “đóng” trong khoảng 2,85–3,10 giây. Sau đồng bộ, ba nguồn có thể được ghép vào event window quanh 3 giây. Tuy nhiên, chỉ có overlap thời gian chưa chứng minh cả ba thực sự mô tả cùng một nguyên nhân; cần context và semantic modeling.

## 3. Mô hình dữ liệu thời gian cho từng modality

### 3.1. Audio

Audio waveform là chuỗi samples:

$$
x_a[n],\qquad n=0,1,\ldots,N-1.
$$

Với sample rate $f_s$ và timestamp gốc $t_0$, thời gian của sample $n$:

$$
t_n=t_0+\frac{n}{f_s}.
$$

Ví dụ, audio 16 kHz có 16.000 samples mỗi giây. Một đoạn 0,5 giây chứa 8.000 samples. Khi trích xuất log-mel spectrogram hoặc audio embeddings, mỗi frame feature tương ứng một vùng waveform có window length và hop length cụ thể; timestamp của feature nên phản ánh center hoặc start time của vùng đó theo quy ước đã chọn.

### 3.2. Video

Video là chuỗi frame:

$$
\{(I_i,t_i)\}_{i=1}^{N_v}.
$$

Nếu frame rate cố định $r$, có thể xấp xỉ $t_i=t_0+i/r$. Nhưng video variable frame rate cần dùng presentation timestamp (PTS) thực của từng frame. Không nên suy ra timestamp chỉ từ frame index và nominal FPS khi stream có frame drops, duplicate frames hoặc variable frame intervals.

Frame sampling (ví dụ 1, 2 hoặc 4 frames mỗi giây) tạo một chuỗi con của video. Cần lưu timestamp gốc của các frame được chọn; index sau sampling không còn đại diện trực tiếp cho thời gian thực.

### 3.3. Text

Text có thể được gắn thời gian ở nhiều mức:

- **Word-level:** mỗi từ có start/end timestamps.
- **Token-level:** tokenization có thể chia một từ thành nhiều subword tokens; timestamp phải được ánh xạ từ word span hoặc forced alignment.
- **Utterance-level:** cả câu hoặc lượt nói có một khoảng thời gian.
- **Caption-level:** mô tả một event interval, có thể rộng hơn thời gian phát âm.

Ví dụ:

| Text span | Start (s) | End (s) | Granularity |
| --- | ---: | ---: | --- |
| “mở” | 1,20 | 1,42 | Word |
| “cửa” | 1,43 | 1,78 | Word |
| “Người mở cửa” | 1,15 | 2,10 | Utterance/caption |

Không gán timestamp chính xác cho từng token nếu dữ liệu chỉ có timestamp cấp câu. Có thể broadcast interval câu tới các token như một approximation, nhưng phải giữ cờ granularity hoặc uncertainty.

### 3.4. Timestamp là metadata, không phải feature index

Một record đa phương thức nên giữ cả:

- Feature tensor hoặc raw-data reference.
- Start/end timestamps.
- Source stream/device ID.
- Timebase và đơn vị.
- Modality type.
- Validity/quality flags.
- Sampling/preprocessing metadata.

Không bỏ timestamp sau khi trích xuất embeddings. Nếu chỉ giữ index 0, 1, 2..., mô hình khó phân biệt hai sequence có cùng số phần tử nhưng tốc độ hoặc khoảng cách thời gian khác nhau.

## 4. Chuẩn hóa timebase và hiệu chỉnh clock

### 4.1. Quy đổi về timebase chung

Giả sử modality $m$ có local timestamp $t_m$. Có thể ánh xạ về common time:

$$
t_{\mathrm{common}}=a_m t_m+b_m,
$$

trong đó:

- $b_m$ là clock offset.
- $a_m$ là hệ số hiệu chỉnh drift/tốc độ clock.

Nếu chỉ có offset, $a_m=1$. Nếu clock chạy nhanh/chậm hơn reference clock, $a_m$ khác 1 một lượng nhỏ.

### 4.2. Offset

Offset có thể đến từ:

- Camera bắt đầu ghi sau audio recorder.
- Thiết bị dùng timestamp zero riêng.
- Buffering hoặc transport delay.
- Pipeline lưu trữ ghi nhận thời điểm ingest thay vì capture.

Cần xác định timestamp biểu diễn capture time, presentation time, decode time hay arrival time. Những thời điểm này không tương đương.

### 4.3. Clock drift

Clock drift là sai lệch tích lũy theo thời gian. Nếu hai đồng hồ lệch 50 ppm, chênh lệch có thể tăng khoảng 0,05 giây sau 1.000 giây. Một offset cố định ban đầu sẽ không đủ cho bản ghi dài.

Có thể ước lượng $a_m,b_m$ từ các synchronization markers, shared events hoặc thiết bị reference clock. Với drift phi tuyến, có thể cần piecewise linear mapping hoặc hiệu chỉnh theo các mốc đồng bộ định kỳ.

### 4.4. Timestamp gaps và discontinuities

Các dấu hiệu cần kiểm tra:

- Timestamp giảm hoặc lặp không hợp lệ.
- Khoảng cách giữa hai frame bất thường.
- Audio discontinuity do packet loss.
- Stream restart làm time origin thay đổi.
- PTS wraparound hoặc timestamp units bị diễn giải sai.

Không tự động nội suy qua một gap dài nếu chưa biết sự kiện trong khoảng đó. Có thể đánh dấu missing interval và truyền validity mask cho model.

### 4.5. Quy ước interval

Nên dùng interval nửa mở $[t_{\mathrm{start}},t_{\mathrm{end}})$ để tránh một event ở đúng boundary bị tính vào hai windows. Với frame là instant sample, có thể biểu diễn bằng timestamp điểm; nếu cần interval, định nghĩa frame support theo sampling policy.

Tất cả timestamps phải dùng đơn vị nhất quán (giây, milliseconds hoặc integer ticks) và ghi rõ precision. Tránh trộn seconds với milliseconds trong cùng phép so sánh.

## 5. Chọn temporal windows và chiến lược resampling

Sau khi đồng bộ, hệ thống vẫn cần quyết định cách biến các streams có sampling rates khác nhau thành input cho model.

### 5.1. Fixed-duration windows

Chia timeline thành các cửa sổ độ dài $\Delta$:

$$
W_k=[k\Delta,(k+1)\Delta).
$$

Ví dụ, $\Delta=1$ giây tạo một sequence event-level theo từng giây. Trong mỗi window, có thể:

- Pool audio features nằm trong window.
- Chọn hoặc pool các video frame có timestamp trong window.
- Ghép text spans có interval overlap với window.

Fixed windows giúp batch hóa dễ hơn và tạo một chuỗi multimodal đồng bộ theo chỉ số window. Tuy nhiên, event ngắn hơn $\Delta$ có thể bị làm mờ khi pooling; event nằm sát boundary có thể bị tách sang hai windows.

### 5.2. Sliding windows

Sliding windows có độ dài $\Delta$ và stride $s<\Delta$:

$$
W_k=[ks,ks+\Delta).
$$

Overlap giúp mô hình quan sát event ở nhiều vị trí tương đối, hữu ích cho event detection hoặc action localization. Đổi lại, cùng một sample có thể xuất hiện trong nhiều windows; khi chia train/validation/test cần split theo video/session/source trước khi tạo windows để tránh leakage.

### 5.3. Event-centered windows

Nếu có event timestamps hoặc anchor event, có thể tạo window tương đối:

$$
W_e=[t_e-\Delta_{\mathrm{pre}},
t_e+\Delta_{\mathrm{post}}).
$$

Window này cho phép mô hình học context trước và sau event. Với dự đoán online, chỉ dùng phần trước và hiện tại; không đưa future context vào input nếu tại inference chưa có.

### 5.4. Resampling modality

Có thể đưa mỗi modality về một grid thời gian chung bằng:

- Nearest timestamp: chọn feature gần mốc grid nhất.
- Linear interpolation: nội suy feature giữa hai timestamps.
- Average/max pooling: tổng hợp features trong window.
- Learned attention pooling: để model học trọng số theo thời gian.
- Event-based sampling: giữ các event/segments quan trọng thay vì grid đều.

Không phải modality nào cũng nên resample theo cùng một cách. Audio có thể có hàng trăm feature frames mỗi giây, video chỉ vài frames mỗi giây, text spans không đều. Pooling audio theo video frame rate có thể làm mất phonetic detail; upsample video feature bằng cách lặp lại có thể tạo ảo giác rằng frame mới có thêm thông tin.

### 5.5. Giữ sequence không đều khi cần

Nếu temporal precision quan trọng, giữ timestamps riêng cho từng modality và dùng temporal attention hoặc event-based fusion. Model có thể xử lý:

$$
H_a=\{(a_i,t_i^a)\},\quad
H_v=\{(v_j,t_j^v)\},\quad
H_t=\{(u_k,t_k^t)\}.
$$

Không cần ép ba sequences có cùng length. Padding chỉ là thao tác batching; timestamps và masks phải cho biết phần tử nào là thật.

### 5.6. Chọn window size

Window quá dài:

- Pool nhiều event khác nhau vào một vector.
- Làm mờ thứ tự chi tiết.
- Tăng nguy cơ ghép sai text/audio/frame ở boundary.

Window quá ngắn:

- Có thể không chứa đủ ngữ cảnh.
- Tạo nhiều windows rỗng ở modality thưa.
- Tăng sequence length và compute.

Chọn $\Delta$ theo thời lượng event quan trọng, sampling rate và latency mục tiêu. Có thể so sánh nhiều window sizes trên validation, đồng thời kiểm tra event localization và downstream metrics.

## 6. Temporal alignment giữa audio, video và text

### 6.1. Overlap-based alignment

Một text span $T_k=[s_k,e_k)$ và một audio/video window $W_i=[a_i,b_i)$ có thể được nối nếu chúng overlap:

$$
\operatorname{overlap}(T_k,W_i)=
\max(0,\min(e_k,b_i)-\max(s_k,a_i)).
$$

Có thể dùng overlap duration hoặc intersection-over-union:

$$
\operatorname{IoU}(T_k,W_i)=
\frac{|T_k\cap W_i|}{|T_k\cup W_i|}.
$$

Ngưỡng overlap cần tùy granularity. Word-level span có thể rất ngắn; caption-level span có thể dài vài giây. Một ngưỡng cố định có thể phù hợp với loại này nhưng không phù hợp loại khác.

### 6.2. Nearest-time alignment

Với event anchor $t$, chọn feature có timestamp gần nhất:

$$
i^*=\arg\min_i|t-t_i|.
$$

Phương pháp đơn giản, nhưng cần tolerance $\delta_{\max}$. Nếu khoảng cách vượt ngưỡng, nên đánh dấu modality unavailable thay vì gán một feature xa thời điểm.

### 6.3. Soft temporal alignment

Thay vì hard assignment, gán trọng số theo độ lệch thời gian:

$$
w_i(t)=
\frac{\exp(-|t-t_i|/\tau)}
\sum_j\exp(-|t-t_j|/\tau).
$$

Feature tổng hợp:

$$
\bar h(t)=\sum_iw_i(t)h_i.
$$

$\tau$ điều khiển mức nhạy với temporal distance. Có thể thay kernel exponential bằng Gaussian hoặc một learned scoring function. Soft alignment giữ thông tin từ nhiều samples gần nhau, nhưng có thể làm mờ event boundaries nếu bandwidth quá lớn.

### 6.4. Audio-video synchronization

Âm thanh và hình ảnh thường có quan hệ nhân quả gần nhau nhưng không nhất thiết cùng timestamp:

- Miệng chuyển động trước/sau âm thanh do latency thiết bị.
- Âm thanh truyền trong không khí có delay theo khoảng cách.
- Camera và microphone có capture pipeline khác nhau.
- Audio codec/video codec có buffering và presentation delays.

Để đánh giá lip-sync hoặc event correspondence, có thể đo audio-visual offset bằng task-specific alignment model hoặc annotated sync markers. Không giả định offset bằng zero chỉ vì hai stream thuộc cùng một file container.

### 6.5. Transcript alignment

Transcript thường được tạo từ ASR, forced alignment hoặc annotation thủ công. Các nguồn có sai số khác nhau:

- ASR có thể bỏ từ, thêm từ hoặc nhận sai.
- Forced alignment phụ thuộc transcript có đúng hay không.
- Human timestamps có inter-annotator variation.
- Caption có thể mô tả sự kiện thay vì chính xác thời điểm phát âm.

Nên giữ confidence/alignment quality nếu có. Khi uncertainty cao, có thể mở rộng interval, dùng soft alignment hoặc bỏ loss alignment trực tiếp cho span đó.

### 6.6. Temporal alignment không đảm bảo causal alignment

Một frame và một đoạn audio trùng thời gian không có nghĩa audio là do vật thể trong frame tạo ra. Ví dụ, nhạc nền và lời thoại cùng xuất hiện; một tiếng động có thể xảy ra ngoài khung hình. Mô hình cần học quan hệ ngữ nghĩa và nguồn phát, không chỉ timestamp overlap.

## 7. Trích xuất đặc trưng theo modality

### 7.1. Audio encoder

Audio có thể được biểu diễn bằng waveform, spectrogram, log-mel features hoặc learned embeddings:

- Waveform giữ tín hiệu chi tiết nhưng sequence rất dài.
- STFT/log-mel giảm độ dài và biểu diễn cấu trúc tần số.
- Audio encoder pretrained có thể tạo embeddings theo chunk hoặc frame.

Mỗi embedding cần gắn timestamp đại diện cho receptive field của nó. Nếu feature tại index $i$ được tính từ một cửa sổ waveform, timestamp center thường hữu ích hơn timestamp của sample đầu tiên, nhưng phải nhất quán giữa train và inference.

### 7.2. Video encoder

Video encoder có thể dùng:

- 2D CNN/ViT trên từng frame.
- 3D CNN trên clip ngắn.
- Video transformer với temporal attention.
- Encoder pretrained kết hợp frame-level và clip-level features.

Frame-level features có timestamps riêng. Clip-level features đại diện cho một khoảng thời gian; cần lưu clip start/end thay vì giả vờ nó là một instant feature.

### 7.3. Text encoder

Text encoder tạo token embeddings hoặc sentence/utterance embeddings. Với transcript có word timestamps, có thể gán interval cho token bằng word-to-subword mapping. Với caption chỉ có interval cấp câu, dùng interval đó cho sentence embedding hoặc broadcast với cờ uncertainty.

Không dùng token index thay cho thời gian thực. Hai câu có cùng số token nhưng tốc độ nói và thời lượng khác nhau.

### 7.4. Chuẩn hóa feature

Các modality thường có feature scale và distribution khác nhau. Có thể dùng LayerNorm, modality-specific projection hoặc learned scale trước fusion. Tránh normalize chung mọi features bằng một thống kê không phù hợp.

### 7.5. Projection spaces

Đưa features về một hidden dimension chung:

$$
\tilde h_m=W_mh_m+b_m,\qquad
\tilde h_m\in\mathbb R^{d}.
$$

Projection layer giúp fusion module xử lý cùng embedding size nhưng không tự động căn chỉnh thời gian hoặc ngữ nghĩa. Timestamp encoding và attention masks vẫn cần thiết.

## 8. Các chiến lược fusion

### 8.1. Early fusion

Early fusion kết hợp raw features hoặc low-level features trước khi encoder sâu xử lý:

$$
h=f([x_a,x_v,x_t]).
$$

Ưu điểm:

- Mô hình có thể học tương tác cross-modal từ sớm.
- Có thể tận dụng chi tiết cấp thấp khi alignment chính xác.

Hạn chế:

- Khó xử lý sampling rates và sequence lengths khác nhau.
- Nhạy với synchronization errors.
- Một modality có thể lấn át modality khác do scale hoặc lượng tokens lớn.

Early fusion phù hợp khi modalities đã được đồng bộ tốt và có cấu trúc input tương thích.

### 8.2. Intermediate fusion

Mỗi modality có encoder riêng; features được kết hợp ở một hoặc nhiều tầng:

$$
h_a=f_a(x_a),\quad
h_v=f_v(x_v),\quad
h_t=f_t(x_t),
$$

$$
h_{\mathrm{joint}}=
F_{\mathrm{fusion}}(h_a,h_v,h_t).
$$

Đây là lựa chọn phổ biến vì mỗi encoder có thể xử lý sampling/structure riêng, còn fusion module học quan hệ giữa embeddings đã trích xuất.

### 8.3. Late fusion

Mỗi modality tạo prediction riêng, sau đó kết hợp logits hoặc probabilities:

$$
\hat y=
\sum_m\alpha_m\hat y_m.
$$

Ưu điểm:

- Dễ huấn luyện và debug từng modality.
- Có thể bỏ một modality khi inference.
- Giảm phụ thuộc vào alignment chi tiết.

Hạn chế:

- Khó học tương tác ở cấp token/frame.
- Không khai thác đầy đủ cross-modal evidence.

### 8.4. Hybrid fusion

Hybrid fusion kết hợp các encoder/attention modules ở giữa và prediction heads ở cuối. Có thể vừa học cross-modal interactions, vừa giữ auxiliary unimodal predictions để regularize hoặc fallback khi modality thiếu.

### So sánh

| Chiến lược | Alignment cần thiết | Khả năng học tương tác | Robustness khi thiếu modality |
| --- | --- | --- | --- |
| Early | Cao | Cao nếu input đồng bộ | Thường thấp nếu không thiết kế mask |
| Intermediate | Trung bình–cao | Cao | Có thể tốt với masks/gating |
| Late | Thấp hơn | Hạn chế | Thường dễ fallback |
| Hybrid | Tùy thiết kế | Cao | Có thể tốt nếu có unimodal branches |

## 9. Temporal embeddings và relative-time information

### 9.1. Absolute time encoding

Có thể mã hóa timestamp bằng Fourier features:

$$
\phi(t)=
[\sin(\omega_1t),\cos(\omega_1t),\ldots,
\sin(\omega_kt),\cos(\omega_kt)].
$$

Tần số $\omega_i$ được chọn cố định hoặc học được. Timestamp có thể được chuẩn hóa theo clip duration hoặc dùng đơn vị giây. Nếu dùng clip-relative time, cần giữ clip start time khi ứng dụng cần liên kết giữa nhiều clips.

### 9.2. Relative time encoding

Với query tại $t_i$ và key tại $t_j$, dùng time difference:

$$
\Delta t_{ij}=t_i-t_j.
$$

Attention score có thể thêm bias phụ thuộc $\Delta t$:

$$
A_{ij}=
\frac{q_i^\top k_j}{\sqrt d}
+b(\Delta t_{ij}).
$$

Relative time giúp model phân biệt event gần và xa, kể cả khi clip được cắt từ các thời điểm khác nhau.

### 9.3. Kết hợp modality và time embeddings

Một token có thể được biểu diễn:

$$
u_i=W_mh_i+e_m+\phi(t_i),
$$

trong đó $e_m$ là modality embedding. Model nhận biết token đến từ audio/video/text và thời điểm của nó.

Nếu feature đại diện cho interval $[s_i,e_i)$, có thể mã hóa cả start, end và duration:

$$
\phi_{\mathrm{interval}}(s_i,e_i)=
[\phi(s_i),\phi(e_i),\phi(e_i-s_i)].
$$

### 9.4. Absolute và relative time có vai trò khác nhau

Absolute time hữu ích khi thời điểm trong ngày hoặc vị trí trong một recording mang ý nghĩa. Relative time hữu ích khi quan hệ trước/sau và khoảng cách giữa events quan trọng hơn. Có thể dùng cả hai, nhưng cần tránh để model học shortcut từ timestamp tuyệt đối nếu thời gian ghi hình tương quan với label do cách thu thập dữ liệu.

## 10. Cross-modal attention theo thời gian

Cross-modal attention cho phép một modality truy vấn thông tin từ modality khác. Ví dụ, video frame embeddings có thể attend tới audio segments lân cận; text tokens có thể attend tới frame features trong khoảng câu được phát âm.

### 10.1. Query, key và value

Giả sử video features là $V$ và audio features là $A$. Một cross-attention block:

$$
Q=VW_Q,\qquad K=AW_K,\qquad U=AW_V,
$$

$$
\operatorname{CrossAttn}(V,A)=
\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt d}+B\right)U,
$$

trong đó $B$ có thể chứa relative-time bias hoặc attention mask. Output có sequence length theo video queries, nhưng đã tổng hợp thông tin từ audio.

### 10.2. Temporal attention mask

Không nhất thiết để mỗi frame attend tới toàn bộ audio recording. Có thể giới hạn keys trong temporal radius $\delta$:

$$
M_{ij}=
\begin{cases}
0,&|t_i^v-t_j^a|\le\delta,\\
-\infty,&\text{ngược lại}.
\end{cases}
$$

Mask giúp giảm compute và hạn chế ghép các sự kiện cách xa nhau. Với event có độ trễ vật lý hoặc annotation uncertainty, có thể dùng cửa sổ bất đối xứng $[-\delta_{\mathrm{pre}},\delta_{\mathrm{post}}]$.

### 10.3. Attention theo interval overlap

Nếu tokens có start/end timestamps, mask có thể dựa trên overlap thay vì timestamp điểm. Có thể cộng thêm bias:

$$
B_{ij}=g(\operatorname{IoU}(I_i,I_j))
$$

hoặc dùng một MLP trên $\Delta t$, overlap duration và interval duration. Learned bias cho phép mô hình học tolerance thời gian, nhưng cần regularization/validation để tránh học shortcut.

### 10.4. Cross-modal fusion hai chiều

Có thể dùng:

- Video queries attend audio keys/values.
- Audio queries attend video keys/values.
- Text queries attend cả audio và video.
- Joint tokens attend tới concatenation của tất cả modalities.

Hai chiều không nhất thiết đối xứng. Audio có thể cung cấp event onset chính xác; video có thể cung cấp object identity; text có thể mô tả semantic category. Thiết kế query direction theo mục tiêu task.

### 10.5. Causal và non-causal attention

Với offline understanding, một query có thể attend cả context trước và sau event. Với streaming/online inference, query tại thời điểm $t$ chỉ được dùng thông tin đã đến trước deadline:

$$
t_j^{\mathrm{available}}\le t_{\mathrm{decision}}.
$$

Timestamp của sự kiện và thời điểm dữ liệu thực sự đến hệ thống có thể khác nhau. Cần dùng availability time hoặc arrival time để thiết kế causal mask nếu latency là yêu cầu triển khai.

### 10.6. Chi phí attention

Full attention giữa sequences dài $N_q,N_k$ có chi phí attention matrix tỷ lệ $O(N_qN_k)$. Với audio frame rate cao và video dài, cross-attention toàn cục có thể tốn memory.

Các cách giảm chi phí:

- Temporal windowed attention.
- Pooling audio theo segment trước khi cross-attention.
- Hierarchical event tokens.
- Sparse attention theo timestamp proximity.
- Chunked/streaming attention với cache.

Giảm độ dài sequence cần cân nhắc giữ lại event ngắn và boundary information.

## 11. Xử lý modality thiếu, không đồng bộ hoặc đến trễ

Trong dữ liệu thực, không phải mọi thời điểm đều có đủ ba modalities. Video có thể mất frame; microphone có thể bị ngắt; transcript có thể chưa được ASR trả về; sensor hoặc text annotations có thể thiếu.

### 11.1. Validity masks

Với mỗi modality và timestep, giữ mask:

$$
m_i^a,m_j^v,m_k^t\in\{0,1\}.
$$

Mask phân biệt:

- Feature có giá trị và được quan sát.
- Feature bị thiếu.
- Feature được padding để tạo batch.
- Feature có nhưng chất lượng thấp hoặc timestamp không đáng tin.

Không dùng vector zero làm dấu missing nếu zero có thể là một feature hợp lệ. Hãy dùng explicit mask hoặc learned missing token.

### 11.2. Modality dropout

Trong training, có thể ngẫu nhiên bỏ một modality hoặc một phần sequence để model không phụ thuộc hoàn toàn vào một nguồn:

$$
\tilde h_m=
\begin{cases}
\text{missing token},&\text{với xác suất }p_m,\\
h_m,&\text{ngược lại}.
\end{cases}
$$

Modality dropout khác condition dropout trong CFG: ở đây mục tiêu là robustness khi một nguồn bị thiếu, không phải tạo unconditional branch cho diffusion model.

Tỷ lệ dropout nên phản ánh missingness dự kiến trong deployment. Nếu drop quá thường xuyên, model có thể bỏ qua modality hữu ích ngay cả khi nó sẵn có.

### 11.3. Gating theo độ tin cậy

Một gating network có thể dự đoán trọng số theo modality:

$$
\alpha_m=
\frac{\exp(q_m)}
{\sum_j\exp(q_j)},
\qquad
h=\sum_m\alpha_m h_m.
$$

Gate có thể nhận feature quality, SNR, frame blur, ASR confidence, timestamp uncertainty và validity masks. Nếu modality bị missing, mask phải ngăn gate cấp trọng số cho nguồn không có dữ liệu.

### 11.4. Late arrival và buffering

Trong streaming, audio, video và transcript có thể đến với độ trễ khác nhau. Hệ thống có thể dùng buffer và watermark:

- Buffer giữ events trong một khoảng chờ cho phép.
- Watermark biểu thị thời điểm hệ thống tin rằng phần lớn dữ liệu trước mốc đó đã đến.
- Khi quá deadline, model quyết định dùng modalities sẵn có hoặc phát prediction tạm thời.

Tăng buffer có thể cải thiện alignment nhưng tăng latency. Giảm buffer giúp phản hồi nhanh nhưng có thể bỏ lỡ transcript/audio segments đến muộn.

### 11.5. Late-arriving text

Transcript ASR có thể xuất hiện sau khi audio đã phát. Nếu hệ thống yêu cầu quyết định realtime, không được dùng transcript cuối cùng như thể nó có sẵn tại thời điểm audio xảy ra. Có thể dùng partial ASR hypotheses với timestamps và confidence, rồi cập nhật prediction khi văn bản được hoàn thiện.

### 11.6. Robustness khi thiếu một modality

Đánh giá các kịch bản:

- Đủ audio, video và text.
- Chỉ audio + video.
- Chỉ audio + text.
- Chỉ video + text.
- Chỉ một modality.
- Modality bị delay hoặc corrupted.

Nếu sản phẩm yêu cầu graceful degradation, mô hình cần được train và validation trên các patterns missingness thực tế; không thể giả định attention mask đơn lẻ sẽ tự tạo robustness.

## 12. Mục tiêu huấn luyện cho temporal multimodal learning

### 12.1. Supervised task loss

Với primary target $y$:

$$
\mathcal L_{\mathrm{task}}=
\ell(g(h_a,h_v,h_t),y).
$$

Loss có thể là cross-entropy cho classification, regression loss cho event timing, sequence loss cho transcription hoặc structured loss cho localization.

### 12.2. Cross-modal contrastive learning

Tạo embeddings của các segments tương ứng trong cùng event. Với positive pair $(a_i,v_i)$ và negatives khác event, InfoNCE loss:

$$
\mathcal L_{a\rightarrow v}
=-\frac1B\sum_{i=1}^{B}
\log
\frac{\exp(\operatorname{sim}(a_i,v_i)/\tau)}
{\sum_{j=1}^{B}
\exp(\operatorname{sim}(a_i,v_j)/\tau)}.
$$

Có thể tính hai chiều audio-to-video và video-to-audio rồi cộng lại. Text có thể tham gia thành audio-text hoặc video-text pairs.

**Lưu ý về false negatives:** hai segments khác index vẫn có thể mô tả cùng event hoặc cùng class. Nếu coi chúng là negatives, loss có thể đẩy các biểu diễn ngữ nghĩa tương tự ra xa. Cần chọn negatives theo recording/event IDs và kiểm tra semantic overlap.

### 12.3. Temporal correspondence objective

Huấn luyện model phân biệt cặp đồng bộ với cặp bị lệch thời gian:

Nếu $r_\theta$ trả một logit cho mỗi cặp, có thể dùng binary cross-entropy:

$$
\mathcal L_{\mathrm{align}}=
\operatorname{BCEWithLogits}\left(
r_\theta(a_i,v_j),\,
\mathbf1[|t_i-t_j|\le\delta]
\right).
$$

Nếu model trả hai class logits (aligned/not-aligned), dùng cross-entropy với class index tương ứng.

Có thể mở rộng thành regression dự đoán offset $\Delta t$ hoặc ranking các candidate windows. Cần tạo negative offsets hợp lý; negative quá xa có thể khiến task quá dễ và không dạy model phân biệt alignment tinh.

### 12.4. Masked modality modeling

Mask một modality hoặc một đoạn thời gian rồi dự đoán feature/token bị che:

$$
\mathcal L_{\mathrm{masked}}=
\ell(\hat h_m,h_m)
\quad\text{trên các vị trí bị mask}.
$$

Mục tiêu này khuyến khích các modalities cung cấp context bổ sung. Tuy nhiên, nếu modality khác không chứa đủ thông tin để khôi phục chính xác target, reconstruction loss có thể ép model học shortcut hoặc trung bình hóa.

### 12.5. Cross-modal reconstruction

Dùng một modality để dự đoán representation của modality khác, ví dụ audio context dự đoán video event embedding. Loss có thể là cosine distance, MSE trong latent space hoặc contrastive loss. Cần đảm bảo target embedding được tạo bằng teacher/encoder phù hợp và không đưa label information của validation/test vào training.

### 12.6. Tổng hợp loss

Một objective đa nhiệm có thể là:

$$
\mathcal L=
\lambda_{\mathrm{task}}\mathcal L_{\mathrm{task}}
+\lambda_{\mathrm{align}}\mathcal L_{\mathrm{align}}
+\lambda_{\mathrm{con}}\mathcal L_{\mathrm{contrastive}}
+\lambda_{\mathrm{mask}}\mathcal L_{\mathrm{masked}}.
$$

Các $\lambda$ điều khiển độ lớn tương đối của từng mục tiêu. Nên bắt đầu với một số auxiliary objectives có giả thuyết rõ, sau đó ablation từng loss; thêm nhiều losses cùng lúc làm khó xác định nguồn lợi ích hoặc interference.

## 13. Cân bằng đóng góp giữa modalities

Audio có thể có hàng trăm frames mỗi giây, video chỉ vài frames, text chỉ một số spans. Nếu concatenate toàn bộ tokens, modality có sequence length lớn có thể chi phối attention và compute.

### 13.1. Normalize theo modality

Có thể dùng modality-specific projection và normalization trước fusion. Nên kiểm tra feature norm distributions và gradient norms theo modality.

### 13.2. Token budget

Giới hạn số tokens mỗi modality bằng pooling hoặc hierarchical encoding. Không nên giảm audio tokens quá mạnh nếu task phụ thuộc phonetic details; không nên giảm video frames quá mạnh nếu event rất ngắn.

### 13.3. Learned modality gates

Gating có thể học mức đóng góp theo sample hoặc timestep. Một gate động hữu ích khi video bị blur hoặc audio có SNR thấp, nhưng cần kiểm tra gate không học shortcut từ metadata tương quan với nhãn.

### 13.4. Loss balancing

Loss scales khác nhau có thể khiến một auxiliary objective chi phối shared encoder. Theo dõi:

- Loss magnitude theo task.
- Gradient norm trên shared parameters.
- Gradient cosine giữa task pairs.
- Primary validation metric khi thêm/bỏ từng task.

Có thể dùng uncertainty weighting, GradNorm hoặc gradient surgery như PCGrad khi có conflict. Những phương pháp này không thay thế việc chọn task đúng: một task không liên quan hoặc nhãn sai vẫn có thể làm hại primary objective.

## 14. Quy trình xây dựng dữ liệu và tránh leakage

### 14.1. Tạo manifest đa phương thức

Mỗi recording hoặc clip nên có manifest mô tả:

- Recording/session ID và source entity ID.
- Audio URI, sample rate, channel count và start time.
- Video URI, frame PTS/timebase và frame sampling policy.
- Text/transcript, timestamp granularity và alignment confidence.
- Clock correction parameters cho từng stream.
- Event annotations, label version và annotator/source.
- Missing intervals, corruption flags và preprocessing version.

Manifest giúp pipeline tái lập và hỗ trợ debug khi một sample bị lệch đồng bộ.

### 14.2. Kiểm tra timestamp trước khi tạo windows

Với mỗi stream, kiểm tra đơn vị timestamp, time origin, monotonicity, duplicate hợp lệ, clock offset/drift, gaps và feature receptive field. Không sửa timestamp lỗi bằng cách sort đơn thuần nếu sorting làm mất thứ tự capture hoặc che giấu discontinuity. Cần xác định nguyên nhân và lưu log correction.

### 14.3. Split trước khi cắt windows

Nếu một recording được chia thành nhiều overlapping windows, tất cả windows từ recording đó phải nằm trong cùng split. Tốt hơn, split theo subject, session, device hoặc source entity tùy mục tiêu generalization, rồi mới tạo windows.

Nếu tạo windows trước rồi random split, hai windows chồng lấp hoặc rất gần nhau có thể lọt vào train và test. Model khi đó có thể ghi nhớ nội dung gần trùng và tạo metric lạc quan.

### 14.4. Không dùng future information

Với forecasting, online event detection hoặc real-time interaction, chỉ dùng modality data có sẵn tại decision time. Không dùng transcript hoàn chỉnh nếu hệ thống chỉ có partial transcript ở thời điểm đó; không dùng frame/audio từ tương lai khi thiết kế causal prediction; không fit normalization hoặc vocabulary trên test data; không tạo event labels từ thông tin tương lai rồi vô tình đưa vào input features.

### 14.5. Alignment uncertainty

Timestamp annotations không phải lúc nào cũng chính xác. Có thể lưu confidence $q_i$ hoặc uncertainty interval:

$$
t_i\in[\hat t_i-\sigma_i,\hat t_i+\sigma_i].
$$

Khi alignment confidence thấp, giảm trọng số alignment loss, mở rộng temporal tolerance hoặc loại sample khỏi metric alignment chính nhưng báo rõ số lượng bị loại. Không âm thầm bỏ các sample khó vì điều đó có thể làm metric quá lạc quan.

### 14.6. Kiểm tra label/condition consistency

Đảm bảo transcript, captions, event labels và video/audio thuộc cùng recording và đúng version. Với dữ liệu tổng hợp hoặc annotation tự động, lưu nguồn tạo nhãn và confidence để phân tích lỗi theo chất lượng annotation.

## 15. Đánh giá hệ thống audio-video-text

Đánh giá nên bao gồm cả chất lượng primary task và chất lượng temporal alignment.

### 15.1. Primary task metrics

Chọn metric theo nhiệm vụ cuối:

- Classification: accuracy, macro-F1, per-class precision/recall, AUROC/AUPRC.
- Event detection: event-level precision/recall/F1, temporal IoU.
- Localization: start/end boundary error hoặc mean absolute temporal error.
- Transcription: word error rate (WER), character error rate (CER), nếu text output là mục tiêu.
- Retrieval: Recall@K, mean reciprocal rank hoặc median rank.
- Forecasting: MAE/RMSE/quantile loss theo horizon.

Không dùng một metric chung cho mọi multimodal task.

### 15.2. Alignment metrics

Nếu có ground-truth sync markers hoặc aligned event pairs:

- Offset MAE/RMSE.
- Tỷ lệ cặp nằm trong temporal tolerance $\delta$.
- Event boundary error.
- Temporal IoU.
- Recall@K cho retrieval đúng đoạn thời gian.

Ví dụ offset error:

$$
\operatorname{MAE}_{\mathrm{offset}}=
\frac1N\sum_i|\hat\Delta t_i-\Delta t_i|.
$$

Nếu annotation chỉ ở cấp utterance, không báo word-level alignment accuracy như thể có ground truth từng từ.

### 15.3. Ablation theo modality

So sánh audio-only, video-only, text-only, audio+video, audio+text, video+text và audio+video+text. Giữ split, training budget và evaluation protocol nhất quán. Với mỗi ablation, ghi rõ model được retrain từ đầu hay chỉ mask modality khi inference; hai cách đo các câu hỏi khác nhau.

### 15.4. Ablation theo alignment

So sánh timestamp đúng, timestamp bị jitter ở mức đã định, temporal offset có kiểm soát, no temporal encoding, fixed-window pooling so với cross-attention, hard alignment so với soft alignment. Thí nghiệm này cho biết lợi ích thực sự đến từ cross-modal evidence hay chỉ từ việc thêm capacity.

### 15.5. Robustness tests

Đánh giá khi một modality bị thiếu hoàn toàn, một modality bị trễ, audio có noise/packet loss, video frame bị drop/blur, transcript có từ sai hoặc thiếu, clock offset/drift tăng và sampling rate thay đổi.

Báo hiệu năng theo từng kịch bản và mức suy giảm so với đầy đủ modalities. Nếu sản phẩm có latency budget, đo end-to-end latency và không chỉ model forward time.

### 15.6. Calibration và confidence

Khi mô hình kết hợp nhiều nguồn, confidence có thể bị quá tự tin nếu một modality bị lệch. Có thể đánh giá calibration bằng reliability diagrams, expected calibration error hoặc Brier score phù hợp với task. Kiểm tra confidence theo modality availability và quality subgroup.

### 15.7. Báo cáo đầy đủ

Một report tốt nêu dataset version, split unit, số recordings/windows, timestamp source, clock correction/tolerance, modality encoders/checkpoints, window length/stride, feature sampling rates, fusion architecture, temporal encoding/masks, training losses/weights, seeds/compute budget, primary/alignment metrics, modality ablations, missingness/latency robustness và confidence intervals.

## 16. Ví dụ PyTorch: pool features theo temporal windows

Ví dụ này nhận feature sequences và timestamps đã được chuyển về common timebase. Nó gom các features trong mỗi window bằng mean pooling, trả thêm validity mask để phân biệt window rỗng với vector zero hợp lệ.

### Window pooling

~~~python
import torch


def pool_features_to_windows(
    features,
    timestamps,
    window_edges,
    feature_valid=None,
):
    """
    features:      [B, N, D]
    timestamps:    [B, N], in seconds on a shared timebase
    window_edges:  [B, T + 1], increasing boundaries
    feature_valid: [B, N] bool, optional

    Returns:
        pooled: [B, T, D]
        valid:  [B, T] bool
    """
    batch_size, _, feature_dim = features.shape
    num_windows = window_edges.shape[1] - 1
    pooled = features.new_zeros(batch_size, num_windows, feature_dim)
    valid = torch.zeros(
        batch_size, num_windows, dtype=torch.bool, device=features.device
    )

    if feature_valid is None:
        feature_valid = torch.ones_like(timestamps, dtype=torch.bool)

    for b in range(batch_size):
        for w in range(num_windows):
            start = window_edges[b, w]
            end = window_edges[b, w + 1]
            selected = (
                feature_valid[b]
                & (timestamps[b] >= start)
                & (timestamps[b] < end)
            )
            if selected.any():
                pooled[b, w] = features[b, selected].mean(dim=0)
                valid[b, w] = True

    return pooled, valid
~~~

Hàm giả định windows không chồng lấp và window_edges đã tăng dần. Với overlapping windows, một feature có thể được đưa vào nhiều windows; đó là lựa chọn có chủ đích. Mean pooling phù hợp khi cần một vector theo window, nhưng có thể làm mất thứ tự bên trong window; có thể thay bằng attention pooling hoặc giữ sequence tokens.

### Fourier time encoding

~~~python
import math
import torch
from torch import nn


class FourierTimeEncoding(nn.Module):
    def __init__(self, num_frequencies=16):
        super().__init__()
        frequencies = 2.0 ** torch.arange(num_frequencies).float()
        self.register_buffer("frequencies", frequencies)

    def forward(self, timestamps):
        # timestamps: [B, N], seconds or normalized relative time
        angles = (
            timestamps.unsqueeze(-1)
            * self.frequencies
            * (2.0 * math.pi)
        )
        return torch.cat([angles.sin(), angles.cos()], dim=-1)
~~~

Đơn vị timestamp ảnh hưởng frequency scale. Có thể chuẩn hóa timestamp theo clip duration hoặc chọn frequencies theo độ dài sự kiện quan tâm. Nên giữ cùng convention ở train và inference.

### Cross-attention có null token cho audio bị thiếu

~~~python
class VideoQueriesAudio(nn.Module):
    def __init__(self, dim, num_heads):
        super().__init__()
        self.audio_proj = nn.Linear(dim, dim)
        self.video_proj = nn.Linear(dim, dim)
        self.cross_attention = nn.MultiheadAttention(
            dim, num_heads, batch_first=True
        )
        self.null_audio = nn.Parameter(torch.zeros(1, 1, dim))
        self.norm = nn.LayerNorm(dim)

    def forward(
        self,
        video_tokens,
        audio_tokens,
        video_valid,
        audio_valid,
    ):
        batch_size = video_tokens.shape[0]
        query = self.video_proj(video_tokens)
        audio = self.audio_proj(audio_tokens)

        # A valid null token prevents an all-masked key sequence.
        null_token = self.null_audio.expand(batch_size, 1, -1)
        key_value = torch.cat([audio, null_token], dim=1)
        null_valid = torch.ones(
            batch_size, 1, dtype=torch.bool, device=audio_valid.device
        )
        key_valid = torch.cat([audio_valid, null_valid], dim=1)

        attended, _ = self.cross_attention(
            query=query,
            key=key_value,
            value=key_value,
            key_padding_mask=~key_valid,
            need_weights=False,
        )
        fused = self.norm(query + attended)
        fused = fused.masked_fill(~video_valid.unsqueeze(-1), 0.0)
        return fused
~~~

Ví dụ này xử lý missing audio bằng null token, nhưng chưa đưa timestamps vào attention score và chưa giới hạn temporal neighborhood. Với production, cần thêm relative-time bias hoặc per-sample temporal mask, modality embeddings, dropout/residual policy và kiểm thử trường hợp video query cũng bị thiếu. Nếu mọi video tokens đều invalid, downstream pooling/head phải xử lý mask thay vì lấy mean trên toàn sequence.

## 17. Case study: phân loại sự kiện trong video có audio và transcript

Giả sử một hệ thống phân loại sự kiện trong clip hội thoại và hoạt động đời thường. Mục tiêu là dự đoán nhãn event cho từng đoạn 2 giây, chẳng hạn “vỗ tay”, “đóng cửa”, “người nói”, “vật rơi” hoặc “không có sự kiện mục tiêu”.

### Dữ liệu

- Video 25 FPS, mỗi frame có PTS.
- Audio mono 16 kHz, được chia thành log-mel feature frames với hop 10 ms.
- Transcript do ASR tạo, có utterance-level start/end timestamps và confidence.
- Event labels có interval start/end được annotation.

### Pipeline

1. Ước lượng audio-video offset từ sync markers; kiểm tra drift trên các clip dài.
2. Chuyển frame PTS, audio feature timestamps và transcript intervals về common timebase.
3. Chia mỗi clip thành windows 2 giây với stride 1 giây.
4. Dùng audio encoder tạo sequence embeddings; video encoder tạo frame embeddings; text encoder tạo utterance embeddings.
5. Pool audio/video/text theo windows nhưng giữ validity masks và interval metadata.
6. Thêm modality embeddings và Fourier time encodings.
7. Dùng cross-attention giữa video queries và audio/text tokens trong temporal radius phù hợp.
8. Dùng classifier theo window để dự đoán event labels.

### Baselines

| Model | Input | Mục đích so sánh |
| --- | --- | --- |
| A | Audio-only | Xác định thông tin từ âm thanh |
| B | Video-only | Xác định thông tin từ hình ảnh |
| C | Text-only | Đo tín hiệu transcript |
| D | Late fusion | Baseline kết hợp đơn giản |
| E | Temporal cross-attention | Kiểm tra lợi ích alignment-aware fusion |
| F | Cross-attention + modality dropout | Kiểm tra robustness khi thiếu modality |

### Evaluation protocol

- Split theo recording/session hoặc subject trước khi tạo windows.
- Dùng cùng event windows và label definitions cho mọi model.
- Báo macro-F1 và event-level F1; với localization, báo boundary MAE/temporal IoU.
- Đánh giá thêm audio-video offset perturbation và transcript missingness.
- Chạy nhiều seeds và báo mean/std.
- Đo latency theo clip duration, peak memory và compute.

### Cách diễn giải

Nếu E tốt hơn D trên event-level F1 và ít suy giảm hơn khi timestamp jitter nhỏ, điều đó gợi ý temporal cross-attention khai thác alignment hữu ích. Nếu F chỉ cải thiện khi text bị thiếu, modality dropout có thể giúp fallback. Nếu audio-only đã tốt ngang E, video/text branches có thể chưa cung cấp thông tin tăng thêm hoặc alignment chưa chính xác.

Không kết luận một modality vô ích chỉ từ một model run. Cần kiểm tra encoder quality, annotation coverage, class subgroups và paired statistical variation.

## 18. Ví dụ tính đồng bộ và temporal matching

Giả sử camera và audio recorder dùng hai local clocks. Từ sync markers, nhóm ước lượng ánh xạ audio local time về camera reference time:

$$
t_{\mathrm{common}}=1.00002t_{\mathrm{audio}}+0.35.
$$

Một audio feature có local timestamp $12,40$ giây:

$$
t_{\mathrm{common}}
=1.00002(12,40)+0,35
=12,750248\text{ s}.
$$

Một video frame có PTS 1.275 ticks với timebase $1/100$ giây:

$$
t_{\mathrm{video}}=1275\times0,01=12,75\text{ s}.
$$

Một transcript span có interval $[12,72;12,94)$ giây. Ba nguồn nằm gần nhau trên common timeline. Nếu tolerance audio-video là 50 ms, độ lệch giữa audio feature và frame là khoảng 0,25 ms nên cặp này đạt điều kiện temporal proximity. Transcript span cũng chứa timestamp 12,75 giây.

Điều này chỉ chứng minh ba nguồn gần nhau về thời gian theo mapping hiện tại. Muốn kết luận chúng mô tả cùng event, cần kiểm tra content, event annotations hoặc một semantic alignment model.

### Tính overlap với transcript

Xét video window:

$$
W=[12,5;13,0)
$$

và transcript interval:

$$
T=[12,72;12,94).
$$

Toàn bộ transcript interval nằm trong window nên:

$$
|W\cap T|=0,22\text{ s},\qquad
\operatorname{IoU}(W,T)=\frac{0,22}{0,5}=0,44.
$$

IoU không cao dù transcript span nằm trọn trong window, vì window dài hơn. Nếu mục tiêu là xác định transcript có thuộc window không, overlap ratio theo span:

$$
\frac{|W\cap T|}{|T|}=1.
$$

Vì vậy, chọn overlap metric theo câu hỏi: window coverage, span coverage hay symmetric IoU. Không dùng IoU mà không nêu rõ semantics.

## 19. Các lỗi thường gặp

1. **Ghép theo frame index:** cùng index không có nghĩa cùng thời điểm khi FPS hoặc sampling rates khác nhau.
2. **Giả định nominal FPS là timestamp:** variable frame rate và dropped frames làm sai thời gian thực.
3. **Bỏ qua audio-video offset:** hai stream trong cùng recording vẫn có thể lệch capture/presentation time.
4. **Chỉ hiệu chỉnh offset mà bỏ drift:** sai lệch tăng dần trên recording dài.
5. **Trộn time units:** seconds, milliseconds và ticks tạo alignment sai theo bậc độ lớn.
6. **Nhầm decode time với presentation time:** frame được giải mã trước không nhất thiết hiển thị trước.
7. **Gán word timestamps từ utterance interval như ground truth:** tạo độ chính xác giả.
8. **Bỏ qua receptive field của embeddings:** timestamp của feature không còn đại diện đúng nếu không tính window/hop.
9. **Resample mọi modality về cùng số steps:** làm mất temporal density và tạo lặp feature giả.
10. **Dùng window quá dài:** gộp nhiều events và làm mờ thứ tự.
11. **Dùng window quá ngắn:** tạo nhiều windows rỗng và mất context.
12. **Không giữ validity masks:** vector zero/padding bị hiểu nhầm là observation thật.
13. **Dùng zero làm null condition không kiểm chứng:** zero có thể là một feature hoặc condition hợp lệ.
14. **Full cross-attention không có temporal constraint:** ghép các sự kiện xa nhau và tăng compute.
15. **Không dùng causal mask trong streaming:** future frames hoặc transcript hoàn chỉnh bị rò rỉ vào prediction sớm.
16. **Chỉ dùng timestamp overlap làm semantic truth:** nhạc nền, tiếng ngoài khung hình và caption rộng có thể cùng thời gian nhưng khác event.
17. **Tạo windows rồi mới random split:** overlapping windows từ cùng recording rơi vào train và test.
18. **Chỉ đánh giá đủ ba modalities:** không biết hệ thống hoạt động ra sao khi audio/video/text bị thiếu hoặc trễ.
19. **Chỉ báo primary metric:** bỏ qua alignment error, latency và robustness.
20. **Thay encoder, window size và fusion cùng lúc:** không thể xác định thành phần tạo ra cải thiện.

## 20. Bài tập tự luyện

### Bài A — Audio timestamp

Một audio stream có sample rate 48 kHz, start time trên common clock là 2,5 giây. Tính timestamp của sample index 24.000. Nếu feature frame dùng window 25 ms và timestamp được gán tại window center, hãy tính center time khi window bắt đầu ở sample index 24.000.

### Bài B — Clock correction

Local clock của camera được ánh xạ về reference time theo:

$$
t_{\mathrm{ref}}=0,99998t_{\mathrm{local}}+0,12.
$$

Frame có local timestamp 100,0 giây. Tính reference timestamp. Thành phần nào biểu diễn offset và thành phần nào biểu diễn drift?

### Bài C — Overlap

Một event transcript có interval $[4,2;4,8)$ giây và video window là $[4,0;5,0)$ giây. Tính span coverage và IoU. Giải thích vì sao hai giá trị khác nhau.

### Bài D — Window selection

Một event âm thanh kéo dài 120 ms xuất hiện trong clip 30 FPS. Nếu dùng fixed windows dài 2 giây với mean pooling, nêu rủi ro và đề xuất một cách giữ thông tin event ngắn.

### Bài E — Cross-modal attention

Một video frame query tại 8,0 giây attend tới audio keys tại 7,9; 8,05; 15,0 giây. Nếu temporal radius là 0,3 giây, key nào được phép tham gia attention? Vì sao cần mask?

### Bài F — Missing modality

Một hệ thống realtime có audio/video nhưng transcript ASR thường đến trễ 800 ms. Đề xuất cách xử lý để tạo prediction đúng deadline và cập nhật khi transcript đến.

### Bài G — Leakage

Một video 60 giây được chia thành windows 5 giây, stride 1 giây rồi random split theo window. Vì sao test metric có thể lạc quan? Nêu cách split đúng.

### Đáp án tự đối chiếu

**A.** 24.000 samples ở 48 kHz tương ứng 0,5 giây sau start time, nên timestamp sample là 3,0 giây. Window 25 ms dài 1.200 samples; center nằm sau start thêm 600/48.000 = 0,0125 giây, nên center time là 3,0125 giây.

**B.** $t_{\mathrm{ref}}=0,99998(100)+0,12=100,118$ giây. Offset là $0,12$ giây; hệ số $0,99998$ điều chỉnh clock rate/drift.

**C.** Overlap là 0,6 giây. Span coverage bằng $0,6/0,6=1$. IoU bằng $0,6/1,0=0,6$ vì union bằng toàn bộ window dài 1 giây.

**D.** Event 120 ms ngắn hơn nhiều so với window 2 giây nên mean pooling có thể làm tín hiệu bị pha loãng. Có thể dùng sliding windows nhỏ hơn, giữ audio tokens ở độ phân giải cao, event-based pooling hoặc attention pooling có thể tập trung vào transient.

**E.** Keys tại 7,9 và 8,05 giây được phép vì lệch lần lượt 0,1 và 0,05 giây; key tại 15,0 giây bị mask vì quá xa. Mask hạn chế ghép event không liên quan và giảm số keys cần xử lý.

**F.** Tạo prediction tạm thời từ audio/video sẵn có với causal policy; giữ buffer trong giới hạn latency nếu có thể; khi partial/final transcript đến, cập nhật prediction hoặc phát revision có timestamp. Không dùng transcript tương lai để đánh giá prediction tại thời điểm trước khi nó đến.

**G.** Các windows stride 1 giây chồng lấp mạnh nên windows train và test có thể chứa gần như cùng frame/audio content. Cần split theo recording/video/session/subject trước khi cắt windows; tất cả windows của một source nằm trong cùng split.

## 21. Checklist kết hợp audio, video và text theo thời gian

- [ ] Xác định primary task, output granularity và latency requirement.
- [ ] Ghi timestamp semantics: capture, presentation, decode hay arrival time.
- [ ] Chuẩn hóa time units và timebase.
- [ ] Ước lượng clock offset và drift từ sync markers hoặc reference events.
- [ ] Kiểm tra PTS, variable frame rate, audio sample rate và discontinuities.
- [ ] Lưu timestamps/start-end intervals cùng modality features.
- [ ] Ghi timestamp granularity và confidence của transcript/captions.
- [ ] Chọn fixed, sliding hoặc event-centered windows theo event duration.
- [ ] Chọn resampling/pooling phù hợp từng modality.
- [ ] Giữ masks cho missing, padding và low-quality features.
- [ ] Chọn early/intermediate/late/hybrid fusion theo alignment quality.
- [ ] Thêm modality embeddings và absolute/relative temporal encodings.
- [ ] Thiết kế cross-modal attention với temporal masks khi cần.
- [ ] Dùng causal/availability masks cho streaming prediction.
- [ ] Kiểm tra missing/late modality và modality dropout.
- [ ] Chọn supervised, contrastive, correspondence hoặc masked objectives có giả thuyết rõ.
- [ ] Cân bằng loss/gradient và theo dõi đóng góp từng modality.
- [ ] Split theo recording/session/source trước khi tạo overlapping windows.
- [ ] Báo primary metrics, alignment metrics, modality ablations và robustness.
- [ ] Lưu manifest, timestamps, clock mapping, seeds, checkpoint và evaluation protocol.

**Kết luận:** Kết hợp audio, video và text theo thời gian đòi hỏi cả đồng bộ clock, temporal alignment và semantic alignment. Một pipeline đáng tin cậy cần giữ timestamp/interval của từng modality, xử lý offset/drift và missingness, chọn windows phù hợp, rồi dùng fusion hoặc cross-modal attention có time encodings và masks. Đánh giá phải tách primary task quality khỏi alignment accuracy, diversity/coverage, robustness và latency. Trong **AI_DEEP_LEARNING**, lợi ích của multimodal fusion chỉ được xác nhận khi so sánh với unimodal/late-fusion baselines trên split không leakage và protocol phản ánh điều kiện triển khai thực tế.
