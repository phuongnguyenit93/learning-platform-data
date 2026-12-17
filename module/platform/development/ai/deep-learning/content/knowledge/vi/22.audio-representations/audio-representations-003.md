# Spectrogram, mel spectrogram, log-mel và MFCC

> **Học phần:** **AI_DEEP_LEARNING** — chương **Biểu diễn âm thanh**. Mạng nơ-ron xử lý âm thanh thường cần chuyển waveform thành biểu diễn thời gian–tần số để quan sát cách năng lượng thay đổi theo thời gian. Spectrogram biểu diễn năng lượng theo từng frame và tần số; mel spectrogram gộp phổ theo thang mel gần với cảm nhận cao độ của con người; log-mel nén dải động; MFCC tiếp tục biến đổi log-mel bằng DCT để tạo các hệ số gọn hơn. Bài học đi từ STFT đến các đặc trưng này, so sánh tradeoff và hướng dẫn tạo chúng bằng Python/PyTorch.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao waveform thường được chuyển thành biểu diễn thời gian–tần số trước khi đưa vào mô hình.
2. Mô tả Short-Time Fourier Transform (STFT), cửa sổ phân tích, frame length, hop length và FFT size.
3. Phân biệt magnitude spectrogram, power spectrogram và cách biểu diễn dB.
4. Giải thích thang mel và cách mel filterbank gộp các bin tần số.
5. Phân biệt mel spectrogram với log-mel spectrogram.
6. Trình bày quy trình tính MFCC từ phổ, mel filterbank, log và Discrete Cosine Transform (DCT).
7. So sánh độ phân giải thời gian–tần số và ảnh hưởng của tham số STFT.
8. Chọn log-mel hoặc MFCC theo tác vụ, kiến trúc và yêu cầu triển khai.
9. Tạo spectrogram, log-mel và MFCC bằng librosa hoặc torchaudio.
10. Tránh lỗi sample rate, normalization, padding, leakage và khác biệt cấu hình giữa train với inference.

## 2. Từ waveform đến biểu diễn thời gian–tần số

### 2.1. Waveform là tín hiệu theo thời gian

Âm thanh số thường được biểu diễn thành dãy mẫu:

\[
x[n],\quad n=0,1,\ldots,L-1.
\]

Mỗi mẫu là biên độ tại một thời điểm rời rạc. Nếu sample rate là \(f_s\) mẫu/giây, thời điểm của mẫu \(n\) là:

\[
t_n=\frac{n}{f_s}.
\]

Ví dụ, với sample rate 16.000 Hz, một giây âm thanh có 16.000 mẫu. Waveform giữ thông tin biên độ theo thời gian, nhưng không trực tiếp cho biết thành phần tần số nào xuất hiện tại mỗi thời điểm.

### 2.2. Vì sao cần biểu diễn thời gian–tần số?

Âm thanh thường chứa nhiều thành phần tần số cùng thay đổi theo thời gian:

- lời nói có formant, phụ âm, nguyên âm và khoảng lặng;
- nhạc cụ tạo các họa âm và biến đổi cao độ;
- tiếng máy có thể có tần số nền, harmonic và transient;
- môi trường có tiếng nền liên tục cùng sự kiện ngắn.

Fourier transform toàn cục cho biết thành phần tần số tổng thể nhưng làm mất vị trí thời gian của chúng. STFT giải quyết điều này bằng cách phân tích các đoạn waveform ngắn liên tiếp, tạo ra một phổ cho mỗi frame.

### 2.3. Kiểm tra tín hiệu trước khi trích xuất đặc trưng

Trước khi tính spectrogram, cần xác định:

- sample rate thật của file;
- số kênh: mono hay stereo;
- độ dài và đơn vị biên độ;
- clipping, silence và dữ liệu lỗi;
- có cần resample hay downmix hay không.

Nếu model được thiết kế cho 16 kHz nhưng file là 48 kHz, không được chỉ thay metadata sample rate. Phải resample waveform để số mẫu/giây thực sự thay đổi. Gán sai sample rate làm tần số và thời lượng suy ra bị sai.

Với stereo, có thể giữ hai kênh, xử lý từng kênh hoặc downmix thành mono. Downmix đơn giản bằng trung bình hai kênh có thể gây triệt tiêu nếu hai kênh lệch pha; cần kiểm tra dữ liệu và mục tiêu trước khi chọn.

## 3. Short-Time Fourier Transform (STFT)

### 3.1. Ý tưởng chia frame

STFT chia waveform thành các frame ngắn, thường chồng lắp nhau. Mỗi frame được nhân với một cửa sổ (window) để giảm gián đoạn ở biên, sau đó thực hiện Fourier transform.

Công thức rời rạc có thể viết:

\[
X(m,k)=
\sum_{n=0}^{N-1}
x[n+mH]\,w[n]\,
e^{-j2\pi kn/N}.
\]

Trong đó:

- \(m\): chỉ số frame;
- \(k\): chỉ số frequency bin;
- \(N\): FFT size;
- \(H\): hop length, tức khoảng dịch giữa hai frame;
- \(w[n]\): hàm cửa sổ;
- \(x[n+mH]\): đoạn waveform được lấy tại frame m.

STFT cho kết quả phức:

\[
X(m,k)=\operatorname{Re}(X(m,k))
+j\operatorname{Im}(X(m,k)).
\]

Do đó, mỗi bin có cả biên độ và pha. Spectrogram thường dùng magnitude hoặc power, tức đã loại bỏ pha trong biểu diễn đầu vào thông dụng.

### 3.2. Window length và FFT size

Cần phân biệt:

- **win_length:** số mẫu thực sự được nhân với cửa sổ trong mỗi frame;
- **n_fft:** kích thước FFT dùng để tính phổ;
- **hop_length:** khoảng dịch frame giữa hai lần phân tích.

