# Successive halving và dừng sớm cấu hình kém triển vọng

## 1. Vì sao cần phân bổ ngân sách khi tìm siêu tham số?

Khi huấn luyện một mô hình, chất lượng cuối cùng phụ thuộc vào nhiều siêu tham số như learning rate, độ sâu cây, số lượng estimator, regularization strength hoặc batch size. Một cấu hình có thể cần nhiều thời gian mới thể hiện được tiềm năng, trong khi cấu hình khác cho kết quả kém ngay từ đầu. Nếu huấn luyện mọi cấu hình đến ngân sách tối đa, phần lớn tài nguyên có thể bị tiêu tốn cho những ứng viên không có triển vọng.

**Successive halving** là chiến lược tìm kiếm siêu tham số theo nhiều vòng. Ban đầu, thuật toán cấp ngân sách nhỏ cho nhiều cấu hình. Sau mỗi vòng, nó xếp hạng kết quả, giữ lại một phần cấu hình tốt nhất và tăng ngân sách cho các cấu hình còn lại. Quá trình tiếp tục cho đến khi còn ít ứng viên hoặc đạt ngân sách tối đa.

Ý tưởng này giống một vòng tuyển chọn nhiều giai đoạn: vòng đầu kiểm tra nhanh nhiều ứng viên, các vòng sau dành nhiều tài nguyên hơn cho nhóm có kết quả tốt. Cách làm giúp tiết kiệm chi phí khi nhiều cấu hình rõ ràng kém triển vọng ở ngân sách thấp.

Successive halving có liên hệ với **early stopping (dừng sớm)**, nhưng hai khái niệm không hoàn toàn giống nhau. Early stopping thường dừng một lần huấn luyện khi metric trên validation không còn cải thiện. Successive halving so sánh nhiều cấu hình và loại bớt ứng viên giữa các vòng. Một hệ thống có thể kết hợp cả hai.

Trong module **AI_MACHINE_LEARNING**, người học chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này trình bày cách phân bổ ngân sách tìm kiếm, chọn resource phù hợp, tránh loại nhầm cấu hình tốt và đánh giá kết quả mà không dùng test để tuning.

Sau bài học, người học có thể:

1. Giải thích bài toán tìm siêu tham số và chi phí huấn luyện nhiều cấu hình.
2. Mô tả các vòng successive halving và quy tắc loại/promote.
3. Tính số ứng viên và ngân sách ở từng vòng.
4. Chọn resource phù hợp như epochs, số cây, số mẫu hoặc thời gian huấn luyện.
5. Phân biệt successive halving, early stopping, Hyperband và ASHA.
6. Phân tích ảnh hưởng của factor, min resource, max resource và metric noise.
7. Thiết kế cross-validation phù hợp với dữ liệu i.i.d., group hoặc time series.
8. Triển khai tìm kiếm bằng HalvingRandomSearchCV.
9. Đọc kết quả từng vòng, đánh giá cấu hình cuối và tránh leakage.
10. Xây dựng quy trình tìm siêu tham số theo ngân sách tính toán thực tế.

## 2. Bài toán tìm siêu tham số

### 2.1. Tham số và siêu tham số

**Model parameters** là các giá trị được học trực tiếp từ dữ liệu, ví dụ trọng số trong hồi quy tuyến tính hoặc ngưỡng split trong cây.

**Hyperparameters** là các lựa chọn điều khiển cách mô hình được xây dựng hoặc huấn luyện, ví dụ:
- Độ sâu tối đa của cây.
- Số cây trong random forest.
- Learning rate.
- Số epoch.
- Regularization strength.
- Số láng giềng trong k-NN.
- Batch size.
- Số thành phần PCA.

Mục tiêu tìm kiếm là chọn cấu hình siêu tham số cho hiệu năng validation tốt theo metric và protocol đã định trước.

### 2.2. Objective của hyperparameter search

Gọi cấu hình siêu tham số là λ và metric validation là M(λ). Với metric càng lớn càng tốt:

**λ* = argmaxλ M(λ)**.

Nếu metric càng nhỏ càng tốt, ví dụ MAE:

**λ* = argminλ M(λ)**.

Trong cross-validation, M(λ) thường là trung bình điểm trên các fold:

**M_CV(λ) = (1/K) Σₖ₌₁ᴷ Mₖ(λ)**.

Ngoài giá trị trung bình, cần xem độ biến thiên giữa các fold, thời gian huấn luyện, bộ nhớ và độ phức tạp triển khai. Cấu hình có metric nhỉnh hơn rất ít nhưng chi phí cao gấp nhiều lần chưa chắc là lựa chọn tốt.

### 2.3. Vì sao tìm kiếm tốn kém?

Nếu có:
- 5 lựa chọn learning rate.
- 4 lựa chọn max depth.
- 3 lựa chọn regularization.
- 5 fold cross-validation.

Grid search cần đánh giá 5×4×3 = 60 cấu hình. Với 5 fold, có 300 lần fit mô hình, chưa kể fit lại mô hình cuối.

Nếu mỗi lần fit mất 10 phút, tổng thời gian CPU tuần tự có thể lên đến 3.000 phút. Tìm kiếm ngẫu nhiên giảm số cấu hình được thử, còn successive halving giảm ngân sách dành cho cấu hình yếu.

## 3. Nguyên lý Successive Halving

### 3.1. Ý tưởng qua nhiều vòng

Giả sử có 27 cấu hình, factor η=3 và resource ban đầu là 1 đơn vị:

- Vòng 0: đánh giá 27 cấu hình với resource 1.
- Vòng 1: giữ 9 cấu hình tốt nhất, tăng resource lên 3.
- Vòng 2: giữ 3 cấu hình tốt nhất, tăng resource lên 9.
- Vòng 3: giữ 1 cấu hình tốt nhất, tăng resource lên 27.

Resource có thể là số epoch, số cây, số mẫu hoặc một đại lượng tính toán khác có thể tăng dần.

<pre>
27 cấu hình × 1 resource
          |
       giữ 1/3
          v
 9 cấu hình × 3 resource
          |
       giữ 1/3
          v
 3 cấu hình × 9 resource
          |
       giữ 1/3
          v
 1 cấu hình × 27 resource
