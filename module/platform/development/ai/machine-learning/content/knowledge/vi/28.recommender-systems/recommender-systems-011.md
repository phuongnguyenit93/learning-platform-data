# Cân bằng mức liên quan, đa dạng, mới lạ và mục tiêu kinh doanh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao danh sách gợi ý cần cân bằng relevance, diversity, novelty và utility kinh doanh.
2. Phân biệt mức liên quan của từng item với chất lượng tổng thể của cả danh sách.
3. Đo đa dạng bằng độ khác biệt giữa item, độ phủ danh mục và độ đa dạng theo thuộc tính.
4. Đo novelty dựa trên độ phổ biến và hiểu vì sao item hiếm không mặc nhiên hữu ích.
5. Áp dụng Maximal Marginal Relevance (MMR) hoặc greedy re-ranking để giảm các item trùng lặp trong top-K.
6. Đưa mục tiêu kinh doanh vào hệ gợi ý bằng điểm utility, quota và ràng buộc cứng/mềm.
7. Phân tích trade-off, chọn trọng số hoặc ngưỡng theo validation và kiểm tra chất lượng theo phân khúc.
8. Đánh giá offline/online bằng ranking metrics, diversity, novelty, business outcomes và các chỉ số bảo vệ trải nghiệm.

Bài thuộc chương **Hệ gợi ý** của module **AI_MACHINE_LEARNING**. Một danh sách có thể chứa các item rất liên quan nhưng gần như giống nhau; ngược lại, một danh sách đa dạng có thể gồm nhiều item khác biệt nhưng không phù hợp với nhu cầu. Hệ gợi ý thực tế cần cân bằng chất lượng liên quan với sự phong phú, khả năng khám phá và mục tiêu sản phẩm. Bài học tập trung vào bước re-ranking sau khi đã tạo ứng viên và có điểm liên quan ban đầu.

## 1. Vì sao không chỉ tối đa hóa relevance?

Giả sử một người học vừa xem khóa học Python cơ bản. Một hệ gợi ý chỉ tối đa hóa relevance có thể trả về:

- Python cơ bản: bài học 1.
- Python cơ bản: bài học 2.
- Python cơ bản: bài tập 1.
- Python cơ bản: bài tập 2.
- Python cơ bản: bài kiểm tra cuối chương.

Từng item có thể liên quan cao, nhưng cả danh sách quá giống nhau. Người học có thể muốn một lựa chọn khác như SQL nhập môn, trực quan hóa dữ liệu hoặc một dự án thực hành.

Một danh sách tốt thường cần bốn thành phần:

- **Relevance (mức liên quan):** item có phù hợp với nhu cầu/ngữ cảnh người dùng không?
- **Diversity (đa dạng):** các item trong danh sách có đủ khác nhau để người dùng có lựa chọn không?
- **Novelty (mới lạ):** item có đem lại điều người dùng chưa thường xuyên thấy hoặc chưa biết đến không?
- **Business utility (giá trị kinh doanh):** danh sách có hỗ trợ mục tiêu sản phẩm như chuyển đổi, khám phá catalog, sử dụng hiệu quả tồn kho hoặc chiến dịch không?

Không thành phần nào nên được tối đa hóa một cách tách biệt. Mục tiêu là tìm một danh sách phù hợp với người dùng và bối cảnh triển khai.

## 2. Relevance là nền tảng của danh sách

Relevance có thể được ước lượng từ:

- Lịch sử click, xem, lưu, mua hoặc hoàn thành.
- Nội dung và metadata của item.
- Ngữ cảnh hiện tại như truy vấn, trang, thiết bị hoặc thời điểm.
- Mô hình collaborative filtering, content-based hoặc ranking model.
- Phản hồi trực tiếp như rating hoặc lựa chọn chủ đề.

Gọi \(r(u,i)\) là điểm liên quan giữa người dùng \(u\) và item \(i\). Relevance có thể là xác suất tương tác, logit, điểm xếp hạng hoặc score tùy mô hình.

Điểm relevance cao giúp item có khả năng đáp ứng nhu cầu. Tuy nhiên, nó không nói item có trùng với các item khác trong danh sách hay không.

### Cần chuẩn hóa score trước khi kết hợp

Các tín hiệu có thể nằm trên thang đo rất khác nhau:

- Relevance từ 0 đến 1.
- Novelty từ 0 đến 15 bit.
- Margin hoặc business utility từ vài đơn vị đến hàng nghìn.
- Similarity từ 0 đến 1 hoặc từ -1 đến 1.

Không nên cộng trực tiếp các score thô. Có thể dùng:

- Min-max scaling trên candidate pool.
- Rank percentile.
- Log transform cho phân phối lệch.
- Chuẩn hóa theo thống kê train/validation.
- Calibration nếu score cần được hiểu như xác suất.

