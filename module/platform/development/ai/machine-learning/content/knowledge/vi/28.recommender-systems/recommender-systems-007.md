# Cold start, item mới và người dùng mới

## Mục tiêu học tập

Hệ gợi ý thường học sở thích từ lịch sử tương tác như xem, nhấp, lưu, đánh giá hoặc mua hàng. Nhưng khi một người dùng vừa đăng ký hoặc một sản phẩm vừa được đưa lên hệ thống, lịch sử này chưa tồn tại. Đây là vấn đề **cold start**: hệ thống chưa có đủ tín hiệu để cá nhân hóa đáng tin cậy.

Sau bài học, bạn có thể:

1. Phân biệt cold start của người dùng, item và hệ thống với tình trạng dữ liệu thưa (sparsity).
2. Giải thích vì sao collaborative filtering và matrix factorization khó xử lý người dùng/item chưa có tương tác.
3. Thiết kế chiến lược khởi đầu cho người dùng mới bằng onboarding, ngữ cảnh, nội dung và mức phổ biến.
4. Thiết kế chiến lược khởi đầu cho item mới bằng metadata, content-based recommendation và khám phá có kiểm soát.
5. Kết hợp collaborative, content, popularity và context thành một hệ gợi ý hybrid.
6. Xây dựng cơ chế chuyển tiếp từ cold start sang cá nhân hóa khi có thêm tương tác.
7. Đánh giá riêng nhóm user mới, item mới và trường hợp cả hai cùng mới.
8. Tránh các vòng lặp phổ biến, thiên lệch hiển thị và kết luận sai khi dữ liệu chưa có tương tác.

Bài thuộc chương **Hệ gợi ý** trong module **AI_MACHINE_LEARNING**. Hệ gợi ý hỗ trợ lựa chọn nội dung, sản phẩm hoặc hành động phù hợp từ một tập ứng viên lớn. Chất lượng hệ thống phụ thuộc vào dữ liệu tương tác, đặc trưng người dùng/item, ngữ cảnh và cách đánh giá khả năng khái quát hóa. Cold start là bài toán quan trọng vì hệ thống cần phục vụ cả những đối tượng chưa có lịch sử.

## 1. Cold start là gì?

Trong hệ gợi ý, một tương tác thường được biểu diễn như một bộ ba:

\[
(u,i,r)
\]

Trong đó:

- u là người dùng.
- i là item (sản phẩm, bài viết, phim, khóa học, bài hát...).
- r là tín hiệu tương tác, ví dụ rating, lượt xem, click, lưu hoặc mua.

Từ các tương tác, hệ thống xây dựng ma trận user-item hoặc các đặc trưng phục vụ xếp hạng. Cold start xuất hiện khi một đối tượng mới chưa có đủ tương tác để mô hình suy ra sở thích hoặc mức độ phù hợp.

### 1.1. Ba dạng cold start

| Dạng | Tình huống | Thiếu tín hiệu nào? |
| --- | --- | --- |
| User cold start | Người dùng mới đăng ký hoặc chưa tương tác | Lịch sử và embedding của người dùng |
| Item cold start | Sản phẩm/nội dung mới được thêm vào catalog | Lịch sử click, rating, mua hoặc embedding từ cộng tác |
| System cold start | Hệ gợi ý mới triển khai, chưa có dữ liệu tương tác | Cả lịch sử user-item và tín hiệu hành vi ở quy mô hệ thống |

Ngoài ra còn có **near-cold-start**: người dùng hoặc item đã có một vài tương tác nhưng chưa đủ để ước lượng sở thích ổn định. Ranh giới giữa cold và warm phụ thuộc dữ liệu, thuật toán và mục tiêu sản phẩm; không có một số tương tác cố định áp dụng cho mọi hệ thống.

### 1.2. Cold start khác data sparsity

Ma trận tương tác thường rất thưa vì mỗi người dùng chỉ xem hoặc mua một phần nhỏ catalog. Đây là sparsity và tồn tại ngay cả khi hệ thống đã hoạt động lâu.

Cold start tập trung vào những đối tượng có rất ít hoặc không có lịch sử:

- Người dùng chưa từng tương tác: không thể suy ra vector sở thích từ hành vi trước đó.
- Item chưa từng được tương tác: không thể học độ phù hợp cộng tác từ các user đã xem item.
- Hệ thống mới: chưa có đủ dữ liệu để học các quan hệ user-item.

Một người dùng có một tương tác không còn hoàn toàn cold, nhưng dữ liệu vẫn có thể quá ít để cá nhân hóa ổn định. Vì vậy, nên xem số lượng và chất lượng tín hiệu thay vì chỉ gắn nhãn mới/cũ.

## 2. Vì sao collaborative filtering gặp khó?

Collaborative filtering (CF) khai thác mẫu tương tác giữa nhiều người dùng và item. Ý tưởng cơ bản là:

- User-based CF: người dùng có hành vi tương tự có thể thích những item tương tự.
- Item-based CF: item thường được cùng nhóm người dùng tương tác có thể liên quan với nhau.
- Matrix factorization: biểu diễn user và item bằng vector tiềm ẩn rồi dự đoán mức độ phù hợp.

Với matrix factorization, một điểm số có thể có dạng:

\[
\hat r_{ui}=\mu+b_u+b_i+p_u^\top q_i
\]

Trong đó:

- μ là mức nền chung.
- b_u và b_i là bias của user và item.
- p_u là vector tiềm ẩn của user.
- q_i là vector tiềm ẩn của item.