</pre>

Mỗi vòng giảm số ứng viên theo một hệ số và tăng resource theo hệ số tương ứng.

### 3.2. Công thức số ứng viên

Gọi:
- n₀: số cấu hình ban đầu.
- η: factor, thường lớn hơn 1.
- i: chỉ số vòng bắt đầu từ 0.

Số ứng viên ở vòng i xấp xỉ:

**nᵢ = floor(n₀ / ηⁱ)**.

Trong triển khai thực tế, cách làm tròn và điều kiện dừng phụ thuộc thư viện. Một số cấu hình cuối có thể được giữ lại theo quy tắc của implementation.

### 3.3. Công thức resource

Gọi:
- r₀: resource ban đầu.
- R: resource tối đa.
- η: factor.

Resource vòng i:

**rᵢ = min(r₀ × ηⁱ, R)**.

Ví dụ r₀=9, η=3, R=243:

| Vòng | Số ứng viên | Resource mỗi ứng viên |
| --- | ---: | ---: |
| 0 | 27 | 9 |
| 1 | 9 | 27 |
| 2 | 3 | 81 |
| 3 | 1 | 243 |

Resource tăng dần trong khi số ứng viên giảm dần.

### 3.4. Quy tắc loại và promote

Ở mỗi vòng:

1. Huấn luyện/đánh giá tất cả ứng viên còn lại với resource hiện tại.
2. Tính metric trên validation hoặc cross-validation.
3. Sắp xếp ứng viên theo metric.
4. Giữ nhóm tốt nhất theo factor.
5. Tăng resource cho nhóm được giữ.
6. Lặp lại cho đến khi hết vòng hoặc đạt ngân sách.

Ứng viên bị loại không được cấp resource ở vòng sau. Vì vậy, kết quả xếp hạng sớm có ảnh hưởng lớn đến khả năng một cấu hình được tiếp tục thử.

### 3.5. Tổng ngân sách tính toán

Nếu chi phí huấn luyện tỷ lệ gần tuyến tính với resource, tổng chi phí xấp xỉ:

**C ≈ Σᵢ nᵢrᵢ**.

Với ví dụ 27→9→3→1 và resource 9→27→81→243:

- Vòng 0: 27×9 = 243.
- Vòng 1: 9×27 = 243.
- Vòng 2: 3×81 = 243.
- Vòng 3: 1×243 = 243.
- Tổng: 972 resource-units.

Nếu huấn luyện toàn bộ 27 cấu hình đến resource 243, chi phí là 27×243 = 6.561 resource-units. Trong ví dụ lý tưởng hóa này, successive halving dùng khoảng 14,8% ngân sách đó.

Đây là phép tính minh họa, chưa tính chi phí khởi tạo, cross-validation, dữ liệu đọc/ghi, song song hóa và việc một số estimator không có chi phí tỷ lệ tuyến tính với resource.

## 4. Chọn resource phù hợp

### 4.1. Resource là gì?

Resource là lượng tính toán hoặc dữ liệu được cấp cho một cấu hình. Các lựa chọn phổ biến:

| Resource | Ví dụ | Phù hợp khi |
| --- | --- | --- |
| Epochs | 1, 3, 9, 27 epochs | Mô hình iterative learning |
| Number of estimators | 9, 27, 81, 243 cây | Random forest hoặc ensemble |
| Number of samples | 10%, 30%, 60%, 100% train | Dữ liệu lớn, tập con đại diện |
| Training iterations | Số bước tối ưu | Mô hình có vòng lặp rõ |
| Wall-clock time | 1, 3, 9 phút | Khi thời gian là ngân sách trực tiếp |
| Features | Số feature được mở rộng dần | Một số quy trình feature search đặc thù |

Resource phải đo được, tăng dần và có ý nghĩa đối với quá trình học.

### 4.2. Resource phải so sánh được

Nếu cấu hình A được huấn luyện 10 epoch còn cấu hình B được huấn luyện 10 epoch nhưng mỗi epoch có số mẫu khác nhau, ngân sách thực tế có thể không tương đương.

Cần thống nhất:
- Dataset và số mẫu.
- Cách tạo batch.
- Số optimizer steps.
- Số lần đánh giá validation.
- Quy tắc tính thời gian.
- Số fold.
- Phần cứng và mức song song.

Nếu dùng wall-clock time, cần cân nhắc tải máy và tranh chấp tài nguyên vì thời gian đo có thể nhiễu.

### 4.3. Resource cần có quan hệ với chất lượng

Successive halving dựa trên giả định rằng kết quả ở resource thấp có ích để dự báo cấu hình nào tốt ở resource cao.

Ví dụ:
- Với random forest, số cây ít có thể cho ước lượng nhiễu nhưng thường cung cấp tín hiệu ban đầu.
- Với neural network, vài epoch đầu có thể chưa phản ánh thứ hạng cuối.
- Với gradient boosting, số vòng boosting ít có thể chưa cho thấy cấu hình learning rate thấp sẽ hội tụ tốt đến đâu.

Nếu thứ hạng cấu hình thay đổi mạnh theo resource, loại sớm có thể loại nhầm ứng viên tốt.

### 4.4. Resource theo số mẫu

Dùng số mẫu làm resource giúp đánh giá nhanh trên subset. Tuy nhiên:
- Subset nhỏ có thể thiếu lớp hiếm.
- Phân phối subset có thể khác population.
- Một số feature hoặc nhóm hiếm có thể chưa xuất hiện.
- Kết quả ở ít mẫu có thể không dự báo tốt kết quả trên toàn bộ dữ liệu.

Nên dùng sampling có kiểm soát, giữ tỷ lệ lớp/nhóm phù hợp và kiểm tra độ ổn định qua nhiều seed nếu cần.

### 4.5. Resource theo epoch

Epoch dễ hiểu và có sẵn trong nhiều framework. Nhưng số epoch không luôn là ngân sách công bằng:
- Dataset khác kích thước.
- Batch size khác nhau.
- Một epoch có số optimizer steps khác nhau.
- Một cấu hình có thể cần warmup dài hơn.
- Early stopping bên trong estimator có thể dừng trước resource được cấp.

Khi cần, hãy theo dõi cả epochs, optimizer steps và samples processed.

