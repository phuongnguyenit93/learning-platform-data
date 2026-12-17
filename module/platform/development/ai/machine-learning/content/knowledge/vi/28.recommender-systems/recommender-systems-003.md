# Content-based filtering từ đặc trưng người dùng hoặc item

## 1. Vì sao cần content-based filtering?

Một nền tảng đọc sách có hàng nghìn đầu sách và muốn gợi ý nội dung phù hợp cho từng người. Một độc giả thường đọc sách về khoa học dữ liệu, thống kê và lập trình. Hệ thống có thể tìm các đầu sách có mô tả, chủ đề, tác giả hoặc từ khóa gần với những cuốn người đó từng quan tâm. Cách làm này có thể tạo gợi ý ngay cả khi một đầu sách mới chưa có lượt tương tác từ cộng đồng.

**Content-based filtering (lọc dựa trên nội dung)** là phương pháp gợi ý dựa trên đặc trưng mô tả người dùng, item hoặc cả hai. Hệ thống biểu diễn item bằng nội dung như văn bản, danh mục, thuộc tính số hoặc embedding; sau đó so sánh item với hồ sơ sở thích của người dùng để xếp hạng ứng viên.

Có hai cách triển khai thường gặp:

- **User-profile based:** tổng hợp đặc trưng của những item người dùng đã thích hoặc tương tác thành một hồ sơ sở thích, rồi so sánh hồ sơ đó với đặc trưng item chưa xem.
- **Item-to-item content similarity:** tìm các item có nội dung tương tự với item người dùng vừa xem, lưu, mua hoặc đánh giá tích cực.

Đặc trưng phía người dùng cũng có thể tham gia biểu diễn hồ sơ, chẳng hạn ngôn ngữ ưa thích, chủ đề khai báo, mức giá mong muốn hoặc ngữ cảnh hiện tại. Những thuộc tính này giúp điều chỉnh mức độ phù hợp giữa người dùng và item, nhưng cần được chọn theo mục tiêu, tính hợp lệ và quyền sử dụng dữ liệu.

Khác với collaborative filtering, content-based filtering không cần dựa vào hành vi của những người dùng khác để tìm sự tương đồng. Hệ thống chủ yếu dùng nội dung item và sở thích của chính người dùng đang được gợi ý. Vì vậy, nó có thể xử lý item mới nếu item có metadata đủ tốt, nhưng chất lượng phụ thuộc mạnh vào cách xây dựng đặc trưng.

Trong module **AI_MACHINE_LEARNING**, người học chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào việc chuyển đặc trưng người dùng hoặc item thành điểm phù hợp, tạo danh sách gợi ý top-K và đánh giá chất lượng xếp hạng.

Sau bài học, người học có thể:

1. Giải thích nguyên lý content-based filtering và phân biệt với collaborative filtering.
2. Xây dựng vector nội dung item từ văn bản, category, numeric features hoặc embedding.
3. Tạo user profile từ sở thích khai báo và lịch sử tương tác.
4. Tính điểm user-item hoặc item-item bằng cosine similarity và các cách kết hợp đặc trưng.
5. Tạo danh sách top-K, loại item đã xem và áp dụng quy tắc lọc ứng viên.
6. Xử lý cold start ở phía item và user.
7. Nhận biết hạn chế như overspecialization, feature bias và thiếu đa dạng.
8. Đánh giá recommender bằng Precision@K, Recall@K, MAP@K, NDCG@K và quy trình chia dữ liệu theo thời gian.
9. Xây dựng pipeline Python có thể tái lập và tránh data leakage.

## 2. Bài toán gợi ý và biểu diễn dữ liệu

### 2.1. User, item và interaction

Gọi:

- U là tập người dùng.
- I là tập item có thể được gợi ý.
- R là tập tương tác giữa user và item.
- xᵤ là vector đặc trưng người dùng u.
- zᵢ là vector đặc trưng nội dung của item i.

Một tương tác có thể gồm:

- User đã xem item.
- User nhấn lưu hoặc thêm vào danh sách yêu thích.
- User mua hoặc sử dụng item.
- User đánh giá item.
- User bỏ qua hoặc ẩn item.

Tương tác không phải lúc nào cũng thể hiện sở thích tích cực. Xem một trang trong vài giây có thể là tín hiệu yếu; mua hàng hoặc lưu vào danh sách đọc có thể là tín hiệu mạnh hơn. Cần xác định ý nghĩa sự kiện trước khi xây hồ sơ.

### 2.2. Đầu vào và đầu ra

Đầu vào thường gồm:

1. Bảng user: thông tin sở thích, ngôn ngữ, khu vực hoặc cài đặt.
2. Bảng item: tiêu đề, mô tả, danh mục, thuộc tính và nội dung.
3. Bảng interaction: user_id, item_id, loại sự kiện, thời điểm và cường độ.
4. Ngữ cảnh yêu cầu: thời điểm, thiết bị, vị trí hoặc mục tiêu phiên nếu được phép sử dụng.

Đầu ra là danh sách item được xếp hạng cho một user hoặc một ngữ cảnh:

**Recommend(u) = [i₁, i₂, …, iK]**

với các item được sắp theo điểm phù hợp giảm dần và thỏa các điều kiện hiển thị.

### 2.3. Đơn vị và thời điểm dự đoán

Cần xác định hệ thống gợi ý ở cấp nào:

- Gợi ý dài hạn cho một user.
- Gợi ý theo phiên hiện tại.
- Gợi ý item tương tự item vừa xem.
- Gợi ý theo một danh mục hoặc mục tiêu cụ thể.

Hồ sơ user dài hạn có thể tổng hợp lịch sử nhiều tháng. Hồ sơ phiên chỉ nên dùng sự kiện có trước thời điểm tạo gợi ý. Nếu lấy tương tác tương lai để tạo profile khi đánh giá quá khứ, kết quả sẽ bị leakage.

### 2.4. Content-based không có nghĩa là chỉ dùng văn bản

“Nội dung” có thể là bất kỳ đặc trưng mô tả item:

| Loại item | Đặc trưng có thể dùng |
| --- | --- |
| Sách | Tiêu đề, mô tả, tác giả, thể loại, ngôn ngữ, độ dài |
| Phim | Thể loại, diễn viên, đạo diễn, thời lượng, mô tả |
| Sản phẩm | Danh mục, thương hiệu, giá, chất liệu, thuộc tính |
| Khóa học | Chủ đề, cấp độ, kỹ năng, thời lượng, ngôn ngữ |
| Bài viết | Tiêu đề, nội dung, tag, embedding |
| Nhà hàng | Loại món, mức giá, khu vực, thuộc tính thực đơn |

Đặc trưng cần có ý nghĩa đối với tiêu chí phù hợp. ID item hoặc mã nội bộ thường không mô tả nội dung và không nên được dùng như một feature số liên tục.

## 3. Biểu diễn đặc trưng item

### 3.1. Văn bản

Văn bản có thể gồm title, description, tags, category path hoặc nội dung chi tiết. Có thể kết hợp các trường bằng trọng số:

**textᵢ = titleᵢ + descriptionᵢ + tagsᵢ**.

Không nhất thiết nối mọi trường với trọng số ngang nhau. Tiêu đề hoặc tag được biên tập có thể đáng tin hơn phần mô tả tự do dài.

Các cách biểu diễn phổ biến:

- Bag of Words: đếm từ xuất hiện.
- TF-IDF: tăng trọng số từ có tính phân biệt, giảm trọng số từ xuất hiện quá phổ biến.
- Word/document embeddings: ánh xạ văn bản thành vector ngữ nghĩa.
- Sentence hoặc transformer embeddings: biểu diễn ngữ nghĩa ở cấp câu hoặc tài liệu.

TF-IDF dễ triển khai và có thể giải thích qua từ khóa. Embedding có thể nắm bắt ý nghĩa gần nhau dù từ ngữ khác nhau, nhưng phụ thuộc mô hình embedding và có thể khó giải thích hơn.

### 3.2. Category

Đặc trưng category có thể là:

- Thể loại sách.
- Loại sản phẩm.
- Ngôn ngữ.
- Nhãn chủ đề.
- Thương hiệu.
- Mức độ hoặc cấp độ nội dung.

Với category nominal, One-Hot Encoding hoặc multi-hot encoding có thể biểu diễn sự có mặt của từng nhãn. Không nên gán số thứ tự tùy tiện cho category rồi xem chênh lệch số là mức độ tương tự.

Một item có thể thuộc nhiều category. Multi-hot vector cho phép nhiều vị trí cùng bằng 1.

### 3.3. Numeric features

Đặc trưng số có thể gồm giá, thời lượng, kích thước, độ dài, năm phát hành hoặc mức độ khó.

Cần chuẩn hóa thang đo nếu kết hợp với vector văn bản/category. Nếu giá trị số có ý nghĩa phi tuyến, có thể dùng binning hoặc biến đổi log theo mục tiêu.

Ví dụ:
- Giá sản phẩm có thể chia thành nhóm giá hoặc scale liên tục.
- Thời lượng khóa học có thể log-transform nếu phân phối lệch phải.
- Năm phát hành có thể chuyển thành tuổi item tại thời điểm gợi ý.

### 3.4. Embedding hình ảnh và đa phương thức

Với sản phẩm, ảnh bìa, ảnh hàng hóa hoặc thumbnail có thể chứa thông tin nội dung. Mô hình vision có thể tạo embedding hình ảnh. Một hệ thống đa phương thức có thể ghép:

**zᵢ = [w_text zᵢ_text; w_image zᵢ_image; w_meta zᵢ_meta]**.

Cách ghép cần cân nhắc scale và trọng số. Không thể mặc định embedding của các modality có cùng phân phối hoặc cùng mức quan trọng.

Nếu dùng embedding được huấn luyện từ dữ liệu bên ngoài, cần bảo đảm quy trình tạo embedding phù hợp với quyền sử dụng dữ liệu và thời điểm có sẵn của item.

### 3.5. Chuẩn hóa và hợp nhất feature

Trước khi tính similarity:

- Chuẩn hóa numeric features.
- Giữ vector TF-IDF hoặc embedding theo cách phù hợp.
- Mã hóa category nhất quán.
- Loại feature ID không có ý nghĩa nội dung.
- Xử lý missing và category mới.
- Cân nhắc feature weighting để modality dài hoặc nhiều chiều không lấn át phần khác.

Nếu nối vector TF-IDF có hàng chục nghìn chiều với một vài numeric feature, numeric feature có thể đóng góp quá ít hoặc quá nhiều tùy scale. Có thể chuẩn hóa từng khối và nhân trọng số trước khi nối.

## 4. Tạo hồ sơ người dùng

### 4.1. Hồ sơ từ sở thích khai báo

Một số hệ thống hỏi người dùng chủ đề, danh mục hoặc mức giá yêu thích. Những thông tin này tạo hồ sơ ban đầu mà không cần chờ tương tác.

Ví dụ:
- Chủ đề quan tâm: khoa học dữ liệu, lập trình.
- Ngôn ngữ: tiếng Việt.
- Mức giá: trung bình.
- Cấp độ: cơ bản đến trung cấp.

Có thể biểu diễn các thuộc tính đó thành vector cùng không gian với feature item, hoặc dùng như điều kiện lọc/reranking riêng.

### 4.2. Hồ sơ từ lịch sử tương tác tích cực

Giả sử item đã được biểu diễn bằng vector zᵢ. Một hồ sơ user đơn giản là trung bình có trọng số của các item tích cực:

**pᵤ = (Σᵢ∈Hᵤ wᵤᵢ zᵢ) / (Σᵢ∈Hᵤ wᵤᵢ)**

Trong đó:

- Hᵤ là tập item user đã tương tác tích cực.
- wᵤᵢ là trọng số phản ánh cường độ hoặc độ mới của tương tác.
- zᵢ là vector nội dung item.

Sau đó có thể chuẩn hóa pᵤ về norm 1 nếu dùng cosine similarity.

### 4.3. Gán trọng số cho sự kiện

Một ví dụ về thứ tự tín hiệu:

| Sự kiện | Trọng số minh họa | Cách diễn giải |
| --- | ---: | --- |
| Mua hoặc hoàn thành | 5 | Tín hiệu tích cực mạnh |
| Lưu/yêu thích | 4 | Thể hiện ý định |
| Đánh giá tích cực | 4 | Sở thích được nêu rõ |
| Click và xem lâu | 2 | Tín hiệu quan tâm vừa |
| Xem nhanh | 0,5 | Tín hiệu yếu |
| Ẩn hoặc đánh giá tiêu cực | Âm hoặc loại riêng | Tín hiệu không phù hợp |

