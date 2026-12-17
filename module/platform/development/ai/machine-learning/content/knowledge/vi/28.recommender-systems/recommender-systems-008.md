# Tách candidate generation với ranking trong hệ thống gợi ý

## Mục tiêu học tập

Trong chương **Hệ gợi ý** của module **AI_MACHINE_LEARNING**, một hệ thống gợi ý quy mô lớn thường không thể chấm điểm mọi item bằng một mô hình phức tạp cho mỗi request. Kiến trúc hai tầng giải quyết vấn đề bằng cách tách **candidate generation** (truy xuất tập ứng viên) khỏi **ranking** (xếp hạng ứng viên).

Sau bài học, bạn có thể:

1. Giải thích vai trò và đầu ra của candidate generation và ranking.
2. Hiểu vì sao candidate generation ưu tiên recall, còn ranking tập trung vào thứ tự và relevance.
3. Phân tích giới hạn: ranker không thể đề xuất item đã bị candidate generator loại bỏ.
4. Thiết kế candidate sources từ collaborative filtering, content-based, popularity, trending và session signals.
5. Xây dựng đặc trưng cho ranker từ user, item, context và tương tác user-item.
6. Phân biệt pointwise, pairwise và listwise ranking.
7. Huấn luyện ranker từ impression logs và xử lý negative sampling, exposure bias, position bias.
8. Đánh giá riêng candidate recall và ranking quality bằng các metric phù hợp.
9. Cân bằng recall, latency, chi phí tính toán, freshness và business constraints.
10. Triển khai pipeline hai tầng bằng Python với ví dụ retrieval vector và ranker.

**Ý tưởng cốt lõi:** Candidate generation tìm một tập nhỏ có khả năng liên quan trong catalog rất lớn; ranking dùng nhiều tín hiệu hơn để sắp xếp tập đó theo mục tiêu người dùng và sản phẩm. Chất lượng cuối phụ thuộc cả hai tầng: candidate recall đặt giới hạn cho những gì ranker có thể đạt được, còn ranker quyết định item nào xuất hiện ở vị trí đầu.

## 1. Vì sao cần kiến trúc hai tầng?

### 1.1. Bài toán catalog lớn

Giả sử một nền tảng có 5 triệu sản phẩm và mỗi request cần hiển thị 20 sản phẩm. Nếu chạy một ranker nhiều feature, mô hình phi tuyến và nhiều phép join cho cả 5 triệu item, thời gian phản hồi và chi phí tính toán có thể quá cao.

Kiến trúc hai tầng giảm không gian tìm kiếm:

1. Candidate generation truy xuất vài trăm hoặc vài nghìn item có tiềm năng.
2. Ranking tính điểm chi tiết cho các candidate.
3. Post-processing áp dụng giới hạn và quy tắc cuối trước khi trả top-N.

Ví dụ, hệ thống có thể truy xuất 1.000 candidate từ catalog 5 triệu item, rồi ranker chọn 20 item tốt nhất. Các con số chỉ minh họa; kích thước candidate set phụ thuộc latency budget, catalog, phần cứng và chất lượng retrieval.

### 1.2. Hai tầng tối ưu những mục tiêu khác nhau

| Thành phần | Candidate generation | Ranking |
| --- | --- | --- |
| Mục tiêu | Không bỏ sót quá nhiều item có liên quan | Đặt item phù hợp nhất lên đầu |
| Kích thước đầu vào | Catalog lớn | Tập candidate nhỏ hơn nhiều |
| Đầu ra | Candidate IDs và retrieval scores | Điểm xếp hạng và thứ tự cuối |
| Ưu tiên metric | Recall@M, candidate coverage | NDCG@K, MAP@K, Precision@K, utility |
| Mô hình thường gặp | Two-tower retrieval, item-item, content retrieval, popularity | Logistic regression, gradient boosted trees, neural ranker |
| Ràng buộc chính | Tốc độ truy xuất, recall, index freshness | Chất lượng thứ tự, feature latency, fairness và business rules |

Candidate generation thường chấp nhận một số false positives để giữ recall cao. Ranking sau đó loại bớt candidate kém phù hợp. Nếu retrieval bỏ sót item tốt, ranker không thể tự tạo lại item đó.

### 1.3. Luồng xử lý tổng quát

~~~text
Request / User Context
        |
        v
User Profile + Session Signals
        |
        v
Candidate Generation
  - Collaborative retrieval
  - Content / embedding retrieval
  - Popular / trending
  - Recent / contextual sources
        |
        v
Merge + Deduplicate + Eligibility Filter
        |
        v
Feature Assembly
  - User features
  - Item features
  - User-item interaction
  - Context / retrieval features
        |
        v
Ranking Model
        |
        v
Business Rules / Diversity / Re-ranking
        |
        v
Top-N Recommendations
        |
        v
Impression + Click + Conversion Logging
~~~

Một hệ thống có thể có nhiều candidate generator song song. Chúng đóng góp các candidate khác nhau, sau đó được hợp nhất, loại trùng và chuyển sang ranker.

## 2. Candidate generation: truy xuất tập ứng viên

### 2.1. Đầu vào và đầu ra

Candidate generator nhận một request gồm user, session, context và catalog có thể phục vụ. Nó trả về:

- Danh sách item IDs.
- Retrieval score hoặc rank trong từng nguồn.
- Nguồn đã sinh candidate.
- Metadata cần thiết để deduplicate và kiểm tra eligibility.

Candidate generator không nhất thiết phải quyết định thứ tự cuối. Retrieval score chủ yếu dùng để tìm candidate và có thể trở thành một feature của ranker.

### 2.2. Các nguồn candidate phổ biến