## 5. Factor và số vòng

### 5.1. Factor nhỏ

Factor nhỏ, ví dụ 2:
- Mỗi vòng chỉ loại một nửa ứng viên.
- Ít rủi ro loại nhầm nếu metric nhiễu.
- Nhiều vòng hơn.
- Nhiều lần đánh giá và overhead hơn.

### 5.2. Factor lớn

Factor lớn, ví dụ 4 hoặc 5:
- Loại nhiều ứng viên mỗi vòng.
- Có thể tiết kiệm ngân sách.
- Số vòng ít hơn.
- Dễ loại nhầm cấu hình có learning curve chậm nhưng tốt về sau.

### 5.3. Chọn factor

Factor phụ thuộc:
- Độ nhiễu của metric.
- Độ ổn định thứ hạng cấu hình ở resource thấp.
- Chi phí mỗi vòng.
- Số cấu hình ban đầu.
- Số resource tối đa.
- Khả năng song song hóa.

Không có factor tối ưu chung. Nên thử trên một tập bài toán đại diện và kiểm tra liệu cấu hình tốt cuối cùng có thường bị loại ở vòng đầu hay không.

## 6. Early stopping, Successive Halving và pruning

### 6.1. Early stopping của một lần huấn luyện

Early stopping theo dõi validation metric của một cấu hình qua các epoch. Nếu metric không cải thiện trong một số epoch gọi là patience, quá trình huấn luyện cấu hình đó dừng.

Ví dụ:
- Validation loss tốt nhất ở epoch 12.
- Patience = 5.
- Không có cải thiện trong 5 epoch tiếp theo.
- Dừng cấu hình tại epoch 17 và có thể khôi phục checkpoint epoch 12.

Early stopping không nhất thiết so sánh nhiều cấu hình.

### 6.2. Successive halving giữa nhiều cấu hình

Successive halving so sánh nhiều cấu hình ở cùng mức resource trong từng vòng rồi loại bớt. Một cấu hình có thể bị loại dù validation loss của riêng nó vẫn đang giảm, nếu thứ hạng của nó thấp hơn các ứng viên khác tại rung đó.

### 6.3. Pruning trong hyperparameter optimization

Pruner thường nhận metric trung gian của từng trial và quyết định dừng trial kém triển vọng. Một số pruner dùng median, percentile hoặc quy tắc riêng theo thời điểm báo cáo.

Successive halving là một chiến lược pruning theo vòng với ngân sách tăng dần. Các framework như Optuna có pruner SuccessiveHalvingPruner và HyperbandPruner.

### 6.4. So sánh

| Phương pháp | Đơn vị quyết định | Tín hiệu | Hành động |
| --- | --- | --- | --- |
| Early stopping | Một cấu hình | Metric qua epoch | Dừng lần huấn luyện |
| Successive halving | Nhiều cấu hình | Thứ hạng ở mỗi resource | Loại cấu hình yếu, tăng resource cho phần còn lại |
| Median/percentile pruning | Một trial so với các trial khác | Metric trung gian | Prune trial kém hơn ngưỡng |
| Hyperband | Nhiều bracket successive halving | Nhiều mức resource ban đầu | Cân bằng thử nhiều cấu hình và cấp resource lớn |

Có thể kết hợp early stopping trong từng trial với một scheduler bên ngoài, nhưng cần tránh việc hai cơ chế cùng dừng quá sớm mà không kiểm soát.

## 7. Hyperband

### 7.1. Vấn đề của một lịch successive halving cố định

Một lịch cố định có thể bắt đầu với:
- Nhiều cấu hình và resource rất nhỏ.
- Hoặc ít cấu hình nhưng resource ban đầu lớn.

Nếu resource ban đầu quá thấp, thứ hạng có thể chưa ổn định. Nếu resource ban đầu quá cao, thuật toán có thể tốn nhiều chi phí cho ứng viên kém.

### 7.2. Ý tưởng Hyperband

Hyperband chạy nhiều bracket successive halving với các mức resource khởi đầu và số lượng cấu hình khác nhau.

- Bracket rộng: nhiều cấu hình, resource ban đầu nhỏ.
- Bracket sâu: ít cấu hình hơn, resource ban đầu lớn.
- Mỗi bracket dùng successive halving riêng.
- Tổng ngân sách được phân bổ giữa các bracket theo quy tắc Hyperband.

Mục tiêu là giảm phụ thuộc vào một lựa chọn duy nhất về resource ban đầu.

### 7.3. Khi nào Hyperband hữu ích?

Hyperband phù hợp khi:
- Không biết trước cấu hình cần bao nhiêu resource để bộc lộ tiềm năng.
- Có nhiều cấu hình và chi phí huấn luyện biến thiên.
- Có thể đo metric trung gian theo resource.
- Muốn tự động thử nhiều trade-off giữa số lượng cấu hình và ngân sách mỗi cấu hình.

Hyperband vẫn chịu ảnh hưởng của metric noise, resource choice và thứ hạng sớm. Nó không loại bỏ nhu cầu thiết kế validation đúng.

## 8. ASHA: Asynchronous Successive Halving

### 8.1. Vì sao cần bất đồng bộ?

Trong môi trường phân tán, các trial có thời gian chạy khác nhau. Nếu tất cả worker phải chờ trial chậm nhất của một vòng, tài nguyên có thể bị bỏ trống.

ASHA là biến thể bất đồng bộ:
- Trial báo metric khi đạt một mức resource.
- Scheduler quyết định tiếp tục hay dừng dựa trên rung tương ứng.
- Worker không cần đợi tất cả trial cùng hoàn tất một vòng.
- Trial nhanh có thể tiếp tục trong khi trial chậm vẫn chạy.

### 8.2. Ưu điểm

- Tận dụng worker tốt hơn khi thời gian trial khác nhau.
- Giảm thời gian chờ đồng bộ.
- Phù hợp tìm kiếm trên cluster hoặc nhiều GPU/CPU worker.
- Có thể dừng trial sớm khi metric trung gian kém.

### 8.3. Hạn chế

