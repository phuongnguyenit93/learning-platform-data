# Phân tích lỗi theo môi trường, thiết bị thu và tỷ lệ tín hiệu trên nhiễu

Một mô hình âm thanh có thể đạt điểm tổng thể tốt nhưng hoạt động kém trong một số điều kiện thu cụ thể. Ví dụ, hệ thống nhận dạng tiếng nói có thể nhận đúng trong phòng yên tĩnh nhưng bỏ sót từ khi có tiếng quạt; bộ phân loại âm thanh có thể nhận diện còi xe trên microphone phòng thu nhưng nhầm khi dùng microphone điện thoại; mô hình phát hiện tiếng còi có thể tạo nhiều cảnh báo giả trong môi trường giao thông đông đúc.

Để hiểu những khác biệt đó, cần phân tích lỗi theo **môi trường**, **thiết bị thu** và **signal-to-noise ratio (SNR, tỷ lệ tín hiệu trên nhiễu)**. Ba yếu tố này liên quan với nhau nhưng không đồng nghĩa:

- **Môi trường** mô tả điều kiện âm học và nguồn âm xung quanh: phòng vang, ngoài trời, giao thông, gió, tiếng người nói nền.
- **Thiết bị thu** mô tả chuỗi thu nhận: microphone, vị trí, preamp, automatic gain control (AGC), codec và cấu hình ghi.
- **SNR** mô tả mức tín hiệu mong muốn so với mức nhiễu theo một cách đo đã xác định.

Phân tích theo từng nhóm giúp phát hiện nơi mô hình suy giảm, nhưng một bảng metric theo nhóm chưa đủ để xác định nguyên nhân. Thiết bị có thể được dùng chủ yếu ở một môi trường nhất định; SNR thấp có thể đi kèm khoảng cách microphone xa, tiếng vang hoặc người nói nhỏ. Muốn kết luận đáng tin cậy, cần kiểm soát sự chồng lấp giữa các yếu tố, xem ví dụ lỗi, đo độ bất định và thực hiện thí nghiệm đối chứng.

Bài học thuộc chương **Biểu diễn âm thanh** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào đánh giá độ bền vững của mô hình âm thanh trước domain shift và điều kiện thu thực tế.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi do môi trường, thiết bị thu, nhiễu và các yếu tố dữ liệu khác.
2. Định nghĩa SNR, tính SNR từ tín hiệu sạch và nhiễu đã biết, đồng thời nêu giới hạn của SNR ước lượng.
3. Xây dựng metadata cho recording, microphone, session và môi trường.
4. Phân tích metric theo slice thay vì chỉ dựa vào điểm trung bình toàn tập.
5. Chọn metric phù hợp cho ASR, audio classification, keyword spotting và event detection.
6. Phân biệt micro/macro aggregation, sample count và độ bất định của metric theo nhóm.
7. Thiết kế split và thí nghiệm để tách ảnh hưởng của thiết bị, môi trường và SNR.
8. Chọn biện pháp cải thiện dựa trên nguyên nhân đã kiểm chứng.
9. Viết pipeline Python để tính SNR, tổng hợp lỗi theo nhóm và lập error gallery.

## 1. Vì sao phải phân tích lỗi theo điều kiện thu?

Metric tổng thể là trung bình trên một phân phối dữ liệu. Nếu tập đánh giá có nhiều bản ghi sạch từ một thiết bị phổ biến, điểm tổng thể có thể che giấu lỗi ở thiết bị ít xuất hiện hoặc môi trường khó.

Ví dụ minh họa:

| Nhóm điều kiện | Số recording | Tỷ lệ lỗi minh họa |
|---|---:|---:|
| Phòng yên tĩnh, microphone A | 800 | 5% |
| Ngoài trời, microphone A | 100 | 18% |
| Phòng yên tĩnh, microphone B | 80 | 9% |
| Giao thông, microphone B | 20 | 35% |

Các số trong bảng chỉ nhằm minh họa cách một nhóm nhỏ có thể có tỷ lệ lỗi cao. Không thể kết luận microphone B gây lỗi chỉ từ bảng này, vì microphone B cũng xuất hiện trong điều kiện giao thông khó hơn. Ta cần dữ liệu có các tổ hợp điều kiện chồng lấp hoặc một thí nghiệm ghi âm có kiểm soát.

### 1.1. Phân phối đánh giá và phân phối triển khai

Gọi \(P_{\mathrm{test}}(x,y)\) là phân phối tập kiểm tra và \(P_{\mathrm{deploy}}(x,y)\) là phân phối khi triển khai. Nếu môi trường, thiết bị, người nói hoặc cách ghi khác nhau, hai phân phối có thể lệch:

\[
P_{\mathrm{test}}(x,y)\ne P_{\mathrm{deploy}}(x,y).
\]

Điểm trên test chỉ phản ánh phân phối test. Phân tích theo điều kiện thu giúp xác định mô hình có phụ thuộc vào một số đặc điểm của dataset hay không.

Cần xác định mục tiêu generalization:

- **Cùng thiết bị, môi trường mới:** kiểm tra domain shift theo địa điểm/âm học.
- **Thiết bị mới, môi trường tương tự:** kiểm tra khả năng chuyển thiết bị.
- **Thiết bị và môi trường mới:** kiểm tra domain shift kết hợp.
- **Cùng người nói, phiên ghi mới:** đánh giá biến thiên theo session.
- **Người nói mới:** kiểm tra generalization theo speaker.

Mỗi mục tiêu đòi hỏi cách chia dữ liệu và diễn giải metric khác nhau.

### 1.2. Phân biệt ba tầng nguyên nhân

Một recording khó có thể chịu ảnh hưởng của nhiều tầng:

1. **Nguồn âm:** người nói nhỏ, nói nhanh, phát âm không rõ, vật thể phát âm thanh yếu hoặc chồng lấn.
2. **Đường truyền âm học:** khoảng cách, hướng microphone, phản xạ phòng, reverberation, vật cản và tiếng ồn nền.
3. **Chuỗi thu và xử lý:** microphone response, preamp, AGC, clipping, sample rate, codec, resampling và preprocessing.

Lỗi của mô hình là kết quả cuối của cả chuỗi. Không nên gán lỗi cho “noise” nếu chưa kiểm tra khoảng cách, clipping, channel layout hoặc preprocessing.

## 2. Phân loại yếu tố môi trường

