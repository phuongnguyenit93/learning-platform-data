# Đánh giá tuần tự bằng cách lưu dự đoán trước khi cập nhật mô hình và đối chiếu với nhãn đến trễ

## Mục tiêu học tập

Trong chương **Hàm mục tiêu và tối ưu** của module **AI_MACHINE_LEARNING**, một mô hình có thể phát dự đoán tại thời điểm hiện tại nhưng nhãn đúng chỉ xuất hiện sau vài phút, vài ngày hoặc thậm chí vài tuần. Ví dụ, hệ thống phát hiện gian lận chỉ biết giao dịch có thực sự gian lận sau khi điều tra; mô hình dự báo nhu cầu chỉ biết doanh số cuối ngày sau khi ngày kết thúc và dữ liệu được đối soát.

Nếu chờ nhãn rồi chạy lại mô hình hiện tại trên dữ liệu cũ, kết quả đó không còn là dự đoán mà hệ thống đã thực sự đưa ra. Đánh giá tuần tự (prequential evaluation) giải quyết vấn đề bằng cách lưu dự đoán ngay khi phát sinh, sau đó ghép nhãn đến trễ vào đúng dự đoán đã lưu để tính loss.

Sau bài học, bạn có thể:

1. Giải thích prequential evaluation, progressive validation và quy trình test-then-train.
2. Phân biệt prediction time, target time, label availability time và model update time.
3. Thiết kế prediction log bất biến để lưu đầu ra đúng như mô hình đã phát.
4. Ghép nhãn đến trễ với dự đoán bằng định danh mẫu thay vì ghép gần đúng theo timestamp.
5. Tính loss khi nhãn đến, trước khi dùng nhãn đó để cập nhật mô hình.
6. Xử lý nhãn đến không đúng thứ tự, nhãn trùng lặp, nhãn bị sửa và nhãn chưa trưởng thành.
7. Theo dõi metric theo prediction cohort, label maturity và độ phủ nhãn.
8. Nhận diện selection bias khi chỉ các nhãn đến sớm được dùng để tính metric.
9. Phân biệt thứ tự dự đoán, thứ tự nhãn đến và thứ tự cập nhật mô hình.
10. Thiết kế online metrics, rolling windows, baseline và kiểm tra drift.
11. Cài đặt một evaluator đơn giản bằng Python cho bài toán hồi quy có delayed labels.

**Ý tưởng cốt lõi:** Khi mô hình phát dự đoán, hãy lưu nguyên dự đoán đó cùng thời điểm, model version và feature snapshot. Khi nhãn đã sẵn sàng, tính loss bằng chính dự đoán đã lưu; sau đó mới quyết định có cập nhật mô hình bằng cặp feature-label này hay không. Việc cập nhật mô hình không được viết lại lịch sử dự đoán.

## 1. Vì sao cần đánh giá tuần tự?

### 1.1. Đánh giá offline thông thường

Trong quy trình supervised learning offline, ta thường có tập dữ liệu gồm feature \(x_i\) và label \(y_i\). Mô hình tạo dự đoán:

\[
\hat y_i=f_\theta(x_i).
\]

Sau đó so sánh \(\hat y_i\) với \(y_i\) để tính loss:

\[
L_i=\ell(y_i,\hat y_i).
\]

Cách này phù hợp khi nhãn đã có đầy đủ trước khi đánh giá. Nhưng với hệ thống đang hoạt động, nhãn có thể chưa tồn tại ở thời điểm mô hình phát dự đoán.

### 1.2. Nhãn đến trễ là tình huống phổ biến

Ví dụ:

- Giao dịch được chấm điểm ngay, nhưng kết luận gian lận chỉ có sau quá trình điều tra.
- Người dùng nhìn thấy đề xuất hôm nay, nhưng hành vi mua hàng chỉ được xác nhận vài ngày sau.
- Mô hình dự báo lượng bán theo giờ, nhưng dữ liệu bán hàng phải chờ đồng bộ và đối soát.
- Mô hình dự báo khách hàng rời bỏ, nhưng nhãn churn cần chờ hết cửa sổ quan sát.
- Hệ thống dự báo lỗi thiết bị, nhưng nhãn lỗi thật chỉ được xác nhận sau kiểm tra kỹ thuật.

Tại thời điểm dự đoán, hệ thống biết \(x_i\) nhưng chưa biết \(y_i\). Vì vậy, không thể tính loss thật ngay lập tức.

### 1.3. Nguy cơ khi chạy lại mô hình hiện tại trên dữ liệu cũ

Giả sử tại 09:00 mô hình phiên bản 12 dự đoán nhu cầu là 120. Sau đó mô hình được cập nhật thành phiên bản 13. Khi nhãn thật đến lúc 15:00, nếu ta chạy lại phiên bản 13 trên feature cũ và nhận dự đoán 128, thì 128 không phải dự đoán mà hệ thống đã đưa ra lúc 09:00.

Đánh giá bằng 128 sẽ trả lời câu hỏi giả định: “Mô hình mới hiện tại sẽ dự đoán thế nào trên dữ liệu cũ?”. Nó không trả lời câu hỏi vận hành: “Mô hình đã dự đoán đúng đến đâu khi ra quyết định lúc 09:00?”.

Để đánh giá đúng, phải so sánh nhãn với giá trị 120 đã lưu.

## 2. Prequential evaluation là gì?

### 2.1. Progressive validation

Prequential evaluation còn được gọi là progressive validation hoặc test-then-train trong bối cảnh học tuần tự.

Với mỗi mẫu đến theo thời gian:

1. Dùng mô hình hiện tại để dự đoán.
2. Lưu dự đoán và thông tin cần thiết.
3. Khi nhãn có sẵn, tính loss của dự đoán đã lưu.
4. Sau khi chấm điểm, dùng mẫu đã có nhãn để cập nhật mô hình nếu quy trình học cho phép.
5. Tiếp tục xử lý mẫu tiếp theo.

Thứ tự này giúp mỗi dự đoán được đánh giá bằng mô hình đã tồn tại trước khi nhãn tương ứng được dùng để học.

### 2.2. Test-then-train khi nhãn có ngay

Nếu nhãn có sẵn ngay sau dự đoán, quy trình đơn giản:

\[
\text{Predict}\rightarrow\text{Score}\rightarrow\text{Update}.
\]

Mẫu hiện tại được kiểm tra trước khi mô hình học từ chính mẫu đó. Đây là điểm quan trọng để tránh đánh giá một mẫu bằng mô hình vừa được huấn luyện trên nhãn của mẫu ấy.

### 2.3. Delayed prequential evaluation

Nếu nhãn đến trễ, quy trình được tách thành hai sự kiện:

**Khi dự đoán phát sinh:**

\[
\hat y_i=f_{\theta_{v_i}}(x_i).
\]

Lưu \(\hat y_i\), feature snapshot \(x_i\), model version \(v_i\) và các timestamp cần thiết.

**Khi nhãn đến:**

\[
L_i=\ell(y_i,\hat y_i).
\]

Tính loss bằng dự đoán đã lưu. Sau đó, nếu mẫu đủ điều kiện, cập nhật mô hình:

\[
\theta_{\mathrm{new}}
=
Update(\theta_{\mathrm{current}},x_i,y_i).
\]

Mô hình được cập nhật có thể không còn là phiên bản đã tạo dự đoán ban đầu. Điều đó là bình thường: prediction log giữ lại lịch sử, còn model state tiếp tục tiến lên.

### 2.4. Hai luồng sự kiện

Có thể hình dung hai luồng độc lập:

- **Prediction stream:** request đến, feature snapshot được tạo, mô hình phát dự đoán và prediction record được lưu.
- **Label stream:** nhãn được xác nhận, hệ thống tìm prediction record tương ứng, tính metric và phát sinh một sự kiện đủ điều kiện để cập nhật mô hình.

Một mẫu có thể nằm trong trạng thái pending giữa hai luồng. Pending không có nghĩa là dự đoán sai hoặc nhãn âm; chỉ có nghĩa là chưa thể chấm điểm.

## 3. Phân biệt các mốc thời gian

### 3.1. Prediction time

Prediction time là thời điểm mô hình thực sự phát dự đoán. Không nên chỉ dùng thời điểm dữ liệu được ghi vào warehouse nếu hai thời điểm khác nhau.

### 3.2. Target time

Target time là thời điểm hoặc khoảng thời gian mà dự đoán hướng đến.

Ví dụ, dự đoán được phát lúc 09:00 nhưng nhắm đến doanh số trong khoảng 10:00–11:00. Target window kết thúc lúc 11:00.

### 3.3. Label availability time

Label availability time là thời điểm nhãn đã đủ hoàn chỉnh và có thể được sử dụng để đánh giá hoặc huấn luyện.

Nó có thể muộn hơn target end time vì:
- Dữ liệu nguồn đồng bộ chậm.
- Hệ thống cần đối soát.
- Điều tra cần thời gian.
- Cửa sổ attribution chưa kết thúc.
- Nhãn phải qua kiểm duyệt hoặc xác nhận.

### 3.4. Model update time

Model update time là thời điểm mẫu có nhãn thực sự được dùng để cập nhật model state. Nó thường bằng hoặc sau label availability time vì còn bước kiểm tra, xếp hàng, huấn luyện và triển khai.

### 3.5. Bảng timestamp

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Feature event time | Dữ liệu mô tả sự kiện nào | Giao dịch lúc 08:58 |
| Feature availability time | Feature sẵn sàng khi nào | Feature store cập nhật 08:59 |
| Prediction time | Mô hình phát dự đoán | 09:00 |
| Target time/window | Kết quả dự đoán hướng tới | 10:00–11:00 |
| Label availability time | Nhãn đủ điều kiện sử dụng | 11:20 |
| Scoring time | Hệ thống tính loss | 11:21 |
| Model update time | Mô hình học từ nhãn | 11:22 |

Cần lưu timezone nhất quán, thường dùng UTC trong hệ thống phân tán. Nếu timestamp chỉ có độ phân giải đến phút, phải xác định thứ tự xử lý khi prediction và label có cùng timestamp.

## 4. Prediction log phải được lưu trước khi biết nhãn

### 4.1. Nội dung tối thiểu của prediction record

Một prediction record nên có:

| Trường | Mục đích |
| --- | --- |
| prediction_id | Định danh duy nhất cho một lần dự đoán |
| entity_id | Đối tượng được dự đoán |
| prediction_time | Thời điểm mô hình phát dự đoán |
| target_start / target_end | Thời gian mục tiêu hoặc cửa sổ mục tiêu |
| horizon | Khoảng dự báo |
| model_version | Phiên bản mô hình đã phát dự đoán |
| feature_version | Phiên bản logic tạo feature |
| feature_snapshot_ref | Tham chiếu tới feature snapshot đã dùng |
| prediction | Giá trị hoặc phân phối dự đoán |
| decision | Quyết định thực tế nếu có threshold hoặc policy |
| request_context | Thông tin cần để phân nhóm và replay |

Đối với phân loại xác suất, cần lưu vector xác suất hoặc score thô. Nếu chỉ lưu nhãn lớp sau threshold, ta không thể tính lại log loss, Brier score hoặc đánh giá calibration.

### 4.2. Vì sao cần lưu feature snapshot?

Để cập nhật online sau khi nhãn đến, hệ thống có thể cần feature vector tại thời điểm dự đoán. Nếu chỉ lưu entity ID rồi truy vấn feature store hiện tại, các giá trị có thể đã thay đổi.

Ví dụ:
- Số dư tài khoản thay đổi.
- Tồn kho được cập nhật.
- Lịch khuyến mãi được sửa.
- Một feature aggregate được tính lại từ dữ liệu đến trễ.

Nếu dùng feature mới để cập nhật cho một dự đoán cũ, mô hình sẽ học từ một cặp \(x,y\) khác với cặp dữ liệu đã tạo dự đoán. Vì vậy, hãy lưu feature snapshot hoặc một tham chiếu bất biến có thể truy xuất đúng phiên bản.

### 4.3. Lịch sử dự đoán là bất biến

Khi nhãn đến, không ghi đè dự đoán ban đầu bằng dự đoán của model mới. Có thể lưu score, label và trạng thái xử lý trong bảng outcome riêng, nhưng prediction record cần giữ nguyên.

Cấu trúc dữ liệu có thể gồm:

- Prediction ledger: một dòng cho mỗi prediction_id, không sửa prediction output.
- Label ledger: các sự kiện nhãn và phiên bản nhãn.
- Evaluation ledger: loss, metric và trạng thái chấm điểm.
- Training/update ledger: mẫu nào đã được dùng để cập nhật model, lúc nào và phiên bản nào.

Tách các ledger giúp truy vết và sửa lỗi mà không phá lịch sử.

## 5. Ghép nhãn đến trễ với đúng dự đoán

### 5.1. Dùng prediction_id

Khi phát dự đoán, tạo prediction_id duy nhất và truyền nó qua hệ thống nghiệp vụ hoặc analytics. Khi nhãn được xác nhận, nguồn nhãn trả lại đúng prediction_id.