Nếu user mới chưa có tương tác, p_u và b_u chưa thể được ước lượng đáng tin cậy từ hành vi. Nếu item mới chưa có tương tác, q_i và b_i cũng thiếu dữ liệu. Một mô hình CF thuần túy vì vậy thường không biết xếp hạng đối tượng mới như thế nào.

Một số thuật toán có thể tạo dự đoán mặc định hoặc dùng bias toàn cục, nhưng đó là fallback chứ chưa phải cá nhân hóa thực sự.

### 2.1. Item mới không có nghĩa là item không có thông tin

Một sản phẩm mới có thể chưa có click hay rating, nhưng hệ thống vẫn có:

- Tên, mô tả, danh mục, thương hiệu hoặc tác giả.
- Giá, thuộc tính kỹ thuật, chủ đề, ngôn ngữ hoặc thời lượng.
- Ảnh, văn bản, âm thanh hoặc embedding nội dung.
- Ngày phát hành, tồn kho, khu vực phân phối và điều kiện hiển thị.

Các thông tin này cho phép content-based recommendation hoạt động ngay cả khi item chưa có tương tác. Đây là nền tảng quan trọng của item cold start.

### 2.2. Người dùng mới có thể cung cấp tín hiệu trước tương tác

Người dùng mới chưa có lịch sử hành vi nhưng có thể chọn chủ đề yêu thích, mục tiêu, danh mục quan tâm hoặc một vài ví dụ họ muốn xem. Tín hiệu chủ động này có thể tạo hồ sơ sở thích ban đầu.

Nếu người dùng không muốn khai báo sở thích, hệ thống vẫn có thể bắt đầu bằng nội dung phổ biến theo ngữ cảnh hoặc một danh sách khám phá đa dạng.

## 3. Chiến lược cho user cold start

Không có một chiến lược duy nhất phù hợp với mọi người dùng mới. Hệ thống nên kết hợp tín hiệu chủ động, ngữ cảnh phiên và các gợi ý có chất lượng chung.

### 3.1. Onboarding và khai báo sở thích

Trong lần truy cập đầu tiên, có thể hỏi một số câu ngắn:

- Bạn quan tâm đến chủ đề hoặc danh mục nào?
- Bạn đang tìm nội dung cho mục tiêu gì?
- Bạn thích nội dung ngắn hay dài?
- Bạn muốn khám phá chủ đề mới hay ưu tiên nội dung quen thuộc?

Có thể dùng lựa chọn danh mục, thẻ sở thích, rating một vài ví dụ hoặc lựa chọn giữa hai item. Những lựa chọn này tạo tín hiệu rõ ràng hơn so với suy đoán từ thông tin nhân khẩu học.

Thiết kế onboarding nên:

1. Hỏi ít câu nhưng có giá trị phân biệt.
2. Cho phép bỏ qua hoặc thay đổi lựa chọn sau này.
3. Không yêu cầu thông tin nhạy cảm nếu không cần thiết.
4. Giải thích mục đích sử dụng dữ liệu và tôn trọng quyền riêng tư.
5. Đưa ra kết quả hữu ích ngay sau khi người dùng hoàn thành.

Nếu onboarding quá dài, tỷ lệ bỏ cuộc có thể tăng. Có thể bắt đầu bằng một lựa chọn chính rồi hỏi thêm khi cần.

### 3.2. Content-based recommendation từ hồ sơ ban đầu

Nếu người dùng chọn một số chủ đề hoặc ví dụ yêu thích, hệ thống tạo user profile từ nội dung của những item tương ứng. Sau đó xếp hạng item theo độ tương đồng giữa hồ sơ và nội dung item.

Ví dụ:

- Người dùng chọn quan tâm đến khoa học dữ liệu và trực quan hóa.
- Hồ sơ ban đầu được tạo từ các tag hoặc embedding của hai chủ đề đó.
- Hệ thống tìm bài viết, khóa học hoặc video có nội dung gần với hồ sơ.

Với văn bản, có thể dùng TF-IDF hoặc embedding ngữ nghĩa. Với ảnh hoặc âm thanh, dùng embedding từ mô hình phù hợp với modality. Đặc trưng nội dung phải được xây theo cách nhất quán cho user profile và item.

### 3.3. Gợi ý phổ biến theo phân khúc và ngữ cảnh

Khi không có hồ sơ sở thích, có thể dùng popularity-based recommendation:

- Item được xem hoặc mua nhiều trong toàn hệ thống.
- Item phổ biến trong danh mục, khu vực hoặc ngôn ngữ phù hợp.
- Nội dung đang thịnh hành trong khoảng thời gian gần.
- Item có chất lượng được biên tập hoặc đánh giá tốt.

Popularity toàn cục là baseline đơn giản, nhưng có thể bỏ qua khác biệt giữa các nhóm người dùng. Nếu có ngữ cảnh đáng tin cậy như ngôn ngữ giao diện, khu vực cung cấp dịch vụ hoặc danh mục người dùng đang xem, có thể dùng popularity theo ngữ cảnh.

Không nên suy diễn sở thích cá nhân từ vị trí hoặc dữ liệu nhạy cảm khi không có căn cứ và sự cho phép phù hợp.

### 3.4. Session-based recommendation

Người dùng có thể chưa có lịch sử dài hạn nhưng phiên hiện tại đã cung cấp tín hiệu:

- Từ khóa tìm kiếm.
- Danh mục đang duyệt.
- Item vừa nhấp hoặc vừa xem.
- Chuỗi hành động trong phiên.

Hệ thống có thể xếp hạng item liên quan đến hành động gần nhất. Đây là cá nhân hóa theo phiên (session-based), không nhất thiết là hồ sơ sở thích lâu dài.

Ví dụ, một người dùng mới tìm “máy ảnh du lịch” có thể được gợi ý máy ảnh nhỏ gọn, thẻ nhớ và túi đựng máy ảnh. Hệ thống không cần biết toàn bộ lịch sử mua sắm của họ để tận dụng ý định hiện tại.

### 3.5. Khám phá có kiểm soát

Nếu chỉ gợi ý item phổ biến nhất, người dùng mới có thể không bao giờ nhìn thấy các lựa chọn khác. Một phần danh sách có thể dành cho khám phá:

- Đa dạng danh mục hoặc chủ đề.
- Item mới có metadata phù hợp.
- Item có chất lượng tốt nhưng chưa đủ lượt hiển thị.
- Một vài lựa chọn khác biệt để học sở thích.

Khám phá phải có giới hạn và tuân theo điều kiện an toàn, chất lượng, tồn kho hoặc quyền truy cập của sản phẩm. Không nên đưa item chưa được kiểm duyệt vào danh sách chỉ để tăng tương tác.

## 4. Chiến lược cho item cold start

Item mới cần có cơ hội được khám phá trước khi có đủ tương tác để CF học được mức phù hợp.

### 4.1. Content-based recommendation

Biểu diễn item từ thuộc tính và nội dung:

- Văn bản: tiêu đề, mô tả, tag, chủ đề.
- Sản phẩm: danh mục, thương hiệu, thuộc tính kỹ thuật, giá.
- Phim/video: thể loại, diễn viên, đạo diễn, ngôn ngữ, thời lượng.
- Khóa học: kỹ năng, cấp độ, thời lượng, mục tiêu học.
- Tin tức: chủ đề, thực thể, thời gian xuất bản.

Khi item mới được thêm, hệ thống tạo vector nội dung ngay lúc ingest. Có thể tìm các item tương tự đã có tương tác và dùng các quan hệ này để tạo ứng viên cho người dùng có sở thích gần.

Điểm mạnh là không cần chờ item mới có rating hoặc click. Hạn chế là item chỉ được gợi ý tốt nếu metadata đủ chất lượng và biểu diễn nội dung phản ánh điều người dùng quan tâm.

Với item chưa có lượt hiển thị, CTR thô không thể ước lượng từ dữ liệu của chính item. Có thể dùng prior theo danh mục hoặc nhóm tương tự để tạo ước lượng ban đầu có làm trơn:

\[
\hat p_i=\frac{c_i+\alpha p_{\mathrm{category}}}{n_i+\alpha}
\]

Trong đó c_i là số click, n_i là số impression, p_category là CTR nền của danh mục và alpha điều khiển độ mạnh của prior. Khi n_i=0, ước lượng bắt đầu từ CTR nền; khi có thêm impression, dữ liệu của item dần chi phối. Đây là ví dụ cho CTR, không phải công thức popularity duy nhất; cần theo dõi vị trí hiển thị và chất lượng impression.

### 4.2. Lan truyền tín hiệu từ item tương tự

Nếu item mới có nội dung gần với item cũ, có thể ước lượng mức phù hợp từ phản hồi trên các item tương tự:

\[
\operatorname{score}(u,i_{\text{new}})
=\sum_{j\in N(i_{\text{new}})}
w_{ij}\operatorname{preference}(u,j)
\]

Trong đó N(i_new) là tập item tương tự và w_ij là trọng số tương đồng đã chuẩn hóa. Cách này là một dạng kết hợp content similarity với lịch sử người dùng.

Ví dụ, một khóa học mới về trực quan hóa dữ liệu có thể được gợi ý cho người từng hoàn thành các khóa học Python và phân tích dữ liệu. Mức phù hợp cần được kiểm tra, vì tương tự về mô tả chưa chắc đồng nghĩa với chất lượng hoặc mục tiêu học giống nhau.

### 4.3. Metadata và quy trình xuất bản

Cold start thường bắt đầu từ chất lượng dữ liệu catalog. Khi thêm item, cần thu thập các trường đủ dùng:

- ID ổn định và trạng thái xuất bản.
- Danh mục, tag và mô tả có cấu trúc.
- Nội dung văn bản hoặc media đã xử lý.
- Thông tin ngôn ngữ, khu vực và điều kiện phân phối.
- Thời gian xuất bản, giá/tồn kho hoặc thuộc tính cập nhật thường xuyên.

Item thiếu metadata quan trọng nên được bổ sung hoặc đưa vào luồng kiểm tra trước khi xuất hiện trong gợi ý. Không nên xem một mô tả rỗng là bằng chứng item không phù hợp.

### 4.4. Exploration và exposure cho item mới

Item mới không thể có tương tác nếu không được hiển thị. Nếu hệ thống luôn xếp item phổ biến lên đầu, item mới sẽ ít có cơ hội thu thập dữ liệu; thiếu dữ liệu lại khiến item tiếp tục bị xếp thấp. Đây là vòng lặp phản hồi (feedback loop).

Một số cách tạo cơ hội hiển thị:

- Dành một tỷ lệ vị trí có giới hạn cho item mới đủ điều kiện.
- Chọn item mới có nội dung phù hợp với user/session.
- Luân phiên khám phá trong các vị trí ít rủi ro.
- Dùng contextual bandit hoặc phương pháp exploration khác khi hệ thống có khả năng đo lường và kiểm soát rủi ro.

Không nên phân phối hiển thị ngẫu nhiên hoàn toàn. Việc khám phá cần tôn trọng relevance, chất lượng, an toàn, tồn kho và trải nghiệm người dùng.

## 5. Trường hợp cả user và item đều mới

Đây là tình huống khó nhất:

- User chưa có lịch sử hoặc hồ sơ sở thích.
- Item chưa có tương tác cộng tác.
- CF không có đủ tín hiệu ở cả hai phía.

Hệ thống nên dùng các tín hiệu không phụ thuộc lịch sử user-item:

1. Phổ biến hoặc được biên tập theo danh mục/ngữ cảnh.
2. Chủ đề, từ khóa, ngôn ngữ hoặc ý định phiên hiện tại.
3. Item mới đã có metadata và đạt điều kiện chất lượng.
4. Danh sách khám phá đa dạng, có kiểm soát.
5. Câu hỏi onboarding ngắn để tạo hồ sơ ban đầu.

Ví dụ, một người dùng mới vào nền tảng học trực tuyến và chưa chọn sở thích. Hệ thống có thể hiển thị các lộ trình nhập môn được biên tập theo mục tiêu chung. Nếu người dùng chọn “phân tích dữ liệu”, hệ thống có thể đưa vào các khóa học mới cùng chủ đề dù các khóa học đó chưa có lượt học.

## 6. Hybrid recommender và chuyển tiếp sang warm start

Một hệ gợi ý thực tế thường kết hợp nhiều nguồn điểm:

\[
S(u,i)=
w_{\mathrm{CF}}S_{\mathrm{CF}}(u,i)
+w_{\mathrm{content}}S_{\mathrm{content}}(u,i)
+w_{\mathrm{pop}}S_{\mathrm{pop}}(i)
+w_{\mathrm{context}}S_{\mathrm{context}}(u,i).
\]

Trong đó:

- S_CF: điểm từ tương tác cộng tác.
- S_content: điểm phù hợp giữa hồ sơ user và nội dung item.
- S_pop: mức phổ biến hoặc chất lượng tổng hợp của item.
- S_context: mức phù hợp với phiên, thời gian, khu vực hoặc điều kiện hiện tại.
- Các w là trọng số hoặc hàm kết hợp được học/điều chỉnh trên dữ liệu validation.

Các thành phần điểm cần được chuẩn hóa hoặc hiệu chỉnh về thang đo tương thích trước khi cộng. Không nên cộng trực tiếp một xác suất, một cosine similarity và một số lượt click thô.

### 6.1. Trọng số phụ thuộc mức độ có dữ liệu

Khi user hoặc item có thêm tương tác, độ tin cậy của CF thường tăng. Có thể dùng số tương tác để điều chỉnh trọng số:

\[
r_u=\frac{n_u}{n_u+\tau_u},
\qquad
r_i=\frac{n_i}{n_i+\tau_i}
\]

\[
\boxed{
w_{\mathrm{CF}}(u,i)=r_u r_i.
}
\]

Trong đó n_u và n_i là số tương tác đủ điều kiện của user và item; τ_u, τ_i điều khiển tốc độ chuyển trọng số. Khi user hoặc item chưa có tương tác, w_CF bằng 0. Khi dữ liệu tăng, trọng số cộng tác tăng dần.

Đây là một ví dụ về reliability gating, không phải công thức bắt buộc. Trong hệ thống thật, có thể dùng số tương tác có trọng số theo độ mới, mức tin cậy, loại sự kiện và chất lượng dữ liệu.

### 6.2. Chuyển trạng thái theo vòng đời

Có thể tổ chức hệ thống theo các giai đoạn:

| Giai đoạn | Tín hiệu chính | Cách gợi ý |
| --- | --- | --- |
| Cold | Chưa có tương tác | Onboarding, content, context, popularity, curated |
| Early warm | Có vài tương tác | Content + session + CF có trọng số nhỏ |
| Warm | Có lịch sử đủ phong phú | Hybrid ranking, collaborative signals mạnh hơn |
| Returning user | Có lịch sử dài nhưng phiên hiện tại có ý định mới | Kết hợp sở thích dài hạn và tín hiệu phiên |

Không nên chuyển trạng thái chỉ dựa vào một số lượng click cứng. Một lượt mua có thể mang thông tin mạnh hơn nhiều lượt xem lướt; một tương tác cũ có thể kém giá trị hơn tương tác mới. Có thể dùng trọng số theo loại sự kiện và thời gian:

\[
n_u^{\mathrm{eff}}=
\sum_{e\in E_u}
\alpha_{\operatorname{type}(e)}
\exp(-\lambda\Delta t_e)
\]

Trong đó α_type là trọng số loại tương tác và Δt_e là độ tuổi của sự kiện. Đây là cách xây chỉ số hiệu dụng minh họa; cần hiệu chỉnh theo sản phẩm và dữ liệu.

### 6.3. Cold-start candidate generation và ranking

Một kiến trúc gợi ý thường có hai giai đoạn:

1. **Candidate generation:** tạo danh sách ứng viên từ nhiều nguồn như item phổ biến, item tương tự nội dung, item cùng danh mục, item đang thịnh hành và CF.
2. **Ranking:** xếp hạng ứng viên theo mức phù hợp, ngữ cảnh, chất lượng, độ mới và ràng buộc sản phẩm.

