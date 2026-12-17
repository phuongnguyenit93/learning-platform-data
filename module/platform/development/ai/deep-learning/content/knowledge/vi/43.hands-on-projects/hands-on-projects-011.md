# Thực hành so sánh hệ gợi ý học sâu với matrix factorization trên cùng các mốc thời gian và tập ứng viên

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Dự án thực hành  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; dự án tập trung vào recommender systems, so sánh Matrix Factorization (MF) với mô hình gợi ý học sâu trên cùng dữ liệu lịch sử, cùng thời điểm mô phỏng và cùng tập ứng viên cho từng người dùng.

Một recommender có thể đạt Recall@K cao hơn vì mô hình tốt hơn, nhưng cũng có thể chỉ vì nó được đánh giá trên một tập ứng viên dễ hơn. Tương tự, nếu một mô hình được huấn luyện bằng dữ liệu đến tháng 6 còn mô hình kia chỉ dùng dữ liệu đến tháng 4, hoặc một mô hình được phép nhìn thấy item mới phát hành trong khi mô hình kia không được, phép so sánh không còn công bằng.

Dự án này xây dựng một temporal backtest: tại mỗi mốc thời gian, hệ thống chỉ dùng interactions và catalog metadata đã có thể biết tại mốc đó để huấn luyện và tạo candidate pool. Sau đó hai mô hình cùng xếp hạng chính xác các candidate IDs đó cho cùng users. Các interactions trong một horizon tương lai đóng vai trò ground truth để tính ranking metrics. Lặp lại quy trình ở nhiều mốc giúp quan sát hiệu năng khi dữ liệu và sở thích thay đổi theo thời gian.

Hai mô hình được so sánh là Matrix Factorization dùng user/item embeddings và dot product, cùng một neural recommender dùng embeddings và MLP để học tương tác phi tuyến. Cả hai nhận cùng user/item IDs, cùng positive interactions, cùng negative-sampling protocol, cùng train/validation/test horizons và cùng candidate sets. Dự án dùng implicit feedback làm ví dụ chính; nếu dữ liệu có ratings tường minh, cần đổi mục tiêu và metric cho phù hợp.

Kết quả cuối không chỉ là một con số accuracy. Người học phải lưu candidate sets, temporal snapshots, model versions, ranking metrics, coverage, catalog/popularity bias, thời gian huấn luyện và inference cost. Mục tiêu là tạo một so sánh có thể tái lập, không rò rỉ tương lai và cho phép người khác kiểm tra rằng hai mô hình thực sự được đánh giá trong cùng điều kiện.

Sau dự án, người học có thể:

1. Xây dựng temporal train/validation/test windows tại nhiều cutoffs.
2. Tạo catalog snapshot và candidate set cố định theo user và thời điểm.
3. Huấn luyện MF và neural recommender trên cùng implicit interactions.
4. Dùng chung negative-sampling protocol và evaluation candidates.
5. Tính Recall@K, Precision@K, NDCG@K, MRR và coverage.
6. Phát hiện temporal leakage, candidate leakage và user/item cold-start.
7. So sánh kết quả theo từng cutoff, cohort và segment.
8. Đánh giá độ ổn định qua nhiều random seeds và paired comparisons.
9. Viết báo cáo kết quả, giới hạn và khuyến nghị triển khai.

## 1. Mục tiêu và câu hỏi nghiên cứu

### 1.1. Mục tiêu

Xây dựng hai hệ thống xếp hạng implicit-feedback:

- **Matrix Factorization:** biểu diễn mỗi user và item bằng vector embedding; score là dot product cộng bias.
- **Deep Recommender:** dùng user/item embeddings, kết hợp các tương tác như concatenation, element-wise product và absolute difference qua MLP để tạo score phi tuyến.

Hai mô hình được huấn luyện và đánh giá tại cùng các thời điểm. Với mỗi user tại mỗi cutoff, cả hai nhận đúng cùng danh sách candidate items. Từ đó có thể so sánh chất lượng xếp hạng một cách trực tiếp.

### 1.2. Câu hỏi nghiên cứu chính

1. Deep recommender có cải thiện Recall@K hoặc NDCG@K so với MF trên cùng candidate sets không?
2. Chênh lệch giữa hai mô hình có ổn định qua các temporal cutoffs không?
3. Mô hình nào suy giảm ít hơn khi phân phối tương tác thay đổi?
4. Cải thiện ranking có đi kèm chi phí huấn luyện, lưu trữ hoặc inference cao hơn không?
5. Kết quả tổng thể có che giấu suy giảm ở nhóm user ít hoạt động hoặc item ít phổ biến không?

### 1.3. Giả thuyết có thể kiểm chứng

Ví dụ:

- H1: Neural recommender có NDCG@10 cao hơn MF tại các cutoffs có đủ lịch sử tương tác.
- H2: MF có thời gian huấn luyện và inference thấp hơn khi số user/item lớn.
- H3: Chênh lệch chất lượng giữa hai mô hình thay đổi theo mức độ hoạt động của user và độ phổ biến của item.

Các giả thuyết chỉ là định hướng. Không giả định neural recommender luôn tốt hơn vì mô hình phức tạp hơn.

### 1.4. Phạm vi thực nghiệm

Dự án dùng implicit feedback như click, add-to-cart, watch hoặc purchase. Một interaction được xem là positive event theo quy tắc nghiệp vụ được xác định trước. Việc không tương tác không mặc nhiên có nghĩa người dùng không thích item; trong bài này, unobserved items chỉ được dùng làm sampled negatives theo protocol đánh giá.

### 1.5. Luồng thực nghiệm

~~~mermaid
flowchart TD
    A[Interactions and catalog] --> B[Temporal snapshots]
    B --> C[Training positives and triplets]
    B --> D[Shared candidate manifest]
    C --> E[Matrix Factorization]
    C --> F[Deep recommender]
    D --> G[Score identical user-item pairs]
    E --> G
    F --> G
    G --> H[Ranking metrics by cutoff]
    H --> I[Paired comparison and cost report]
~~~

## 2. Bài toán và dữ liệu đầu vào

### 2.1. Bảng interactions

Mỗi dòng biểu diễn một sự kiện user-item:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| user_id | string/int | Định danh user đã pseudonymize |
| item_id | string/int | Định danh item |
| event_time | timestamp | Thời điểm hành động thực tế xảy ra |
| ingested_at | timestamp | Thời điểm sự kiện có mặt trong hệ thống |
| event_type | string | click, view, purchase, rating... |
| event_value | float (optional) | Giá trị/weight nếu protocol dùng |

event_time và ingested_at có vai trò khác nhau. Khi backtest tại cutoff t, chỉ dùng sự kiện đã xảy ra và đã được hệ thống biết tại t. Nếu một event xảy ra trước t nhưng chỉ được ingest sau t, không được đưa vào dữ liệu mô phỏng như thể hệ thống đã biết nó từ trước.

### 2.2. Bảng catalog

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| item_id | string/int | Định danh item |
| available_at | timestamp | Thời điểm item có thể được đề xuất |
| retired_at | timestamp/null | Thời điểm item không còn khả dụng |
| category | string | Nhóm item |
| metadata_version | string | Phiên bản metadata nếu có |

Catalog snapshot tại cutoff quyết định item nào có thể được đề xuất. Không dùng metadata được cập nhật sau cutoff nếu thông tin đó có thể ảnh hưởng đến eligibility hoặc feature values.

### 2.3. Định nghĩa positive event

Ví dụ:

- Click: positive nếu mục tiêu là engagement.
- Purchase: positive nếu mục tiêu là conversion.
- Watch duration: positive nếu thời lượng vượt ngưỡng được định trước.
- Rating: có thể chuyển thành positive khi rating đạt ngưỡng, hoặc dùng explicit-feedback objective riêng.

