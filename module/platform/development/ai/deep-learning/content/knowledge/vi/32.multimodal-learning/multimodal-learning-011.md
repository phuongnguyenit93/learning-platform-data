# So sánh chất lượng và chi phí của mô hình đơn phương thức với đa phương thức

Khi thiết kế một hệ thống AI, việc đưa thêm modality như ảnh, văn bản, âm thanh hoặc chuỗi thời gian có thể cải thiện chất lượng dự đoán vì mô hình nhận được nhiều bằng chứng hơn. Tuy nhiên, mỗi modality mới cũng làm tăng chi phí thu thập và đồng bộ dữ liệu, huấn luyện, lưu trữ, inference, giám sát và bảo trì. Một mô hình đa phương thức phức tạp hơn chưa chắc tốt hơn trong điều kiện triển khai thực tế.

**Mô hình đơn phương thức (unimodal)** chỉ sử dụng một loại đầu vào, ví dụ ảnh hoặc văn bản. **Mô hình đa phương thức (multimodal)** kết hợp từ hai loại đầu vào trở lên, ví dụ ảnh sản phẩm cùng mô tả, âm thanh cùng video, hoặc văn bản cùng chuỗi cảm biến. So sánh hai loại mô hình cần xem đồng thời chất lượng dự đoán, độ tin cậy khi thiếu modality, độ trễ, thông lượng, bộ nhớ, chi phí dữ liệu và chi phí vận hành.

Bài học này trình bày cách xây dựng một phép so sánh công bằng giữa unimodal và multimodal. Ta xác định rõ nhiệm vụ và dữ liệu, thiết kế baseline theo từng modality, chọn chiến lược fusion, đo quality theo nhiều lát cắt, rồi tính tổng chi phí trong vòng đời hệ thống. Một ví dụ định lượng sẽ minh họa trường hợp multimodal cải thiện F1 nhưng chỉ đáng triển khai khi giá trị của phần cải thiện đủ bù chi phí tăng thêm.

Bài học thuộc chương **Học đa phương thức** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Nội dung ở đây dùng các nguyên tắc so sánh chất lượng và chi phí để quyết định khi nào nên dùng một modality, khi nào nên kết hợp nhiều modality.

Sau bài học, người học có thể:

1. Phân biệt mô hình unimodal và multimodal theo input, kiến trúc và dữ liệu.
2. Xây dựng baseline unimodal riêng cho từng modality.
3. Chọn early fusion, late fusion hoặc hybrid fusion phù hợp.
4. Thiết kế đánh giá quality công bằng, tránh data leakage và budget mismatch.
5. Đo robustness khi một modality nhiễu, thiếu hoặc sai lệch.
6. Tính chi phí dữ liệu, huấn luyện, inference, lưu trữ và bảo trì.
7. So sánh quality-cost trade-off bằng Pareto frontier và break-even analysis.
8. Đưa ra quyết định triển khai dựa trên SLA, rủi ro và giá trị nghiệp vụ.

## 1. Mô hình đơn phương thức (unimodal)

Unimodal model nhận đầu vào từ một modality:

\[
\hat y=f_\theta(x^{(m)}),
\]

trong đó \(x^{(m)}\) là dữ liệu thuộc modality \(m\), ví dụ ảnh, văn bản, âm thanh hoặc chuỗi thời gian.

Ví dụ:

| Nhiệm vụ | Input duy nhất | Mô hình minh họa |
|---|---|---|
| Phân loại lỗi sản phẩm | Ảnh | CNN/ViT |
| Phân loại phản hồi | Văn bản | Transformer encoder |
| Phát hiện tiếng máy bất thường | Âm thanh | CNN/Conformer |
| Dự báo nhu cầu | Chuỗi thời gian | TCN/Transformer |
| Phân loại node | Đồ thị | GNN |

Ưu điểm thường gặp:

- Pipeline dữ liệu đơn giản hơn.
- Ít nguồn dữ liệu phải đồng bộ.
- Chi phí lưu trữ và inference thấp hơn nếu modality đó sẵn có.
- Dễ phân tích lỗi và kiểm soát thay đổi.
- Có thể hoạt động khi các modality khác không tồn tại.

Hạn chế:

- Bị giới hạn bởi thông tin của modality được chọn.
- Có thể nhầm lẫn khi một modality mơ hồ hoặc bị nhiễu.
- Không tận dụng được tín hiệu bổ sung có trong các nguồn khác.

Unimodal không mặc nhiên rẻ hoặc kém chính xác. Một vision backbone lớn có thể tốn hơn một multimodal model nhỏ; chi phí phụ thuộc kiến trúc, kích thước input, phần cứng và cách serving.

## 2. Mô hình đa phương thức (multimodal)

Multimodal model nhận nhiều loại đầu vào:

\[
\hat y=f_\theta(x^{(1)},x^{(2)},\ldots,x^{(M)}),
\]

trong đó \(M\ge2\) là số modality.

Ví dụ kiểm tra lỗi sản phẩm:

- Ảnh cho biết hình dạng và bề mặt.
- Mô tả văn bản cho biết loại sản phẩm và thông số.
- Âm thanh có thể phản ánh tiếng động khi vận hành.
- Chuỗi cảm biến cung cấp nhiệt độ, rung động hoặc dòng điện.

Các modality có thể bổ sung bằng chứng khác nhau. Nhưng nếu một nguồn bị thiếu, stale, sai thời điểm hoặc không liên quan đến nhãn, việc kết hợp có thể làm dự đoán xấu đi.

### 2.1. Complementary information

Hai modality bổ sung khi mỗi nguồn cung cấp thông tin hữu ích mà nguồn kia không thể quan sát đầy đủ. Ví dụ ảnh chụp một máy móc có thể cho thấy vị trí vết nứt, trong khi tín hiệu rung cho biết mức độ bất thường khi máy hoạt động.

### 2.2. Redundant information

Hai modality có thể chứa thông tin trùng lặp. Ví dụ caption chỉ lặp lại tên sản phẩm đã in lớn trên ảnh. Modality bổ sung ít thông tin mới thì chi phí thêm có thể không đáng.

### 2.3. Conflicting information

Hai nguồn có thể mâu thuẫn: ảnh hiển thị phiên bản cũ nhưng metadata mô tả phiên bản mới; văn bản nói “bên trái” trong khi ảnh cho thấy đối tượng ở bên phải. Model cần học cách xử lý độ tin cậy và mâu thuẫn, đồng thời hệ thống cần kiểm tra timestamp, entity IDs và nguồn dữ liệu.

## 3. So sánh khái quát

