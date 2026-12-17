# Active learning với uncertainty sampling và diversity sampling

## 1. Vì sao cần active learning?

Một nhóm xây dựng mô hình phân loại ảnh sản phẩm có hàng trăm nghìn ảnh nhưng chỉ đủ ngân sách để thuê chuyên gia gán nhãn một phần nhỏ. Nếu chọn ngẫu nhiên ảnh để gán nhãn, nhiều ảnh có thể rất giống nhau hoặc thuộc những trường hợp mô hình đã nhận diện tốt. Nhóm muốn ưu tiên những ảnh vừa giúp mô hình học thêm điều mới, vừa đại diện cho các vùng dữ liệu chưa được bao phủ.

**Active learning (học chủ động)** là cách xây dựng tập huấn luyện trong đó thuật toán lựa chọn những mẫu chưa có nhãn để yêu cầu oracle hoặc người gán nhãn cung cấp nhãn. Sau khi nhận nhãn, mô hình được huấn luyện lại và tiếp tục chọn mẫu ở vòng tiếp theo.

Thay vì coi mọi mẫu chưa nhãn có giá trị như nhau, active learning tìm cách sử dụng ngân sách gán nhãn hiệu quả hơn. Hai chiến lược quan trọng:

- **Uncertainty sampling:** chọn những mẫu mà mô hình hiện tại chưa chắc chắn về nhãn.
- **Diversity sampling:** chọn những mẫu khác biệt hoặc bổ sung cho các mẫu đã được gán nhãn, để tập được chọn bao phủ nhiều vùng dữ liệu hơn.

Hai chiến lược giải quyết hai vấn đề khác nhau. Một mẫu có thể rất khó phân loại nhưng gần như trùng với nhiều mẫu đã chọn; một mẫu khác có thể không quá khó nhưng đại diện cho một vùng dữ liệu mới. Kết hợp hai tín hiệu thường hữu ích trong chọn batch.

Active learning có quan hệ gần với học bán giám sát vì cả hai đều khai thác dữ liệu chưa nhãn, nhưng chúng không đồng nghĩa. Active learning tập trung vào **chọn mẫu để gán nhãn**; semi-supervised learning tập trung vào **học từ cả dữ liệu có nhãn và chưa nhãn** theo một thuật toán cụ thể. Một hệ thống có thể kết hợp cả hai.

Trong module **AI_MACHINE_LEARNING**, người học chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào cách chọn dữ liệu cần gán nhãn, xây dựng vòng lặp active learning và đánh giá lợi ích theo ngân sách nhãn.

Sau bài học, người học có thể:

1. Mô tả vòng lặp pool-based active learning và vai trò của oracle.
2. Tính least confidence, margin sampling và entropy sampling.
3. Giải thích vì sao uncertainty sampling có thể chọn nhiều mẫu trùng lặp hoặc nhiễu.
4. Dùng clustering, representative sampling và k-center greedy để tăng diversity.
5. Kết hợp uncertainty với diversity trong batch acquisition.
6. Xử lý ngân sách, chi phí và chất lượng annotation.
7. Thiết kế seed set, validation và test để tránh leakage.
8. So sánh active learning với random sampling bằng learning curve theo số nhãn.
9. Triển khai một vòng lặp minh họa bằng scikit-learn và phân tích giới hạn.

## 2. Bài toán và vòng lặp active learning

### 2.1. Các thành phần

Một thiết lập pool-based active learning thường có:

- **Labeled set L:** các mẫu đã có nhãn, dùng để huấn luyện.
- **Unlabeled pool U:** các mẫu chưa có nhãn, có thể được chọn để hỏi nhãn.
- **Oracle:** nguồn cung cấp nhãn, ví dụ chuyên gia, người gán nhãn hoặc quy trình kiểm định.
- **Model f:** mô hình được huấn luyện trên L.
- **Acquisition function:** hàm chấm điểm và chọn mẫu từ U.
- **Label budget B:** số mẫu hoặc tổng chi phí annotation được phép sử dụng.

Mục tiêu không đơn thuần là tối đa hóa điểm trên các mẫu đã hỏi. Mục tiêu là đạt chất lượng dự đoán tốt trên dữ liệu mới với ngân sách nhãn thấp hơn hoặc trong giới hạn ngân sách.

### 2.2. Vòng lặp cơ bản

1. Khởi tạo một seed set nhỏ L có nhãn.
2. Giữ lại một validation set và test set độc lập.
3. Huấn luyện mô hình trên L.
4. Tính acquisition score cho các mẫu trong U.
5. Chọn một mẫu hoặc một batch theo chiến lược acquisition.
6. Gửi các mẫu đã chọn cho oracle để nhận nhãn.
7. Chuyển các mẫu và nhãn mới từ U sang L.
8. Huấn luyện lại hoặc cập nhật mô hình.
9. Lặp lại đến khi hết ngân sách, pool hoặc đạt tiêu chí dừng.

Sơ đồ:

~~~text
Seed labeled set L
        |
        v
   Train model
        |
        v
Score unlabeled pool U
        |
        v
Select query batch
        |
        v
Oracle provides labels
        |
        v
Move queried samples U -> L
        |
        +------> Train model again
        |
        v
Evaluate on fixed validation/test
~~~

### 2.3. Pool-based, stream-based và membership query

Có ba thiết lập thường gặp:

- **Pool-based:** có một tập U hữu hạn; thuật toán chọn mẫu từ pool. Đây là thiết lập chính của bài học.
- **Stream-based:** dữ liệu đến lần lượt; hệ thống quyết định có hỏi nhãn mẫu hiện tại hay bỏ qua.
- **Membership query synthesis:** thuật toán có thể tạo một điểm dữ liệu mới để hỏi nhãn. Cách này ít phù hợp khi chỉ những mẫu thực tế mới có ý nghĩa, ví dụ ảnh sản phẩm hoặc giao dịch.

Pool-based dễ mô phỏng và thường phù hợp với quy trình gán nhãn theo batch.

### 2.4. Batch-mode active learning

Nếu oracle xử lý một lô 100 mẫu mỗi ngày, chọn tuần tự một mẫu rồi chờ retrain sau mỗi lần là không thực tế. Batch-mode active learning chọn nhiều mẫu cùng lúc.

Đây là lý do diversity quan trọng: nếu chỉ lấy 100 mẫu uncertainty cao nhất, chúng có thể gần như giống nhau. Khi chọn theo batch, cần xét quan hệ giữa các mẫu được chọn trong cùng batch.

## 3. Khởi tạo seed set và ngân sách nhãn

### 3.1. Seed set

Mô hình cần một lượng nhãn ban đầu để tạo ra dự đoán và uncertainty score. Seed set quá nhỏ hoặc thiếu lớp có thể khiến mô hình ban đầu không học được ranh giới có ích.

Có thể chọn seed bằng:
- Random sampling làm baseline.
- Lấy mẫu theo nhóm nguồn hoặc thời gian để bảo đảm dữ liệu đại diện.
- Chọn mẫu đa dạng theo embedding trước khi có mô hình.
- Lấy mẫu theo quy tắc nghiệp vụ có sẵn, nếu quy tắc không dùng nhãn test.

