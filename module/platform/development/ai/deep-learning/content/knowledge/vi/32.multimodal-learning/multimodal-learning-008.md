# Xử lý thiếu phương thức, nhiễu và dữ liệu không đồng bộ

Hệ thống học đa phương thức thường kết hợp nhiều nguồn như ảnh, văn bản, âm thanh, video và tín hiệu cảm biến. Trong dữ liệu thực tế, không phải lúc nào mọi nguồn cũng có mặt, có chất lượng tốt hoặc được ghi nhận cùng thời điểm. Một camera có thể mất khung hình, microphone có thể bị nhiễu, bản ghi văn bản có thể thiếu trường, hoặc đồng hồ của hai cảm biến có thể lệch nhau.

Một mô hình chỉ hoạt động tốt khi tất cả modality đều đầy đủ và sạch sẽ dễ thất bại khi triển khai. Vì vậy, hệ thống cần phân biệt **thiếu phương thức**, **hỏng hoặc nhiễu trong phương thức**, và **không đồng bộ theo thời gian**. Mỗi tình huống cần cách biểu diễn và đánh giá riêng. Availability mask giúp mô hình biết nguồn nào hiện diện; noise-aware encoding và reliability-aware fusion giúp giảm ảnh hưởng của nguồn kém chất lượng; temporal alignment giúp kết hợp các quan sát có timestamp khác nhau.

Bài học thuộc chương **Học đa phương thức** của mô-đun **AI_DEEP_LEARNING**. Nội dung tập trung vào xử lý thiếu phương thức, nhiễu và dữ liệu không đồng bộ, từ thiết kế dữ liệu và kiến trúc đến huấn luyện, đánh giá và triển khai bằng PyTorch.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt modality missing, modality corruption/noise và temporal asynchrony.
2. Phân loại cơ chế thiếu dữ liệu: thiếu hoàn toàn, thiếu từng phần, thiếu ngẫu nhiên và thiếu có điều kiện.
3. Biểu diễn availability bằng mask và truyền thông tin đó vào mô hình.
4. Phân biệt masking, imputation và modality dropout.
5. Thiết kế fusion có khả năng hoạt động khi một hoặc nhiều modality vắng mặt.
6. Đánh giá độ tin cậy của từng modality và giảm ảnh hưởng nguồn nhiễu.
7. Phân biệt nhiễu ngẫu nhiên, outlier, lỗi cảm biến và domain shift.
8. Đồng bộ dữ liệu bằng timestamp, resampling, windowing và alignment.
9. Xử lý dữ liệu không đồng bộ bằng late fusion, temporal pooling hoặc cross-attention có mask.
10. Triển khai missing-aware fusion và modality dropout bằng PyTorch.
11. Xây dựng đánh giá theo từng pattern thiếu, mức nhiễu và độ lệch thời gian.
12. Tránh leakage khi tạo missingness, noise augmentation và temporal split.

## 2. Ba vấn đề cần phân biệt

### 2.1. Thiếu phương thức (missing modality)

Một modality bị thiếu khi hệ thống không nhận được dữ liệu của nguồn đó cho một mẫu hoặc một khoảng thời gian.

Ví dụ:

- Ảnh có nhưng không có caption.
- Camera hoạt động nhưng microphone mất tín hiệu.
- Một cảm biến không gửi dữ liệu trong một khoảng thời gian.
- Video có metadata nhưng thiếu một số frame hoặc stream phụ.
- Một bản ghi bệnh án không có kết quả của một loại xét nghiệm.

Thiếu phương thức có thể xảy ra ở cấp toàn bộ mẫu, từng đoạn thời gian, từng vùng dữ liệu hoặc từng trường. Không nên dùng cùng một cách xử lý cho mọi pattern.

### 2.2. Nhiễu hoặc hỏng phương thức (noisy/corrupted modality)

Modality vẫn hiện diện nhưng giá trị quan sát không đáng tin cậy hoặc bị biến dạng.

Ví dụ:

- Ảnh mờ, thiếu sáng, bị che khuất hoặc nén mạnh.
- Âm thanh có tiếng ồn nền, clipping hoặc reverberation.
- Văn bản có lỗi OCR, chính tả, ký tự thiếu hoặc nội dung không liên quan.
- Cảm biến có spike, drift, dropout ngắn hoặc sai đơn vị.
- Video có frame bị nhòe hoặc bitrate thấp.

Một tensor toàn số 0 có thể là dữ liệu hợp lệ trong một số miền, vì vậy không thể suy ra modality bị thiếu chỉ từ giá trị tensor. Hệ thống cần metadata hoặc mask hiện diện riêng.

### 2.3. Dữ liệu không đồng bộ (asynchronous modalities)

Các modality có mặt nhưng được ghi nhận ở thời điểm hoặc tần số khác nhau.

Ví dụ:

- Video 30 frame/giây và telemetry 10 mẫu/giây.
- Âm thanh waveform ở 16 kHz và metadata chỉ cập nhật mỗi giây.
- GPS có timestamp không đều, trong khi IMU ghi ở tần số cao.
- Caption được tạo sau sự kiện, không đồng thời với frame.
- Các thiết bị có clock offset hoặc network latency khác nhau.

Không đồng bộ không nhất thiết có nghĩa dữ liệu bị thiếu hoặc bị nhiễu. Đây là vấn đề quan hệ thời gian: mô hình cần biết quan sát nào tương ứng với khoảng thời gian nào và mức sai lệch có thể chấp nhận.

### 2.4. Bảng phân biệt

| Tình huống | Dữ liệu đầu vào | Thông tin cần cung cấp | Cách xử lý thường gặp |
|---|---|---|---|
| Thiếu modality | Không có một nguồn | Availability mask | Masking, modality dropout, fallback |
| Nhiễu modality | Có dữ liệu nhưng kém tin cậy | Quality/reliability signal nếu có | Denoising, robust loss, gated fusion |
| Không đồng bộ | Có dữ liệu ở timestamp khác nhau | Timestamp, duration, clock metadata | Resampling, alignment, temporal attention |
| Thiếu từng đoạn | Có modality nhưng có gap | Temporal validity mask | Masked temporal encoder, interpolation có kiểm soát |
| Sai lệch phân phối | Có dữ liệu nhưng khác domain | Domain/source metadata | Augmentation, adaptation, calibration |

Một mẫu có thể đồng thời có nhiều vấn đề. Ví dụ, microphone có tiếng ồn và timestamp lệch với video, trong khi một số frame lại bị mất. Pipeline cần lưu riêng từng loại trạng thái để mô hình và phép đánh giá hiểu đúng nguyên nhân.

## 3. Cơ chế thiếu dữ liệu và pattern missingness

### 3.1. Missing completely at random (MCAR)

MCAR mô tả trường hợp xác suất thiếu không phụ thuộc vào giá trị quan sát hay giá trị bị thiếu. Ví dụ, một gói dữ liệu bị mất do lỗi truyền mạng ngẫu nhiên, độc lập với nội dung cảm biến.

Trong thực tế, MCAR là giả định mạnh. Có thể dùng làm baseline cho augmentation, nhưng không nên mặc định dữ liệu sản phẩm tuân theo MCAR.

### 3.2. Missing at random (MAR)

MAR nghĩa là xác suất thiếu có thể phụ thuộc vào các biến đã quan sát. Ví dụ, camera phụ thường không hoạt động ở một loại thiết bị hoặc một ca vận hành được ghi nhận trong metadata.

