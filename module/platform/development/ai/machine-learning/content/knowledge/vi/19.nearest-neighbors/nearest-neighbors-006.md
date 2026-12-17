# Brute force, KD-tree, Ball-tree và giới hạn theo số chiều

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Một thành phần quan trọng của nhóm thuật toán láng giềng gần nhất là **tìm kiếm láng giềng (nearest-neighbor search)**: với một điểm truy vấn, tìm các điểm dữ liệu gần nó nhất theo một thước đo khoảng cách.

Khi dữ liệu nhỏ, có thể tính khoảng cách từ truy vấn tới mọi điểm rồi chọn k điểm gần nhất. Khi dữ liệu lớn, việc tính tất cả khoảng cách ở mỗi truy vấn có thể tốn thời gian. Các cấu trúc chỉ mục như **KD-tree** và **Ball-tree** tổ chức dữ liệu để loại bỏ những vùng chắc chắn không chứa láng giềng cần tìm. Tuy vậy, lợi ích của chúng phụ thuộc mạnh vào số chiều, phân bố dữ liệu, metric và cách chọn tham số.

Sau bài học, bạn có thể:

1. Mô tả bài toán tìm k láng giềng gần nhất và phân biệt tìm kiếm chính xác với xấp xỉ.
2. Phân tích chi phí tìm kiếm brute force, KD-tree và Ball-tree.
3. Giải thích cơ chế phân vùng và cắt tỉa (pruning) của hai loại cây.
4. Nhận biết vì sao KD-tree/Ball-tree thường kém hiệu quả khi số chiều tăng.
5. Dùng scikit-learn để chọn thuật toán, đo thời gian và kiểm tra kết quả tìm kiếm.
6. Chọn cách tìm kiếm dựa trên kích thước dữ liệu, số chiều, metric, độ trễ và yêu cầu chính xác.

## 1. Bài toán tìm láng giềng gần nhất

### 1.1. Đầu vào và đầu ra

Giả sử tập dữ liệu có N điểm, mỗi điểm là vector d chiều:

\[
X=\{x_1,x_2,\ldots,x_N\},\qquad x_i\in\mathbb{R}^{d}.
\]

Với truy vấn q và một hàm khoảng cách D, bài toán tìm k láng giềng gần nhất là tìm tập chỉ số:

\[
\mathcal{N}_k(q)=
\operatorname*{arg\,min}_{S\subseteq\{1,\ldots,N\},\,|S|=k}
\sum_{i\in S}D(q,x_i).
\]

Nói đơn giản, thuật toán trả về k điểm có khoảng cách nhỏ nhất tới q. Nếu các khoảng cách bằng nhau tại ranh giới thứ k, có thể có nhiều tập kết quả hợp lệ; thứ tự giữa các điểm đồng hạng phụ thuộc quy tắc xử lý của thư viện.

Ví dụ, một hệ thống gợi ý tìm 5 sản phẩm có vector đặc trưng gần sản phẩm đang xem; một hệ thống phát hiện bất thường tìm các quan sát lịch sử tương tự; thuật toán k-NN phân loại lấy nhãn của các láng giềng để bỏ phiếu.

### 1.2. Tìm kiếm láng giềng và mô hình k-NN

Hai khái niệm liên quan nhưng khác nhau:

- **Nearest-neighbor search** là bài toán truy xuất các điểm gần nhất trong tập tham chiếu.
- **k-NN classification/regression** dùng các láng giềng đã tìm được để dự đoán nhãn hoặc giá trị.

Có thể thay đổi cấu trúc tìm kiếm mà vẫn giữ nguyên quy tắc dự đoán k-NN. Chẳng hạn, cùng một k-NN classifier có thể tìm láng giềng bằng brute force hoặc KD-tree. Cấu trúc chỉ mục ảnh hưởng tốc độ truy vấn và bộ nhớ; quy tắc bỏ phiếu/ước lượng ảnh hưởng cách tạo dự đoán.

### 1.3. Khoảng cách phải phù hợp với dữ liệu

Một số metric thường dùng:

**Euclidean (L2):**

\[
D_2(x,y)=\sqrt{\sum_{j=1}^{d}(x_j-y_j)^2}.
\]

**Manhattan (L1):**

\[
D_1(x,y)=\sum_{j=1}^{d}|x_j-y_j|.
\]

**Minkowski (Lp):**

\[
D_p(x,y)=\left(\sum_{j=1}^{d}|x_j-y_j|^p\right)^{1/p},
\qquad p\ge1.
\]