Cold start nên được xử lý ngay ở candidate generation. Nếu item mới không bao giờ được đưa vào tập ứng viên, ranker không thể xếp nó lên đầu.

Ranker có thể nhận thêm cờ cold-start, số tương tác, độ đầy đủ metadata, tuổi item và loại nguồn candidate. Cần theo dõi hiệu năng riêng theo nguồn để biết nguồn nào tạo ra gợi ý hữu ích.

## 7. Ví dụ code: gợi ý item mới từ nội dung

Ví dụ sau dùng TF-IDF và cosine similarity để tạo vector cho item từ tiêu đề/mô tả. Người dùng có thể chọn một số item hoặc chủ đề đại diện trong onboarding; các item mới vẫn được biểu diễn nếu metadata có sẵn.

```python
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

item_ids = [
    "course_python",
    "course_statistics",
    "course_visualization",
    "course_new_dashboard",
]

item_texts = [
    "Python programming fundamentals variables functions data analysis",
    "Statistics probability distributions hypothesis testing",
    "Data visualization charts storytelling dashboards",
    "New course building interactive dashboards data visualization Python",
]

vectorizer = TfidfVectorizer(
    ngram_range=(1, 2),
    min_df=1,
    stop_words=None,
)
item_vectors = vectorizer.fit_transform(item_texts)
item_to_index = {
    item_id: index
    for index, item_id in enumerate(item_ids)
}


def recommend_from_onboarding(
    selected_item_ids,
    top_k=3,
    fallback_item_ids=None,
):
    seed_indices = [
        item_to_index[item_id]
        for item_id in selected_item_ids
        if item_id in item_to_index
    ]

    if not seed_indices:
        return (fallback_item_ids or [])[:top_k]

    # Hồ sơ ban đầu là trung bình vector của các ví dụ người dùng chọn.
    user_profile = item_vectors[seed_indices].mean(axis=0)
    scores = cosine_similarity(user_profile, item_vectors).ravel()

    selected = set(selected_item_ids)
    ranked_indices = np.argsort(-scores)

    recommendations = []
    for index in ranked_indices:
        item_id = item_ids[index]
        if item_id not in selected:
            recommendations.append(item_id)
        if len(recommendations) == top_k:
            break

    return recommendations


print(
    recommend_from_onboarding(
        selected_item_ids=["course_python"],
        top_k=3,
        fallback_item_ids=["course_python", "course_statistics"],
    )
)
```

Trong ví dụ, course_new_dashboard là item mới nhưng vẫn có thể được xếp hạng vì đã có mô tả. Nếu người dùng chưa chọn bất kỳ ví dụ nào, hàm dùng danh sách fallback. Trong hệ thống thực tế, fallback nên được lọc theo quyền truy cập, ngôn ngữ, trạng thái xuất bản và ngữ cảnh.

TF-IDF phù hợp với văn bản có từ khóa rõ. Với nội dung ngữ nghĩa phong phú, có thể thay bằng embedding từ mô hình ngôn ngữ hoặc mô hình đa phương thức. Metadata thiếu hoặc sai sẽ làm content-based recommendation kém chất lượng.

Trong ví dụ, vectorizer được fit trên catalog đang có, bao gồm metadata của item mới. Khi đánh giá theo thời gian, chỉ dùng metadata đã biết tại thời điểm dự đoán; không đưa thông tin tương lai vào pipeline. Với một vectorizer TF-IDF đã cố định, từ mới ngoài vocabulary sẽ bị bỏ qua khi transform. Có thể cập nhật/rebuild vocabulary theo lịch hoặc dùng embedding pretrained để biểu diễn nội dung mới có từ vựng chưa xuất hiện.

## 8. Ví dụ code: tăng trọng số CF khi dữ liệu đủ

Đoạn mã sau minh họa cách giảm ảnh hưởng CF khi user hoặc item còn mới. Giả định mọi điểm đầu vào đã được chuẩn hóa về [0,1] và content score luôn có sẵn; nếu không có content score, cần dùng fallback phù hợp.

```python
def hybrid_score(
    cf_score,
    content_score,
    popularity_score,
    user_interactions,
    item_interactions,
    tau_user=5.0,
    tau_item=10.0,
):
    user_reliability = (
        user_interactions / (user_interactions + tau_user)
        if user_interactions > 0
        else 0.0
    )
    item_reliability = (
        item_interactions / (item_interactions + tau_item)
        if item_interactions > 0
        else 0.0
    )

    cf_weight = user_reliability * item_reliability
    fallback_score = 0.7 * content_score + 0.3 * popularity_score

    return (
        cf_weight * cf_score
        + (1.0 - cf_weight) * fallback_score
    )


# Người dùng mới, item đã có lịch sử.
new_user_score = hybrid_score(
    cf_score=0.8,
    content_score=0.75,
    popularity_score=0.6,
    user_interactions=0,
    item_interactions=120,
)

# Người dùng đã hoạt động, item vừa được thêm.
new_item_score = hybrid_score(
    cf_score=0.7,
    content_score=0.85,
    popularity_score=0.4,
    user_interactions=80,
    item_interactions=0,
)

print(new_user_score, new_item_score)
```