Nếu biết nhãn thật của toàn pool trong một benchmark, có thể tạo seed stratified để mô phỏng, nhưng đây là lợi thế chỉ có trong thực nghiệm. Trong triển khai thật, nhãn chưa biết nên không thể stratify chính xác theo lớp.

### 3.2. Ngân sách theo số mẫu và theo chi phí

Không phải mẫu nào cũng có chi phí gán nhãn giống nhau. Ví dụ:
- Ảnh dễ phân loại cần vài giây.
- Ảnh y tế cần bác sĩ chuyên khoa.
- Tài liệu dài cần nhiều thời gian đọc.
- Mẫu cần nhiều chuyên gia đồng thuận có chi phí cao.

Nếu chi phí mẫu i là cᵢ và ngân sách tổng là C, bài toán chọn batch có thể được viết:

**maximize tổng giá trị acquisition của các mẫu được chọn**

với ràng buộc:

**Σᵢ được chọn cᵢ ≤ C**.

Trong thực tế, có thể xếp hạng theo acquisition value trên mỗi đơn vị chi phí, hoặc giải bài toán knapsack khi batch nhỏ. Chọn mẫu uncertainty cao nhưng quá đắt có thể không tối ưu ngân sách.

### 3.3. Điều kiện dừng

Có thể dừng khi:
- Hết ngân sách nhãn.
- Đạt chất lượng validation mục tiêu.
- Learning curve bắt đầu bão hòa.
- Pool còn lại không có mẫu đủ giá trị.
- Chi phí biên cho mỗi cải thiện vượt ngưỡng.
- Chất lượng annotation hoặc năng lực oracle trở thành nút thắt.

Không nên dừng chỉ vì uncertainty score trung bình thấp; mô hình có thể tự tin sai khi gặp phân phối mới.

## 4. Uncertainty sampling

### 4.1. Trực giác

Mô hình phân loại thường trả xác suất hoặc score cho từng lớp. Nếu mô hình rất tự tin, ví dụ P(class A)=0,98, mẫu có thể ít mang lại thông tin về ranh giới hiện tại. Nếu mô hình phân vân giữa hai lớp, ví dụ 0,51 và 0,49, nhãn thật có thể giúp điều chỉnh ranh giới.

Uncertainty sampling ưu tiên mẫu có độ bất định cao nhất theo một thước đo cụ thể.

### 4.2. Least confidence

Với xác suất lớp p(c|x), least confidence:

**LC(x) = 1 − max_c p(c|x)**.

Chọn mẫu có LC lớn nhất, tương đương chọn mẫu có xác suất lớp cao nhất nhỏ nhất.

Ví dụ:

| Mẫu | Xác suất lớp | max probability | LC |
| --- | --- | ---: | ---: |
| A | [0,90; 0,10] | 0,90 | 0,10 |
| B | [0,55; 0,45] | 0,55 | 0,45 |
| C | [0,70; 0,20; 0,10] | 0,70 | 0,30 |

Theo LC, B có uncertainty cao nhất.

### 4.3. Margin sampling

Sắp xác suất hai lớp cao nhất:

**p₁(x) ≥ p₂(x)**.

Margin:

**Margin(x) = p₁(x) − p₂(x)**.

Chọn margin nhỏ nhất. Hai lớp đứng đầu càng gần nhau, mô hình càng khó phân biệt.

Có thể định nghĩa uncertainty score:

**U_margin(x) = 1 − (p₁(x) − p₂(x))**.

Cả hai cách chọn đều tương đương về thứ tự nếu dùng cùng xác suất.

Margin sampling thường tập trung vào ranh giới giữa hai lớp cạnh tranh. Với bài toán nhiều lớp, nó chỉ xem hai xác suất lớn nhất, bỏ qua phần phân phối còn lại.

### 4.4. Entropy sampling

Entropy đo độ phân tán của toàn bộ phân phối xác suất:

**H(x) = −Σ꜀ p(c|x) log p(c|x)**.

Chọn mẫu có entropy cao nhất.

- Entropy thấp: một lớp chiếm xác suất áp đảo.
- Entropy cao: xác suất trải đều hơn giữa nhiều lớp.
- Với C lớp, entropy tối đa là log(C), khi mọi lớp có xác suất bằng nhau.

Entropy dùng toàn bộ phân phối nên hữu ích khi có nhiều lớp cạnh tranh, nhưng vẫn phụ thuộc độ hiệu chuẩn xác suất.

### 4.5. So sánh ba cách

| Phương pháp | Score | Chọn mẫu |
| --- | --- | --- |
| Least confidence | 1 − xác suất lớp lớn nhất | Score lớn nhất |
| Margin | Chênh lệch hai xác suất lớn nhất | Margin nhỏ nhất |
| Entropy | −Σ p log p | Entropy lớn nhất |

Các cách có thể tạo thứ tự khác nhau. Least confidence chỉ xem xác suất lớn nhất; margin tập trung hai lớp đứng đầu; entropy xem toàn bộ phân phối.

### 4.6. Ví dụ entropy

Với hai lớp:
- Mẫu A: [0,95; 0,05].
- Mẫu B: [0,50; 0,50].

Entropy A thấp, entropy B cao nhất trong trường hợp nhị phân. B được ưu tiên hỏi nhãn.

Với ba lớp:
- Mẫu C: [0,60; 0,20; 0,20].
- Mẫu D: [0,34; 0,33; 0,33].

D có entropy cao hơn vì phân phối gần đều.

### 4.7. Decision boundary sampling

Với classifier có decision function, có thể chọn mẫu gần biên quyết định. Trong bài toán nhị phân, score gần 0 thường là vùng mô hình khó phân loại.

Ví dụ với linear SVM, khoảng cách hình học đến siêu phẳng tỷ lệ với:

**|wᵀx + b| / ||w||**.

Nếu chỉ dùng absolute decision score, cần biết estimator có chuẩn hóa margin hay không. Với nhiều lớp, cách tính margin phụ thuộc chiến lược phân loại của mô hình.

### 4.8. Xác suất chưa chắc đã được hiệu chuẩn

Entropy và least confidence dựa trên xác suất. Một mô hình overconfident có thể gán xác suất 0,99 cho dự đoán sai và không chọn mẫu đó.

Có thể:
- Hiệu chuẩn xác suất bằng Platt scaling hoặc isotonic regression trên validation phù hợp.
- Dùng margin/decision score khi xác suất không đáng tin, nhưng vẫn cần scale/so sánh đúng.
- Theo dõi calibration error.
- Kết hợp uncertainty với diversity và review các mẫu ngoài phân phối.

Không nhầm uncertainty với lỗi. Một mẫu khó có thể vẫn được dự đoán đúng; một mẫu mô hình tự tin có thể bị dự đoán sai.

## 5. Những hạn chế của uncertainty sampling

### 5.1. Chọn lặp lại các mẫu gần nhau

Một vùng ranh giới có thể chứa hàng nghìn mẫu gần như giống nhau. Nếu lấy top 100 entropy, batch có thể chứa nhiều bản ghi gần trùng lặp. Oracle tốn công gán nhãn nhưng mô hình chỉ học thêm ít thông tin mới.

### 5.2. Nhạy với outlier và dữ liệu lỗi