Nếu biến giải thích missingness được quan sát và đưa vào mô hình hoặc sampler, có thể mô phỏng pattern gần với dữ liệu triển khai hơn.

### 3.3. Missing not at random (MNAR)

MNAR xảy ra khi xác suất thiếu phụ thuộc vào giá trị chưa quan sát hoặc trạng thái liên quan trực tiếp đến dữ liệu bị thiếu.

Ví dụ:

- Cảm biến quá tải đúng lúc tín hiệu vượt ngưỡng.
- Người dùng có xu hướng bỏ qua một trường nhập khi tình huống khó.
- Camera mất hình khi điều kiện ánh sáng xấu.
- Một phép đo không được thực hiện khi hệ thống dự đoán tình trạng bình thường.

MNAR có thể tạo bias nghiêm trọng. Modality dropout ngẫu nhiên trong training không tự động giải quyết được cơ chế thiếu có điều kiện. Cần phân tích quy trình thu thập và đánh giá riêng trên nhóm có pattern thiếu tương tự triển khai.

### 3.4. Pattern thiếu theo cấp độ

Có thể phân loại:

- **Sample-level missing:** toàn bộ modality vắng mặt cho một mẫu.
- **Segment-level missing:** modality mất trong một đoạn thời gian.
- **Feature-level missing:** một số trường hoặc feature bị thiếu.
- **Spatial missing:** một vùng ảnh hoặc vùng tín hiệu không quan sát được.
- **Intermittent missing:** modality xuất hiện và biến mất theo từng thời điểm.
- **Source-level missing:** một thiết bị hoặc nguồn dữ liệu mất trong cả phiên.

Mỗi cấp độ cần mask có shape và semantics tương ứng. Một mask [B,M] có thể biểu diễn availability toàn modality, nhưng không đủ mô tả frame-level validity hoặc pixel-level occlusion.

### 3.5. Missingness có thể là tín hiệu

Việc một nguồn vắng mặt đôi khi có ý nghĩa dự báo. Ví dụ, thiết bị ngừng gửi dữ liệu có thể liên quan đến trạng thái vận hành. Nếu missingness có thông tin, availability indicator có thể được đưa vào mô hình.

Tuy nhiên, cần kiểm tra khả năng leakage: nếu missing flag được tạo từ một quy trình chỉ xảy ra sau khi target đã biết, mô hình có thể học shortcut không hợp lệ. Missingness indicator phải phản ánh thông tin có sẵn tại thời điểm inference.

## 4. Biểu diễn availability và validity mask

### 4.1. Modality availability mask

Với batch \(B\) và \(M\) modality, định nghĩa:

\[
a\in\{0,1\}^{B\times M},
\]

trong đó:

\[
a_{i,m}=
\begin{cases}
1,&\text{modality }m\text{ có mặt ở mẫu }i,\\
0,&\text{modality }m\text{ bị thiếu ở mẫu }i.
\end{cases}
\]

Mask cần được tạo từ trạng thái thực tế của nguồn, không dựa vào việc tensor có toàn số 0 hay không.

Ví dụ với ba modality image, text, audio:

~~~text
Sample 0: image=1, text=1, audio=1  → [1, 1, 1]
Sample 1: image=1, text=0, audio=1  → [1, 0, 1]
Sample 2: image=0, text=1, audio=0  → [0, 1, 0]
~~~

### 4.2. Temporal validity mask

Nếu một modality là chuỗi có chiều thời gian \(T_m\), có thể dùng mask:

\[
a^{(m)}\in\{0,1\}^{B\times T_m}.
\]

Mask này cho biết timestep nào hợp lệ. Với dữ liệu có cả padding và gap, cần phân biệt:

- Padding: vị trí được thêm để các chuỗi trong batch có cùng chiều dài.
- Missing timestep: vị trí lẽ ra có quan sát nhưng dữ liệu không được ghi nhận.
- Invalid/corrupted timestep: có quan sát nhưng bị đánh dấu không đáng tin cậy.

Ba trạng thái này có thể cần mask riêng hoặc một validity code nhiều giá trị.

### 4.3. Spatial hoặc token mask

Với ảnh, mask có thể ở cấp pixel, patch hoặc region. Với văn bản, attention mask biểu diễn token hợp lệ và padding. Với audio, frame mask có thể đánh dấu các đoạn waveform/spectrogram hợp lệ.

Không nên nhầm token padding mask với modality availability mask. Một text stream có mặt nhưng một số token bị padding vẫn là modality hiện diện.

### 4.4. Truyền mask vào mô hình

Mask có thể được dùng theo nhiều cách:

1. Loại embedding của modality vắng mặt khỏi fusion.
2. Đưa availability vector vào fusion network như feature bổ sung.
3. Mask attention keys/values để không attend vào vị trí không hợp lệ.
4. Chọn fallback branch khi không đủ modality.
5. Tạo loss chỉ trên task/target có nhãn và input hợp lệ.

Nếu dùng zero vector làm embedding thay thế, vẫn cần mask riêng. Một zero vector có thể là output hợp lệ hoặc có thể trở thành giá trị mà mạng học cách diễn giải như một modality thật.

## 5. Chiến lược xử lý thiếu modality

### 5.1. Modality dropout

Modality dropout ngẫu nhiên tắt một hoặc nhiều modality trong quá trình training để mô hình học cách hoạt động với các tổ hợp đầu vào khác nhau.

Với availability mask ban đầu \(a\), lấy dropout mask \(d\):

\[
d_{i,m}\sim\operatorname{Bernoulli}(1-p_m),
\]

sau đó:

\[
a'_{i,m}=a_{i,m}d_{i,m}.
\]

Chỉ dropout những modality vốn có mặt. Không thể làm modality thiếu trở thành có mặt bằng dropout.

Ưu điểm:

- Tạo nhiều pattern thiếu trong training.
- Giảm phụ thuộc vào một modality duy nhất.
- Chuẩn bị mô hình cho modality dropout khi inference.

Hạn chế:

- Dropout quá mạnh làm mô hình ít học được lợi ích của modality.
- Pattern dropout không giống missingness thực tế có thể gây mismatch.
- Mô hình có thể học chiến lược bỏ qua modality yếu nếu xác suất dropout không cân bằng.

### 5.2. Drop theo tổ hợp modality

Nếu có \(M\) modality, về lý thuyết có \(2^M\) tổ hợp availability, gồm cả trường hợp không có modality nào. Với M lớn, không thể bảo đảm sampling đều tất cả tổ hợp trong mỗi epoch.

Có thể:

- Ưu tiên pattern phổ biến trong production.
- Oversample pattern hiếm nhưng quan trọng.
- Giữ một tỷ lệ batch có đủ modality để học tương tác liên phương thức.
- Bảo đảm không tạo pattern không thể xảy ra theo quy tắc nghiệp vụ.
- Báo cáo hiệu quả riêng theo từng tổ hợp.

Không nên huấn luyện trên pattern toàn bộ modality bị tắt nếu task không có input hợp lệ. Cần loại mẫu đó hoặc dùng một nhánh fallback có thông tin khác.

### 5.3. Masked fusion

Masked fusion bỏ qua modality không có mặt khi tổng hợp feature. Ví dụ, nếu có embedding \(h_m\), có thể tính trung bình có mask:

\[
h_{\mathrm{fused}}
=
\frac{\sum_{m=1}^{M}a_m h_m}
{\max(\sum_m a_m,1)}.
\]

