# Đọc và diễn giải kết quả nghiên cứu hoặc benchmark học máy

Một bài báo công bố mô hình đạt độ chính xác 94%, còn một bảng xếp hạng cho thấy mô hình khác đạt 92%. Có thể kết luận mô hình đầu tiên tốt hơn không? **Chưa thể**, vì hai con số có thể được tính trên những tập dữ liệu, cách chia dữ liệu, chỉ số và điều kiện chạy khác nhau. Ngay cả khi phép so sánh công bằng, mô hình có điểm cao nhất cũng chưa chắc phù hợp với chi phí sai sót và yêu cầu vận hành của bài toán thực tế.

Bài này thuộc phần **Tổng quan AI và ML** của module **AI_MACHINE_LEARNING**. Mục tiêu là biết cách đọc bằng chứng thực nghiệm trước khi chọn hướng giải bằng tìm kiếm, suy luận hoặc học máy; đặc biệt khi chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện, so sánh mô hình học máy cổ điển và đánh giá khả năng khái quát hóa.

Sau bài học, bạn có thể:

- Xác định câu hỏi nghiên cứu, dữ liệu, mô hình đối chứng và giao thức benchmark.
- Đọc đúng các chỉ số đánh giá thay vì chỉ nhìn vào một điểm số tổng hợp.
- Phân biệt cải thiện đo được, mức độ chắc chắn và lợi ích thực tế.
- Nhận diện các dấu hiệu rò rỉ dữ liệu, so sánh thiếu công bằng hoặc đánh giá bị quá khớp.
- Viết một nhận xét có căn cứ, nêu rõ giới hạn và phép kiểm tra cần làm tiếp.

## 1. Nghiên cứu, thí nghiệm và benchmark khác nhau thế nào?

**Nghiên cứu học máy** thường bắt đầu bằng một câu hỏi hoặc giả thuyết, chẳng hạn: “Đặc trưng hành vi theo thời gian có cải thiện dự đoán khách hàng rời bỏ dịch vụ không?”. Bài báo có thể đưa ra phương pháp, lý do thiết kế, thí nghiệm, phân tích sai số và giới hạn.

**Benchmark** là bộ quy tắc để so sánh các phương pháp trên một hoặc nhiều tác vụ: dữ liệu, cách chia, chỉ số, giao thức tính điểm và đôi khi cả giới hạn tài nguyên. **Leaderboard** chỉ là phần hiển thị các kết quả theo một quy tắc xếp hạng; nó không thay thế mô tả giao thức.

**Baseline** là điểm xuất phát dùng làm đối chứng. Tùy bài toán, baseline có thể là dự đoán lớp phổ biến nhất, quy tắc chuyên gia, một thuật toán tìm kiếm đơn giản, hoặc Logistic Regression, Naive Bayes, cây quyết định. Một mô hình phức tạp chỉ có ý nghĩa nếu cải thiện đủ lớn so với phương án đơn giản trong điều kiện tương đương.

Một kết quả có thể được viết khái quát như sau:

```text
Kết quả = f(bài toán, dữ liệu, phép chia, đặc trưng,
             mô hình, cách huấn luyện, cách chọn tham số,
             chỉ số, ngưỡng quyết định, tài nguyên, thời điểm)
```

Vì vậy, khi đọc câu “phương pháp A tốt hơn B”, hãy hỏi ngay: **Tốt hơn về chỉ số nào, trên dữ liệu nào, với giao thức nào, và có ý nghĩa gì với bài toán cần giải?**

## 2. Xác định đúng câu hỏi và đối tượng được đánh giá

Trước khi đọc bảng kết quả, hãy tìm câu trả lời cho bốn câu hỏi:

1. **Đầu vào và đầu ra là gì?** Ví dụ: từ lịch sử giao dịch dự đoán khả năng rời bỏ dịch vụ trong 30 ngày; từ câu truy vấn trả về danh sách tài liệu; từ các đặc trưng đo đạc ước lượng giá trị liên tục.
2. **Đơn vị đánh giá là gì?** Một người dùng, một đơn hàng, một phiên truy cập, một ảnh hay một nhóm? Nhiều bản ghi của cùng một người không mặc nhiên là các mẫu độc lập.
3. **Kết quả đúng được xác định ra sao?** Nhãn do con người gán, sự kiện xảy ra sau 30 ngày, đáp án chuẩn, mức độ liên quan của tài liệu? Nhãn nhiễu hoặc định nghĩa mục tiêu chưa rõ có thể làm sai cả kết luận.
4. **Kết quả dùng để ra quyết định gì?** Gửi cảnh báo, ưu tiên xử lý, sắp xếp thứ tự tìm kiếm hay hỗ trợ chuyên gia? Chi phí dự đoán sai thường không đối xứng.

Đừng mặc định bài toán nào cũng cần một mô hình học máy. Với quy tắc ổn định, có thể xác minh được, **suy luận theo luật** là baseline hợp lý; với nhu cầu tìm tài liệu đã biết, **tìm kiếm theo từ khóa** có thể đủ tốt. Benchmark chỉ có giá trị khi các phương án được đánh giá trên cùng mục tiêu sử dụng.

## 3. Kiểm tra dữ liệu và giao thức trước khi nhìn điểm số

### 3.1. Nguồn dữ liệu và khả năng đại diện

Tìm phần *Dataset*, *Data*, *Experimental setup* hoặc *Evaluation protocol* và ghi lại:

- Quy mô, nguồn thu thập, khoảng thời gian, đặc điểm dân số/tổ chức và tiêu chí loại trừ.
- Tần suất các lớp; ví dụ lớp “khách hàng rời bỏ” chỉ chiếm 10%.
- Cách gán nhãn, chất lượng nhãn, dữ liệu thiếu và việc loại bản ghi trùng.
- Quan hệ giữa dữ liệu benchmark với dữ liệu sẽ gặp khi triển khai.

Tập dữ liệu lớn không đồng nghĩa với tập dữ liệu đại diện. Một mô hình tốt trên dữ liệu khách hàng lâu năm vẫn có thể hoạt động kém với khách hàng mới hoặc sau khi chính sách sản phẩm thay đổi.

### 3.2. Phân chia train, validation và test

| Phần dữ liệu | Vai trò đúng | Lỗi thường gặp |
| --- | --- | --- |
| **Train** | Học tham số mô hình; ước lượng các bước tiền xử lý được phép học từ dữ liệu | Tiền xử lý đã “nhìn thấy” cả test |
| **Validation** | Chọn đặc trưng, siêu tham số, mô hình và ngưỡng quyết định | Báo điểm validation như thể là kết quả khách quan cuối cùng |
| **Test** | Đánh giá cuối cùng sau khi đã chốt toàn bộ quy trình | Thử nhiều phiên bản trên test rồi chọn bản có điểm cao nhất |

Với dữ liệu thông thường có thể dùng chia ngẫu nhiên hoặc phân tầng (*stratified split*) để giữ tỷ lệ nhãn. Nếu một khách hàng có nhiều bản ghi, cần cân nhắc **chia theo nhóm khách hàng**. Với dự báo tương lai, thường cần **chia theo thời gian**, huấn luyện trên quá khứ và kiểm tra trên giai đoạn đến sau. Không có một cách chia nào đúng cho mọi bài toán.

**Rò rỉ dữ liệu (*data leakage*)** xảy ra khi mô hình được tiếp cận thông tin không hợp lệ tại thời điểm dự đoán. Ví dụ: dùng trạng thái “đã hủy tài khoản” để dự đoán khách hàng sẽ hủy tài khoản; chuẩn hóa hoặc chọn đặc trưng dựa trên cả tập test; để cùng người dùng xuất hiện ở train và test dù muốn đo khả năng khái quát sang người dùng mới.

Nếu có tối ưu siêu tham số nhiều lần qua cross-validation, việc báo kết quả từ một tập test độc lập hoặc dùng *nested cross-validation* phù hợp hơn so với coi điểm của lần chọn tốt nhất là một ước lượng không thiên lệch.

### 3.3. Phải so sánh trong cùng điều kiện

Khi so hai mô hình, hãy kiểm tra chúng có:

- Cùng tập test, nhãn, tiêu chí loại trừ và quy tắc tính metric hay không.
- Cùng lượng dữ liệu huấn luyện và quyền truy cập dữ liệu ngoài hay không.
- Quy trình xây dựng đặc trưng, điều chỉnh tham số và chọn ngưỡng được công bố hay không.
- Cùng quy ước về tài nguyên: CPU/GPU, số luồng, batch size, thời gian huấn luyện hoặc giới hạn suy luận hay không.
- Cùng số lần chạy hay chỉ một *random seed* may mắn.

Hai nghiên cứu dùng chung tên bộ dữ liệu vẫn có thể **không so sánh trực tiếp được** nếu khác phiên bản, phép chia, lọc dữ liệu hoặc giao thức chấm điểm.

## 4. Chọn và diễn giải chỉ số đúng mục tiêu

### 4.1. Phân loại: đọc từ ma trận nhầm lẫn

Với phân loại nhị phân, quy ước lớp dương là sự kiện cần phát hiện:

| | Thực tế dương | Thực tế âm |
| --- | ---: | ---: |
| **Dự đoán dương** | TP: phát hiện đúng | FP: cảnh báo nhầm |
| **Dự đoán âm** | FN: bỏ sót | TN: loại đúng |

Các chỉ số phổ biến:

| Chỉ số | Công thức | Câu hỏi nó trả lời |
| --- | --- | --- |
| Accuracy | `(TP + TN) / N` | Tỷ lệ dự đoán đúng trên toàn bộ mẫu là bao nhiêu? |
| Precision | `TP / (TP + FP)` | Trong các cảnh báo dương, bao nhiêu cảnh báo đúng? |
| Recall (Sensitivity) | `TP / (TP + FN)` | Trong các trường hợp dương thật, phát hiện được bao nhiêu? |
| Specificity | `TN / (TN + FP)` | Trong các trường hợp âm thật, loại đúng bao nhiêu? |
| F1 | `2PR / (P + R)` | Precision và Recall cân bằng ra sao? |

Ở đây `N = TP + TN + FP + FN`; `P` là Precision, `R` là Recall. Nếu mẫu số bằng 0, phải xem quy ước xử lý của thư viện hoặc benchmark: ví dụ khi không có dự đoán dương, Precision về mặt toán học không xác định, nhưng nhiều báo cáo quy ước ghi 0.

**Accuracy dễ gây hiểu lầm khi lệch lớp**: nếu 99% giao dịch là hợp lệ, mô hình luôn đoán “hợp lệ” vẫn đạt accuracy 99% mà không phát hiện được gian lận nào.

**ROC-AUC** phản ánh khả năng xếp hạng dương cao hơn âm qua các ngưỡng. **PR-AUC** hoặc **Average Precision** thường giúp quan sát hiệu quả ở lớp dương hiếm; tuy nhiên định nghĩa nội suy và cách tính có thể khác nhau giữa thư viện. **Precision, Recall và F1 tại một ngưỡng** còn phụ thuộc vào ngưỡng; không nên suy từ chúng rằng mô hình có khả năng xếp hạng tốt hơn ở mọi ngưỡng.

Với bài toán nhiều lớp, hãy kiểm tra báo cáo là **macro**, **micro** hay **weighted** average. Macro cho mỗi lớp trọng số ngang nhau; weighted phụ thuộc vào số lượng mẫu từng lớp; micro cộng các quyết định của các lớp trước khi tính. Nhìn thêm điểm **theo từng lớp**, đặc biệt với lớp hiếm.

### 4.2. Hồi quy, tìm kiếm và phân cụm

| Bài toán | Chỉ số hay gặp | Cách hiểu và giới hạn |
| --- | --- | --- |
| **Hồi quy** | MAE, RMSE, `R²` | MAE là sai lệch tuyệt đối trung bình theo đơn vị mục tiêu; RMSE nhạy hơn với sai số lớn; `R²` đo mức phù hợp tương đối so với dự đoán giá trị trung bình trên cùng tập đánh giá |
| **Tìm kiếm / xếp hạng** | Precision@k, Recall@k, MRR, nDCG@k | Đánh giá chất lượng danh sách tài liệu và vị trí kết quả liên quan; cần nhãn liên quan và cùng quy tắc đánh giá |
| **Phân cụm** | Silhouette, ARI (khi có nhãn tham chiếu) | Silhouette đo độ tách biệt theo thước đo khoảng cách đã chọn; ARI so độ tương đồng phân hoạch với nhãn tham chiếu, không tự chứng minh cụm có ý nghĩa nghiệp vụ |
| **Vận hành** | Độ trễ p95, thông lượng, RAM, chi phí huấn luyện/suy luận | Một mô hình tốt về chất lượng dự đoán có thể không đáp ứng giới hạn thời gian hoặc chi phí |

