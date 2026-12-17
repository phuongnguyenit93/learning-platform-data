# So sánh đầu vào waveform với đầu vào đặc trưng phổ

> **Chương:** Biểu diễn âm thanh  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt waveform số với spectrogram, log-mel spectrogram và MFCC.
2. Giải thích cách sample rate, bit depth, window length và hop length ảnh hưởng đến biểu diễn âm thanh.
3. Mô tả STFT và cách chuyển tín hiệu một chiều thành biểu diễn thời gian–tần số.
4. So sánh inductive bias, thông tin được giữ lại và chi phí của mô hình nhận waveform với mô hình nhận đặc trưng phổ.
5. Chọn biểu diễn đầu vào phù hợp cho speech, audio event classification, music và acoustic monitoring.
6. Xây dựng pipeline preprocessing nhất quán cho waveform và spectral features bằng torchaudio/PyTorch.
7. Thiết kế thí nghiệm so sánh công bằng về dữ liệu, kiến trúc, tham số, compute, latency và chất lượng.
8. Đánh giá robustness theo thiết bị, môi trường, mức âm lượng, noise và độ dài tín hiệu.
9. Phân tích các lỗi thường gặp như aliasing, clipping, lệch sample rate, rò rỉ speaker và mismatch giữa train với inference.

## 1. Hai cách biểu diễn đầu vào âm thanh

Âm thanh được thu bởi microphone hoặc cảm biến, sau đó chuyển thành tín hiệu số. Một tín hiệu mono có thể được biểu diễn bằng dãy mẫu:

\[
x=[x_0,x_1,\ldots,x_{N-1}],
\qquad x_n\in\mathbb R.
\]

Đây là **waveform** trong miền thời gian. Mỗi phần tử mô tả biên độ tín hiệu tại một thời điểm lấy mẫu.

Từ waveform, ta có thể tính các biểu diễn phổ để mô tả năng lượng theo tần số và thời gian. Ví dụ:

- **Spectrogram:** biểu diễn độ lớn hoặc công suất của STFT theo thời gian và tần số.
- **Log-magnitude spectrogram:** log của biên độ phổ.
- **Power spectrogram:** bình phương độ lớn STFT.
- **Mel spectrogram:** gom năng lượng theo các dải tần mel.
- **Log-mel spectrogram:** log năng lượng mel, thường dùng cho CNN và mô hình âm thanh.
- **MFCC:** hệ số cepstral tần số mel, thường thu được bằng DCT trên log-mel energies.

Hai pipeline phổ biến:

~~~mermaid
flowchart TD
    A["Audio recording"] --> B["Decode / channel handling"]
    B --> C["Resample / crop / normalize"]
    C --> D["Waveform samples"]
    D --> E["Raw waveform model"]
    D --> F["STFT"]
    F --> G["Magnitude or power"]
    G --> H["Mel filterbank"]
    H --> I["Log-mel / MFCC"]
    I --> J["Spectral-feature model"]
    E --> K["Task prediction"]
    J --> K
~~~

Waveform và đặc trưng phổ không phải hai loại dữ liệu độc lập. Đặc trưng phổ được tính từ waveform. Sự khác nhau nằm ở việc ta đưa tín hiệu thô vào mạng để mạng tự học bộ lọc, hay biến đổi tín hiệu trước để cung cấp một biểu diễn có cấu trúc tần số rõ ràng hơn.

### 1.1. Câu hỏi thiết kế

Khi chọn đầu vào, cần trả lời:

- Dữ liệu có đủ lớn và đa dạng để mô hình học trực tiếp từ waveform không?
- Các pattern quan trọng nằm ở dạng sóng, phổ cục bộ, nhịp điệu hay cấu trúc dài hạn?
- Tác vụ có cần độ phân giải thời gian rất cao không?
- Có cần xử lý streaming với latency thấp không?
- Hệ thống triển khai có CPU/GPU và thư viện tối ưu cho STFT hay convolution waveform không?
- Pretrained model nào có sẵn và được huấn luyện với loại đầu vào nào?

Không có biểu diễn luôn tốt nhất. Một CNN trên log-mel có thể là baseline hiệu quả; mô hình waveform có thể học đặc trưng phù hợp hơn khi có dữ liệu và compute đủ lớn.

## 2. Waveform: biểu diễn trong miền thời gian

### 2.1. Tín hiệu số

Tín hiệu analog liên tục theo thời gian được lấy mẫu tại các thời điểm cách đều. Với sample rate \(f_s\) mẫu/giây, thời điểm của mẫu thứ n là:

\[
t_n=\frac{n}{f_s}.
\]

Nếu \(f_s=16.000\) Hz, mỗi giây có 16.000 mẫu và khoảng cách giữa hai mẫu là:

\[
\Delta t=\frac{1}{16.000}=62{,}5\ \mu s.
\]

Một đoạn âm thanh dài \(T\) giây có số mẫu xấp xỉ:

\[
N=T f_s.
\]

Ví dụ, 5 giây ở 16 kHz có 80.000 mẫu cho mỗi kênh.

### 2.2. Waveform giữ thông tin gì?

Waveform giữ chuỗi biên độ theo thời gian, do đó mô hình có thể học:
- Hình dạng xung và transient.
- Bao biên độ và nhịp điệu.
- Quan hệ pha và cấu trúc dao động.
- Thành phần tần số được thể hiện trong chuỗi mẫu.
- Dấu hiệu nhỏ theo thời gian nếu sample rate và độ phân giải đủ.

Waveform không tự cung cấp nhãn ngữ nghĩa. Mô hình phải học bộ lọc và tổ hợp đặc trưng từ dữ liệu. Điều này có thể cần nhiều dữ liệu, augmentation phù hợp và kiến trúc có receptive field đủ lớn.

### 2.3. Ưu điểm

- Không cần chọn trước mel filterbank hoặc số hệ số MFCC.
- Giữ biểu diễn gốc theo thời gian trước các bước biến đổi đặc trưng.
- Có thể học bộ lọc phù hợp với tác vụ.
- Phù hợp các kiến trúc raw audio như 1D CNN, SincNet-style front-end, waveform encoder hoặc mô hình tự giám sát.
- Có thể tích hợp preprocessing học được vào mạng.

### 2.4. Hạn chế

- Chuỗi mẫu rất dài so với chuỗi frame phổ.
- Mô hình cần tự học các pattern tần số và cấu trúc âm học từ dữ liệu.
- Training có thể nhạy với sample rate, gain, microphone và noise.
- Receptive field cần đủ lớn để nắm phoneme, từ, nhịp hoặc sự kiện.
- Compute và memory có thể tăng đáng kể nếu xử lý waveform dài ở sample rate cao.