Ghép theo prediction_id an toàn hơn ghép theo:
- Entity ID đơn lẻ.
- Timestamp gần nhất.
- Ngày hoặc giờ.
- Thứ tự dòng trong file.

Một entity có thể được dự đoán nhiều lần. Một timestamp có thể chứa nhiều request. Vì vậy, entity ID hoặc timestamp thường không đủ để xác định duy nhất dự đoán.

### 5.2. Một entity, nhiều horizon và nhiều lần dự đoán

Giả sử cùng một cửa hàng được dự báo:
- 09:00 cho target 10:00.
- 09:30 cho target 10:30.
- 09:45 cho target 10:00 bằng một request mới.

Ba dự đoán có thể nhắm đến cùng entity hoặc target time nhưng có origin khác nhau. Chúng phải có prediction_id riêng.

Nếu nhãn doanh số 10:00 được dùng để chấm nhiều forecast origin, cần liên kết cùng label với các prediction record tương ứng theo định nghĩa target. Không được gộp các dự đoán thành một dòng rồi mất horizon.

### 5.3. Kiểm tra tính hợp lệ khi ghép

Khi label event đến:
- prediction_id phải tồn tại.
- Nhãn phải thuộc đúng target và entity.
- Label availability time không được trước prediction time nếu quy trình không cho phép.
- Label version phải hợp lệ.
- Nhãn phải đạt điều kiện maturity của target.
- Một prediction không được chấm lặp do event duplicate.

Nếu không tìm thấy prediction record, đưa vào hàng đợi lỗi hoặc dead-letter queue để điều tra. Không ghép nhãn vào một dự đoán “gần giống” chỉ để hoàn tất metric.

### 5.4. Join bằng pandas

Ví dụ hai bảng đã được tạo từ prediction log và label event log:

~~~python
import pandas as pd

predictions = pd.DataFrame({
    "prediction_id": ["P101", "P102", "P103"],
    "entity_id": ["S1", "S1", "S2"],
    "prediction_time": pd.to_datetime([
        "2026-06-12 09:00:00+00:00",
        "2026-06-12 09:30:00+00:00",
        "2026-06-12 09:45:00+00:00",
    ], utc=True),
    "model_version": ["v12", "v12", "v13"],
    "y_pred": [120.0, 128.0, 75.0],
})

labels = pd.DataFrame({
    "prediction_id": ["P101", "P103"],
    "label_available_at": pd.to_datetime([
        "2026-06-12 11:20:00+00:00",
        "2026-06-12 12:10:00+00:00",
    ], utc=True),
    "y_true": [135.0, 70.0],
})

scored = predictions.merge(
    labels,
    on="prediction_id",
    how="inner",
    validate="one_to_one",
)

scored["absolute_error"] = (
    scored["y_true"] - scored["y_pred"]
).abs()

print(scored)
~~~

P102 chưa có nhãn nên không xuất hiện trong bảng đã chấm. Nó vẫn nằm trong prediction ledger ở trạng thái pending; không được loại bỏ khỏi thống kê coverage.

### 5.5. Không dùng as-of join để đoán nhãn

As-of join phù hợp với việc chọn phiên bản feature có sẵn trước một thời điểm. Nhãn phải ghép theo định danh của prediction hoặc quan hệ nghiệp vụ chính xác. Ghép nhãn theo timestamp gần nhất có thể gắn kết quả của một request khác vào dự đoán hiện tại.

## 6. Trình tự chấm điểm và cập nhật mô hình

### 6.1. Score trước, update sau

Khi một nhãn đã sẵn sàng:

1. Tìm prediction record gốc.
2. Kiểm tra nhãn và phiên bản nhãn.
3. Tính loss bằng prediction output đã lưu.
4. Ghi evaluation event.
5. Kiểm tra mẫu có đủ điều kiện training không.
6. Nếu đủ điều kiện, cập nhật mô hình bằng feature snapshot và label.
7. Ghi model update event và model version mới.

Thứ tự này bảo đảm nhãn không được dùng để huấn luyện trước khi dự đoán tương ứng được đánh giá.

### 6.2. Cập nhật mô hình không sửa metric cũ

Giả sử prediction P101 được tạo bằng model v12. Khi label đến, loss được tính bằng output của v12. Sau đó, mẫu P101 có thể được dùng để tạo model v13.

Nếu P104 được phát sau khi v13 đã cập nhật và triển khai, P104 sẽ lưu model version v13. Metric của P101 vẫn gắn với dự đoán v12.

### 6.3. Khi có nhiều nhãn đến cùng lúc

Nếu nhiều label events được xử lý trong một batch:
- Tính score cho tất cả dự đoán gốc.
- Xác định thứ tự cập nhật mô hình.
- Cập nhật theo quy trình production đã chọn.
- Ghi rõ model version trước và sau batch.

Nếu mô hình online nhạy với thứ tự mẫu, cập nhật batch có thể khác cập nhật tuần tự. Cần đánh giá theo đúng cách serving và training thực tế sẽ vận hành.

### 6.4. Không cập nhật bằng nhãn chưa trưởng thành

Một nhãn tạm thời có thể chưa phản ánh kết quả cuối:
- Giao dịch có thể bị hoàn tiền.
- Fraud investigation có thể thay đổi kết luận.
- Conversion window có thể chưa kết thúc.
- Doanh số có thể chưa đối soát.

Cần định nghĩa label status như provisional, mature, finalized hoặc corrected. Chỉ dùng phiên bản nhãn được phép cho scoring và training theo chính sách đã thống nhất.

## 7. Nhãn đến không đúng thứ tự

### 7.1. Prediction order và label arrival order khác nhau

Giả sử:
- P1 được dự đoán lúc 09:00, nhãn đến lúc 15:00.
- P2 được dự đoán lúc 09:05, nhãn đến lúc 10:00.

Label P2 đến trước P1 dù prediction P1 được phát trước. Đây là out-of-order feedback.

Prediction log vẫn sắp theo prediction time. Evaluation có thể cập nhật khi mỗi label đến. Nhưng model training cần quyết định thứ tự cập nhật.

### 7.2. Cập nhật theo label arrival order

Đây là lựa chọn tự nhiên nếu hệ thống production học ngay khi nhãn đến.

Ưu điểm:
- Mô phỏng chính xác dữ liệu mà online learner thực sự nhận được.
- Không cần chờ các nhãn chậm hơn.
- Giảm độ trễ cập nhật.

Hạn chế:
- Mẫu target cũ có thể được học sau mẫu target mới.
- Kết quả phụ thuộc độ trễ và thứ tự event.
- Nếu label delay liên quan đến outcome, thứ tự cập nhật có thể tạo bias.

