# Đánh giá precision-at-k, recall-at-k, NDCG và độ phủ

## 1. Vì sao cần đánh giá hệ gợi ý theo thứ hạng?

Một nền tảng học trực tuyến có thể tạo danh sách 10 khóa học cho mỗi người dùng. Người học thường chỉ xem vài vị trí đầu, nên một hệ thống đưa đúng khóa học lên đầu có giá trị hơn hệ thống đặt khóa học đó ở cuối danh sách. Chỉ đo xem mô hình có dự đoán đúng một tương tác hay không sẽ bỏ qua thứ tự hiển thị và số lượng gợi ý mà người dùng thực sự nhìn thấy.

**Recommender evaluation (đánh giá hệ gợi ý)** đo chất lượng danh sách được xếp hạng theo mục tiêu sản phẩm. Các metric phổ biến gồm:

- **Precision@K:** trong K vị trí đầu, tỷ lệ item có liên quan là bao nhiêu?
- **Recall@K:** trong tất cả item có liên quan của người dùng ở tập đánh giá, hệ thống tìm được bao nhiêu?
- **NDCG@K:** item có liên quan được đặt ở vị trí tốt đến mức nào, có xét mức độ liên quan?
- **Coverage (độ phủ):** hệ thống có đưa ra gợi ý cho bao nhiêu người dùng và khai thác được bao nhiêu item trong catalog?

Các metric này trả lời những câu hỏi khác nhau. Precision cao chưa chắc Recall cao; Recall cao có thể đi cùng danh sách dài hoặc ít chính xác; NDCG chú ý thứ tự; Coverage phản ánh phạm vi item/user được phục vụ. Không có một metric duy nhất đại diện đầy đủ cho chất lượng recommender.

Trong module **AI_MACHINE_LEARNING**, người học cần chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào cách đánh giá ranking top-K, thiết kế tập đánh giá không rò rỉ thông tin và đọc kết quả theo nhu cầu vận hành.

Sau bài học, người học có thể:

1. Xác định relevance, candidate set, cutoff thời gian và đơn vị đánh giá.
2. Tính Precision@K và Recall@K từ danh sách item đã xếp hạng.
3. Tính Average Precision@K, MAP@K và NDCG@K.
4. Phân biệt metric ở cấp user với cách tổng hợp macro và micro.
5. Tính catalog coverage, user coverage và hiểu giới hạn của từng loại độ phủ.
6. Đánh giá diversity, novelty và trade-off với relevance.
7. Thiết kế temporal split, xử lý negative sampling và tránh exposure/data leakage.
8. So sánh candidate generation và ranking bằng metric phù hợp.
9. Kết hợp offline evaluation với A/B testing và giám sát sau triển khai.

## 2. Xác định chính xác bài toán đánh giá

### 2.1. Đơn vị đánh giá là một lần yêu cầu gợi ý

Một lần đánh giá thường gắn với một user tại một thời điểm hoặc một ngữ cảnh:

**q = (user, context, timestamp)**.

Ví dụ: người dùng u truy cập trang chủ vào ngày 01/10 và yêu cầu 10 khóa học gợi ý. Hệ thống tạo danh sách xếp hạng:

**Lᵤ = [i₁, i₂, …, iK]**.

Tập item có liên quan trong giai đoạn đánh giá:

**Rᵤ = {i : item i được xác định là relevant với user u trong test window}**.

Metric top-K so sánh danh sách Lᵤ với Rᵤ theo một quy tắc relevance đã định nghĩa.

Nếu cùng một user có nhiều lần yêu cầu gợi ý, cần xác định đánh giá ở cấp user, phiên hay request. Không trộn các đơn vị khác nhau mà không nói rõ cách tổng hợp.

### 2.2. Relevance là gì?

Relevance (mức liên quan) là tiêu chí xác định một item có đáp ứng nhu cầu của người dùng hay không. Tùy sản phẩm, relevance có thể được xác định từ:

- Mua hàng hoặc đăng ký.
- Hoàn thành khóa học hoặc xem hết nội dung.
- Lưu vào danh sách yêu thích.
- Đánh giá tích cực.
- Click kèm thời gian tương tác đủ dài.
- Nhãn do chuyên gia hoặc người dùng gán.

Không phải mọi click đều là tín hiệu tích cực. Người dùng có thể click nhầm, thoát ngay hoặc mở item chỉ để kiểm tra. Cần định nghĩa relevance trước khi tính metric và ghi rõ loại sự kiện, cửa sổ thời gian, điều kiện lọc.

### 2.3. Binary relevance và graded relevance

**Binary relevance:** item relevant hoặc không relevant.

Ví dụ:
- Đăng ký khóa học: relevant = 1.
- Không đăng ký: relevant = 0.

**Graded relevance:** item có nhiều mức liên quan.

Ví dụ:

| Sự kiện | Relevance minh họa |
| --- | ---: |
| Bỏ qua hoặc ẩn | 0 |
| Click và xem ngắn | 1 |
| Lưu vào danh sách | 2 |
| Đăng ký hoặc mua | 3 |
| Hoàn thành hoặc đánh giá rất tích cực | 4 |

Đây chỉ là thang minh họa. Các mức cần được xác định theo mục tiêu sản phẩm. NDCG hỗ trợ graded relevance; Precision@K và Recall@K thường dùng nhãn binary sau khi đặt ngưỡng relevant.

### 2.4. Candidate set

Candidate set là tập item mà hệ thống có thể lựa chọn tại thời điểm gợi ý. Một item không có sẵn, đã ngừng bán hoặc chưa được phát hành không nên được coi là ứng viên hợp lệ.

Candidate set có thể được tạo từ:
- Catalog đang hoạt động.
- Danh mục hoặc ngôn ngữ phù hợp.
- Item chưa bị chặn.
- Item chưa được user xem/mua nếu chính sách yêu cầu.
- Kết quả retrieval từ content-based hoặc collaborative filtering.
- Ràng buộc về tồn kho, khu vực, quyền truy cập.

Metric ranking chỉ có ý nghĩa khi candidate set phản ánh những gì hệ thống thực sự có thể gợi ý. Nếu test relevant item bị loại khỏi candidate set vì lỗi pipeline, ranking model không thể tìm được nó.

### 2.5. Chọn K theo giao diện và mục tiêu

K nên phản ánh số vị trí người dùng thực sự nhìn thấy hoặc số gợi ý mà sản phẩm muốn đánh giá.

Ví dụ:
- K=5 cho carousel ngắn.
- K=10 cho trang danh sách.
- K=20 cho trang khám phá dài.

Nên báo cáo một vài K có ý nghĩa như 5, 10, 20. Không chọn K chỉ vì metric ở K đó cao nhất.

## 3. Precision@K

### 3.1. Định nghĩa

Precision@K đo tỷ lệ item relevant trong K vị trí đầu:

**Precision@K(u) = |Lᵤ[:K] ∩ Rᵤ| / K**.