Chuẩn hóa theo từng request có thể hữu ích để xếp hạng trong request đó, nhưng không làm score trở thành xác suất có ý nghĩa giữa các request. Phải kiểm tra cách chuẩn hóa trên validation và tránh dùng thống kê từ test.

## 3. Đa dạng của một danh sách là gì?

Đa dạng là mức khác biệt giữa các item trong cùng một danh sách. Có nhiều góc nhìn:

### Đa dạng theo nội dung

Hai item có thể khác chủ đề, kỹ năng, tác giả, thương hiệu, loại sản phẩm hoặc định dạng.

Ví dụ danh sách khóa học có thể gồm:

- Một khóa Python.
- Một khóa SQL.
- Một khóa trực quan hóa.
- Một dự án phân tích dữ liệu.

### Đa dạng theo người tạo hoặc nguồn

Giới hạn việc một tác giả, nhà cung cấp hoặc thương hiệu chiếm toàn bộ danh sách. Điều này có thể giảm cảm giác lặp lại và tăng khả năng khám phá.

### Đa dạng theo hình thức

Kết hợp video, bài đọc, bài tập, khóa học hoặc sản phẩm theo cách phù hợp với bối cảnh.

### Đa dạng theo mức độ

Một danh sách học tập có thể bao gồm nội dung nhập môn, trung cấp và nâng cao, nhưng cần phù hợp năng lực người học. Đa dạng không có nghĩa trộn ngẫu nhiên mọi cấp độ.

## 4. Intra-list diversity

Một cách đo phổ biến là tính độ khác biệt trung bình giữa mọi cặp item trong danh sách.

Nếu \(sim(i,j)\) là độ tương đồng nằm trong [0,1], thì:

\[
\boxed{
ILD(L)=
\frac{2}{|L|(|L|-1)}
\sum_{\substack{i,j\in L\\i<j}}
(1-sim(i,j)).
}
\]

Trong đó \(L\) là danh sách được đánh giá. ILD cao hơn biểu thị các item ít giống nhau hơn theo hàm similarity đã chọn.

Similarity có thể được tính từ:

- Cùng danh mục hoặc thuộc tính metadata.
- Cosine similarity của embedding nội dung.
- Jaccard similarity của tập tag.
- Khoảng cách giữa vector đặc trưng đã chuẩn hóa.

### Lưu ý khi diễn giải ILD

- ILD phụ thuộc cách định nghĩa similarity.
- Nếu embedding không đại diện tốt cho ý nghĩa item, ILD có thể đánh giá sai cảm nhận người dùng.
- Một danh sách gồm các item hoàn toàn khác chủ đề có thể có ILD cao nhưng relevance thấp.
- Với danh sách chỉ có một item, ILD không xác định; cần bỏ qua hoặc báo riêng.

ILD nên được xem cùng relevance và phản hồi người dùng, không phải mục tiêu độc lập.

## 5. Đa dạng theo danh mục và quota

Đôi khi không cần tính similarity vector. Có thể kiểm soát trực tiếp thành phần danh sách:

- Tối đa 3 item cùng category.
- Không quá 2 item cùng creator.
- Có ít nhất 2 loại nội dung nếu đủ ứng viên phù hợp.
- Không để một thương hiệu chiếm quá 40% danh sách.

Đây là **quota-based diversity**. Cách này dễ giải thích và vận hành, nhưng có thể cứng nhắc nếu taxonomy không tốt hoặc một danh mục thực sự phù hợp nhất.

Một số chỉ số đơn giản:

- **Category coverage@K:** số danh mục khác nhau trong top-K.
- **Creator coverage@K:** số nhà sáng tạo/nhà cung cấp khác nhau.
- **Entropy:** mức phân tán item theo nhóm.

Nếu \(p_g\) là tỷ lệ item trong danh sách thuộc nhóm \(g\), entropy:

\[
H(L)=-\sum_g p_g\log p_g.
\]

Entropy cao cho biết phân phối item giữa các nhóm đều hơn. Nó không khẳng định các nhóm đó phù hợp với người dùng.

## 6. Novelty — đưa item ít quen thuộc vào danh sách

Novelty mô tả mức độ ít phổ biến hoặc ít được người dùng biết đến của item. Một công thức thường dùng dựa trên self-information:

\[
\boxed{Novelty(i)=-\log_2 P(i),}
\]

trong đó \(P(i)\) là xác suất item được tương tác trong một phân phối tham chiếu.

Item càng hiếm thì novelty càng cao.

Ví dụ:

- Item được 50% người dùng tương tác có novelty thấp.
- Item được 1% người dùng tương tác có novelty cao hơn.
- Item chưa có tương tác có thể có novelty rất cao, nhưng chưa chắc có giá trị.

### Ước lượng popularity có smoothing

Để tránh log của 0, có thể dùng:

\[
P(i)=\frac{c_i+\alpha}
{\sum_j c_j+\alpha |I|},
\]