Nếu production dùng arrival order, evaluation nên mô phỏng arrival order để phản ánh hành vi thật.

### 7.3. Cập nhật theo event time hoặc target time

Một hệ thống khác có thể buffer label và cập nhật theo thứ tự target time. Điều này có thể hữu ích khi thuật toán cần thứ tự thời gian, nhưng phải chấp nhận:
- Chờ nhãn đến trễ nhất trong buffer.
- Tăng update latency.
- Có chính sách timeout khi một nhãn không bao giờ đến.
- Quy tắc xử lý event đến muộn sau khi watermark đã tiến qua.

Không nên âm thầm đổi thứ tự cập nhật trong backtest nếu production không làm như vậy.

### 7.4. Tách thứ tự chấm điểm và thứ tự học

Loss của mỗi prediction có thể được tính độc lập khi nhãn đến. Thứ tự chấm điểm không nhất thiết phải giống thứ tự training update.

Ví dụ, P2 có nhãn trước nên được chấm trước. P1 có nhãn sau nên được chấm sau. Nếu model update policy dùng event-time ordering, P2 có thể được lưu trong buffer và chưa dùng để cập nhật cho đến khi P1 hoặc các mẫu trước đó đã sẵn sàng.

Cần lưu rõ trạng thái:
- prediction emitted.
- label pending.
- label received.
- scored.
- eligible for training.
- queued for update.
- trained.
- rejected or corrected.

## 8. Nhãn chưa đến và selection bias

### 8.1. Chưa có nhãn không đồng nghĩa nhãn âm

Nếu một giao dịch chưa được xác nhận gian lận, không thể mặc định là không gian lận. Nếu một người dùng chưa mua hàng trong 24 giờ nhưng attribution window là 7 ngày, không thể gán nhãn negative ngay.

Nhãn chưa đến phải được xem là pending hoặc censored theo định nghĩa bài toán.

### 8.2. Resolved labels có thể không đại diện cho toàn bộ mẫu

Giả sử nhãn gian lận được xác nhận nhanh hơn ở các giao dịch có dấu hiệu rõ. Nếu chỉ tính metric trên những nhãn đã đến, metric có thể thiên về nhóm dễ xác nhận.

Tương tự:
- Conversion có thể đến sớm ở khách hàng mua ngay.
- Khiếu nại phức tạp có thể mất nhiều ngày để xác minh.
- Các nhóm thiết bị khác nhau có thời gian đồng bộ telemetry khác nhau.

Vì vậy, tập nhãn đã resolved có thể không phải mẫu ngẫu nhiên của toàn bộ prediction stream.

### 8.3. Theo dõi label coverage và maturity

Ngoài metric chất lượng, cần báo cáo:

\[
LabelCoverage=
\frac{\text{số prediction đã có nhãn hợp lệ}}
{\text{tổng prediction thuộc cohort}}.
\]

Có thể theo dõi thêm:
- Median label delay.
- P90/P95 label delay.
- Tỷ lệ pending theo tuổi prediction.
- Tỷ lệ label missing hoặc expired.
- Coverage theo entity group, model version, horizon và thời gian.
- Tỷ lệ nhãn bị sửa sau khi finalized.

Metric trên cohort chỉ nên được xem là ổn định khi coverage và maturity đạt tiêu chí đã định nghĩa.

### 8.4. Chọn maturity window

Ví dụ một bài toán churn cần 30 ngày để xác nhận nhãn. Có thể chỉ so sánh các prediction cohort đã đủ 30 ngày cộng với độ trễ xử lý thường gặp.

Không nên so sánh cohort hôm qua (đa số nhãn chưa đến) với cohort tháng trước (nhãn gần như đầy đủ) mà không công bố coverage.

### 8.5. Censoring và weighting

Nếu label delay phụ thuộc vào đặc điểm mẫu, có thể cân nhắc:
- Phân tích riêng nhóm có nhãn nhanh/chậm.
- Đợi cohort trưởng thành đủ lâu.
- Ước lượng xác suất nhãn được quan sát và dùng inverse-probability weighting nếu giả định được biện minh.
- Dùng survival analysis hoặc phương pháp censoring phù hợp khi thời gian đến sự kiện là một phần của bài toán.

Weighting không tự sửa được mọi bias. Nếu xác suất quan sát nhãn phụ thuộc vào outcome chưa quan sát mà không có biến giải thích đủ tốt, kết quả vẫn có thể sai lệch.

## 9. Tính metric tuần tự

### 9.1. Regression metrics

Với \(N\) dự đoán đã có nhãn:

\[
MAE=
\frac{1}{N}\sum_{i=1}^{N}|y_i-\hat y_i|.
\]

\[
MSE=
\frac{1}{N}\sum_{i=1}^{N}(y_i-\hat y_i)^2.
\]

\[
RMSE=\sqrt{MSE}.
\]

Khi nhãn đến, cập nhật:
- Số mẫu đã chấm \(N\).
- Tổng absolute error.
- Tổng squared error.

Không nên lấy trung bình các RMSE theo batch mà không cân theo số mẫu; hãy cộng squared errors và counts rồi tính RMSE từ tổng.

### 9.2. Classification metrics

Nếu mô hình lưu xác suất \(p_i\), có thể tính log loss:

\[
LogLoss=
-\frac{1}{N}\sum_i
[y_i\log p_i+(1-y_i)\log(1-p_i)].
\]

Brier score:

\[
Brier=
\frac{1}{N}\sum_i(p_i-y_i)^2.
\]

Accuracy, precision, recall và F1 cần decision threshold hoặc rule đã được lưu tại prediction time. Nếu threshold thay đổi sau này, không được áp threshold mới vào lịch sử rồi gọi đó là quyết định mô hình đã thực hiện.

ROC-AUC và PR-AUC cần tập hợp các prediction scores cùng nhãn; có thể tính theo cohort/window thay vì cập nhật đơn giản bằng một tổng scalar.

### 9.3. Lưu raw score và decision

Với phân loại, prediction record nên giữ:
- Probability hoặc raw score.
- Predicted class.
- Threshold/policy version.
- Decision cuối cùng.
- Model version.

Khi nhãn đến, log loss và Brier score dùng raw probability. Decision metrics dùng decision đã phát ra. Hai loại đánh giá trả lời câu hỏi khác nhau.

### 9.4. Rolling và cumulative metrics

Có thể theo dõi:
- Cumulative MAE từ đầu kỳ.
- MAE trên cửa sổ 7 ngày hoặc 1.000 nhãn gần nhất.
- EWMA loss để nhạy với thay đổi gần đây.
- Metric theo model version hoặc nhóm entity.

