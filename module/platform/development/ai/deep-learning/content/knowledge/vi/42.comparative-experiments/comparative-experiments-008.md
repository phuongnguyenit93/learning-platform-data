# Kiểm chứng hệ gợi ý hai tầng bằng cách tách lỗi truy hồi ứng viên khỏi lỗi xếp hạng

## 1. Vì sao cần tách lỗi trong hệ gợi ý hai tầng?

Một hệ gợi ý quy mô lớn thường không chấm điểm toàn bộ catalog cho mỗi request. Hệ thống dùng hai tầng: **retrieval/candidate generation** chọn một tập ứng viên nhỏ từ catalog; **ranking** chấm điểm và sắp xếp tập đó để tạo danh sách cuối cùng. Cách thiết kế này giảm chi phí tính toán và cho phép mỗi tầng dùng kiến trúc, feature và mục tiêu tối ưu khác nhau.

Hai tầng tạo ra hai nguồn lỗi khác nhau. Retriever có thể bỏ sót item mà người dùng thực sự quan tâm. Ranker có thể nhận được item phù hợp nhưng xếp chúng quá thấp. Nếu chỉ nhìn NDCG hoặc click-through rate cuối cùng, nhóm phát triển khó biết nên cải thiện embedding/index của retriever hay feature/objective của ranker.

Một giới hạn quan trọng: ranker không thể đưa item lên đầu danh sách nếu item đó chưa có trong candidate set. Vì vậy, chất lượng xếp hạng cuối bị chặn bởi khả năng truy hồi. Ngược lại, tăng candidate recall chưa chắc cải thiện trải nghiệm nếu ranker không phân biệt được item tốt và item kém trong tập ứng viên lớn hơn.

Trong chương **So sánh thực nghiệm** của module **AI_DEEP_LEARNING**, bài học này hướng dẫn kiểm chứng hệ gợi ý hai tầng bằng cách tách lỗi truy hồi ứng viên khỏi lỗi xếp hạng. Module nghiên cứu thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Đo retrieval trên candidate set trước khi đo ranking; đo ranking có điều kiện khi item liên quan đã được truy hồi; cuối cùng đo end-to-end trên candidate set thực tế. Luôn giữ cùng thời điểm dữ liệu, eligibility rules và evaluation protocol khi so sánh.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vai trò và failure modes của candidate generation và ranking.
- Định nghĩa Recall@K, HitRate@K, candidate coverage và ranking metrics.
- Phân biệt conditional ranking quality với end-to-end ranking quality.
- Phân tích trần hiệu năng do retrieval đặt ra cho ranker.
- Thiết kế temporal split và candidate set tránh leakage.
- Kiểm soát negative sampling và candidate distribution khi huấn luyện ranker.
- Dùng oracle candidate experiments để chẩn đoán bottleneck.
- Thiết kế ablations cho retriever, ANN index, feature và ranking model.
- Phân tích lỗi theo từng tầng và theo user/item cohorts.
- Báo cáo offline metrics, latency/coverage trade-offs và online validation.

## 2. Kiến trúc hệ gợi ý hai tầng

### 2.1. Tầng 1 — Retrieval/candidate generation

Retriever tạo tập ứng viên C_K(u,t) cho user u tại thời điểm t, thường có tối đa K items. Các nguồn ứng viên có thể gồm:

- Two-tower retrieval: encoder user và item tạo embedding rồi tìm nearest neighbors.
- Matrix factorization hoặc collaborative filtering.
- Item-to-item similarity.
- Popular/trending items theo cohort hoặc thời gian.
- Content-based retrieval theo metadata/text/image/audio embeddings.
- Graph-based retrieval qua neighbors hoặc learned graph embeddings.
- Business rules như inventory, region, age restrictions hoặc eligibility.

Một hệ thống có thể hợp nhất nhiều candidate sources, deduplicate rồi áp dụng eligibility filters. Vì vậy, retrieval evaluation cần ghi rõ đang đo riêng một source, kết quả hợp nhất hay tập ứng viên sau tất cả filters.

### 2.2. Tầng 2 — Ranking

Ranker nhận user/context features cùng từng candidate item và tạo score:

\[
s(u,i,t)=f_\theta(x_u,x_i,x_{u,i},x_t).
\]

Features có thể gồm user/item embeddings, lịch sử tương tác, item freshness, context, popularity, price, availability và cross features. Ranker sắp xếp candidates theo score rồi chọn top N để hiển thị.

### 2.3. Serving flow

```mermaid
flowchart TD
    A[User request and context] --> B[Eligibility and context filters]
    B --> C[Candidate sources]
    C --> D[Merge and deduplicate]
    D --> E[Candidate set C_K]
    E --> F[Feature retrieval]
    F --> G[Ranking model]
    G --> H[Sort and top-N]
    H --> I[Post-ranking rules]
    I --> J[Recommendation response]
```

Eligibility có thể được áp dụng trước retrieval, sau retrieval hoặc ở cả hai nơi. Nếu item bị loại vì hết hàng hoặc không hợp lệ, đó là vấn đề availability/policy chứ không nhất thiết là lỗi embedding. Logging nên ghi lý do filter để phân biệt các trường hợp.

### 2.4. Candidate set là giao diện giữa hai tầng

Candidate set xác định những item ranker được phép xem xét. Nó là contract quan trọng giữa retriever và ranker, gồm item IDs/source provenance, candidate generation time, index/model version, retrieval score/rank, eligibility/filter status, feature snapshot/time consistency và candidate count sau deduplication.

Nếu contract này thay đổi, ranking evaluation có thể thay đổi dù ranker weights không đổi. Vì vậy, cần version hóa candidate generation config cùng ranker.

## 3. Hai loại lỗi và giới hạn toán học

### 3.1. Retrieval miss