trong đó:

- \(c_i\) là số người dùng hoặc số tương tác của item \(i\).
- \(\alpha>0\) là hệ số smoothing.
- \(|I|\) là số item trong catalog tham chiếu.

Nên dùng thống kê popularity từ giai đoạn train hoặc một cửa sổ lịch sử tại thời điểm truy vấn. Không dùng tương tác tương lai để tính novelty trong đánh giá lịch sử.

## 7. Novelty cá nhân hóa

Item phổ biến toàn cục có thể vẫn mới với một người dùng cụ thể. Ngược lại, item ít phổ biến có thể đã quá quen thuộc với người dùng đó.

Có thể định nghĩa novelty theo người dùng:

\[
Novelty(u,i)=-\log_2 P(i\mid u\text{ đã biết}),
\]

nhưng cần xác định phân phối tham chiếu phù hợp. Một cách thực tế hơn là đo:

- Item chưa từng được người dùng xem hoặc tương tác.
- Item thuộc chủ đề chưa xuất hiện trong lịch sử của người dùng.
- Item có nội dung khác biệt với những item người dùng đã tiêu thụ.

Không nên xem mọi item chưa tương tác là mới lạ hữu ích. Có thể người dùng chưa từng thấy item vì item không phù hợp, không khả dụng hoặc chưa được hiển thị.

## 8. Serendipity — bất ngờ nhưng vẫn hữu ích

Serendipity thường được hiểu là gợi ý có tính bất ngờ nhưng vẫn có giá trị với người dùng.

Phân biệt:

- Novelty: item ít phổ biến hoặc ít quen thuộc.
- Diversity: item khác với các item khác trong danh sách.
- Serendipity: item khác với kỳ vọng thông thường của người dùng nhưng vẫn được đánh giá là phù hợp/hữu ích.

Một item hiếm và không liên quan có novelty cao nhưng serendipity thấp. Một item hơi bất ngờ nhưng giúp người dùng khám phá kỹ năng họ cần có thể có serendipity cao.

Đo serendipity khó hơn vì cần mô hình hóa kỳ vọng người dùng hoặc thu thập phản hồi. Có thể kết hợp:

- Khoảng cách với lịch sử người dùng.
- Relevance score.
- Phản hồi hữu ích/bất ngờ từ người dùng.
- Khảo sát hoặc đánh giá chuyên gia.

Không nên dùng novelty như đại diện hoàn toàn cho serendipity.

## 9. Mục tiêu kinh doanh trong hệ gợi ý

Business utility có thể bao gồm:

- Xác suất chuyển đổi nhân với giá trị đơn hàng hoặc margin.
- Tỷ lệ hoàn thành khóa học hoặc kích hoạt tính năng.
- Khả năng sử dụng hiệu quả tồn kho hoặc số chỗ còn lại.
- Hỗ trợ chiến dịch có thời hạn.
- Giới thiệu nội dung mới hoặc nhà cung cấp mới đủ điều kiện.
- Giảm chi phí trả hàng, hủy đơn hoặc hỗ trợ.

Gọi \(b(u,i)\) là business utility của item \(i\) với người dùng \(u\). Giá trị này có thể là điểm dự báo, utility đã chuẩn hóa hoặc bonus theo chính sách.

### Không đồng nhất doanh thu với giá trị người dùng

Nếu chỉ tối đa hóa margin, hệ thống có thể đẩy item đắt hơn dù ít phù hợp. Nếu chỉ tối đa hóa conversion ngắn hạn, hệ thống có thể lặp lại các item dễ bán và làm giảm khám phá hoặc giữ chân dài hạn.

Nên xem business utility là một thành phần có giới hạn, đồng thời đặt guardrail cho relevance, chất lượng, quyền lợi người dùng và trải nghiệm dài hạn.

## 10. Hard constraints và soft business objectives

Phân biệt hai loại quy tắc:

### Hard constraints

Item phải thỏa điều kiện trước khi được xếp hạng:

- Đang hoạt động và có thể cung cấp.
- Có tồn kho hoặc chỗ trống.
- Hợp lệ với khu vực, ngôn ngữ, độ tuổi và quyền truy cập.
- Không bị người dùng chặn hoặc đánh dấu không quan tâm.
- Không vi phạm chính sách nội dung.

Hard constraints thường được thực thi bằng candidate filtering. Không nên để một bonus kinh doanh đưa item không hợp lệ vào danh sách.

### Soft objectives

Đây là các mục tiêu có thể cân bằng:

- Ưu tiên item mới ra mắt.
- Tăng độ phủ nhà cung cấp.
- Ưu tiên danh mục đang cần phát triển.
- Cải thiện margin trong một giới hạn.
- Khuyến khích khám phá nội dung ít phổ biến.

Soft objective có thể được cộng vào score hoặc đưa vào thuật toán re-ranking. Trọng số phải được đánh giá và giám sát.