Chỉ so MAE hoặc RMSE khi **cùng biến mục tiêu và đơn vị đo**. Ví dụ, MAE = 4 phút và MAE = 0,08 trên dữ liệu đã chuẩn hóa không thể so trực tiếp nếu chưa biết phép biến đổi về đơn vị gốc.

## 5. Ví dụ đầy đủ: hai mô hình dự đoán khách hàng rời bỏ dịch vụ

Giả sử một nhóm muốn **ưu tiên liên hệ những khách hàng có nguy cơ rời bỏ trong 30 ngày**. Nhóm so sánh ba phương án: luôn dự đoán “không rời bỏ” (baseline), Logistic Regression và Random Forest. Những con số dưới đây là **dữ liệu minh họa được tạo cho bài học**, không phải kết quả của một nghiên cứu có thật.

Nhóm đã dùng thông tin có trước thời điểm dự đoán, huấn luyện trên giai đoạn cũ, chọn đặc trưng/siêu tham số/ngưỡng trên validation rồi **cố định** chúng trước khi mở tập test mới hơn. Cả ba phương án được chấm trên **cùng 1.000 khách hàng test**, gồm 100 người thật sự rời bỏ và 900 người không rời bỏ.

### 5.1. Đọc số đếm trước

| Mô hình | TP | FP | FN | TN | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| Luôn đoán không rời bỏ | 0 | 0 | 100 | 900 | 1.000 |
| Logistic Regression | 75 | 90 | 25 | 810 | 1.000 |
| Random Forest | 82 | 130 | 18 | 770 | 1.000 |

Kiểm tra chéo rất nhanh: mỗi hàng phải có `TP + FN = 100` và `FP + TN = 900`. Nếu một bảng không thỏa những đẳng thức này trong cùng tập test, cần kiểm tra lại quy ước, số mẫu hoặc cách báo cáo.

### 5.2. Tính và diễn giải metric

Ví dụ với Logistic Regression:

- Accuracy = `(75 + 810) / 1000 = 88,5%`.
- Precision = `75 / (75 + 90) ≈ 45,5%`.
- Recall = `75 / (75 + 25) = 75,0%`.
- F1 = `(2 × 75) / (2 × 75 + 90 + 25) ≈ 56,6%`.

| Mô hình | Accuracy | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: |
| Luôn đoán không rời bỏ | 90,0% | 0%* | 0% | 0%* |
| Logistic Regression | 88,5% | 45,5% | 75,0% | 56,6% |
| Random Forest | 85,2% | 38,7% | 82,0% | 52,6% |

*Baseline không dự đoán mẫu dương nào; ở bảng này quy ước Precision và F1 bằng 0.*

Nếu chỉ chọn theo **Accuracy**, baseline 90% sẽ “thắng” cả hai mô hình nhưng hoàn toàn không phát hiện khách hàng rời bỏ. Logistic Regression phát hiện 75/100 người, với 90 lượt cảnh báo nhầm; Random Forest phát hiện 82/100 người, với 130 lượt cảnh báo nhầm. Hai mô hình đang đánh đổi **bỏ sót** lấy **cảnh báo nhầm**.

### 5.3. Đưa chi phí nghiệp vụ vào phép đọc

Giả sử một **FN gây thiệt hại 10 đơn vị** (bỏ lỡ khách hàng có nguy cơ rời bỏ), một **FP tốn 1 đơn vị** (liên hệ người không có nguy cơ), còn các chi phí khác được bỏ qua. Khi đó:

```text
Chi phí minh họa = 10 × FN + 1 × FP
Baseline          = 10 × 100 + 0   = 1.000
LogisticRegression= 10 × 25  + 90  =   340
RandomForest      = 10 × 18  + 130 =   310
```

**Trong giả định chi phí này**, Random Forest có chi phí thấp hơn Logistic Regression dù accuracy và F1 thấp hơn. Nếu FN chỉ tốn **3 đơn vị** và FP vẫn tốn 1 đơn vị, chi phí của Logistic Regression là `3 × 25 + 90 = 165`, còn Random Forest là `3 × 18 + 130 = 184`: lựa chọn đảo chiều. Các con số chi phí phải được xác minh với người phụ trách nghiệp vụ, không được ngầm coi là giá trị thực.

Không thể kết luận Random Forest vốn có Recall cao hơn ở mọi ngưỡng. Để so sánh công bằng khi thay đổi ngưỡng quyết định, hãy chọn ngưỡng cho từng mô hình trên **validation** dựa trên chi phí mục tiêu, rồi giữ nguyên ngưỡng khi đánh giá **test**. Không dùng chính tập test để thử nhiều ngưỡng và chỉ báo kết quả tốt nhất.

### 5.4. Kết luận đúng mức

Một kết luận thận trọng là: “Trên cùng tập test giả định 1.000 khách hàng (10% rời bỏ), Random Forest phát hiện nhiều hơn Logistic Regression 7 trường hợp dương thật, đồng thời tạo thêm 40 cảnh báo nhầm. Với giả định chi phí FN gấp 10 lần FP, chi phí minh họa lần lượt là 310 và 340 đơn vị. Cần kiểm tra tính ổn định trên giai đoạn thời gian khác, độ tin cậy của chênh lệch, khả năng hiệu chỉnh ngưỡng và chi phí vận hành trước khi triển khai.”

Chênh lệch Recall **7 điểm phần trăm** ở đây tương ứng **7 người** trong 100 trường hợp dương. Chừng đó chưa đủ chứng minh sự cải thiện ổn định ở quần thể mới. Nên quan sát thêm các đợt test, khoảng tin cậy và sai số theo nhóm khách hàng.

## 6. Phân biệt kích thước cải thiện và độ chắc chắn

### 6.1. Điểm phần trăm khác phần trăm tương đối

Nếu Accuracy tăng từ 80% lên 84%:

- Cải thiện tuyệt đối: **4 điểm phần trăm** (84 trừ 80).
- Cải thiện tương đối của Accuracy: **5%** so với mức 80% ban đầu (`4 / 80`).
- Tỷ lệ sai giảm từ 20% xuống 16%, tức **20% tương đối** so với tỷ lệ sai ban đầu (`4 / 20`).

Đây là ba cách diễn đạt **khác nhau** về cùng kết quả. Bài báo viết “improvement of 20%” mà không nói metric, mẫu số và cách tính thì chưa đủ để diễn giải.

### 6.2. Một con số đơn lẻ chưa nói lên tính ổn định

Một báo cáo tốt cần làm rõ điểm số đến từ một lần chạy, trung bình qua nhiều seed, các fold của cross-validation hay từ những đợt thu thập dữ liệu độc lập. **Độ lệch chuẩn (SD)** giữa các lần chạy không đồng nghĩa với **khoảng tin cậy (CI)** của hiệu năng trên quần thể. Kết quả `0,84 ± 0,02` cũng chưa đủ rõ nếu tác giả không ghi “±” là SD, CI hay một đại lượng khác.

Để đánh giá chênh lệch A và B, ưu tiên phép so sánh **theo cặp trên cùng mẫu test**; có thể dùng bootstrap theo đơn vị độc lập phù hợp (ví dụ theo khách hàng, không chia ngẫu nhiên từng bản ghi liên quan), hoặc phép kiểm định thích hợp với metric. Khoảng tin cậy cho **chênh lệch A − B** thường hữu ích hơn việc chỉ nhìn hai khoảng tin cậy riêng. Nếu thử rất nhiều cấu hình rồi chỉ công bố kết quả tốt nhất, cần chú ý hiện tượng chọn lọc kết quả và nhiều phép so sánh.