Môi trường không chỉ là nhãn “indoor/outdoor”. Nên mô tả những yếu tố có thể tác động đến tín hiệu và khả năng nhận diện.

### 2.1. Điều kiện không gian và âm học

Các thuộc tính hữu ích:

- Indoor, outdoor, phương tiện đang di chuyển hoặc không gian bán mở.
- Kích thước phòng, vật liệu bề mặt và mức phản xạ.
- Khoảng cách từ nguồn âm đến microphone.
- Hướng nguồn âm và hướng microphone.
- Mức reverberation hoặc ước lượng RT60 khi đo được.
- Vị trí microphone gần tường, góc phòng hay giữa không gian.

Reverberation làm các âm trước kéo dài và chồng lên âm sau. Trong speech, điều này có thể làm mờ ranh giới âm vị; trong event detection, nó có thể kéo dài tín hiệu sau sự kiện gốc.

### 2.2. Loại nhiễu nền

Có thể phân nhóm noise theo nguồn:

| Nhóm nhiễu | Ví dụ | Đặc điểm có thể ảnh hưởng |
|---|---|---|
| Stationary noise | Quạt, điều hòa, máy biến áp | Nền tương đối ổn định, có thể che dải tần nhất định |
| Non-stationary noise | Giao thông, đám đông, máy móc thay đổi | Mức và phổ thay đổi theo thời gian |
| Transient noise | Tiếng gõ, va chạm, click, đóng cửa | Năng lượng tăng đột ngột, có thể giống event mục tiêu |
| Wind noise | Gió thổi vào microphone | Năng lượng tần số thấp, biến thiên mạnh |
| Competing speech | Nhiều người nói cùng lúc | Chồng lấn phổ và nội dung ngôn ngữ |
| Music/background media | TV, radio, nhạc | Có cấu trúc phổ và nhịp điệu, dễ gây nhầm lớp |
| Mechanical noise | Động cơ, rung thiết bị | Có thể có thành phần tuần hoàn hoặc cộng hưởng |

Một nhãn “noise” chung có thể quá thô. Hai bản ghi cùng SNR vẫn có thể khó rất khác nhau nếu một bản có tiếng quạt ổn định và bản kia có người nói cạnh tranh.

### 2.3. Metadata môi trường

Nếu có thể, lưu metadata theo mức độ tin cậy:

- **environment_type:** indoor/outdoor/vehicle/industrial/other.
- **room_or_site_id:** mã địa điểm hoặc phòng đã ẩn danh.
- **noise_type:** nhãn nguồn nhiễu chính và phụ.
- **reverberation:** RT60 đo được hoặc nhãn low/medium/high có hướng dẫn.
- **source_distance_m:** khoảng cách ước lượng/đo được.
- **source_orientation:** hướng tương đối so với microphone.
- **weather_condition:** gió/mưa nếu liên quan và được ghi nhận.
- **environment_annotation_confidence:** độ tin cậy của nhãn thủ công.

Không nên tự gán giá trị chính xác cho những gì không được đo. Có thể dùng nhãn **unknown** hoặc **not_recorded**; nhãn không biết có ích hơn một con số được suy đoán.

## 3. Phân tích thiết bị thu

Hai microphone có thể ghi cùng nguồn âm nhưng tạo waveform khác nhau do đáp tuyến tần số, độ nhạy, hướng tính và xử lý tín hiệu.

### 3.1. Thuộc tính microphone

Các trường cần xem xét:

- Hãng/model hoặc mã thiết bị đã ẩn danh.
- Loại microphone: built-in, headset, lavalier, shotgun, array.
- Polar pattern/hướng tính nếu biết.
- Vị trí, khoảng cách và hướng đặt.
- Độ nhạy và noise floor nếu có thông số đo.
- Số kênh và channel layout.
- Firmware/driver và chế độ ghi.

Đáp tuyến tần số của microphone có thể làm một số dải tần được khuếch đại hoặc suy giảm. Nếu mô hình học trên microphone A nhưng triển khai trên microphone B, đặc trưng phổ đầu vào có thể lệch dù nội dung âm thanh giống nhau.

### 3.2. Chuỗi xử lý tín hiệu

Thiết bị ghi có thể áp dụng:

- Automatic gain control (AGC).
- Noise suppression hoặc echo cancellation.
- Dynamic range compression.
- High-pass/low-pass filtering.
- Beamforming.
- Sample-rate conversion.
- Lossy encoding.
- Limiter hoặc clipping protection.

Các bước này có thể cải thiện trải nghiệm nghe nhưng thay đổi phân phối waveform. Hai thiết bị cùng sample rate và bit depth vẫn có thể tạo tín hiệu khác nhau đáng kể.

### 3.3. Clipping và gain

Nếu mức tín hiệu vượt full scale, waveform có thể bị clipping. Clipping làm mất hình dạng đỉnh và tạo méo hài. Tăng bit depth sau khi thu không phục hồi phần tín hiệu đã bị cắt.

AGC có thể nâng gain khi môi trường yên tĩnh và giảm gain khi có âm lớn. Điều này làm mức nền thay đổi theo thời gian và khiến SNR thực tế khác với chỉ số đo ở một đoạn ngắn.

Nên lưu hoặc tính:

- Peak level và tỷ lệ sample gần full scale.
- RMS level theo recording hoặc frame.
- Tỷ lệ frame im lặng.
- Số lần/độ dài đoạn clipping nếu phát hiện được.
- AGC/noise suppression có bật hay không, nếu metadata có sẵn.

### 3.4. Thiết bị và môi trường thường bị confound

Nếu microphone A chỉ được dùng trong phòng lab còn microphone B chỉ được dùng ngoài đường, không thể tách ảnh hưởng device và environment từ dữ liệu quan sát đó.

Để phân biệt, cần có một số tổ hợp chéo, ví dụ cùng môi trường được ghi bằng nhiều thiết bị hoặc cùng thiết bị được dùng ở nhiều môi trường. Nếu không thể thu lại, cần ghi rõ giới hạn suy luận và tránh kết luận nhân quả.

## 4. Signal-to-noise ratio (SNR)

SNR so sánh công suất tín hiệu mong muốn với công suất nhiễu:

\[
\boxed{
\mathrm{SNR}_{\mathrm{dB}}
=
10\log_{10}\left(\frac{P_s}{P_n}\right).
}
\]

