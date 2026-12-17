# Tín hiệu âm thanh, sampling rate, bit depth và số kênh

Âm thanh trong thế giới vật lý là dao động áp suất theo thời gian. Microphone biến đổi dao động đó thành tín hiệu điện; bộ chuyển đổi analog-to-digital (ADC) lấy mẫu và lượng tử hóa tín hiệu để máy tính lưu trữ, xử lý và đưa vào mô hình học sâu.

Một tệp âm thanh số thường được mô tả bởi nhiều thuộc tính. Ba thuộc tính nền tảng là:

- **Sampling rate (tần số lấy mẫu):** số mẫu được ghi trong mỗi giây trên mỗi kênh.
- **Bit depth (độ sâu bit):** số bit dùng để biểu diễn biên độ của mỗi mẫu trong dạng PCM có độ dài cố định.
- **Number of channels (số kênh):** số luồng tín hiệu đồng bộ, ví dụ mono có một kênh và stereo có hai kênh.

Ba thuộc tính này mô tả ba khía cạnh khác nhau: độ phân giải theo thời gian, độ phân giải biên độ và cấu trúc không gian/kênh. Không thể thay thế một thuộc tính bằng thuộc tính khác. Tăng sampling rate không làm tăng bit depth; tăng số kênh không tự làm tín hiệu rõ hơn; đổi metadata sample rate mà không resample không tạo ra thêm thông tin.

Bài học thuộc chương **Biểu diễn âm thanh** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này xây dựng nền tảng để đọc, lưu, chuyển đổi và chuẩn bị waveform cho các mô hình audio.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả tín hiệu âm thanh liên tục và waveform rời rạc.
2. Tính số mẫu từ sampling rate và thời lượng.
3. Giải thích Nyquist frequency, aliasing và vai trò của anti-aliasing filter.
4. Phân biệt sampling rate với bit depth, bitrate và độ phân giải FFT.
5. Giải thích PCM, lượng tử hóa, quantization noise, dBFS và clipping.
6. Mô tả mono, stereo, multichannel và các rủi ro khi downmix.
7. Phân biệt container, codec, compression và encoding.
8. Đọc shape waveform và chuyển đổi sample rate bằng Python/PyTorch.
9. Thiết kế pipeline tiền xử lý âm thanh nhất quán, không làm sai pitch hoặc thời lượng.

## 1. Tín hiệu âm thanh từ liên tục đến rời rạc

Âm thanh có thể được mô tả bằng một hàm theo thời gian:

\[
x(t),
\]

trong đó \(t\) là thời gian và \(x(t)\) biểu diễn biên độ tín hiệu, chẳng hạn áp suất âm thanh hoặc điện áp microphone sau khi quy đổi.

Tín hiệu vật lý là liên tục theo thời gian và biên độ. Máy tính không lưu được mọi thời điểm liên tục, vì vậy hệ thống số lấy các giá trị tại những thời điểm rời rạc.

Với chu kỳ lấy mẫu \(T_s\), tín hiệu rời rạc là:

\[
\boxed{x[n]=x(nT_s),\qquad n=0,1,2,\ldots}
\]

Tần số lấy mẫu:

\[
\boxed{f_s=\frac{1}{T_s}}
\]

được đo bằng hertz (Hz), tức số mẫu mỗi giây. Ví dụ \(f_s=16\,000\) Hz nghĩa là mỗi kênh có 16.000 mẫu trong một giây.

### 1.1. Số mẫu và thời lượng

Nếu một waveform có \(N\) mẫu trên mỗi kênh và sampling rate là \(f_s\), thời lượng xấp xỉ:

\[
\boxed{D=\frac{N}{f_s}\ \text{giây}.}
\]

Ngược lại, một đoạn âm thanh dài \(D\) giây cần khoảng:

\[
N=Df_s
\]

mẫu trên mỗi kênh. Nếu \(D f_s\) không nguyên, khi cắt hoặc tạo waveform phải chọn quy tắc làm tròn phù hợp.

Ví dụ, một đoạn dài 3 giây ở 16 kHz có:

\[
N=3\times16\,000=48\,000
\]

mẫu trên mỗi kênh. Nếu là stereo thì có 48.000 mẫu ở kênh trái và 48.000 mẫu ở kênh phải, tổng cộng 96.000 giá trị mẫu.

**Lưu ý:** sampling rate được tính cho từng kênh, không phải tổng số giá trị của tất cả kênh. Stereo 48 kHz vẫn là sampling rate 48 kHz; tổng throughput là 96.000 giá trị mẫu mỗi giây.

### 1.2. Waveform và trục thời gian

Một waveform thường được vẽ với:

- Trục ngang: thời gian (giây).
- Trục dọc: biên độ.
- Mỗi điểm dữ liệu: một sample.
- Khoảng cách giữa hai sample liền nhau: \(1/f_s\) giây.

Với \(f_s=48\,000\) Hz, khoảng thời gian giữa hai sample là:

\[
T_s=\frac{1}{48\,000}\approx20.83\ \mu s.
\]

Khi hiển thị waveform, phần mềm nối hoặc nội suy các điểm để tạo đường liên tục trên màn hình. Đường vẽ đó là cách trực quan hóa; dữ liệu lưu trữ vẫn là các mẫu rời rạc.

## 2. Sampling rate và định lý lấy mẫu

Sampling rate quyết định mật độ mẫu theo thời gian. Nó liên hệ với dải tần số có thể biểu diễn mà không bị chồng phổ.

### 2.1. Nyquist frequency

Nếu tín hiệu analog đã được giới hạn băng thông ở tần số tối đa \(f_{\max}\), định lý lấy mẫu lý tưởng yêu cầu:

\[
\boxed{f_s>2f_{\max}}
\]

để có thể khôi phục tín hiệu band-limited trong các điều kiện lý tưởng. Tần số Nyquist của hệ thống lấy mẫu là:

\[
\boxed{f_N=\frac{f_s}{2}.}
\]

Ví dụ:

| Sampling rate | Nyquist frequency |
|---:|---:|
| 16 kHz | 8 kHz |
| 22.05 kHz | 11.025 kHz |
| 44.1 kHz | 22.05 kHz |
| 48 kHz | 24 kHz |
| 96 kHz | 48 kHz |

Nyquist frequency không phải sampling rate. Với tín hiệu lấy mẫu ở 48 kHz, dải tần lý tưởng có thể biểu diễn không alias nằm dưới 24 kHz, nếu tín hiệu đầu vào được lọc giới hạn băng thông thích hợp.

### 2.2. Aliasing là gì?

Aliasing xảy ra khi thành phần tần số vượt quá Nyquist frequency bị biểu diễn thành một tần số thấp hơn trong tín hiệu số. Nhiều tần số analog khác nhau có thể tạo ra cùng một chuỗi mẫu khi lấy mẫu quá thưa.

Ví dụ, lấy mẫu một sóng sin 9 kHz ở 16 kHz mà không lọc trước có thể làm nó xuất hiện như thành phần 7 kHz trong tín hiệu rời rạc, vì 9 kHz nằm cao hơn Nyquist 8 kHz. Đây không phải chỉ là giảm độ chi tiết; thông tin tần số đã bị gán sai và không thể khôi phục duy nhất từ các mẫu đó.

Aliasing có thể nghe như âm méo, âm giả hoặc các thành phần tần số không tồn tại trong nguồn. Trong spectrogram, nó có thể xuất hiện như các vệt tần số sai.

### 2.3. Anti-aliasing filter

Trước khi giảm sampling rate, cần lọc thông thấp để loại bỏ thành phần vượt quá Nyquist frequency mới. Bộ lọc này gọi là anti-aliasing filter.

Ví dụ chuyển từ 48 kHz xuống 16 kHz:

- Nyquist mới là 8 kHz.
- Cần giảm năng lượng ngoài dải cho phép trước khi decimate.
- Sau lọc, có thể lấy mỗi mẫu thứ ba trong trường hợp tỷ lệ đúng 3:1.

Trong thực tế, filter có vùng chuyển tiếp và không thể cắt hoàn hảo tại đúng 8 kHz. Vì vậy, tần số cắt thường được đặt thấp hơn Nyquist mới để có đủ dải chuyển tiếp và suy giảm stopband.

### 2.4. Downsampling và upsampling

**Downsampling** giảm số mẫu mỗi giây. Ví dụ 48 kHz xuống 16 kHz làm số mẫu trên một giây giảm còn một phần ba. Cần anti-aliasing low-pass filter trước khi bỏ mẫu.

**Upsampling** tăng sampling rate, ví dụ 16 kHz lên 48 kHz. Có thể chèn mẫu rồi nội suy/lọc để tạo biểu diễn ở lưới thời gian dày hơn. Upsampling không khôi phục chi tiết tần số đã bị mất khi tín hiệu được thu ở sample rate thấp.

Đổi nhãn metadata từ 48 kHz thành 16 kHz mà không thay đổi số mẫu không phải resampling. Nếu phát 48.000 mẫu vốn thu trong một giây ở tốc độ 16.000 mẫu/giây, chúng sẽ kéo dài thành ba giây và pitch giảm theo. Đây là thay đổi tốc độ phát, không phải chuyển đổi sample rate đúng nghĩa.

### 2.5. Sampling rate không phải frequency resolution của FFT

Sampling rate xác định khoảng cách thời gian giữa các mẫu và Nyquist frequency. Độ phân giải tần số của FFT còn phụ thuộc số mẫu trong cửa sổ phân tích:

\[
\Delta f=\frac{f_s}{N_{\mathrm{FFT}}}.
\]

Ví dụ ở 16 kHz với \(N_{\mathrm{FFT}}=512\):

\[
\Delta f=\frac{16\,000}{512}=31.25\ \text{Hz}.
\]

Tăng số điểm FFT làm các bin tần số dày hơn, nhưng không tự tạo thêm thông tin vượt giới hạn băng thông hoặc thời lượng quan sát. Với STFT, còn có trade-off giữa độ phân giải thời gian và tần số thông qua window length và hop length.
## 3. Bit depth, lượng tử hóa và PCM

Sampling rate quyết định khi nào lấy mẫu; bit depth quyết định mỗi mẫu biên độ được mã hóa với độ phân giải nào trong dạng PCM số nguyên có độ dài cố định.

### 3.1. Quantization

Sau khi lấy mẫu, ADC ánh xạ biên độ liên tục sang một trong số hữu hạn các mức số. Quá trình này gọi là **quantization (lượng tử hóa)**.

Nếu dùng \(N\) bit cho mỗi sample, số mức mã hóa là:

\[
\boxed{L=2^N.}
\]

Ví dụ:

| Bit depth | Số mức lượng tử |
|---:|---:|
| 8 bit | 256 |
| 16 bit | 65.536 |
| 24 bit | 16.777.216 |
| 32 bit integer | 4.294.967.296 |

Với dải biên độ \([-A,A)\), bước lượng tử lý tưởng xấp xỉ:

\[
\boxed{\Delta=\frac{2A}{2^N}.}
\]