Đây là trọng số khởi đầu để minh họa, không phải quy luật chung. Cần học hoặc tuning theo dữ liệu validation và mục tiêu sản phẩm. Một click không nhất thiết là thích; có thể người dùng mở nhầm hoặc chỉ đang so sánh.

### 4.4. Negative feedback

Có thể xử lý tín hiệu tiêu cực theo một số cách:

- Trừ vector item không thích khỏi hồ sơ tích cực.
- Dùng negative profile riêng và trừ điểm tương đồng.
- Loại item bị ẩn hoặc chặn khỏi candidate set.
- Dùng tín hiệu tiêu cực làm nhãn trong mô hình ranking có giám sát.

Một công thức đơn giản:

**pᵤ = Σ positive_weight × zᵢ − λ Σ negative_weight × zⱼ**.

Cần chuẩn hóa lại profile sau khi cộng/trừ. Không để một số lượng lớn sự kiện yếu làm profile bị lệch hoặc triệt tiêu tín hiệu tốt.

### 4.5. Sở thích thay đổi theo thời gian

Một người dùng có thể chuyển từ nội dung nhập môn sang nâng cao. Có thể áp dụng time decay:

**wᵤᵢ = sᵤᵢ exp(−λΔtᵤᵢ)**.

Trong đó:
- sᵤᵢ là trọng số loại tương tác.
- Δtᵤᵢ là tuổi của tương tác.
- λ điều khiển tốc độ giảm ảnh hưởng theo thời gian.

Time decay giúp hồ sơ phản ánh sở thích gần đây hơn. Tuy nhiên, nếu dùng quá mạnh, hệ thống có thể bỏ quên sở thích dài hạn. Có thể duy trì profile dài hạn và profile phiên riêng rồi kết hợp.

### 4.6. Hồ sơ từ đặc trưng người dùng

User features có thể bổ sung ngữ cảnh hoặc sở thích:

- Ngôn ngữ ưa thích.
- Chủ đề khai báo.
- Cấp độ kinh nghiệm.
- Mức giá mong muốn.
- Thiết bị hoặc ngữ cảnh sử dụng.

Cần phân biệt:
- Thuộc tính mô tả người dùng.
- Sở thích được người dùng khai báo.
- Hành vi quan sát được.
- Ràng buộc sản phẩm hoặc ngữ cảnh phiên.

Không nên dùng thuộc tính nhạy cảm hoặc proxy không phù hợp để suy diễn sở thích hay giới hạn cơ hội tiếp cận item. Chỉ sử dụng dữ liệu cần thiết, có căn cứ và được phép.

## 5. Tính điểm phù hợp user-item

### 5.1. Cosine similarity

Khi profile user pᵤ và vector item zᵢ nằm trong cùng không gian:

**score(u,i) = cos(pᵤ,zᵢ) = (pᵤᵀzᵢ)/(||pᵤ||₂||zᵢ||₂)**.

Giá trị cao hơn biểu thị hai vector cùng hướng hơn. Cosine phù hợp với TF-IDF và embedding khi hướng nội dung quan trọng hơn độ lớn vector.

Nếu vector bằng 0, cosine không xác định theo công thức gốc. Cần xử lý user chưa có lịch sử hoặc item thiếu nội dung trước khi tính điểm.

### 5.2. Dot product

Có thể dùng:

**score(u,i) = pᵤᵀzᵢ**.

Dot product phụ thuộc cả hướng lẫn độ lớn vector. Với embedding đã chuẩn hóa L2, dot product bằng cosine similarity. Với vector chưa chuẩn hóa, item có norm lớn có thể được ưu tiên.

### 5.3. Weighted feature similarity

Nếu có nhiều loại feature, điểm tổng hợp có thể là:

**score(u,i) = α s_text + β s_category + γ s_numeric + δ s_image**.

Trong đó các hệ số phản ánh tầm quan trọng từng modality. Cần chọn chúng bằng validation hoặc kiến thức nghiệp vụ có căn cứ.

Có thể dùng từng metric khác nhau cho từng khối:
- Cosine cho văn bản.
- Jaccard cho tập tag.
- Khoảng cách đã scale cho numeric.
- Exact match hoặc mismatch cho một số category.

Sau đó chuẩn hóa các score về thang có thể kết hợp và kiểm tra tác động của trọng số.

### 5.4. Điểm phù hợp không phải xác suất click

Cosine similarity 0,8 không có nghĩa người dùng có 80% khả năng click item. Đây là độ tương tự giữa hai vector theo cách biểu diễn đã chọn.

Muốn dự đoán xác suất click/mua, cần một mô hình dự đoán có nhãn và đánh giá calibration riêng. Content similarity chủ yếu cung cấp tín hiệu xếp hạng.

## 6. Item-to-item content similarity

### 6.1. Ý tưởng

Thay vì tạo một vector user profile, hệ thống có thể tìm item tương tự item hiện tại:

**sim(i,j) = cos(zᵢ,zⱼ)**.

Nếu người dùng vừa đọc một bài về hồi quy tuyến tính, hệ thống tìm các bài có mô tả, tag hoặc embedding gần với bài đó.

### 6.2. Tổng hợp từ nhiều item đã thích

Có thể xếp hạng item j theo tổng similarity với các item user đã tương tác:

**score(u,j) = Σᵢ∈Hᵤ wᵤᵢ sim(i,j)**.

Cách này giữ được tín hiệu từng item lịch sử và không bắt buộc tạo một profile vector duy nhất. Nó cũng có thể tạo gợi ý từ nhiều sở thích khác nhau.

### 6.3. Ưu và nhược điểm

Ưu điểm:
- Dễ giải thích bằng item tham chiếu.
- Có thể gợi ý ngay từ một item vừa xem.
- Hỗ trợ nhiều sở thích trong cùng lịch sử.

Nhược điểm:
- Tính toán similarity giữa nhiều item có thể tốn bộ nhớ.
- Một lịch sử dài có thể làm điểm bị chi phối bởi nhiều item cũ.
- Nếu chỉ dựa vào item gần nhất, gợi ý dễ bị phụ thuộc vào phiên hiện tại.

