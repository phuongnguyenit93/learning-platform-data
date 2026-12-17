# Xây dựng hệ gợi ý cổ điển với split theo thời gian

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển yêu cầu sản phẩm thành bài toán gợi ý có user, item, context và thời điểm dự đoán rõ ràng.
2. Xác định phản hồi tường minh và phản hồi ngầm, cùng quy tắc tạo positive interaction.
3. Chia dữ liệu theo thời gian để mô phỏng điều kiện triển khai và tránh leakage.
4. Xây dựng baseline phổ biến và mô hình collaborative filtering item-item.
5. Tạo danh sách ứng viên, lọc item đã tương tác và xử lý người dùng mới.
6. Đánh giá top-K recommendation bằng Recall@K, Precision@K, NDCG@K và catalog coverage.
7. Phân biệt validation dùng để chọn cấu hình với test dùng để đánh giá cuối.
8. Phân tích cold-start, sparsity, popularity bias và giới hạn của offline evaluation.
9. So sánh mô hình theo cohort, nhóm người dùng và thời gian.
10. Đề xuất một quy trình triển khai, monitoring và cập nhật mô hình có thể tái lập.

Bài thuộc chương **Dự án thực hành** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Dự án này xây dựng một hệ gợi ý cổ điển từ lịch sử tương tác, dùng split theo thời gian để mô phỏng việc dự đoán item tiếp theo trong tương lai. Trọng tâm là giữ đúng trình tự thời gian, so sánh với baseline đơn giản và đánh giá chất lượng danh sách gợi ý trong catalog mà hệ thống thực sự biết tại thời điểm dự đoán.

## 1. Bài toán dự án

Giả sử một nền tảng có lịch sử người dùng xem, đánh giá hoặc mua sản phẩm. Hệ thống cần đề xuất một danh sách item mà mỗi người dùng có khả năng quan tâm trong phiên tiếp theo.

Ta mô hình hóa dữ liệu tương tác thành các bản ghi:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| user_id | Người dùng | u_104 |
| item_id | Sản phẩm/phim/bài viết | i_208 |
| rating hoặc event_type | Mức đánh giá hoặc loại tương tác | 5 sao, purchase, click |
| timestamp | Thời điểm tương tác xảy ra | 2024-01-12 09:30 UTC |

Đầu vào của mô hình tại thời điểm \(t\) chỉ được chứa thông tin đã biết trước hoặc tại \(t\). Mục tiêu là xếp hạng những item chưa được người dùng tương tác trước thời điểm đó.

Trong bài thực hành, ta giả định dữ liệu dạng rating có thang 1–5 và quy ước rating từ 4 trở lên là positive interaction. Với dữ liệu click/purchase, cần định nghĩa positive event theo ý nghĩa nghiệp vụ; không được áp dụng ngưỡng rating nếu dữ liệu không có rating.

## 2. Xác định mục tiêu và phạm vi

Trước khi viết code, trả lời:

- Hệ thống gợi ý item nào: phim, sản phẩm, bài học hay nội dung?
- Đề xuất cho người dùng hiện tại hay người dùng mới?
- Dự đoán hành vi nào: click, xem, mua, đánh giá cao hay hoàn thành?
- Danh sách cần có bao nhiêu item?
- Item đã xem/mua có được gợi ý lại không?
- Catalog nào có thể được phục vụ tại thời điểm dự đoán?
- Độ mới của tương tác quan trọng đến mức nào?

Một mô hình có Recall@10 cao vẫn có thể không phù hợp nếu chỉ gợi ý các item cũ, không có hàng hoặc đã bị ẩn. Các ràng buộc sản phẩm cần được đưa vào candidate generation và post-processing, không chỉ tính metric.

## 3. Phản hồi tường minh và phản hồi ngầm

### 3.1. Explicit feedback

Explicit feedback là tín hiệu người dùng chủ động cung cấp, ví dụ:

- Rating 1–5 sao.
- Thích/không thích.
- Đánh giá bằng văn bản.

Rating thấp có thể là tín hiệu negative; rating cao có thể là positive. Tuy nhiên, rating không phải lúc nào cũng phản ánh cùng một ý nghĩa giữa các người dùng.

### 3.2. Implicit feedback

Implicit feedback được suy ra từ hành vi:

- Click, xem, thêm vào giỏ.
- Mua hoặc đăng ký.
- Lưu, chia sẻ hoặc hoàn thành nội dung.

Không có tương tác không đồng nghĩa người dùng không thích item. Họ có thể chưa nhìn thấy item hoặc chưa có cơ hội tương tác. Vì vậy, dữ liệu implicit thường có positive observations và một lượng lớn unlabeled observations.

### 3.3. Định nghĩa positive interaction

Với rating, dự án dùng quy tắc minh họa:

\[
positive(u,i)=\mathbb{1}[rating_{u,i}\geq 4].
\]

Với implicit events, có thể dùng purchase là positive, hoặc gán trọng số khác nhau cho view, click, cart và purchase. Quy tắc phải được định nghĩa trước khi đánh giá và giữ nhất quán giữa train/validation/test.

## 4. Tại sao phải split theo thời gian?