Khi dùng rounding đến mức gần nhất, sai số lượng tử lý tưởng nằm trong khoảng xấp xỉ \([-\Delta/2,\Delta/2]\), nếu không clipping và không có các hiệu ứng khác. Bit depth lớn làm bước lượng tử nhỏ hơn, biểu diễn được các thay đổi biên độ nhỏ hơn.

### 3.2. Quantization noise

Lượng tử hóa tạo sai số giữa tín hiệu trước và sau khi mã hóa:

\[
e[n]=x[n]-x_q[n],
\]

trong đó \(x_q[n]\) là sample sau lượng tử hóa. Sai số này thường được gọi là quantization error/noise.

Trong mô hình lượng tử hóa đều lý tưởng, với tín hiệu hình sin toàn thang và các giả định tiêu chuẩn về quantization noise, signal-to-quantization-noise ratio xấp xỉ:

\[
\boxed{\mathrm{SQNR}\approx 6.02N+1.76\ \mathrm{dB}.}
\]

Theo công thức lý tưởng:

- 16 bit: khoảng 98 dB.
- 24 bit: khoảng 146 dB.

Đây là giới hạn lý thuyết cho mô hình lý tưởng, không phải dynamic range chắc chắn đạt được của microphone, preamp, ADC hay toàn bộ phòng thu. Nhiễu mạch analog, nhiễu nền, jitter, thiết kế converter và mức tín hiệu thực tế thường làm dynamic range hữu dụng thấp hơn.

### 3.3. Bit depth và dynamic range

Bit depth cao cho phép biểu diễn dải biên độ với nhiều mức nhỏ hơn và có thể tăng dynamic range lý tưởng. Tuy nhiên, nó không tự làm âm thanh lớn hơn, không tăng sampling rate và không khôi phục chi tiết đã mất do clipping hoặc nguồn ghi nhiễu.

Ví dụ, tăng file PCM 16-bit lên 24-bit bằng cách chuyển kiểu dữ liệu không tự tạo ra 8 bit thông tin mới. Nếu dữ liệu nguồn đã lượng tử hóa 16-bit, các bit thêm vào không thể khôi phục độ chính xác analog ban đầu.

Trong quá trình thu âm, 24-bit integer thường tạo thêm headroom thực tế để ghi ở mức tín hiệu thấp hơn mà vẫn giữ noise floor lượng tử hóa thấp. Nhưng phải kiểm soát noise floor analog và gain staging; bit depth cao không thay thế một microphone hoặc môi trường thu tốt.

### 3.4. PCM integer và floating point

**PCM integer** lưu sample bằng số nguyên có độ dài bit cố định, ví dụ signed 16-bit hoặc 24-bit. Giá trị thường được quy đổi về biên độ chuẩn hóa khi đọc vào phần mềm.

**Floating-point audio** thường dùng float32 hoặc float64 để biểu diễn giá trị mẫu. Float32 có miền biểu diễn và độ chính xác tương đối khác với PCM integer. Trong xử lý nội bộ, giá trị float có thể vượt 1.0 hoặc thấp hơn -1.0; khi ghi ra PCM integer với full-scale cố định, cần scale hoặc clip phù hợp.

Không nên nói “32-bit audio” mà không nêu rõ 32-bit integer PCM hay 32-bit float. Chúng là hai cách biểu diễn khác nhau.

### 3.5. dBFS, peak level và clipping

Trong hệ thống digital audio, mức biên độ thường được biểu diễn bằng dBFS (decibels relative to full scale). Với biên độ peak \(A\) so với full-scale \(A_{\mathrm{FS}}\):

\[
\boxed{
L_{\mathrm{dBFS}}=20\log_{10}
\left(\frac{A}{A_{\mathrm{FS}}}\right).
}
\]

Full-scale peak tương ứng 0 dBFS. Các mức thông thường nằm dưới full scale và có giá trị âm, ví dụ -6 dBFS hoặc -20 dBFS.

Cần phân biệt peak level với RMS level: peak đo biên độ cực đại, còn RMS phản ánh mức năng lượng trung bình theo cửa sổ. Hai waveform có cùng peak có thể có loudness cảm nhận rất khác.

**Clipping** xảy ra khi biên độ vượt phạm vi biểu diễn và bị cắt ở giới hạn. Clipping tạo méo phi tuyến và thêm các thành phần hài; không thể khôi phục chính xác waveform ban đầu chỉ bằng cách tăng bit depth.

Ví dụ, nếu tín hiệu float được chuẩn hóa sai rồi vượt 1.0 khi ghi PCM integer, phần vượt ngưỡng có thể bị clip. Cần kiểm tra peak và gain trước khi export.

## 4. Số kênh: mono, stereo và multichannel

Số kênh cho biết có bao nhiêu luồng waveform được ghi đồng thời. Mỗi kênh có sampling rate và bit depth của riêng nó.

### 4.1. Mono

Mono có một kênh:

\[
x[n]\in\mathbb R.
\]

Mono thường phù hợp với speech recognition, keyword spotting hoặc phân loại âm thanh khi thông tin hướng không quan trọng. Nó giảm dữ liệu và đơn giản hóa pipeline.

Một bản ghi hai microphone được trộn thành một waveform mono không nhất thiết tương đương với việc ghi bằng một microphone duy nhất; cách trộn có thể thay đổi pha, mức và phổ.

### 4.2. Stereo

Stereo thường có hai kênh trái/phải:

\[
\mathbf x[n]=
\begin{bmatrix}
x_L[n]\\
x_R[n]
\end{bmatrix}.
\]

Hai kênh có thể mang thông tin về vị trí, độ rộng không gian, khoảng cách hoặc sự khác biệt của âm thanh đến hai microphone/tai nghe.