Cosine distance thường dùng cho vector biểu diễn văn bản hoặc embedding đã được chuẩn hóa; Hamming distance phù hợp với vector nhị phân hoặc chuỗi rời rạc có cùng độ dài. Không phải mọi metric đều được mọi cấu trúc cây hỗ trợ. KD-tree trong scikit-learn hỗ trợ một tập metric hạn chế hơn; Ball-tree hỗ trợ nhiều metric hơn, nhưng vẫn cần kiểm tra danh sách được estimator cụ thể hỗ trợ.

Đơn vị và thang đo rất quan trọng. Nếu một đặc trưng có giá trị hàng nghìn còn đặc trưng khác nằm trong [0,1], Euclidean distance có thể bị chi phối bởi đặc trưng lớn. Cần chuẩn hóa hoặc thiết kế metric trước khi so sánh láng giềng. Các tham số chuẩn hóa phải được fit trên train rồi áp dụng nhất quán cho dữ liệu truy vấn.

## 2. Brute force: tính khoảng cách tới mọi điểm

### 2.1. Cách hoạt động

Brute force là cách tìm trực tiếp:

1. Nhận truy vấn q.
2. Tính D(q, x_i) với từng điểm trong N điểm.
3. Chọn k khoảng cách nhỏ nhất.
4. Trả về các điểm tương ứng.

Không cần xây dựng chỉ mục phức tạp. Dữ liệu tham chiếu được lưu trong bộ nhớ; mỗi truy vấn quét toàn bộ tập.

### 2.2. Độ phức tạp

Với vector d chiều, tính một khoảng cách thường tốn O(d). Một truy vấn cần tính N khoảng cách:

\[
T_{\text{distance}}=O(Nd).
\]

Nếu sắp xếp toàn bộ N khoảng cách để lấy k phần tử đầu, bước chọn tốn O(N log N). Có thể dùng cấu trúc heap hoặc phép chọn một phần như partition để giảm chi phí chọn; khi đó chi phí thường gần O(N) hoặc O(N log k), tùy cách cài đặt. Tổng chi phí vẫn có thành phần quét O(Nd).

Brute force không có chi phí xây cây. Bộ nhớ lưu dữ liệu là O(Nd); bộ nhớ phụ cho một truy vấn có thể chỉ O(N) nếu lưu toàn bộ khoảng cách, hoặc ít hơn nếu duy trì k ứng viên tốt nhất.

### 2.3. Ưu điểm và giới hạn

Ưu điểm:

- Đơn giản, dễ kiểm tra và ít tham số.
- Tìm kiếm chính xác theo metric đã chọn.
- Dễ vector hóa và tận dụng CPU/GPU, SIMD hoặc thư viện tính toán ma trận.
- Hoạt động với nhiều metric và dữ liệu thưa khi estimator hỗ trợ.
- Không cần thời gian xây dựng chỉ mục; phù hợp khi số truy vấn ít hoặc dữ liệu thay đổi thường xuyên.

Giới hạn:

- Mỗi truy vấn phải xem xét toàn bộ N điểm.
- Khi N và d cùng lớn, tổng số phép tính tăng nhanh.
- Nếu có rất nhiều truy vấn lặp lại trên tập tham chiếu cố định, việc quét lại dữ liệu có thể lãng phí.

Brute force không đồng nghĩa lúc nào cũng chậm. Với N vừa phải, số chiều cao hoặc dữ liệu có thể xử lý theo batch, tính toán ma trận có thể nhanh hơn việc đi qua một cây với nhiều nhánh và truy cập bộ nhớ rời rạc.

## 3. KD-tree: cây phân vùng theo trục tọa độ

### 3.1. Ý tưởng

**KD-tree (k-dimensional tree)** là cây nhị phân phân hoạch không gian bằng các siêu phẳng song song với trục tọa độ. Mỗi nút trong lưu điều kiện chia một chiều; dữ liệu ở hai phía được đưa vào hai nhánh con. Các lá chứa một nhóm điểm nhỏ để tìm kiếm trực tiếp bên trong.

Ví dụ trong không gian 2D, một nút có thể chia theo trục x tại x = 4. Các điểm có x nhỏ hơn mốc đi vào nhánh trái, các điểm còn lại đi vào nhánh phải. Ở tầng kế tiếp, cây có thể chia theo trục y. Có thể hình dung cây gồm một nút gốc chia tập theo x, hai nút con chia tiếp theo y, rồi các lá chứa các nhóm điểm nhỏ.

Đây là sơ đồ khái niệm. Cây thực tế có thể chọn trục chia theo vòng, theo độ phân tán lớn nhất hoặc theo chiến lược cân bằng; cách chọn phụ thuộc implementation.

### 3.2. Xây dựng cây

Một chiến lược phổ biến:

1. Chọn chiều dùng để chia.
2. Chọn giá trị chia, thường là median của tọa độ trong chiều đó để hai phía có số điểm tương đối cân bằng.
3. Phân hoạch điểm vào hai tập con.
4. Lặp lại cho mỗi tập con đến khi số điểm trong nút nhỏ hơn ngưỡng lá.

Chọn median giúp tránh cây lệch sâu khi dữ liệu phân bố không đều theo thứ tự đầu vào. Chọn chiều có độ phân tán lớn có thể tạo phân hoạch hữu ích hơn việc luôn luân phiên trục, nhưng không đảm bảo mọi dữ liệu đều có thể cắt tỉa tốt.

### 3.3. Tìm kiếm và cắt tỉa

Khi truy vấn q, cây đi xuống nhánh chứa q trước. Sau khi có một số ứng viên, thuật toán quay lui và xem xét nhánh khác nếu vùng không gian của nhánh đó vẫn có thể chứa điểm gần hơn.

Mỗi nút có thể lưu một hộp giới hạn (bounding box). Với q, tính khoảng cách nhỏ nhất từ q tới hộp. Nếu cận dưới này lớn hơn khoảng cách tới láng giềng tốt thứ k hiện tại, toàn bộ nút có thể bị bỏ qua:

\[
D_{\min}(q,\text{box})>d_k.
\]

Trong đó \(d_k\) là khoảng cách của ứng viên đứng thứ k hiện tại. Nếu cận dưới lớn hơn d_k, không điểm nào trong hộp có thể cải thiện kết quả. Điều này cho phép tìm chính xác mà không cần tính khoảng cách tới mọi điểm.

Nếu q gần mặt phẳng chia, hoặc vùng của hai nhánh cùng có thể chứa láng giềng tốt, thuật toán phải thăm cả hai nhánh. Khi nhiều nhánh không thể bị loại, lợi ích của cây giảm.

### 3.4. Chi phí và điều kiện hiệu quả

Với cây cân bằng và dữ liệu có số chiều thấp, KD-tree thường chỉ cần thăm một phần nhỏ số lá. Chi phí truy vấn trung bình trong trường hợp thuận lợi có thể gần O(log N) nút được thăm; mỗi phép tính khoảng cách/cận vẫn phụ thuộc d. Trong tình huống xấu, cây phải thăm gần như toàn bộ lá và chi phí quay về O(Nd), tương tự brute force.

Chi phí xây dựng phụ thuộc cách phân hoạch và lưu bounding box; với cách xây cây cân bằng, thường có dạng gần O(N log N) đến O(dN log N) tùy implementation và cách chọn split. Cây cần thêm bộ nhớ cho cấu trúc nút và vùng giới hạn.

KD-tree thường phù hợp khi dữ liệu là vector số có số chiều thấp hoặc vừa phải; metric tương thích với phép cắt tỉa, thường là một dạng Minkowski; dữ liệu có phân hoạch theo trục tọa độ đủ hữu ích; và có đủ nhiều truy vấn trên cùng một tập tham chiếu để bù chi phí xây chỉ mục.

## 4. Ball-tree: phân vùng bằng các vùng hình cầu

### 4.1. Ý tưởng

**Ball-tree** tổ chức dữ liệu thành cây phân cấp, mỗi nút đại diện một vùng hình cầu trong không gian metric. Một nút lưu tâm c và bán kính r sao cho mọi điểm trong nút nằm trong hoặc trên quả cầu:

\[
\mathcal{B}(c,r)=\{x:D(x,c)\le r\}.
\]

Các nút con tiếp tục bao phủ những nhóm điểm nhỏ hơn. Khác với KD-tree dùng hộp và mặt phẳng song song trục, Ball-tree dùng tâm và bán kính để mô tả vùng dữ liệu.

### 4.2. Cận dưới từ bất đẳng thức tam giác

Giả sử D là metric thỏa bất đẳng thức tam giác. Với mọi điểm x thuộc quả cầu bán kính r quanh c:

\[
D(q,x)\ge D(q,c)-D(c,x)\ge D(q,c)-r.
\]

Khoảng cách không âm, do đó cận dưới có thể viết:

\[
D_{\min}(q,\mathcal{B}(c,r))
=\max(0,D(q,c)-r).
\]

Nếu cận dưới này lớn hơn khoảng cách ứng viên thứ k hiện tại, ta có thể loại bỏ toàn bộ nút mà vẫn giữ kết quả chính xác:

\[
\max(0,D(q,c)-r)>d_k.
\]

### 4.3. Xây dựng và tìm kiếm

Khi xây cây, thuật toán chia các điểm thành nhóm con và tính tâm/bán kính bao phủ mỗi nhóm. Có nhiều chiến lược chọn điểm đại diện, chia cụm và tạo tâm; các implementation không nhất thiết giống nhau.