Một item liên quan không có trong candidate set. Retrieval miss có thể do:

- User/item embeddings chưa biểu diễn đúng sở thích.
- Candidate K quá nhỏ.
- ANN index xấp xỉ bỏ sót nearest neighbors.
- Item mới chưa được index hoặc embedding stale.
- Catalog eligibility/filtering sai.
- Candidate source thiếu coverage cho long-tail items.
- Query/context được tạo sai hoặc feature bị stale.

### 3.2. Ranking miss

Item liên quan đã nằm trong candidate set nhưng không xuất hiện ở vị trí đủ cao trong top-N. Nguyên nhân có thể là ranking features thiếu hoặc stale; training objective không khớp metric/utility khi serving; negative sampling tạo training distribution khác serving; label/click bias hoặc position bias; model underfit/overfit; sorting, tie-breaking, post-ranking rules hoặc business constraints làm đổi thứ tự.

### 3.3. Decomposition cho một relevant item mỗi user

Giả sử mỗi user có đúng một relevant item trong evaluation window, R_u={i_u+}. Đặt A_u=1 nếu retriever đưa i_u+ vào C_K(u), và B_u=1 nếu ranker đặt i_u+ trong top N với điều kiện item đã được truy hồi. Khi đó:

\[
P(\mathrm{Hit@N}_{e2e})
=P(A=1)\,P(B=1\mid A=1).
\]

Đây là decomposition trực tiếp cho hit event trong giả định single-positive và cùng cohort. Nếu retrieval recall là 0,80 và conditional rank success là 0,75, end-to-end hit rate là 0,80 × 0,75 = 0,60.

### 3.4. Nhiều relevant items và ranking metrics

Với nhiều relevant items, NDCG/Recall/Precision không nhất thiết bằng tích của hai metric stage-level. Tuy nhiên, item không được truy hồi không thể nhận gain trong danh sách cuối.

Đặt R_u là tập relevant items trong evaluation window và C_K(u) là candidates:

\[
\mathrm{RetrievalRecall@K}
=\frac{|R_u\cap C_K(u)|}{|R_u|}.
\]

Candidate recall là trần coverage của ranker đối với relevant items trong R_u. Ranker có thể sắp xếp tốt những item có mặt, nhưng không thể vượt trần này nếu không có candidate source khác.

Khi tính metric tại prediction time, chỉ giữ trong R_u những relevant items thuộc catalog và đủ điều kiện phục vụ tại thời điểm đó. Các positives không eligible được theo dõi riêng như catalog/availability/policy issues, không tính là retrieval miss của embedding search.

### 3.5. Conditional ranking và end-to-end ranking

- **Conditional ranking:** đánh giá thứ tự của relevant items đã xuất hiện trong candidate set. Ideal ranking chỉ được xây từ relevant items có mặt trong candidates. Metric trả lời: “Khi item tốt đã được tìm thấy, ranker xếp nó tốt đến đâu?”
- **End-to-end ranking:** đưa danh sách sau ranking so với toàn bộ relevant set R_u. Relevant items bị retriever bỏ sót nhận gain bằng 0. Metric trả lời: “Người dùng thực sự nhận được bao nhiêu relevance từ cả pipeline?”

Hai metric cần được báo song song. Conditional metric cao nhưng end-to-end thấp thường chỉ ra retrieval bottleneck; conditional metric thấp trong khi retrieval recall cao thường chỉ ra ranking bottleneck.

## 4. Định nghĩa tập dữ liệu và thời điểm đánh giá

### 4.1. Prediction point và label window

Với mỗi user u, chọn một prediction timestamp t_u. User history chỉ chứa interactions có timestamp trước t_u. Relevant set lấy từ interactions xảy ra trong future evaluation window:

\[
R_u(t_u,\Delta)=
\{i:\mathrm{interaction}(u,i)\text{ xảy ra trong }(t_u,t_u+\Delta]\}.
\]

Định nghĩa rõ loại event được coi là relevance: click, save, add-to-cart, purchase, watch duration hoặc explicit rating. Một click và một purchase có utility khác nhau; không gộp nhãn nếu không có weighting rationale.

### 4.2. Temporal split

Recommendation data thường có thứ tự thời gian và feedback loop. Random split có thể để interactions tương lai xuất hiện trong user history, item popularity hoặc graph edges của retriever. Nên chọn train/validation/test theo timestamp và tạo feature/index snapshot tại prediction time.

| Split | History/training cutoff | Target window |
| --- | --- | --- |
| Train | Trước T1 | Sau từng training point, trong train period |
| Validation | Chỉ dùng thông tin có trước T2 | (T2,T3] |
| Test | Chỉ dùng thông tin có trước T3 | (T3,T4] |

Các mốc chỉ minh họa. Phải chọn theo thời gian thực tế, label delay và mục tiêu deployment.

### 4.3. User/item eligibility

Tại mỗi prediction point, chỉ đưa vào candidate catalog các items đã tồn tại và đủ điều kiện phục vụ ở thời điểm đó. Loại items chưa phát hành, hết hàng hoặc bị policy chặn theo quy tắc thực tế. Với user mới, định nghĩa riêng cold-start cohort.

Không dùng trạng thái inventory hiện tại để tái tạo candidate set của một thời điểm lịch sử nếu trạng thái lúc đó khác. Eligibility phải được snapshot theo thời điểm evaluation.

### 4.4. Leakage trong retrieval

Các nguồn leakage phổ biến:

- Item interaction trong future window đã được dùng để train user embedding.
- Popularity/count features tính bằng toàn bộ dataset gồm cả test period.
- ANN index được build từ item metadata hoặc embeddings chứa future information.
- Graph edges từ tương lai xuất hiện trong message passing.
- Candidate cache dùng dữ liệu sau prediction timestamp.
- User/item IDs hoặc duplicate sessions xuyên qua split theo cách không phù hợp mục tiêu.