Không nên giả định kênh 0 luôn là trái và kênh 1 luôn là phải trong mọi định dạng hoặc thiết bị; phải đọc channel layout/metadata khi cần giữ thông tin không gian.

### 4.3. Multichannel

Âm thanh nhiều kênh có thể dùng trong:

- Thu âm nhiều microphone.
- Hệ thống surround như 5.1 hoặc 7.1.
- Mảng microphone (microphone array) để định vị nguồn.
- Thiết bị ghi âm chuyên dụng hoặc âm thanh không gian.

Số kênh không tự mô tả vị trí từng kênh. Ví dụ, 6 kênh có thể là layout surround 5.1 nhưng cũng có thể là sáu microphone độc lập. Cần channel labels/layout để diễn giải đúng.

### 4.4. Downmix stereo thành mono

Cách đơn giản để downmix stereo là lấy trung bình:

\[
x_{\mathrm{mono}}[n]
=
\frac{x_L[n]+x_R[n]}{2}.
\]

Phép trung bình này dễ dùng nhưng có thể gây suy giảm nếu hai kênh lệch pha. Nếu \(x_R[n]\approx -x_L[n]\), hai kênh có thể triệt tiêu khi cộng. Downmix multichannel cũng cần hệ số phù hợp cho từng vị trí kênh, không nên cộng tất cả kênh tùy tiện.

Trước khi chuyển stereo sang mono, cần xác định task có cần thông tin không gian không. Với speech model chỉ cần một kênh, downmix có thể hợp lý; với định vị nguồn hoặc spatial audio, giữ nhiều kênh có thể rất quan trọng.

### 4.5. Channel-first và channel-last

Các thư viện có quy ước tensor khác nhau. TorchAudio thường trả waveform theo dạng channel-first:

\[
[C,T],
\]

với \(C\) là số kênh và \(T\) là số sample. Khi thêm batch dimension:

\[
[B,C,T].
\]

Một số model hoặc thư viện khác yêu cầu \([B,T,C]\), hoặc waveform mono dạng \([B,T]\). Luôn kiểm tra shape trước khi đưa dữ liệu vào model; hoán đổi nhầm trục có thể khiến model hiểu số kênh là thời gian hoặc ngược lại.

### 4.6. Kênh khác nhau không có nghĩa sample rate khác nhau

Trong một file multichannel thông thường, các kênh được đồng bộ theo cùng sample clock và có cùng số sample mỗi giây. Nếu số sample giữa các kênh khác nhau, có thể đó là dữ liệu đã được xử lý không đồng bộ hoặc định dạng đặc biệt; cần căn chỉnh trước khi dùng làm một tensor multichannel chuẩn.

## 5. Kết hợp sampling rate, bit depth và channels

Ba thuộc tính ảnh hưởng đến kích thước dữ liệu và chất lượng theo những cách khác nhau.

Với PCM không nén có độ dài cố định, bitrate xấp xỉ:

\[
\boxed{
R=f_s\times N_{\mathrm{bits}}\times C
}
\]

trong đó:

- \(f_s\): sample/second/channel.
- \(N_{\mathrm{bits}}\): bits/sample/channel.
- \(C\): số kênh.

Ví dụ PCM stereo 48 kHz, 16-bit:

\[
R=48\,000\times16\times2
=1\,536\,000\ \mathrm{bit/s}
=1.536\ \mathrm{Mbit/s}.
\]

Kích thước dữ liệu thô mỗi giây:

\[
\frac{R}{8}=192\,000\ \mathrm{byte/s}.
\]

Một phút xấp xỉ 11.52 MB theo đơn vị thập phân, chưa tính header/container metadata.

### 5.1. So sánh ví dụ

| Cấu hình PCM | Bitrate thô | Dữ liệu thô mỗi giây |
|---|---:|---:|
| 16 kHz, 16-bit, mono | 256 kbit/s | 32 kB/s |
| 44.1 kHz, 16-bit, stereo | 1.4112 Mbit/s | 176.4 kB/s |
| 48 kHz, 16-bit, stereo | 1.536 Mbit/s | 192 kB/s |
| 48 kHz, 24-bit, stereo | 2.304 Mbit/s | 288 kB/s |
| 96 kHz, 24-bit, stereo | 4.608 Mbit/s | 576 kB/s |

Đây là bitrate dữ liệu PCM không nén. File nén như MP3, AAC hoặc Opus có bitrate khác và phụ thuộc codec, quality mode, nội dung và cấu hình encoder.

### 5.2. Không nhầm bitrate với sampling rate

Sampling rate có đơn vị mẫu/giây/kênh. Bitrate có đơn vị bit/giây. Một file 128 kbit/s không có nghĩa là sampling rate 128 kHz.

Với compressed audio, bitrate thường phản ánh lượng dữ liệu mã hóa mỗi giây. Codec có thể giảm bitrate bằng cách khai thác tính chất cảm nhận âm thanh và loại bỏ hoặc lượng tử hóa thông tin; do đó không thể suy ra trực tiếp bit depth PCM từ bitrate của file nén.
## 6. Container, codec và định dạng tệp

Các khái niệm định dạng tệp thường bị gộp làm một, nhưng chúng mô tả những lớp khác nhau:

- **Container:** cấu trúc tệp chứa audio stream, metadata và đôi khi nhiều stream khác. Ví dụ WAV, MP4, MKV.
- **Codec:** thuật toán mã hóa/giải mã tín hiệu. Ví dụ PCM, FLAC, MP3, AAC, Opus.
- **Encoding/sample format:** cách biểu diễn mẫu, ví dụ signed 16-bit PCM, 24-bit PCM hoặc float32.
- **Bitrate:** lượng bit được lưu/truyền mỗi giây, đặc biệt quan trọng với codec nén.