Trong đó:
- Lᵤ[:K] là K item đầu của danh sách user u.
- Rᵤ là tập item relevant của user u.
- K là số vị trí được đánh giá.

Theo quy ước trong bài này, mẫu số luôn là K. Nếu hệ thống trả ít hơn K item hợp lệ, các vị trí thiếu được xem như không relevant và làm precision giảm. Cần áp dụng cùng quy ước khi so sánh các mô hình.

### 3.2. Ví dụ

Giả sử:
- Danh sách top-5: [A, X, B, Y, C].
- Tập relevant: {A, B, C, D}.

Trong top-5 có A, B và C, tức 3 item relevant:

**Precision@5 = 3/5 = 0,6**.

Có nghĩa 60% vị trí gợi ý trong top-5 chứa item được xem là relevant theo nhãn đánh giá.

### 3.3. Khi nào Precision@K hữu ích?

Precision@K quan trọng khi:
- Giao diện chỉ hiển thị một số ít item.
- Mỗi gợi ý không phù hợp làm giảm niềm tin.
- Chi phí xem xét từng gợi ý cao.
- Sản phẩm muốn danh sách ngắn nhưng chất lượng.

Ví dụ trang chủ chỉ có 5 vị trí. Một hệ thống có Precision@5 cao thường đưa được nhiều item relevant vào phần người dùng nhìn thấy.

### 3.4. Giới hạn

Precision@K không cho biết hệ thống đã tìm được bao nhiêu trong tổng số item relevant. Nếu user có 100 item relevant và top-5 chứa 5 item relevant, Precision@5 = 1 nhưng Recall@5 chỉ bằng 5%.

Precision cũng không phân biệt item relevant ở vị trí 1 hay vị trí K. Hai danh sách có cùng số item relevant trong top-K sẽ có cùng Precision@K dù thứ tự khác nhau.

## 4. Recall@K

### 4.1. Định nghĩa

Recall@K đo tỷ lệ item relevant mà hệ thống tìm được trong K vị trí đầu:

**Recall@K(u) = |Lᵤ[:K] ∩ Rᵤ| / |Rᵤ|**.

Mẫu số là tổng số item relevant của user u trong tập đánh giá.

### 4.2. Ví dụ

Với danh sách và tập relevant ở ví dụ trước:
- Top-5 chứa 3 item relevant.
- Tập relevant có 4 item.

**Recall@5 = 3/4 = 0,75**.

Hệ thống tìm được 75% item relevant đã biết trong test window.

### 4.3. Khi nào Recall@K hữu ích?

Recall@K quan trọng khi:
- Muốn người dùng khám phá được nhiều nội dung liên quan.
- Bỏ sót item relevant gây thiệt hại lớn.
- Hệ thống tạo candidate set trước một bước lọc/ranking khác.
- Cần đo khả năng truy hồi của tầng candidate generation.

Ví dụ một công cụ tìm kiếm khóa học cần đưa nhiều khóa học phù hợp vào danh sách ứng viên để ranker phía sau chọn thứ tự.

### 4.4. Giới hạn

Recall@K không trực tiếp phạt các item không relevant trong top-K ngoài việc chúng chiếm vị trí làm giảm số hit. Nó cũng không phân biệt vị trí của các hit trong top-K.

Nếu user có rất nhiều relevant item trong test, Recall@K có thể thấp dù top-K có chất lượng tốt. Cần đọc cùng Precision@K và NDCG@K.

### 4.5. Precision và Recall có thể đánh đổi

| Mô hình | Relevant trong top-5 | Precision@5 | Recall@5 nếu có 10 relevant |
| --- | ---: | ---: | ---: |
| A | 4 | 0,80 | 0,40 |
| B | 3 | 0,60 | 0,30 |

A có Precision và Recall cao hơn trong ví dụ này. Nhưng trên những cấu hình khác, một mô hình có thể tăng Recall bằng cách đưa nhiều item đa dạng vào danh sách và giảm Precision. Cần xác định ưu tiên sản phẩm thay vì tối ưu một metric đơn lẻ.

## 5. Average Precision@K và MAP@K

### 5.1. Vì sao cần xét vị trí của item relevant?

Precision@K chỉ đếm số item relevant trong K vị trí đầu. Nó không phân biệt danh sách [A, X, B, Y] với [X, A, Y, B] nếu A và B là hai item relevant. Tuy nhiên, item relevant ở vị trí đầu thường có giá trị hơn.

Average Precision (AP) cộng Precision tại những vị trí có item relevant.

### 5.2. Công thức AP@K

Với binary relevance, đặt relᵤ(r)=1 nếu item ở vị trí r relevant, ngược lại bằng 0:

**AP@K(u) = [Σᵣ₌₁ᴷ Precision@r(u) × relᵤ(r)] / min(K, |Rᵤ|)**.

Mẫu số min(K, |Rᵤ|) là một quy ước phổ biến cho AP@K. Một số thư viện hoặc tài liệu dùng biến thể mẫu số khác; khi so sánh cần ghi rõ định nghĩa.

AP thưởng cho item relevant xuất hiện sớm vì Precision@r ở vị trí relevant đầu tiên thường cao hơn.

### 5.3. Ví dụ tính AP@5

Giả sử:
- Ranking: [A, X, B, Y, C].
- Relevant: {A, B, C, D, E}.
- K=5.

Các vị trí relevant là 1, 3 và 5:

- Vị trí 1: Precision@1 = 1/1 = 1.
- Vị trí 3: Precision@3 = 2/3.
- Vị trí 5: Precision@5 = 3/5.

Có 5 relevant trong tập đánh giá, nên mẫu số min(5,5)=5:

**AP@5 = (1 + 2/3 + 3/5)/5 ≈ 0,4533**.

Nếu item relevant xuất hiện sớm hơn, AP có thể tăng ngay cả khi tổng số hit không đổi.

### 5.4. Mean Average Precision

MAP@K lấy trung bình AP@K qua nhiều user:

**MAP@K = (1/|U*|) Σᵤ∈U* AP@K(u)**.

U* là tập user đủ điều kiện đánh giá, thường gồm user có ít nhất một item relevant trong test. Cần báo rõ số user bị loại vì không có relevant item.

MAP xem mỗi user như một đơn vị đánh giá. Nếu lấy trung bình đơn giản, user có ít interaction và user có nhiều interaction có trọng số ngang nhau.

## 6. NDCG@K

### 6.1. Vì sao NDCG quan trọng?

NDCG (Normalized Discounted Cumulative Gain) đánh giá cả:
- Mức độ liên quan của item.
- Vị trí item trong danh sách.

Một item relevant ở vị trí 1 đóng góp nhiều hơn item cùng mức relevance ở vị trí 10. Nếu dùng graded relevance, item rất phù hợp có thể đóng góp nhiều hơn item chỉ hơi phù hợp.