Khi truy vấn, thuật toán ưu tiên nút có khả năng chứa điểm gần q. Cận dưới từ tâm và bán kính giúp loại bỏ những nút ở quá xa. Nếu các quả cầu của nút chồng lấn nhiều, hoặc cận dưới quá lỏng, thuật toán phải đi sâu vào nhiều nhánh.

### 4.4. Khi nào Ball-tree hữu ích?

Ball-tree có thể phù hợp khi dữ liệu nằm trong không gian metric và metric cần dùng được Ball-tree hỗ trợ; phân bố dữ liệu tạo ra các cụm có thể bao phủ bằng những quả cầu tương đối gọn; KD-tree khó cắt tỉa do ranh giới trục tọa độ không phù hợp; và số chiều ở mức mà cận dưới vẫn phân biệt được các vùng gần và xa.

Ball-tree có thể hỗ trợ nhiều metric hơn KD-tree trong scikit-learn, nhưng vẫn không hỗ trợ mọi hàm tương đồng tùy ý. Một hàm khoảng cách dùng để cắt tỉa phải thỏa các điều kiện toán học cần thiết; đặc biệt, lập luận cận dưới trên dựa vào bất đẳng thức tam giác.

Chi phí truy vấn trung bình phụ thuộc số nút bị thăm và số phép tính khoảng cách tới tâm. Trong trường hợp xấu, khi không thể loại bỏ nút, thuật toán vẫn phải kiểm tra gần toàn bộ điểm, nên chi phí có thể về O(Nd) với metric vector d chiều. Xây dựng cây và tính các vùng bao phủ cũng có chi phí đáng kể.

## 5. So sánh brute force, KD-tree và Ball-tree

| Tiêu chí | Brute force | KD-tree | Ball-tree |
|---|---|---|---|
| Tổ chức dữ liệu | Lưu tập điểm | Cây phân hoạch theo trục | Cây vùng hình cầu |
| Cách tìm | Tính khoảng cách tới mọi điểm | Duyệt nhánh và cắt hộp không thể thắng | Duyệt nút và cắt quả cầu không thể thắng |
| Tìm chính xác | Có | Có nếu không giới hạn tìm kiếm xấp xỉ | Có nếu không giới hạn tìm kiếm xấp xỉ |
| Chi phí truy vấn | O(Nd) cho quét khoảng cách | Thuận lợi có thể thấp hơn quét; xấu nhất O(Nd) | Thuận lợi có thể thấp hơn quét; xấu nhất O(Nd) |
| Chi phí bổ sung | Ít cấu trúc chỉ mục | Bộ nhớ nút và bounding box | Bộ nhớ nút, tâm và bán kính |
| Số chiều phù hợp | Có thể cạnh tranh ở số chiều cao | Thường thấp/vừa | Thường thấp/vừa, tùy metric và phân bố |
| Metric | Linh hoạt nhất trong các lựa chọn được estimator hỗ trợ | Hạn chế hơn | Thường đa dạng hơn KD-tree |
| Trường hợp đáng thử | Dữ liệu nhỏ, nhiều chiều, ít truy vấn, dữ liệu thưa | Vector số thấp chiều, nhiều truy vấn | Metric phù hợp, cụm hình cầu hữu ích |

Không có thuật toán thắng trong mọi trường hợp. Với cùng N và d, kết quả còn phụ thuộc cấu trúc dữ liệu, leaf size, loại metric, batch size, phần cứng, số truy vấn và chi phí xây dựng chỉ mục.

## 6. Vì sao số chiều cao làm cây kém hiệu quả?

### 6.1. Lời nguyền số chiều

Khi số chiều d tăng, thể tích không gian tăng rất nhanh. Dữ liệu thường trở nên thưa: số điểm quan sát được chỉ chiếm một phần nhỏ trong không gian có thể có. Các khái niệm “gần” và “xa” cũng có thể kém phân biệt hơn.

Với nhiều phân phối dữ liệu, khoảng cách tới điểm gần nhất và xa nhất có xu hướng gần nhau khi số chiều tăng. Khi đó, cận dưới của một vùng thường không đủ lớn để chứng minh vùng ấy không chứa láng giềng tốt. Cây phải thăm nhiều nhánh hơn.

Đây là một biểu hiện của **curse of dimensionality (lời nguyền số chiều)**. Nó không có một ngưỡng d cố định áp dụng cho mọi dữ liệu; mức suy giảm phụ thuộc phân bố, số điểm, metric, tương quan giữa đặc trưng và cấu trúc nội tại của dữ liệu.

### 6.2. Vì sao KD-tree suy giảm?

KD-tree chia theo các trục tọa độ. Khi d tăng:

- Có nhiều chiều cần xem xét khi chia và khi tính cận.
- Các hộp giới hạn có thể chứa nhiều khoảng trống.
- Truy vấn có thể nằm gần nhiều mặt phẳng chia; nhiều nhánh không thể bị loại.
- Dữ liệu có tương quan hoặc nằm trên manifold xoay lệch so với trục tọa độ có thể không phù hợp với phân hoạch trục.

Khi phần lớn lá phải được thăm, overhead điều hướng cây khiến KD-tree có thể chậm hơn brute force vốn được vector hóa tốt.

### 6.3. Vì sao Ball-tree cũng suy giảm?

Ball-tree dùng tâm và bán kính nên tránh được một số giới hạn trục tọa độ. Tuy nhiên, ở số chiều cao:

- Bán kính bao phủ có thể lớn so với khoảng cách giữa các cụm.
- Các quả cầu có thể chồng lấn hoặc có cận dưới quá lỏng.
- Khoảng cách từ truy vấn tới nhiều tâm trở nên tương tự nhau.
- Nhiều nút không thể bị loại bằng bất đẳng thức tam giác.

Ball-tree có thể tốt hơn KD-tree trên một số dữ liệu/metric, nhưng không loại bỏ lời nguyền số chiều.

### 6.4. Khi nào brute force lại nhanh hơn?

Giả sử cây chỉ loại bỏ được 10% số điểm, nhưng mỗi truy vấn phải tính cận cho nhiều nút, đi qua các con trỏ và truy cập bộ nhớ rời rạc. Brute force có thể tính ma trận khoảng cách theo batch bằng các phép toán vector hóa, tận dụng cache và nhiều lõi. Khi đó, dù thực hiện nhiều phép tính hơn, brute force vẫn có thể có độ trễ thấp hơn.

Vì vậy, không nên quyết định thuật toán chỉ dựa trên Big-O lý thuyết. Cần benchmark trên dữ liệu và phần cứng gần môi trường triển khai.

## 7. Chọn metric, chuẩn hóa và giảm chiều

### 7.1. Chuẩn hóa trước khi tìm láng giềng

Ví dụ dữ liệu có hai đặc trưng: thu nhập tính bằng VND, giá trị từ hàng triệu tới hàng trăm triệu; và số lần truy cập, giá trị từ 0 tới 20.

Nếu dùng Euclidean distance trực tiếp, chênh lệch thu nhập có thể lấn át số lần truy cập. Có thể dùng StandardScaler hoặc MinMaxScaler, nhưng lựa chọn phải phản ánh ý nghĩa đo lường:

- StandardScaler đưa mỗi đặc trưng về trung bình 0, độ lệch chuẩn 1.
- MinMaxScaler đưa đặc trưng về một khoảng định trước.
- RobustScaler dùng median và IQR, ít nhạy hơn với ngoại lệ.

Fit scaler trên train, sau đó dùng cùng scaler cho query và tập tham chiếu. Không fit riêng scaler cho từng batch truy vấn vì khi đó khoảng cách giữa query và dữ liệu tham chiếu không còn cùng hệ tọa độ.

### 7.2. Feature selection và PCA

Nếu nhiều chiều không mang tín hiệu cho khái niệm tương đồng, có thể loại bỏ đặc trưng nhiễu hoặc dư thừa. PCA có thể chiếu dữ liệu về không gian ít chiều hơn và giữ phần biến thiên lớn; tuy nhiên, phương sai lớn không luôn đồng nghĩa với thông tin phù hợp cho láng giềng hoặc nhãn.

Quy trình giảm chiều phải được fit trên train. Đánh giá xem việc giảm chiều có giữ được cấu trúc láng giềng hữu ích hay không, chẳng hạn so sánh chất lượng dự đoán, khoảng cách, hoặc recall@k trên dữ liệu giữ lại.

### 7.3. Không phải metric nào cũng dùng được với mọi cây

KD-tree và Ball-tree dựa trên cận hình học để cắt tỉa. Nếu dùng một hàm “khoảng cách” không thỏa tính chất metric, đặc biệt không thỏa bất đẳng thức tam giác, cận dưới của Ball-tree có thể không còn đúng. Trong trường hợp đó, không thể tùy tiện dùng công thức pruning nêu trên.

Với cosine similarity, có thể chuẩn hóa vector về độ dài 1 và quy đổi quan hệ cosine thành Euclidean distance tương ứng về thứ tự trên các vector đã chuẩn hóa. Tuy vậy, cần kiểm tra cách estimator hỗ trợ metric và việc quy đổi có đúng với mục tiêu tìm kiếm hay không.

## 8. Dùng scikit-learn để so sánh các thuật toán