| Nguồn | Tín hiệu sử dụng | Ví dụ |
| --- | --- | --- |
| User-item collaborative retrieval | User embedding hoặc lịch sử tương tác | Item phù hợp với sở thích cộng tác của user |
| Item-item retrieval | Các item user đã xem/mua/thích | Item tương tự các item trong lịch sử |
| Content-based retrieval | Metadata, text, category, image embedding | Sản phẩm gần nội dung user quan tâm |
| Popularity | Số lượt xem, mua hoặc rating | Item phổ biến toàn hệ thống hoặc theo khu vực |
| Trending | Tương tác gần đây có điều chỉnh thời gian | Bài viết hoặc sản phẩm đang tăng quan tâm |
| Session-based | Hành vi trong phiên hiện tại | Item liên quan tới chuỗi click gần nhất |
| Contextual retrieval | Thời gian, địa điểm, thiết bị, nhu cầu | Gợi ý nhà hàng gần vị trí hoặc nội dung theo thời điểm |

Dùng nhiều nguồn giúp tăng coverage và giảm phụ thuộc vào một mô hình. Tuy nhiên, mỗi nguồn cần logging để biết candidate đến từ đâu và nguồn nào đóng góp giá trị.

### 2.3. Collaborative retrieval

Candidate có thể được tạo từ collaborative filtering:

- User-user: tìm người dùng tương tự rồi lấy item họ tương tác.
- Item-item: lấy neighbor của item trong lịch sử user.
- Matrix factorization: truy xuất item có latent vector gần hoặc có dot product cao với user vector.
- Two-tower model: mã hóa user và item thành embedding trong cùng không gian để tìm nearest neighbors.

Candidate generator thường cần nhanh và có thể truy vấn trên catalog lớn. Với embedding, hệ thống có thể dùng exact vector search hoặc approximate nearest neighbor (ANN).

### 2.4. Content-based retrieval

Content retrieval tìm item gần hồ sơ hoặc query của user theo nội dung:

- TF-IDF/BM25 cho text.
- Embedding cho title, description, ảnh hoặc audio.
- Category/brand filters.
- Metadata matching.

Nó đặc biệt hữu ích cho item mới chưa có tương tác, nếu metadata đủ tốt. Nhưng content similarity cao không nhất thiết đồng nghĩa người dùng sẽ click hoặc mua; ranker có thể kết hợp thêm lịch sử và context.

### 2.5. Popularity và trending

Popularity là nguồn fallback đơn giản khi user mới hoặc không có đủ lịch sử. Có thể tính theo toàn hệ thống, category, vùng, ngôn ngữ hoặc thời điểm.

Trending thường nhấn mạnh tương tác gần đây. Cần làm mượt số đếm và kiểm soát bot, spam, chiến dịch bất thường hoặc hiệu ứng vị trí. Một item nhiều click do được đặt ở vị trí đầu không nhất thiết có relevance thật cao.

### 2.6. Candidate từ nhiều nguồn

Giả sử retrieval tạo:

- 300 item từ collaborative model.
- 250 item từ content model.
- 100 item từ popularity.
- 150 item từ session model.

Sau khi hợp nhất có thể ít hơn 800 item vì các nguồn có item trùng nhau. Lưu source flags hoặc source ranks giúp ranker biết candidate được tìm thấy bằng cách nào.

Có thể cấp ngân sách candidate theo nguồn, ví dụ bảo đảm một lượng candidate từ long-tail hoặc item mới. Phân bổ này cần kiểm tra bằng candidate recall, relevance và fairness, tránh quota cứng làm giảm chất lượng không cần thiết.

## 3. Ranking: xếp hạng candidate

### 3.1. Vai trò

Ranking nhận user, context và candidate set. Với mỗi cặp user-item hoặc mỗi candidate trong context, ranker tính điểm phù hợp với mục tiêu đã chọn.

Ví dụ, candidate generator trả 500 sản phẩm. Ranker có thể dùng:

- Retrieval score.
- Lịch sử user với category/brand.
- Độ phổ biến và freshness của item.
- Giá và mức giảm giá.
- Khoảng cách hoặc availability.
- Tần suất user đã xem item tương tự.
- Context như thời điểm, thiết bị, session.
- Tương tác giữa các feature, chẳng hạn category match × user preference.

Ranker sau đó sắp xếp giảm dần theo score hoặc utility.

### 3.2. Feature groups

| Nhóm feature | Ví dụ | Câu hỏi mô tả |
| --- | --- | --- |
| User | Sở thích category, mức giá thường mua, hoạt động gần đây | User thường quan tâm điều gì? |
| Item | Category, giá, rating, tuổi item, inventory | Item có đặc điểm gì? |
| User-item | Similarity, lịch sử tương tác, khoảng cách giá | Item có phù hợp với user cụ thể không? |
| Context | Giờ, ngày, thiết bị, vị trí, session | Nhu cầu hiện tại là gì? |
| Retrieval | Source, source rank, embedding score | Vì sao item được đưa vào candidate set? |
| Business | Margin, availability, policy eligibility | Item có thể và nên được phục vụ không? |

Feature phải được tính tại thời điểm request bằng thông tin đã có. Dùng conversion hoặc rating phát sinh sau impression để tạo feature sẽ gây leakage.

### 3.3. Ranking score và mục tiêu tối ưu

Ranker có thể dự đoán:

- Xác suất click.
- Xác suất mua.
- Xác suất xem đủ nội dung.
- Expected revenue hoặc expected value.
- Một relevance score tổng hợp.

Mục tiêu phải khớp với sản phẩm. Tối ưu click có thể tăng clickbait; tối ưu revenue có thể giảm diversity; tối ưu watch time có thể ưu tiên nội dung dài. Có thể dùng utility có trọng số hoặc multi-objective evaluation, nhưng trọng số cần được xác định rõ.

### 3.4. Pointwise ranking

Pointwise xem mỗi cặp user-item như một ví dụ dự đoán độc lập:

\[
\hat y_{ui}=f(\mathbf x_{ui}).
\]