- Kết quả có thể phụ thuộc thứ tự trial hoàn thành.
- Các trial so sánh tại rung có thể không xuất hiện đồng thời.
- Metric nhiễu vẫn có thể gây prune nhầm.
- Cần logging và checkpoint đúng để có thể tiếp tục trial.
- Cần kiểm soát giới hạn CPU/GPU và dữ liệu dùng chung.

ASHA cải thiện thông lượng thực thi, nhưng không làm cho metric trung gian trở nên đáng tin hơn về mặt thống kê.

## 9. So sánh Grid Search, Random Search, Bayesian Optimization và Successive Halving

| Phương pháp | Cách chọn cấu hình | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Grid Search | Duyệt lưới định trước | Đơn giản, dễ tái lập | Nhiều cấu hình, lãng phí chiều ít quan trọng |
| Random Search | Lấy ngẫu nhiên trong không gian | Phủ không gian tốt với ngân sách hữu hạn | Không tận dụng trực tiếp kết quả trước |
| Bayesian Optimization | Mô hình hóa objective và chọn điểm tiếp theo | Dùng kết quả trước để hướng tìm kiếm | Overhead mô hình surrogate, khó với không gian lớn/phức tạp |
| Successive Halving | Thử nhiều cấu hình ở resource nhỏ rồi promote | Dừng sớm ứng viên yếu, tận dụng ngân sách | Phụ thuộc độ tin cậy của thứ hạng sớm |
| Hyperband | Nhiều bracket successive halving | Cân bằng nhiều mức resource ban đầu | Cần thiết kế resource và ngân sách |
| ASHA | Successive halving bất đồng bộ | Tận dụng cluster và trial có thời gian khác nhau | Thứ tự hoàn thành có thể ảnh hưởng kết quả |

Random search và Bayesian optimization có thể kết hợp với successive halving/Hyperband để chọn ứng viên ban đầu. Đây không phải các lựa chọn loại trừ nhau.

## 10. Metric noise và nguy cơ loại nhầm cấu hình

### 10.1. Vì sao metric ở resource nhỏ không ổn định?

Metric validation có thể biến động do:
- Ít epoch hoặc ít cây.
- Tập validation nhỏ.
- Lớp hiếm ít mẫu.
- Random seed.
- Khởi tạo trọng số.
- Batch sampling.
- Augmentation ngẫu nhiên.
- Sự khác biệt giữa các fold.

Một cấu hình tốt cuối cùng có thể khởi đầu chậm. Nếu bị loại ở vòng đầu, thuật toán không bao giờ quan sát được hiệu năng khi nó được huấn luyện đủ lâu.

### 10.2. Rank correlation

Có thể kiểm tra mức ổn định của thứ hạng bằng cách so sánh thứ hạng cấu hình tại resource thấp và resource cao trên một tập thử nghiệm nhỏ. Nếu tương quan thứ hạng thấp, successive halving với resource khởi đầu quá nhỏ có nguy cơ cao.

Các chỉ số có thể dùng:
- Spearman rank correlation.
- Kendall rank correlation.
- Tỷ lệ cấu hình top-k ở resource tối đa vẫn còn trong top-k tại resource thấp.
- Tỷ lệ cấu hình tốt cuối cùng bị prune ở từng rung.

Đây là phép chẩn đoán thiết kế search, không phải điều kiện bắt buộc của thuật toán.

### 10.3. Tăng resource ban đầu

Nếu thứ hạng ban đầu nhiễu:
- Tăng min resource.
- Giảm factor.
- Dùng validation lớn hơn hoặc cross-validation.
- Dùng nhiều seed cho ứng viên gần ngưỡng loại.
- Tăng số ứng viên được giữ lại.
- Chọn resource có learning curve ổn định hơn.

Các cách này làm tăng chi phí nhưng có thể giảm nguy cơ loại nhầm.

### 10.4. Tie và cấu hình gần nhau

Nếu nhiều cấu hình có metric gần bằng nhau, thứ hạng có thể thay đổi do nhiễu nhỏ. Không nên diễn giải chênh lệch rất nhỏ như một khác biệt chắc chắn.

Có thể:
- Giữ nhiều cấu hình hơn ở rung đầu.
- Dùng tiêu chí phụ như latency hoặc độ phức tạp.
- Lặp lại đánh giá các ứng viên gần ngưỡng.
- Chọn cấu hình đơn giản hơn khi hiệu năng tương đương.

## 11. Cross-validation và tính công bằng giữa các cấu hình

### 11.1. Cùng folds cho mọi cấu hình

Dùng cùng các fold cho các cấu hình giúp giảm variance khi so sánh chênh lệch. Nếu mỗi cấu hình dùng split khác nhau, khác biệt metric có thể do split thay vì hyperparameter.

### 11.2. Stratified CV

Classification mất cân bằng thường cần StratifiedKFold để duy trì tỷ lệ lớp gần nhau giữa các fold, nếu giả định mẫu độc lập phù hợp.

### 11.3. Group CV

Nếu nhiều dòng thuộc cùng khách hàng, bệnh nhân, thiết bị hoặc tài liệu và mục tiêu là tổng quát hóa sang group mới, dùng GroupKFold hoặc StratifiedGroupKFold khi phù hợp.

Không để cùng group xuất hiện ở training fold và validation fold nếu điều đó không phản ánh triển khai.

### 11.4. Time-series CV

Với dự báo tương lai, dùng TimeSeriesSplit hoặc rolling-origin evaluation. Không shuffle ngẫu nhiên các mốc thời gian để chọn siêu tham số cho bài toán dự báo tương lai.

Nếu label horizon và cửa sổ feature chồng lấn, có thể cần gap/purging để tránh rò rỉ giữa các fold.

### 11.5. Pipeline và preprocessing

Scaler, imputer, encoder, feature selection và resampling phải được fit bên trong từng training fold. Dùng Pipeline hoặc imbalanced-learn Pipeline để mọi cấu hình được đánh giá trên quy trình tiền xử lý hợp lệ.

Successive halving không tự ngăn data leakage. Nếu pipeline đã nhìn validation/test trước khi search, kết quả vẫn sai dù thuật toán phân bổ resource đúng.

## 12. Successive halving và test set

### 12.1. Vai trò của validation

