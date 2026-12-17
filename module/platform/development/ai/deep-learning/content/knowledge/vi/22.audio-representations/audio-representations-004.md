# Chuẩn hóa âm lượng, resampling và xử lý đoạn im lặng

Âm thanh thu từ micro, điện thoại, camera, thiết bị công nghiệp hoặc kho dữ liệu thường không đồng nhất về âm lượng, tần số lấy mẫu, số kênh và khoảng lặng. Nếu đưa trực tiếp các tín hiệu này vào mô hình, chênh lệch kỹ thuật có thể khiến mạng học đặc điểm của thiết bị hoặc quy trình ghi âm thay vì đặc điểm âm thanh cần nhận diện.

Ba thao tác tiền xử lý thường gặp là:

- **Chuẩn hóa âm lượng (loudness/level normalization):** điều chỉnh mức âm thanh về một miền phù hợp, đồng thời kiểm soát clipping và giữ động lực học cần thiết.
- **Resampling:** chuyển tín hiệu từ sample rate này sang sample rate khác bằng phép lọc và nội suy đúng cách.
- **Xử lý đoạn im lặng:** phát hiện, giữ, cắt hoặc chia các vùng ít hoạt động theo mục tiêu tác vụ.

Các thao tác này có thể làm thay đổi tín hiệu. Chuẩn hóa quá mạnh làm tăng cả tiếng ồn; resampling sai gây aliasing; cắt im lặng quá mức có thể xóa âm đầu/cuối, khoảng nghỉ có ý nghĩa hoặc ranh giới từ. Vì vậy, cần xác định mục tiêu, lưu metadata và đánh giá tác động trước khi áp dụng hàng loạt.

Bài học thuộc chương **Biểu diễn âm thanh** trong module **AI_DEEP_LEARNING**. Nội dung hỗ trợ thiết kế, huấn luyện và đánh giá mạng nơ-ron cho âm thanh, đồng thời tạo nền tảng để so sánh cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm.

> **Nguyên tắc:** Chuẩn hóa mức tín hiệu không đồng nghĩa làm mọi bản ghi nghe giống hệt nhau; resampling không phải đổi nhãn sample rate; và im lặng không phải lúc nào cũng là dữ liệu thừa. Giữ đúng nội dung âm thanh cần cho tác vụ là tiêu chí ưu tiên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả tín hiệu PCM, sample rate, bit depth, channel và dạng tensor thường dùng.
2. Phân biệt sample peak, RMS, dBFS, loudness LUFS và true peak.
3. Tính gain cần thiết để đạt target level và dự đoán nguy cơ clipping.
4. Phân biệt peak normalization, RMS normalization, loudness normalization và dynamic-range compression.
5. Giải thích vì sao resampling cần low-pass anti-aliasing filter.
6. Chọn up/down sampling ratio và kiểm tra sample rate đầu ra.
7. Phân biệt đổi sample rate metadata với resample thực sự.
8. Phát hiện khoảng lặng bằng frame energy, threshold, hysteresis và minimum duration.
9. Phân biệt endpoint trimming, internal silence removal, segmentation và voice activity detection.
10. Xây dựng pipeline dùng Python, SoundFile, SciPy, librosa và pyloudnorm.
11. Đánh giá ảnh hưởng của tiền xử lý tới chất lượng, độ dài, latency và dữ liệu train/test.
12. Thiết kế các kiểm tra để tránh clipping, aliasing, mất kênh và cắt mất âm vị.

## 2. Biểu diễn tín hiệu âm thanh

### 2.1. PCM waveform

Âm thanh số thường được biểu diễn thành dãy mẫu rời rạc:

\[
x[n],\quad n=0,1,\ldots,N-1.
\]

Với tín hiệu lấy mẫu ở tần số \(f_s\), thời điểm của mẫu n là:

\[
t_n=\frac{n}{f_s}.
\]

Độ dài tín hiệu:

\[
T=\frac{N}{f_s}\quad \text{giây}.
\]

Ví dụ, tín hiệu mono có 160.000 mẫu ở 16.000 Hz kéo dài:

\[
T=\frac{160000}{16000}=10\text{ giây}.
\]

Nếu đổi sample rate mà giữ nguyên số mẫu, thời lượng diễn giải sẽ thay đổi. Resampling đúng phải tạo số mẫu mới tương ứng với cùng khoảng thời gian.

### 2.2. Sample rate

Sample rate \(f_s\) là số mẫu trên giây, đơn vị Hz. Các mức thường gặp:

| Sample rate | Ngữ cảnh thường gặp |
|---:|---|
| 8.000 Hz | Một số hệ thống thoại băng hẹp |
| 16.000 Hz | Nhiều pipeline speech recognition |
| 22.050 Hz | Một số corpus âm thanh và nhạc |
| 24.000 Hz | Một số hệ text-to-speech/audio generation |
| 44.100 Hz | Âm thanh tiêu dùng, nhạc |
| 48.000 Hz | Video, broadcast và sản xuất âm thanh |

Đây là các ví dụ phổ biến, không phải quy định chung cho mọi dataset/model. Luôn dùng sample rate mà checkpoint và pipeline yêu cầu.

### 2.3. Bit depth và miền giá trị

PCM integer 16-bit signed thường biểu diễn giá trị từ -32768 đến 32767. Để đưa về floating point, thường scale gần về miền \([-1,1)\):

\[
x_{\mathrm{float}}=\frac{x_{\mathrm{int16}}}{32768}.
\]

PCM 24-bit và 32-bit integer có miền lượng tử khác. Một số file WAV 32-bit lưu float thay vì integer; không được giả định chỉ dựa vào phần mở rộng file.

Float waveform thường dùng trong mô hình có giá trị xấp xỉ trong \([-1,1]\), nhưng không phải thư viện nào cũng tự clip hoặc kiểm tra miền này. Nếu tín hiệu vượt quá ±1, khi ghi PCM integer có thể bị clipping hoặc wrap/scale sai tùy API.

### 2.4. Mono và stereo

Một file có thể có một hoặc nhiều kênh. Tensor thường có shape:

- Mono: \((N,)\) hoặc \((1,N)\);
- Stereo: \((N,2)\), \((2,N)\) hoặc tùy thư viện;
- Batch: \((B,C,N)\) hoặc \((B,N,C)\).

Cần ghi rõ layout. Một lỗi phổ biến là coi trục channel là trục thời gian, hoặc truyền tensor channel-first cho hàm mong đợi channel-last.

Downmix stereo thành mono có thể dùng trung bình:

\[
x_{\mathrm{mono}}[n]=\frac{x_L[n]+x_R[n]}{2}.
\]

Tuy nhiên, nếu hai kênh lệch pha, phép cộng có thể làm suy giảm hoặc triệt tiêu thành phần chung. Trước khi downmix, kiểm tra channel correlation, phase và yêu cầu tác vụ. Với spatial audio hoặc nhận dạng hướng, không nên tự động bỏ kênh.

## 3. dBFS, RMS, peak và loudness

### 3.1. Sample peak

Sample peak là giá trị tuyệt đối lớn nhất của các mẫu:

\[
P=\max_n |x[n]|.
\]

Đổi sang dBFS:

\[
P_{\mathrm{dBFS}}=20\log_{10}(P).
\]

Với float waveform có full scale bằng 1, peak bằng 1 tương ứng 0 dBFS. Peak 0,5 tương ứng khoảng -6,02 dBFS.

Sample peak chỉ xét giá trị mẫu lớn nhất. Nó không phản ánh đầy đủ âm lượng cảm nhận và không phát hiện mọi inter-sample peak.