### 8.1. Tạo dữ liệu và xây chỉ mục

`NearestNeighbors` trong scikit-learn cung cấp một giao diện thống nhất với các lựa chọn `brute`, `kd_tree`, `ball_tree` và `auto`. Ví dụ sau tạo dữ liệu số, chuẩn hóa rồi fit ba phương pháp chính xác để so sánh.

```python
import time
import numpy as np
from sklearn.datasets import make_blobs
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

X, _ = make_blobs(
    n_samples=12_000,
    n_features=4,
    centers=8,
    cluster_std=2.0,
    random_state=42,
)

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

rng = np.random.default_rng(42)
query_raw = rng.normal(size=(200, X.shape[1]))
query = scaler.transform(query_raw)

algorithms = ["brute", "kd_tree", "ball_tree"]
results = {}

for algorithm in algorithms:
    search = NearestNeighbors(
        n_neighbors=5,
        algorithm=algorithm,
        metric="euclidean",
        leaf_size=40,
        n_jobs=-1,
    )

    start = time.perf_counter()
    search.fit(X_scaled)
    build_seconds = time.perf_counter() - start

    start = time.perf_counter()
    distances, indices = search.kneighbors(query)
    query_seconds = time.perf_counter() - start

    results[algorithm] = {
        "distances": distances,
        "indices": indices,
        "build_seconds": build_seconds,
        "query_seconds": query_seconds,
    }

    print(
        algorithm,
        "build:", round(build_seconds, 4),
        "query:", round(query_seconds, 4),
    )
```

Ví dụ này dùng dữ liệu giả lập 4 chiều để các cấu trúc cây có cơ hội cắt tỉa. Query được biến đổi bằng scaler đã fit trên dữ liệu tham chiếu. Trong ứng dụng thật, query thường được tạo từ cùng quy trình tiền xử lý với dữ liệu train.

### 8.2. Kiểm tra kết quả chính xác

Vì ba phương pháp đều đang thực hiện tìm kiếm chính xác với cùng metric, khoảng cách k láng giềng phải trùng nhau, ngoại trừ sai số số học rất nhỏ hoặc cách chọn khác nhau giữa các điểm đồng hạng:

```python
reference_distances = results["brute"]["distances"]

for algorithm in ["kd_tree", "ball_tree"]:
    candidate = results[algorithm]["distances"]
    assert np.allclose(
        reference_distances,
        candidate,
        rtol=1e-7,
        atol=1e-9,
    )

print("Distances agree across exact search algorithms.")
```

So sánh khoảng cách đã sắp xếp là cách kiểm tra phù hợp khi có ties. Không nên yêu cầu chỉ số láng giềng phải giống hệt trong trường hợp nhiều điểm có cùng khoảng cách; thứ tự tie có thể khác nhau nhưng khoảng cách và tính hợp lệ của tập láng giềng vẫn đúng.

### 8.3. Benchmark theo số chiều

Để xem ảnh hưởng của d, hãy đo thời gian fit và query ở nhiều số chiều. Nên giữ N, số query, metric và cách tạo dữ liệu tương đương; lặp lại nhiều lần và dùng median để giảm nhiễu do hệ điều hành hoặc tải máy.

```python
import time
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

rng = np.random.default_rng(7)
n_samples = 8_000
n_queries = 150
dimensions = [2, 4, 8, 16, 32, 64, 128]
algorithms = ["brute", "kd_tree", "ball_tree"]
rows = []

for n_features in dimensions:
    X_dim = rng.normal(size=(n_samples, n_features))
    Q_dim = rng.normal(size=(n_queries, n_features))

    for algorithm in algorithms:
        build_times = []
        query_times = []

        for _ in range(3):
            search = NearestNeighbors(
                n_neighbors=10,
                algorithm=algorithm,
                metric="euclidean",
                leaf_size=40,
                n_jobs=-1,
            )

            start = time.perf_counter()
            search.fit(X_dim)
            build_times.append(time.perf_counter() - start)

            start = time.perf_counter()
            search.kneighbors(Q_dim)
            query_times.append(time.perf_counter() - start)

        rows.append({
            "dimensions": n_features,
            "algorithm": algorithm,
            "build_seconds_median": np.median(build_times),
            "query_seconds_median": np.median(query_times),
        })

benchmark = pd.DataFrame(rows)
print(benchmark.sort_values(["dimensions", "query_seconds_median"]))
```

Đây là khung benchmark, không phải bảng kết quả cố định. Không nên đưa ra một con số tốc độ phổ quát: kết quả thay đổi theo CPU, phiên bản thư viện, BLAS, số lõi, phân phối dữ liệu và kích thước batch. Hãy vẽ thời gian query theo số chiều và kiểm tra điểm mà brute force bắt đầu cạnh tranh hoặc vượt cây.