Với một phía chưa có tương tác, cf_weight bằng 0 nên điểm dựa vào fallback. Khi cả hai phía có thêm dữ liệu, CF dần đóng góp nhiều hơn. Các tham số τ và tỷ lệ 0,7/0,3 chỉ minh họa; cần chọn bằng validation hoặc học một mô hình kết hợp. Trong triển khai, phải xử lý score bị thiếu và hiệu chỉnh thang điểm giữa các nguồn.

## 9. Đánh giá hệ gợi ý trong tình huống cold start

Một hệ thống có thể đạt Recall@K cao trên người dùng lâu năm nhưng thất bại với người dùng mới. Nếu chỉ đánh giá tổng thể, vấn đề cold start có thể bị che khuất.

### 9.1. Chia dữ liệu theo thời gian

Với dữ liệu tương tác theo thời gian, nên ưu tiên temporal split:

1. Dùng dữ liệu trước thời điểm t để huấn luyện.
2. Dùng tương tác sau t để validation/test.
3. Chỉ sử dụng metadata đã có tại thời điểm gợi ý.

Cách chia ngẫu nhiên theo dòng có thể đưa tương tác tương lai của cùng user hoặc item vào train, làm đánh giá quá lạc quan.

### 9.2. Tạo cohort cold-start riêng

**Đánh giá user cold start:**

- Chọn nhóm user chỉ xuất hiện trong test, loại toàn bộ tương tác của họ khỏi train.
- Nếu hệ thống dùng onboarding, chỉ cung cấp những lựa chọn onboarding thực sự có trước thời điểm dự đoán.
- Đo gợi ý cho các tương tác tương lai của nhóm user đó.

**Đánh giá item cold start:**

- Chọn nhóm item mới xuất hiện trong giai đoạn test.
- Loại tương tác của các item này khỏi train.
- Giữ lại metadata có sẵn tại thời điểm item được xuất bản.
- Đánh giá khả năng đưa item mới phù hợp vào danh sách.

**Đánh giá cả hai cùng mới:**

- Tạo nhóm user và item đều không xuất hiện trong tương tác train.
- Chỉ dùng metadata và ngữ cảnh được phép tại thời điểm dự đoán.
- Đánh giá riêng nhóm test mà user mới tương tác với item mới.

Không nên xóa metadata của item mới nếu hệ thống thực tế có thể biết metadata đó khi item được phát hành. Mục tiêu là mô phỏng đúng thông tin sẵn có trong môi trường triển khai.

### 9.3. Metric xếp hạng

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Precision@K | Tỷ lệ item liên quan trong top K | Không phản ánh đầy đủ thứ tự |
| Recall@K | Tỷ lệ item liên quan được tìm thấy trong top K | Phụ thuộc tập ground truth |
| MAP@K | Trung bình precision tại các vị trí liên quan | Hữu ích khi có nhiều item liên quan |
| NDCG@K | Chất lượng xếp hạng có xét vị trí và relevance nhiều mức | Thường phù hợp với ranking |
| MRR | Vị trí của kết quả liên quan đầu tiên | Hữu ích khi chỉ cần một kết quả tốt sớm |

Với implicit feedback, việc không click không đồng nghĩa người dùng không thích item; có thể họ chưa nhìn thấy item đó. Cần xác định rõ cách tạo positive/negative labels và tránh xem mọi item không tương tác là negative chắc chắn.

### 9.4. Metric về catalog và trải nghiệm

Ngoài ranking metric, nên theo dõi:

- **Catalog coverage:** tỷ lệ item đủ điều kiện được xuất hiện trong ít nhất một danh sách.
- **New-item exposure:** tỷ lệ hiển thị dành cho item mới đủ điều kiện.
- **User coverage:** tỷ lệ user nhận được danh sách gợi ý không rỗng.
- **Diversity:** mức đa dạng của danh sách theo danh mục, chủ đề hoặc đặc trưng.
- **Novelty:** mức độ gợi ý ít phổ biến nhưng vẫn phù hợp.
- **Calibration:** phân phối danh sách có phù hợp với sở thích hoặc lựa chọn người dùng khai báo không.
- **Latency:** thời gian tạo danh sách, đặc biệt khi cần tính embedding hoặc tìm láng giềng.

Tăng exposure cho item mới có thể cải thiện coverage nhưng không đảm bảo relevance. Cần theo dõi đồng thời chất lượng và mức khám phá.

### 9.5. Đánh giá online

Sau đánh giá offline, có thể thử nghiệm A/B hoặc interleaving nếu sản phẩm và lưu lượng cho phép. Nên theo dõi:

- CTR, save rate, completion rate hoặc conversion theo mục tiêu sản phẩm.
- Chỉ số riêng cho user mới và item mới.
- Tỷ lệ bỏ qua, ẩn hoặc phản hồi tiêu cực.
- Độ đa dạng và tỷ lệ khám phá.
- Tác động dài hạn đến retention và mức độ hài lòng.

Nếu hệ thống thử nghiệm item mới, cần log impression, vị trí hiển thị, nguồn candidate, score, phiên bản mô hình và xác suất chọn khi dùng exploration ngẫu nhiên. Không có impression log, rất khó phân biệt item không được thích với item chưa từng được nhìn thấy.

## 10. Logging và vòng lặp phản hồi

Cold start không chỉ là vấn đề thuật toán; nó còn là vấn đề thiết kế dữ liệu.

### 10.1. Những sự kiện cần ghi

Tối thiểu nên lưu:

- User ID hoặc session ID theo chính sách quyền riêng tư.
- Item ID và phiên bản metadata tại thời điểm hiển thị.
- Impression: item có thực sự được render/nhìn thấy hay không.
- Vị trí trong danh sách và nguồn tạo candidate.
- Click, dwell time, save, dismiss, purchase hoặc completion.
- Timestamp, context và phiên bản mô hình.
- Experiment assignment và propensity nếu có randomization.

Phân biệt impression với candidate: item được tạo trong danh sách ứng viên chưa chắc đã được hiển thị trên màn hình.

### 10.2. Không xem thiếu tương tác là dislike

Nếu item không có click, có thể:

- Người dùng không thấy item.
- Item nằm quá sâu trong danh sách.
- Người dùng không có thời gian.
- Mô tả hoặc hình ảnh chưa đủ rõ.
- Item không phù hợp.

Chỉ khi biết item đã được hiển thị trong điều kiện hợp lý, tín hiệu không click mới có thể được dùng thận trọng như một dạng phản hồi yếu. Dù vậy, nó không tương đương rating tiêu cực.

### 10.3. Vòng lặp phổ biến

Nếu mô hình chỉ gợi ý item phổ biến, item đó tiếp tục nhận nhiều impression và click. Item ít phổ biến không có cơ hội được đánh giá, khiến mô hình càng tin rằng item phổ biến là lựa chọn duy nhất.

Để giảm feedback loop:

1. Dành ngân sách khám phá có giới hạn.
2. Đảm bảo item mới đủ chất lượng và điều kiện phân phối.
3. Log impression và vị trí hiển thị.
4. Đánh giá coverage/diversity cùng ranking metric.
5. Kiểm tra kết quả theo nhóm user, item mới và item phổ biến.
6. Dùng phương pháp hiệu chỉnh thiên lệch hiển thị khi có dữ liệu và giả định phù hợp.

Inverse propensity scoring (IPS) có thể hỗ trợ đánh giá off-policy khi log được xác suất hiển thị/chọn và các giả định cần thiết được đáp ứng. Nếu propensity bằng 0 hoặc rất nhỏ cho một nhóm item, việc ước lượng có thể không ổn định; cần clipping, thiết kế exploration và phân tích độ nhạy phù hợp.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng collaborative filtering | User/item mới không có embedding đáng tin cậy | Bổ sung content, context, popularity hoặc onboarding |
| Dùng popularity toàn cục cho mọi user | Danh sách giống nhau và thiếu cá nhân hóa | Phân đoạn theo ngữ cảnh hợp lệ, kết hợp session/content |
| Hỏi quá nhiều trong onboarding | Người dùng bỏ cuộc trước khi nhận giá trị | Hỏi ít câu có ích, cho phép bỏ qua |
| Dùng metadata sơ sài cho item mới | Content similarity không phản ánh nội dung thật | Chuẩn hóa catalog và kiểm tra chất lượng metadata |
| Không tạo candidate cho item mới | Ranker không thể xếp hạng item chưa được truy xuất | Thêm nguồn candidate riêng cho item mới |
| Chỉ đánh giá trên user/item đã có lịch sử | Kết quả tổng thể che giấu cold start | Tạo cohort user-cold, item-cold và both-cold |
| Chia train/test ngẫu nhiên theo tương tác | Leakage từ lịch sử tương lai của user/item | Dùng temporal split hoặc holdout theo user/item |
| Xem mọi item không click là negative | Tạo nhãn âm sai do thiếu exposure | Log impression và phân biệt chưa thấy với không thích |
| Chỉ tối đa CTR ngắn hạn | Danh sách có thể đơn điệu, giảm khám phá | Theo dõi retention, diversity, coverage và phản hồi tiêu cực |
| Khám phá item mới không kiểm soát | Có thể hiển thị nội dung kém chất lượng hoặc không phù hợp | Áp dụng điều kiện chất lượng, quyền truy cập và ngân sách |
| Cộng trực tiếp các score khác thang | Một nguồn score chi phối ranking | Chuẩn hóa/calibrate score và học trọng số |
| Không theo dõi giai đoạn chuyển tiếp | User/item tiếp tục bị xem là cold quá lâu hoặc chuyển quá sớm | Theo dõi độ tin cậy và số tương tác có trọng số |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Phân loại tình huống cold start

Một nền tảng có các trường hợp:

1. Người dùng mới đăng ký, chưa chọn sở thích và chưa click.
2. Người dùng cũ tạo tài khoản trên thiết bị mới nhưng lịch sử vẫn được đồng bộ.
3. Sản phẩm mới có đầy đủ ảnh, mô tả và danh mục nhưng chưa có lượt xem.
4. Nền tảng mới ra mắt, chưa có lịch sử tương tác của bất kỳ user/item nào.

Phân loại trường hợp nào là user cold start, item cold start, system cold start hoặc không còn cold start. Giải thích tín hiệu nào có thể sử dụng hợp lệ.

### Bài 2 — Thiết kế onboarding

Bạn xây dựng hệ gợi ý khóa học trực tuyến cho người dùng mới.

Đề xuất tối đa ba câu hỏi hoặc lựa chọn ban đầu. Giải thích cách chuyển câu trả lời thành user profile và cách cho phép người dùng bỏ qua onboarding.

### Bài 3 — Item mới

Một khóa học mới chưa có học viên nhưng có tiêu đề, mô tả, tag kỹ năng, cấp độ và thời lượng.