Cumulative metric ổn định hơn nhưng có thể che giấu drift mới. Rolling metric nhạy hơn nhưng biến động lớn khi số nhãn ít.

### 9.5. Metric theo prediction cohort và label arrival cohort

Hai cách phân nhóm có ý nghĩa khác nhau:

- **Prediction cohort:** nhóm theo thời điểm mô hình phát dự đoán. Dùng để đánh giá chất lượng các dự đoán được tạo trong một giai đoạn.
- **Label arrival cohort:** nhóm theo thời điểm nhãn đến. Dùng để vận hành pipeline, theo dõi throughput và độ trễ feedback.

Không nên dùng label arrival cohort thay cho prediction cohort khi đánh giá drift của model, vì độ trễ nhãn có thể thay đổi theo thời gian hoặc nhóm mẫu.

## 10. Theo dõi metric khi nhãn đến dần

### 10.1. Pending queue

Mỗi prediction chưa có nhãn được giữ trong pending store với:
- prediction_id.
- prediction_time.
- target window.
- model version.
- feature snapshot reference.
- label due time hoặc maturity deadline.
- trạng thái xử lý.

Pending store cần có chính sách retention, retry và expiration. Không nên giữ vô hạn những bản ghi không bao giờ có nhãn.

### 10.2. Idempotency

Một label event có thể được gửi lại do retry hoặc lỗi mạng. Nếu xử lý lặp, metric và model có thể bị cập nhật hai lần.

Dùng idempotency key, chẳng hạn prediction_id kết hợp label_version và event type. Chỉ một sự kiện hợp lệ được phép tạo score hoặc training update theo chính sách.

### 10.3. Label revisions

Một nhãn có thể thay đổi:
- Provisional thành finalized.
- Negative thành positive sau điều tra.
- Giá trị target được điều chỉnh sau đối soát.

Không ghi đè âm thầm label cũ. Lưu label version, status, source và availability time. Quy định rõ:
- Metric chính dùng nhãn provisional hay finalized?
- Khi nhãn được sửa, metric lịch sử có được tính lại không?
- Mô hình có được học lại từ correction không?
- Nếu đã học từ nhãn cũ, cần rollback, correction update hay chờ retraining?

Cách xử lý phụ thuộc thuật toán và khả năng unlearn. Một lần partial_fit thường không thể tự xóa ảnh hưởng của nhãn cũ.

### 10.4. Watermark và timeout

Trong stream processing, watermark biểu diễn mốc mà hệ thống tạm coi phần lớn event time trước đó đã đến. Watermark không chứng minh rằng sẽ không còn event muộn.

Có thể đặt:
- Maturity window.
- Grace period cho late labels.
- Timeout chuyển sang expired/unresolved.
- Quy trình mở lại cohort nếu label correction đến sau.

Báo cáo phải phân biệt expired do hết thời gian chờ với negative label.

## 11. Phân tích drift và thay đổi chất lượng

### 11.1. Drift chỉ được nhìn thấy khi có feedback

Feature distribution có thể thay đổi ngay khi dữ liệu đến, nhưng chất lượng dự đoán chỉ được xác nhận khi nhãn xuất hiện.

Vì vậy, cần hai lớp monitoring:
- Data/feature monitoring: missingness, distribution, freshness, schema, out-of-range.
- Outcome monitoring: loss, calibration, error rate, cost theo prediction cohort khi nhãn trưởng thành.

### 11.2. Độ trễ feedback tạo độ trễ phát hiện drift

Nếu nhãn đến sau 14 ngày, metric outcome cũng chậm khoảng thời gian đó. Không nên diễn giải metric đang ổn định trên nhãn cũ là bằng chứng model hiện tại vẫn tốt.

Có thể dùng leading indicators như feature drift hoặc proxy metrics, nhưng phải ghi rõ chúng không thay thế ground-truth loss.

### 11.3. So sánh model versions

Để so sánh v12 và v13:
- Dùng cùng prediction cohort hoặc các cohort tương đương.
- Dùng cùng label definition và label version.
- Báo cáo coverage và label maturity.
- Tách metric theo horizon và entity group.
- Nếu có thể, chạy shadow prediction song song để tạo cặp dự đoán trên cùng request.

Nếu hai model được triển khai ở các thời điểm khác nhau, khác biệt metric có thể do mùa vụ hoặc phân phối dữ liệu, không chỉ do model version.

### 11.4. Paired evaluation

Khi hai model cùng dự đoán một request, lưu hai prediction records liên kết cùng sample. Khi label đến, tính loss cho cả hai trên cùng nhãn.

Với regression, có thể phân tích chênh lệch:

\[
\Delta_i=
\ell(y_i,\hat y_i^{(A)})
-
\ell(y_i,\hat y_i^{(B)}).
\]

Trung bình \(\Delta_i\) dương nghĩa là model B có loss thấp hơn model A trên cohort đó theo quy ước dấu trên. Paired comparison giảm ảnh hưởng của việc hai model được đánh giá trên những mẫu khác nhau.

## 12. Ví dụ theo dòng thời gian

Một mô hình dự báo nhu cầu được dùng tại cửa hàng:

| Thời điểm | Sự kiện | Model version | Hành động |
| --- | --- | --- | --- |
| 09:00 | Request P101 | v12 | Dự đoán 120, lưu prediction record |
| 09:05 | Request P102 | v12 | Dự đoán 90, lưu prediction record |
| 10:00 | Nhãn P102 đến | v12 hiện hành | Chấm P102 bằng dự đoán 90, sau đó cập nhật model |
| 10:02 | Cập nhật hoàn tất | v13 | Ghi model update event |
| 11:20 | Nhãn P101 đến | v13 hiện hành | Chấm P101 bằng dự đoán 120, sau đó cập nhật model |
| 11:22 | Cập nhật hoàn tất | v14 | Ghi model update event |
| 11:30 | Request P103 | v14 | Dự đoán bằng v14 và lưu record mới |

P102 được dự đoán sau P101 nhưng có nhãn trước. Việc P102 cập nhật model trước P101 là hợp lệ nếu production học theo label arrival order. Tuy nhiên, P101 vẫn được chấm bằng 120 từ model v12.

Nếu chạy v14 trên feature của P101 và nhận 126, giá trị 126 không được thay thế 120 trong evaluation log.

## 13. Cài đặt delayed prequential evaluation bằng Python

Ví dụ dưới đây minh họa hồi quy online. Mô hình phát dự đoán, lưu output cùng feature vector và model version; khi nhãn đến, evaluator tính loss trước rồi mới gọi partial_fit.

### 13.1. Khởi tạo online model

~~~python
import numpy as np
from sklearn.linear_model import SGDRegressor

