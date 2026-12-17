# Đánh giá đặc trưng thủ công theo độ chính xác và chi phí tính toán

Một đặc trưng được thiết kế từ hiểu biết nghiệp vụ có thể giúp mô hình nhận ra tín hiệu mà dữ liệu thô khó biểu diễn. Ví dụ, số tiền giao dịch 2 triệu đồng có thể bình thường với một tài khoản thường chi tiêu lớn, nhưng bất thường với tài khoản thường chỉ giao dịch vài chục nghìn đồng. Đặc trưng **tỷ lệ số tiền hiện tại so với mức chi tiêu lịch sử** có thể thể hiện khác biệt đó. Tuy nhiên, để tính mức chi tiêu lịch sử cần tổng hợp dữ liệu, lưu trữ và cập nhật; một đặc trưng có ích cho dự đoán vẫn có thể quá đắt hoặc không sẵn có đúng lúc quyết định.

Trong chương **Đặc trưng theo miền** của module **AI_MACHINE_LEARNING**, bài học trình bày cách đánh giá đặc trưng thủ công dựa trên hai nhóm tiêu chí: **giá trị dự đoán** và **chi phí tính toán/vận hành**. Mục tiêu là chuyển hiểu biết về miền thành đặc trưng có thể kiểm chứng, so sánh công bằng với baseline, phân tích sai số và khả năng khái quát hóa, rồi quyết định giữ, sửa, tính trước hay loại bỏ đặc trưng.

Các số liệu và giao dịch trong ví dụ là **dữ liệu giả lập phục vụ học tập**, không đại diện cho giao dịch hoặc khách hàng thực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu giả thuyết nghiệp vụ và chuyển nó thành công thức đặc trưng có định nghĩa, đơn vị và thời điểm sẵn có rõ ràng.
2. Phân biệt chất lượng dự đoán với chi phí tạo đặc trưng, chi phí huấn luyện và chi phí suy luận.
3. Thiết kế phép so sánh baseline, thêm từng đặc trưng (*ablation/add-one-feature*) trên cùng cách chia dữ liệu và cùng thước đo.
4. Đánh giá ảnh hưởng của đặc trưng bằng metric phù hợp, phân tích sai số theo nhóm/thời gian và kiểm tra độ ổn định.
5. Đo thời gian tạo đặc trưng, độ trễ suy luận, bộ nhớ và thông lượng; hiểu vì sao benchmark phải phản ánh môi trường triển khai.
6. Nhận biết đặc trưng quá đắt, trùng lặp, rò rỉ nhãn hoặc khó duy trì; cân nhắc cache, tính trước, cập nhật gia tăng và loại bỏ.
7. Ra quyết định giữ đặc trưng dựa trên **giá trị tăng thêm so với chi phí và rủi ro**, không chỉ dựa vào điểm số trên train.

## 1. Đặc trưng thủ công theo miền là gì?

### 1.1. Từ dữ liệu thô đến tín hiệu có ý nghĩa

Đặc trưng (*feature*) là biểu diễn đầu vào mà mô hình sử dụng để dự đoán. Đặc trưng thủ công theo miền (*domain-specific/manual feature*) được tạo từ kiến thức về quy trình, vật lý, nghiệp vụ hoặc hành vi của đối tượng.

Trong phát hiện giao dịch gian lận, một số ví dụ:

| Dữ liệu sẵn có | Đặc trưng thủ công | Giả thuyết nghiệp vụ |
| --- | --- | --- |
| Số tiền hiện tại và mức chi tiêu trung bình lịch sử | Tỷ lệ số tiền hiện tại trên mức lịch sử | Giao dịch lớn bất thường so với thói quen có thể mang rủi ro cao hơn. |
| Thời điểm giao dịch | Cờ giao dịch ban đêm/cuối tuần | Một số kiểu hoạt động bất thường có thể tập trung ở khung giờ nhất định. |
| Số giao dịch trong một giờ trước đó | Chỉ số tốc độ giao dịch (*velocity*) | Nhiều giao dịch dồn dập có thể là tín hiệu rủi ro. |
| Thời gian từ lần đăng nhập gần nhất | Khoảng cách thời gian (*recency*) | Tài khoản lâu không hoạt động rồi đột ngột giao dịch có thể cần kiểm tra. |
| Số lỗi thiết bị trong một cửa sổ | Tỷ lệ lỗi trên tổng số lần thử | Tỷ lệ lỗi cao có thể phản ánh hành vi bất thường hoặc sự cố kỹ thuật. |

Một đặc trưng không nhất thiết là cột mới trong bảng nguồn. Nó có thể là phép biến đổi, phép tổng hợp theo cửa sổ thời gian, tỷ lệ, cờ điều kiện, tương tác giữa các biến hoặc biểu diễn theo quy tắc chuyên môn.

### 1.2. Đặc trưng phải có định nghĩa vận hành

Trước khi viết mã, hãy ghi rõ:

- **Ý nghĩa:** đặc trưng đại diện cho hiện tượng nào?
- **Công thức:** dùng cột nào, phép tính nào, xử lý mẫu số 0/thiếu ra sao?
- **Đơn vị:** đồng, phút, số lần, tỷ lệ hay cờ 0/1?
- **Grain:** một giá trị cho giao dịch, tài khoản, thiết bị hay tài khoản tại thời điểm?
- **Cửa sổ thời gian:** 1 giờ, 7 ngày, 30 ngày hay toàn bộ lịch sử?
- **Thời điểm sẵn có:** dữ liệu dùng để tính đã xảy ra và được hệ thống biết trước hoặc tại thời điểm dự đoán chưa?
- **Cập nhật:** tính theo từng sự kiện, theo lô hay truy vấn khi cần?
- **Fallback:** xử lý tài khoản mới, lịch sử rỗng và dữ liệu thiếu như thế nào?

Ví dụ đặc trưng:

\[
\operatorname{amount\_ratio}_i
=\frac{\operatorname{amount}_i}
{\operatorname{avg\_amount}_{30d,i}+\epsilon},
\]