Trong hệ thống thực tế, mô hình được huấn luyện bằng dữ liệu quá khứ rồi dự đoán tương lai. Random split có thể đặt tương tác tương lai của một người dùng vào train trong khi tương tác cũ của họ nằm ở test.

Điều này tạo leakage về thời gian và làm đánh giá lạc quan: mô hình đã nhìn thấy tín hiệu chỉ xuất hiện sau thời điểm nó được giả định là đang dự đoán.

Temporal split giữ trật tự:

~~~mermaid
flowchart LR
    A["Quá khứ"] --> B["Train"]
    B --> C["Validation tương lai"]
    C --> D["Refit bằng Train + Validation"]
    D --> E["Test ở giai đoạn muộn hơn"]
~~~

Validation dùng để chọn cấu hình. Khi đã khóa cấu hình, có thể refit mô hình bằng toàn bộ dữ liệu có sẵn trước test, sau đó đánh giá trên test tương lai chưa từng dùng để chọn mô hình.

## 5. Global temporal split và rolling evaluation

### 5.1. Global cutoff

Chọn hai mốc thời gian:

- \(T_1\): kết thúc train.
- \(T_2\): kết thúc validation và bắt đầu test.

Khi đó:

- Train: \(timestamp<T_1\).
- Validation: \(T_1\leq timestamp<T_2\).
- Train+validation: \(timestamp<T_2\).
- Test: \(T_2\leq timestamp<T_3\), với \(T_3\) là kết thúc cửa sổ test.

Global cutoff mô phỏng một lần huấn luyện tại một thời điểm chung và dễ diễn giải.

### 5.2. Rolling-origin evaluation

Với hệ thống được cập nhật định kỳ, có thể lặp nhiều cửa sổ:

1. Huấn luyện trước tháng 1, đánh giá tháng 1.
2. Mở rộng train đến hết tháng 1, đánh giá tháng 2.
3. Tiếp tục mở rộng train, đánh giá tháng 3.

Rolling evaluation cho thấy độ ổn định theo thời gian và mùa vụ. Cần đảm bảo mỗi fold chỉ dùng dữ liệu có sẵn trước thời điểm dự đoán.

### 5.3. Per-user leave-last-one-out

Một lựa chọn khác là giữ lại tương tác cuối của mỗi user. Cách này tiện cho một số benchmark nhưng không luôn mô phỏng một thời điểm triển khai toàn cục; các user có thể có mốc thời gian khác nhau. Nếu mục tiêu sản phẩm là dự đoán tương lai theo ngày/tháng, ưu tiên global hoặc rolling temporal split.

## 6. Tránh leakage trong hệ gợi ý

Các lỗi phổ biến:

- Tính item popularity từ toàn bộ dữ liệu, gồm cả test.
- Tạo item-item similarity bằng các tương tác tương lai.
- Tính user profile từ lịch sử sau cutoff.
- Chuẩn hóa hoặc chọn feature bằng toàn bộ dữ liệu trước khi split.
- Dùng test để chọn K, threshold hoặc thuật toán.
- Đưa item chưa phát hành tại thời điểm dự đoán vào candidate set.
- Lọc item đã xem dựa trên lịch sử tương lai mà hệ thống chưa thể biết.

Mọi thống kê như popularity, item similarity, user profile và candidate catalog phải được tạo từ dữ liệu có sẵn tại snapshot tương ứng.

## 7. Chuẩn hóa dữ liệu tương tác

Trước khi split, kiểm tra:

- user_id, item_id không null.
- timestamp có timezone hoặc quy ước timezone rõ ràng.
- Rating nằm trong miền hợp lệ.
- Event trùng lặp có quy tắc xử lý.
- Một user-item pair có thể có nhiều sự kiện; cần quyết định dùng lần cuối, tổng số lần hoặc decay theo thời gian.
- Item bị xóa/ẩn hoặc không còn khả dụng cần được xử lý theo trạng thái tại thời điểm dự đoán.

Với bài này, mỗi user-item pair trong một snapshot được xem là một tương tác gần nhất. Nếu rating cuối cùng dưới ngưỡng positive, pair đó không được coi là positive trong ma trận huấn luyện; tuy nhiên nó vẫn được tính là item đã biết khi lọc đề xuất lặp lại.

## 8. Xây dựng baseline phổ biến (popularity)

Baseline đơn giản nhất xếp hạng item theo số lượng positive interactions trong train:

\[
pop(i)=\sum_u \mathbb{1}[positive(u,i)].
\]

Ưu điểm:

- Dễ triển khai và giải thích.
- Không cần user history để tạo danh sách.
- Hữu ích cho người dùng mới.
- Là mốc kiểm tra xem collaborative filtering có thực sự thêm giá trị.

Hạn chế:

- Ưu tiên item phổ biến.
- Ít cá nhân hóa.
- Khó khám phá item mới hoặc niche items.
- Có thể khuếch đại popularity bias.

Baseline có thể được cải thiện bằng popularity theo cửa sổ thời gian, category, khu vực hoặc nhóm người dùng, miễn là mọi thống kê chỉ dùng dữ liệu có trước prediction time.

## 9. Collaborative filtering item-item

Item-item collaborative filtering dựa trên ý tưởng: nếu nhiều người dùng tương tác với hai item, hai item có thể có mức độ liên quan.

Tạo ma trận nhị phân \(X\):