Nếu mọi modality đều vắng mặt, mẫu số tránh chia cho 0 nhưng vector kết quả không có thông tin. Thực tế nên từ chối mẫu, yêu cầu fallback hoặc dùng một representation learned cho trường hợp no-input, tùy yêu cầu hệ thống.

### 5.4. Late fusion

Late fusion kết hợp dự đoán hoặc score của các nhánh sau khi từng modality được xử lý riêng.

Ví dụ:

\[
s(x)=
\frac{\sum_m a_m w_m s_m(x_m)}
{\sum_m a_m w_m}.
\]

Ưu điểm là dễ bỏ qua modality thiếu và dễ kiểm tra đóng góp từng nhánh. Hạn chế là khó khai thác tương tác tinh vi giữa các modality so với fusion ở feature level.

### 5.5. Gated fusion

Gated fusion học trọng số động theo input và có thể dùng quality features:

\[
w_m=
\operatorname{softmax}_m(g(h_1,\ldots,h_M,a,q)),
\]

trong đó \(q\) có thể là chỉ số chất lượng như blur score, SNR audio hoặc sensor health. Fusion:

\[
h=\sum_m \tilde{w}_m h_m,
\]

với:

\[
\tilde{w}_m=
\frac{a_mw_m}{\sum_j a_jw_j}
\]

nếu có ít nhất một modality hợp lệ.

Gating giúp giảm trọng số nguồn yếu, nhưng không bảo đảm độ tin cậy nếu quality features sai hoặc gate bị bias. Cần log phân phối gate weights và đánh giá theo mức nhiễu.

### 5.6. Imputation và generative completion

Imputation ước lượng dữ liệu thiếu từ các modality còn lại. Ví dụ, sinh caption từ ảnh hoặc ước lượng một sensor channel từ các channel khác.

Imputation có thể hữu ích khi downstream task cần dữ liệu ở định dạng đầy đủ, nhưng có rủi ro:

- Giá trị được điền là dự đoán, không phải quan sát thật.
- Mô hình có thể tạo chi tiết không có căn cứ.
- Sai số imputation truyền sang downstream task.
- Nếu không lưu provenance, hệ thống có thể coi dữ liệu sinh là dữ liệu đo thật.

Nên giữ cờ nguồn gốc (observed/imputed), uncertainty hoặc confidence, và đánh giá downstream với cả missing input lẫn imputed input. Không nên impute chỉ để làm tensor shape đồng nhất rồi bỏ mask.

### 5.7. Mixture of experts và fallback

Một hệ thống có thể có expert cho từng tổ hợp modality hoặc router chọn expert dựa trên availability. Điều này tăng tính chuyên biệt nhưng làm tăng số tham số, chi phí lưu trữ và độ phức tạp khi tổ hợp modality nhiều.

Một fallback đơn giản có thể là:

- Đủ modality: dùng multimodal model.
- Thiếu một nguồn: dùng missing-aware fusion.
- Chỉ còn một modality: dùng unimodal expert.
- Không còn input đáng tin cậy: abstain hoặc yêu cầu thu thập lại.

Fallback nên được thiết kế rõ và đánh giá như một phần của hệ thống.

## 6. Xử lý modality nhiễu hoặc không đáng tin cậy

### 6.1. Các dạng nhiễu

Nhiễu phụ thuộc modality:

| Modality | Nhiễu hoặc hỏng thường gặp | Kiểm tra phù hợp |
|---|---|---|
| Ảnh | Blur, occlusion, low light, compression | Blur/quality score, vùng hợp lệ |
| Âm thanh | Background noise, clipping, reverberation | SNR, clipping rate, VAD |
| Văn bản | OCR errors, typo, missing tokens | Confidence OCR, language/format checks |
| Video | Frame drops, blur, compression | Frame validity, temporal gaps |
| Cảm biến | Spike, drift, saturation, packet loss | Range checks, residuals, sensor health |

Nhiễu tổng hợp như Gaussian noise có thể dùng để kiểm tra độ nhạy, nhưng không thay thế đánh giá với lỗi thực tế.

### 6.2. Robust augmentation

Có thể tăng độ bền bằng augmentation phản ánh lỗi dự kiến:

- Ảnh: blur, brightness/contrast, crop, occlusion, compression.
- Âm thanh: thêm noise, thay đổi gain, reverberation, time masking.
- Văn bản: masking token, typo augmentation có kiểm soát, dropout span.
- Chuỗi thời gian: jitter, scaling, time masking, spike/dropout mô phỏng.
- Video: frame dropping, temporal crop, blur hoặc compression.

Augmentation cần giữ nguyên label semantics. Ví dụ, crop ảnh quá mạnh có thể loại đối tượng mục tiêu; time shift có thể thay đổi quan hệ nhân quả của chuỗi.

### 6.3. Quality-aware gating

Một quality estimator có thể dự đoán độ tin cậy \(q_m\) của từng modality. Gating dùng quality và feature để điều chỉnh trọng số.

Không nên xem quality score là ground truth tuyệt đối. Một ảnh tối có thể vẫn chứa thông tin hữu ích; một audio có SNR cao vẫn có thể không chứa sự kiện cần tìm. Cần huấn luyện và đánh giá quality estimator theo downstream utility.

### 6.4. Robust loss

Một số loss ít nhạy với outlier hơn MSE, chẳng hạn Huber loss:

\[
\mathcal{L}_{\delta}(e)=
\begin{cases}
\frac{1}{2}e^2,& |e|\leq\delta,\\
\delta(|e|-\frac{1}{2}\delta),& |e|>\delta.
\end{cases}
\]

Với classification, label smoothing hoặc focal loss có thể hữu ích trong một số tình huống nhưng không tự động xử lý input corruption. Robustness cần xét cả representation, fusion và training data.

### 6.5. Modality disagreement

Khi các modality đưa ra dự đoán mâu thuẫn, cần tránh lấy trung bình mù quáng. Có thể:

- Ước lượng uncertainty của từng nhánh.
- Dùng gate theo quality và consistency.
- Kiểm tra nguồn nào có timestamp hợp lệ.
- Chuyển sang expert hoặc rule fallback.
- Trả kết quả kèm confidence hoặc abstain nếu không đủ bằng chứng.

Disagreement cũng có thể phản ánh dữ liệu thật phức tạp, không nhất thiết một nguồn bị hỏng. Vì vậy, cần kiểm tra bằng nhãn và phân tích lỗi.

## 7. Dữ liệu không đồng bộ và căn chỉnh thời gian

### 7.1. Timestamp và clock domains

Mỗi quan sát nên đi kèm timestamp hoặc khoảng thời gian:

\[
x_m(t_{m,1}),x_m(t_{m,2}),\ldots
\]

Các nguồn có thể dùng clock khác nhau. Cần biết:

- Timestamp là thời gian thu nhận, thời gian gửi hay thời gian server nhận.
- Đơn vị và timezone.
- Clock offset và drift.
- Latency truyền dữ liệu.
- Duration của một quan sát, ví dụ audio clip hoặc video frame.

Nếu chỉ dùng thứ tự record mà bỏ timestamp, các modality có tần số khác nhau có thể bị ghép sai.

### 7.2. Đồng bộ clock

Nếu hai thiết bị có offset \(\Delta\), có thể hiệu chỉnh:

\[
t_{\mathrm{aligned}}=t_{\mathrm{source}}-\Delta.
\]

Nếu clock có drift, offset có thể thay đổi theo thời gian. Khi đó có thể ước lượng mapping affine:

\[
t_{\mathrm{reference}}=a\,t_{\mathrm{source}}+b.
\]