### 3.2. RMS level

Root Mean Square đo mức năng lượng trung bình:

\[
x_{\mathrm{RMS}}=
\sqrt{\frac1N\sum_{n=0}^{N-1}x[n]^2}.
\]

Mức RMS dBFS:

\[
L_{\mathrm{RMS,dBFS}}=
20\log_{10}(x_{\mathrm{RMS}}).
\]

RMS phản ánh năng lượng trung bình tốt hơn peak, nhưng phụ thuộc thời lượng, tỷ lệ im lặng, phổ tần và nội dung. RMS toàn file có thể rất thấp nếu file có nhiều khoảng lặng dù đoạn nói có âm lượng lớn.

### 3.3. dBFS

dBFS (decibels relative to full scale) biểu diễn mức tín hiệu số so với full scale. 0 dBFS là giới hạn sample amplitude trong hệ quy chiếu đó; giá trị thông thường là âm.

Không nhầm dBFS với dB SPL ngoài đời thực. dB SPL cần hiệu chuẩn phần cứng và mức áp suất âm thanh; waveform số không tự cho biết âm thanh ngoài môi trường lớn bao nhiêu.

### 3.4. Loudness LUFS

LUFS (Loudness Units relative to Full Scale) là thước đo loudness có weighting và gating theo chuẩn đo loudness, thường dựa trên ITU-R BS.1770. Integrated LUFS phản ánh loudness tổng của chương trình âm thanh theo thuật toán đo, không đơn giản là RMS.

Các khái niệm hay gặp:

- **Integrated loudness:** loudness tích hợp trên toàn đoạn/chương trình;
- **Short-term loudness:** đo trên cửa sổ thời gian ngắn hơn;
- **Momentary loudness:** cửa sổ rất ngắn;
- **Loudness range (LRA):** mô tả biến thiên loudness trong một chương trình;
- **True peak dBTP:** ước lượng peak liên mẫu sau oversampling theo quy trình đo.

LUFS hữu ích khi cần mức loudness nhất quán cho podcast, broadcast hoặc dataset speech. Với đoạn quá ngắn hoặc phần lớn là im lặng, gating có thể khiến phép đo kém ổn định; cần kiểm tra thời lượng và nội dung.

### 3.5. Sample peak không phải true peak

Tín hiệu analog được tái tạo từ các mẫu có thể đạt đỉnh giữa hai sample. Vì vậy true peak có thể cao hơn sample peak. Khi cần kiểm soát headroom cho phát hành âm thanh, dùng true-peak meter/oversampling phù hợp, không chỉ kiểm tra max(abs(x)).

## 4. Các phương pháp chuẩn hóa âm lượng

### 4.1. Peak normalization

Peak normalization thay đổi gain để sample peak đạt target:

\[
g=\frac{P_{\mathrm{target}}}{P_{\mathrm{measured}}}.
\]

Trong dB:

\[
G_{\mathrm{dB}}=
P_{\mathrm{target,dBFS}}-
P_{\mathrm{measured,dBFS}}.
\]

Sau đó:

\[
y[n]=g\,x[n].
\]

Ví dụ sample peak hiện tại là -12 dBFS, target là -3 dBFS:

\[
G_{\mathrm{dB}}=-3-(-12)=9\text{ dB}.
\]

Gain tuyến tính:

\[
g=10^{9/20}\approx2{,}818.
\]

### 4.2. RMS normalization

RMS normalization tính gain từ mức RMS đo được tới RMS target. Nó làm năng lượng trung bình gần nhau hơn, nhưng nếu file có khoảng lặng dài, gain có thể tăng mạnh và khuếch đại noise floor.

Có thể đo RMS trên toàn file hoặc chỉ vùng hoạt động. Hai cách cho kết quả khác nhau. Khi dataset có nhiều đoạn im lặng, active-region RMS có thể phù hợp hơn, nhưng cần detector đáng tin cậy.

### 4.3. Loudness normalization

Loudness normalization điều chỉnh gain để integrated loudness đạt target LUFS:

\[
G_{\mathrm{dB}}=L_{\mathrm{target,LUFS}}-
L_{\mathrm{measured,LUFS}}.
\]

Sau đó nhân gain tuyến tính tương ứng. Nếu gain khiến peak vượt ceiling, cần limiter hoặc giảm gain và chấp nhận loudness không đạt target. Không nên clip waveform để cố đạt target LUFS.

Target LUFS phụ thuộc ứng dụng và tiêu chuẩn phát hành. Ví dụ, một số pipeline podcast/web dùng target quanh -16 LUFS cho stereo hoặc mono theo quy ước riêng; một số chuẩn broadcast dùng mức khác. Đây chỉ là tham khảo; với ML dataset, target cần được xác định từ đặc tính dữ liệu và model, không mặc định theo chuẩn phát hành.

### 4.4. Dynamic range compression

Compression thay đổi gain phụ thuộc mức tín hiệu theo thời gian hoặc envelope. Nó làm giảm chênh lệch giữa âm lớn và âm nhỏ, khác với normalization gain cố định.

Compression có thể giúp một số ứng dụng nghe/thu âm, nhưng làm thay đổi dynamics và đặc trưng tự nhiên của dữ liệu. Không dùng compression như một bước mặc định trong dataset ML nếu chưa đánh giá tác động lên nhãn và phân phối.

### 4.5. So sánh

| Phương pháp | Mục tiêu | Ưu điểm | Hạn chế |
|---|---|---|---|
| Peak normalization | Cùng sample peak | Dễ tính, tránh peak quá thấp | Loudness cảm nhận có thể khác |
| RMS normalization | Cùng năng lượng RMS | Đơn giản, hữu ích với tín hiệu tương tự | Nhạy với im lặng/noise |
| LUFS normalization | Cùng loudness cảm nhận gần đúng | Hữu ích cho speech/program level | Cần meter, gating, short clips khó |
| Compression | Giảm dynamic range | Làm mức nhỏ dễ nghe hơn | Thay đổi dynamics và timbre |
| Limiting | Giới hạn peak | Bảo vệ ceiling | Có thể gây distortion/pumping |

## 5. Clipping, headroom và giới hạn gain

### 5.1. Clipping

Nếu waveform bị ép vượt full scale, phần đỉnh bị cắt. Với clip cứng:

\[
y[n]=\min(1,\max(-1,x[n])).
\]

Clipping làm méo waveform và tạo harmonic distortion. Một khi đã clip trong file nguồn, phần bị mất không thể khôi phục chính xác chỉ bằng giảm âm lượng.

### 5.2. Headroom

Headroom là khoảng cách từ mức peak hiện tại tới giới hạn full scale. Nếu peak là -6 dBFS, headroom sample peak là 6 dB.

Giữ headroom giúp tránh clipping khi cộng nhiều tín hiệu, resample, EQ hoặc xử lý tiếp. Trong pipeline ML, headroom cũng giảm nguy cơ vượt miền khi augment.

### 5.3. Gain ceiling

Giả sử muốn target loudness nhưng cũng muốn sample peak không vượt -1 dBFS. Ta tính:

\[
G_{\mathrm{loudness}}=L_{\mathrm{target}}-L_{\mathrm{measured}},
\]

\[
G_{\mathrm{peak}}=P_{\mathrm{ceiling}}-P_{\mathrm{measured}}.
\]

Nếu chỉ áp gain cố định, chọn:

\[
G=\min(G_{\mathrm{loudness}},G_{\mathrm{peak}}).
\]