## 11. Mô hình kết hợp nhiều mục tiêu

Một hàm điểm đơn giản cho từng item:

\[
\boxed{
S(u,i)=
\alpha \widetilde r(u,i)
+\beta \widetilde n(u,i)
+\gamma \widetilde b(u,i),
}
\]

trong đó:

- \(\widetilde r\): relevance đã chuẩn hóa.
- \(\widetilde n\): novelty đã chuẩn hóa.
- \(\widetilde b\): business utility đã chuẩn hóa.
- \(\alpha,\beta,\gamma\): trọng số không âm.

Nếu chỉ dùng công thức này để xếp từng item độc lập, danh sách vẫn có thể chứa nhiều item tương tự nhau. Vì diversity là thuộc tính của cả danh sách, cần thêm một thành phần list-aware hoặc re-ranking.

### Mục tiêu theo cả danh sách

Có thể viết:

\[
U(L\mid u)=
\alpha Rel(L\mid u)
+\beta Div(L)
+\gamma Nov(L\mid u)
+\delta Biz(L\mid u).
\]

Trong đó \(L\) là danh sách top-K. Các thành phần cần được định nghĩa và chuẩn hóa để có thể so sánh. Bài toán thường chịu thêm ràng buộc item hợp lệ, số lượng danh sách và quota nhóm.

Trọng số không phải chân lý cố định. Thay đổi trọng số sẽ tạo trade-off khác nhau; phải chọn theo mục tiêu sản phẩm và kiểm tra bằng validation/online experiment.

## 12. Maximal Marginal Relevance (MMR)

MMR là một cách greedy re-ranking chọn item tiếp theo dựa trên cả relevance và mức độ khác biệt so với các item đã chọn.

Với danh sách hiện tại \(L\), chọn item:

\[
\boxed{
i^*=\arg\max_{i\in C\setminus L}
\left[
\lambda Rel(u,i)
-(1-\lambda)\max_{j\in L}sim(i,j)
\right].
}
\]

Trong đó:

- \(C\) là tập ứng viên.
- \(L\) là danh sách đã chọn.
- \(Rel(u,i)\) là relevance.
- \(sim(i,j)\) là similarity giữa hai item.
- \(\lambda\in[0,1]\) điều khiển cân bằng relevance và novelty/diversity tương đối.

Khi danh sách chưa có item nào, có thể chọn item có relevance cao nhất hoặc quy ước redundancy bằng 0.

### Diễn giải lambda

- \(\lambda=1\): chỉ tối đa hóa relevance; không phạt trùng lặp.
- \(\lambda\) gần 1: ưu tiên relevance nhưng vẫn giảm item quá giống nhau.
- \(\lambda\) gần 0: ưu tiên khác biệt; có thể chọn item khác biệt nhưng ít liên quan.
- \(\lambda=0\): chỉ tối thiểu hóa similarity với danh sách hiện tại, không phù hợp nếu không có relevance guardrail.

MMR là heuristic greedy; nó không đảm bảo tìm được danh sách tối ưu toàn cục cho mọi hàm utility.

## 13. Mở rộng MMR với novelty và business utility

Có thể mở rộng điểm chọn tiếp theo:

\[
\begin{aligned}
Score(i\mid L,u)=
&\alpha \widetilde{Rel}(u,i)
+\beta \widetilde{Nov}(u,i)\\
&+\gamma \widetilde{Biz}(u,i)
-\delta Redundancy(i,L).
\end{aligned}
\]

Một định nghĩa redundancy đơn giản:

\[
Redundancy(i,L)=
\max_{j\in L}sim(i,j).
\]

Với danh sách rỗng, đặt redundancy bằng 0. Các trọng số \(\alpha,\beta,\gamma,\delta\) cần được chọn để điểm có ý nghĩa và không bị một thành phần áp đảo chỉ vì khác thang đo.

### Tránh cộng novelty hai lần

Trong MMR chuẩn, penalty similarity với danh sách đã chọn đã khuyến khích item khác biệt. Nếu novelty score cũng đo đúng cùng một khái niệm khác biệt, cộng cả hai có thể phạt trùng lặp quá mạnh. Nên xác định rõ:

- Novelty đo mức độ ít phổ biến hoặc ít quen thuộc.
- Redundancy đo mức độ giống với item đã chọn.

Hai tín hiệu này có thể bổ sung nhau, nhưng cần kiểm tra tương quan và tác động khi tuning.

## 14. Greedy re-ranking với quota

Một quy trình re-ranking thường gồm:

1. Lấy candidate pool đủ lớn từ mô hình retrieval/ranking.
2. Loại item vi phạm hard constraints.
3. Chuẩn hóa relevance, novelty và business utility.
4. Chọn item đầu tiên có utility cao.
5. Với mỗi vị trí tiếp theo, tính điểm marginal dựa trên danh sách đã chọn.
6. Bỏ qua item vi phạm quota category/creator.
7. Lặp đến khi đủ K hoặc hết ứng viên.