Việc ước lượng \(a,b\) cần tín hiệu đồng bộ hoặc mốc thời gian đáng tin cậy. Không nên fit clock mapping bằng target downstream nếu việc đó gây leakage.

### 7.3. Resampling

Resampling đưa chuỗi về một grid thời gian chung. Với tín hiệu liên tục có thể nội suy; với event hoặc categorical data cần quy tắc khác.

Ví dụ:

- Linear interpolation cho tín hiệu analog trong miền phù hợp.
- Zero-order hold cho trạng thái giữ đến lần cập nhật tiếp theo.
- Aggregation theo cửa sổ cho event counts hoặc statistics.
- Không nội suy qua gap quá dài nếu không có căn cứ.

Resampling có thể tạo giá trị tổng hợp. Cần lưu validity mask và khoảng cách đến quan sát gốc để mô hình biết đâu là observation, đâu là interpolated value.

### 7.4. Windowing

Một cách thực dụng là chia dữ liệu thành các cửa sổ thời gian:

\[
W_k=[t_k,t_k+\Delta).
\]

Với mỗi modality, lấy các quan sát nằm trong cửa sổ hoặc có overlap phù hợp. Mỗi window có thể tạo:

- Feature aggregate.
- Sequence of tokens/frames.
- Validity mask.
- Timestamp tương đối trong window.
- Số lượng và độ phủ quan sát.

Window size cần phản ánh thời gian của hiện tượng. Window quá rộng làm mất quan hệ thời gian ngắn; quá hẹp làm tăng missingness và giảm ngữ cảnh.

### 7.5. Late temporal fusion

Mỗi modality được mã hóa thành representation theo thời gian riêng, sau đó hợp nhất ở cấp window hoặc event.

Ưu điểm:

- Không cần ép mọi modality về cùng tần số.
- Dễ xử lý modality thiếu.
- Có thể dùng temporal pooling hoặc event summaries.

Hạn chế:

- Có thể mất tương tác thời gian chi tiết giữa các nguồn.
- Một số quan hệ đồng thời hoặc thứ tự sự kiện bị làm mờ.

### 7.6. Cross-attention theo timestamp

Cross-attention cho phép token của modality này truy vấn token modality khác. Thông tin thời gian có thể được đưa vào bằng positional/time embeddings hoặc relative time bias.

Với query token tại thời gian \(t_q\) và key token tại \(t_k\), có thể thêm bias phụ thuộc chênh lệch:

\[
b(t_q-t_k)
\]

vào attention logits. Attention mask loại bỏ key padding hoặc quan sát không hợp lệ.

Cách này không yêu cầu hai chuỗi có cùng số bước, nhưng vẫn cần quy tắc timestamp rõ và giới hạn vùng attention hợp lý để tránh ghép những sự kiện quá xa nhau.

### 7.7. Alignment theo sự kiện

Trong một số bài toán, thời điểm quan trọng là event onset hoặc segment boundary chứ không phải timestamp tuyệt đối. Có thể học alignment qua:

- Event boundary detection.
- Dynamic time warping (DTW) trên feature sequences.
- Contrastive alignment giữa các segment đồng sự kiện.
- Temporal localization và cross-modal matching.
- Latent alignment qua cross-attention.

DTW hữu ích khi hai chuỗi có cùng nội dung nhưng tốc độ khác nhau; nó không thay thế clock correction khi timestamps sai hoặc khi causal order cần được giữ.

### 7.8. Causality và dữ liệu tương lai

Với dự báo thời gian thực, không được dùng quan sát xảy ra sau thời điểm dự đoán. Resampling bằng interpolation hai phía có thể vô tình dùng future sample để tạo feature tại thời điểm hiện tại.

Cần phân biệt:

- Offline analysis: có thể dùng toàn bộ chuỗi nếu mục tiêu cho phép.
- Online/causal inference: chỉ dùng dữ liệu đã đến trước hoặc tại cutoff.
- Delayed labels: target có thể được biết sau thời điểm dự báo, nhưng không được dùng làm input.

Temporal split và feature construction phải tuân theo thời điểm mà hệ thống thật sự có thể quan sát.

## 8. Kiến trúc fusion chịu được thiếu và nhiễu

### 8.1. Modality-specific encoders

Mỗi modality có encoder phù hợp với cấu trúc dữ liệu. Encoder nên trả về:

- Feature embedding.
- Availability hoặc validity mask.
- Optional quality/confidence features.
- Timestamp hoặc temporal representation nếu dữ liệu có thời gian.

Tách encoder giúp xử lý đặc thù modality và cho phép một nhánh hoạt động độc lập khi nhánh khác thiếu.

### 8.2. Masked mean fusion

Với embeddings \(h_m\) và availability \(a_m\):

\[
h=
\frac{\sum_m a_m h_m}{\max(\sum_m a_m,1)}.
\]

Cách này đơn giản và permutation-invariant theo modality nếu embedding dimensions tương thích. Nó không học mức tin cậy riêng, nên một modality nhiễu có thể làm giảm chất lượng trung bình.

### 8.3. Gated reliability fusion

Dùng gate tạo score \(r_m\) cho mỗi modality:

\[
e_m=g_m(h_m,q_m,a),
\]

\[
w_m=
\frac{a_m\exp(e_m)}
{\sum_j a_j\exp(e_j)}.
\]

Sau đó:

\[
h=\sum_m w_m h_m.
\]

Có thể dùng quality score, missing pattern hoặc context để tính gate. Cần đảm bảo modality vắng mặt có weight bằng 0 sau mask, không chỉ score thấp.

### 8.4. Token-level masked attention

Khi fusion ở cấp token, attention cần loại padding và missing tokens. Với scaled dot-product attention:

\[
A=\operatorname{softmax}
\left(
\frac{QK^\top}{\sqrt{d_k}}+M
\right),
\]

trong đó \(M\) gán \(-\infty\) cho key không hợp lệ. Nếu toàn bộ keys đều bị mask, softmax có thể không xác định; cần xử lý trường hợp không có token hợp lệ trước attention.

### 8.5. Missing-modality training

Có thể huấn luyện chung trên nhiều availability patterns bằng cách:

1. Encode modality đang có.
2. Bỏ qua encoder input vắng mặt hoặc dùng placeholder có mask.
3. Fuse chỉ các feature hợp lệ.
4. Tính task loss trên target hợp lệ.
5. Theo dõi metric theo từng pattern.

Nếu model chỉ được train với full modality nhưng inference thường thiếu nguồn, performance có thể giảm mạnh do distribution shift.

## 9. Triển khai availability-aware fusion bằng PyTorch

Ví dụ dùng ba modality đã được encoder thành vector cùng dimension. Availability mask có shape [B,3]. Code minh họa masked mean và gated fusion.

### 9.1. Masked mean fusion

~~~python
import torch


def masked_mean_fusion(features, availability):
    """
    features: [B, M, D]
    availability: [B, M], bool
    """
    if features.ndim != 3:
        raise ValueError("features phải có shape [B, M, D]")
    if availability.shape != features.shape[:2]:
        raise ValueError("availability phải có shape [B, M]")

    availability = availability.to(device=features.device, dtype=torch.bool)
    mask = availability.to(
        device=features.device,
        dtype=features.dtype,
    ).unsqueeze(-1)

    count = mask.sum(dim=1)
    safe_features = features.masked_fill(~availability.unsqueeze(-1), 0.0)
    fused = safe_features.sum(dim=1) / count.clamp_min(1.0)

    any_available = availability.any(dim=1)
    return fused, any_available


