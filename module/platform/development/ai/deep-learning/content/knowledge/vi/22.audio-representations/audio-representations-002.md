# Khung thời gian, cửa sổ và phân tích tần số bằng STFT

Âm thanh là tín hiệu biến thiên theo thời gian. Một đoạn ghi âm có thể chứa nhiều sự kiện nối tiếp nhau: tiếng nói, tiếng gõ, tiếng động cơ hoặc nhạc cụ. Phân tích toàn bộ tín hiệu bằng một phổ duy nhất cho biết những tần số xuất hiện trong cả đoạn, nhưng làm mất thông tin **tần số đó xuất hiện lúc nào**. Để quan sát cả thời gian và tần số, ta chia tín hiệu thành các khung ngắn, nhân từng khung với một hàm cửa sổ rồi tính Fourier trên mỗi khung. Phép biến đổi này gọi là **Short-Time Fourier Transform (STFT)**.

STFT là nền tảng của spectrogram và nhiều biểu diễn âm thanh dùng trong học sâu. Nó giúp mô hình nhận diện âm vị, tiếng động, nhạc cụ, sự kiện âm thanh và biến thiên phổ theo thời gian. Tuy nhiên, lựa chọn frame length, hop length, window function và FFT size tạo ra sự đánh đổi giữa độ phân giải thời gian, độ phân giải tần số, chi phí tính toán và độ trễ.

Bài học thuộc chương **Biểu diễn âm thanh** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này giải thích cách lấy mẫu, framing, windowing, DFT/STFT, cách đọc spectrogram và triển khai STFT bằng PyTorch.

Sau bài học, người học có thể:

1. Giải thích vì sao cần chia tín hiệu thành frame trước khi phân tích tần số.
2. Phân biệt frame length, hop length, window length và FFT size.
3. Giải thích spectral leakage và vai trò của window function.
4. Tính số frame, số frequency bins và độ phân giải tần số từ các tham số STFT.
5. Đọc magnitude, power, phase và log spectrogram.
6. Chọn tham số STFT theo đặc trưng âm thanh và yêu cầu tác vụ.
7. Tạo, trực quan hóa và tái tạo tín hiệu từ STFT trong PyTorch.

## 1. Tín hiệu âm thanh rời rạc

Microphone hoặc thiết bị ghi âm biến áp suất âm thanh thành tín hiệu điện, sau đó bộ chuyển đổi analog-to-digital (ADC) lấy mẫu thành chuỗi số:

\[
x[0],x[1],\ldots,x[N-1].
\]

Nếu tần số lấy mẫu là \(f_s\) samples/second, thời điểm của mẫu thứ \(n\):

\[
t_n=\frac{n}{f_s}.
\]

Độ dài tín hiệu theo giây xấp xỉ:

\[
T=\frac{N}{f_s}.
\]

Ví dụ, một tín hiệu mono dài 16.000 mẫu ở \(f_s=16.000\) Hz có thời lượng 1 giây. Mỗi mẫu cách nhau \(1/16.000=62.5\) microsecond.

### 1.1. Tần số lấy mẫu và Nyquist

Tần số lấy mẫu quyết định giới hạn tần số có thể biểu diễn mà không bị aliasing trong điều kiện lấy mẫu lý tưởng:

\[
f_{\mathrm{Nyquist}}=\frac{f_s}{2}.
\]

Nếu \(f_s=16\) kHz, tần số Nyquist là 8 kHz. Thành phần analog vượt giới hạn này cần được lọc chống aliasing trước khi lấy mẫu. Sau khi aliasing đã xảy ra, không thể khôi phục duy nhất tần số gốc chỉ bằng cách tăng FFT size.

### 1.2. Biên độ và đơn vị

Waveform số có thể được lưu dưới dạng float, thường đã scale về khoảng gần \([-1,1]\), hoặc integer PCM như 16-bit. Biên độ không tự động là đơn vị dB SPL; muốn suy ra mức áp suất âm thanh vật lý cần calibration microphone và hệ thống thu.

Khi tạo spectrogram, cần biết waveform đã được chuẩn hóa, scale hoặc xử lý AGC hay chưa. Hai file cùng một âm thanh nhưng scale biên độ khác nhau sẽ có magnitude/power khác nhau.

## 2. Vì sao phân tích toàn đoạn bằng một FFT chưa đủ?

Discrete Fourier Transform (DFT) của toàn tín hiệu biểu diễn mức đóng góp của các tần số trong cả đoạn. Nếu âm thanh gồm tiếng còi ở đầu và tiếng trống ở cuối, phổ toàn đoạn cho biết cả hai thành phần có mặt nhưng không thể hiện rõ thời điểm chúng xuất hiện.

STFT giải quyết bằng cách:

1. Chọn một đoạn ngắn (frame) của waveform.
2. Nhân frame với window function để giảm gián đoạn ở biên.
3. Tính DFT/FFT của frame đã window.
4. Dịch frame theo thời gian một bước (hop) và lặp lại.
5. Xếp các phổ theo thời gian để tạo spectrogram.

~~~mermaid
flowchart LR
    A["Waveform x[n]"] --> B["Chia thành frame"]
    B --> C["Nhân window"]
    C --> D["FFT từng frame"]
    D --> E["Magnitude / Power"]
    E --> F["Spectrogram: tần số × thời gian"]
~~~

## 3. Framing: chia waveform thành các khung

Giả sử:

- \(L\): số mẫu trong mỗi frame (frame length).
- \(H\): số mẫu dịch giữa hai frame liên tiếp (hop length).
- \(N\): độ dài FFT (FFT size hoặc `n_fft`).

Frame thứ \(m\) bắt đầu tại mẫu \(mH\), nếu không padding và không căn giữa:

\[
x_m[n]=x[n+mH],\qquad 0\le n<L.
\]

Các frame thường chồng lấn lên nhau vì \(H<L\). Số mẫu được chia sẻ giữa hai frame kề nhau:

\[
L-H.
\]

Tỷ lệ overlap:

\[
\operatorname{overlap}=1-\frac{H}{L}.
\]

Ví dụ frame dài 400 mẫu và hop 160 mẫu:

- Hai frame cách nhau 160 mẫu.
- Mỗi frame sau chồng lên frame trước 240 mẫu.
- Overlap là \(1-160/400=0.6\), tức 60%.

~~~text
Waveform samples:  |-------------------------------------------->
Frame 0:           [====================]
Frame 1:                    [====================]
Frame 2:                             [====================]
                    <--- hop --->
~~~

### 3.1. Frame length theo thời gian

Nếu frame có \(L\) mẫu:

\[
T_{\mathrm{frame}}=\frac{L}{f_s}.
\]

Ví dụ \(L=400\), \(f_s=16.000\) Hz:

\[
T_{\mathrm{frame}}=\frac{400}{16000}=0.025\text{ s}=25\text{ ms}.
\]

Frame 25 ms thường đủ ngắn để giả định tín hiệu tương đối ổn định trong nhiều bài toán tiếng nói, nhưng vẫn là cửa sổ đủ dài để quan sát nhiều chu kỳ của các tần số thấp. Đây là lựa chọn thực nghiệm phổ biến, không phải hằng số bắt buộc cho mọi âm thanh.

### 3.2. Hop length theo thời gian

Khoảng thời gian giữa hai frame liên tiếp:

\[
T_{\mathrm{hop}}=\frac{H}{f_s}.
\]

Với \(H=160\), \(f_s=16.000\) Hz:

\[
T_{\mathrm{hop}}=10\text{ ms}.
\]