Trong hệ thống lớn, không nên tạo ma trận similarity đầy đủ nếu số item rất lớn. Có thể dùng nearest-neighbor index hoặc tính top neighbors theo batch.

## 7. Sinh ứng viên và tạo danh sách top-K

### 7.1. Candidate generation

Catalog có thể chứa hàng triệu item. Không nhất thiết chấm điểm toàn bộ cho mỗi request.

Có thể giới hạn ứng viên theo:
- Item đang hoạt động và có thể hiển thị.
- Danh mục hoặc ngôn ngữ phù hợp.
- Item mới được phát hành trong khoảng thời gian cho phép.
- Item chưa xem hoặc chưa mua nếu chính sách yêu cầu.
- Item gần với các chủ đề trong user profile.
- Item gần với item vừa tương tác.

Candidate generation giảm chi phí trước bước ranking.

### 7.2. Filtering trước và sau ranking

Một quy trình thường gặp:

1. Lọc item không còn khả dụng.
2. Lọc item user đã mua hoặc đã hoàn thành nếu không muốn gợi ý lại.
3. Tạo candidate set.
4. Tính content score.
5. Sắp xếp giảm dần.
6. Áp dụng ràng buộc đa dạng hoặc business rules.
7. Trả top-K.

Không phải item đã xem luôn cần loại bỏ. Với nội dung có thể đọc lại hoặc sản phẩm mua định kỳ, chính sách phụ thuộc mục tiêu.

### 7.3. Top-K

Sau khi có điểm score(u,i), lấy K item có điểm cao nhất:

**TopK(u) = argsortᵢ score(u,i) theo thứ tự giảm dần, lấy K phần tử đầu**.

Cần xử lý:
- Item đã xem hoặc bị chặn.
- Điểm bằng nhau.
- Item thiếu metadata.
- Catalog có ít hơn K item hợp lệ.
- User chưa có profile.

### 7.4. Reranking và diversity

Nếu top-K toàn là các item gần như giống nhau, danh sách có thể nhàm chán. Có thể thêm reranking để cân bằng relevance với diversity.

Một công thức trực giác:

**MMR(i) = λ Rel(i,u) − (1−λ) maxⱼ∈Selected Sim(i,j)**.

Trong đó:
- Rel(i,u) là mức phù hợp với user.
- Sim(i,j) là độ giống item mới với item đã chọn.
- λ điều chỉnh trade-off relevance/diversity.

λ cao ưu tiên relevance; λ thấp ưu tiên tránh trùng lặp. Đây là một lựa chọn reranking, không phải thành phần bắt buộc của content-based filtering.

## 8. Cold start

### 8.1. Item cold start

Item mới chưa có tương tác vẫn có thể được gợi ý nếu có nội dung:

- Tiêu đề và mô tả.
- Danh mục và tag.
- Thuộc tính sản phẩm.
- Ảnh hoặc embedding.
- Thông tin do nhà xuất bản/người bán cung cấp.

Hệ thống có thể so item mới với user profile hoặc item tương tự. Chất lượng phụ thuộc độ đầy đủ và chính xác của metadata.

### 8.2. User cold start

Người dùng mới chưa có lịch sử nên chưa có profile hành vi. Có thể:

- Hỏi sở thích hoặc chủ đề ban đầu.
- Dùng lựa chọn onboarding.
- Dùng ngữ cảnh hiện tại nếu phù hợp và được phép.
- Hiển thị nội dung phổ biến trong danh mục người dùng chọn.
- Cập nhật profile sau những tương tác đầu tiên.

Nếu không có bất kỳ thông tin user nào, content-based cá nhân hóa có giới hạn. Có thể dùng popular/trending fallback cho tới khi có tín hiệu.

### 8.3. Sparse history

Một user chỉ có một hoặc hai tương tác có thể tạo profile thiếu ổn định. Có thể kết hợp:
- Sở thích khai báo.
- Hồ sơ dài hạn của nhóm nội dung đã chọn.
- Tín hiệu phiên.
- Fallback theo danh mục.
- Profile cập nhật dần khi có thêm dữ liệu.

Không nên giả định một click đơn lẻ đại diện đầy đủ sở thích lâu dài.

## 9. Ưu điểm và hạn chế

### 9.1. Ưu điểm

- Có thể gợi ý item mới nếu metadata sẵn có.
- Không cần nhiều tương tác từ người dùng khác.
- Có thể giải thích gợi ý dựa trên từ khóa, category hoặc item tham chiếu.
- Dễ cá nhân hóa theo hồ sơ riêng.
- Có thể triển khai baseline bằng TF-IDF và cosine similarity.
- Phù hợp khi nội dung item giàu thông tin.

### 9.2. Hạn chế

- Chất lượng phụ thuộc feature engineering và metadata.
- User profile có thể bị lệch nếu tương tác nhiễu.
- Dễ overspecialization: liên tục gợi ý nội dung giống những gì user đã xem.
- Khó khám phá sở thích mới nằm ngoài hồ sơ.
- Feature bias có thể phản ánh định kiến trong metadata.
- Nếu item content nghèo, các item khác biệt thực tế có thể có vector gần như nhau.
- Không tận dụng trực tiếp sở thích cộng đồng như collaborative filtering.

### 9.3. Overspecialization

Nếu hệ thống chỉ đề xuất các item gần nhất với lịch sử, user có thể bị mắc kẹt trong một chủ đề. Có thể cải thiện bằng:

- Reranking đa dạng.
- Giới hạn số item cùng category.
- Dành một phần vị trí cho chủ đề khám phá.
- Kết hợp popular/trending hoặc collaborative signals.
- Duy trì nhiều profile sở thích thay vì chỉ một vector trung bình.

### 9.4. Thiên lệch từ nội dung

Metadata có thể thiếu, cũ hoặc được viết theo cách quảng bá. Mô hình sẽ học những gì được biểu diễn, không tự biết phần nào bị bỏ sót.

Cần:
- Kiểm tra chất lượng metadata theo danh mục.
- Theo dõi item có ít thông tin.
- Tránh dùng proxy không phù hợp cho đặc điểm người dùng.
- Đánh giá chất lượng gợi ý theo các nhóm item và user.
- Cung cấp cơ chế phản hồi và ẩn nội dung không phù hợp.