| Tiêu chí | Unimodal | Multimodal |
|---|---|---|
| Input | Một modality | Nhiều modalities |
| Thông tin | Phụ thuộc một nguồn | Có thể kết hợp bằng chứng bổ sung |
| Data pipeline | Thường đơn giản | Cần alignment, synchronization và missing-data policy |
| Kiến trúc | Một encoder/task head | Nhiều encoders và fusion mechanism |
| Training | Thường ít compute hơn nếu cùng quy mô | Có thể tốn thêm compute và memory |
| Inference | Ít bước hơn nếu input có sẵn | Có thể phải gọi nhiều encoders/services |
| Robustness | Phụ thuộc chất lượng một nguồn | Có thể bù khi một nguồn yếu, nhưng cũng có thêm failure modes |
| Debugging | Ít tương tác giữa nguồn | Khó truy nguyên nguồn gây lỗi |
| Privacy | Phạm vi dữ liệu hẹp hơn | Tích hợp nhiều loại dữ liệu nhạy cảm |
| Vận hành | Ít thành phần | Nhiều schema, version và dependency hơn |

Đây là xu hướng, không phải kết luận tuyệt đối. So sánh cần dùng cùng nhiệm vụ, cùng tập test và cấu hình tài nguyên được mô tả rõ.

## 4. Khi nào thêm modality có giá trị?

Một modality đáng xem xét khi nó:

1. Chứa tín hiệu liên quan trực tiếp đến target.
2. Bổ sung thông tin mà modality hiện tại thiếu.
3. Có thể thu thập ổn định ở thời điểm inference.
4. Có chất lượng và độ phủ đủ tốt.
5. Cải thiện metric quan trọng trên validation/test độc lập.
6. Cải thiện đủ lớn để bù chi phí và rủi ro thêm vào.

Ví dụ:

- Ảnh + mô tả sản phẩm có thể tốt hơn ảnh đơn thuần khi hình ảnh giống nhau nhưng thông số khác.
- Âm thanh + rung động có thể giúp phát hiện lỗi cơ khí khi từng tín hiệu riêng lẻ mơ hồ.
- Văn bản + chuỗi thời gian có thể cải thiện dự báo khi lịch sự kiện hoặc thông tin khuyến mãi giải thích biến động.

Không nên thêm modality chỉ vì dữ liệu có sẵn. Cần có giả thuyết rõ ràng về thông tin bổ sung và phép thử có thể bác bỏ giả thuyết đó.

## 5. Các dạng fusion

Fusion là cách kết hợp representations hoặc predictions từ các modalities.

### 5.1. Early fusion

Early fusion kết hợp input features hoặc embeddings sớm:

\[
z=\operatorname{Fuse}
(f_1(x^{(1)}),f_2(x^{(2)}),\ldots).
\]

Ví dụ concatenate feature vectors trước shared MLP/Transformer.

Ưu điểm:

- Mô hình có thể học tương tác giữa modalities ở nhiều tầng.
- Có thể tận dụng quan hệ chi tiết giữa các feature.

Hạn chế:

- Cần đồng bộ và căn chỉnh feature tốt.
- Một modality thiếu có thể làm thay đổi input shape hoặc distribution.
- Fusion backbone có thể tăng memory/compute.

### 5.2. Late fusion

Late fusion kết hợp predictions hoặc scores từ các model riêng:

\[
\hat y=
\operatorname{Fuse}
(\hat y_1,\hat y_2,\ldots,\hat y_M).
\]

Ví dụ trung bình xác suất hoặc weighted ensemble.

Ưu điểm:

- Có thể huấn luyện từng modality độc lập.
- Dễ bật/tắt model theo dữ liệu sẵn có.
- Dễ audit đóng góp từng nguồn.

Hạn chế:

- Tương tác cross-modal sâu bị hạn chế.
- Scores phải được calibration trước khi kết hợp.

### 5.3. Hybrid fusion

Hybrid fusion kết hợp một số features giữa modalities, sau đó kết hợp thêm predictions hoặc auxiliary signals. Đây là cách linh hoạt nhưng cần ablation để biết phần nào tạo lợi ích.

### 5.4. Cross-attention

Một modality có thể truy vấn representation của modality khác:

\[
\operatorname{Attention}(Q_A,K_B,V_B)
=\operatorname{softmax}
\left(\frac{Q_AK_B^\top}{\sqrt d}\right)V_B.
\]

Cross-attention giúp token/patch của một modality chú ý đến phần liên quan của modality kia. Nó có thể tăng khả năng học tương tác nhưng chi phí phụ thuộc số token của hai modality.

## 6. Baseline unimodal là bắt buộc

Trước khi kết luận multimodal tốt hơn, cần có baseline cho từng modality:

- Image-only.
- Text-only.
- Audio-only hoặc sensor-only nếu liên quan.
- Các modality khác khi chúng là nguồn đầu vào khả dụng.

Baseline cần được tuning hợp lý, có cùng train/validation/test split và metric. Nếu chỉ so multimodal với một unimodal baseline yếu hoặc chưa tune, kết luận về giá trị của modality mới sẽ không đáng tin.

### 6.1. Baseline không nhất thiết cùng số tham số

Có hai câu hỏi khác nhau:

1. **So sánh chất lượng thực tế:** mỗi model được tune hợp lý, dùng cấu hình tốt nhất trong giới hạn triển khai.
2. **So sánh ở cùng budget:** giới hạn tham số, FLOPs, latency hoặc chi phí huấn luyện tương đương.

Cả hai có giá trị và nên được phân biệt. Model multimodal có thể thắng về quality khi không giới hạn compute nhưng thua khi bị giới hạn latency.

## 7. Kiểm soát chất lượng dữ liệu

Multimodal data thường cần liên kết nhiều record:

\[
\mathcal D=
\{(x_i^{(1)},x_i^{(2)},\ldots,y_i)\}_{i=1}^{N}.
\]

Các nguồn phải thuộc cùng entity hoặc event. Sai lệch pair ID, timestamp hoặc join key khiến model học quan hệ giả.

Kiểm tra:

- Entity IDs có khớp không?
- Timestamp có nằm trong cửa sổ cho phép không?
- Có nguồn nào được tạo sau thời điểm dự đoán không?
- Missingness có phụ thuộc nhãn không?
- Có duplicate hoặc near-duplicate qua các split không?
- Data quality có khác nhau giữa train và production không?

## 8. Data leakage trong multimodal learning

Leakage có thể xảy ra khi một modality chứa thông tin trực tiếp hoặc gián tiếp về target mà lúc dự đoán thực tế không có.

Ví dụ:

- Dùng ảnh chụp sau khi sản phẩm đã được sửa lỗi để dự đoán lỗi trước sửa.
- Dùng văn bản có chứa kết luận kiểm định làm input dự đoán kết quả kiểm định.
- Join sensor readings sau thời điểm target event.
- Cùng một người/sản phẩm xuất hiện ở train và test qua hai modality khác nhau.

Split cần theo entity, session, source hoặc thời gian phù hợp với cách hệ thống được dùng. Không chỉ split từng row độc lập nếu các rows có quan hệ.

## 9. Đồng bộ thời gian và alignment

Với video/audio/sensor/time-series, alignment cần xác định:

- Timestamp gốc và timezone.
- Sampling rate.
- Độ trễ giữa các sensors.
- Cửa sổ quan sát trước prediction time.
- Quy tắc resampling/interpolation.
- Missing intervals và sensor downtime.

