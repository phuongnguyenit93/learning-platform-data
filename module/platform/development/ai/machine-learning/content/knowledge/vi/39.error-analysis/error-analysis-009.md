# Thiết kế thử nghiệm để kiểm chứng nguyên nhân sai số

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt việc mô tả sai số với việc xác định nguyên nhân gây sai số.
2. Xây dựng error taxonomy và phân tích lỗi theo từng lớp, nhóm và điều kiện dữ liệu.
3. Chuyển quan sát thành giả thuyết có cơ chế giải thích và dự đoán có thể kiểm tra.
4. Thiết kế thử nghiệm có kiểm soát để kiểm tra một nguyên nhân khả nghi.
5. Phân biệt tương quan trong error slice với bằng chứng nhân quả.
6. Chọn mẫu lỗi để rà soát mà không chỉ tập trung vào những trường hợp gây chú ý.
7. Dùng ablation và controlled comparison để đánh giá tác động của feature, preprocessing hoặc thành phần mô hình.
8. Giữ cố định tập đánh giá, metric và điều kiện so sánh để tránh kết luận sai.
9. Đánh giá độ bất định, kích thước mẫu và ý nghĩa thực tiễn của mức cải thiện.
10. Ghi lại kết quả thử nghiệm để có thể tái lập và chuyển thành hành động cải thiện dữ liệu hoặc mô hình.

Bài thuộc chương **Phân tích sai số** của module **AI_MACHINE_LEARNING**. Sau khi đánh giá mô hình, ta thường biết mô hình sai bao nhiêu nhưng chưa biết vì sao sai. Ví dụ, recall thấp có thể đến từ nhãn nhiễu, feature thiếu thông tin, nhóm dữ liệu ít xuất hiện, threshold không phù hợp hoặc một bước preprocessing sai. Nếu thay đổi mô hình ngay khi thấy một vài dự đoán sai, ta có thể sửa nhầm vấn đề. Phân tích sai số có giá trị khi nó tạo ra giả thuyết rõ ràng và được kiểm tra bằng thử nghiệm có kiểm soát.

## 1. Phân tích sai số trả lời câu hỏi gì?

Đánh giá mô hình cho biết chất lượng tổng thể theo một hoặc nhiều metric. Error analysis đi sâu vào các trường hợp mô hình dự đoán sai để tìm cấu trúc của lỗi.

Các câu hỏi thường gặp:

- Mô hình sai ở loại mẫu nào?
- Lỗi tập trung ở một lớp, nhóm người dùng, nguồn dữ liệu hay khoảng thời gian nào?
- Lỗi do dữ liệu đầu vào, nhãn, feature, mô hình hay quy trình phục vụ?
- Một thay đổi cụ thể có làm giảm loại lỗi đang quan tâm không?
- Mức cải thiện có lặp lại trên dữ liệu độc lập không?

Phân tích sai số không chỉ là đọc vài ví dụ dự đoán sai. Cần có cách lấy mẫu, taxonomy, metric, giả thuyết và quy trình xác nhận.

## 2. Phân biệt triệu chứng, giả thuyết và nguyên nhân

Ba mức độ kết luận:

1. **Triệu chứng:** recall của lớp lỗi thấp hơn các lớp khác.
2. **Giả thuyết:** ảnh thiếu sáng làm feature thị giác không đủ rõ, khiến mô hình bỏ sót lớp lỗi.
3. **Nguyên nhân được hỗ trợ bởi thử nghiệm:** trên một tập đánh giá được kiểm soát, cải thiện ánh sáng hoặc bổ sung dữ liệu thiếu sáng có nhãn đúng làm recall của nhóm này tăng mà không gây suy giảm đáng kể ở nhóm khác.

Một lát cắt có lỗi cao chỉ cho thấy nơi cần điều tra. Nó chưa chứng minh thuộc tính của lát cắt là nguyên nhân. Ví dụ, ảnh thiếu sáng có thể đồng thời đến từ một camera cụ thể, một nhà máy cụ thể hoặc một ca làm việc cụ thể.

## 3. Xác định đơn vị đánh giá và dữ liệu dự đoán

Trước khi phân tích, xác định rõ một dòng trong bảng dự đoán đại diện cho điều gì:

- Một ảnh.
- Một giao dịch.
- Một khách hàng.
- Một phiên sử dụng.
- Một cửa sổ thời gian.
- Một sự kiện đã được chuyên gia gán nhãn.

Đơn vị này ảnh hưởng đến cách tính metric, cách lấy mẫu và cách ước lượng độ bất định. Nếu có nhiều dòng thuộc cùng một khách hàng, không nên mặc định các dòng độc lập.