Mẫu nằm rất xa phân phối train có thể khiến mô hình không chắc chắn. Nhưng đó có thể là:
- Ảnh hỏng.
- Dữ liệu sai schema.
- Văn bản rác.
- Mẫu ngoài phạm vi ứng dụng.

Nếu chọn toàn bộ outlier, ngân sách bị tiêu tốn vào dữ liệu không hữu ích hoặc không thể gán nhãn đáng tin cậy.

### 5.3. Bỏ sót vùng mô hình quá tự tin nhưng sai

Nếu mô hình chưa từng thấy một kiểu dữ liệu mới nhưng vẫn đưa xác suất cao, uncertainty sampling có thể bỏ qua. Đây là lý do cần diversity, out-of-distribution checks, random exploration và giám sát theo nguồn dữ liệu.

### 5.4. Thiên lệch về lớp phổ biến

Nếu mô hình chủ yếu học lớp đa số, các mẫu uncertainty có thể tập trung quanh ranh giới của lớp phổ biến. Lớp hiếm ở vùng khác có thể không được hỏi đủ.

Có thể theo dõi số lượng mẫu được chọn theo nhóm, kết hợp diversity hoặc class-aware constraints, và giữ một phần ngân sách cho random sampling.

## 6. Diversity sampling

### 6.1. Mục tiêu

Diversity sampling chọn một tập mẫu trải rộng trong không gian biểu diễn, hạn chế việc chọn nhiều mẫu tương tự nhau.

Mỗi mẫu x được ánh xạ thành embedding z(x). Khoảng cách giữa các embedding đại diện cho khác biệt theo cách biểu diễn đó.

Diversity không đồng nghĩa với uncertainty:
- Uncertainty hỏi “mô hình chưa chắc ở đâu?”
- Diversity hỏi “tập đã chọn có bao phủ nhiều kiểu dữ liệu không?”

Một mẫu rất tự tin vẫn có thể có giá trị nếu nó đại diện cho một vùng dữ liệu chưa có trong labeled set.

### 6.2. Clustering-based sampling

Một cách đơn giản:
1. Tạo embedding cho pool chưa nhãn.
2. Chạy K-Means hoặc một thuật toán clustering.
3. Chọn một hoặc vài đại diện từ mỗi cluster.
4. Ưu tiên centroid-nearest samples hoặc mẫu uncertainty cao trong từng cluster.

Nếu chọn mẫu gần centroid, ta có representative sampling. Nó ưu tiên mẫu trung tâm, ít bị outlier chi phối.

Nếu chỉ lấy một mẫu mỗi cluster, số lượng cluster cần phù hợp với batch size. Cluster quá lớn có thể chứa nhiều cấu trúc khác nhau; cluster quá nhỏ có thể đại diện cho nhiễu.

### 6.3. K-center greedy

K-center chọn tập điểm sao cho khoảng cách từ mọi điểm trong pool đến điểm được chọn gần nhất được giảm tối đa.

Với tập đã gán nhãn L và batch mới Q, mục tiêu trực giác:

**minimize maxₓ∈U min_z∈(L∪Q) d(x,z)**.

Thuật toán greedy:
1. Khởi tạo khoảng cách của mỗi điểm pool đến điểm gần nhất trong L.
2. Chọn điểm có khoảng cách nhỏ nhất đến L lớn nhất.
3. Thêm điểm đó vào Q.
4. Cập nhật khoảng cách mỗi điểm pool đến tập L∪Q.
5. Lặp đến khi đủ batch.

Đây là farthest-first traversal. Nó có trực giác bao phủ không gian và có bảo đảm xấp xỉ cho bài toán metric k-center trong thiết lập chuẩn, nhưng chất lượng phụ thuộc embedding và distance metric.

### 6.4. Core-set selection

Core-set selection chọn một tập con đại diện sao cho mô hình huấn luyện trên tập con gần với mô hình được huấn luyện trên toàn dữ liệu theo một tiêu chí nhất định.

Trong active learning, k-center thường được dùng như một xấp xỉ thực dụng cho core-set selection trong không gian embedding. Nó giúp bao phủ dữ liệu nhưng không trực tiếp bảo đảm chọn đúng lớp hiếm hoặc điểm có nhãn nhiều thông tin.

### 6.5. Density-weighted diversity

Nếu chỉ chọn điểm xa nhất, thuật toán có thể chọn outlier. Có thể kết hợp khoảng cách với mật độ hoặc tính đại diện:

**Score(x) = DistanceToLabeled(x) × Density(x)**.

Density có thể được ước lượng bằng số láng giềng gần, kernel density hoặc khoảng cách tới k-nearest neighbors. Điểm xa nhưng cực kỳ thưa có thể bị giảm ưu tiên.

Cách này cần tuning và kiểm tra: mật độ cao có thể ưu tiên quá mức các vùng đông dữ liệu, trong khi vùng hiếm nhưng quan trọng bị bỏ qua.

### 6.6. Chọn đại diện theo cluster

Một biến thể thực dụng:
- Phân cụm pool.
- Trong mỗi cluster, chọn mẫu gần centroid nhất.
- Nếu có uncertainty, chọn mẫu uncertainty cao nhất trong một nhóm ứng viên gần centroid.
- Phân bổ số mẫu theo kích thước cluster hoặc mức độ quan trọng.

Có thể dùng quota tối thiểu cho nhóm quan trọng, nhưng cần tránh để cluster nhỏ do nhiễu nhận ngân sách quá lớn.

## 7. Kết hợp uncertainty và diversity

### 7.1. Vì sao cần kết hợp?

Uncertainty giúp chọn mẫu liên quan đến ranh giới hiện tại; diversity giúp tránh chọn một batch gần như trùng lặp. Kết hợp hai tín hiệu giúp batch vừa có khả năng cải thiện ranh giới, vừa mở rộng độ bao phủ.

### 7.2. Two-stage acquisition

Một quy trình phổ biến:
1. Tính uncertainty cho toàn bộ U.
2. Lấy M ứng viên uncertainty cao nhất, với M lớn hơn batch size B.
3. Chạy diversity selection trên M ứng viên.
4. Gửi B mẫu cuối cho oracle.

Ví dụ:
- Pool có 100.000 mẫu.
- Batch cần 50 mẫu.
- Chọn top 500 theo entropy.
- Dùng k-center greedy chọn 50 mẫu đa dạng từ 500 mẫu đó.

M và B cần được tuning theo quy mô, chi phí và chất lượng embedding.

### 7.3. Weighted score

Có thể chuẩn hóa hai score rồi kết hợp:

**A(x) = λ U_norm(x) + (1−λ) D_norm(x)**.

Trong đó:
- U_norm là uncertainty đã chuẩn hóa.
- D_norm là diversity/representativeness score.
- λ điều chỉnh ưu tiên.

Tuy nhiên, diversity thường phụ thuộc vào tập Q đã chọn nên không phải lúc nào cũng là một score cố định cho từng mẫu. Two-stage selection hoặc greedy batch acquisition thường diễn tả đúng hơn.

### 7.4. Greedy batch acquisition