Successive halving dùng metric validation hoặc cross-validation để xếp hạng và loại cấu hình. Vì vậy, validation được truy cập nhiều lần trong quá trình tìm kiếm.

### 12.2. Test phải độc lập

Test set không được dùng để:
- Xếp hạng cấu hình ở từng rung.
- Chọn factor hoặc min resource sau khi xem kết quả test.
- Chọn threshold.
- Chọn checkpoint.
- Quyết định dừng search.

Sau khi search và các quyết định tuning đã cố định:
1. Fit cấu hình tốt nhất trên toàn bộ training data theo protocol đã định.
2. Đánh giá test một lần.
3. Báo metric và giới hạn của test.

Nếu dùng test nhiều lần để điều chỉnh search, test dần trở thành validation và cần một tập đánh giá mới hoặc nested evaluation.

### 12.3. Nested cross-validation

Nếu dữ liệu nhỏ và cần ước lượng hiệu năng của toàn bộ quy trình tìm kiếm:
- Outer CV giữ fold đánh giá độc lập.
- Inner CV chạy successive halving để chọn cấu hình trên phần outer-train.
- Fit cấu hình được chọn trên outer-train.
- Đánh giá trên outer-test.
- Lặp qua các outer folds.

Nested CV tốn kém hơn vì search được chạy nhiều lần, nhưng giảm bias do lựa chọn cấu hình trên cùng dữ liệu dùng báo hiệu năng.

## 13. Chọn min resource và max resource

### 13.1. Min resource

Min resource phải đủ lớn để metric có tín hiệu phân biệt, nhưng đủ nhỏ để thử nhiều cấu hình.

Nếu quá thấp:
- Metric gần ngẫu nhiên.
- Learning curve chưa ổn định.
- Cấu hình học chậm bị loại.
- Chênh lệch do seed có thể lấn át chất lượng.

Nếu quá cao:
- Tiết kiệm ngân sách ít.
- Nhiều cấu hình yếu tiêu tốn tài nguyên.
- Số vòng có thể giảm.

### 13.2. Max resource

Max resource phải đủ để mô hình đạt chất lượng có ý nghĩa. Nếu dừng ở mức quá thấp, cấu hình tốt chưa hội tụ.

Ví dụ:
- Random forest cần đủ cây để variance của dự đoán ổn định.
- Neural network cần đủ epoch hoặc steps.
- Gradient boosting cần đủ boosting rounds.
- Linear model có thể hội tụ nhanh nhưng cần kiểm tra solver và tolerance.

### 13.3. Resource theo chi phí thực

Khi thời gian huấn luyện mỗi cấu hình khác nhau đáng kể, số epoch có thể không phản ánh chi phí thực. Có thể ghi thêm:
- Wall-clock time.
- CPU/GPU time.
- Peak memory.
- Number of samples processed.
- Inference latency của mô hình cuối.

Không nên chỉ tối ưu validation score mà bỏ qua giới hạn triển khai.

## 14. Python: HalvingRandomSearchCV với scikit-learn

Ví dụ dùng RandomForestClassifier trên bộ Breast Cancer Wisconsin có sẵn trong scikit-learn. Resource là số cây. Tìm kiếm bắt đầu với 27 cấu hình và 9 cây, sau mỗi rung giữ khoảng một phần ba ứng viên và tăng số cây lên ba lần.

~~~python
import pandas as pd

from sklearn.datasets import load_breast_cancer
from sklearn.ensemble import RandomForestClassifier
from sklearn.experimental import enable_halving_search_cv  # noqa: F401
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.model_selection import (
    HalvingRandomSearchCV,
    StratifiedKFold,
    train_test_split,
)


# 1. Nạp dữ liệu và tách test trước khi tìm kiếm.
X, y = load_breast_cancer(return_X_y=True)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

# 2. Cố định các fold để so sánh cấu hình công bằng.
cv = StratifiedKFold(
    n_splits=3,
    shuffle=True,
    random_state=42,
)

# 3. Khai báo estimator và không đưa n_estimators
# vào param_distributions vì đây là resource.
estimator = RandomForestClassifier(
    random_state=42,
    n_jobs=1,
)

param_distributions = {
    "max_depth": [None, 3, 5, 8, 12, 20],
    "min_samples_split": [2, 4, 8, 12],
    "min_samples_leaf": [1, 2, 4],
    "max_features": ["sqrt", 0.5, 0.8],
    "class_weight": [None, "balanced"],
}

search = HalvingRandomSearchCV(
    estimator=estimator,
    param_distributions=param_distributions,
    n_candidates=27,
    factor=3,
    resource="n_estimators",
    min_resources=9,
    max_resources=243,
    scoring="roc_auc",
    cv=cv,
    random_state=42,
    n_jobs=-1,
    refit=True,
    verbose=1,
)

# 4. Search chỉ dùng training data và các CV folds.
search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV score:", search.best_score_)
print("Candidates by round:", search.n_candidates_)
print("Resources by round:", search.n_resources_)

# 5. Đọc lịch sử các vòng search.
results = pd.DataFrame(search.cv_results_)

columns = [
    "iter",
    "n_resources",
    "mean_test_score",
    "std_test_score",
    "rank_test_score",
]

print(
    results[columns]
    .sort_values(["iter", "rank_test_score"])
    .to_string(index=False)
)

# 6. Chỉ đánh giá test sau khi cấu hình đã được chọn.
best_model = search.best_estimator_
test_probability = best_model.predict_proba(X_test)[:, 1]
test_prediction = best_model.predict(X_test)

print("Final test ROC-AUC:", roc_auc_score(y_test, test_probability))
print(classification_report(y_test, test_prediction))
~~~

### 14.1. Cách đọc kết quả

- Vòng đầu đánh giá nhiều cấu hình với 9 cây.
- Các vòng tiếp theo tăng resource và giữ lại nhóm có ROC-AUC CV cao hơn.
- search.best_params_ là cấu hình được chọn theo quá trình search.
- search.best_score_ là điểm cross-validation tốt nhất theo quy trình search, không phải test score.
- search.n_candidates_ và search.n_resources_ mô tả số ứng viên và resource ở từng vòng.
- cv_results_ lưu điểm từng candidate ở từng iteration.
- Test chỉ được đánh giá sau khi search đã hoàn tất.
- Kiểm tra giá trị n_estimators trong best_params_ để biết resource gắn với dòng kết quả được chọn. Không mặc định best_score_ luôn thuộc rung cuối hoặc mọi cấu hình đã được so sánh ở cùng resource.
- Trước khi chốt, nên đánh giá lại các ứng viên dẫn đầu ở cùng max resource và protocol cố định. Điểm ở các rung resource khác nhau không phải phép so sánh hoàn toàn ngang mức ngân sách.