Ví dụ, logistic regression dự đoán xác suất click của candidate. Sau đó xếp hạng theo xác suất.

Ưu điểm:
- Dễ xây dựng bằng các classifier/regressor thông thường.
- Dễ hiểu nhãn và metric.
- Có thể tái sử dụng pipeline classification.

Hạn chế:
- Không trực tiếp tối ưu thứ tự tương đối trong danh sách.
- Negative sampling và tỷ lệ hiển thị có thể làm calibration sai.
- Xác suất click phụ thuộc exposure và position.

### 3.5. Pairwise ranking

Pairwise học rằng item liên quan nên xếp trên item không liên quan cho cùng user hoặc request:

\[
f(u,i^+)>f(u,i^-).
\]

Ví dụ, một cặp positive/negative được tạo từ impression log: item được click so với item đã hiển thị nhưng không click. Mô hình tối ưu thứ tự cặp, thường bằng logistic pairwise loss hoặc margin loss.

Pairwise phù hợp khi thứ tự tương đối quan trọng. Cần tạo cặp từ cùng ngữ cảnh và xử lý position/exposure bias; không nên coi mọi item không click trong catalog là negative.

### 3.6. Listwise ranking

Listwise xem toàn bộ danh sách candidate cho một request và tối ưu mục tiêu cấp danh sách, ví dụ NDCG hoặc một surrogate của ranking metric.

Ưu điểm là gần với mục tiêu hiển thị top-K. Hạn chế là triển khai, batch construction và tối ưu phức tạp hơn; chất lượng nhãn theo list cũng cần được xác định.

## 4. Vì sao candidate recall đặt giới hạn cho ranking?

### 4.1. Định nghĩa candidate recall

Giả sử với user $u$, tập item relevant trong test là $R_u$. Candidate generator trả về tập $C_u$ có tối đa M item.

Candidate recall:

\[
Recall_{\mathrm{cand}}@M
=
\frac{|C_u\cap R_u|}{|R_u|}.
\]

Có thể lấy trung bình theo user hoặc tính micro trên toàn bộ relevant interactions; cần ghi rõ cách tổng hợp.

Metric này đo bao nhiêu item relevant còn hiện diện sau retrieval.

### 4.2. Ranker không thể phục hồi item đã bị bỏ

Ranker chỉ sắp xếp các item trong $C_u$. Nếu item relevant không thuộc $C_u$, nó không thể xuất hiện trong top-K cuối.

Với cùng tập relevant và quy tắc đánh giá:

\[
Recall_{\mathrm{final}}@K
\le
Recall_{\mathrm{cand}}@M
\qquad (K\le M).
\]

Đây là giới hạn cấu trúc của pipeline hai tầng. Ranker có thể cải thiện thứ tự và đưa relevant items có sẵn lên đầu, nhưng không thể vượt candidate recall nếu không bổ sung candidate mới ở bước sau.

### 4.3. Ví dụ số

Một user có 20 item relevant trong test:

- Candidate generator lấy 500 item.
- Trong 500 item đó có 15 item relevant.
- Ranker chọn top 10 và đưa được 8 item relevant lên đầu.

Khi đó:

\[
Recall_{\mathrm{cand}}@500=15/20=0{,}75.
\]

\[
Recall_{\mathrm{final}}@10=8/20=0{,}40.
\]

Ranker đã sắp xếp 8 trong 15 item relevant có mặt vào top 10, nhưng 5 item relevant bị retrieval bỏ sót không thể được phục hồi.

Nếu cải thiện candidate recall từ 0,75 lên 0,90, ranker có thêm cơ hội đưa item liên quan lên đầu. Nhưng nếu ranker không phân biệt tốt, final NDCG/Recall vẫn có thể thấp.

### 4.4. Chẩn đoán tầng nào đang yếu

- Candidate recall thấp: cải thiện retrieval sources, embedding, index, M, filtering hoặc coverage.
- Candidate recall cao nhưng NDCG thấp: ranker hoặc ranking features chưa tốt.
- Offline metrics tốt nhưng online kém: kiểm tra exposure bias, freshness, serving mismatch, latency, eligibility và user behavior.
- Recall cao nhưng queue candidate quá lớn: cân bằng M với chi phí ranker và latency.

Không nên cố sửa mọi vấn đề bằng cách tăng độ phức tạp của ranker.

## 5. Chọn kích thước candidate set M

### 5.1. M lớn và M nhỏ

Tăng M thường làm candidate recall tăng hoặc giữ nguyên, nhưng:

- Ranker phải tính nhiều feature hơn.
- Latency tăng.
- Memory và network payload tăng.
- Có thể thêm nhiều candidate chất lượng thấp.
- Post-processing phức tạp hơn.

Giảm M thường nhanh hơn, nhưng nguy cơ bỏ sót item liên quan tăng.

### 5.2. Đường cong recall-latency

Có thể đo candidate recall và thời gian truy xuất ở nhiều M:

| Candidate size M | Candidate Recall | Retrieval latency (minh họa) |
| ---: | ---: | ---: |
| 100 | 0,55 | 4 ms |
| 300 | 0,72 | 7 ms |
| 500 | 0,81 | 10 ms |
| 1.000 | 0,89 | 18 ms |
| 2.000 | 0,94 | 35 ms |

Số liệu chỉ minh họa trade-off. Chọn M ở vùng mà lợi ích recall tăng thêm xứng đáng với chi phí latency và ranking.

### 5.3. M có thể khác theo request

Một số request có lịch sử phong phú, nguồn retrieval đa dạng; request khác là user mới hoặc session ngắn. Có thể điều chỉnh M theo:

- User activity và độ dài lịch sử.
- Số candidate từ từng nguồn.
- Latency budget còn lại.
- Độ lớn catalog theo khu vực.
- Mức độ quan trọng của request.

Adaptive M cần được kiểm thử để tránh một nhóm user luôn nhận candidate ít hơn hoặc chất lượng kém hơn.