Một prediction log tối thiểu nên lưu:

| Trường | Ý nghĩa |
|---|---|
| example_id | ID ổn định để nối dữ liệu và kiểm tra trùng lặp |
| y_true | Nhãn đã xác minh |
| y_pred | Dự đoán cuối cùng |
| score/probability | Điểm hoặc xác suất trước threshold |
| model_version | Phiên bản mô hình |
| prediction_time | Thời điểm dự đoán |
| source/group | Nguồn, entity hoặc nhóm liên quan |
| relevant_features | Feature cần thiết cho phân tích |
| outcome/status | Kết quả thực tế nếu có |

Chỉ lưu dữ liệu cần thiết cho mục tiêu phân tích và tuân thủ chính sách quản lý dữ liệu của hệ thống. Không đưa thông tin định danh nhạy cảm vào bảng phân tích nếu không cần thiết.

## 4. Bắt đầu bằng metric tổng thể và confusion matrix

Với phân loại nhị phân:

| | Dự đoán dương | Dự đoán âm |
|---|---:|---:|
| Thực tế dương | TP | FN |
| Thực tế âm | FP | TN |

- **False Positive (FP):** dự đoán dương nhưng thực tế âm.
- **False Negative (FN):** dự đoán âm nhưng thực tế dương.
- **True Positive (TP):** dự đoán dương và thực tế dương.
- **True Negative (TN):** dự đoán âm và thực tế âm.

Các metric cơ bản:

\[
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN}.
\]

\[
F_1=2\frac{Precision\cdot Recall}{Precision+Recall}.
\]

Confusion matrix cho biết loại lỗi nào phổ biến. Tuy nhiên, nó chưa cho biết lỗi xảy ra trong hoàn cảnh nào hoặc vì sao.

Với hồi quy, có thể xem residual:

\[
e_i=y_i-\hat y_i.
\]

Residual dương nghĩa mô hình dự đoán thấp hơn giá trị thật; residual âm nghĩa mô hình dự đoán cao hơn. Cần kiểm tra residual theo giá trị dự đoán, feature, thời gian và nhóm.

## 5. Xây dựng error taxonomy

Error taxonomy là hệ thống nhóm lỗi theo các nguyên nhân hoặc biểu hiện có ý nghĩa. Một taxonomy tốt giúp nhiều người rà soát dữ liệu theo cùng quy tắc.

Ví dụ cho mô hình phân loại ảnh:

| Nhóm lỗi | Mô tả |
|---|---|
| Low visibility | Ảnh thiếu sáng, mờ hoặc bị che |
| Small object | Đối tượng quá nhỏ trong ảnh |
| Ambiguous boundary | Ranh giới giữa các lớp khó phân biệt |
| Label ambiguity | Nhãn không rõ hoặc có nhiều cách diễn giải |
| Missing context | Ảnh thiếu ngữ cảnh cần thiết |
| Distribution mismatch | Nguồn ảnh khác dữ liệu huấn luyện |
| Preprocessing issue | Resize, crop hoặc chuẩn hóa làm mất thông tin |
| Unknown | Chưa đủ bằng chứng để xếp nhóm |

Một mẫu có thể thuộc nhiều nhóm nếu taxonomy cho phép nhiều nhãn. Nếu muốn tính tỷ lệ theo nhóm mà tổng bằng 100%, cần định nghĩa quy tắc gán nhóm chính sao cho các nhóm loại trừ nhau.

Không ép mọi lỗi vào một nhóm cụ thể. Nhóm Unknown hữu ích để tránh gán nguyên nhân khi chưa có bằng chứng.

## 6. Chọn mẫu để rà soát lỗi

Nếu chỉ xem những lỗi có confidence thấp nhất, ta có thể bỏ qua các lỗi confidence cao nhưng sai. Nếu chỉ xem lỗi nghiêm trọng nhất, ta có thể không biết chúng phổ biến đến đâu.

Một kế hoạch review có thể kết hợp:

1. Mẫu ngẫu nhiên từ toàn bộ tập đánh giá.
2. Mẫu ngẫu nhiên từ false positives.
3. Mẫu ngẫu nhiên từ false negatives.
4. Mẫu confidence thấp.
5. Mẫu confidence cao nhưng dự đoán sai.
6. Mẫu theo các slice quan trọng như nguồn, thời gian hoặc nhóm.

Ghi lại xác suất chọn mẫu hoặc số lượng mẫu của từng nhóm nếu muốn ước lượng tỷ lệ lỗi tổng thể từ một tập review có chủ đích. Một tập được lấy thiên về lỗi không thể dùng trực tiếp để tính prevalence lỗi toàn bộ.

