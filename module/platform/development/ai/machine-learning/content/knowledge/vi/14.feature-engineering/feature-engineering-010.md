# Đánh giá giá trị tăng thêm của nhóm đặc trưng bằng ablation

## 1. Vì sao cần đánh giá từng nhóm đặc trưng?

Một hệ thống dự đoán khách hàng có quay lại mua hàng trong 30 ngày tới. Nhóm phát triển có nhiều loại đầu vào:

- Thông tin nền: tuổi tài khoản, khu vực, loại khách hàng.
- Hành vi mua: số đơn, giá trị đơn trung bình, tổng chi tiêu.
- Thời gian: ngày trong tuần, giờ truy cập, khoảng cách từ lần mua gần nhất.
- Tương tác hỗ trợ: số ticket, số lần yêu cầu hoàn tiền.
- Kênh: website, ứng dụng, cửa hàng.

Một mô hình dùng tất cả các nhóm có thể đạt AUC 0,84. Nhưng nhóm phát triển vẫn cần trả lời: **nhóm đặc trưng thời gian có thực sự giúp ích không?** Nếu bỏ nhóm đó, chất lượng giảm hay tăng? Nếu thêm lịch sử hỗ trợ, mô hình cải thiện bao nhiêu? Nhóm mới có giúp dự đoán tốt hơn đủ để bù chi phí thu thập và vận hành không?

**Ablation study (thử nghiệm loại bỏ thành phần)** là cách đánh giá bằng cách thêm hoặc loại một thành phần khỏi hệ thống rồi so sánh kết quả trong điều kiện kiểm soát. Với feature engineering, ta thường xem mỗi nhóm đặc trưng như một thành phần:

- **Leave-one-group-out:** bắt đầu từ mô hình đầy đủ, lần lượt bỏ một nhóm.
- **Add-one-group / incremental:** bắt đầu từ baseline, lần lượt thêm một nhóm.
- **Group combination:** thử một số tổ hợp nhóm để tìm tương tác hoặc tính bổ sung.

Ablation giúp đo **giá trị dự đoán tăng thêm trong một cấu hình cụ thể**. Nó không tự chứng minh một đặc trưng có quan hệ nhân quả, cũng không bảo đảm nhóm có ích trong mọi dữ liệu hoặc mô hình.

Trong module **AI_MACHINE_LEARNING**, xây dựng đặc trưng biến dữ liệu thực tế thành đầu vào cho mô hình. Đánh giá giá trị tăng thêm của từng nhóm giúp quyết định nên giữ, cải thiện hay loại đặc trưng, đồng thời phân tích sai số và khả năng khái quát hóa một cách có hệ thống.

Sau bài học, người học có thể:

1. Xác định baseline, nhóm đặc trưng và câu hỏi mà một phép ablation cần trả lời.
2. Phân biệt đóng góp tăng thêm khi thêm nhóm với đóng góp có điều kiện khi bỏ nhóm khỏi mô hình đầy đủ.
3. Thiết kế so sánh công bằng bằng cùng mẫu, folds, metric, preprocessing và ngân sách tuning.
4. Đo chênh lệch kết quả theo từng fold thay vì chỉ so hai điểm trung bình riêng lẻ.
5. Đặt việc lựa chọn nhóm đặc trưng trong quy trình validation/nested cross-validation để tránh selection bias.
6. Phân tích tương tác, dư thừa, độ ổn định, chi phí và rủi ro vận hành trước khi quyết định giữ nhóm.

## 2. Ablation trả lời câu hỏi nào?

### 2.1. Xác định đơn vị cần thử nghiệm

Ablation có thể thực hiện ở nhiều mức:

- Một đặc trưng riêng lẻ.
- Một nhóm đặc trưng cùng ý nghĩa nghiệp vụ.
- Một bước tiền xử lý hoặc biến đổi.
- Một nguồn dữ liệu.
- Một nhánh mô hình hoặc thành phần kiến trúc.

Bài này tập trung vào **nhóm đặc trưng**. Ví dụ, nhóm thời gian có thể gồm giờ truy cập, thứ trong tuần, ngày lễ và khoảng cách từ lần mua gần nhất. Nhóm hành vi mua gồm số đơn 30/90 ngày, tổng chi tiêu và giá trị đơn trung bình.

Nên nhóm các biến theo giả thuyết nghiệp vụ hoặc nguồn sinh dữ liệu. Nếu nhóm quá rộng, kết quả khó chỉ ra phần nào có ích. Nếu nhóm quá nhỏ, số lượng thử nghiệm tăng và có thể tạo selection bias khi chọn nhóm tốt nhất.

### 2.2. Viết câu hỏi trước khi chạy

Một phép ablation tốt bắt đầu bằng câu hỏi cụ thể:

- Thêm lịch sử giao dịch 30 ngày có cải thiện khả năng dự đoán không?
- Các đặc trưng thời gian có bổ sung thông tin ngoài tổng số đơn hàng không?
- Nhóm ticket hỗ trợ có giúp phát hiện khách hàng sắp rời bỏ không?
- Có thể bỏ dữ liệu kênh để giảm độ trễ mà không làm giảm chất lượng đáng kể không?

Câu hỏi nên nêu:

1. **Đối tượng:** mô hình và tập dữ liệu nào?
2. **Thành phần:** nhóm đặc trưng nào được thêm hoặc bỏ?
3. **Điều kiện:** các thành phần khác được giữ như thế nào?
4. **Metric:** dùng chỉ số nào để kết luận?
5. **Mức thay đổi có ý nghĩa:** chênh lệch bao nhiêu mới đáng để triển khai?

Không nên bắt đầu bằng việc thử mọi tổ hợp ngẫu nhiên rồi chỉ báo tổ hợp có điểm cao nhất.

### 2.3. Định nghĩa baseline

**Baseline** là cấu hình tham chiếu để đo mức tăng hoặc giảm. Một baseline hữu ích phải:

- Dùng những đặc trưng cốt lõi có sẵn và hợp lệ tại thời điểm dự đoán.
- Có quy trình tiền xử lý và mô hình xác định rõ.
- Có thể tái lập.
- Không chứa nhóm đang được kiểm tra nếu mục tiêu là đo giá trị khi thêm nhóm đó.