Trong nhiều cấu hình, win_length bằng n_fft. Nếu win_length nhỏ hơn n_fft, cửa sổ được đệm để phù hợp FFT size; việc này làm dày lưới tần số được lấy mẫu nhưng không tạo thêm thông tin tần số thực vượt quá độ phân giải do thời lượng cửa sổ quyết định.

Ví dụ với sample rate 16 kHz:

- win_length = 400 mẫu tương ứng 25 ms;
- hop_length = 160 mẫu tương ứng 10 ms;
- n_fft = 400 tạo khoảng cách bin là 16.000/400 = 40 Hz;
- phổ một phía có 400/2 + 1 = 201 bin, từ 0 đến Nyquist 8 kHz.

Đây là cấu hình minh họa phổ biến cho phân tích tiếng nói, không phải bộ tham số tối ưu cho mọi âm thanh.

### 3.3. Cửa sổ Hann

Nếu cắt frame đột ngột, tín hiệu ở hai đầu frame có thể tạo spectral leakage. Cửa sổ làm giảm biên độ gần rìa frame trước khi FFT.

Cửa sổ Hann là lựa chọn thông dụng:

\[
w[n]=\frac{1}{2}
\left(1-\cos\frac{2\pi n}{N-1}\right),
\quad 0\le n<N.
\]

Các loại window khác như Hamming, Blackman hoặc Kaiser có tradeoff khác nhau về main-lobe width và side-lobe attenuation. Cần dùng nhất quán giữa huấn luyện và inference.

### 3.4. Hop length và overlap

Nếu frame có 400 mẫu và hop là 160 mẫu, hai frame liên tiếp chồng lắp 240 mẫu, tức 60% frame trước. Overlap giúp theo dõi sự kiện liên tục và giảm nguy cơ transient rơi đúng vào vùng biên.

Hop nhỏ:
- nhiều frame hơn;
- temporal sampling dày hơn;
- tăng memory và compute.

Hop lớn:
- ít frame hơn;
- giảm chi phí;
- có thể bỏ lỡ biến đổi nhanh.

### 3.5. Centering và padding ở biên

Một số thư viện đặt frame sao cho tâm frame trùng timestamp mốc (center=True), bằng cách padding waveform ở hai đầu. Cấu hình khác bắt đầu frame tại mẫu đầu tiên (center=False).

Hai cách tạo số frame và cách căn timestamp khác nhau. Khi dùng đặc trưng trong streaming real-time, centering có thể cần nhìn trước một phần waveform để tạo frame tại thời điểm hiện tại. Vì vậy phải phân biệt offline analysis với causal/streaming feature extraction.

### 3.6. Độ phân giải thời gian và tần số

Cửa sổ dài:
- bao phủ thời gian lâu hơn;
- phân biệt các tần số gần nhau tốt hơn;
- làm mờ thời điểm chính xác của transient.

Cửa sổ ngắn:
- định vị sự kiện theo thời gian tốt hơn;
- khó phân biệt các tần số sát nhau hơn.

Đây là tradeoff thời gian–tần số. Tăng n_fft nhưng giữ nguyên win_length không tương đương tăng thời lượng quan sát; zero-padding chỉ nội suy phổ trên lưới tần số dày hơn, không tự tạo độ phân giải vật lý mới.

## 4. Spectrogram

### 4.1. Magnitude spectrogram

Từ STFT phức, magnitude spectrogram được tính:

\[
S_{\mathrm{mag}}(m,k)=|X(m,k)|
=\sqrt{\operatorname{Re}(X)^2+\operatorname{Im}(X)^2}.
\]

Nó cho biết độ lớn của thành phần tần số tại từng frame. Magnitude không giữ pha của STFT.

### 4.2. Power spectrogram

Power spectrogram thường là bình phương magnitude:

\[
S_{\mathrm{pow}}(m,k)=|X(m,k)|^2.
\]

Power nhấn mạnh các thành phần có biên độ lớn. Một số pipeline dùng power=1 (magnitude), số khác dùng power=2 (power); hai lựa chọn tạo phân bố năng lượng khác nhau và không nên trộn cấu hình.

### 4.3. Spectrogram là ma trận

Với \(T\) frame và \(F\) frequency bins, spectrogram thường có dạng:

\[
S\in\mathbb R_{\ge 0}^{T\times F}
\]

hoặc \(F\times T\), tùy thư viện. Trục thời gian và trục tần số có thể bị đảo giữa các API; luôn kiểm tra shape và quy ước trước khi đưa vào model.

### 4.4. Biểu diễn dB

Dải năng lượng của âm thanh có thể rất rộng. Dùng thang log giúp nén dynamic range.

Với power ratio:

\[
S_{\mathrm{dB}}=
10\log_{10}\left(\frac{S_{\mathrm{pow}}}{S_{\mathrm{ref}}}\right).
\]

Với amplitude ratio:

\[
S_{\mathrm{dB}}=
20\log_{10}\left(\frac{S_{\mathrm{mag}}}{S_{\mathrm{ref}}}\right).
\]

Hệ số 10 dùng cho power, hệ số 20 dùng cho amplitude. Không được dùng lẫn hai công thức mà không đổi định nghĩa.

Trong thực hành, thường thêm epsilon hoặc clamp để tránh log(0). Một phép chuyển dB có thể tham chiếu theo giá trị cố định, peak của clip hoặc reference calibration. Nếu lấy peak riêng từng clip, mức tương đối trong clip được giữ nhưng khác biệt loudness tuyệt đối giữa các clip có thể bị loại bỏ.

## 5. Mel scale và mel spectrogram

### 5.1. Vì sao dùng thang mel?

Tai người không cảm nhận khoảng cách tần số tuyến tính giống nhau trên toàn dải. Sự khác biệt giữa các tần số thấp thường được cảm nhận rõ hơn so với cùng độ chênh tuyệt đối ở vùng tần số cao.

