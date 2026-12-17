# Biểu diễn âm thanh bằng thống kê phổ, MFCC và đặc trưng theo khung

Âm thanh là tín hiệu thay đổi theo thời gian. Một tệp ghi âm có thể chứa hàng nghìn đến hàng triệu mẫu số, nhưng mô hình học máy cổ điển thường cần một bảng đặc trưng có kích thước cố định để phân loại hoặc dự đoán. Vì vậy, ta thường chia tín hiệu thành các đoạn ngắn, phân tích nội dung tần số trong từng đoạn và biến chúng thành **đặc trưng theo khung (frame-level features)**. Sau đó, tùy bài toán, ta giữ chuỗi đặc trưng theo thời gian hoặc tổng hợp chúng thành một vector đại diện cho cả đoạn ghi âm.

Ba nhóm biểu diễn quan trọng trong xử lý âm thanh là:

- **Thống kê phổ (spectral features):** mô tả năng lượng và hình dạng phổ như spectral centroid, bandwidth, rolloff, flatness.
- **MFCC (Mel-Frequency Cepstral Coefficients):** mô tả bao phổ trên thang Mel bằng các hệ số cepstral.
- **Đặc trưng theo khung:** tính các đại lượng như RMS energy, zero-crossing rate, spectral features và MFCC trên từng cửa sổ thời gian ngắn.

Trong module AI_MACHINE_LEARNING, người học chuyển yêu cầu thực tế như phân loại tiếng nói, nhận diện âm thanh môi trường hoặc phát hiện một sự kiện thành bài toán học máy phù hợp; sau đó chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình cổ điển, phân tích sai số và khả năng khái quát hóa. Các biểu diễn trong bài giúp chuyển tín hiệu âm thanh thô thành đầu vào có cấu trúc cho quy trình đó. Việc chọn đúng cửa sổ, bước nhảy, thang tần số, cách tổng hợp và cách chia dữ liệu ảnh hưởng trực tiếp đến chất lượng dự đoán cũng như khả năng khái quát hóa.

Sau bài học, người học có thể:

1. Giải thích vì sao âm thanh thường được chia thành các khung ngắn trước khi trích xuất đặc trưng.
2. Đọc hiểu sampling rate, frame length, hop length, window và STFT.
3. Tính và diễn giải spectral centroid, bandwidth, rolloff, flatness, RMS và zero-crossing rate.
4. Mô tả pipeline Mel spectrogram và MFCC.
5. Phân biệt đặc trưng theo khung với đặc trưng tổng hợp theo clip.
6. Trích xuất thống kê phổ và MFCC bằng Python với librosa.
7. Tổ chức train/test theo người nói, nguồn ghi âm hoặc phiên thu để tránh rò rỉ dữ liệu.

## 1. Từ tín hiệu âm thanh đến đặc trưng

Âm thanh số là một dãy mẫu:

\[
x[0],x[1],\ldots,x[N-1].
\]

Mỗi mẫu biểu diễn biên độ tín hiệu tại một thời điểm. Nếu sampling rate là \(f_s\) mẫu/giây, thời điểm của mẫu thứ \(n\) là:

\[
t_n=\frac{n}{f_s}.
\]

Ví dụ, âm thanh lấy mẫu ở 16.000 Hz có 16.000 mẫu trong một giây. Với tín hiệu dài 10 giây, số mẫu mono xấp xỉ 160.000.

### 1.1. Sampling rate và Nyquist

**Sampling rate** quyết định tần suất lấy mẫu. Theo định lý lấy mẫu Nyquist–Shannon, để biểu diễn một tín hiệu giới hạn băng thông ở \(f_{\max}\), sampling rate phải lớn hơn \(2f_{\max}\), đồng thời cần bộ lọc chống aliasing trước khi giảm sampling rate.

- Âm thanh giọng nói thường được xử lý ở 16 kHz hoặc 22,05 kHz trong nhiều pipeline.
- Âm thanh nhạc hoặc môi trường có thể cần dải tần rộng hơn.
- Không thể khôi phục thành phần tần số đã bị loại bỏ khi resample xuống sampling rate thấp.

Nếu trộn các tệp có sampling rate khác nhau, cần resample về một mức thống nhất bằng thư viện xử lý tín hiệu. Chỉ đổi con số metadata sr mà không resample các mẫu sẽ làm sai thời lượng và trục tần số.

### 1.2. Mono và stereo

Một bản ghi stereo có hai kênh trái/phải. Nhiều bài toán phân loại âm thanh chỉ cần tín hiệu mono; có thể chuyển đổi bằng cách lấy trung bình các kênh. Tuy nhiên, nếu vị trí nguồn âm hoặc hướng không gian là tín hiệu quan trọng, việc gộp kênh sẽ làm mất thông tin và nên giữ đặc trưng đa kênh.

### 1.3. Biên độ và chuẩn hóa

Biên độ waveform có thể phụ thuộc khoảng cách microphone, gain ghi âm và thiết bị. Chuẩn hóa biên độ toàn clip có thể giảm ảnh hưởng mức thu, nhưng cũng có thể xóa thông tin về độ lớn âm thanh nếu độ lớn mang ý nghĩa nghiệp vụ.