trong đó \(\operatorname{avg\_amount}_{30d,i}\) là trung bình giao dịch của tài khoản **trong 30 ngày trước giao dịch i**, chỉ sử dụng các bản ghi đã được biết tại thời điểm i; \(\epsilon>0\) là hằng số nhỏ cùng đơn vị tiền để tránh chia cho 0. Nếu lịch sử chưa có giao dịch, phải xác định fallback theo nghiệp vụ (prior toàn hệ thống, giá trị thiếu kèm cờ, hoặc quy tắc khác), không tùy tiện coi mức trung bình là 0.

### 1.3. Đặc trưng tốt phải sẵn có lúc dự đoán

Một đặc trưng có tương quan rất cao với nhãn vẫn không sử dụng được nếu chỉ xuất hiện sau sự kiện cần dự đoán. Ví dụ `confirmed_fraud_reason` được ghi sau khi điều tra xong không thể dùng để dự đoán giao dịch trước khi điều tra.

Với dữ liệu theo thời gian, phải phân biệt:

1. **Event time:** sự kiện thực sự xảy ra khi nào?
2. **Availability/ingestion time:** hệ thống biết sự kiện đó khi nào?
3. **Prediction time:** mô hình cần đưa ra dự đoán khi nào?

Chỉ dùng thông tin đã sẵn có tại prediction time. Tổng hợp lịch sử bằng toàn bộ dữ liệu sau khi biết nhãn có thể tạo **target leakage** hoặc rò rỉ thời gian, khiến metric offline lạc quan giả tạo.

## 2. Đánh giá giá trị dự đoán của đặc trưng

### 2.1. Không chỉ đo điểm train

Để biết đặc trưng có giúp mô hình tổng quát hóa, cần so sánh trên dữ liệu chưa dùng để fit. Một quy trình đơn giản:

1. Chốt định nghĩa nhãn, grain và thời điểm dự đoán.
2. Tách train/validation/test theo thời gian hoặc nhóm phù hợp.
3. Xây **baseline** với tập đặc trưng cơ sở.
4. Thêm một đặc trưng thủ công hoặc một nhóm đặc trưng có giả thuyết rõ.
5. Huấn luyện cùng loại mô hình, cùng split và cùng quy trình tiền xử lý.
6. So sánh metric trên validation, sai số theo phân khúc và độ ổn định qua nhiều fold/thời kỳ.
7. Chỉ đánh giá test sau khi chốt lựa chọn.

Nếu thử nhiều đặc trưng rồi giữ đặc trưng có metric validation cao nhất, validation đã tham gia lựa chọn. Khi thử nghiệm quá nhiều, nên dùng nested cross-validation hoặc một tập đánh giá cuối độc lập để giảm lạc quan do lựa chọn.

### 2.2. Chọn metric theo mục tiêu và phân bố nhãn

Với phân loại:

| Metric | Câu hỏi | Hạn chế |
| --- | --- | --- |
| Accuracy | Bao nhiêu dự đoán đúng ở ngưỡng đã chọn? | Có thể cao giả tạo khi lớp lệch mạnh. |
| Precision | Trong các ca được gắn cờ, bao nhiêu ca dương thật? | Không cho biết đã bỏ sót bao nhiêu ca dương. |
| Recall | Trong các ca dương thật, mô hình tìm được bao nhiêu? | Có thể tăng bằng cách gắn cờ rất nhiều ca âm. |
| F1 | Cân bằng precision và recall theo trung bình điều hòa. | Không phản ánh trực tiếp chi phí kinh doanh và không dùng true negative. |
| ROC-AUC | Khả năng xếp hạng dương cao hơn âm qua nhiều ngưỡng. | Có thể trông tốt khi lớp dương rất hiếm. |
| Average precision / PR-AUC theo quy ước | Chất lượng ưu tiên lớp dương khi thay đổi ngưỡng. | Phụ thuộc tỷ lệ lớp và định nghĩa phép tổng hợp đường PR. |
| Log loss/Brier score | Chất lượng xác suất dự đoán. | Cần xem hiệu chuẩn và phân phối dữ liệu; không thay metric quyết định. |

Với hồi quy, MAE và RMSE có cùng đơn vị với mục tiêu; RMSE nhạy hơn với sai số lớn. Nếu lỗi ở một nhóm có hậu quả nghiêm trọng, cần báo riêng theo nhóm hoặc dùng hàm mất mát phản ánh mục tiêu.

**Accuracy của mô hình** không phải là giá trị duy nhất của một đặc trưng. Một đặc trưng có thể tăng recall ở cùng precision, giảm số cảnh báo giả ở cùng recall, cải thiện calibration hoặc tăng hiệu quả ở nhóm quan trọng dù accuracy tổng thay đổi rất ít.

### 2.3. Add-one-feature và ablation

Giả sử tập đặc trưng cơ sở là \(F_0\), đặc trưng thủ công mới là \(f\):

\[
\Delta M_f=M(F_0\cup\{f\})-M(F_0),
\]

trong đó \(M\) là metric được chọn. Với metric càng cao càng tốt, \(\Delta M_f>0\) là cải thiện; với metric càng thấp càng tốt như MAE, nên dùng hiệu số theo chiều thống nhất hoặc báo trực tiếp cả hai giá trị.

**Ablation** là bỏ một đặc trưng khỏi tập đang dùng để xem metric thay đổi thế nào. Add-one-feature và ablation trả lời câu hỏi khác nhau:

- Add-one: đặc trưng có tạo giá trị khi thêm vào baseline không?
- Ablation: đặc trưng đang có đóng góp gì trong tập đặc trưng hiện tại?

Một đặc trưng có thể ít ích lợi khi đứng một mình nhưng hữu ích trong tương tác. Ngược lại, hai đặc trưng gần trùng thông tin có thể thay thế nhau; khi thêm riêng từng cột, cả hai đều có vẻ hữu ích, nhưng khi cùng có mặt, một cột không còn cải thiện đáng kể.

### 2.4. So sánh ghép cặp và độ ổn định

Không nên so hai mô hình trên hai cách chia dữ liệu khác nhau rồi quy toàn bộ chênh lệch cho đặc trưng. Dùng **cùng fold/split**, cùng seed, cùng pipeline và cùng ngân sách tuning. Với cross-validation, báo metric từng fold hoặc trung bình kèm độ dao động, không chỉ một con số tổng.

Nếu đặc trưng chỉ cải thiện trên một fold hoặc một tháng nhưng giảm ở các kỳ khác, cần kiểm tra:

- Tín hiệu có phụ thuộc mùa vụ hoặc nhóm khách không?
- Cách thu thập dữ liệu có thay đổi?
- Có nhóm nhỏ hoặc ngoại lệ chi phối không?
- Đặc trưng có thật sự sẵn có ổn định trong production không?

Độ ổn định qua thời gian và phân khúc thường quan trọng hơn một cải thiện nhỏ trên một split ngẫu nhiên.

## 3. Đánh giá chi phí tính toán của đặc trưng

### 3.1. Bốn loại chi phí cần tách biệt

Không nên gộp mọi chi phí vào một phép đo thời gian duy nhất:

| Loại chi phí | Ví dụ | Cách đo gợi ý |
| --- | --- | --- |
| **Chi phí tạo đặc trưng** (*feature computation*) | Tính tỷ lệ, tổng hợp 30 ngày, đếm sự kiện trong 1 giờ. | Thời gian batch, thời gian cho mỗi dòng, CPU, I/O. |
| **Chi phí lưu trữ/truyền tải** | Lưu lịch sử tổng hợp, feature store, gửi vector đầu vào. | Byte/dòng, dung lượng theo ngày, kích thước payload. |
| **Chi phí huấn luyện** | Thêm nhiều cột làm tăng số phép tính và bộ nhớ ma trận. | Thời gian fit, RAM đỉnh, số vòng hội tụ. |
| **Chi phí suy luận** (*inference*) | Tạo đặc trưng online rồi chạy mô hình. | p50/p95/p99 latency, throughput, timeout. |

Một đặc trưng có thể rẻ khi tính batch mỗi đêm nhưng rất đắt nếu phải truy vấn hàng triệu sự kiện đồng bộ cho từng yêu cầu online. Ngược lại, một đặc trưng có thể được tính trước và lưu trong feature store, làm chi phí online thấp nhưng tăng chi phí cập nhật, lưu trữ và giám sát.

### 3.2. Độ phức tạp tính toán

Một số phép tính thường gặp:

| Cách tạo | Chi phí điển hình | Ghi chú |
| --- | --- | --- |
| Log, phép chia, so sánh trên mỗi dòng | \(O(1)\) mỗi dòng | Thường rẻ; cần xử lý giá trị biên và kiểu số. |
| Tổng hợp một lượt qua \(N\) sự kiện | \(O(N)\) | Có thể lưu thống kê gia tăng thay vì tính lại toàn bộ. |
| Sắp xếp \(N\) sự kiện theo thời gian | \(O(N\log N)\) | Cần cho một số cửa sổ thời gian nếu dữ liệu chưa được sắp. |
| Tra cứu hash theo khóa | Trung bình gần \(O(1)\) mỗi lần | Phụ thuộc cấu trúc, tải và cache. |
| Tính khoảng cách giữa mọi cặp \(N\) điểm | \(O(N^2)\) | Có thể không phù hợp với dữ liệu lớn. |
| JOIN nhiều bảng sự kiện | Phụ thuộc chỉ mục, cardinality và thuật toán JOIN | Fan-out có thể làm số dòng trung gian tăng mạnh. |

Đây là mô tả bậc độ phức tạp, không phải dự báo thời gian thực tế. Một phép \(O(N)\) có thể chậm hơn phép \(O(N\log N)\) nếu I/O, phân vùng, truy cập bộ nhớ hoặc hằng số thực thi lớn hơn. Phải đo trên kích thước và môi trường đại diện.

### 3.3. Độ trễ và thông lượng

- **Latency:** thời gian xử lý một yêu cầu. p50 là trung vị; p95/p99 phản ánh phần đuôi chậm mà người dùng hoặc hệ thống có thể gặp.
- **Throughput:** số yêu cầu xử lý trong một đơn vị thời gian, ví dụ giao dịch/giây.
- **Batch time:** thời gian xử lý một lô, ví dụ 10 triệu sự kiện mỗi đêm.
- **Resource utilization:** CPU, RAM, I/O, network và chi phí dịch vụ phụ thuộc môi trường.

Không chỉ báo trung bình. Một đặc trưng có thời gian trung bình 5 ms nhưng p99 lên tới 500 ms có thể làm vi phạm SLA khi hệ thống tải cao. Benchmark phải ghi phần cứng, phiên bản phần mềm, batch size, mức đồng thời, warm-up, cache và số lần lặp.

### 3.4. Chi phí bảo trì cũng là chi phí

Một đặc trưng dựa trên quy tắc nghiệp vụ có thể cần cập nhật khi chính sách thay đổi. Cần tính cả:

- Công sức xác minh định nghĩa với chuyên gia miền.
- Độ phức tạp của pipeline và số phụ thuộc dữ liệu.
- Rủi ro schema nguồn đổi tên/đổi đơn vị.
- Cách xử lý category mới, dữ liệu thiếu và sự kiện đến muộn.
- Khả năng tái tạo đặc trưng ở thời điểm lịch sử để audit.

Đặc trưng có lợi ích dự đoán nhỏ nhưng đòi hỏi một pipeline khó vận hành có thể không đáng giữ. Ngược lại, đặc trưng có chi phí tạo cao nhưng giúp tránh tổn thất lớn có thể xứng đáng nếu có cách tính trước hoặc cache.

## 4. Bảng đánh đổi: giá trị dự đoán so với chi phí

### 4.1. Không có một tỷ lệ lợi ích/chi phí áp dụng cho mọi bài toán

Có thể mô tả quyết định bằng:

\[
\text{Utility}(f)
=\text{Value}(\Delta M_f)
-\lambda_t C_{\text{time}}(f)
-\lambda_m C_{\text{memory}}(f)
-\lambda_o C_{\text{operations}}(f),
\]

trong đó các hệ số \(\lambda\) quy đổi chi phí về cùng thang giá trị. Chỉ dùng công thức này khi có cách quy đổi được chủ sở hữu bài toán chấp nhận. Trong nhiều dự án, dễ kiểm soát hơn nếu đặt ràng buộc: **tối đa p95 latency 50 ms, RAM tối đa 256 MB, sau đó tối đa hóa metric**.

Một cách ra quyết định đơn giản:

| Kết quả đánh giá | Hướng xử lý |
| --- | --- |
| Metric tăng rõ, chi phí thấp, ổn định | Giữ và đưa vào pipeline chuẩn. |
| Metric tăng rõ, chi phí cao nhưng có thể tính trước | Cân nhắc batch/cache/feature store và đo độ tươi dữ liệu. |
| Metric tăng nhỏ, chi phí cao, ít ổn định | Thường nên loại hoặc thiết kế lại. |
| Metric không tăng nhưng giúp giải thích/tuân thủ yêu cầu nghiệp vụ | Đánh giá theo mục tiêu giải thích/kiểm soát riêng, không tuyên bố cải thiện dự đoán. |
| Metric tăng trên train nhưng giảm trên validation | Điều tra overfit, leakage, thay đổi phân phối hoặc sai cách chia. |
| Chi phí vượt SLA | Không triển khai trực tuyến cho đến khi tối ưu, tính trước hoặc thay phương án. |

### 4.2. Giá trị tăng thêm biên của đặc trưng

Khi đã có nhiều đặc trưng, hãy xem **mức cải thiện biên** của từng đặc trưng khi thêm vào tập hiện tại. Một đặc trưng có thể tốt khi thêm đầu tiên nhưng ít giá trị khi một đặc trưng khác đã mang thông tin tương tự.

Không cộng đơn giản mức cải thiện của từng đặc trưng đơn lẻ để dự đoán lợi ích của cả nhóm; tương tác và dư thừa thông tin khiến tổng cải thiện không tuyến tính. Có thể thử:

- Add-one-feature theo từng cột.
- Ablation từng cột khỏi tập đầy đủ.
- Ablation theo nhóm đặc trưng có cùng nguồn/ý nghĩa.
- So sánh các nhóm đặc trưng dưới cùng ngân sách tính toán.

Nếu một đặc trưng có chi phí online cao nhưng có thể tính trước mà không làm mất tính đúng thời điểm, chi phí biên khi inference có thể thấp. Phải tính **toàn bộ vòng đời**: tính trước, lưu trữ, cập nhật, truy vấn và xử lý dữ liệu trễ.

## 5. Ví dụ xuyên suốt: đặc trưng thủ công cho giao dịch

### 5.1. Bài toán và giả định dữ liệu

Mục tiêu là dự đoán một giao dịch có gian lận hay không **ngay khi giao dịch được gửi đến**. Mỗi dòng là một giao dịch tại thời điểm quyết định.

| Cột | Ý nghĩa | Đơn vị/thời điểm |
| --- | --- | --- |
| `amount` | Số tiền giao dịch hiện tại | Nghìn đồng, tại thời điểm giao dịch |
| `avg_amount_30d` | Trung bình số tiền của các giao dịch trước đó trong 30 ngày | Nghìn đồng, đã tính từ lịch sử sẵn có |
| `tx_count_1h` | Số giao dịch trước đó trong 1 giờ | Lượt, chỉ tính sự kiện đã được hệ thống ghi nhận |
| `tx_hour` | Giờ địa phương đã chuẩn hóa theo quy tắc nghiệp vụ | 0–23 |
| `account_age_days` | Tuổi tài khoản tại thời điểm giao dịch | Ngày |
| `is_fraud` | Nhãn xác nhận gian lận sau điều tra | 0/1, chỉ dùng làm mục tiêu |

Từ dữ liệu có sẵn, ta thử tạo:

| Đặc trưng thủ công | Công thức | Lý do thử |
| --- | --- | --- |
| `log_amount` | \(\log(1+\text{amount})\) | Giảm độ lệch phải và ảnh hưởng của giá trị rất lớn. |
| `amount_vs_history` | \(\text{amount}/(\text{avg\_amount\_30d}+1)\) | Thể hiện mức bất thường so với lịch sử. |
| `is_night` | 1 nếu giờ thuộc 0–5 hoặc 23, ngược lại 0 | Mã hóa giả thuyết rủi ro theo khung giờ. |
| `high_velocity` | 1 nếu `tx_count_1h >= 4`, ngược lại 0 | Đánh dấu nhiều giao dịch dồn dập. |

Ngưỡng 4 và khung giờ trên chỉ là **giả định minh họa**, không phải quy tắc gian lận phổ quát. Trong dự án thật, cần xác nhận với chuyên gia miền hoặc chọn ngưỡng trên train/validation, rồi giữ cố định khi đánh giá test.

### 5.2. Baseline và mô hình có đặc trưng thủ công

Ta so sánh hai tập:

- **Baseline:** các cột đầu vào có sẵn `amount`, `avg_amount_30d`, `tx_count_1h`, `tx_hour`, `account_age_days`.
- **Manual:** giữ các cột trên và thêm bốn đặc trưng thủ công.

Dùng cùng Logistic Regression, cùng phép chia train/test và cùng chuẩn hóa. Cách làm này kiểm tra giá trị tăng thêm của đặc trưng đối với **mô hình cụ thể này**; kết quả không chứng minh chúng sẽ cải thiện mọi mô hình.

## 6. Thực hành Python: so sánh metric và chi phí

Đoạn mã dùng NumPy, pandas, Matplotlib, Seaborn và scikit-learn. Cài trong môi trường học tập bằng:

```bash
pip install numpy pandas matplotlib seaborn scikit-learn
```

### 6.1. Tạo dữ liệu giả lập

```python
import numpy as np
import pandas as pd
from time import perf_counter

from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, balanced_accuracy_score,
    precision_score, recall_score, f1_score,
    roc_auc_score, average_precision_score
)

rng = np.random.default_rng(42)
n = 6000

amount = rng.lognormal(mean=3.5, sigma=0.8, size=n)
avg_amount_30d = rng.lognormal(mean=3.4, sigma=0.65, size=n)
tx_count_1h = rng.poisson(lam=1.2, size=n)
tx_hour = rng.integers(0, 24, size=n)
account_age_days = rng.integers(1, 1500, size=n)

# Các biến này được giả định đã có trước thời điểm giao dịch hiện tại.
night = ((tx_hour < 6) | (tx_hour >= 23)).astype(int)
amount_ratio = amount / (avg_amount_30d + 1.0)

# Công thức chỉ tạo nhãn mô phỏng; không phải quy luật gian lận thực.
logit = (
    -4.3
    + 0.35 * np.log1p(amount)
    + 0.70 * np.log1p(amount_ratio)
    + 0.20 * tx_count_1h
    + 0.90 * night
    - 0.0005 * account_age_days
)
probability = 1 / (1 + np.exp(-logit))
is_fraud = rng.binomial(1, probability)

raw = pd.DataFrame({
    "amount": amount,
    "avg_amount_30d": avg_amount_30d,
    "tx_count_1h": tx_count_1h,
    "tx_hour": tx_hour,
    "account_age_days": account_age_days,
})
target = pd.Series(is_fraud, name="is_fraud")

raw_dev, raw_test, y_dev, y_test = train_test_split(
    raw, target, test_size=0.20,
    stratify=target, random_state=42
)
raw_train, raw_validation, y_train, y_validation = train_test_split(
    raw_dev, y_dev, test_size=0.25,
    stratify=y_dev, random_state=43
)
```