# Warm-up data must already have valid labels.
X_warmup = np.array([
    [1.0, 10.0],
    [2.0, 12.0],
    [3.0, 15.0],
])

y_warmup = np.array([20.0, 24.0, 30.0])

model = SGDRegressor(
    random_state=7,
    max_iter=1000,
    tol=1e-3,
)

model.fit(X_warmup, y_warmup)
~~~

Mô hình được warm-up bằng dữ liệu có nhãn hợp lệ. Trong hệ thống thực tế, cần lưu version và cấu hình của model khởi tạo.

### 13.2. Evaluator lưu prediction trước khi nhận nhãn

~~~python
import pandas as pd

class DelayedPrequentialEvaluator:
    def __init__(self, model, initial_version="v1"):
        self.model = model
        self.model_version = initial_version

        # Immutable prediction outputs.
        self.prediction_log = {}

        # Feature snapshots retained until labels arrive.
        self.pending_features = {}

        # Append-only scored outcomes.
        self.outcomes = []
        self.model_updates = []
        self.processed_label_events = set()

        self.absolute_error_sum = 0.0
        self.squared_error_sum = 0.0
        self.scored_count = 0

    def predict(
        self,
        prediction_id,
        entity_id,
        features,
        prediction_time,
        target_time,
    ):
        if prediction_id in self.prediction_log:
            raise ValueError("prediction_id already exists")

        prediction_time = pd.Timestamp(prediction_time)
        target_time = pd.Timestamp(target_time)
        if prediction_time.tzinfo is None or target_time.tzinfo is None:
            raise ValueError("timestamps must be timezone-aware")
        prediction_time = prediction_time.tz_convert("UTC")
        target_time = target_time.tz_convert("UTC")

        x = np.asarray(features, dtype=float).reshape(1, -1).copy()

        y_pred = float(self.model.predict(x)[0])

        # Freeze the prediction and its serving context.
        self.prediction_log[prediction_id] = {
            "prediction_id": prediction_id,
            "entity_id": entity_id,
            "prediction_time": prediction_time,
            "target_time": target_time,
            "model_version": self.model_version,
            "y_pred": y_pred,
        }

        self.pending_features[prediction_id] = x

        return self.prediction_log[prediction_id].copy()

    def on_label(
        self,
        prediction_id,
        y_true,
        label_available_time,
        label_version="final-v1",
    ):
        event_key = (prediction_id, label_version)
        label_available_time = pd.Timestamp(label_available_time)
        if label_available_time.tzinfo is None:
            raise ValueError("label_available_time must be timezone-aware")
        label_available_time = label_available_time.tz_convert("UTC")

        if event_key in self.processed_label_events:
            raise ValueError("duplicate label event")

        if prediction_id not in self.prediction_log:
            raise KeyError("no matching prediction record")

        if prediction_id not in self.pending_features:
            raise ValueError("prediction has already been resolved")

        prediction = self.prediction_log[prediction_id]

        if label_available_time < prediction["prediction_time"]:
            raise ValueError("label arrived before prediction time")

        error = float(y_true) - prediction["y_pred"]
        absolute_error = abs(error)
        squared_error = error ** 2

        # Score the original saved prediction first.
        self.absolute_error_sum += absolute_error
        self.squared_error_sum += squared_error
        self.scored_count += 1

        outcome = {
            "prediction_id": prediction_id,
            "label_version": label_version,
            "label_available_time": label_available_time,
            "y_true": float(y_true),
            "y_pred": prediction["y_pred"],
            "model_version_at_prediction": prediction["model_version"],
            "absolute_error": absolute_error,
            "squared_error": squared_error,
        }
        self.outcomes.append(outcome)
        self.processed_label_events.add(event_key)

        # Only after scoring, update from the saved feature snapshot.
        x = self.pending_features.pop(prediction_id)
        old_version = self.model_version
        self.model.partial_fit(x, np.array([float(y_true)]))

        version_number = int(old_version.lstrip("v")) + 1
        self.model_version = f"v{version_number}"

        update_event = {
            "prediction_id": prediction_id,
            "label_version": label_version,
            "model_version_before_update": old_version,
            "model_version_after_update": self.model_version,
        }
        self.model_updates.append(update_event)

        return {
            "outcome": outcome.copy(),
            "model_update": update_event.copy(),
        }

    def metrics(self):
        if self.scored_count == 0:
            return {
                "n_scored": 0,
                "mae": None,
                "rmse": None,
                "n_pending": len(self.pending_features),
            }

        return {
            "n_scored": self.scored_count,
            "mae": self.absolute_error_sum / self.scored_count,
            "rmse": np.sqrt(
                self.squared_error_sum / self.scored_count
            ),
            "n_pending": len(self.pending_features),
        }
~~~

Điểm quan trọng của ví dụ:
- prediction_log giữ dự đoán và model version ban đầu.
- pending_features giữ feature snapshot để cập nhật sau.
- on_label tính loss trước khi gọi partial_fit.
- Nhãn duplicate bị từ chối để tránh chấm điểm và cập nhật hai lần.
- Model version tăng sau mỗi lần update.

Đây là evaluator minh họa cho một luồng đơn giản. Production cần lưu các ledger bền vững, xử lý retry, transaction và label revisions thay vì chỉ dùng dictionary trong bộ nhớ.

### 13.3. Tạo dự đoán trước khi có nhãn

~~~python
import pandas as pd

evaluator = DelayedPrequentialEvaluator(
    model=model,
    initial_version="v1",
)

p101 = evaluator.predict(
    prediction_id="P101",
    entity_id="STORE-01",
    features=[4.0, 16.0],
    prediction_time=pd.Timestamp("2026-06-12 09:00:00", tz="UTC"),
    target_time=pd.Timestamp("2026-06-12 10:00:00", tz="UTC"),
)

p102 = evaluator.predict(
    prediction_id="P102",
    entity_id="STORE-02",
    features=[2.5, 13.0],
    prediction_time=pd.Timestamp("2026-06-12 09:05:00", tz="UTC"),
    target_time=pd.Timestamp("2026-06-12 10:05:00", tz="UTC"),
)

print(p101)
print(p102)
print(evaluator.metrics())
~~~

Tại thời điểm này chưa có nhãn nên n_scored bằng 0. Cả hai dự đoán đang pending. Không được tính chúng là lỗi bằng 0 hoặc tự tạo nhãn negative.

### 13.4. Nhãn đến không đúng thứ tự

~~~python
import pandas as pd

# P102 label arrives first, although P101 was predicted earlier.
result_102 = evaluator.on_label(
    prediction_id="P102",
    y_true=88.0,
    label_available_time=pd.Timestamp(
        "2026-06-12 10:30:00",
        tz="UTC",
    ),
)