Một feature có vẻ hữu ích nhưng đến sau target time là leakage. Cần đóng băng prediction cutoff và chỉ dùng dữ liệu có sẵn trước thời điểm đó.

## 10. Chất lượng dự đoán (prediction quality)

Quality phải đo theo nhiệm vụ:

| Task | Metrics có thể dùng |
|---|---|
| Classification | Accuracy, macro-F1, per-class recall, AUROC, AUPRC |
| Regression | MAE, RMSE, \(R^2\) |
| Detection | mAP, precision/recall theo IoU |
| Segmentation | mIoU, Dice |
| Retrieval | Recall@K, MRR, NDCG |
| Forecasting | MAE, RMSE, MASE, sMAPE (nếu phù hợp) |
| Speech/audio | WER, CER, event F1, mAP |

Chọn metric chính theo cost of errors. Ví dụ phát hiện lỗi an toàn có thể ưu tiên recall và false-negative rate; hệ thống moderation có thể cần kiểm soát false positives.

## 11. Đo quality không chỉ bằng một metric

Multimodal model có thể cải thiện accuracy nhưng làm calibration xấu đi hoặc tăng lỗi ở một subgroup. Báo cáo nên gồm:

- Primary metric được xác định trước.
- Secondary metrics.
- Confusion matrix/per-class metrics.
- Calibration (ECE, Brier score hoặc reliability curves khi phù hợp).
- Confidence intervals hoặc variation qua nhiều seeds.
- Latency/memory/cost tại cùng serving conditions.

Không chọn metric sau khi nhìn kết quả để làm nổi bật model mong muốn.

## 12. So sánh theo từng modality và modality ablation

Để xác định nguồn nào tạo giá trị, huấn luyện và đánh giá:

| Experiment | Input |
|---|---|
| A | Image only |
| B | Text only |
| C | Image + text |
| D | Image + text, nhưng bỏ image ở inference |
| E | Image + text, nhưng bỏ text ở inference |

Nếu có thêm audio/sensor, bổ sung các tổ hợp tương ứng. Không nhất thiết phải thử toàn bộ \(2^M-1\) tổ hợp khi số modality lớn; có thể dùng ablation theo giả thuyết hoặc fractional factorial design.

### 12.1. Marginal contribution

Một cách đo đóng góp của modality \(m\):

\[
\Delta Q_m=
Q(\text{all modalities})-
Q(\text{all except }m).
\]

Định nghĩa \(Q\) sao cho cao hơn là tốt hơn, ví dụ macro-F1. Với metric mà thấp hơn là tốt hơn như MAE, có thể đảo dấu hoặc định nghĩa improvement:

\[
\Delta Q_m=
MAE(\text{all except }m)-
MAE(\text{all}).
\]

Marginal contribution phụ thuộc các modality còn lại và fusion architecture; không thể xem là giá trị cố định độc lập với cấu hình.

### 12.2. Leave-one-modality-out

Tắt lần lượt từng modality trong multimodal model để đo mức suy giảm. Cách này trả lời modality nào quan trọng trong mô hình đã train. Nó khác với huấn luyện lại model không có modality đó: hai phép thử đo hai câu hỏi khác nhau.

## 13. Robustness khi modality bị thiếu

Trong production, không phải request nào cũng có đủ input. Ảnh có thể upload lỗi, microphone không hoạt động, metadata không có hoặc sensor mất kết nối.

Một multimodal model cần xác định:

- Có yêu cầu tất cả modalities không?
- Có thể chạy với subset nào?
- Dùng fallback unimodal model nào?
- Missing modality được biểu diễn ra sao?
- Có cảnh báo hoặc từ chối dự đoán khi thiếu nguồn thiết yếu không?

### 13.1. Modality dropout

Trong training, ngẫu nhiên bỏ một hoặc nhiều modalities để model học cách hoạt động khi thiếu nguồn:

\[
\tilde x^{(m)}=
\begin{cases}
x^{(m)},& \text{nếu modality được giữ},\\
\text{missing token/zero/mask},& \text{nếu bị drop}.
\end{cases}
\]

Missing representation cần được thiết kế nhất quán giữa train và inference. Zero tensor không phải lúc nào cũng là missing indicator tốt vì zero có thể là một giá trị hợp lệ; thường dùng explicit mask hoặc learned missing embedding.

### 13.2. Missingness không ngẫu nhiên

Modality có thể thiếu có hệ thống: ảnh thường thiếu trên thiết bị cũ, audio thường mất khi môi trường ồn, sensor thường mất khi máy sắp hỏng. Đây là missing-not-at-random. Chỉ dropout ngẫu nhiên có thể không mô phỏng đúng production failure. Cần đánh giá theo cơ chế thiếu thực tế và cân nhắc missingness indicator.

## 14. Robustness khi modality nhiễu hoặc sai lệch

Thử nghiệm stress:

- Blur/noise/occlusion cho ảnh.
- Typo, truncation, language shift cho văn bản.
- Background noise hoặc clipping cho âm thanh.
- Sensor drift, missing intervals hoặc outliers cho time series.
- Timestamp skew và entity mismatch giữa các nguồn.

Đo quality khi chỉ một modality bị degrade, khi nhiều modalities cùng nhiễu và khi hai nguồn mâu thuẫn. Một multimodal model có thể dựa quá mức vào modality dễ học nhất, bỏ qua nguồn còn lại.

### 14.1. Reliability-aware fusion

Có thể đưa quality indicators vào fusion:

\[
z=\sum_m a_m(q_1,\ldots,q_M)z_m,
\qquad
\sum_m a_m=1,
\]

trong đó \(q_m\) là tín hiệu chất lượng modality và \(a_m\) là trọng số phụ thuộc input. Ví dụ ảnh mờ có thể được giảm trọng số khi sensor signal đáng tin hơn.

### 14.2. Confidence và abstention

Nếu tất cả modalities đều kém chất lượng hoặc mâu thuẫn mạnh, hệ thống có thể abstain (không đưa ra dự đoán tự động) và chuyển sang human review. Threshold cần tune trên validation theo chi phí false accept/false reject.

## 15. Calibration và độ tin cậy

Calibration hỏi liệu confidence có tương ứng với tần suất đúng hay không. Multimodal model có thể tăng accuracy nhưng confidence quá cao khi một modality sai hoặc thiếu.

Các phép đo:

- Expected Calibration Error (ECE).
- Brier score.
- Negative log-likelihood.
- Reliability diagram.
- Selective risk/coverage khi có abstention.

Nên đo calibration trên dữ liệu đại diện production và theo missing/noisy modality conditions.

## 16. Fairness và subgroup performance

Modalities có coverage khác nhau giữa nhóm người dùng, thiết bị hoặc khu vực. Nếu model yêu cầu ảnh và văn bản, nhóm người dùng không có ảnh có thể bị loại khỏi dịch vụ hoặc nhận chất lượng thấp hơn.

Đánh giá:

- Metric theo subgroup và intersectional groups khi đủ dữ liệu.
- Coverage/tỷ lệ missing modality theo subgroup.
- False positive/false negative rates.
- Calibration theo subgroup.
- Chênh lệch latency và khả năng tiếp cận.