## 10. Đánh giá recommender

### 10.1. Vì sao accuracy không phù hợp?

Recommender thường tạo danh sách xếp hạng, không chỉ dự đoán một nhãn. Người dùng chỉ nhìn vài item đầu. Vì vậy cần metric đánh giá chất lượng top-K và vị trí item liên quan.

### 10.2. Precision@K

**Precision@K = số item relevant trong top-K / K**.

Đo tỷ lệ item được gợi ý trong danh sách đầu có liên quan theo định nghĩa relevance.

Nếu K=5 và có 3 item relevant, Precision@5 = 3/5 = 0,6.

### 10.3. Recall@K

**Recall@K = số item relevant trong top-K / tổng số item relevant trong tập đánh giá của user**.

Nếu user có 10 item relevant trong test và top-5 tìm được 3, Recall@5 = 3/10 = 0,3.

Precision nhấn mạnh độ chính xác danh sách; Recall nhấn mạnh mức bao phủ các item relevant.

### 10.4. MAP@K

Average Precision tính precision tại mỗi vị trí xuất hiện item relevant rồi lấy trung bình theo số item relevant (có quy ước cutoff K). MAP lấy trung bình AP qua nhiều user.

MAP quan tâm thứ tự: item relevant xuất hiện sớm thường đóng góp nhiều hơn.

### 10.5. NDCG@K

NDCG đánh giá thứ hạng có xét mức độ relevance và giảm trọng số ở vị trí thấp hơn:

**DCG@K = Σᵢ₌₁ᴷ (2^relᵢ − 1)/log₂(i+1)**

**NDCG@K = DCG@K / IDCG@K**.

Trong đó relᵢ là mức relevance ở vị trí i; IDCG là DCG lý tưởng khi xếp các item relevant cao nhất lên đầu. NDCG nằm trong [0,1] theo quy ước relevance không âm và IDCG hợp lệ.

### 10.6. Coverage và diversity

Ngoài relevance, nên theo dõi:
- **Catalog coverage:** tỷ lệ item trong catalog từng được gợi ý.
- **User coverage:** tỷ lệ user nhận được đủ số gợi ý hợp lệ.
- **Intra-list diversity:** mức khác biệt giữa các item trong cùng danh sách.
- **Novelty:** mức độ mới/lạ của item được gợi ý theo một định nghĩa rõ.
- **Freshness:** mức độ cập nhật của item.
- **Serendipity:** gợi ý vừa phù hợp vừa bất ngờ theo một cách có ích.

Không tối ưu một metric đơn lẻ nếu sản phẩm cần cân bằng relevance, diversity và khám phá.

## 11. Chia dữ liệu và tránh leakage

### 11.1. Temporal split

Trong hệ gợi ý, tương tác xảy ra theo thời gian. Nên mô phỏng quá trình triển khai:

- Train: các tương tác trước thời điểm T.
- Validation: tương tác trong giai đoạn sau T.
- Test: một giai đoạn tương lai hơn nữa.

Không dùng tương tác tương lai để tạo user profile khi đánh giá quá khứ.

### 11.2. Tạo profile chỉ từ lịch sử trước cutoff

Nếu đánh giá gợi ý cho user tại ngày 01/10, profile chỉ được dùng các tương tác có timestamp trước thời điểm đó. Item relevant trong test phải đến từ tương lai sau cutoff.

Nếu profile được tạo từ toàn bộ lịch sử, nó đã biết item mà hệ thống đang cố dự đoán.

### 11.3. Item metadata và thời điểm có sẵn

Nếu item chỉ được phát hành sau cutoff, không được đưa vào candidate set khi mô phỏng gợi ý tại cutoff. Metadata cũng cần là phiên bản có sẵn ở thời điểm đó nếu có thể thay đổi theo thời gian.

### 11.4. Fit vectorizer và transformer

TF-IDF, scaler, imputer và các bước học từ dữ liệu cần fit trên tập train/catalog có sẵn ở thời điểm đánh giá. Nếu vocabulary hoặc thống kê được học từ dữ liệu tương lai, phép đánh giá có thể lạc quan.

Đặt transformer trong Pipeline hoặc xây dựng ma trận item theo snapshot thời gian để đảm bảo tính nhất quán.

### 11.5. Negative sampling

Dữ liệu implicit feedback thường chỉ ghi nhận hành động quan sát được, không ghi rõ item user không thích. Không click không đồng nghĩa không thích; user có thể chưa nhìn thấy item.

Nếu lấy negative samples:
- Chọn từ item thực sự có thể được hiển thị tại thời điểm đó.
- Phân biệt impression không click với item chưa từng được hiển thị.
- Dùng cùng quy tắc sampling cho baseline và mô hình so sánh.
- Báo rõ cách tạo negative vì metric phụ thuộc tập ứng viên.

## 12. Python: TF-IDF, user profile và top-K recommendations

Ví dụ dưới đây dùng mô tả item, TF-IDF và lịch sử tương tác tích cực. Dữ liệu giả lập để minh họa cách tạo profile, tính cosine score và loại item đã xem.

~~~python
import numpy as np
import pandas as pd

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

items = pd.DataFrame({
    "item_id": ["b1", "b2", "b3", "b4", "b5", "b6"],
    "title": [
        "Nhap mon hoc may",
        "Hoi quy tuyen tinh",
        "Lap trinh Python",
        "Lich su hoi hoa",
        "Hoc sau va mang noron",
        "Thong ke ung dung",
    ],
    "description": [
        "kien thuc co ban ve machine learning va du lieu",
        "mo hinh hoi quy va danh gia sai so",
        "lap trinh python xu ly du lieu",
        "lich su my thuat va hoi hoa",
        "deep learning neural network va toi uu",
        "xac suat thong ke va phan tich du lieu",
    ],
    "category": [
        "machine-learning",
        "statistics",
        "programming",
        "arts",
        "machine-learning",
        "statistics",
    ],
})

interactions = pd.DataFrame({
    "user_id": ["u1", "u1", "u1", "u2"],
    "item_id": ["b1", "b3", "b6", "b4"],
    "weight": [3.0, 2.0, 4.0, 3.0],
})