### 6.1. Một số định dạng thường gặp

| Định dạng/codec | Kiểu nén | Đặc điểm |
|---|---|---|
| WAV với PCM | Thường không nén | Dễ đọc, phổ biến trong thu âm và xử lý; WAV là container nên có thể chứa encoding khác. |
| FLAC | Lossless | Nén không mất dữ liệu PCM gốc sau khi giải mã, thường tiết kiệm dung lượng hơn WAV. |
| MP3 | Lossy | Loại bỏ/biểu diễn gần đúng một phần thông tin theo mô hình cảm nhận, dung lượng nhỏ. |
| AAC | Lossy | Codec nén phổ biến, chất lượng phụ thuộc bitrate và cấu hình. |
| Opus | Lossy | Hữu ích cho speech, streaming và giao tiếp thời gian thực. |
| Raw PCM | Không có container header chuẩn | Cần biết chính xác sample rate, bit depth, endianness và số kênh để đọc đúng. |

Một file có đuôi WAV không tự bảo đảm nó là 16-bit PCM; cần kiểm tra metadata/sample format. Ngược lại, FLAC có thể giải mã ra chính xác các mẫu PCM ban đầu nếu file được tạo từ PCM và không có xử lý thay đổi nội dung.

### 6.2. Nén lossless và lossy

**Lossless compression** giảm dung lượng nhưng khi giải mã khôi phục chính xác các mẫu đã mã hóa. FLAC là ví dụ.

**Lossy compression** giảm dung lượng bằng cách loại bỏ hoặc lượng tử hóa thông tin theo một mô hình nén. Sau giải mã, waveform không giống từng sample với bản gốc, dù chất lượng cảm nhận có thể vẫn phù hợp mục đích.

Khi tạo dataset học sâu, cần quyết định có chấp nhận lossy source không. Nếu nhãn phụ thuộc chi tiết nhỏ như tiếng click, transient hoặc noise pattern, codec lossy có thể làm thay đổi tín hiệu liên quan đến nhãn.

## 7. Chuẩn bị waveform cho mô hình học sâu

Mô hình audio thường không nhận trực tiếp metadata tệp; nó nhận tensor waveform hoặc đặc trưng đã biến đổi. Vì vậy, cần biến metadata thành các phép tiền xử lý có thể tái lập.

### 7.1. Shape của waveform

Một waveform mono thường được biểu diễn:

\[
x\in\mathbb R^{T}.
\]

Với batch mono:

\[
X\in\mathbb R^{B\times T}.
\]

Với multichannel theo quy ước channel-first:

\[
X\in\mathbb R^{B\times C\times T}.
\]

Trong TorchAudio, một file thường được đọc thành tensor \([C,T]\). Trục cuối là thời gian; trục đầu là channel. Hãy kiểm tra shape và channel layout trước khi đổi chiều hoặc đưa vào model.

### 7.2. Duration và crop length

Để lấy đoạn dài \(D\) giây ở sample rate \(f_s\), số sample cần lấy trên mỗi kênh là:

\[
N_{\mathrm{crop}}=\lfloor Df_s\rfloor
\]

hoặc dùng quy tắc làm tròn nhất quán. Ví dụ crop 2.5 giây ở 16 kHz cần 40.000 samples.

Nếu model yêu cầu fixed-length input, có thể crop waveform dài hơn hoặc pad waveform ngắn hơn. Padding cần được đánh dấu để loss/pooling không xem phần đệm là âm thanh thật. Với tác vụ classification toàn clip, mask hoặc pooling theo độ dài thực có thể quan trọng.

### 7.3. Resampling đúng cách

Nếu model được huấn luyện ở 16 kHz nhưng file nguồn là 48 kHz, cần resample waveform từ 48 kHz xuống 16 kHz bằng thuật toán có anti-aliasing filter.

Không được chỉ thay biến sample rate từ 48.000 thành 16.000 mà giữ nguyên tensor. Làm vậy thay đổi cách diễn giải thời gian, pitch và duration.

Khi resample, cần:

- Ghi rõ sample rate gốc và đích.
- Dùng cùng phương pháp cho train/validation/test/inference.
- Kiểm tra số mẫu mới xấp xỉ \(N_{\mathrm{old}}f_{\mathrm{new}}/f_{\mathrm{old}}\).
- Giữ channel alignment.
- Chọn filter/quality phù hợp với task.
- Tránh resample lặp nhiều lần nếu có thể.

### 7.4. Chuẩn hóa biên độ

Một số pipeline chuyển integer PCM thành float waveform trong khoảng gần \([-1,1]\). Có thể dùng peak normalization hoặc loudness normalization, nhưng không nên áp dụng tự động nếu cường độ âm thanh mang thông tin cho task.

Ví dụ, trong nhận diện cảm xúc hoặc phát hiện sự kiện, loudness có thể chứa tín hiệu liên quan. Chuẩn hóa peak độc lập từng clip có thể xóa khác biệt mức âm giữa các mẫu. Ngược lại, với một số tác vụ nhận dạng tiếng nói, chuẩn hóa có kiểm soát có thể giảm biến thiên thiết bị/thu âm.

Cần fit hoặc xác định normalization theo protocol, không dùng thống kê test để điều chỉnh train.

### 7.5. Stereo-to-mono có phải luôn cần?

Không. Quyết định phụ thuộc kiến trúc và mục tiêu:

- Speech recognition có thể dùng một kênh hoặc downmix nếu spatial cues không cần.
- Sound event localization cần giữ các kênh và quan hệ thời gian/pha.
- Microphone array có thể cần tất cả kênh để beamforming hoặc direction-of-arrival.
- Một số model pretrained yêu cầu mono; khi đó cần tuân thủ preprocessing đã dùng lúc pretraining.