Không chỉ báo average quality toàn bộ dữ liệu. Cần xem nhóm nào được lợi và nhóm nào chịu chi phí.

## 17. Human evaluation

Một số tác vụ như caption relevance, image-text semantic matching hoặc multimodal explanation khó được phản ánh đầy đủ bằng metric tự động. Human evaluation nên có:

- Rubric rõ ràng, tiêu chí độc lập.
- Nhiều annotators và kiểm tra inter-rater agreement.
- Blind/randomized presentation nếu có so sánh model.
- Sampling đại diện cả case thường gặp và edge cases.
- Chi phí annotation được ghi vào cost model.

Human preference không thay thế task metrics; hai loại bằng chứng bổ sung cho nhau.

## 18. Chi phí dữ liệu (data acquisition and preparation)

Multimodal systems cần nhiều nguồn dữ liệu và thường cần alignment giữa chúng. Chi phí dữ liệu gồm:

\[
C_{\mathrm{data}}=
C_{\mathrm{collection}}+
C_{\mathrm{labeling}}+
C_{\mathrm{alignment}}+
C_{\mathrm{cleaning}}+
C_{\mathrm{storage}}.
\]

Các thành phần:

- Thu thập ảnh/audio/video/sensor/text.
- Annotation và quality review.
- Đồng bộ timestamps, IDs và schema.
- Xử lý missing values và duplicates.
- Lưu raw data, processed data và derived features.
- Kiểm soát quyền sử dụng, privacy và retention.

Một modality có thể tăng quality nhưng có chi phí gán nhãn cao hơn nhiều so với modality hiện tại. Cần tính cả chi phí xây dựng pipeline và duy trì dữ liệu mới.

## 19. Chi phí huấn luyện

Training cost phụ thuộc:

- Số encoder và kích thước từng encoder.
- Số tokens/patches/frames mỗi sample.
- Sequence length và resolution.
- Batch size và activation memory.
- Số epochs/optimizer steps.
- Distributed communication.
- Hyperparameter search và ablation runs.

Một ước lượng đơn giản:

\[
C_{\mathrm{train}}=
H_{\mathrm{GPU}}\times R_{\mathrm{GPU-hour}}
+C_{\mathrm{training\ infrastructure}}
+C_{\mathrm{experiment\ artifacts}},
\]

trong đó \(H_{\mathrm{GPU}}\) là tổng GPU-hours và \(R_{\mathrm{GPU-hour}}\) là giá mỗi GPU-hour. \(C_{\mathrm{training\ infrastructure}}\) gồm compute phụ trợ; \(C_{\mathrm{experiment\ artifacts}}\) gồm lưu checkpoint/logs. Chi phí engineering được tính ở build/operate và raw/processed dataset storage được tính ở data để tránh cộng trùng. Đây là cost accounting, chưa bao gồm mọi overhead như CPU, network, electricity, licenses và human time nếu chưa cộng riêng.

### 19.1. Training FLOPs và batch shape

Multimodal model không chỉ thêm một encoder; cross-attention, token-patch interactions và global negatives có thể làm chi phí tăng nhanh. Ví dụ self-attention có thành phần chi phí tăng theo bình phương sequence length \(L\) ở attention matrix, nên video nhiều frames hoặc ảnh độ phân giải cao có thể rất đắt.

### 19.2. Hyperparameter search

Nếu mỗi model cần nhiều lần chạy để tune, chi phí nghiên cứu có thể vượt chi phí một lần train cuối. So sánh phải tính số trials và checkpoint evaluation, không chỉ một run cuối cùng.

## 20. Chi phí inference

Chi phí inference mỗi request:

\[
C_{\mathrm{request}}=
C_{\mathrm{encoder}}+
C_{\mathrm{fusion}}+
C_{\mathrm{postprocess}}+
C_{\mathrm{network}}.
\]

Với unimodal model chỉ có một encoder. Với multimodal model, có thể phải chạy nhiều encoder, gọi nhiều services và đợi modality chậm nhất nếu xử lý song song.

### 20.1. Latency tuần tự và song song

Nếu hai encoder chạy tuần tự:

\[
T_{\mathrm{seq}}\approx T_1+T_2+T_{\mathrm{fusion}}.
\]

Nếu chạy song song:

\[
T_{\mathrm{parallel}}\approx
\max(T_1,T_2)+T_{\mathrm{fusion}}.
\]

Đây là ước lượng lý tưởng. Thực tế còn có queueing, data transfer, preprocessing, contention GPU và tail latency. Chạy song song có thể tăng peak resource usage.

### 20.2. Cost per request và cost per successful prediction

Nếu multimodal model có tỷ lệ abstention/failure khác, cost per request chưa đủ. Có thể tính:

\[
C_{\mathrm{success}}=
\frac{C_{\mathrm{total}}}
{N_{\mathrm{successful\ predictions}}}.
\]

Định nghĩa successful prediction cần gắn với quality threshold, không chỉ request hoàn tất.

## 21. Storage và bandwidth

Chi phí lưu trữ gồm:

- Raw images/audio/video.
- Text, metadata và labels.
- Processed tensors/features.
- Checkpoints của nhiều encoders.
- Embeddings và vector indexes.
- Logs, traces và evaluation artifacts.

Ví dụ ảnh/video thường chiếm nhiều storage và bandwidth hơn metadata; embeddings có thể nhỏ hơn raw data nhưng catalog lớn vẫn đáng kể. Nếu lưu nhiều versions của modalities, cần lifecycle policy và versioning.

## 22. Chi phí vận hành và bảo trì

Multimodal pipeline tăng số thành phần cần giám sát:

- Nhiều data sources và connectors.
- Schema evolution của từng modality.
- Model/version compatibility.
- Missingness và quality drift.
- Reprocessing khi source thay đổi.
- Security, privacy và access controls.
- On-call/debugging khi một service downstream lỗi.

Một modality mới còn tạo thêm dependency: nếu camera service down, hệ thống có fallback không? Nếu text service trả về schema mới, model có còn chạy không?

## 23. Chi phí năng lượng và môi trường

GPU-hours là một proxy hữu ích nhưng chưa phải toàn bộ năng lượng. Có thể ước lượng:

\[
E_{\mathrm{compute}}=
P_{\mathrm{avg}}\times t,
\]

trong đó \(P_{\mathrm{avg}}\) là công suất trung bình và \(t\) là thời gian chạy. Nếu có PUE hoặc energy source mix, có thể ước lượng thêm facility energy và emissions theo phương pháp nhất quán.

So sánh cần dùng cùng ranh giới đo: chỉ accelerator hay cả server/data center; training-only hay training + serving. Không suy ra carbon emissions từ GPU-hours nếu thiếu thông tin công suất và hệ số phát thải.

## 24. Total cost of ownership (TCO)

So sánh dài hạn nên dùng tổng chi phí sở hữu:

\[
C_{\mathrm{TCO}}=
C_{\mathrm{build}}+
C_{\mathrm{train}}+
C_{\mathrm{serve}}+
C_{\mathrm{data}}+
C_{\mathrm{operate}}+
C_{\mathrm{risk}}.
\]