### 14.2. Lưu ý về resource n_estimators

Ví dụ dùng n_estimators làm resource và không đưa nó vào param_distributions. Search tạo các lần fit ở số cây tăng dần. Không nên mặc định mô hình đã fit ở rung trước được tiếp tục huấn luyện bằng đúng các cây cũ; trong cơ chế search thông thường, estimator có thể được clone và fit lại ở resource mới. Cần kiểm tra hành vi của phiên bản thư viện đang dùng nếu dựa vào warm start hoặc tiếp tục checkpoint.

Trong ví dụ, search dùng n_jobs=-1 để song song hóa các lần đánh giá, còn random forest dùng n_jobs=1. Không nên bật toàn bộ CPU ở cả hai tầng cùng lúc vì nested parallelism có thể tạo quá nhiều worker và làm chậm hệ thống.

Ví dụ dùng số cây vì đây là resource dễ hiểu và tương đối đơn điệu. Với mô hình có resource là epochs hoặc iterations, có thể dùng callback/pruner của framework để báo metric trung gian và quyết định tiếp tục.

### 14.3. Phiên bản scikit-learn

HalvingRandomSearchCV được cung cấp qua experimental import trong các phiên bản scikit-learn tương ứng. API có thể thay đổi theo phiên bản; cần kiểm tra tài liệu và phiên bản đang cài trước khi dùng trong dự án.

## 15. Python: minh họa quy tắc promote bằng dữ liệu giả lập

Ví dụ sau không huấn luyện mô hình. Nó minh họa cách một vòng successive halving giữ các cấu hình có metric cao nhất và tăng resource.