Ví dụ:

| Nhóm | Nội dung | Vai trò trong thử nghiệm |
| --- | --- | --- |
| CORE | Tuổi tài khoản, số đơn lịch sử, giá trị đơn trung bình | Baseline |
| CALENDAR | Giờ, thứ, cuối tuần, ngày lễ | Nhóm thời gian |
| RECENCY | Ngày từ lần mua gần nhất, ngày từ lần đăng nhập gần nhất | Nhóm độ mới |
| SUPPORT | Ticket hỗ trợ và yêu cầu hoàn tiền trong quá khứ | Nhóm hỗ trợ |
| CHANNEL | Kênh đăng ký và kênh mua | Nhóm kênh |

Một nhóm có thể chứa nhiều đặc trưng liên quan. Hãy ghi rõ danh sách cột và quy tắc tạo chúng để người khác có thể tái lập.

## 3. Hai cách đo đóng góp của nhóm

### 3.1. Add-one-group: thêm nhóm vào baseline

Bắt đầu với CORE, sau đó thêm từng nhóm:

- CORE
- CORE + CALENDAR
- CORE + RECENCY
- CORE + SUPPORT
- CORE + CHANNEL

Nếu metric càng cao càng tốt, đóng góp tăng thêm của nhóm G trong cấu hình B có thể viết:

**Δ_add(G | B) = Score(B + G) − Score(B)**.

Ví dụ:

| Cấu hình | AUC |
| --- | ---: |
| CORE | 0,800 |
| CORE + CALENDAR | 0,817 |
| CORE + RECENCY | 0,826 |
| CORE + SUPPORT | 0,808 |

Khi thêm CALENDAR vào CORE:

**Δ_add(CALENDAR | CORE) = 0,817 − 0,800 = +0,017**.

Có thể diễn giải: trong thử nghiệm này, nhóm CALENDAR cải thiện AUC trung bình 0,017 so với baseline CORE.

Nếu metric là lỗi cần giảm, như RMSE, có thể định nghĩa mức cải thiện theo chiều thuận:

**Δ_improvement = Error(B) − Error(B + G)**.

Khi đó số dương vẫn có nghĩa là tốt hơn. Luôn ghi rõ quy ước dấu để tránh đọc ngược.

### 3.2. Leave-one-group-out: bỏ nhóm khỏi mô hình đầy đủ

Bắt đầu từ mô hình có tất cả nhóm, lần lượt loại một nhóm:

- FULL
- FULL − CALENDAR
- FULL − RECENCY
- FULL − SUPPORT
- FULL − CHANNEL

Với metric càng cao càng tốt:

**Δ_remove(G) = Score(FULL) − Score(FULL − G)**.

Ví dụ:

| Cấu hình | AUC |
| --- | ---: |
| FULL | 0,842 |
| FULL − CALENDAR | 0,831 |
| FULL − RECENCY | 0,819 |
| FULL − SUPPORT | 0,840 |
| FULL − CHANNEL | 0,837 |

Khi bỏ CALENDAR, AUC giảm 0,011:

**Δ_remove(CALENDAR) = 0,842 − 0,831 = +0,011**.

Điều này cho thấy CALENDAR đóng góp 0,011 AUC **trong bối cảnh các nhóm còn lại đã có mặt**.

Nếu bỏ nhóm mà metric tăng, đóng góp theo cấu hình hiện tại là âm. Nhóm đó có thể thêm nhiễu, làm tăng overfit, gây lỗi dữ liệu hoặc không phù hợp với mô hình.

### 3.3. Hai cách đo không trả lời cùng một câu hỏi

Add-one-group đo giá trị khi thêm G vào baseline B. Leave-one-group-out đo mức mất mát khi bỏ G khỏi FULL.

Một nhóm có thể:

- Cải thiện baseline rõ rệt nhưng ít tác động khi thêm vào mô hình đã có nhiều nhóm tương tự.
- Không cải thiện baseline một mình nhưng hữu ích khi kết hợp với một nhóm khác.
- Có vẻ quan trọng khi bỏ khỏi FULL nhưng không có ích khi thêm vào một baseline nghèo thông tin.

Vì vậy, không được coi Δ_add và Δ_remove là cùng một đại lượng. Đóng góp của nhóm phụ thuộc những nhóm đã có trong cấu hình.

## 4. Thiết kế nhóm đặc trưng có ý nghĩa

### 4.1. Nhóm theo nguồn và giả thuyết

Ví dụ bài toán dự đoán khách hàng quay lại:

| Nhóm | Ví dụ đặc trưng | Giả thuyết |
| --- | --- | --- |
| CORE | Account age, số đơn trước cutoff | Mức độ gắn bó và lịch sử cơ bản |
| RECENCY | Days since last purchase/login | Hoạt động gần đây phản ánh ý định quay lại |
| FREQUENCY | Orders 7d/30d/90d, active days | Nhịp hoạt động gần đây có tín hiệu |
| MONETARY | Spend 30d, average order value | Giá trị giao dịch phản ánh hành vi mua |
| CALENDAR | Hour/weekday/holiday encoding | Hành vi thay đổi theo lịch |
| SUPPORT | Ticket count, refund count | Vấn đề hỗ trợ có thể liên quan đến rời bỏ |
| CHANNEL | Signup channel, purchase channel | Kênh có thể đại diện cho hành vi khác nhau |

Không cần dùng đúng các nhóm này cho mọi bài toán. Nhóm phải bám vào dữ liệu và quyết định nghiệp vụ thực tế.

### 4.2. Tránh nhóm chồng lấn không có chủ đích

Một đặc trưng không nên xuất hiện trong nhiều nhóm độc lập nếu chưa có lý do. Ví dụ **orders_30d** vừa được xếp vào FREQUENCY vừa được tính trong CORE sẽ khiến kết quả ablation khó diễn giải.

Nếu một biến thực sự thuộc nhiều khái niệm, có thể:

- Chọn một nhóm sở hữu chính.
- Định nghĩa nhóm chồng lấn và nói rõ khi bỏ nhóm sẽ giữ biến ở nhóm nào.
- Thực hiện ablation theo nguồn dữ liệu hoặc họ đặc trưng thay vì cố ép thành các nhóm rời nhau.