Nếu tín hiệu và nhiễu được biểu diễn bằng waveform cùng đơn vị, cùng trở kháng/quy ước đo và dùng RMS trên cùng khoảng thời gian, có thể viết:

\[
\boxed{
\mathrm{SNR}_{\mathrm{dB}}
=
20\log_{10}\left(
\frac{\mathrm{RMS}(s)}{\mathrm{RMS}(n)}
\right).
}
\]

Trong đó:

\[
\mathrm{RMS}(x)
=
\sqrt{\frac{1}{N}\sum_{i=1}^{N}x_i^2}.
\]

SNR dương nghĩa công suất tín hiệu lớn hơn công suất nhiễu theo định nghĩa đang dùng; SNR bằng 0 dB nghĩa hai công suất bằng nhau; SNR âm nghĩa nhiễu mạnh hơn tín hiệu.

### 4.1. Diễn giải SNR

| SNR | Diễn giải tương đối |
|---:|---|
| 30 dB | Tín hiệu mạnh hơn nhiễu đáng kể |
| 20 dB | Nhiễu thấp hơn tín hiệu |
| 10 dB | Nhiễu đã có thể ảnh hưởng rõ |
| 0 dB | Công suất tín hiệu và nhiễu bằng nhau |
| -5 dB | Công suất nhiễu lớn hơn tín hiệu |

Đây là mô tả trực giác, không phải ngưỡng chất lượng cố định. Độ khó còn phụ thuộc loại noise, nội dung, microphone, reverberation, task và mô hình.

### 4.2. SNR với speech không dừng

Speech thay đổi theo thời gian và có khoảng im lặng. Nếu tính RMS trên toàn recording gồm nhiều đoạn im lặng, SNR có thể bị sai lệch so với SNR trong lúc người nói hoạt động.

Với speech, nên xác định:

- Vùng hoạt động tiếng nói (active speech regions).
- Cách ước lượng noise-only regions.
- Có loại silence và breath khỏi phép đo không.
- Tính SNR trên toàn đoạn hoạt động hay theo frame.
- Cách xử lý đoạn noise thay đổi nhanh.

Nếu có bản clean reference và noise reference đã căn chỉnh, có thể tính SNR trực tiếp trên vùng speech hợp lệ. Với recording thực tế chỉ có mixture, SNR thường phải ước lượng bằng VAD/noise estimator và có độ bất định.

### 4.3. SNR toàn đoạn và segmental SNR

SNR toàn đoạn dùng tổng năng lượng trên khoảng đo. Segmental SNR chia tín hiệu thành frame rồi tính SNR từng frame, sau đó tổng hợp:

\[
\mathrm{SegSNR}
=
\frac{1}{M}\sum_{m=1}^{M}
10\log_{10}\left(
\frac{P_{s,m}}{P_{n,m}}
\right).
\]

Cần xác định frame length, hop, vùng speech active và cách giới hạn giá trị cực đoan. Segmental SNR giúp thể hiện biến thiên theo thời gian, nhưng có thể nhạy với frame có năng lượng tín hiệu rất thấp.

### 4.4. SNR không phải SI-SDR

SI-SDR (scale-invariant signal-to-distortion ratio) thường được dùng để đánh giá chất lượng tách/khôi phục nguồn âm bằng cách so sánh estimate với reference sau khi tối ưu hệ số scale. Nó không đồng nghĩa với ambient SNR của recording.

Cũng cần phân biệt SNR với:

- **SIR:** signal-to-interference ratio, so tín hiệu mục tiêu với nguồn can nhiễu.
- **SAR:** signal-to-artifact ratio, đo mức artifact.
- **Loudness:** mức âm cảm nhận theo phép đo có trọng số.
- **Peak/RMS dBFS:** mức tín hiệu tương đối full scale.

Không dùng các chỉ số này thay thế nhau nếu câu hỏi đo lường khác nhau.

### 4.5. SNR mục tiêu khi trộn noise tổng hợp

Nếu có clean signal \(s\) và noise \(n\) đã căn chỉnh, muốn tạo mixture ở SNR mục tiêu \(r\) dB, có thể scale noise:

\[
\alpha
=
\frac{\mathrm{RMS}(s)}
{\mathrm{RMS}(n)\,10^{r/20}},
\qquad
x=s+\alpha n.
\]

Khi đó noise đã được scale sao cho tỷ số RMS của signal/noise tương ứng với SNR mục tiêu, theo khoảng đo đã chọn.

Không nên clip mixture ngay sau khi cộng mà không ghi nhận, vì clipping làm thay đổi cả signal/noise ratio và tạo distortion. Nếu cần headroom, hãy scale đồng đều cả mixture components bằng một hệ số chung để giữ tỷ lệ, hoặc thiết kế mức mixing thấp hơn từ đầu.
## 5. Metadata và cấu trúc dữ liệu phục vụ error analysis

Phân tích theo nhóm chỉ đáng tin cậy khi mỗi mẫu có metadata đủ rõ và có thể truy nguyên về recording gốc. Không nên chỉ lưu nhãn môi trường ở cấp clip nếu một recording dài được cắt thành nhiều clip có thể thuộc nhiều điều kiện khác nhau.

### 5.1. Các cấp metadata

| Cấp | Trường ví dụ | Mục đích |
|---|---|---|
| Recording | recording_id, source_id, timestamp, duration | Truy nguyên bản ghi và thời điểm |
| Speaker/source | speaker_id đã ẩn danh, source_type, target_class | Phân tích khác biệt nguồn âm |
| Session | session_id, site_id, operator_id đã mã hóa | Gom các clip cùng phiên/địa điểm |
| Environment | environment_type, noise_type, RT60, distance | Phân tích điều kiện âm học |
| Device | device_id, mic_type, firmware, channel_layout | Phân tích khác biệt thiết bị |
| Signal | sample_rate, channels, codec, peak, RMS, clipping | Kiểm tra chất lượng tín hiệu |
| SNR | snr_value, snr_method, active_region_method | Hiểu cách đo và độ tin cậy SNR |
| Model output | model_version, prediction, score, threshold | Tái lập lỗi |
| Annotation | reference, annotator/review status, confidence | Kiểm tra chất lượng nhãn |

Một clip có thể có nhiều nguồn nhiễu; nên cho phép lưu danh sách hoặc nhãn chính/phụ thay vì ép tất cả vào một trường đơn. Nếu metadata được gán thủ công, cần guideline nhất quán và có nhãn unknown khi người gán không chắc chắn.