## 6. Hợp nhất, deduplicate và lọc candidate

### 6.1. Merge nhiều nguồn

Một item có thể xuất hiện trong nhiều nguồn. Khi merge, nên giữ:

- Item ID.
- Retrieval score theo từng nguồn.
- Source flags.
- Source rank.
- Thời điểm candidate được tạo.
- Phiên bản retrieval model/index.

Không nên chỉ giữ score cao nhất rồi bỏ hết thông tin nguồn nếu ranker có thể học rằng candidate xuất hiện từ nhiều nguồn là một tín hiệu hữu ích.

### 6.2. Deduplication

Deduplicate theo item ID hoặc entity ID phù hợp. Một sản phẩm có nhiều biến thể, một bài viết có nhiều URL hoặc một video có nhiều phiên bản có thể cần quy tắc canonicalization.

Nếu deduplicate sau ranking, cùng một item có thể chiếm nhiều vị trí và làm giảm diversity. Thường nên loại trùng trước ranker và kiểm tra lại sau re-ranking.

### 6.3. Eligibility filters

Một số điều kiện là bắt buộc:

- Item đã hết hàng.
- Nội dung đã bị gỡ.
- User không đủ điều kiện xem.
- Item bị chặn theo vùng hoặc policy.
- Item đã mua nếu không muốn gợi ý lại.

Có thể lọc sớm các điều kiện rẻ và ổn định trước ranking. Với điều kiện thay đổi nhanh như inventory, cần kiểm tra lại trước khi trả kết quả để tránh serving item không còn khả dụng.

### 6.4. Hard filter và soft preference

Hard filter loại item không được phép hoặc không thể phục vụ. Soft preference chỉ làm item hấp dẫn hơn hoặc kém hơn.

Ví dụ, «không hiển thị nội dung bị chặn theo độ tuổi» là hard filter; «ưu tiên category người dùng thường xem» là tín hiệu ranking. Không biến sở thích mềm thành hard filter quá sớm vì có thể loại bỏ khám phá hữu ích.

## 7. Huấn luyện ranker từ impression logs

### 7.1. Impression là gì?

Impression là một item đã thực sự được hiển thị cho user trong một request, cùng vị trí và thời điểm. Impression log có thể chứa:

- User/request ID.
- Item ID.
- Candidate source.
- Vị trí hiển thị.
- Retrieval score.
- Ranking score và model version.
- Click, dwell, purchase hoặc outcome sau impression.
- Context và timestamp.

Nếu chỉ ghi click mà không ghi item đã hiển thị, ta không biết những item không click có cơ hội được xem hay không.

### 7.2. Negative samples phải có ý nghĩa

Một item chưa xuất hiện trong lịch sử không tự động là negative. Có thể user chưa từng được hiển thị item đó.

Trong pointwise ranking, negative thường được lấy từ item đã được hiển thị nhưng không click, theo một cửa sổ quan sát và quy tắc nhãn cụ thể. Tuy nhiên, không click vẫn có thể do vị trí thấp, thiếu chú ý hoặc chưa đủ thời gian.

Cần ghi nhận exposure và position, đồng thời cân nhắc propensity weighting hoặc thiết kế exploration khi đánh giá thiên lệch.

### 7.3. Positive labels và delayed outcomes

Click có thể đến ngay, nhưng purchase hoặc subscription có thể đến sau nhiều giờ/ngày. Cần định nghĩa conversion window và chờ đủ thời gian trước khi đóng nhãn.

Nếu lấy các impression mới nhất nhưng chưa đủ thời gian chuyển đổi làm negative, nhãn sẽ sai lệch. Nên loại các ví dụ chưa trưởng thành hoặc dùng quy tắc censoring phù hợp.

### 7.4. Position bias

Item ở vị trí đầu thường có xác suất được click cao hơn item ở cuối, ngay cả khi relevance tương đương.

Nếu ranker học trực tiếp click mà không xem vị trí/exposure, nó có thể học lại chính sách cũ thay vì relevance. Có thể giảm bias bằng:

- Randomized exploration hoặc swap vị trí trong một tỷ lệ traffic.
- Position features khi mục tiêu là dự đoán click trong chính layout đó.
- Inverse propensity weighting nếu propensity được ước lượng đáng tin.
- Counterfactual evaluation với logging policy và support phù hợp.

Không dùng click log như nhãn relevance hoàn hảo.

### 7.5. Candidate generation và training-serving mismatch

Ranker nên được huấn luyện trên candidate có phân phối gần với candidate lúc serving. Nếu train trên random negatives dễ phân biệt nhưng production candidate toàn item khó, ranker có thể thất bại.

Một quy trình tốt:

1. Tạo candidate bằng phiên bản retrieval gần với serving.
2. Ghi impression và candidate source.
3. Tạo positive/negative từ impression logs theo quy tắc rõ.
4. Tính feature đúng thời điểm impression.
5. Chia train/validation/test theo thời gian hoặc request/user phù hợp.
6. Đánh giá lại trên candidate được tạo bởi pipeline serving.

## 8. Chọn mô hình ranking

### 8.1. Logistic regression

Dùng cho pointwise click/conversion prediction. Ưu điểm là nhanh, baseline rõ và dễ kiểm tra feature. Hạn chế là tương tác phi tuyến cần được tạo feature hoặc mô hình hóa thêm.

### 8.2. Gradient boosted trees

Các mô hình cây tăng cường như gradient boosting thường xử lý tốt feature hỗn hợp, ngưỡng và tương tác. Cần kiểm soát overfitting, latency và khả năng phục vụ.

### 8.3. Neural ranking

Neural ranker có thể kết hợp embedding, sequence/session signals và feature tương tác. Đổi lại, chi phí training/serving và độ phức tạp tăng. Cần đảm bảo feature online có thể tính được với latency phù hợp.