~~~python
def successive_halving_demo(
    scores_by_round,
    initial_resource=1,
    factor=3,
):
    candidates = list(scores_by_round[0].keys())
    resource = initial_resource
    history = []

    for round_id, scores in enumerate(scores_by_round):
        ranked = sorted(
            candidates,
            key=lambda name: scores[name],
            reverse=True,
        )

        keep_count = max(1, len(ranked) // factor)
        promoted = ranked[:keep_count]

        history.append({
            "round": round_id,
            "resource": resource,
            "ranked": ranked,
            "promoted": promoted,
        })

        candidates = promoted
        resource *= factor

        if len(candidates) <= 1:
            break

    return history


scores_by_round = [
    {
        "config_A": 0.71,
        "config_B": 0.76,
        "config_C": 0.68,
        "config_D": 0.74,
        "config_E": 0.72,
        "config_F": 0.69,
        "config_G": 0.77,
        "config_H": 0.73,
        "config_I": 0.70,
    },
    {
        "config_B": 0.79,
        "config_D": 0.78,
        "config_G": 0.80,
    },
]

history = successive_halving_demo(
    scores_by_round,
    initial_resource=1,
    factor=3,
)

for item in history:
    print(item)
~~~

Đây là minh họa cơ chế, không phải implementation tổng quát. Dữ liệu giả lập cần bảo đảm các cấu hình được giữ ở vòng trước đều có score trong vòng tiếp theo. Trong thực tế, metric được tính từ việc fit và đánh giá mô hình tại resource tương ứng.

## 16. Khi nào không nên dùng Successive Halving?

### 16.1. Metric sớm không dự báo metric cuối

Nếu một cấu hình có learning curve chậm nhưng đạt kết quả tốt về sau, successive halving có thể loại nhầm. Hãy kiểm tra thứ hạng theo resource trước khi áp dụng.

### 16.2. Resource không thể tăng độc lập

Một số thuật toán không hỗ trợ huấn luyện với resource nhỏ rồi tăng dần một cách có ý nghĩa. Ví dụ:
- Mô hình cần toàn bộ dữ liệu để tạo cấu trúc.
- Một bước huấn luyện có chi phí khởi tạo lớn không giảm theo resource.
- Resource thay đổi làm thay đổi bản chất bài toán thay vì chỉ tăng mức huấn luyện.

Có thể chọn resource khác hoặc dùng search strategy phù hợp hơn.

### 16.3. Dataset quá nhỏ

Nếu dataset nhỏ, metric validation có thể rất nhiễu. Việc loại cấu hình dựa trên một fold nhỏ có thể không đáng tin. Có thể dùng CV nhiều fold hơn, repeated CV hoặc search truyền thống với ít cấu hình.

### 16.4. Chi phí mỗi cấu hình không đồng nhất

Nếu một số cấu hình chạy nhanh hơn nhiều, resource count giống nhau không có nghĩa chi phí wall-clock giống nhau. Nên đo thời gian thực và giới hạn tài nguyên.

### 16.5. Mục tiêu cần so sánh đầy đủ mọi cấu hình

Trong một số bài toán nghiên cứu, cần đo toàn bộ learning curve hoặc so sánh từng cấu hình đến cùng mức resource. Successive halving không phù hợp nếu việc loại ứng viên làm mất dữ liệu cần thiết cho phân tích.

## 17. Quy trình thiết kế một lần tìm kiếm

1. **Xác định metric:** chọn metric validation gần mục tiêu nghiệp vụ.
2. **Xác định không gian search:** chọn hyperparameter và miền giá trị hợp lý.
3. **Chọn baseline:** huấn luyện một cấu hình mặc định để biết mức hiệu năng ban đầu.
4. **Chọn resource:** epochs, trees, samples hoặc iterations.
5. **Chọn min/max resource:** bảo đảm vòng đầu có tín hiệu và vòng cuối đủ ngân sách.
6. **Chọn factor:** cân bằng số vòng và nguy cơ prune nhầm.
7. **Chọn CV splitter:** stratified, group hoặc temporal theo mục tiêu triển khai.
8. **Đặt pipeline:** preprocessing và feature selection bên trong từng fold.
9. **Cố định seed:** giúp so sánh có thể tái lập, đồng thời lặp seed nếu metric nhiễu.
10. **Chạy search:** ghi lại candidate, resource, metric, thời gian và lỗi.
11. **Kiểm tra lịch sử rung:** xem cấu hình tốt cuối có bị loại sớm không.
12. **Xác nhận ứng viên tốt:** đánh giá lại một số cấu hình top với ngân sách đầy đủ.
13. **Chọn cấu hình:** cân nhắc score, variance, latency, memory và complexity.
14. **Fit lại:** huấn luyện trên toàn bộ training data theo protocol đã định.
15. **Đánh giá test:** chỉ dùng sau khi mọi quyết định tuning đã cố định.
16. **Lưu kết quả:** search space, factor, resource schedule, folds, seeds, thư viện và model version.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Min resource quá thấp | Metric chưa ổn định, loại nhầm cấu hình tốt | Tăng min resource và kiểm tra rank stability |
| Factor quá lớn | Loại quá nhiều ứng viên trong một vòng | Giảm factor hoặc giữ nhiều cấu hình hơn |
| Max resource quá thấp | Cấu hình chưa đủ thời gian học | Tăng ngân sách cuối và xem learning curve |
| Chọn resource không phù hợp | Resource tăng nhưng chất lượng không phản ánh tiến bộ | Chọn resource gắn với quá trình học |
| So sánh cấu hình bằng split khác nhau | Khác biệt do dữ liệu thay vì hyperparameter | Dùng cùng CV folds |
| Dùng random split cho group/time data | Leakage và metric lạc quan | Group/time-aware split |
| Preprocessing trước CV | Validation fold ảnh hưởng train fold | Đặt preprocessing trong Pipeline |
| Dùng test để promote candidate | Test trở thành dữ liệu tuning | Chỉ dùng validation/CV trong search |
| Chỉ xem best score | Bỏ qua variance và chi phí | Xem std, thời gian, memory và metric theo rung |
| Không lưu resource từng vòng | Không hiểu lý do candidate bị loại | Lưu iteration, resource và score |
| Bỏ qua seed | Kết quả không ổn định | Lặp seed và báo độ phân tán |
| Cho rằng trial được tiếp tục từ checkpoint cũ | Hiểu sai chi phí và trạng thái model | Kiểm tra clone/refit/warm-start semantics |
| Kết hợp nhiều cơ chế dừng không kiểm soát | Cấu hình bị dừng quá sớm | Định nghĩa rõ scheduler và early-stopping rules |
| Tối ưu score mà bỏ qua latency | Mô hình tốt nhưng khó phục vụ | Đo inference cost và guardrails |

## 19. Checklist trước khi chạy Successive Halving

- [ ] Search space có miền giá trị hợp lý.
- [ ] Có baseline để đối chiếu.
- [ ] Resource phản ánh mức huấn luyện hoặc chi phí thực.
- [ ] Min resource đủ để metric có tín hiệu.
- [ ] Max resource đủ để mô hình đạt mức chất lượng cần thiết.
- [ ] Factor phù hợp với độ nhiễu và số ứng viên.
- [ ] Có đánh giá rank stability hoặc lý do hợp lý cho resource schedule.
- [ ] Cross-validation splitter khớp với dữ liệu và mục tiêu triển khai.
- [ ] Mọi cấu hình dùng cùng folds.
- [ ] Preprocessing, feature selection và resampling nằm trong training fold.
- [ ] Test không tham gia xếp hạng hoặc dừng candidate.
- [ ] Có ghi nhận candidate, iteration, resource, score và thời gian.
- [ ] Có xem variance và các cấu hình gần ngưỡng prune.
- [ ] Có bước xác nhận ứng viên tốt ở ngân sách đầy đủ.
- [ ] Có đánh giá latency, memory và độ phức tạp.
- [ ] Ghi lại phiên bản thư viện và random seeds.

## 20. Bài tập tự luyện

### Bài 1 — Tính số ứng viên và resource

Một search có 81 cấu hình, factor η=3, resource ban đầu 2 và tối đa 54.

1. Tính số ứng viên ở từng vòng.
2. Tính resource ở từng vòng.
3. Có bao nhiêu vòng được chạy trước khi đạt max resource, và còn bao nhiêu ứng viên?
4. Tính tổng resource-units nếu chi phí tỷ lệ tuyến tính với số ứng viên nhân resource.

### Bài 2 — So sánh ngân sách

Có 27 cấu hình, factor 3, resource 9→27→81→243.

1. Tính chi phí từng vòng.
2. Tính tổng resource-units.
3. Nếu huấn luyện tất cả 27 cấu hình ở 243 resource, chi phí là bao nhiêu?
4. Tỷ lệ ngân sách successive halving so với full search là bao nhiêu?

### Bài 3 — Chọn factor

Một nhóm có 64 cấu hình. Metric validation ở resource nhỏ khá nhiễu và learning curve của một số mô hình chậm.

1. Factor 2 hay 4 thận trọng hơn?
2. Đổi lại, factor nhỏ có chi phí nào?
3. Nêu hai cách giảm nguy cơ loại nhầm.
4. Cần kiểm tra chỉ số thứ hạng nào?

### Bài 4 — Chọn resource

Một nhóm thử logistic regression, random forest và gradient boosting trong cùng một search.

1. Vì sao một resource chung có thể khó phù hợp cho cả ba?
2. Nếu dùng number of estimators, mô hình nào phù hợp?
3. Nếu dùng epochs, cần bảo đảm điều gì?
4. Có thể chia thành các search riêng theo estimator family không?

### Bài 5 — Leakage trong cross-validation

Một nhóm chuẩn hóa toàn bộ dataset trước khi chạy HalvingRandomSearchCV với 5-fold CV.

1. Vì sao vẫn có leakage dù search chỉ dùng X_train?
2. Nên đặt scaler ở đâu?
3. Nếu dữ liệu có customer_id lặp lại, nên thay splitter nào?
4. Nếu dự báo tương lai, cần thay đổi protocol ra sao?

### Bài 6 — Đọc kết quả search

Một cấu hình A có score 0,82 ở resource 9 nhưng bị loại. Cấu hình B có score 0,84 ở resource 9 và đạt 0,85 ở resource 243. Sau đó nhóm chạy full budget riêng cho A và thấy score 0,89.

1. Điều này cho biết điều gì về thứ hạng sớm?
2. Successive halving đã mắc rủi ro nào?
3. Có thể điều chỉnh min resource hoặc factor thế nào?
4. Vì sao cần xem learning curve trước khi chọn lịch resource?

### Bài 7 — Kết hợp early stopping

Một neural network được huấn luyện bằng successive halving, mỗi trial cũng dùng early stopping patience=3.

1. Hai cơ chế dừng hoạt động ở cấp nào?
2. Có thể xảy ra việc trial dừng trước khi scheduler đánh giá rung không?
3. Cần định nghĩa metric report và checkpoint thế nào?
4. Làm sao bảo đảm validation không bị dùng sai giữa các trial?

---

## 21. Đáp án tự đối chiếu

**Bài 1.**

Với 81 cấu hình, factor 3, resource 2 và tối đa 54:

- Vòng 0: 81 cấu hình, resource 2.
- Vòng 1: 27 cấu hình, resource 6.
- Vòng 2: 9 cấu hình, resource 18.
- Vòng 3: 3 cấu hình, resource 54.
- Có 4 vòng; còn 3 cấu hình ở vòng cuối vì resource đã đạt max, nên lịch này dừng trước khi còn đúng một ứng viên.
- Tổng resource-units = 81×2 + 27×6 + 9×18 + 3×54 = 162+162+162+162 = **648**.

**Bài 2.**

- Mỗi vòng tốn 27×9 = **243** resource-units.
- Tổng bốn vòng = **972**.
- Full search = 27×243 = **6.561** resource-units.
- Tỷ lệ = 972/6.561 ≈ **14,8%**.

**Bài 3.**

- Factor 2 thận trọng hơn vì chỉ loại một nửa ứng viên mỗi vòng; factor 4 loại mạnh hơn.
- Factor nhỏ cần nhiều vòng và nhiều overhead đánh giá hơn.
- Tăng min resource, dùng CV nhiều fold hơn, giữ top-k lớn hơn hoặc xác nhận các ứng viên gần ngưỡng.
- Có thể kiểm tra Spearman/Kendall rank correlation hoặc tỷ lệ top-k ở resource cao còn sống tại resource thấp.

**Bài 4.**

1. Logistic regression tối ưu bằng solver; random forest tăng theo số cây; gradient boosting tăng theo số boosting rounds. Một resource có thể không có cùng ý nghĩa cho các họ estimator.
2. Number of estimators phù hợp với random forest và các ensemble có số estimator tăng dần.
3. Các mô hình phải có cơ chế huấn luyện theo epoch; cùng định nghĩa epoch, số mẫu, batch size và optimizer steps phải được hiểu rõ.
4. Có. Search riêng giúp chọn resource phù hợp cho từng họ mô hình và so sánh theo ngân sách tổng đã kiểm soát.

**Bài 5.**

- Scaler đã dùng thống kê của các fold validation khi fit trước CV.
- Đặt StandardScaler trong Pipeline cùng estimator để mỗi training fold tự fit scaler.
- Dùng GroupKFold hoặc StratifiedGroupKFold khi phù hợp.
- Dùng TimeSeriesSplit/rolling-origin, giữ thứ tự thời gian và thêm gap/purge khi label horizon hoặc cửa sổ chồng lấn.

**Bài 6.**

- Thứ hạng ở resource 9 không dự báo tốt thứ hạng ở resource 243.
- Cấu hình A bị loại sớm dù hiệu năng cuối tốt hơn.
- Tăng min resource, giảm factor, giữ nhiều ứng viên hơn hoặc dùng bracket với resource ban đầu lớn.
- Learning curve cho biết tốc độ học và mức ổn định thứ hạng theo ngân sách, giúp chọn lịch ít prune nhầm hơn.

**Bài 7.**

- Early stopping hoạt động bên trong một trial; successive halving quyết định giữa các trial tại các rung resource.
- Có. Trial có thể dừng do patience trước khi đạt resource scheduler cần đánh giá.
- Cần thống nhất checkpoint tốt nhất, resource đã tiêu thụ và metric validation được báo ở mỗi rung.
- Mỗi trial dùng cùng validation protocol hoặc CV folds; preprocessing chỉ fit trong training fold và không dùng test để report/prune.

## 22. Ghi nhớ

- **Successive halving** thử nhiều cấu hình với resource nhỏ, loại cấu hình kém và tăng resource cho nhóm còn lại.
- **Factor** điều khiển tốc độ giảm số ứng viên và tăng resource.
- Tổng chi phí lý tưởng hóa có thể ước lượng bằng tổng số ứng viên nhân resource ở từng vòng.
- Resource có thể là epochs, estimators, samples, iterations hoặc thời gian; cần có ý nghĩa và so sánh được.
- Kết quả ở resource nhỏ phải có khả năng dự báo tương đối tốt hiệu năng cuối; nếu không, cấu hình tốt có thể bị loại nhầm.
- **Early stopping** dừng một lần huấn luyện; **successive halving** loại ứng viên trong một cuộc tìm kiếm.
- **Hyperband** chạy nhiều bracket với ngân sách khởi đầu khác nhau; **ASHA** thực hiện successive halving bất đồng bộ.
- Dùng cùng CV folds, splitter đúng với group/time và pipeline để tránh leakage.
- Validation/CV được dùng cho search; test phải độc lập và chỉ đánh giá sau khi cấu hình đã cố định.
- Ghi lại resource, iteration, metric, variance, thời gian, seed và phiên bản thư viện.
- Xác nhận ứng viên tốt ở ngân sách đầy đủ và cân nhắc cả latency, memory, chi phí triển khai.

Successive halving giúp dành nhiều tài nguyên hơn cho những cấu hình có tín hiệu tốt ban đầu. Hiệu quả của nó phụ thuộc vào việc chọn resource, min/max budget và factor phù hợp. Trước khi dùng để tiết kiệm thời gian, hãy kiểm tra **thứ hạng ở ngân sách nhỏ có dự báo được kết quả cuối hay không**.