# Ghép nội dung item; category được thêm như một phần metadata.
items["content"] = (
    items["title"] + " " +
    items["description"] + " " +
    items["category"].str.replace("-", " ", regex=False)
)

vectorizer = TfidfVectorizer(
    lowercase=True,
    ngram_range=(1, 2),
    min_df=1,
)

item_matrix = vectorizer.fit_transform(items["content"])

item_to_index = {
    item_id: index
    for index, item_id in enumerate(items["item_id"])
}

def recommend_for_user(user_id, top_k=3):
    history = interactions[
        (interactions["user_id"] == user_id) &
        (interactions["weight"] > 0)
    ]

    if history.empty:
        return items.head(top_k)[["item_id", "title"]]

    indices = [
        item_to_index[item_id]
        for item_id in history["item_id"]
        if item_id in item_to_index
    ]

    weights = history["weight"].to_numpy(dtype=float)

    # Hồ sơ user là trung bình có trọng số của vector item tích cực.
    profile = (
        item_matrix[indices].multiply(weights[:, None]).sum(axis=0)
        / weights.sum()
    )

    scores = cosine_similarity(profile, item_matrix).ravel()

    # Loại các item user đã tương tác.
    seen = set(history["item_id"])
    for item_id in seen:
        if item_id in item_to_index:
            scores[item_to_index[item_id]] = -np.inf

    ranking = np.argsort(scores)[::-1][:top_k]

    result = items.iloc[ranking][["item_id", "title"]].copy()
    result["score"] = scores[ranking]
    return result

print(recommend_for_user("u1", top_k=3))
~~~

### 12.1. Đọc kết quả

- TfidfVectorizer tạo vector nội dung item.
- Mỗi tương tác tích cực có trọng số riêng.
- Profile user là trung bình có trọng số các item đã quan tâm.
- Cosine similarity xếp hạng item theo mức gần với profile.
- Item đã tương tác bị loại khỏi danh sách trong ví dụ.
- User chưa có lịch sử nhận fallback đơn giản; hệ thống thực tế nên dùng onboarding hoặc popular items theo danh mục.

Ví dụ fit vectorizer trên toàn bộ catalog hiện có để minh họa. Khi đánh giá theo thời gian, phải giới hạn catalog và vocabulary theo snapshot có sẵn tại cutoff. Không fit trên dữ liệu item tương lai nếu item đó chưa tồn tại ở thời điểm mô phỏng.

## 13. Python: đánh giá Precision@K, Recall@K và NDCG@K

Có thể viết hàm metric đơn giản cho một danh sách item đã xếp hạng:

~~~python
import numpy as np

def precision_at_k(recommended, relevant, k):
    top_k = recommended[:k]
    if k == 0:
        return 0.0
    hits = sum(item in relevant for item in top_k)
    return hits / k

def recall_at_k(recommended, relevant, k):
    if not relevant:
        return 0.0
    top_k = recommended[:k]
    hits = sum(item in relevant for item in top_k)
    return hits / len(relevant)

def ndcg_at_k(recommended, relevance, k):
    gains = [
        (2 ** relevance.get(item, 0) - 1) / np.log2(rank + 2)
        for rank, item in enumerate(recommended[:k])
    ]
    dcg = sum(gains)

    ideal_relevance = sorted(
        relevance.values(),
        reverse=True,
    )[:k]

    idcg = sum(
        (2 ** rel - 1) / np.log2(rank + 2)
        for rank, rel in enumerate(ideal_relevance)
    )

    return dcg / idcg if idcg > 0 else 0.0

recommended = ["b5", "b2", "b4", "b6"]
relevant_items = {"b2", "b5", "b6"}
graded_relevance = {
    "b2": 2,
    "b5": 3,
    "b6": 1,
}

print("Precision@3:", precision_at_k(
    recommended, relevant_items, 3
))
print("Recall@3:", recall_at_k(
    recommended, relevant_items, 3
))
print("NDCG@3:", ndcg_at_k(
    recommended, graded_relevance, 3
))
~~~

Hàm trên minh họa metric cho một user. Khi đánh giá toàn hệ thống, tính metric trên từng user đủ điều kiện rồi lấy trung bình theo quy tắc đã chọn. Cần xác định rõ cách xử lý user không có relevant item trong test và danh sách có ít hơn K item.

## 14. Kết hợp user features và item features

### 14.1. Matching theo thuộc tính

Một số bài toán có đặc trưng user và item cùng loại:

- User khai báo ngôn ngữ ưa thích; item có ngôn ngữ.
- User chọn cấp độ; khóa học có cấp độ.
- User đặt khoảng giá; sản phẩm có giá.
- User chọn chủ đề; bài viết có tag.

Có thể tạo các thành phần score:

**score(u,i) = α sim_topic(u,i) + β sim_language(u,i) + γ sim_level(u,i) + δ sim_price(u,i)**.

Một số thuộc tính là điều kiện cứng thay vì điểm mềm. Ví dụ item không có ngôn ngữ mà user đọc được có thể bị loại trước ranking, thay vì chỉ trừ điểm.

### 14.2. Kết hợp profile khai báo và hành vi

Hồ sơ tổng hợp:

**pᵤ = λ pᵤ_explicit + (1−λ)pᵤ_behavior**.

λ cao khi người dùng mới hoặc sở thích khai báo đáng tin; λ giảm khi lịch sử hành vi đủ phong phú. Đây là công thức minh họa, cần chuẩn hóa các vector trước khi cộng và kiểm tra trọng số.

### 14.3. Context-aware content matching

Một user có thể tìm nội dung học ngắn trong giờ nghỉ nhưng chọn khóa học dài vào cuối tuần. Ngữ cảnh phiên có thể điều chỉnh score hoặc lọc candidate:

- Thời lượng có thể hoàn thành.
- Thiết bị đang dùng.
- Ngôn ngữ hiện tại.
- Mục tiêu của phiên.
- Tình trạng sẵn có của item.

Ngữ cảnh cần có sẵn tại thời điểm dự đoán. Không sử dụng dữ liệu được tạo sau hành động cần dự đoán.

## 15. So sánh với collaborative filtering và hybrid recommender