Nếu buộc phải downmix, ghi rõ cách trộn và kiểm tra tín hiệu có triệt tiêu do lệch pha không.

## 8. Thực hành Python/PyTorch

Các ví dụ sau minh họa cách tạo waveform, kiểm tra sample rate/shape, lượng tử hóa PCM 16-bit và resample. Chúng là ví dụ độc lập; đường dẫn, thư viện và sample rate cần điều chỉnh theo dự án.

### 8.1. Tạo waveform hình sin

~~~python
import numpy as np

sample_rate = 16_000
duration_seconds = 1.0
frequency_hz = 440.0
amplitude = 0.5

num_samples = int(sample_rate * duration_seconds)
time = np.arange(num_samples) / sample_rate

waveform = (
    amplitude * np.sin(2 * np.pi * frequency_hz * time)
).astype(np.float32)

print("samples:", waveform.shape[0])
print("duration:", waveform.shape[0] / sample_rate)
~~~

Waveform có 16.000 mẫu, tương ứng một giây ở 16 kHz. Biên độ 0.5 tương đương peak khoảng -6.02 dBFS nếu full scale được quy ước là 1.0.

### 8.2. Mô phỏng lượng tử hóa signed PCM 16-bit

~~~python
import numpy as np

# Giả sử waveform float đã được scale theo quy ước [-1.0, 1.0).
x = np.clip(waveform, -1.0, 1.0 - 1.0 / 32768.0)

pcm16 = np.round(x * 32768.0).astype(np.int16)

# Đổi ngược về float để kiểm tra sai số lượng tử hóa.
reconstructed = pcm16.astype(np.float32) / 32768.0
quantization_error = x - reconstructed

print("peak error:", np.max(np.abs(quantization_error)))
print("pcm dtype:", pcm16.dtype)
~~~

Đây là minh họa signed 16-bit PCM phổ biến. Dải số nguyên là từ -32768 đến 32767; vì vậy giá trị dương cực đại được giới hạn thấp hơn 1 một bước lượng tử. Với bit depth khác, cần dùng giới hạn và kiểu dữ liệu tương ứng; NumPy không có kiểu integer 24-bit native thông dụng.

### 8.3. Đọc file và kiểm tra metadata bằng TorchAudio

~~~python
import torchaudio

path = "audio/example.wav"

waveform, sample_rate = torchaudio.load(path)
# Thông thường waveform có shape [channels, time].

channels, num_samples = waveform.shape
duration_seconds = num_samples / sample_rate

print("sample rate:", sample_rate)
print("channels:", channels)
print("samples per channel:", num_samples)
print("duration seconds:", duration_seconds)
print("dtype:", waveform.dtype)
~~~

Không suy ra bit depth gốc chỉ từ dtype tensor sau khi load; loader thường chuyển dữ liệu về float. Muốn biết encoding gốc, hãy đọc metadata của tệp bằng công cụ phù hợp.

### 8.4. Resample về sample rate mục tiêu

~~~python
import torchaudio

target_sample_rate = 16_000

if sample_rate != target_sample_rate:
    resampler = torchaudio.transforms.Resample(
        orig_freq=sample_rate,
        new_freq=target_sample_rate,
    )
    waveform = resampler(waveform)

sample_rate = target_sample_rate
print("new shape:", tuple(waveform.shape))
print("new duration:", waveform.size(-1) / sample_rate)
~~~

Resampler dùng lọc/nội suy phù hợp để chuyển lưới lấy mẫu; kết quả có thể chênh một vài sample do quy tắc làm tròn chiều dài. Kiểm tra duration để bảo đảm không vô tình thay đổi tốc độ phát.

### 8.5. Chuyển stereo thành mono có chủ đích

~~~python
# waveform: [channels, time]
if waveform.size(0) == 2:
    mono_waveform = waveform.mean(dim=0, keepdim=True)
else:
    mono_waveform = waveform

print("mono shape:", tuple(mono_waveform.shape))
~~~

Đây là downmix trung bình đơn giản cho stereo. Trước khi dùng, hãy kiểm tra pha và channel layout. Với multichannel, cần quy tắc downmix riêng thay vì lấy trung bình mọi kênh.

### 8.6. Tính bitrate PCM và kích thước thô

~~~python
sample_rate = 48_000
bit_depth = 24
channels = 2
duration_seconds = 60

bitrate = sample_rate * bit_depth * channels
bytes_per_second = bitrate / 8
estimated_bytes = bytes_per_second * duration_seconds

print("bitrate:", bitrate, "bits/second")
print("raw size:", estimated_bytes, "bytes")
~~~

Công thức này áp dụng cho PCM không nén với số bit cố định mỗi sample. Kích thước file thực có thể lớn hơn do header/metadata; compressed audio không dùng công thức này để suy ra file size chính xác.

## 9. Ảnh hưởng của biểu diễn âm thanh đến mô hình

Sampling rate, bit depth và channel count có thể ảnh hưởng trực tiếp đến input distribution.

### 9.1. Speech recognition

Speech recognition thường cần giữ các thành phần tần số đủ cho âm vị và đặc điểm giọng nói. Nhiều pipeline dùng mono và sample rate như 16 kHz, nhưng đó là lựa chọn theo dataset/model, không phải chuẩn bắt buộc cho mọi hệ thống.

Nếu resample sai hoặc gán sai metadata, pitch/tốc độ phát thay đổi và feature phổ không còn khớp với mô hình đã huấn luyện.

### 9.2. Sound event classification