Không đồng nhất:

- **Chuẩn hóa waveform:** thay đổi biên độ tín hiệu trước khi trích xuất.
- **Chuẩn hóa đặc trưng:** scale các cột đặc trưng sau khi trích xuất, thường bằng StandardScaler.

Các thống kê scale phải được fit trên train và áp dụng lên validation/test thông qua pipeline để tránh leakage.

## 2. Chia âm thanh thành khung và STFT

Âm thanh thay đổi theo thời gian. Một phép Fourier trên toàn clip chỉ cho biết các tần số xuất hiện trong cả đoạn, nhưng không cho biết chúng xuất hiện lúc nào. **Short-Time Fourier Transform (STFT)** giải quyết vấn đề này bằng cách phân tích phổ trên các cửa sổ ngắn liên tiếp.

### 2.1. Frame length và hop length

Hai tham số cơ bản:

- **Frame length \(L\):** số mẫu trong một khung.
- **Hop length \(H\):** số mẫu dịch chuyển từ khung này sang khung tiếp theo.

Nếu \(L=2048\), \(H=512\), \(f_s=22050\) Hz:

\[
\text{frame duration}=\frac{2048}{22050}\approx92{,}9\text{ ms},
\]

\[
\text{hop duration}=\frac{512}{22050}\approx23{,}2\text{ ms}.
\]

Các khung chồng lấp nhau vì \(H<L\). Chồng lấp giúp theo dõi tín hiệu mượt hơn theo thời gian, nhưng làm tăng số khung và chi phí tính toán.

### 2.2. Window function

Trước khi tính Fourier, mỗi khung thường được nhân với một **window** như Hann:

\[
x_m[n]=x[n+mH]w[n],\quad 0\le n<L.
\]

Window giảm hiện tượng spectral leakage do cắt một đoạn tín hiệu hữu hạn. Hann window giảm biên ở hai đầu khung, giúp giảm gián đoạn khi phân tích phổ.

### 2.3. Short-Time Fourier Transform

STFT của khung thứ \(m\) tại bin tần số \(k\) có thể viết:

\[
X(m,k)=\sum_{n=0}^{L-1}
x[n+mH]w[n]e^{-j2\pi kn/L}.
\]

Từ STFT, ta có:

- **Magnitude spectrum:** \(|X(m,k)|\), độ lớn phổ.
- **Power spectrum:** \(|X(m,k)|^2\), bình phương độ lớn phổ.
- **Spectrogram:** biểu diễn magnitude hoặc power theo thời gian và tần số.

Tần số tại bin \(k\) là:

\[
f_k=\frac{k f_s}{L}.
\]

Khoảng cách giữa hai bin liên tiếp là \(\Delta f=f_s/L\). Tăng frame length làm độ phân giải tần số tốt hơn nhưng cửa sổ bao phủ khoảng thời gian dài hơn, có thể làm mờ biến đổi nhanh. Giảm frame length giúp theo dõi sự kiện ngắn nhưng độ phân giải tần số giảm.

### 2.4. Đánh đổi thời gian và tần số

| Thay đổi | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Tăng frame length | Phân giải tần số tốt hơn | Khó định vị sự kiện rất ngắn |
| Giảm frame length | Bắt biến đổi nhanh | Phân giải tần số thấp hơn |
| Giảm hop length | Nhiều khung, theo dõi thời gian dày hơn | Tăng chi phí tính toán |
| Tăng hop length | Ít khung, tính nhanh hơn | Có thể bỏ qua biến đổi ngắn |

Không có bộ tham số tối ưu cho mọi loại âm thanh. Tiếng nói, tiếng vỗ tay, tiếng động cơ và nhạc có cấu trúc thời gian/tần số khác nhau; cần chọn frame/hop theo đặc tính sự kiện và mục tiêu dự đoán.

## 3. Các thống kê phổ quan trọng

Các thống kê phổ thường được tính **riêng trên từng khung** từ magnitude hoặc power spectrum. Chúng nén một phổ thành một hoặc vài con số dễ đưa vào mô hình.

### 3.1. Spectral centroid

**Spectral centroid** là trọng tâm phổ, thường được diễn giải như độ sáng phổ. Với magnitude \(M_k=|X(k)|\):

\[
C=\frac{\sum_k f_k M_k}{\sum_k M_k}.
\]

Centroid cao thường cho biết năng lượng phổ tập trung nhiều hơn ở tần số cao; centroid thấp thường gắn với âm trầm hoặc phổ tối hơn. Nó không phải là pitch cơ bản và cũng không cho biết riêng tần số cao nhất.

Ví dụ, tiếng cymbal thường có centroid cao hơn tiếng trống bass. Nhưng centroid cũng thay đổi theo âm lượng, microphone, equalization và nhiễu.

### 3.2. Spectral bandwidth

**Spectral bandwidth** đo độ phân tán phổ quanh centroid. Một dạng thường dùng:

\[
B=\sqrt{
\frac{\sum_k (f_k-C)^2M_k}
{\sum_k M_k}
}.
\]