Mel scale phân bố các vùng phân tích theo thang gần với cảm nhận cao độ. Một công thức HTK thường dùng là:

\[
m=2595\log_{10}\left(1+\frac{f}{700}\right),
\]

trong đó \(f\) tính bằng Hz và \(m\) là mel.

Có nhiều quy ước mel, ví dụ HTK và Slaney. Chúng khác nhau ở công thức/chuẩn hóa; phải ghi rõ thư viện và cấu hình nếu muốn tái lập đặc trưng.

### 5.2. Mel filterbank

Mel filterbank gồm nhiều bộ lọc tam giác chồng lắp. Các tâm bộ lọc được đặt đều theo mel scale rồi ánh xạ trở lại tần số Hz.

Mỗi bộ lọc gom năng lượng từ một vùng frequency bins:

\[
E(m,r)=\sum_k H(r,k)\,S_{\mathrm{pow}}(m,k),
\]

trong đó:
- \(m\): frame;
- \(r\): chỉ số mel filter;
- \(k\): frequency bin;
- \(H(r,k)\): trọng số của filterbank.

Với \(M\) bộ lọc mel, mel spectrogram có dạng:

\[
E\in\mathbb R_{\ge0}^{T\times M}.
\]

Thường \(M\) nhỏ hơn số FFT bins. Ví dụ 80 mel filters có thể gộp phổ 201 bins thành 80 năng lượng theo mel cho mỗi frame.

### 5.3. f_min và f_max

Mel filterbank chỉ bao phủ dải tần đã chọn:
- f_min: tần số thấp nhất;
- f_max: tần số cao nhất, thường không vượt Nyquist \(f_s/2\).

Chọn f_max thấp hơn Nyquist có thể tập trung vào dải hữu ích của tác vụ, nhưng sẽ loại bỏ thông tin ở dải cao. Chọn f_min quá cao có thể bỏ mất thành phần trầm hoặc thông tin hữu ích ở vùng thấp.

Với sample rate 16 kHz, Nyquist là 8 kHz. Cấu hình f_max=8.000 Hz là hợp lệ về mặt giới hạn lý thuyết, nhưng có thể chọn thấp hơn theo domain và đặc điểm thiết bị thu.

### 5.4. Mel spectrogram có phải log-mel không?

Không. Cần phân biệt:

- **Mel spectrogram:** năng lượng phổ sau mel filterbank, thường là số không âm ở thang tuyến tính.
- **Log-mel spectrogram:** log hoặc dB của mel energies.

Mel filterbank thay đổi cách gom tần số; phép log là bước nén dynamic range tiếp theo. Hai phép biến đổi giải quyết hai vấn đề khác nhau.

## 6. Log-mel spectrogram

### 6.1. Log compression

Sau mel filterbank, log-mel được tính:

\[
L(m,r)=\log(E(m,r)+\epsilon),
\]

với \(\epsilon>0\) nhỏ để tránh log(0). Một cách khác là chuyển mel power sang dB:

\[
L_{\mathrm{dB}}(m,r)
=10\log_{10}\left(\frac{E(m,r)}{E_{\mathrm{ref}}}\right).
\]

Log compression:
- nén dải năng lượng lớn;
- làm chênh lệch tương đối giữa năng lượng nhỏ dễ biểu diễn hơn;
- thường tạo phân bố phù hợp hơn cho mô hình học;
- biến phép nhân biên độ/năng lượng thành phép cộng trong miền log ở điều kiện tương ứng.

Không có một epsilon hoặc reference tối ưu chung. Cần cố định quy tắc trong pipeline.

### 6.2. Chuẩn hóa log-mel

Sau log, có thể chuẩn hóa từng mel bin:

\[
\hat L(m,r)=\frac{L(m,r)-\mu_r}{\sigma_r+\epsilon}.
\]

Trong đó \(\mu_r,\sigma_r\) được ước lượng từ tập train theo quy trình đã chọn. Không fit mean/std trên test nếu mục tiêu là đánh giá độc lập. Có thể chuẩn hóa toàn cục, theo mel bin hoặc theo từng clip; mỗi cách giữ/mất thông tin loudness khác nhau.

Chuẩn hóa theo từng clip có thể hữu ích khi loudness không phải tín hiệu quan trọng, nhưng có thể xóa đặc trưng âm lượng có ích. Chuẩn hóa bằng thống kê train giữ so sánh tương đối giữa clip tốt hơn nếu dữ liệu và thiết bị ổn định.

### 6.3. Vì sao log-mel phổ biến trong deep learning?

Log-mel giữ cấu trúc thời gian và một biểu diễn tần số gần cảm nhận, trong khi có số chiều vừa phải. Mỗi frame có thể là một vector 40, 64, 80 hoặc 128 mel bins; chuỗi vector này phù hợp với CNN, RNN, Transformer và các audio encoder.

Nhiều mô hình âm thanh hiện đại nhận log-mel làm input vì:
- dễ tạo batch;
- kích thước tương đối gọn;
- giữ biến đổi theo thời gian;
- không cần học trực tiếp từ waveform thô ở tầng đầu.

Tuy nhiên, log-mel đã loại bỏ pha và gộp tần số theo filterbank. Với tác vụ nhạy pha hoặc tái tạo waveform, biểu diễn này có thể không đủ.

## 7. MFCC (Mel-Frequency Cepstral Coefficients)

### 7.1. Quy trình tính MFCC

MFCC được tính từ phổ thông qua chuỗi bước:

~~~text
Waveform
   |
   v
Framing + window
   |
   v
STFT
   |
   v
Magnitude hoặc power spectrum
   |
   v
Mel filterbank
   |
   v
Log mel energies
   |
   v
DCT
   |
   v
MFCC coefficients
~~~

Cụ thể:

1. Chia waveform thành frame và áp dụng window.
2. Tính STFT.
3. Lấy magnitude hoặc power spectrum theo cấu hình.
4. Áp dụng mel filterbank.
5. Lấy log của mel energies.
6. Áp dụng Discrete Cosine Transform (DCT), thường là DCT-II.
7. Giữ một số hệ số đầu làm MFCC.

### 7.2. DCT trên log-mel energies

Với \(M\) mel channels, DCT-II tạo hệ số:

\[
c_q(m)=
\sum_{r=0}^{M-1}
L(m,r)
\cos\left[
\frac{\pi q}{M}\left(r+\frac12\right)
\right],
\]

bỏ qua hệ số chuẩn hóa phụ thuộc convention. Một số thư viện dùng norm="ortho" để chuẩn hóa trực giao.

Chỉ giữ \(Q\) hệ số đầu, thường Q nhỏ hơn M. MFCC vì thế có ít chiều hơn log-mel, đồng thời biến đổi trục mel thành các hệ số cepstral.

### 7.3. Ý nghĩa trực giác

DCT tập trung phần lớn biến thiên trơn theo trục mel vào các hệ số đầu. Các hệ số cao hơn thường mô tả biến thiên nhanh hơn giữa các mel channels.

Trong nhận dạng tiếng nói truyền thống, MFCC thường dùng một số hệ số đầu để mô tả envelope phổ và giảm chiều. Nhưng việc cắt hệ số cao làm mất một phần chi tiết phổ; với deep learning, log-mel thường được giữ trực tiếp để model tự học phép kết hợp phù hợp.

### 7.4. C0 và log energy

Hệ số \(c_0\) phản ánh thành phần trung bình theo mel của log energies theo quy ước DCT, thường liên quan tổng năng lượng nhưng không luôn bằng log waveform energy. Một số pipeline:
- giữ c0;
- bỏ c0 và dùng log energy riêng;
- thay c0 bằng log frame energy.

Phải ghi rõ lựa chọn vì các implementation và recipe speech recognition có thể khác nhau.

### 7.5. Delta và delta-delta

MFCC tĩnh mô tả đặc trưng của từng frame. Có thể thêm:
- delta: đạo hàm theo thời gian xấp xỉ của MFCC;
- delta-delta: đạo hàm bậc hai.

Một công thức delta thường gặp:

\[
\Delta c_t=
\frac{\sum_{n=1}^{N}n(c_{t+n}-c_{t-n})}
{2\sum_{n=1}^{N}n^2}.
\]

Ghép MFCC, delta và delta-delta tạo vector có nhiều chiều hơn, bổ sung thông tin biến thiên động. Cách tính ở biên chuỗi phụ thuộc padding/replication; cần nhất quán khi train và inference.

### 7.6. MFCC có phải lúc nào cũng tốt hơn log-mel?

Không. MFCC nén chiều bằng DCT và thường hữu ích trong pipeline speech truyền thống hoặc khi cần feature gọn. Log-mel giữ nhiều chi tiết cục bộ hơn theo mel channels, thường thuận lợi cho CNN/audio Transformer học đặc trưng.

Lựa chọn phải dựa trên:
- tác vụ;
- lượng dữ liệu;
- kiến trúc;
- yêu cầu latency/memory;
- khả năng tái lập feature;
- kết quả validation.

## 8. So sánh spectrogram, mel, log-mel và MFCC

| Biểu diễn | Các bước chính | Trục tần số | Log compression | Đặc điểm |
| --- | --- | --- | --- | --- |
| Magnitude spectrogram | STFT rồi lấy \(|X|\) | FFT bins tuyến tính | Không bắt buộc | Giữ chi tiết phổ, không có pha |
| Power spectrogram | STFT rồi lấy \(|X|^2\) | FFT bins tuyến tính | Không bắt buộc | Biểu diễn năng lượng theo bin |
| Mel spectrogram | Power spectrum + mel filterbank | Mel channels | Chưa bắt buộc | Gộp tần số theo mel |
| Log-mel | Mel energies + log/dB | Mel channels | Có | Nén dynamic range, phổ biến cho deep learning |
| MFCC | Log-mel + DCT + chọn hệ số | Cepstral coefficients | Có ở bước trước DCT | Gọn hơn, giảm chi tiết cục bộ mel |

Một pipeline có thể dùng magnitude thay power trước mel filterbank, hoặc chọn các quy ước mel/DCT khác. Tên feature một mình chưa đủ để tái lập; cần lưu toàn bộ tham số.

## 9. Ví dụ cấu hình và tradeoff

### 9.1. Cấu hình tiếng nói minh họa ở 16 kHz

| Tham số | Giá trị ví dụ | Ý nghĩa |
| --- | ---: | --- |
| Sample rate | 16.000 Hz | Tín hiệu có Nyquist 8 kHz |
| n_fft | 400 | 25 ms nếu tương ứng 400 mẫu |
| win_length | 400 | Frame window 25 ms |
| hop_length | 160 | Bước frame 10 ms |
| Window | Hann | Giảm spectral leakage |
| Số FFT bins một phía | 201 | Từ 0 đến 8 kHz |
| Số mel filters | 80 | Nén trục tần số thành 80 channels |
| f_min | 0 Hz | Biên dưới mel bank |
| f_max | 8.000 Hz | Biên trên theo Nyquist |
| Power | 2 | Dùng power spectrogram |
| Log | ln(E + epsilon) hoặc dB | Nén dynamic range |

### 9.2. Khi tăng n_fft

Nếu tăng n_fft và tăng win_length tương ứng:
- frame dài hơn;
- độ phân giải tần số tốt hơn;
- định vị transient kém chính xác hơn;
- có thể hữu ích với âm thanh có harmonic gần nhau.

Nếu chỉ tăng n_fft mà giữ win_length, zero-padding làm lưới bin dày hơn nhưng không tự tăng khả năng phân biệt hai tần số gần nhau.

