# Vẽ learning curve và đường đánh đổi chất lượng với chi phí

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích learning curve và phân biệt đường cong theo số mẫu với đường cong theo ngân sách tính toán.
2. Đọc khoảng cách giữa train score và validation score để nhận diện underfitting, overfitting và lợi ích của việc tăng dữ liệu.
3. Thiết kế thí nghiệm tạo learning curve mà không rò rỉ dữ liệu đánh giá.
4. Đo chất lượng mô hình bằng metric phù hợp với mục tiêu và chi phí lỗi.
5. Đo chi phí huấn luyện, độ trễ suy luận, throughput, bộ nhớ và tài nguyên vận hành.
6. So sánh mô hình trên cùng điều kiện phần cứng, dữ liệu và quy trình benchmark.
7. Xây dựng quality-cost trade-off curve và xác định Pareto frontier.
8. Chọn mô hình theo ngân sách, SLA và yêu cầu chất lượng thay vì chỉ theo một metric.
9. Ước lượng lợi ích biên khi tăng dữ liệu hoặc compute.
10. Báo cáo kết quả cùng độ biến thiên, seed, cấu hình và giới hạn đo lường.

Bài thuộc chương **So sánh thực nghiệm** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm là đọc learning curve và đường đánh đổi giữa chất lượng với chi phí để quyết định nên thu thập thêm dữ liệu, tăng compute, đổi mô hình hay chấp nhận một cấu hình rẻ hơn. Một mô hình có score cao nhất chưa chắc là lựa chọn tốt nhất nếu nó vượt ngân sách, không đáp ứng latency SLA hoặc tiêu thụ quá nhiều bộ nhớ khi triển khai.

## 1. Vì sao cần xem learning curve và chi phí?

Khi so sánh hai mô hình, bảng kết quả thường chỉ có một vài con số như F1, accuracy hoặc RMSE. Những con số đó chưa trả lời:

- Chất lượng còn tăng nếu có thêm dữ liệu không?
- Mô hình đã học đủ hay đang underfit/overfit?
- Tăng gấp đôi thời gian huấn luyện có cải thiện đáng kể không?
- Mô hình có score cao hơn nhưng latency p95 vượt SLA không?
- Mô hình nào phù hợp với ngân sách GPU, RAM và throughput thực tế?
- Chênh lệch score có ổn định qua các fold và seed không?

Learning curve cho thấy chất lượng thay đổi theo quy mô dữ liệu hoặc quá trình học. Quality-cost curve đặt chất lượng cạnh một đại lượng chi phí như thời gian huấn luyện, latency, bộ nhớ hoặc năng lượng. Kết hợp hai góc nhìn giúp chọn bước đầu tư tiếp theo dựa trên bằng chứng.

## 2. Learning curve là gì?

Learning curve là đồ thị mô tả một đại lượng đánh giá thay đổi theo mức tài nguyên hoặc tiến trình học. Trong thực nghiệm học máy, có hai dạng thường gặp:

1. **Learning curve theo số mẫu:** trục ngang là số lượng mẫu huấn luyện; trục dọc là train score và validation score.
2. **Learning curve theo tiến trình/compute:** trục ngang có thể là epoch, số bước cập nhật, thời gian huấn luyện hoặc FLOPs; trục dọc là loss hoặc metric trên validation.

Hai dạng này trả lời các câu hỏi khác nhau. Đường theo số mẫu giúp đánh giá lợi ích của việc thu thập thêm dữ liệu. Đường theo epoch/compute giúp biết mô hình còn cải thiện khi tiếp tục huấn luyện hay không.

Không gọi mọi đồ thị score theo thời gian là learning curve theo dữ liệu. Khi báo cáo, hãy ghi rõ trục ngang biểu diễn điều gì.

## 3. Learning curve theo số lượng mẫu

Quy trình cơ bản:

1. Chọn tập train và validation/test theo đúng cấu trúc dữ liệu.
2. Chọn một số mức kích thước tập train, ví dụ 10%, 25%, 50%, 75% và 100%.
3. Với mỗi mức, lấy một tập con train hợp lệ.
4. Fit lại pipeline từ đầu trên tập con đó.
5. Đo score trên tập train tương ứng và cùng validation fold.
6. Lặp qua các fold hoặc seed.
7. Vẽ mean và độ biến thiên theo kích thước dữ liệu.

Mỗi điểm trên learning curve cần được tạo từ một lần fit độc lập. Không fit trên toàn bộ dữ liệu rồi chỉ thay đổi số mẫu được dùng để tính score.