### 8.4. Learning-to-rank objective

Có thể chọn pointwise, pairwise hoặc listwise tùy nhãn và mục tiêu. Ví dụ:

- Pointwise: dự đoán click probability.
- Pairwise: item được click phải xếp trên item không click trong cùng request.
- Listwise: tối ưu thứ tự cả danh sách theo NDCG hoặc surrogate.

Không có objective nào luôn tốt nhất. Cần đánh giá offline theo ranking metrics và online theo mục tiêu sản phẩm.

## 9. Re-ranking và business constraints

### 9.1. Ranking score chưa phải danh sách cuối

Sau ranker, hệ thống có thể cần điều chỉnh:

- Giới hạn số item cùng category.
- Đảm bảo diversity hoặc novelty.
- Giới hạn item từ cùng seller/creator.
- Loại item vừa hết hàng.
- Đảm bảo policy, age, locale và quyền truy cập.
- Đưa một số nội dung bắt buộc vào vị trí phù hợp.

Đây là re-ranking hoặc constrained ranking. Nó có thể thay đổi thứ tự do ranker tạo ra, nên phải đánh giá cả danh sách cuối.

### 9.2. Diversity

Nếu top 20 đều là biến thể gần giống nhau của cùng sản phẩm, relevance riêng lẻ có thể cao nhưng trải nghiệm danh sách kém.

Có thể thêm diversity bằng:
- MMR (Maximal Marginal Relevance).
- Quota category/seller.
- Penalize similarity giữa các item đã chọn.
- Ràng buộc số item từ cùng nguồn.

Cần cân bằng diversity và relevance; đa dạng quá mức có thể đưa item không phù hợp lên đầu.

### 9.3. Fairness và exposure allocation

Ranking quyết định item/creator/seller nào được nhiều lượt hiển thị. Cần theo dõi phân phối exposure giữa nhóm, đặc biệt khi mục tiêu có yêu cầu công bằng hoặc hỗ trợ nhà cung cấp mới.

Fairness không thể được bảo đảm chỉ bằng một metric relevance. Cần xác định nhóm liên quan, mục tiêu exposure, ràng buộc hợp lệ và đánh giá tác động.

## 10. Đánh giá riêng hai tầng

### 10.1. Candidate generation metrics

Các metric thường dùng:

- Recall@M: tỷ lệ item relevant xuất hiện trong candidate set.
- Candidate coverage: tỷ lệ user/request có đủ candidate.
- Catalog coverage: tỷ lệ catalog được truy xuất.
- Source contribution: mỗi nguồn đóng góp bao nhiêu relevant candidate.
- Retrieval latency và index freshness.

Có thể báo micro recall theo interaction hoặc macro recall theo user. Macro giúp mỗi user có trọng số tương đương; micro bị chi phối bởi user hoạt động nhiều. Chọn cách tổng hợp theo mục tiêu.

### 10.2. Ranking metrics

Trên candidate set cố định:

- Precision@K.
- Recall@K.
- MAP@K.
- NDCG@K.
- MRR nếu quan tâm vị trí của kết quả liên quan đầu tiên.
- Expected utility/revenue nếu nhãn và giá trị phù hợp.

NDCG đánh trọng số vị trí: item relevant ở vị trí đầu đóng góp nhiều hơn item ở cuối. Cần định nghĩa relevance grades, chẳng hạn click=1, purchase=3, hoặc một thang khác đã xác định trước.

### 10.3. Đánh giá end-to-end

Cuối cùng, đánh giá danh sách sau khi merge, filter, ranking và re-ranking:

- Final Recall@K và NDCG@K.
- Coverage và diversity.
- Availability/eligibility violation rate.
- Latency end-to-end.
- Click/conversion hoặc utility.
- Kết quả theo cohort, platform và nhóm item.

Metric riêng từng tầng giúp chẩn đoán; metric end-to-end cho biết người dùng thực sự nhận được gì.

### 10.4. Candidate recall và ranking metric phải dùng cùng định nghĩa relevant

Nếu candidate recall dùng «purchase trong 7 ngày» nhưng ranking NDCG dùng «click trong phiên», hai tầng đang tối ưu các mục tiêu khác nhau. Có thể cố ý dùng mục tiêu đa tín hiệu, nhưng phải ghi rõ.

Candidate evaluation và ranking evaluation cũng cần cùng candidate eligibility, cùng time window và cùng tập test để so sánh có ý nghĩa.

## 11. Chia dữ liệu và tránh leakage

### 11.1. Temporal split

Với recommender, tương tác có thứ tự thời gian. Nên mô phỏng tương lai:

1. Train trên interactions trước thời điểm T1.
2. Validation trên giai đoạn T1–T2.
3. Test trên giai đoạn sau T2.
4. Tại mỗi request, chỉ dùng lịch sử user có trước timestamp đó.

Random split theo từng hàng có thể để tương tác tương lai của user nằm trong train trong khi tương tác cũ nằm trong test.

### 11.2. Feature leakage

Không dùng:
- Purchase phát sinh sau impression.
- Rating được gửi sau thời điểm recommendation.
- Popularity count tính bằng toàn bộ tương lai.
- Item metadata chỉ được cập nhật sau thời điểm dự đoán.
- Ranking outcome để tạo retrieval feature.

Mọi feature phải được snapshot theo thời điểm request hoặc tính bằng dữ liệu trước request.

### 11.3. Test set và model selection

Candidate source, M, ranker features, hyperparameters, threshold và re-ranking constraints cần được chọn bằng train/validation hoặc cross-validation thích hợp. Test chỉ dùng sau khi pipeline được đóng băng.

Nếu thử nhiều cấu hình trên test rồi chọn cấu hình tốt nhất, test không còn là đánh giá độc lập.

## 12. Latency và vận hành

### 12.1. Latency budget theo tầng