### 5.2. Đơn vị phân tích và quan hệ giữa các mẫu

Một recording có thể được chia thành nhiều segment; nhiều segment từ cùng recording không phải các quan sát độc lập. Các segment cũng có thể dùng chung speaker, thiết bị, địa điểm hoặc session.

Cấu trúc quan hệ nên được giữ:

~~~text
site
 └── session
      ├── device
      ├── speaker/source
      └── recording
           ├── segment 1
           ├── segment 2
           └── segment 3
~~~

Nếu chia train/test ngẫu nhiên theo segment, các đoạn từ cùng recording có thể xuất hiện ở cả hai tập. Mô hình khi đó có thể nhận diện đặc điểm nền hoặc thiết bị đã gặp trong train và cho kết quả lạc quan hơn mục tiêu generalization thực tế.

### 5.3. Split theo mục tiêu triển khai

Chọn group split theo câu hỏi cần trả lời:

| Mục tiêu | Nhóm nên giữ tách giữa train/test |
|---|---|
| Generalize sang người nói mới | speaker_id |
| Generalize sang phiên thu mới | session_id |
| Generalize sang địa điểm mới | site_id/room_id |
| Generalize sang thiết bị mới | device_id |
| Dự báo trong tương lai | timestamp/temporal block |
| Generalize đồng thời thiết bị và môi trường mới | tổ hợp device_id + site_id hoặc các domain holdout |

Không phải lúc nào cũng cần giữ tách mọi nhóm. Ví dụ, nếu sản phẩm chỉ hoạt động trên cùng thiết bị đã biết nhưng môi trường thay đổi, split theo device có thể không phản ánh đúng câu hỏi. Phải xác định deployment contract trước.

### 5.4. Tránh leakage từ các clip liên quan

- Không để các đoạn cắt từ cùng một recording nằm ở cả train và test nếu mục tiêu là đánh giá recording mới.
- Không để cùng một noise bed hoặc background recording xuất hiện ở cả hai split trong thí nghiệm noise augmentation nếu muốn đánh giá noise unseen.
- Nếu cùng một câu được ghi bằng nhiều thiết bị, giữ các bản ghi liên quan trong cùng group khi đánh giá generalization sang nội dung mới; hoặc cố ý giữ cặp qua split nếu đang làm paired device transfer và nêu rõ thiết kế.
- Không dùng test để chọn SNR threshold, normalization hoặc thiết bị cần adaptation.
- Lưu mapping split và group IDs để có thể tái lập.

### 5.5. SNR là metadata có phương pháp đo

Không chỉ lưu một con số SNR. Nên lưu thêm:

- SNR là ground-truth từ clean/noise reference hay estimated từ mixture.
- Đơn vị và vùng thời gian dùng để tính.
- Có loại silence hay không.
- Frame length/hop nếu tính segmental SNR.
- Kênh nào được đo; từng kênh hay downmix.
- Công cụ/phiên bản estimator và confidence nếu có.

SNR đo từ clean/noise reference trong thí nghiệm tổng hợp có ý nghĩa khác với SNR ước lượng trên recording thực. Không nên gộp hai loại mà không phân biệt.

## 6. Phân tích metric theo từng tác vụ âm thanh

Chọn metric theo loại đầu ra. Một tỷ lệ lỗi chung không thể mô tả đầy đủ ASR, classification và event detection.

### 6.1. Automatic speech recognition (ASR)

Word error rate:

\[
\boxed{
WER=\frac{S+D+I}{N}
}
\]

trong đó \(S\) là số từ thay thế, \(D\) là số từ bị xóa, \(I\) là số từ chèn và \(N\) là số từ trong reference. Character error rate (CER) dùng đơn vị ký tự thay vì từ.

Khi phân tích theo môi trường/device/SNR, cần báo:

- Tổng số từ reference.
- Tổng số substitution/deletion/insertion.
- WER/CER.
- Số utterance và số speaker/session.
- WER theo nhóm và theo class nội dung nếu có.
- Các ví dụ lỗi điển hình.

**Micro WER** tính tổng S+D+I trên tổng số từ reference của cả nhóm. **Macro WER theo recording** lấy trung bình WER từng recording, khiến recording ngắn và dài có trọng số ngang nhau. Hai cách trả lời câu hỏi khác nhau; cần ghi rõ đang dùng cách nào.

### 6.2. Audio classification

Với phân loại âm thanh, có thể báo:

- Accuracy.
- Balanced accuracy.
- Macro-F1 và per-class precision/recall/F1.
- Confusion matrix.
- Calibration hoặc Brier score nếu score được dùng để ra quyết định.
- False positive rate theo môi trường/device.

Accuracy có thể cao dù lớp hiếm bị bỏ sót. Macro-F1 giúp quan sát hiệu năng trung bình theo lớp; nhưng nếu phân tích domain, cần thêm per-class metric trong từng domain.

### 6.3. Keyword spotting

Với phát hiện từ khóa, các metric thường hữu ích:

- False reject rate (FRR): tỷ lệ keyword thật bị bỏ sót.
- False alarm rate (FAR): số lần kích hoạt giả trên giờ hoặc trên thời lượng audio.
- Detection latency: độ trễ từ lúc keyword xuất hiện đến lúc phát hiện.
- Miss rate theo SNR, speaker và thiết bị.

Chỉ báo accuracy trên các cửa sổ cân bằng không phản ánh đầy đủ tỷ lệ false alarm trong stream dài có nhiều nền âm.

### 6.4. Sound event detection

Với event detection theo thời gian:

- Event-based precision/recall/F1.
- Segment-based F1.
- Onset/offset error.
- False alarms per hour.
- Missed event rate theo độ dài và cường độ event.

Cần nêu tolerance khi ghép event prediction với ground truth. Event ngắn và hiếm có thể bị che khuất nếu chỉ dùng frame-level accuracy.

### 6.5. Không so trực tiếp metric khác đơn vị

WER 20%, macro-F1 0.8 và false alarms/hour 3 là các đại lượng khác nhau. Không nên xếp hạng chung nếu không định nghĩa utility hoặc cost function. Trong một ứng dụng, bỏ sót báo động có thể đắt hơn false alarm; trong ứng dụng khác, false alarm dày đặc làm người dùng mất tin tưởng.