### 9.3. Khi tăng số mel filters

Tăng n_mels:
- giữ nhiều vùng phổ chi tiết hơn;
- tăng feature dimension và compute;
- có thể tăng memory của model;
- không đảm bảo accuracy tăng.

Giảm n_mels:
- feature gọn hơn;
- có thể giảm chi tiết phổ;
- có thể phù hợp tác vụ cần hiệu quả triển khai.

### 9.4. Khi thay đổi hop length

Giảm hop:
- tăng số frame;
- mô tả chuyển động theo thời gian dày hơn;
- tăng chi phí model.

Tăng hop:
- giảm số frame;
- giảm latency/compute ở một số pipeline;
- có thể bỏ lỡ transient hoặc sự kiện ngắn.

### 9.5. Khi thay đổi f_max

f_max cần phù hợp sample rate và thông tin hữu ích của domain. Nếu resample từ 48 kHz xuống 16 kHz, dải tần trên 8 kHz không còn trong tín hiệu sau resampling. Không thể đặt f_max vượt Nyquist và kỳ vọng thu lại thông tin đã bị loại.

## 10. Thực hành với librosa

Ví dụ sau tính STFT, power spectrogram, mel spectrogram, log-mel và MFCC cho một waveform mono.

~~~python
import numpy as np
import librosa


sample_rate = 16_000
n_fft = 400
win_length = 400
hop_length = 160
n_mels = 80

# waveform là mảng float mono, đã được resample về sample_rate.
# y, actual_sr = librosa.load(path, sr=sample_rate, mono=True)

stft = librosa.stft(
    waveform,
    n_fft=n_fft,
    win_length=win_length,
    hop_length=hop_length,
    window="hann",
    center=True,
)

magnitude = np.abs(stft)
power = magnitude ** 2

mel_power = librosa.feature.melspectrogram(
    S=power,
    sr=sample_rate,
    n_fft=n_fft,
    n_mels=n_mels,
    fmin=0.0,
    fmax=sample_rate / 2,
    htk=False,
    norm="slaney",
)

# Tham chiếu theo peak của clip; top_db giới hạn dải động hiển thị.
log_mel_db = librosa.power_to_db(
    mel_power,
    ref=np.max,
    top_db=80.0,
)

mfcc = librosa.feature.mfcc(
    S=log_mel_db,
    n_mfcc=40,
    dct_type=2,
    norm="ortho",
)

print("STFT:", stft.shape)
print("Magnitude:", magnitude.shape)
print("Power:", power.shape)
print("Mel:", mel_power.shape)
print("Log-mel:", log_mel_db.shape)
print("MFCC:", mfcc.shape)
~~~

Ở ví dụ này:
- spectrogram và mel feature có trục đầu là frequency/mel channel, trục sau là time;
- log-mel dùng dB tham chiếu theo peak từng clip;
- MFCC được tính từ log-mel dB đã tạo;
- cấu hình mel dùng Slaney normalization và không dùng HTK mel scale.

Nếu cần so sánh loudness tuyệt đối giữa clip, không nên mặc định tham chiếu peak riêng từng clip. Chọn reference và normalization theo mục tiêu. API của librosa có thể thay đổi theo phiên bản; lưu version thư viện và cấu hình.

## 11. Thực hành với torchaudio và PyTorch

### 11.1. Mel spectrogram và log-mel theo batch

Ví dụ input waveform có shape [B, num_samples]:

~~~python
import torch
import torchaudio


sample_rate = 16_000

mel_transform = torchaudio.transforms.MelSpectrogram(
    sample_rate=sample_rate,
    n_fft=400,
    win_length=400,
    hop_length=160,
    f_min=0.0,
    f_max=8_000.0,
    n_mels=80,
    power=2.0,
    norm="slaney",
    mel_scale="slaney",
    center=True,
)

# waveforms: [B, num_samples], float tensor, mono, 16 kHz.
mel_power = mel_transform(waveforms)  # [B, 80, frames]

epsilon = 1e-6
log_mel = torch.log(mel_power.clamp_min(epsilon))

print(mel_power.shape)
print(log_mel.shape)
~~~

Log ở đây là natural logarithm. Nếu muốn dB, có thể dùng AmplitudeToDB với stype="power" hoặc tự tính 10 log10 theo reference power đã xác định. Không so sánh trực tiếp giá trị log tự nhiên với dB nếu chưa quy đổi.

### 11.2. MFCC với torchaudio

~~~python
mfcc_transform = torchaudio.transforms.MFCC(
    sample_rate=sample_rate,
    n_mfcc=40,
    dct_type=2,
    norm="ortho",
    log_mels=True,
    melkwargs={
        "n_fft": 400,
        "win_length": 400,
        "hop_length": 160,
        "f_min": 0.0,
        "f_max": 8_000.0,
        "n_mels": 80,
        "power": 2.0,
        "norm": "slaney",
        "mel_scale": "slaney",
    },
)

mfcc = mfcc_transform(waveforms)
print(mfcc.shape)  # [B, 40, frames]
~~~

Thiết lập log_mels=True yêu cầu MFCC dùng log mel energies. Nếu để mặc định khác, torchaudio có thể dùng dB-scaled mel spectrogram; phải đọc rõ cấu hình để không vô tình so hai pipeline khác nhau.

### 11.3. Đưa đặc trưng vào model

Mel/MFCC thường có shape [B, F, T] trong torchaudio, trong đó F là mel/MFCC channels và T là frame count. Cách dùng phụ thuộc model:

- CNN 2D có thể nhận [B, 1, F, T].
- RNN thường cần [B, T, F] nếu batch_first=True.
- Transformer thường dùng [B, T, F] trước projection vào model dimension.

Ví dụ chuyển layout cho RNN:

~~~python
# log_mel: [B, n_mels, frames]
features = log_mel.transpose(1, 2)  # [B, frames, n_mels]
~~~