features = torch.randn(4, 3, 128)
availability = torch.tensor(
    [
        [1, 1, 1],
        [1, 0, 1],
        [0, 1, 0],
        [0, 0, 0],
    ],
    dtype=torch.bool,
)

fused, valid_sample = masked_mean_fusion(features, availability)
print(fused.shape, valid_sample)
~~~

Mẫu cuối không có modality nào nên output zero chỉ là placeholder số học. Downstream model phải dùng valid_sample để bỏ qua, yêu cầu fallback hoặc trả trạng thái no-input. Không diễn giải vector zero đó như một representation bình thường.

### 9.2. Gated reliability fusion

~~~python
import torch
import torch.nn as nn


class GatedFusion(nn.Module):
    def __init__(self, num_modalities, embedding_dim, hidden_dim=128):
        super().__init__()

        self.gate = nn.Sequential(
            nn.Linear(embedding_dim + 1, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1),
        )

        self.num_modalities = num_modalities

    def forward(self, features, availability, quality=None):
        """
        features: [B, M, D]
        availability: [B, M] bool
        quality: optional [B, M] float in [0, 1]
        """
        batch_size, num_modalities, embedding_dim = features.shape

        if num_modalities != self.num_modalities:
            raise ValueError("Số modality không khớp cấu hình")
        if availability.shape != (batch_size, num_modalities):
            raise ValueError("availability sai shape")
        availability = availability.to(device=features.device, dtype=torch.bool)

        if quality is None:
            quality = torch.ones(
                batch_size,
                num_modalities,
                device=features.device,
                dtype=features.dtype,
            )
        else:
            quality = quality.to(device=features.device, dtype=features.dtype)

        gate_input = torch.cat(
            [features, quality.unsqueeze(-1)],
            dim=-1,
        )
        scores = self.gate(gate_input).squeeze(-1)

        scores = scores.masked_fill(~availability, float("-inf"))

        any_available = availability.any(dim=1)
        safe_scores = scores.clone()
        safe_scores[~any_available] = 0.0

        weights = torch.softmax(safe_scores, dim=1)
        weights = weights * availability.to(weights.dtype)

        normalizer = weights.sum(dim=1, keepdim=True).clamp_min(1e-8)
        weights = weights / normalizer

        safe_features = features.masked_fill(~availability.unsqueeze(-1), 0.0)
        fused = (safe_features * weights.unsqueeze(-1)).sum(dim=1)

        return fused, weights, any_available


fusion = GatedFusion(num_modalities=3, embedding_dim=128)
fused, weights, valid = fusion(
    features,
    availability,
)
print(fused.shape, weights, valid)
~~~

Ở mẫu không có modality, weights bằng 0 sau khi mask và chuẩn hóa an toàn. Downstream cần dùng valid để xử lý no-input. Quality score trong ví dụ là feature phụ trợ; mô hình không tự biết score đó có đáng tin hay không nếu không được huấn luyện và kiểm tra.

### 9.3. Loss chỉ trên mẫu có input và target hợp lệ

~~~python
import torch.nn.functional as F


def masked_task_loss(logits, targets, target_mask, valid_input):
    """
    logits: [B, C]
    targets: [B]
    target_mask: [B] bool, target có sẵn
    valid_input: [B] bool, có ít nhất một modality hợp lệ
    """
    usable = target_mask.bool() & valid_input.bool()

    if not usable.any():
        return None

    return F.cross_entropy(
        logits[usable],
        targets[usable].long(),
    )
~~~

Mask target và mask input có ý nghĩa khác nhau. Target có thể thiếu dù input đầy đủ; input có thể thiếu dù target đã được gán. Chỉ những mẫu thỏa điều kiện huấn luyện mới được tính loss trong ví dụ này.

## 10. Modality dropout bằng PyTorch

### 10.1. Tạo dropout mask

~~~python
import torch


def modality_dropout(availability, drop_probability, training=True):
    """
    availability: [B, M] bool
    drop_probability: scalar hoặc tensor [M]
    """
    availability = availability.bool()

    if not training:
        return availability

    probability = torch.as_tensor(
        drop_probability,
        device=availability.device,
        dtype=torch.float32,
    )

    if torch.any((probability < 0) | (probability > 1)):
        raise ValueError("drop_probability phải nằm trong [0, 1]")

    keep_probability = 1.0 - probability

    random_keep = torch.rand(
        availability.shape,
        device=availability.device,
    ) < keep_probability

    return availability & random_keep
~~~

### 10.2. Không để toàn bộ modality bị tắt ngoài ý muốn

Nếu task yêu cầu ít nhất một modality, có thể resample các hàng không còn modality sau dropout hoặc giữ lại một modality hiện diện:

~~~python
def ensure_one_available(dropped, original):
    """
    Nếu một mẫu vốn có modality nhưng dropout tắt hết,
    khôi phục một modality vốn hiện diện.
    """
    dropped = dropped.clone()
    original = original.bool()

    empty_rows = original.any(dim=1) & ~dropped.any(dim=1)

    for row in empty_rows.nonzero(as_tuple=False).flatten().tolist():
        candidates = original[row].nonzero(as_tuple=False).flatten()
        selected = candidates[
            torch.randint(len(candidates), (1,), device=candidates.device)
        ]
        dropped[row, selected] = True

    return dropped
~~~

Việc giữ lại một modality làm thay đổi phân phối dropout. Cần ghi rõ policy này và kiểm tra pattern frequency thực tế. Nếu hệ thống cần học cả no-input fallback, hãy tạo trường hợp đó có chủ đích và định nghĩa loss/behavior riêng.

### 10.3. Kết hợp với fusion

~~~python
availability_train = modality_dropout(
    availability,
    drop_probability=torch.tensor([0.1, 0.2, 0.15]),
    training=True,
)

availability_train = ensure_one_available(
    availability_train,
    availability,
)

fused_train, weights_train, valid_train = fusion(
    features,
    availability_train,
)
~~~

Trong code production, modality bị dropout cần được mask cả ở encoder/fusion path tương ứng. Nếu encoder vẫn nhìn thấy nội dung đã giả lập là thiếu, mô hình có thể học shortcut. Đối với tensor batch, có thể zero feature trước fusion nhưng luôn giữ mask riêng.

## 11. Xử lý chuỗi thời gian không đồng bộ

### 11.1. Chuẩn hóa timestamp

Trước khi fusion, đưa timestamp về một time base chung, ví dụ giây kể từ thời điểm bắt đầu phiên. Giữ cả timestamp gốc và timestamp đã hiệu chỉnh để truy vết.

Một record nên có tối thiểu:

- Entity/session ID.
- Modality/source ID.
- Timestamp thu nhận.
- Timestamp nhận tại server nếu khác.
- Duration hoặc interval nếu quan sát kéo dài.
- Validity/quality flag.
- Payload và đơn vị.

### 11.2. Resampling và interpolation có mask

Ví dụ chuỗi sensor có timestamp không đều. Có thể nội suy lên grid chung, nhưng cần giới hạn khoảng cách giữa hai điểm nguồn. Nếu gap quá dài, đánh dấu không hợp lệ thay vì kéo dài giá trị giả.

~~~python
import torch