Ví dụ quota:

- Tối đa 3 item cùng category.
- Tối đa 2 item cùng creator.
- Nếu có đủ ứng viên đạt relevance tối thiểu, danh sách có ít nhất 3 category.

Quota tối thiểu cần được áp dụng mềm hoặc có fallback nếu không có đủ item phù hợp. Không nên lấp danh sách bằng item relevance thấp chỉ để đạt diversity quota.

## 15. Chọn trọng số và phân tích Pareto

Giả sử có ba cấu hình:

- A: relevance cao, diversity thấp.
- B: relevance vừa phải, diversity cao.
- C: relevance và diversity đều khá.

Một cấu hình bị **Pareto-dominated** nếu có cấu hình khác không kém ở mọi mục tiêu và tốt hơn ở ít nhất một mục tiêu. Các cấu hình không bị chi phối tạo thành Pareto frontier.

### Quy trình thực nghiệm

1. Chọn một lưới nhỏ các trọng số MMR/novelty/business.
2. Chạy trên cùng validation split và cùng candidate pool.
3. Đo NDCG@K hoặc Recall@K, ILD, novelty, coverage và business outcomes.
4. Loại cấu hình bị Pareto-dominated.
5. Chọn cấu hình phù hợp với yêu cầu sản phẩm và guardrail.
6. Xác nhận trên test độc lập hoặc A/B test.

Không nên chỉ chọn cấu hình có tổng điểm cao nhất nếu các thành phần được cộng với trọng số tùy ý. Hãy giữ bảng metric riêng để người ra quyết định nhìn thấy trade-off.

### Constrained optimization

Thay vì tối đa hóa một tổng điểm, có thể đặt:

\[
\max_L Rel(L\mid u)
\]

với điều kiện:

\[
Div(L)\ge d_{\min},\qquad
Nov(L)\ge n_{\min},
\]

cùng hard constraints về khả dụng và chính sách.

Hoặc tối đa hóa business utility trong khi yêu cầu relevance/NDCG không giảm quá một ngưỡng cho phép so với baseline. Cách này giúp bảo vệ chất lượng người dùng khi mục tiêu kinh doanh thay đổi.

## 16. Guardrails và công bằng trong phân phối gợi ý

Re-ranking có thể làm tăng exposure cho một số nhóm item hoặc nhà cung cấp. Cần theo dõi:

- Phân phối exposure theo creator, category hoặc supplier.
- Item mới có cơ hội được khám phá hay không.
- Các nhóm item nhỏ có bị loại khỏi danh sách không.
- Chất lượng relevance theo từng phân khúc người dùng.
- Tỷ lệ item được ưu tiên vì business rule và hiệu quả thực tế của chúng.

Nếu có quota cho supplier, cần kiểm tra rằng quota không làm giảm chất lượng hoặc tạo phân phối bất hợp lý. Công bằng trong hệ gợi ý phụ thuộc mục tiêu sản phẩm, chính sách và nhóm chịu tác động; không có một metric duy nhất phù hợp mọi tình huống.

### Guardrails có thể dùng

- NDCG@K không thấp hơn baseline quá mức \(\epsilon\).
- Tỷ lệ cảnh báo/ẩn/bỏ qua không vượt ngưỡng.
- Không nhóm nào có relevance suy giảm quá mức đã định.
- Không item hết hàng hoặc không đủ điều kiện xuất hiện.
- Giới hạn exposure tối đa cho một creator hoặc category nếu có căn cứ.

Các ngưỡng cần được xác định trước thử nghiệm, không điều chỉnh sau khi xem test để làm kết quả đẹp hơn.

## 17. Đánh giá offline: relevance, diversity, novelty và business

Một bảng đánh giá nên có nhiều cột:

| Mục tiêu | Metric ví dụ | Câu hỏi |
|---|---|---|
| Relevance | NDCG@K, Recall@K, Precision@K, Hit Rate@K | Người dùng có nhận được item phù hợp không? |
| Diversity | ILD@K, category coverage, creator coverage | Danh sách có tránh lặp lại không? |
| Novelty | Average self-information, long-tail exposure | Có giới thiệu item ít phổ biến không? |
| Business | Expected margin, conversion proxy, inventory utilization | Có hỗ trợ mục tiêu sản phẩm không? |
| Guardrails | Complaint/hide rate, availability violations, segment quality | Có gây hại trải nghiệm hoặc vi phạm chính sách không? |

### Đánh giá theo cùng candidate pool

Để so sánh công bằng re-ranking:

- Dùng cùng candidate pool trước re-ranking.
- Dùng cùng user set, cutoff và relevance labels.
- Chỉ thay cách sắp xếp hoặc quota.
- Báo cả kết quả trước và sau re-ranking.