Ở mỗi bước chọn:
1. Tính uncertainty của ứng viên.
2. Tính khoảng cách đến labeled set và các mẫu đã chọn trong batch.
3. Kết hợp hai thành phần.
4. Chọn điểm có score cao nhất.
5. Cập nhật khoảng cách và lặp.

Ví dụ score:

**A(x|Q) = λ U_norm(x) + (1−λ) min_{z∈L∪Q} d(x,z)_norm**.

Mẫu càng không chắc chắn và càng xa các điểm đã có thì càng được ưu tiên. Cần chuẩn hóa để hai thành phần có thang tương thích.

### 7.5. Uncertainty theo nhóm và diversity

Với bài toán nhiều lớp hoặc nhiều nguồn dữ liệu, có thể:
- Giới hạn số mẫu mỗi cluster.
- Đặt quota cho nguồn hoặc phân khúc quan trọng.
- Dùng uncertainty trong từng cluster.
- Đảm bảo có random exploration.
- Theo dõi phân bố nhãn sau khi oracle trả kết quả.

Đây là các ràng buộc nghiệp vụ cần được đánh giá trên validation; không mặc định quota luôn cải thiện mô hình.

## 8. Query by committee và chiến lược bổ sung

### 8.1. Query by committee

Một nhóm mô hình được huấn luyện trên cùng dữ liệu nhưng có cấu hình, bootstrap sample hoặc giả định khác nhau. Mẫu mà các mô hình bất đồng mạnh được ưu tiên hỏi nhãn.

Một thước đo có thể là vote entropy:

**VE(x) = −Σ꜀ v(c|x) log v(c|x)**

trong đó v(c|x) là tỷ lệ mô hình bỏ phiếu cho lớp c.

Query by committee đo bất đồng giữa mô hình, khác với entropy của một mô hình duy nhất.

### 8.2. Expected model change

Chọn mẫu dự kiến làm thay đổi tham số mô hình nhiều nhất sau khi được gán nhãn. Cách này có thể tốn chi phí vì phải mô phỏng nhiều nhãn có thể xảy ra.

### 8.3. Expected error reduction

Chọn mẫu được kỳ vọng làm giảm lỗi trên một phân phối validation hoặc pool mục tiêu. Chi phí tính toán thường cao vì phải đánh giá tác động của nhiều nhãn giả định.

### 8.4. Khi nào dùng chiến lược đơn giản?

- Least confidence: baseline dễ triển khai.
- Entropy: có xác suất đa lớp đáng tin.
- Margin: quan tâm ranh giới giữa hai lớp đứng đầu.
- Diversity/k-center: pool có cấu trúc nhiều vùng và embedding có ý nghĩa.
- Query by committee: muốn đo bất đồng mô hình.
- Hybrid: cần batch cân bằng giữa uncertainty và coverage.

Nên bắt đầu bằng random baseline và một acquisition đơn giản, sau đó chỉ tăng độ phức tạp khi có bằng chứng cải thiện trên cùng ngân sách.

## 9. Chất lượng annotation và oracle

### 9.1. Nhãn không phải lúc nào cũng tuyệt đối

Người gán nhãn có thể bất đồng do:
- Hướng dẫn không rõ.
- Nhãn có ranh giới mơ hồ.
- Thiếu ngữ cảnh.
- Chuyên môn khác nhau.
- Mẫu lỗi hoặc ngoài phạm vi.

Nếu uncertainty cao vì bản thân nhãn mơ hồ, hỏi thêm người có thể không tạo ra một ground truth rõ ràng.

### 9.2. Hướng dẫn gán nhãn

Cần:
- Định nghĩa từng lớp và ví dụ ranh giới.
- Quy định xử lý ambiguous/unknown.
- Hướng dẫn cách ghi confidence hoặc lý do nếu cần.
- Quy trình adjudication cho trường hợp bất đồng.
- Theo dõi chất lượng theo người gán nhãn.

### 9.3. Lặp nhãn và đồng thuận

Có thể gán nhãn nhiều lần cho một phần mẫu để ước lượng agreement. Với phân loại nominal, có thể dùng Cohen's kappa cho hai người hoặc Fleiss' kappa cho nhiều người; với span labeling, cần metric agreement phù hợp theo span.

Không nên coi majority vote luôn đúng nếu người gán nhãn có mức chuyên môn khác nhau hoặc cùng mắc một thiên lệch.

### 9.4. Phân biệt khó với không thể gán nhãn

Mẫu khó nhưng có thể phân loại thường hữu ích cho active learning. Mẫu thiếu dữ kiện hoặc ngoài phạm vi có thể cần nhãn “không xác định”, chuyển chuyên gia hoặc loại khỏi tập huấn luyện theo quy tắc rõ ràng.

Nếu không có quy trình xử lý, uncertainty sampling có thể liên tục chọn những mẫu không thể gán nhãn.

## 10. Thiết kế thí nghiệm và đánh giá label efficiency

### 10.1. Giữ test set cố định

Tách dữ liệu thành:
- Initial labeled seed.
- Unlabeled pool.
- Validation set.
- Test set.

Test set không được dùng để chọn mẫu, hiệu chuẩn uncertainty, chọn batch size hoặc dừng vòng lặp. Validation được dùng để theo dõi và tuning. Test chỉ dùng đánh giá cuối theo protocol đã định.

Trong benchmark có thể giữ nhãn thật của pool ở phía evaluator để mô phỏng oracle, nhưng thuật toán acquisition không được đọc nhãn pool trước khi chọn mẫu.

### 10.2. So sánh với random sampling

Random sampling là baseline bắt buộc hữu ích:
- Cùng seed set.
- Cùng pool.
- Cùng batch size và ngân sách.
- Cùng mô hình và preprocessing.
- Cùng validation/test.
- Nhiều random seeds nếu có thể.

Nếu active learning không vượt random baseline ổn định, chi phí triển khai acquisition phức tạp có thể không đáng.

### 10.3. Learning curve theo số nhãn

Vẽ metric validation/test theo số lượng nhãn đã thu thập:

- Trục X: số mẫu đã được oracle gán nhãn hoặc tổng chi phí.
- Trục Y: macro F1, accuracy, PR-AUC hoặc metric phù hợp.
- Mỗi đường: random, uncertainty, diversity, hybrid.

Learning curve cho biết phương pháp nào đạt một mức chất lượng với ít nhãn hơn.

### 10.4. Area under learning curve

Có thể tính diện tích dưới learning curve (AULC) trên miền ngân sách cố định. Cần chuẩn hóa trục ngân sách và cách nội suy để so sánh công bằng.

Một phương pháp đạt metric cao sớm nhưng plateau thấp và một phương pháp tăng chậm nhưng đạt điểm cao cuối cùng có thể có AULC khác nhau. Nên báo cả metric cuối và AULC.

### 10.5. Label efficiency

Có thể báo:
- Số nhãn cần để đạt mục tiêu F1.
- F1 tại ngân sách cố định.
- Chi phí annotation thực tế.
- Thời gian từ lúc chọn đến lúc có nhãn.
- Số mẫu bị từ chối hoặc cần adjudication.

Số lượng mẫu không phản ánh toàn bộ chi phí nếu một số mẫu cần nhiều giờ chuyên gia.

### 10.6. Nhiều seed và khoảng bất định