## 4. Đọc khoảng cách train và validation

Giả sử metric càng cao càng tốt, ví dụ F1 hoặc ROC-AUC:

- **Train cao, validation thấp:** khoảng cách lớn có thể là dấu hiệu overfitting/high variance.
- **Train thấp, validation thấp và gần nhau:** có thể là underfitting/high bias, feature chưa đủ thông tin hoặc mô hình chưa được tối ưu.
- **Cả hai cùng tăng và khoảng cách thu hẹp:** thêm dữ liệu có thể đang giúp mô hình tổng quát hóa tốt hơn.
- **Validation gần như bão hòa:** thêm dữ liệu cùng phân phối có thể đem lại lợi ích nhỏ dần.

Với loss càng thấp càng tốt, cách đọc đảo chiều: train loss thấp nhưng validation loss cao gợi ý overfitting; cả hai loss cao và gần nhau gợi ý underfitting hoặc tín hiệu yếu.

Đây là dấu hiệu chẩn đoán, không phải kết luận duy nhất. Cần kiểm tra chất lượng nhãn, feature, split, metric và lỗi theo nhóm trước khi quyết định.

## 5. Bốn dạng learning curve thường gặp

| Hình dạng | Dấu hiệu | Hướng điều tra |
|---|---|---|
| High bias/underfitting | Train và validation đều kém, gap nhỏ | Feature, capacity, objective, optimization |
| High variance/overfitting | Train tốt, validation kém, gap lớn | Regularization, thêm dữ liệu, giảm độ phức tạp |
| Đang hưởng lợi từ dữ liệu | Validation tiếp tục tăng khi số mẫu tăng | Thu thập thêm dữ liệu đại diện |
| Bão hòa | Validation cải thiện rất ít ở các mức dữ liệu lớn | Thử feature, mô hình, nhãn hoặc mục tiêu khác |

Nếu validation score giảm ở kích thước train lớn hơn, không nên lập tức kết luận thêm dữ liệu có hại. Có thể các tập con khác nhau về thành phần lớp/nhóm, noise, thứ tự lấy mẫu hoặc phương sai do số lần lặp chưa đủ.

## 6. Learning curve theo epoch và compute

Với mô hình iterative, theo dõi train/validation loss hoặc metric sau mỗi epoch hay mỗi số bước:

- Train loss tiếp tục giảm, validation loss bắt đầu tăng: có thể đã qua điểm generalization tốt nhất.
- Cả train và validation loss cùng giảm: tiếp tục huấn luyện có thể hữu ích.
- Cả hai gần như không đổi: có thể đã hội tụ, learning rate quá thấp hoặc optimization bị kẹt.
- Validation dao động mạnh: cần xem learning rate, batch size, seed và độ lớn tập validation.

Early stopping có thể chọn checkpoint tại epoch tốt nhất theo validation metric. Không dùng test set để quyết định epoch; test chỉ dùng đánh giá cuối sau khi lựa chọn đã khóa.

## 7. Thiết kế split để vẽ learning curve

Learning curve chỉ có ý nghĩa khi tập đánh giá không bị rò rỉ:

- Classification mất cân bằng: cân nhắc stratified split.
- Nhiều dòng trên cùng khách hàng/thiết bị: split theo group.
- Dữ liệu thời gian: dùng split theo thời gian, không shuffle ngẫu nhiên qua tương lai.
- Có tiền xử lý học từ dữ liệu: đặt preprocessing trong pipeline để fit riêng trên phần train của từng fold.

Nếu mục tiêu là đo chất lượng theo thời gian triển khai, validation nên đại diện cho giai đoạn tương lai. Learning curve từ random split có thể đánh giá quá lạc quan khi có temporal leakage.

## 8. Cross-validation và nested evaluation

Khi vẽ learning curve trên dữ liệu hữu hạn, có thể dùng cross-validation để giảm phụ thuộc vào một split. Mỗi fold tạo các tập con train và đánh giá trên fold validation tương ứng.

Nếu cùng một validation được dùng nhiều lần để chọn feature, hyperparameter, kích thước dữ liệu và ngưỡng, score có thể bị tối ưu quá mức theo validation. Với quy trình so sánh phức tạp, cân nhắc:

- Outer CV để ước lượng hiệu năng của toàn bộ quy trình lựa chọn.
- Inner CV để tune hyperparameter hoặc chọn cấu hình.
- Một test set độc lập cuối cùng nếu thiết kế dữ liệu cho phép.

Không xem các fold score là những quan sát độc lập hoàn toàn vì các tập train có thể chồng lấn.