### 6.2. Discounted Cumulative Gain

Với relevance relᵣ tại vị trí r:

**DCG@K = Σᵣ₌₁ᴷ (2^relᵣ − 1) / log₂(r+1)**.

Trong đó:
- relᵣ là relevance của item ở vị trí r.
- 2^relᵣ−1 là gain, tăng nhanh theo relevance.
- log₂(r+1) là discount, giảm đóng góp ở vị trí thấp.

Một quy ước khác dùng relᵣ thay cho 2^relᵣ−1. Cả hai có thể được dùng, nhưng phải nhất quán giữa DCG và IDCG.

### 6.3. Ideal DCG

IDCG@K là DCG tối đa nếu sắp các item relevant theo thứ tự tốt nhất:

**IDCG@K = DCG@K của danh sách lý tưởng**.

Nếu relevance được gán theo mức 3, 2, 1, danh sách lý tưởng đặt item mức 3 trước, tiếp theo mức 2 rồi mức 1.

### 6.4. Normalized DCG

**NDCG@K = DCG@K / IDCG@K**.

Thông thường NDCG nằm trong [0,1] khi gain không âm và IDCG dương:
- Gần 1: ranking gần thứ tự lý tưởng.
- Gần 0: ranking đặt item relevant ở vị trí thấp hoặc không tìm được item relevant.
- Nếu IDCG=0 vì user không có relevant item, metric không xác định; cần loại user đó khỏi macro NDCG và báo số lượng.

### 6.5. Ví dụ graded relevance

Giả sử có ba item relevant:
- A: relevance 3.
- B: relevance 2.
- C: relevance 1.

Ranking thực tế: [B, X, A, C].
Danh sách lý tưởng: [A, B, C, X].

DCG@3 của ranking thực tế:

**DCG@3 = (2²−1)/log₂(2) + 0/log₂(3) + (2³−1)/log₂(4)**

**= 3 + 0 + 7/2 = 6,5**.

IDCG@3:

**IDCG@3 = 7/log₂(2) + 3/log₂(3) + 1/log₂(4)**.

NDCG@3 là DCG@3 chia IDCG@3. Việc đặt item relevance 3 ở vị trí thứ ba làm điểm giảm so với danh sách lý tưởng.

### 6.6. Khi nào NDCG@K hữu ích?

NDCG phù hợp khi:
- Vị trí đầu quan trọng hơn vị trí cuối.
- Relevance có nhiều mức.
- Sản phẩm muốn tối ưu chất lượng thứ tự, không chỉ số lượng hit.
- Cần so sánh các ranker tạo danh sách có cùng số item.

NDCG phụ thuộc cách gán relevance và hàm gain/discount. Không so sánh NDCG giữa hai báo cáo nếu định nghĩa relevance khác nhau.

## 7. So sánh các metric ranking

| Metric | Câu hỏi chính | Có xét thứ tự? | Có graded relevance? | Hướng tốt |
| --- | --- | --- | --- | --- |
| Precision@K | Bao nhiêu vị trí đầu là relevant? | Không | Thường không | Cao |
| Recall@K | Tìm được bao nhiêu relevant? | Không | Thường không | Cao |
| AP@K / MAP@K | Relevant xuất hiện sớm đến đâu? | Có | Thường binary | Cao |
| NDCG@K | Mức relevance được xếp ở vị trí tốt đến đâu? | Có | Có | Cao |
| HitRate@K | Có ít nhất một relevant trong top-K không? | Không xét thứ tự trong top-K | Thường không | Cao |
| MRR | Relevant đầu tiên xuất hiện sớm đến đâu? | Có | Thường binary | Cao |

Không nên chọn metric theo thói quen. Hãy bắt đầu từ trải nghiệm người dùng:
- Nếu chỉ cần có ít nhất một gợi ý phù hợp, HitRate@K có thể hữu ích.
- Nếu cần nhiều item phù hợp trong danh sách ngắn, xem Precision@K.
- Nếu cần tìm được nhiều item phù hợp, xem Recall@K.
- Nếu vị trí đầu rất quan trọng, xem NDCG@K hoặc MRR.
- Nếu có nhiều mức relevance, NDCG là lựa chọn tự nhiên.

## 8. Độ phủ: Catalog Coverage và User Coverage

### 8.1. Catalog coverage

Catalog coverage đo tỷ lệ item khác nhau được hệ thống gợi ý ít nhất một lần:

**CatalogCoverage = |∪ᵤ Lᵤ[:K]| / |I_available|**.

Trong đó:
- Tử số là số item duy nhất xuất hiện trong danh sách của tất cả user được đánh giá.
- Mẫu số là số item có thể gợi ý trong catalog ở cùng thời điểm.

Ví dụ:
- Catalog có 1.000 item khả dụng.
- Danh sách gợi ý của tất cả user chứa tổng cộng 120 item duy nhất.

**CatalogCoverage = 120/1000 = 0,12 = 12%**.

Coverage cao cho thấy hệ thống khai thác được nhiều phần của catalog. Nhưng không đồng nghĩa tất cả item được gợi ý đều tốt hoặc có liên quan.

### 8.2. User coverage

User coverage đo tỷ lệ user đủ điều kiện nhận được ít nhất một gợi ý hợp lệ:

**UserCoverage = số user có ít nhất một recommendation / số user đủ điều kiện**.

Ví dụ:
- 900 user trong tập đánh giá đủ điều kiện.
- 855 user nhận được ít nhất một item hợp lệ.

**UserCoverage = 855/900 = 95%**.

User coverage thấp có thể do:
- User mới không có profile.
- Không có candidate phù hợp.
- Bộ lọc loại hết item.
- Catalog không hỗ trợ ngôn ngữ hoặc khu vực của user.
- Pipeline bị lỗi.

### 8.3. Coverage không thay thế relevance

Một hệ thống có thể đạt catalog coverage 100% bằng cách luân phiên gợi ý mọi item, nhưng danh sách có thể không phù hợp. Ngược lại, một hệ thống chỉ gợi ý vài item phổ biến có thể đạt Precision@K tốt nhưng catalog coverage rất thấp.

Nên báo cáo relevance và coverage cùng nhau, ví dụ:
- Precision@10.
- Recall@10.
- NDCG@10.
- Catalog coverage.
- User coverage.

### 8.4. Catalog khả dụng phải đúng thời điểm

Mẫu số catalog coverage phải là số item thực sự có thể được gợi ý trong thời gian đánh giá. Nếu đưa item chưa phát hành hoặc đã ngừng hoạt động vào catalog, coverage sẽ bị tính sai.

Với hệ thống có nhiều khu vực, ngôn ngữ hoặc quyền truy cập, có thể báo coverage toàn catalog và coverage trong catalog khả dụng của từng phân khúc.

## 9. Diversity, novelty và các chỉ số bổ sung

### 9.1. Intra-list diversity