Tạo retriever/index chỉ từ dữ liệu có thể biết tại prediction time. Ghi snapshot ID và cutoff để tái lập.

## 5. Đo chất lượng retrieval

### 5.1. Recall@K

Recall@K đo tỷ lệ relevant items được tìm thấy trong K candidates:

Trong phần metric này, R_u là tập relevant items đã eligible tại prediction time. Nếu dữ liệu gốc chứa cả items chưa phát hành, hết hàng hoặc bị policy chặn, hãy lọc chúng khỏi mẫu số retrieval và báo riêng catalog/eligibility failures.

\[
\mathrm{Recall@K}(u)=
\frac{|R_u\cap C_K(u)|}{|R_u|}.
\]

Macro Recall@K là trung bình theo users có ít nhất một relevant item. Micro Recall@K cộng tử số/mẫu số trên toàn bộ users. Hai cách averaging có thể khác đáng kể khi số relevant items/user không đồng đều; cần ghi rõ cách tính.

### 5.2. HitRate@K

HitRate@K là tỷ lệ users có ít nhất một relevant item trong candidate set:

\[
\mathrm{HitRate@K}
=\frac{1}{|U'|}
\sum_{u\in U'}\mathbb{1}[R_u\cap C_K(u)\ne\varnothing].
\]

HitRate phù hợp khi mục tiêu là có ít nhất một lựa chọn tốt cho mỗi user. Recall phù hợp hơn khi cần đo coverage của toàn bộ relevant set.

### 5.3. Candidate coverage và catalog coverage

Phân biệt:

- **User coverage:** tỷ lệ users nhận được ít nhất một candidate.
- **Candidate count:** số candidates trung bình/p50/p95 sau filters và deduplication.
- **Catalog coverage:** tỷ lệ distinct catalog items được truy hồi trên toàn evaluation population.
- **Long-tail coverage:** tỷ lệ item thuộc popularity buckets thấp được truy hồi.
- **Source contribution:** số lượng/unique relevant items đóng góp từ từng source.

Recall cao bằng cách trả quá nhiều popular items có thể không cải thiện diversity hoặc long-tail discovery. Coverage giúp nhìn ra hiệu ứng này.

### 5.4. Retrieval score và ANN recall

Nếu dùng approximate nearest neighbor index, so sánh kết quả ANN với exact nearest neighbors trên một subset có thể tính được. **ANN recall** đo tỷ lệ exact neighbors được ANN tìm thấy; đây là metric của index/search approximation, khác với recommendation Recall@K so với user relevance.

Tách hai câu hỏi: embedding/retrieval model có đặt relevant items gần query không; và ANN implementation có tìm lại được neighbors mà exact search sẽ trả không. Nếu exact retrieval tốt nhưng ANN recall thấp, cần tối ưu index/search parameters trước khi retrain embedding model.

### 5.5. Retrieval latency và throughput

Ghi p50/p95/p99 latency, QPS, memory/index size, candidate K, filters và batch/query configuration. Tăng K thường làm recall tăng nhưng tăng chi phí ranker và latency. Báo quality-latency curve thay vì chỉ một K duy nhất.

## 6. Đo chất lượng ranking

### 6.1. NDCG@N

NDCG đánh giá thứ tự có xét mức relevance và vị trí:

\[
\mathrm{DCG@N}
=\sum_{j=1}^{N}
\frac{2^{rel_j}-1}{\log_2(j+1)},
\qquad
\mathrm{NDCG@N}=\frac{\mathrm{DCG@N}}{\mathrm{IDCG@N}}.
\]

Với binary relevance, rel_j thuộc {0,1}. IDCG là DCG của thứ tự lý tưởng theo relevance. Khi tính conditional NDCG, IDCG chỉ dùng relevant items có trong candidate set; khi tính end-to-end NDCG, IDCG dùng toàn bộ relevant set tại evaluation point.

### 6.2. MRR và MAP

Mean Reciprocal Rank đo vị trí relevant item đầu tiên:

\[
\mathrm{RR}(u)=\frac{1}{\mathrm{rank}_u^{first}},
\qquad
\mathrm{MRR}=\frac{1}{|U'|}\sum_u\mathrm{RR}(u).
\]

Mean Average Precision phù hợp khi có nhiều relevant items và cần đo precision tại các vị trí relevant. Ghi rõ cutoff, relevance threshold và averaging.

### 6.3. Precision@N, Recall@N và HitRate@N

- Precision@N: tỷ lệ top-N items là relevant.
- Recall@N: tỷ lệ relevant items trong toàn bộ relevant set được đưa vào top-N.
- HitRate@N: tỷ lệ users có ít nhất một relevant item trong top-N.

Khi đo conditional ranking, mẫu số relevant set cần giới hạn ở items đã được retrieve. Khi đo end-to-end, dùng toàn bộ relevant set. Nếu không ghi rõ, hai nhóm metric có thể bị so sánh sai.

### 6.4. Ranking quality không chỉ là relevance

Tùy sản phẩm, cần đo thêm diversity, novelty, catalog coverage, freshness, repeated-item rate, constraint violations và utility/business outcomes. Một ranker tối ưu click có thể làm giảm diversity hoặc ưu tiên popular items; experiment report nên ghi trade-offs liên quan.

## 7. Thiết kế phép đo tách hai tầng

### 7.1. Ba evaluation tracks

Chạy ít nhất ba track trên cùng temporal test population:

**Track A — Retrieval-only**

- Chạy retriever để tạo C_K(u).
- Đo Recall@K, HitRate@K, catalog/long-tail coverage và latency.
- Không dùng ranker để kết luận retrieval quality.

**Track B — Conditional ranking**

- Giữ candidate sets từ retriever cố định.
- Chỉ tính conditional ranking metrics trên relevant items đã được retrieve.
- So sánh rankers trên cùng candidate sets, features và labels.
- Báo coverage/support của users có relevant candidates.

**Track C — End-to-end**

- Chạy retriever, filters, ranker và post-ranking rules theo serving flow.
- Đo NDCG/Recall/HitRate/utility trên full relevant set.
- Đo latency, candidate count và constraint violations.

### 7.2. Vì sao phải giữ candidates cố định khi so rankers?

Nếu ranker A và B được đánh giá trên candidate sets khác nhau, metric khác biệt có thể do retriever chứ không phải ranker. Để so ranking models, precompute và freeze cùng candidate set, cùng item eligibility, feature snapshot và label definitions.

Sau khi chọn ranker, chạy lại end-to-end với retriever hiện tại để xác nhận toàn pipeline.

### 7.3. Oracle candidate experiment

Oracle experiment thêm relevant items bị retriever bỏ sót vào candidate set (hoặc đánh giá trên candidate pool bảo đảm có ground-truth positives) để xem ranker có thể xếp chúng đến đâu. So sánh actual candidates với oracle-augmented candidates.

Nếu ranking metric tăng mạnh ở oracle setting, retrieval đang giới hạn end-to-end quality. Nếu oracle metric vẫn thấp, ranker cũng cần cải thiện.

Oracle không phải kết quả production và không được báo như performance thực tế. Injecting positives làm thay đổi candidate distribution và có thể tạo một bài toán dễ hơn; dùng nó để chẩn đoán năng lực ranker, không để ước lượng online outcome.

### 7.4. Oracle ranker / ideal ordering

IDCG là upper bound toán học cho ranking metric trên một candidate set đã cố định. Nó không phải model có thể triển khai. Có thể dùng ideal ordering để chuẩn hóa NDCG, nhưng không diễn giải khoảng cách tới IDCG như phần trăm có thể cải thiện thực tế nếu labels/noise/candidate distribution không phản ánh production.

## 8. Negative sampling và candidate distribution

### 8.1. Vì sao negative sampling quan trọng?

Implicit feedback thường chỉ ghi nhận positive interactions quan sát được. Không click không nhất thiết là dislike; item có thể chưa từng được hiển thị. Training cần negative examples hoặc pairwise comparisons, nhưng cách lấy negatives ảnh hưởng objective và learned ranking.

### 8.2. Các chiến lược negative sampling

- Uniform negatives từ catalog eligible.
- Popularity-weighted negatives.
- In-batch negatives.
- Hard negatives từ retriever hoặc items có score cao nhưng không được tương tác.
- Exposure-aware negatives chỉ từ items đã được hiển thị nhưng không có positive action, nếu exposure logs đáng tin cậy.

Mỗi cách tạo một negative distribution khác nhau. Hard negatives có thể giúp ranker phân biệt candidates khó nhưng cũng dễ đưa false negatives vào training.

### 8.3. Train-serving candidate mismatch

Nếu ranker train trên random catalog negatives nhưng serving nhận candidates từ two-tower retriever, phân phối negatives có thể khác. Serving candidates thường là items có score cao và khó phân biệt hơn. Nên tạo training candidates từ retriever snapshot phù hợp, hoặc đánh giá độ nhạy với nhiều negative sources.

### 8.4. Exposure và position bias

Observed click phụ thuộc item có được hiển thị và vị trí hiển thị. Không click không đồng nghĩa item không liên quan. Nếu có exposure logs, dùng propensity weighting/debiasing phù hợp và mô tả giả định; nếu không, ghi rõ labels là implicit feedback bị selection bias.

### 8.5. Không dùng test outcomes để mine negatives

Candidate mining và negative sampling cho training chỉ được dùng thông tin hợp lệ trước training cutoff. Không lấy future test positives làm hard negatives hoặc điều chỉnh sampler dựa trên test metrics.

## 9. Ablation và ma trận thí nghiệm

### 9.1. Baseline và controls

Thiết lập baseline có thể gồm popularity retrieval + simple ranker; collaborative retrieval + ranker hiện tại; two-tower retrieval + ranker hiện tại; current production champion.

Giữ cùng data cutoff, user cohorts, eligibility, candidate count, labels và ranking feature snapshots. Ghi seed và số lần chạy nếu training stochastic.

### 9.2. Thay đổi từng tầng

| Experiment | Retriever | Ranker | Câu hỏi |
| --- | --- | --- | --- |
| E0 | Baseline | Baseline | Mốc so sánh |
| E1 | Retriever mới | Baseline cố định | Retrieval recall/coverage có tăng không? |
| E2 | Retriever cố định | Ranker mới | Conditional ranking có tăng không? |
| E3 | Retriever mới | Ranker mới | Tương tác hai tầng và end-to-end outcome ra sao? |
| E4 | Oracle-augmented | Ranker baseline/new | Retrieval đang giới hạn bao nhiêu? |
| E5 | Exact search | Same embeddings | ANN index có làm mất neighbors không? |

E1/E2 cần giữ tầng còn lại cố định. E3 đo phối hợp thực tế; không thay thế các phép đo cô lập.

### 9.3. Sweep candidate K

Đo nhiều K, ví dụ K thuộc {50, 100, 200, 500}, tùy catalog và serving budget. Với mỗi K, báo retrieval Recall@K, conditional NDCG@N, end-to-end NDCG@N, candidate count và latency.

K tăng có thể nâng retrieval recall nhưng làm ranker xử lý nhiều candidates hơn, tăng latency và có thể tăng false positives. Chọn K theo Pareto trade-off thay vì tối đa hóa recall bất kể cost.

### 9.4. Ablation ranker

Giữ candidate set cố định, lần lượt bỏ hoặc thay user/item embeddings; recent interaction features; context/time features; item popularity/freshness; cross features; calibration/reranking constraints.

Đo conditional và end-to-end metrics, đồng thời xem slices. Một feature có thể tăng aggregate NDCG nhưng làm giảm chất lượng long-tail hoặc cold-start cohort.

### 9.5. Repeated runs và uncertainty

Nếu training stochastic, chạy nhiều seeds khi chi phí cho phép. Báo mean/std hoặc confidence intervals. Khi so model trên cùng users, dùng paired bootstrap theo user (hoặc group phù hợp) để giữ paired structure; không bootstrap từng interaction nếu các interactions cùng user phụ thuộc mạnh.

## 10. Phân tích lỗi theo tầng

### 10.1. Error taxonomy

| Nhóm lỗi | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| Candidate missing | Relevant item không có trong candidates | Embedding, K, sources, ANN, filters, freshness |
| Eligibility/filter error | Item hợp lệ bị loại hoặc item không hợp lệ lọt vào | Policy, inventory snapshot, filter order |
| Ranking miss | Relevant item có trong candidates nhưng rank thấp | Features, labels, objective, negative sampling |
| Feature mismatch | Offline feature khác serving feature | Feature store, timestamp, defaults, joins |
| Post-ranking change | Ranker score tốt nhưng output bị đổi | Diversity/business constraints, dedup, caps |
| Label/evaluation issue | Metrics thay đổi do event/label definitions | Attribution window, delayed labels, exposure |

### 10.2. Error attribution

Với mỗi relevant item, ghi:

- Có tồn tại và eligible tại prediction time không?
- Có xuất hiện trong raw candidate sources không?
- Có bị deduplicate hoặc filter bỏ không?
- Có nằm trong merged candidate set không?
- Ranker score/rank là bao nhiêu?
- Có xuất hiện trong final top-N sau post-ranking không?
- Feature/model/index versions là gì?

Trace này giúp phân biệt retriever miss với filter bug, feature mismatch hoặc post-ranking override.

### 10.3. Slice-based diagnosis

Phân tích theo new vs returning users; new vs established items; popularity buckets/head vs mid-tail; user activity/history length; category, language, region hoặc device khi được phép; freshness/age of item; candidate source và source overlap.

Một retriever có Recall@K cao trên returning users nhưng thấp trên cold-start users có thể cần content-based/popularity fallback thay vì chỉ tăng K.

### 10.4. Candidate source attribution

Nếu hợp nhất nhiều sources, đo unique relevant items từ mỗi source và marginal gain khi thêm source. Source overlap cao có thể khiến candidate count tăng mà recall tăng ít. Source diversity và marginal recall giúp tối ưu candidate budget.

## 11. Ví dụ số: tách retrieval ceiling khỏi ranking quality

Giả sử có 100 users, mỗi user có đúng một relevant item trong evaluation window. Retriever tạo 50 candidates/user:

- Relevant item được truy hồi cho 80 users.
- Trong 80 users này, ranker đặt relevant item vào top-10 cho 60 users.

Khi đó:

\[
\mathrm{Recall@50}_{retrieval}=\frac{80}{100}=0.80.
\]

Conditional rank success:

\[
P(\mathrm{Hit@10}\mid\mathrm{retrieved})=\frac{60}{80}=0.75.
\]

End-to-end HitRate@10:

\[
\mathrm{HitRate@10}_{e2e}=\frac{60}{100}=0.60.
\]

Và:

\[
0.80\times0.75=0.60.
\]

Diễn giải: 20 users thất bại vì retriever không đưa relevant item vào candidates; thêm 20 users có item trong candidates nhưng ranker không xếp item vào top-10. Hai nhóm lỗi cần giải pháp khác nhau.

Đây là số liệu giả định để minh họa decomposition single-positive. Không phải benchmark hoặc kết quả thực nghiệm của module.

### 11.1. Nếu tăng K

Giả sử tăng K giúp retriever tìm được relevant item cho 90 users, nhưng candidate set lớn làm ranker conditional success giảm còn 0,72. End-to-end HitRate là:

\[
0.90\times0.72=0.648.
\]

Kết quả end-to-end tăng từ 0,60 lên 0,648 dù conditional rank success giảm. Đây là lý do cần đo đồng thời hai tầng và latency/cost.

### 11.2. Nếu chỉ cải thiện ranker

Giữ retrieval recall 0,80, cải thiện conditional rank success từ 0,75 lên 0,82:

\[
0.80\times0.82=0.656.
\]

Trong ví dụ này, cải thiện ranker tạo end-to-end HitRate 0,656. So sánh hai phương án bằng cùng test population, K và serving budget để chọn hướng đầu tư.

## 12. Python: tính retrieval metrics

### 12.1. Recall@K và HitRate@K

Đoạn code sau nhận relevant item IDs và candidate IDs theo user. Mỗi user chỉ được tính nếu có ít nhất một relevant item trong evaluation set:

```python
def retrieval_metrics(relevant_by_user, candidates_by_user, k):
    recalls = []
    hits = []
    total_relevant = 0
    total_retrieved_relevant = 0
    users_with_candidates = 0
    candidate_counts = []

    for user, relevant_items in relevant_by_user.items():
        relevant = set(relevant_items)
        if not relevant:
            continue

        candidates = list(candidates_by_user.get(user, []))[:k]
        candidate_set = set(candidates)
        overlap = relevant & candidate_set

        recalls.append(len(overlap) / len(relevant))
        hits.append(float(bool(overlap)))
        total_relevant += len(relevant)
        total_retrieved_relevant += len(overlap)
        candidate_counts.append(len(candidates))
        users_with_candidates += int(bool(candidates))

    if not recalls:
        raise ValueError("No users with relevant items")

    return {
        "macro_recall_at_k": sum(recalls) / len(recalls),
        "micro_recall_at_k": (
            total_retrieved_relevant / total_relevant
        ),
        "hit_rate_at_k": sum(hits) / len(hits),
        "user_coverage": users_with_candidates / len(recalls),
        "mean_candidate_count": (
            sum(candidate_counts) / len(candidate_counts)
        ),
        "evaluated_users": len(recalls),
    }
```

Code giả định candidates đã được sắp theo retrieval score và eligibility/deduplication đã được xử lý. Nếu candidates không được sort, hãy sort trước khi cắt K. Macro và micro recall được báo riêng vì mỗi user có thể có số relevant items khác nhau.

### 12.2. Kiểm tra candidate recall ceiling

Với binary relevance, candidate recall là phần relevant set có thể được ranker đưa lên top-N:

```python
def candidate_recall_ceiling(relevant_items, candidate_items):
    relevant = set(relevant_items)
    if not relevant:
        return None
    return len(relevant & set(candidate_items)) / len(relevant)
```

Đây là ceiling theo coverage của candidate set, không phải bảo đảm ranker đạt được metric đó ở top-N. Candidate set có thể chứa relevant items nhưng ranker vẫn xếp chúng dưới vị trí hiển thị.

## 13. Python: conditional và end-to-end NDCG

### 13.1. DCG/NDCG

```python
import math


def dcg_at_k(ranked_items, relevance, k):
    score = 0.0
    for position, item in enumerate(ranked_items[:k], start=1):
        rel = float(relevance.get(item, 0.0))
        gain = (2.0 ** rel) - 1.0
        score += gain / math.log2(position + 1)
    return score


def ndcg_at_k(ranked_items, relevance, ideal_relevant_items, k):
    actual = dcg_at_k(ranked_items, relevance, k)
    ideal_rels = sorted(
        (float(relevance.get(item, 0.0))
         for item in ideal_relevant_items),
        reverse=True,
    )
    ideal_ranked = list(range(len(ideal_rels)))
    ideal_relevance = {
        index: rel for index, rel in enumerate(ideal_rels)
    }
    ideal = dcg_at_k(ideal_ranked, ideal_relevance, k)
    return actual / ideal if ideal > 0 else 0.0
```

Relevance ở đây là graded relevance không âm; nếu dùng binary labels, giá trị là 0/1. Hàm xử lý trường hợp không có relevant item bằng 0, nhưng evaluation protocol nên báo riêng những users không có positive labels.

### 13.2. Tính hai cách NDCG

```python
def compare_conditional_and_end_to_end(
    relevant_by_user,
    candidates_by_user,
    ranked_by_user,
    k,
):
    conditional_scores = []
    coverage_inclusive_scores = []
    end_to_end_scores = []

    for user, relevant_items in relevant_by_user.items():
        relevant = set(relevant_items)
        if not relevant:
            continue

        candidates = set(candidates_by_user.get(user, []))
        ranked = list(ranked_by_user.get(user, []))
        relevance = {item: 1.0 for item in relevant}

        retrieved_relevant = relevant & candidates
        conditional_ranked = [
            item for item in ranked if item in candidates
        ]

        if retrieved_relevant:
            conditional_score = ndcg_at_k(
                conditional_ranked, relevance, retrieved_relevant, k
            )
            conditional_scores.append(conditional_score)
            coverage_inclusive_scores.append(conditional_score)
        else:
            coverage_inclusive_scores.append(0.0)

        end_to_end_scores.append(
            ndcg_at_k(ranked, relevance, relevant, k)
        )

    if not end_to_end_scores:
        raise ValueError("No users with relevant items")

    return {
        "conditional_ndcg_at_k": (
            sum(conditional_scores) / len(conditional_scores)
            if conditional_scores else 0.0
        ),
        "coverage_inclusive_ndcg_at_k": (
            sum(coverage_inclusive_scores) / len(coverage_inclusive_scores)
        ),
        "end_to_end_ndcg_at_k": (
            sum(end_to_end_scores) / len(end_to_end_scores)
        ),
        "evaluated_users": len(end_to_end_scores),
        "users_with_retrieved_relevant": len(conditional_scores),
    }
```

Trong code, conditional_ndcg_at_k là trung bình trên users có ít nhất một relevant item trong candidates; users_with_retrieved_relevant cho biết support của metric này. coverage_inclusive_ndcg_at_k là chỉ số chẩn đoán bổ sung, trong đó users không retrieve được positive nhận 0. End-to-end NDCG vẫn dùng toàn bộ relevant set. Báo rõ ba định nghĩa và support để tránh so sánh nhầm.

Khi candidate list có graded relevance hoặc nhiều positive items, hãy giữ nguyên relevance grades và định nghĩa ideal set nhất quán. Kiểm tra implementation bằng các unit cases nhỏ trước khi chạy evaluation lớn.

## 14. Python: phân loại lỗi retrieval và ranking

### 14.1. Gán failure reason theo relevant item

```python
def attribute_relevant_item(
    item_id,
    raw_candidates,
    eligible_items,
    merged_candidates,
    ranked_items,
    top_n,
):
    raw = set(raw_candidates)
    eligible = set(eligible_items)
    merged = set(merged_candidates)
    final_top = set(ranked_items[:top_n])

    if item_id not in eligible:
        return "not_eligible_or_catalog_snapshot_issue"
    if item_id not in raw:
        return "retrieval_source_miss"
    if item_id not in merged:
        return "merge_dedup_or_filter_issue"
    if item_id not in final_top:
        return "ranking_or_postranking_miss"
    return "success"
```

Trong hệ thống nhiều sources, nên lưu source IDs và filter reasons chi tiết hơn thay vì chỉ dùng một raw_candidates list. Hàm này là khung attribution; cần xác định thứ tự filter/merge đúng với serving implementation.

### 14.2. Bảng lỗi theo tầng

```python
from collections import Counter


def summarize_failure_reasons(records):
    counts = Counter(record["failure_reason"] for record in records)
    total = sum(counts.values())
    return [
        {
            "failure_reason": reason,
            "count": count,
            "share": count / total if total else 0.0,
        }
        for reason, count in counts.most_common()
    ]
```

Đơn vị đếm phải được ghi rõ là user, relevant item, request hay impression. Nếu một user có nhiều positives, đếm theo item sẽ khác đếm theo user.

## 15. Diễn giải kết quả và chọn hướng cải thiện

### 15.1. Retrieval thấp, conditional ranking cao

Ưu tiên tăng/đổi candidate sources; cải thiện user/item embeddings hoặc retrieval objective; tăng K trong giới hạn latency; kiểm tra ANN recall so với exact search; cải thiện cold-start và long-tail coverage; sửa eligibility/index freshness.

Không nên bắt đầu bằng việc thay ranker nếu phần lớn relevant items chưa bao giờ đến được ranker.

### 15.2. Retrieval cao, conditional ranking thấp

Ưu tiên feature quality/freshness và feature joins; ranker architecture/objective; hard negative và exposure-aware sampling; label quality và position/exposure bias; calibration, post-ranking constraints và score sorting.

Giữ candidate sets cố định để kiểm tra từng thay đổi ranker.

### 15.3. Cả hai thấp

Xác minh data/label protocol và eligibility trước. Sau đó cải thiện retrieval để tăng coverage, đồng thời phát triển ranker trên cùng candidate snapshot. Dùng oracle experiment để định lượng phần headroom của từng tầng.

### 15.4. Offline tốt nhưng online không tăng

Điều tra train/serve feature skew; exposure và position bias; feedback loop do policy hiện tại; candidate/index freshness và request context; latency/timeout khiến candidate sources hoặc ranker bị bỏ qua; business constraints, diversity rules hoặc inventory; online metric attribution và experiment assignment.

Offline metrics không thay thế A/B test. Online tests cần guardrails về latency, error rate, user experience, fairness/risk và business outcomes; kiểm tra sample ratio mismatch và interference khi users/items tương tác lẫn nhau.

## 16. Quy trình thí nghiệm có thể tái lập

1. **Chốt task và relevance:** event nào là positive, attribution window/horizon bao lâu, có graded labels không.
2. **Chốt temporal snapshots:** user history, catalog, features, embeddings và ANN index chỉ dùng thông tin có trước prediction time.
3. **Tạo evaluation users:** giữ population và eligibility rules nhất quán giữa các experiments.
4. **Đánh giá retriever:** Recall@K, HitRate@K, coverage, source contribution, ANN recall và latency.
5. **Freeze candidate sets:** lưu candidates, scores, source provenance và version IDs.
6. **Đánh giá rankers conditional:** cùng candidates, features, labels và metrics.
7. **Đánh giá end-to-end:** chạy đúng serving order, filters và post-ranking rules.
8. **Chạy oracle/ablation:** xác định retrieval ceiling và ranking headroom.
9. **Phân tích slices/errors:** cold-start, long-tail, cohort, device/time và source.
10. **Định lượng uncertainty:** paired bootstrap/repeated seeds, sample support và confidence intervals.
11. **Benchmark serving:** latency p50/p95/p99, QPS, memory và index size.
12. **Online validation:** shadow/canary/A-B test khi đủ điều kiện, giữ guardrails và rollback plan.

## 17. Những sai lầm thường gặp

### 17.1. Chỉ báo NDCG cuối pipeline

Metric cuối không chỉ ra lỗi nằm ở retrieval hay ranking. Báo retrieval Recall@K, conditional ranking và end-to-end metrics cùng nhau.

### 17.2. Gọi conditional NDCG là end-to-end NDCG

Nếu IDCG chỉ tính positives đã retrieve, metric không phạt retriever miss. Đặt tên rõ và báo cả full-relevance denominator.

### 17.3. So rankers trên candidate sets khác nhau

Metric thay đổi có thể do candidate quality. Freeze candidate sets khi so rankers; đánh giá end-to-end riêng sau đó.

### 17.4. Random split cho dữ liệu có thời gian

Future interactions/popularity/index snapshots có thể rò vào train. Dùng temporal split và feature/index snapshots đúng cutoff.

### 17.5. Coi mọi non-click là negative

Item có thể chưa được hiển thị hoặc không có cơ hội click. Phân biệt exposure, non-click, skip và explicit negative.

### 17.6. Chỉ tối ưu Recall@K

Candidate K lớn có thể tăng recall nhưng làm latency/cost tăng và ranker khó lọc hơn. Chọn theo quality-latency-coverage trade-off.

### 17.7. Dùng oracle như kết quả triển khai

Oracle injection là diagnostic upper-bound experiment, không phải production metric. Ghi rõ cách tạo oracle set và không trộn vào benchmark chính.

### 17.8. Bỏ qua post-ranking

Dedup, diversity, business rules và inventory filters có thể thay đổi final list. End-to-end evaluation phải chạy đúng các bước này.

## 18. Bài tập tự kiểm tra

Các con số dưới đây là dữ kiện giả định để luyện phương pháp, không phải kết quả benchmark của một hệ thống thực tế.

### Bài 1 — Decomposition

Có 200 users, mỗi user một relevant item. Retriever Recall@100 là 0,85. Trong số users có relevant item được retrieve, ranker đặt item vào top-10 cho 70%. Tính end-to-end HitRate@10 theo decomposition single-positive.

### Bài 2 — Chẩn đoán bottleneck

Một hệ có retrieval Recall@200 cao nhưng conditional NDCG@10 thấp. Nêu ba giả thuyết về ranking và hai phép kiểm tra để phân biệt chúng.

### Bài 3 — Candidate K

K tăng từ 100 lên 500, Recall tăng nhưng p95 latency vượt budget. Nêu ít nhất ba hướng cải thiện để giữ quality mà giảm cost.

### Bài 4 — Oracle candidates

Conditional NDCG tăng mạnh khi inject relevant items bị thiếu vào candidate set. Điều này gợi ý bottleneck nào? Vì sao không được báo oracle score là production score?

### Bài 5 — Temporal leakage

Popularity feature được tính từ toàn bộ logs, gồm cả test period. Vì sao đây là leakage? Đề xuất cách tạo feature snapshot đúng.

### Bài 6 — Negative sampling

Ranker train với uniform negatives nhưng serving candidates đến từ hard-negative retriever. Mismatch nào có thể xảy ra và cần thí nghiệm gì?

### Bài 7 — Conditional metric

User có 3 relevant items; retriever chỉ tìm được 1; ranker xếp item đó đầu tiên. Conditional NDCG và end-to-end NDCG trả lời hai câu hỏi nào? Vì sao cần báo cả hai?

### Bài 8 — Error attribution

Relevant item có trong source candidate list nhưng không có trong merged candidates. Đây là ranking miss hay lỗi tầng trước ranker? Nêu dữ liệu log cần kiểm tra.

### Đáp án và hướng tự đối chiếu

**Bài 1.** \(0,85\times0,70=0,595\), tức end-to-end HitRate@10 là 59,5% theo giả định single-positive và cùng cohort.

**Bài 2.** Có thể ranker thiếu feature, labels bị position bias, negative sampling không giống serving hoặc feature bị stale. Freeze candidate set rồi ablate features; kiểm tra label/exposure quality và train-serving feature parity.

**Bài 3.** Tối ưu ANN index/search parameters; hợp nhất candidate sources hiệu quả hơn; deduplicate/filter sớm; dùng cascade/two-step ranking; cache embeddings/index; hoặc chọn K theo cohort với quality-latency curve.

**Bài 4.** Retrieval đang giới hạn end-to-end quality vì ranker có thể xếp positives tốt khi chúng hiện diện. Oracle injection thay đổi candidate distribution và bảo đảm positives có mặt, nên chỉ là chẩn đoán headroom, không phải production performance.

**Bài 5.** Feature đã dùng thông tin xảy ra sau prediction timestamp, khiến model biết trước popularity tương lai. Tính popularity theo event-time cutoff, lưu snapshot version và chỉ cập nhật bằng events có timestamp trước request.

**Bài 6.** Training negatives dễ hơn hoặc khác distribution so với candidates serving; ranker có thể không phân biệt tốt hard negatives. So sánh uniform, popularity-weighted và retriever-mined negatives trên cùng temporal split/candidate sets; kiểm tra false negatives và exposure.

**Bài 7.** Conditional NDCG đánh giá thứ tự của positive đã retrieve; end-to-end NDCG so với cả ba relevant items và phạt hai item bị retriever bỏ sót. Cần cả hai để phân biệt ranking quality với retrieval coverage.

**Bài 8.** Đây là lỗi merge/dedup/filter trước ranker. Kiểm tra source provenance, item eligibility snapshot, filter reason, dedup key, source priority và candidate merge logs.

## 19. Checklist kiểm chứng hệ gợi ý hai tầng

### Data và protocol

- [ ] Positive event, attribution window và relevance grades được định nghĩa.
- [ ] Temporal split và prediction timestamps được cố định.
- [ ] User history, catalog, features, embeddings và index không chứa future data.
- [ ] Eligibility, inventory và filtering snapshots nhất quán.
- [ ] Negative sampling và exposure assumptions được mô tả.

### Retrieval

- [ ] Recall@K và HitRate@K được báo cùng macro/micro definitions.
- [ ] Candidate count, user/catalog/long-tail coverage được đo.
- [ ] Source contribution và marginal recall được phân tích.
- [ ] ANN recall được tách khỏi relevance Recall@K.
- [ ] Latency, QPS, memory và index size được ghi.

### Ranking

- [ ] Rankers được so trên cùng frozen candidate sets.
- [ ] Conditional NDCG/MRR/Precision/Recall có denominator rõ ràng.
- [ ] End-to-end metrics dùng full relevant set.
- [ ] Features, labels, negative sampling và train/serve parity được kiểm tra.
- [ ] Post-ranking filters/rules được đưa vào end-to-end evaluation.

### Attribution và experiments

- [ ] Retrieval miss, filter error, ranking miss và post-ranking miss được tách.
- [ ] Oracle experiment được đánh dấu diagnostic, không phải production score.
- [ ] Retriever/ranker ablations thay đổi từng tầng có kiểm soát.
- [ ] Candidate K được sweep theo quality-latency trade-off.
- [ ] Slice analysis, paired uncertainty và repeated runs phù hợp.

### Release validation

- [ ] Offline protocol được tái lập và artifact versions được lưu.
- [ ] Online experiment có assignment/guardrails phù hợp.
- [ ] Theo dõi latency, errors, user outcomes và critical cohorts.
- [ ] Có rollback plan cho retriever, index, ranker và post-ranking config.

**Ghi nhớ:** Trong hệ gợi ý hai tầng, retriever quyết định item nào có cơ hội được xếp hạng; ranker quyết định thứ tự của các candidates đã có. Retrieval Recall@K đặt ra coverage ceiling, conditional ranking đo khả năng sắp xếp khi positives đã được tìm thấy, còn end-to-end metrics phản ánh kết quả thực tế của cả pipeline. Muốn xác định đúng bottleneck, hãy dùng temporal snapshots, freeze candidates khi so rankers, kiểm tra oracle/ablations và phân tích từng failure reason; sau đó chọn cấu hình theo relevance, coverage, latency và serving constraints.