Waveform là lựa chọn tự nhiên cho mô hình end-to-end, nhưng “đưa dữ liệu thô vào” không có nghĩa pipeline đơn giản hơn: decode, resample, channel policy, segmentation và amplitude handling vẫn cần được kiểm soát.

## 3. Sample rate, Nyquist và aliasing

Sample rate quyết định tần số cao nhất có thể biểu diễn mà không bị aliasing theo điều kiện lấy mẫu lý tưởng.

Định lý Nyquist–Shannon cho biết để biểu diễn thành phần tần số tối đa \(f_{\max}\), cần:

\[
f_s>2f_{\max}.
\]

Tần số Nyquist:

\[
f_N=\frac{f_s}{2}.
\]

Ví dụ:
- 16 kHz có Nyquist 8 kHz.
- 22,05 kHz có Nyquist 11,025 kHz.
- 44,1 kHz có Nyquist 22,05 kHz.
- 48 kHz có Nyquist 24 kHz.

### 3.1. Aliasing

Nếu thành phần tần số cao hơn Nyquist lọt vào tín hiệu sau khi giảm sample rate, nó có thể xuất hiện như một tần số thấp giả. Đây là aliasing.

Khi downsample, cần low-pass filtering trước khi bỏ mẫu để hạn chế các thành phần vượt Nyquist mới. Không nên chỉ lấy mỗi mẫu thứ hai hoặc đổi metadata sample rate mà không resample waveform.

### 3.2. Resampling đúng cách

Giả sử audio gốc 48 kHz nhưng model yêu cầu 16 kHz. Cần resample waveform bằng bộ lọc phù hợp:

- Giảm sample rate: low-pass trước khi decimation.
- Tăng sample rate: nội suy và lọc để tạo mẫu mới.
- Cố định target sample rate cho toàn pipeline.
- Lưu lại sample rate gốc để audit và tái tạo preprocessing.

Chỉ đổi biến sample_rate từ 48.000 thành 16.000 mà không thay đổi số mẫu sẽ làm audio phát nhanh/chậm sai và thay đổi toàn bộ trục thời gian.

### 3.3. Chọn sample rate theo tác vụ

| Tác vụ | Sample rate có thể gặp | Điều cần cân nhắc |
|---|---:|---|
| Speech recognition | 16 kHz hoặc cao hơn | Băng thông tiếng nói, checkpoint pretrained |
| Keyword spotting | 8–16 kHz | Độ dài từ khóa, compute thiết bị |
| Music analysis | 22,05–48 kHz | Harmonics và dải tần nhạc cụ |
| Acoustic anomaly | Tùy cảm biến, có thể cao hơn | Thành phần tần số của lỗi máy |
| Environmental sound | 16–48 kHz | Âm thanh nền và transient |

Đây là các lựa chọn thường gặp, không phải chuẩn bắt buộc. Sample rate phải đủ để giữ tín hiệu liên quan và tương thích với dữ liệu/model.

## 4. Bit depth, clipping và amplitude normalization

### 4.1. Bit depth

Bit depth mô tả số bit dùng lượng tử hóa biên độ trong PCM. Bit depth cao hơn có thể giảm quantization noise trong một số điều kiện, nhưng sau khi audio được chuyển sang float tensor, pipeline model thường xử lý giá trị số thực.

Không được nhầm bit depth với sample rate:
- Sample rate: số mẫu mỗi giây.
- Bit depth: độ phân giải lượng tử hóa biên độ.

### 4.2. Clipping

Nếu tín hiệu vượt miền biểu diễn cho phép, waveform có thể bị cắt đỉnh. Clipping tạo méo phi tuyến và sinh thêm thành phần tần số. Kiểm tra:
- Giá trị cực đại/cực tiểu.
- Tỷ lệ mẫu chạm biên.
- Waveform ở các đoạn có peak bất thường.
- Mức clipping theo thiết bị/nguồn thu.

Không thể khôi phục hoàn toàn tín hiệu đã clipping chỉ bằng normalization.

### 4.3. Chuẩn hóa amplitude

Một số cách:
- Giữ nguyên scale float PCM chuẩn hóa về miền gần [-1, 1].
- Peak normalization theo từng recording.
- RMS normalization.
- Loudness normalization theo chuẩn đo phù hợp.

Chuẩn hóa theo từng recording có thể giúp giảm khác biệt gain nhưng cũng xóa tín hiệu âm lượng tuyệt đối. Với tác vụ phát hiện lỗi máy hoặc đánh giá cường độ âm thanh, loudness/energy có thể mang ý nghĩa; không tự động peak-normalize mọi mẫu.

Nếu model cần bất biến với gain, có thể dùng augmentation gain hoặc normalization. Nếu amplitude mang thông tin, cần giữ và đánh giá ảnh hưởng của normalization.

### 4.4. DC offset

Waveform có thể có thành phần lệch DC, tức trung bình khác 0. Có thể đo mean và cân nhắc loại bỏ DC nếu đó là nhiễu của thiết bị. Nhưng nếu offset có ý nghĩa trong cảm biến chuyên dụng, không nên tự loại bỏ mà chưa xác minh.

## 5. Đặc trưng phổ: từ waveform đến thời gian–tần số

Âm thanh không chỉ thay đổi theo thời gian mà còn chứa thành phần ở nhiều tần số. Spectral representation mô tả cách năng lượng phân bố trên trục thời gian và tần số.

### 5.1. Fourier transform

Với tín hiệu liên tục \(x(t)\), Fourier transform:

\[
X(f)=\int_{-\infty}^{\infty}x(t)e^{-j2\pi ft}\,dt.
\]

Nó biểu diễn mức đóng góp của các tần số trong toàn bộ tín hiệu. Tuy nhiên, Fourier transform toàn đoạn không chỉ ra thành phần tần số xuất hiện ở thời điểm nào.

Với âm thanh không dừng như tiếng nói, tiếng gõ hoặc tiếng động cơ thay đổi tốc độ, cấu trúc thời gian là quan trọng. STFT giải quyết điều này bằng cách phân tích các cửa sổ ngắn trượt theo thời gian.

### 5.2. Short-Time Fourier Transform (STFT)

STFT tại frame m và frequency bin k:

\[
X(m,k)=
\sum_{n=0}^{N_w-1}
x[n+mH]\,w[n]\,e^{-j2\pi kn/N_{\mathrm{FFT}}}.
\]

Trong đó:
- \(w[n]\): window function, ví dụ Hann.
- \(N_w\): số mẫu trong cửa sổ.
- \(H\): hop length, số mẫu dịch giữa hai frame.
- \(N_{\mathrm{FFT}}\): kích thước FFT.
- \(m\): chỉ số frame thời gian.
- \(k\): chỉ số frequency bin.