Nếu \(G_{\mathrm{peak}}<G_{\mathrm{loudness}}\), output không đạt target loudness nhưng vẫn giữ peak ceiling. Muốn đạt cả hai có thể cần limiter/compression, đổi target hoặc chấp nhận peak cao hơn theo chuẩn ứng dụng.

### 5.4. DC offset

DC offset là thành phần trung bình khác 0:

\[
\mu=\frac1N\sum_n x[n].
\]

Có thể đo và trừ mean:

\[
y[n]=x[n]-\mu.
\]

Nhưng không nên trừ mean một cách mù quáng trên mọi clip, nhất là khi tín hiệu có thành phần rất thấp tần hoặc đoạn ngắn. Với DC offset do phần cứng, xử lý ở bước calibration/high-pass phù hợp và kiểm tra trước/sau. Nếu dùng high-pass filter, ghi cutoff và order vì nó có thể làm đổi nội dung tần số thấp.

## 6. Đo mức tín hiệu trong Python

Ví dụ dùng NumPy để đo sample peak, RMS và DC offset. Giả định waveform float, shape \((N,)\) hoặc \((N,C)\), sample axis là 0.

~~~python
import numpy as np

def measure_level(audio, eps=1e-12):
    audio = np.asarray(audio, dtype=np.float64)

    peak = np.max(np.abs(audio)) if audio.size else 0.0
    rms = np.sqrt(np.mean(np.square(audio))) if audio.size else 0.0
    dc = np.mean(audio, axis=0) if audio.size else 0.0

    peak_dbfs = 20.0 * np.log10(max(peak, eps))
    rms_dbfs = 20.0 * np.log10(max(rms, eps))

    return {
        "peak": float(peak),
        "rms": float(rms),
        "peak_dbfs": float(peak_dbfs),
        "rms_dbfs": float(rms_dbfs),
        "dc_offset_per_channel": np.asarray(dc).tolist(),
    }

# Ví dụ tín hiệu mono.
audio = 0.2 * np.sin(2 * np.pi * 440 * np.arange(16000) / 16000)
print(measure_level(audio))
~~~

Nếu audio stereo, peak/RMS toàn mảng gộp cả kênh; có thể đo từng kênh riêng để phát hiện một kênh quá nhỏ hoặc bị clipping. Khi so sánh nhiều file, ghi rõ dùng peak/RMS per-channel hay aggregate.

## 7. Áp dụng peak/RMS gain an toàn

~~~python
import numpy as np

def apply_gain_db(audio, gain_db):
    audio = np.asarray(audio, dtype=np.float32)
    gain = 10.0 ** (gain_db / 20.0)
    return audio * gain


def peak_normalize(audio, target_dbfs=-3.0, eps=1e-12):
    audio = np.asarray(audio, dtype=np.float32)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0

    if peak < eps:
        return audio.copy(), 0.0

    current_dbfs = 20.0 * np.log10(peak)
    gain_db = target_dbfs - current_dbfs
    normalized = apply_gain_db(audio, gain_db)

    return normalized, gain_db


def rms_normalize(audio, target_rms_dbfs=-20.0, eps=1e-12):
    audio = np.asarray(audio, dtype=np.float32)
    rms = float(np.sqrt(np.mean(audio ** 2))) if audio.size else 0.0

    if rms < eps:
        return audio.copy(), 0.0

    current_dbfs = 20.0 * np.log10(rms)
    gain_db = target_rms_dbfs - current_dbfs
    normalized = apply_gain_db(audio, gain_db)

    return normalized, gain_db


normalized, gain_db = peak_normalize(audio, target_dbfs=-3.0)
print("Applied gain:", gain_db, "dB")
print("Before:", measure_level(audio))
print("After:", measure_level(normalized))
~~~

Hàm trên không tự limiter. Với file chứa transient mạnh, peak normalization có thể khiến loudness trung bình vẫn thấp. Với file im lặng hoặc gần zero, code trả về bản sao và gain 0 để tránh log của zero hoặc gain vô hạn.

## 8. Loudness normalization bằng LUFS

Có thể dùng thư viện pyloudnorm để đo integrated loudness theo phương pháp BS.1770 và tính gain. Cài thư viện trong môi trường dự án theo quy trình riêng; đoạn code sau minh họa API phổ biến.

~~~python
import numpy as np
import pyloudnorm as pyln

def loudness_normalize(audio, sample_rate, target_lufs=-18.0,
                       peak_ceiling_dbfs=-1.0):
    audio = np.asarray(audio, dtype=np.float64)
    if audio.size == 0:
        raise ValueError("Cannot measure loudness of empty audio")
    if audio.ndim not in (1, 2):
        raise ValueError("Expected mono or samples-by-channels audio")

    meter = pyln.Meter(sample_rate)
    measured_lufs = meter.integrated_loudness(audio)

    if not np.isfinite(measured_lufs):
        raise ValueError("Loudness measurement is not finite")

    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak <= 0:
        return audio.copy(), {
            "measured_lufs": measured_lufs,
            "applied_gain_db": 0.0,
            "achieved_lufs": measured_lufs,
        }

    peak_dbfs = 20.0 * np.log10(peak)
    gain_for_loudness = target_lufs - measured_lufs
    gain_for_peak = peak_ceiling_dbfs - peak_dbfs
    applied_gain_db = min(gain_for_loudness, gain_for_peak)

    gain = 10.0 ** (applied_gain_db / 20.0)
    output = audio * gain
    achieved_lufs = meter.integrated_loudness(output)

    return output.astype(np.float32), {
        "measured_lufs": float(measured_lufs),
        "applied_gain_db": float(applied_gain_db),
        "achieved_lufs": float(achieved_lufs),
        "peak_after_dbfs": float(
            20.0 * np.log10(max(np.max(np.abs(output)), 1e-12))
        ),
    }
~~~

Hàm này dùng peak mẫu làm ceiling đơn giản, không phải true-peak limiter. LUFS của clip ngắn, gần như im lặng hoặc không có loudness ổn định có thể không đo được; cần xử lý ngoại lệ theo dữ liệu. Với stereo, meter áp dụng weighting theo kênh; không tự downmix trước nếu chuẩn đo yêu cầu đo đa kênh.

## 9. Resampling: thay đổi sample rate đúng cách

### 9.1. Resampling khác đổi metadata

Giả sử waveform có 48.000 mẫu được ghi ở 48 kHz, thời lượng là 1 giây. Nếu chỉ sửa metadata thành 16 kHz mà không đổi số mẫu, player sẽ diễn giải thành 3 giây. Cao độ và tốc độ phát thay đổi.

Resampling thực sự tạo dãy mẫu mới để biểu diễn cùng tín hiệu liên tục ở sample rate mới. Số mẫu lý tưởng gần:

\[
N_{\mathrm{new}}\approx
N_{\mathrm{old}}\frac{f_{\mathrm{new}}}{f_{\mathrm{old}}}.
\]

Thời lượng phải gần như giữ nguyên (có sai số làm tròn ở biên).

### 9.2. Nyquist frequency

Với sample rate \(f_s\), tần số Nyquist là:

\[
f_N=\frac{f_s}{2}.
\]

Một tín hiệu lấy mẫu ở 16 kHz chỉ có thể biểu diễn dải tần dưới khoảng 8 kHz theo điều kiện Nyquist lý tưởng. Nếu downsample từ 48 kHz xuống 16 kHz, các thành phần trên vùng passband mới phải được loại bỏ trước khi giảm sample rate.

### 9.3. Aliasing