Nếu mỗi phương án có candidate pool khác nhau, cần tách riêng tác động của retrieval và re-ranking.

### Temporal evaluation

Train và popularity/novelty statistics chỉ dùng dữ liệu trước thời điểm dự đoán. Validation/test dùng tương tác tương lai trong cửa sổ đánh giá. Catalog availability, inventory và campaign status cần được dựng lại theo thời điểm tương ứng nếu chúng thay đổi theo thời gian.

## 18. Đánh giá online và A/B testing

Offline metrics không phản ánh đầy đủ cách người dùng phản ứng với sự thay đổi danh sách. Re-ranking có thể thay đổi item được nhìn thấy, từ đó làm thay đổi dữ liệu tương tác tiếp theo.

Trong A/B test, có thể đo:

- CTR và conversion/enrollment rate.
- Completion, watch time hoặc thời gian sử dụng có ích.
- Retention và tần suất quay lại.
- Doanh thu hoặc margin trên mỗi người dùng/phiên.
- Catalog coverage và long-tail exposure.
- Hide, dismiss, complaint, return hoặc cancellation rate.

### Chọn primary metric và guardrail

Trước khi chạy thử:

1. Chọn một primary metric phản ánh mục tiêu chính.
2. Chọn guardrail để bảo vệ relevance, chất lượng và trải nghiệm.
3. Xác định đơn vị randomization (user, session hoặc account).
4. Chọn thời gian thử đủ bao phủ chu kỳ sử dụng.
5. Kiểm tra sample ratio mismatch và dữ liệu logging.
6. Báo cả tác động trung bình và theo phân khúc.

Không kết luận chỉ từ CTR. Một danh sách có thể tăng click nhưng giảm completion hoặc tăng hủy đơn.

## 19. Ví dụ Python: greedy MMR kết hợp novelty và business utility

Ví dụ dưới đây giả định đã có candidate pool cho một người dùng. Các score relevance, novelty và business utility đã được chuẩn hóa về [0,1]. Ma trận similarity có index và column là item_id, giá trị nằm trong [0,1].

~~~python
import pandas as pd

def rerank_candidates(
    candidates,
    similarity,
    top_k=10,
    relevance_weight=0.65,
    novelty_weight=0.15,
    business_weight=0.10,
    redundancy_weight=0.10,
    max_per_category=3,
):
    weights = [
        relevance_weight,
        novelty_weight,
        business_weight,
        redundancy_weight,
    ]
    if any(weight < 0 for weight in weights):
        raise ValueError("Weights must be non-negative.")
    if abs(sum(weights) - 1.0) > 1e-8:
        raise ValueError("Weights must sum to 1.")

    pool = candidates.loc[
        candidates["eligible"].astype(bool)
    ].copy()
    selected_rows = []
    selected_ids = []
    category_counts = {}

    while len(selected_rows) < top_k and not pool.empty:
        best_index = None
        best_score = float("-inf")

        for index, row in pool.iterrows():
            category = row["category"]
            if category_counts.get(category, 0) >= max_per_category:
                continue

            if selected_ids:
                redundancy = max(
                    float(similarity.loc[row["item_id"], chosen_id])
                    for chosen_id in selected_ids
                )
            else:
                redundancy = 0.0

            score = (
                relevance_weight * row["relevance_norm"]
                + novelty_weight * row["novelty_norm"]
                + business_weight * row["business_norm"]
                - redundancy_weight * redundancy
            )

            if score > best_score:
                best_score = score
                best_index = index

        if best_index is None:
            break

        chosen = pool.loc[best_index]
        selected_rows.append(chosen)
        selected_ids.append(chosen["item_id"])
        category = chosen["category"]
        category_counts[category] = category_counts.get(category, 0) + 1
        pool = pool.drop(index=best_index)

    if not selected_rows:
        return pd.DataFrame(columns=list(candidates.columns))

    result = pd.DataFrame(selected_rows).copy()
    result["rank"] = range(1, len(result) + 1)
    return result
~~~

Đoạn mã là heuristic minh họa. Trong sản phẩm:

- Phải áp dụng hard filters trước khi gọi hàm.
- Candidate pool cần đủ lớn để quota không làm danh sách rỗng.
- Ma trận similarity phải được tính từ biểu diễn phù hợp và cùng phiên bản item.
- Score cần chuẩn hóa theo cách nhất quán.
- Nên kiểm tra tie-breaking, item trùng ID và dữ liệu thiếu.
- Trọng số phải được chọn bằng validation và thử nghiệm có guardrail.

## 20. Ví dụ Python: đo ILD, category coverage và novelty

Ví dụ sau đánh giá một danh sách item đã được xếp hạng. Ma trận similarity có cùng index/column là item_id.

~~~python
import numpy as np