End-to-end latency gồm:
- Lấy user/session context.
- Query nhiều candidate sources.
- Merge/deduplicate/filter.
- Tính ranker features.
- Ranking.
- Re-ranking và final checks.
- Network/serialization.

Mỗi tầng cần có timeout và fallback. Một candidate source chậm không nên làm request treo vô hạn nếu các nguồn khác đã đủ candidate.

### 12.2. ANN và đánh đổi recall-latency

Approximate nearest neighbor tăng tốc tìm embedding gần trong catalog lớn nhưng có thể bỏ sót một số nearest neighbors thật.

Cần đánh giá:
- ANN recall so với exact search trên sample.
- Query latency p50/p95/p99.
- Index build/update time.
- Memory.
- Freshness của item embeddings.
- Chất lượng candidate recall end-to-end.

Tăng tốc ANN mà làm candidate recall giảm mạnh có thể khiến final ranking xấu đi.

### 12.3. Fallback

Nếu retrieval source lỗi hoặc timeout:
- Dùng các nguồn còn lại.
- Fallback popularity/trending phù hợp context.
- Trả danh sách rỗng hoặc ít hơn nếu không có item đủ điều kiện.
- Không bỏ qua hard filters chỉ để lấp đầy danh sách.

Fallback phải được log để phân biệt chất lượng mô hình bình thường với chất lượng khi degraded.

## 13. Ví dụ Python: candidate generation bằng vector retrieval

Ví dụ dùng vector user và item giả lập. Trong hệ thống thực, các vector này được học từ tương tác hoặc nội dung. Để dễ theo dõi, ví dụ dùng exact dot-product search; catalog lớn có thể thay bằng ANN index.

~~~python
import numpy as np

rng = np.random.default_rng(42)

n_users = 300
n_items = 500
embedding_dim = 16
candidate_size = 50

user_vectors = rng.normal(
    size=(n_users, embedding_dim)
)
item_vectors = rng.normal(
    size=(n_items, embedding_dim)
)

# Normalize vectors so dot product is cosine similarity.
user_vectors /= np.linalg.norm(
    user_vectors, axis=1, keepdims=True
)
item_vectors /= np.linalg.norm(
    item_vectors, axis=1, keepdims=True
)

def retrieve_candidates(user_id, item_matrix, user_matrix, k=50):
    scores = item_matrix @ user_matrix[user_id]
    k = min(k, len(scores))

    # Stable descending order for deterministic tie handling.
    candidate_ids = np.argsort(-scores, kind="stable")[:k]
    return candidate_ids, scores[candidate_ids]

candidate_ids, retrieval_scores = retrieve_candidates(
    user_id=0,
    item_matrix=item_vectors,
    user_matrix=user_vectors,
    k=candidate_size,
)

print("Candidate count:", len(candidate_ids))
print("Top candidate IDs:", candidate_ids[:10])
print("Top retrieval scores:", retrieval_scores[:10])
~~~

Candidate generator trả item IDs và retrieval scores. Ở đây retrieval score là cosine similarity vì vector đã được chuẩn hóa. Score này không phải xác suất click.

## 14. Ví dụ Python: tạo impression candidates và huấn luyện ranker

Đoạn ví dụ tạo candidate cho mỗi user, sau đó mô phỏng item được hiển thị và click. Trong dữ liệu thật, nhãn ranker nên lấy từ impression logs có timestamp, position và exposure rõ ràng.

~~~python
import numpy as np
import pandas as pd

from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

rng = np.random.default_rng(7)

n_users = 300
n_items = 500
dim = 16
M = 50

users = rng.normal(size=(n_users, dim))
items = rng.normal(size=(n_items, dim))

users /= np.linalg.norm(users, axis=1, keepdims=True)
items /= np.linalg.norm(items, axis=1, keepdims=True)

affinity = users @ items.T
item_popularity = rng.normal(size=n_items)
item_freshness = rng.uniform(size=n_items)

rows = []

for user_id in range(n_users):
    retrieval_score = affinity[user_id] + rng.normal(
        scale=0.08,
        size=n_items,
    )

    candidates = np.argsort(
        -retrieval_score,
        kind="stable",
    )[:M]

    # A simulated future relevance utility for evaluation.
    utility = (
        1.4 * affinity[user_id]
        + 0.6 * item_popularity
        + 0.25 * item_freshness
    )

    # Simulated click probability for exposed candidates.
    click_probability = 1.0 / (
        1.0 + np.exp(-(utility[candidates] - 0.8))
    )
    clicked = rng.binomial(1, click_probability)

    for item_id, click in zip(candidates, clicked):
        rows.append({
            "user_id": user_id,
            "item_id": int(item_id),
            "retrieval_score": float(retrieval_score[item_id]),
            "popularity": float(item_popularity[item_id]),
            "freshness": float(item_freshness[item_id]),
            "clicked": int(click),
            "utility": float(utility[item_id]),
        })

impressions = pd.DataFrame(rows)
print(impressions.head())
print("Impression rows:", len(impressions))
~~~

Ở đây mọi candidate được giả định đã hiển thị, vì vậy click=0 là một impression không click trong mô phỏng. Không dùng item ngoài candidate set làm negative mặc định. Utility được giữ để đánh giá mô phỏng, không đưa vào feature ranker vì nó không có sẵn trong serving.

### 14.1. Chia theo user và huấn luyện pointwise ranker

~~~python
feature_columns = [
    "retrieval_score",
    "popularity",
    "freshness",
]

splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.25,
    random_state=42,
)

train_idx, test_idx = next(
    splitter.split(
        impressions[feature_columns],
        impressions["clicked"],
        groups=impressions["user_id"],
    )
)

train_data = impressions.iloc[train_idx].copy()
test_data = impressions.iloc[test_idx].copy()

ranker = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)

ranker.fit(
    train_data[feature_columns],
    train_data["clicked"],
)