Trong ví dụ, mỗi dòng là một giao dịch độc lập giả lập và các thống kê lịch sử đã được cung cấp sẵn. Với dữ liệu thực, phải xây `avg_amount_30d` và `tx_count_1h` từ sự kiện **trước giao dịch hiện tại**, có xét thời điểm ghi nhận. Không tính chúng bằng cách gom toàn bộ bảng có cả sự kiện tương lai.

### 6.2. Tạo tập đặc trưng baseline và manual

```python
RAW_COLS = [
    "amount", "avg_amount_30d", "tx_count_1h",
    "tx_hour", "account_age_days"
]


def make_raw_features(frame):
    return frame[RAW_COLS].copy()


def make_manual_features(frame):
    x = frame[RAW_COLS].copy()
    x["log_amount"] = np.log1p(x["amount"])
    x["amount_vs_history"] = (
        x["amount"] / (x["avg_amount_30d"] + 1.0)
    )
    x["is_night"] = (
        (x["tx_hour"] < 6) | (x["tx_hour"] >= 23)
    ).astype("int8")
    x["high_velocity"] = (
        x["tx_count_1h"] >= 4
    ).astype("int8")
    return x


X_train_raw = make_raw_features(raw_train)
X_validation_raw = make_raw_features(raw_validation)
X_test_raw = make_raw_features(raw_test)
X_train_manual = make_manual_features(raw_train)
X_validation_manual = make_manual_features(raw_validation)
X_test_manual = make_manual_features(raw_test)
```

Hàm tạo đặc trưng không dùng `is_fraud`; các phép biến đổi đều xác định từ đầu vào đã sẵn có. Nếu có một phép biến đổi cần học tham số từ dữ liệu (ví dụ điền missing bằng trung vị train, chọn ngưỡng theo phân vị, chuẩn hóa hoặc target encoding), tham số đó phải được fit bên trong train/fold chứ không tính trên toàn bộ dữ liệu trước khi chia.

### 6.3. Huấn luyện và đánh giá bằng cùng metric

```python
def make_model():
    return make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=1000, random_state=42)
    )


def evaluate_model(model, X, y_true):
    probability = model.predict_proba(X)[:, 1]
    prediction = (probability >= 0.5).astype(int)
    return {
        "accuracy": accuracy_score(y_true, prediction),
        "balanced_accuracy": balanced_accuracy_score(y_true, prediction),
        "precision": precision_score(y_true, prediction, zero_division=0),
        "recall": recall_score(y_true, prediction, zero_division=0),
        "f1": f1_score(y_true, prediction, zero_division=0),
        "roc_auc": roc_auc_score(y_true, probability),
        "average_precision": average_precision_score(y_true, probability),
    }


model_raw = make_model().fit(X_train_raw, y_train)
model_manual = make_model().fit(X_train_manual, y_train)

results = pd.DataFrame({
    "baseline": evaluate_model(model_raw, X_validation_raw, y_validation),
    "manual": evaluate_model(model_manual, X_validation_manual, y_validation),
}).T
print(results.round(4))
```

Ngưỡng 0,5 được cố định để minh họa. Nếu nghiệp vụ cần ưu tiên recall hoặc giới hạn số cảnh báo, ngưỡng phải được chọn trên validation theo chi phí và năng lực xử lý, rồi khóa trước khi đánh giá test. Khi nhãn lệch, hãy đọc average precision, precision/recall và balanced accuracy cùng accuracy. Các kết quả ở bước này là **validation**, chưa phải điểm test cuối.

Không nên kết luận trước rằng manual chắc chắn tốt hơn baseline. Mục tiêu của thực hành là **đo kết quả thật từ lần chạy**, sau đó giải thích vì sao đặc trưng có thể cải thiện hoặc không cải thiện.

### 6.4. Đo thời gian tạo đặc trưng, fit và inference

```python
def median_ms(callable_fn, repeats=7):
    callable_fn()  # warm-up
    samples = []
    for _ in range(repeats):
        start = perf_counter()
        callable_fn()
        samples.append((perf_counter() - start) * 1000)
    return float(np.median(samples))


raw_feature_ms = median_ms(
    lambda: make_raw_features(raw_validation), repeats=10
)
manual_feature_ms = median_ms(
    lambda: make_manual_features(raw_validation), repeats=10
)

raw_fit_ms = median_ms(
    lambda: make_model().fit(X_train_raw, y_train), repeats=3
)
manual_fit_ms = median_ms(
    lambda: make_model().fit(X_train_manual, y_train), repeats=3
)

raw_inference_ms = median_ms(
    lambda: model_raw.predict_proba(X_validation_raw), repeats=10
)
manual_inference_ms = median_ms(
    lambda: model_manual.predict_proba(X_validation_manual), repeats=10
)

cost_report = pd.DataFrame({
    "baseline": {
        "feature_build_ms_per_validation_batch": raw_feature_ms,
        "model_fit_ms": raw_fit_ms,
        "inference_ms_per_validation_batch": raw_inference_ms,
        "feature_matrix_bytes": int(
            X_validation_raw.memory_usage(index=False, deep=True).sum()
        ),
    },
    "manual": {
        "feature_build_ms_per_validation_batch": manual_feature_ms,
        "model_fit_ms": manual_fit_ms,
        "inference_ms_per_validation_batch": manual_inference_ms,
        "feature_matrix_bytes": int(
            X_validation_manual.memory_usage(index=False, deep=True).sum()
        ),
    },
}).T
print(cost_report.round(3))
print("Số dòng validation:", len(X_validation_raw))
print("Manual feature build ms/row:",
      manual_feature_ms / len(X_validation_manual))
```