Âm thanh môi trường có thể chứa transient, tiếng click, tiếng chim, máy móc hoặc sự kiện tần số cao. Giảm sample rate quá thấp có thể loại bỏ các thành phần quan trọng; lossy compression có thể làm thay đổi transient và noise pattern.

Nên xem phổ và kiểm tra metric theo loại sự kiện khi chọn sample rate.

### 9.3. Spatial audio và microphone array

Với tác vụ định vị nguồn âm, hướng âm thanh và chênh lệch thời gian/pha giữa các microphone là tín hiệu quan trọng. Downmix thành mono làm mất thông tin giữa kênh và có thể khiến nhiệm vụ không còn giải được như trước.

Giữ channel order, đồng bộ sample clock và metadata layout là yêu cầu quan trọng.

### 9.4. Waveform và spectrogram

Waveform lưu biên độ theo thời gian. Một biểu diễn phổ như spectrogram được tính từ waveform bằng STFT hoặc biến đổi tương tự:

\[
X(m,k)=
\sum_{n=0}^{N-1}
x[n+mH]w[n]e^{-j2\pi kn/N},
\]

trong đó \(w[n]\) là cửa sổ, \(H\) là hop length, \(N\) là FFT size, \(m\) là frame index và \(k\) là frequency bin.

Sampling rate xác định cách gắn tần số vật lý cho các bin. Nếu metadata sample rate sai, trục tần số spectrogram cũng sai dù các giá trị FFT không đổi. Bit depth thường không còn là một trục riêng sau khi waveform đã được chuyển thành float feature, nhưng nhiễu lượng tử hóa từ nguồn vẫn có thể hiện diện.

## 10. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhầm sampling rate với bitrate | Đọc sai metadata và dung lượng | Kiểm tra đơn vị: sample/s so với bit/s. |
| Đổi metadata sample rate mà không resample | Thay đổi pitch và duration khi phát | Resample waveform bằng filter phù hợp. |
| Downsample mà không anti-alias filter | Aliasing và tần số giả | Low-pass trước khi giảm sample rate. |
| Nghĩ sample rate cao luôn tạo chất lượng tốt hơn | Tốn dữ liệu/compute mà không tăng thông tin hữu ích | Chọn theo bandwidth của nguồn và task. |
| Nhầm bit depth với độ lớn âm thanh | Điều chỉnh sai gain/normalization | Phân biệt resolution biên độ với amplitude/loudness. |
| Tăng 16-bit lên 24-bit rồi cho rằng có thêm chi tiết | Không khôi phục thông tin đã mất | Giữ đúng giới hạn của nguồn gốc. |
| Bỏ qua clipping | Méo không thể đảo ngược chính xác | Kiểm tra peak, headroom và gain staging. |
| Xem WAV luôn là PCM 16-bit | Đọc sai encoding | Kiểm tra codec/subtype metadata. |
| Downmix bằng trung bình mà không kiểm tra pha | Hai kênh có thể triệt tiêu | Nghe/đo tương quan pha và chọn downmix phù hợp. |
| Đảo channel/time axis | Model đọc sai chiều dữ liệu | Kiểm tra shape \([C,T]\), \([B,C,T]\). |
| Resample train nhưng quên inference | Distribution mismatch | Dùng chung preprocessing config ở mọi split. |
| Peak-normalize từng clip tùy tiện | Mất thông tin loudness có ích | Xác định normalization theo task và validation. |
| Cắt/pad theo số sample nhưng quên sample rate | Duration khác nhau giữa mẫu | Tính crop length từ giây nhân sample rate. |
| Dùng lossy codec mà không kiểm tra task | Transient/chi tiết phổ có thể bị thay đổi | So sánh nguồn lossless và lossy trên validation. |

## 11. Quy trình kiểm tra audio trước khi huấn luyện

1. **Đọc metadata:** sample rate, số kênh, encoding/bit depth, duration và codec.
2. **Kiểm tra waveform:** shape, dtype, min/max, peak, RMS và NaN/Inf.
3. **Nghe mẫu:** kiểm tra tốc độ phát, pitch, clipping, nhiễu và channel order.
4. **Xác định target sample rate:** dựa trên bandwidth nguồn, model và task.
5. **Resample đúng cách:** dùng anti-aliasing khi giảm sample rate.
6. **Quyết định channel policy:** giữ multichannel hay downmix; ghi rõ phép trộn.
7. **Chuẩn hóa biên độ:** chỉ dùng cách phù hợp với task; không làm mất tín hiệu loudness ngoài ý muốn.
8. **Cắt/pad:** tính số mẫu từ duration và sample rate; giữ length mask nếu cần.
9. **Kiểm tra split:** không để đoạn cắt từ cùng bản ghi bị rò rỉ giữa train và test nếu mục tiêu cần generalize sang bản ghi mới.
10. **Lưu config:** sample rate, channel policy, dtype, crop length, resampler và normalization.

### 11.1. Metadata nên lưu cùng mỗi mẫu

| Trường | Ý nghĩa |
|---|---|
| sample_id | Định danh mẫu ổn định |
| source_id/session_id | Nguồn hoặc phiên thu để split/group |
| sample_rate | Mẫu mỗi giây trên mỗi kênh |
| num_channels | Số kênh |
| channel_layout | Mono/stereo/5.1/microphone order nếu biết |
| sample_format | PCM 16-bit, PCM 24-bit, float32... |
| codec/container | WAV/FLAC/MP3... |
| num_samples | Số mẫu trên mỗi kênh |
| duration_seconds | Thời lượng |
| preprocessing_version | Phiên bản resample/downmix/normalization |
| peak_dbfs/rms_dbfs | Thống kê mức tín hiệu nếu cần |