## 7. Slice analysis và error gallery

Slice là tập con dữ liệu được định nghĩa theo một thuộc tính hoặc tổ hợp thuộc tính. Ví dụ:

- SNR dưới 0 dB, 0–5 dB, 5–10 dB, trên 10 dB.
- Indoor/outdoor/vehicle.
- Microphone built-in/headset/lavalier.
- Reverberation low/medium/high.
- Speech một người/nhiều người nói.
- Clip ngắn/dài.
- Lớp sự kiện phổ biến/hiếm.

Ngưỡng SNR cần được xác định theo phân phối và task; các khoảng ví dụ không phải chuẩn bắt buộc.

### 7.1. Bắt đầu bằng từng yếu tố riêng

Trước tiên, xem metric theo:

1. Environment.
2. Device.
3. SNR bin.
4. Noise type.
5. Recording/session.
6. Class hoặc speaker group nếu phù hợp.

Mỗi bảng cần có support: số recording, số utterance, số từ reference hoặc số event. Không diễn giải một nhóm chỉ có vài mẫu như bằng chứng chắc chắn.

### 7.2. Phân tích giao nhau giữa các yếu tố

Sau bảng một chiều, kiểm tra tổ hợp:

| Environment | Device | SNR bin | Số mẫu | Metric |
|---|---|---|---:|---:|
| Indoor | A | High | ... | ... |
| Indoor | B | High | ... | ... |
| Outdoor | A | Low | ... | ... |
| Outdoor | B | Low | ... | ... |

Bảng này giúp thấy device effect có còn xuất hiện khi so trong cùng môi trường/SNR hay không. Nếu một tổ hợp không có mẫu, đừng suy diễn kết quả của tổ hợp đó từ nhóm khác.

### 7.3. Error gallery cần có đối chứng

Mỗi ví dụ nên lưu:

- Recording/segment ID.
- Reference và prediction.
- Score/confidence và threshold.
- Environment/device/SNR metadata.
- Waveform và spectrogram.
- Vùng thời gian của lỗi hoặc event.
- Model version và preprocessing version.
- Nhãn đã được kiểm tra hay chưa.
- Ví dụ đúng tương tự làm đối chứng.

Với ASR, highlight từ bị xóa/thay/chèn và nghe lại vùng xung quanh. Với classification, hiển thị top predicted classes và score. Với event detection, overlay event intervals và timestamp.

Chỉ xem ví dụ sai có thể dẫn đến selection bias. Nên chọn cả lỗi lẫn mẫu đúng từ cùng slice để tìm đặc điểm phân biệt.

### 7.4. Phân biệt lỗi mô hình và lỗi nhãn

Khi một recording được nhận sai:

- Nghe lại bằng tai nghe phù hợp.
- Kiểm tra waveform có clipping, mất kênh hoặc hỏng file không.
- Kiểm tra transcript/label và timestamp.
- Xác định có nhiều cách diễn giải hợp lệ không.
- Đánh dấu annotation uncertain nếu không thể xác minh.

Không tự sửa nhãn chỉ vì mô hình dự đoán khác. Quy trình adjudication nên độc lập với dự đoán model hoặc có người đánh giá thứ hai.

## 8. Độ bất định và cỡ mẫu của từng nhóm

Metric theo slice có thể dao động mạnh khi số mẫu ít. Ví dụ, 2 lỗi trên 10 mẫu là error rate 20%, nhưng khoảng bất định rộng hơn nhiều so với 200 lỗi trên 1.000 mẫu cùng tỷ lệ.

### 8.1. Luôn báo support

Tùy task, support có thể là:

- Số recording.
- Số speaker/session/site/device.
- Số utterance và số từ reference.
- Số event hoặc số giờ audio.
- Số mẫu mỗi lớp.

Một nhóm có 10.000 segment nhưng chỉ đến từ hai recording không tương đương 10.000 quan sát độc lập.

### 8.2. Bootstrap theo đơn vị độc lập

Khi tính khoảng tin cậy, không nên bootstrap ngẫu nhiên từng frame/segment nếu nhiều segment đến từ cùng recording hoặc speaker. Có thể bootstrap theo cluster như recording, session, speaker hoặc site tùy đơn vị độc lập phù hợp.

Quy trình khái niệm:

1. Lấy mẫu lại các cluster có hoàn lại.
2. Lấy toàn bộ quan sát thuộc cluster được chọn.
3. Tính metric cho lần bootstrap.
4. Lặp nhiều lần.
5. Lấy percentile interval hoặc phương pháp interval phù hợp.

Nếu mục tiêu là generalization sang site mới, site có thể là đơn vị bootstrap quan trọng hơn segment. Số cluster quá ít sẽ khiến khoảng tin cậy không ổn định; cần nêu giới hạn.

### 8.3. Micro và macro aggregation

- **Micro aggregation:** gộp tất cả đơn vị lỗi/đúng trước khi tính metric; nhóm lớn đóng góp nhiều hơn.
- **Macro aggregation:** tính metric từng nhóm rồi lấy trung bình; mỗi nhóm có trọng số ngang nhau.
- **Weighted macro:** trung bình theo support hoặc trọng số đã định.

Không có lựa chọn luôn đúng. Với ASR, micro WER theo từ phản ánh tổng lỗi trên tổng từ; macro WER theo speaker có thể trả lời liệu người nói trung bình có được phục vụ công bằng không. Hãy báo cách tổng hợp và không chỉ đưa một con số.

## 9. Tách ảnh hưởng device, environment và SNR

Các yếu tố có thể tương quan. Một thiết bị có thể thường được dùng ở nơi ồn; người nói có thể đứng xa microphone trong phòng lớn; codec có thể thay đổi cùng sample rate. Do đó, metric theo nhóm là bước khám phá, còn thí nghiệm đối chứng mới giúp tách nguyên nhân.

### 9.1. Ma trận chéo

Thiết kế thu có kiểm soát có thể ghi cùng nội dung bằng nhiều thiết bị trong nhiều môi trường:

| | Môi trường 1 | Môi trường 2 |
|---|---|---|
| Device A | Recording A1 | Recording A2 |
| Device B | Recording B1 | Recording B2 |
| Device C | Recording C1 | Recording C2 |

Giữ nội dung, người nói, khoảng cách và hướng càng giống nhau càng tốt; ghi lại những gì không thể giữ cố định. Nếu thiết bị không thể ghi đồng thời, thứ tự thu và biến thiên nguồn âm cần được cân nhắc.