**Có ý nghĩa thống kê** không tự động có nghĩa là **có giá trị thực tế**. Cải thiện nhỏ với chi phí suy luận gấp nhiều lần có thể không đáng áp dụng; ngược lại chênh lệch chưa chắc chắn nhưng có tiềm năng lớn có thể đáng kiểm chứng thêm.

### 6.3. Minh họa với hồi quy

Giả sử hai mô hình dự đoán thời lượng giao hàng, đo trên cùng tập test và tính bằng phút:

| Mô hình | MAE | RMSE |
| --- | ---: | ---: |
| A | 4,3 phút | 8,1 phút |
| B | 4,5 phút | 6,2 phút |

A có **MAE thấp hơn**, nên sai lệch tuyệt đối trung bình tốt hơn. B có **RMSE thấp hơn**, gợi ý những sai số lớn gây tác động ít hơn theo phép đo bình phương. Chưa có mô hình “thắng toàn diện”: cần xem phân bố sai số, các ca trễ nghiêm trọng và chi phí thực tế của chúng. Không suy diễn hình dạng đầy đủ của phân bố chỉ từ hai số MAE và RMSE.

## 7. Đọc bảng benchmark hoặc bài báo theo một quy trình

Khi gặp một nghiên cứu mới, nên đi qua các bước sau trước khi xem kết luận của tác giả:

1. **Đọc tóm tắt và phát biểu bài toán.** Tác giả đang chứng minh điểm gì? Đây là so sánh mô hình, phương pháp chọn đặc trưng, kỹ thuật dữ liệu hay một hệ thống hoàn chỉnh?
2. **Ghi lại dữ liệu và phép chia.** Có đại diện cho ngữ cảnh cần dùng không? Cách chia có tránh người dùng trùng, trùng tài liệu và rò rỉ theo thời gian không?
3. **Tìm baseline và điều kiện đối chứng.** Có so với cách đơn giản đủ mạnh không? Có dùng cùng train/test, tiền xử lý và ngân sách lựa chọn siêu tham số không?
4. **Đọc định nghĩa metric và chiều tốt/xấu.** MAE càng thấp càng tốt; Accuracy/Recall thường càng cao càng tốt. Với metric tùy chỉnh, cần đọc công thức và trọng số trước.
5. **Tìm bảng chính, rồi đọc phần phân tích sai số.** Chênh lệch xuất hiện ở lớp nào, nhóm nào, điều kiện nào? Một điểm trung bình có che giấu lỗi nghiêm trọng không?
6. **Kiểm tra độ biến thiên, số lần chạy và tài nguyên.** Có CI/SD được định nghĩa rõ không? Có báo thời gian, bộ nhớ, độ trễ hoặc chi phí nhãn không?
7. **Đọc ablation, giới hạn và khả năng tái lập.** Nếu bỏ một thành phần, kết quả thay đổi thế nào? Có mã nguồn, cấu hình, phiên bản dữ liệu, seed, thư viện và hướng dẫn thực nghiệm không?
8. **Viết lại một kết luận có điều kiện.** Nêu đủ “trên dữ liệu nào — theo metric gì — cải thiện bao nhiêu — so với baseline nào — còn bất định và hạn chế gì”.

**Ablation study** là thí nghiệm bỏ hoặc thay một thành phần (ví dụ không dùng đặc trưng lịch sử) để xem đóng góp của thành phần đó. Chênh lệch ablation giúp xây dựng bằng chứng, nhưng nếu nhiều thành phần tương tác nhau thì không thể gán toàn bộ thay đổi cho một thành phần theo cách đơn giản.

Khi đọc leaderboard, cũng cần xem chính sách nộp bài và số lần thử trên tập kiểm tra công khai. Việc tối ưu lặp đi lặp lại theo phản hồi của leaderboard có thể khiến phương pháp quá khớp với benchmark, dù người tham gia không trực tiếp thấy nhãn test.

## 8. Nối kết quả benchmark với khả năng khái quát hóa

**Khả năng khái quát hóa (*generalization*)** là mức độ mô hình còn hoạt động tốt trên các trường hợp mới thuộc phạm vi mục tiêu, không chỉ trên dữ liệu đã dùng để phát triển. Để xem xét nó, ngoài điểm test trung bình hãy hỏi:

- **Sai số theo lát cắt dữ liệu:** người dùng mới/cũ, khu vực, loại thiết bị, lớp hiếm, độ dài văn bản, đơn hàng giá trị cao. Một mô hình trung bình tốt vẫn có thể bỏ sót nhóm quan trọng.
- **Thay đổi theo thời gian:** khi hành vi, dữ liệu đầu vào, chính sách hoặc định nghĩa nhãn thay đổi, metric có giảm không? Đây là dấu hiệu cần kiểm tra *data drift* và *concept drift*.
- **Kiểm tra ngoại miền:** bài toán có cần hoạt động trên nguồn dữ liệu hoặc địa bàn chưa thấy lúc huấn luyện không? Nếu có, test cần mô phỏng điều đó.
- **Khả năng giải thích và thao tác lỗi:** người sử dụng có biết khi nào cần chuyển cho con người hoặc quy tắc nghiệp vụ không?
- **Tính khả thi:** độ trễ ở tải thực, bộ nhớ, khả năng giám sát, chi phí thu thập dữ liệu và chi phí cập nhật mô hình.
- **Quyền riêng tư và tác động tới nhóm người dùng:** dữ liệu có được phép sử dụng, lưu trữ và đánh giá theo từng nhóm phù hợp không?

Điểm benchmark càng cao không xóa bỏ nhu cầu kiểm tra dữ liệu mới sau triển khai. Nên thiết lập một **baseline vận hành** và theo dõi cùng định nghĩa nhãn, metric và đơn vị đo; đồng thời theo dõi dấu hiệu thay đổi phân phối trước khi nhãn thực tế kịp xuất hiện.

## 9. Cách ghi chú và báo cáo lại một kết quả

Bạn có thể dùng mẫu sau để tóm tắt một bài báo hoặc bảng benchmark:

| Trường cần ghi | Nội dung cần điền |
| --- | --- |
| Nguồn | Tên bài báo/benchmark, tác giả/đơn vị, năm, phiên bản, đường dẫn gốc |
| Câu hỏi | Đầu vào, đầu ra, mục tiêu sử dụng và giả thuyết |
| Dữ liệu | Nguồn, số lượng, tỷ lệ lớp, thời gian, cách gán nhãn |
| Giao thức | Train/validation/test, cách chia nhóm/thời gian, tiền xử lý |
| Đối chứng | Baseline, phương pháp so sánh, điều kiện tài nguyên |
| Chỉ số | Công thức/định nghĩa, chiều tốt/xấu, ngưỡng nếu có |
| Kết quả | Điểm, đơn vị, chênh lệch tuyệt đối/tương đối, số lần chạy |
| Độ chắc chắn | SD/CI/kiểm định phù hợp, sai số theo lát cắt |
| Giới hạn | Khác biệt so với dữ liệu thực, khả năng rò rỉ, thiếu tài nguyên, thiếu mã hoặc mô tả |
| Quyết định tiếp theo | Thử nghiệm bổ sung cần chạy và điều kiện để chấp nhận phương pháp |

Một nhận xét có căn cứ có thể có dạng:

> “Trên tập kiểm tra [nguồn, thời gian, quy mô] với [cách chia và metric], phương pháp A đạt [điểm] so với baseline B [điểm], tương ứng [mức chênh]. Kết quả được báo cáo qua [số lần chạy và cách đo biến thiên]. Cần xác minh thêm [rủi ro cụ thể] trước khi áp dụng cho [ngữ cảnh triển khai].”

Tránh viết “mô hình A chính xác hơn 5%” khi chưa cho biết “5%” là điểm phần trăm hay thay đổi tương đối, có cùng tập test không, và Accuracy có thực sự phản ánh ưu tiên nghiệp vụ hay không.

## 10. Những dấu hiệu cần kiểm tra kỹ hơn

