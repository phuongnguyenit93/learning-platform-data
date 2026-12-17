# Xác định mục tiêu phân cụm và độ tương tự phù hợp

## 1. Bắt đầu từ câu hỏi nghiệp vụ, không bắt đầu từ thuật toán

Một nền tảng bán lẻ muốn chia khách hàng thành các nhóm để thiết kế chương trình chăm sóc. Dữ liệu có thể gồm số lần mua, tổng chi tiêu, số ngày từ lần mua gần nhất, loại sản phẩm quan tâm, kênh mua hàng và khu vực sinh sống.

Nhóm phát triển có thể chạy K-Means ngay và chọn một số cụm bất kỳ. Nhưng kết quả đó chưa chắc hữu ích. Nếu mục tiêu là nhận diện khách hàng có nguy cơ ngừng mua, cách biểu diễn và đo tương tự phải nhấn mạnh hành vi gần đây. Nếu mục tiêu là đề xuất sản phẩm, mức độ giống nhau về danh mục quan tâm có thể quan trọng hơn tổng chi tiêu. Nếu mục tiêu là tìm nhóm khách có hành vi bất thường, những điểm xa phần lớn dữ liệu có thể cần được giữ riêng thay vì ép vào một cụm.

**Clustering (phân cụm)** là nhóm các quan sát sao cho những quan sát trong cùng cụm giống nhau theo một cách đo đã chọn, đồng thời khác nhau với các cụm khác theo tiêu chí tương ứng. Đây là bài toán học không giám sát: thường không có nhãn đúng/sai cho từng quan sát để mô hình học trực tiếp.

Không tồn tại một cách phân cụm “đúng” độc lập với mục tiêu. Cụm được tạo ra phụ thuộc vào:

- Đơn vị cần nhóm: khách hàng, giao dịch, sản phẩm, văn bản hay thiết bị.
- Mục đích sử dụng kết quả.
- Những đặc trưng được đưa vào.
- Cách biểu diễn và chuẩn hóa đặc trưng.
- Độ đo khoảng cách hoặc độ tương tự.
- Thuật toán và các tham số.
- Cách đánh giá tính hữu ích và độ ổn định của cụm.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và phân tích khả năng khái quát hóa. Bài học này tập trung vào bước đầu của phân cụm: xác định mục tiêu, chọn đơn vị quan sát, xây dựng biểu diễn và chọn độ tương tự phù hợp trước khi chọn thuật toán.

Sau bài học, người học có thể:

1. Chuyển nhu cầu nghiệp vụ thành mục tiêu phân cụm có thể kiểm tra.
2. Xác định đơn vị quan sát, phạm vi dữ liệu và thời điểm tạo đặc trưng.
3. Phân biệt similarity và distance, hiểu vì sao lựa chọn metric ảnh hưởng kết quả.
4. Chọn độ đo phù hợp cho dữ liệu số, văn bản/vector, nhị phân, phân loại và dữ liệu hỗn hợp.
5. Nhận biết tác động của scale, feature weighting, outlier và chiều dữ liệu.
6. Chọn thuật toán có giả định phù hợp với metric và hình dạng cụm mong muốn.
7. Đánh giá cụm bằng chỉ số nội bộ, độ ổn định và mức hữu ích trong nghiệp vụ.

## 2. Xác định mục tiêu phân cụm

### 2.1. Viết rõ quyết định sẽ dùng kết quả

Một yêu cầu như “hãy chia khách hàng thành 5 nhóm” chưa phải mục tiêu đầy đủ. Cần biết nhóm được dùng để làm gì:

- Thiết kế thông điệp chăm sóc khác nhau.
- Tìm các kiểu hành vi mua hàng.
- Phân loại danh mục sản phẩm để tổ chức kho.
- Tìm các vùng giao dịch có hành vi bất thường.
- Gom các bài viết có chủ đề gần nhau.
- Phân tích các kiểu sử dụng tính năng trong sản phẩm số.

Mục đích quyết định những đặc trưng nào có ý nghĩa và thế nào là “giống nhau”. Ví dụ, với phân nhóm để chăm sóc khách hàng, hai khách có cùng tổng chi tiêu nhưng một người mua gần đây và một người đã lâu không quay lại có thể cần được đặt ở hai nhóm khác nhau.

Nên viết mục tiêu dưới dạng:

> Nhóm [đơn vị quan sát] dựa trên [loại hành vi/thuộc tính] trong [khoảng thời gian], để hỗ trợ [quyết định], với yêu cầu [ràng buộc về quy mô, khả năng giải thích hoặc chi phí].

Ví dụ:

> Nhóm khách hàng dựa trên tần suất, giá trị và độ gần của giao dịch trong 90 ngày trước ngày chốt dữ liệu, để thiết kế chương trình chăm sóc phù hợp; mỗi nhóm cần đủ lớn để triển khai và có đặc điểm hành vi diễn giải được.

### 2.2. Chọn đúng đơn vị quan sát

Đơn vị quan sát là đối tượng mà mỗi hàng dữ liệu đại diện.

| Mục tiêu | Đơn vị quan sát | Ví dụ đặc trưng |
| --- | --- | --- |
| Phân nhóm khách hàng | Một khách hàng tại một thời điểm chốt | Recency, frequency, monetary |
| Phân nhóm giao dịch | Một giao dịch | Giá trị, thời gian, kênh, thiết bị |
| Phân nhóm sản phẩm | Một sản phẩm | Giá, danh mục, lượt xem, tỷ lệ hoàn |
| Phân nhóm văn bản | Một tài liệu | TF-IDF hoặc embedding |
| Phân nhóm thiết bị | Một thiết bị theo cửa sổ thời gian | CPU, bộ nhớ, lưu lượng, lỗi |
| Phân nhóm phiên sử dụng | Một phiên | Thời lượng, số trang, hành động |

Nếu một khách hàng có nhiều giao dịch, không nên vô tình xem mỗi giao dịch như một khách hàng. Nếu mục tiêu là phân nhóm khách hàng, cần tổng hợp dữ liệu theo khách hàng và thời điểm chốt.

### 2.3. Xác định phạm vi và thời điểm dữ liệu

Cần trả lời:

- Phân cụm cho toàn bộ lịch sử hay một khoảng thời gian gần đây?
- Mỗi quan sát được tạo tại thời điểm nào?
- Có cần tạo cụm mới hàng tháng hay giữ một bộ cụm cố định?
- Dữ liệu tương lai có thể xuất hiện trong đặc trưng không?
- Các quan sát có phụ thuộc cùng khách hàng, thiết bị hoặc cửa hàng không?

Ví dụ phân nhóm khách hàng tại ngày 30/06 bằng dữ liệu 90 ngày trước đó. Nếu tính tổng chi tiêu bằng cả dữ liệu tháng 7, cụm đã dùng thông tin tương lai so với thời điểm phân nhóm.

### 2.4. Phân biệt phân cụm với phân loại