Hop nhỏ tạo nhiều frame và biểu diễn chuyển động theo thời gian mịn hơn, nhưng tăng số phép FFT, kích thước spectrogram và chi phí mô hình. Hop lớn giảm chi phí nhưng có thể bỏ lỡ sự kiện ngắn hoặc làm thời điểm chuyển tiếp thô hơn.

## 4. Frame length, window length và FFT size khác nhau thế nào?

Ba tham số thường bị nhầm:

- **Frame length:** số mẫu lấy ra từ waveform cho một frame.
- **Window length (`win_length`):** số mẫu có trọng số khác 0 theo window function.
- **FFT size (`n_fft`):** số điểm FFT dùng để tính phổ.

Trong một số thư viện, frame được cắt theo `n_fft` rồi window dài `win_length` được đệm zero hai bên để có độ dài `n_fft`. Trong pipeline tự cài, có thể cắt frame dài `win_length`, nhân window rồi zero-pad đến `n_fft`. Hai cách có thể khác về căn chỉnh nếu padding không giống nhau.

Nếu \(N>L\), zero-padding làm phổ có nhiều điểm tần số được lấy mẫu hơn:

\[
\Delta f_{\mathrm{bin}}=\frac{f_s}{N}.
\]

Nhưng zero-padding **không tạo thêm thông tin tần số mới** và không làm tăng độ phân giải vật lý do độ dài cửa sổ quyết định. Nó nội suy phổ trên lưới tần số dày hơn.

### 4.1. Ví dụ tham số

Với \(f_s=16\) kHz:

| Tham số | Giá trị | Ý nghĩa |
|---|---:|---|
| `win_length` | 400 samples | Cửa sổ 25 ms |
| `hop_length` | 160 samples | Bước 10 ms |
| `n_fft` | 512 | FFT có 512 điểm |
| `onesided` | True | Chỉ giữ phổ tần số không âm |
| Số bins | \(512/2+1=257\) | Từ 0 đến Nyquist |
| Bin spacing | \(16000/512=31.25\) Hz | Khoảng cách giữa các bin |

Độ phân giải hữu hiệu còn phụ thuộc độ rộng main lobe của window. Không thể kết luận hai âm gần nhau cách 31.25 Hz chắc chắn phân biệt được chỉ vì bin spacing bằng 31.25 Hz.

## 5. DFT trên một frame

Với frame \(x_m[n]\) dài \(L\), DFT \(N\) điểm (có thể zero-pad nếu \(N>L\)):

\[
X_m[k]=\sum_{n=0}^{N-1}x_m[n]e^{-j2\pi kn/N},
\qquad k=0,\ldots,N-1.
\]

Nếu frame chỉ dài \(L<N\), các mẫu còn lại được xem là zero sau padding. DFT tạo các hệ số phức:

\[
X_m[k]=\operatorname{Re}(X_m[k])
+j\operatorname{Im}(X_m[k]).
\]

Mỗi hệ số chứa cả biên độ và pha của thành phần tần số tại bin \(k\).

Tần số tương ứng với bin:

\[
f_k=\frac{k f_s}{N}.
\]

Với tín hiệu thực và \(N\) chẵn, phổ có tính đối xứng liên hợp:

\[
X[N-k]=X[k]^*.
\]

Do đó, nhiều pipeline chỉ giữ nửa phổ không âm, gồm DC và Nyquist:

\[
K=\left\lfloor\frac{N}{2}\right\rfloor+1.
\]

## 6. Windowing: vì sao phải nhân cửa sổ?

Khi cắt một đoạn hữu hạn từ waveform, ta đang nhân tín hiệu với một cửa sổ chữ nhật theo thời gian. Nếu giá trị ở đầu và cuối frame không gần nhau, việc nối tuần hoàn ngầm định trong DFT tạo ra một bước nhảy tại biên. Bước nhảy này làm năng lượng bị rò sang nhiều frequency bins, hiện tượng gọi là **spectral leakage**.

Để giảm rò phổ, ta nhân frame với một window function \(w[n]\):

\[
x_{w,m}[n]=x_m[n]w[n].
\]

Window thường giảm trọng số ở hai đầu frame và giữ trọng số lớn ở vùng giữa. Nhờ đó, tín hiệu sau window ít gián đoạn hơn tại biên khi được xem như một đoạn tuần hoàn.

~~~text
Rectangular window:  ┌──────────────────┐
                     │                  │
                     └──────────────────┘

Hann window:             ╭────────╮
                       ╭─╯        ╰─╮
                     ──╯            ╰──
                     0              0
~~~

Windowing giảm leakage nhưng cũng làm thay đổi phổ: main lobe rộng hơn, sidelobes thấp hơn, biên độ phụ thuộc coherent gain và năng lượng cửa sổ. Không có window nào đồng thời tối ưu mọi tiêu chí.

## 7. Các loại window phổ biến

### 7.1. Rectangular

\[
w[n]=1,\qquad 0\le n<L.
\]

Không làm giảm biên frame và giữ độ tập trung main lobe hẹp, nhưng sidelobes cao nên spectral leakage rõ khi tần số không khớp chính xác với FFT bin. Phù hợp khi đoạn tín hiệu đã được nối tuần hoàn/biên phù hợp hoặc khi cần baseline đơn giản.

### 7.2. Hann

Một dạng Hann đối xứng:

\[
w[n]=\frac12\left(
1-\cos\frac{2\pi n}{L-1}
\right),\quad 0\le n<L.
\]

Hann giảm về gần 0 ở hai đầu, giảm sidelobes đáng kể và được dùng phổ biến trong STFT tiếng nói, âm thanh và phân tích tín hiệu tổng quát. Nhiều thư viện có tùy chọn periodic/symmetric; kết quả không hoàn toàn giống nhau ở mẫu cuối.

### 7.3. Hamming

\[
w[n]=0.54-0.46\cos\frac{2\pi n}{L-1}.
\]

Hamming không về 0 chính xác ở hai đầu theo công thức đối xứng, nhưng giảm sidelobe đầu tiên. Có thể hữu ích khi cần kiểm soát sidelobe theo tiêu chí khác Hann.

### 7.4. Blackman và Kaiser

Blackman dùng nhiều thành phần cosine để giảm sidelobes hơn nhưng main lobe rộng hơn Hann. Kaiser có tham số \(\beta\) điều chỉnh trade-off giữa main-lobe width và sidelobe attenuation. Các window này hữu ích khi phân tích phổ cần kiểm soát leakage theo yêu cầu cụ thể.

| Window | Đặc điểm khái quát | Đánh đổi |
|---|---|---|
| Rectangular | Main lobe hẹp, biên không taper | Leakage lớn khi cắt không khớp chu kỳ |
| Hann | Taper về 0 hai đầu, dùng rộng rãi | Main lobe rộng hơn rectangular |
| Hamming | Sidelobe đầu tiên thấp | Hai đầu không về 0 chính xác |
| Blackman | Sidelobe thấp hơn nữa | Main lobe rộng hơn, giảm khả năng phân biệt tần số gần |
| Kaiser | Điều chỉnh bằng \(\beta\) | Cần chọn tham số theo mục tiêu |

Trong học sâu âm thanh, Hann thường là baseline hợp lý. Hãy ghi rõ window type và quy ước periodic/symmetric để tái lập kết quả.

## 8. Spectral leakage và ví dụ trực giác

Giả sử tín hiệu là một sóng sin có tần số không nằm đúng trên một FFT bin. Khi lấy một frame hữu hạn với rectangular window, DFT của frame không chỉ có một bin khác 0; năng lượng trải ra các bin lân cận và xa hơn.