\[
X_{u,i}=
\begin{cases}
1 & \text{nếu user }u\text{ có positive interaction với item }i\\
0 & \text{ngược lại}
\end{cases}
\]

Đồng xuất hiện giữa item:

\[
C=X^\top X.
\]

Cosine similarity:

\[
sim(i,j)=\frac{C_{ij}}{\sqrt{C_{ii}C_{jj}}}.
\]

Đường chéo được đặt bằng 0 khi tạo danh sách item liên quan để không tự gợi ý chính item đó.

## 10. Tạo điểm gợi ý cho người dùng

Với user \(u\), mô hình cộng similarity từ các item user đã tương tác:

\[
score(u,j)=\sum_{i\in H_u}X_{u,i}\,sim(i,j),
\]

trong đó \(H_u\) là tập positive items trong lịch sử train của user.

Sau khi tính score:

1. Loại item user đã tương tác trước snapshot.
2. Loại item không còn khả dụng tại thời điểm phục vụ.
3. Xếp hạng score giảm dần.
4. Trả về top-K item.

Có thể thêm shrinkage hoặc minimum co-occurrence để giảm similarity không ổn định từ các item chỉ có rất ít người tương tác.

## 11. User-user collaborative filtering

User-user CF so sánh độ tương đồng giữa các user dựa trên lịch sử tương tác. Một user được gợi ý item mà những user tương tự đã thích.

Ưu điểm:

- Cách giải thích trực quan qua nhóm người dùng tương tự.
- Có thể hữu ích khi số user và item không quá lớn.

Hạn chế:

- Số user lớn làm tính similarity tốn kém.
- User history thay đổi khiến neighbor cần cập nhật.
- Sparsity làm similarity không ổn định.
- Tương đồng giữa user có thể thay đổi theo thời gian.

Item-item thường phù hợp khi catalog ổn định hơn user population hoặc cần cache danh sách item liên quan.

## 12. Matrix factorization cổ điển

Matrix factorization biểu diễn user và item bằng vector latent:

\[
\hat r_{ui}=\mu+b_u+b_i+p_u^\top q_i,
\]

trong đó:

- \(\mu\): rating trung bình.
- \(b_u,b_i\): bias của user và item.
- \(p_u,q_i\): latent factors.

Với explicit rating, có thể tối ưu regularized squared error. Với implicit feedback, cần dùng objective phù hợp với positive interactions và confidence, không coi mọi ô 0 là negative chắc chắn.

Matrix factorization có thể cải thiện cá nhân hóa nhưng cần chọn latent dimension, regularization và cách tối ưu. Các tham số phải được chọn trên validation theo thời gian.

## 13. Cold-start

### 13.1. User mới

Không có lịch sử tương tác để tính user-item score. Các hướng xử lý:

- Popularity baseline.
- Gợi ý theo onboarding preference.
- Contextual/popularity theo khu vực hoặc thời điểm.
- Content-based nếu người dùng cung cấp sở thích.

### 13.2. Item mới

Item chưa xuất hiện trong train không có collaborative signal. Có thể dùng:

- Metadata: category, brand, text, image hoặc tags.
- Editorial/promoted placement theo chính sách.
- Exploration có kiểm soát.
- Popularity sau khi có đủ tương tác.

Không đưa item tương lai vào catalog của test nếu tại prediction time item đó chưa được phát hành hoặc chưa khả dụng.

## 14. Candidate generation và ranking

Hệ gợi ý thường có hai bước:

1. **Candidate generation:** tạo tập item có thể gợi ý, ví dụ top popular, item gần với lịch sử hoặc item từ nhiều nguồn.
2. **Ranking:** xếp hạng candidate bằng score cá nhân hóa hoặc mô hình học máy.

Trong dự án nhỏ, item-item CF có thể vừa tạo candidate vừa xếp hạng. Trong hệ thống lớn, tách hai bước giúp mở rộng catalog và áp dụng ràng buộc sản phẩm.

Offline metric phụ thuộc candidate set. So sánh các mô hình phải dùng cùng candidate set hoặc mô tả rõ khác biệt.

## 15. Đánh giá top-K recommendation

### 15.1. Precision@K

Tỷ lệ item trong top-K là relevant:

\[
Precision@K=\frac{|R_u^K\cap T_u|}{K}.
\]

### 15.2. Recall@K

Tỷ lệ relevant items được tìm thấy trong top-K:

\[
Recall@K=\frac{|R_u^K\cap T_u|}{|T_u|}.
\]

### 15.3. NDCG@K

NDCG thưởng item relevant xuất hiện ở vị trí cao:

\[
DCG@K=\sum_{r=1}^{K}\frac{rel_r}{\log_2(r+1)},\qquad
NDCG@K=\frac{DCG@K}{IDCG@K}.
\]

Trong ví dụ nhị phân, \(rel_r\) bằng 1 nếu item ở vị trí r nằm trong tập target và bằng 0 nếu không.

### 15.4. Catalog coverage

Catalog coverage đo tỷ lệ item trong catalog xuất hiện ít nhất một lần trong các danh sách gợi ý. Một mô hình có Recall@K tốt nhưng chỉ đề xuất một nhóm rất nhỏ item có thể thiếu diversity.