Bandwidth lớn nghĩa là phổ trải rộng trên nhiều vùng tần số; bandwidth nhỏ nghĩa là phổ tập trung hơn quanh centroid. Cần lưu ý thư viện có thể cho phép thay đổi số mũ hoặc cách chuẩn hóa bandwidth.

### 3.3. Spectral rolloff

**Spectral rolloff** là tần số mà dưới nó chứa một tỷ lệ nhất định của tổng magnitude phổ. Ví dụ, với roll-percent 0,85, rolloff là tần số \(f_r\) sao cho:

\[
\sum_{f_k\le f_r}M_k
\ge 0{,}85\sum_k M_k.
\]

Rolloff giúp mô tả phần đuôi tần số cao. Giá trị roll-percent cần được ghi rõ khi so sánh kết quả; 0,85 và 0,95 tạo ra các đại lượng khác nhau.

### 3.4. Spectral flatness

**Spectral flatness** so sánh trung bình nhân với trung bình cộng của phổ không âm:

\[
F=\frac{
\left(\prod_{k=1}^{K}P_k\right)^{1/K}
}{
\frac{1}{K}\sum_{k=1}^{K}P_k
},
\]

trong đó \(P_k\) là các giá trị phổ dương, thường là power hoặc magnitude đã xử lý theo cấu hình. Giá trị gần 1 biểu thị phổ tương đối phẳng, giống nhiễu; giá trị nhỏ biểu thị năng lượng tập trung ở một số vùng tần số, giống âm có tính tonal hơn.

Trong tính toán thực tế cần xử lý giá trị 0 bằng epsilon hoặc cơ chế ổn định số của thư viện để tránh log/mean geometric không xác định.

### 3.5. RMS energy

**Root Mean Square (RMS)** đo mức năng lượng trung bình theo khung:

\[
RMS=\sqrt{\frac{1}{L}\sum_{n=0}^{L-1}x_m[n]^2}.
\]

RMS cao thường biểu thị khung âm thanh mạnh hơn. RMS không mô tả nội dung tần số; hai âm thanh có thể có RMS giống nhau nhưng phổ rất khác nhau.

### 3.6. Zero-crossing rate

**Zero-crossing rate (ZCR)** đo tỷ lệ lần tín hiệu đổi dấu giữa các mẫu liên tiếp trong khung. Một dạng biểu diễn:

\[
ZCR=\frac{1}{2L}
\sum_{n=1}^{L-1}
\left|\operatorname{sgn}(x[n])-\operatorname{sgn}(x[n-1])\right|.
\]

ZCR có thể cao hơn với tín hiệu nhiều thành phần tần số cao hoặc nhiễu, và thấp hơn với tín hiệu biến thiên chậm. Nó nhạy với noise, mức âm lượng và cách xử lý giá trị đúng bằng 0; không nên dùng riêng ZCR để phân loại giọng nói hay âm thanh.

### 3.7. Spectral contrast

**Spectral contrast** chia phổ thành các dải và so sánh đỉnh với vùng nền trong từng dải. Nó giúp mô tả sự khác nhau giữa các vùng phổ có đỉnh rõ và vùng nền tương đối phẳng. Đặc trưng này có thể hữu ích trong phân loại nhạc hoặc môi trường, nhưng phụ thuộc số dải, cách chia tần số và tham số percentile.

### 3.8. Tóm tắt cách đọc

| Đặc trưng | Câu hỏi nó giúp trả lời | Giới hạn cần nhớ |
| --- | --- | --- |
| Spectral centroid | Phổ nghiêng về vùng tần số thấp hay cao? | Không đồng nghĩa pitch |
| Spectral bandwidth | Phổ trải rộng đến mức nào? | Phụ thuộc centroid và weighting |
| Spectral rolloff | Phần lớn phổ nằm dưới tần số nào? | Phụ thuộc roll-percent |
| Spectral flatness | Phổ giống tonal hay noise-like? | Phụ thuộc power/magnitude và epsilon |
| RMS | Khung có mức năng lượng bao nhiêu? | Không mô tả cấu trúc tần số |
| ZCR | Tín hiệu đổi dấu thường xuyên đến đâu? | Nhạy với nhiễu và sampling |
| Spectral contrast | Đỉnh phổ nổi bật so với nền đến mức nào? | Phụ thuộc cách chia dải |

## 4. Mel spectrogram và MFCC

Phổ tuyến tính chia trục tần số thành các bin có khoảng cách Hz bằng nhau. Tuy nhiên, cảm nhận độ cao âm của con người không tuyến tính theo Hz: độ phân giải cảm nhận thường dày hơn ở vùng tần số thấp. Thang **Mel** là một cách mô phỏng gần đúng quan hệ cảm nhận này.

### 4.1. Thang Mel

Một công thức thường dùng:

\[
m=2595\log_{10}\left(1+\frac{f}{700}\right),
\]

trong đó \(f\) là tần số Hz và \(m\) là giá trị Mel. Có nhiều biến thể gần đúng; điểm quan trọng là các bộ lọc Mel có khoảng cách gần đều trên thang Mel, không đều trên thang Hz.

### 4.2. Mel filter bank

Quy trình:

1. Tính STFT và power spectrum.
2. Đặt một dãy bộ lọc tam giác chồng lấp trên trục tần số theo thang Mel.
3. Tính tổng năng lượng có trọng số trong từng bộ lọc.
4. Thu được Mel spectrogram theo thời gian.