Window có sidelobes thấp làm năng lượng rò ra xa giảm, nhưng main lobe thường rộng hơn. Nếu hai tone có tần số gần nhau, main lobe quá rộng có thể khiến chúng khó tách biệt. Vì vậy, lựa chọn window phụ thuộc mục tiêu:

- Muốn phát hiện thành phần yếu nằm cạnh thành phần mạnh: cần kiểm soát sidelobes.
- Muốn phân biệt hai tần số gần nhau: quan tâm độ rộng main lobe và thời lượng frame.
- Muốn biểu diễn tiếng nói cho classifier: Hann thường là lựa chọn thực tế, nhưng vẫn nên thử nghiệm.

### 8.1. Coherent gain và biên độ

Window làm giảm tổng biên độ tín hiệu. Coherent gain của window:

\[
G_c=\frac{1}{L}\sum_{n=0}^{L-1}w[n].
\]

Khi cần ước lượng biên độ tone, có thể phải hiệu chỉnh coherent gain (và lưu ý quy ước one-sided spectrum, DC/Nyquist). Khi dùng spectrogram làm input neural network, thường dùng quy trình scale/normalization nhất quán thay vì diễn giải trực tiếp giá trị thành biên độ vật lý.

### 8.2. Window energy

Năng lượng window:

\[
E_w=\sum_{n=0}^{L-1}w[n]^2.
\]

Nếu mục tiêu là so sánh power spectral density hoặc năng lượng giữa các cấu hình window, cần xét normalization theo \(E_w\), sample rate và cách định nghĩa PSD của thư viện. Không so sánh trực tiếp magnitude thô giữa hai pipeline dùng window/normalization khác nhau.

## 9. Short-Time Fourier Transform (STFT)

STFT áp dụng DFT lên từng frame đã được window:

\[
X(m,k)=
\sum_{n=0}^{L-1}
x[n+mH]\,w[n]\,
e^{-j2\pi kn/N}.
\]

Trong đó:

- \(x[n]\): waveform rời rạc.
- \(m\): chỉ số frame.
- \(H\): hop length.
- \(w[n]\): window function dài \(L\).
- \(N\): FFT size, thường \(N\ge L\).
- \(k\): frequency bin.