## 9. Chọn metric trước khi vẽ đường cong

Metric phải gắn với mục tiêu:

- Classification cân bằng: accuracy có thể hữu ích nhưng nên xem thêm precision, recall, F1 và confusion matrix.
- Classification mất cân bằng: macro-F1, balanced accuracy, PR-AUC/Average Precision và per-class recall thường hữu ích.
- Regression: MAE, RMSE, median absolute error và residual analysis.
- Ranking: NDCG@K, Recall@K hoặc precision@K.
- Probability: log loss, Brier score và calibration.

Không chọn metric sau khi xem nhiều đường cong chỉ vì nó tạo ra kết quả đẹp. Hãy xác định metric chính và các guardrail trước khi so sánh.

## 10. Chi phí của mô hình gồm những gì?

Chi phí không chỉ là thời gian fit. Tùy hệ thống, cần xem:

| Loại chi phí | Đại lượng | Ví dụ |
|---|---|---|
| Huấn luyện | Wall-clock time, CPU/GPU hours, FLOPs | Thời gian train một run |
| Suy luận | Latency p50/p95/p99 | Thời gian trả lời một request |
| Năng lực phục vụ | Throughput, concurrency | Số request/giây |
| Bộ nhớ | RAM/VRAM peak, model size | Bộ nhớ khi load model |
| Hạ tầng | Chi phí compute/storage/network | Chi phí theo tháng hoặc theo 1.000 request |
| Năng lượng | kWh hoặc ước lượng joules | Điện năng của một lần train/inference |
| Vận hành | Complexity, dependency, maintenance | Công sức triển khai và giám sát |

Một mô hình nhỏ có thể rẻ khi suy luận nhưng tốn thời gian huấn luyện; một mô hình lớn có thể tốn GPU nhưng xử lý batch hiệu quả hơn. Hãy đo đúng chi phí liên quan đến quyết định đang đưa ra.

## 11. Đo latency đúng cách

Latency cần được đo trong điều kiện gần với serving:

- Warm-up trước khi đo để tránh tính cả khởi tạo runtime.
- Đo đủ số lần để có phân phối, không chỉ một lần.
- Báo p50, p95 và p99 khi có đủ request.
- Nêu batch size, concurrency, hardware và preprocessing có nằm trong phép đo không.
- Với GPU, đồng bộ thiết bị đúng cách trước khi dừng đồng hồ.
- Phân biệt latency của model thuần với end-to-end latency.

Latency p95 có nghĩa 95% request có latency không vượt quá mức đó trong mẫu đo. Mean latency thấp không bảo đảm tail latency đáp ứng SLA.

## 12. Throughput và batch size

Throughput thường đo số mẫu hoặc request xử lý trong một đơn vị thời gian. Tăng batch size có thể tăng throughput nhờ tận dụng vectorization/GPU, nhưng cũng có thể:

- Tăng latency cho request phải chờ đủ batch.
- Tăng peak memory.
- Không phù hợp với traffic thấp hoặc yêu cầu realtime.
- Làm thay đổi hành vi serving nếu pipeline có xử lý theo batch.

Do đó, so sánh throughput phải kèm batch size, concurrency, latency và mức sử dụng tài nguyên.

## 13. Bộ nhớ và kích thước mô hình

Phân biệt:

- Model artifact size trên đĩa.
- RAM/VRAM khi load model.
- Peak memory khi inference hoặc training.
- Memory theo batch size và concurrency.

Artifact nhỏ không nhất thiết có peak memory nhỏ. Một mô hình có thể cần buffer, activation hoặc workspace lớn khi chạy. Với deployment, cần đo trên đúng runtime và batch size dự kiến.

## 14. Xây dựng quality-cost trade-off curve

Chọn một đại lượng chất lượng và một đại lượng chi phí:

- F1 theo inference latency p95.
- PR-AUC theo RAM/VRAM.
- RMSE theo thời gian huấn luyện.
- Recall@K theo throughput.
- Chất lượng theo chi phí phục vụ trên 1.000 request.

Mỗi điểm trên đồ thị là một cấu hình mô hình hoặc một cấu hình serving có đo đạc. Cần giữ các điều kiện khác tương đương để khác biệt có thể diễn giải được.

Nếu một mô hình có score cao hơn và chi phí thấp hơn mô hình khác, nó tốt hơn trên cả hai tiêu chí. Nếu score cao hơn nhưng cũng đắt hơn, cần xác định phần cải thiện có đáng chi phí tăng thêm hay không.

## 15. Pareto dominance và Pareto frontier