Nếu dùng \(M\) bộ lọc Mel, mỗi khung được biểu diễn bằng \(M\) giá trị năng lượng Mel. Số bộ lọc, fmin, fmax và frame/hop đều ảnh hưởng vector thu được.

### 4.3. Log Mel energy

Năng lượng Mel thường được chuyển sang log:

\[
L_m=\log(E_m+\epsilon),
\]

hoặc chuyển sang dB. Phép log nén dải động và làm các thay đổi tương đối dễ biểu diễn hơn. Giá trị epsilon giúp tránh log của 0.

### 4.4. Discrete Cosine Transform và MFCC

**Mel-Frequency Cepstral Coefficients (MFCC)** được tạo bằng cách áp dụng Discrete Cosine Transform (DCT) lên log Mel energies. Một dạng:

\[
c_r=\sum_{m=1}^{M}L_m
\cos\left[\frac{\pi r}{M}\left(m-\frac12\right)\right],
\]

với các hệ số chuẩn hóa tùy quy ước DCT. MFCC giữ một số hệ số đầu, thường 12 hoặc 13 hệ số, để mô tả hình dạng bao phổ gọn hơn.

MFCC thường dùng trong nhận dạng tiếng nói, phân loại âm thanh và nhận dạng người nói cổ điển. Nó mô tả đặc điểm phổ ngắn hạn, không trực tiếp mã hóa toàn bộ ngữ điệu, ngữ nghĩa hoặc cấu trúc thời gian dài.

### 4.5. Hệ số c0 và số MFCC

Hệ số đầu tiên thường liên quan đến mức năng lượng log tổng quát của các dải Mel; một số pipeline giữ c0, một số loại bỏ hoặc thay bằng log-energy riêng. Cần ghi rõ cấu hình khi tái lập thí nghiệm.

Giữ nhiều MFCC hơn có thể mô tả chi tiết phổ hơn, nhưng cũng tăng số chiều và có thể giữ lại nhiễu. Số hệ số nên được chọn theo dữ liệu, mô hình và validation, không có con số mặc định phù hợp cho mọi tác vụ.

### 4.6. Delta và delta-delta

MFCC theo khung mô tả hình dạng phổ tại một thời điểm. **Delta coefficients** xấp xỉ tốc độ thay đổi của MFCC theo thời gian; **delta-delta** mô tả thay đổi bậc hai:

- MFCC: đặc trưng tĩnh của khung.
- Delta: xu hướng thay đổi giữa các khung lân cận.
- Delta-delta: độ thay đổi của xu hướng.

Các đặc trưng này giúp mô hình nhận được một phần thông tin động mà không cần xử lý trực tiếp waveform. Chúng cần đủ số khung lân cận; clip quá ngắn có thể không đáp ứng kích thước cửa sổ tính delta.

## 5. Đặc trưng theo khung và đặc trưng theo clip

Kết quả trích xuất thường có dạng ma trận:

\[
F\in\mathbb{R}^{d\times T},
\]

trong đó \(d\) là số loại đặc trưng và \(T\) là số khung. Mỗi cột là một thời điểm khung; mỗi hàng là một đặc trưng.

### 5.1. Frame-level features

Ví dụ, với MFCC 13 hệ số, mỗi khung có vector:

\[
\mathbf f_t=[c_0(t),c_1(t),\ldots,c_{12}(t)].
\]

Một clip dài 4 giây có thể tạo ra hàng trăm vector như vậy. Dữ liệu frame-level giữ lại diễn biến theo thời gian và phù hợp với tác vụ cần xác định **khi nào** sự kiện xảy ra, chẳng hạn phát hiện tiếng còi hoặc phân đoạn lời nói.

### 5.2. Tổng hợp clip-level bằng thống kê

Nếu bài toán chỉ cần một nhãn cho cả clip, có thể tổng hợp mỗi đặc trưng theo thời gian:

- Mean: mức trung bình.
- Standard deviation: độ biến thiên.
- Median và quantile: phân phối bền vững hơn với ngoại lệ.
- Minimum/maximum: phạm vi.
- Slope hoặc chênh lệch đầu-cuối: xu hướng theo thời gian.

Ví dụ, một clip có spectral centroid theo ba khung là 400, 700 và 900 Hz. Mean là:

\[
\bar C=\frac{400+700+900}{3}=666{,}7\text{ Hz}.
\]

Standard deviation tổng thể xấp xỉ 205,5 Hz. Hai con số này mô tả mức centroid điển hình và độ thay đổi giữa các khung, nhưng không cho biết chính xác thứ tự 400 → 700 → 900 Hz.

### 5.3. Mất thông tin khi tổng hợp

Hai clip có thể có cùng mean và standard deviation nhưng trình tự âm thanh khác nhau. Một clip có tiếng động lớn ở đầu, clip khác có tiếng động lớn ở cuối vẫn có thể có các thống kê tổng hợp giống nhau.

Vì vậy:

- Phân loại toàn clip: mean/std/quantile thường là baseline hữu ích.
- Phát hiện sự kiện hoặc phân đoạn: giữ frame-level sequence, dùng cửa sổ trượt hoặc mô hình chuỗi.
- Phân loại có cấu trúc thời gian quan trọng: cân nhắc chia clip thành các đoạn, thêm thống kê theo từng vùng hoặc dùng mô hình chuỗi.

Không nên tổng hợp quá sớm nếu thời điểm và thứ tự của âm thanh mang thông tin cho nhãn.

## 6. Chọn tham số trích xuất

| Tham số | Vai trò | Cách cân nhắc |
| --- | --- | --- |
| Sampling rate | Dải tần có thể biểu diễn | Theo băng thông âm thanh và thiết bị |
| Frame length / n_fft | Độ dài cửa sổ phân tích | Cân bằng độ phân giải thời gian/tần số |
| Hop length | Khoảng cách giữa khung | Nhỏ hơn tạo nhiều khung hơn |
| Window | Giảm spectral leakage | Hann là lựa chọn phổ biến |
| n_mels | Số bộ lọc Mel | Nhiều bộ lọc tăng độ chi tiết và số chiều |
| n_mfcc | Số hệ số cepstral giữ lại | Chọn theo dữ liệu và validation |
| fmin, fmax | Dải tần dùng trong Mel | Phù hợp loại nguồn âm và sampling rate |
| roll_percent | Ngưỡng rolloff | Ghi rõ khi so sánh |
| Aggregation | Cách gộp frame thành clip | Mean/std/quantile hoặc giữ chuỗi |

### 6.1. Thống nhất cấu hình

Khi so sánh mô hình, cần giữ cách trích xuất nhất quán giữa train, validation, test và inference. Nếu thay đổi sampling rate, n_fft, hop length hoặc số MFCC, đặc trưng đầu vào đã thay đổi về định nghĩa.

### 6.2. Kiểm tra clip ngắn và im lặng

Clip ngắn hơn frame length có thể cần padding hoặc cấu hình frame khác; cần quy định cách xử lý để không tạo ra đặc trưng không nhất quán. Clip im lặng có thể có spectral centroid không ổn định do tổng magnitude gần 0. Hãy phát hiện clip rỗng/im lặng, dùng epsilon theo định nghĩa của thư viện và ghi nhận tỷ lệ clip bị loại hoặc xử lý.

### 6.3. Chuẩn hóa đặc trưng sau trích xuất

Các đặc trưng có đơn vị và thang đo khác nhau: centroid tính Hz, RMS không đơn vị theo biên độ chuẩn hóa, MFCC có thang log. Mô hình như SVM, kNN và Logistic Regression thường cần scaling. Fit scaler trên train, sau đó dùng cùng scaler cho validation/test.

## 7. Thực hành Python với librosa

Ví dụ dưới đây trích xuất thống kê phổ, RMS, ZCR, MFCC và delta MFCC cho từng tệp âm thanh. Các đặc trưng theo khung được tổng hợp thành mean và standard deviation để tạo một vector cho mỗi clip.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install librosa numpy pandas scikit-learn
```

### 7.1. Đọc âm thanh và trích xuất đặc trưng

```python
from pathlib import Path

import librosa
import numpy as np


def summarize_frames(name, values, output):
    values = np.asarray(values, dtype=float).reshape(-1)
    output[f"{name}_mean"] = float(np.mean(values))
    output[f"{name}_std"] = float(np.std(values))


def extract_audio_features(
    audio_path,
    sample_rate=22050,
    n_fft=2048,
    hop_length=512,
    n_mfcc=13,
    n_mels=40,
):
    y, sr = librosa.load(
        audio_path,
        sr=sample_rate,
        mono=True,
    )

    if y.size < n_fft:
        raise ValueError(
            f"Audio is too short for n_fft={n_fft}: {audio_path}"
        )

    if np.max(np.abs(y)) == 0:
        raise ValueError(f"Silent audio clip: {audio_path}")

    features = {}

    frame_features = {
        "rms": librosa.feature.rms(
            y=y, frame_length=n_fft, hop_length=hop_length
        )[0],
        "zcr": librosa.feature.zero_crossing_rate(
            y, frame_length=n_fft, hop_length=hop_length
        )[0],
        "centroid": librosa.feature.spectral_centroid(
            y=y, sr=sr, n_fft=n_fft, hop_length=hop_length
        )[0],
        "bandwidth": librosa.feature.spectral_bandwidth(
            y=y, sr=sr, n_fft=n_fft, hop_length=hop_length
        )[0],
        "rolloff": librosa.feature.spectral_rolloff(
            y=y, sr=sr, n_fft=n_fft, hop_length=hop_length,
            roll_percent=0.85,
        )[0],
        "flatness": librosa.feature.spectral_flatness(
            y=y, n_fft=n_fft, hop_length=hop_length
        )[0],
    }

    for name, values in frame_features.items():
        summarize_frames(name, values, features)

    mfcc = librosa.feature.mfcc(
        y=y,
        sr=sr,
        n_mfcc=n_mfcc,
        n_fft=n_fft,
        hop_length=hop_length,
        n_mels=n_mels,
        fmin=20,
        fmax=sr / 2,
    )

    if mfcc.shape[1] < 9:
        raise ValueError(
            f"Not enough frames to compute delta MFCC: {audio_path}"
        )

    delta_mfcc = librosa.feature.delta(mfcc, width=9)

    for index in range(n_mfcc):
        summarize_frames(
            f"mfcc_{index}",
            mfcc[index],
            features,
        )
        summarize_frames(
            f"delta_mfcc_{index}",
            delta_mfcc[index],
            features,
        )

    return features