def interpolate_with_max_gap(
    source_times,
    source_values,
    target_times,
    max_gap,
):
    """
    source_times: [N], tăng dần
    source_values: [N, D]
    target_times: [T]
    Trả về values [T, D] và validity [T].
    """
    if source_times.ndim != 1 or target_times.ndim != 1:
        raise ValueError("timestamps phải là vector")
    if source_values.shape[0] != source_times.numel():
        raise ValueError("Số source values không khớp timestamps")
    if source_times.numel() < 2:
        raise ValueError("Cần ít nhất hai source observations")
    if not torch.all(source_times[1:] > source_times[:-1]):
        raise ValueError("source_times phải tăng nghiêm ngặt")

    right = torch.searchsorted(source_times, target_times)
    left = (right - 1).clamp(0, source_times.numel() - 1)
    right = right.clamp(0, source_times.numel() - 1)

    t0 = source_times[left]
    t1 = source_times[right]
    v0 = source_values[left]
    v1 = source_values[right]

    gap = t1 - t0
    exact_observation = target_times == t1
    valid = exact_observation | ((right != left) & (gap > 0) & (gap <= max_gap))

    weight = ((target_times - t0) / gap.clamp_min(1e-8)).unsqueeze(-1)
    interpolated = v0 + weight * (v1 - v0)

    interpolated = torch.where(
        valid.unsqueeze(-1),
        interpolated,
        torch.zeros_like(interpolated),
    )

    return interpolated, valid
~~~

Ví dụ này chỉ minh họa linear interpolation giữa hai điểm kề nhau. Nó không ngoại suy ngoài miền quan sát và đánh dấu invalid khi không có bracket hợp lệ hoặc gap vượt ngưỡng. Với tín hiệu categorical, event stream hoặc dữ liệu có causal constraints, cần chọn quy tắc khác.

### 11.3. Temporal pooling có mask

Với feature sequence \(H\in\mathbb{R}^{B\times T\times D}\) và validity mask \(m\in\{0,1\}^{B\times T}\), masked mean:

\[
\bar{h}_b=
\frac{\sum_t m_{b,t}h_{b,t}}
{\max(\sum_t m_{b,t},1)}.
\]

~~~python
def masked_temporal_mean(sequence_features, valid_mask):
    """
    sequence_features: [B, T, D]
    valid_mask: [B, T] bool
    """
    mask = valid_mask.to(
        device=sequence_features.device,
        dtype=sequence_features.dtype,
    ).unsqueeze(-1)

    count = mask.sum(dim=1)
    pooled = (sequence_features * mask).sum(dim=1)
    pooled = pooled / count.clamp_min(1.0)

    has_observation = valid_mask.any(dim=1)
    return pooled, has_observation
~~~

Một chuỗi không có timestep hợp lệ sẽ cho placeholder zero và flag false. Cần xử lý flag này ở fusion layer hoặc downstream head.

### 11.4. Relative time features

Có thể nối timestamp tương đối vào từng token:

\[
\Delta t_{m,i}=t_{m,i}-t_{\mathrm{window-start}}.
\]

Time embedding có thể là sinusoidal/Fourier features hoặc learned embedding của time buckets. Với khoảng thời gian không đều, không nên chỉ dùng index 0,1,2,... vì index không thể hiện khoảng cách thực giữa các quan sát.

### 11.5. Cross-attention với padding mask

Trong Transformer, key padding mask ngăn attention tới token không hợp lệ. Với dữ liệu đa phương thức, có thể ghép token của các modality và truyền mask tương ứng. Cần xử lý cả modality hoàn toàn vắng mặt: nếu một query không có bất kỳ key hợp lệ nào, attention row có thể sinh NaN tùy implementation.

Một phương án là loại mẫu no-input trước attention hoặc thêm một learned null token hợp lệ có semantics rõ ràng. Null token không được nhầm với dữ liệu quan sát.

## 12. Đánh giá robustness

### 12.1. Không chỉ báo cáo metric trung bình

Một hệ thống có thể đạt metric tốt trên tập đầy đủ modality nhưng giảm mạnh khi mất một nguồn. Cần báo cáo ít nhất:

- Full-modality baseline.
- Mỗi modality bị thiếu lần lượt.
- Các pattern thiếu thường gặp.
- Mức nhiễu tăng dần.
- Temporal offset hoặc jitter tăng dần.
- Tình huống kết hợp thiếu + nhiễu + không đồng bộ.

### 12.2. Missingness robustness matrix

Với ba modality, tạo ma trận theo pattern:

| Image | Text | Audio | Ý nghĩa |
|---:|---:|---:|---|
| 1 | 1 | 1 | Đầy đủ |
| 0 | 1 | 1 | Thiếu image |
| 1 | 0 | 1 | Thiếu text |
| 1 | 1 | 0 | Thiếu audio |
| 1 | 0 | 0 | Chỉ image |
| 0 | 1 | 0 | Chỉ text |
| 0 | 0 | 1 | Chỉ audio |
| 0 | 0 | 0 | Không có input hợp lệ |

Trường hợp cuối thường cần abstain/fallback; không nên tính như một dự đoán bình thường trừ khi mô hình được thiết kế rõ cho no-input.

### 12.3. Noise robustness curve

Tạo các mức nhiễu có kiểm soát và đo metric:

\[
M(\sigma)
\]

trong đó \(\sigma\) có thể là noise scale, blur strength, SNR level hoặc corruption severity. Vẽ metric theo mức nhiễu để xem mô hình suy giảm nhanh hay chậm.

Dùng nhiều loại corruption vì một mô hình có thể bền với Gaussian noise nhưng yếu với blur, clipping hoặc domain shift.

### 12.4. Temporal alignment robustness

Thử nghiệm:

- Clock offset cố định.
- Clock drift tuyến tính.
- Timestamp jitter.
- Frame/packet drop.
- Delay khác nhau giữa các modality.
- Window duration khác nhau.

Đo metric theo độ lệch và ghi rõ hệ thống có được phép hiệu chỉnh clock tại inference hay không.

### 12.5. Worst-group và calibration

Ngoài mean metric, báo cáo worst-group performance theo pattern thiếu hoặc nhóm chất lượng. Nếu mô hình xuất confidence, kiểm tra calibration theo nhóm: confidence cao có còn tương ứng với xác suất đúng khi một modality vắng mặt hoặc nhiễu không?

Có thể báo cáo:

- Accuracy/F1/AUROC hoặc task metric chính.
- Metric theo availability pattern.
- Metric theo corruption severity.
- Worst-group metric.
- Coverage/risk nếu có abstention.
- Calibration error theo từng nhóm.

### 12.6. Ablation

So sánh các cấu hình:

1. Full-modality model không augmentation.
2. Modality dropout.
3. Availability-aware masked fusion.
4. Gated quality-aware fusion.
5. Imputation trước fusion.
6. Temporal alignment hoặc cross-attention.
7. Kết hợp các chiến lược.

Giữ nguyên split, compute budget và metric protocol để xác định thành phần nào thực sự cải thiện robustness.

## 13. Thiết kế pipeline dữ liệu và huấn luyện

### 13.1. Lưu trạng thái cùng payload

Mỗi sample nên mang metadata rõ:

- Modality có mặt hay không.
- Quan sát có hợp lệ hay không.
- Nguồn là observed hay imputed.
- Quality score và cách tính.
- Timestamp/duration và clock source.
- Lý do thiếu nếu biết.
- Phiên bản preprocessing.

Metadata này giúp tái lập missingness và phân tích lỗi.

### 13.2. Tạo missingness augmentation sau split

Chia train/validation/test trước. Sau đó:

- Train: tạo missing/noise augmentation theo policy.
- Validation: dùng pattern cố định và các stress tests được xác định trước.
- Test: giữ dữ liệu và pattern theo protocol đánh giá, không tune dựa trên kết quả test.

Nếu muốn đánh giá robustness tổng quát, có thể tạo corruption test set từ test data bằng seed cố định, nhưng không dùng nó để chọn hyperparameters.

### 13.3. Batching với độ dài khác nhau

Với temporal modalities có độ dài khác nhau:

- Pad trong collate function.
- Tạo validity mask riêng.
- Giữ timestamp của observation thật.
- Không coi padding là dữ liệu.
- Không nội suy qua gap dài nếu chưa xác định quy tắc.

### 13.4. Huấn luyện theo pattern

Một batch có thể chứa nhiều availability patterns. Nên log số lượng mẫu theo pattern để bảo đảm model thực sự thấy các trường hợp cần hỗ trợ.

Nếu pattern hiếm nhưng quan trọng, dùng sampler hoặc loss reweighting có kiểm soát. Đừng oversample đến mức phân phối train khác quá xa production mà không có calibration.

### 13.5. Model checkpoint và inference contract

Lưu cùng checkpoint:

- Danh sách modality và thứ tự.
- Encoder/preprocessing version.
- Availability mask semantics.
- Quality feature semantics.
- Timestamp unit và alignment policy.
- Training augmentation probabilities.
- Fallback behavior.
- Metric/evaluation protocol.

Nếu thay thứ tự modality hoặc ý nghĩa mask khi inference, model có thể diễn giải nhầm feature dù tensor shape vẫn hợp lệ.

## 14. Ví dụ tổng hợp: classifier đa phương thức chịu được thiếu nguồn

Ví dụ này giả định ba encoder riêng đã trả về vector cùng dimension. Availability mask được dùng để fusion, sau đó một classifier dự đoán nhãn. Mục tiêu là minh họa đường đi của mask và xử lý mẫu no-input.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


class MissingAwareClassifier(nn.Module):
    def __init__(self, embedding_dim=128, num_modalities=3, num_classes=5):
        super().__init__()

        self.num_modalities = num_modalities
        self.gate = nn.Sequential(
            nn.Linear(embedding_dim + 1, 128),
            nn.ReLU(),
            nn.Linear(128, 1),
        )

        self.head = nn.Sequential(
            nn.Linear(embedding_dim + num_modalities, 128),
            nn.ReLU(),
            nn.Linear(128, num_classes),
        )

    def forward(self, modality_features, availability, quality=None):
        """
        modality_features: [B, M, D]
        availability: [B, M] bool
        quality: optional [B, M]
        """
        batch_size, num_modalities, embedding_dim = modality_features.shape

        if num_modalities != self.num_modalities:
            raise ValueError("Số modality không khớp")
        if availability.shape != (batch_size, num_modalities):
            raise ValueError("availability sai shape")
        availability = availability.to(
            device=modality_features.device,
            dtype=torch.bool,
        )

        if quality is None:
            quality = torch.ones(
                batch_size,
                num_modalities,
                device=modality_features.device,
                dtype=modality_features.dtype,
            )

        gate_input = torch.cat(
            [modality_features, quality.unsqueeze(-1)],
            dim=-1,
        )
        scores = self.gate(gate_input).squeeze(-1)
        scores = scores.masked_fill(~availability, float("-inf"))

        valid = availability.any(dim=1)
        scores = scores.clone()
        scores[~valid] = 0.0

        weights = torch.softmax(scores, dim=1)
        weights = weights * availability.to(weights.dtype)
        weights = weights / weights.sum(dim=1, keepdim=True).clamp_min(1e-8)

        safe_features = modality_features.masked_fill(
            ~availability.unsqueeze(-1),
            0.0,
        )
        fused = (safe_features * weights.unsqueeze(-1)).sum(dim=1)

        # Đưa availability vào head để biểu diễn pattern thiếu.
        fused_with_mask = torch.cat(
            [fused, availability.to(fused.dtype)],
            dim=1,
        )
        logits = self.head(fused_with_mask)

        return logits, weights, valid


model = MissingAwareClassifier(
    embedding_dim=128,
    num_modalities=3,
    num_classes=5,
)

features = torch.randn(6, 3, 128)
availability = torch.tensor(
    [
        [1, 1, 1],
        [1, 0, 1],
        [0, 1, 1],
        [1, 0, 0],
        [0, 0, 1],
        [0, 0, 0],
    ],
    dtype=torch.bool,
)

logits, weights, valid = model(features, availability)
print(logits.shape, weights.shape, valid)
~~~

Ở đây classifier vẫn tạo logits cho mẫu no-input do tensor cần shape cố định. Những logits đó không có cơ sở dữ liệu và phải được bỏ qua hoặc thay bằng fallback/abstain policy.

### 14.1. Huấn luyện có modality dropout

~~~python
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

for modality_features, availability, targets, target_mask in train_loader:
    modality_features = modality_features.float()
    availability = availability.bool()
    targets = targets.long()
    target_mask = target_mask.bool()

    train_availability = modality_dropout(
        availability,
        drop_probability=torch.tensor([0.1, 0.2, 0.15]),
        training=True,
    )
    train_availability = ensure_one_available(
        train_availability,
        availability,
    )

    optimizer.zero_grad(set_to_none=True)

    logits, weights, valid = model(
        modality_features,
        train_availability,
    )

    usable = target_mask & valid

    if usable.any():
        loss = F.cross_entropy(logits[usable], targets[usable])
        loss.backward()
        optimizer.step()
~~~

Đoạn code giả định encoder features đã được tạo và các modality features của nguồn bị thiếu sẽ bị bỏ qua nhờ availability mask. Nếu encoder có thể chạy riêng theo modality, nên tránh tính encoder cho nguồn vắng mặt để tiết kiệm compute. Với batch no-input, không cập nhật classifier từ placeholder logits.

## 15. Các lỗi thường gặp

**Dùng zero tensor để đại diện modality missing mà không có mask.** Zero có thể là feature hợp lệ. Truyền availability riêng.

**Mask sai cấp độ.** Modality-level mask không đủ để biểu diễn frame/token/pixel missingness. Chọn shape mask đúng với đơn vị quan sát.

**Dropout mọi modality quá thường xuyên.** Mô hình có thể không học được lợi ích của fusion hoặc gặp pattern không có input.

**Modality dropout không giống production missingness.** Random dropout không mô phỏng MNAR hoặc lỗi theo thiết bị. Cần đánh giá theo pattern thật.

**Gộp missing và noisy thành cùng trạng thái.** Modality hiện diện nhưng nhiễu vẫn có thông tin; mask availability và quality nên tách biệt.

**Gating không mask modality vắng mặt.** Score thấp không bảo đảm weight bằng 0. Mask trước softmax và xử lý hàng không có nguồn.

**Impute rồi quên provenance.** Dữ liệu được sinh hoặc nội suy không phải quan sát gốc. Giữ cờ observed/imputed và uncertainty nếu có.

**Nội suy qua gap dài.** Có thể tạo tín hiệu giả. Đặt max-gap và validity mask.

**Dùng timestamp nhận thay timestamp thu nhận mà không ghi rõ.** Network latency có thể làm sai thứ tự và alignment.

**Resampling phi nhân quả trong online inference.** Interpolation hai phía có thể dùng dữ liệu tương lai. Dùng quy tắc causal tại cutoff.