Một cấu hình A **dominates** cấu hình B nếu A không kém B ở mọi tiêu chí và tốt hơn B ở ít nhất một tiêu chí.

Ví dụ khi cần tối đa hóa F1 và tối thiểu hóa latency:

- A có F1 không thấp hơn B.
- A có latency không cao hơn B.
- Có ít nhất một trong hai điều kiện là tốt hơn nghiêm ngặt.

Pareto frontier là tập cấu hình không bị cấu hình khác dominate. Các điểm trên frontier biểu diễn những lựa chọn có trade-off; không có một điểm tốt nhất cho mọi ngân sách và mục tiêu.

Một mô hình nằm ngoài frontier thường có thể bị loại khỏi shortlist vì có lựa chọn khác vừa tốt hơn vừa rẻ hơn theo các tiêu chí đang xét.

## 16. Chọn điểm vận hành theo ràng buộc

Không nhất thiết phải chọn điểm có F1 cao nhất. Có thể đặt ràng buộc:

- p95 latency dưới SLA.
- Peak memory không vượt giới hạn thiết bị.
- Throughput tối thiểu theo tải dự kiến.
- Chi phí hạ tầng theo tháng không vượt ngân sách.
- Recall lớp quan trọng phải đạt mức tối thiểu.

Sau khi lọc các cấu hình vi phạm ràng buộc, chọn cấu hình tốt nhất theo metric chính hoặc utility đã thống nhất với nghiệp vụ.

Nếu không có cấu hình nào đáp ứng mọi ràng buộc, cần báo trade-off và điều chỉnh yêu cầu/hạ tầng một cách minh bạch thay vì giấu vi phạm.

## 17. Chi phí biên và lợi ích biên

Khi tăng dữ liệu hoặc compute, hãy xem phần cải thiện trên mỗi đơn vị chi phí:

\[
\text{Marginal gain}=
\frac{\Delta \text{Quality}}{\Delta \text{Cost}}.
\]

Ví dụ, nếu thêm 10.000 mẫu làm F1 tăng 0,01, có thể so sánh mức tăng đó với chi phí thu thập, gán nhãn và huấn luyện. Nếu tăng gấp đôi GPU-hours chỉ cải thiện 0,001, có thể lợi ích biên thấp.

Không ngoại suy tuyến tính quá xa. Learning curve thường có dạng phi tuyến và lợi ích giảm dần; mức tăng ở giai đoạn đầu không nhất thiết tiếp tục ở quy mô lớn.

## 18. So sánh công bằng giữa các mô hình

Để so sánh quality-cost:

1. Dùng cùng dataset snapshot và cùng quy tắc split.
2. Giữ preprocessing và metric tương đương khi phù hợp.
3. Tune mỗi mô hình trong ngân sách được xác định trước.
4. Đo trên cùng hardware/runtime hoặc ghi rõ khác biệt.
5. Warm-up và benchmark theo cùng quy trình.
6. Báo cả mean/median và tail latency.
7. Lặp qua seed hoặc fold khi có yếu tố ngẫu nhiên.
8. Báo model size, memory, throughput và chi phí phục vụ.

Nếu một mô hình dùng GPU và mô hình khác dùng CPU, kết quả latency phản ánh cả thuật toán lẫn phần cứng. Hãy ghi rõ điều kiện; không kết luận một họ mô hình luôn nhanh hơn từ một cấu hình duy nhất.

## 19. Ngân sách tuning và early stopping

Tìm kiếm hyperparameter cũng tiêu thụ compute. So sánh một mô hình đã được tune hàng trăm trial với một baseline chỉ chạy một cấu hình không phải lúc nào cũng công bằng.

Nên ghi:

- Số trial hoặc tổng ngân sách thời gian/compute.
- Search space và chiến lược tìm kiếm.
- Early stopping rule.
- Validation metric dùng để chọn cấu hình.
- Checkpoint được chọn và epoch tương ứng.

Early stopping tiết kiệm compute và có thể giảm overfitting, nhưng checkpoint phải được chọn trên validation. Không chọn checkpoint theo test score.

## 20. Learning curve có thể hướng dẫn quyết định gì?

| Quan sát | Quyết định nên cân nhắc |
|---|---|
| Validation tăng rõ khi thêm dữ liệu | Ước lượng chi phí thu thập/gán nhãn thêm |
| Train và validation đều thấp | Kiểm tra feature, objective, model capacity và optimization |
| Train cao, validation thấp | Regularization, dữ liệu đại diện hơn, kiểm tra leakage/split |
| Validation bão hòa sớm | Thử feature/representation hoặc mô hình khác |
| Score tăng nhưng latency vượt SLA | Compression, distillation, quantization hoặc cấu hình serving khác |
| Chất lượng tương đương nhưng một mô hình rẻ hơn | Ưu tiên cấu hình rẻ hơn nếu các guardrail đều đạt |