Metric cần được tính macro theo user hoặc theo quy tắc nghiệp vụ đã xác định. Với user không có positive target trong cửa sổ đánh giá, Recall@K không xác định; cần nêu cách loại hoặc xử lý nhóm này.

## 16. Negative sampling và giới hạn offline evaluation

Với implicit feedback, item không được tương tác thường là unlabeled, không phải negative chắc chắn. Nếu đánh giá bằng cách lấy một vài negative samples, kết quả phụ thuộc cách lấy mẫu.

Các lựa chọn:

- Full-catalog ranking trên các item có thể phục vụ.
- Sampled ranking với cùng candidate set cho mọi mô hình.
- Đánh giá theo impression logs nếu biết item nào thực sự được hiển thị.

Full catalog gần với bài toán xếp hạng hơn nhưng tốn chi phí khi catalog lớn. Sampled negatives dễ tính nhưng metric có thể cao hơn nhiều so với full-catalog. Luôn ghi rõ candidate protocol.

## 17. Định nghĩa validation và test đúng thời điểm

Một quy trình nhất quán:

1. Fit popularity và item-item model trên train.
2. Tạo validation targets từ positive interactions trong validation window, loại các item đã thấy trước train cutoff.
3. Chọn K, shrinkage hoặc mô hình dựa trên validation.
4. Khóa cấu hình.
5. Refit trên toàn bộ dữ liệu trước test cutoff (train + validation).
6. Tạo test targets từ test window, loại item đã thấy trước test cutoff.
7. Đánh giá một lần trên test và báo rõ số user/item đủ điều kiện.

Không dùng test để chọn hyperparameter hoặc điều chỉnh ngưỡng.

## 18. Phân tích theo segment

Metric tổng có thể che giấu khác biệt giữa:

- User mới và user có lịch sử dài.
- User ít tương tác và user hoạt động nhiều.
- Item phổ biến và item ít phổ biến.
- Category, khu vực hoặc thiết bị.
- Cohort theo thời gian.

Với mỗi segment, báo số user, số target items, Recall@K/NDCG@K và catalog coverage nếu phù hợp. Không kết luận chắc chắn từ nhóm có quá ít user hoặc target items.

## 19. Ví dụ Python: chia dữ liệu theo thời gian

Giả sử ratings là DataFrame có user_id, item_id, rating và timestamp; timestamp là Unix seconds. Các mốc bên dưới minh họa dataset có lịch sử trước ngày 2024-01-01 và còn dữ liệu đến hết tháng 2; cần chọn cutoff theo lịch sử và chu kỳ nghiệp vụ của dataset thật.

~~~python
import pandas as pd

events = ratings.dropna(
    subset=["user_id", "item_id", "rating", "timestamp"]
).copy()
events["event_time"] = pd.to_datetime(
    events["timestamp"], unit="s", utc=True
)
events = events.sort_values("event_time").reset_index(drop=True)

train_end = pd.Timestamp("2024-01-01", tz="UTC")
valid_end = pd.Timestamp("2024-02-01", tz="UTC")
test_end = pd.Timestamp("2024-03-01", tz="UTC")

train_all = events[events["event_time"] < train_end].copy()
valid_all = events[
    (events["event_time"] >= train_end)
    & (events["event_time"] < valid_end)
].copy()
train_valid_all = events[events["event_time"] < valid_end].copy()
test_all = events[
    (events["event_time"] >= valid_end)
    & (events["event_time"] < test_end)
].copy()

assert not train_all.empty
assert not valid_all.empty
assert not test_all.empty
assert train_all["event_time"].max() < valid_all["event_time"].min()
assert valid_all["event_time"].max() < test_all["event_time"].min()
~~~

Nếu timestamp đã là datetime, không dùng unit="s"; chuyển timezone theo quy ước nguồn dữ liệu. Nếu cần đánh giá nhiều tháng, tạo rolling windows thay vì chỉ chọn một cutoff.

## 20. Ví dụ Python: fit item-item collaborative filtering

Ví dụ dùng ma trận user-item sparse và cosine similarity. Các ID trong ví dụ giả định là kiểu đồng nhất và có thể sắp xếp; với ID hỗn hợp, hãy tạo mapping ổn định từ metadata.

~~~python
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix

def fit_item_cf(history_all, positive_threshold=4):
    # Với mỗi user-item, giữ rating gần nhất trước snapshot.
    latest = (
        history_all.sort_values("event_time")
        .drop_duplicates(["user_id", "item_id"], keep="last")
    )
    positive = latest[latest["rating"] >= positive_threshold].copy()

    if positive.empty:
        raise ValueError("No positive interactions in training history.")

    user_ids = pd.Index(sorted(history_all["user_id"].unique()))
    # Collaborative catalog: items with at least one positive train interaction.
    item_ids = pd.Index(sorted(positive["item_id"].unique()))
    user_index = {value: idx for idx, value in enumerate(user_ids)}
    item_index = {value: idx for idx, value in enumerate(item_ids)}

    rows = positive["user_id"].map(user_index).to_numpy()
    cols = positive["item_id"].map(item_index).to_numpy()
    matrix = csr_matrix(
        (np.ones(len(positive)), (rows, cols)),
        shape=(len(user_ids), len(item_ids)),
        dtype=np.float32,
    )

    cooccurrence = (matrix.T @ matrix).tocsr()
    norms = np.sqrt(cooccurrence.diagonal())
    inv_norms = np.divide(
        1.0,
        norms,
        out=np.zeros_like(norms),
        where=norms > 0,
    )
    similarity = (
        cooccurrence
        .multiply(inv_norms[:, None])
        .multiply(inv_norms[None, :])
        .tocsr()
    )
    similarity.setdiag(0)
    similarity.eliminate_zeros()

    popularity = (
        positive.groupby("item_id").size()
        .reindex(item_ids, fill_value=0)
        .to_numpy(dtype=float)
    )
    history = {
        user: set(group["item_id"])
        for user, group in history_all.groupby("user_id")
    }

    return {
        "matrix": matrix,
        "similarity": similarity,
        "user_ids": user_ids,
        "item_ids": item_ids,
        "user_index": user_index,
        "item_index": item_index,
        "popularity": popularity,
        "history": history,
    }

item_model = fit_item_cf(train_all)
~~~

Ma trận similarity có kích thước item × item. Collaborative catalog trong ví dụ chỉ gồm item có ít nhất một positive interaction trước cutoff; item mới hoặc chưa có positive history cần content-based/exploration fallback và được phản ánh trong target catalog coverage. Với catalog rất lớn, ma trận đầy đủ có thể tốn bộ nhớ; production thường giữ top-neighbors cho mỗi item, tính theo block hoặc dùng approximate nearest neighbors. Đoạn code là baseline minh họa cho catalog nhỏ/vừa.

## 21. Ví dụ Python: tạo top-K recommendation

~~~python
import numpy as np

def recommend_popular(model, user_id, k=10):
    scores = model["popularity"].copy()
    seen = model["history"].get(user_id, set())
    seen_idx = [
        model["item_index"][item]
        for item in seen
        if item in model["item_index"]
    ]
    scores[seen_idx] = -np.inf
    order = np.lexsort((-model["popularity"], -scores))
    return [
        model["item_ids"][idx]
        for idx in order
        if np.isfinite(scores[idx])
    ][:k]


def recommend_item_cf(model, user_id, k=10):
    if user_id not in model["user_index"]:
        return recommend_popular(model, user_id, k)

    user_idx = model["user_index"][user_id]
    user_vector = model["matrix"].getrow(user_idx)
    scores = (user_vector @ model["similarity"]).toarray().ravel()

    seen = model["history"].get(user_id, set())
    seen_idx = [
        model["item_index"][item]
        for item in seen
        if item in model["item_index"]
    ]
    scores[seen_idx] = -np.inf

    valid = np.isfinite(scores)
    if not valid.any() or scores[valid].max() <= 0:
        return recommend_popular(model, user_id, k)

    order = np.lexsort((-model["popularity"], -scores))
    return [
        model["item_ids"][idx]
        for idx in order
        if np.isfinite(scores[idx])
    ][:k]

print(recommend_item_cf(item_model, user_id="u_104", k=10))
~~~

User mới nhận popularity fallback. User đã có history nhưng không có neighbor score dương cũng nhận fallback. Trong sản phẩm thật, cần thêm availability filter, category constraints và chính sách diversity sau khi tạo ranking.

## 22. Ví dụ Python: tạo target và tính ranking metrics

Target chỉ gồm positive items xuất hiện trong future window, chưa được user tương tác trước snapshot và thuộc catalog đã biết tại snapshot.

~~~python
import math
import numpy as np

def build_targets(future_all, history_all, catalog, threshold=4):
    latest_future = (
        future_all.sort_values("event_time")
        .drop_duplicates(["user_id", "item_id"], keep="last")
    )
    positive_future = latest_future[
        latest_future["rating"] >= threshold
    ]
    seen = {
        user: set(group["item_id"])
        for user, group in history_all.groupby("user_id")
    }

    targets = {}
    catalog = set(catalog)
    for user, group in positive_future.groupby("user_id"):
        future_items = set(group["item_id"])
        eligible = (future_items & catalog) - seen.get(user, set())
        if eligible:
            targets[user] = eligible
    return targets


def target_catalog_coverage(future_all, history_all, catalog, threshold=4):
    latest_future = (
        future_all.sort_values("event_time")
        .drop_duplicates(["user_id", "item_id"], keep="last")
    )
    positive_future = latest_future[
        latest_future["rating"] >= threshold
    ]
    seen = {
        user: set(group["item_id"])
        for user, group in history_all.groupby("user_id")
    }

    catalog = set(catalog)
    eligible_count = 0
    covered_count = 0
    for user, group in positive_future.groupby("user_id"):
        unseen = set(group["item_id"]) - seen.get(user, set())
        eligible_count += len(unseen)
        covered_count += len(unseen & catalog)

    return (
        covered_count / eligible_count
        if eligible_count else float("nan")
    )