Trong đó:

- \(C_{\mathrm{build}}\): engineering, integration, evaluation và deployment.
- \(C_{\mathrm{train}}\): pretraining/fine-tuning và hyperparameter search.
- \(C_{\mathrm{serve}}\): inference compute, network và serving infrastructure.
- \(C_{\mathrm{data}}\): collection, annotation, alignment và storage.
- \(C_{\mathrm{operate}}\): monitoring, incident response, retraining và maintenance.
- \(C_{\mathrm{risk}}\): chi phí kỳ vọng do downtime, privacy incidents, errors hoặc SLA violations nếu có thể ước lượng hợp lý.

Không cộng trùng một khoản vào nhiều hạng mục. Chọn time horizon rõ ràng, ví dụ 12 hoặc 36 tháng, và nêu giả định volume.

## 25. Fixed cost và variable cost

Tách chi phí:

| Loại | Ví dụ | Đặc điểm |
|---|---|---|
| Fixed/one-time | Tích hợp pipeline, initial training, data migration | Không tăng tuyến tính theo request trong ngắn hạn |
| Recurring fixed | Minimum cluster, monitoring platform, licenses | Phát sinh theo tháng/năm |
| Variable | GPU time/request, storage growth, bandwidth | Tăng theo volume |
| Stepwise | Thêm GPU node hoặc replica | Tăng theo ngưỡng capacity |

Khi volume nhỏ, fixed costs có thể chiếm phần lớn. Khi volume lớn, cost per request và capacity planning trở nên quan trọng.

## 26. Cost per request

Nếu trong kỳ có \(N\) requests:

\[
C_{\mathrm{avg/request}}=
\frac{C_{\mathrm{TCO}}}{N}.
\]

Nếu tính serving-only:

\[
C_{\mathrm{serve/request}}=
\frac{C_{\mathrm{serve}}}{N}.
\]

Hai con số trả lời hai câu hỏi khác nhau. Serving-only phù hợp để tối ưu inference; TCO/request phản ánh cả chi phí xây dựng và duy trì trong time horizon.

### 26.1. Amortize training cost

Training cost có thể phân bổ theo số requests trong vòng đời model:

\[
C_{\mathrm{train/request}}=
\frac{C_{\mathrm{train}}}{N_{\mathrm{lifetime}}}.
\]

Nếu model phải retrain thường xuyên, cộng chi phí retraining vào tổng. Không phân bổ training cost trên một volume dự kiến quá lạc quan.

## 27. Quality-cost trade-off

Gọi \(Q\) là quality metric (càng cao càng tốt) và \(C\) là cost theo một đơn vị phục vụ. Mô hình A tốt hơn B về quality nhưng đắt hơn; quyết định phụ thuộc ngân sách và giá trị của phần cải thiện.

Một số cách biểu diễn:

- Quality tại cùng cost budget.
- Cost tại cùng quality threshold.
- Cost per successful prediction.
- Quality-cost Pareto frontier.
- Incremental cost cho mỗi điểm metric cải thiện.

### 27.1. Incremental cost per quality gain

Nếu model 2 cải thiện metric từ \(Q_1\) lên \(Q_2\) và tăng cost từ \(C_1\) lên \(C_2\):

\[
\operatorname{ICQG}=
\frac{C_2-C_1}{Q_2-Q_1}.
\]

Chỉ số này hữu ích khi \(Q_2>Q_1\) và hai metric được đo cùng protocol. Với F1 tính theo đơn vị 0–1, ghi rõ ICQG là chi phí trên một điểm F1 tuyệt đối; nếu báo F1 theo phần trăm thì đơn vị khác.

## 28. Pareto frontier

Một model bị model khác dominate nếu model kia có quality không thấp hơn và cost không cao hơn, đồng thời tốt hơn ít nhất một tiêu chí.

Các model không bị dominate tạo thành Pareto frontier. Không có một model tốt nhất cho mọi ngân sách; lựa chọn phụ thuộc giới hạn cost, latency và minimum quality.

~~~mermaid
flowchart LR
    A["Train unimodal baselines"] --> B["Train multimodal candidates"]
    B --> C["Evaluate quality + robustness"]
    C --> D["Measure lifecycle cost"]
    D --> E["Plot Pareto frontier"]
    E --> F{"Meets SLA and quality floor?"}
    F -->|No| G["Reject or redesign"]
    F -->|Yes| H["Estimate incremental value"]
    H --> I{"Value exceeds added cost?"}
    I -->|No| J["Choose simpler model"]
    I -->|Yes| K["Pilot multimodal deployment"]
~~~

## 29. Ví dụ định lượng: phân loại lỗi sản phẩm

Giả sử hệ thống phân loại lỗi có hai lựa chọn:

- Model A: chỉ dùng ảnh.
- Model B: kết hợp ảnh và mô tả sản phẩm.

Trên cùng test set và cùng label definition:

| Chỉ số | Model A: image-only | Model B: image + text |
|---|---:|---:|
| Macro-F1 | 0.86 | 0.90 |
| Recall lỗi nghiêm trọng | 0.91 | 0.94 |
| p95 latency | 45 ms | 78 ms |
| Serving cost/1.000 requests | 0.40 USD | 0.66 USD |
| Tỷ lệ request đủ input | 99.5% | 93.0% |

Các số trên là giả định minh họa, không phải benchmark phổ quát. Giả sử macro-F1 và recall được đo trên cùng paired test subset có đủ cả hai modalities; coverage được báo riêng trên toàn bộ requests. Model B tăng 0.04 macro-F1 và 0.03 recall lỗi nghiêm trọng trên subset đó, nhưng p95 latency tăng 33 ms, serving cost tăng 0.26 USD/1.000 requests và coverage giảm do text không phải lúc nào cũng có. Cần đánh giá thêm quality toàn hệ thống sau fallback trên toàn bộ requests.

Nếu hệ thống yêu cầu p95 dưới 100 ms, cả hai có thể đạt SLA. Nếu cần coverage tối thiểu 98%, Model B không đạt khi yêu cầu cả hai modalities. Có thể cần fallback image-only hoặc thay đổi product flow.

### 29.1. Tính incremental cost

Serving cost tăng:

\[
\Delta C=0.66-0.40=0.26
\quad\text{USD/1.000 requests}.
\]

Với 10 triệu requests:

\[
\Delta C_{\mathrm{month}}=
\frac{10.000.000}{1.000}\times0.26
=2.600\text{ USD}.
\]

Giả sử multimodal training/integration thêm 18.000 USD và bảo trì thêm 500 USD mỗi tháng. Trong 12 tháng, incremental cost:

\[
\Delta C_{\mathrm{12m}}=
18.000+12(500+2.600)
=55.200\text{ USD}.
\]

Phải cộng cả chi phí data acquisition/alignment nếu có; ví dụ này giả định đã nằm trong 18.000 USD build/training hoặc không phát sinh riêng.

### 29.2. Định lượng giá trị nghiệp vụ