### Review mù

Khi có thể, người gán taxonomy nên xem đầu vào và tiêu chí nhãn mà không biết mô hình nào tạo ra dự đoán. Điều này giảm nguy cơ người review bị ảnh hưởng bởi kỳ vọng về model version.

Với trường hợp mơ hồ:

- Có hướng dẫn gán nhãn.
- Có người review thứ hai cho một phần mẫu.
- Có quy trình phân xử bất đồng.
- Ghi lại mức độ chắc chắn của nhãn hoặc taxonomy.

## 7. Phân tích theo error slice

Error slice là một nhóm con của dữ liệu được xác định bởi điều kiện cụ thể:

- Thiết bị hoặc nguồn.
- Khoảng thời gian.
- Loại khách hàng.
- Miền giá trị của một feature.
- Loại sản phẩm.
- Ngôn ngữ hoặc định dạng đầu vào.

Với mỗi slice, báo:

- Số mẫu.
- Số mẫu mỗi lớp.
- Error rate hoặc metric phù hợp.
- Khoảng bất định nếu cần.
- Tỷ lệ mẫu của slice trong toàn bộ dữ liệu.

### Vì sao cần số lượng mẫu?

Một slice có 2 lỗi trên 5 mẫu có error rate 40%. Slice khác có 100 lỗi trên 1.000 mẫu có error rate 10%. Slice đầu có tỷ lệ cao hơn nhưng ước lượng rất không ổn định do chỉ có 5 mẫu.

Không nên xếp hạng slice chỉ theo tỷ lệ lỗi mà bỏ qua sample count và uncertainty.

### Không suy luận nhân quả từ slice

Nếu lỗi cao ở một camera, camera có thể không phải nguyên nhân. Camera đó có thể chỉ được dùng ở một nhà máy có điều kiện ánh sáng khác. Cần thiết kế thử nghiệm để tách các yếu tố liên quan.

## 8. Phân tích theo lớp và loại nhầm lẫn

Trong phân loại nhiều lớp, confusion matrix cho biết cặp lớp nào thường bị nhầm:

- Mèo bị dự đoán thành chó.
- Sản phẩm lỗi loại A bị dự đoán thành loại B.
- Hồ sơ cần kiểm tra bị xếp vào nhóm thông thường.

Với mỗi cặp nhầm lẫn:

1. Lấy mẫu đại diện.
2. Kiểm tra định nghĩa nhãn.
3. So sánh feature và điều kiện thu thập.
4. Xem score hoặc xác suất của các lớp cạnh tranh.
5. Xác định liệu lỗi đến từ dữ liệu, nhãn, feature hay quyết định threshold.

Nếu hai lớp vốn có ranh giới nghiệp vụ không rõ, cải thiện kiến trúc mô hình có thể không giải quyết được vấn đề. Cần làm rõ taxonomy hoặc quy trình gán nhãn trước.

## 9. Phân tích confidence và lỗi

Với classifier có xác suất, có thể chia dự đoán thành các vùng:

- Confidence cao và đúng.
- Confidence thấp và đúng.
- Confidence thấp và sai.
- Confidence cao nhưng sai.

Nhóm confidence cao nhưng sai đáng chú ý vì mô hình có thể rất tự tin khi mắc lỗi. Cần kiểm tra calibration và các ví dụ ngoài phân phối.

Confidence thấp không nhất thiết là lỗi: mô hình có thể bất định đúng với một trường hợp vốn mơ hồ. Ngược lại, confidence cao không bảo đảm xác suất được calibration.

Không dùng confidence một mình làm thước đo nguyên nhân. Nó chỉ giúp ưu tiên review và phát hiện các trường hợp cần abstention hoặc human review.

## 10. Chuyển quan sát thành giả thuyết có thể kiểm chứng

Một giả thuyết tốt cần có năm phần:

1. **Quan sát:** loại lỗi và nơi xuất hiện.
2. **Nguyên nhân khả nghi:** yếu tố được cho là tạo ra lỗi.
3. **Cơ chế:** giải thích vì sao yếu tố đó ảnh hưởng đến dự đoán.
4. **Dự đoán kiểm tra được:** nếu giả thuyết đúng, metric hoặc hành vi nào phải thay đổi?
5. **Thử nghiệm:** can thiệp nào có thể kiểm tra giả thuyết?

### Ví dụ

**Quan sát:** recall thấp ở ảnh chụp trong điều kiện thiếu sáng.