### 8.4. Tham số leaf_size và algorithm auto

`leaf_size` điều khiển số điểm mục tiêu trong mỗi lá của KD-tree/Ball-tree:

- Lá nhỏ tạo cây sâu và nhiều nút; truy vấn có thể loại vùng nhỏ hơn nhưng phải duyệt cấu trúc nhiều hơn.
- Lá lớn tạo ít nút và lá lớn; giảm overhead cây nhưng cần tính khoảng cách tới nhiều điểm hơn trong mỗi lá.

Nên thử một số giá trị trên validation/benchmark, chẳng hạn 10, 30, 60, 100, rồi chọn theo tổng thời gian xây dựng và truy vấn của workload thực tế.

`algorithm="auto"` để scikit-learn chọn phương pháp theo heuristic của estimator. Nó tiện cho baseline nhưng không đảm bảo luôn chọn nhanh nhất trên dữ liệu của bạn. Hãy benchmark rõ ràng các lựa chọn khi hiệu năng là yêu cầu quan trọng. Với dữ liệu thưa, một số estimator sẽ chuyển sang brute force; không phải mọi cấu trúc cây đều phù hợp với sparse matrix.

## 9. Khi dữ liệu quá lớn: tìm kiếm láng giềng xấp xỉ

Brute force, KD-tree và Ball-tree có thể trả kết quả chính xác nếu truy vấn đầy đủ. Khi N rất lớn, số chiều cao hoặc độ trễ cần rất thấp, có thể cân nhắc **Approximate Nearest Neighbor (ANN)**:

- **HNSW:** xây đồ thị nhiều tầng để điều hướng tới các điểm gần.
- **LSH:** dùng hàm băm nhạy với độ tương đồng để tập trung tìm trong các bucket phù hợp.
- Các thư viện/vector index chuyên dụng có thể cung cấp nhiều chiến lược ANN và tối ưu phần cứng.

ANN thường đánh đổi một phần độ chính xác để giảm độ trễ hoặc bộ nhớ truy vấn. Chất lượng cần đo bằng **recall@k**:

\[
\text{Recall@k}
=\frac{|\text{TopK}_{\text{ANN}}\cap\text{TopK}_{\text{exact}}|}{k}.
\]

Exact search bằng brute force có thể làm chuẩn tham chiếu để tính recall@k trên một tập query đại diện. Khi chọn ANN, cần báo cáo đồng thời recall@k, latency, throughput, bộ nhớ và chi phí cập nhật index. Không nên so sánh tốc độ nếu chưa xác định mức recall chấp nhận được.

## 10. Quy trình chọn thuật toán

1. Xác định N, d, số lượng query, tần suất cập nhật dữ liệu và yêu cầu latency.
2. Chọn metric có ý nghĩa nghiệp vụ; xử lý scale và đặc trưng trước khi đo.
3. Dùng brute force làm baseline chính xác.
4. Nếu dữ liệu dense và số chiều thấp/vừa, thử KD-tree và Ball-tree.
5. So sánh cả thời gian build, query, bộ nhớ và độ đúng của kết quả.
6. Thử leaf_size và batch size phù hợp workload.
7. Khi số chiều cao hoặc N quá lớn, đánh giá brute force tối ưu/vector hóa và ANN.
8. Đo recall@k của ANN so với exact search trước khi chấp nhận đánh đổi.

Một vài gợi ý ban đầu:

| Tình huống | Phương án nên thử đầu tiên |
|---|---|
| Tập tham chiếu nhỏ | Brute force |
| Số chiều thấp, vector số, metric phù hợp | KD-tree và brute force để đối chiếu |
| Metric thỏa bất đẳng thức tam giác, KD-tree kém phù hợp | Ball-tree và brute force |
| Dữ liệu nhiều chiều | Brute force làm baseline; cân nhắc giảm chiều hoặc ANN |
| Dữ liệu sparse | Brute force hoặc phương pháp chuyên cho sparse |
| Tập tham chiếu thay đổi liên tục, ít query | Brute force có thể tránh chi phí rebuild |
| Rất nhiều query trên index ổn định | Đo lợi ích xây index trước khi chọn cây/ANN |

Đây là hướng thử nghiệm, không phải quy tắc tuyệt đối. Benchmark thực tế mới quyết định.

## 11. Bài tập tự luyện

**Bài 1 — Chi phí brute force.** Tập tham chiếu có 50.000 điểm, mỗi điểm 20 chiều. Một truy vấn Euclidean cần khoảng bao nhiêu phép tính thành phần chênh lệch để tạo các khoảng cách? Bỏ qua chi phí chọn top-k.