| Dấu hiệu trong báo cáo | Câu hỏi cần đặt ra |
| --- | --- |
| Chỉ có Accuracy trên dữ liệu rất lệch lớp | Có confusion matrix, Recall, Precision, PR-AUC hoặc chỉ số theo lớp không? |
| Chỉ báo một điểm cao nhất | Có nhiều seed, phân tích độ biến thiên hoặc test độc lập không? |
| So với baseline quá yếu | Có phương án đơn giản nhưng mạnh hơn, hoặc cách giải không cần ML, được thử không? |
| Không mô tả cách chia dữ liệu | Có trùng đối tượng, rò rỉ thời gian hoặc tiền xử lý dùng thông tin test không? |
| “SOTA” từ hai bảng khác nhau | Có dùng cùng phiên bản dataset, giao thức và ngân sách tính toán không? |
| Chênh lệch rất nhỏ | CI của chênh lệch và ý nghĩa vận hành có đủ thuyết phục không? |
| Metric tốt nhưng hệ thống chậm | Có đo p95 latency, tài nguyên và thông lượng trên phần cứng mục tiêu không? |
| Điểm trung bình tốt | Có nhóm hoặc loại sai sót đặc biệt nghiêm trọng bị che khuất không? |

Đây là **tín hiệu để điều tra**, không tự động chứng minh bài báo sai hoặc mô hình không sử dụng được.

## 11. Tự luyện đọc và tự đối chiếu

**Bài tập 1 — Chọn metric.** Một hệ thống lọc hồ sơ cần phát hiện các hồ sơ có sai sót nghiêm trọng, nhưng tỷ lệ hồ sơ lỗi chỉ 2%. Nếu bỏ sót gây hậu quả lớn hơn cảnh báo nhầm, bạn nên yêu cầu chỉ số và bảng nào bên cạnh Accuracy?

**Bài tập 2 — Đọc ví dụ khách hàng rời bỏ.** Từ bảng ở mục 5, hãy tự tính Precision và F1 của Random Forest, rồi giải thích vì sao nó có Recall cao nhưng Accuracy thấp hơn Logistic Regression. Nếu chi phí FN bằng 3 đơn vị, FP bằng 1 đơn vị, mô hình nào trong hai mô hình cho chi phí minh họa thấp hơn?

**Bài tập 3 — Kiểm tra phát biểu.** Bài báo X báo Accuracy 91% trên bộ dữ liệu D phiên bản 1; bài báo Y báo 93% trên D phiên bản 2. Có được nói “Y tốt hơn X 2 điểm phần trăm” như một kết luận thực nghiệm công bằng không? Bạn cần những thông tin nào?

### Gợi ý tự đối chiếu

1. Cần xem **Recall** của lớp lỗi, **Precision** để kiểm soát cảnh báo nhầm, ma trận nhầm lẫn và có thể cả đường PR/PR-AUC; chọn ngưỡng từ validation theo chi phí bỏ sót. Không chỉ dùng Accuracy.
2. Precision Random Forest = `82 / (82 + 130) ≈ 38,7%`; F1 = `164 / (164 + 130 + 18) ≈ 52,6%`. Mô hình phát hiện thêm 7 trường hợp thật nhưng cảnh báo nhầm thêm 40 trường hợp, làm giảm Accuracy. Khi chi phí FN = 3, Logistic Regression có chi phí **165**, Random Forest **184**, nên Logistic Regression thấp hơn trong giả định này.
3. **Chưa được**: hai số được đo trên hai phiên bản dữ liệu nên không khẳng định Y tốt hơn X theo giao thức như nhau. Cần đối chiếu nguồn và thành phần dữ liệu, cách chia, xử lý nhãn, metric, baseline, tài nguyên, số lần chạy và mức độ bất định; tốt nhất chạy lại cả hai trên cùng giao thức.

## Ghi nhớ

Một con số benchmark chỉ có nghĩa khi biết **đo điều gì, trên ai/cái gì, bằng cách nào và để quyết định việc gì**. Hãy đọc dữ liệu và giao thức trước, đọc ma trận nhầm lẫn hoặc phân bố sai số bên cạnh metric tổng hợp, tính đúng mức cải thiện và độ bất định, rồi nối kết quả với chi phí và khả năng khái quát hóa. Đó là nền tảng để so sánh có căn cứ các mô hình học máy cổ điển và tránh chọn mô hình chỉ vì một vị trí cao trên leaderboard.