### 9.2. Paired recording

Paired recording dùng cùng một nguồn âm hoặc cùng nội dung được ghi trong nhiều điều kiện. Khi so sánh, mỗi cặp chia sẻ nội dung nên giảm một phần biến thiên do nội dung.

Ví dụ:

- Cùng người nói đọc cùng câu trên microphone A và B.
- Cùng event âm thanh được ghi ở hai khoảng cách.
- Cùng recording clean được trộn với nhiều noise/SNR tổng hợp.

Paired design không loại bỏ mọi khác biệt: vị trí, thời gian, hướng, AGC và phản xạ có thể thay đổi. Cần ghi lại điều kiện thực tế.

### 9.3. Factorial experiment

Có thể xem device, environment và SNR là các yếu tố trong thiết kế factorial. Ví dụ:

- Device: A/B.
- Environment: quiet/reverberant/noisy.
- SNR: 20/10/0 dB.

Không phải lúc nào cũng cần thử mọi tổ hợp. Nhưng nếu một tổ hợp không được quan sát, không nên khẳng định đã đo được interaction của tổ hợp đó.

### 9.4. Phân tích hồi quy hoặc mixed-effects

Khi có đủ dữ liệu, có thể mô hình hóa error outcome theo SNR, device, environment và tương tác giữa chúng. Với dữ liệu phân cấp, random effects cho speaker/session/site có thể giúp phản ánh sự phụ thuộc giữa các recording cùng nhóm.

Một mô hình thống kê không tự sửa thiết kế dữ liệu thiếu overlap. Nếu device A chỉ xuất hiện trong indoor và B chỉ xuất hiện outdoor, hệ số device và environment khó tách riêng dù dùng mô hình phức tạp.

## 10. Ví dụ Python: tính SNR khi biết clean và noise

Đoạn mã sau dùng NumPy. Hai waveform phải được căn chỉnh, cùng sample rate và cùng vùng thời gian. Với speech, nên truyền riêng vùng active speech hoặc áp dụng mask trước khi tính.

~~~python
import numpy as np

def rms(signal):
    signal = np.asarray(signal, dtype=np.float64)
    if signal.size == 0:
        raise ValueError("signal must not be empty")
    return np.sqrt(np.mean(signal ** 2))

def snr_db(clean, noise, eps=1e-12):
    clean = np.asarray(clean, dtype=np.float64)
    noise = np.asarray(noise, dtype=np.float64)

    if clean.shape != noise.shape:
        raise ValueError("clean and noise must be aligned and have same shape")

    signal_power = np.mean(clean ** 2)
    noise_power = np.mean(noise ** 2)

    if signal_power < eps and noise_power < eps:
        return float("nan")
    if noise_power < eps:
        return float("inf")
    if signal_power < eps:
        return float("-inf")

    return 10.0 * np.log10((signal_power + eps) / noise_power)

def mix_at_snr(clean, noise, target_snr_db):
    clean = np.asarray(clean, dtype=np.float32)
    noise = np.asarray(noise, dtype=np.float32)

    if clean.shape != noise.shape:
        raise ValueError("clean and noise must have same shape")

    clean_rms = rms(clean)
    noise_rms = rms(noise)

    if clean_rms == 0:
        raise ValueError("clean signal is silent")
    if noise_rms == 0:
        raise ValueError("noise signal is silent")

    noise_scale = clean_rms / (
        noise_rms * (10.0 ** (target_snr_db / 20.0))
    )
    scaled_noise = noise * noise_scale
    mixture = clean + scaled_noise

    return mixture, scaled_noise
~~~

Ví dụ:

~~~python
mixture, scaled_noise = mix_at_snr(
    clean=clean_waveform,
    noise=noise_waveform,
    target_snr_db=5.0,
)

measured = snr_db(clean_waveform, scaled_noise)
print("measured SNR:", measured)
~~~

Nếu hai waveform có silence hoặc noise không dừng, SNR đo trên toàn đoạn có thể không phản ánh SNR trong vùng mục tiêu. Hãy tính trên cùng active region và ghi rõ phương pháp. Hàm trên cũng không tự chống clipping; kiểm tra peak của mixture trước khi lưu hoặc phát.

## 11. Ví dụ Python: tổng hợp lỗi theo environment/device/SNR

Giả sử có một bảng prediction với mỗi hàng là một utterance hoặc recording. Với classification, có thể tính error rate và macro-F1 theo nhóm:

~~~python
import pandas as pd
from sklearn.metrics import f1_score

# Mỗi hàng gồm y_true, y_pred, environment, device_id, snr_bin.
def summarize_classification(frame, group_columns, class_labels):
    rows = []

    for keys, group in frame.groupby(group_columns, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)

        row = dict(zip(group_columns, keys))
        row["n_samples"] = len(group)
        row["error_rate"] = (group["y_true"] != group["y_pred"]).mean()
        row["macro_f1"] = f1_score(
            group["y_true"],
            group["y_pred"],
            labels=class_labels,
            average="macro",
            zero_division=0,
        )
        rows.append(row)

    return pd.DataFrame(rows)

class_labels = ["class_a", "class_b", "class_c"]  # Taxonomy đầy đủ của bài toán.

by_environment = summarize_classification(
    predictions,
    ["environment"],
    class_labels,
)

by_device_and_snr = summarize_classification(
    predictions,
    ["device_id", "snr_bin"],
    class_labels,
)

print(by_environment.sort_values("error_rate", ascending=False))
print(by_device_and_snr)
~~~

Cần bảo đảm các nhóm có cùng tập class được diễn giải nhất quán. Macro-F1 của nhóm thiếu một số lớp có thể không so trực tiếp với nhóm có đầy đủ class; nên báo class support và confusion matrix theo nhóm.

### 11.1. WER theo nhóm cho ASR

Nếu dùng thư viện tính WER như jiwer, có thể tổng hợp theo environment/device:

~~~python
import pandas as pd
from jiwer import wer

def summarize_wer(frame, group_columns):
    rows = []

    for keys, group in frame.groupby(group_columns, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)

        row = dict(zip(group_columns, keys))
        row["n_utterances"] = len(group)
        row["n_reference_words"] = sum(
            len(text.split()) for text in group["reference"]
        )
        row["micro_wer"] = wer(
            group["reference"].tolist(),
            group["hypothesis"].tolist(),
        )
        rows.append(row)

    return pd.DataFrame(rows)