def evaluate_top_k(model, targets, recommender, k=10):
    warm_users = [
        user for user, items in targets.items()
        if items and user in model["user_index"]
    ]
    cold_users = [
        user for user, items in targets.items()
        if items and user not in model["user_index"]
    ]

    def score_group(users):
        recalls, precisions, ndcgs = [], [], []
        recommended_items = set()

        for user in users:
            relevant = targets[user]
            ranked = recommender(model, user, k)
            recommended_items.update(ranked)
            hits = [1 if item in relevant else 0 for item in ranked]

            hit_count = sum(hits)
            recalls.append(hit_count / len(relevant))
            precisions.append(hit_count / k)

            dcg = sum(
                hit / math.log2(rank + 1)
                for rank, hit in enumerate(hits, start=1)
            )
            ideal_hits = min(len(relevant), k)
            idcg = sum(
                1 / math.log2(rank + 1)
                for rank in range(1, ideal_hits + 1)
            )
            ndcgs.append(dcg / idcg if idcg else 0.0)

        return {
            "recall": float(np.mean(recalls)) if recalls else float("nan"),
            "precision": float(np.mean(precisions)) if precisions else float("nan"),
            "ndcg": float(np.mean(ndcgs)) if ndcgs else float("nan"),
            "recommended_items": recommended_items,
        }

    warm_scores = score_group(warm_users)
    cold_scores = score_group(cold_users)
    all_scores = score_group(warm_users + cold_users)
    return {
        "warm_users": len(warm_users),
        "cold_users": len(cold_users),
        "warm_recall": warm_scores["recall"],
        "warm_precision": warm_scores["precision"],
        "warm_ndcg": warm_scores["ndcg"],
        "cold_recall": cold_scores["recall"],
        "cold_precision": cold_scores["precision"],
        "cold_ndcg": cold_scores["ndcg"],
        "recall": all_scores["recall"],
        "precision": all_scores["precision"],
        "ndcg": all_scores["ndcg"],
        "catalog_coverage": (
            len(all_scores["recommended_items"]) / len(model["item_ids"])
            if len(model["item_ids"]) else 0.0
        ),
    }
~~~

`build_targets` chỉ giữ future items đã có trong catalog ở snapshot. `target_catalog_coverage` đo tỷ lệ positive user-item targets chưa từng thấy mà catalog có thể phục vụ; cần báo riêng vì item mới ngoài catalog không được chấm điểm trong ranking metrics. Precision trong ví dụ dùng mẫu số K cố định. Nếu hệ thống có thể trả ít hơn K item, cần quyết định rõ dùng K cố định hay số item thực trả và giữ quy tắc nhất quán. Hàm báo metric warm và cold riêng, đồng thời báo metric gộp; item-CF dùng popularity fallback cho cold user. Khi đọc kết quả, luôn xem số user ở từng nhóm để tránh một metric macro bị chi phối bởi nhóm quá nhỏ.

## 23. Ví dụ Python: validation, refit và test

~~~python
# Chọn cấu hình trên validation.
validation_targets = build_targets(
    valid_all,
    train_all,
    catalog=item_model["item_ids"],
)

popular_valid = evaluate_top_k(
    item_model,
    validation_targets,
    recommend_popular,
    k=10,
)
item_cf_valid = evaluate_top_k(
    item_model,
    validation_targets,
    recommend_item_cf,
    k=10,
)

# Sau khi khóa K và cấu hình, refit trên dữ liệu có trước test.
final_model = fit_item_cf(train_valid_all)
test_targets = build_targets(
    test_all,
    train_valid_all,
    catalog=final_model["item_ids"],
)

popular_test = evaluate_top_k(
    final_model,
    test_targets,
    recommend_popular,
    k=10,
)
item_cf_test = evaluate_top_k(
    final_model,
    test_targets,
    recommend_item_cf,
    k=10,
)

validation_target_coverage = target_catalog_coverage(
    valid_all, train_all, item_model["item_ids"]
)
test_target_coverage = target_catalog_coverage(
    test_all, train_valid_all, final_model["item_ids"]
)

print("Validation popularity:", popular_valid)
print("Validation item-CF:", item_cf_valid)
print("Validation target catalog coverage:", validation_target_coverage)
print("Test popularity:", popular_test)
print("Test item-CF:", item_cf_test)
print("Test target catalog coverage:", test_target_coverage)
~~~

Validation và test dùng hai snapshot khác nhau: validation model chỉ biết train; test model biết train+validation. Không dùng kết quả test để đổi K hoặc thuật toán. Nếu cần tune nhiều tham số, dùng nhiều validation windows hoặc nested temporal evaluation.

## 24. Đọc kết quả và phân tích lỗi

Khi item-CF tốt hơn popularity:

- Xem Recall@K và NDCG@K tăng bao nhiêu.
- Kiểm tra catalog coverage có giảm quá mạnh không.
- Xem cold-user coverage và warm-user performance riêng.
- Kiểm tra kết quả theo user activity và item popularity.
- Kiểm tra các nhóm item mới hoặc ít tương tác.

Nếu item-CF không vượt baseline, có thể:

- Dữ liệu quá sparse.
- Positive threshold chưa phù hợp.
- Catalog hoặc candidate set quá rộng.
- Item co-occurrence chưa đủ.
- User history quá ngắn.
- Tập validation/test có phân phối khác.

Không tune mô hình để tối ưu một metric tổng nếu điều đó làm giảm nghiêm trọng nhóm người dùng hoặc mục tiêu sản phẩm khác.

## 25. Giới hạn của offline evaluation