def list_diversity_metrics(
    item_ids,
    similarity,
    item_popularity,
    categories,
    smoothing=1.0,
):
    item_ids = list(item_ids)
    n_items = len(item_ids)

    if n_items == 0:
        return {
            "ild": np.nan,
            "category_coverage": 0,
            "mean_novelty_bits": np.nan,
        }

    pair_distances = []
    for i in range(n_items):
        for j in range(i + 1, n_items):
            pair_distances.append(
                1.0 - float(similarity.loc[item_ids[i], item_ids[j]])
            )

    ild = (
        float(np.mean(pair_distances))
        if pair_distances else np.nan
    )

    unique_categories = {
        categories[item_id] for item_id in item_ids
    }

    total = sum(item_popularity.values())
    n_catalog_items = max(len(item_popularity), 1)
    denominator = total + smoothing * n_catalog_items

    novelty_values = []
    for item_id in item_ids:
        count = item_popularity.get(item_id, 0)
        probability = (count + smoothing) / denominator
        novelty_values.append(-np.log2(probability))

    return {
        "ild": ild,
        "category_coverage": len(unique_categories),
        "mean_novelty_bits": float(np.mean(novelty_values)),
    }
~~~

Các chỉ số trong ví dụ cần được tính trên cùng catalog snapshot và thống kê popularity chỉ từ dữ liệu lịch sử. Nếu similarity có giá trị ngoài [0,1], cần chuyển đổi hoặc định nghĩa lại dissimilarity trước khi tính ILD.

## 21. Phân tích lỗi và lựa chọn chính sách

Khi relevance tăng nhưng diversity giảm, cần xem:

- Top-K có bị tập trung vào một category/creator không?
- Candidate pool đã đủ đa dạng trước re-ranking chưa?
- Similarity có phản ánh đúng nội dung không?
- Lambda hoặc redundancy penalty có quá thấp không?
- Có quota phù hợp với sản phẩm không?

Khi novelty tăng nhưng relevance giảm:

- Novelty có đang thưởng quá mạnh cho item không có bằng chứng chất lượng?
- Popularity baseline có bị tính trên catalog sai thời điểm?
- Item mới có metadata hoặc relevance model đủ tốt không?
- Có thể giới hạn novelty bonus hoặc đặt relevance floor không?

Khi business utility tăng nhưng phản hồi người dùng xấu đi:

- Bonus kinh doanh có lấn át relevance không?
- Chiến dịch có làm danh sách lặp lại hoặc thiếu đa dạng không?
- Chỉ số ngắn hạn có đang đánh đổi retention hoặc satisfaction không?
- Có cần chuyển một số mục tiêu thành constraint thay vì bonus không?

Phân tích nên theo user segment, item category, creator và thời gian; trung bình toàn hệ thống có thể che giấu nhóm bị ảnh hưởng tiêu cực.

## 22. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Chỉ tối đa hóa relevance | Top-K có thể lặp nhiều item tương tự | Dùng list-aware re-ranking |
| Tối đa hóa diversity mà bỏ relevance | Danh sách khác nhau nhưng không hữu ích | Đặt relevance floor hoặc guardrail |
| Đồng nhất novelty với serendipity | Item hiếm có thể không phù hợp | Kết hợp novelty với relevance và phản hồi |
| Cộng score thô khác thang đo | Một tín hiệu có thể áp đảo | Chuẩn hóa và kiểm tra phân phối |
| Dùng MMR mà similarity kém | Penalty trùng lặp sai hướng | Kiểm định embedding/metadata similarity |
| Tính novelty bằng dữ liệu tương lai | Leakage trong đánh giá | Dùng popularity snapshot theo cutoff |
| Đưa item không hợp lệ vào bằng bonus | Vi phạm điều kiện sản phẩm | Hard filter trước re-ranking |
| Đặt quota quá cứng | Có thể ép item relevance thấp vào danh sách | Quota có fallback và relevance floor |
| Tuning trọng số trên test | Test mất tính độc lập | Chọn trên validation, xác nhận test |
| Chỉ báo một tổng điểm | Che giấu trade-off giữa các mục tiêu | Báo metric riêng và Pareto frontier |
| Tối ưu doanh thu ngắn hạn đơn độc | Có thể giảm trải nghiệm dài hạn | Dùng guardrails và đo retention/satisfaction |
| Bỏ qua phân khúc | Trung bình tốt nhưng một nhóm bị giảm chất lượng | Báo kết quả theo segment |

## 23. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Relevance và diversity

Một danh sách top-5 có relevance lần lượt rất cao nhưng cả 5 item đều thuộc cùng một khóa học và có similarity gần 1.

1. Vì sao danh sách có thể không tốt dù từng item liên quan?
2. Metric nào có thể phản ánh sự lặp lại?
3. Nêu một cách cải thiện mà không làm relevance giảm quá mạnh.

### Bài 2 — Novelty