Acquisition có thể nhạy với seed set ban đầu và thứ tự chọn. Chạy nhiều seed, báo trung bình và độ lệch hoặc confidence interval. Khi so sánh hai chiến lược, nên dùng cùng seed và cùng split theo từng lần chạy.

## 11. Tránh leakage và thiên lệch khi active learning

### 11.1. Test không tham gia acquisition

Không dùng:
- Nhãn test.
- Test performance từng vòng để chọn mẫu.
- Test examples để điều chỉnh threshold acquisition.
- Thông tin hậu kiểm chỉ có sau thời điểm dự đoán.

Nếu dùng feature của test trong một thiết lập transductive, phải khai báo rõ; mặc định giữ test tách biệt cả trong acquisition.

### 11.2. Pool và validation

Unlabeled pool được phép dùng để tính uncertainty và diversity vì đó là dữ liệu mà hệ thống có thể hỏi nhãn. Validation có nhãn được dùng theo dõi và tuning, nhưng không nên bị trộn vào pool query nếu mục tiêu là giữ một validation độc lập.

### 11.3. Preprocessing và embedding

Các phép biến đổi không giám sát có thể được fit trên unlabeled pool nếu đây là thiết lập transductive đã định nghĩa. Các phép biến đổi có sử dụng nhãn phải fit trên labeled training set.

Nếu embedding model được fine-tune, chỉ dùng nhãn hiện có trong vòng đó. Không fine-tune bằng nhãn test hoặc dùng test để chọn checkpoint.

### 11.4. Data leakage theo nhóm và thời gian

Nếu nhiều mẫu thuộc cùng một bệnh nhân, người dùng, thiết bị hoặc tài liệu, chia train/test ngẫu nhiên có thể làm thông tin gần trùng lặp lọt sang test.

Với dữ liệu thời gian, pool cần mô phỏng những mẫu có thể xuất hiện tại thời điểm query; không dùng tương lai để tạo feature hoặc lựa chọn theo kết quả tương lai.

### 11.5. Selection bias

Active learning cố ý chọn mẫu không ngẫu nhiên. Tập được gán nhãn có thể không còn đại diện cho phân phối triển khai.

Điều này ảnh hưởng:
- Ước lượng prevalence lớp.
- Calibration xác suất.
- Đánh giá training metrics.
- Khả năng khái quát hóa sang vùng ít được hỏi.

Cần duy trì test đại diện, random audit samples, theo dõi phân phối pool và cân nhắc propensity weighting khi ước lượng đại lượng từ dữ liệu được chọn không ngẫu nhiên.

## 12. Python: uncertainty sampling với scikit-learn

Ví dụ dưới đây minh họa phân loại nhị phân. Nhãn trong pool được giữ riêng để giả lập oracle; acquisition chỉ nhận X_pool và xác suất dự đoán.

~~~python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, accuracy_score

X, y = make_classification(
    n_samples=4000,
    n_features=12,
    n_informative=7,
    n_redundant=2,
    weights=[0.85, 0.15],
    class_sep=0.9,
    random_state=42,
)

# Tách test độc lập trước khi mô phỏng active learning.
X_pool, X_holdout, y_pool_oracle, y_holdout = train_test_split(
    X,
    y,
    test_size=0.30,
    stratify=y,
    random_state=42,
)

X_validation, X_test, y_validation, y_test = train_test_split(
    X_holdout,
    y_holdout,
    test_size=0.50,
    stratify=y_holdout,
    random_state=43,
)

rng = np.random.default_rng(42)

# Seed ngẫu nhiên; thuật toán không dùng nhãn pool để chọn seed.
initial_indices = rng.choice(
    len(X_pool),
    size=30,
    replace=False,
)

labeled_indices = initial_indices.tolist()
remaining_mask = np.ones(len(X_pool), dtype=bool)
remaining_mask[initial_indices] = False

# Chỉ dùng y_pool_oracle khi giả lập oracle trả nhãn cho query.
y_labeled = y_pool_oracle[initial_indices].copy()

# Nếu seed chưa có đủ hai lớp, hỏi thêm một batch random cho đến khi
# oracle trả về ít nhất một mẫu của mỗi lớp. Việc chọn thêm vẫn không
# dùng nhãn pool trước khi query.
while np.unique(y_labeled).size < 2:
    available_indices = np.flatnonzero(remaining_mask)
    if len(available_indices) == 0:
        raise ValueError("The initial labeled seed does not contain both classes")

    extra_indices = rng.choice(
        available_indices,
        size=min(10, len(available_indices)),
        replace=False,
    )
    labeled_indices.extend(extra_indices.tolist())
    y_labeled = np.concatenate([
        y_labeled,
        y_pool_oracle[extra_indices],
    ])
    remaining_mask[extra_indices] = False


def entropy_scores(probabilities):
    probabilities = np.asarray(probabilities, dtype=float)
    probabilities = np.clip(probabilities, 1e-12, 1.0)
    return -np.sum(
        probabilities * np.log(probabilities),
        axis=1,
    )


def least_confidence_scores(probabilities):
    return 1.0 - np.max(probabilities, axis=1)


def margin_uncertainty_scores(probabilities):
    sorted_probabilities = np.sort(
        probabilities,
        axis=1,
    )
    top_two_margin = (
        sorted_probabilities[:, -1]
        - sorted_probabilities[:, -2]
    )
    return 1.0 - top_two_margin


batch_size = 25
history = []

for round_id in range(8):
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=1000),
    )
    model.fit(X_pool[labeled_indices], y_labeled)

    remaining_indices = np.flatnonzero(remaining_mask)
    if len(remaining_indices) == 0:
        break

    probabilities = model.predict_proba(
        X_pool[remaining_indices]
    )

    uncertainty = entropy_scores(probabilities)

    query_count = min(batch_size, len(remaining_indices))
    local_query_positions = np.argsort(uncertainty)[-query_count:]
    query_indices = remaining_indices[local_query_positions]

    # Giả lập oracle: chỉ sau khi query mới lấy nhãn tương ứng.
    new_labels = y_pool_oracle[query_indices]

    labeled_indices.extend(query_indices.tolist())
    y_labeled = np.concatenate([y_labeled, new_labels])
    remaining_mask[query_indices] = False

    model.fit(X_pool[labeled_indices], y_labeled)
    validation_predictions = model.predict(X_validation)

    history.append({
        "round": round_id + 1,
        "labeled_count": len(labeled_indices),
        "validation_macro_f1": f1_score(
            y_validation,
            validation_predictions,
            average="macro",
        ),
        "validation_accuracy": accuracy_score(
            y_validation,
            validation_predictions,
        ),
    })

for row in history:
    print(row)

# Chỉ đánh giá test một lần sau khi acquisition đã kết thúc.
final_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=1000),
)
final_model.fit(X_pool[labeled_indices], y_labeled)
final_test_predictions = final_model.predict(X_test)

print(
    "Final test macro F1:",
    f1_score(y_test, final_test_predictions, average="macro"),
)
print(
    "Final test accuracy:",
    accuracy_score(y_test, final_test_predictions),
)
~~~

### 12.1. Đọc ví dụ