Diversity đo mức khác nhau giữa các item trong cùng danh sách. Một định nghĩa phổ biến là trung bình dissimilarity giữa các cặp item:

**ILD(Lᵤ) = [2/(K(K−1))] Σᵢ<ⱼ d(i,j)**.

Nếu d(i,j)=1−similarity(i,j), ILD cao nghĩa là các item đa dạng hơn theo biểu diễn đã chọn.

Diversity cao không tự động tốt: danh sách có thể đa dạng nhưng không liên quan. Cần đọc cùng Precision/NDCG.

### 9.2. Novelty

Novelty đo mức độ ít phổ biến của item được gợi ý. Một định nghĩa dùng self-information:

**Novelty(i) = −log₂(popularity(i)/N)**.

Trong đó popularity(i) là số tương tác của item trong dữ liệu tham chiếu và N là tổng số tương tác. Item ít phổ biến có novelty cao hơn.

Popularity phải được tính từ dữ liệu train hoặc snapshot trước thời điểm đánh giá, không lấy tương tác test tương lai.

### 9.3. Serendipity

Serendipity mô tả gợi ý vừa phù hợp vừa bất ngờ hoặc giúp người dùng khám phá điều mới. Đây là khái niệm khó đo hơn vì cần định nghĩa “bất ngờ” và “hữu ích” theo sản phẩm. Có thể dùng novelty/diversity làm tín hiệu gần đúng nhưng chúng không đồng nghĩa serendipity.

### 9.4. Trade-off relevance và coverage

Nếu chỉ tối ưu relevance, hệ thống có thể lặp lại item phổ biến và giảm catalog coverage. Nếu chỉ tối ưu diversity/coverage, danh sách có thể mất tập trung.

Một bảng theo dõi có thể gồm:

| Metric | Vai trò |
| --- | --- |
| Precision@K / NDCG@K | Relevance và thứ tự |
| Recall@K | Khả năng truy hồi |
| Catalog coverage | Độ rộng catalog được khai thác |
| User coverage | Độ rộng user được phục vụ |
| Intra-list diversity | Mức khác nhau trong danh sách |
| Novelty | Mức phổ biến của item được gợi ý |
| Latency | Tốc độ tạo gợi ý |
| Empty-list rate | Tỷ lệ request không có item hợp lệ |

## 10. Macro average và micro average

### 10.1. Macro average theo user

Tính metric riêng cho từng user rồi lấy trung bình:

**MacroPrecision@K = (1/|U|) Σᵤ Precision@K(u)**.

Cách này cho mỗi user trọng số bằng nhau. Nó giúp tránh user hoạt động rất nhiều chi phối toàn bộ kết quả.

Với Recall, AP và NDCG, user không có relevant item trong test có mẫu số bằng 0. Cần loại họ khỏi trung bình metric tương ứng và báo số user được tính. Precision có thể tính bằng 0 nếu user không có hit trong top-K, miễn là user thuộc tập đủ điều kiện nhận gợi ý.

### 10.2. Micro average

Micro precision cộng số hit và số vị trí trước khi chia:

**MicroPrecision@K = tổng hit trong top-K của mọi user / (K × số user được đánh giá)**.

Micro recall:

**MicroRecall@K = tổng hit trong top-K / tổng số relevant item của mọi user**.

Micro average khiến user có nhiều relevant item hoặc nhiều request có thể ảnh hưởng lớn hơn, tùy cách tổng hợp. Nó phản ánh tổng lượng tương tác hơn là trải nghiệm trung bình của một user.

### 10.3. Khi nào dùng macro hay micro?

- Dùng macro khi muốn mỗi user có trọng số ngang nhau.
- Dùng micro khi muốn phản ánh tổng khối lượng relevant item hoặc request.
- Báo cả hai nếu phân phối activity giữa user rất lệch.
- Nêu rõ user đủ điều kiện, số user không có relevant và cách xử lý danh sách rỗng.

Không so sánh metric nếu hai hệ thống dùng tập user khác nhau mà không giải thích.

## 11. Thiết kế offline evaluation đúng cách

### 11.1. Temporal split

Tương tác recommender xảy ra theo thời gian. Một cách chia phổ biến:

- Train: dữ liệu trước thời điểm T1.
- Validation: dữ liệu từ T1 đến T2.
- Test: dữ liệu sau T2.

Mô hình và user profile chỉ dùng lịch sử có trước thời điểm dự đoán. Test mô phỏng tương lai mà hệ thống chưa nhìn thấy.

### 11.2. Leave-one-out và giới hạn

Một số benchmark giữ lại tương tác cuối cùng của mỗi user làm test. Cách này dễ triển khai nhưng có thể:
- Bỏ qua thứ tự và mùa vụ.
- Tạo candidate set không thực tế.
- Cho phép thông tin tương lai rò vào item/user features.
- Làm kết quả phụ thuộc cách lấy negative samples.

Nên mô phỏng sát thời điểm và catalog triển khai hơn khi có dữ liệu timestamp.

### 11.3. Candidate set và full ranking

Có hai cách đánh giá thường gặp:

**Full ranking:** xếp hạng toàn bộ item khả dụng. Đây là cách sát với bài toán ranking catalog nhưng có thể tốn tài nguyên.

**Sampled ranking:** giữ relevant items và lấy thêm một tập negative candidates. Cách này nhanh hơn nhưng metric phụ thuộc cách lấy negative. Kết quả không trực tiếp so sánh được với full ranking hoặc một sampling scheme khác.

Nếu dùng sampled ranking, ghi rõ:
- Số negative mỗi user.
- Cách lấy mẫu (uniform, popularity-based hoặc từ impressions).
- Có loại item user đã tương tác không.
- Cùng candidate set có được dùng cho tất cả mô hình không.

### 11.4. Unobserved không đồng nghĩa negative

Trong implicit feedback, một item không có tương tác có thể vì:
- User chưa từng nhìn thấy.
- Item chưa được hiển thị.
- User không có thời gian.
- User đã xem nhưng không click.
- User không thích.

Chỉ những item đã được hiển thị mà không tương tác mới là negative signal có căn cứ hơn, nhưng vẫn cần xem ngữ cảnh và vị trí hiển thị. Nếu gán mọi item chưa tương tác thành negative, metric có thể đánh giá sai.

### 11.5. Exposure bias và position bias

Người dùng thường click item được đặt ở vị trí cao hơn. Log tương tác vì thế phản ánh cả sở thích và cách hệ thống cũ đã sắp xếp.

Một mô hình được đánh giá trên log cũ có thể ưu tiên item vốn được hiển thị nhiều, không nhất thiết vì chúng phù hợp hơn.

Có thể giảm rủi ro bằng:
- Ghi impression và vị trí hiển thị.
- Dùng randomization có kiểm soát để thu thập tín hiệu.
- Dùng propensity weighting/off-policy evaluation khi có logging policy và propensity đáng tin.
- Thực hiện A/B test online.
- Báo rõ giới hạn của offline metric.