| Phân loại (classification) | Phân cụm (clustering) |
| --- | --- |
| Có nhãn mục tiêu đã xác định | Không cần nhãn mục tiêu |
| Học cách dự đoán nhãn cho mẫu mới | Tìm cấu trúc nhóm trong dữ liệu |
| Đánh giá bằng nhãn thật và metric có giám sát | Thường đánh giá nội bộ, ổn định và giá trị sử dụng |
| Ví dụ: dự đoán giao dịch gian lận | Ví dụ: khám phá kiểu hành vi giao dịch |

Không nên đặt tên cụm rồi xem tên đó như nhãn thật. Ví dụ “khách hàng trung thành” chỉ là cách diễn giải một cụm sau khi xem đặc điểm của nó; cần xác minh bằng dữ liệu và nghiệp vụ.

## 3. Định nghĩa thế nào là giống nhau

### 3.1. Similarity và distance

**Similarity (độ tương tự)** thường tăng khi hai đối tượng giống nhau hơn. **Distance (khoảng cách)** thường giảm khi hai đối tượng giống nhau hơn.

Hai cách biểu diễn có thể liên hệ với nhau nhưng không phải lúc nào cũng chuyển đổi bằng một công thức chung. Ví dụ cosine similarity nằm trong [-1, 1] với vector tổng quát; cosine distance thường được định nghĩa là 1 trừ cosine similarity. Với vector không âm, cosine similarity thường nằm trong [0,1].

Một độ đo khoảng cách metric về mặt toán học thường thỏa:

1. Không âm: d(x,y) ≥ 0.
2. Đồng nhất: d(x,y) = 0 khi và chỉ khi x = y.
3. Đối xứng: d(x,y) = d(y,x).
4. Bất đẳng thức tam giác: d(x,z) ≤ d(x,y) + d(y,z).

Một số hàm được dùng như dissimilarity trong thực tế không thỏa tất cả các tính chất metric. Điều này không nhất thiết làm chúng vô dụng, nhưng cần kiểm tra thuật toán có chấp nhận loại độ đo đó hay không.

### 3.2. Câu hỏi nghiệp vụ giúp chọn độ đo

Giả sử có hai khách hàng:

- Khách A: mua 10 đơn, tổng chi tiêu 10 triệu đồng.
- Khách B: mua 2 đơn, tổng chi tiêu 10 triệu đồng.

Nếu chỉ xét tổng chi tiêu, hai khách giống nhau. Nếu xét cả tần suất và giá trị đơn, họ khác nhau. Nếu mục tiêu là dự đoán phản ứng với ưu đãi theo mức chi tiêu, tổng chi tiêu có thể quan trọng hơn. Nếu mục tiêu là hiểu thói quen mua, số đơn và khoảng cách giữa các lần mua cũng quan trọng.

Trước khi chọn metric, hãy hỏi:

- Hai đối tượng được xem là giống nhau nếu cùng tổng quy mô hay cùng tỷ lệ/hướng hành vi?
- Khác biệt 1 đơn vị có ý nghĩa như nhau trên mọi feature không?
- Giá trị tuyệt đối hay tỷ lệ tương đối quan trọng hơn?
- Sự vắng mặt của một đặc trưng có mang thông tin không?
- Category khác nhau có mức độ khác nhau hay chỉ là khác/giống?
- Có cần coi một số đặc trưng quan trọng hơn các đặc trưng khác không?

### 3.3. Tránh chọn metric chỉ vì thuật toán mặc định

K-Means thường dùng khoảng cách Euclidean bình phương tới centroid. Điều này không có nghĩa Euclidean phù hợp với mọi bài toán. Nếu dữ liệu là văn bản sparse, category rời rạc hoặc có nhiều feature ở scale khác nhau, việc chạy K-Means trực tiếp có thể tạo cụm khó diễn giải.

Hãy chọn cách biểu diễn và độ đo trước, sau đó chọn thuật toán tương thích. Trong một số bài toán, thuật toán và metric được lựa chọn cùng nhau vì mỗi thuật toán có giả định hình học riêng.

## 4. Khoảng cách cho dữ liệu số

### 4.1. Euclidean distance

Khoảng cách Euclidean là độ dài đoạn thẳng giữa hai điểm:

**d₂(x,y) = √[Σⱼ (xⱼ − yⱼ)²]**.

Ví dụ hai điểm A=(1,2) và B=(4,6):

**d₂(A,B) = √[(4−1)² + (6−2)²] = √25 = 5**.

Đặc điểm:

- Phù hợp khi khoảng cách hình học trong không gian số có ý nghĩa.
- Sai khác lớn trên một feature bị bình phương nên có ảnh hưởng mạnh.
- Nhạy với đơn vị và scale của feature.
- Thường phù hợp với K-Means và Ward linkage khi dữ liệu đã được chuẩn bị đúng.

Nếu một feature là thu nhập tính bằng triệu đồng và một feature là tỷ lệ từ 0 đến 1, thu nhập có thể chi phối khoảng cách nếu không scale.

### 4.2. Manhattan distance

Khoảng cách Manhattan:

**d₁(x,y) = Σⱼ |xⱼ − yⱼ|**.

Ví dụ A=(1,2), B=(4,6):

**d₁(A,B) = |4−1| + |6−2| = 7**.

Manhattan cộng độ lệch tuyệt đối theo từng chiều. Nó ít nhấn mạnh sai khác cực lớn trên một chiều hơn Euclidean do không bình phương chênh lệch.

Có thể phù hợp khi tổng độ lệch theo từng feature có ý nghĩa hoặc khi muốn dùng hình học L1. Tuy nhiên, Manhattan vẫn nhạy với scale và không tự giải quyết feature không liên quan.

### 4.3. Minkowski distance

Minkowski là họ khoảng cách tổng quát:

**dₚ(x,y) = (Σⱼ |xⱼ − yⱼ|ᵖ)^(1/p)**.

- p=1: Manhattan.
- p=2: Euclidean.
- p tiến tới vô cùng: Chebyshev distance.

Chebyshev lấy độ lệch lớn nhất trên một chiều:

**d∞(x,y) = maxⱼ |xⱼ − yⱼ|**.

Chọn p theo ý nghĩa của bài toán và cách thuật toán sử dụng metric. Không nên tuning p mà không có giả thuyết hoặc cách đánh giá rõ ràng.

### 4.4. Mahalanobis distance

Nếu các feature tương quan, Euclidean có thể đếm lặp một phần thông tin. Mahalanobis sử dụng ma trận hiệp phương sai Σ:

**dM(x,y) = √[(x−y)ᵀΣ⁻¹(x−y)]**.

Độ đo này tính đến scale và tương quan giữa các chiều. Ví dụ hai biến đo gần như cùng một khía cạnh, Mahalanobis có thể giảm việc xem chúng như hai bằng chứng độc lập.

Cần lưu ý:

- Ước lượng Σ cần đủ dữ liệu.
- Ma trận có thể suy biến khi số chiều lớn hoặc feature phụ thuộc tuyến tính.
- Có thể cần regularization hoặc ước lượng covariance ổn định.
- Không nên dùng Mahalanobis mà không kiểm tra ý nghĩa và chất lượng covariance.