Nếu click và purchase có ý nghĩa khác nhau, không cộng tất cả thành một positive label mà không có quy tắc. Có thể chọn một event chính hoặc gán event weights và công bố rõ.

### 2.4. Khử trùng lặp và session events

Một user có thể click cùng item nhiều lần. Chọn cách xử lý trước:

- Deduplicate thành một positive user-item pair trong mỗi training window.
- Giữ tần suất làm interaction weight.
- Dùng recency weighting nếu mục tiêu cần ưu tiên hành vi gần đây.

Không để duplicate events làm số positives tăng giả tạo ở test. Cách deduplicate phải giống nhau ở mọi mô hình.

### 2.5. Người dùng và item trong phạm vi so sánh chính

MF và deep recommender dựa trên ID embeddings đều cần user/item đã xuất hiện trong training. Vì vậy, thí nghiệm chính là **warm-start comparison**:

- User evaluation có ít nhất một interaction hợp lệ trước cutoff.
- Candidate item có đủ lịch sử trong training theo ngưỡng đã định.
- User/item chưa từng thấy được báo cáo riêng như cold-start, không lẫn vào metric warm-start.

Nếu muốn đánh giá cold-start, cần thêm content features và thiết kế một thí nghiệm riêng để cả hai mô hình có cùng thông tin metadata.

## 3. Temporal backtesting tại nhiều mốc

### 3.1. Một cutoff và các cửa sổ

Với cutoff \(t\), định nghĩa:

- **Train:** events có event_time ≤ t và ingested_at ≤ t.
- **Validation:** events trong \((t,t+H_v]\).
- **Test:** events trong \((t+H_v,t+H_v+H_t]\).

Mô hình được huấn luyện bằng train. Validation dùng để chọn hyperparameters/checkpoint. Test chỉ được mở sau khi cấu hình đã cố định.

### 3.2. Nhiều cutoffs

Ví dụ ba cutoffs:

| Snapshot | Cutoff | Validation horizon | Test horizon |
|---|---|---|---|
| S0 | 31/03 | 01/04–14/04 | 15/04–28/04 |
| S1 | 30/04 | 01/05–14/05 | 15/05–28/05 |
| S2 | 31/05 | 01/06–14/06 | 15/06–28/06 |

Ngày chỉ minh họa. Chọn horizon phù hợp chu kỳ mua hàng/engagement và lượng dữ liệu. Nếu muốn các test windows độc lập về thời gian, tránh overlap. Nếu cố ý dùng rolling overlapping windows, cần tính đến tương quan khi phân tích thống kê.

### 3.3. Dữ liệu huấn luyện ở từng cutoff

Ở S1, các events trong tháng 4 đã xảy ra trước cutoff 30/04 nên có thể dùng để huấn luyện S1, dù chúng thuộc test horizon của S0. Đây là mô phỏng đúng cách một hệ thống được cập nhật khi thời gian trôi qua. Mỗi snapshot phải có train boundary riêng.

### 3.4. Catalog snapshot

Tại cutoff t, item chỉ eligible nếu:

\[
available\_at \leq t
\]

và chưa bị retire tại t:

\[
retired\_at\ \text{is null}\quad \text{or}\quad retired\_at>t.
\]

Candidate items phát hành sau cutoff không được đưa vào ranking của snapshot đó, kể cả khi chúng xuất hiện trong test horizon. Nếu sản phẩm cần đánh giá recommendation cho item mới phát hành trong horizon, đó là một protocol khác và cần xác định rõ thời điểm candidate generation.

### 3.5. Timezone và timestamp boundary

Chuẩn hóa timestamp về một timezone thống nhất, thường UTC. Ghi rõ cutoff inclusive/exclusive và xử lý event đúng tại ranh giới. Tránh so sánh chuỗi timestamp theo local timezone khác nhau.

## 4. Candidate sets phải giống nhau

### 4.1. Vì sao candidate set quan trọng?

Ranking metrics phụ thuộc trực tiếp vào items được đem ra xếp hạng. Nếu MF xếp hạng 100 candidates còn deep model xếp hạng 1.000 candidates, Recall@10 hoặc NDCG@10 không thể so sánh trực tiếp.

Candidate set phải được xây dựng một lần theo protocol, lưu lại, rồi tái sử dụng cho mọi model, seed và cutoff tương ứng.

### 4.2. Candidate universe tại cutoff

Với user u tại cutoff t:

1. Lấy catalog items có thể được đề xuất tại t.
2. Loại items user đã tương tác trước hoặc tại t nếu sản phẩm không cho phép đề xuất lại.
3. Giới hạn warm-start items theo ngưỡng lịch sử đã định.
4. Lấy positive items mà user tương tác trong test horizon và đã eligible tại t.
5. Chọn một tập negatives từ phần còn lại theo sampling rule cố định.
6. Gộp positives và negatives thành candidate set.

Candidate generation dùng future labels để biết positives nào cần có mặt trong evaluation set. Điều này chỉ phục vụ tạo ground-truth benchmark offline; model không được nhìn labels hoặc dùng chúng để tính score.

### 4.3. Full-catalog và sampled-candidate evaluation

**Full-catalog evaluation** xếp hạng toàn bộ eligible catalog. Đây là đánh giá gần hơn với retrieval/ranking thực tế nhưng tốn compute.

**Sampled-candidate evaluation** đưa toàn bộ test positives cùng một số negatives được sample vào candidate set. Cách này giảm compute nhưng kết quả phụ thuộc negative sampling distribution và số lượng negatives. Báo rõ số negatives, sampling rule, seed và candidate size.

Không so sánh metric sampled-candidate với metric full-catalog như cùng một thước đo.

### 4.4. Negative candidates không đồng nghĩa negative preference

Nếu không có impression/exposure logs, item không được click có thể đơn giản là chưa từng được hiển thị. Gọi chúng là sampled unobserved items hoặc sampled negatives theo protocol, không khẳng định user đã từ chối chúng.

Nếu có exposure logs, ưu tiên sample từ items đã được hiển thị nhưng không có positive action, đồng thời xác định attribution window.

### 4.5. Cùng candidates cho mọi model

Candidate manifest nên chứa:

- snapshot_id và cutoff.
- user_id.
- item_id.
- label (positive trong test horizon hay sampled unobserved).
- candidate sampling seed và policy.
- catalog snapshot/version.

Không để từng model tự sample negatives khi evaluation. Candidate IDs và labels phải giống hệt giữa MF và deep recommender.

## 5. Thiết kế hai mô hình

### 5.1. Matrix Factorization

MF học vector user \(p_u\) và item \(q_i\), score:

\[
s(u,i)=p_u^\top q_i+b_u+b_i.
\]

Mô hình học tương tác tuyến tính trong latent space. Nó có ít phép tính ở inference, dễ huấn luyện và là baseline mạnh cho collaborative filtering.

### 5.2. Deep recommender

Deep recommender cũng học user/item embeddings nhưng đưa các tương tác qua MLP:

\[
h_0=[p_u,q_i,p_u\odot q_i,|p_u-q_i|],
\]

\[
h_{l+1}=\phi(W_l h_l+c_l),
\qquad
s(u,i)=w^\top h_L+b.
\]

MLP có thể học tương tác phi tuyến. Đổi lại, model có nhiều parameters và compute hơn; nó vẫn không tự giải quyết cold-start nếu chỉ dùng ID embeddings.

### 5.3. Cùng objective

Để cô lập khác biệt kiến trúc, cả hai mô hình dùng cùng pairwise BPR objective:

\[
\mathcal L_{\mathrm{BPR}}
=-\frac{1}{|B|}\sum_{(u,i,j)\in B}
\log\sigma(s(u,i)-s(u,j)).
\]