Danh sách cột của từng cấu hình cần được kiểm tra để bảo đảm không trùng hoặc vô tình bỏ sót.

### 4.3. Phân biệt đặc trưng gốc và đặc trưng được tạo

Một nhóm có thể gồm nhiều phép biến đổi từ cùng một nguồn:

- event_time tạo hour_sin/hour_cos.
- Lịch sử giao dịch tạo recency và rolling count.
- Nội dung ticket tạo embedding hoặc thống kê từ khóa.

Nếu chỉ bỏ một cột đầu ra mà giữ các biến dẫn xuất từ cùng nguồn, thử nghiệm không đo được toàn bộ giá trị của nguồn đó. Ngược lại, nếu muốn đánh giá một phép biến đổi cụ thể, cần giữ các feature khác độc lập và loại đúng những cột thuộc phép biến đổi đang thử.

### 4.4. Kiểm tra điều kiện sẵn có

Một nhóm có thể đạt điểm cao do chứa thông tin chỉ có sau thời điểm dự đoán. Trước khi đánh giá, kiểm tra:

- Timestamp sự kiện và thời điểm dữ liệu sẵn sàng.
- Các cột được cập nhật sau khi kết quả đã xảy ra.
- Nhãn hoặc trạng thái xử lý có liên quan trực tiếp tới target.
- Aggregate có vô tình dùng toàn bộ lịch sử thay vì chỉ phần trước cutoff không?

Ablation không tự phát hiện leakage. Nếu một nhóm chứa dữ liệu tương lai, điểm tăng của nhóm không phải giá trị có thể triển khai.

## 5. Giữ phép so sánh công bằng

### 5.1. Cùng dữ liệu và cùng mẫu đánh giá

Khi so sánh hai cấu hình, nên giữ:

- Cùng tập quan sát và cùng định nghĩa target.
- Cùng train/validation/test hoặc cùng fold assignments.
- Cùng quy tắc loại mẫu thiếu nhãn.
- Cùng metric và cách tính.
- Cùng thời điểm cutoff và horizon dự đoán.

Nếu cấu hình có thêm nhóm làm mất nhiều mẫu do missing, việc so sánh trên các tập mẫu khác nhau có thể đánh đồng lợi ích feature với thay đổi thành phần dữ liệu. Cần chọn một tập so sánh chung hoặc báo rõ kết quả trên hai phạm vi mẫu và lý do.

### 5.2. Cùng mô hình và ngân sách tuning

Có hai câu hỏi khác nhau:

**Thí nghiệm A — Giữ nguyên siêu tham số**

- Dùng cùng thuật toán và tham số.
- Chỉ thay nhóm đặc trưng.
- Đo tác động của nhóm trong một cấu hình mô hình cố định.

Cách này dễ diễn giải hơn, nhưng một cấu hình có thể cần mức regularization khác khi số feature thay đổi.

**Thí nghiệm B — Tuning riêng cho từng cấu hình**

- Mỗi tập nhóm được phép chọn siêu tham số tốt nhất.
- Dùng cùng search space, splitter và ngân sách tuning.
- Mọi lựa chọn phải diễn ra trong inner CV.

Cách này trả lời nhóm feature giúp pipeline đạt hiệu năng tốt nhất tới đâu sau khi điều chỉnh mô hình. Nó tốn tính toán hơn và so sánh nhiều cấu hình làm tăng nguy cơ selection bias nếu điểm CV được dùng để chọn winner rồi báo như đánh giá độc lập.

Nên xác định trước câu hỏi nào quan trọng. Có thể báo cả hai: kết quả với tham số cố định để hiểu tác động có điều kiện và kết quả tuning riêng để hiểu hiệu năng tối đa có thể đạt.

### 5.3. Mọi preprocessing phải fit trong fold

Imputation, scaling, encoding, feature selection và sampling phải được fit chỉ trên phần train của fold. Dùng Pipeline/ColumnTransformer để mỗi fold học tham số tiền xử lý độc lập.

Không được:

1. Fit scaler trên toàn bộ dữ liệu.
2. Chọn feature theo toàn bộ nhãn.
3. Tạo target encoding từ cả train và validation.
4. Resample trước khi chia fold.
5. Rồi mới chạy cross-validation cho estimator cuối.

Ablation chỉ có ý nghĩa nếu mỗi cấu hình được đánh giá bằng một quy trình không rò rỉ thông tin.

## 6. Đo chênh lệch theo từng fold

### 6.1. So sánh cặp trên cùng fold

Giả sử có K folds. Với mỗi fold i, tính:

**dᵢ = Score_full,i − Score_ablated,i**.

Sau đó báo:

**mean_delta = (1/K) Σᵢ dᵢ**.

Ví dụ:

| Fold | FULL AUC | FULL − CALENDAR AUC | Chênh lệch |
| --- | ---: | ---: | ---: |
| 1 | 0,84 | 0,83 | +0,01 |
| 2 | 0,82 | 0,81 | +0,01 |
| 3 | 0,85 | 0,84 | +0,01 |
| 4 | 0,83 | 0,82 | +0,01 |
| 5 | 0,84 | 0,83 | +0,01 |

Mean delta là **+0,01 AUC**. Vì hai cấu hình được đánh giá trên cùng fold, so sánh theo cặp loại bớt một phần biến động do fold dễ/khó khác nhau.

Nếu dùng RMSE, định nghĩa:

**dᵢ = RMSE_ablated,i − RMSE_full,i**.

Số dương có nghĩa FULL có RMSE thấp hơn, tức tốt hơn.

### 6.2. Không chỉ báo trung bình

Nên báo:

- Metric của từng fold cho cả hai cấu hình.
- Chênh lệch theo từng fold.
- Mean và median chênh lệch.
- Độ phân tán của chênh lệch.
- Số fold mà nhóm cải thiện, không thay đổi hoặc làm giảm metric.
- Thời gian và số mẫu thực sự được dùng.

Nếu một nhóm tăng điểm rất mạnh ở một fold nhưng giảm ở các fold còn lại, trung bình có thể che giấu sự thiếu ổn định.