- Seed set có 30 mẫu được chọn ngẫu nhiên.
- Mỗi vòng huấn luyện logistic regression trên các mẫu đã có nhãn.
- Entropy được tính trên pool chưa nhãn.
- Chọn batch có entropy lớn nhất.
- Nhãn pool chỉ được truy cập sau khi đã chọn query, để mô phỏng oracle.
- Validation cố định được dùng theo dõi learning curve và hỗ trợ lựa chọn cấu hình.
- Test được giữ độc lập và chỉ đánh giá một lần sau khi acquisition kết thúc.
- Nếu seed random chưa chứa đủ hai lớp, ví dụ hỏi thêm batch random qua oracle; không dùng nhãn chưa hỏi để chọn các mẫu bổ sung.

Trong ứng dụng thực, oracle là dịch vụ hoặc người gán nhãn. Không có sẵn mảng nhãn ẩn như trong benchmark.

## 13. Python: diversity bằng k-center greedy

Ví dụ sau chọn các embedding xa nhất so với labeled set và các mẫu đã chọn trong batch.

~~~python
import numpy as np
from sklearn.metrics import pairwise_distances


def kcenter_greedy(
    candidate_embeddings,
    reference_embeddings,
    batch_size,
):
    candidates = np.asarray(candidate_embeddings)
    references = np.asarray(reference_embeddings)

    if len(candidates) == 0 or batch_size <= 0:
        return np.array([], dtype=int)

    if len(references) == 0:
        raise ValueError(
            "Reference embeddings are required for k-center selection"
        )

    distances = pairwise_distances(
        candidates,
        references,
    ).min(axis=1)

    selected = []
    count = min(batch_size, len(candidates))

    for _ in range(count):
        next_index = int(np.argmax(distances))
        selected.append(next_index)

        distance_to_new = pairwise_distances(
            candidates,
            candidates[next_index:next_index + 1],
        ).ravel()

        distances = np.minimum(
            distances,
            distance_to_new,
        )

        distances[selected] = -np.inf

    return np.asarray(selected, dtype=int)
~~~

Ví dụ sử dụng với embedding:
 
~~~python
from sklearn.preprocessing import StandardScaler

# X_pool chứa feature của pool ban đầu, gồm cả điểm đã query và chưa query.
# Fit scaler không giám sát trên pool là lựa chọn transductive;
# không dùng X_test hoặc nhãn pool.
pool_scaler = StandardScaler()
pool_embeddings = pool_scaler.fit_transform(X_pool)

labeled_embeddings = pool_embeddings[labeled_indices]
remaining_indices = np.flatnonzero(remaining_mask)

selected_local = kcenter_greedy(
    candidate_embeddings=pool_embeddings[remaining_indices],
    reference_embeddings=labeled_embeddings,
    batch_size=20,
)

diverse_query_indices = remaining_indices[selected_local]
print("Selected pool indices:", diverse_query_indices)
~~~

### 13.1. Diễn giải và giới hạn

- K-center bắt đầu từ labeled embeddings và chọn điểm xa nhất.
- Sau mỗi lần chọn, khoảng cách gần nhất của các ứng viên được cập nhật.
- Thuật toán ưu tiên độ bao phủ trong embedding space.
- Embedding kém chất lượng hoặc metric khoảng cách không phù hợp sẽ dẫn đến diversity không có ý nghĩa.
- K-center thuần túy có thể chọn outlier xa; có thể lọc candidate hoặc thêm density/uncertainty.
- Fit scaler trên pool không nhãn là transductive preprocessing. Nếu muốn đánh giá inductive nghiêm ngặt, dùng embedding transform cố định hoặc fit preprocessing trong phạm vi dữ liệu train được phép.

## 14. Python: kết hợp uncertainty và diversity theo hai giai đoạn

Chiến lược dưới đây lấy top-M ứng viên uncertainty cao rồi chọn một batch đa dạng bằng k-center.

~~~python
import numpy as np

def uncertainty_then_diversity(
    pool_indices,
    uncertainty_scores,
    pool_embeddings,
    labeled_embeddings,
    batch_size,
    candidate_multiplier=5,
):
    pool_indices = np.asarray(pool_indices)
    uncertainty_scores = np.asarray(uncertainty_scores)

    candidate_count = min(
        len(pool_indices),
        max(batch_size, candidate_multiplier * batch_size),
    )

    candidate_local = np.argsort(
        uncertainty_scores
    )[-candidate_count:]

    candidate_indices = pool_indices[candidate_local]
    candidate_vectors = pool_embeddings[candidate_indices]

    selected_local = kcenter_greedy(
        candidate_embeddings=candidate_vectors,
        reference_embeddings=labeled_embeddings,
        batch_size=batch_size,
    )

    return candidate_indices[selected_local]


# Ví dụ trong một vòng active learning:
# probabilities đã được model dự đoán trên remaining_indices.
# uncertainty_scores = entropy_scores(probabilities)
#
# query_indices = uncertainty_then_diversity(
#     pool_indices=remaining_indices,
#     uncertainty_scores=uncertainty_scores,
#     pool_embeddings=pool_embeddings,
#     labeled_embeddings=pool_embeddings[labeled_indices],
#     batch_size=25,
#     candidate_multiplier=5,
# )
~~~

Two-stage acquisition giảm chi phí diversity vì chỉ chạy k-center trên top-M ứng viên. Mẫu được chọn vẫn cần được gán nhãn và thêm vào labeled set trước vòng tiếp theo.

## 15. So sánh các chiến lược acquisition

| Chiến lược | Tín hiệu ưu tiên | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Random sampling | Chọn ngẫu nhiên | Baseline đơn giản, có thể giữ tính đại diện kỳ vọng | Có thể lãng phí nhãn vào mẫu dễ/trùng |
| Least confidence | Xác suất lớp lớn nhất thấp | Dễ tính | Không xem toàn bộ phân phối |
| Margin sampling | Hai lớp đứng đầu gần nhau | Tập trung ranh giới | Bỏ qua các lớp còn lại |
| Entropy sampling | Phân phối xác suất phân tán | Dùng toàn bộ lớp | Nhạy với calibration |
| Cluster representatives | Gần centroid | Đại diện vùng đông | Có thể bỏ qua vùng ranh giới |
| K-center | Xa tập đã chọn | Bao phủ embedding space | Nhạy outlier và distance |
| Query by committee | Mô hình bất đồng | Đo bất đồng mô hình | Tốn chi phí huấn luyện nhiều model |
| Hybrid uncertainty + diversity | Khó và bổ sung | Cân bằng thông tin và coverage | Nhiều tham số, cần tuning |

Không có chiến lược tốt nhất trên mọi dữ liệu. Kết quả phụ thuộc cấu trúc feature, noise, class imbalance, chất lượng oracle và mục tiêu đánh giá.

## 16. Phân tích lỗi và vận hành

### 16.1. Uncertainty cao nhưng nhãn không hữu ích

Một số mẫu được chọn có thể:
- Bị lỗi dữ liệu.
- Thiếu ngữ cảnh.
- Không thuộc phạm vi lớp.
- Có nhãn mơ hồ.
- Trùng lặp với mẫu khác.