Trong đó i là positive item, j là sampled unobserved item. Cả hai nhận cùng triplets theo seed và snapshot. Nếu dùng BCE hoặc sampled softmax thay vì BPR, cần dùng cùng objective cho hai model family trong comparison chính.

### 5.4. Kiểm soát capacity

Không nhất thiết hai mô hình phải có số parameters tuyệt đối bằng nhau, nhưng phải báo:

- Embedding dimension.
- Tổng số trainable parameters.
- MLP hidden sizes.
- Optimizer và learning rate.
- Regularization và negative sampling.
- Training time và inference throughput.

Có thể thêm parameter-matched experiment để xem gain đến từ kiến trúc hay chỉ từ capacity lớn hơn.

## 6. Chuẩn bị dữ liệu và temporal snapshots

### 6.1. Chọn event và chuẩn hóa

Trước khi split:

- Chọn event types được coi là positives.
- Chuẩn hóa IDs và timestamp.
- Loại event lỗi hoặc không hợp lệ theo rule cố định.
- Deduplicate theo protocol.
- Xác định item availability và retirement.
- Ghi rõ dữ liệu bị loại và lý do.

### 6.2. Không tạo ID mappings từ tương lai

Với mỗi cutoff, tạo user/item vocab từ thông tin có thể biết tại cutoff. Có thể dùng global ID mapping để lưu trữ tiện lợi nếu mapping chỉ là ánh xạ opaque và không làm lộ thông tin tương lai; tuy nhiên, model vocabulary và eligibility vẫn phải được xác định theo snapshot. Không để item chưa tồn tại tại cutoff có embedding được huấn luyện từ future events.

### 6.3. Code: lọc temporal windows

~~~python
import pandas as pd

def build_temporal_windows(
    interactions,
    cutoff,
    validation_end,
    test_end,
    labels_as_of,
):
    def as_utc(value):
        timestamp = pd.Timestamp(value)
        if timestamp.tzinfo is None:
            return timestamp.tz_localize("UTC")
        return timestamp.tz_convert("UTC")

    data = interactions.copy()
    data["event_time"] = pd.to_datetime(
        data["event_time"], utc=True
    )
    data["ingested_at"] = pd.to_datetime(
        data["ingested_at"], utc=True
    )

    cutoff = as_utc(cutoff)
    validation_end = as_utc(validation_end)
    test_end = as_utc(test_end)
    labels_as_of = as_utc(labels_as_of)
    if not cutoff < validation_end < test_end:
        raise ValueError("expected cutoff < validation_end < test_end")
    if labels_as_of < test_end:
        raise ValueError("labels_as_of must be on or after test_end")

    known_by_cutoff = data["ingested_at"] <= cutoff
    train_mask = (
        (data["event_time"] <= cutoff)
        & known_by_cutoff
    )
    validation_mask = (
        (data["event_time"] > cutoff)
        & (data["event_time"] <= validation_end)
        & (data["ingested_at"] <= labels_as_of)
    )
    test_mask = (
        (data["event_time"] > validation_end)
        & (data["event_time"] <= test_end)
        & (data["ingested_at"] <= labels_as_of)
    )

    return (
        data.loc[train_mask].copy(),
        data.loc[validation_mask].copy(),
        data.loc[test_mask].copy(),
    )
~~~

labels_as_of là thời điểm đóng băng dữ liệu đánh giá, thường sau test_end để nhãn có thời gian trưởng thành. Event xảy ra trong validation/test horizon nhưng được ingest sau cutoff vẫn có thể làm ground truth offline nếu đã có trước labels_as_of; nó không được phép đi vào train hoặc feature tại cutoff. Với validation, model được huấn luyện tại cutoff và không được cập nhật bằng validation events. Nếu hệ thống có watermark hoặc late-arrival correction, mô phỏng đúng policy đó.

### 6.4. Snapshot catalog

~~~python
def catalog_as_of(catalog, cutoff):
    data = catalog.copy()
    data["available_at"] = pd.to_datetime(
        data["available_at"], utc=True
    )
    data["retired_at"] = pd.to_datetime(
        data["retired_at"], utc=True
    )
    cutoff = pd.Timestamp(cutoff)
    if cutoff.tzinfo is None:
        cutoff = cutoff.tz_localize("UTC")
    else:
        cutoff = cutoff.tz_convert("UTC")

    available = data["available_at"] <= cutoff
    not_retired = (
        data["retired_at"].isna()
        | (data["retired_at"] > cutoff)
    )
    return data.loc[available & not_retired].copy()
~~~

Metadata dùng để lọc eligibility phải là snapshot có hiệu lực tại cutoff. Nếu category hoặc item attributes thay đổi theo thời gian, cần versioned metadata hoặc point-in-time join.

### 6.5. Xây warm-start ID mappings

~~~python
def build_warm_start_mappings(train_events, min_item_interactions=1):
    user_ids = sorted(train_events["user_id"].unique().tolist())
    item_counts = (
        train_events[["user_id", "item_id"]]
        .drop_duplicates()
        .groupby("item_id")["user_id"]
        .nunique()
    )
    warm_item_ids = sorted(
        item_counts[
            item_counts >= min_item_interactions
        ].index.tolist()
    )

    user_to_idx = {
        user_id: index
        for index, user_id in enumerate(user_ids)
    }
    item_to_idx = {
        item_id: index
        for index, item_id in enumerate(warm_item_ids)
    }
    return user_to_idx, item_to_idx, set(warm_item_ids)
~~~

Chuẩn hóa user_id/item_id về một kiểu dữ liệu nhất quán trước khi tạo mappings. Catalog snapshot dùng cho warm-start comparison phải được giao với warm_item_ids này; item không có training interactions được đánh giá trong cold-start track riêng.

## 7. Tạo candidate sets dùng chung

### 7.1. Quy tắc candidate set

Với mỗi user:

- History: items đã có positive interactions trong train window.
- Available: items trong catalog snapshot tại cutoff.
- Eligible: available trừ history, theo chính sách repeat recommendation.
- Positives: test items thuộc eligible.
- Negatives: sample từ eligible nhưng không thuộc positives.

Nếu không có positive eligible hoặc không có negative candidates, ghi nhận user bị loại theo lý do. Không âm thầm bỏ users và không thay đổi tập đánh giá giữa hai model.

### 7.2. Code: candidate manifest

~~~python
import numpy as np
import pandas as pd

def build_candidate_manifest(
    users,
    train_events,
    test_events,
    catalog_snapshot,
    warm_item_ids,
    negatives_per_user=100,
    min_candidates=10,
    seed=17,
):
    if negatives_per_user < 1:
        raise ValueError("negatives_per_user must be positive")
    if min_candidates < 1:
        raise ValueError("min_candidates must be positive")
    rng = np.random.default_rng(seed)
    available_items = (
        set(catalog_snapshot["item_id"])
        & set(warm_item_ids)
    )
    catalog_ids = np.array(sorted(available_items))
    rows = []
    excluded = []

    train_history = (
        train_events.groupby("user_id")["item_id"]
        .apply(set)
        .to_dict()
    )
    test_positives = (
        test_events.groupby("user_id")["item_id"]
        .apply(set)
        .to_dict()
    )

    for user_id in users:
        if user_id not in train_history:
            excluded.append((user_id, "no_training_history"))
            continue
        seen = train_history.get(user_id, set())
        positives = (
            test_positives.get(user_id, set())
            & available_items
        ) - seen
        eligible = set(catalog_ids) - seen
        negative_pool = np.array(
            sorted(eligible - positives)
        )

        if not positives:
            excluded.append((user_id, "no_eligible_test_positive"))
            continue
        if negative_pool.size == 0:
            excluded.append((user_id, "no_negative_candidate"))
            continue

        sample_size = min(
            negatives_per_user,
            negative_pool.size,
        )
        if len(positives) + sample_size < min_candidates:
            excluded.append((user_id, "candidate_pool_too_small"))
            continue
        negatives = rng.choice(
            negative_pool,
            size=sample_size,
            replace=False,
        )

        for item_id in sorted(positives):
            rows.append({
                "user_id": user_id,
                "item_id": item_id,
                "label": 1,
            })
        for item_id in negatives.tolist():
            rows.append({
                "user_id": user_id,
                "item_id": item_id,
                "label": 0,
            })

    manifest = pd.DataFrame(
        rows,
        columns=["user_id", "item_id", "label"],
    )
    exclusions = pd.DataFrame(
        excluded,
        columns=["user_id", "reason"],
    )
    return manifest, exclusions