STFT tạo tensor phức (complex-valued). Từ đó thường lấy magnitude:

\[
M(m,k)=|X(m,k)|
\]

hoặc power:

\[
P(m,k)=|X(m,k)|^2.
\]

### 5.3. Spectrogram

Spectrogram thường là ma trận magnitude hoặc power theo thời gian và tần số. Trục ngang là thời gian; trục dọc là frequency bin.

~~~mermaid
flowchart TD
    A["Waveform x[n]"] --> B["Frame extraction"]
    B --> C["Window function"]
    C --> D["FFT per frame"]
    D --> E["Complex STFT X(m,k)"]
    E --> F["Magnitude |X| or power |X|²"]
    F --> G["Spectrogram"]
    F --> H["Mel filterbank"]
    H --> I["Mel energies"]
    I --> J["Log compression"]
    J --> K["Log-mel spectrogram"]
~~~

Magnitude spectrogram bỏ thông tin pha. Nếu chỉ giữ magnitude, không thể khôi phục waveform chính xác một cách trực tiếp; có thuật toán phase reconstruction nhưng không bảo đảm khôi phục nguyên bản. Complex STFT giữ cả magnitude và phase, nhưng vẫn phụ thuộc window, hop và quy ước transform.

### 5.4. Magnitude hay power?

- Magnitude: \(|X|\).
- Power: \(|X|^2\).

Cả hai đều được dùng. MelSpectrogram trong torchaudio mặc định thường trả power spectrogram nếu power=2. Cần ghi cấu hình vì log-mel từ magnitude và log-mel từ power có scale khác nhau.

## 6. Window length và hop length: trade-off thời gian–tần số

### 6.1. Window length

Window dài:
- Tần số được phân giải chi tiết hơn.
- Phù hợp harmonic và âm thanh ổn định trong khoảng dài.
- Làm mờ vị trí thời gian của transient.
- Tăng độ trễ nếu phải đợi đủ cửa sổ trong streaming.

Window ngắn:
- Định vị sự kiện theo thời gian tốt hơn.
- Hữu ích với transient/ngắt âm nhanh.
- Frequency resolution kém hơn.
- Có thể khó phân biệt các tần số gần nhau.

Độ phân giải tần số danh nghĩa phụ thuộc sample rate và FFT size:

\[
\Delta f=\frac{f_s}{N_{\mathrm{FFT}}}.
\]

Nếu \(f_s=16.000\) Hz và \(N_{\mathrm{FFT}}=400\), khoảng cách bin là 40 Hz. Zero-padding tăng số bin hiển thị nhưng không tạo thêm thông tin tần số thực tương đương với việc tăng thời lượng quan sát.

### 6.2. Hop length

Hop length là khoảng dịch giữa hai cửa sổ liên tiếp. Nếu hop nhỏ:
- Nhiều frame hơn.
- Biểu diễn thời gian dày hơn.
- Tăng compute và memory.
- Overlap giữa frame lớn hơn.

Nếu hop lớn:
- Ít frame hơn.
- Tính toán rẻ hơn.
- Có thể bỏ qua transient hoặc ranh giới âm vị ngắn.

Số frame phụ thuộc độ dài tín hiệu, window, hop, padding và center policy. Không chỉ suy ra từ duration/hop mà bỏ qua cách STFT xử lý biên.

### 6.3. Ví dụ cấu hình

Với sample rate 16 kHz:
- Window 25 ms tương ứng 400 mẫu.
- Hop 10 ms tương ứng 160 mẫu.
- FFT size 512 cho frequency-bin spacing 31,25 Hz.

Một cấu hình speech thường dùng window cỡ 20–30 ms và hop cỡ 10 ms, nhưng không phải lựa chọn tối ưu cho mọi tác vụ.

### 6.4. Centered và causal STFT

Một số STFT pad tín hiệu ở hai đầu để frame được căn giữa (center=True). Điều này tiện cho offline feature extraction nhưng frame tại thời điểm t có thể cần mẫu ở phía tương lai quanh tâm frame.

Trong streaming, cần kiểm soát look-ahead:
- Dùng center=False hoặc quy ước causal.
- Đợi đủ samples cho cửa sổ hiện tại.
- Tính latency do window buffering.
- Xử lý frame cuối theo policy rõ ràng.

Một pipeline offline dùng center=True và pipeline online dùng center=False có thể tạo feature khác nhau. Phải đồng bộ cách tạo feature giữa train và deployment.

## 7. Mel spectrogram và log-mel

### 7.1. Mel scale

Thang mel được thiết kế để gần đúng cách cảm nhận độ cao âm (pitch) của con người, với độ phân giải dày hơn ở vùng tần số thấp và thưa hơn ở vùng cao.

Một công thức gần đúng thường dùng:

\[
m=2595\log_{10}\left(1+\frac{f}{700}\right).
\]

Mel filterbank gồm các bộ lọc tam giác trên trục tần số, gom năng lượng các FFT bins vào một số mel bands.

### 7.2. Mel energies

Gọi \(H_{b,k}\) là trọng số mel filter b tại frequency bin k. Mel energy:

\[
S(m,b)=\sum_k H_{b,k}|X(m,k)|^p,
\]

với p thường là 1 (magnitude) hoặc 2 (power).

Số mel bands \(B\) quyết định độ phân giải trên trục tần số sau khi gom:
- Ít bands: biểu diễn gọn, có thể mất chi tiết.
- Nhiều bands: giữ nhiều chi tiết hơn nhưng tensor lớn hơn.

### 7.3. Log compression

Năng lượng âm thanh có dải động lớn. Log compression làm giảm chênh lệch biên độ:

\[
L(m,b)=\log(S(m,b)+\epsilon).
\]

Hoặc biểu diễn theo decibel:

\[
L_{\mathrm{dB}}=10\log_{10}
\left(\frac{S}{S_{\mathrm{ref}}}\right)
\]

nếu S là power; với magnitude thì hệ số tương ứng là 20 log10.

Trong thực hành, AmplitudeToDB hoặc log với clamp được dùng. Cần ghi rõ power/magnitude, reference, amin và top_db vì chúng ảnh hưởng scale feature.

### 7.4. Ưu điểm log-mel

- Nén dải động.
- Biểu diễn cấu trúc tần số theo thời gian.
- Thường có kích thước nhỏ hơn waveform nhiều.
- Có inductive bias âm học hữu ích.
- Phù hợp CNN 2D và nhiều mô hình speech/audio pretrained.

### 7.5. Hạn chế

- Mel filterbank gom nhiều frequency bins, làm mất chi tiết phổ.
- Magnitude/power bỏ pha.
- Window/hop cố định có thể không phù hợp mọi sự kiện.
- Các lựa chọn preprocessing có thể giới hạn thông tin mô hình học được.
- Tính năng mel phụ thuộc sample rate và cấu hình filterbank.