**Cách đọc phép đo:**

- `feature_build_ms_per_validation_batch` đo việc chọn/copy và tạo cột từ DataFrame đã có sẵn các thống kê lịch sử. Nó **không** đo chi phí truy vấn hàng triệu sự kiện để tính `avg_amount_30d`.
- `model_fit_ms` là thời gian fit trên train, có thể dao động theo CPU, thư viện và số vòng hội tụ.
- `inference_ms_per_validation_batch` là thời gian dự đoán xác suất cho cả batch validation, không phải latency của một yêu cầu online.
- `feature_matrix_bytes` là kích thước ước lượng DataFrame đầu vào validation theo pandas, không bao gồm toàn bộ RAM của tiến trình, model, bản sao tạm hoặc cache.

Các phép đo ngắn trong môi trường chia sẻ có nhiễu. Benchmark triển khai cần nhiều lần lặp, warm-up, batch size và mức đồng thời đại diện, báo median/p95/p99, đồng thời đo CPU/RAM/I/O. Không dùng một lần chạy vài mili giây để khẳng định hiệu năng production.

## 7. Đánh giá từng đặc trưng và nhóm đặc trưng

### 7.1. Add-one-feature và ablation có kiểm soát

Sau khi baseline và manual chạy được, hãy thêm từng cột để biết cột nào tạo giá trị. Dùng **validation** để so sánh và lựa chọn:

```python
feature_sets = {
    "raw": RAW_COLS,
    "raw_plus_log_amount": RAW_COLS + ["log_amount"],
    "raw_plus_ratio": RAW_COLS + ["amount_vs_history"],
    "raw_plus_night": RAW_COLS + ["is_night"],
    "raw_plus_velocity_flag": RAW_COLS + ["high_velocity"],
    "all_manual": list(X_train_manual.columns),
}

ablation_rows = {}
for name, columns in feature_sets.items():
    model = make_model().fit(X_train_manual[columns], y_train)
    ablation_rows[name] = evaluate_model(
        model, X_validation_manual[columns], y_validation
    )

ablation_report = pd.DataFrame(ablation_rows).T
print(ablation_report[
    ["balanced_accuracy", "average_precision", "roc_auc", "f1"]
].round(4))
```

Đoạn này dùng cùng một split validation để so sánh các feature set. Không chọn cột cuối cùng bằng cách thử đi thử lại trên test. Hãy dùng validation/cross-validation để phát triển, khóa danh sách đặc trưng và ngưỡng, rồi mới đánh giá test cuối.

Nếu `amount_vs_history` giúp tăng average precision nhưng không tăng accuracy tại ngưỡng 0,5, nó vẫn có thể hữu ích cho việc xếp hạng cảnh báo. Ngược lại, nếu `high_velocity` chỉ cải thiện train mà không cải thiện validation, có thể nó đang quá khớp hoặc ngưỡng 4 không phù hợp.

### 7.2. Đánh giá test sau khi khóa lựa chọn

Sau khi đã chọn tập đặc trưng, tham số và ngưỡng bằng train/validation, mới ghép phần development để huấn luyện mô hình cuối và dùng test đúng một lần:

```python
# Ví dụ giả sử quyết định cuối cùng là giữ toàn bộ đặc trưng thủ công.
raw_final_train = pd.concat([raw_train, raw_validation])
y_final_train = pd.concat([y_train, y_validation])

X_final_train = make_manual_features(raw_final_train)
X_final_test = make_manual_features(raw_test)

final_model = make_model().fit(X_final_train, y_final_train)
final_test_metrics = evaluate_model(final_model, X_final_test, y_test)
print("Final test:", pd.Series(final_test_metrics).round(4))
```

Test chỉ được dùng để báo cáo hiệu năng cuối. Nếu kết quả test khiến ta quay lại đổi đặc trưng, ngưỡng hoặc mô hình, cần một tập đánh giá độc lập mới cho lần kiểm tra cuối tiếp theo.

### 7.3. Phân tích sai số theo nhóm

Một đặc trưng có thể cải thiện metric tổng nhưng làm một phân khúc xấu đi. Nên phân tích theo:

- Nhóm tài khoản mới/cũ.
- Nhóm giá trị giao dịch.
- Khung giờ hoặc ngày trong tuần.
- Nguồn dữ liệu và loại thiết bị.
- Tỷ lệ missing hoặc category mới.

Với mỗi nhóm, báo số mẫu, số dương, precision/recall hoặc MAE phù hợp. Không đưa ra kết luận chắc chắn từ nhóm quá nhỏ; xem thêm độ bất định và sự ổn định qua nhiều kỳ.

### 7.4. Tương quan và thông tin trùng lặp

Nếu `amount` và `log_amount` cùng xuất hiện, hai biến có quan hệ xác định. Chúng có thể giúp mô hình tuyến tính biểu diễn phi tuyến, nhưng làm hệ số riêng lẻ khó diễn giải do phụ thuộc mạnh. Với mô hình cây, phép biến đổi log có thể ít giá trị nếu cây đã tìm được ngưỡng tốt; cần đo thay vì giả định.

Nếu hai đặc trưng thủ công cùng dùng một nguồn dữ liệu và cùng biểu diễn một hiện tượng, hãy thử bỏ từng cột hoặc cả nhóm. Độ quan trọng của đặc trưng (*feature importance*) có thể chia sẻ giữa các biến tương quan; không diễn giải nó như đóng góp độc lập hoặc quan hệ nhân quả.

## 8. Giảm chi phí mà vẫn giữ giá trị đặc trưng

### 8.1. Tính trước (precompute) và cache

Thay vì truy vấn toàn bộ lịch sử mỗi khi có giao dịch, hệ thống có thể duy trì:

- Tổng tiền và số giao dịch trong cửa sổ lịch sử.
- Thời điểm giao dịch gần nhất.
- Bộ đếm giao dịch theo tài khoản/thiết bị.
- Trung bình hoặc phân vị lịch sử được cập nhật gia tăng.

Khi có giao dịch mới, cập nhật thống kê theo cửa sổ trượt hoặc lưu snapshot định kỳ. Cần xử lý sự kiện đến muộn, trùng lặp, sửa/hủy giao dịch và hết hạn cửa sổ. Một cache nhanh nhưng cũ có thể làm đặc trưng sai thời điểm; cần ghi **feature timestamp/last updated** và kiểm tra độ tươi.