~~~

Hàm này giả định user/item IDs đã được chuẩn hóa về cùng kiểu dữ liệu và test_events đã được lọc đúng test horizon. Nếu test_events chứa nhiều event lặp cho cùng user-item, nên deduplicate trước khi tạo manifest. Nếu dùng exposure logs, thay negative_pool bằng tập eligible exposed-but-not-positive items. Đặt min_candidates ít nhất bằng K lớn nhất sẽ dùng trong ranking metrics; users có candidate pool nhỏ hơn ngưỡng sẽ được ghi vào exclusions.

### 7.3. Cố định manifest

Tạo manifest một lần cho mỗi cutoff, lưu ra file có version/checksum và dùng lại cho:

- MF ở mọi training seed.
- Deep recommender ở mọi training seed.
- Mọi evaluation reruns của cùng snapshot.

Không resample negatives giữa hai mô hình. Nếu muốn đánh giá sensitivity với negative sampling, tạo nhiều manifest seeds và so sánh chúng như các evaluation conditions riêng.

### 7.4. Candidate set và test labels

Candidate manifest có label được xây dựng offline từ test horizon. Khi chấm điểm model, chỉ đưa user_id và item_id vào model; label chỉ được dùng sau scoring để tính metrics. Không dùng labels để tune model hoặc chọn checkpoint.

## 8. Tạo training triplets

### 8.1. Pairwise training examples

Mỗi triplet gồm:

- user u.
- positive item i đã tương tác trước cutoff.
- negative item j không có positive interaction theo training sampling policy tại thời điểm tương ứng.

Negative sampling phải chỉ dùng item catalog có thể biết ở training cutoff. Trong code của dự án, sampler tạo triplets ở cấp snapshot và loại mọi positive items của user trong toàn bộ train window. Không lấy item phát hành sau cutoff làm negative.

### 8.2. Cùng triplets cho hai mô hình

Để so sánh kiến trúc, lưu triplets theo snapshot và seed rồi dùng đúng file cho MF và deep model. Nếu mỗi model tự lấy negative samples, variance do sampler có thể bị nhầm là hiệu ứng kiến trúc.

### 8.3. Code: tạo BPR triplets

~~~python
import numpy as np
import pandas as pd

def build_bpr_triplets(
    train_events,
    user_to_idx,
    item_to_idx,
    warm_item_ids,
    negatives_per_positive=1,
    seed=29,
):
    if negatives_per_positive < 1:
        raise ValueError("negatives_per_positive must be positive")
    rng = np.random.default_rng(seed)
    history = (
        train_events.groupby("user_id")["item_id"]
        .apply(set)
        .to_dict()
    )
    catalog = np.array(
        sorted(set(warm_item_ids) & set(item_to_idx))
    )
    triplets = []
    skipped = 0

    positives = train_events[
        ["user_id", "item_id"]
    ].drop_duplicates()

    for row in positives.itertuples(index=False):
        user_id = row.user_id
        positive_item = row.item_id
        if user_id not in user_to_idx:
            continue
        if positive_item not in item_to_idx:
            continue

        seen = history.get(user_id, set())
        negative_pool = np.array(
            [item for item in catalog if item not in seen]
        )
        if negative_pool.size == 0:
            skipped += 1
            continue

        sample_size = min(
            negatives_per_positive,
            negative_pool.size,
        )
        sampled = rng.choice(
            negative_pool,
            size=sample_size,
            replace=False,
        )
        for negative_item in sampled.tolist():
            triplets.append((
                user_to_idx[user_id],
                item_to_idx[positive_item],
                item_to_idx[negative_item],
            ))

    result = pd.DataFrame(
        triplets,
        columns=["user_idx", "positive_idx", "negative_idx"],
    )
    if result.empty:
        raise ValueError("no valid BPR triplets were generated")
    return result, skipped
~~~

Hàm dùng catalog warm-start đã biết tại cutoff và loại mọi item user đã tương tác trong train window khỏi negative pool. Đây là quy ước sampled-unobserved cho training, không khẳng định user đã nhìn thấy hoặc không thích item đó. Lưu kết quả triplets một lần rồi tái sử dụng cho cả hai mô hình.

### 8.4. Tạo DataLoader từ triplets cố định

~~~python
import torch
from torch.utils.data import DataLoader, TensorDataset

def make_triplet_loader(triplets, batch_size=1024, seed=41):
    if triplets.empty:
        raise ValueError("triplet table is empty")

    dataset = TensorDataset(
        torch.as_tensor(
            triplets["user_idx"].to_numpy(),
            dtype=torch.long,
        ),
        torch.as_tensor(
            triplets["positive_idx"].to_numpy(),
            dtype=torch.long,
        ),
        torch.as_tensor(
            triplets["negative_idx"].to_numpy(),
            dtype=torch.long,
        ),
    )
    generator = torch.Generator()
    generator.manual_seed(seed)
    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=True,
        generator=generator,
        drop_last=False,
    )
~~~

Tạo hai loader độc lập bằng cùng triplet table, batch size và seed: một loader cho MF, một loader cho deep model. Không tái sử dụng cùng một DataLoader object tuần tự cho cả hai vì generator state sẽ tiếp tục tiến và thứ tự shuffle ở lượt sau khác đi. Nếu model có batch-dependent layers, cùng batch order cũng giúp giảm một nguồn biến thiên.

### 8.5. Sampling distribution

Có thể sample uniform, popularity-based hoặc exposure-based. Mỗi cách tạo bài toán học khác nhau:

- Uniform sampling có thể tạo nhiều negatives rất dễ.
- Popularity sampling tạo negatives phổ biến hơn.
- Exposure-based sampling gần hơn với lựa chọn người dùng đã thực sự nhìn thấy.

Ghi distribution, replacement policy, số negatives trên positive và seed. Dùng cùng protocol cho cả hai model.

## 9. Matrix Factorization baseline

### 9.1. PyTorch model

~~~python
import torch
from torch import nn

class MatrixFactorization(nn.Module):
    def __init__(self, num_users, num_items, embedding_dim=64):
        super().__init__()
        self.user_embedding = nn.Embedding(
            num_users, embedding_dim
        )
        self.item_embedding = nn.Embedding(
            num_items, embedding_dim
        )
        self.user_bias = nn.Embedding(num_users, 1)
        self.item_bias = nn.Embedding(num_items, 1)
        self.global_bias = nn.Parameter(torch.zeros(()))

        nn.init.normal_(self.user_embedding.weight, std=0.02)
        nn.init.normal_(self.item_embedding.weight, std=0.02)
        nn.init.zeros_(self.user_bias.weight)
        nn.init.zeros_(self.item_bias.weight)

    def score(self, users, items):
        user_vec = self.user_embedding(users)
        item_vec = self.item_embedding(items)
        interaction = (user_vec * item_vec).sum(dim=-1)
        return (
            interaction
            + self.user_bias(users).squeeze(-1)
            + self.item_bias(items).squeeze(-1)
            + self.global_bias
        )
~~~

### 9.2. Đặc điểm