### 6.3. Đừng diễn giải độ lệch chuẩn giữa folds như khoảng tin cậy đơn giản

Các folds trong K-fold CV có tập train chồng lấn, nên điểm fold không hoàn toàn độc lập. Không nên tự động lấy standard deviation chia căn bậc hai K rồi gọi đó là khoảng tin cậy chính xác cho hiệu năng tổng quát.

Nếu cần đánh giá bất định:

- Dùng repeated CV với các lần chia phù hợp.
- Bootstrap theo đơn vị độc lập, ví dụ khách hàng thay vì từng giao dịch.
- Với dữ liệu thời gian, đánh giá trên nhiều giai đoạn hoặc rolling-origin splits.
- Nếu cần kiểm định thống kê, chọn phương pháp phù hợp với thiết kế và nêu giả định.

Điểm chính là báo độ biến động và giới hạn của phép ước lượng, không khẳng định “có ý nghĩa thống kê” chỉ từ một chênh lệch nhỏ.

## 7. Nested CV khi lựa chọn nhóm đặc trưng

### 7.1. Khi nào cần nested CV?

Nếu chỉ đánh giá một vài giả thuyết đã định trước, CV trên cùng folds có thể dùng để mô tả các so sánh. Nhưng nếu thử nhiều tổ hợp nhóm, rồi chọn cấu hình có điểm CV cao nhất và báo điểm đó như hiệu năng cuối, ta đã tối ưu theo dữ liệu validation.

Ví dụ thử 30 tổ hợp nhóm và chọn tổ hợp tốt nhất. Ngay cả khi từng pipeline không leakage, điểm cao nhất có thể cao hơn hiệu năng thực tế do may mắn trong chia mẫu. Đây là **selection bias** ở cấp lựa chọn cấu hình.

Dùng nested CV khi muốn đánh giá cả quy trình lựa chọn nhóm:

- **Inner CV:** so sánh các cấu hình nhóm và siêu tham số, chọn cấu hình tốt nhất.
- **Outer CV:** đánh giá cấu hình đã chọn trên outer-test chưa tham gia lựa chọn.

### 7.2. Sơ đồ

~~~text
Toàn bộ dữ liệu
      |
      v
+------------- Outer CV ----------------+
|                                       |
| Outer train                Outer test |
|      |                         ^      |
|      v                         |      |
| +--------- Inner CV --------+  |      |
| | Thử CORE                  |  |      |
| | Thử CORE + CALENDAR       |  |      |
| | Thử CORE + RECENCY        |  |      |
| | Thử các tổ hợp đã định    |  |      |
| | Chọn cấu hình tốt nhất    |  |      |
| +-------------+-------------+  |      |
|               |                |      |
|               v                |      |
| Refit cấu hình trên outer train      |
|               |                |      |
|               +---- Predict ---+      |
|                                       |
+---------------------------------------+
      |
      v
Tổng hợp metric trên outer-test folds
~~~

Outer-test chỉ được dùng để đánh giá. Không quay lại chọn nhóm dựa trên điểm outer-test rồi báo chính các điểm đó là đánh giá độc lập cho cấu hình mới.

### 7.3. Nếu nhóm được chọn bằng kiến thức nghiệp vụ

Nếu nhóm được xác định trước dựa trên yêu cầu nghiệp vụ, không dùng kết quả validation để lựa chọn, có thể đánh giá các cấu hình đã định bằng CV. Nhưng nếu sau khi xem điểm số mà thay đổi nhóm, số lượng feature hoặc cách tạo feature, quyết định mới là một phần của quá trình phát triển và cần được đánh giá trên dữ liệu chưa dùng cho quyết định đó.

## 8. Tương tác và tính dư thừa giữa các nhóm

### 8.1. Nhóm có thể hữu ích khi đi cùng nhau

Giả sử CALENDAR riêng lẻ không cải thiện CORE. Nhưng CALENDAR kết hợp với CHANNEL lại hữu ích vì hành vi theo giờ khác nhau giữa website và cửa hàng.

Khi đó:

- CORE + CALENDAR có thể gần bằng CORE.
- CORE + CHANNEL có thể tăng nhẹ.
- CORE + CHANNEL + CALENDAR có thể tăng rõ.

Điều này thể hiện **interaction/synergy**. Một nhóm không có giá trị khi đứng riêng vẫn có thể có ích khi kết hợp với nhóm khác.

Có thể thử một số tổ hợp có giả thuyết rõ, chẳng hạn CALENDAR × CHANNEL hoặc RECENCY × FREQUENCY. Không cần thử toàn bộ 2^G tổ hợp khi số nhóm G lớn; số thử nghiệm sẽ tăng theo hàm mũ.

### 8.2. Nhóm dư thừa

Nếu RECENCY và FREQUENCY mang thông tin gần giống nhau, bỏ RECENCY khỏi FULL có thể làm điểm gần như không đổi. Điều đó không chứng minh RECENCY vô dụng; FREQUENCY có thể đã thay thế phần lớn thông tin của nó.

Để kiểm tra:

- Thử từng nhóm trên baseline.
- Thử tổ hợp hai nhóm.
- Kiểm tra tương quan và trùng lặp ngữ nghĩa.
- So sánh khi giữ nhóm A và bỏ nhóm B, rồi ngược lại.
- Xem chi phí thu thập và độ ổn định.

### 8.3. Ablation không phải phép đo nhân quả

Nếu bỏ nhóm SUPPORT làm AUC giảm, điều đó chỉ cho thấy nhóm hỗ trợ có ích cho dự đoán trong dữ liệu và pipeline được thử. Không thể kết luận việc tạo thêm ticket hỗ trợ làm khách hàng rời bỏ.

Đặc trưng có thể là:

- Biến đại diện cho một yếu tố khác.
- Hậu quả của một sự kiện đã xảy ra.
- Proxy cho một nhóm khách hàng.
- Dấu hiệu tương quan nhưng không phải nguyên nhân.

Muốn kết luận nhân quả cần thiết kế nghiên cứu và giả định riêng. Ablation là công cụ đánh giá giá trị dự đoán có điều kiện.