1. Đề xuất cách tạo vector nội dung.
2. Nêu cách tìm người dùng có khả năng quan tâm.
3. Đề xuất cách cấp exposure ban đầu mà không làm giảm chất lượng danh sách.

### Bài 4 — Hybrid score

Một user có 0 tương tác và item có 100 tương tác. Một user khác có 50 tương tác nhưng item mới có 0 tương tác.

1. Theo reliability gating, CF nên có trọng số như thế nào trong mỗi trường hợp?
2. Nguồn score nào nên đóng vai trò fallback?
3. Vì sao cần chuẩn hóa score trước khi kết hợp?

### Bài 5 — Đánh giá cold start

Bạn có dữ liệu tương tác trong sáu tháng và muốn kiểm tra khả năng gợi ý item mới.

Hãy thiết kế temporal split, cách giữ metadata, cohort test và metric cần báo. Giải thích vì sao random split theo từng dòng có thể gây đánh giá quá lạc quan.

### Bài 6 — Feedback loop

Hệ thống chỉ gợi ý top sản phẩm phổ biến. Sau ba tháng, phần lớn impression và click tập trung vào một nhóm nhỏ item; item mới gần như không được nhìn thấy.

Đề xuất thay đổi ở candidate generation, ranking, exploration và logging. Nêu các chỉ số cần theo dõi để bảo đảm khám phá không làm giảm relevance.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** (1) User cold start rõ ràng. Có thể dùng onboarding, session/context và popularity. (2) Không nhất thiết là cold start nếu lịch sử được liên kết đúng với tài khoản; thiết bị mới không đồng nghĩa người dùng mới. (3) Item cold start; có thể dùng metadata/content và exploration. (4) System cold start; cần nội dung, catalog, biên tập, context và onboarding làm nguồn tín hiệu ban đầu.

**Bài 2.** Có thể hỏi mục tiêu học, chủ đề quan tâm và cấp độ hiện tại. Câu trả lời được ánh xạ thành tag hoặc vector hồ sơ; có thể dùng để lọc và xếp hạng khóa học. Cho phép bỏ qua và dùng danh sách phổ biến/biên tập theo ngữ cảnh nếu không có hồ sơ.

**Bài 3.** Tạo embedding từ tiêu đề, mô tả, tag, cấp độ và thời lượng đã chuẩn hóa. Tìm user có hồ sơ nội dung tương đồng hoặc có lịch sử với khóa học liên quan. Cấp một phần exposure giới hạn trong nhóm ứng viên phù hợp, theo dõi impression và phản hồi, đồng thời giữ điều kiện chất lượng và quyền truy cập.

**Bài 4.** Với user có 0 tương tác, độ tin cậy user thấp nên CF weight gần 0. Với item có 0 tương tác, độ tin cậy item thấp nên CF weight cũng gần 0. Fallback có thể là content similarity, popularity hoặc context. Score cần chuẩn hóa/calibrate vì các nguồn có phân phối và thang đo khác nhau.

**Bài 5.** Dùng các tháng đầu làm train, tháng tiếp theo làm validation và giai đoạn cuối làm test. Chọn item mới xuất hiện trong validation/test, loại tương tác tương lai của chúng khỏi train nhưng giữ metadata có tại thời điểm phát hành. Báo Recall@K/NDCG@K riêng item-cold, catalog coverage, new-item exposure và latency. Random split có thể để các tương tác của cùng item xuất hiện cả train và test, khiến mô hình đã biết item khi đánh giá.

**Bài 6.** Thêm content-based và item-new candidate source; dành ngân sách exploration giới hạn cho item mới đủ điều kiện; xếp hạng kết hợp relevance, quality và novelty; log impression, vị trí, candidate source và propensity. Theo dõi CTR/conversion cùng Recall/NDCG, new-item exposure, catalog coverage, diversity, dismiss rate và retention theo cohort.

</details>

## Tổng kết

- Cold start xảy ra khi user, item hoặc toàn hệ thống chưa có đủ tương tác để cá nhân hóa; nó khác với sparsity tồn tại trong ma trận tương tác.
- Collaborative filtering và matrix factorization cần lịch sử ở user/item; đối tượng hoàn toàn mới thiếu vector tiềm ẩn đáng tin cậy.
- User mới có thể bắt đầu bằng onboarding, nội dung, popularity theo ngữ cảnh và hành vi trong phiên.
- Item mới có thể được biểu diễn từ metadata, nội dung và embedding; cần candidate source và exposure có kiểm soát để thu thập phản hồi.
- Khi cả user và item đều mới, ưu tiên metadata, context, nội dung được biên tập, lựa chọn onboarding và khám phá đa dạng.
- Hybrid recommender kết hợp CF, content, popularity và context; trọng số có thể tăng dần theo độ tin cậy của lịch sử.
- Đánh giá phải tạo cohort user-cold, item-cold và both-cold, dùng temporal split khi phù hợp và giữ metadata đúng thời điểm.
- Impression logging rất quan trọng: không click không đồng nghĩa không thích nếu người dùng chưa nhìn thấy item.

Một hệ gợi ý tốt cần phục vụ được cả đối tượng mới lẫn đối tượng đã có lịch sử. Hãy thiết kế nguồn tín hiệu khởi đầu, tạo cơ hội khám phá có kiểm soát và đo hiệu năng riêng theo từng giai đoạn vòng đời để hệ thống cá nhân hóa dần mà vẫn giữ trải nghiệm đáng tin cậy.