## 5. Độ tương tự cho vector, văn bản và dữ liệu nhị phân

### 5.1. Cosine similarity

Cosine similarity đo góc giữa hai vector:

**cos(x,y) = (xᵀy)/(||x||₂ ||y||₂)**.

Cosine distance thường được định nghĩa:

**d_cos(x,y) = 1 − cos(x,y)**.

Ví dụ:

- x=(1,0), y=(10,0): cosine similarity = 1, vì hai vector cùng hướng.
- x=(1,0), z=(0,1): cosine similarity = 0, vì hai vector vuông góc.

Cosine nhấn mạnh hướng hơn độ lớn vector. Điều này hữu ích cho văn bản TF-IDF hoặc embedding khi nội dung/hướng ngữ nghĩa quan trọng hơn độ dài vector.

Lưu ý:

- Vector zero không có hướng, nên cosine similarity không xác định theo công thức gốc; thư viện có thể áp dụng quy ước riêng.
- Cosine similarity không đo độ lớn tuyệt đối.
- Với vector có giá trị âm, miền giá trị và cách diễn giải cần chú ý.
- Cosine distance không luôn thỏa mọi tính chất metric trong mọi quy ước; kiểm tra yêu cầu của thuật toán.

### 5.2. Jaccard similarity cho tập hợp hoặc vector nhị phân

Với hai tập A và B:

**J(A,B) = |A ∩ B| / |A ∪ B|**.

Jaccard distance:

**dJ(A,B) = 1 − J(A,B)**.

Ví dụ:
- A={xem sản phẩm, thêm giỏ, thanh toán}.
- B={xem sản phẩm, thêm giỏ}.
- Giao có 2 phần tử, hợp có 3 phần tử.
- Jaccard similarity = 2/3; distance = 1/3.

Jaccard hữu ích khi sự xuất hiện của feature quan trọng hơn số lần xuất hiện và các giá trị 0 chung không nên làm hai đối tượng giống nhau quá mức.

Với vector nhị phân, Jaccard tập trung vào các vị trí cùng bằng 1. Nếu cả hai cùng bằng 0 ở nhiều chiều, những vị trí đó không đóng góp vào giao hoặc hợp.

### 5.3. Hamming distance

Hamming distance đếm số vị trí khác nhau giữa hai vector cùng chiều:

**dH(x,y) = Σⱼ I(xⱼ ≠ yⱼ)**.

Ví dụ:

- x=(mobile, web, card)
- y=(desktop, web, cash)

Có hai vị trí khác nhau nên Hamming distance = 2. Có thể chuẩn hóa bằng cách chia cho số chiều để nhận tỷ lệ khác biệt.

Hamming phù hợp với chuỗi ký hiệu, vector nhị phân hoặc category được mã hóa sao cho mỗi cột là một thuộc tính riêng. Không được áp dụng trực tiếp lên mã category rồi diễn giải khoảng cách số giữa mã; Hamming chỉ kiểm tra bằng/khác.

## 6. Độ đo cho dữ liệu phân loại và dữ liệu hỗn hợp

### 6.1. Dữ liệu nominal

Nominal là category không có thứ tự, ví dụ màu sắc, loại thiết bị hoặc phương thức thanh toán.

Một phép so sánh đơn giản cho một thuộc tính:

**d(xⱼ,yⱼ) = 0 nếu xⱼ = yⱼ; 1 nếu xⱼ ≠ yⱼ**.

Nếu có nhiều thuộc tính nominal, có thể lấy trung bình hoặc tổng có trọng số các mismatch. Không nên gán mã 1, 2, 3 rồi dùng Euclidean như thể khoảng cách giữa category có ý nghĩa số học.

### 6.2. Dữ liệu ordinal

Ordinal có thứ tự, ví dụ mức hài lòng thấp/trung bình/cao hoặc mức ưu tiên 1–5. Có thể ánh xạ thành thứ hạng rồi chuẩn hóa về [0,1]:

**z = (rank − 1)/(K − 1)**.

Sau đó dùng một độ đo số nếu khoảng cách thứ hạng là xấp xỉ phù hợp. Tuy nhiên, khoảng cách giữa “thấp” và “trung bình” chưa chắc bằng khoảng cách giữa “cao” và “rất cao”. Cần nêu rõ giả định khi biến ordinal thành số.

### 6.3. Binary đối xứng và bất đối xứng

Với binary đối xứng, cả trạng thái 0 và 1 đều có ý nghĩa tương đương. Ví dụ hai cờ cho biết thiết bị có hỗ trợ hai tính năng.

Với binary bất đối xứng, trạng thái 1 quan trọng hơn trạng thái 0. Ví dụ sự xuất hiện của một triệu chứng hiếm hoặc một hành động đặc biệt. Khi đó, hai đối tượng cùng không có sự kiện có thể không nên được xem là rất giống nhau.

Jaccard thường phù hợp hơn khi các giá trị 1 mang ý nghĩa chính và các giá trị 0 chung không nên tăng similarity.

### 6.4. Gower distance cho dữ liệu hỗn hợp

Dữ liệu thực tế thường có numeric, nominal, ordinal và binary cùng lúc. **Gower distance** là một cách kết hợp khác biệt theo từng feature về một khoảng cách tổng hợp, thường nằm trong [0,1].

Một cách biểu diễn tổng quát:

**dG(i,j) = [Σₖ wₖ δᵢⱼₖ dᵢⱼₖ] / [Σₖ wₖ δᵢⱼₖ]**.

Trong đó:

- dᵢⱼₖ là khác biệt của hai quan sát trên feature k, đã được đưa về thang phù hợp.
- wₖ là trọng số feature.
- δᵢⱼₖ bằng 1 nếu feature có đủ dữ liệu cho cặp quan sát, bằng 0 nếu bị thiếu hoặc không được tính theo quy tắc đã chọn.

Cách tính từng feature thường là:

- Numeric: chênh lệch tuyệt đối chia cho range phù hợp.
- Nominal: 0 nếu giống, 1 nếu khác.
- Ordinal: chênh lệch thứ hạng đã chuẩn hóa.
- Binary: theo quy tắc đối xứng hoặc bất đối xứng đã chọn.

Gower hữu ích khi không muốn ép mọi category thành một trục số liên tục. Nhưng cần quyết định cách xử lý missing, range, trọng số, category hiếm và binary bất đối xứng. Gower không tự quyết định feature nào quan trọng về nghiệp vụ.

## 7. Chuẩn hóa và trọng số đặc trưng

### 7.1. Vì sao scale quan trọng?

Giả sử dữ liệu có:

- Tổng chi tiêu: 0 đến 100.000.000.
- Số đơn: 0 đến 100.
- Tỷ lệ hoàn hàng: 0 đến 1.

Nếu dùng Euclidean trực tiếp, tổng chi tiêu có thể chi phối khoảng cách do thang đo lớn. Mô hình có thể tạo cụm chủ yếu theo tiền, dù mục tiêu muốn cân bằng hành vi mua và chất lượng giao dịch.