Giả sử 10 triệu requests/tháng và metric tăng giúp giảm 400 trường hợp lỗi nghiêm trọng bị bỏ sót mỗi tháng (đã xác nhận qua threshold và production-like validation). Nếu mỗi trường hợp bỏ sót có expected cost 200 USD, lợi ích kỳ vọng:

\[
V_{\mathrm{month}}=400\times200=80.000\text{ USD}.
\]

Nếu ước lượng này đáng tin và không tính trùng lợi ích khác, incremental value vượt incremental monthly cost 3.100 USD (bảo trì + serving) sau khi bỏ qua one-time cost. Tuy nhiên, phải tính xác suất adoption, coverage giảm, human review, false positives và uncertainty của giá trị lỗi.

Nếu phân bổ one-time cost 18.000 USD đều trong 12 tháng, monthly-equivalent incremental cost là \(3.100+18.000/12=4.600\) USD. So sánh giá trị nên dùng cùng time horizon và quy tắc discount/amortization.

### 29.3. Cẩn trọng với metric-to-value conversion

Không chuyển trực tiếp +0.04 F1 thành tiền nếu chưa biết:

- Error types nào giảm?
- Threshold operating point có thay đổi không?
- Volume theo class và subgroup?
- False positives tăng bao nhiêu?
- Human review workload thay đổi thế nào?
- Coverage của multimodal inputs?

Chỉ gán monetary value khi có mapping rõ từ errors/decisions đến business outcomes.

## 30. Công bằng trong thiết kế benchmark

Một so sánh hợp lệ cần kiểm soát:

1. Cùng train/validation/test split.
2. Cùng label definitions và evaluation code.
3. Không leakage qua entities, users, sessions hoặc time.
4. Baselines được tune với mức nỗ lực tương đương.
5. Cùng constraint triển khai hoặc báo riêng từng budget.
6. Cùng candidate set và metric definitions.
7. Nhiều random seeds hoặc confidence intervals khi đủ nguồn lực.
8. Ghi rõ modality coverage và missingness.

Không so sánh multimodal model được pretrain trên corpus rất lớn với unimodal model train từ đầu rồi kết luận mọi lợi ích đến từ modality fusion. Nếu mục tiêu là đo giá trị của modality, cần kiểm soát pretrained data/compute hoặc mô tả rõ chênh lệch đó.

## 31. Statistical significance và uncertainty

Một mức cải thiện nhỏ có thể do sampling noise. Có thể dùng:

- Paired bootstrap trên cùng test examples.
- Confidence intervals cho metric chính.
- Repeated seeds để đo training variance.
- McNemar test cho paired classification errors trong điều kiện phù hợp.
- Per-group analysis để xem cải thiện tập trung ở đâu.

Không chỉ báo một điểm số duy nhất. Nếu confidence intervals chồng lấn nhiều, cần thận trọng khi tuyên bố một model tốt hơn.

## 32. Benchmark latency và throughput

Latency đo thời gian một request; throughput đo số requests hoàn tất mỗi đơn vị thời gian. Cần báo:

- p50, p95, p99 latency.
- Batch size và concurrency.
- Warm-up policy.
- Hardware type và accelerator utilization.
- Input resolution, token length, audio duration.
- Preprocessing và network calls có được tính không.
- Cold-start và model loading time nếu quan trọng.

Multimodal model có thể tăng throughput khi batching hiệu quả nhưng vẫn có p99 latency cao do modality service chậm hoặc queueing.

### 32.1. End-to-end latency

Đo từ khi request đến hệ thống đến khi kết quả sẵn sàng. Không chỉ đo forward pass của neural network nếu production còn có image decoding, tokenization, feature retrieval, network transfer và post-processing.

## 33. Benchmark memory và capacity

Đo:

- Peak GPU memory khi training và inference.
- CPU RAM.
- Model weights size.
- Activation memory theo batch/input length.
- KV/cache hoặc vector index memory nếu có.
- Max sustainable concurrency ở SLA.

Hai model có cùng parameter count vẫn có thể khác memory do sequence length, feature maps, cross-attention và batching.

## 34. Benchmarking bằng PyTorch

Một phép đo inference đơn giản:

~~~python
import time
import torch

@torch.inference_mode()
def benchmark_latency(model, batches, device, warmup=20):
    model.eval()
    times_ms = []

    iterator = iter(batches)

    def next_warmup_batch():
        nonlocal iterator
        try:
            return next(iterator)
        except StopIteration:
            iterator = iter(batches)
            try:
                return next(iterator)
            except StopIteration:
                raise ValueError("batches không có phần tử")

    for _ in range(warmup):
        batch = next_warmup_batch()
        inputs = {
            key: value.to(device)
            for key, value in batch.items()
            if torch.is_tensor(value)
        }
        model(**inputs)

    if device.type == "cuda":
        torch.cuda.synchronize()

    for batch in batches:
        inputs = {
            key: value.to(device)
            for key, value in batch.items()
            if torch.is_tensor(value)
        }
        if device.type == "cuda":
            torch.cuda.synchronize()
        start = time.perf_counter()
        model(**inputs)
        if device.type == "cuda":
            torch.cuda.synchronize()
        times_ms.append((time.perf_counter() - start) * 1000)

    return times_ms
~~~

Đây là khung minh họa; `batches` phải là iterable có thể lặp lại (ví dụ list hoặc DataLoader), không phải generator dùng một lần. Hàm đo model-forward latency; việc chuyển input sang device nằm ngoài vùng đo. Nếu cần end-to-end latency, đưa decoding, preprocessing, host-to-device transfer và network calls vào vùng đo. `model(**inputs)` giả định keys của batch khớp tên đối số trong `forward`. Synchronize CUDA quanh mỗi request giúp đo latency đúng nhưng có overhead; với throughput benchmark, nên đo cả batch/window thay vì synchronize từng sample.

### 34.1. Tính percentiles

~~~python
import numpy as np

def latency_summary(times_ms):
    values = np.asarray(times_ms, dtype=np.float64)
    return {
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
        "mean_ms": float(values.mean()),
    }
~~~

Không benchmark chỉ một lần. Chạy nhiều trials hoặc nhiều windows, giữ nhiệt độ/clock và tải máy ổn định, đồng thời báo environment.

## 35. Cost-aware model selection

Một lựa chọn có thể được đặt thành constrained optimization:

\[
\max_m Q(m)
\]

với ràng buộc:

\[
C(m)\le C_{\max},\qquad
L_{p95}(m)\le L_{\max},\qquad
Coverage(m)\ge \rho.
\]

Trong đó:

- \(Q(m)\): quality của model \(m\).
- \(C(m)\): cost theo time horizon.
- \(L_{p95}\): p95 end-to-end latency.
- \(Coverage(m)\): tỷ lệ request có thể xử lý đúng policy.
- \(\rho\): coverage tối thiểu.

Có thể thêm constraints cho privacy, fairness, reliability và safety. Một model có quality cao nhưng không đạt SLA hoặc coverage floor không phải lựa chọn triển khai hợp lệ.

## 36. Fallback và cascade architecture