Đây là gợi ý điều tra, không phải quy tắc tự động. Cần kiểm tra error slices và rủi ro trước khi triển khai thay đổi.

## 21. Ví dụ Python: vẽ learning curve theo số mẫu

Ví dụ sử dụng Pipeline để preprocessing được fit lại trong từng fold. Giả sử X là pandas DataFrame chỉ chứa numeric features đã xác định, y là nhãn phân loại nhị phân hoặc đa lớp phù hợp với macro-F1.

~~~python
import numpy as np
import matplotlib.pyplot as plt

from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, learning_curve
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

SEED = 42

pipeline = Pipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
    ("model", LogisticRegression(max_iter=2000, random_state=SEED)),
])

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=SEED,
)

train_sizes, train_scores, valid_scores, fit_times, score_times = (
    learning_curve(
        pipeline,
        X,
        y,
        train_sizes=np.linspace(0.1, 1.0, 6),
        cv=cv,
        scoring="f1_macro",
        n_jobs=-1,
        shuffle=True,
        random_state=SEED,
        return_times=True,
    )
)

train_mean = train_scores.mean(axis=1)
valid_mean = valid_scores.mean(axis=1)
valid_std = valid_scores.std(axis=1)

plt.plot(train_sizes, train_mean, marker="o", label="Train macro-F1")
plt.plot(train_sizes, valid_mean, marker="o", label="Validation macro-F1")
plt.fill_between(
    train_sizes,
    valid_mean - valid_std,
    valid_mean + valid_std,
    alpha=0.2,
)
plt.xlabel("Number of training samples")
plt.ylabel("Macro-F1")
plt.legend()
plt.tight_layout()
plt.show()

print("Training samples:", train_sizes)
print("Mean fit time by size:", fit_times.mean(axis=1))
print("Mean score time by size:", score_times.mean(axis=1))
~~~

Dải tô là độ lệch chuẩn giữa các fold, không phải confidence interval của population. Với group/time data, thay StratifiedKFold bằng splitter đúng với cấu trúc và kiểm tra cách learning_curve lấy tập con có còn giữ đúng group/time constraints hay không. Nếu không, tự viết vòng lặp lấy subset theo group hoặc thời gian.

## 22. Ví dụ Python: benchmark latency và throughput

Ví dụ dưới đây đo latency của một estimator đã fit trên một batch. Cần thay dữ liệu đầu vào bằng batch đại diện và chạy trên đúng runtime triển khai.

~~~python
import time
import numpy as np

batch = X_valid[:128]

# Warm-up
for _ in range(20):
    model.predict(batch)

latencies_ms = []
repeats = 200

for _ in range(repeats):
    start = time.perf_counter()
    model.predict(batch)
    elapsed = time.perf_counter() - start
    latencies_ms.append(elapsed * 1000)

latencies_ms = np.asarray(latencies_ms)
total_seconds = latencies_ms.sum() / 1000
total_samples = len(batch) * repeats

print("p50 latency (ms):", np.percentile(latencies_ms, 50))
print("p95 latency (ms):", np.percentile(latencies_ms, 95))
print("p99 latency (ms):", np.percentile(latencies_ms, 99))
print("Throughput (samples/s):", total_samples / total_seconds)
~~~

Ví dụ đo tuần tự, một batch tại một thời điểm; throughput này không đại diện cho tải concurrent. Với GPU, cần đồng bộ device trước/sau vùng đo. Đo thêm preprocessing, serialization, network và queueing nếu cần end-to-end latency. Không so sánh kết quả giữa máy khác nhau mà bỏ qua phần cứng/runtime.

## 23. Ví dụ Python: tìm Pareto frontier

Ví dụ dùng F1 cần tối đa hóa, latency và peak memory cần tối thiểu hóa. Bảng đầu vào là kết quả benchmark đã đo, không phải giá trị tự suy ra từ model size.

~~~python
import numpy as np
import pandas as pd

results = pd.DataFrame([
    {"model": "A", "f1": 0.82, "p95_ms": 18.0, "memory_mb": 420},
    {"model": "B", "f1": 0.84, "p95_ms": 25.0, "memory_mb": 510},
    {"model": "C", "f1": 0.81, "p95_ms": 15.0, "memory_mb": 390},
    {"model": "D", "f1": 0.80, "p95_ms": 28.0, "memory_mb": 600},
])