### 7.2. StandardScaler

StandardScaler biến đổi feature j:

**zⱼ = (xⱼ − μⱼ)/σⱼ**.

Sau biến đổi, feature có mean gần 0 và standard deviation gần 1 trên dữ liệu dùng để fit scaler.

Phù hợp khi:
- Muốn mỗi feature có scale tương đương theo độ lệch chuẩn.
- Dữ liệu không có outlier quá nghiêm trọng.
- Khoảng cách Euclidean hoặc mô hình nhạy scale được sử dụng.

StandardScaler không làm phân phối trở thành Gaussian và không loại bỏ outlier.

### 7.3. MinMaxScaler

MinMaxScaler ánh xạ giá trị về khoảng định trước, thường [0,1]:

**zⱼ = (xⱼ − minⱼ)/(maxⱼ − minⱼ)**.

Có thể hữu ích khi muốn giới hạn thang đo, nhưng min/max rất nhạy với outlier. Một giá trị cực lớn có thể nén phần lớn quan sát vào một khoảng rất hẹp.

### 7.4. RobustScaler

RobustScaler dùng median và interquartile range:

**zⱼ = (xⱼ − medianⱼ)/IQRⱼ**.

Cách này ít bị ảnh hưởng bởi một số outlier cực trị hơn StandardScaler. Tuy nhiên, nó không tự xử lý những outlier sai dữ liệu; cần kiểm tra nguồn gốc và ý nghĩa nghiệp vụ.

### 7.5. Log transform và biến đổi phân phối lệch

Feature như doanh thu hoặc số lượt truy cập thường lệch phải. Có thể dùng log1p:

**z = log(1+x)** với x ≥ 0.

Log transform giảm ảnh hưởng tương đối của giá trị rất lớn. Cần bảo đảm biến đổi phù hợp miền giá trị; không dùng log trực tiếp cho dữ liệu có giá trị âm nếu chưa có quy tắc hợp lý.

### 7.6. Feature weighting

Không phải mọi feature đều quan trọng như nhau. Có thể dùng trọng số wⱼ:

**d(x,y) = √[Σⱼ wⱼ(xⱼ−yⱼ)²]**.

Nếu wⱼ lớn, khác biệt trên feature j ảnh hưởng nhiều hơn. Nếu wⱼ=0, feature bị loại khỏi phép đo.

Trọng số nên dựa trên mục tiêu, kiến thức nghiệp vụ hoặc một quy trình đánh giá được thiết kế trước. Tăng trọng số chỉ vì feature có tương quan mạnh với một kết quả mong muốn có thể làm cụm bị chi phối bởi một chiều duy nhất.

### 7.7. Tránh chuẩn hóa hoặc weighting tùy tiện

Các bước scale và weighting thay đổi hình học dữ liệu. Vì vậy cần:

- Ghi lại transformer và tham số.
- Kiểm tra phân phối trước/sau biến đổi.
- So sánh các lựa chọn có giả thuyết.
- Kiểm tra độ ổn định của cụm.
- Lưu scaler cùng mô hình để gán cụm cho dữ liệu mới.

Khi đánh giá khả năng gán cụm cho dữ liệu tương lai, fit scaler trên tập tham chiếu/train rồi dùng đúng scaler đó cho dữ liệu mới. Không fit lại scaler trên mỗi batch nếu muốn duy trì ý nghĩa cụm nhất quán.

## 8. Chiều dữ liệu, outlier và missing values

### 8.1. Curse of dimensionality

Khi số chiều tăng cao:

- Khoảng cách giữa các điểm có thể trở nên ít phân biệt hơn.
- Dữ liệu thưa hơn trong không gian.
- Feature nhiễu có thể che tín hiệu.
- Khoảng cách Euclidean có thể bị chi phối bởi nhiều chiều yếu.
- Các thuật toán dựa trên mật độ khó xác định vùng lân cận phù hợp.

Cần chọn feature có ý nghĩa, loại ID không hữu ích, giảm chiều có kiểm soát hoặc dùng biểu diễn như embedding khi phù hợp. Không phải cứ giữ càng nhiều cột càng tốt.

### 8.2. Outlier

Outlier có thể kéo centroid của K-Means và làm thay đổi scale hoặc range. Trước khi loại bỏ, hãy xác định:

- Đó là lỗi nhập liệu hay sự kiện hợp lệ?
- Outlier có phải nhóm hiếm nhưng quan trọng không?
- Mục tiêu có cần phát hiện bất thường không?
- Có thể dùng RobustScaler, K-Medoids hoặc DBSCAN/HDBSCAN phù hợp hơn không?

Không xóa mẫu chỉ vì nó nằm xa phần lớn dữ liệu. Trong bài toán phát hiện bất thường, những điểm xa có thể chính là đối tượng cần tìm.

### 8.3. Missing values

Nhiều thuật toán clustering không xử lý missing trực tiếp. Cần chọn một chính sách:

- Loại quan sát nếu thiếu quá nhiều và có lý do.
- Impute numeric bằng median hoặc phương pháp phù hợp.
- Dùng category “unknown” cho nominal nếu missing có ý nghĩa.
- Thêm cờ missing nếu bản thân việc thiếu thông tin mang tín hiệu.
- Dùng độ đo có cơ chế bỏ qua feature thiếu, như một số cách triển khai Gower.

Imputation phải được fit trên dữ liệu tham chiếu và áp dụng nhất quán cho dữ liệu mới. Nếu missing không ngẫu nhiên, chỉ điền median có thể che mất cấu trúc quan trọng.

## 9. Chọn thuật toán phù hợp với mục tiêu và độ đo

### 9.1. K-Means

K-Means tìm K centroid và gán mỗi điểm vào centroid gần nhất, thường tối thiểu hóa tổng bình phương khoảng cách Euclidean trong cụm:

**J = Σₖ Σₓᵢ∈Cₖ ||xᵢ − μₖ||²**.

Phù hợp khi:

- Feature chủ yếu là numeric liên tục.
- Scale đã được xử lý.
- Cụm tương đối compact, gần hình cầu trong không gian đã chuẩn hóa.
- Cần gán dữ liệu mới vào centroid đã học.

Hạn chế:

- Cần chọn K.
- Nhạy với outlier và khởi tạo.
- Không phù hợp trực tiếp với category thô hoặc khoảng cách tùy ý.
- Có thể không tìm đúng cụm có hình dạng dài, cong hoặc mật độ khác nhau.

K-Means tối ưu squared Euclidean tới centroid. Không nên thay metric bằng cosine rồi giả định vẫn là thuật toán K-Means chuẩn; nếu mục tiêu là nhóm theo góc vector, cần dùng phương pháp tương thích như spherical K-Means hoặc một thuật toán hỗ trợ cosine.

### 9.2. Hierarchical clustering

Phân cụm phân cấp xây dựng cây quan hệ giữa các quan sát hoặc cụm. Agglomerative clustering bắt đầu từ các cụm đơn và gộp dần.