## 9. Python: so sánh nhóm đặc trưng trên cùng folds

Ví dụ dưới đây dùng bài toán phân loại nhị phân, pandas DataFrame và Logistic Regression. Các cột được chia thành nhóm nghiệp vụ. Ta so sánh baseline, baseline cộng từng nhóm và FULL với từng nhóm bị loại.

Giả định:

- X là DataFrame chỉ chứa đặc trưng hợp lệ tại thời điểm dự đoán.
- y là nhãn nhị phân.
- Các cột numeric và categorical đã được liệt kê đúng.
- Không có nhóm feature nào dùng thông tin tương lai.
- Mô hình và siêu tham số được giữ cố định để minh họa tác động của nhóm trong một cấu hình cụ thể.

~~~python
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


# Nhóm đặc trưng theo giả thuyết nghiệp vụ.
FEATURE_GROUPS = {
    "core": [
        "account_age_days",
        "orders_90d",
        "avg_order_value",
    ],
    "calendar": [
        "hour_sin",
        "hour_cos",
        "weekday_sin",
        "weekday_cos",
    ],
    "recency": [
        "days_since_last_order",
        "days_since_last_login",
    ],
    "support": [
        "tickets_30d",
        "refund_requests_90d",
    ],
    "channel": [
        "signup_channel",
    ],
}

NUMERIC_COLUMNS = {
    "account_age_days",
    "orders_90d",
    "avg_order_value",
    "hour_sin",
    "hour_cos",
    "weekday_sin",
    "weekday_cos",
    "days_since_last_order",
    "days_since_last_login",
    "tickets_30d",
    "refund_requests_90d",
}

CATEGORICAL_COLUMNS = {
    "signup_channel",
}


def build_pipeline(group_names):
    # Giữ thứ tự cột và tránh đưa một cột vào hai nhóm hai lần.
    selected = list(dict.fromkeys(
        column
        for group_name in group_names
        for column in FEATURE_GROUPS[group_name]
    ))

    numeric = [
        column for column in selected
        if column in NUMERIC_COLUMNS
    ]
    categorical = [
        column for column in selected
        if column in CATEGORICAL_COLUMNS
    ]

    unknown = set(selected) - NUMERIC_COLUMNS - CATEGORICAL_COLUMNS
    if unknown:
        raise ValueError(f"Chưa khai báo kiểu cột: {sorted(unknown)}")

    transformers = []

    if numeric:
        numeric_pipeline = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        transformers.append(
            ("numeric", numeric_pipeline, numeric)
        )

    if categorical:
        categorical_pipeline = Pipeline(
            steps=[
                (
                    "imputer",
                    SimpleImputer(strategy="most_frequent"),
                ),
                (
                    "encoder",
                    OneHotEncoder(handle_unknown="ignore"),
                ),
            ]
        )
        transformers.append(
            ("categorical", categorical_pipeline, categorical)
        )

    preprocessing = ColumnTransformer(
        transformers=transformers,
        remainder="drop",
    )

    return Pipeline(
        steps=[
            ("preprocess", preprocessing),
            (
                "model",
                LogisticRegression(
                    C=1.0,
                    max_iter=2000,
                ),
            ),
        ]
    )


# Các cấu hình được xác định trước.
configurations = {
    "baseline": ["core"],
    "baseline_plus_calendar": ["core", "calendar"],
    "baseline_plus_recency": ["core", "recency"],
    "baseline_plus_support": ["core", "support"],
    "full": [
        "core",
        "calendar",
        "recency",
        "support",
        "channel",
    ],
    "full_without_calendar": [
        "core",
        "recency",
        "support",
        "channel",
    ],
    "full_without_recency": [
        "core",
        "calendar",
        "support",
        "channel",
    ],
    "full_without_support": [
        "core",
        "calendar",
        "recency",
        "channel",
    ],
}

# Dùng cùng fold assignments cho mọi cấu hình.
cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

scores_by_config = {}

for config_name, group_names in configurations.items():
    selected_columns = list(dict.fromkeys(
        column
        for group_name in group_names
        for column in FEATURE_GROUPS[group_name]
    ))

    estimator = build_pipeline(group_names)

    result = cross_validate(
        estimator=estimator,
        X=X[selected_columns],
        y=y,
        cv=cv,
        scoring="roc_auc",
        return_train_score=False,
        n_jobs=-1,
    )

    scores_by_config[config_name] = result["test_score"]

    print(
        config_name,
        "fold AUC =", np.round(result["test_score"], 4),
        "mean =", round(result["test_score"].mean(), 4),
    )


# So sánh cặp: FULL so với FULL bỏ từng nhóm.
full_scores = scores_by_config["full"]

for group_name in ["calendar", "recency", "support"]:
    ablated_name = f"full_without_{group_name}"
    delta = full_scores - scores_by_config[ablated_name]

    print(
        f"Remove {group_name}:",
        "paired delta =", np.round(delta, 4),
        "mean delta =", round(delta.mean(), 4),
    )


# Đóng góp khi thêm từng nhóm vào baseline.
baseline_scores = scores_by_config["baseline"]

for group_name in ["calendar", "recency", "support"]:
    added_name = f"baseline_plus_{group_name}"
    delta = scores_by_config[added_name] - baseline_scores

    print(
        f"Add {group_name} to baseline:",
        "paired delta =", np.round(delta, 4),
        "mean delta =", round(delta.mean(), 4),
    )
~~~

### 9.1. Cách đọc kết quả

- Các cấu hình dùng cùng StratifiedKFold và seed, nên fold thứ i được so sánh với fold thứ i của cấu hình khác.
- Imputer, scaler, encoder và Logistic Regression nằm trong Pipeline; mỗi fold fit các bước này trên phần train.
- **FULL − FULL_WITHOUT_CALENDAR** cho biết mức thay đổi khi bỏ nhóm CALENDAR khỏi cấu hình đầy đủ.
- **BASELINE_PLUS_CALENDAR − BASELINE** cho biết mức tăng khi thêm CALENDAR vào baseline CORE.
- Hai kết quả có thể khác nhau vì bối cảnh feature còn lại khác nhau.