Nếu thành phần tần số cao không được lọc trước downsampling, chúng có thể gập xuống thành tần số thấp hơn trong tín hiệu mới. Hiện tượng đó gọi là aliasing và không thể khắc phục đơn giản bằng lọc sau khi đã alias.

Vì vậy, downsampling cần low-pass anti-aliasing filter trước khi lấy mẫu thưa hơn. Một resampler chất lượng thường kết hợp lọc và nội suy trong một quy trình.

### 9.4. Rational resampling

Nếu tỷ lệ sample rate là phân số:

\[
\frac{f_{\mathrm{new}}}{f_{\mathrm{old}}}=\frac{L}{M},
\]

có thể:

1. Upsample L lần;
2. Low-pass filter;
3. Downsample M lần.

Ví dụ 48 kHz → 16 kHz:

\[
\frac{16000}{48000}=\frac13,
\]

nên L=1, M=3. Với 44,1 kHz → 16 kHz, rút gọn tỷ lệ bằng gcd:

\[
\frac{16000}{44100}=\frac{160}{441}.
\]

### 9.5. Không thể tạo lại thông tin đã mất

Upsampling từ 16 kHz lên 48 kHz không phục hồi được tần số trên 8 kHz vốn không có trong tín hiệu gốc. Nó chỉ tạo thêm mẫu để biểu diễn cùng băng thông đã có, theo nội suy/lọc. Sample rate cao hơn không tự làm bản ghi có chất lượng cao hơn.

## 10. Resampling bằng SciPy

~~~python
import math
import numpy as np
from scipy.signal import resample_poly

def resample_audio(audio, orig_sr, target_sr, axis=0):
    if orig_sr <= 0 or target_sr <= 0:
        raise ValueError("Sample rates must be positive")

    if orig_sr == target_sr:
        return np.asarray(audio).copy()

    divisor = math.gcd(orig_sr, target_sr)
    up = target_sr // divisor
    down = orig_sr // divisor

    return resample_poly(
        np.asarray(audio),
        up=up,
        down=down,
        axis=axis,
    ).astype(np.float32)

# Ví dụ: 48 kHz -> 16 kHz, audio shape (samples, channels).
audio_16k = resample_audio(audio, 48000, 16000, axis=0)
print("Old samples:", len(audio))
print("New samples:", len(audio_16k))
~~~

resample_poly dùng polyphase filtering và có bộ lọc chống aliasing. Chất lượng thực tế còn phụ thuộc filter window, padding ở biên và kiểu tín hiệu. Nếu dùng audio channel-first shape (C,N), cần đặt axis=1 thay vì axis=0.

### 10.1. Kiểm tra thời lượng sau resampling

~~~python
old_duration = len(audio) / 48000
new_duration = len(audio_16k) / 16000

print("Old duration:", old_duration)
print("New duration:", new_duration)
print("Duration difference:", abs(old_duration - new_duration))
~~~

Chênh lệch nhỏ có thể xuất hiện do làm tròn số mẫu. Nếu chênh lệch lớn, kiểm tra ratio, axis, sample rate gốc và việc file đã bị resample trước đó hay chưa.

## 11. Resampling bằng librosa và torchaudio

### 11.1. Librosa

~~~python
import librosa

resampled = librosa.resample(
    audio,
    orig_sr=48000,
    target_sr=16000,
    res_type="soxr_hq",
)
~~~

API và các giá trị res_type phụ thuộc phiên bản librosa và backend cài đặt. Đối với stereo, kiểm tra shape và tham số axis của phiên bản đang dùng; không giả định mọi hàm đều hiểu channel axis giống nhau.

### 11.2. Torchaudio

~~~python
import torchaudio

waveform, sample_rate = torchaudio.load("input.wav")
# waveform thường có shape (channels, time)

resampler = torchaudio.transforms.Resample(
    orig_freq=sample_rate,
    new_freq=16000,
)
waveform_16k = resampler(waveform)
~~~

Torchaudio thường dùng layout channel-first. Nếu batch nhiều file có sample rate khác nhau, resample từng file hoặc nhóm theo sample rate trước khi padding/batching. Transform có thể cache kernel filter để tái sử dụng.

### 11.3. Chọn một backend nhất quán

Không trộn nhiều backend resampling tùy ý trong cùng dataset nếu không có lý do. Filter, boundary handling và output length có thể khác nhau. Ghi backend, version, filter/window và sample rate đích vào metadata để tái lập.

## 12. Channel conversion và resampling

Thứ tự downmix và resample có thể ảnh hưởng compute và kết quả. Với hai kênh có cùng sample rate:

- Nếu model cần mono, có thể downmix trước rồi resample;
- Nếu model cần stereo, resample từng kênh cùng cấu hình;
- Nếu hai kênh có sample rate/clock khác nhau, cần đồng bộ trước khi gộp;
- Nếu phase/correlation quan trọng, kiểm tra trước khi average.

Không chọn kênh trái hoặc phải tùy tiện. Với microphone array, beamforming/spatial processing có thể là một phần của tác vụ và cần được giữ nguyên.

## 13. Phát hiện đoạn im lặng bằng frame energy

### 13.1. Vì sao chia frame?

Im lặng là trạng thái theo thời gian, không phải một giá trị sample cố định. Nhiễu nền khiến waveform hiếm khi bằng đúng zero. Ta thường chia tín hiệu thành frame ngắn và đo năng lượng mỗi frame.

Với frame dài M mẫu:

\[
RMS_k=
\sqrt{\frac1M\sum_{n=kH}^{kH+M-1}x[n]^2},
\]

trong đó H là hop length. Frame length thường ở khoảng 10–30 ms cho phân tích speech cơ bản; hop thường 5–15 ms tùy độ phân giải cần thiết.

### 13.2. Đổi RMS sang dBFS

\[
E_k=20\log_{10}(\max(RMS_k,\epsilon)).
\]

Frame có \(E_k\) thấp hơn ngưỡng threshold được xem là ít năng lượng. Ví dụ threshold -40 dBFS chỉ là điểm khởi đầu; micro, noise floor, khoảng cách người nói và nội dung ảnh hưởng rất mạnh.

### 13.3. Frame-based RMS không phải VAD hoàn chỉnh

Âm /s/, /f/ hoặc âm vô thanh có năng lượng thấp nhưng vẫn là tiếng nói. Một detector chỉ dựa RMS có thể nhầm chúng thành silence. Nhạc nhỏ, tiếng quạt hoặc tiếng nền cũng có thể vượt threshold dù không phải speech.

Với speech recognition, VAD (Voice Activity Detection) chuyên dụng thường dùng thêm spectral features hoặc mô hình học máy. Energy threshold phù hợp baseline, kiểm tra endpoint và dữ liệu đơn giản; không nên coi nó là nhãn speech chính xác.

## 14. Threshold, hysteresis và minimum duration

### 14.1. Threshold đơn

Đặt frame là active nếu:

\[
E_k>\tau.
\]

Nếu dùng một threshold cho cả lúc bắt đầu và kết thúc, tín hiệu dao động quanh ngưỡng có thể làm trạng thái bật/tắt liên tục.

### 14.2. Hysteresis

Dùng hai ngưỡng:

- \(\tau_{\mathrm{on}}\): ngưỡng cao để bắt đầu vùng active;
- \(\tau_{\mathrm{off}}\): ngưỡng thấp hơn để tiếp tục vùng active.