```

Trong ví dụ:

- librosa.load đưa các tệp về cùng sampling rate và chuyển thành mono.
- n_fft=2048 và hop_length=512 xác định độ dài phân tích và bước nhảy.
- Spectral centroid, bandwidth, rolloff, flatness, RMS và ZCR được tính theo khung.
- MFCC được tính trên Mel spectrogram; delta MFCC bổ sung thông tin biến thiên giữa các khung.
- Mean/std được tính cho từng chuỗi frame để tạo vector clip-level.

Đoạn mã chủ động báo lỗi với clip quá ngắn hoặc im lặng để người làm dữ liệu quyết định cách xử lý. Trong pipeline thực tế, nên lưu danh sách clip lỗi, kiểm tra nguyên nhân và thống nhất quy tắc padding/loại bỏ thay vì âm thầm bỏ qua.

### 7.2. Tạo bảng đặc trưng từ metadata

Giả sử có file CSV metadata với các cột audio_path, label và speaker_id. Mỗi dòng đại diện cho một clip; speaker_id dùng để giữ các clip của cùng người nói trong một partition nếu mục tiêu là tổng quát hóa sang người nói mới.

```python
import pandas as pd

metadata = pd.read_csv("audio_metadata.csv")

feature_rows = []
for audio_path in metadata["audio_path"]:
    feature_rows.append(
        extract_audio_features(Path(audio_path))
    )

feature_table = pd.DataFrame(feature_rows)
X = feature_table
y = metadata["label"]
groups = metadata["speaker_id"]

print("Feature matrix:", X.shape)
print("Label counts:")
print(y.value_counts())
print("Number of speakers:", groups.nunique())
```

Không đưa audio_path, speaker_id, tên file hoặc mã ghi âm vào feature matrix theo mặc định. Chúng là metadata để truy vết và chia dữ liệu; một mã file có thể vô tình mã hóa nhãn, thời gian hoặc nguồn thu.

### 7.3. Chia train/test theo người nói

Nếu mục tiêu là dự đoán cho người nói mới, không để clip của cùng một người xuất hiện ở cả train và test:

```python
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import (
    balanced_accuracy_score,
    classification_report,
    f1_score,
)

splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.20,
    random_state=42,
)

train_idx, test_idx = next(
    splitter.split(X, y, groups=groups)
)

X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
train_groups = groups.iloc[train_idx]
test_groups = groups.iloc[test_idx]

assert set(train_groups).isdisjoint(set(test_groups))

print("Train labels:")
print(y_train.value_counts(normalize=True))
print("Test labels:")
print(y_test.value_counts(normalize=True))

model = make_pipeline(
    StandardScaler(),
    SVC(kernel="rbf", class_weight="balanced"),
)
model.fit(X_train, y_train)

predictions = model.predict(X_test)
print("Balanced accuracy:",
      balanced_accuracy_score(y_test, predictions))