STFT tạo ma trận hệ số phức theo hai trục frame và frequency. Với real-valued waveform và one-sided spectrum, số frequency bins là \(N//2+1\).

Scale tuyệt đối của STFT còn phụ thuộc quy ước normalization. Ví dụ `torch.stft(normalized=False)` không chia chuẩn theo FFT size; thư viện khác có thể dùng scale khác. Khi chuyển pipeline giữa thư viện hoặc so sánh biên độ, hãy kiểm tra `normalized`, FFT convention và window normalization.

### 9.1. Cách đọc hai trục

- Trục ngang: frame index \(m\), tương ứng thời gian xấp xỉ \(mH/f_s\) nếu frame được căn theo đầu chuỗi.
- Trục dọc: frequency \(f_k=kf_s/N\).
- Giá trị tại mỗi ô: hệ số phức \(X(m,k)\), thường hiển thị magnitude hoặc power.

Spectrogram là cách trực quan hóa các hệ số STFT; nó thường hiển thị magnitude/power thay vì pha.

## 10. Magnitude, power và phase spectrogram

STFT trả về hệ số phức. Từ đó có thể tạo các biểu diễn:

### 10.1. Magnitude

\[
S_{\mathrm{mag}}(m,k)=|X(m,k)|.
\]

Magnitude cho biết độ lớn thành phần phổ, thường được dùng làm đầu vào mô hình nhận dạng âm thanh hoặc tiếng nói.

### 10.2. Power

\[
S_{\mathrm{power}}(m,k)=|X(m,k)|^2.
\]

Power nhấn mạnh thành phần lớn và có dải động rộng hơn magnitude. Cần phân biệt power spectrum với power spectral density (PSD), vì PSD còn cần chuẩn hóa theo window energy, sample rate và quy ước one-sided/two-sided.

### 10.3. Phase

\[
\phi(m,k)=\arg X(m,k).
\]

Phase chứa thông tin pha của từng frequency bin. Nhiều classifier chỉ dùng magnitude/power, nhưng phase quan trọng trong tái tạo waveform, phase-aware enhancement và một số mô hình generative audio.

### 10.4. Complex STFT

Có thể giữ cả real và imaginary parts:

\[
X_{\mathrm{complex}}=
\operatorname{Re}(X)+j\operatorname{Im}(X).
\]

Một mô hình có thể nhận hai kênh real/imag hoặc tensor phức tùy framework. Khi tách thành hai kênh, cần giữ quy ước thứ tự kênh và normalization.

## 11. Log spectrogram và dB

Magnitude/power của âm thanh thường biến thiên trên nhiều bậc độ lớn. Log compression giúp hiển thị và học ổn định hơn:

\[
S_{\log}=\log(S+\epsilon),
\]

với \(\epsilon>0\) tránh \(\log(0)\).

Nếu biểu diễn theo decibel:

\[
S_{\mathrm{dB,mag}}=20\log_{10}
\left(\frac{|X|}{A_{\mathrm{ref}}}+\epsilon\right),
\]

\[
S_{\mathrm{dB,power}}=10\log_{10}
\left(\frac{|X|^2}{P_{\mathrm{ref}}}+\epsilon\right).
\]

Khi dùng cùng reference và không xét epsilon, hai cách tương đương về tỷ lệ vì \(10\log_{10}(|X|^2)=20\log_{10}|X|\). Nhưng giá trị số phụ thuộc reference, normalization và floor.

Trong pipeline ML, có thể dùng log magnitude, log power hoặc dB spectrogram rồi chuẩn hóa theo train statistics. Phải lưu rõ reference, `amin`/epsilon, dynamic range clipping và normalization; nếu không, cùng một waveform có thể cho tensor khác nhau giữa các lần chạy.

## 12. Độ phân giải thời gian và tần số

STFT tạo biểu diễn hai chiều nhưng không thể đồng thời có độ phân giải thời gian và tần số tùy ý cao. Frame ngắn định vị sự kiện tốt hơn theo thời gian nhưng quan sát ít chu kỳ, khiến khả năng phân biệt tần số thấp kém hơn. Frame dài quan sát nhiều chu kỳ và có thể phân biệt các tần số gần nhau tốt hơn, nhưng làm mờ thời điểm thay đổi.

### 12.1. Độ phân giải tần số

Khoảng cách giữa các FFT bins:

\[
\Delta f_{\mathrm{bin}}=\frac{f_s}{N}.
\]

Tăng \(N\) làm lưới tần số dày hơn. Nhưng nếu chỉ zero-pad một frame ngắn lên \(N\) lớn, ta chỉ nội suy phổ; khả năng phân biệt hai tone gần nhau vẫn bị giới hạn bởi thời lượng window và main-lobe width.

### 12.2. Độ phân giải thời gian

Khoảng cách thời gian giữa các frame:

\[
\Delta t_{\mathrm{frame}}=\frac{H}{f_s}.
\]

Hop nhỏ tăng mật độ frame, nhưng độ rộng cửa sổ vẫn quyết định mỗi phổ tổng hợp thông tin từ khoảng thời gian nào. Giảm hop không biến frame 40 ms thành phép đo tức thời 5 ms; nó chỉ tạo nhiều frame chồng lấn hơn.

### 12.3. Trade-off theo mục tiêu

| Mục tiêu | Xu hướng chọn | Lý do |
|---|---|---|
| Phát hiện transient/ngắt âm ngắn | Frame ngắn, hop nhỏ | Định vị thay đổi nhanh tốt hơn |
| Phân tích pitch/harmonics tần số thấp | Frame dài hơn | Cần quan sát nhiều chu kỳ |
| Nhận dạng tiếng nói | Frame khoảng 20–30 ms, hop khoảng 10 ms là baseline thường gặp | Cân bằng biến thiên âm học và độ phân giải |
| Âm nhạc/nốt trầm | Có thể cần frame dài hơn | Tần số cơ bản thấp cần nhiều chu kỳ |
| Streaming latency thấp | Frame ngắn và căn chỉnh causal | Giảm thời gian chờ dữ liệu tương lai |

Các con số là điểm bắt đầu để thử nghiệm. Tối ưu theo sample rate, đặc trưng âm thanh, metric và ngân sách độ trễ của ứng dụng.

## 13. Chọn `n_fft`, `win_length` và `hop_length`

Một cách thiết kế thực tế:

1. Chọn sample rate phù hợp với băng thông tín hiệu và mô hình.
2. Chọn thời lượng window theo sự kiện âm học cần phân biệt.
3. Chọn hop theo độ mịn thời gian và latency/compute budget.
4. Chọn `n_fft` bằng hoặc lớn hơn window length để đặt lưới tần số mong muốn.
5. Chọn window function (thường bắt đầu với Hann).
6. Kiểm tra shape, frequency range, frame count và độ dài spectrogram.
7. Thử ablation trên validation, giữ test độc lập.

### 13.1. Ví dụ tiếng nói 16 kHz

Chọn:

- \(f_s=16.000\) Hz.
- `win_length=400` mẫu = 25 ms.
- `hop_length=160` mẫu = 10 ms.
- `n_fft=512`.

Ta có:

\[
\Delta t=160/16000=10\text{ ms},
\]

\[
\Delta f_{\mathrm{bin}}=16000/512=31.25\text{ Hz},
\]

và số bins một phía:

\[
K=512/2+1=257.
\]

Spectrogram one-sided có 257 frequency bins. Mỗi 100 ms âm thanh tạo khoảng 10 frame mới, tùy quy ước padding/căn frame ở biên.

### 13.2. Đổi sample rate phải đổi tham số theo thời gian

Nếu muốn giữ frame 25 ms và hop 10 ms ở \(f_s=48\) kHz:

\[
L=0.025\times48000=1200,
\qquad H=0.010\times48000=480.
\]

Giữ nguyên `win_length=400` khi tăng sample rate từ 16 kHz lên 48 kHz sẽ làm window giảm từ 25 ms xuống khoảng 8.33 ms. Vì thế, không thể sao chép số mẫu mà bỏ qua đơn vị thời gian.

## 14. Căn chỉnh frame và padding ở biên

Frame đầu và cuối có thể không đủ mẫu nếu không padding. Thư viện STFT thường cung cấp hai kiểu căn chỉnh:

- **Không center (`center=False`):** frame bắt đầu tại các vị trí \(mH\), chỉ dùng dữ liệu thực có đủ frame; không thêm padding ở hai đầu theo chế độ center.
- **Center (`center=True`):** pad tín hiệu hai bên để frame \(m\) được căn quanh vị trí thời gian \(mH\). Kiểu padding mặc định phụ thuộc thư viện.

Với `n_fft` chẵn và padding \(N//2\) mỗi bên, số frame center thường là:

\[
T_{\mathrm{frames}}=
\left\lfloor\frac{N_{\mathrm{signal}}}{H}\right\rfloor+1.
\]

Không center, khi mỗi frame cần đủ `n_fft` mẫu:

\[
T_{\mathrm{frames}}=
\left\lfloor\frac{N_{\mathrm{signal}}-N}{H}\right\rfloor+1,
\]

nếu \(N_{\mathrm{signal}}\ge N\). Công thức cụ thể có thể thay đổi theo API, cách đặt `win_length`, padding và frame length thực tế.

### 14.1. Ví dụ số frame

Waveform dài 1 giây ở 16 kHz có \(N_{\mathrm{signal}}=16000\). Chọn `n_fft=512`, `hop_length=160`:

- `center=False`: \(\lfloor(16000-512)/160\rfloor+1=97\) frame.
- `center=True` với padding 256 mẫu mỗi bên: \(\lfloor16000/160\rfloor+1=101\) frame.

Hai spectrogram có số frame khác nhau dù waveform và các tham số FFT giống nhau. Khi batch dữ liệu, phải thống nhất `center`, padding và cách tính length.

### 14.2. Centering ảnh hưởng timestamp

Với `center=True`, frame được gắn gần với thời điểm ở giữa cửa sổ. Với `center=False`, frame thường bắt đầu tại \(mH\); thời điểm đại diện có thể được quy ước là đầu frame hoặc tâm frame tùy ứng dụng. Khi gán nhãn theo timestamp, cần xác định rõ quy ước và bù offset tương ứng.

Không căn chỉnh đúng có thể làm nhãn frame bị lệch so với sự kiện âm thanh, đặc biệt khi frame/hop lớn hoặc cần timestamp chính xác.

## 15. STFT centered và độ trễ streaming

STFT `center=True` cần padding ở biên và dùng frame căn quanh timestamp. Đối với frame ở thời điểm \(t\), một phần window nằm sau \(t\); hệ thống streaming phải đợi dữ liệu tương lai tới đủ mới tính được frame đó.

Nếu window/frame span \(L\) mẫu và timestamp đặt tại tâm, phần lookahead xấp xỉ:

\[
T_{\mathrm{lookahead}}\approx\frac{L}{2f_s}.
\]

Trong thư viện cụ thể, padding/căn theo `n_fft` và `win_length` có thể làm con số thực tế khác. Với `center=False`, frame có thể tính sau khi nhận đủ mẫu của frame, không cần padding đối xứng tương lai; tuy nhiên, thời gian chờ từ đầu frame tới lúc phát kết quả vẫn gần thời lượng frame.

Streaming pipeline cần xác định:

- Frame timestamp là đầu, tâm hay cuối frame.
- Có đệm thêm lookahead không.
- Khi nào phát prediction: sau khi frame hoàn chỉnh hay theo chunk.
- Cách xử lý frame cuối khi stream kết thúc.

Không nên dùng `center=True` trong offline training rồi vô tình triển khai `center=False` mà không đánh giá lại. Căn chỉnh và phân bố feature có thể thay đổi.

## 16. Spectrogram là biểu diễn thời gian–tần số

Magnitude spectrogram thường được định nghĩa:

\[
S(m,k)=|X(m,k)|.
\]

Trên hình ảnh spectrogram:

- Năng lượng tập trung ở vùng tần số thấp thường tạo dải ngang gần đáy.
- Harmonics có thể xuất hiện thành các dải ngang cách đều.
- Transient ngắn tạo vệt dọc rộng theo tần số.
- Âm thanh có cao độ thay đổi tạo đường phổ cong/di chuyển theo thời gian.
- Khoảng lặng có năng lượng thấp trên phần lớn dải tần.

~~~mermaid
flowchart TD
    A["Waveform"] --> B["Framing + window"]
    B --> C["STFT phức"]
    C --> D["Magnitude hoặc power"]
    D --> E["Log / dB compression"]
    E --> F["Chuẩn hóa"]
    F --> G["Tensor đầu vào CNN / Transformer"]
~~~

Spectrogram là ảnh số có trục thời gian và tần số, nhưng không nên mặc định xử lý như ảnh RGB tự nhiên. Trục frequency có thứ tự và ý nghĩa vật lý; phép biến đổi/augmentation theo trục tần số cần phù hợp với tác vụ.

## 17. Spectrogram tuyến tính và Mel spectrogram

STFT tạo bins cách đều theo tần số tuyến tính. Với sample rate cao, nhiều bins nằm ở vùng tần số cao, trong khi cảm nhận âm học và nhiều đặc trưng tiếng nói tập trung nhiều ở vùng thấp/trung.

Mel spectrogram lấy power/magnitude STFT rồi chiếu qua một filterbank Mel:

\[
S_{\mathrm{Mel}}(m,r)
=\sum_k H_{r,k}|X(m,k)|^p,
\]

trong đó \(H_{r,k}\) là trọng số filterbank, \(r\) là Mel band và \(p\) thường là 1 hoặc 2 tùy pipeline.

Mel scale thường được mô tả bởi:

\[
m(f)=2595\log_{10}\left(1+\frac{f}{700}\right).
\]

Mel filterbank gom nhiều FFT bins vào các dải tần có độ rộng thay đổi theo tần số. Kết quả có ít bins hơn và thường phù hợp làm input cho speech/audio classification.

STFT spectrogram và Mel spectrogram không giống nhau:

- STFT giữ các frequency bins tuyến tính.
- Mel spectrogram là phép chiếu/nén theo trục tần số.
- Mel thường làm mất chi tiết tần số so với STFT đầy đủ.
- Invert Mel về waveform không đơn giản như `istft`; thường cần xấp xỉ inverse filterbank hoặc mô hình vocoder.

Nếu bài toán cần phân tích pitch/harmonic chi tiết, có thể giữ linear-frequency representation hoặc dùng biểu diễn chuyên biệt. Nếu cần feature gọn cho classifier, Mel là baseline phổ biến.

## 18. Tạo STFT bằng PyTorch

PyTorch cung cấp `torch.stft`. Trong API thông dụng, input là waveform 1D `[T]` hoặc batch 2D `[B,T]`. Với `return_complex=True`, output có shape:

\[
(\ldots,\;N//2+1,\;T_{\mathrm{frames}})
\]

khi `onesided=True` và waveform thực. Trục cuối là frame/time; trục áp cuối là frequency bins.

~~~python
import torch

sample_rate = 16_000
n_fft = 512
win_length = 400
hop_length = 160

# Batch 8 waveform mono, mỗi waveform dài 1 giây.
waveforms = torch.randn(8, sample_rate)

window = torch.hann_window(
    win_length,
    periodic=True,
    device=waveforms.device,
)

stft = torch.stft(
    waveforms,
    n_fft=n_fft,
    hop_length=hop_length,
    win_length=win_length,
    window=window,
    center=True,
    pad_mode="reflect",
    normalized=False,
    onesided=True,
    return_complex=True,
)

print(stft.shape)  # [8, 257, 101]
~~~

Trong ví dụ:

- Batch size \(B=8\).
- Frequency bins \(F=512//2+1=257\).
- Frame count là 101 theo `center=True`, `n_fft=512`, hop 160 và waveform 16.000 mẫu.
- `periodic=True` tạo dạng Hann tuần hoàn thường dùng cho phân tích FFT.

Hãy truyền window tường minh. Nếu bỏ `window`, PyTorch dùng rectangular window; điều này có thể tạo leakage lớn hơn so với Hann.

`pad_mode="reflect"` cần đủ mẫu để phản chiếu ở biên; clip quá ngắn so với padding yêu cầu có thể gây lỗi. Có thể pad waveform bằng chính sách phù hợp, chọn `center=False` hoặc xử lý clip ngắn riêng, nhưng phải giữ cùng quy ước ở train và inference.

### 18.1. `win_length` ngắn hơn `n_fft`

Khi `win_length=400`, `n_fft=512`, PyTorch pad window về độ dài `n_fft` (theo quy ước căn giữa của API) trước khi nhân với frame FFT. Do đó, frame extraction và frame count dựa trên `n_fft`, không chỉ `win_length`. Nếu tự cài STFT bằng cách cắt frame 400 mẫu rồi zero-pad đến 512, cần căn chỉnh padding tương ứng để so sánh kết quả.

### 18.2. Chuyển thành magnitude, power và log magnitude

~~~python
import torch

magnitude = stft.abs()
power = magnitude.square()

eps = 1e-6
log_magnitude = torch.log(magnitude.clamp_min(eps))
magnitude_db = 20.0 * torch.log10(
    magnitude.clamp_min(eps)
)
power_db = 10.0 * torch.log10(
    power.clamp_min(eps)
)

print(magnitude.shape)      # [8, 257, 101]
print(log_magnitude.shape)  # [8, 257, 101]
~~~

`magnitude_db` và `power_db` trong ví dụ dùng reference bằng 1 theo đơn vị số của tensor, không phải dB SPL. Muốn hiển thị dB tương đối theo peak, cần chia cho reference tương ứng và quy định clipping floor.

## 19. Hiển thị spectrogram

Với một waveform, có thể vẽ log magnitude theo thời gian và tần số:

~~~python
import matplotlib.pyplot as plt

spec = log_magnitude[0].detach().cpu().numpy()  # [F, Frames]
num_frames = spec.shape[1]
times = (
    torch.arange(num_frames) * hop_length / sample_rate
).numpy()
frequencies = (
    torch.arange(spec.shape[0]) * sample_rate / n_fft
).numpy()

plt.figure(figsize=(10, 4))
plt.pcolormesh(
    times,
    frequencies,
    spec,
    shading="auto",
)
plt.xlabel("Time (seconds)")
plt.ylabel("Frequency (Hz)")
plt.ylim(0, sample_rate / 2)
plt.colorbar(label="Log magnitude")
plt.tight_layout()
plt.show()
~~~

Trong ví dụ `center=True`, timestamp frame \(m\) được gắn tại \(mH/f_s\) theo quy ước tâm frame của PyTorch. Nếu dùng `center=False`, cần xác định timestamp theo đầu/tâm frame và điều chỉnh trục thời gian tương ứng.

Khi trực quan hóa dB, chọn `vmin`/`vmax` hoặc dynamic range để tránh một vài peak lớn làm các vùng nhỏ trở nên khó nhìn. Khi so sánh nhiều file, dùng cùng color scale nếu muốn so sánh cường độ tương đối.

## 20. Khôi phục waveform bằng inverse STFT

STFT là phép biến đổi có thể tái tạo waveform nếu giữ đủ thông tin phức và điều kiện overlap-add phù hợp. `torch.istft` dùng inverse FFT và overlap-add các frame đã window.

Một điều kiện quan trọng là **NOLA (Nonzero Overlap Add)**: tổng bình phương window tại các vị trí sau overlap không được bằng 0 ở vùng cần tái tạo. Cần dùng cùng `n_fft`, `hop_length`, `win_length`, window và quy ước `center` khi STFT/ISTFT.

~~~python
import torch

reconstructed = torch.istft(
    stft,
    n_fft=n_fft,
    hop_length=hop_length,
    win_length=win_length,
    window=window,
    center=True,
    normalized=False,
    onesided=True,
    length=waveforms.shape[-1],
)

print(reconstructed.shape)  # [8, 16000]
reconstruction_error = (
    waveforms - reconstructed
).abs().max()
print(float(reconstruction_error))
~~~

Với STFT phức chưa bị thay đổi, cấu hình phù hợp và độ chính xác số hữu hạn, reconstruction error thường nhỏ. Nếu chỉ giữ magnitude rồi bỏ phase, không thể dùng inverse STFT trực tiếp để khôi phục waveform chính xác; cần phase estimate, ví dụ Griffin–Lim hoặc mô hình dự đoán phase/complex spectrum.

### 20.1. Overlap-add

Mỗi frame inverse được nhân/ghép lại vào đúng vị trí thời gian. Các phần chồng lấn được cộng và chuẩn hóa theo tổng đóng góp window:

\[
\hat x[n]=
\frac{\sum_m \tilde x_m[n-mH]w[n-mH]}
{\sum_m w^2[n-mH]},
\]

ở những vị trí mẫu số khác 0; \(\tilde x_m\) là frame đã inverse FFT trước khi overlap-add. Công thức minh họa cách chuẩn hóa với analysis/synthesis window giống nhau; một số hệ thống dùng cặp cửa sổ phân tích/tổng hợp riêng.

Điều kiện overlap-add phụ thuộc window và hop. Không nên giả định mọi cặp `win_length`/`hop_length` đều tái tạo tốt chỉ vì đã gọi `istft`; hãy kiểm tra NOLA và reconstruction error.

## 21. STFT cho batch và âm thanh nhiều kênh

`torch.stft` thường nhận waveform 1D hoặc batch 2D. Với dữ liệu nhiều channel, cách an toàn là gộp các chiều batch/channel thành một chiều batch trước khi gọi STFT, sau đó reshape kết quả:

- `[T]`: một waveform mono.
- `[B,T]`: batch waveform mono.
- `[B,C,T]`: dữ liệu batch nhiều channel; reshape thành `[B*C,T]` để gọi STFT rồi khôi phục `[B,C,F,Frames]`.

Với stereo, có thể tính STFT riêng cho mỗi channel. Nếu downmix thành mono bằng trung bình hai kênh, cần kiểm tra phase cancellation; hai kênh lệch pha có thể triệt tiêu một phần tín hiệu.

~~~python
import torch

# stereo: [B, 2, T]
stereo = torch.randn(4, 2, 48_000)
window = torch.hann_window(1024, device=stereo.device)

stereo_stft = torch.stft(
    stereo.reshape(-1, stereo.size(-1)),  # gộp B và C thành batch
    n_fft=1024,
    hop_length=256,
    win_length=1024,
    window=window,
    center=True,
    return_complex=True,
)
stereo_stft = stereo_stft.reshape(
    stereo.size(0), stereo.size(1), *stereo_stft.shape[-2:]
)
print(stereo_stft.shape)  # [4, 2, 513, num_frames]
~~~

Nếu model nhận một kênh spectrogram, có thể chọn một channel, downmix waveform trước STFT hoặc tổng hợp channel features. Quyết định này là một phần của preprocessing và phải nhất quán giữa train và inference.

## 22. Đưa spectrogram vào mô hình học sâu

Magnitude/log-magnitude spectrogram thường được tổ chức thành tensor:

- `[B,F,T]` cho batch, frequency và time.
- `[B,1,F,T]` nếu dùng CNN với một input channel.
- `[B,T,F]` nếu model tuần tự xử lý frame theo trục thời gian.

Không có thứ tự tensor duy nhất cho mọi kiến trúc. Cần chuyển trục đúng theo API model và giữ rõ trục nào là time/frequency.

### 22.1. CNN trên spectrogram

CNN 2D xem spectrogram như feature map có trục tần số và thời gian. Kernel có thể học pattern cục bộ như harmonic bands, transient và modulation. Pooling theo time có thể giảm độ phân giải thời gian; pooling theo frequency làm thay đổi độ chi tiết phổ.

### 22.2. RNN/Transformer theo frame

Có thể xem mỗi frame là vector \(F\) chiều rồi tạo chuỗi `[B,T,F]`. RNN/Transformer học sự tiến triển theo thời gian. Với Transformer, cần positional information trên frame index và attention mask nếu tác vụ streaming/causal.

### 22.3. Feature normalization

Có thể chuẩn hóa log-magnitude theo mean/std của train set:

\[
\tilde S=\frac{S-\mu_{\mathrm{train}}}
{\sigma_{\mathrm{train}}+\epsilon}.
\]

Thống kê phải tính trên train và được lưu cùng model. Nếu mỗi clip tự chuẩn hóa theo peak, thông tin loudness tương đối giữa clip có thể mất; nếu không chuẩn hóa, mô hình có thể nhạy với gain thiết bị. Chọn theo yêu cầu tác vụ.

## 23. Resampling và thay đổi sample rate

Nếu file âm thanh có sample rate khác cấu hình model, cần **resample waveform** bằng bộ lọc nội suy/low-pass phù hợp. Chỉ đổi metadata `sample_rate=16000` cho waveform thực tế 48 kHz sẽ làm thay đổi diễn giải thời gian và cao độ, không phải resampling.

Ví dụ một clip 3 giây:

- 48 kHz có 144.000 mẫu.
- Resample xuống 16 kHz sẽ có khoảng 48.000 mẫu.
- Thời lượng vẫn xấp xỉ 3 giây.
- Nyquist mới là 8 kHz, nên thành phần trên 8 kHz phải được lọc chống aliasing trước khi giảm sample rate.

Sau resampling, tính lại `win_length`, `hop_length` theo sample rate mới nếu muốn giữ thời lượng frame/hop. Lưu sample rate đích và bộ resampler/quality setting để train và inference nhất quán.

## 24. Chọn STFT theo loại âm thanh

| Dữ liệu/tác vụ | Cấu hình khởi đầu | Điều cần kiểm tra |
|---|---|---|
| Speech classification ở 16 kHz | Hann, window 20–30 ms, hop 10 ms | Độ rõ formant, âm vị ngắn và latency |
| Keyword spotting | Window/hop ngắn, causal hoặc chunked | Độ trễ phát hiện và false alarms |
| Audio event detection | STFT hoặc log-Mel với hop phù hợp thời lượng sự kiện | Sự kiện ngắn có bị bỏ qua không |
| Music tagging | Window dài hơn hoặc multi-resolution STFT | Harmonics, nốt trầm và transient |
| Source separation | Complex/magnitude STFT, có thể multi-resolution | Tái tạo phase và artifact |
| Speech enhancement | STFT phức hoặc magnitude + phase estimator | NOLA, latency và chất lượng waveform |

Không có một bộ tham số tối ưu cho mọi tác vụ. Ví dụ, model nhận dạng từ khóa cần phát hiện onset nhanh; model phân tích pitch có thể cần frame dài hơn để phân biệt tần số thấp.

### 24.1. Multi-resolution STFT

Một số hệ thống dùng nhiều STFT với frame length/FFT size khác nhau:

- STFT ngắn giữ transient và timing.
- STFT dài giữ cấu trúc tần số/harmonic chi tiết.

Các biểu diễn có thể được ghép thành nhiều kênh hoặc dùng trong nhiều loss. Đổi lại, chi phí tính toán và bộ nhớ tăng. Khi dùng multi-resolution loss, phải căn chỉnh thời gian và normalization giữa các cấu hình.

## 25. STFT trong huấn luyện mô hình âm thanh

Một pipeline phổ biến:

1. Đọc waveform và metadata sample rate/channel.
2. Kiểm tra clipping, khoảng lặng, NaN/Inf và file lỗi.
3. Resample về sample rate đích nếu cần.
4. Downmix hoặc giữ channels theo thiết kế.
5. Crop/pad waveform theo duration hoặc chunk policy.
6. Tính STFT bằng cấu hình cố định.
7. Chọn magnitude/power/log hoặc complex representation.
8. Chuẩn hóa bằng thống kê train hoặc quy tắc cố định.
9. Pad/truncate spectrogram thành batch và tạo length mask.
10. Đưa vào CNN, RNN hoặc Transformer.

~~~mermaid
flowchart TD
    A["Audio file"] --> B["Decode + sample rate/channel"]
    B --> C["Resample / channel policy"]
    C --> D["Waveform crop / pad"]
    D --> E["STFT + window"]
    E --> F["Magnitude / power / log"]
    F --> G["Normalize + frame mask"]
    G --> H["Audio model"]
    H --> I["Class / event / transcript / estimate"]
~~~

### 25.1. Căn chỉnh label theo frame

Với tác vụ frame-level (ví dụ phát hiện sự kiện âm thanh theo thời gian), nhãn cần khớp timestamp của STFT. Nếu frame \(m\) có tâm tại \(mH/f_s\), có thể gán nhãn theo thời điểm tâm hoặc theo phần overlap của window với sự kiện. Hai chính sách này tạo target khác nhau ở ranh giới sự kiện.

Ví dụ sự kiện bắt đầu tại 1.000 ms và window 25 ms. Một frame có tâm 990 ms nhưng window kéo tới sau 1.000 ms có thể chứa một phần sự kiện. Gán nhãn theo tâm có thể xem frame là negative; gán nhãn theo overlap có thể xem là positive. Cần chọn quy tắc và dùng nhất quán khi đánh giá.

### 25.2. Padding spectrogram

Khi batch các clip có số frame khác nhau, thường pad theo trục time. Cần:

- Lưu `frame_lengths` thật trước padding.
- Tạo mask để loss/attention bỏ qua frame padding.
- Không tính normalization statistics trên vùng padding.
- Đảm bảo model không coi PAD spectrogram là âm thanh thực.

Nếu dùng CNN với pooling theo time, chiều dài hợp lệ thay đổi qua các layer; mask cần được cập nhật hoặc dùng pooling/aggregation có xét length.

## 26. Augmentation trên spectrogram

Một số augmentation thường gặp:

- **Time masking:** che một dải frame liên tiếp.
- **Frequency masking:** che một dải frequency bins.
- **Time shift/crop:** dịch hoặc cắt vùng thời gian.
- **SpecAugment:** kết hợp time/frequency masking và có thể time warping.
- **Gain perturbation:** thay đổi biên độ waveform trước STFT.
- **Noise/reverb augmentation:** thêm nhiễu hoặc mô phỏng môi trường trước STFT.

Time/frequency masking làm mô hình bớt phụ thuộc vào một vùng phổ cụ thể, nhưng mask quá rộng có thể xóa mất sự kiện ngắn hoặc formant quan trọng. Với task timestamp/frame-level, time shift/crop phải biến đổi nhãn tương ứng.

Augmentation waveform (noise, pitch shift, time stretch) thường tạo biến đổi vật lý/âm học khác với việc che spectrogram. Chọn theo invariance thực tế mà model cần học.

## 27. Kiểm tra chất lượng STFT

Trước khi train, nên kiểm tra:

1. Sample rate và số channel có đúng metadata không.
2. Nyquist và frequency range có phù hợp tác vụ không.
3. Window/hop/n_fft có đúng đơn vị thời gian không.
4. Spectrogram có shape dự kiến và frame count đúng không.
5. Magnitude/log magnitude không chứa NaN/Inf.
6. Vùng silence có mức năng lượng hợp lý.
7. Tone test xuất hiện gần đúng frequency bin dự kiến.
8. STFT/ISTFT có tái tạo waveform trong sai số mong đợi không.
9. Label timestamp có khớp quy ước center/frame support không.
10. Train và inference dùng cùng preprocessing.

### 27.1. Tone test

Với sin 1 kHz, sample rate 16 kHz và `n_fft=512`:

\[
k=\frac{fN}{f_s}
=\frac{1000\times512}{16000}=32.
\]

Năng lượng tone lý tưởng tập trung quanh bin 32, nhưng window, phase, frame alignment và tần số không khớp bin có thể làm năng lượng trải ra lân cận. Tone test giúp phát hiện sai sample rate, trục tần số hoặc cấu hình FFT.

### 27.2. Kiểm tra STFT/ISTFT

Tính:

\[
e_{\max}=\max_n|x[n]-\hat x[n]|.
\]

Và RMSE:

\[
\operatorname{RMSE}=
\sqrt{\frac1N\sum_n(x[n]-\hat x[n])^2}.
\]

Với STFT phức đầy đủ và cấu hình hợp lệ, sai số nên nhỏ theo dtype và backend. Nếu sai số lớn, kiểm tra window, `center`, padding, normalization, `length`, hop và việc có làm mất phase hay không.

## 28. Những lỗi thường gặp khi dùng STFT

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhầm Hz với kHz | Tần số và Nyquist sai 1.000 lần | Lưu sample rate bằng Hz |
| Đổi metadata mà không resample | Tốc độ/thời lượng/cao độ bị diễn giải sai | Resample waveform bằng filter |
| Giữ `win_length` cố định khi đổi sample rate | Thời lượng frame thay đổi | Tính số mẫu từ milliseconds |
| Nghĩ tăng `n_fft` luôn tăng độ phân giải thực | Nhầm nội suy bin với thông tin mới | Xét window duration và main lobe |
| Dùng rectangular mà không cân nhắc leakage | Sidelobes có thể làm phổ loang | Thử Hann/Hamming/Blackman |
| Dùng hop quá lớn | Bỏ lỡ sự kiện ngắn, timing thô | Giảm hop và đo compute |
| Dùng frame quá ngắn cho tần số thấp | Không đủ chu kỳ để phân biệt tone | Tăng window hoặc dùng multi-resolution |
| Quên window function | Thư viện có thể dùng rectangular mặc định | Truyền window tường minh |
| Nhầm magnitude với power | Scale và dynamic range khác | Ghi rõ phép biến đổi |
| Dùng log mà không epsilon/floor | `log(0)` thành âm vô hạn | Clamp hoặc cộng epsilon |
| So dB không cùng reference | Mức phổ không so sánh được | Thống nhất reference/normalization |
| Nhầm `center=True` với `False` | Frame count/timestamp lệch | Cố định center và quy ước frame |
| Dùng centered STFT cho streaming zero-lookahead | Cần dữ liệu tương lai | Dùng causal framing hoặc tính latency |
| Chỉ giữ magnitude nhưng muốn inverse chính xác | Thiếu phase | Giữ complex STFT hoặc ước lượng phase |
| Không kiểm tra NOLA | ISTFT không tái tạo hợp lệ | Kiểm tra window/hop và reconstruction |
| Pad spectrogram mà không mask | PAD ảnh hưởng loss/attention | Lưu frame lengths và mask |
| Augmentation làm lệch label timestamp | Model học target sai thời điểm | Biến đổi nhãn đồng bộ |
| Downmix stereo không kiểm tra phase | Có thể triệt tiêu tín hiệu | Kiểm tra channel correlation/phase |

## 29. Quy trình chọn cấu hình STFT

1. Xác định modality, sample rate và băng thông tín hiệu.
2. Xác định sự kiện ngắn nhất cần phát hiện và tần số thấp nhất cần phân giải.
3. Chọn frame duration và hop duration theo mục tiêu thời gian.
4. Chuyển milliseconds thành sample counts theo \(f_s\).
5. Chọn window function; bắt đầu với Hann nếu chưa có yêu cầu khác.
6. Chọn FFT size để có frequency grid phù hợp, không nhầm zero-padding với độ phân giải thật.
7. Quy định `center`, padding và timestamp.
8. Chọn magnitude/power/log/complex và normalization.
9. Kiểm tra tone, silence, frame count, NOLA và reconstruction.
10. Đánh giá trên validation với metric task và latency thực tế.
11. Khóa cấu hình/preprocessing trước test và triển khai.

## 30. Bài tập thực hành

### Bài A — Thời lượng frame và hop

Waveform có sample rate \(f_s=16.000\) Hz. Chọn `win_length=400` và `hop_length=160`.

1. Tính thời lượng window theo ms.
2. Tính khoảng thời gian giữa hai frame theo ms.
3. Tính số mẫu overlap và tỷ lệ overlap.
4. Nếu cần giữ window 25 ms ở 48 kHz, cần bao nhiêu mẫu?

### Bài B — Frequency bins

Với \(f_s=16.000\) Hz và `n_fft=512`:

1. Tính bin spacing \(\Delta f\).
2. Tính số bins one-sided.
3. Bin \(k=32\) tương ứng tần số nào?
4. Vì sao tăng `n_fft` bằng zero-padding không đảm bảo phân biệt được hai tone gần nhau hơn?

### Bài C — Frame count

Waveform dài 1 giây ở 16 kHz, `n_fft=512`, `hop_length=160`.

1. Tính số frame khi `center=False`.
2. Tính số frame khi `center=True`, giả sử pad 256 mẫu mỗi bên.
3. Giải thích vì sao hai kết quả khác nhau.

### Bài D — Windowing và spectral leakage

Một tone sin không nằm đúng FFT bin được cắt bằng rectangular window.

1. Vì sao năng lượng xuất hiện ở nhiều bins?
2. Hann window giúp gì?
3. Đánh đổi của main-lobe width là gì?
4. Khi cần phân biệt hai tone rất gần nhau, ngoài window còn cần xem yếu tố nào?

### Bài E — Magnitude, power và dB

Một STFT bin có magnitude \(|X|=0.1\), reference bằng 1.

1. Power là bao nhiêu?
2. Magnitude dB là bao nhiêu?
3. Power dB là bao nhiêu?
4. Vì sao cần epsilon/floor khi log?

### Bài F — Streaming và frame alignment

Một hệ thống dùng window 25 ms, hop 10 ms, sample rate 16 kHz và muốn phát kết quả cho từng frame ngay khi có thể.

1. Nếu frame timestamp đặt ở tâm và dùng centered STFT, cần lookahead xấp xỉ bao nhiêu ms?
2. `center=False` thay đổi điều gì?
3. Nêu một nguyên nhân khiến timestamp nhãn bị lệch so với feature.

### Bài G — Thiết kế pipeline audio classifier

Một nhóm xây mô hình phân loại 10 loại âm thanh, file ghi âm có thể là mono/stereo, sample rate 16/44.1/48 kHz và thời lượng khác nhau.

Hãy đề xuất:

1. Quy tắc resample và channel handling.
2. Cấu hình STFT baseline.
3. Cách pad/mask batch.
4. Biểu diễn đầu vào cho CNN.
5. Các kiểm tra cần chạy trước train và khi inference.

## 31. Tự đối chiếu

**Bài A:** Window \(400/16000=0.025\) s = 25 ms. Hop \(160/16000=0.01\) s = 10 ms. Overlap \(400-160=240\) mẫu, tỷ lệ \(240/400=60\%\). Ở 48 kHz, 25 ms cần \(0.025\times48000=1200\) mẫu.

**Bài B:** \(\Delta f=16000/512=31.25\) Hz. One-sided bins \(512/2+1=257\). Bin 32 là \(32\times31.25=1000\) Hz. Zero-padding làm lưới tần số dày hơn nhưng không tăng thời lượng quan sát; khả năng phân biệt phụ thuộc window duration và main-lobe width.

**Bài C:** Không center: \(\lfloor(16000-512)/160\rfloor+1=97\) frame. Center với 256 mẫu padding mỗi bên: \(\lfloor16000/160\rfloor+1=101\) frame. Center thêm ngữ cảnh padding ở hai biên để frame được căn quanh timestamp, nên số frame tăng.

**Bài D:** Cắt một tone hữu hạn tạo gián đoạn biên khi DFT xem frame như tuần hoàn; phổ bị rò sang nhiều bins. Hann giảm trọng số hai đầu, làm sidelobes thấp hơn. Đổi lại main lobe rộng hơn, có thể làm hai tone gần nhau khó tách. Cần xem thêm thời lượng frame, sample rate và khoảng cách tần số của hai tone.

**Bài E:** Power \(=0.1^2=0.01\). Magnitude dB \(=20\log_{10}(0.1)=-20\) dB. Power dB \(=10\log_{10}(0.01)=-20\) dB. Epsilon/floor tránh log zero và giá trị âm vô hạn ở bins không có năng lượng.

**Bài F:** Lookahead xấp xỉ nửa window = 12.5 ms khi timestamp đặt ở tâm; implementation cụ thể còn phụ thuộc `n_fft`, padding và căn window. `center=False` không pad đối xứng và frame bắt đầu ở vị trí xác định; cần đủ dữ liệu của frame trước khi phát kết quả. Timestamp có thể lệch nếu nhãn được gán theo đầu frame nhưng feature được xem là đại diện cho tâm frame, hoặc ngược lại.

**Bài G:** Resample mọi file về sample rate đích (ví dụ 16 kHz) bằng bộ lọc đúng, không đổi metadata đơn thuần; quyết định giữ stereo hay downmix sau khi kiểm tra phase. Dùng Hann, window 25 ms, hop 10 ms, FFT size 512 làm baseline. Pad theo frame dimension, giữ frame lengths/mask; CNN input `[B,1,F,T]`. Kiểm tra sample rate, channels, file lỗi, frame count, NaN/Inf, tone test, STFT/ISTFT, normalization và preprocessing đồng nhất train/inference.

## 32. Ghi nhớ

- STFT chia waveform thành các frame chồng lấn, nhân window rồi tính FFT để theo dõi tần số theo thời gian.
- `win_length` quyết định khoảng thời gian được quan sát; `hop_length` quyết định khoảng cách giữa frame; `n_fft` quyết định lưới frequency bins.
- Bin spacing là \(f_s/n_{\mathrm{fft}}\), nhưng zero-padding không tạo thêm thông tin hay tự tăng độ phân giải thực.
- Window Hann/Hamming giảm spectral leakage; đổi lại main lobe rộng hơn và biên độ cần được hiểu theo normalization.
- Magnitude, power, log magnitude, dB và complex STFT là các biểu diễn khác nhau; phase cần thiết cho tái tạo waveform chính xác.
- `center=True` ảnh hưởng frame count, timestamp và lookahead; streaming cần chọn căn frame phù hợp.
- STFT/ISTFT cần window/hop tương thích và điều kiện overlap-add/NOLA; hãy đo reconstruction error.
- Resampling phải thay đổi waveform bằng bộ lọc, không chỉ thay metadata sample rate.
- Khi dùng spectrogram làm input model, giữ đúng trục time/frequency, frame lengths, padding masks và normalization.
- Cấu hình STFT cần được đánh giá theo tác vụ, chất lượng, chi phí và latency thực tế.

STFT biến waveform thành biểu diễn thời gian–tần số có thể dùng trực tiếp trong nhiều mô hình âm thanh. Chất lượng biểu diễn phụ thuộc cách chọn frame, window, hop, FFT và căn chỉnh. Khi các quy ước này được định nghĩa rõ và giữ nhất quán từ dữ liệu đến inference, spectrogram mới phản ánh đúng sự kiện âm thanh mà mô hình cần học.