### 11.6. Tránh data leakage

Các nguồn leakage thường gặp:
- Tạo user profile bằng tương tác sau cutoff.
- Dùng item metadata chỉ được cập nhật sau thời điểm dự đoán.
- Tính popularity bằng cả train và test.
- Fit TF-IDF/encoder trên dữ liệu tương lai.
- Dùng item test để tạo candidate hoặc nearest-neighbor index ở thời điểm trước khi item tồn tại.
- Chọn threshold/hyperparameter dựa trên test.

Mỗi bước tạo feature, candidate và profile phải tuân thủ thời điểm dữ liệu có sẵn.

## 12. Đánh giá candidate generation và ranking riêng

### 12.1. Candidate recall

Nếu hệ thống có tầng retrieval tạo ứng viên Cᵤ trước khi ranker sắp xếp, cần đo khả năng retrieval:

**CandidateRecall(u) = |Cᵤ ∩ Rᵤ| / |Rᵤ|**.

Nếu candidate generator không đưa một item relevant vào Cᵤ, ranker phía sau không thể xếp item đó lên top-K.

### 12.2. Ranking quality có điều kiện

Có thể đánh giá Precision@K/NDCG@K trên candidate set do retrieval tạo ra. Tuy nhiên, cần báo candidate recall cùng ranking metrics để hiểu lỗi ở tầng nào.

### 12.3. End-to-end metrics

Đánh giá cuối phải chạy toàn bộ pipeline:
1. Candidate generation.
2. Filtering.
3. Ranking.
4. Reranking.
5. Trả danh sách top-K.

End-to-end Recall@K và NDCG@K phản ánh trải nghiệm cuối. Không chỉ báo ranker score trên một candidate set lý tưởng nếu production retrieval không tạo được candidate đó.

## 13. Python: Precision@K, Recall@K, AP@K và NDCG@K

Ví dụ dưới đây định nghĩa relevance binary cho Precision/Recall/AP và relevance có mức cho NDCG. Danh sách ranking cần có item duy nhất; nếu có duplicate, code sẽ loại duplicate và giữ vị trí xuất hiện đầu tiên.

~~~python
import numpy as np

def unique_in_order(items):
    return list(dict.fromkeys(items))


def precision_at_k(ranked_items, relevant_items, k):
    if k <= 0:
        raise ValueError("k must be positive")

    ranked = unique_in_order(ranked_items)[:k]
    relevant = set(relevant_items)

    hits = sum(item in relevant for item in ranked)

    # Quy ước cố định mẫu số K; vị trí thiếu được tính là không relevant.
    return hits / k


def recall_at_k(ranked_items, relevant_items, k):
    if k <= 0:
        raise ValueError("k must be positive")

    relevant = set(relevant_items)
    if not relevant:
        return np.nan

    ranked = unique_in_order(ranked_items)[:k]
    hits = sum(item in relevant for item in ranked)

    return hits / len(relevant)


def average_precision_at_k(ranked_items, relevant_items, k):
    if k <= 0:
        raise ValueError("k must be positive")

    relevant = set(relevant_items)
    denominator = min(k, len(relevant))

    if denominator == 0:
        return np.nan

    ranked = unique_in_order(ranked_items)[:k]

    hits = 0
    precision_sum = 0.0

    for rank, item in enumerate(ranked, start=1):
        if item in relevant:
            hits += 1
            precision_sum += hits / rank

    return precision_sum / denominator


def dcg_at_k(ranked_items, relevance, k):
    ranked = unique_in_order(ranked_items)[:k]
    dcg = 0.0

    for rank, item in enumerate(ranked, start=1):
        rel = relevance.get(item, 0)
        gain = (2 ** rel) - 1
        discount = np.log2(rank + 1)
        dcg += gain / discount

    return dcg


def ndcg_at_k(ranked_items, relevance, k):
    actual_dcg = dcg_at_k(ranked_items, relevance, k)

    ideal_items = sorted(
        relevance,
        key=lambda item: relevance[item],
        reverse=True,
    )[:k]

    ideal_dcg = dcg_at_k(ideal_items, relevance, k)

    if ideal_dcg == 0:
        return np.nan

    return actual_dcg / ideal_dcg


ranking = ["A", "X", "B", "Y", "C"]
relevant_binary = {"A", "B", "C", "D", "E"}
relevance_graded = {
    "A": 3,
    "B": 2,
    "C": 1,
    "D": 2,
    "E": 1,
}

print("Precision@5:", precision_at_k(
    ranking, relevant_binary, 5
))
print("Recall@5:", recall_at_k(
    ranking, relevant_binary, 5
))
print("AP@5:", average_precision_at_k(
    ranking, relevant_binary, 5
))
print("NDCG@5:", ndcg_at_k(
    ranking, relevance_graded, 5
))
~~~

### 13.1. Lưu ý khi dùng hàm

- Precision dùng mẫu số K ngay cả khi ranking có ít hơn K item.
- Recall và AP trả NaN nếu user không có relevant item.
- Khi tổng hợp macro Recall/AP/NDCG, bỏ user NaN và báo số user được tính.
- NDCG dùng gain 2^rel−1 và discount log₂(rank+1).
- AP@K dùng mẫu số min(K, số relevant), cần giữ cùng định nghĩa khi so sánh.
- Code loại item trùng lặp; hệ thống production nên bảo đảm candidate/ranking không có duplicate từ trước.

## 14. Python: tổng hợp metric qua nhiều user

Tính metric riêng từng user rồi lấy trung bình macro giúp tránh một user có rất nhiều tương tác chi phối kết quả.

~~~python
import numpy as np

def evaluate_rankings(
    recommendations,
    relevant_by_user,
    k,
    eligible_users=None,
):
    if eligible_users is None:
        eligible_users = sorted(
            set(recommendations) | set(relevant_by_user)
        )

    precision_values = []
    recall_values = []
    ap_values = []
    ndcg_values = []

    for user in eligible_users:
        ranked = recommendations.get(user, [])
        relevant = relevant_by_user.get(user, set())

        precision_values.append(
            precision_at_k(ranked, relevant, k)
        )

        if relevant:
            recall_values.append(
                recall_at_k(ranked, relevant, k)
            )
            ap_values.append(
                average_precision_at_k(ranked, relevant, k)
            )

            # Chuyển binary relevance thành graded 0/1 cho NDCG.
            graded = {item: 1 for item in relevant}
            ndcg_values.append(
                ndcg_at_k(ranked, graded, k)
            )

    return {
        "macro_precision": float(np.mean(precision_values))
        if precision_values else np.nan,
        "macro_recall": float(np.mean(recall_values))
        if recall_values else np.nan,
        "map_at_k": float(np.mean(ap_values))
        if ap_values else np.nan,
        "macro_ndcg": float(np.mean(ndcg_values))
        if ndcg_values else np.nan,
        "users_precision": len(precision_values),
        "users_with_relevant": len(recall_values),
    }