print("Macro F1:", f1_score(
    y_test, predictions, average="macro"
))
print(classification_report(y_test, predictions))
```

GroupShuffleSplit giữ nhóm tách biệt nhưng không bảo đảm tỷ lệ lớp giống nhau giữa train/test. Sau khi chia cần kiểm tra số lượng nhóm và phân phối nhãn; nếu một lớp bị thiếu trong một partition, cần thiết kế lại cách chia, thu thập thêm nhóm hoặc dùng chiến lược stratified group phù hợp. Không được chuyển về random split theo dòng chỉ để có bảng tỷ lệ đẹp.

Nếu mục tiêu là nhận diện âm thanh mới từ **cùng người nói đã biết**, cách chia theo người nói có thể quá nghiêm ngặt; khi đó cần mô phỏng đúng tình huống triển khai và ngăn các đoạn cắt từ cùng bản ghi gốc rơi vào hai tập nếu điều đó gây rò rỉ.

## 8. Phân tích và kiểm tra đặc trưng

Sau khi trích xuất, cần kiểm tra chất lượng vector đặc trưng trước khi huấn luyện:

1. **Kích thước:** mọi clip có cùng số cột và cùng thứ tự đặc trưng không?
2. **Giá trị không hợp lệ:** có NaN, infinity, vector toàn 0 hoặc giá trị cực đoan không?
3. **Phân phối:** centroid, RMS, flatness và MFCC có phân phối khác thường theo thiết bị/nguồn không?
4. **Tương quan:** nhiều MFCC hoặc thống kê có thể tương quan; xem xét scale và regularization.
5. **Theo nhãn:** các lớp có khác biệt phân phối hay mô hình đang dựa vào đặc điểm ghi âm?
6. **Theo nhóm:** hiệu quả có giảm mạnh khi test trên người nói, thiết bị hoặc môi trường mới?

Có thể dùng histogram, boxplot, correlation matrix và PCA để quan sát cấu trúc, nhưng các phép biến đổi học từ dữ liệu như scaler/PCA phải fit trên train trong pipeline khi đánh giá.

### 8.1. Kiểm tra domain shift

Nếu lớp A được ghi bằng microphone phòng thu còn lớp B được ghi bằng điện thoại, mô hình có thể học đặc điểm thiết bị thay vì nội dung âm thanh. Một cách kiểm tra là so sánh phân phối đặc trưng theo **nguồn ghi âm, thiết bị, phòng, người nói và thời gian**.

Nếu hiệu năng giảm mạnh khi đổi thiết bị hoặc môi trường, cần thêm dữ liệu đại diện, cân nhắc augmentation có kiểm soát hoặc đặc trưng bền vững hơn. Không nên xóa mọi thông tin thiết bị một cách máy móc nếu thiết bị là một phần của bài toán thật.

### 8.2. Augmentation và ranh giới dữ liệu

Có thể tạo bản biến đổi như thay đổi gain, thêm noise, time shift hoặc time stretch để tăng đa dạng. Nhưng augmentation phải thực hiện **sau khi chia nhóm gốc**: các bản augment từ cùng clip không được tách sang train và test. Nếu không, test chứa phiên bản gần như giống hệt dữ liệu train.

## 9. Chọn biểu diễn theo loại bài toán

| Bài toán | Biểu diễn có thể bắt đầu | Vì sao |
| --- | --- | --- |
| Phân loại clip âm thanh | Mean/std của spectral features và MFCC | Vector cố định, dễ dùng với mô hình cổ điển |
| Nhận dạng tiếng nói cổ điển | MFCC theo khung, delta và delta-delta | Giữ thông tin phổ và biến đổi ngắn hạn |
| Phát hiện sự kiện ngắn | Frame-level features theo cửa sổ trượt | Cần biết thời điểm sự kiện xuất hiện |
| Phân loại môi trường âm thanh | MFCC, spectral contrast, centroid, flatness | Mô tả texture và phân bố phổ |
| Phân biệt âm trầm/cao | Centroid, bandwidth, rolloff, MFCC | Mô tả vùng phổ, nhưng không thay thế phân tích pitch khi pitch là mục tiêu |
| Bài toán cần thông tin không gian | Đặc trưng đa kênh hoặc liên kênh | Mono sẽ làm mất vị trí/hướng âm |

Đặc trưng thủ công là baseline hữu ích, đặc biệt khi dữ liệu vừa phải và cần mô hình cổ điển dễ kiểm tra. Với dữ liệu lớn hoặc tác vụ phức tạp, có thể so sánh với biểu diễn học được từ spectrogram hoặc waveform bằng mô hình sâu; dù vậy, cần giữ cùng nguyên tắc chia dữ liệu và đánh giá.

## 10. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đổi metadata sampling rate mà không resample | Sai trục thời gian và tần số | Resample tín hiệu thực sự và kiểm tra thời lượng |
| Dùng một STFT cho toàn clip rồi bỏ trục thời gian | Mất vị trí sự kiện | Dùng STFT theo khung |
| Nhầm centroid với pitch | Diễn giải sai đặc tính âm | Xem centroid là trọng tâm phổ; dùng pitch estimator nếu cần F0 |
| Không ghi frame length/hop/window | Không tái lập được đặc trưng | Lưu cấu hình trích xuất cùng phiên bản thư viện |
| So sánh MFCC với số hệ số khác nhau | Feature vector không cùng định nghĩa | Cố định n_mfcc, n_mels, fmin/fmax và DCT |
| Tổng hợp mean/std quá sớm | Mất thứ tự sự kiện | Giữ frame sequence hoặc tổng hợp theo vùng thời gian |
| Dùng scaler fit trên toàn bộ dữ liệu | Leakage từ test | Fit scaler trên train qua Pipeline |
| Chia clip ngẫu nhiên khi cùng speaker/recording có nhiều đoạn | Rò rỉ người nói hoặc nguồn thu | Group split theo đơn vị triển khai |
| Augment trước khi chia rồi tách bản gốc và bản biến đổi | Test gần trùng với train | Chia theo clip/nguồn gốc trước augmentation |
| Bỏ qua clip im lặng hoặc quá ngắn | Feature không ổn định hoặc pipeline lỗi | Phát hiện, ghi nhận và có quy tắc xử lý |
| Dùng metadata như tên file làm đặc trưng | Mô hình học ID hoặc nhãn ẩn | Loại ID khỏi X, chỉ dùng cho tracking/splitting |
| Chỉ xem accuracy | Che giấu lớp hiếm hoặc nhóm khó | Xem balanced accuracy, macro F1 và confusion matrix |

## 11. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Chọn frame và hop

Một tệp âm thanh có sampling rate 16.000 Hz. Bạn chọn frame length 1.024 mẫu và hop length 256 mẫu.

1. Tính thời lượng một khung và khoảng cách thời gian giữa hai khung liên tiếp.
2. Tính khoảng cách giữa hai bin tần số liên tiếp của FFT kích thước 1.024.
3. Nếu tăng frame length lên 2.048 mẫu, độ phân giải tần số và khả năng định vị sự kiện ngắn thay đổi thế nào?

### Bài tập 2 — Diễn giải spectral features

Hai khung âm thanh có cùng RMS. Khung A có centroid 900 Hz và flatness 0,15; khung B có centroid 3.500 Hz và flatness 0,82.

1. Khung nào có trọng tâm phổ cao hơn?
2. Khung nào có phổ phẳng/noise-like hơn theo chỉ số flatness?
3. Vì sao không thể kết luận khung B chắc chắn là tiếng ồn chỉ từ hai chỉ số này?

### Bài tập 3 — MFCC và delta

Một clip được biểu diễn bằng 13 MFCC trên mỗi khung.

1. MFCC mô tả đặc tính gì của tín hiệu?
2. Delta MFCC bổ sung thông tin gì?
3. Vì sao không nên chỉ giữ mean MFCC nếu nhãn phụ thuộc vào thứ tự các âm tiết hoặc sự kiện?

### Bài tập 4 — Clip-level aggregation

Spectral centroid của ba khung là 400, 700 và 900 Hz.

1. Tính mean.
2. Mean và standard deviation giúp mô tả điều gì?
3. Nêu một thông tin thời gian bị mất khi chỉ giữ hai thống kê này.

### Bài tập 5 — Chia dữ liệu tránh leakage

Một tập dữ liệu có 20 người nói; mỗi người có 15 clip và mỗi clip được cắt thành nhiều cửa sổ. Mục tiêu là phân loại âm thanh cho **người nói chưa từng xuất hiện trong train**.

1. Nên dùng speaker_id hay random split theo cửa sổ?
2. Các cửa sổ cắt từ cùng clip nên được đặt ở đâu?
3. Nếu augmentation một clip, bản gốc và các bản biến đổi cần được chia thế nào?
4. Sau khi group split, cần kiểm tra những gì?

### Gợi ý tự đối chiếu

**Bài 1:** Thời lượng khung là \(1024/16000=0{,}064\) giây (64 ms); hop duration là \(256/16000=0{,}016\) giây (16 ms). Khoảng cách bin là \(16000/1024=15{,}625\) Hz. Tăng frame length lên 2.048 làm bin spacing giảm còn 7,8125 Hz, phân giải tần số tốt hơn nhưng mỗi khung bao phủ 128 ms nên định vị sự kiện ngắn kém chính xác hơn.

**Bài 2:** B có centroid cao hơn. B có flatness cao hơn nên phổ phẳng/noise-like hơn theo chỉ số. Tuy nhiên, tiếng xì, cymbal, ma sát hoặc một số âm sắc giàu thành phần cao cũng có thể có flatness cao; cần nghe/kiểm tra nguồn và kết hợp thêm đặc trưng.

**Bài 3:** MFCC mô tả bao phổ ngắn hạn trên thang Mel sau log và DCT. Delta mô tả tốc độ thay đổi hệ số giữa các khung. Mean MFCC loại bỏ thứ tự khung, nên có thể làm mất diễn biến âm tiết hoặc thời điểm sự kiện.

**Bài 4:** Mean là \((400+700+900)/3=666{,}7\) Hz. Mean mô tả mức centroid trung bình; standard deviation mô tả độ biến thiên quanh mức đó. Hai thống kê không cho biết thứ tự các giá trị, ví dụ tăng dần hay giảm dần.

**Bài 5:** Chia theo speaker_id để mọi clip và cửa sổ của cùng người chỉ thuộc một partition. Các cửa sổ từ cùng clip phải ở cùng partition; bản gốc và mọi bản augmentation cũng phải cùng partition. Sau chia, kiểm tra giao speaker ID rỗng, phân phối nhãn và số nhóm đủ lớn ở mỗi tập; đồng thời xác minh không có clip nguồn bị trùng giữa train và test.

## 12. Ghi nhớ

Khi biểu diễn âm thanh cho học máy, hãy lần lượt xác định:

1. **Tín hiệu đầu vào:** sampling rate, số kênh, thời lượng và chất lượng ghi âm.
2. **Khung phân tích:** frame length, hop length, window và STFT.
3. **Thống kê phổ:** centroid, bandwidth, rolloff, flatness, RMS, ZCR và các đặc trưng liên quan.
4. **MFCC:** Mel filter bank, log energy, DCT, số hệ số và delta.
5. **Cấp độ biểu diễn:** giữ chuỗi frame-level hay tổng hợp clip-level theo mean/std/quantile.
6. **Đánh giá:** chia theo người nói, bản ghi gốc, thiết bị hoặc thời gian đúng với mục tiêu triển khai.
7. **Tái lập:** lưu cấu hình trích xuất, phiên bản thư viện, quy tắc xử lý clip ngắn/im lặng và thứ tự cột.

Thống kê phổ và MFCC không phải mô tả đầy đủ mọi khía cạnh của âm thanh. Chúng là những biểu diễn gọn, hữu ích cho mô hình học máy cổ điển khi được trích xuất nhất quán và đánh giá đúng. Một pipeline tốt phải giữ được thông tin cần cho nhãn, kiểm soát nguồn biến thiên không mong muốn và kiểm tra khả năng hoạt động trên bản ghi mới.