Các linkage phổ biến:

- **Single:** khoảng cách nhỏ nhất giữa hai điểm thuộc hai cụm.
- **Complete:** khoảng cách lớn nhất.
- **Average:** trung bình khoảng cách giữa các cặp điểm.
- **Ward:** gộp sao cho mức tăng within-cluster variance nhỏ nhất; phương pháp này gắn với hình học Euclidean.

Hierarchical clustering hữu ích khi muốn xem cấu trúc nhiều cấp qua dendrogram. Cần chú ý số mẫu vì ma trận khoảng cách cặp đôi có thể tốn bộ nhớ và thời gian.

### 9.3. DBSCAN

DBSCAN tìm các vùng có mật độ điểm cao và đánh dấu điểm thưa thành noise/outlier.

Tham số chính:

- **eps:** bán kính lân cận theo độ đo đã chọn.
- **min_samples:** số điểm tối thiểu trong vùng lân cận để tạo core point.

Có thể phù hợp khi cụm có hình dạng bất kỳ và có nhiễu. Nhưng kết quả nhạy với scale, metric và eps; mật độ khác nhau nhiều giữa các cụm có thể gây khó khăn.

DBSCAN hỗ trợ một số metric khoảng cách, nhưng metric được chọn phải phù hợp với dữ liệu và ý nghĩa eps. Với cosine, eps là cosine distance theo quy ước của thư viện, không phải độ dài Euclidean.

### 9.4. K-Medoids

K-Medoids đại diện mỗi cụm bằng một quan sát thực tế (medoid), thay vì mean centroid. Một số triển khai cho phép dùng ma trận khoảng cách tùy ý.

Có thể hữu ích khi:

- Muốn đại diện cụm bằng một đối tượng thực.
- Khoảng cách không phù hợp với centroid trung bình.
- Cần làm việc với dữ liệu hỗn hợp hoặc metric tùy chỉnh nếu triển khai hỗ trợ.

K-Medoids thường tốn tính toán hơn K-Means, nhất là khi số mẫu lớn.

### 9.5. Bảng gợi ý lựa chọn

| Tình huống | Biểu diễn/độ đo có thể thử | Thuật toán có thể thử |
| --- | --- | --- |
| Numeric, cụm compact | Euclidean sau scale | K-Means |
| Numeric, muốn xem cấu trúc nhiều cấp | Euclidean/Manhattan và linkage phù hợp | Agglomerative |
| Văn bản hoặc embedding | Cosine distance/similarity | Hierarchical, DBSCAN hoặc phương pháp phù hợp với cosine |
| Vector nhị phân thưa | Jaccard | Agglomerative hoặc DBSCAN nếu hỗ trợ metric |
| Category rời rạc | Hamming hoặc mismatch | K-Modes/hierarchical phù hợp |
| Dữ liệu hỗn hợp | Gower | Hierarchical hoặc K-Medoids |
| Cụm có hình dạng bất kỳ và có noise | Metric phù hợp với mật độ | DBSCAN/HDBSCAN |

Bảng chỉ là điểm bắt đầu. Cần kiểm tra implementation cụ thể có hỗ trợ metric, dữ liệu thiếu và kiểu feature hay không.

## 10. Đánh giá chất lượng phân cụm

### 10.1. Vì sao đánh giá khó hơn phân loại?

Trong phân loại có thể so dự đoán với nhãn thật. Trong clustering, thường không có nhãn chuẩn. Một chỉ số nội bộ cao không chứng minh cụm có ý nghĩa nghiệp vụ; nó chỉ đánh giá một đặc tính hình học của phân cụm theo metric đang dùng.

Nên kết hợp nhiều góc nhìn:

1. Chỉ số nội bộ.
2. Độ ổn định khi thay mẫu hoặc khởi tạo.
3. Khả năng diễn giải và phân biệt cụm.
4. Tính hữu ích đối với quyết định.
5. Khả năng áp dụng cho dữ liệu mới.

### 10.2. Silhouette score

Với một điểm i:

- a(i): khoảng cách trung bình từ i tới các điểm khác trong cùng cụm.
- b(i): khoảng cách trung bình nhỏ nhất từ i tới một cụm khác.

Silhouette:

**s(i) = [b(i) − a(i)] / max(a(i), b(i))**.

Giá trị thường nằm trong [-1,1]:

- Gần 1: điểm gần cụm của nó và xa cụm lân cận.
- Gần 0: điểm nằm gần ranh giới giữa các cụm.
- Âm: điểm có thể gần cụm khác hơn cụm được gán.

Silhouette trung bình giúp so sánh một số cấu hình, nhưng có xu hướng ưu tiên cụm compact và tách biệt. Nó không phù hợp như nhau với mọi hình dạng cụm hoặc metric. Khi dùng cosine/Jaccard, phải tính silhouette bằng đúng metric đó thay vì mặc định Euclidean.

### 10.3. Davies–Bouldin index

Davies–Bouldin đánh giá mức tương tự giữa mỗi cụm với cụm giống nó nhất dựa trên độ phân tán trong cụm và khoảng cách giữa các tâm/đại diện.

Giá trị thấp thường tốt hơn theo giả định của chỉ số. Chỉ số này thiên về cụm có tâm và độ phân tán xác định, nên cần thận trọng với cụm không lồi hoặc mật độ rất khác nhau.

### 10.4. Calinski–Harabasz index

Calinski–Harabasz so sánh mức phân tán giữa cụm với mức phân tán trong cụm. Giá trị cao thường biểu thị các cụm tách biệt và compact hơn theo cấu trúc Euclidean.

Chỉ số này thường được dùng với dữ liệu vector và các phân hoạch dạng centroid. Không nên áp dụng máy móc cho mọi metric hoặc mọi loại clustering.

### 10.5. Độ ổn định

Một phân cụm có thể thay đổi mạnh khi:

- Đổi random seed.
- Lấy mẫu lại dữ liệu.
- Thay đổi một phần nhỏ feature.
- Dịch thời gian quan sát.
- Thay đổi nhẹ tham số hoặc scale.

Có thể đánh giá stability bằng cách chạy lại với nhiều seed hoặc bootstrap/subsample, sau đó so sánh nhãn cụm trên các quan sát chung bằng Adjusted Rand Index (ARI) hoặc Normalized Mutual Information (NMI). Vì nhãn cụm có thể hoán đổi tên, không so trực tiếp số nhãn 0,1,2 mà không căn chỉnh; ARI/NMI xử lý vấn đề hoán vị này.

### 10.6. Khi có nhãn ngoài để đối chiếu

Đôi khi dữ liệu có nhãn phụ, ví dụ phân khúc do chuyên gia gán hoặc một outcome xuất hiện sau này. Có thể dùng:

- Adjusted Rand Index.
- Normalized Mutual Information.
- Homogeneity, completeness, V-measure.