recommendations = {
    "u1": ["A", "X", "B", "C"],
    "u2": ["D", "E", "F"],
    "u3": ["Q", "R"],
}

relevant_by_user = {
    "u1": {"A", "B", "C"},
    "u2": {"D", "Z"},
    "u3": set(),
}

metrics = evaluate_rankings(
    recommendations,
    relevant_by_user,
    k=3,
    eligible_users=["u1", "u2", "u3"],
)

print(metrics)
~~~

Trong ví dụ, Precision được tính cho cả ba user đủ điều kiện; Recall, AP và NDCG chỉ tính cho user có relevant item. Đây là một quy ước cần công bố, không phải lựa chọn duy nhất. Nếu user không có relevant trong test, có thể báo riêng nhóm đó thay vì âm thầm bỏ qua.

## 15. Python: Catalog coverage, User coverage và diversity

~~~python
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity


def catalog_coverage(recommendations, available_catalog):
    catalog = set(available_catalog)
    recommended_items = {
        item
        for ranked in recommendations.values()
        for item in ranked
        if item in catalog
    }

    if not catalog:
        return np.nan

    return len(recommended_items) / len(catalog)


def user_coverage(recommendations, eligible_users):
    eligible = list(eligible_users)

    if not eligible:
        return np.nan

    users_with_items = sum(
        bool(recommendations.get(user, []))
        for user in eligible
    )

    return users_with_items / len(eligible)


def intra_list_diversity(item_ids, item_vectors):
    unique_items = list(dict.fromkeys(item_ids))

    if len(unique_items) < 2:
        return 0.0

    vectors = np.vstack([
        item_vectors[item]
        for item in unique_items
    ])

    similarities = cosine_similarity(vectors)

    upper = similarities[np.triu_indices(
        len(unique_items),
        k=1,
    )]

    return float(np.mean(1.0 - upper))


recommendations = {
    "u1": ["A", "B", "C"],
    "u2": ["B", "D"],
    "u3": [],
}

available_catalog = {"A", "B", "C", "D", "E", "F"}

print("Catalog coverage:", catalog_coverage(
    recommendations,
    available_catalog,
))
print("User coverage:", user_coverage(
    recommendations,
    eligible_users=["u1", "u2", "u3", "u4"],
))

item_vectors = {
    "A": np.array([1.0, 0.0]),
    "B": np.array([0.9, 0.1]),
    "C": np.array([0.0, 1.0]),
    "D": np.array([-0.5, 0.8]),
}

print("u1 intra-list diversity:", intra_list_diversity(
    recommendations["u1"],
    item_vectors,
))
~~~

### 15.1. Diễn giải

- Catalog coverage dùng hợp các item đã gợi ý chia cho catalog khả dụng.
- User coverage dùng số user nhận được ít nhất một gợi ý chia cho số user đủ điều kiện.
- Intra-list diversity dùng trung bình 1−cosine similarity giữa các cặp item.
- Nếu item vectors chưa được chuẩn hóa, cosine vẫn chuẩn hóa norm trong phép tính; cần kiểm tra zero vectors và ý nghĩa embedding.
- Diversity phụ thuộc biểu diễn item. Hai item khác category nhưng embedding gần nhau vẫn có diversity thấp theo metric này.

## 16. Đọc kết quả và phân tích lỗi

### 16.1. Precision cao nhưng Recall thấp

Có thể hệ thống chỉ gợi ý vài item rất phù hợp nhưng bỏ sót nhiều item liên quan. Điều này có thể chấp nhận với carousel ngắn, nhưng không phù hợp nếu mục tiêu là khám phá rộng.

Kiểm tra:
- Candidate recall.
- K có quá nhỏ không.
- Candidate filters có quá chặt không.
- Item relevant có bị thiếu metadata hoặc bị loại khỏi catalog không.

### 16.2. Recall cao nhưng Precision thấp

Hệ thống tìm được nhiều item relevant nhưng danh sách có nhiều item không phù hợp.

Kiểm tra:
- Candidate set có quá rộng không.
- Ranking score có phân biệt relevance đủ tốt không.
- Negative sampling và relevance labels có nhiễu không.
- Có cần reranking hoặc threshold/filter bổ sung không.

### 16.3. NDCG thấp trong khi Precision khá

Có thể số hit trong top-K ổn nhưng item relevant nằm ở vị trí thấp. Cần kiểm tra:
- Thứ tự các item relevant.
- Relevance graded có được gán đúng không.
- Ranker có ưu tiên popularity thay vì mức phù hợp không.
- Reranker có đẩy item quan trọng xuống thấp không.

### 16.4. Coverage thấp

Catalog coverage thấp có thể do:
- Hệ thống ưu tiên item phổ biến.
- Candidate generation chỉ lấy một nhóm item hẹp.
- Content metadata của long-tail thiếu.
- Filtering quá chặt.
- Số user được đánh giá hoặc K quá nhỏ.

User coverage thấp có thể do:
- User cold start.
- Không có item hợp lệ trong khu vực/ngôn ngữ.
- Profile rỗng hoặc lỗi dữ liệu.
- Quy tắc lọc loại hết ứng viên.

### 16.5. Metric tổng thể che giấu phân khúc

Nên tính metric theo:
- User mới và user lâu năm.
- Nhóm hoạt động thấp/cao.
- Ngôn ngữ/khu vực.
- Danh mục item.
- Item mới và item phổ biến.
- Nhóm có lịch sử tương tác thưa/dày.

Một hệ thống có NDCG tổng thể tốt vẫn có thể phục vụ kém một nhóm user cụ thể.

## 17. Độ tin cậy của kết quả offline

### 17.1. Bootstrap theo user

Metric recommender thường được tính ở cấp user. Có thể bootstrap bằng cách lấy mẫu lại user với hoàn lại, tính metric trung bình cho mỗi mẫu bootstrap và lấy khoảng percentile làm confidence interval.

Nên lấy mẫu ở đúng đơn vị độc lập. Nếu nhiều request của cùng user có tương quan, lấy mẫu request độc lập có thể đánh giá thấp độ bất định; bootstrap theo user thường phù hợp hơn.

### 17.2. So sánh hai mô hình trên cùng tập

Khi so sánh mô hình A và B:
- Dùng cùng user.
- Dùng cùng cutoff thời gian.
- Dùng cùng candidate set.
- Dùng cùng relevance labels.
- Tính chênh lệch metric theo từng user.
- Ước lượng confidence interval của chênh lệch bằng paired bootstrap.

Nếu hai mô hình được đánh giá trên các tập khác nhau, chênh lệch có thể do dữ liệu chứ không phải thuật toán.

### 17.3. Không tối ưu theo nhiễu của một split