**Giả thuyết:** thiếu sáng làm giảm chi tiết của vùng đối tượng, khiến feature quan trọng không còn phân biệt được.

**Dự đoán:** nếu giả thuyết đúng, cải thiện chất lượng ánh sáng hoặc bổ sung dữ liệu thiếu sáng có nhãn đúng sẽ tăng recall trên nhóm thiếu sáng.

**Thử nghiệm:** so sánh baseline với một pipeline được huấn luyện bằng dữ liệu bổ sung đã kiểm soát, trên cùng một tập đánh giá thiếu sáng được giữ riêng.

Không nên viết giả thuyết kiểu “mô hình cần tốt hơn” vì không xác định cơ chế, can thiệp hoặc kết quả có thể bác bỏ.

## 11. Phân biệt nguyên nhân dữ liệu, nhãn, feature và mô hình

| Nhóm nguyên nhân | Dấu hiệu có thể thấy | Thử nghiệm nên cân nhắc |
|---|---|---|
| Label noise | Người review bất đồng, nhãn thiếu nhất quán | Re-annotation, adjudication |
| Data coverage | Nhóm lỗi hiếm trong training | Bổ sung mẫu đại diện |
| Feature limitation | Dữ liệu có thông tin nhưng feature không biểu diễn | Thêm hoặc thay đổi feature |
| Preprocessing | Crop/scale/encoding làm mất tín hiệu | So sánh preprocessing variants |
| Model capacity | Lỗi có cấu trúc, train và validation đều kém | Thử model family/capacity khác |
| Threshold/cost | Ranking tốt nhưng quyết định sai ở threshold | Chọn threshold theo cost |
| Distribution shift | Lỗi tăng ở nguồn hoặc thời gian mới | Thu thập dữ liệu mới, kiểm tra drift |
| Serving mismatch | Offline tốt nhưng production sai | So sánh input/output của serving pipeline |

Đây là bản đồ giả thuyết ban đầu, không phải quy tắc kết luận tự động. Một lỗi có thể do nhiều nguyên nhân cùng lúc.

## 12. Thiết kế thử nghiệm có kiểm soát

Một thử nghiệm tốt thay đổi yếu tố cần kiểm tra và giữ các yếu tố khác ổn định nhất có thể.

Quy trình:

1. Xác định giả thuyết và metric chính.
2. Xác định population/slice mục tiêu.
3. Chọn tập development để thử nghiệm và giữ final test riêng.
4. Xác định can thiệp cụ thể.
5. Giữ cùng split, preprocessing, training budget và cách tính metric.
6. Chạy baseline và intervention.
7. So sánh trên cùng evaluation units.
8. Kiểm tra metric tổng thể, slice mục tiêu và guardrails.
9. Lặp lại hoặc xác nhận trên một tập holdout mới.

Nếu thay đổi đồng thời dữ liệu, kiến trúc, threshold và preprocessing, không thể biết yếu tố nào tạo ra khác biệt.

## 13. A/B experiment và paired evaluation

Nếu hai phiên bản mô hình dự đoán trên cùng một tập ví dụ, phép so sánh có cấu trúc paired:

\[
\Delta_i=\ell(y_i,\hat y_{A,i})-\ell(y_i,\hat y_{B,i}).
\]

Ta quan tâm đến phân phối chênh lệch lỗi trên cùng các ví dụ thay vì so hai tập mẫu khác nhau.

### Paired comparison

- Cùng example IDs.
- Cùng nhãn thật.
- Cùng preprocessing đầu vào nếu mục tiêu là so model.
- Cùng định nghĩa metric và threshold protocol.

Paired evaluation thường giảm nhiễu do độ khó khác nhau giữa các mẫu.

### A/B test online

Khi có thể phân bổ người dùng hoặc request ngẫu nhiên:

- Chọn đơn vị randomization rõ ràng.
- Tránh cùng một entity bị chuyển qua lại giữa các biến thể nếu có carryover.
- Định trước metric, thời gian và stopping rule.
- Theo dõi guardrails và lỗi hệ thống.

Nếu randomization không khả thi, kết quả quan sát có thể chịu confounding. Cần dùng thiết kế quasi-experimental hoặc diễn giải thận trọng, không gọi chênh lệch quan sát là tác động nhân quả chắc chắn.

## 14. Ablation study

Ablation study loại bỏ hoặc thay đổi một thành phần để đo đóng góp của nó.

Ví dụ:

- Bỏ một feature group.
- Tắt augmentation.
- Bỏ một bước preprocessing.
- Thay embedding.
- Loại một nguồn dữ liệu.
- Thay loss hoặc regularization.

### Quy trình ablation