Đây là đánh giá ngoài (external evaluation). Nhãn phụ không nên được đưa vào feature nếu mục tiêu là phân cụm không giám sát; nếu dùng nhãn để chọn metric/feature/parameters, cần ghi rõ quy trình và giữ dữ liệu xác nhận độc lập khi đánh giá quyết định cuối.

## 11. Đánh giá ý nghĩa nghiệp vụ của cụm

### 11.1. Hồ sơ cụm

Sau khi tạo cụm, hãy mô tả mỗi cụm bằng các thống kê dễ hiểu:

- Số lượng và tỷ lệ quan sát.
- Median/mean của feature numeric.
- Tỷ lệ category nổi bật.
- Đặc trưng khác biệt so với toàn bộ dữ liệu.
- Mức biến động trong cụm.
- Tỷ lệ missing hoặc outlier.

Không chỉ đặt tên cụm dựa trên một feature. Một cụm có thể có nhiều đặc điểm kết hợp.

### 11.2. Tính hành động được

Một cụm hữu ích khi người dùng có thể đưa ra hành động khác nhau cho từng nhóm. Ví dụ:

| Cụm giả định | Đặc điểm quan sát | Hành động có thể thử |
| --- | --- | --- |
| A | Mua thường xuyên, giá trị đơn cao | Chương trình duy trì khách hàng |
| B | Mua gần đây, số đơn còn ít | Hướng dẫn sử dụng hoặc ưu đãi lần tiếp theo |
| C | Lâu chưa mua, từng chi tiêu cao | Kiểm tra nguyên nhân giảm tương tác |
| D | Ít giao dịch và giá trị thấp | Chăm sóc chi phí thấp hoặc không nhắm ưu đãi tốn kém |

Đây là ví dụ minh họa, không phải nhãn tự động có thể gán trước khi xem dữ liệu. Cần xác minh cụm có khác biệt thực sự và hành động có hiệu quả bằng thử nghiệm phù hợp.

### 11.3. Không suy diễn nhân quả từ cụm

Nếu một cụm có tỷ lệ rời bỏ cao, không thể kết luận những đặc trưng tạo cụm là nguyên nhân rời bỏ. Clustering chỉ mô tả cấu trúc tương tự theo dữ liệu và metric đã chọn.

Muốn xác định tác động của một chính sách hoặc yếu tố, cần thiết kế nghiên cứu nhân quả hoặc thử nghiệm riêng. Không dùng nhãn cụm như lời giải thích nhân quả.

## 12. Python: phân cụm dữ liệu số với K-Means

Ví dụ dưới đây tạo dữ liệu số giả lập, chuẩn hóa feature rồi đánh giá một số giá trị K bằng inertia và silhouette. Mục tiêu là minh họa quy trình chọn K, không khẳng định silhouette quyết định số cụm đúng duy nhất.

~~~python
import numpy as np

from sklearn.datasets import make_blobs
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

X, _ = make_blobs(
    n_samples=800,
    centers=4,
    n_features=3,
    cluster_std=[1.0, 1.4, 0.8, 1.2],
    random_state=42,
)

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

results = []

for k in range(2, 9):
    model = KMeans(
        n_clusters=k,
        n_init=10,
        random_state=42,
    )

    labels = model.fit_predict(X_scaled)

    results.append({
        "k": k,
        "inertia": model.inertia_,
        "silhouette": silhouette_score(X_scaled, labels),
    })

for row in results:
    print(row)
~~~

### 12.1. Đọc kết quả

- StandardScaler đưa các feature về scale tương đương theo độ lệch chuẩn.
- K-Means tối thiểu hóa within-cluster sum of squares theo squared Euclidean.
- Inertia thường giảm khi K tăng; không chọn K chỉ vì inertia nhỏ nhất.
- Silhouette so sánh độ gần trong cụm và độ xa tới cụm khác; điểm cao hơn thường tốt hơn theo tiêu chí compact/tách biệt.
- Cần xem thêm kích thước cụm, độ ổn định, hồ sơ cụm và mục đích nghiệp vụ.

Trong ví dụ, dữ liệu được tạo từ bốn blob nhưng người học không nên lấy thông tin tạo dữ liệu làm “nhãn thật” trong dự án thực tế. Khi không có nhãn, đánh giá phải dựa trên bằng chứng nội bộ, ổn định và hữu ích.

## 13. Python: dùng cosine cho embedding

Với embedding hoặc vector văn bản, hướng vector có thể quan trọng hơn độ lớn. Ví dụ:

~~~python
import numpy as np

from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize
from sklearn.cluster import DBSCAN

embeddings = np.array([
    [0.9, 0.1, 0.0],
    [0.8, 0.2, 0.1],
    [0.0, 0.9, 0.1],
    [0.1, 0.8, 0.2],
])

# Chuẩn hóa L2 giúp mỗi vector có norm bằng 1.
embeddings_norm = normalize(embeddings, norm="l2")

similarities = cosine_similarity(embeddings_norm)
print("Cosine similarity matrix:")
print(np.round(similarities, 3))

# DBSCAN dùng cosine distance; eps phải được chọn theo thang cosine distance.
dbscan = DBSCAN(
    eps=0.25,
    min_samples=2,
    metric="cosine",
)

labels = dbscan.fit_predict(embeddings_norm)
print("Cluster labels:", labels)
~~~

Cosine similarity matrix giúp xem cặp vector nào gần về hướng. DBSCAN nhận cosine distance theo metric đã chọn; eps=0,25 chỉ là giá trị minh họa, phải được kiểm tra theo phân phối khoảng cách và cấu trúc dữ liệu thực.

Nếu vector có norm bằng 0, cosine không có hướng xác định. Cần xử lý zero vectors trước khi tính similarity hoặc loại/đánh dấu chúng theo quy tắc phù hợp.

## 14. Python: Jaccard và Hamming cho dữ liệu nhị phân/category

Với vector nhị phân, Jaccard có thể phù hợp khi chỉ sự xuất hiện (giá trị 1) mang thông tin. Hamming có thể phù hợp khi mọi thuộc tính có/không đều quan trọng tương đương.

~~~python
import numpy as np

from sklearn.metrics import pairwise_distances

# Mỗi hàng là một khách hàng; mỗi cột là một hành động có/không.
X_binary = np.array([
    [1, 1, 0, 0],
    [1, 1, 1, 0],
    [0, 0, 1, 1],
    [0, 1, 1, 1],
])

jaccard_dist = pairwise_distances(
    X_binary,
    metric="jaccard",
)

hamming_dist = pairwise_distances(
    X_binary,
    metric="hamming",
)

print("Jaccard distance:")
print(np.round(jaccard_dist, 3))

print("Hamming distance:")
print(np.round(hamming_dist, 3))
~~~

Jaccard bỏ qua vị trí cả hai cùng bằng 0 trong giao/hợp. Hamming tính tỷ lệ vị trí khác nhau trên toàn bộ chiều. Vì thế hai metric có thể cho kết quả gần/xa khác nhau trên cùng dữ liệu.