Thử nhiều feature, hyperparameter và threshold trên một validation set có thể làm mô hình overfit validation. Dùng nested temporal validation hoặc nhiều cutoff thời gian để kiểm tra độ ổn định; giữ test cuối độc lập.

## 18. Offline evaluation và online A/B testing

### 18.1. Offline metric không đo toàn bộ trải nghiệm

Offline evaluation dùng log lịch sử hoặc nhãn được tạo từ dữ liệu cũ. Nó không mô phỏng đầy đủ việc người dùng nhìn thấy, hiểu và phản ứng với gợi ý mới.

Một danh sách có NDCG cao chưa chắc tăng đăng ký, doanh thu hoặc mức hài lòng. Metric offline là công cụ sàng lọc và so sánh có kiểm soát.

### 18.2. A/B testing

Trong A/B test:
- Nhóm A nhận recommender hiện tại.
- Nhóm B nhận recommender mới.
- Phân nhóm ngẫu nhiên ở đơn vị phù hợp, thường là user.
- Chạy đủ thời gian để quan sát hành vi và chu kỳ sử dụng.
- So sánh metric chính đã đăng ký trước.

Metric online có thể gồm CTR, conversion, completion, retention hoặc doanh thu tùy mục tiêu. Không nên chọn quá nhiều metric chính sau khi xem kết quả.

### 18.3. Guardrail metrics

Ngoài metric tăng trưởng, cần theo dõi:
- Latency.
- Tỷ lệ danh sách rỗng.
- Tỷ lệ ẩn/bỏ theo dõi/báo cáo.
- Tần suất lặp item.
- Catalog/user coverage.
- Chênh lệch chất lượng giữa các phân khúc.
- Tỷ lệ lỗi và chi phí hạ tầng.

Một thay đổi tăng click ngắn hạn nhưng làm tăng nội dung không phù hợp hoặc giảm retention có thể không phải cải tiến tốt.

### 18.4. Thận trọng với A/B test

Cần chọn đơn vị randomization và thời gian thử nghiệm phù hợp, tránh user bị đổi nhóm liên tục hoặc các nhóm ảnh hưởng lẫn nhau. Đặt giả thuyết, metric chính, guardrails và cách phân tích trước khi chạy.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không định nghĩa relevance | Metric không phản ánh mục tiêu | Chốt event, mức relevance và cửa sổ thời gian |
| Dùng Precision@K một mình | Bỏ qua item relevant bị bỏ sót | Báo cùng Recall@K và NDCG@K |
| Nhầm mẫu số Precision và Recall | So sánh sai metric | Precision chia K; Recall chia tổng relevant |
| Bỏ qua thứ tự item | Không biết item tốt nằm ở đâu | Dùng AP@K/MAP@K hoặc NDCG@K |
| Không nói rõ gain/discount của NDCG | Kết quả không tái lập | Ghi rõ graded relevance và công thức |
| Không xử lý user không có relevant | Chia cho 0 hoặc bias trung bình | Quy định skip/zero và báo số user |
| Catalog coverage dùng catalog sai thời điểm | Độ phủ bị tính sai | Dùng catalog khả dụng tại cutoff |
| Xem unobserved là negative | Nhãn đánh giá nhiễu | Dùng impression và quy tắc negative có căn cứ |
| Dùng random split cho tương tác thời gian | Leakage, metric lạc quan | Temporal split |
| Dùng sampled negatives nhưng không ghi cách lấy | Metric không so sánh được | Báo candidate/negative sampling |
| Đánh giá ranker trên candidate lý tưởng | Bỏ qua lỗi retrieval | Báo candidate recall và end-to-end metrics |
| Chỉ báo metric tổng thể | Che giấu nhóm phục vụ kém | Phân tích theo user/item segments |
| Tối ưu relevance mà bỏ coverage | Chỉ gợi ý item phổ biến | Theo dõi catalog/user coverage và diversity |
| Tối ưu diversity quá mạnh | Danh sách mất liên quan | Theo dõi trade-off với NDCG/Precision |
| Dùng test để chọn threshold | Test bị dùng trong tuning | Chọn trên validation, test cuối độc lập |
| Xem offline metric là kết quả kinh doanh | Kết luận vượt quá bằng chứng | Xác nhận bằng online experiment và guardrails |

## 20. Quy trình đánh giá recommender

1. **Chốt mục tiêu:** trang nào, user nào, K bao nhiêu và hành động mong muốn.
2. **Định nghĩa relevance:** event, mức độ, cửa sổ thời gian và quy tắc nhãn.
3. **Chốt candidate set:** item khả dụng tại thời điểm dự đoán.
4. **Chia theo thời gian:** train, validation, test theo thứ tự thời gian.
5. **Tạo profile và feature:** chỉ dùng dữ liệu có trước cutoff.
6. **Đánh giá candidate generation:** candidate recall và số lượng ứng viên.
7. **Đánh giá ranking:** Precision@K, Recall@K, MAP@K, NDCG@K.
8. **Đánh giá coverage:** catalog coverage và user coverage.
9. **Đánh giá danh sách:** diversity, novelty và tỷ lệ lặp.
10. **Tổng hợp:** macro/micro, user đủ điều kiện và phân khúc.
11. **So sánh baseline:** popularity, content-based, collaborative và hybrid trên cùng tập.
12. **Ước lượng độ bất định:** bootstrap hoặc nhiều temporal cutoffs.
13. **Kiểm tra leakage/bias:** exposure, position, negative sampling và metadata tương lai.
14. **A/B test:** kiểm tra hành vi thật với metric chính và guardrails.
15. **Giám sát:** metric online, coverage, latency, drift và phản hồi người dùng.

## 21. Bài tập tự luyện

### Bài 1 — Precision và Recall

Một user có tập relevant trong test là {A, B, C, D, E}. Hệ thống trả top-5:

**[A, X, B, Y, C]**.

1. Tính Precision@5.
2. Tính Recall@5.
3. Nếu hệ thống chỉ trả [A, B, C], Precision@5 theo quy ước mẫu số cố định K là bao nhiêu?
4. Vì sao cần ghi rõ quy ước khi danh sách ngắn hơn K?

### Bài 2 — AP@K và vị trí relevant

Một user có 4 item relevant. Hai ranking top-5:

- A: [R1, X, R2, Y, Z]
- B: [X, R1, Y, R2, Z]

Trong đó R1 và R2 là relevant.

1. Tính AP@5 cho mỗi ranking với mẫu số min(K, số relevant).
2. Ranking nào tốt hơn theo AP?
3. Vì sao Precision@5 của hai ranking bằng nhau?

### Bài 3 — NDCG

Một ranking top-3 có relevance theo thứ tự là [2, 0, 3]. Danh sách lý tưởng có relevance [3, 2, 0].

Dùng gain 2^rel−1 và discount log₂(rank+1):

1. Tính DCG@3.
2. Tính IDCG@3.
3. Tính NDCG@3.
4. Vì sao NDCG thấp hơn 1?