MF là baseline collaborative filtering quan trọng:

- Ít phép tính cho mỗi user-item pair.
- Dễ lưu embeddings và phục vụ candidate scoring.
- Có thể hoạt động tốt khi interactions đủ dày.
- Không mô hình hóa trực tiếp tương tác phi tuyến giữa user/item features.
- ID-only MF không giải quyết cold-start users/items.

### 9.3. Regularization

Có thể dùng L2 regularization trên embeddings hoặc optimizer weight decay. Ghi chính xác cách áp dụng và dùng cùng tuning budget cho model kia. Nếu chỉ regularize embeddings mà không regularize biases, nêu rõ.

## 10. Deep recommender

### 10.1. PyTorch model

~~~python
import torch
from torch import nn

class DeepRecommender(nn.Module):
    def __init__(
        self,
        num_users,
        num_items,
        embedding_dim=64,
        hidden_dims=(128, 64),
        dropout=0.1,
    ):
        super().__init__()
        self.user_embedding = nn.Embedding(
            num_users, embedding_dim
        )
        self.item_embedding = nn.Embedding(
            num_items, embedding_dim
        )

        layers = []
        input_dim = embedding_dim * 4
        for hidden_dim in hidden_dims:
            layers.extend([
                nn.Linear(input_dim, hidden_dim),
                nn.ReLU(),
                nn.Dropout(dropout),
            ])
            input_dim = hidden_dim
        layers.append(nn.Linear(input_dim, 1))
        self.mlp = nn.Sequential(*layers)

        nn.init.normal_(self.user_embedding.weight, std=0.02)
        nn.init.normal_(self.item_embedding.weight, std=0.02)

    def score(self, users, items):
        user_vec = self.user_embedding(users)
        item_vec = self.item_embedding(items)
        features = torch.cat(
            [
                user_vec,
                item_vec,
                user_vec * item_vec,
                torch.abs(user_vec - item_vec),
            ],
            dim=-1,
        )
        return self.mlp(features).squeeze(-1)
~~~

### 10.2. Đặc điểm

Deep recommender có thể học tương tác phi tuyến nhưng:

- Có nhiều parameters và chi phí compute cao hơn.
- Dễ overfit nếu interactions ít.
- Nhạy với embedding dimension, hidden sizes, dropout và optimizer.
- Vẫn cần user/item IDs xuất hiện trong training.
- Không tự động tốt hơn MF trên mọi temporal snapshots.

### 10.3. Kiểm soát công bằng

Dùng cùng ID mappings, positive events, triplets, evaluation candidates và metric code. Tuning MF và deep model với số trials/budget được định trước. Báo parameter count và thời gian training để người đọc hiểu chi phí đổi lấy chất lượng.

## 11. Pairwise BPR loss và training loop

### 11.1. BPR objective

Với positive score \(s^+=s(u,i)\) và negative score \(s^-=s(u,j)\):

\[
\mathcal L=-\log\sigma(s^+-s^-).
\]

Mục tiêu làm positive item được xếp cao hơn negative item cho cùng user.

### 11.2. Loss function

~~~python
import torch.nn.functional as F

def bpr_loss(model, users, positive_items, negative_items):
    positive_scores = model.score(users, positive_items)
    negative_scores = model.score(users, negative_items)
    return -F.logsigmoid(
        positive_scores - negative_scores
    ).mean()
~~~

### 11.3. Training loop

~~~python
def train_one_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_examples = 0

    for users, positive_items, negative_items in loader:
        users = users.to(device)
        positive_items = positive_items.to(device)
        negative_items = negative_items.to(device)

        optimizer.zero_grad(set_to_none=True)
        loss = bpr_loss(
            model,
            users,
            positive_items,
            negative_items,
        )
        loss.backward()
        optimizer.step()

        batch_size = users.size(0)
        total_loss += loss.detach().item() * batch_size
        total_examples += batch_size

    return total_loss / max(total_examples, 1)
~~~

Loader phải được tạo từ triplets cố định theo snapshot và seed. Cả hai model phải nhận cùng triplet sequence hoặc cùng multiset và số updates; nếu loader shuffle, dùng generator/seed được quản lý.

### 11.4. Validation và checkpoint selection

Tạo một validation candidate manifest riêng từ validation horizon và dùng nó cho cả hai model. Chọn checkpoint bằng metric đã định trước, ví dụ NDCG@10 hoặc Recall@10. Chỉ sau khi cấu hình được cố định mới score test manifest; không dùng test metrics để early-stop hoặc tune. Model phải được chuyển sang device trước khi tạo optimizer.

## 12. Candidate scoring và ranking metrics

### 12.1. Scoring

Với candidate manifest cố định, tạo integer mappings cho users/items rồi gọi model.score trên mọi user-item pair. Giữ lại raw scores cùng model version để có thể kiểm tra thứ tự ranking.

~~~python
import torch

@torch.no_grad()
def score_candidates(
    model,
    candidates,
    user_to_idx,
    item_to_idx,
    device,
    batch_size=8192,
):
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    model.eval()
    frame = candidates.copy()
    frame["user_idx"] = frame["user_id"].map(user_to_idx)
    frame["item_idx"] = frame["item_id"].map(item_to_idx)

    if frame[["user_idx", "item_idx"]].isna().any().any():
        raise ValueError("candidate contains unknown user/item ID")

    scores = []
    for start in range(0, len(frame), batch_size):
        batch = frame.iloc[start:start + batch_size]
        users = torch.tensor(
            batch["user_idx"].to_numpy(),
            dtype=torch.long,
            device=device,
        )
        items = torch.tensor(
            batch["item_idx"].to_numpy(),
            dtype=torch.long,
            device=device,
        )
        batch_scores = model.score(users, items)
        scores.extend(batch_scores.detach().cpu().tolist())
    frame["score"] = scores
    return frame
~~~

Mapping phải được xây dựng theo warm-start vocabulary của cutoff. Nếu candidate manifest có unknown IDs, không bỏ chúng riêng cho một model; ghi nhận lỗi và sửa vocabulary/candidate protocol hoặc chuyển chúng sang cold-start evaluation.

### 12.2. Precision@K