Offline evaluation dựa trên những tương tác đã quan sát. Nó không cho biết chắc chắn người dùng sẽ phản ứng thế nào với danh sách gợi ý mới vì:

- Người dùng chỉ có thể tương tác với item đã được hiển thị.
- Chính sách cũ ảnh hưởng dữ liệu thu thập.
- Popularity và position bias tác động đến click.
- Item không được click có thể chưa từng được nhìn thấy.
- Việc gợi ý thay đổi hành vi và tạo feedback loop.

Offline metrics hữu ích để sàng lọc mô hình, nhưng trước khi rollout rộng cần kiểm tra online hoặc đánh giá có kiểm soát nếu sản phẩm cho phép.

## 26. Thiết kế online experiment

Một A/B test cơ bản:

1. Xác định giả thuyết và primary metric, ví dụ conversion hoặc watch time.
2. Randomize ở đơn vị phù hợp (user/session), tránh một user đổi nhóm liên tục.
3. Giữ control là hệ thống hiện tại và treatment là recommender mới.
4. Định nghĩa guardrails: latency, error rate, diversity, complaint hoặc return rate.
5. Chọn thời gian chạy đủ bao phủ chu kỳ hoạt động.
6. Kiểm tra sample ratio mismatch và instrumentation.
7. Phân tích effect size và uncertainty, không chỉ p-value.
8. Theo dõi tác động theo segment và kiểm tra feedback loop.

Không triển khai online chỉ vì một offline metric tăng nhỏ nếu chưa xem độ bất định, guardrails và chi phí.

## 27. Triển khai và cập nhật mô hình

Một pipeline định kỳ có thể gồm:

- Ingest interaction events có event time và ingestion time.
- Làm sạch, deduplicate và tạo positive interactions.
- Tạo snapshot dữ liệu theo cutoff.
- Fit popularity và item-item similarity.
- Lưu model artifact cùng mapping user/item, cutoff và dataset version.
- Sinh top-K lists hoặc phục vụ ranking trực tuyến.
- Lọc item đã xem, không khả dụng hoặc vi phạm chính sách.
- Theo dõi latency, coverage, score distribution và delayed outcomes.
- Rebuild khi đủ dữ liệu mới và sau khi validation đạt tiêu chí.

Khi cập nhật model, version hóa cả similarity matrix, item catalog, mapping và quy tắc positive event. Chỉ lưu ma trận mà không lưu mapping có thể khiến item index bị gán nhầm sau khi catalog thay đổi.

## 28. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Random split cho tương tác theo thời gian | Leakage từ tương lai | Global/rolling temporal split |
| Tính popularity trên toàn dữ liệu | Test information lọt vào train | Tính từ snapshot train |
| Xem mọi tương tác vắng mặt là negative | Sai giả định implicit feedback | Phân biệt unlabeled và negative |
| Không lọc item đã tương tác | Gợi ý lại item đã biết | Seen-item filtering theo snapshot |
| Dùng test để chọn K | Overfit test | Chọn K trên validation |
| Chỉ báo metric warm users | Che giấu cold-start | Báo warm/cold counts và coverage |
| Candidate set khác nhau giữa mô hình | Metric không so sánh được | Dùng cùng candidate protocol |
| Không xử lý item mới | Item mới không bao giờ được gợi ý | Metadata/exploration/popularity fallback |
| Chỉ nhìn Recall@K | Bỏ qua thứ tự và diversity | Thêm NDCG@K, coverage và guardrails |
| Dùng full similarity matrix cho catalog lớn | Tốn bộ nhớ | Top-neighbor sparse hoặc block computation |
| Bỏ qua popularity bias | Danh sách lặp lại item phổ biến | Theo dõi long-tail exposure/diversity |
| Coi offline gain là online gain | Kết quả sản phẩm không như kỳ vọng | A/B test và guardrail |

## 29. Bài tập thực hành

### Bài tập 1 — Chọn temporal split

Một nền tảng có dữ liệu tương tác trong 18 tháng và muốn dự đoán item người dùng sẽ quan tâm trong tháng kế tiếp.

1. Đề xuất train, validation và test windows.
2. Vì sao random split có thể gây leakage?
3. Khi nào nên dùng rolling-origin evaluation?

### Bài tập 2 — Explicit và implicit feedback

Dataset có rating 1–5, click và purchase.

1. Đề xuất một quy tắc positive interaction.
2. Nêu cách xử lý rating thấp.
3. Vì sao không thể xem mọi item không xuất hiện là negative?

### Bài tập 3 — Tính ranking metrics

Với user A, target relevant items là {i2, i5, i8}. Mô hình trả top-5 là [i5, i1, i2, i9, i4].

1. Tính Precision@5.
2. Tính Recall@5.
3. Tính DCG@5 và NDCG@5 với binary relevance.

### Bài tập 4 — Cold-start

Một item mới phát hành chưa có tương tác nhưng có category, brand và mô tả.

1. Vì sao item-item CF không có similarity đáng tin?
2. Đề xuất hai phương án đưa item vào candidate set.
3. Cần theo dõi metric nào để biết item mới có được khám phá?

### Bài tập 5 — Baseline thắng collaborative filtering