Không nhất thiết mọi request đều phải chạy tất cả modalities. Có thể dùng cascade:

1. Chạy unimodal model nhanh.
2. Nếu confidence thấp hoặc risk cao, gọi modality bổ sung.
3. Fusion/reranker đưa ra quyết định cuối.
4. Nếu dữ liệu thiếu hoặc mâu thuẫn, abstain/human review.

Cascade có thể giảm average cost nếu chỉ một phần requests cần model đắt. Tuy nhiên, routing policy phải được đánh giá end-to-end; nếu unimodal gate bỏ sót case khó, multimodal stage không bao giờ được gọi.

### 36.1. Expected cascade cost

Nếu model 1 chạy mọi request, model 2 chỉ chạy với xác suất \(p\):

\[
\mathbb E[C]=C_1+pC_2+C_{\mathrm{routing}}.
\]

Nếu routing có false negatives, quality toàn cascade có thể thấp hơn chạy multimodal trên mọi request. Cần đo quality theo routing thresholds và cost cùng lúc.

## 37. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không có unimodal baselines | Không biết modality mới có giá trị không | Train từng modality riêng |
| Baseline tune không công bằng | Kết luận thiên lệch | Cùng split/budget và tuning protocol |
| Chỉ báo average metric | Che giấu subgroup failures | Báo per-class/per-group metrics |
| Không thử missing modality | Production failure bất ngờ | Modality dropout và stress tests |
| Bỏ qua alignment/timestamp | Leakage hoặc pairing noise | Audit entity IDs và time windows |
| Chỉ tính GPU inference | Thiếu data/network/preprocess costs | Đo end-to-end TCO |
| Chỉ đo mean latency | Bỏ qua tail latency | Báo p50/p95/p99 |
| Bỏ chi phí annotation | Ước lượng TCO thấp | Tính data acquisition và review |
| Dùng metric để suy ra doanh thu trực tiếp | Business case thiếu căn cứ | Map error types sang outcome |
| Multimodal yêu cầu mọi input | Coverage giảm khi thiếu modality | Fallback/cascade/missing-aware model |
| Không version vector/features | Input/model mismatch | Version hóa encoder và derived data |
| Không tính retraining/maintenance | Chi phí vòng đời bị thiếu | Chọn time horizon và TCO |
| ANN recall bị nhầm với semantic recall | Đánh giá retrieval sai | Báo hai loại recall riêng |
| Chỉ so một random seed | Kết quả không ổn định | Repeated seeds/CI |

## 38. Quy trình ra quyết định

1. **Định nghĩa business task:** lỗi nào cần giảm, ai dùng output và quyết định nào được hỗ trợ.
2. **Chọn primary quality metric:** xác định cost of false positives/false negatives.
3. **Xác định modality availability:** coverage, freshness, reliability và privacy.
4. **Tạo unimodal baselines:** mỗi modality một baseline có tuning hợp lý.
5. **Tạo multimodal candidates:** thử early/late/hybrid fusion theo giả thuyết.
6. **Kiểm soát split/alignment:** group/time split và ngăn leakage.
7. **Đánh giá quality:** overall, per-class, subgroup và confidence intervals.
8. **Stress test:** missing, noisy, stale và conflicting modalities.
9. **Benchmark resources:** end-to-end latency, throughput, memory và storage.
10. **Tính TCO:** data, training, serving, operations, retraining và risk.
11. **Phân tích Pareto/break-even:** quality gain có bù incremental cost không?
12. **Pilot/canary:** theo dõi quality, coverage, latency và failure modes trong production.
13. **Quyết định giữ/rollback:** dựa trên ngưỡng đã xác định trước.

## 39. Synergy giữa các modalities

Marginal contribution của một modality phụ thuộc các nguồn còn lại. Hai modality có thể tạo synergy: kết hợp chúng tốt hơn tổng lợi ích riêng lẻ.

Với hai modalities A và B, có thể mô tả interaction:

\[
S_{AB}=
Q(A,B)-Q(A)-Q(B)+Q(\varnothing),
\]

trong đó \(Q(\varnothing)\) là baseline không dùng các modality đó (hoặc một reference model được định nghĩa rõ). Nếu \(S_{AB}>0\), có interaction dương theo định nghĩa này; nếu âm, hai modality có thể dư thừa hoặc gây nhiễu khi kết hợp.

Đây là cách đo phụ thuộc baseline và metric. Với nhiều modalities, có thể dùng Shapley values để phân bổ contribution trung bình trên các subset, nhưng số tổ hợp tăng theo hàm mũ. Khi số modality lớn, dùng sampling hoặc ablation có thiết kế.

## 40. Decision matrix

Một ma trận quyết định giúp nhóm thống nhất tiêu chí trước khi triển khai:

| Câu hỏi | Dấu hiệu ủng hộ multimodal | Dấu hiệu ủng hộ unimodal |
|---|---|---|
| Modality mới có thêm tín hiệu? | Có contribution ổn định trên test | Contribution nhỏ hoặc không ổn định |
| Dữ liệu có sẵn lúc inference? | Coverage cao, freshness tốt | Thường thiếu/stale |
| Chất lượng alignment? | IDs/timestamps đáng tin | Pairing nhiễu, khó đồng bộ |
| Robustness? | Bù được nguồn yếu và có fallback | Modality mới tạo failure modes |
| SLA? | p95/throughput đạt giới hạn | Fusion vượt latency budget |
| Cost? | Lợi ích nghiệp vụ vượt TCO tăng thêm | Incremental value thấp |
| Governance? | Quyền sử dụng và privacy rõ | Rủi ro khó kiểm soát |

Có thể dùng bảng này trong review thiết kế; mỗi câu trả lời nên gắn với số liệu hoặc evidence thay vì ý kiến chung.

## 41. Triển khai theo giai đoạn

Một lộ trình ít rủi ro:

1. Chạy unimodal baseline trong shadow mode.
2. Thu thập modality bổ sung và đo coverage/quality.
3. Huấn luyện multimodal candidate offline.
4. So sánh quality, latency và TCO trên cùng test protocol.
5. Chạy shadow/canary trên traffic đại diện.
6. Bật multimodal cho cohort phù hợp hoặc chỉ cho low-confidence cases.
7. Theo dõi fallback rate, missingness, quality proxy và cost.
8. Rollback nếu quality, coverage hoặc SLA vượt ngưỡng xấu đã định.

Không dùng shadow predictions để thay đổi quyết định thật khi chưa có kiểm soát. Nếu labels đến muộn, cần thiết kế delayed evaluation và theo dõi data drift.

## 42. Bài tập thực hành

### Bài A — Chọn kiến trúc

Một hệ thống cần phân loại ảnh sản phẩm. Mô tả văn bản có thể bổ sung kích thước và vật liệu, nhưng 15% request không có mô tả.

1. Nêu hai baseline unimodal.
2. Chọn một chiến lược fusion để thử đầu tiên và giải thích.
3. Đề xuất fallback khi text missing.

### Bài B — Quality improvement

Trên cùng test set:

\[
F1_{\mathrm{image}}=0.84,\qquad
F1_{\mathrm{text}}=0.76,\qquad
F1_{\mathrm{multi}}=0.88.
\]

1. Multimodal cải thiện bao nhiêu điểm F1 so với image-only?
2. Có thể kết luận text đóng góp độc lập đúng 0.04 F1 không?
3. Cần thêm phép thử nào để đánh giá marginal contribution?

### Bài C — Latency

Image encoder mất 40 ms, text encoder mất 25 ms và fusion mất 8 ms.

1. Latency lý tưởng khi chạy tuần tự là bao nhiêu?
2. Latency lý tưởng khi chạy song song là bao nhiêu?
3. Vì sao p95 thực tế có thể cao hơn?

### Bài D — TCO

Multimodal system tăng 0.20 USD trên 1.000 requests. Volume là 5 triệu requests/tháng; integration/training one-time cost là 12.000 USD; maintenance thêm 300 USD/tháng.

1. Serving cost tăng thêm mỗi tháng là bao nhiêu?
2. Incremental cost trong 12 tháng gồm one-time cost là bao nhiêu?
3. Chưa có business value estimate thì có đủ cơ sở quyết định triển khai không?

### Bài E — Coverage

Multimodal model đạt F1 0.92 khi đủ cả hai input nhưng chỉ có đủ modalities ở 88% requests. Unimodal model đạt F1 0.89 và coverage 99%.

1. Vì sao không nên chỉ so 0.92 với 0.89?
2. Nêu một cách tính quality toàn hệ thống khi có fallback.
3. Cần báo metric nào ngoài F1?

### Bài F — Modality missing/noisy

Một hệ thống camera + sensor giảm quality mạnh khi camera bị che.

1. Thiết kế hai stress tests.
2. Nêu cách huấn luyện để model không phụ thuộc tuyệt đối vào camera.
3. Khi nào nên abstain/human review?

### Bài G — Benchmark công bằng

Multimodal model được train trên 100 triệu pairs, còn image-only baseline được train từ 10.000 ảnh có nhãn.

1. Vì sao so sánh này chưa cô lập được tác động của fusion?
2. Đề xuất hai benchmark bổ sung.
3. Nên báo cáo những yếu tố nào?

### Bài H — Pareto selection

Ba model có:

| Model | Macro-F1 | Cost/request | p95 latency |
|---|---:|---:|---:|
| A | 0.86 | 1.0 unit | 40 ms |
| B | 0.89 | 1.2 units | 65 ms |
| C | 0.90 | 1.8 units | 130 ms |

SLA yêu cầu p95 không quá 80 ms và ngân sách cost/request không quá 1.3 units.

1. Model nào thỏa constraints?
2. Trong các model hợp lệ, model nào có F1 cao nhất?
3. Vì sao model C không được chọn dù F1 cao nhất?

## 43. Tự đối chiếu

**Bài A:** Baselines: image-only và text-only. Late fusion là baseline dễ triển khai vì có thể giữ hai model độc lập, calibration scores rồi kết hợp; early/cross-attention có thể thử sau nếu cần học tương tác. Khi text missing, dùng image-only fallback hoặc một missing-aware model đã được train/evaluate cho tình huống đó.

**Bài B:** Cải thiện so với image-only là \(0.88-0.84=0.04\) điểm F1 tuyệt đối. Không thể kết luận text đóng góp độc lập đúng 0.04 vì multimodal interaction, capacity và training setup có thể tạo synergy. Cần leave-text-out evaluation trên cùng multimodal model và train/evaluate lại image-only baseline có cùng protocol.

**Bài C:** Tuần tự: \(40+25+8=73\) ms. Song song lý tưởng: \(\max(40,25)+8=48\) ms. p95 thực tế có thể cao hơn do queueing, preprocessing, network, data transfer, contention, cold start và variability input.

**Bài D:** Serving increment \(=5.000.000/1.000\times0.20=1.000\) USD/tháng. Trong 12 tháng: \(12.000+12(1.000+300)=27.600\) USD. Chưa đủ cơ sở quyết định nếu chưa định lượng quality gain, coverage, risk và business value; cần thêm business case.

**Bài E:** F1 0.92 chỉ áp dụng subset có đủ modalities; 12% request còn lại có thể fail hoặc fallback. Cần đánh giá end-to-end policy theo toàn bộ traffic, ví dụ tổng hợp confusion matrix từ multimodal path và fallback path. Báo coverage, fallback rate, p95 latency, per-class recall, calibration và cost/request.

**Bài F:** Stress test camera blur/occlusion ở nhiều mức và camera missing hoàn toàn; thử sensor noise/drift hoặc timestamp mismatch. Dùng modality dropout, explicit missing masks và train với failure patterns thực tế. Abstain khi cả hai nguồn không đủ chất lượng, mâu thuẫn mạnh hoặc confidence/risk vượt threshold đã tune.

**Bài G:** Khác biệt về quy mô dữ liệu/pretraining confound với tác động của fusion. Bổ sung multimodal model train từ cùng paired labeled set với image-only baseline; hoặc so sánh frozen pretrained encoders và fusion head trên cùng dữ liệu/compute. Báo data volume, pretraining corpus, model capacity, compute budget, tuning trials, split và serving cost.

**Bài H:** A và B thỏa cả latency và cost constraints; C vượt cả hai. Trong các model hợp lệ, B có macro-F1 cao nhất 0.89. Model C không đáp ứng SLA/budget nên không phải lựa chọn khả thi dù quality score cao hơn.

## 44. Ghi nhớ

- Unimodal dùng một modality; multimodal kết hợp nhiều modalities để tận dụng bằng chứng bổ sung.
- Multimodal không mặc nhiên tốt hơn: dữ liệu thiếu, nhiễu, sai lệch hoặc dư thừa có thể làm quality giảm.
- Cần xây dựng và tune unimodal baselines trước khi đánh giá lợi ích của fusion.
- Early fusion, late fusion và cross-attention có trade-off về tương tác, độ phức tạp và chi phí.
- Đánh giá cần có modality ablation, missing/noisy tests, subgroup metrics và calibration.
- Chi phí gồm data acquisition/alignment, training, inference, storage, operation, maintenance và risk.
- Đo end-to-end latency, p50/p95/p99, throughput, memory và coverage.
- TCO/request, cost per successful prediction và Pareto frontier giúp so sánh trong điều kiện triển khai.
- Fallback/cascade có thể giảm cost trung bình nhưng phải đánh giá routing errors và quality toàn hệ thống.
- Chỉ triển khai multimodal khi quality gain, robustness và business value đủ bù incremental cost trong các ràng buộc SLA/governance.

So sánh mô hình đơn phương thức với đa phương thức là bài toán cân bằng chất lượng, độ tin cậy và tổng chi phí vòng đời. Cách ra quyết định đáng tin cậy bắt đầu từ baseline tốt, benchmark công bằng, stress tests thực tế và một cost model minh bạch. Chọn mô hình theo ràng buộc và giá trị thực tế, không chỉ theo một con số accuracy hoặc F1 cao nhất.