result_101 = evaluator.on_label(
    prediction_id="P101",
    y_true=125.0,
    label_available_time=pd.Timestamp(
        "2026-06-12 11:20:00",
        tz="UTC",
    ),
)

print(result_102)
print(result_101)
print(evaluator.metrics())
~~~

P102 được chấm và cập nhật trước P101 vì nhãn đến trước. Dự đoán P101 vẫn giữ nguyên giá trị do model version ban đầu phát ra. Ví dụ mô phỏng online update theo arrival order.

### 13.5. Tạo bảng outcome để phân tích

~~~python
outcomes = pd.DataFrame(evaluator.outcomes)

print(
    outcomes[
        [
            "prediction_id",
            "model_version_at_prediction",
            "y_true",
            "y_pred",
            "absolute_error",
            "model_version_after_update",
        ]
    ]
)
~~~

Trong hệ thống thực tế, outcome table nên được ghi append-only và có label version. Nếu nhãn được sửa, thêm correction event hoặc tạo evaluation view theo label version đã chọn.

## 14. Ví dụ metric cho phân loại xác suất

Với classification, cần lưu xác suất dự đoán ngay khi phát sinh. Ví dụ:

~~~python
import numpy as np

def binary_log_loss(y_true, probability, epsilon=1e-15):
    p = np.clip(probability, epsilon, 1.0 - epsilon)

    return -(
        y_true * np.log(p)
        + (1 - y_true) * np.log(1 - p)
    )


def brier_score(y_true, probability):
    return (probability - y_true) ** 2


saved_prediction = {
    "prediction_id": "F201",
    "model_version": "classifier-v8",
    "probability_positive": 0.82,
    "decision_threshold": 0.50,
    "predicted_class": 1,
}

# The finalized label arrives later.
y_true = 0
p = saved_prediction["probability_positive"]

print("Log loss:", binary_log_loss(y_true, p))
print("Brier score:", brier_score(y_true, p))
~~~

Nếu threshold sau này đổi từ 0,50 sang 0,70, không được thay đổi predicted_class của F201 trong lịch sử. Có thể phân tích một policy threshold mới trên saved probabilities, nhưng phải gọi đó là retrospective policy analysis, không phải quyết định đã được phục vụ.

## 15. Thiết kế cohort và báo cáo metric

### 15.1. Prediction cohort

Nhóm theo ngày hoặc tuần phát dự đoán:

- Cohort ngày 12/06: tất cả dự đoán được tạo trong ngày đó.
- Cohort tuần 24: tất cả dự đoán trong tuần 24.
- Có thể tách theo model version, horizon, entity group và request type.

Metric theo prediction cohort trả lời: các dự đoán được phát trong giai đoạn đó có chất lượng ra sao sau khi nhãn trưởng thành?

### 15.2. Label maturity dashboard

Một dashboard nên có:

| Metric | Ý nghĩa |
| --- | --- |
| Predictions emitted | Tổng số dự đoán đã phát |
| Labels resolved | Số prediction đã có nhãn hợp lệ |
| Pending count | Số prediction đang chờ |
| Coverage | Tỷ lệ prediction đã có nhãn |
| Median label delay | Trung vị thời gian từ prediction đến label |
| P90/P95 label delay | Đuôi chậm của feedback |
| Expired/unresolved | Nhãn chưa đến sau deadline |
| Revision rate | Tỷ lệ nhãn được sửa |

Nếu coverage giảm đột ngột, metric loss có thể trở nên không đại diện ngay cả khi loss trên những mẫu đã chấm không đổi.

### 15.3. Cohort chưa trưởng thành

Không nên so sánh trực tiếp:
- Cohort mới chỉ có 15% nhãn.
- Cohort cũ đã có 98% nhãn.

Có thể dùng maturity threshold, ví dụ chỉ báo cáo metric chính khi coverage đạt 95% hoặc khi cohort đã qua một khoảng chờ đã định nghĩa. Ngưỡng phải dựa trên đặc tính label delay và mục đích vận hành.

### 15.4. Phân tích theo nhóm

Metric tổng thể có thể che giấu vấn đề:
- Nhóm khách hàng mới có label delay dài hơn.
- Một khu vực có feature freshness kém.
- Một horizon có sai số lớn.
- Một model version chỉ kém trên một nhóm entity.
- Một nguồn nhãn có tỷ lệ correction cao.

Nên báo cáo cả metric và coverage theo nhóm, tránh kết luận từ một con số tổng.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chạy model hiện tại lại trên feature cũ | Metric không phản ánh dự đoán đã phát | Lưu và chấm prediction output ban đầu |
| Cập nhật model trước khi score | Mẫu có thể ảnh hưởng model trước khi đánh giá | Score trước, update sau |
| Ghép nhãn bằng entity ID đơn lẻ | Gắn nhãn sai khi entity có nhiều dự đoán | Dùng prediction_id duy nhất |
| Ghép nhãn theo timestamp gần nhất | Nhãn của request khác có thể bị gắn nhầm | Dùng khóa nghiệp vụ và kiểm tra target |
| Coi pending label là negative | Làm sai prevalence và metric | Giữ trạng thái pending |
| Chỉ đo metric trên nhãn đến sớm | Selection bias | Theo dõi coverage, maturity và label delay |
| Không lưu model version | Không biết model nào tạo dự đoán | Ghi model version tại prediction time |
| Không lưu feature snapshot | Online update dùng feature đã thay đổi | Lưu snapshot hoặc immutable reference |
| Xử lý duplicate label nhiều lần | Metric và model update bị nhân đôi | Idempotency key và processed-event ledger |
| Ghi đè nhãn cũ | Mất audit trail và không tái lập metric | Lưu label versions và correction events |
| Cập nhật theo arrival order nhưng đánh giá theo event order không rõ | Backtest khác hành vi production | Chốt và mô phỏng đúng update ordering |
| Gộp các horizon | Metric không còn cùng ý nghĩa | Cohort theo horizon và target definition |
| Lấy trung bình RMSE từng batch | Metric sai trọng số | Cộng squared errors và counts rồi tính RMSE |
| So sánh cohort chưa trưởng thành | Cohort mới có coverage thấp | Maturity threshold và coverage reporting |
| Không lưu raw probability | Không tính lại log loss hoặc calibration | Lưu xác suất/score trước threshold |
| Không tính label revisions | Metric thay đổi mà không có giải thích | Theo dõi revision rate và scoring policy |
| Coi feature drift là bằng chứng model lỗi | Nhầm proxy với ground-truth quality | Tách feature monitoring và outcome monitoring |