Log-mel không phải biểu diễn đầy đủ, đảo ngược chính xác của waveform. Nó là một đặc trưng có chủ đích để cân bằng thông tin và chi phí.

## 8. MFCC

Mel-Frequency Cepstral Coefficients (MFCC) thường được tính bằng cách:
1. Tính STFT.
2. Lấy magnitude/power.
3. Áp dụng mel filterbank.
4. Lấy log mel energies.
5. Dùng Discrete Cosine Transform (DCT) để lấy hệ số cepstral.

Nếu log-mel vector có B bands, DCT tạo các hệ số. Thường chỉ giữ một số hệ số đầu để biểu diễn envelope phổ mượt hơn.

### 8.1. Vì sao MFCC được dùng?

MFCC là đặc trưng compact, từng rất phổ biến trong speech recognition và speaker-related tasks. Nó có thể giảm số chiều và nhấn mạnh envelope phổ.

### 8.2. Hạn chế MFCC

- Bỏ bớt chi tiết mel-band khi chỉ giữ một số coefficient.
- Có thể làm mất thông tin hữu ích cho audio event classification hoặc âm nhạc.
- Cần lựa chọn số coefficient, DCT type, liftering và normalization.
- Không phải mặc định tốt hơn log-mel cho CNN hiện đại.

Với nhiều mô hình deep learning, log-mel thường được giữ trực tiếp vì CNN có thể học tổ hợp band phù hợp. MFCC vẫn là baseline có ích khi muốn đặc trưng gọn hoặc so sánh với hệ thống truyền thống.

## 9. So sánh waveform và đặc trưng phổ

| Tiêu chí | Waveform input | Spectral-feature input |
|---|---|---|
| Dữ liệu đầu vào | Mẫu biên độ theo thời gian | Ma trận frame × frequency/mel |
| Tiền xử lý đặc trưng | Ít hơn, nhưng cần audio conditioning | STFT/filterbank/log hoặc MFCC |
| Thông tin pha | Có trong waveform | Thường mất nếu chỉ dùng magnitude/power |
| Inductive bias | Mạng tự học bộ lọc thời gian/tần số | Cung cấp cấu trúc thời gian–tần số sẵn |
| Độ dài tensor | Thường rất dài theo số samples | Ngắn hơn theo số frames và bands |
| Kiến trúc thường gặp | 1D CNN, raw audio encoder | 2D CNN, CRNN, Transformer |
| Dữ liệu cần thiết | Có thể cần nhiều hơn để học front-end | Feature có sẵn bias hữu ích |
| Streaming | Có thể causal, tùy model | Cần quản lý window/look-ahead |
| Tái sử dụng pretrained | Phụ thuộc raw-audio checkpoint | Nhiều checkpoint dùng log-mel |
| Chi phí | Tăng với sample rate và duration | STFT có chi phí nhưng tensor downstream gọn |

### 9.1. Thông tin không đồng nghĩa chất lượng

Waveform giữ tín hiệu gốc hơn nhưng không bảo đảm model khai thác tốt hơn. Spectral features đã áp dụng prior về cách phân tích âm thanh; điều này có thể giúp học hiệu quả với dữ liệu ít.

Ngược lại, một phép biến đổi phổ có thể loại bỏ thông tin cần cho tác vụ. Ví dụ:
- Pha có thể quan trọng với một số bài toán tái tạo hoặc phân tích tín hiệu.
- Transient rất ngắn có thể bị làm mờ bởi window dài.
- Harmonics gần nhau có thể bị gom nếu mel bands quá ít.
- Amplitude tuyệt đối có thể bị mất nếu normalization quá mạnh.

Lựa chọn đúng phụ thuộc tín hiệu mang thông tin gì và metric downstream đo điều gì.

### 9.2. Kết hợp waveform và spectral features

Có thể dùng hai nhánh:
- Waveform encoder học pattern trực tiếp.
- Spectral encoder học time-frequency features.
- Fusion layer kết hợp hai embedding.

Ưu điểm là khai thác thông tin bổ sung; nhược điểm là tăng compute, memory và độ phức tạp tuning. Cần chứng minh hai nhánh đem lại cải thiện thực chất so với từng nhánh riêng.

## 10. Kiến trúc thường dùng cho waveform

### 10.1. 1D CNN

Conv1d áp dụng kernel theo trục thời gian. Các tầng stride/pooling giảm sampling resolution và tăng receptive field.

Ưu điểm:
- Tận dụng local patterns.
- Có thể song song hóa theo vị trí thời gian.
- Dễ xây baseline.
- Có thể dùng dilated convolution để mở rộng receptive field.

Hạn chế:
- Receptive field tăng chậm nếu kernel nhỏ và ít tầng.
- Cần thiết kế downsampling phù hợp.
- Tín hiệu tần số có thể khó học nếu front-end không đủ tốt.

### 10.2. Raw waveform front-end

Một số kiến trúc học bộ lọc đầu tiên trực tiếp từ waveform, ví dụ convolution kernel dài hoặc filterbank có tham số. Mô hình có thể học đặc trưng gần với dải tần phù hợp tác vụ.

Không phải mọi raw-audio model đều dùng cùng cấu trúc. Cần xem kernel size, stride, normalization, activation và cách tạo latent sequence.

### 10.3. Receptive field

Với các Conv1d kernel \(k_l\), stride \(s_l\) và dilation \(d_l\), receptive field tăng qua các layer. Một công thức truy hồi:

\[
R_l=R_{l-1}+(k_l-1)d_lJ_{l-1},
\]

\[
J_l=J_{l-1}s_l,
\]

với \(R_0=1,J_0=1\). R là số input samples mà một output position phụ thuộc vào; J là khoảng cách giữa các output positions trên input.

Nếu receptive field quá ngắn, mô hình không thấy đủ ngữ cảnh để nhận dạng âm vị hoặc sự kiện dài. Nếu downsampling quá nhanh, transient có thể biến mất.

### 10.4. Raw audio và self-supervised learning

Các mô hình self-supervised trên waveform có thể học representation từ dữ liệu chưa gán nhãn rồi fine-tune cho downstream task. Đây là cách giảm nhu cầu học toàn bộ front-end từ dữ liệu gán nhãn nhỏ.

Khi fine-tune, phải dùng đúng feature extractor/configuration của checkpoint, sample rate, channel policy và normalization.

## 11. Kiến trúc thường dùng cho spectral features

### 11.1. 2D CNN

Log-mel spectrogram có shape thường gặp:

\[
(B,1,F,T)
\]