## 12. Bài tập tự luyện

**Bài 1 — Số mẫu.** Một bản ghi mono dài 12 giây có sampling rate 22.05 kHz. Có bao nhiêu sample? Nếu chuyển sang stereo bằng cách nhân đôi kênh, số giá trị mẫu tổng cộng là bao nhiêu trong cùng thời lượng?

**Bài 2 — Nyquist.** Với sampling rate 16 kHz, Nyquist frequency là bao nhiêu? Một tone 9 kHz nếu lấy mẫu mà không anti-alias filter có thể gặp vấn đề gì? Giải thích hiện tượng aliasing.

**Bài 3 — Downsampling.** Bạn chuyển audio từ 48 kHz xuống 16 kHz. Hệ số giảm mẫu là bao nhiêu? Vì sao cần low-pass filter trước khi bỏ mẫu?

**Bài 4 — Quantization.** Một PCM dùng 12 bit có bao nhiêu mức lượng tử? Nếu tăng lên 16 bit, số mức tăng gấp bao nhiêu lần? Bit depth có làm thay đổi sampling rate không?

**Bài 5 — SQNR.** Theo công thức lý tưởng \(6.02N+1.76\) dB, SQNR của 16-bit PCM xấp xỉ bao nhiêu? Vì sao không thể xem đây là dynamic range thực tế chắc chắn của thiết bị thu?

**Bài 6 — Bitrate.** Tính bitrate thô của PCM 48 kHz, 24-bit, stereo. Tính dung lượng dữ liệu thô trong 10 giây theo MB thập phân, bỏ qua header.

**Bài 7 — Downmix.** Hai kênh stereo có waveform gần bằng nhau về biên độ nhưng lệch pha 180 độ. Nếu lấy trung bình hai kênh, điều gì có thể xảy ra? Với tác vụ định vị nguồn âm, có nên downmix mono không?

**Bài 8 — Pipeline mô hình.** Một model yêu cầu mono 16 kHz. File đầu vào là stereo 48 kHz, PCM 24-bit. Hãy mô tả thứ tự kiểm tra và tiền xử lý để tạo tensor đúng shape; nêu ít nhất ba lỗi có thể xảy ra nếu chỉ thay metadata.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(12\times22\,050=264\,600\) sample trên mỗi kênh. Stereo có 529.200 giá trị mẫu tổng cộng.
2. Nyquist là 8 kHz. Tone 9 kHz nằm trên Nyquist nên có thể alias thành thành phần thấp hơn (trong ví dụ lý tưởng ở 16 kHz, thành phần biểu kiến là 7 kHz).
3. Tỷ lệ là 3:1, giữ xấp xỉ một trong ba mẫu sau lọc. Low-pass loại thành phần trên Nyquist mới (8 kHz) để tránh chồng phổ khi decimate.
4. 12 bit có \(2^{12}=4096\) mức; 16 bit có \(2^{16}=65\,536\) mức, gấp 16 lần. Bit depth không làm đổi sampling rate.
5. \(6.02\times16+1.76\approx98.08\) dB. Đây là giới hạn lý tưởng của lượng tử hóa đều với giả định tín hiệu full-scale và noise model tiêu chuẩn; mạch analog, microphone, nhiễu môi trường và gain làm dynamic range thực tế thấp hơn.
6. \(48\,000\times24\times2=2\,304\,000\) bit/s = 2.304 Mbit/s. Trong 10 giây: \(2\,304\,000/8\times10=2\,880\,000\) byte = 2.88 MB thập phân.
7. Hai kênh có thể triệt tiêu gần hoàn toàn khi cộng trung bình. Với định vị nguồn âm, giữ các kênh vì chênh lệch thời gian/pha/mức giữa chúng có thể là tín hiệu cần thiết.
8. Đọc metadata và waveform shape; kiểm tra channel layout, clipping và duration; downmix stereo theo policy phù hợp; resample 48 kHz xuống 16 kHz bằng anti-aliasing; xác nhận tensor mono có shape [1,T] hoặc [B,1,T] theo model. Chỉ đổi metadata có thể làm pitch/duration sai, aliasing không được loại bỏ và số mẫu không khớp với thời lượng thực.

</details>

## Ghi nhớ khi áp dụng

- **Sampling rate** là số mẫu mỗi giây trên mỗi kênh; số mẫu bằng thời lượng nhân sampling rate.
- **Nyquist frequency** bằng một nửa sampling rate; khi downsample cần anti-aliasing low-pass filter.
- **Bit depth** quyết định số mức lượng tử biên độ \(2^N\); tăng bit depth không tăng sampling rate và không khôi phục thông tin đã mất.
- **dBFS** đo mức tín hiệu tương đối full scale; clipping tạo méo và không thể sửa bằng cách tăng bit depth.
- **Channels** mô tả các luồng waveform đồng bộ; mono/stereo/multichannel cần channel layout và policy downmix rõ ràng.
- **Bitrate PCM** xấp xỉ sampling rate × bit depth × số kênh; bitrate của codec lossy không cho biết trực tiếp bit depth PCM.
- WAV là container; PCM/FLAC/MP3/AAC/Opus mô tả các cách mã hóa khác nhau.
- Tensor audio thường có shape \([C,T]\) hoặc \([B,C,T]\); kiểm tra channel/time axis trước khi đưa vào model.
- Resample phải thay đổi waveform bằng thuật toán phù hợp; đổi metadata đơn thuần sẽ làm sai tốc độ phát, pitch và duration.
- Lưu preprocessing metadata và áp dụng nhất quán ở train, validation, test và inference.