### Bài 4 — Catalog coverage và User coverage

Catalog có 200 item khả dụng. Ba user nhận danh sách:

- u1: [A, B, C]
- u2: [B, D]
- u3: []
- u4: [E, F]

1. Có bao nhiêu item duy nhất được gợi ý?
2. Tính catalog coverage.
3. Tính user coverage trên 4 user.
4. Nếu catalog coverage cao nhưng Precision@K thấp, điều đó gợi ý điều gì?

### Bài 5 — Macro và micro

Hai user có:
- u1: 1 hit trong 5 vị trí.
- u2: 4 hit trong 5 vị trí.

1. Tính Precision@5 từng user.
2. Tính macro Precision@5.
3. Tính micro Precision@5 nếu mỗi user có đúng 5 vị trí.
4. Trong trường hợp này macro và micro có bằng nhau không? Vì sao?

### Bài 6 — Candidate generation

Một ranker có NDCG@10 cao trên candidate set được tạo sẵn bằng cách giữ toàn bộ item relevant và lấy thêm negative samples. Khi chạy toàn pipeline, NDCG@10 giảm mạnh.

1. Tầng nào có thể là nguyên nhân?
2. Metric nào cần đo riêng cho candidate generation?
3. Vì sao kết quả ranker trên candidate set lý tưởng không đại diện end-to-end?

### Bài 7 — Temporal leakage và exposure bias

Một nhóm đánh giá recommender bằng cách chia interaction ngẫu nhiên, tạo user profile từ toàn bộ lịch sử và coi mọi item chưa click là negative.

1. Nêu ba nguồn bias/leakage trong quy trình.
2. Thiết kế lại temporal split.
3. Cần dữ liệu impression nào để hiểu unclicked item?
4. Vì sao cần A/B test sau offline evaluation?

---

## 22. Đáp án tự đối chiếu

**Bài 1.**

1. Có 3 hit trong 5 vị trí nên Precision@5 = **3/5 = 0,6**.
2. Có 5 relevant nên Recall@5 = **3/5 = 0,6**.
3. Danh sách [A,B,C] có 3 hit nhưng mẫu số cố định K=5 nên Precision@5 = **3/5 = 0,6**.
4. Một số hệ thống chia cho số item thực trả, một số chia cố định K. Hai quy ước cho kết quả khác nhau khi danh sách thiếu vị trí; cần thống nhất để so sánh công bằng.

**Bài 2.**

Vì có 4 relevant và K=5, mẫu số AP@5 là min(5,4)=4.

- Ranking A: hit ở vị trí 1 và 3. AP@5 = (1/1 + 2/3)/4 = **5/12 ≈ 0,4167**.
- Ranking B: hit ở vị trí 2 và 4. AP@5 = (1/2 + 2/4)/4 = **0,25**.
- A tốt hơn vì relevant xuất hiện sớm hơn.
- Cả hai có 2 hit trong 5 vị trí nên Precision@5 đều bằng **0,4**; Precision không xét vị trí.

**Bài 3.**

- DCG@3 = (2²−1)/log₂(2) + 0/log₂(3) + (2³−1)/log₂(4) = 3 + 0 + 3,5 = **6,5**.
- IDCG@3 = 7/log₂(2) + 3/log₂(3) + 0/log₂(4) ≈ **8,8928**.
- NDCG@3 ≈ 6,5/8,8928 = **0,731**.
- NDCG nhỏ hơn 1 vì item relevance 3 bị đặt ở vị trí 3 thay vì vị trí 1 như danh sách lý tưởng.

**Bài 4.**

- Item duy nhất: {A, B, C, D, E, F}, có **6 item**.
- Catalog coverage = 6/200 = **3%**.
- Có 3 trong 4 user nhận ít nhất một item, user coverage = **75%**.
- Coverage cao nhưng Precision thấp có thể cho thấy hệ thống phân phối rộng nhưng relevance chưa tốt; cần kiểm tra candidate filters và ranking.

**Bài 5.**

- u1 Precision@5 = 1/5 = **0,2**.
- u2 Precision@5 = 4/5 = **0,8**.
- Macro = (0,2+0,8)/2 = **0,5**.
- Micro = (1+4)/(5+5) = **0,5**.
- Hai giá trị bằng nhau vì mỗi user có cùng số vị trí K. Nếu số request hoặc số vị trí khác nhau, cách tổng hợp có thể cho kết quả khác.

**Bài 6.**

1. Candidate generation có thể bỏ sót relevant item, hoặc filtering/reranking làm mất item phù hợp.
2. Đo **CandidateRecall** trên tập relevant.
3. Ranker chỉ xếp hạng những item đã được đưa vào. Nếu retrieval bỏ sót item, ranker không thể phục hồi; do đó cần end-to-end metrics.

**Bài 7.**

1. Random split cho phép tương tác tương lai vào train; profile dùng toàn bộ lịch sử gây leakage; unclicked item bị gán negative dù có thể chưa được hiển thị.
2. Chia train trước T1, validation T1–T2 và test sau T2; mỗi profile chỉ dùng tương tác trước thời điểm dự đoán.
3. Ghi impression, item_id, user_id, timestamp, vị trí, trang/ngữ cảnh và trạng thái hiển thị; phân biệt impression không click với item chưa từng được xem.
4. Offline log không mô phỏng đầy đủ phản ứng với ranking mới và có exposure bias; A/B test kiểm tra tác động trên hành vi thực và guardrails.

## 23. Ghi nhớ

- Đánh giá recommender phải bắt đầu từ **relevance, candidate set, K và thời điểm dự đoán**.
- **Precision@K** chia số hit cho K; **Recall@K** chia số hit cho tổng relevant item của user.
- **AP@K/MAP@K** thưởng item relevant xuất hiện sớm; cần ghi rõ mẫu số và user đủ điều kiện.
- **NDCG@K** dùng gain và discount để xét cả mức relevance lẫn vị trí.
- **Catalog coverage** đo độ rộng item được gợi ý; **user coverage** đo tỷ lệ user nhận được gợi ý hợp lệ.
- Diversity và novelty bổ sung góc nhìn về khám phá nhưng cần cân bằng với relevance.
- Macro average cho mỗi user trọng số ngang nhau; micro average phản ánh tổng hit trên toàn tập.
- Candidate recall cần được đo riêng; ranking tốt trên candidate set không bảo đảm end-to-end tốt.
- Temporal split, profile trước cutoff, catalog đúng thời điểm và negative sampling có căn cứ giúp tránh leakage.
- Offline metric chịu ảnh hưởng của exposure/position bias; A/B test và guardrails xác nhận tác động thực tế.

Một recommender tốt không chỉ đưa nhiều item đúng vào top-K. Nó cần **đặt item phù hợp ở vị trí hữu ích, phục vụ được nhiều người dùng, khai thác catalog hợp lý và duy trì chất lượng khi đánh giá trên dữ liệu tương lai**.