### 8.2. Tính gia tăng thay vì tính lại

Với cửa sổ 30 ngày, có thể dùng hàng đợi sự kiện theo thời gian hoặc cấu trúc dữ liệu hỗ trợ thêm sự kiện mới và loại sự kiện hết cửa sổ. Tùy cách triển khai, cập nhật có thể gần \(O(1)\) cho mỗi sự kiện thay vì quét lại toàn bộ lịch sử. Nhưng tính gia tăng phức tạp hơn: cần idempotency, xử lý late-arriving events, đồng bộ và tái dựng khi có lỗi.

### 8.3. Chọn tính online hay offline

| Kiểu tính | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Online theo yêu cầu | Dữ liệu mới, phù hợp đặc trưng cần tức thời. | Có thể tăng latency, tải database và rủi ro timeout. |
| Batch định kỳ | Tính toán hiệu quả theo lô, dễ kiểm tra và tái tạo. | Có độ trễ; feature có thể cũ giữa hai lần chạy. |
| Streaming/incremental | Cập nhật gần thời gian thực, tránh quét lịch sử. | Khó vận hành, xử lý sự kiện trễ/trùng và khôi phục trạng thái. |
| Cache/feature store | Tách tính toán khỏi suy luận, tái sử dụng giữa model. | Tốn lưu trữ và cần đảm bảo feature đúng phiên bản/thời điểm. |

Không có lựa chọn luôn tốt nhất. Quyết định phụ thuộc SLA, độ tươi cần thiết, tải, khả năng chịu lỗi và chi phí vận hành.

### 8.4. Giảm độ rộng và chi phí mô hình

Nếu một đặc trưng không tạo giá trị biên hoặc chỉ trùng lặp thông tin, loại bỏ nó có thể giảm:

- Số phép tính và số cột truyền qua pipeline.
- Bộ nhớ ma trận và thời gian fit.
- Công sức giám sát nguồn dữ liệu.
- Rủi ro schema drift và lỗi triển khai.

Tuy nhiên, không nên giảm đặc trưng chỉ để giảm số cột nếu nó bảo vệ chất lượng ở một nhóm quan trọng. Cần xem **chi phí và metric theo nhóm**, không chỉ tổng thể.

## 9. Một khung quyết định giữ hay loại đặc trưng

Với mỗi đặc trưng thủ công, lập một thẻ đánh giá:

| Tiêu chí | Nội dung cần ghi |
| --- | --- |
| Giả thuyết | Vì sao đặc trưng có thể chứa tín hiệu? |
| Định nghĩa | Công thức, đơn vị, grain, cửa sổ và fallback. |
| Point-in-time | Dữ liệu nguồn có sẵn lúc dự đoán không? |
| Metric tăng thêm | \(\Delta\) metric trên validation/CV, theo nhóm và thời gian. |
| Độ ổn định | Kết quả có giữ qua fold, seed, kỳ dữ liệu và nhóm không? |
| Chi phí tính | Batch/online latency, CPU, I/O, số phép tính. |
| Chi phí lưu trữ | Byte/dòng, dung lượng, độ tươi và retention. |
| Chi phí mô hình | Fit time, inference time, RAM, độ phức tạp. |
| Bảo trì | Chủ sở hữu, phụ thuộc nguồn, kiểm thử và cách backfill. |
| Quyết định | Giữ, sửa, tính trước/cache, chỉ dùng offline hay loại. |

Một quy tắc thực dụng là chỉ giữ đặc trưng khi nó **có giả thuyết rõ, không leakage, cải thiện metric liên quan hoặc đáp ứng yêu cầu khác được xác định, và chi phí nằm trong ngân sách**. Nếu lợi ích chỉ xuất hiện trong một split hoặc một phân khúc rất nhỏ, cần thêm kiểm chứng.

### 9.1. Ví dụ bảng đánh đổi minh họa

Các số dưới đây là giả định để minh họa cách ra quyết định, không phải kết quả chạy mã ở phần 6:

| Đặc trưng | \(\Delta\) Average Precision | Chi phí tạo mỗi giao dịch (ước lượng) | Quyết định sơ bộ |
| --- | ---: | ---: | --- |
| `log_amount` | +0,006 | 0,01 ms | Có thể giữ: rẻ và có cải thiện. |
| `amount_vs_history` | +0,018 | 0,02 ms nếu lịch sử đã precompute; rất cao nếu truy vấn toàn bộ lịch sử online | Ưu tiên giữ nếu có feature store/cập nhật gia tăng; chưa triển khai truy vấn lịch sử đồng bộ. |
| `is_night` | +0,001 | 0,005 ms | Đánh giá thêm tính ổn định theo vùng/múi giờ; lợi ích nhỏ. |
| `high_velocity` | +0,009 | 0,01 ms nếu có bộ đếm; cao nếu đếm từ bảng sự kiện lớn mỗi request | Có thể giữ khi bộ đếm cập nhật đúng và đạt SLA. |

Không nên dùng \(\Delta\) AP trong bảng này để khẳng định hiệu quả kinh doanh nếu chưa quy đổi chi phí cảnh báo giả, bỏ sót và tác động can thiệp. Đây chỉ là ví dụ về việc **đặt giá trị và chi phí cạnh nhau**.

## 10. Các lỗi thường gặp khi đánh giá đặc trưng thủ công

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chọn đặc trưng theo trực giác rồi không kiểm chứng | Có thể tăng độ phức tạp mà không tăng chất lượng. | Viết giả thuyết và chạy add-one/ablation. |
| Đánh giá trên train | Overfit trông như cải thiện. | Dùng validation/CV và test độc lập. |
| Tính đặc trưng bằng dữ liệu tương lai | Leakage, metric cao giả. | Point-in-time join và kiểm tra availability time. |
| Chỉ báo accuracy | Bỏ qua lớp hiếm và chi phí sai lầm. | Dùng metric phù hợp với mục tiêu, kèm confusion matrix/PR. |
| Benchmark một lần trên máy cá nhân | Không phản ánh tải production. | Warm-up, lặp, p95/p99, batch và mức đồng thời thực tế. |
| Chỉ đo model inference | Bỏ sót chi phí feature lookup/compute. | Đo end-to-end từ đầu vào đến dự đoán. |
| Bỏ qua độ tươi của cache | Dùng thống kê lịch sử cũ hoặc sai cửa sổ. | Gắn timestamp, SLA cập nhật và kiểm tra stale feature. |
| Gộp nhiều đặc trưng rồi không ablation | Không biết cột nào có giá trị hay gây lỗi. | Thử từng cột/nhóm với cùng split. |
| Tối ưu một nhóm làm nhóm khác xấu đi | Metric tổng che sai số phân khúc. | Báo metric theo nhóm và kiểm tra độ bất định. |
| Không lưu phiên bản định nghĩa | Không tái tạo được kết quả huấn luyện/inference. | Version feature code, schema, nguồn và tham số. |