1. Xác định thành phần cần kiểm tra.
2. Xây baseline đầy đủ.
3. Tạo phiên bản chỉ thay đổi thành phần đó.
4. Giữ split, seed protocol, training budget và metric nhất quán.
5. Đánh giá chênh lệch tổng thể và theo slice.
6. Lặp qua nhiều seed nếu training stochastic.

### Hạn chế

- Feature có thể tương tác; bỏ một feature không cho biết đóng góp độc lập hoàn toàn.
- Một thành phần có thể chỉ hữu ích khi đi cùng thành phần khác.
- Nếu train lại mỗi biến thể, cần giữ budget và protocol tương đương.
- Feature ablation không đồng nghĩa causal attribution trong môi trường tự nhiên.

## 15. Thử nghiệm cải thiện dữ liệu

Nếu giả thuyết liên quan đến coverage hoặc label quality, có thể:

- Thu thập thêm mẫu ở slice thiếu.
- Gán nhãn lại mẫu mơ hồ.
- Cải thiện hướng dẫn annotation.
- Tăng đa dạng nguồn, thiết bị hoặc điều kiện.
- Kiểm tra duplicate và lỗi pipeline.
- Thêm metadata hoặc feature có thể có tại thời điểm dự đoán.

### Không chỉ thêm nhiều dữ liệu

Thêm nhiều mẫu từ cùng một nguồn hoặc cùng điều kiện có thể không giúp lỗi đang tập trung ở một domain khác. Cần đặt tiêu chí chọn dữ liệu dựa trên giả thuyết và đảm bảo nhãn được xác minh.

Nếu lấy dữ liệu mới dựa trên các lỗi đã xem, hãy đánh giá cải thiện trên một holdout chưa được dùng để quyết định cách thu thập.

## 16. Thử nghiệm cải thiện feature và preprocessing

Khi nghi ngờ feature hoặc preprocessing:

1. Kiểm tra dữ liệu gốc trước biến đổi.
2. So sánh phân phối trước/sau preprocessing.
3. Kiểm tra missing, clipping, encoding và đơn vị đo.
4. Xem ví dụ bị sai sau từng bước biến đổi.
5. Thay một bước trong pipeline.
6. Đánh giá lại trên cùng split và một tập xác nhận.

Ví dụ: một feature khoảng cách bị tính bằng km ở training nhưng bằng mét trong serving. Đây là lỗi pipeline/đơn vị, không phải vấn đề cần tăng model capacity.

Nếu feature mới không có sẵn tại thời điểm dự đoán, nó không phải một giải pháp triển khai hợp lệ dù cải thiện offline score.

## 17. Thử nghiệm threshold và cost-sensitive decision

Một classifier có thể xếp hạng tốt nhưng dùng threshold không phù hợp với chi phí nghiệp vụ.

Với mỗi threshold, cần xem:

- Precision.
- Recall.
- False positive rate.
- False negative rate.
- Số trường hợp được chuyển sang review.
- Expected cost theo ma trận chi phí.

Threshold nên được chọn trên validation hoặc dữ liệu development phù hợp. Nếu mục tiêu là xác nhận hiệu suất cuối, test phải được giữ ngoài quá trình chọn threshold.

Thay threshold có thể giảm một loại lỗi và tăng loại lỗi khác. Không báo “lỗi giảm” nếu không chỉ rõ loại lỗi và trade-off.

## 18. Độ bất định và kích thước mẫu

Một chênh lệch metric quan sát được có thể do ngẫu nhiên lấy mẫu.

Nên báo:

- Số mẫu tổng thể và số mẫu trong slice.
- Số FP/FN hoặc số lỗi cụ thể.
- Metric trước và sau can thiệp.
- Chênh lệch metric.
- Confidence interval hoặc bootstrap interval phù hợp.

### Paired bootstrap

Nếu hai mô hình được đánh giá trên cùng test units:

1. Lấy mẫu có hoàn lại các test units.
2. Dùng cùng indices cho cả hai mô hình.
3. Tính metric của mỗi mô hình.
4. Lưu chênh lệch metric.
5. Lặp nhiều lần và lấy quantile để tạo khoảng bất định.

Nếu dữ liệu có group, resample theo group. Với chuỗi thời gian phụ thuộc, cân nhắc block bootstrap. Bootstrap từng hàng IID có thể làm khoảng bất định quá hẹp nếu các hàng phụ thuộc.

## 19. Tránh biến test thành tập phát triển

Nếu liên tục xem lỗi trên test rồi thay đổi feature, taxonomy, threshold hoặc model, test dần trở thành validation.