| Phương pháp | Tín hiệu chính | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Content-based | Đặc trưng item và profile user | Gợi ý item mới có metadata; dễ giải thích theo nội dung | Dễ overspecialization; phụ thuộc metadata |
| Collaborative filtering | Mẫu tương tác giữa user và item | Khám phá sở thích cộng đồng và liên hệ tiềm ẩn | Cold start và ma trận tương tác thưa |
| Hybrid | Kết hợp content và collaborative signals | Bù điểm yếu của từng phương pháp | Phức tạp hơn, cần đánh giá và cân bằng tín hiệu |

Một hệ thống thực tế có thể dùng content-based để tạo candidate cho item mới, collaborative filtering để khai thác xu hướng cộng đồng và một ranker để kết hợp điểm. Bài học này tập trung vào content-based, nhưng cần biết vị trí của nó trong kiến trúc recommender rộng hơn.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng ID item như feature nội dung | Similarity không có ý nghĩa | Dùng mô tả, category, thuộc tính thực |
| Chỉ nối văn bản mà bỏ metadata quan trọng | Gợi ý bỏ qua giá, ngôn ngữ hoặc cấp độ | Kết hợp các khối feature có trọng số |
| Dùng click như sở thích chắc chắn | Profile bị nhiễu | Phân biệt impression, click, dwell, save, purchase và negative feedback |
| Không chuẩn hóa vector trước khi cộng | Một khối feature có thể lấn át | Chuẩn hóa từng modality và tuning trọng số |
| Tạo profile từ toàn bộ lịch sử | Leakage khi đánh giá quá khứ | Chỉ dùng tương tác trước cutoff |
| Fit TF-IDF trên dữ liệu tương lai | Vocabulary và IDF biết trước catalog tương lai | Fit theo snapshot train/catalog tại thời điểm |
| Không loại item đã xem khi chính sách yêu cầu | Gợi ý lặp lại gây khó chịu | Áp dụng seen-item filtering |
| Chỉ gợi ý item gần nhất | Overspecialization | Dùng nhiều profile, diversity và exploration |
| Dùng cosine score như xác suất click | Diễn giải sai | Xem là similarity/ranking score |
| Đánh giá bằng accuracy | Không phản ánh chất lượng top-K | Dùng Precision/Recall/MAP/NDCG@K |
| Negative sampling từ item chưa được hiển thị | Gán nhãn âm sai | Phân biệt impression và chưa từng được xem |
| Chỉ đánh giá item phổ biến | Bỏ qua long-tail và coverage | Báo coverage, novelty và phân khúc |
| Không xử lý cold-start user | Không có profile ban đầu | Onboarding, context hoặc fallback |
| Dùng thuộc tính user không phù hợp | Gây thiên lệch hoặc loại trừ | Chọn feature cần thiết, có căn cứ và kiểm tra fairness |
| Tính ma trận item-item đầy đủ cho catalog lớn | Tốn bộ nhớ O(n²) | Nearest-neighbor index hoặc truy vấn top neighbors |
| Không cập nhật metadata | Gợi ý theo nội dung cũ | Version hóa và cập nhật catalog |

## 17. Quy trình thực hành content-based filtering

1. **Xác định mục tiêu:** gợi ý nội dung nào, cho user nào, tại thời điểm nào và với K bao nhiêu.
2. **Xác định catalog:** item hợp lệ, trạng thái khả dụng và metadata theo thời điểm.
3. **Chuẩn bị user/item/interactions:** chuẩn hóa ID, timestamp, loại sự kiện và schema.
4. **Xây dựng item features:** text, category, numeric, image hoặc embedding.
5. **Xây dựng user profile:** khai báo, positive interactions, negative feedback và time decay.
6. **Chuẩn hóa feature:** scale từng khối, chọn metric và trọng số.
7. **Tạo candidate set:** lọc khả dụng, danh mục, item đã xem và ràng buộc.
8. **Tính score:** user-item cosine/dot product hoặc item-item similarity.
9. **Xếp hạng top-K:** sắp điểm và xử lý tie, missing, seen items.
10. **Rerank:** diversity, freshness, novelty hoặc business constraints.
11. **Đánh giá offline:** temporal split, Precision@K, Recall@K, MAP@K, NDCG@K và coverage.
12. **Phân tích lỗi:** cold start, overspecialization, metadata nghèo và nhóm item/user.
13. **So sánh baseline:** popular items, content-only, collaborative hoặc hybrid.
14. **Triển khai:** lưu vectorizer/encoder, profile logic, candidate rules và model version.
15. **Theo dõi:** click/save/purchase, diversity, coverage, drift và phản hồi người dùng.
16. **Cập nhật:** làm mới metadata và profile theo lịch hoặc theo sự kiện.

## 18. Bài tập tự luyện

### Bài 1 — Xác định biểu diễn item

Một hệ thống gợi ý khóa học có các trường: title, description, category, level, duration và language.

1. Phân loại trường nào là text, nominal, ordinal và numeric.
2. Đề xuất cách mã hóa từng loại.
3. Vì sao không nên dùng course_id như feature số?
4. Nếu duration có phân phối lệch phải, có thể thử biến đổi nào?

### Bài 2 — Tạo user profile có trọng số

Một user có ba tương tác tích cực với trọng số lần lượt 3, 2 và 5. Các vector item là:

- z₁ = (1, 0)
- z₂ = (0, 1)
- z₃ = (1, 1)

1. Tính profile trung bình có trọng số.
2. Chuẩn hóa profile về norm L2 bằng 1.
3. Giải thích item thứ ba ảnh hưởng profile ra sao.

### Bài 3 — Cosine similarity

User profile p = (1,1), hai item:

- A = (1,0)
- B = (1,1)

1. Tính cosine similarity giữa p và A.
2. Tính cosine similarity giữa p và B.
3. Item nào được xếp hạng cao hơn?
4. Vì sao score này không phải xác suất click?

### Bài 4 — Tính top-K metric

Một user có tập relevant trong test là {A, B, C, D}. Hệ thống trả ranking [B, X, A, Y, C].

1. Tính Precision@3.
2. Tính Recall@3.
3. Nếu item relevant đầu tiên ở vị trí 1 và tiếp theo ở vị trí 3, tính Average Precision@3 theo mẫu số K.
4. NDCG khác Precision ở điểm nào?

### Bài 5 — Xử lý negative feedback

Một user thường đọc nội dung về Python nhưng đã ẩn nhiều bài quảng cáo khóa học Python.