Đoạn mã giữ cố định C=1.0 để minh họa phép so sánh có điều kiện. Nếu muốn mỗi cấu hình được tuning riêng, hãy đặt GridSearchCV trong inner CV và dùng outer CV để đánh giá. Không chọn cấu hình có điểm CV cao nhất rồi xem điểm đó là ước lượng độc lập cuối cùng.

### 9.2. Những điều cần sửa cho dữ liệu thật

- Thay tên cột bằng schema thực tế và bảo đảm mỗi cột chỉ thuộc nhóm phù hợp.
- Với dữ liệu nhóm, dùng GroupKFold/StratifiedGroupKFold và truyền groups đúng cách.
- Với dự báo tương lai, dùng splitter thời gian; không dùng StratifiedKFold ngẫu nhiên.
- Nếu lớp dương hiếm, xem xét PR-AUC/average precision hoặc metric theo chi phí nghiệp vụ.
- Nếu có resampling, đặt sampler trong pipeline tương thích để chỉ resample phần train.
- Nếu feature generation cần lịch sử, tạo snapshot theo cutoff trước khi đưa vào mô hình.

## 10. Nested CV khi chọn giữa nhiều cấu hình nhóm

Khi cần lựa chọn cấu hình tốt nhất trong nhiều nhóm, có thể thực hiện theo nguyên tắc:

~~~text
For each outer fold:
    outer_train, outer_test = split data

    For each candidate feature configuration:
        Evaluate candidate by inner CV on outer_train
        Fit preprocessing and model separately in each inner fold

    Select candidate with best inner metric
    Refit selected pipeline on all outer_train
    Evaluate once on outer_test

Aggregate outer-test metrics
~~~

Nếu đồng thời tuning alpha, C, số lượng feature hoặc ngưỡng, các tham số đó cũng phải nằm trong inner search. Outer-test không được tham gia bất kỳ lựa chọn nào.

Một cách triển khai thực tế là tạo một hàm build_pipeline(config) như ví dụ trên, sau đó lặp outer folds, dùng cross_val_score trên outer_train cho từng cấu hình, chọn cấu hình, fit lại trên outer_train và tính metric trên outer_test. Nếu có nhiều lần tuning, cần kiểm soát ngân sách tính toán và ghi lại search space.

## 11. Phân tích kết quả: giữ hay bỏ nhóm nào?

### 11.1. Nhóm cải thiện rõ ràng

Một nhóm đáng giữ khi:

- Cải thiện metric chính một cách ổn định trên các fold hoặc giai đoạn.
- Lợi ích xuất hiện trên dữ liệu chưa thấy.
- Nhóm có dữ liệu sẵn có tại thời điểm dự đoán.
- Chi phí tạo và duy trì hợp lý.
- Không làm tăng quá nhiều độ phức tạp hoặc rủi ro vận hành.

Nếu CALENDAR làm AUC tăng 0,01 ổn định trên nhiều giai đoạn và gần như không tăng latency, nhóm này có thể đáng giữ.

### 11.2. Nhóm không cải thiện

Nếu ablation gần bằng 0:

- Nhóm có thể dư thừa vì các nhóm khác đã mang thông tin tương tự.
- Feature có thể không phù hợp với thuật toán.
- Cách tạo feature có thể sai hoặc thiếu chính xác.
- Nhóm có thể chỉ hữu ích cho một phân khúc.
- Metric tổng thể có thể che giấu lợi ích trên nhóm nhỏ.

Không nên kết luận nhóm vô dụng chỉ từ một metric trung bình. Hãy xem theo phân khúc, mục tiêu phụ và chi phí. Nếu nhóm đắt, dễ lỗi hoặc gây rủi ro, không cải thiện là lý do mạnh để cân nhắc bỏ.

### 11.3. Nhóm làm giảm hiệu năng

Nếu bỏ nhóm mà metric tốt hơn, nhóm đó có thể:

- Chứa nhiễu hoặc giá trị thiếu có hệ thống.
- Bị rò rỉ hoặc có cách tạo không nhất quán giữa train và inference.
- Khiến mô hình overfit.
- Làm tăng chiều dữ liệu không cần thiết.
- Tạo tương tác xấu với preprocessing hoặc estimator.

Cần kiểm tra nguyên nhân trước khi bỏ hẳn. Một nhóm có thể có ích khi đổi cách mã hóa, regularization hoặc mô hình.

### 11.4. Xem metric theo phân khúc

Ví dụ SUPPORT không thay đổi AUC toàn bộ nhưng cải thiện recall ở nhóm khách hàng có nhiều ticket. Nếu nhóm này có chi phí sai lầm cao, giá trị nghiệp vụ có thể lớn hơn thay đổi trung bình.

Có thể báo:

- Metric tổng thể.
- Metric theo phân khúc đã định nghĩa trước.
- Số mẫu từng phân khúc.
- Mức thay đổi và độ bất định.
- Nguy cơ nhóm nhỏ có kết quả dao động mạnh.

Không chia dữ liệu thành hàng chục phân khúc sau khi nhìn kết quả rồi chỉ báo nhóm có cải thiện; đó cũng là một dạng selection bias.

## 12. Giá trị dự đoán không phải giá trị vận hành

Một nhóm feature có thể tăng AUC nhưng cũng:

- Làm tăng thời gian truy vấn dữ liệu.
- Tăng độ trễ inference.
- Phụ thuộc nguồn dữ liệu hay lỗi.
- Có tỷ lệ missing cao.
- Chỉ cập nhật theo batch chậm.
- Đòi hỏi lưu dữ liệu nhạy cảm hoặc quyền truy cập phức tạp.
- Khó tái tạo giữa training và production.

Một quyết định giữ nhóm nên cân nhắc:

| Khía cạnh | Câu hỏi |
| --- | --- |
| Predictive gain | Metric tăng bao nhiêu và có ổn định không? |
| Availability | Dữ liệu có sẵn đúng thời điểm dự đoán không? |
| Freshness | Dữ liệu cập nhật trễ bao lâu? |
| Latency | Tính feature có làm chậm dự đoán không? |
| Reliability | Nguồn dữ liệu có thường xuyên thiếu/lỗi không? |
| Cost | Chi phí truy vấn, lưu trữ và duy trì là bao nhiêu? |
| Privacy/governance | Có được phép dùng và lưu loại dữ liệu này không? |
| Interpretability | Có thể giải thích và kiểm tra nhóm không? |