Không được giả định mọi thư viện trả cùng thứ tự trục. Hãy kiểm tra shape và xác định rõ trục time/feature trong Dataset và collator.

### 11.4. Padding và độ dài frame

Clip âm thanh có thời lượng khác nhau tạo số frame khác nhau. Khi batch:
- pad theo trục thời gian;
- lưu frame lengths;
- dùng mask trong attention;
- dùng packed sequence nếu RNN hỗ trợ;
- bỏ qua frame pad trong loss và metric.

Nếu model dùng pooling theo thời gian, padding phải được mask để không làm thay đổi trung bình/max. Đối với CNN 2D, cần đảm bảo padding vùng thời gian không gây tác động ngoài ý muốn qua convolution/pooling.

## 12. Chuẩn hóa và tiền xử lý waveform

### 12.1. Resampling

Resampling thay đổi sample rate bằng nội suy/lọc thích hợp. Khi chuyển 48 kHz sang 16 kHz, cần low-pass filter để tránh aliasing trước khi giảm sample rate.

Không chỉ sửa metadata. Nếu waveform có 48.000 mẫu/giây nhưng khai báo là 16.000, thời lượng và tần số được hiểu sai gấp ba lần.

### 12.2. Downmix và channel policy

Nếu tác vụ không cần spatial information, có thể downmix stereo thành mono. Nhưng với định vị nguồn âm, beamforming hoặc stereo scene analysis, giữ kênh là quan trọng. Ghi rõ:
- số kênh đầu vào;
- thứ tự kênh;
- phương pháp downmix;
- xử lý kênh lỗi hoặc thiếu.

### 12.3. Amplitude normalization

Có thể chuẩn hóa peak hoặc RMS, nhưng cần cân nhắc âm lượng có phải tín hiệu tác vụ hay không. Chuẩn hóa peak từng clip có thể làm một tiếng nói nhỏ và một tiếng nói lớn có cùng peak, xóa thông tin loudness. Không áp dụng normalization mù quáng nếu tác vụ cần phát hiện mức âm lượng.

### 12.4. Pre-emphasis

Một số pipeline MFCC truyền thống dùng pre-emphasis:

\[
y[n]=x[n]-\alpha x[n-1],
\]

với \(\alpha\) thường gần 0,95–0,98 trong một số recipe speech. Nó tăng tương đối năng lượng tần số cao. Nhiều pipeline deep learning hiện đại không cần bước này nếu đã dùng log-mel với cấu hình phù hợp; chỉ thêm khi có lý do và đánh giá thực nghiệm.

### 12.5. Silence trimming và voice activity detection

Loại bỏ silence có thể giảm compute nhưng cũng có thể xóa khoảng lặng mang thông tin, ví dụ thời lượng dừng trong hội thoại hoặc nhịp trong âm nhạc. Nếu dùng VAD hoặc silence trimming, phải áp dụng cùng quy tắc ở train và inference, đồng thời giữ alignment nhãn thời gian nếu tác vụ cần timestamp.

## 13. Augmentation trên waveform và spectrogram

### 13.1. Waveform augmentation

Một số biến đổi:
- thêm noise ở SNR đã kiểm soát;
- time shift;
- gain perturbation;
- speed perturbation hoặc resampling có kiểm soát;
- reverberation/room impulse response;
- band-pass hoặc equalization nhẹ.

Augmentation phải phản ánh biến thiên có thể gặp trong triển khai. Nếu thay đổi tốc độ quá mạnh, pitch hoặc đặc tính ngôn ngữ có thể bị biến dạng ngoài phân phối.

### 13.2. SpecAugment

SpecAugment áp dụng trên spectrogram/log-mel:
- **time masking:** che một đoạn frame liên tiếp;
- **frequency masking:** che một dải mel bins;
- có thể thêm time warping trong một số recipe.

Masking giúp model bớt phụ thuộc một vùng thời gian/tần số cụ thể. Mức mask cần phù hợp độ dài clip và tác vụ; mask quá rộng có thể xóa mất tín hiệu cần dự đoán.

### 13.3. Thứ tự augmentation

Waveform augmentation thường được thực hiện trước feature extraction; SpecAugment thực hiện sau khi có spectrogram/log-mel. Không nên áp dụng mọi augmentation đồng thời ngay từ đầu. Dùng ablation để xác định từng augmentation có giúp validation/test theo protocol hay không.

## 14. Chọn biểu diễn theo tác vụ

| Tác vụ | Biểu diễn nên cân nhắc | Lý do và lưu ý |
| --- | --- | --- |
| Phân loại âm thanh môi trường | Log-mel | Giữ cấu trúc thời gian–tần số, hợp CNN/audio Transformer |
| Keyword spotting | Log-mel hoặc MFCC | MFCC gọn; log-mel giữ chi tiết phổ hơn |
| Nhận dạng tiếng nói | Log-mel hoặc feature recipe của checkpoint | Cần đúng sample rate, frame config và normalization |
| Speaker recognition | Log-mel hoặc MFCC tùy hệ thống | Kiểm tra channel, loudness và speaker split |
| Phân tích nhạc | Spectrogram/log-mel | Có thể cần dải tần và độ phân giải phù hợp harmonic/transient |
| Mô hình truyền thống với dữ liệu nhỏ | MFCC + classifier | Feature gọn, baseline dễ huấn luyện |
| Tái tạo waveform/phase-sensitive task | STFT complex hoặc waveform | Magnitude/log-mel/MFCC đã loại pha hoặc nén thông tin |

### 14.1. Khi chọn spectrogram tuyến tính

Cân nhắc khi:
- cần giữ chi tiết phổ theo Hz;
- tác vụ phụ thuộc cấu trúc tần số cụ thể;
- muốn model tự học phép gom tần số;
- có đủ compute và dữ liệu.

### 14.2. Khi chọn log-mel