Theo dõi tỷ lệ mẫu không thể gán nhãn và chi phí adjudication. Nếu cao, cần cải thiện preprocessing hoặc hướng dẫn gán nhãn.

### 16.2. Diversity cao nhưng không cải thiện metric

Khoảng cách lớn trong embedding không bảo đảm nhãn mới hữu ích. Một outlier có thể rất xa nhưng không đại diện cho phân phối triển khai. Cần kiểm tra:
- Chất lượng embedding.
- Mật độ vùng được chọn.
- Tỷ lệ out-of-distribution.
- Phân bố nhãn sau annotation.
- Learning curve so với random.

### 16.3. Lớp hiếm

Nếu lớp hiếm quan trọng, có thể đặt quota hoặc ưu tiên vùng có khả năng chứa lớp hiếm. Tuy nhiên, không biết nhãn pool nên quota cần dựa vào metadata, cluster hoặc tín hiệu có căn cứ. Sau khi gán nhãn, theo dõi số mẫu từng lớp và recall của lớp hiếm trên test độc lập.

### 16.4. Drift và pool mới

Nếu pool đến từ giai đoạn mới, uncertainty có thể tăng do concept drift hoặc lỗi pipeline. Cần phân biệt:
- Drift hợp lệ của phân phối.
- Schema/đơn vị thay đổi.
- Dữ liệu ngoài phạm vi.
- Lỗi cảm biến hoặc ETL.

Active learning có thể giúp gán nhãn dữ liệu mới, nhưng không thay thế giám sát chất lượng dữ liệu và quy trình drift detection.

### 16.5. Chi phí tổng thể

Đo cả:
- Chi phí chọn mẫu và tính embedding.
- Thời gian oracle.
- Số lần phải gán nhãn lại.
- Thời gian huấn luyện lại.
- Chi phí kiểm định chất lượng.
- Chất lượng cuối trên test.

Một acquisition phức tạp chỉ đáng dùng khi lợi ích label efficiency lớn hơn chi phí vận hành bổ sung.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ chọn uncertainty cao nhất | Batch nhiều mẫu gần trùng | Thêm diversity hoặc giới hạn theo cluster |
| Coi uncertainty là lỗi | Chọn mẫu khó nhưng có thể không hữu ích | Đánh giá lợi ích sau annotation |
| Dùng xác suất chưa calibration | Entropy/least confidence sai lệch | Kiểm tra calibration hoặc dùng margin |
| Chọn mọi outlier xa | Lãng phí ngân sách vào noise | Density weighting và OOD review |
| Dùng embedding không phù hợp | Diversity không phản ánh nội dung | Kiểm tra representation và distance |
| Không có random baseline | Không biết active learning có thực sự tốt | So sánh cùng budget với random |
| Dùng test để chọn query | Leakage và optimistic bias | Test cố định, không tham gia acquisition |
| Stratify seed bằng nhãn ẩn | Benchmark không phản ánh triển khai | Ghi rõ oracle knowledge chỉ dùng mô phỏng |
| Không tính chi phí nhãn | So sánh sai label efficiency | Theo dõi thời gian/chi phí từng mẫu |
| Bỏ qua disagreement của annotator | Nhãn nhiễu làm mô hình lệch | Guideline, double annotation và adjudication |
| Dùng pool selection làm test | Selection bias | Giữ test độc lập, đại diện |
| Batch quá lớn | Mẫu được chọn dựa trên model cũ, thiếu thích ứng | Điều chỉnh batch size theo khả năng oracle |
| Batch quá nhỏ | Tốn overhead retraining | Cân bằng latency và chất lượng acquisition |
| Không theo dõi lớp hiếm | Mô hình tiếp tục bỏ sót minority | Báo per-class recall và quota có kiểm soát |
| Không lưu lịch sử query | Không tái lập được thí nghiệm | Lưu round, score, model version và label cost |
| Dùng k-center mà không kiểm tra scale | Một feature chi phối khoảng cách | Chuẩn hóa embedding và kiểm tra metric |

## 18. Quy trình thực hành active learning

1. **Xác định mục tiêu:** cải thiện metric nào, ở nhóm dữ liệu nào và với ngân sách bao nhiêu?
2. **Chuẩn bị pool:** loại duplicate, kiểm tra schema và xác định đơn vị mẫu.
3. **Tách test/validation:** cố định và không dùng trong acquisition.
4. **Tạo seed set:** nhỏ nhưng đủ để huấn luyện baseline ban đầu.
5. **Xây dựng model và representation:** classifier, embedding và preprocessing.
6. **Chọn acquisition:** random baseline, uncertainty, diversity hoặc hybrid.
7. **Chọn batch:** xét redundancy, chi phí và năng lực oracle.
8. **Gán nhãn:** áp dụng guideline, ghi nhận ambiguity và disagreement.
9. **Cập nhật labeled pool:** thêm mẫu cùng nhãn, loại khỏi unlabeled pool.
10. **Huấn luyện lại:** giữ validation để theo dõi và tuning.
11. **Lặp theo ngân sách:** lưu query history và model version.
12. **Đánh giá label efficiency:** learning curve, AULC và số nhãn đạt mục tiêu.
13. **Phân tích lỗi:** lớp hiếm, OOD, duplicate, noise và drift.
14. **So sánh công bằng:** cùng seed, pool, test, batch size và ngân sách.
15. **Triển khai:** theo dõi chất lượng annotation, model performance và chi phí thực tế.

## 19. Bài tập tự luyện

### Bài 1 — Least confidence và margin

Ba mẫu có xác suất dự đoán:

- A: [0,90; 0,10]
- B: [0,55; 0,45]
- C: [0,70; 0,30]

1. Tính least confidence cho từng mẫu.
2. Tính margin cho từng mẫu.
3. Mẫu nào được chọn theo mỗi chiến lược?
4. Vì sao hai chiến lược cho cùng thứ tự trong ví dụ nhị phân?

### Bài 2 — Entropy

Hai mẫu có phân phối ba lớp:
- A: [0,80; 0,10; 0,10]
- B: [0,34; 0,33; 0,33]

1. Tính entropy theo log tự nhiên (có thể làm tròn).
2. Mẫu nào có uncertainty cao hơn?
3. Vì sao entropy dùng nhiều thông tin hơn least confidence?

### Bài 3 — Chọn batch

Một pool có 1.000 mẫu. Top 20 entropy cao nhất gần như đều là ảnh cùng một loại lỗi camera.

1. Rủi ro khi hỏi cả 20 mẫu là gì?
2. Đề xuất two-stage acquisition.
3. Diversity sampling có thể giúp thế nào?
4. Vì sao cần kiểm tra outlier trước khi dùng k-center?

### Bài 4 — K-center greedy

Các embedding một chiều:
- Labeled set: {0}.
- Pool: {1, 2, 8, 9, 10}.

1. Nếu chọn mẫu đầu tiên bằng k-center, mẫu nào được chọn?
2. Sau khi chọn 10, khoảng cách gần nhất của từng điểm pool còn lại tới {0,10} là bao nhiêu?
3. Mẫu tiếp theo được chọn là mẫu nào?
4. Vì sao k-center tạo độ bao phủ rộng?

### Bài 5 — Label efficiency

Hai phương pháp có kết quả macro F1:

| Số nhãn | Random | Hybrid |
| ---: | ---: | ---: |
| 100 | 0,60 | 0,68 |
| 200 | 0,68 | 0,75 |
| 300 | 0,73 | 0,78 |
| 400 | 0,77 | 0,80 |

1. Phương pháp nào tốt hơn ở từng ngân sách?
2. Nếu mục tiêu F1=0,75, phương pháp nào đạt mục tiêu với ít nhãn hơn?
3. Vì sao cần lặp nhiều random seeds?
4. Ngoài số nhãn, cần đo chi phí nào?

### Bài 6 — Data leakage

Một nhóm chọn query bằng uncertainty, nhưng mỗi vòng lại xem test F1 để điều chỉnh hệ số kết hợp uncertainty/diversity.

1. Vì sao đây là leakage?
2. Vai trò của validation và test khác nhau thế nào?
3. Đề xuất quy trình tuning acquisition công bằng.
4. Nếu benchmark dùng nhãn ẩn của pool để mô phỏng oracle, thuật toán được phép dùng chúng khi nào?

### Bài 7 — Annotation disagreement

Mô hình liên tục chọn các văn bản có uncertainty cao. Hai chuyên gia bất đồng nhãn trên phần lớn mẫu được chọn.

1. Điều này có thể cho thấy vấn đề gì ở task hoặc guideline?
2. Nêu ba biện pháp xử lý.
3. Vì sao không nên cứ tăng số vòng active learning mà không xem lại chất lượng nhãn?
4. Cần theo dõi chỉ số vận hành nào?

---

## 20. Đáp án tự đối chiếu

**Bài 1.**

- LC(A)=1−0,90=**0,10**.
- LC(B)=1−0,55=**0,45**.
- LC(C)=1−0,70=**0,30**.
- Margin(A)=0,90−0,10=**0,80**.
- Margin(B)=0,55−0,45=**0,10**.
- Margin(C)=0,70−0,30=**0,40**.
- Cả hai chọn B: LC lớn nhất hoặc margin nhỏ nhất.
- Trong nhị phân, max probability và margin có quan hệ đơn điệu, nên thứ tự lựa chọn giống nhau.

**Bài 2.**

Entropy dùng H=−Σp log p:
- A: −[0,8 ln(0,8)+0,1 ln(0,1)+0,1 ln(0,1)] ≈ **0,639**.
- B gần phân phối đều nên entropy ≈ **1,099**, gần ln(3).
- B có uncertainty cao hơn.
- Least confidence chỉ xem xác suất lớn nhất; entropy xét cả ba xác suất.

**Bài 3.**

1. Batch có thể lãng phí ngân sách vì 20 ảnh gần trùng chỉ cung cấp ít thông tin mới.
2. Lấy top-M uncertainty, ví dụ 100 mẫu, rồi dùng k-center chọn 20 mẫu đa dạng.
3. K-center ưu tiên mẫu xa labeled set và các mẫu đã chọn, mở rộng độ bao phủ.
4. Outlier cực xa có thể được chọn đầu tiên dù không đại diện hoặc không thể gán nhãn; cần OOD/noise review hoặc density weighting.

**Bài 4.**

- Điểm xa nhất khỏi labeled set {0} là **10**.
- Sau khi chọn 10, khoảng cách tới {0,10}:
  - 1: min(1,9)=**1**.
  - 2: min(2,8)=**2**.
  - 8: min(8,2)=**2**.
  - 9: min(9,1)=**1**.
- Mẫu tiếp theo là 2 hoặc 8, đồng hạng ở khoảng cách 2.
- K-center liên tục chọn điểm xa nhất khỏi tập đã có nên giảm bán kính bao phủ lớn nhất.

**Bài 5.**

1. Hybrid cao hơn Random ở cả bốn ngân sách trong bảng.
2. Hybrid đạt 0,75 tại 200 nhãn; Random chưa đạt ở 200 và chỉ vượt 0,75 ở 400 nhãn.
3. Seed ban đầu ảnh hưởng acquisition và kết quả; nhiều lần chạy giúp đánh giá độ ổn định.
4. Thời gian chuyên gia, chi phí mỗi nhãn, adjudication, chi phí embedding/training và thời gian chờ nhãn.

**Bài 6.**

1. Test F1 đang được dùng để điều chỉnh thuật toán; thông tin test ảnh hưởng quyết định mô hình và làm kết quả test không còn độc lập.
2. Validation dùng tuning acquisition/hyperparameter và theo dõi; test chỉ đánh giá cuối theo protocol cố định.
3. Chọn hệ số trên validation hoặc nested validation, cố định quy trình rồi đánh giá một lần trên test.
4. Chỉ oracle/evaluator dùng nhãn ẩn sau khi query đã được chọn để trả nhãn. Acquisition algorithm không được đọc nhãn trước lúc chọn.

**Bài 7.**

1. Task có thể mơ hồ, ontology thiếu định nghĩa hoặc các chuyên gia dùng tiêu chí khác nhau; uncertainty có thể phản ánh bất đồng bản chất.
2. Cải thiện guideline và ví dụ; thêm nhãn ambiguous/needs-review; adjudication hoặc chuyên gia thứ ba; double annotation một phần mẫu.
3. Nhãn nhiễu có thể làm mô hình học sai và khiến acquisition tiếp tục chọn vùng bất đồng mà không cải thiện hiệu năng.
4. Inter-annotator agreement, tỷ lệ adjudication, thời gian gán nhãn, tỷ lệ mẫu không thể gán và learning curve trên test độc lập.

## 21. Ghi nhớ

- **Active learning** chọn mẫu chưa nhãn để hỏi oracle, nhằm sử dụng ngân sách gán nhãn hiệu quả.
- **Uncertainty sampling** ưu tiên mẫu mô hình chưa chắc chắn; các cách phổ biến là least confidence, margin và entropy.
- Uncertainty cao không đồng nghĩa mẫu sai hoặc hữu ích; mô hình có thể tự tin sai và dữ liệu lỗi có thể tạo uncertainty lớn.
- **Diversity sampling** chọn các mẫu bổ sung/đại diện, giúp batch bao phủ nhiều vùng embedding hơn.
- Clustering và k-center greedy là các cách chọn đại diện; k-center có thể nhạy với outlier và chất lượng distance.
- Kết hợp uncertainty và diversity bằng two-stage hoặc greedy batch acquisition để giảm trùng lặp.
- Chất lượng oracle, guideline và disagreement ảnh hưởng trực tiếp giá trị của nhãn mới.
- So sánh với random sampling trên cùng seed, pool, test và label budget; dùng learning curve và AULC.
- Giữ test độc lập, không dùng test để chọn query; theo dõi selection bias và đại diện của pool.
- Đánh giá cả số nhãn, chi phí thực, chất lượng cuối và độ ổn định qua nhiều seed.

Active learning có ích khi nhãn đắt và pool chưa nhãn đủ lớn để lựa chọn. Một chiến lược tốt cần **chọn mẫu có khả năng cải thiện mô hình, đồng thời tránh lãng phí batch vào dữ liệu trùng lặp, nhiễu hoặc không thể gán nhãn đáng tin cậy**.