Một quy trình tốt có thể tách:

- **Development error set:** dùng để khám phá và hình thành giả thuyết.
- **Validation/inner folds:** dùng để chọn can thiệp và cấu hình.
- **Final test:** giữ kín cho đánh giá cuối sau khi khóa quy trình.

Khi test đã được xem và tác động đến quyết định, không nên tiếp tục gọi nó là test độc lập. Cần một holdout mới hoặc một đánh giá độc lập khác.

## 20. Phân tích lỗi production

Lỗi production có thể không xuất hiện trong offline test do:

- Input schema khác.
- Preprocessing hoặc feature version không đồng bộ.
- Model artifact khác phiên bản.
- Missing value được xử lý khác.
- Threshold hoặc postprocessing khác.
- Label delay.
- Distribution shift.

Khi điều tra:

1. Lưu model version và feature version.
2. Ghi snapshot đầu vào ở mức được phép.
3. Ghi prediction, score và threshold.
4. Nối outcome/label sau khi đã xác minh.
5. So sánh offline và serving path.
6. Kiểm tra theo thời gian, source và segment.

Nếu offline tốt nhưng production kém, hãy kiểm tra parity của pipeline trước khi kết luận cần mô hình phức tạp hơn.

## 21. Ví dụ Python: tạo error buckets và metric theo slice

Ví dụ dùng pandas và scikit-learn cho bài toán phân loại nhị phân. Giả định bảng predictions có các cột y_true, y_pred, prob_positive và source. Nhãn dương được mã hóa là 1.

~~~python
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
)

df = predictions.copy()

df["error_type"] = np.select(
    [
        (df["y_true"] == 1) & (df["y_pred"] == 0),
        (df["y_true"] == 0) & (df["y_pred"] == 1),
    ],
    ["false_negative", "false_positive"],
    default="correct",
)

df["confidence"] = np.maximum(
    df["prob_positive"],
    1.0 - df["prob_positive"],
)

error_summary = (
    df.groupby(["source", "error_type"], dropna=False)
    .size()
    .rename("count")
    .reset_index()
)
print(error_summary)

def summarize_slice(frame):
    return pd.Series({
        "n": len(frame),
        "positive_rate": frame["y_true"].mean(),
        "accuracy": accuracy_score(frame["y_true"], frame["y_pred"]),
        "precision": precision_score(
            frame["y_true"], frame["y_pred"], zero_division=0
        ),
        "recall": recall_score(
            frame["y_true"], frame["y_pred"], zero_division=0
        ),
        "f1": f1_score(
            frame["y_true"], frame["y_pred"], zero_division=0
        ),
    })

slice_metrics = (
    df.groupby("source", dropna=False)
    .apply(summarize_slice)
    .reset_index()
)
print(slice_metrics.sort_values("n", ascending=False))
~~~

Khi diễn giải, luôn xem n và positive rate bên cạnh metric. Các slice nhỏ có thể có metric rất biến động. Việc group theo source chỉ tìm ra nơi có khác biệt; nó chưa chứng minh source là nguyên nhân.

## 22. Ví dụ Python: paired bootstrap cho chênh lệch error rate

Ví dụ giả định hai model dự đoán trên cùng các test examples độc lập. Chênh lệch được định nghĩa là error rate của model A trừ error rate của model B; giá trị dương nghĩa B có error rate thấp hơn.

~~~python
import numpy as np