**Cross-attention trên toàn token không hợp lệ.** Padding hoặc modality vắng mặt có thể nhận attention. Dùng mask và xử lý trường hợp tất cả keys đều invalid.

**Đánh giá chỉ trên full modality.** Không đo được robustness khi thiếu nguồn, nhiễu hoặc lệch thời gian.

**Chọn ngưỡng hoặc policy bằng test set.** Chọn trên validation và giữ test cho báo cáo cuối.

**Báo metric trung bình che mất nhóm yếu.** Báo theo availability pattern, noise severity và temporal offset, kèm worst-group performance.

## 16. Bài tập thực hành

### Bài 1. Phân biệt ba tình huống

Một hệ thống camera-microphone nhận video và audio:

- Camera không gửi dữ liệu trong 10 giây.
- Microphone vẫn gửi dữ liệu nhưng có tiếng ồn lớn.
- Audio timestamp chậm hơn video 300 ms.

Với từng trường hợp, xác định missing, noisy hay asynchronous; nêu metadata/mask cần thiết và một cách xử lý phù hợp.

### Bài 2. Xây dựng availability mask

Một batch có 4 mẫu và 3 modality image, text, audio:

- Mẫu 1 đủ cả ba.
- Mẫu 2 thiếu text.
- Mẫu 3 chỉ có audio.
- Mẫu 4 có image và text.

Viết ma trận availability shape [4,3]. Giải thích vì sao không nên suy ra mask từ việc tensor bằng zero.

### Bài 3. Tính masked mean fusion

Cho hai embedding một chiều:

\[
h_1=2,\qquad h_2=6.
\]

1. Tính fused feature khi cả hai modality có mặt.
2. Tính fused feature khi chỉ modality 2 có mặt.
3. Nếu cả hai đều thiếu, hệ thống cần làm gì?

### Bài 4. Thiết kế modality dropout

Một mô hình có image, text và audio. Chọn dropout probabilities lần lượt là 0.1, 0.2 và 0.15.

1. Viết công thức tạo dropout availability mask.
2. Vì sao phải AND với availability gốc?
3. Nêu một cách xử lý nếu dropout làm tất cả nguồn bị tắt.

### Bài 5. Xử lý dữ liệu không đồng bộ

Video có frame mỗi 40 ms; sensor có quan sát mỗi 100 ms nhưng timestamp không đều.

1. Nêu metadata cần có trước khi căn chỉnh.
2. So sánh resampling và late fusion.
3. Vì sao cần max-gap và validity mask khi nội suy?
4. Nêu một rủi ro leakage trong online forecasting.

### Bài 6. Thiết kế robustness evaluation

Thiết kế một protocol đánh giá classifier đa phương thức khi có ba modality. Hãy nêu các availability patterns, noise severity, temporal offsets, metric theo nhóm và baseline cần so sánh.

### Gợi ý tự đối chiếu

**Bài 1.**

Camera không gửi dữ liệu là missing modality; cần availability flag và có thể temporal validity mask. Audio có tiếng ồn là noisy modality; giữ availability=1 nhưng thêm quality/SNR feature hoặc corruption label. Timestamp lệch 300 ms là asynchronous; cần clock metadata và alignment policy, không nên đánh dấu audio missing.

**Bài 2.**

Theo thứ tự image, text, audio:

\[
A=
\begin{bmatrix}
1&1&1\\
1&0&1\\
0&0&1\\
1&1&0
\end{bmatrix}.
\]

Zero tensor có thể là giá trị hợp lệ hoặc output encoder hợp lệ, nên trạng thái thiếu phải đến từ metadata/availability.

**Bài 3.**

Khi cả hai có mặt:

\[
h=(2+6)/2=4.
\]

Khi chỉ modality 2 có mặt, \(h=6\). Khi cả hai thiếu, không nên xem zero placeholder là dự đoán bình thường; cần fallback, abstain hoặc yêu cầu dữ liệu bổ sung.

**Bài 4.**

Lấy \(d_m\sim\operatorname{Bernoulli}(1-p_m)\), rồi \(a'_m=a_md_m\). AND với availability gốc để dropout chỉ tắt nguồn vốn có mặt. Có thể resample hoặc khôi phục ngẫu nhiên một modality vốn có mặt nếu task yêu cầu ít nhất một nguồn; phải ghi policy.

**Bài 5.**

Cần source ID, timestamp thu nhận, timestamp server nhận, clock offset/drift, duration, unit và validity. Resampling tạo grid chung nhưng có thể làm mất thông tin và cần interpolation; late fusion giữ chuỗi riêng rồi hợp nhất representation. Max-gap tránh nội suy qua khoảng trống không đáng tin; validity mask phân biệt quan sát và giá trị tổng hợp. Dùng future observations để nội suy tại thời điểm dự báo là leakage.

**Bài 6.**

Đánh giá full modality, từng modality bị thiếu, mọi pattern hợp lệ, các mức noise riêng cho từng nguồn, offset/jitter/frame drop và tổ hợp lỗi. Báo metric tổng thể, metric theo pattern, worst-group, calibration và abstention coverage. So với single-modality baselines, full-modality baseline, modality dropout, masked fusion và gated fusion; giữ test split và corruption seeds cố định.

## 17. Checklist xử lý thiếu phương thức, nhiễu và không đồng bộ

- **Phân loại lỗi:** missing, corruption/noise, asynchronous hay domain shift.
- **Xác định missingness mechanism:** MCAR, MAR, MNAR và pattern theo sample/segment/feature.
- **Lưu availability:** mask rõ cho từng modality.
- **Lưu validity:** mask riêng cho frame, token, timestep hoặc region.
- **Lưu quality:** SNR, blur, confidence, sensor health hoặc chỉ số phù hợp.
- **Giữ provenance:** phân biệt observed, imputed và interpolated data.
- **Chọn missing strategy:** modality dropout, masked/late/gated fusion, imputation hoặc fallback.
- **Thiết kế robust augmentation:** mô phỏng corruption có ý nghĩa và giữ label semantics.
- **Chuẩn hóa thời gian:** timestamp, unit, clock offset/drift và duration.
- **Chọn alignment:** resampling, windowing, temporal pooling, cross-attention hoặc event alignment.
- **Giữ causal constraints:** không dùng future observations cho online inference.
- **Xử lý no-input:** fallback hoặc abstain; không coi zero placeholder là dữ liệu.
- **Đánh giá theo nhóm:** availability patterns, noise severity và temporal offset.
- **Kiểm tra worst-group:** không chỉ báo cáo mean metric.
- **Tránh leakage:** split theo entity/session/time trước augmentation và alignment.
- **Tái lập:** lưu mask semantics, augmentation policy, timestamp mapping, preprocessing và seed.

**Ghi nhớ:** Thiếu phương thức, nhiễu và không đồng bộ là ba vấn đề khác nhau, dù chúng có thể xuất hiện cùng lúc. Availability mask cho biết nguồn nào có mặt; validity mask mô tả phần dữ liệu hợp lệ; quality signal hỗ trợ đánh giá độ tin cậy. Modality dropout và masked/gated fusion giúp mô hình hoạt động khi thiếu nguồn, còn robust augmentation và reliability-aware fusion giảm tác động của dữ liệu nhiễu. Với dữ liệu thời gian, cần giữ timestamp, hiệu chỉnh clock, kiểm soát interpolation và bảo đảm causal constraints. Hãy đánh giá theo từng pattern thiếu, mức nhiễu và temporal offset, đồng thời báo worst-group performance để phát hiện trường hợp hệ thống dễ thất bại.