~~~

Chuẩn hóa văn bản (lowercase, punctuation, tokenization, number normalization) phải thống nhất trước khi tính. Nếu ngôn ngữ không tách từ bằng khoảng trắng đơn giản, cách đếm từ trong ví dụ cần thay bằng tokenizer phù hợp. Không lấy trung bình WER từng utterance nếu mục tiêu là micro WER; đó là hai phép tổng hợp khác nhau.

## 12. Quy trình phân tích lỗi có thể tái lập

1. **Khóa checkpoint:** ghi model version, code revision và preprocessing version.
2. **Khóa tập đánh giá:** lưu split manifest, recording/session/site/device IDs.
3. **Kiểm tra metadata:** tỷ lệ unknown, giá trị thiếu và tính nhất quán giữa file với metadata.
4. **Kiểm tra chất lượng tín hiệu:** sample rate, channel layout, clipping, peak/RMS, duration và corruption.
5. **Tính/ước lượng SNR:** ghi phương pháp, vùng thời gian và confidence.
6. **Tính metric tổng thể:** theo protocol task-specific.
7. **Tạo slice một chiều:** environment, device, SNR, noise type, speaker/session.
8. **Tạo slice giao nhau:** chỉ phân tích tổ hợp có support đủ và có overlap.
9. **Lập error gallery:** xem lỗi cùng ví dụ đúng tương ứng.
10. **Rà soát nhãn:** xác minh lỗi annotation và alignment.
11. **Đặt giả thuyết:** device response, reverberation, competing speech, clipping hoặc mismatch preprocessing.
12. **Thiết kế ablation/paired test:** thay một yếu tố có kiểm soát.
13. **Đo độ bất định:** bootstrap theo cluster phù hợp.
14. **Báo cáo giới hạn:** nêu nhóm ít mẫu, metadata không chắc chắn và các yếu tố chưa tách được.

## 13. Biện pháp cải thiện theo nguyên nhân

Không nên áp dụng mọi kỹ thuật robustness cùng lúc rồi chỉ nhìn điểm tổng thể. Chọn can thiệp theo giả thuyết và đo riêng tác động.

### 13.1. Noise augmentation

Trộn clean audio với noise từ nhiều nguồn và SNR khác nhau có thể tăng độ đa dạng điều kiện. Cần:

- Dùng noise phù hợp với triển khai.
- Tránh cùng noise recording rò rỉ giữa train/test.
- Chọn SNR range dựa trên dữ liệu thật.
- Giữ tỷ lệ clean/noisy hợp lý.
- Kiểm tra clipping sau mixing.
- Đánh giá riêng trên noise unseen.

Noise augmentation không tự mô phỏng đáp tuyến microphone, reverberation hoặc AGC.

### 13.2. Reverberation augmentation

Room impulse response (RIR) có thể được dùng để mô phỏng phản xạ phòng. Khi convolution clean speech với RIR, cần kiểm soát direct-to-reverberant ratio, độ dài tail và mức âm.

RIR tổng hợp có thể không đại diện mọi phòng thực. Nên bổ sung recording thật và đánh giá trên site chưa thấy nếu mục tiêu là chuyển môi trường.

### 13.3. Device/channel augmentation

Có thể mô phỏng biến thiên phổ, EQ, filtering, compression, resampling hoặc codec để tăng độ bền vững. Tuy nhiên, augmentation quá mạnh có thể tạo tín hiệu phi thực tế hoặc xóa đặc trưng quan trọng của task.

Nếu có nhiều thiết bị thật, nên giữ một số thiết bị hoàn toàn ngoài train để đánh giá transfer.

### 13.4. Denoising, beamforming và adaptation

- Denoising có thể giảm noise nhưng cũng có thể xóa âm vị hoặc transient của event.
- Beamforming tận dụng nhiều microphone và channel geometry; không áp dụng được nếu chỉ có mono.
- Feature normalization có thể giảm biến thiên mức nhưng không sửa mọi spectral mismatch.
- Device/domain adaptation có thể hữu ích khi có dữ liệu đại diện từ domain mới; phải đánh giá trên holdout độc lập.
- Threshold calibration theo domain cần validation data và policy rõ ràng.

Mỗi bước tiền xử lý mới tạo thêm một nguồn biến thiên. Cần kiểm tra cả chất lượng đầu ra lẫn metric downstream.

### 13.5. Thu thập dữ liệu bổ sung

Nếu lỗi tập trung ở một môi trường hoặc thiết bị quan trọng, thu thêm dữ liệu có thể hiệu quả hơn tăng độ phức tạp mô hình. Ưu tiên:

- Các tổ hợp device/environment còn thiếu.
- SNR thấp nhưng vẫn nằm trong phạm vi sản phẩm cần hỗ trợ.
- Speaker/session mới.
- Noise type gây nhầm lẫn.
- Các mẫu lỗi có annotation đã xác minh.

Không nên chỉ bổ sung các mẫu mô hình đã sai mà bỏ qua đại diện phân phối triển khai.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ báo metric tổng thể | Che giấu nhóm device/environment có lỗi cao | Báo slice và support. |
| Kết luận device gây lỗi từ bảng một chiều | Device có thể bị confound với môi trường/SNR | Dùng dữ liệu chéo hoặc paired experiment. |
| Xem SNR là thước đo đầy đủ độ khó | Bỏ qua reverberation, competing speech và clipping | Báo thêm noise type, RT60, distance và signal quality. |
| Tính SNR trên cả đoạn silence | Ước lượng lệch so với vùng speech active | Xác định active region và ghi phương pháp. |
| Gộp SNR measured với estimated | Hai loại số có độ tin cậy khác nhau | Lưu SNR method và phân tích riêng. |
| Bootstrap từng frame/segment độc lập | Khoảng tin cậy quá hẹp do tương quan | Bootstrap theo recording/session/speaker/site. |
| Nhóm ít mẫu nhưng xếp hạng như nhóm lớn | Kết luận không ổn định | Báo support, interval và giới hạn. |
| Chia train/test ngẫu nhiên theo clip | Clip cùng recording/device/session rò rỉ | Group split theo deployment target. |
| Downmix mọi recording thành mono | Mất spatial cues hoặc gây triệt tiêu pha | Giữ multichannel khi task cần và kiểm tra downmix. |
| Thêm noise augmentation rồi kết luận đã robust | Chỉ cải thiện trên noise mô phỏng | Test trên recording thật và domain unseen. |
| Denoise trước mọi model | Có thể xóa tín hiệu mục tiêu | Ablation có/không denoise và đo metric task. |
| Sửa nhãn theo dự đoán model | Đưa bias của model vào ground truth | Adjudication độc lập và audit annotation. |
| Chỉ lưu SNR value | Không thể tái lập phép đo | Lưu method, active region, channel và estimator. |