với B là batch, F là số mel bands và T là số frames. CNN 2D học pattern theo thời gian và tần số như:
- Harmonic bands.
- Onset/transient.
- Formant trajectories.
- Texture phổ.
- Modulation patterns.

### 11.2. CRNN

CNN trích đặc trưng cục bộ trên spectrogram, sau đó RNN/GRU/LSTM mô hình hóa phụ thuộc theo thời gian. Cấu trúc này hữu ích khi sự kiện có diễn tiến qua nhiều frame.

### 11.3. Transformer trên audio frames

Spectral frames hoặc patch embeddings có thể đưa vào Transformer. Attention mô hình hóa quan hệ dài hạn nhưng chi phí tăng theo số token/patch trong attention dense tiêu chuẩn.

Có thể dùng patching, subsampling hoặc hierarchical encoder để giảm sequence length.

### 11.4. Spectrogram patching

Một spectrogram có thể được chia thành patch 2D, tương tự Vision Transformer. Patch size quyết định độ phân giải thời gian/tần số:
- Patch lớn: ít token, compute thấp hơn, có thể mất transient nhỏ.
- Patch nhỏ: nhiều token, giữ chi tiết hơn nhưng tăng compute.

## 12. Chọn biểu diễn theo tác vụ

| Tác vụ | Biểu diễn nên thử | Lý do và lưu ý |
|---|---|---|
| Speech recognition | Log-mel hoặc raw waveform pretrained | Cần phonetic detail và chuỗi dài; giữ sample rate đúng checkpoint |
| Keyword spotting | Log-mel hoặc raw CNN | Cần latency thấp, từ khóa ngắn và robust noise |
| Speaker recognition | Log-mel/MFCC hoặc waveform encoder | Cần identity cues; tránh split speaker leakage |
| Environmental sound classification | Log-mel, waveform hoặc hai nhánh | Texture/harmonics/transient đều có thể quan trọng |
| Music tagging | Log-mel, CQT hoặc waveform | Cần cấu trúc harmonic, nhịp và dải tần |
| Acoustic anomaly detection | Waveform và spectral features | Chọn theo lỗi máy nằm ở transient, harmonic hay energy bands |
| Audio generation | Waveform, complex spectrum hoặc codec tokens | Cần tái tạo pha/chi tiết tín hiệu phù hợp |
| Sound event localization | Multi-resolution spectral hoặc waveform | Cần độ chính xác thời điểm onset/offset |

Đây là các hướng baseline, không phải quy tắc cố định. Ví dụ music analysis có thể cần Constant-Q Transform (CQT) vì bins gần log-frequency; một số speech model dùng raw waveform nhưng có convolutional feature encoder học được.

## 13. Pipeline preprocessing nhất quán

Một pipeline cơ bản cần định nghĩa:

1. Đọc file và xác nhận encoding/container/codec.
2. Decode waveform về float tensor.
3. Xử lý số kênh: mono, stereo hoặc multi-channel.
4. Resample về target sample rate nếu cần.
5. Crop/pad hoặc segment theo thời lượng.
6. Kiểm tra clipping, silence và amplitude range.
7. Áp dụng normalization/augmentation theo chính sách.
8. Tính spectral features nếu model dùng đặc trưng phổ.
9. Tạo batch, lengths và masks.
10. Lưu config để train, validation, test và inference dùng cùng quy tắc.

### 13.1. Mono và stereo

Chuyển stereo thành mono bằng trung bình hai kênh là lựa chọn đơn giản:

\[
x_{\mathrm{mono}}[n]=\frac{x_L[n]+x_R[n]}{2}.
\]

Nhưng cách này có thể làm mất spatial cues và có thể triệt tiêu một số thành phần nếu hai kênh lệch pha. Nếu tác vụ cần hướng âm thanh hoặc spatial information, giữ nhiều kênh và dùng kiến trúc phù hợp.

### 13.2. Crop và padding

Nếu model yêu cầu duration cố định:
- Crop random trong train nếu nhãn vẫn hợp lệ.
- Center crop trong evaluation khi phù hợp.
- Pad đoạn ngắn bằng zero hoặc chiến lược khác.
- Truyền valid length/mask để model không học padding như tín hiệu.

Với event detection, crop ngẫu nhiên có thể bỏ mất sự kiện và làm nhãn sai. Cần đảm bảo nhãn clip-level vẫn đúng sau augmentation/cropping.

### 13.3. Silence và empty audio

Audio rỗng hoặc toàn silence có thể xuất hiện do lỗi ghi âm hoặc là lớp âm thanh hợp lệ. Không tự loại tất cả silence nếu silence là trạng thái cần phân loại. Cần log:
- Duration.
- RMS energy.
- Peak amplitude.
- Tỷ lệ sample bằng 0.
- Lỗi decode.

## 14. Thực hành Python: đọc và chuẩn hóa waveform

Ví dụ dùng torchaudio. Cài đặt phiên bản torchaudio tương thích với PyTorch trong môi trường dự án.

~~~python
import torch
import torchaudio

audio_path = "sample.wav"
waveform, sample_rate = torchaudio.load(audio_path)

# torchaudio.load thường trả shape (channels, samples).
print("shape:", waveform.shape)
print("sample rate:", sample_rate)
print("dtype:", waveform.dtype)
print("peak:", waveform.abs().max().item())
print("mean:", waveform.mean().item())

# Ví dụ chuyển stereo sang mono khi tác vụ không cần spatial cues.
if waveform.shape[0] > 1:
    waveform = waveform.mean(dim=0, keepdim=True)

target_sample_rate = 16000
if sample_rate != target_sample_rate:
    resampler = torchaudio.transforms.Resample(
        orig_freq=sample_rate,
        new_freq=target_sample_rate,
    )
    waveform = resampler(waveform)
    sample_rate = target_sample_rate

assert sample_rate == target_sample_rate
~~~

Không thay sample_rate metadata mà bỏ qua resampling. Nếu dùng model pretrained, target_sample_rate phải theo cấu hình checkpoint.

### 14.1. Crop/pad waveform cố định

~~~python
def crop_or_pad_waveform(waveform, target_num_samples):
    # waveform: (channels, samples)
    num_samples = waveform.shape[-1]

    if num_samples > target_num_samples:
        start = (num_samples - target_num_samples) // 2
        waveform = waveform[..., start:start + target_num_samples]
    elif num_samples < target_num_samples:
        missing = target_num_samples - num_samples
        waveform = torch.nn.functional.pad(
            waveform, (0, missing)
        )

    return waveform

duration_seconds = 4.0
target_num_samples = int(duration_seconds * target_sample_rate)
waveform = crop_or_pad_waveform(
    waveform, target_num_samples
)

assert waveform.shape[-1] == target_num_samples
~~~