def pareto_mask(frame):
    values = frame[["f1", "p95_ms", "memory_mb"]].to_numpy()
    # Đổi dấu các tiêu chí cần minimize để mọi cột đều maximize.
    utility = values * np.array([1.0, -1.0, -1.0])
    keep = np.ones(len(frame), dtype=bool)

    for i in range(len(frame)):
        for j in range(len(frame)):
            if i == j:
                continue
            no_worse = np.all(utility[j] >= utility[i])
            strictly_better = np.any(utility[j] > utility[i])
            if no_worse and strictly_better:
                keep[i] = False
                break
    return keep

results["on_frontier"] = pareto_mask(results)
print(results.sort_values("f1", ascending=False))
~~~

Với các số liệu minh họa trong code, kết quả chỉ nhằm chỉ ra cách tính frontier. Khi có nhiều tiêu chí hoặc measurement noise, cần xác định trước tiêu chí nào là guardrail, tiêu chí nào là objective; không nên thêm quá nhiều tiêu chí yếu khiến hầu hết điểm đều nằm trên frontier.

## 24. Ví dụ Python: tổng hợp quality-cost theo cấu hình

Khi chạy nhiều seed, nên giữ dữ liệu run-level và tổng hợp mean/std cùng số lần chạy. Ví dụ:

~~~python
import pandas as pd

# Mỗi dòng là một lần benchmark độc lập đã được ghi metadata.
measurements = pd.DataFrame([
    {"model": "A", "seed": 11, "f1": 0.81, "p95_ms": 17.8},
    {"model": "A", "seed": 23, "f1": 0.82, "p95_ms": 18.2},
    {"model": "A", "seed": 37, "f1": 0.83, "p95_ms": 18.0},
    {"model": "B", "seed": 11, "f1": 0.84, "p95_ms": 24.7},
    {"model": "B", "seed": 23, "f1": 0.83, "p95_ms": 25.1},
    {"model": "B", "seed": 37, "f1": 0.85, "p95_ms": 25.0},
])

summary = (
    measurements
    .groupby("model")
    .agg(
        runs=("seed", "count"),
        f1_mean=("f1", "mean"),
        f1_std=("f1", "std"),
        p95_mean_ms=("p95_ms", "mean"),
        p95_std_ms=("p95_ms", "std"),
    )
    .reset_index()
)

print(summary)
~~~

Các con số trong ví dụ là dữ liệu giả lập để minh họa phép tổng hợp. Báo cáo thật phải lấy từ benchmark logs có run ID, seed, hardware, batch size, concurrency và model version. Không gộp các lần đo latency không cùng điều kiện.

## 25. Mẫu báo cáo learning curve và quality-cost

Một báo cáo nên có:

| Nhóm | Trường cần ghi |
|---|---|
| Bài toán | Target, population, prediction horizon, metric chính |
| Dữ liệu | Dataset version, số mẫu, class support, group/time policy |
| Learning curve | Train sizes, fold/seed, train score, validation score, fit time |
| Mô hình | Model version, parameters, preprocessing, checkpoint |
| Serving benchmark | Hardware, runtime, batch, concurrency, warm-up, p50/p95/p99 |
| Tài nguyên | RAM/VRAM peak, artifact size, throughput, training time |
| Thống kê | Mean/std, số lần chạy, khoảng bất định nếu có |
| Quyết định | SLA/budget, frontier, cấu hình được chọn và lý do |
| Giới hạn | Measurement noise, khác biệt môi trường, segment chưa đủ mẫu |

Đính kèm cấu hình, split manifest, code revision và log để người khác có thể kiểm tra lại kết quả.

## 26. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Vẽ score trên train subset nhưng không fit lại mô hình | Learning curve không phản ánh quá trình học | Fit lại pipeline cho từng train size |
| Dùng test để chọn train size/epoch | Overfit vào test | Dùng CV/validation, giữ test cuối |
| Split ngẫu nhiên với dữ liệu group/time | Leakage và score lạc quan | Dùng group/time split |
| Chỉ báo metric tốt nhất | Che giấu độ biến thiên | Báo mean/std và từng fold/seed |
| Chỉ đo training time | Bỏ qua chi phí serving | Đo latency, throughput và memory |
| Benchmark không warm-up | Latency bị ảnh hưởng bởi khởi tạo | Warm-up và đo nhiều lần |
| Chỉ báo mean latency | Che giấu tail latency | Báo p50/p95/p99 |
| So sánh khác hardware mà không ghi rõ | Kết luận sai về hiệu quả thuật toán | Chuẩn hóa môi trường hoặc báo điều kiện |
| Gộp latency ở batch size khác nhau | Không so sánh cùng điều kiện | Cố định batch/concurrency hoặc vẽ riêng |
| Chọn frontier với tiêu chí tùy ý | Quyết định không nhất quán | Định nghĩa objective và guardrail trước |
| Bỏ qua model memory/throughput | Mô hình không đáp ứng serving | Đo tài nguyên trên runtime thật |
| Tăng compute vô hạn vì score còn tăng | Chi phí biên có thể không đáng | Đo marginal gain và đặt budget |
| Không ghi search budget | So sánh tuning không công bằng | Báo trial/time/compute budget |