Cân nhắc khi:
- tác vụ phân loại/nhận dạng âm thanh phổ biến;
- muốn biểu diễn gọn, gần cảm nhận;
- dùng CNN hoặc Transformer nhận feature map;
- cần baseline mạnh và dễ tái lập.

### 14.3. Khi chọn MFCC

Cân nhắc khi:
- cần feature gọn;
- dùng pipeline speech truyền thống;
- dataset nhỏ và classifier nhẹ;
- muốn so sánh với baseline cổ điển.

Không nên mặc định MFCC là bản “tốt hơn” của log-mel. DCT giảm chiều nhưng có thể loại bỏ chi tiết mà mạng sâu có thể khai thác.

## 15. Đánh giá và thiết kế thí nghiệm

### 15.1. Giữ cố định pipeline khi so sánh

Khi so sánh spectrogram, log-mel và MFCC, cần kiểm soát:
- cùng audio files và split;
- cùng sample rate và channel policy;
- cùng frame/hop/window;
- cùng thời lượng cắt;
- cùng train/validation/test protocol;
- cùng model capacity hoặc ngân sách tuning;
- cùng augmentation và optimizer;
- cùng seed hoặc nhiều seed.

Nếu thay cả representation, model architecture và training budget cùng lúc, khó quy kết cải thiện cho feature nào.

### 15.2. Metric theo tác vụ

- Classification: accuracy, macro-F1, per-class recall, AUROC khi phù hợp.
- Keyword spotting: false accept/false reject hoặc ROC theo operating point.
- Speech recognition: WER/CER với normalization transcript được công bố.
- Speaker recognition: EER/minDCF theo protocol.
- Event detection: event-based hoặc segment-based precision/recall/F1.

Chọn metric theo cách hệ thống được sử dụng. Một model có accuracy cao nhưng false alarm nhiều có thể không phù hợp thiết bị cảnh báo.

### 15.3. Runtime và feature extraction cost

Ngoài model inference, cần đo:
- thời gian resampling;
- thời gian STFT/mel/MFCC;
- latency p50/p95;
- throughput theo số clip/giây;
- peak memory;
- độ trễ do buffering trong streaming.

Một representation có model nhỏ hơn nhưng feature extraction chậm hơn vẫn có thể làm tổng latency lớn. Đo toàn pipeline trên thiết bị đích.

### 15.4. Split theo người nói, phiên và thiết bị

Nếu nhiều clip từ cùng speaker, recording session hoặc thiết bị nằm ở train và test, mô hình có thể học dấu vết thu âm thay vì nội dung cần tổng quát hóa. Dùng speaker/session/device split khi phù hợp mục tiêu. Với dữ liệu thời gian, tránh dùng các đoạn chồng lắp của cùng recording ở nhiều split.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gán sample rate thay vì resample | Tần số và thời lượng bị hiểu sai | Resample waveform thực sự |
| Dùng f_max vượt Nyquist | Feature không hợp lệ hoặc bị giới hạn ngoài ý muốn | Giữ f_max không vượt fs/2 |
| Nhầm magnitude với power | Thang năng lượng khác nhau | Ghi rõ power=1 hay power=2 |
| Nhầm 10 log với 20 log | dB sai quy ước | 10 log cho power, 20 log cho amplitude |
| Dùng STFT config khác ở inference | Feature distribution lệch | Version toàn bộ feature config |
| Không thống nhất center/padding | Số frame và timestamp lệch | Cố định center và boundary policy |
| Cửa sổ quá dài cho transient | Sự kiện bị nhòe thời gian | Thử window ngắn hơn |
| Cửa sổ quá ngắn cho harmonic | Khó phân biệt tần số gần nhau | Thử window dài hơn |
| Cắt silence không nhất quán | Mất thông tin hoặc lệch nhãn | Áp dụng cùng policy và kiểm tra tác vụ |
| Chuẩn hóa peak từng clip mù quáng | Mất tín hiệu loudness | Chọn normalization theo domain |
| Fit mean/std trên test | Leakage thống kê | Fit thống kê trên train |
| Pad mà không mask | Padding ảnh hưởng pooling/loss | Lưu lengths và dùng mask |
| So sánh MFCC/log-mel khác cấu hình | Kết luận không công bằng | Giữ STFT/filterbank và protocol phù hợp |
| Bỏ qua channel policy | Dữ liệu train/inference không nhất quán | Ghi rõ mono/stereo và downmix |
| Chỉ đo model, không đo frontend | Đánh giá thiếu latency thực | Benchmark toàn pipeline |

## 17. Quy trình xây dựng audio feature pipeline

1. **Kiểm tra dữ liệu:** sample rate, channel, duration, clipping, silence và file lỗi.
2. **Chốt waveform policy:** resampling, downmix, amplitude normalization và trimming.
3. **Chọn STFT:** n_fft, win_length, hop_length, window, center và padding.
4. **Chọn phổ:** magnitude hay power, one-sided spectrum và scaling.
5. **Chọn mel bank:** n_mels, f_min, f_max, mel scale và filter normalization.
6. **Chọn compression:** natural log hoặc dB, epsilon và reference.
7. **Nếu dùng MFCC:** chọn DCT type, normalization, n_mfcc, c0 và delta features.
8. **Kiểm tra shape:** trục frequency/time, frame lengths và padding.
9. **Fit normalization:** chỉ dùng train statistics nếu áp dụng dataset-level normalization.
10. **Tạo baseline:** so spectrogram/log-mel/MFCC với cùng split và protocol.
11. **Huấn luyện:** augmentation và model phù hợp.
12. **Đánh giá:** task metrics, subgroup metrics và error analysis.
13. **Benchmark:** feature extraction, model inference, memory và end-to-end latency.
14. **Lưu artifact:** feature config, library versions, sample rate và preprocessing cùng model.

### 17.1. Feature configuration cần lưu