Center crop chỉ là ví dụ cho evaluation của tác vụ clip-level. Với train, có thể random crop; với event localization hoặc tác vụ cần toàn bộ tín hiệu, dùng chunking/overlap thay vì cắt bỏ dữ liệu.

### 14.2. Đo amplitude và RMS

~~~python
def waveform_stats(waveform, eps=1e-8):
    peak = waveform.abs().max()
    rms = torch.sqrt(torch.mean(waveform.square()) + eps)
    mean = waveform.mean()
    clipping_fraction = (
        (waveform.abs() >= 0.999).float().mean()
    )

    return {
        "peak": peak.item(),
        "rms": rms.item(),
        "mean": mean.item(),
        "clipping_fraction": clipping_fraction.item(),
    }

print(waveform_stats(waveform))
~~~

Ngưỡng clipping trong ví dụ chỉ phù hợp khi waveform đã chuẩn hóa về scale gần [-1,1]. Với float audio có scale khác, cần điều chỉnh theo nguồn dữ liệu.

## 15. Thực hành PyTorch: tạo log-mel spectrogram

### 15.1. MelSpectrogram và AmplitudeToDB

~~~python
import torch
import torchaudio

sample_rate = 16000
n_fft = 400
win_length = 400
hop_length = 160
n_mels = 80

mel_transform = torchaudio.transforms.MelSpectrogram(
    sample_rate=sample_rate,
    n_fft=n_fft,
    win_length=win_length,
    hop_length=hop_length,
    window_fn=torch.hann_window,
    n_mels=n_mels,
    power=2.0,
)

to_db = torchaudio.transforms.AmplitudeToDB(
    stype="power",
    top_db=80,
)

# waveform shape (batch, samples) hoặc (batch, channels, samples)
mel_power = mel_transform(waveform)
log_mel = to_db(mel_power)

print("mel shape:", mel_power.shape)
print("log-mel shape:", log_mel.shape)
~~~

Nếu waveform có shape (channels, samples) từ torchaudio.load, transform có thể xử lý leading dimensions; với batch nên thống nhất shape (B, samples) cho mono hoặc (B, C, samples) cho multi-channel.

### 15.2. Shape và ý nghĩa trục

Với input mono batch:
- Waveform: \((B,N)\).
- Mel output: \((B,F,T)\).
- Thêm channel dimension cho CNN 2D: \((B,1,F,T)\).

~~~python
if log_mel.ndim == 3:
    log_mel = log_mel.unsqueeze(1)

assert log_mel.ndim == 4
print("CNN input:", log_mel.shape)
~~~

### 15.3. Chuẩn hóa log-mel

Có thể chuẩn hóa theo mean/std tính từ train:

\[
\hat S=\frac{S-\mu}{\sigma+\epsilon}.
\]

Tính thống kê trên train và áp dụng nguyên trạng cho validation/test. Không tính mean/std trên toàn bộ dữ liệu trước khi split.

Một số pipeline dùng per-utterance mean normalization hoặc CMVN. Cách này làm giảm channel/loudness variation nhưng có thể loại bỏ thông tin absolute level. Chọn theo tác vụ và đánh giá trên validation.

### 15.4. Cấu hình STFT phải được lưu

Ghi ít nhất:
- Sample rate.
- n_fft.
- win_length.
- hop_length.
- window function.
- center/pad mode.
- power hoặc magnitude.
- n_mels, f_min, f_max, mel scale, norm.
- log/dB reference, amin và top_db.
- normalization mean/std.

Chỉ ghi “dùng mel spectrogram” là chưa đủ để tái lập.

## 16. Ví dụ mô hình baseline cho hai loại đầu vào

### 16.1. Raw waveform CNN

~~~python
import torch
from torch import nn

class WaveformCNN(nn.Module):
    def __init__(self, num_classes):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv1d(1, 32, kernel_size=15, stride=4, padding=7),
            nn.BatchNorm1d(32),
            nn.GELU(),
            nn.MaxPool1d(4),

            nn.Conv1d(32, 64, kernel_size=9, stride=2, padding=4),
            nn.BatchNorm1d(64),
            nn.GELU(),
            nn.MaxPool1d(4),

            nn.Conv1d(64, 128, kernel_size=7, stride=2, padding=3),
            nn.BatchNorm1d(128),
            nn.GELU(),
            nn.AdaptiveAvgPool1d(1),
        )
        self.head = nn.Linear(128, num_classes)

    def forward(self, waveform):
        # waveform: (batch, 1, samples)
        features = self.encoder(waveform).squeeze(-1)
        return self.head(features)

raw_model = WaveformCNN(num_classes=5)
raw_example = torch.randn(8, 1, 64000)
raw_logits = raw_model(raw_example)

assert raw_logits.shape == (8, 5)
~~~

Đây là baseline minh họa, không phải kiến trúc speech recognition hoàn chỉnh. Global average pooling làm mô hình mất vị trí thời gian chi tiết; nếu cần onset/offset hoặc frame-level labels, cần giữ temporal feature map và thiết kế head theo chuỗi.

### 16.2. Spectrogram CNN