1. Vì sao không nên coi mọi nội dung Python là tích cực?
2. Nêu hai cách dùng negative feedback.
3. Làm sao phân biệt user không thích chủ đề với user chỉ không thích một loại item?

### Bài 6 — Cold start

Một khóa học mới chưa có lượt xem hoặc mua nhưng có title, description, category, level và duration.

1. Content-based có thể gợi ý item này bằng cách nào?
2. Collaborative filtering gặp hạn chế gì?
3. Metadata thiếu hoặc sai sẽ ảnh hưởng ra sao?
4. Với user mới không có history, có thể dùng tín hiệu nào?

### Bài 7 — Tránh leakage

Một nhóm đánh giá recommender tại ngày 01/10 nhưng tạo user profile bằng toàn bộ tương tác tới cuối năm.

1. Vì sao kết quả bị leakage?
2. Profile đúng phải dùng những tương tác nào?
3. Candidate set cần tuân theo điều kiện thời gian nào?
4. Đề xuất một cách chia train/validation/test phù hợp.

---

## 19. Đáp án tự đối chiếu

**Bài 1.**

- Title và description: text, dùng TF-IDF hoặc embedding.
- Category và language: nominal, dùng one-hot/multi-hot hoặc mismatch score.
- Level: ordinal nếu có thứ tự rõ, có thể mã hóa rank rồi chuẩn hóa; nếu chỉ là nhãn không thứ tự thì xử lý như nominal.
- Duration: numeric, có thể scale hoặc log1p nếu lệch phải.
- course_id chỉ định danh, không biểu diễn nội dung hoặc khoảng cách có ý nghĩa.

**Bài 2.**

Profile:

**p = (3z₁ + 2z₂ + 5z₃)/(3+2+5)**

= **(3(1,0) + 2(0,1) + 5(1,1))/10**

= **(8,7)/10 = (0,8; 0,7)**.

Norm:

**||p||₂ = √(0,8² + 0,7²) = √1,13 ≈ 1,0630**.

Profile chuẩn hóa:

**p̂ ≈ (0,752; 0,658)**.

Item thứ ba có trọng số 5, nên đóng góp mạnh nhất vào cả hai chiều.

**Bài 3.**

- cos(p,A) = (1×1 + 1×0)/(√2×1) = **1/√2 ≈ 0,707**.
- cos(p,B) = (1×1 + 1×1)/(√2×√2) = **1**.
- B được xếp hạng cao hơn vì cùng hướng với profile.
- Cosine đo độ tương tự vector, không được hiệu chuẩn thành xác suất click.

**Bài 4.**

Top-3 là [B, X, A], có hai item relevant:

- Precision@3 = **2/3 ≈ 0,667**.
- Recall@3 = **2/4 = 0,5**.
- AP@3 theo mẫu số K = [(1/1) + (2/3) + 0]/3 = **5/9 ≈ 0,556**.
- NDCG xét vị trí và mức relevance, có discount cho vị trí thấp; Precision chỉ đếm tỷ lệ relevant trong top-K, không phân biệt item relevant nằm ở vị trí 1 hay 3.

**Bài 5.**

1. Chủ đề Python có thể phù hợp nhưng quảng cáo khóa học lại không phù hợp; click hoặc chủ đề không phản ánh toàn bộ preference.
2. Trừ điểm từ negative profile; hoặc lọc loại item quảng cáo/nhà cung cấp bị ẩn. Có thể đưa negative signal vào ranker có giám sát.
3. Phân tích negative theo category, loại item, nhà cung cấp, format và ngữ cảnh; không khái quát một phản hồi cho một item thành sự từ chối toàn bộ chủ đề.

**Bài 6.**

1. So sánh nội dung khóa học mới với user profile hoặc item đã thích bằng TF-IDF/embedding/category.
2. Item mới không có interaction nên collaborative filtering thuần tương tác thiếu tín hiệu để học quan hệ.
3. Metadata nghèo làm vector thiếu thông tin; metadata sai có thể tạo similarity sai và gợi ý không phù hợp.
4. Onboarding, chủ đề khai báo, ngôn ngữ, mục tiêu phiên hoặc popular items trong danh mục user chọn.

**Bài 7.**

1. Profile dùng tương tác sau 01/10, tức biết trước hành vi mà hệ thống cần dự đoán.
2. Chỉ dùng tương tác có timestamp trước cutoff 01/10.
3. Chỉ item đã tồn tại và có thể hiển thị tại cutoff được đưa vào candidate set.
4. Train dùng tương tác trước thời điểm T1; validation dùng giai đoạn T1 đến T2; test dùng giai đoạn sau T2. Mỗi profile được tái tạo từ lịch sử trước thời điểm dự đoán.

## 20. Ghi nhớ

- **Content-based filtering** so sánh nội dung item với hồ sơ sở thích của người dùng hoặc với item đã quan tâm.
- Item có thể được biểu diễn bằng text, TF-IDF, category, numeric features, image hoặc embedding.
- User profile có thể đến từ sở thích khai báo, positive/negative interactions và time decay.
- Điểm user-item thường dùng cosine similarity hoặc dot product; similarity score không phải xác suất click.
- Item-to-item similarity có thể tạo gợi ý giải thích được từ item tham chiếu.
- Candidate filtering, seen-item policy, top-K và reranking là các bước quan trọng của hệ gợi ý.
- Content-based hỗ trợ item cold start khi có metadata, nhưng user cold start cần onboarding hoặc fallback.
- Overspecialization có thể giảm bằng diversity, nhiều profile và exploration.
- Đánh giá bằng Precision@K, Recall@K, MAP@K, NDCG@K, coverage và diversity.
- Dùng temporal split, profile chỉ từ lịch sử trước cutoff, candidate catalog đúng thời điểm và transformer fit trên dữ liệu train.
- Chất lượng recommender phụ thuộc dữ liệu nội dung, định nghĩa tương tác, cách xây profile và quy trình đánh giá.

Content-based filtering biến nội dung item và sở thích người dùng thành một phép đo phù hợp để xếp hạng gợi ý. Một hệ thống tốt cần **biểu diễn đúng nội dung, xây hồ sơ từ tín hiệu đáng tin, kiểm soát sự lặp lại và đánh giá top-K theo đúng thời điểm sử dụng**.