Nếu lợi ích metric rất nhỏ nhưng nhóm có chi phí cao và độ tin cậy thấp, có thể chọn mô hình không dùng nhóm đó. Ngược lại, một nhóm tăng rất ít metric tổng thể nhưng giúp giảm lỗi nghiêm trọng ở phân khúc quan trọng có thể đáng giữ.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không có baseline rõ | Không biết mức tăng so với cấu hình nào | Định nghĩa baseline trước thử nghiệm |
| Nhóm feature chồng lấn | Không biết nhóm nào thực sự bị loại | Lập danh sách cột và quy tắc sở hữu |
| So sánh trên các tập mẫu khác nhau | Chênh lệch do thay đổi mẫu, không chỉ do feature | Dùng cùng cohort hoặc báo rõ phạm vi |
| Mỗi cấu hình dùng fold khác nhau | Biến động do cách chia làm sai lệch so sánh | Dùng cùng splitter và seed/fold assignments |
| Fit preprocessing trước CV | Validation tham gia học tham số | Đặt preprocessing trong Pipeline |
| Tuning chỉ một cấu hình | Cấu hình khác bị bất lợi | Giữ tham số cố định có chủ đích hoặc tuning công bằng trong inner CV |
| Chọn winner theo CV rồi báo max score | Selection bias | Dùng nested CV hoặc external test |
| Chỉ so mean metric | Bỏ qua fold bất ổn | Báo paired deltas và phân bố theo fold |
| Dùng metric không phù hợp | Không đo đúng lỗi nghiệp vụ | Chọn metric theo mục tiêu và chi phí |
| Thử quá nhiều tổ hợp | Dễ tìm thấy kết quả tốt do may mắn | Định trước giả thuyết, giới hạn search space |
| Bỏ feature vì ablation bằng 0 | Có thể bỏ sót tương tác hoặc tính dư thừa | Thử tổ hợp và phân tích nhóm thay thế |
| Giữ feature vì score tăng nhưng có leakage | Không triển khai được hiệu năng đó | Kiểm tra as-of và availability time |
| Bỏ qua latency và missing | Mô hình tốt trên offline nhưng kém production | Đo chi phí, độ trễ và độ sẵn có |
| Coi ablation là bằng chứng nhân quả | Kết luận sai về nguyên nhân | Diễn giải là đóng góp dự đoán có điều kiện |
| Chọn phân khúc sau khi xem kết quả | Tăng selection bias | Định nghĩa phân khúc trước hoặc dùng dữ liệu xác nhận |

## 14. Quy trình ablation thực hành

1. **Xác định mục tiêu và cutoff:** target, horizon, thời điểm dự đoán, đơn vị quan sát.
2. **Lập baseline:** feature cốt lõi, preprocessing, estimator và metric.
3. **Chia nhóm:** theo giả thuyết, nguồn hoặc họ biến; ghi danh sách cột đầy đủ.
4. **Kiểm tra tính hợp lệ:** availability, leakage, missing, trùng lặp và chất lượng nguồn.
5. **Chốt thiết kế so sánh:** add-one, leave-one-out hoặc một số tổ hợp có giả thuyết.
6. **Chốt splitter:** stratified, group-aware hoặc time-aware theo tình huống triển khai.
7. **Giữ điều kiện công bằng:** cùng folds, cohort, metric và ngân sách tuning.
8. **Đóng gói pipeline:** mọi preprocessing và selector học trong từng fold.
9. **Tính paired delta:** chênh lệch theo fold và tổng hợp mức thay đổi.
10. **Dùng nested CV khi lựa chọn cấu hình:** inner chọn, outer đánh giá.
11. **Phân tích tương tác và ổn định:** xem nhóm thay thế, nhóm bổ trợ, phân khúc và giai đoạn.
12. **Đánh giá vận hành:** latency, availability, chi phí, privacy và độ tin cậy.
13. **Ghi kết luận có giới hạn:** nhóm có ích trong cấu hình, dữ liệu và metric nào.
14. **Khóa cấu hình cuối:** đánh giá trên external test chưa dùng để lựa chọn nếu có, sau đó theo dõi drift.

## 15. Bài tập tự luyện

### Bài 1 — Tính giá trị tăng thêm

Một baseline có AUC 0,790. Khi thêm nhóm CALENDAR, AUC là 0,806. Khi thêm nhóm SUPPORT, AUC là 0,798.

1. Tính Δ_add của CALENDAR và SUPPORT.
2. Nhóm nào tăng AUC nhiều hơn trong baseline này?
3. Có thể kết luận CALENDAR luôn tốt hơn SUPPORT trong mọi cấu hình không?

### Bài 2 — Leave-one-group-out

Mô hình FULL có RMSE 12,0. Khi bỏ RECENCY, RMSE là 12,8; khi bỏ CHANNEL, RMSE là 11,9.

Dùng quy ước **Δ_remove(G) = Error(FULL − G) − Error(FULL)**:

1. Tính Δ_remove của RECENCY và CHANNEL.
2. Diễn giải dấu của hai kết quả.
3. Nhóm nào có thể đang làm giảm hiệu năng trong cấu hình hiện tại?

### Bài 3 — So sánh theo cặp

Hai cấu hình được đánh giá trên cùng 4 folds:

| Fold | FULL AUC | FULL − CALENDAR AUC |
| --- | ---: | ---: |
| 1 | 0,82 | 0,80 |
| 2 | 0,84 | 0,83 |
| 3 | 0,81 | 0,80 |
| 4 | 0,85 | 0,84 |

1. Tính chênh lệch theo từng fold.
2. Tính mean paired delta.
3. Vì sao so sánh theo cặp trên cùng folds hữu ích hơn khi hai cấu hình dùng fold khác nhau?

### Bài 4 — Chọn thiết kế ablation

Bạn muốn trả lời hai câu hỏi:

- Nhóm thời gian có giúp baseline không?
- Nhóm thời gian còn có ích khi đã có nhóm hành vi mua và recency không?