~~~python
class SpectrogramCNN(nn.Module):
    def __init__(self, num_classes):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv2d(1, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.GELU(),
            nn.MaxPool2d(2),

            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.GELU(),
            nn.MaxPool2d(2),

            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.BatchNorm2d(128),
            nn.GELU(),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.head = nn.Linear(128, num_classes)

    def forward(self, log_mel):
        # log_mel: (batch, 1, mel_bins, frames)
        features = self.encoder(log_mel).flatten(1)
        return self.head(features)

spectral_model = SpectrogramCNN(num_classes=5)
spectral_example = torch.randn(8, 1, 80, 401)
spectral_logits = spectral_model(spectral_example)

assert spectral_logits.shape == (8, 5)
~~~

Cả hai ví dụ là clip-level classifiers. Không thể kết luận kiến trúc nào tốt hơn từ số layer giống nhau vì input length, receptive field, feature geometry và số phép tính khác nhau.

## 17. So sánh công bằng waveform và spectral features

Một so sánh công bằng cần tách ảnh hưởng của representation khỏi ảnh hưởng của kiến trúc và ngân sách huấn luyện.

### 17.1. Khóa dữ liệu và split

Cả hai mô hình phải dùng:
- Cùng recording IDs và train/validation/test split.
- Cùng nhãn và class mapping.
- Cùng quy tắc crop/chunk và thời lượng quan sát.
- Cùng sample rate gốc/target.
- Cùng policy channel.
- Cùng loại dữ liệu được phép sử dụng.

Với speech, split theo speaker khi mục tiêu là speaker-independent recognition. Với audio từ thiết bị, cân nhắc group split theo device/site/session. Không random split các đoạn cắt từ cùng recording nếu mục tiêu là audio mới.

### 17.2. Cùng thời lượng quan sát

Nếu raw model nhận 4 giây nhưng spectral model nhận 2 giây, không thể quy chênh lệch metric cho representation. Phải bảo đảm hai nhánh nhìn cùng khoảng audio gốc, trừ khi thời lượng là biến đang nghiên cứu.

### 17.3. Hai giao thức so sánh hữu ích

**Giao thức A — cùng ngân sách huấn luyện:**
- Cùng training examples và số epoch/step.
- Cùng số seed.
- Tuning budget tương đương.
- Báo parameter count, FLOPs và wall-clock.

Cách này trả lời kiến trúc nào đạt chất lượng trong cùng quy trình huấn luyện.

**Giao thức B — cùng ngân sách suy luận:**
- Đo latency/throughput trên cùng phần cứng.
- Điều chỉnh batch size và model width trong giới hạn SLA.
- So chất lượng ở cùng latency hoặc compute budget.

Cách này phù hợp quyết định triển khai.

### 17.4. Không cần ép hai mô hình có input tensor cùng kích thước

Waveform và log-mel có cấu trúc khác nhau. Ép cùng số phần tử tensor có thể không có ý nghĩa. Thay vào đó, kiểm soát:
- Cùng audio duration và sample rate.
- Cùng dữ liệu và labels.
- Cùng model-selection protocol.
- Cùng training/serving budget được định nghĩa.
- Đo chi phí thực tế thay vì chỉ suy luận từ shape.

### 17.5. Pretrained models

Nếu một nhánh dùng pretrained raw audio encoder và nhánh kia train từ đầu trên log-mel, kết quả đo cả representation lẫn pretraining data/scale. Có thể:
- So cả hai từ đầu với cùng dữ liệu.
- So cả hai với pretrained checkpoints có quy mô/nguồn tương đương.
- Báo riêng thí nghiệm pretrained và scratch.

Không gọi đó là ablation thuần representation nếu nguồn pretraining khác nhau.

## 18. Metric và phân tích lỗi cho audio

Chọn metric theo task:

| Tác vụ | Metric chính | Metric/analysis bổ sung |
|---|---|---|
| Audio classification | Accuracy, macro-F1 | Per-class recall, confusion matrix |
| Keyword spotting | False accept/reject rate | Detection latency, ROC/DET |
| Speech recognition | WER | CER, insertion/deletion/substitution |
| Speaker verification | EER, minDCF | ROC, performance theo speaker/device |
| Sound event detection | Event-based F1 | Onset/offset error, segment F1 |
| Audio regression | MAE/RMSE | Error theo time segment và source |

### 18.1. Phân tích theo điều kiện

Báo metric theo:
- Microphone/device.
- Recording environment.
- SNR/noise type.
- Distance và orientation.
- Loudness/gain.
- Sample rate gốc.
- Clip duration.
- Speaker/accent/language nếu phù hợp và được phép.
- Class và mức độ hiếm.

Một model có điểm tổng tốt nhưng kém ở microphone mới có thể không phù hợp triển khai.

### 18.2. Robustness tests

Có thể tạo corruption có kiểm soát:
- Additive noise ở nhiều SNR.
- Reverberation.
- Bandwidth limitation.
- Codec compression.
- Clipping hoặc gain change trong phạm vi thực tế.
- Time stretch/pitch shift nếu nhãn không đổi.
- Background sound mixing.

Không dùng biến đổi làm thay đổi nhãn rồi xem đó là robustness test hợp lệ. Ví dụ pitch shift quá mạnh có thể đổi danh tính nhạc cụ hoặc nội dung tiếng nói; time stretch có thể thay đổi nhịp có ý nghĩa.

### 18.3. Latency và streaming

Với hệ thống online, đo:
- Algorithmic look-ahead do STFT window.
- Model inference time.
- Buffering và chunk size.
- End-to-end latency.
- p50/p95/p99 dưới tải thực tế.

Spectral pipeline có thể cần đợi đủ window samples; raw model cũng cần receptive field hoặc chunk context. Không chỉ đo thời gian forward trên một tensor đã chuẩn bị sẵn.

## 19. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Âm thanh phát nhanh/chậm bất thường | Đổi sample-rate metadata mà không resample | Kiểm tra số mẫu và sample rate |
| Spectrogram khác giữa train/inference | STFT/window/center/log config khác | So sánh feature trên cùng waveform |
| Model nhạy microphone | Channel/gain/domain shift | Slice metrics theo device |
| Raw model không hội tụ | Scale, receptive field hoặc dữ liệu chưa đủ | Kiểm tra waveform range, gradient, overfit batch |
| Spectral model bỏ sót transient | Window dài/hop lớn | Thử multi-resolution STFT |
| Nhiều clipping | Recording gain quá cao | Peak/clipping statistics |
| Audio stereo thành mono mất tín hiệu | Hai kênh lệch pha | Nghe và kiểm tra từng channel |
| Accuracy cao bất thường | Recording/session leakage | Split theo recording/speaker/device |
| Latency streaming cao | Centered STFT/look-ahead hoặc chunk quá dài | Đo buffering và causal pipeline |
| Mel features toàn giá trị rất thấp | Sai power/dB scale hoặc reference | Kiểm tra min/max, amin, top_db |
| Feature shape sai | Input channel/batch dimension không nhất quán | Assert shape trước model |
| PAD/silence ảnh hưởng pooling | Không mask valid frames | Truyền lengths/mask vào pooling |

### 19.1. Không đánh đồng sample rate và resampling

Resampling thay đổi số mẫu và nội suy tín hiệu. Đổi metadata chỉ thay cách diễn giải thời gian. Đây là hai thao tác hoàn toàn khác nhau.

### 19.2. Không đánh đồng log-mel với spectrogram bất kỳ

Spectrogram có thể dùng magnitude hoặc power tuyến tính; log-mel còn thêm filterbank mel và log compression. Khi so checkpoint, cần dùng đúng feature extractor đã huấn luyện.

### 19.3. Không chuẩn hóa dựa trên toàn bộ dataset

Nếu mean/std được tính trên train + validation + test, thông tin phân phối test đã tham gia preprocessing. Fit statistics trên train rồi áp dụng cho các split còn lại.

## 20. Bài tập tự kiểm tra

### Bài 1 — Tính số mẫu

Một recording dài 7,5 giây, sample rate 16 kHz, mono.

1. Có bao nhiêu samples?
2. Nếu resample về 8 kHz, số samples lý tưởng còn bao nhiêu?
3. Vì sao không thể chỉ đổi metadata 16 kHz thành 8 kHz?

### Bài 2 — Nyquist và aliasing

Một model cần giữ thành phần tần số đến 7 kHz.

1. Sample rate tối thiểu theo điều kiện Nyquist lý tưởng là bao nhiêu?
2. Nếu dùng 12 kHz, vấn đề gì xảy ra?
3. Khi downsample, vai trò của anti-alias low-pass filter là gì?

### Bài 3 — STFT frames

Một tín hiệu 1 giây ở 16 kHz dùng window 400 samples và hop 160 samples.

1. Window duration là bao nhiêu ms?
2. Hop duration là bao nhiêu ms?
3. Vì sao số frame thực tế còn phụ thuộc center/padding policy?

### Bài 4 — Frequency resolution

Với sample rate 16 kHz và n_fft=512:

1. Khoảng cách frequency bins là bao nhiêu Hz?
2. Nếu tăng n_fft lên 1024, khoảng cách bin thay đổi thế nào?
3. Zero-padding có tương đương quan sát tín hiệu lâu hơn không?

### Bài 5 — Chọn representation

Một hệ thống phát hiện tiếng gõ bất thường rất ngắn trên dây chuyền máy.

1. Vì sao waveform có thể hữu ích?
2. Vì sao log-mel vẫn là baseline đáng thử?
3. Cần kiểm tra window/hop nào để tránh làm mờ transient?

### Bài 6 — So sánh công bằng

Nhóm A dùng raw waveform ở 48 kHz, nhóm B dùng log-mel từ 16 kHz; nhóm A nhận 5 giây audio còn nhóm B nhận 3 giây.

Có thể kết luận representation nào tốt hơn không? Nêu các biến phải chuẩn hóa hoặc công bố.

### Bài 7 — Streaming

Một pipeline offline dùng STFT center=True, nhưng production xử lý chunk streaming.

Vì sao feature có thể khác? Nêu cách thiết kế pipeline để kiểm soát look-ahead và đồng bộ train/inference.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Số mẫu là \(7{,}5\times16.000=120.000\). Ở 8 kHz, duration không đổi nên còn 60.000 mẫu. Resampling phải lọc và tạo chuỗi mẫu mới; đổi metadata sẽ khiến duration được diễn giải sai.

**Bài 2.** Điều kiện lý tưởng cần sample rate lớn hơn 14 kHz. 12 kHz có Nyquist 6 kHz nên không thể giữ thành phần 7 kHz và có nguy cơ aliasing. Anti-alias low-pass loại bỏ thành phần vượt Nyquist mới trước khi giảm sample rate.

**Bài 3.** Window \(400/16.000=25\) ms; hop \(160/16.000=10\) ms. Padding và center policy quyết định có thêm frame ở biên hay không, nên số frame không chỉ là duration chia hop.

**Bài 4.** \(\Delta f=16.000/512=31{,}25\) Hz. Với 1024, khoảng cách bin là 15,625 Hz. Zero-padding tạo lưới tần số dày hơn để nội suy/hiển thị nhưng không bổ sung thời lượng quan sát hoặc độ phân giải vật lý tương đương.

**Bài 5.** Waveform có thể giữ transient và hình dạng xung ngắn. Log-mel cung cấp cấu trúc tần số dễ học và là baseline mạnh. Thử window ngắn hơn và hop đủ nhỏ; đánh giá onset recall và latency, không chỉ clip accuracy.

**Bài 6.** Chưa thể kết luận. Sample rate, duration, băng thông, số mẫu, model, compute, preprocessing và lượng thông tin quan sát đều khác. Cần dùng cùng recording/split, cùng duration và target sample rate nếu phù hợp; hoặc thiết kế thí nghiệm factorial tách sample rate/duration khỏi representation; báo latency, parameters, FLOPs, seeds và tuning budget.

**Bài 7.** Centered STFT có thể dùng samples tương lai quanh tâm frame, trong khi streaming chưa có các samples đó. Dùng causal/center=False policy, quy định buffer/window và timestamp, rồi dùng cùng cấu hình khi tạo train/validation/inference features hoặc đánh giá chênh lệch do chuyển đổi.

## 21. Checklist trước khi chọn waveform hoặc spectral features

- [ ] Đã xác định tác vụ, latency target và đơn vị dự đoán.
- [ ] Sample rate, channel count, duration và audio format được ghi rõ.
- [ ] Resampling thực hiện bằng transform phù hợp, không chỉ đổi metadata.
- [ ] Đã kiểm tra aliasing, clipping, DC offset, silence và amplitude range.
- [ ] Channel-to-mono policy phù hợp với việc có/không cần spatial cues.
- [ ] Waveform crop/pad và valid lengths được xử lý nhất quán.
- [ ] Nếu dùng STFT, đã ghi n_fft, win_length, hop_length, window và center policy.
- [ ] Đã xác định magnitude hay power, mel bands, f_min/f_max và log/dB settings.
- [ ] MFCC/log-mel được chọn theo thí nghiệm và mục tiêu, không theo mặc định.
- [ ] Feature normalization chỉ fit trên train hoặc theo protocol checkpoint.
- [ ] Train, validation, test và production dùng cùng preprocessing.
- [ ] Split theo recording/speaker/device phù hợp mục tiêu tổng quát hóa.
- [ ] Hai representation quan sát cùng audio duration và cùng test units.
- [ ] So sánh có cùng hoặc ngân sách tuning/compute được công bố.
- [ ] Đã báo task metrics, per-class metrics và robustness theo điều kiện.
- [ ] Đã đo end-to-end latency, throughput và peak memory trên phần cứng triển khai.
- [ ] Streaming benchmark tính cả buffering, look-ahead và chunking.
- [ ] Checkpoint và feature-extractor config được version hóa cùng model.

## Kết luận

Waveform biểu diễn âm thanh bằng chuỗi mẫu biên độ theo thời gian và giữ tín hiệu ở dạng gần với dữ liệu thu nhận nhất. Mô hình raw-audio phải tự học các bộ lọc và cấu trúc âm học, có thể linh hoạt nhưng thường đòi hỏi receptive field, dữ liệu và compute phù hợp. Đặc trưng phổ như spectrogram, log-mel và MFCC biến đổi waveform thành biểu diễn thời gian–tần số, cung cấp inductive bias hữu ích và thường giảm độ dài đầu vào, nhưng có thể làm mất pha hoặc chi tiết theo cách phụ thuộc window, hop, filterbank và compression.

So sánh đúng cần kiểm soát sample rate, thời lượng quan sát, channel policy, normalization, split theo recording/speaker/device và ngân sách huấn luyện. Với hệ thống streaming, cần đo cả buffering và look-ahead của STFT cùng latency của model. Không có biểu diễn thắng tuyệt đối: lựa chọn cuối phải dựa trên chất lượng downstream, robustness, chi phí end-to-end và đặc tính tín hiệu mà tác vụ cần giữ.