Với category nominal, có thể dùng Hamming trên các cột category đã mã hóa nhất quán; không dùng Euclidean trên mã số tùy tiện.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Bắt đầu bằng thuật toán mà chưa rõ mục tiêu | Cụm tạo ra khó dùng hoặc không trả lời câu hỏi | Xác định quyết định nghiệp vụ và đơn vị quan sát |
| Xem mỗi hàng là một khách hàng dù dữ liệu là giao dịch | Cụm phản ánh giao dịch thay vì khách hàng | Tổng hợp đúng đơn vị và thời điểm |
| Dùng dữ liệu tương lai để tạo feature | Cụm không phản ánh thông tin sẵn có tại thời điểm dùng | Chốt cutoff và tạo feature as-of |
| Dùng Euclidean trên feature khác scale | Một vài cột chi phối toàn bộ khoảng cách | Scale hoặc weighting có chủ đích |
| Dùng mã category như số liên tục | Tạo thứ tự/khoảng cách giả | Dùng mismatch, Hamming, Gower hoặc encoding phù hợp |
| Dùng cosine khi độ lớn là tín hiệu chính | Bỏ mất khác biệt về quy mô | Xem xét chuẩn hóa và kết hợp độ lớn |
| Dùng Jaccard cho dữ liệu mà số lần xuất hiện quan trọng | Mất thông tin tần suất | Cân nhắc count-based hoặc cosine |
| Dùng K-Means cho cụm phi cầu hoặc category thô | Cụm khó phù hợp hình học của thuật toán | Chọn thuật toán/metric phù hợp |
| Chọn K chỉ bằng inertia | Inertia giảm theo K và có thể chọn quá nhiều cụm | Kết hợp silhouette, stability và mục tiêu |
| Coi silhouette cao là cụm có ý nghĩa nghiệp vụ | Cụm có thể đẹp về hình học nhưng không hành động được | Phân tích hồ sơ và xác nhận nghiệp vụ |
| Xóa mọi outlier trước phân cụm | Mất nhóm hiếm hoặc bất thường cần phát hiện | Xác minh ý nghĩa outlier trước xử lý |
| Không kiểm tra missing | Khoảng cách sai hoặc thuật toán lỗi | Đặt chính sách missing nhất quán |
| Thêm quá nhiều feature nhiễu | Khoảng cách mất khả năng phân biệt | Feature selection và domain reasoning |
| Đổi scaler ở mỗi batch inference | Ý nghĩa cụm thay đổi theo batch | Lưu và tái sử dụng transformer tham chiếu |
| Gọi cụm là nguyên nhân của outcome | Suy diễn nhân quả sai | Xem cụm là mô tả; dùng thiết kế nhân quả riêng |

## 16. Quy trình xác định mục tiêu và độ tương tự

1. **Xác định quyết định:** kết quả phân cụm sẽ giúp ai làm gì?
2. **Chọn đơn vị quan sát:** khách hàng, giao dịch, sản phẩm, văn bản hay thiết bị.
3. **Chốt thời điểm và phạm vi:** cửa sổ dữ liệu, cutoff và tần suất cập nhật.
4. **Xây dựng feature theo mục tiêu:** loại ID, feature leakage và biến không liên quan.
5. **Phân loại kiểu dữ liệu:** numeric, nominal, ordinal, binary, text/vector hoặc mixed.
6. **Định nghĩa “giống nhau”:** giá trị tuyệt đối, hướng vector, tập thuộc tính, mismatch hay hỗn hợp.
7. **Chọn metric:** Euclidean, Manhattan, cosine, Jaccard, Hamming, Gower hoặc metric phù hợp khác.
8. **Scale và weighting:** chọn transformer, trọng số và xử lý outlier có căn cứ.
9. **Chọn thuật toán tương thích:** K-Means, hierarchical, DBSCAN, K-Medoids hoặc phương pháp khác.
10. **Đánh giá nội bộ:** silhouette/DB/CH khi phù hợp và dùng đúng metric.
11. **Đánh giá stability:** seed, subsample, thời gian và thay đổi nhỏ trong feature.
12. **Diễn giải cụm:** kích thước, profile, sự khác biệt và các mẫu đại diện.
13. **Kiểm tra tính hành động:** cụm có hỗ trợ quyết định tốt hơn cách chia hiện tại không?
14. **Lưu pipeline:** schema, scaler, metric, thuật toán, tham số và quy tắc gán cụm mới.
15. **Theo dõi drift:** kiểm tra phân phối feature, kích thước cụm và tỷ lệ điểm không được gán.

## 17. Bài tập tự luyện

### Bài 1 — Xác định mục tiêu

Một cửa hàng muốn chia khách hàng thành nhóm để gửi chương trình chăm sóc khác nhau.

1. Đơn vị quan sát nên là gì?
2. Nêu ba nhóm feature có thể dùng.
3. Đề xuất một câu mô tả mục tiêu có thời điểm và cửa sổ dữ liệu rõ.
4. Vì sao không nên bắt đầu bằng yêu cầu “hãy tạo 5 cụm”?

### Bài 2 — Chọn metric

Chọn độ đo phù hợp nhất trong các lựa chọn Euclidean, cosine, Jaccard và Hamming, giải thích:

1. Hai tài liệu được biểu diễn bằng TF-IDF và nội dung quan trọng hơn độ dài.
2. Hai người dùng được biểu diễn bằng tập hành động đã thực hiện, trong đó hành động vắng mặt không mang nhiều thông tin.
3. Hai chuỗi category có cùng số thuộc tính và mọi vị trí khác nhau đều quan trọng.
4. Hai điểm numeric đã chuẩn hóa, khoảng cách hình học có ý nghĩa.

### Bài 3 — Tính khoảng cách

Cho A=(1,2), B=(4,6).

1. Tính Euclidean distance.
2. Tính Manhattan distance.
3. Nếu chỉ có hai vector hướng x=(1,0), y=(10,0), cosine similarity là bao nhiêu?
4. Cosine có phản ánh được khác biệt độ lớn giữa x và y không?

### Bài 4 — Jaccard

Cho hai tập hành động:

- A={xem sản phẩm, thêm giỏ, thanh toán}.
- B={xem sản phẩm, thêm giỏ}.

1. Tính Jaccard similarity.
2. Tính Jaccard distance.
3. Nếu thêm nhiều thuộc tính 0 chung vào vector nhị phân, Jaccard thay đổi không?

### Bài 5 — Scale và feature weighting

Một dataset có hai feature: doanh thu từ 0 đến 100 triệu và tỷ lệ hoàn hàng từ 0 đến 1.

1. Điều gì có thể xảy ra nếu dùng Euclidean trực tiếp?
2. Nêu một cách scale.
3. Nếu nghiệp vụ cho rằng tỷ lệ hoàn hàng quan trọng gấp đôi doanh thu trong việc định nghĩa giống nhau, có thể điều chỉnh thế nào?
4. Vì sao weighting cần được ghi lại và kiểm tra độ ổn định?

### Bài 6 — Chọn thuật toán

Ghép tình huống với thuật toán có thể thử và giải thích giới hạn:

1. Dữ liệu numeric, cụm compact, cần gán khách mới vào tâm cụm.
2. Dữ liệu có cụm hình dạng bất kỳ và có điểm noise.
3. Muốn xem quan hệ phân cấp giữa các đối tượng.
4. Dữ liệu hỗn hợp có numeric và nominal, đã có Gower distance.

### Bài 7 — Đánh giá phân cụm

Một cấu hình có silhouette trung bình 0,62 nhưng một cụm chỉ có 3 mẫu trên tổng 10.000 mẫu; cụm còn lại chứa gần như toàn bộ dữ liệu.

1. Vì sao silhouette cao chưa đủ để kết luận cấu hình tốt?
2. Cần xem thêm những thống kê nào?
3. Nêu hai cách kiểm tra stability.
4. Khi nào cụm nhỏ vẫn có thể có giá trị?

---

## 18. Đáp án tự đối chiếu

**Bài 1.**

1. Đơn vị là **một khách hàng tại một thời điểm chốt**, không phải từng giao dịch.
2. Có thể dùng Recency (ngày từ lần mua gần nhất), Frequency (số đơn/số ngày hoạt động), Monetary (tổng chi tiêu/giá trị đơn); có thể bổ sung danh mục quan tâm hoặc kênh.
3. Ví dụ: “Phân nhóm mỗi khách hàng dựa trên hành vi mua trong 90 ngày trước ngày chốt tháng để thiết kế chương trình chăm sóc tháng tiếp theo.”
4. Số cụm là lựa chọn mô hình cần đánh giá. Nếu đặt trước mà không có lý do, kết quả có thể không phản ánh cấu trúc hoặc nhu cầu triển khai.

**Bài 2.**

1. **Cosine**, vì hướng vector TF-IDF quan trọng hơn độ dài tài liệu.
2. **Jaccard**, vì sự xuất hiện của hành động quan trọng hơn các vị trí cùng vắng mặt.
3. **Hamming**, vì đo số/tỷ lệ vị trí khác nhau giữa hai chuỗi category cùng chiều.
4. **Euclidean**, nếu scale đã phù hợp và khoảng cách hình học có ý nghĩa.

**Bài 3.**

1. Euclidean = √[(4−1)²+(6−2)²] = √(9+16) = **5**.
2. Manhattan = |4−1|+|6−2| = **7**.
3. Hai vector cùng hướng nên cosine similarity = **1**.
4. Không. Cosine đo góc/hướng; hai vector cùng hướng có similarity 1 dù độ lớn khác nhau.

**Bài 4.**

- Giao A∩B có 2 phần tử.
- Hợp A∪B có 3 phần tử.
- Jaccard similarity = **2/3 ≈ 0,667**.
- Jaccard distance = **1 − 2/3 = 1/3 ≈ 0,333**.
- Thêm nhiều vị trí cùng bằng 0 không làm giao/hợp của tập các vị trí bằng 1 thay đổi, nên Jaccard không đổi.

**Bài 5.**

1. Doanh thu có thang đo lớn có thể chi phối Euclidean distance; tỷ lệ hoàn hàng gần như không ảnh hưởng.
2. Dùng StandardScaler, MinMaxScaler hoặc RobustScaler phù hợp với phân phối và outlier; fit transformer trên dữ liệu tham chiếu.
3. Có thể scale hai feature rồi dùng trọng số w_tỷ_lệ = 2 và w_doanh_thu = 1 trong công thức distance, sau khi kiểm tra cách diễn giải.
4. Weighting thay đổi hình học và kết quả cụm. Cần lưu tham số để tái lập và kiểm tra xem kết quả có quá nhạy với lựa chọn trọng số không.

**Bài 6.**

1. **K-Means** là ứng viên khi numeric đã scale, cụm compact; có thể gán khách mới vào centroid. Giới hạn: cần K, nhạy outlier và không phù hợp cụm hình dạng bất kỳ.
2. **DBSCAN** có thể thử vì tìm vùng mật độ và đánh dấu noise. Giới hạn: nhạy eps/min_samples và khó với mật độ cụm rất khác nhau.
3. **Agglomerative hierarchical clustering** tạo cấu trúc phân cấp/dendrogram. Cần chọn linkage/metric và chú ý chi phí ma trận khoảng cách.
4. **K-Medoids hoặc hierarchical clustering** có thể thử với ma trận Gower nếu implementation hỗ trợ precomputed distance. Không nên dùng K-Means trực tiếp trên category thô.

**Bài 7.**

1. Silhouette là chỉ số nội bộ, không đảm bảo cụm có kích thước hợp lý hoặc hữu ích. Một cụm chỉ có 3 mẫu có thể là outlier hoặc phân khúc rất nhỏ.
2. Xem số lượng/tỷ lệ từng cụm, silhouette theo từng điểm/cụm, khoảng cách, profile đặc trưng, số noise và tính hành động.
3. Chạy nhiều seed; hoặc subsample/bootstrap rồi so nhãn trên các quan sát chung bằng ARI/NMI. Với dữ liệu thời gian, kiểm tra tính ổn định qua các giai đoạn.
4. Cụm nhỏ có thể có giá trị nếu đại diện nhóm rủi ro cao, lỗi hiếm hoặc phân khúc có giá trị nghiệp vụ; cần xác minh mẫu và chi phí sai lầm.

## 19. Ghi nhớ

- Phân cụm bắt đầu từ **mục tiêu và đơn vị quan sát**, không phải từ việc chọn K hoặc thuật toán.
- “Giống nhau” phải được định nghĩa theo quyết định nghiệp vụ và loại dữ liệu.
- Euclidean/Manhattan phù hợp với dữ liệu số khi scale và hình học có ý nghĩa; cosine nhấn mạnh hướng vector; Jaccard tập trung vào thuộc tính hiện diện; Hamming đếm vị trí khác nhau.
- Gower có thể kết hợp numeric, nominal, ordinal và binary, nhưng cần quy tắc missing và weighting rõ ràng.
- Scale và feature weighting làm thay đổi hình học và kết quả phân cụm; cần lưu pipeline và kiểm tra độ nhạy.
- Chọn thuật toán tương thích với metric: K-Means dùng squared Euclidean tới centroid; DBSCAN dựa trên mật độ; hierarchical phụ thuộc linkage; K-Medoids có thể dùng đại diện là quan sát thực.
- Silhouette, Davies–Bouldin và Calinski–Harabasz chỉ phản ánh một số đặc tính nội bộ, không tự chứng minh giá trị nghiệp vụ.
- Đánh giá cả stability, profile, kích thước cụm, khả năng hành động và dữ liệu mới.
- Clustering mô tả sự tương tự theo biểu diễn đã chọn, không tự chứng minh nguyên nhân của hành vi.

Một kết quả phân cụm có ý nghĩa khi nó trả lời được câu hỏi thực tế, dựa trên một cách đo tương tự phù hợp, ổn định đủ để sử dụng và tạo ra những nhóm có thể hiểu cũng như hành động được.