1. Thiết kế cấu hình nào cho câu hỏi thứ nhất?
2. Thiết kế cấu hình nào cho câu hỏi thứ hai?
3. Vì sao hai câu hỏi cần hai so sánh khác nhau?

### Bài 5 — Phát hiện selection bias

Một nhóm thử 40 tổ hợp feature trên cùng 5-fold CV, chọn tổ hợp có AUC cao nhất rồi báo chính điểm AUC đó như kết quả cuối.

1. Vấn đề là gì?
2. Đề xuất cách đánh giá phù hợp.
3. Vai trò của inner và outer CV là gì?

### Bài 6 — Đánh giá giá trị triển khai

Một nhóm feature mới làm AUC tăng 0,003, nhưng cần truy vấn ba hệ thống bên ngoài, tăng latency 250 ms và thường thiếu dữ liệu ở giờ cao điểm.

1. Vì sao không thể quyết định giữ nhóm chỉ dựa trên AUC?
2. Nêu ít nhất ba phép đo hoặc kiểm tra cần bổ sung.
3. Đề xuất cách báo cáo trade-off cho người ra quyết định.

---

## 16. Đáp án tự đối chiếu

**Bài 1.**

- Δ_add(CALENDAR | BASELINE) = **0,806 − 0,790 = +0,016**.
- Δ_add(SUPPORT | BASELINE) = **0,798 − 0,790 = +0,008**.
- CALENDAR tăng AUC nhiều hơn trong baseline này. Không thể kết luận nó luôn tốt hơn SUPPORT vì khi các nhóm khác đã có mặt, thông tin có thể dư thừa hoặc tương tác khác.

**Bài 2.**

Theo quy ước đã cho:

- RECENCY: **12,8 − 12,0 = +0,8**. Bỏ RECENCY làm RMSE tăng, vì vậy RECENCY có đóng góp tích cực trong cấu hình FULL này.
- CHANNEL: **11,9 − 12,0 = −0,1**. Bỏ CHANNEL làm RMSE giảm, vì vậy CHANNEL có thể đang làm giảm hiệu năng trong cấu hình hiện tại.
- Cần kiểm tra biến động qua folds, chất lượng dữ liệu và tuning trước khi kết luận loại bỏ.

**Bài 3.**

- Fold 1: 0,82 − 0,80 = **+0,02**.
- Fold 2: 0,84 − 0,83 = **+0,01**.
- Fold 3: 0,81 − 0,80 = **+0,01**.
- Fold 4: 0,85 − 0,84 = **+0,01**.
- Mean paired delta = (0,02+0,01+0,01+0,01)/4 = **+0,0125 AUC**.

Cùng folds giúp hai cấu hình chịu điều kiện train/validation tương tự; chênh lệch theo cặp giảm ảnh hưởng do một fold dễ hay khó hơn. Nó không loại bỏ mọi bất định và các fold vẫn có thể phụ thuộc nhau.

**Bài 4.**

1. So sánh **BASELINE** với **BASELINE + CALENDAR**.
2. So sánh **FULL** với **FULL − CALENDAR**, trong đó FULL có CORE, hành vi mua và RECENCY cùng các nhóm còn lại.
3. Câu hỏi thứ nhất đo lợi ích khi thêm thời gian vào baseline nghèo thông tin; câu hỏi thứ hai đo phần đóng góp còn lại khi những nhóm tương tự đã có mặt.

**Bài 5.**

1. Chọn cấu hình có điểm cao nhất trên cùng CV đã dùng để thử 40 tổ hợp tạo selection bias; điểm tốt nhất có xu hướng lạc quan.
2. Định nghĩa search space trong inner CV và dùng outer CV để đánh giá quy trình lựa chọn; hoặc giữ external test chưa từng được xem.
3. Inner CV lựa chọn nhóm/siêu tham số; outer CV đánh giá cấu hình đã chọn trên dữ liệu không tham gia lựa chọn.

**Bài 6.**

1. AUC chỉ đo một phần chất lượng dự đoán. Latency, thiếu dữ liệu và độ tin cậy có thể làm hệ thống không đáp ứng SLA hoặc suy giảm đúng lúc cần dự đoán.
2. Đo latency p50/p95/p99, tỷ lệ missing theo giờ và phân khúc, tỷ lệ timeout/lỗi nguồn, chi phí truy vấn, metric khi nguồn thiếu, độ ổn định theo thời gian.
3. Báo AUC tăng 0,003 cùng với chi phí và rủi ro vận hành; đề xuất thử fallback khi nguồn thiếu, cache hoặc tính batch, rồi đánh giá lại. Quyết định cuối cần cân bằng lợi ích metric với yêu cầu latency và độ tin cậy.

## 17. Ghi nhớ

- **Ablation** đo thay đổi hiệu năng khi thêm hoặc bỏ một thành phần trong cấu hình xác định.
- **Add-one-group** đo giá trị khi thêm nhóm vào baseline; **leave-one-group-out** đo mức mất mát khi bỏ nhóm khỏi mô hình đầy đủ.
- Đóng góp của nhóm phụ thuộc các nhóm còn lại, thuật toán, preprocessing và metric.
- So sánh công bằng cần cùng cohort, folds, cutoff, metric và ngân sách tuning.
- Fit preprocessing bên trong fold; dùng nested CV khi chọn giữa nhiều cấu hình nhóm.
- Báo paired delta theo từng fold và độ biến động; không diễn giải một chênh lệch nhỏ như bằng chứng chắc chắn.
- Nhóm dư thừa có thể không làm điểm giảm khi bị bỏ; nhóm tương tác có thể chỉ hữu ích khi đi cùng nhóm khác.
- Giá trị dự đoán cần được cân nhắc cùng latency, availability, chi phí, độ tin cậy và yêu cầu quản trị dữ liệu.
- Ablation cho biết **đóng góp dự đoán có điều kiện**, không chứng minh quan hệ nhân quả.

Một nhóm đặc trưng đáng giữ khi nó tạo ra cải thiện có thể tái lập trong phép đánh giá đúng, dùng được tại thời điểm dự đoán và mang lại lợi ích đủ lớn so với chi phí duy trì.