**Bài 2 — Cắt tỉa KD-tree.** Một nút có bounding box với cận dưới khoảng cách từ query là 7. Khoảng cách tới ứng viên thứ k hiện tại là 5. Có cần duyệt nút này không? Giải thích.

**Bài 3 — Cắt tỉa Ball-tree.** Một nút có tâm c, bán kính r = 2 và khoảng cách từ query tới c là 9. Khoảng cách ứng viên thứ k là 6. Tính cận dưới và quyết định có thể bỏ nút hay không.

**Bài 4 — Độ phức tạp.** Vì sao nói KD-tree có truy vấn gần O(log N) không có nghĩa mọi truy vấn đều đạt độ phức tạp đó?

**Bài 5 — Số chiều.** Mô tả hai lý do khiến KD-tree và Ball-tree phải thăm nhiều nút hơn khi số chiều tăng.

**Bài 6 — Chọn phương án.** Bạn có 2 triệu vector embedding 768 chiều và cần hàng nghìn query mỗi giây. Vì sao không nên mặc định chọn KD-tree? Hãy đề xuất baseline và hướng tìm kiếm cần benchmark.

**Bài 7 — Chuẩn hóa.** Một bộ dữ liệu gồm thu nhập (VND) và số lần mua. Vì sao Euclidean distance trên dữ liệu thô có thể gây sai lệch? Quy trình chuẩn hóa đúng cần làm thế nào?

**Bài 8 — Đánh giá ANN.** Exact top-10 là {A, B, C, D, E, F, G, H, I, J}; ANN trả về {A, B, C, D, E, F, G, H, I, K}. Tính recall@10. Nêu thêm hai chỉ số cần đo trước khi triển khai.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Khoảng \(50.000\times20=1.000.000\) phép tính chênh lệch thành phần; Euclidean còn cần bình phương, cộng và căn bậc hai.
2. Không cần duyệt nếu cận dưới 7 lớn hơn khoảng cách ứng viên thứ k là 5; không điểm nào trong hộp có thể cải thiện top-k.
3. Cận dưới \(\max(0,9-2)=7\). Vì 7 > 6, có thể bỏ nút mà vẫn giữ kết quả chính xác.
4. O(log N) mô tả trường hợp thuận lợi với cây cân bằng và cắt tỉa hiệu quả. Nếu nhiều vùng cùng có khả năng chứa láng giềng, cây phải thăm nhiều lá; trường hợp xấu có thể gần O(N).
5. Khoảng cách giữa các điểm có thể tập trung, làm cận dưới kém phân biệt; vùng bounding box/quả cầu có thể chồng lấn hoặc bao phủ lỏng, khiến ít nút bị loại.
6. 768 chiều là không gian cao chiều, KD-tree dễ mất hiệu quả cắt tỉa. Dùng brute force/vectorized exact search làm chuẩn, benchmark ANN như HNSW hoặc index vector chuyên dụng; đo recall@k, latency, throughput và bộ nhớ.
7. Thu nhập có thang đo lớn sẽ chi phối khoảng cách. Fit scaler trên train, áp dụng cùng scaler cho train/reference/query; không fit riêng cho query hoặc trên toàn bộ dữ liệu trước khi chia.
8. Có 9 phần tử giao nhau trên 10 phần tử exact, recall@10 = 0,9. Cần đo latency/throughput và bộ nhớ index; cũng có thể theo dõi chi phí cập nhật.

</details>

## 12. Tổng kết

Brute force tìm láng giềng bằng cách tính khoảng cách tới mọi điểm, đơn giản và chính xác nhưng tốn O(Nd) cho mỗi truy vấn. KD-tree phân vùng theo trục tọa độ và dùng bounding box để cắt nhánh; Ball-tree bao phủ nhóm điểm bằng quả cầu và dùng bất đẳng thức tam giác để loại nút không thể chứa láng giềng tốt hơn.

Hai cấu trúc cây có thể giảm số điểm cần kiểm tra trong dữ liệu có số chiều thấp hoặc vừa và phân bố phù hợp. Khi số chiều tăng, khoảng cách dễ tập trung, vùng giới hạn kém chặt và cây phải thăm nhiều nhánh; brute force vector hóa có thể nhanh hơn. Không có ngưỡng số chiều cố định cho mọi bộ dữ liệu.

Hãy chọn metric đúng, chuẩn hóa nhất quán, đo cả chi phí xây dựng lẫn truy vấn, và đối chiếu kết quả với baseline chính xác. Khi quy mô hoặc độ trễ vượt khả năng của exact search, ANN là lựa chọn có thể thử, nhưng phải đo recall@k cùng latency, throughput và bộ nhớ để hiểu rõ phần đánh đổi.