## 27. Quy trình thực hành

1. Xác định metric chính, guardrail và ngân sách vận hành.
2. Chọn dataset snapshot, split strategy và baseline.
3. Tạo learning curve theo số mẫu và/hoặc epoch/compute.
4. Lặp qua fold/seed và ghi cả train/validation score.
5. Đọc gap, plateau và biến thiên để hình thành giả thuyết.
6. Đo fit time, inference latency, throughput, memory và chi phí liên quan.
7. Benchmark trên cùng hardware/runtime và quy trình warm-up.
8. Vẽ quality-cost curve và tìm Pareto frontier.
9. Lọc cấu hình vi phạm SLA/budget.
10. Chọn điểm vận hành theo metric chính và chi phí nghiệp vụ.
11. Xác nhận cấu hình đã chọn trên test độc lập.
12. Lưu run metadata, artifacts, logs và lý do quyết định.

## 28. Bài tập thực hành

### Bài tập 1 — Đọc learning curve

Một mô hình có train F1 tăng từ 0,70 lên 0,96 khi số mẫu tăng; validation F1 tăng từ 0,62 lên 0,82 rồi gần như đi ngang.

1. Mô hình có dấu hiệu nào ở giai đoạn đầu?
2. Khi validation gần bão hòa, bước tiếp theo nên điều tra gì?
3. Vì sao không thể kết luận thêm dữ liệu hoàn toàn vô ích?

### Bài tập 2 — Underfitting hay overfitting?

Mô hình A có train/validation F1 lần lượt 0,68/0,66. Mô hình B có 0,97/0,73.

1. Mô hình nào có dấu hiệu high bias?
2. Mô hình nào có dấu hiệu high variance?
3. Nêu hai hướng thử nghiệm cho mỗi mô hình.

### Bài tập 3 — Chọn theo SLA

Ba mô hình có kết quả:

| Model | Macro-F1 | p95 latency | Peak memory |
|---|---:|---:|---:|
| A | 0,84 | 18 ms | 420 MB |
| B | 0,86 | 34 ms | 610 MB |
| C | 0,82 | 12 ms | 350 MB |

SLA yêu cầu p95 dưới 25 ms và memory dưới 500 MB.

1. Mô hình nào vi phạm SLA?
2. Trong các mô hình còn lại, mô hình nào có F1 cao hơn?
3. Khi nào mô hình C vẫn có thể được chọn?

### Bài tập 4 — Pareto frontier

Với ba mô hình ở Bài tập 3, xác định mô hình nào bị dominate khi maximize F1 và minimize latency/memory.

1. Mô hình B có dominate A không?
2. Mô hình A có dominate C không?
3. Mô hình nào nằm trên Pareto frontier?

### Bài tập 5 — Benchmark không công bằng

Nhóm đo mô hình A trên CPU với batch 1, mô hình B trên GPU với batch 128, rồi kết luận B nhanh hơn.

1. Vì sao so sánh này chưa công bằng?
2. Cần cố định hoặc báo cáo những điều kiện nào?
3. Nên đo latency và throughput riêng ra sao?

### Bài tập 6 — Chi phí biên

Tăng ngân sách huấn luyện từ 2 lên 4 GPU-hours làm F1 tăng 0,004. Tăng từ 4 lên 8 GPU-hours chỉ làm F1 tăng thêm 0,001.

1. Tính marginal gain theo F1/GPU-hour cho hai khoảng.
2. Lợi ích biên thay đổi thế nào?
3. Cần thêm thông tin gì trước khi quyết định dừng?

## 29. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Ở giai đoạn đầu, khoảng cách train-validation lớn gợi ý high variance/overfitting. Validation tăng đến 0,82 rồi gần bão hòa cho thấy lợi ích của thêm dữ liệu đang giảm. Có thể điều tra chất lượng nhãn, feature, segment khó, model capacity và nguồn dữ liệu mới. Không thể kết luận dữ liệu vô ích vì mẫu mới có thể cải thiện nhóm hiếm hoặc thay đổi nếu nguồn dữ liệu khác đại diện hơn.