\[
Precision@K(u)=\frac{\#\text{relevant items trong top K}}{K}.
\]

Nếu candidate count nhỏ hơn K, cần quy định denominator là K hay số candidates thực tế; trong dự án nên giữ candidate count đủ lớn và báo protocol.

### 12.3. Recall@K

\[
Recall@K(u)=
\frac{\#\text{test positives trong top K}}
{\#\text{test positives trong candidate set}}.
\]

Recall đo phần positives được tìm thấy trong top K. Nếu candidate generation loại bỏ positive items không eligible tại cutoff, denominator chỉ tính positives đủ điều kiện theo protocol.

### 12.4. NDCG@K

DCG dùng vị trí ranking để giảm trọng số item ở vị trí thấp:

\[
DCG@K(u)=\sum_{r=1}^{K}
\frac{rel_r}{\log_2(r+1)}.
\]

\[
NDCG@K(u)=\frac{DCG@K(u)}{IDCG@K(u)}.
\]

Với binary relevance, rel là 0 hoặc 1. NDCG phân biệt việc đưa positive lên đầu danh sách với việc chỉ có mặt ở top K.

### 12.5. MRR

MRR là trung bình nghịch đảo thứ hạng của positive đầu tiên:

\[
MRR=\frac{1}{|U|}\sum_{u\in U}\frac{1}{rank_u^{first+}}.
\]

MRR hữu ích khi vị trí của positive đầu tiên quan trọng.

### 12.6. Macro và micro averaging

Macro average tính metric từng user rồi lấy trung bình, mỗi user có trọng số như nhau. Micro/pooled metrics có thể bị chi phối bởi users hoạt động nhiều. Báo rõ cách aggregate và nên có macro ranking metrics làm kết quả chính nếu mục tiêu là trải nghiệm trung bình theo user.

## 13. Code tính Recall@K và NDCG@K

~~~python
import numpy as np
import pandas as pd

def ranking_metrics_one_user(group, k=10):
    if len(group) < k:
        raise ValueError("each user must have at least k candidates")
    if group["item_id"].duplicated().any():
        raise ValueError("duplicate user-item candidate rows")
    ranked = group.sort_values(
        ["score", "item_id"],
        ascending=[False, True],
    )
    labels = ranked["label"].to_numpy(dtype=int)
    top_labels = labels[:k]
    positive_count = int(labels.sum())

    if positive_count == 0:
        return None

    hits = int(top_labels.sum())
    precision = hits / k
    recall = hits / positive_count

    discounts = 1.0 / np.log2(
        np.arange(2, len(top_labels) + 2)
    )
    dcg = float((top_labels * discounts).sum())
    ideal_count = min(positive_count, k)
    ideal_discounts = 1.0 / np.log2(
        np.arange(2, ideal_count + 2)
    )
    idcg = float(ideal_discounts.sum())
    ndcg = dcg / idcg if idcg > 0 else 0.0

    positive_ranks = np.flatnonzero(labels == 1)
    mrr = 1.0 / (int(positive_ranks[0]) + 1)

    return {
        f"precision@{k}": precision,
        f"recall@{k}": recall,
        f"ndcg@{k}": ndcg,
        "mrr": mrr,
    }


def evaluate_ranking(scored_candidates, k=10):
    user_results = []
    for user_id, group in scored_candidates.groupby("user_id"):
        result = ranking_metrics_one_user(group, k=k)
        if result is not None:
            result["user_id"] = user_id
            user_results.append(result)

    if not user_results:
        raise ValueError("no eligible users to evaluate")
    per_user = pd.DataFrame(user_results)
    metric_columns = [
        f"precision@{k}",
        f"recall@{k}",
        f"ndcg@{k}",
        "mrr",
    ]
    return per_user, per_user[metric_columns].mean().to_dict()
~~~

Đoạn code giả định mỗi user có ít nhất một positive trong candidate set và candidate rows không bị trùng user-item. Tie được phá bằng item_id để kết quả deterministic. Nếu muốn tie handling khác, định nghĩa trước và dùng cùng implementation cho mọi model.

## 14. Candidate parity và kiểm tra tính công bằng

### 14.1. Kiểm tra candidate IDs

Trước khi tính metrics:

- So sánh số users giữa hai model.
- So sánh candidate count theo user.
- Xác nhận tập (user_id, item_id) giống hệt.
- Xác nhận labels giống hệt.
- Xác nhận cutoff, catalog snapshot và sampling seed giống hệt.

### 14.2. Code parity check

~~~python
def assert_same_candidate_manifest(left, right):
    columns = ["user_id", "item_id", "label"]
    left_keys = left[columns].sort_values(
        columns
    ).reset_index(drop=True)
    right_keys = right[columns].sort_values(
        columns
    ).reset_index(drop=True)

    if not left_keys.equals(right_keys):
        raise AssertionError(
            "models were evaluated on different candidate manifests"
        )
~~~

Candidate manifest nên được tạo bên ngoài model-specific code. Không để score function tự lọc items dựa trên model output hoặc availability mà model tự suy ra.

### 14.3. So sánh số lượng positives

Báo:

- Số users đủ điều kiện.
- Số users bị loại và lý do.
- Tổng positives.
- Candidate count trung bình/median.
- Tỷ lệ candidates là positives.
- Catalog coverage của candidate pool.

Nếu số users hoặc positives thay đổi giữa cutoffs, đó có thể là thay đổi thật của population; phải báo để diễn giải đúng.

## 15. Đánh giá qua nhiều temporal cutoffs

### 15.1. Bảng kết quả theo snapshot

Tạo một hàng cho mỗi model × cutoff × seed:

| snapshot | cutoff | model | seed | Recall@10 | NDCG@10 | MRR | train time | score time |
|---|---|---|---:|---:|---:|---:|---:|---:|
| S0 | t0 | MF | 11 | ... | ... | ... | ... | ... |
| S0 | t0 | Deep | 11 | ... | ... | ... | ... | ... |
| S1 | t1 | MF | 11 | ... | ... | ... | ... | ... |
| S1 | t1 | Deep | 11 | ... | ... | ... | ... | ... |

Không điền số liệu minh họa thành kết quả thực nghiệm. Chỉ điền sau khi chạy pipeline trên dataset đã chọn.

### 15.2. Vì sao cần nhiều cutoffs?

Một mô hình có thể thắng ở giai đoạn đầu khi dữ liệu thưa nhưng thua khi lịch sử phong phú, hoặc ngược lại. Nhiều snapshots cho phép kiểm tra:

- Sự thay đổi user/item population.
- Catalog growth và item churn.
- Popularity drift.
- Seasonal patterns.
- Model degradation theo thời gian.

### 15.3. Retraining protocol

Ở mỗi cutoff, train lại cả hai model từ đầu hoặc dùng cùng warm-start policy. Không dùng warm-start cho một model nhưng train-from-scratch cho model kia trong comparison chính. Nếu muốn mô phỏng production incremental training, tạo protocol riêng và áp dụng cho cả hai.

### 15.4. Training horizon

Khi cutoff tăng, train data thường lớn hơn. Ghi số interactions, users, items và density ở mỗi snapshot. Nếu mục tiêu là đo temporal robustness, không nhất thiết phải ép train data size bằng nhau; thay vào đó cần mô tả rằng dữ liệu lịch sử tăng theo thời gian.

### 15.5. Candidate sets thay đổi theo thời gian

Candidate set S0 không cần giống S1 vì catalog và user history thay đổi. Điều bắt buộc là **trong cùng snapshot**, MF và deep recommender phải dùng đúng candidate set giống nhau. Khi so sánh giữa snapshots, báo candidate size và catalog snapshot để giải thích sự khác biệt.

Trong protocol chính, model và candidate set được cố định tại cutoff trong toàn bộ evaluation horizon; validation/test events chỉ cung cấp ground truth. Nếu sản phẩm cập nhật user history hoặc candidate pool sau từng event, cần một replay evaluation riêng mô phỏng các lần cập nhật đó và áp dụng cùng logic cho cả hai mô hình.

## 16. Temporal leakage và các lỗi cần tránh

### 16.1. Future interaction leakage

Không dùng interactions sau cutoff để:

- Tạo user/item embeddings.
- Tính item popularity features.
- Chọn negative samples trong train.
- Fit scalers hoặc encoders.
- Chọn model checkpoint.
- Tune hyperparameters.

### 16.2. Catalog leakage

Không đề xuất item chưa available tại cutoff trong candidate set của snapshot. Không dùng metadata version được tạo sau cutoff nếu nó chứa thông tin tương lai.

### 16.3. Target leakage từ negative sampling

Nếu một item trở thành positive trong test horizon, nó phải được giữ trong positives của candidate set, không bị sample nhầm thành negative. Training negative sampler không được nhìn vào test labels để điều chỉnh gradient.

### 16.4. User/item vocabulary leakage

ID mappings toàn cục có thể được dùng như storage encoding nếu không đưa thông tin tương lai vào model. Nhưng model embeddings, candidate eligibility và warm-start definition phải dựa trên dữ liệu đã biết tại cutoff. Không train embedding của item bằng future interactions rồi giả vờ item đã xuất hiện trong quá khứ.

### 16.5. Popularity leakage

Popularity counts, item priors và recency features phải tính point-in-time từ train events. Không tính popularity bằng toàn bộ dataset.

### 16.6. Validation/test contamination

Hyperparameters và early stopping dùng validation. Test horizon chỉ dùng cho báo cáo cuối. Nếu chạy nhiều lần và thay model dựa trên test results, cần một test period mới hoặc nested temporal evaluation.

## 17. Cold-start và coverage

### 17.1. Warm-start main experiment

Để so sánh ID-based MF và ID-based deep recommender công bằng, candidate items chính phải có embedding được học ở training cutoff. Users cũng cần history để có user embeddings.

### 17.2. Cold-start users

User mới không có user embedding đã học. Có thể:

- Dùng fallback popularity/recent trends.
- Dùng onboarding preferences.
- Dùng content/context features.
- Dùng hybrid user encoder.

Đánh giá cold-start như một cohort riêng.

### 17.3. Cold-start items

Item mới chưa có collaborative interactions. MF ID-only không thể suy ra item embedding có ý nghĩa. Deep model chỉ giải quyết được nếu có content encoder/features và được train với cùng thông tin cho comparison.

### 17.4. Coverage

Catalog coverage@K:

\[
Coverage@K=
\frac{\#\text{unique items xuất hiện trong mọi top-K}}
{\#\text{eligible catalog items}}.
\]

Coverage thấp có thể cho thấy mô hình tập trung vào ít items phổ biến. Coverage cao không tự động đồng nghĩa recommendation tốt hơn; cần xem relevance và diversity.

### 17.5. Popularity bias và long-tail

Báo ranking metrics theo item popularity buckets, user activity buckets và item age. Một model có thể tăng NDCG tổng bằng cách đẩy popular items lên cao nhưng làm long-tail discovery giảm.

## 18. Đánh giá độ ổn định và độ bất định

### 18.1. Matched seeds

Dùng cùng danh sách seeds cho MF và deep model ở mỗi cutoff. Ghi seed initialization, data loader shuffle và negative sampling. Candidate manifest giữ cố định trong comparison.

### 18.2. Paired differences

Với mỗi user, cutoff và seed, tính:

\[
d_u=NDCG@K_{\mathrm{Deep}}(u)
-NDCG@K_{\mathrm{MF}}(u).
\]

Tính mean paired difference và confidence interval. Vì user metrics có thể phụ thuộc và một user có thể xuất hiện ở nhiều snapshots, bootstrap theo user hoặc cluster phù hợp; không coi mọi user-snapshot rows là độc lập nếu chúng có lặp.

### 18.3. Model seed variability

Báo mean và standard deviation qua training seeds. Có thể phân tích hierarchical variability: variation giữa seeds và variation giữa users. Không chỉ báo standard error trên hàng triệu candidate pairs vì đơn vị training experiment là model run.

### 18.4. Nhiều metrics và cutoffs

Nếu so sánh nhiều K, nhiều cutoffs và nhiều subgroups, xác định metric chính trước. Các phân tích còn lại là secondary/exploratory hoặc áp dụng multiple-comparison correction.

## 19. Đo hiệu năng hệ thống

### 19.1. Training cost

Ghi:

- Training wall-clock.
- Epochs/optimizer steps.
- Peak GPU/CPU memory.
- Số parameters và checkpoint size.
- Samples/triplets per second.
- Tuning trials và total accelerator hours.

### 19.2. Inference cost

Đo:

- Time để score một candidate.
- Throughput theo batch size.
- p50/p95 latency.
- Memory footprint.
- Chi phí lưu embeddings và model weights.

MF có thể score bằng dot product và tối ưu vectorized retrieval; deep model cần MLP forward cho mỗi pair trừ khi có kiến trúc có thể tách encoder hoặc precompute. Benchmark phải dùng cùng serving assumptions và candidate count.

### 19.3. Retrieval và ranking

Trong production, hệ gợi ý thường có retrieval stage tạo hàng trăm/hàng nghìn candidates rồi ranking stage sắp xếp chúng. Dự án này tập trung vào ranking trên fixed candidates. Không kết luận về toàn bộ recommender pipeline nếu chưa đánh giá retrieval recall.

### 19.4. Trade-off

Một deep model có NDCG tăng nhỏ nhưng latency tăng nhiều có thể không phù hợp với yêu cầu production. Quyết định cần cân bằng relevance, freshness, coverage, latency, throughput và cost.

## 20. Kế hoạch thực hiện dự án

### Giai đoạn 1 — Data audit

1. Kiểm tra schema interactions và catalog.
2. Xác định event definition.
3. Chuẩn hóa timestamp/timezone.
4. Xác định ingestion delay và catalog availability.
5. Kiểm tra duplicate, missing IDs và data quality.
6. Chọn temporal cutoffs và horizons.

### Giai đoạn 2 — Temporal dataset

1. Tạo train/validation/test windows cho mỗi cutoff.
2. Tạo catalog snapshot tại cutoff.
3. Xây warm-start user/item vocab.
4. Tạo training triplets với fixed negative sampling.
5. Tạo candidate manifest từ test horizon.
6. Lưu checksum/version cho mọi manifest.

### Giai đoạn 3 — Model training

1. Train MF với BPR.
2. Train deep recommender với cùng triplets/objective.
3. Tune trên validation bằng budget công bằng.
4. Chọn checkpoint theo primary metric.
5. Lặp nhiều seeds.

### Giai đoạn 4 — Evaluation

1. Score đúng candidate manifest.
2. Kiểm tra candidate parity.
3. Tính Recall@K, NDCG@K, MRR và coverage.
4. Báo kết quả theo cutoff, user activity và item popularity.
5. Tính paired differences và confidence intervals.
6. Đo training/inference cost.

### Giai đoạn 5 — Báo cáo

1. Mô tả data protocol và temporal windows.
2. Mô tả model/config/negative sampling.
3. Báo metrics và uncertainty.
4. Giải thích temporal trends và subgroup differences.
5. Nêu limitations, cold-start scope và production implications.

## 21. Cấu trúc kết quả và báo cáo

### 21.1. Experiment manifest

Mỗi run nên lưu:

- experiment_id.
- snapshot_id, cutoff và horizon.
- model_type, model_config và seed.
- train data checksum và candidate manifest checksum.
- negative sampling policy/seed.
- optimizer, learning rate, batch size và training steps.
- checkpoint selection metric.
- framework/library versions và hardware.

### 21.2. Metrics table

| Snapshot | Model | Seed | Users | Candidates/user | Recall@10 | NDCG@10 | MRR | Coverage@10 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| S0 | MF | 11 | ... | ... | ... | ... | ... | ... |
| S0 | Deep | 11 | ... | ... | ... | ... | ... | ... |
| S1 | MF | 11 | ... | ... | ... | ... | ... | ... |
| S1 | Deep | 11 | ... | ... | ... | ... | ... | ... |

### 21.3. Paired comparison table

| Snapshot | Metric | Deep − MF | 95% CI | Practical threshold | Kết luận |
|---|---|---:|---|---:|---|
| S0 | NDCG@10 | ... | ... | ... | ... |
| S1 | NDCG@10 | ... | ... | ... | ... |
| S2 | NDCG@10 | ... | ... | ... | ... |

### 21.4. Cách viết kết luận

Một kết luận tốt cần nêu:

- Model nào tốt hơn ở metric chính.
- Chênh lệch tuyệt đối và tương đối.
- Khoảng tin cậy/độ ổn định qua seeds.
- Cutoffs hoặc cohorts mà kết quả thay đổi.
- Chi phí compute/latency tăng thêm.
- Các giới hạn của sampled candidates và implicit negatives.

Không viết “deep learning tốt hơn MF” chỉ từ một cutoff hoặc một seed.

## 22. Lỗi thường gặp và cách khắc phục

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng random split thay temporal split | Future behavior lọt vào train | Dùng cutoff/horizon theo thời gian |
| Model dùng cutoffs khác nhau | Không cùng thông tin lịch sử | Cố định snapshot protocol |
| Candidate sets khác nhau | Ranking metrics không so sánh được | Lưu và tái sử dụng candidate manifest |
| Negative sampler khác nhau | Confound do sampling | Dùng chung training triplets |
| Candidate item chưa available | Catalog leakage | Dùng catalog snapshot as-of cutoff |
| Item future positive bị gán negative | Label conflict | Trừ test positives khỏi negative pool |
| Popularity tính trên toàn dataset | Future leakage | Tính point-in-time từ train events |
| Unknown IDs bị bỏ riêng theo model | Evaluation population khác nhau | Warm-start scope hoặc cold-start track riêng |
| Tune bằng test metrics | Test contamination | Chỉ tune bằng validation |
| Chỉ báo Recall@10 | Bỏ qua vị trí ranking và coverage | Báo NDCG/MRR/coverage |
| Dùng unobserved item như explicit dislike | Sai diễn giải labels | Gọi sampled unobserved/negative theo protocol |
| Chỉ có một seed | Không biết training variance | Lặp matched seeds |
| Không báo candidate sampling | Không tái lập evaluation | Lưu seed, distribution và candidate checksum |
| So latency ở batch sizes khác nhau | So sánh sai | Cùng hardware, batch và serving path |

## 23. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Temporal split

Cutoff là ngày 30/06, validation kết thúc 14/07 và test kết thúc 28/07. Một interaction xảy ra ngày 20/06 nhưng chỉ được ingest ngày 02/07. Interaction đó có được đưa vào train tại cutoff 30/06 không? Giải thích.

### Bài 2 — Candidate eligibility

Tại cutoff 01/05, item A available từ 01/04, item B available từ 10/05. User đã tương tác item A ngày 20/04. Theo repeat-exclusion policy, item nào có thể vào candidate set?

### Bài 3 — Negative sampling

Một user có 3 positives trong test horizon và candidate catalog còn 1.000 eligible non-positive items. Nếu sample 100 negatives không replacement, candidate set có bao nhiêu items?

### Bài 4 — Candidate parity

MF được đánh giá trên 101 candidates/user, deep recommender trên 501 candidates/user. Vì sao không thể so sánh trực tiếp Recall@10? Cần làm gì?

### Bài 5 — BPR

Positive score là 2,0 và negative score là 0,5. Tính score margin. BPR loss của cặp này là \(-\log\sigma(1,5)\), xấp xỉ bao nhiêu?

### Bài 6 — Ranking metric

Một user có 2 positives trong candidate set. Top-5 ranking chứa 1 positive. Tính Recall@5. Nếu positive nằm ở rank 1, NDCG@5 có lớn hơn trường hợp positive ở rank 5 không?

### Bài 7 — Cold-start

Một item được phát hành sau cutoff nhưng xuất hiện trong test horizon. Có nên đưa item đó vào candidate set của warm-start snapshot không? Nêu cách đánh giá item này.

### Bài 8 — Temporal drift

MF thắng ở S0 nhưng deep recommender thắng ở S2. Nêu ít nhất ba yếu tố cần kiểm tra trước khi kết luận deep model thích nghi với temporal drift tốt hơn.

### Bài 9 — Kết luận thực nghiệm

Deep recommender tăng NDCG@10 thêm 0,01 nhưng inference latency tăng gấp 3. Nêu những thông tin cần có trước khi khuyến nghị triển khai.

### Lời giải tự đối chiếu

**Bài 1.** Không. Tại cutoff 30/06, hệ thống chưa ingest interaction đó nên không thể biết sự kiện. Train phải lọc cả event_time và ingested_at theo thông tin đã có tại cutoff.

**Bài 2.** Item B chưa available nên không eligible. Item A đã được user tương tác và repeat-exclusion bật nên cũng bị loại. User không có item nào trong hai item này làm candidate.

**Bài 3.** Candidate set có 3 positives + 100 negatives = 103 items.

**Bài 4.** Candidate difficulty và số lượng khác nhau làm ranking metrics phụ thuộc vào tập xếp hạng. Tạo một candidate manifest duy nhất và score cả hai model trên cùng user-item pairs.

**Bài 5.** Margin \(=2,0-0,5=1,5\). \(\sigma(1,5)\approx0,8176\), nên loss \(-\ln(0,8176)\approx0,2014\).

**Bài 6.** Recall@5 \(=1/2=0,5\). Positive ở rank 1 tạo DCG lớn hơn positive ở rank 5 nên NDCG@5 cao hơn nếu IDCG giống nhau.

**Bài 7.** Không. Item chưa available tại cutoff nên không thể được đề xuất trong warm-start snapshot. Đánh giá riêng bằng cold-start protocol có content features hoặc bằng snapshot sau khi item đã available.

**Bài 8.** Kiểm tra train data size/density, candidate catalog size, user/item population, negative sampling, hyperparameter tuning budget, seed variance và subgroup composition. Chỉ sau khi protocol nhất quán mới diễn giải khác biệt theo thời gian.

**Bài 9.** Cần xem CI và độ ổn định NDCG, business value của 0,01 gain, p95 latency, throughput, serving cost, memory, candidate count và SLO. Cần đánh giá theo cohorts và kiểm tra gain có vượt practical threshold không.

## 24. Checklist nghiệm thu dự án

### Dữ liệu và thời gian

- [ ] Event definition và deduplication được ghi rõ.
- [ ] event_time và ingested_at được xử lý point-in-time.
- [ ] Các temporal cutoffs và horizons không mơ hồ.
- [ ] Catalog availability/retirement được snapshot theo cutoff.
- [ ] Train/validation/test không rò rỉ tương lai.
- [ ] User/item warm-start scope được công bố.

### Candidate sets

- [ ] Candidate sets được tạo độc lập với model scores.
- [ ] Test positives đủ điều kiện được giữ trong candidate set.
- [ ] Negative sampling rule và seed được lưu.
- [ ] Candidate manifest được cố định và có checksum.
- [ ] MF và deep model có cùng user-item-label rows.
- [ ] Unknown IDs và exclusions được báo cáo.

### Huấn luyện

- [ ] MF và deep model dùng cùng training interactions.
- [ ] Cùng BPR objective và training triplets.
- [ ] Cùng negative-sampling protocol.
- [ ] Validation dùng để tune/checkpoint; test không bị dùng để chọn.
- [ ] Hyperparameter budget và random seeds được kiểm soát.
- [ ] Parameter count, training time và hardware được ghi.

### Đánh giá và báo cáo

- [ ] Recall@K, NDCG@K và MRR được tính trên cùng candidates.
- [ ] Candidate parity check đã pass.
- [ ] Metrics được báo theo từng temporal cutoff.
- [ ] Có per-user/per-segment analysis.
- [ ] Có uncertainty/paired comparisons qua seeds.
- [ ] Có coverage và popularity/long-tail analysis.
- [ ] Có training/inference cost và latency.
- [ ] Kết luận nêu limitations của implicit feedback và sampled candidates.

**Ghi nhớ:** Một phép so sánh recommender chỉ đáng tin khi hai mô hình nhìn thấy cùng lịch sử tại cùng cutoff và được xếp hạng cùng candidate items cho cùng users. Temporal split ngăn tương lai lọt vào training; catalog snapshot ngăn item chưa phát hành xuất hiện sai thời điểm; candidate manifest cố định loại bỏ khác biệt do evaluation sampling. Hãy so sánh MF và deep recommender bằng cùng objective, negative samples, seeds và metric code, sau đó báo kết quả qua nhiều snapshots cùng chi phí triển khai. Chỉ khi đó, chênh lệch ranking mới có thể được diễn giải như bằng chứng về mô hình trong protocol đã định.