Với \(\tau_{\mathrm{on}}>\tau_{\mathrm{off}}\), trạng thái bắt đầu khi vượt ngưỡng cao và kết thúc khi xuống dưới ngưỡng thấp. Điều này giảm chattering quanh ngưỡng; nếu cần vùng dưới ngưỡng phải kéo dài đủ lâu, hãy thêm minimum off-duration hoặc hangover logic.

### 14.3. Minimum silence duration

Không phải mọi frame im lặng ngắn đều nên cắt. Có thể chỉ đánh dấu silence khi vùng thấp năng lượng kéo dài ít nhất \(D_{\min}\) ms.

Nếu hop là 10 ms và minimum silence duration là 300 ms, cần khoảng 30 frame liên tiếp (tùy quy ước biên) để xem là khoảng lặng đủ dài.

### 14.4. Padding/hangover

Khi phát hiện speech segment, thường giữ thêm một khoảng đệm trước/sau để không cắt mất âm đầu, âm cuối hoặc phụ âm yếu. Hangover time kéo dài trạng thái active sau khi năng lượng giảm dưới ngưỡng trong thời gian ngắn.

Các tham số threshold, min silence và padding cần tune trên validation samples có nhãn hoặc được nghe kiểm tra.

## 15. Ba kiểu xử lý im lặng

### 15.1. Trim leading/trailing silence

Chỉ cắt khoảng lặng ở đầu và cuối file, giữ nguyên khoảng nghỉ bên trong. Hữu ích khi file có nhiều padding trước/sau nhưng cấu trúc nội dung ở giữa cần được giữ.

### 15.2. Remove internal silence

Xóa hoặc rút ngắn các khoảng lặng giữa các vùng active. Việc này làm thay đổi timing, nhịp nói và thời lượng. Có thể làm hỏng prosody, turn-taking, timing label hoặc các tác vụ cần xác định thời điểm.

### 15.3. Split into segments

Chia file thành các đoạn speech/non-speech hoặc event riêng. Không xóa thời gian mà lưu segment start/end và timestamp gốc. Cách này hữu ích khi ASR, speaker diarization hoặc event detection xử lý từng đoạn, nhưng phải giữ thông tin vị trí để ghép transcript/timeline.

| Thao tác | Đầu/cuối | Khoảng lặng bên trong | Timing gốc |
|---|---|---|---|
| Endpoint trim | Cắt | Giữ | Dịch offset nếu cắt đầu |
| Internal silence removal | Có thể giữ | Xóa/rút ngắn | Bị thay đổi |
| Segmentation | Chia vùng | Giữ thành vùng riêng | Giữ timestamp start/end |

## 16. Silence trimming bằng librosa

Librosa có hàm trim theo mức dB tương đối với tham chiếu. Ví dụ:

~~~python
import librosa

trimmed, index = librosa.effects.trim(
    audio,
    top_db=30,
    frame_length=2048,
    hop_length=512,
)

start_sample, end_sample = index
start_seconds = start_sample / sample_rate
end_seconds = end_sample / sample_rate

print("Trimmed duration:", len(trimmed) / sample_rate)
print("Original interval:", start_seconds, end_seconds)
~~~

Hàm trim tìm vùng đầu/cuối không bị coi là silence theo ngưỡng tương đối với reference (mặc định thường dựa peak). top_db là chênh lệch dB so với reference, không phải ngưỡng tuyệt đối dBFS. Một file rất nhỏ nhưng không có khoảng lặng tương đối vẫn có thể không bị trim nhiều.

Nếu cần ngưỡng tuyệt đối, hysteresis, minimum silence duration hoặc giữ timestamp chính xác, hãy dùng detector tùy chỉnh/VAD và kiểm tra version API.

## 17. Python: phát hiện vùng năng lượng thấp theo frame

Ví dụ sau tính RMS trên các frame có thể chồng lấn. Nó trả mask frame active theo threshold dBFS; đây là baseline đơn giản, chưa phải VAD.

~~~python
import numpy as np

def frame_rms(audio, frame_length, hop_length):
    audio = np.asarray(audio, dtype=np.float32)

    if audio.ndim != 1:
        raise ValueError("Expected mono audio; handle channels explicitly")

    if len(audio) < frame_length:
        audio = np.pad(audio, (0, frame_length - len(audio)))

    starts = np.arange(
        0,
        len(audio) - frame_length + 1,
        hop_length,
    )

    frames = np.stack([
        audio[start:start + frame_length]
        for start in starts
    ])
    return np.sqrt(np.mean(frames ** 2, axis=1))


def energy_activity_mask(audio, sample_rate,
                         frame_ms=20, hop_ms=10,
                         threshold_dbfs=-40.0,
                         eps=1e-10):
    frame_length = max(1, round(sample_rate * frame_ms / 1000))
    hop_length = max(1, round(sample_rate * hop_ms / 1000))

    rms = frame_rms(audio, frame_length, hop_length)
    level_dbfs = 20.0 * np.log10(np.maximum(rms, eps))
    active = level_dbfs > threshold_dbfs

    return active, level_dbfs, frame_length, hop_length


active, levels, frame_len, hop_len = energy_activity_mask(
    audio,
    sample_rate=16000,
    threshold_dbfs=-40,
)
print("Active frames:", int(active.sum()), "/", len(active))
~~~

Hàm giả định mono. Với stereo, có thể tính RMS từng kênh rồi dùng max/mean theo mục tiêu; downmix trước khi đo có thể triệt tiêu tín hiệu lệch pha. Frame cuối có thể không bao phủ đúng toàn bộ tín hiệu nếu độ dài không chia hết hop; xử lý padding/biên cần được định nghĩa nhất quán.

## 18. Python: tạo segment với minimum duration và padding

Ví dụ dưới đây chuyển mask frame thành các interval thời gian. Các khoảng active ngắn hơn minimum active duration bị loại; các khoảng active gần nhau có thể được nối nếu khoảng cách giữa chúng nhỏ hơn merge gap.

~~~python
def mask_to_segments(active, sample_rate, frame_length, hop_length,
                     min_active_duration_ms=100, merge_gap_ms=150,
                     pad_ms=50, total_samples=None):
    active = np.asarray(active, dtype=bool)
    min_frames = max(
        1,
        round((min_active_duration_ms / 1000) * sample_rate / hop_length),
    )
    merge_frames = max(
        0,
        round((merge_gap_ms / 1000) * sample_rate / hop_length),
    )

    indices = np.flatnonzero(active)
    if len(indices) == 0:
        return []

    groups = []
    start = previous = int(indices[0])

    for index in indices[1:]:
        index = int(index)
        if index - previous - 1 > merge_frames:
            groups.append((start, previous))
            start = index
        previous = index
    groups.append((start, previous))

    pad_samples = round(pad_ms * sample_rate / 1000)
    segments = []

    for first, last in groups:
        if last - first + 1 < min_frames:
            continue

        start_sample = max(0, first * hop_length - pad_samples)
        end_sample = last * hop_length + frame_length + pad_samples

        if total_samples is not None:
            end_sample = min(end_sample, total_samples)

        if end_sample > start_sample:
            segments.append({
                "start_sample": start_sample,
                "end_sample": end_sample,
                "start_seconds": start_sample / sample_rate,
                "end_seconds": end_sample / sample_rate,
            })

    return segments


segments = mask_to_segments(
    active,
    sample_rate=16000,
    frame_length=frame_len,
    hop_length=hop_len,
    min_active_duration_ms=120,
    merge_gap_ms=180,
    pad_ms=60,
    total_samples=len(audio),
)
print(segments[:3])
~~~