### Đáp án Bài tập 2

A có cả train và validation thấp, gap nhỏ nên gợi ý high bias/underfitting; thử feature tốt hơn, mô hình/capacity phù hợp hoặc cải thiện optimization. B có train rất cao và validation thấp hơn nhiều nên gợi ý high variance; thử regularization, giảm độ phức tạp, tăng dữ liệu đại diện và kiểm tra split/leakage.

### Đáp án Bài tập 3

B vi phạm cả latency và memory. A và C đáp ứng SLA; A có F1 cao hơn. C vẫn có thể được chọn nếu chi phí hạ tầng, độ trễ thấp hơn, tải cao, pin/energy hoặc headroom quan trọng hơn phần F1 chênh lệch và metric của C vẫn đạt ngưỡng nghiệp vụ.

### Đáp án Bài tập 4

B không dominate A vì F1 cao hơn nhưng latency và memory đều tệ hơn. A không dominate C vì A có F1 cao hơn nhưng latency và memory cũng cao hơn (18 ms so với 12 ms; 420 MB so với 350 MB); C không dominate A vì F1 thấp hơn. Cả A, B và C đều nằm trên frontier nếu xét đồng thời ba tiêu chí và các số đã cho. Nếu chỉ xét SLA, B bị loại dù vẫn nằm trên frontier.

### Đáp án Bài tập 5

Khác CPU/GPU và batch size làm thay đổi mức tận dụng phần cứng, latency và throughput; phép đo không cô lập ảnh hưởng của mô hình. Cần ghi model version, runtime, CPU/GPU, driver, batch size, concurrency, precision, warm-up, preprocessing và đồng bộ thiết bị. Đo latency cho batch 1 hoặc workload thực tế tương đương; đo throughput ở các batch/concurrency được định nghĩa riêng, rồi báo p50/p95/p99 và samples/second.

### Đáp án Bài tập 6

Khoảng 2→4 GPU-hours: 0,004/2 = 0,002 F1/GPU-hour. Khoảng 4→8: 0,001/4 = 0,00025 F1/GPU-hour. Lợi ích biên giảm 8 lần. Cần xem độ bất định giữa seed/fold, chi phí nhãn/dữ liệu, SLA, metric theo segment, chi phí inference và mức cải thiện có ý nghĩa nghiệp vụ hay không.

## 30. Checklist trước khi chốt mô hình

- [ ] Đã xác định learning curve theo số mẫu, epoch hay compute.
- [ ] Đã định nghĩa metric chính và guardrail trước khi chạy.
- [ ] Đã dùng split phù hợp với group/time và tránh leakage.
- [ ] Pipeline được fit lại riêng cho từng fold/train size.
- [ ] Có train/validation score và độ biến thiên qua fold/seed.
- [ ] Đã kiểm tra gap, plateau và error slices.
- [ ] Test set không được dùng để chọn epoch, train size hoặc hyperparameter.
- [ ] Đã đo training time và tuning budget.
- [ ] Đã đo latency p50/p95/p99, throughput và batch size.
- [ ] Đã đo peak RAM/VRAM và artifact size.
- [ ] Benchmark có warm-up, cùng hardware/runtime hoặc nêu rõ khác biệt.
- [ ] Đã vẽ quality-cost curve và xác định Pareto frontier.
- [ ] Đã lọc theo SLA, ngân sách và chi phí nghiệp vụ.
- [ ] Đã tính hoặc xem xét marginal gain khi tăng dữ liệu/compute.
- [ ] Đã báo mean/std, số lần chạy và giới hạn đo lường.
- [ ] Đã xác nhận cấu hình cuối trên test độc lập.
- [ ] Đã lưu model version, dataset version, split, seed, config và logs.

**Learning curve cho biết chất lượng thay đổi theo dữ liệu hoặc quá trình học; quality-cost curve cho biết mức chất lượng đó phải trả bằng tài nguyên nào.** Hãy đọc cả train và validation, đo chi phí trên điều kiện serving thực tế, xác định Pareto frontier và áp dụng SLA/budget trước khi chọn mô hình. Điểm số cao nhất không tự động là lựa chọn tốt nhất; cấu hình phù hợp là cấu hình đáp ứng mục tiêu chất lượng với chi phí và rủi ro có thể chấp nhận, được xác nhận trên dữ liệu đánh giá độc lập.