## 11. Bài tập tự luyện

### Đề bài

**Bài 1 — Định nghĩa đặc trưng.** Một chuyên gia đề xuất “mức giao dịch bất thường” bằng số tiền hiện tại chia cho trung bình 30 ngày. Hãy viết công thức, nêu đơn vị và ba điều cần xác nhận để tránh leakage hoặc chia cho 0.

**Bài 2 — Chọn metric.** Bài toán phát hiện gian lận có 1% mẫu dương. Một đặc trưng mới không đổi accuracy nhưng tăng recall ở cùng precision. Có thể kết luận đặc trưng vô ích không? Nên báo metric nào?

**Bài 3 — Add-one và ablation.** Baseline có AP 0,30; thêm đặc trưng A được 0,32; thêm B được 0,31; thêm cả A và B được 0,325. Hãy tính cải thiện tương ứng và giải thích vì sao không thể cộng \(0,02+0,01\) để dự đoán AP của mô hình có cả hai.

**Bài 4 — Chi phí online.** Đặc trưng tổng giao dịch 30 ngày cải thiện AP 0,02 nhưng cần quét toàn bộ bảng giao dịch mỗi lần dự đoán. Nêu ít nhất hai cách giảm chi phí và một rủi ro mới phát sinh.

**Bài 5 — Point-in-time.** Một giao dịch xảy ra lúc 10:00, nhưng sự kiện lịch sử dùng để tính `tx_count_1h` chỉ được ghi nhận lúc 10:05. Dự đoán tại 10:00 có được dùng sự kiện này không? Vì sao?

**Bài 6 — Benchmark.** Một đặc trưng làm inference nhanh hơn 2 ms trên laptop nhưng p99 tăng trên server. Hãy nêu các yếu tố cần kiểm tra trước khi quyết định.

**Bài 7 — Dữ liệu theo nhóm.** Đặc trưng mới tăng metric tổng nhưng giảm recall của nhóm tài khoản mới. Bạn sẽ báo cáo và kiểm tra gì trước khi triển khai?

**Bài 8 — Quyết định giữ feature.** Một đặc trưng cải thiện AP rất nhỏ, tốn 20 ms mỗi yêu cầu, phụ thuộc nguồn dữ liệu thường trễ và không ổn định theo tháng. Hãy đề xuất quyết định cùng điều kiện để xem xét lại.

### Gợi ý đối chiếu

1. Có thể dùng \(\text{amount}/(\text{avg\_amount}_{30d}+\epsilon)\), với \(\epsilon\) cùng đơn vị và dương. Xác nhận cửa sổ chỉ gồm lịch sử trước giao dịch; sự kiện đã được hệ thống ghi nhận trước thời điểm dự đoán; xử lý tài khoản chưa có lịch sử/mẫu số 0 theo quy tắc rõ.
2. Không. Accuracy có thể che lớp hiếm; tăng recall ở cùng precision là cải thiện có thể có giá trị. Báo precision, recall, F1, average precision/PR curve, số cảnh báo và chi phí sai lầm.
3. A tăng \(0,02\); B tăng \(0,01\); A+B tăng \(0,025\) so với baseline. Tác động không cộng tuyến tính do tương tác, thông tin trùng lặp và mô hình học lại trọng số.
4. Có thể duy trì bộ đếm/cửa sổ trượt cập nhật gia tăng, hoặc tính batch rồi lưu feature store/cache. Rủi ro gồm sự kiện đến muộn/trùng, cache cũ, đồng bộ sai và cần backfill khi lỗi.
5. Không. Dù event time trước hoặc gần mốc đó, hệ thống chỉ biết sự kiện lúc 10:05; dùng nó ở 10:00 là rò rỉ theo availability time.
6. Kiểm tra phần cứng, tải đồng thời, batch size, warm-up, cache, I/O/network, phiên bản thư viện, p50/p95/p99, thời gian feature lookup và phân bố request. Đo end-to-end trên môi trường server đại diện.
7. Báo số mẫu và nhãn dương của nhóm mới, recall/precision cùng khoảng bất định, xu hướng theo tháng, độ thiếu dữ liệu và thời điểm sẵn có. Kiểm tra feature có phụ thuộc lịch sử dài khiến tài khoản mới thiếu dữ liệu không; cân nhắc fallback hoặc metric theo nhóm trước khi quyết định.
8. Tạm loại hoặc chỉ tính offline/cache nếu có phương án khả thi; không đưa vào đường online khi chưa đáp ứng SLA và độ ổn định. Xem xét lại khi chứng minh được lợi ích bền vững, nguồn dữ liệu cập nhật đúng và chi phí nằm trong ngân sách.

## Ghi nhớ

- **Đặc trưng theo miền** chuyển kiến thức chuyên môn thành tín hiệu định lượng; phải có công thức, đơn vị, grain, cửa sổ và thời điểm sẵn có rõ ràng.
- **Giá trị dự đoán** được đo bằng cải thiện trên validation/CV và kiểm tra trên test độc lập; dùng add-one/ablation để xác định đóng góp biên.
- **Chi phí** gồm tạo đặc trưng, lưu trữ, huấn luyện, suy luận và bảo trì; đo cả end-to-end latency, p95/p99, throughput và RAM.
- **Một đặc trưng có ích vẫn có thể quá đắt hoặc không khả dụng đúng thời điểm**; cân nhắc precompute, cache, cập nhật gia tăng và độ tươi dữ liệu.
- Chỉ giữ đặc trưng khi lợi ích ổn định, không rò rỉ, phù hợp các phân khúc quan trọng và nằm trong ngân sách tính toán/vận hành.