Đây là thuật toán hậu xử lý đơn giản. Nó không có hysteresis state machine; để giảm nhấp nháy quanh threshold, có thể xây mask bằng hai ngưỡng hoặc VAD trước khi chuyển sang segments. Với frame overlap, interval được mở rộng bằng frame_length; kiểm tra quy ước end exclusive để không vượt file.

## 19. Hysteresis detector cho năng lượng frame

Một detector hysteresis đơn giản duy trì trạng thái active:

~~~python
import numpy as np

def hysteresis_activity(level_db, start_db=-35.0, stop_db=-42.0):
    if stop_db >= start_db:
        raise ValueError("stop_db must be lower than start_db")

    active = np.zeros(len(level_db), dtype=bool)
    state = False

    for i, level in enumerate(level_db):
        if not state and level >= start_db:
            state = True
        elif state and level < stop_db:
            state = False

        active[i] = state

    return active


active_hysteresis = hysteresis_activity(
    levels,
    start_db=-35,
    stop_db=-42,
)
~~~

Detector này thay đổi state ngay khi frame chạm ngưỡng; minimum on/off duration và hangover cần được thêm nếu dữ liệu có nhiễu. Trong một số trường hợp, dùng median filter trên energy curve trước hysteresis cũng giúp giảm spike ngắn, nhưng cần kiểm tra độ trễ và không làm mờ event ngắn.

## 20. Voice Activity Detection và silence detection

VAD dự đoán vùng có tiếng nói; silence detection chỉ tìm vùng có năng lượng thấp hoặc không hoạt động theo một tiêu chí. Hai khái niệm không đồng nghĩa:

- Một tiếng gõ, nhạc hoặc tiếng quạt có thể là non-speech nhưng không im lặng;
- Âm /s/ hoặc /f/ có thể là speech nhưng năng lượng thấp;
- Người nói xa micro có thể nhỏ hơn noise nền;
- Speech chồng lấn với noise có thể khó phát hiện bằng RMS.

VAD hiện đại có thể dùng spectral features, neural classifier và temporal smoothing. Khi dùng VAD, kiểm tra sample rate đầu vào, frame size, threshold/probability, padding và version model. Không dùng VAD được huấn luyện cho sample rate khác mà bỏ qua bước resampling yêu cầu.

Với speech recognition, giữ khoảng lặng ngắn giữa từ/cụm có thể giúp alignment. Với keyword spotting, cắt quá sát có thể xóa onset/offset. Với speaker diarization, timing và khoảng nghỉ có ý nghĩa đối với turn boundaries.

## 21. Thứ tự các bước trong pipeline

Một pipeline tiền xử lý thường có thể gồm:

1. Đọc file và kiểm tra codec, sample rate, channel count, duration;
2. Chuyển PCM integer về float đúng scale;
3. Kiểm tra clipping, DC offset và kênh lỗi;
4. Chọn giữ kênh, downmix hoặc spatial processing;
5. Resample về sample rate đích;
6. Phát hiện vùng hoạt động/im lặng;
7. Trim endpoint hoặc tạo segments theo tác vụ;
8. Chuẩn hóa loudness/level theo chính sách;
9. Áp dụng feature extraction/augmentation;
10. Lưu waveform và metadata đã xử lý.

Thứ tự chính xác có thể đổi. Ví dụ, đo/trim khoảng lặng trước loudness normalization có thể tránh để im lặng dài chi phối phép đo; nhưng nếu cần lưu timing gốc, phải giữ offset trước khi trim. Resample trước frame-based VAD giúp dùng frame duration thống nhất ở sample rate mục tiêu; tuy nhiên có thể chạy VAD ở sample rate gốc nếu model VAD yêu cầu.

Không áp dụng tất cả các bước một cách máy móc. Nếu model đã nhận sample rate gốc hoặc yêu cầu stereo, không cần resample/downmix ngoài yêu cầu. Nếu tác vụ cần silence duration, không xóa internal silence.

## 22. Đọc và ghi file âm thanh bằng SoundFile

~~~python
import soundfile as sf
import numpy as np

audio, sample_rate = sf.read(
    "input.wav",
    dtype="float32",
    always_2d=True,
)
# SoundFile trả shape (samples, channels).

print("Sample rate:", sample_rate)
print("Shape:", audio.shape)
print("Duration:", len(audio) / sample_rate)

# Sau khi xử lý, ghi đúng sample rate metadata.
sf.write(
    "processed.wav",
    audio,
    samplerate=sample_rate,
    subtype="PCM_16",
)
~~~

Khi ghi PCM_16, dữ liệu float cần nằm trong miền hợp lệ để tránh clipping; hãy kiểm tra peak trước khi ghi. Nếu muốn giữ float waveform, dùng subtype phù hợp như FLOAT và xác minh backend hỗ trợ. Phần mở rộng file không đủ để xác định subtype thực tế.

## 23. Pipeline ví dụ: đọc, resample, trim endpoint và lưu metadata

~~~python
import soundfile as sf
import numpy as np
from scipy.signal import resample_poly
import math
import json

def convert_rate(audio, source_sr, target_sr):
    if source_sr == target_sr:
        return audio.copy()

    divisor = math.gcd(source_sr, target_sr)
    return resample_poly(
        audio,
        target_sr // divisor,
        source_sr // divisor,
        axis=0,
    ).astype(np.float32)


source_path = "recording.wav"
output_path = "recording_16k.wav"
metadata_path = "recording_16k.json"

audio, source_sr = sf.read(
    source_path,
    dtype="float32",
    always_2d=True,
)

source_duration = len(audio) / source_sr
target_sr = 16000

# Ví dụ chỉ downmix khi tác vụ/model yêu cầu mono.
mono = np.mean(audio, axis=1)

resampled = convert_rate(mono, source_sr, target_sr)

# Dùng librosa trim để minh họa endpoint trim.
import librosa
trimmed, trim_indices = librosa.effects.trim(
    resampled,
    top_db=35,
    frame_length=512,
    hop_length=160,
)

start_sample, end_sample = map(int, trim_indices)
start_seconds = start_sample / target_sr
end_seconds = end_sample / target_sr

peak = float(np.max(np.abs(trimmed))) if len(trimmed) else 0.0
rms = float(np.sqrt(np.mean(trimmed ** 2))) if len(trimmed) else 0.0

sf.write(output_path, trimmed, target_sr, subtype="PCM_16")

metadata = {
    "source_path": source_path,
    "source_sample_rate": source_sr,
    "target_sample_rate": target_sr,
    "source_channels": int(audio.shape[1]),
    "downmix_policy": "arithmetic_mean",
    "source_duration_seconds": source_duration,
    "trim_start_seconds": start_seconds,
    "trim_end_seconds": end_seconds,
    "output_duration_seconds": len(trimmed) / target_sr,
    "trim_top_db": 35,
    "sample_peak": peak,
    "rms": rms,
    "output_subtype": "PCM_16",
}

with open(metadata_path, "w", encoding="utf-8") as f:
    json.dump(metadata, f, ensure_ascii=False, indent=2)
~~~

Đây là ví dụ pipeline cho dữ liệu mono speech đơn giản. Trong hệ thống thực, nên xác nhận downmix không gây triệt tiêu pha; giữ mapping timestamp gốc; đo LUFS/true peak nếu cần; và không dùng arithmetic mean cho dữ liệu spatial hoặc multi-microphone nếu model cần thông tin kênh.

## 24. Augmentation và chuẩn hóa khi huấn luyện

### 24.1. Normalize trước hay sau augmentation?

Tùy augmentation:

- Gain augmentation có thể được áp trước normalization nếu muốn loại bỏ chênh lệch mức tuyệt đối;
- Nếu muốn mô hình học robustness với nhiều mức âm lượng, không nên normalize mọi sample về cùng loudness sau gain augmentation vì augmentation sẽ bị triệt tiêu;
- Noise addition nên có SNR được tính theo vùng hoạt động hoặc quy ước rõ, tránh để silence kéo sai RMS;
- Reverb/room simulation làm thay đổi envelope và tail; silence trimming sau đó có thể cắt mất đuôi âm vang có ý nghĩa.

Phải quyết định biến thiên nào là nuisance cần loại bỏ và biến thiên nào là tín hiệu cần model học.

### 24.2. Data leakage từ thống kê normalization

Nếu chuẩn hóa theo thống kê toàn dataset (mean/std hoặc loudness distribution), chỉ fit thống kê trên train khi đó là phép học tham số tiền xử lý. Sau đó áp dụng cùng thống kê lên validation/test.

Nếu mỗi file được normalize độc lập theo target cố định, đây là phép biến đổi từng mẫu; vẫn phải đánh giá xem nó có loại bỏ thông tin quan trọng như speaker loudness hoặc mức cảnh báo hay không.

### 24.3. Không normalize target regression sai cách

Với tác vụ dự đoán loudness, sound pressure proxy hoặc mức năng lượng, normalize waveform về cùng level có thể xóa chính target cần dự đoán. Với emotion/speaker recognition, mức âm lượng có thể là một tín hiệu phụ; cần thử ablation thay vì mặc định bỏ.

## 25. Kiểm tra chất lượng trước và sau xử lý

Một bộ kiểm tra nên bao gồm:

| Kiểm tra | Trước xử lý | Sau xử lý |
|---|---|---|
| Sample rate | Đọc từ header | Bằng target rate |
| Duration | Tính từ N/fs | Gần duration dự kiến sau trim |
| Channel count | Ghi số kênh | Đúng yêu cầu model |
| Peak/dBFS | Phát hiện clip/low level | Không vượt ceiling |
| RMS/LUFS | Mô tả phân phối | Theo target/chính sách |
| DC offset | Đo theo kênh | Không còn bất thường rõ |
| Silence ratio | Tỷ lệ frame thấp năng lượng | Theo chính sách, không cắt quá mức |
| NaN/Inf | Không được có | Không được có |
| Clipping count | Đếm mẫu gần full scale | Không tăng do xử lý |
| Listening check | Nghe mẫu đại diện | Nghe đối chiếu A/B |

Nghe kiểm tra A/B trên mẫu ngẫu nhiên và các trường hợp khó: tiếng nói nhỏ, âm đầu yếu, nhiều noise, stereo lệch pha, file ngắn, clip gần im lặng và file có transient lớn.

## 26. Đánh giá ảnh hưởng tới mô hình

Để biết normalization/resampling/silence handling có giúp mô hình hay không, dùng ablation có kiểm soát:

- Baseline: waveform decode với chuyển đổi tối thiểu;
- + resampling;
- + level normalization;
- + endpoint trim;
- + VAD segmentation hoặc internal silence policy;
- Kết hợp các bước có lợi.

Giữ cùng train/validation/test split, model, optimizer, seed và ngân sách huấn luyện. Đo:

- Task metric (WER/CER, accuracy/F1, event F1...);
- Metric theo thiết bị, sample rate, speaker hoặc noise condition;
- Clipping/aliasing/silence error rate;
- Latency và throughput;
- File duration và token/frame count;
- Peak memory và dung lượng lưu trữ.

Không chỉ so sánh training loss. Một bước chuẩn hóa có thể làm train dễ hơn nhưng giảm khả năng tổng quát hóa sang thiết bị/môi trường khác.

## 27. Các lỗi thường gặp

1. **Chỉ sửa sample-rate metadata:** làm sai tốc độ và cao độ thay vì resample.
2. **Downsample không anti-alias filter:** tạo aliasing không thể khôi phục.
3. **Upsample rồi tuyên bố tăng chất lượng:** không phục hồi băng thông đã mất.
4. **Nhầm dBFS với dB SPL:** không có hiệu chuẩn thì không suy ra âm lượng ngoài môi trường.
5. **Dùng peak normalization để đồng nhất perceived loudness:** peak không phản ánh loudness.
6. **Dùng RMS toàn file có nhiều silence:** gain có thể khuếch đại noise quá mức.
7. **Đặt LUFS target rồi clip waveform:** tạo distortion thay vì xử lý peak có kiểm soát.
8. **Bỏ qua true peak:** sample peak không phát hiện mọi đỉnh liên mẫu.
9. **Downmix stereo bằng trung bình mà không kiểm tra phase:** có thể triệt tiêu tín hiệu.
10. **Cắt mọi khoảng lặng bên trong:** làm mất nhịp nói, timing và ranh giới sự kiện.
11. **Dùng một threshold cho mọi microphone:** noise floor và gain khác nhau.
12. **Coi energy threshold là VAD chính xác:** âm vô thanh có thể bị cắt.
13. **Không thêm padding/hangover:** mất âm đầu/cuối.
14. **Không lưu offset sau trim:** timestamp transcript/event bị lệch.
15. **Dùng frame length theo sample count cố định sau khi đổi sample rate:** thời lượng frame thực thay đổi.
16. **Nhầm channel axis:** resample nhầm chiều hoặc coi kênh là thời gian.
17. **Ghi PCM integer khi waveform vượt full scale:** gây clipping.
18. **Dùng nhiều backend resampling không nhất quán:** filter/boundary khác nhau giữa file.
19. **Normalize sau augmentation khiến augmentation bị triệt tiêu:** mô hình không học robustness mong muốn.
20. **Normalize mất target information:** làm hỏng tác vụ cần dự đoán loudness hoặc mức năng lượng.
21. **Chia train/test theo các đoạn cắt từ cùng recording:** tạo leakage.
22. **Chỉ kiểm tra vài file dễ:** bỏ sót clip im lặng, file stereo lỗi hoặc transient hiếm.

## 28. Bài tập thực hành

### Bài 1 — Tính thời lượng và số mẫu

Một recording mono có 480.000 mẫu ở 48 kHz.

1. Tính thời lượng.
2. Nếu resample đúng xuống 16 kHz, số mẫu mới xấp xỉ bao nhiêu?
3. Nếu chỉ đổi metadata 48 kHz thành 16 kHz mà giữ 480.000 mẫu, player sẽ phát trong bao lâu?

### Bài 2 — Peak normalization

Một file có sample peak -12 dBFS, cần target -3 dBFS.

1. Tính gain dB.
2. Tính gain tuyến tính gần đúng.
3. Nếu waveform có transient làm peak đạt 0 dBFS sau gain, điều gì xảy ra khi ghi PCM_16?

### Bài 3 — RMS và silence

Một file gồm 2 giây speech có RMS -20 dBFS và 8 giây silence gần zero.

1. Vì sao RMS toàn file thấp hơn RMS vùng speech?
2. Nếu normalize RMS toàn file lên -20 dBFS, noise floor có thể bị ảnh hưởng thế nào?
3. Đề xuất cách đo phù hợp nếu mục tiêu là cân bằng mức speech.

### Bài 4 — LUFS và peak ceiling

Một file đo được -24 LUFS và sample peak -8 dBFS. Target loudness là -18 LUFS, peak ceiling là -1 dBFS.