test_data["rank_score"] = ranker.predict_proba(
    test_data[feature_columns]
)[:, 1]

print("Training rows:", len(train_data))
print("Test rows:", len(test_data))
~~~

Group split bảo đảm candidate impressions của cùng một user không bị chia vào cả train và test. Đây là minh họa tổng quát hóa sang user chưa thấy; trong ứng dụng dự đoán tương lai, cần ưu tiên temporal split và chỉ dùng feature có sẵn trước timestamp.

## 15. Ví dụ Python: đo candidate recall và ranking NDCG

Candidate recall được tính trước ranker, dùng top-10 item theo utility mô phỏng làm tập relevant. NDCG được tính trên candidate set bằng click labels trong các impression test.

~~~python
from sklearn.metrics import ndcg_score

def candidate_recall_for_user(user_id, candidate_ids, utility_matrix, relevant_k=10):
    relevant = np.argsort(
        -utility_matrix[user_id],
        kind="stable",
    )[:relevant_k]

    return len(set(candidate_ids).intersection(relevant)) / len(relevant)


# Reconstruct the same simulated utility used above.
utility_matrix = (
    1.4 * affinity
    + 0.6 * item_popularity[None, :]
    + 0.25 * item_freshness[None, :]
)

test_users = sorted(test_data["user_id"].unique())
candidate_recalls = []

for user_id in test_users:
    candidate_ids = impressions.loc[
        impressions["user_id"] == user_id,
        "item_id",
    ].to_numpy()

    candidate_recalls.append(
        candidate_recall_for_user(
            user_id,
            candidate_ids,
            utility_matrix,
            relevant_k=10,
        )
    )

print("Mean candidate Recall@50:", np.mean(candidate_recalls))


def mean_ndcg_at_k(frame, score_column, k=10):
    values = []

    for _, group in frame.groupby("user_id"):
        if len(group) < k:
            continue

        relevance = group["clicked"].to_numpy()
        scores = group[score_column].to_numpy()

        values.append(
            ndcg_score(
                [relevance],
                [scores],
                k=k,
            )
        )

    return float(np.mean(values)) if values else np.nan


test_data["retrieval_order_score"] = test_data["retrieval_score"]

print(
    "NDCG@10 retrieval order:",
    mean_ndcg_at_k(
        test_data,
        "retrieval_order_score",
        k=10,
    ),
)
print(
    "NDCG@10 after ranker:",
    mean_ndcg_at_k(
        test_data,
        "rank_score",
        k=10,
    ),
)
~~~

Candidate recall và NDCG trả lời hai câu hỏi khác nhau. Candidate recall đo item relevant có vào tập ứng viên không; NDCG đo thứ tự của candidate đã có. Trong thực tế, relevance labels cần được xác định theo mục tiêu và cửa sổ thời gian thống nhất, không dùng utility mô phỏng.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ tối ưu ranker mà candidate recall thấp | Item liên quan đã bị loại không thể xuất hiện | Đo và cải thiện retrieval trước |
| Candidate set quá nhỏ | Bỏ sót nhiều item tốt | Đo recall-latency theo M |
| Candidate set quá lớn | Ranker chậm, feature cost cao | Chọn M theo latency budget và lợi ích recall |
| Chỉ dùng một candidate source | Coverage thấp, phụ thuộc một tín hiệu | Kết hợp retrieval sources và log source |
| Không deduplicate | Một item chiếm nhiều vị trí | Merge theo canonical item ID |
| Dùng score retrieval như xác suất click | Diễn giải sai thang điểm | Calibration hoặc dùng score như ranking feature |
| Dùng item chưa hiển thị làm negative | Tạo false negatives | Ưu tiên impression logs và ghi exposure |
| Bỏ qua position bias | Ranker học lại thứ tự cũ | Logging position, exploration hoặc propensity methods |
| Dùng outcome tương lai làm feature | Data leakage | Snapshot feature tại thời điểm request |
| Random split theo hàng | Lịch sử tương lai lọt vào train | Temporal/group split theo kịch bản |
| Đánh giá ranker trên candidate khác serving | Offline-online mismatch | Dùng cùng retrieval pipeline hoặc mô phỏng đúng serving |
| Chỉ báo NDCG, không báo candidate recall | Không biết retrieval đang giới hạn kết quả | Báo metric riêng từng tầng và end-to-end |
| Lọc sau ranking mà không refill | Danh sách cuối thiếu item | Eligibility filter và re-ranking có refill phù hợp |
| Chỉ tối ưu click | Có thể tăng click nhưng giảm conversion/utility | Chọn objective và guardrails theo mục tiêu sản phẩm |
| Không đo p95/p99 latency | Tail latency vượt SLA | Đo latency từng tầng và end-to-end |

## 17. Bài tập tự kiểm tra

### Bài 1. Phân biệt hai tầng

Một hệ thống tìm 1.000 item từ catalog 2 triệu sản phẩm rồi chấm điểm chi tiết để lấy 20 item.

**Câu hỏi:** Bước nào là candidate generation và bước nào là ranking?

**Tự đối chiếu:** Tìm 1.000 item là candidate generation; chấm điểm và sắp xếp để chọn 20 item là ranking.

### Bài 2. Giới hạn candidate recall

Có 10 item relevant. Candidate generator chỉ trả về 7 item trong số đó.

**Câu hỏi:** Candidate recall là bao nhiêu? Ranker có thể đạt recall cuối 100% không?

**Tự đối chiếu:** Candidate recall là 7/10 = 70%. Ranker không thể đạt recall 100% nếu chỉ xếp hạng tập candidate này.

### Bài 3. Chọn M

Tăng M từ 200 lên 800 làm candidate recall tăng từ 0,70 lên 0,90 nhưng latency tăng gấp ba.

**Câu hỏi:** Có nên mặc định chọn M=800?