Item A được 50% người dùng tương tác; item B được 1% người dùng tương tác. Dùng novelty \(=-\log_2 P(i)\).

1. Tính novelty của mỗi item.
2. Item nào mới lạ hơn?
3. Vì sao không nên luôn ưu tiên item B?

### Bài 3 — MMR

Một candidate có relevance 0,9 và similarity tối đa với danh sách hiện tại là 0,95. Candidate khác có relevance 0,8 và similarity tối đa là 0,2. Dùng MMR:

\[
MMR=\lambda Rel-(1-\lambda)Redundancy.
\]

Với \(\lambda=0,7\), candidate nào được chọn? Giải thích trade-off.

### Bài 4 — Hard constraint và soft objective

Một item có business utility rất cao nhưng đã hết hàng. Có nên để item xuất hiện nếu cộng đủ business bonus? Vì sao?

### Bài 5 — Pareto

Ba cấu hình có metric:

| Cấu hình | NDCG@10 | ILD@10 |
|---|---:|---:|
| A | 0,42 | 0,20 |
| B | 0,40 | 0,35 |
| C | 0,38 | 0,18 |

1. Cấu hình nào bị Pareto-dominated?
2. Vì sao chưa thể chọn giữa A và B chỉ từ bảng này?
3. Nêu các metric/guardrail cần xem thêm.

### Bài 6 — Thiết kế đánh giá

Một nhóm tăng business utility và novelty bằng re-ranking; CTR tăng nhưng completion giảm. Bạn sẽ kiểm tra những gì và đặt primary metric/guardrail ra sao?

### Gợi ý tự đối chiếu

1. Các item quá giống nhau tạo ít lựa chọn; ILD hoặc category/creator coverage phản ánh mức lặp. Dùng MMR hoặc quota mềm, giữ relevance floor và so NDCG trước/sau.
2. Novelty(A) \(=-\log_2(0,5)=1\) bit; novelty(B) \(=-\log_2(0,01)\approx6,64\) bit. B mới lạ hơn nhưng có thể ít liên quan hoặc chất lượng chưa được kiểm chứng.
3. Candidate A: \(0,7(0,9)-0,3(0,95)=0,345\). Candidate B: \(0,7(0,8)-0,3(0,2)=0,50\). B được chọn vì ít trùng lặp hơn trong khi relevance vẫn cao.
4. Không. Hết hàng là hard constraint nên item phải bị loại trước khi tính soft score.
5. C bị A chi phối vì A có NDCG và ILD đều cao hơn. A và B có trade-off: A relevance cao hơn, B diversity cao hơn. Cần xem novelty, business utility, coverage, satisfaction và guardrails theo nhóm.
6. Kiểm tra completion theo cohort, loại nội dung, vị trí và chất lượng traffic; xác định CTR có tăng click tò mò nhưng giảm phù hợp hay không. Có thể chọn completion hoặc giá trị sử dụng làm primary metric, CTR là metric chẩn đoán, NDCG/relevance và complaint/hide rate là guardrails.

## 24. Checklist trước khi chốt chính sách re-ranking

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Relevance | Candidate score có phản ánh đúng nhu cầu người dùng không? |
| Diversity | Similarity/metadata có đo đúng mức lặp không? |
| Novelty | Popularity snapshot có đúng cutoff và có smoothing không? |
| Serendipity | Item bất ngờ có vẫn hữu ích theo phản hồi không? |
| Business | Utility có được chuẩn hóa và giới hạn không? |
| Hard filters | Item không khả dụng hoặc không hợp lệ đã bị loại chưa? |
| Re-ranking | MMR/greedy có xử lý danh sách rỗng, tie và quota không? |
| Weights | Trọng số được chọn trên validation và có phân tích Pareto không? |
| Guardrails | Relevance, trải nghiệm và chất lượng theo nhóm có ngưỡng bảo vệ không? |
| Offline | Cùng candidate pool, cutoff, user set và relevance definition chưa? |
| Online | Có primary metric, guardrails, randomization unit và thời gian thử chưa? |
| Exposure | Có logging impression và theo dõi phân phối exposure không? |
| Monitoring | Có theo dõi drift, catalog changes, coverage và danh sách rỗng không? |
| Reproducibility | Có lưu model, weights, rules, cutoff, seed và catalog snapshot không? |

**Ghi nhớ:** Relevance bảo đảm danh sách phù hợp; diversity giảm lặp lại giữa các item; novelty khuyến khích khám phá; business utility hỗ trợ mục tiêu sản phẩm. Dùng MMR hoặc greedy re-ranking để chọn item theo lợi ích biên của cả danh sách, áp dụng hard constraints trước soft objectives và kiểm tra trade-off bằng Pareto analysis. Chốt chính sách dựa trên ranking metrics, phản hồi online và guardrails bảo vệ trải nghiệm người dùng.