1. Gain cần để đạt loudness target là bao nhiêu?
2. Gain tối đa theo peak ceiling là bao nhiêu?
3. Nếu dùng gain cố định an toàn, output đạt loudness mục tiêu không?
4. Cần phương án nào nếu vẫn muốn đạt loudness target?

### Bài 5 — Resampling ratio

Tính tỷ lệ up/down đã rút gọn cho:

1. 48.000 Hz → 16.000 Hz;
2. 44.100 Hz → 16.000 Hz;
3. 16.000 Hz → 24.000 Hz.

Với mỗi trường hợp, giải thích vì sao downsampling cần anti-alias filtering và upsampling không tạo lại thông tin tần số đã mất.

### Bài 6 — Chọn silence policy

Chọn endpoint trim, internal silence removal hay segmentation cho:

1. Speech recognition trên câu đơn có padding đầu/cuối;
2. Speaker diarization cần giữ khoảng nghỉ và turn timing;
3. Phân loại loại âm thanh có tiếng gõ cách nhau bởi khoảng nghỉ;
4. TTS cần giữ prosody và nhịp câu.

Giải thích rủi ro nếu xóa mọi khoảng lặng.

### Bài 7 — Thiết kế energy detector

Sample rate 16 kHz, frame 20 ms, hop 10 ms, threshold -40 dBFS.

1. Frame length có bao nhiêu mẫu?
2. Hop length có bao nhiêu mẫu?
3. Minimum silence duration 300 ms tương ứng khoảng bao nhiêu frame?
4. Vì sao cần hysteresis hoặc hangover?

### Bài 8 — Thiết kế ablation

Một nhóm xây dựng pipeline speech classification từ nhiều thiết bị. Hãy thiết kế thí nghiệm so sánh:

- Không normalization;
- Peak normalization;
- LUFS normalization;
- Endpoint trim;
- VAD segmentation.

Nêu biến kiểm soát, metric, cách split theo speaker/device và các trường hợp cần nghe kiểm tra.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Thời lượng \(480000/48000=10\) giây. Sau resample xuống 16 kHz, số mẫu xấp xỉ \(10\cdot16000=160000\). Nếu chỉ đổi metadata, thời lượng thành \(480000/16000=30\) giây, phát chậm gấp ba và cao độ giảm.

**Bài 2.** Gain \(=-3-(-12)=9\) dB. Gain tuyến tính \(10^{9/20}\approx2,818\). Nếu sample peak vượt full scale, ghi PCM_16 có thể clip; cần peak ceiling/limiter hoặc giảm gain, không clip cứng.

**Bài 3.** RMS toàn file lấy trung bình bình phương trên cả 10 giây, trong đó 8 giây gần zero nên năng lượng bị giảm. Normalize toàn file có thể tăng gain rất mạnh và kéo noise lên. Có thể phát hiện vùng speech trước rồi đo active-region RMS hoặc dùng loudness meter với gating phù hợp; vẫn phải kiểm tra noise và ngưỡng.

**Bài 4.** Gain loudness \(=-18-(-24)=+6\) dB. Gain theo peak ceiling \(=-1-(-8)=+7\) dB. Chọn min là +6 dB, peak sau gain khoảng -2 dBFS nên đạt target mà vẫn dưới sample peak ceiling -1 dBFS. Nếu peak ceiling thấp hơn gain cần, dùng limiter/compression có kiểm soát hoặc giảm target loudness.

**Bài 5.**
1. 48k→16k: \(1/3\).
2. 44,1k→16k: \(160/441\).
3. 16k→24k: \(3/2\).
Downsampling làm giảm Nyquist nên phải lọc thành phần trên passband mới trước khi giảm mẫu. Upsampling nội suy thêm mẫu nhưng không phục hồi dải tần không có trong tín hiệu gốc.

**Bài 6.**
1. Endpoint trim có thể bỏ padding đầu/cuối, giữ pause nội bộ.
2. Segmentation giữ timestamp và khoảng nghỉ để phân tích turn.
3. Giữ pause hoặc segmentation vì khoảng cách giữa event có thể là tín hiệu.
4. Giữ silence/prosody; chỉ xử lý padding kỹ thuật nếu có. Xóa mọi khoảng lặng làm thay đổi timing, nhịp, ranh giới từ/sự kiện và đặc trưng speaker.

**Bài 7.** Frame length \(16000\cdot0,020=320\) mẫu. Hop \(16000\cdot0,010=160\) mẫu. 300 ms tương ứng khoảng 30 hop/frame. Hysteresis giảm bật/tắt quanh threshold; hangover giữ âm yếu hoặc phụ âm cuối để tránh cắt speech.

**Bài 8.** Giữ cùng recording split, model, training budget, optimizer, seed và sample rate; chỉ thay bước tiền xử lý. Split theo speaker/device hoặc recording group tùy mục tiêu tổng quát hóa. Báo accuracy/macro-F1, confusion matrix theo thiết bị, clipping/noise/silence statistics, latency, duration và số mẫu bị loại. Nghe A/B các clip speech nhỏ, noise cao, stereo lệch pha, âm đầu/cuối yếu và file gần im lặng. Không chọn cấu hình bằng test.

</details>

## 29. Checklist triển khai

**Đọc và kiểm tra nguồn**

- [ ] Đọc đúng sample rate, subtype/bit depth và channel count.
- [ ] Chuyển integer PCM sang float đúng scale.
- [ ] Kiểm tra NaN/Inf, clipping, DC offset và kênh lỗi.
- [ ] Xác định model yêu cầu mono/stereo và sample rate nào.

**Chuẩn hóa âm lượng**

- [ ] Chọn peak, RMS hay LUFS theo mục tiêu.
- [ ] Xác định đo toàn file hay active region.
- [ ] Đặt gain ceiling/headroom và kiểm tra clipping.
- [ ] Không nhầm sample peak với true peak.
- [ ] Không khuếch đại silence/noise quá mức.

**Resampling**

- [ ] Resample waveform thực sự, không chỉ sửa metadata.
- [ ] Dùng anti-alias filter khi downsample.
- [ ] Ghi orig_sr, target_sr và backend/version.
- [ ] Kiểm tra thời lượng, số mẫu và channel axis.
- [ ] Không diễn giải upsampling là phục hồi chất lượng.

**Xử lý im lặng**

- [ ] Chọn endpoint trim, internal removal hay segmentation.
- [ ] Threshold phù hợp noise floor và microphone.
- [ ] Xem xét hysteresis, minimum duration, padding/hangover.
- [ ] Giữ timestamp/offset gốc khi cắt hoặc chia đoạn.
- [ ] Nghe kiểm tra âm vô thanh, âm đầu/cuối và event ngắn.

**Đánh giá và tái lập**

- [ ] Split theo recording/speaker/device trước khi tạo segments.
- [ ] Ghi metadata và cấu hình tiền xử lý.
- [ ] So sánh ablation trên validation.
- [ ] Báo chất lượng cùng latency, duration và clipping/silence statistics.
- [ ] Giữ test độc lập cho đánh giá cuối.

Chuẩn hóa âm lượng, resampling và xử lý im lặng là các phép biến đổi tín hiệu có tác động trực tiếp tới biểu diễn mà mô hình nhìn thấy. Peak/RMS/LUFS trả lời những câu hỏi khác nhau; resampling cần bảo toàn băng thông hợp lệ và thời lượng; silence policy phải giữ đúng timing và nội dung quan trọng. Khi lựa chọn theo tác vụ, lưu metadata và kiểm tra bằng ablation, pipeline âm thanh sẽ ổn định và có thể tái lập hơn trong **AI_DEEP_LEARNING**.