**Tự đối chiếu:** Không. Cần xem latency budget, lợi ích recall, chi phí ranker và metric end-to-end. Chọn điểm cân bằng theo yêu cầu sản phẩm.

### Bài 4. Negative sampling

Một item không xuất hiện trong lịch sử user và cũng chưa từng được hiển thị.

**Câu hỏi:** Có nên gán nhãn click=0 cho item đó trong ranker training?

**Tự đối chiếu:** Không nên mặc định. Không có exposure thì không click không phải bằng chứng user không quan tâm. Cần impression logs hoặc sampling strategy có kiểm soát.

### Bài 5. Position bias

Item A được hiển thị ở vị trí đầu và item B ở vị trí cuối. A có nhiều click hơn.

**Câu hỏi:** Có thể kết luận A relevant hơn B không?

**Tự đối chiếu:** Chưa. Vị trí hiển thị ảnh hưởng xác suất click. Cần xử lý position bias hoặc có thử nghiệm vị trí phù hợp.

### Bài 6. Candidate source

User mới chưa có lịch sử tương tác nhưng item có metadata đầy đủ.

**Câu hỏi:** Nguồn candidate nào có thể giúp?

**Tự đối chiếu:** Content-based retrieval, popularity/trending và contextual sources. CF thuần túy có thể thiếu tín hiệu cho user mới.

### Bài 7. Chọn metric

Candidate generator trả 500 item; ranker hiển thị 10 item.

**Câu hỏi:** Nên dùng metric nào cho từng tầng?

**Tự đối chiếu:** Candidate generation dùng Recall@500 và coverage; ranking dùng NDCG@10, Precision@10 hoặc utility@10. Báo cả metric end-to-end.

### Bài 8. Temporal leakage

Một purchase xảy ra sau impression nhưng được đưa vào feature ranker cho chính impression đó.

**Câu hỏi:** Đây là lỗi gì?

**Tự đối chiếu:** Data leakage. Feature phải chỉ chứa thông tin có trước hoặc tại thời điểm request.

### Bài 9. Candidate overlap

Cùng một item xuất hiện từ collaborative, content và popularity retrieval.

**Câu hỏi:** Khi merge cần giữ thông tin nào?

**Tự đối chiếu:** Deduplicate item nhưng nên giữ source flags/ranks/scores để ranker và phân tích biết item được tìm thấy từ những nguồn nào.

### Bài 10. Offline-online mismatch

Ranker có NDCG cao trên random candidate negatives nhưng kém khi chạy với candidate từ retrieval thật.

**Câu hỏi:** Nguyên nhân có thể là gì?

**Tự đối chiếu:** Candidate training distribution khác serving distribution; negative quá dễ hoặc feature/exposure không khớp. Cần huấn luyện và đánh giá trên candidate được sinh gần với serving.

### Bài 11. Re-ranking

Ranker đưa 10 sản phẩm cùng một category lên đầu, nhưng mục tiêu sản phẩm yêu cầu danh sách đa dạng.

**Câu hỏi:** Tầng nào có thể áp dụng diversity constraint?

**Tự đối chiếu:** Re-ranking sau ranker, ví dụ MMR hoặc quota category. Cần đo lại relevance và diversity trên danh sách cuối.

## 18. Checklist triển khai candidate generation và ranking

- [ ] Xác định mục tiêu sản phẩm: click, purchase, watch time, relevance hay utility.
- [ ] Định nghĩa relevant labels và cửa sổ thời gian.
- [ ] Xác định catalog eligible tại thời điểm request.
- [ ] Thiết kế nhiều candidate sources phù hợp.
- [ ] Đo candidate Recall@M, coverage và source contribution.
- [ ] Chọn M theo recall-latency trade-off.
- [ ] Merge, canonicalize và deduplicate item IDs.
- [ ] Giữ source flags, source ranks và retrieval scores.
- [ ] Áp dụng hard eligibility filters và kiểm tra lại điều kiện động.
- [ ] Xây dựng user, item, interaction, context và retrieval features.
- [ ] Chỉ dùng feature có sẵn tại thời điểm request.
- [ ] Huấn luyện ranker trên impression logs có exposure và position.
- [ ] Xử lý negative sampling, delayed labels và position bias.
- [ ] Chọn pointwise/pairwise/listwise theo mục tiêu.
- [ ] Đánh giá ranking trên cùng candidate pipeline như serving.
- [ ] Báo candidate recall, NDCG/Precision/Recall@K và metric end-to-end.
- [ ] Chia dữ liệu theo thời gian hoặc group phù hợp.
- [ ] Đo latency p50/p95/p99, memory, index freshness và fallback.
- [ ] Kiểm tra diversity, fairness, availability và business constraints.
- [ ] Giữ test độc lập sau khi đóng băng pipeline.

## Ghi nhớ

Candidate generation truy xuất một tập nhỏ từ catalog lớn và thường ưu tiên recall cùng tốc độ. Ranking dùng feature phong phú hơn để xếp thứ tự candidate theo relevance hoặc utility. Hai tầng có mục tiêu và metric khác nhau: Recall@M, coverage và latency cho retrieval; NDCG@K, Precision@K, MAP@K hoặc utility cho ranking.

Candidate recall đặt giới hạn cấu trúc cho kết quả cuối: ranker không thể đưa item đã bị retrieval bỏ sót vào danh sách. Vì vậy, hãy đo từng tầng riêng và đánh giá end-to-end sau merge, filtering và re-ranking. Impression logs cần ghi exposure, position, timestamp và outcome để tạo nhãn có ý nghĩa; item chưa được hiển thị không tự động là negative.

Một pipeline đáng tin cậy dùng feature đúng thời điểm, split theo thời gian phù hợp, huấn luyện ranker trên candidate gần với serving, và chọn kích thước M theo trade-off recall-latency. Chất lượng cuối còn phụ thuộc eligibility, diversity, freshness, fairness và độ ổn định khi triển khai.