Popularity đạt Recall@10 là 0,19; item-CF đạt 0,18. Item-CF có NDCG@10 cao hơn nhưng catalog coverage thấp hơn.

1. Có thể kết luận popularity tốt hơn toàn diện không?
2. Cần xem thêm segment/metric nào?
3. Đề xuất một thay đổi item-CF có thể thử trên validation.

### Bài tập 6 — Leakage trong test

Nhóm tính item popularity từ toàn bộ 18 tháng dữ liệu rồi dùng nó làm fallback khi đánh giá test ở tháng 18.

1. Vì sao đây là leakage?
2. Popularity phải được tính từ dữ liệu nào?
3. Nếu muốn test mô hình cập nhật hàng tuần, thiết kế lại split ra sao?

## 30. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Có thể dùng 12 tháng đầu làm train, tháng 13–14 làm validation và tháng 15–18 làm test theo các cửa sổ cố định, hoặc dùng rolling windows để có nhiều điểm đánh giá. Random split có thể đưa tương tác sau này của user/item vào train trong khi đánh giá tương tác trước đó. Rolling-origin phù hợp khi mô hình được cập nhật định kỳ và cần đo độ ổn định qua nhiều giai đoạn.

### Đáp án Bài tập 2

Ví dụ dùng purchase làm positive mạnh, click làm positive yếu hơn hoặc chỉ dùng rating từ 4 trở lên. Rating 1–2 có thể là negative explicit; rating 3 có thể trung tính tùy định nghĩa. Item không xuất hiện có thể chưa được hiển thị, nên thường là unlabeled chứ không phải negative chắc chắn.

### Đáp án Bài tập 3

Có 2 hits trong 5 item nên Precision@5 = 2/5 = 0,4. Có 2 trong 3 target items nên Recall@5 = 2/3 ≈ 0,667. Với thứ hạng 1-based, DCG@5 = 1/log2(2) + 1/log2(4) = 1,5. IDCG@5 = 1 + 1/log2(3) + 1/log2(4) ≈ 2,131; NDCG@5 ≈ 1,5/2,131 ≈ 0,704.

### Đáp án Bài tập 4

Item mới chưa có co-occurrence nên item-item similarity không có cơ sở. Có thể dùng content-based similarity từ category/brand/text, hoặc đưa vào controlled exploration/editorial candidate pool. Theo dõi new-item exposure, click/conversion theo cohort, catalog coverage và tỷ lệ item mới được gợi ý.

### Đáp án Bài tập 5

Không thể kết luận popularity tốt hơn toàn diện vì item-CF có NDCG@10 cao hơn, tức có thể xếp relevant items lên vị trí tốt hơn; coverage thấp hơn cũng là trade-off. Xem precision, recall, NDCG, coverage, diversity, warm/cold users, activity và long-tail items. Trên validation có thể thử shrinkage/minimum co-occurrence, điều chỉnh candidate mix hoặc kết hợp popularity với item-CF.

### Đáp án Bài tập 6

Popularity dùng các tương tác ở tương lai so với snapshot test nên mô hình đã biết item nào trở nên phổ biến sau thời điểm dự đoán. Tính popularity chỉ từ dữ liệu trước test cutoff. Với cập nhật hàng tuần, tạo rolling windows: mỗi tuần chỉ dùng lịch sử đến cuối tuần trước để fit và đánh giá trên tuần tiếp theo.

## 31. Checklist trước khi hoàn thành dự án

- [ ] Đã xác định user, item, target event và prediction time.
- [ ] Đã định nghĩa positive interaction và xử lý explicit/implicit feedback.
- [ ] Đã kiểm tra timestamp, timezone, duplicate và event semantics.
- [ ] Đã tạo train/validation/test theo thời gian.
- [ ] Mọi popularity, similarity và user history chỉ dùng dữ liệu trước cutoff.
- [ ] Đã loại item đã tương tác theo snapshot trước prediction.
- [ ] Đã xây dựng popularity baseline.
- [ ] Đã xây dựng item-item collaborative filtering.
- [ ] Đã có fallback cho user mới và chiến lược cho item mới.
- [ ] Đã cố định candidate protocol khi so sánh.
- [ ] Đã tính Precision@K, Recall@K, NDCG@K và catalog coverage.
- [ ] Đã báo warm/cold users, target counts và catalog coverage.
- [ ] Validation dùng để chọn K/cấu hình; test chỉ đánh giá cuối.
- [ ] Đã phân tích theo user activity, item popularity và cohort.
- [ ] Đã nêu giới hạn offline evaluation và selective exposure.
- [ ] Đã xác định online experiment/guardrails trước rollout.
- [ ] Đã version hóa data snapshot, mapping, model và cutoff.

**Một hệ gợi ý đáng tin cậy bắt đầu từ đúng thời điểm dự đoán và một phép chia dữ liệu không nhìn thấy tương lai.** Hãy xây dựng popularity baseline trước, thêm item-item collaborative filtering, đánh giá top-K trên candidate catalog hợp lệ và báo riêng cold-start cùng catalog coverage. Chỉ chọn cấu hình sau validation; giữ test tương lai cho đánh giá cuối. Offline metrics giúp sàng lọc mô hình, còn tác động sản phẩm cần được xác nhận bằng thử nghiệm phù hợp và monitoring sau triển khai.