Một cấu hình tái lập nên ghi:
- sample_rate;
- channel/downmix policy;
- n_fft, win_length, hop_length;
- window type và periodicity nếu API cho phép;
- center và pad_mode;
- power hoặc magnitude;
- n_mels, f_min, f_max;
- mel_scale, filter normalization;
- log base, epsilon, dB reference và top_db;
- n_mfcc, DCT type/norm, c0 và delta settings;
- normalization mean/std;
- library versions.

Tên “80-bin log-mel” chưa đủ để tái tạo chính xác feature.

## 18. Bài tập và tự đối chiếu

### 18.1. Đề bài

1. Với sample rate 16 kHz, một giây waveform có bao nhiêu mẫu?
2. Nếu n_fft=400 ở 16 kHz, khoảng cách giữa các FFT bins là bao nhiêu Hz và số bin một phía là bao nhiêu?
3. Hop length 160 ở 16 kHz tương ứng bao nhiêu mili giây?
4. Phân biệt win_length, n_fft và hop_length.
5. Vì sao cửa sổ dài cải thiện độ phân giải tần số nhưng làm định vị transient kém hơn?
6. Một STFT có magnitude 0,5 tại một bin. Power tại bin đó là bao nhiêu?
7. Khi chuyển power sang dB, dùng hệ số 10 hay 20? Vì sao?
8. Mel spectrogram khác log-mel spectrogram ở bước nào?
9. Một mel filterbank có 80 filters. Nếu có 201 FFT bins một phía, mel feature mỗi frame có bao nhiêu chiều?
10. Liệt kê các bước từ waveform tới MFCC.
11. Vì sao MFCC thường có ít chiều hơn log-mel? Tradeoff là gì?
12. Nếu train dùng center=True nhưng streaming inference dùng center=False, điều gì có thể xảy ra?
13. Vì sao phải resample waveform thay vì chỉ sửa sample-rate metadata?
14. Một batch log-mel có shape [B, 80, T]. Cần đổi shape thế nào cho RNN batch_first?
15. Vì sao phải split theo speaker/session trong một số bài toán âm thanh?

### 18.2. Tự đối chiếu

1. 16.000 mẫu.
2. Bin spacing là \(16.000/400=40\) Hz. Số bin một phía là \(400/2+1=201\).
3. \(160/16.000=0,01\) giây, tức 10 ms.
4. win_length là số mẫu được áp dụng cửa sổ; n_fft là kích thước FFT; hop_length là khoảng dịch giữa frame.
5. Cửa sổ dài quan sát tín hiệu trong thời gian lâu hơn, giúp phân biệt tần số gần nhau nhưng làm mốc thời gian của sự kiện bị trung bình trên khoảng dài hơn.
6. Power là \(0,5^2=0,25\).
7. Dùng \(10\log_{10}\) cho power ratio; \(20\log_{10}\) cho amplitude ratio.
8. Mel spectrogram đã qua mel filterbank nhưng còn thang năng lượng tuyến tính; log-mel lấy log/dB của mel energies.
9. 80 chiều mỗi frame.
10. Framing/windowing, STFT, magnitude/power, mel filterbank, log energies, DCT và chọn các hệ số đầu.
11. DCT gom thông tin log-mel vào các hệ số cepstral và thường chỉ giữ một số hệ số đầu; giảm chiều nhưng có thể mất chi tiết phổ cục bộ.
12. Số frame, căn timestamp và ngữ cảnh ở biên khác nhau; train/inference distribution có thể lệch, đồng thời centering offline có thể dùng look-ahead.
13. Chỉ sửa metadata không thay đổi số mẫu/giây; tín hiệu bị diễn giải sai thời lượng và tần số. Resampling thực sự tạo dãy mẫu ở sample rate mới với lọc chống aliasing.
14. Chuyển thành [B, T, 80], ví dụ transpose hai chiều cuối.
15. Để tránh cùng speaker hoặc recording session xuất hiện ở train và test, khiến mô hình ghi nhớ đặc tính nguồn thu thay vì tổng quát hóa.

## 19. Checklist trước khi đưa audio features vào mô hình

- [ ] Sample rate và số kênh đã được kiểm tra.
- [ ] Resampling và downmix được thực hiện đúng, không chỉ sửa metadata.
- [ ] STFT có n_fft, win_length, hop_length và window được ghi rõ.
- [ ] Centering, padding và timestamp policy phù hợp offline/streaming.
- [ ] Đã xác định magnitude hay power và dB scaling.
- [ ] Mel scale, n_mels, f_min, f_max và filter normalization đã được lưu.
- [ ] Log epsilon/reference/top_db đã được cố định.
- [ ] MFCC có n_mfcc, DCT type/norm, c0 và delta policy rõ ràng.
- [ ] Feature shape và trục time/frequency đã được kiểm tra.
- [ ] Padding/lengths/mask được xử lý trong model và loss.
- [ ] Normalization statistics chỉ fit trên train khi cần.
- [ ] Train, validation, test và inference dùng cùng feature pipeline.
- [ ] Split theo speaker/session/device phù hợp mục tiêu.
- [ ] Đã benchmark cả frontend và model trên thiết bị đích.
- [ ] Model artifact lưu kèm feature config và phiên bản thư viện.

**Kết luận:** Spectrogram dùng STFT để mô tả phân bố năng lượng theo thời gian và tần số. Mel spectrogram gom phổ theo thang mel; log-mel nén dynamic range và là đầu vào phổ biến cho deep learning; MFCC áp dụng DCT lên log-mel để tạo vector gọn hơn. Chất lượng đặc trưng phụ thuộc mạnh vào sample rate, window, hop, mel bank, log scaling và normalization. Hãy chọn biểu diễn theo tác vụ và đo cả chất lượng lẫn chi phí của toàn pipeline, đồng thời khóa cấu hình để train và inference nhất quán.