## 17. Bài tập tự kiểm tra

### Bài 1. Test-then-train

Một mẫu được dự đoán bằng model v5. Nhãn có ngay sau dự đoán.

**Câu hỏi:** Thứ tự đúng là gì?

**Tự đối chiếu:** Predict bằng v5, lưu prediction, score bằng nhãn, sau đó mới update model.

### Bài 2. Nhãn đến trễ

P101 được dự đoán lúc 09:00 và nhãn đến lúc 14:00. Trong khoảng đó model đã thành v6.

**Câu hỏi:** Khi chấm P101, dùng dự đoán của v5 hay chạy lại v6?

**Tự đối chiếu:** Dùng output đã lưu của v5. v6 không tạo dự đoán ban đầu cho P101.

### Bài 3. Nhiều dự đoán cùng entity

Một cửa hàng có hai prediction records cho hai horizon khác nhau.

**Câu hỏi:** Có thể chỉ ghép nhãn bằng store_id không?

**Tự đối chiếu:** Không. Cần prediction_id và target/horizon tương ứng.

### Bài 4. Nhãn pending

Một giao dịch chưa được điều tra xong.

**Câu hỏi:** Có thể gán nhãn 0 để tính accuracy tạm thời không?

**Tự đối chiếu:** Không. Nhãn chưa xác định phải ở trạng thái pending hoặc censored theo bài toán.

### Bài 5. Out-of-order labels

P1 dự đoán trước P2 nhưng nhãn P2 đến trước.

**Câu hỏi:** Nếu production cập nhật ngay khi label đến, thứ tự update là gì?

**Tự đối chiếu:** Update P2 trước P1. Evaluation vẫn dùng prediction output đã lưu riêng cho từng mẫu.

### Bài 6. Duplicate label event

Nguồn gửi cùng một label event hai lần do retry.

**Câu hỏi:** Điều gì ngăn model học hai lần từ cùng mẫu?

**Tự đối chiếu:** Idempotency key và ledger ghi nhận event đã xử lý.

### Bài 7. Label coverage

Một cohort có 1.000 predictions nhưng mới có 600 labels hợp lệ.

**Câu hỏi:** Coverage là bao nhiêu và có nên xem metric cohort là hoàn chỉnh không?

**Tự đối chiếu:** Coverage bằng 60%. Chưa thể coi cohort đã trưởng thành nếu ngưỡng đánh giá yêu cầu cao hơn.

### Bài 8. Classification probability

Mô hình lưu xác suất positive 0,8 và threshold 0,5. Sau đó threshold đổi thành 0,7.

**Câu hỏi:** Có thay predicted class lịch sử không?

**Tự đối chiếu:** Không. Lưu decision đã phát; threshold mới chỉ dùng cho quyết định tương lai hoặc phân tích giả định riêng.

### Bài 9. Nhãn bị sửa

Nhãn ban đầu là negative nhưng điều tra sau đó xác nhận positive.

**Câu hỏi:** Có nên ghi đè nhãn cũ mà không lưu lịch sử không?

**Tự đối chiếu:** Không. Lưu label version, status và correction event; xác định chính sách tính lại metric và retraining.

### Bài 10. Metric theo batch

Hai batch có RMSE lần lượt là 2 trên 10 mẫu và 5 trên 1.000 mẫu.

**Câu hỏi:** Có thể lấy trung bình 3,5 làm RMSE toàn bộ không?

**Tự đối chiếu:** Không. Cần cộng squared errors và số mẫu của từng batch, rồi lấy căn bậc hai của MSE gộp.

### Bài 11. Drift với nhãn trễ

Feature distribution thay đổi hôm nay nhưng label thường mất 14 ngày mới đến.

**Câu hỏi:** Metric outcome hôm nay có thể chứng minh model mới vẫn tốt không?

**Tự đối chiếu:** Không. Metric outcome hiện tại phản ánh cohort có nhãn đã trưởng thành; cần theo dõi feature drift như leading indicator và chờ ground-truth feedback.

## 18. Checklist triển khai prequential evaluation

- [ ] Xác định prediction time, target time/window và label maturity rule.
- [ ] Tạo prediction_id duy nhất cho từng lần dự đoán.
- [ ] Lưu prediction output trước khi nhãn có thể đến.
- [ ] Lưu model version, feature version và decision threshold.
- [ ] Lưu feature snapshot hoặc immutable reference.
- [ ] Ghép nhãn bằng prediction_id và kiểm tra target/entity.
- [ ] Phân biệt pending, provisional, finalized, corrected và expired.
- [ ] Tính loss bằng prediction đã lưu.
- [ ] Score trước khi update model.
- [ ] Xác định update order: label arrival time hay event/target time.
- [ ] Ghi model version trước và sau mỗi update.
- [ ] Dùng idempotency để chống duplicate events.
- [ ] Lưu label versions và correction history.
- [ ] Theo dõi pending count, coverage và label delay.
- [ ] Chỉ so sánh cohort có maturity tương thích.
- [ ] Báo cáo metric theo prediction cohort, horizon và model version.
- [ ] Dùng đúng metric cho regression/classification và lưu raw score.
- [ ] Tính metric gộp từ sufficient statistics, không trung bình metric batch tùy tiện.
- [ ] Theo dõi feature drift riêng với outcome drift.
- [ ] Đánh giá nhiều seed, nhóm entity và khoảng thời gian.
- [ ] Replay được một prediction lịch sử bằng đúng model/feature snapshot.

## Ghi nhớ

Prequential evaluation đánh giá mô hình theo thứ tự dữ liệu đến: dự đoán trước, chấm điểm khi nhãn có sẵn và sau đó mới cập nhật mô hình. Với delayed labels, prediction output phải được lưu bất biến cùng model version và feature snapshot. Khi nhãn đến, ghép bằng prediction_id, kiểm tra maturity và tính loss từ output ban đầu.

Nhãn đến trễ có thể không đúng thứ tự dự đoán. Evaluation có thể chấm từng mẫu khi label đến; model update cần một quy tắc rõ ràng để mô phỏng production, chẳng hạn cập nhật theo label arrival order hoặc buffer theo event time. Duplicate events, label revisions và pending labels phải có trạng thái cùng lịch sử riêng.

Metric cần được báo cáo theo prediction cohort và kèm label coverage, maturity, delay distribution. Chỉ các nhãn đã resolved có thể tạo metric ground-truth; nếu nhãn đến nhanh/chậm phụ thuộc outcome hoặc nhóm mẫu, metric có thể bị selection bias. Lưu prediction trước khi update là điều kiện nền tảng để đo đúng chất lượng hệ thống đã phục vụ.