## 15. Bài tập tự luyện

**Bài 1 — Tính SNR.** Một đoạn clean speech có RMS bằng 0.2; noise đã căn chỉnh có RMS bằng 0.02 trên cùng vùng đo. Tính SNR theo dB. Nếu noise tăng gấp đôi biên độ, SNR thay đổi bao nhiêu dB?

**Bài 2 — Trộn noise.** Clean speech có RMS 0.1, noise có RMS 0.05. Muốn tạo mixture ở SNR 10 dB, hãy tính hệ số scale noise \(\alpha\). Nêu hai kiểm tra cần làm sau khi trộn.

**Bài 3 — Confounding.** Trong test set, microphone A chỉ xuất hiện indoor, microphone B chỉ xuất hiện outdoor. Model lỗi nhiều hơn trên B. Có thể kết luận microphone B kém hơn không? Thiết kế dữ liệu hoặc thí nghiệm nào giúp tách hai yếu tố?

**Bài 4 — Chọn split.** Một dataset có 500 recording, mỗi recording được cắt thành 20 clip; nhiều recording dùng chung speaker và thiết bị. Mục tiêu là đánh giá trên speaker mới. Nên split theo đơn vị nào và vì sao random split theo clip gây leakage?

**Bài 5 — Metric ASR.** Một nhóm có 100 reference words với 10 substitution, 5 deletion và 5 insertion. Tính micro WER. Vì sao không thể chỉ báo số utterance khi so sánh hai nhóm có độ dài transcript khác nhau?

**Bài 6 — SNR và độ khó.** Hai recording cùng SNR 5 dB; một recording có tiếng quạt ổn định, recording còn lại có competing speech. Vì sao model có thể lỗi khác nhau? Hãy nêu metadata bổ sung.

**Bài 7 — Độ bất định.** Nhóm A có 10 recording và 2 lỗi; nhóm B có 1.000 recording và 200 lỗi. Cả hai có error rate 20%. Vì sao không nên xem độ chắc chắn của hai ước lượng là như nhau? Nên bootstrap theo đơn vị nào nếu các recording trong cùng session có tương quan?

**Bài 8 — Thiết kế cải thiện.** Một ASR có WER tốt trên microphone train nhưng kém trên một thiết bị mới, đặc biệt trong phòng vang. Đề xuất một kế hoạch kiểm tra và tối thiểu ba ablation/can thiệp có thể xác nhận riêng ảnh hưởng device và reverberation.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(20\log_{10}(0.2/0.02)=20\) dB. Nếu noise tăng gấp đôi biên độ, công suất tăng gấp bốn, SNR giảm \(10\log_{10}(4)\approx6.02\) dB, còn khoảng 13.98 dB.
2. \(\alpha=0.1/(0.05\times10^{10/20})=0.1/(0.05\times3.162)\approx0.632\). Sau mixing, đo lại SNR trên cùng vùng; kiểm tra peak/clipping và căn chỉnh waveform.
3. Không. Device và environment bị confound hoàn toàn. Ghi cùng môi trường bằng cả hai thiết bị hoặc cùng thiết bị ở cả hai môi trường, tốt nhất paired với cùng nguồn âm/nội dung và điều kiện vị trí được kiểm soát.
4. Split theo speaker_id, bảo đảm mọi recording/clip của một speaker chỉ nằm trong một split. Random split theo clip có thể để cùng speaker, session và recording xuất hiện ở train/test.
5. WER \(=(10+5+5)/100=20\%\). Số utterance không phản ánh số từ tham chiếu; nhóm có transcript dài/ngắn khác nhau cần denominator theo từ và support rõ ràng.
6. SNR chỉ so năng lượng tổng; phổ và tính biến thiên của noise khác nhau. Competing speech có cấu trúc giống speech mục tiêu và gây masking ngôn ngữ. Bổ sung noise_type, speech activity, speaker overlap, spectral profile, reverberation và distance.
7. Tỷ lệ giống nhau nhưng nhóm A có ít quan sát hơn nên khoảng bất định rộng hơn. Nếu recording cùng session tương quan, bootstrap theo session; nếu mục tiêu site mới, cân nhắc cluster theo site.
8. Kiểm tra metadata, clipping, sample rate, channel, response và RIR; tạo paired recording trên thiết bị cũ/mới trong cùng phòng; so sánh clean/noisy và dry/reverberant. Ablation: device/channel augmentation; RIR/reverberation augmentation; denoising hoặc dereverberation; fine-tune/adaptation trên một tập train domain mới và test trên session/device holdout. Báo WER theo device, RT60/SNR, latency và confidence interval.

</details>

## Ghi nhớ khi áp dụng

- **Environment**, **device** và **SNR** là các yếu tố liên quan nhưng khác nhau; một metric theo nhóm chưa đủ để kết luận nguyên nhân.
- SNR được tính từ công suất signal/noise hoặc RMS trên cùng vùng đo; với speech cần xác định active region và cách xử lý silence.
- SNR không mô tả hết reverberation, competing speech, clipping, microphone response hoặc noise type.
- Lưu metadata ở cấp recording/session/device/site và ghi phương pháp đo SNR, không chỉ lưu một con số.
- Chọn group split theo mục tiêu triển khai; tránh để clip cùng recording/speaker/session rò rỉ giữa train và test.
- Báo metric task-specific theo slice cùng support; với ASR cần số từ reference và cách tính micro/macro WER.
- Đo độ bất định theo cluster độc lập phù hợp, không bootstrap từng frame/clip có tương quan như các mẫu độc lập.
- Dùng paired/crossed experiment để tách device, environment và SNR; ghi rõ yếu tố chưa thể kiểm soát.
- Chọn augmentation, denoising, adaptation hoặc thu thập thêm dữ liệu dựa trên giả thuyết đã kiểm chứng và đánh giá lại trên domain holdout.