def paired_bootstrap_error_difference(
    y_true,
    pred_a,
    pred_b,
    n_bootstrap=5000,
    random_state=0,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Arrays must have equal length.")
    if len(y_true) == 0:
        raise ValueError("Evaluation data must not be empty.")

    error_a = (pred_a != y_true).astype(float)
    error_b = (pred_b != y_true).astype(float)
    paired_difference = error_a - error_b

    rng = np.random.default_rng(random_state)
    n = len(y_true)
    bootstrap_means = np.empty(n_bootstrap)

    for index in range(n_bootstrap):
        sample_index = rng.integers(0, n, size=n)
        bootstrap_means[index] = paired_difference[sample_index].mean()

    lower, upper = np.quantile(
        bootstrap_means,
        [0.025, 0.975],
    )

    return {
        "error_rate_a": float(error_a.mean()),
        "error_rate_b": float(error_b.mean()),
        "difference_a_minus_b": float(paired_difference.mean()),
        "ci_95": (float(lower), float(upper)),
    }
~~~

Bootstrap dùng cùng test indices cho cả hai mô hình để giữ pairing. Nếu nhiều dòng thuộc cùng khách hàng, bệnh nhân hoặc thiết bị, cần lấy mẫu theo group; nếu là chuỗi thời gian, cân nhắc block bootstrap. Khoảng này không sửa được selection bias nếu test đã được dùng lặp lại để chọn mô hình.

## 23. Ví dụ Python: kiểm tra một can thiệp theo cùng split

Ví dụ minh họa cách so sánh hai pipeline trên cùng training/validation split. Can thiệp ở đây là bật hoặc tắt một bước tiền xử lý đã có trong dự án. Người học cần thay make_baseline_pipeline và make_intervention_pipeline bằng pipeline thực tế.

~~~python
from sklearn.metrics import f1_score, recall_score

# X_train, X_valid, y_train, y_valid được tạo từ cùng một split
# và không thay đổi giữa hai lần chạy.
baseline = make_baseline_pipeline()
intervention = make_intervention_pipeline()

baseline.fit(X_train, y_train)
intervention.fit(X_train, y_train)

baseline_pred = baseline.predict(X_valid)
intervention_pred = intervention.predict(X_valid)

comparison = {
    "baseline_recall": recall_score(
        y_valid, baseline_pred, zero_division=0
    ),
    "intervention_recall": recall_score(
        y_valid, intervention_pred, zero_division=0
    ),
    "baseline_f1": f1_score(
        y_valid, baseline_pred, zero_division=0
    ),
    "intervention_f1": f1_score(
        y_valid, intervention_pred, zero_division=0
    ),
}

print(comparison)
~~~

Giữ nguyên split giúp so sánh trên cùng các mẫu, nhưng một lần chạy vẫn có thể phụ thuộc seed hoặc nhiễu. Với mô hình stochastic, nên lặp theo một protocol seed đã định trước và xác nhận trên dữ liệu holdout độc lập. Không thay đổi pipeline sau khi xem final test.

## 24. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Xem vài ví dụ rồi kết luận nguyên nhân | Mẫu được chọn có thể không đại diện | Dùng sampling plan và error taxonomy |
| Chỉ xem confidence thấp | Bỏ qua lỗi confidence cao nhưng sai | Review cả lỗi high-confidence và low-confidence |
| Xếp hạng slice không xét sample count | Slice nhỏ có tỷ lệ lỗi biến động lớn | Báo n, class support và uncertainty |
| Xem tương quan là nguyên nhân | Slice có thể bị confounding | Thiết kế intervention có kiểm soát |
| Thay nhiều yếu tố cùng lúc | Không biết yếu tố nào tạo ra cải thiện | Thay một yếu tố hoặc dùng thiết kế factorial |
| Đánh giá trên các tập khác nhau | Chênh lệch do độ khó mẫu | Dùng paired evaluation |
| Chọn lỗi từ test rồi tune trên test | Test trở thành validation | Dùng development error set và final holdout |
| Chỉ báo metric tổng | Che giấu nhóm bị ảnh hưởng | Báo slice metrics và guardrails |
| Chỉ báo tỷ lệ lỗi | Bỏ qua số lượng và chi phí lỗi | Báo counts, rates và impact |
| Gán nhãn taxonomy không có hướng dẫn | Reviewer không nhất quán | Có rubric, blind review và adjudication |
| Dùng feature không có lúc inference | Tạo giải pháp offline không triển khai được | Kiểm tra feature availability tại prediction time |
| Nhầm lỗi serving với lỗi model | Sửa sai tầng hệ thống | Kiểm tra parity của offline/online pipeline |
| Chỉ chạy một seed | Kết quả có thể do may mắn | Lặp theo seed protocol |
| Không lưu giả thuyết và kết quả âm | Khó tái lập, dễ chỉ nhớ thử nghiệm thành công | Ghi experiment log đầy đủ |

## 25. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Từ slice đến giả thuyết

Một mô hình có recall 92% tổng thể nhưng chỉ 61% trên ảnh từ camera C.

1. Có thể kết luận camera C là nguyên nhân không?
2. Nêu ít nhất ba yếu tố có thể gây nhiễu.
3. Đề xuất một thử nghiệm kiểm tra giả thuyết.

### Bài 2 — Chọn mẫu review

Nhóm chỉ review 100 false negatives có confidence thấp nhất.

1. Những loại lỗi nào có thể bị bỏ sót?
2. Đề xuất sampling plan cân bằng hơn.

### Bài 3 — Controlled experiment

Nhóm thay đổi đồng thời resize, augmentation và backbone. Recall tăng 4 điểm phần trăm.

Vì sao chưa thể biết thay đổi nào tạo ra cải thiện? Hãy thiết kế lại thử nghiệm.

### Bài 4 — Paired evaluation

Model A và B được đánh giá trên cùng 2.000 ví dụ. Vì sao paired bootstrap nên dùng cùng sample indices cho cả hai? Nếu các ví dụ thuộc 100 khách hàng, cần thay đổi gì?

### Bài 5 — Test contamination

Sau khi xem final test errors, nhóm bổ sung feature và chỉnh threshold rồi báo lại test score mới.

Vì sao score này không còn là đánh giá cuối độc lập? Cần làm gì để xác nhận?

### Bài 6 — Label quality

Một nhóm lỗi có nhiều bất đồng giữa các annotator. Vì sao tăng model capacity có thể không giải quyết vấn đề? Đề xuất cách kiểm tra.

### Bài 7 — Offline/online mismatch

Offline validation tốt nhưng production recall giảm mạnh sau khi phát hành.

Nêu các bước kiểm tra để phân biệt lỗi model với lỗi serving hoặc distribution shift.

### Gợi ý tự đối chiếu

1. Chưa thể kết luận. Camera C có thể liên quan đến ánh sáng, góc chụp, nhà máy hoặc loại sản phẩm. Lấy mẫu cân bằng theo các yếu tố này, kiểm tra taxonomy, rồi thử chuẩn hóa ánh sáng hoặc bổ sung dữ liệu camera C trong khi giữ test slice độc lập.
2. Review cả mẫu ngẫu nhiên toàn bộ, FP, FN, lỗi confidence cao, lỗi confidence thấp và các slice quan trọng. Ghi xác suất chọn mẫu nếu cần ước lượng prevalence.
3. Có ba yếu tố thay đổi nên không thể tách tác động. Chạy ablation từng yếu tố hoặc thiết kế factorial; giữ split, seed protocol, budget và metric nhất quán.
4. Cùng indices giữ các cặp dự đoán trên cùng ví dụ và giảm nhiễu do độ khó mẫu. Nếu có nhiều ví dụ mỗi khách hàng, resample theo customer group.
5. Test đã ảnh hưởng đến feature/threshold nên trở thành validation. Khóa quy trình mới rồi đánh giá trên holdout mới chưa được xem.
6. Nhãn có thể không xác định rõ hoặc rubric không nhất quán. Tổ chức blind review, hướng dẫn annotation, đo agreement và phân xử mẫu bất đồng trước khi tăng model capacity.
7. Kiểm tra model version, feature version, schema, preprocessing, missing values, threshold, input distribution, label delay và metric theo source/time. Replay cùng request qua offline và serving path để tìm khác biệt.

## 26. Checklist thiết kế thử nghiệm phân tích sai số

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Unit | Đơn vị quan sát là sample, entity, event hay time window? |
| Labels | Nhãn đã được xác minh và có hướng dẫn nhất quán chưa? |
| Baseline | Có metric tổng thể và confusion matrix baseline không? |
| Taxonomy | Error buckets có định nghĩa rõ và có nhóm Unknown không? |
| Sampling | Mẫu review có bao gồm lỗi và mẫu đúng đại diện không? |
| Slices | Có báo sample count và class support cho từng slice không? |
| Hypothesis | Giả thuyết có cơ chế và dự đoán kiểm tra được không? |
| Intervention | Có thay đổi rõ ràng để kiểm tra nguyên nhân không? |
| Controls | Split, metric, training budget và điều kiện có được giữ nhất quán không? |
| Pairing | Hai phiên bản có được đánh giá trên cùng units không? |
| Uncertainty | Có báo chênh lệch, CI và giới hạn cỡ mẫu không? |
| Confounding | Có yếu tố khác cùng thay đổi với slice không? |
| Test | Final test có được giữ ngoài quá trình khám phá và tuning không? |
| Production | Có kiểm tra parity giữa offline và serving không? |
| Reproducibility | Có lưu data version, model version, seed, giả thuyết và kết quả không? |
| Decision | Kết quả có đủ ý nghĩa thực tiễn để triển khai không? |

**Ghi nhớ:** Error analysis bắt đầu từ việc mô tả lỗi có hệ thống, nhưng chỉ tiến gần đến nguyên nhân khi giả thuyết được kiểm tra bằng can thiệp có kiểm soát. Hãy xác định đơn vị đánh giá, xây error taxonomy, phân tích slice cùng sample count, review nhãn và dữ liệu, rồi so sánh baseline với intervention trên cùng điều kiện. Giữ final test ngoài quá trình điều chỉnh, báo độ bất định và kiểm tra cả metric tổng thể lẫn nhóm mục tiêu trước khi kết luận.
