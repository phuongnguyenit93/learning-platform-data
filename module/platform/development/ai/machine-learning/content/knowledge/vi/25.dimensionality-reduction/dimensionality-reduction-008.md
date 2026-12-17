# UMAP và đánh giá độ ổn định của trực quan hóa

## Mục tiêu học tập

UMAP (Uniform Manifold Approximation and Projection) là phương pháp giảm chiều phi tuyến thường được dùng để biểu diễn dữ liệu nhiều chiều trên mặt phẳng hoặc không gian ba chiều. Bản đồ UMAP có thể giúp quan sát nhóm điểm, vùng chuyển tiếp và các điểm nằm tách biệt. Tuy nhiên, hình dạng bản đồ phụ thuộc vào dữ liệu, metric, tham số và khởi tạo ngẫu nhiên. Một hình ảnh đẹp từ một lần chạy chưa đủ chứng minh cấu trúc đó đáng tin cậy.

Sau bài học, bạn có thể:

1. Giải thích trực giác UMAP xây dựng đồ thị lân cận trong không gian gốc rồi tối ưu một embedding có số chiều thấp.
2. Mô tả vai trò của n_neighbors, min_dist, spread, metric, n_components và random seed.
3. Phân biệt cấu trúc cục bộ với cấu trúc toàn cục mà bản đồ UMAP thể hiện.
4. Thiết kế thí nghiệm kiểm tra độ ổn định khi thay đổi seed, tham số và mẫu dữ liệu.
5. Đánh giá khả năng giữ lân cận bằng trustworthiness, continuity và k-nearest-neighbor overlap.
6. So sánh tọa độ embedding qua Procrustes alignment khi các lần chạy dùng cùng điểm.
7. Dùng fit_transform và transform đúng mục đích, đồng thời tránh leakage khi trực quan hóa phục vụ một pipeline dự đoán.
8. Diễn giải kết quả mà không nhầm khoảng cách trên hình với khoảng cách thật trong không gian đặc trưng.

Bài thuộc chương **Giảm chiều** trong module **AI_MACHINE_LEARNING**. Giảm chiều chuyển dữ liệu từ không gian nhiều đặc trưng sang không gian ít chiều để trực quan hóa, khám phá cấu trúc hoặc hỗ trợ bước phân tích tiếp theo. UMAP là một phương pháp phi tuyến; việc đánh giá cần xem cả chất lượng giữ lân cận lẫn mức độ ổn định của bản đồ.

## 1. UMAP giải quyết bài toán gì?

Một bộ dữ liệu có thể có hàng chục, hàng trăm hoặc hàng nghìn đặc trưng. Ta khó quan sát trực tiếp cấu trúc của nó. UMAP tìm cách đặt mỗi mẫu x_i thành một điểm z_i trong không gian thấp chiều, thường là 2D hoặc 3D:

\[
f:\mathbb{R}^{D}\rightarrow\mathbb{R}^{d},
\qquad d\ll D.
\]

Mục tiêu là giữ lại một phần quan hệ lân cận quan trọng của dữ liệu gốc. Nếu hai mẫu là hàng xóm gần nhau trong không gian đặc trưng, UMAP cố gắng đặt chúng gần nhau trong embedding.

UMAP thường được dùng để:

- Khám phá nhóm tiềm ẩn trong dữ liệu chưa có nhãn.
- Quan sát sự liên tục giữa các trạng thái hoặc phân khúc.
- Tìm điểm bất thường để điều tra thêm.
- Trực quan hóa vector văn bản, ảnh, biểu diễn học được hoặc dữ liệu sinh học.
- Quan sát ảnh hưởng của đặc trưng hoặc bước tiền xử lý.

UMAP không tự xác nhận một nhóm là một lớp thật, cũng không tự chứng minh nguyên nhân khiến các điểm gần nhau. Bản đồ là một phép biểu diễn có mất mát thông tin.

## 2. Trực giác thuật toán: từ lân cận đến embedding

UMAP có thể được hiểu qua hai giai đoạn chính:

1. Xây dựng một biểu diễn đồ thị mờ (fuzzy graph) mô tả mức độ liên kết giữa các điểm trong không gian gốc.
2. Tìm tọa độ thấp chiều sao cho đồ thị trong embedding giữ được các liên kết quan trọng của đồ thị ban đầu.

### 2.1. Tìm k láng giềng trong không gian gốc

Với mỗi điểm x_i, UMAP tìm các láng giềng gần theo metric đã chọn. Khoảng cách có thể là Euclidean, cosine, Manhattan hoặc metric khác được thư viện hỗ trợ.

Khoảng cách tuyệt đối không phải lúc nào cũng so sánh trực tiếp được giữa các vùng dữ liệu. UMAP ước lượng một offset cục bộ rho_i và một scale sigma_i để chuyển khoảng cách thành mức độ liên kết mềm:

\[
p_{j|i}=
\exp\left(
-\frac{\max(0,d(x_i,x_j)-\rho_i)}{\sigma_i}
\right).
\]

Trong đó:

- d(x_i,x_j) là khoảng cách trong không gian gốc.
- rho_i phản ánh khoảng cách đến láng giềng gần theo cấu hình local connectivity.
- sigma_i điều chỉnh scale cục bộ để đồ thị có mật độ liên kết phù hợp.

Đây là công thức trực giác cho xác suất liên kết có hướng; chi tiết triển khai có thêm bước tìm rho/sigma và xấp xỉ láng giềng.

### 2.2. Tạo đồ thị mờ không hướng

Mỗi điểm có một tập láng giềng có hướng riêng. UMAP kết hợp liên kết i đến j và j đến i bằng fuzzy union:

\[
\boxed{
p_{ij}=p_{j|i}+p_{i|j}-p_{j|i}p_{i|j}.
}
\]

Giá trị p_ij nằm trong [0,1] và biểu diễn mức độ hai điểm được xem là liên kết trong đồ thị. Liên kết mạnh có nghĩa cặp điểm là hàng xóm đáng chú ý theo cấu trúc cục bộ mà UMAP xây dựng.

### 2.3. Đặt điểm trong không gian thấp chiều

UMAP tìm tọa độ z_i sao cho các cặp có liên kết mạnh trong đồ thị gốc có xu hướng gần nhau trong embedding. Mức độ liên kết trong không gian thấp chiều thường được mô hình hóa bằng hàm:

\[
\boxed{
q_{ij}=
\frac{1}{1+a\lVert z_i-z_j\rVert^{2b}}.
}
\]

Các hằng số a và b được xác định từ tham số min_dist và spread thông qua đường cong mục tiêu. Thuật toán tối ưu một mục tiêu cross-entropy giữa fuzzy graph ở không gian gốc và biểu diễn ở không gian thấp chiều, sử dụng lấy mẫu cạnh và negative sampling để tính toán hiệu quả.

Không cần ghi nhớ toàn bộ chi tiết tối ưu để sử dụng UMAP, nhưng cần hiểu một điểm: embedding được xây từ quan hệ lân cận và mục tiêu tối ưu, chứ không phải phép chiếu tuyến tính bảo toàn mọi khoảng cách.

## 3. Các tham số quan trọng

### 3.1. n_neighbors

n_neighbors quy định số láng giềng dùng để xây dựng cấu trúc cục bộ của mỗi điểm.

- Giá trị nhỏ nhấn mạnh cấu trúc rất cục bộ; có thể làm xuất hiện nhiều nhóm nhỏ hoặc chi tiết địa phương.
- Giá trị lớn hơn xét vùng lân cận rộng hơn; thường tạo biểu diễn mượt hơn và có thể giữ nhiều cấu trúc trung hạn hơn.
- Giá trị quá nhỏ có thể làm bản đồ nhạy với nhiễu hoặc thay đổi mẫu.
- Giá trị quá lớn có thể làm mờ các nhóm nhỏ hoặc cấu trúc cục bộ.

Đây không phải số cụm mà thuật toán sẽ tạo. n_neighbors=15 không có nghĩa dữ liệu sẽ có 15 cụm.

### 3.2. min_dist

min_dist điều khiển khoảng cách tối thiểu hiệu dụng trong đường cong mục tiêu ở không gian embedding, ảnh hưởng mức độ các điểm có thể được đặt sát nhau. Đây không phải ràng buộc cứng bảo đảm mọi cặp điểm cách nhau ít nhất một khoảng cố định:

- Giá trị nhỏ cho phép các điểm trong một vùng tập trung chặt hơn; nhóm có thể trông compact.
- Giá trị lớn hơn khuyến khích embedding phân bố rộng và ít dồn điểm hơn.

min_dist không phải ngưỡng khoảng cách trong dữ liệu gốc, cũng không trực tiếp quyết định số cụm. Một bản đồ có các đảo tách biệt khi min_dist nhỏ không chứng minh các nhóm đó là cụm tự nhiên.

### 3.3. spread

spread điều chỉnh quy mô tổng thể của phân bố điểm trong embedding và tương tác với min_dist. Khi tăng spread, các điểm có thể trải rộng hơn; cần điều chỉnh cùng min_dist thay vì diễn giải riêng lẻ.

### 3.4. metric

metric xác định cách đo lân cận trong không gian gốc. Đây là lựa chọn có ảnh hưởng lớn vì đồ thị đầu vào được xây từ khoảng cách:

| Dữ liệu | Metric có thể thử | Lưu ý |
| --- | --- | --- |
| Biến số liên tục đã scale | Euclidean | Nhạy với thang đo và ngoại lệ |
| Vector TF-IDF hoặc vector hướng | Cosine | Phù hợp khi hướng quan trọng hơn độ lớn |
| Dữ liệu đếm hoặc sai khác theo trục | Manhattan | Vẫn chịu ảnh hưởng của đơn vị |
| Dữ liệu tương quan | Correlation distance | Cần xem cách xử lý vector hằng/không xác định |
| Dữ liệu hỗn hợp | Metric chuyên biệt hoặc biểu diễn đã thiết kế | Không mã hóa danh mục tùy ý rồi dùng Euclidean |

Với biến số có đơn vị khác nhau, hãy xem xét chuẩn hóa trước khi dùng Euclidean hoặc Manhattan. Với văn bản sparse, cosine thường là baseline hợp lý. Metric phải phản ánh ý nghĩa gần nhau của bài toán.

### 3.5. n_components

n_components là số chiều của embedding:

- 2 chiều phù hợp để vẽ bản đồ phẳng.
- 3 chiều có thể dùng cho trực quan hóa tương tác.
- Số chiều cao hơn có thể hữu ích cho bước phân tích hoặc mô hình tiếp theo, nhưng không còn là bản đồ trực quan 2D.

Giảm xuống 2D thường làm mất thông tin nhiều hơn so với embedding 5D hoặc 10D. Không nên so sánh trực tiếp chất lượng embedding có số chiều khác nhau mà không ghi rõ mục tiêu.

### 3.6. Khởi tạo và tính ngẫu nhiên

UMAP có thể dùng init="spectral" hoặc init="random":

- Spectral initialization dùng cấu trúc đồ thị để tạo điểm bắt đầu có tổ chức.
- Random initialization bắt đầu từ vị trí ngẫu nhiên.

Thuật toán tối ưu có thành phần ngẫu nhiên như thứ tự cập nhật và negative sampling. Đổi random_state có thể làm tọa độ và một phần cấu trúc thay đổi.

Đặt random_state giúp dễ tái lập trong cùng môi trường. Tuy nhiên, kết quả vẫn có thể khác giữa phiên bản thư viện, hệ thống tính toán hoặc cấu hình song song. Trong umap-learn, đặt seed thường khiến quá trình chạy ít song song hơn để ưu tiên tính tái lập; cần cân nhắc thời gian chạy.

### 3.7. Một số tham số khác

| Tham số | Vai trò |
| --- | --- |
| n_epochs | Số vòng tối ưu embedding; ảnh hưởng thời gian và mức hội tụ |
| learning_rate | Tốc độ cập nhật tọa độ trong tối ưu |
| negative_sample_rate | Số negative samples tương đối cho mỗi cạnh dương |
| repulsion_strength | Cường độ lực đẩy trong tối ưu |
| local_connectivity | Điều chỉnh số láng giềng gần được xem là liên kết cục bộ chắc chắn |
| set_op_mix_ratio | Cân bằng cách kết hợp fuzzy union/intersection khi tạo đồ thị |

Không nên tinh chỉnh đồng thời mọi tham số. Bắt đầu với cấu hình hợp lý, sau đó thay một nhóm tham số có ý nghĩa và ghi lại kết quả.

## 4. UMAP giữ được gì và có thể làm sai lệch điều gì?

### 4.1. Cấu trúc cục bộ thường được ưu tiên

UMAP được thiết kế để giữ cấu trúc lân cận. Các điểm gần nhau trong không gian gốc có xu hướng gần nhau trong embedding. Đây là lý do UMAP hữu ích khi khám phá nhóm cục bộ và các vùng chuyển tiếp.

Tuy nhiên, không phải mọi láng giềng đều được giữ nguyên, và mức độ giữ phụ thuộc vào n_neighbors, metric, mật độ dữ liệu và số chiều đầu ra.

### 4.2. Khoảng cách toàn cục không được bảo toàn đầy đủ

Khoảng cách giữa hai cụm trên bản đồ 2D không nhất thiết phản ánh chính xác khoảng cách giữa chúng trong không gian gốc. Một cụm nằm xa cụm khác trên hình không có nghĩa chúng khác biệt đúng theo tỷ lệ đó trong dữ liệu ban đầu.

Tương tự:

- Diện tích của một cụm trên bản đồ không phải ước lượng trực tiếp số lượng hoặc mật độ trong không gian gốc.
- Hình dạng kéo dài, cong hoặc chia đảo có thể do embedding và tham số.
- Hai cụm tách rời trên hình không nhất thiết có ranh giới tự nhiên rõ ràng trong dữ liệu gốc.
- Các điểm nằm giữa hai vùng có thể biểu diễn chuyển tiếp, nhưng cũng có thể do chiếu chiều thấp.

UMAP có biến thể như densMAP nhằm đưa thêm thông tin về mật độ vào embedding, nhưng ngay cả khi dùng biến thể này, bản đồ vẫn cần được đánh giá và không nên diễn giải mọi khoảng cách như khoảng cách vật lý ban đầu.

### 4.3. Trực quan hóa không phải kiểm định cụm

Nếu mục tiêu là tìm cụm, hãy chạy thuật toán phân cụm trên không gian đặc trưng phù hợp hoặc đánh giá cấu trúc ở không gian gốc. Không nên nhìn các đảo trên UMAP rồi tự động gán chúng thành nhãn cụm thật.

Nếu có nhãn thật, có thể tô màu embedding theo nhãn để khám phá sự phân tách, nhưng cần tách rõ:

- UMAP không giám sát: không dùng nhãn khi xây embedding.
- UMAP có giám sát: nhãn tham gia vào việc xây đồ thị hoặc tối ưu; sự phân tách theo màu không còn là bằng chứng độc lập về khả năng phân lớp.

## 5. Độ ổn định của trực quan hóa là gì?

Một embedding ổn định khi những quan hệ quan trọng mà ta muốn diễn giải vẫn tương tự qua các lần chạy hợp lý khác nhau. Tọa độ tuyệt đối không phải tiêu chí duy nhất.

Ví dụ, cùng một cấu trúc có thể được xoay 90 độ, phản chiếu hoặc tịnh tiến mà không làm thay đổi quan hệ lân cận. Vì vậy, so sánh trực tiếp tọa độ x/y giữa hai lần chạy có thể kết luận sai rằng embedding hoàn toàn khác nhau.

Nên kiểm tra nhiều cấp:

1. **Ổn định hình học sau căn chỉnh:** sau khi loại bỏ phép quay, phản chiếu, tịnh tiến và scale, các điểm có nằm gần vị trí tương ứng không?
2. **Ổn định lân cận:** các điểm có giữ cùng tập hàng xóm trong embedding không?
3. **Giữ cấu trúc gốc:** hàng xóm trong không gian đặc trưng có còn gần nhau trong embedding không?
4. **Ổn định theo vùng:** nhóm nhỏ, điểm biên và vùng chuyển tiếp có thay đổi mạnh không?
5. **Ổn định theo lấy mẫu:** nếu fit trên mẫu con rồi đặt cùng tập tham chiếu vào embedding, bản đồ có còn thể hiện cấu trúc tương tự?

## 6. Thiết kế thí nghiệm kiểm tra stability

### 6.1. Lặp lại theo random seed

Giữ nguyên dữ liệu và tham số, chạy UMAP nhiều lần với các seed khác nhau. Cách này đo ảnh hưởng của khởi tạo và thành phần ngẫu nhiên trong tối ưu.

Nên giữ cố định:

- Dữ liệu và thứ tự dòng.
- Cách tiền xử lý và metric.
- n_neighbors, min_dist, spread, n_components.
- Số epoch và các tham số khác.

Chỉ đổi random_state. Sau đó so sánh embedding trên cùng tập điểm bằng kNN overlap và Procrustes disparity.

### 6.2. Lặp lại theo tham số

Thay đổi từng tham số trong một khoảng hợp lý:

- n_neighbors: ví dụ 10, 15, 30, 50.
- min_dist: ví dụ 0,0; 0,1; 0,3; 0,5.
- metric: Euclidean so với cosine nếu cả hai có ý nghĩa cho dữ liệu.
- init: spectral so với random.

Không nhất thiết dùng các giá trị ví dụ này cho mọi bộ dữ liệu. Hãy chọn phạm vi dựa trên số mẫu, số chiều, mật độ và mục tiêu trực quan hóa.

So sánh embedding trên cùng tập quan sát. Nếu thay đổi n_neighbors làm cấu trúc cục bộ đổi mạnh, cần xem liệu dữ liệu có nhiều thang cấu trúc hay tham số đang quá nhạy.

### 6.3. Lặp lại theo mẫu dữ liệu

Tạo nhiều mẫu con từ tập phát triển, fit UMAP trên mỗi mẫu con, rồi dùng transform để đưa cùng tập tham chiếu vào từng embedding. Cách này giúp so sánh vị trí của cùng một nhóm điểm qua nhiều lần fit.

Một thiết kế:

1. Chia dữ liệu thành tập phát triển và tập tham chiếu chung.
2. Lấy 80% tập phát triển không hoàn lại cho mỗi lần lặp.
3. Fit preprocessing trên mẫu con đó.
4. Fit UMAP trên dữ liệu đã xử lý của mẫu con.
5. Dùng cùng preprocessing và UMAP mapper để transform tập tham chiếu.
6. So sánh embedding của tập tham chiếu giữa các lần lặp.

transform đặt điểm mới vào hệ tọa độ của mapper đã fit; nó không tối ưu lại toàn bộ embedding như fit_transform. Vì vậy, thí nghiệm này đo độ ổn định của quy trình fit trên mẫu con và mở rộng sang điểm tham chiếu.

### 6.4. Lấy mẫu có cấu trúc

Nếu dữ liệu có nhóm khách hàng, bệnh nhân, thiết bị hoặc thời gian, lấy mẫu ngẫu nhiên theo từng dòng có thể làm rò rỉ hoặc làm sai cấu trúc. Hãy dùng group/time split phù hợp với câu hỏi:

- Lấy mẫu theo thực thể để xem embedding có ổn định giữa các nhóm độc lập.
- Lấy mẫu theo thời gian để kiểm tra cấu trúc khi phân phối thay đổi.
- Giữ tỷ lệ phân khúc quan trọng nếu cần so sánh công bằng, nhưng ghi rõ cách stratify.

## 7. Các chỉ số đánh giá embedding

Không có một chỉ số duy nhất bao quát mọi yêu cầu. Có thể kết hợp trustworthiness, continuity, kNN overlap và Procrustes.

### 7.1. Trustworthiness

Trustworthiness đo mức độ embedding đưa vào các láng giềng giả: những điểm gần nhau trong không gian thấp chiều nhưng không gần nhau trong không gian gốc.

Giá trị thường nằm trong [0,1]; càng gần 1 càng ít láng giềng giả theo định nghĩa và k đã chọn.

Với U là tập điểm nằm trong k láng giềng của điểm i ở embedding nhưng không nằm trong k láng giềng ở không gian gốc, trustworthiness phạt các điểm đó theo thứ hạng của chúng trong không gian gốc:

\[
T(k)=1-
\frac{2}{n k(2n-3k-1)}
\sum_{i=1}^{n}
\sum_{j\in U_i^{(k)}}(r(i,j)-k).
\]

Trong đó r(i,j) là thứ hạng của j trong danh sách láng giềng của i ở không gian gốc. Nếu embedding tạo ra nhiều hàng xóm giả vốn ở xa trong dữ liệu gốc, trustworthiness giảm.

### 7.2. Continuity

Continuity đo chiều ngược lại: các láng giềng thật trong không gian gốc có bị embedding đẩy ra xa hay không. Chỉ số này phạt các điểm là hàng xóm trong không gian gốc nhưng không còn nằm trong k láng giềng của embedding.

Trustworthiness và continuity bổ sung cho nhau:

- Trustworthiness: embedding có tạo thêm hàng xóm giả không?
- Continuity: embedding có làm mất hàng xóm thật không?

Không phải mọi thư viện đều cung cấp continuity sẵn. Có thể tự tính dựa trên thứ hạng láng giềng, hoặc dùng kNN overlap như một phép đo dễ triển khai.

### 7.3. k-nearest-neighbor overlap

Với mỗi điểm i, gọi N_X^k(i) là tập k láng giềng trong không gian gốc và N_Z^k(i) là tập k láng giềng trong embedding. Có thể tính Jaccard:

\[
\boxed{
O_k(i)=
\frac{|N_X^k(i)\cap N_Z^k(i)|}
{|N_X^k(i)\cup N_Z^k(i)|}.
}
\]

Lấy trung bình trên các điểm để có điểm overlap tổng thể:

\[
\operatorname{Overlap@k}
=\frac1n\sum_{i=1}^{n}O_k(i).
\]

Overlap càng cao thì embedding càng giữ nhiều láng giềng ban đầu. Cần tính trên cùng điểm và cùng quy tắc metric/k; k phải nhỏ hơn số điểm để mỗi điểm có đủ láng giềng.

Đối với stability giữa hai embedding, thay N_X và N_Z bằng hai tập láng giềng trong hai lần chạy. Khi đó, chỉ số cho biết hai bản đồ có giữ cùng các hàng xóm hay không.

### 7.4. Procrustes alignment

Hai embedding có thể khác tọa độ chỉ vì một phép quay, phản chiếu, tịnh tiến hoặc scale. Procrustes alignment tìm phép biến đổi tương tự để căn chỉnh hai tập tọa độ trên cùng điểm:

\[
\min_{s,R,t}\left\|
Z_1-(sZ_2R+\mathbf{1}t^\top)
\right\|_F^2.
\]

Trong đó s là scale, R là ma trận trực giao và t là vector tịnh tiến. Sau căn chỉnh, disparity càng nhỏ thì hai embedding càng giống nhau theo hình học sau khi bỏ qua các phép biến đổi đó.

Procrustes cần:

- Cùng tập điểm và cùng thứ tự dòng ở hai embedding.
- Số chiều embedding bằng nhau.
- Có đủ điểm tham chiếu để phép căn chỉnh có ý nghĩa.

Disparity nhạy với outlier và có thể che giấu khác biệt cục bộ. Vì vậy, nên báo cùng kNN overlap hoặc trustworthiness.

### 7.5. So sánh các chỉ số

| Chỉ số | Đo điều gì? | Câu hỏi |
| --- | --- | --- |
| Trustworthiness | Hàng xóm giả trong embedding | Bản đồ có đặt gần những điểm vốn xa nhau không? |
| Continuity | Hàng xóm thật bị mất | Bản đồ có đẩy xa những điểm vốn gần nhau không? |
| kNN overlap | Mức giao tập hàng xóm | Các quan hệ cục bộ có được giữ không? |
| Procrustes disparity | Khác biệt tọa độ sau căn chỉnh | Hình dạng embedding có giống nhau sau khi loại bỏ xoay/tịnh tiến/scale? |
| Spearman distance correlation | Tương quan thứ hạng khoảng cách | Quan hệ khoảng cách toàn cục có tương đồng đến mức nào? |

UMAP ưu tiên cấu trúc lân cận; vì vậy, không nên dùng tương quan khoảng cách toàn cục làm tiêu chí duy nhất.

## 8. Thực hành với umap-learn và scikit-learn

Ví dụ dùng thư viện umap-learn. Giả sử X là DataFrame hoặc ma trận số đã xử lý missing values và có các đặc trưng phù hợp với metric đã chọn.

### 8.1. Tạo embedding baseline

```python
import umap
import matplotlib.pyplot as plt

from sklearn.preprocessing import StandardScaler

X_scaled = StandardScaler().fit_transform(X)

reducer = umap.UMAP(
    n_neighbors=15,
    min_dist=0.1,
    n_components=2,
    metric="euclidean",
    init="spectral",
    random_state=42,
)

embedding = reducer.fit_transform(X_scaled)

plt.scatter(
    embedding[:, 0],
    embedding[:, 1],
    s=8,
    alpha=0.7,
)
plt.xlabel("UMAP 1")
plt.ylabel("UMAP 2")
plt.title("UMAP embedding")
plt.show()
```

Đoạn mã trên là ví dụ khám phá toàn bộ X. Nếu embedding được dùng trong đánh giá mô hình dự đoán, preprocessing và UMAP phải được fit trên train rồi transform validation/test. Không fit scaler trên toàn bộ dữ liệu trước khi chia nếu mục tiêu là đánh giá khả năng tổng quát hóa. Với TF-IDF sparse, không dùng StandardScaler mặc định có mean-centering; thường giữ sparse representation và chọn cosine.

### 8.2. Đánh giá trustworthiness

scikit-learn cung cấp trustworthiness để đo mức độ embedding tạo ra hàng xóm giả:

```python
from sklearn.manifold import trustworthiness

k = 10
trust = trustworthiness(
    X_scaled,
    embedding,
    n_neighbors=k,
    metric="euclidean",
)

print(f"Trustworthiness@{k}: {trust:.4f}")
```

Chọn k nhỏ hơn n/2 theo điều kiện của hàm và phù hợp với quy mô dữ liệu. Trustworthiness cao không bảo đảm mọi cấu trúc toàn cục được giữ; hãy kết hợp với continuity hoặc kNN overlap.

### 8.3. So sánh nhiều seed bằng kNN overlap và Procrustes

Ví dụ dưới đây fit UMAP nhiều lần trên cùng X_scaled, sau đó so sánh các embedding:

```python
import numpy as np
import umap
from itertools import combinations
from scipy.spatial import procrustes
from sklearn.neighbors import NearestNeighbors
from sklearn.manifold import trustworthiness


def knn_sets(Z, k):
    model = NearestNeighbors(n_neighbors=k + 1)
    model.fit(Z)
    indices = model.kneighbors(Z, return_distance=False)
    return [
        set([j for j in row if j != i][:k])
        for i, row in enumerate(indices)
    ]


def mean_knn_jaccard(Z_a, Z_b, k=10):
    neighbors_a = knn_sets(Z_a, k)
    neighbors_b = knn_sets(Z_b, k)
    scores = []

    for set_a, set_b in zip(neighbors_a, neighbors_b):
        union = set_a | set_b
        scores.append(
            len(set_a & set_b) / len(union) if union else 1.0
        )

    return float(np.mean(scores))


seeds = [11, 22, 33, 44, 55]
embeddings = []
trust_scores = []

for seed in seeds:
    model = umap.UMAP(
        n_neighbors=15,
        min_dist=0.1,
        n_components=2,
        metric="euclidean",
        random_state=seed,
        n_jobs=1,
    )
    Z = model.fit_transform(X_scaled)
    embeddings.append(Z)
    trust_scores.append(
        trustworthiness(X_scaled, Z, n_neighbors=10)
    )

overlap_scores = []
procrustes_scores = []

for i, j in combinations(range(len(embeddings)), 2):
    overlap_scores.append(
        mean_knn_jaccard(embeddings[i], embeddings[j], k=10)
    )
    _, _, disparity = procrustes(embeddings[i], embeddings[j])
    procrustes_scores.append(disparity)

print("Mean trustworthiness:", np.mean(trust_scores))
print("Median kNN overlap:", np.median(overlap_scores))
print("Median Procrustes disparity:", np.median(procrustes_scores))
```

n_jobs=1 giúp tránh một phần bất định do thực thi song song khi cần kiểm tra tính tái lập. Thời gian chạy có thể tăng. Procrustes ở đây so sánh cùng toàn bộ dòng theo đúng thứ tự; nếu hai embedding không có cùng điểm, cần căn chỉnh trên tập điểm giao hoặc tập tham chiếu chung.

### 8.4. Kiểm tra stability qua subsampling và transform

Khi muốn kiểm tra ảnh hưởng của mẫu huấn luyện, giữ một tập tham chiếu chung. Mỗi lần fit UMAP trên một mẫu con của tập phát triển rồi transform cùng tập tham chiếu:

```python
import numpy as np
import umap
from itertools import combinations

from sklearn.model_selection import train_test_split
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler


# X là DataFrame số, đã xử lý missing values.
def knn_sets(Z, k):
    model = NearestNeighbors(n_neighbors=k + 1)
    model.fit(Z)
    indices = model.kneighbors(Z, return_distance=False)
    return [
        set([j for j in row if j != i][:k])
        for i, row in enumerate(indices)
    ]


def mean_knn_jaccard(Z_a, Z_b, k=10):
    neighbors_a = knn_sets(Z_a, k)
    neighbors_b = knn_sets(Z_b, k)
    scores = []
    for set_a, set_b in zip(neighbors_a, neighbors_b):
        union = set_a | set_b
        scores.append(
            len(set_a & set_b) / len(union) if union else 1.0
        )
    return float(np.mean(scores))


X_dev, X_reference = train_test_split(
    X,
    test_size=0.25,
    random_state=42,
)

reference_embeddings = []

for seed in [11, 22, 33, 44, 55]:
    rng = np.random.default_rng(seed)
    sample_size = int(0.8 * len(X_dev))
    indices = rng.choice(
        len(X_dev),
        size=sample_size,
        replace=False,
    )

    scaler = StandardScaler()
    X_sample_scaled = scaler.fit_transform(X_dev.iloc[indices])
    X_reference_scaled = scaler.transform(X_reference)

    reducer = umap.UMAP(
        n_neighbors=15,
        min_dist=0.1,
        n_components=2,
        metric="euclidean",
        random_state=seed,
        transform_seed=42,
        n_jobs=1,
    )

    reducer.fit(X_sample_scaled)
    Z_reference = reducer.transform(X_reference_scaled)
    reference_embeddings.append(Z_reference)

subsample_overlap = [
    mean_knn_jaccard(
        reference_embeddings[i],
        reference_embeddings[j],
        k=10,
    )
    for i, j in combinations(range(len(reference_embeddings)), 2)
]

print("Median reference kNN overlap:", np.median(subsample_overlap))
```

Ví dụ giả định X là DataFrame để dùng iloc. Nếu X là NumPy array, thay bằng cách lập chỉ số tương ứng. Mỗi lần scaler được fit trên mẫu con; do đó thí nghiệm đo độ ổn định của toàn bộ quy trình tiền xử lý + UMAP khi dữ liệu fit thay đổi. Tất cả embedding tham chiếu có cùng số dòng và cùng thứ tự, nên có thể so sánh bằng kNN overlap hoặc Procrustes.

transform không tương đương fit lại toàn bộ tập hợp điểm. Nó đặt các điểm tham chiếu vào embedding của mapper đã fit. Vì vậy, hãy diễn giải kết quả như độ ổn định của quy trình mở rộng sang điểm mới, không phải phép so sánh hai lần tối ưu toàn cục trên cùng tập.

## 9. Diễn giải stability theo từng nguồn biến động

### 9.1. Seed khác nhau nhưng kNN overlap cao

Nếu tọa độ hai bản đồ khác nhau nhưng Procrustes disparity thấp và kNN overlap cao, cấu trúc lân cận có thể ổn định; khác biệt chủ yếu do xoay, phản chiếu, tịnh tiến hoặc scale.

Nếu Procrustes disparity cao nhưng kNN overlap vẫn cao, có thể hình dạng toàn cục khác nhau trong khi quan hệ cục bộ được giữ. Điều này phù hợp với mục tiêu local của UMAP; cần tránh diễn giải khoảng cách giữa các vùng như một đại lượng ổn định.

### 9.2. Trustworthiness cao nhưng stability thấp

Mỗi lần chạy có thể giữ tốt lân cận từ không gian gốc (trustworthiness cao), nhưng các lần chạy lại đặt những nhóm ở vị trí tương đối khác nhau. Điều này cho thấy từng embedding riêng lẻ giữ local neighbors tốt, nhưng bản đồ toàn cục chưa ổn định.

### 9.3. Stability cao nhưng trustworthiness thấp

Các lần chạy có thể lặp lại cùng một embedding, nhưng embedding đó vẫn tạo nhiều hàng xóm giả so với dữ liệu gốc. Tính tái lập không chứng minh embedding giữ đúng cấu trúc dữ liệu.

### 9.4. Tham số làm thay đổi bản đồ

Nếu tăng n_neighbors làm các vùng nhỏ nhập lại, có thể UMAP đang chuyển từ nhấn mạnh cấu trúc rất cục bộ sang lân cận rộng hơn. Nếu giảm min_dist làm nhóm trông chặt hơn, điều đó phản ánh cách bố trí trong không gian thấp chiều; không đủ để kết luận nhóm thật sự đồng nhất hơn.

### 9.5. Dùng bảng kết quả thay cho một hình duy nhất

Nên lưu cho mỗi lần chạy:

- Phiên bản UMAP và các thư viện phụ thuộc.
- Dữ liệu/ID của điểm và thứ tự dòng.
- Preprocessing, metric và các tham số.
- Seed, số epoch, thời gian chạy.
- Trustworthiness và kNN overlap.
- Procrustes disparity nếu có cùng tập điểm.
- Số nhóm quan sát được và các điểm/nhóm thay đổi mạnh.

Điều này giúp tái lập và giải thích vì sao một cấu hình được chọn.

## 10. Lỗi thường gặp khi đọc bản đồ UMAP

| Lỗi | Vì sao dễ sai? | Cách diễn giải tốt hơn |
| --- | --- | --- |
| Xem mỗi đảo là một cụm thật | Embedding có thể tạo khoảng trống hoặc tách vùng do tối ưu | Chạy clustering và kiểm tra ở không gian gốc |
| Xem khoảng cách giữa hai đảo là khoảng cách gốc | UMAP không bảo toàn đầy đủ cấu trúc toàn cục | Dùng metric ở không gian gốc để định lượng |
| So tọa độ x/y giữa hai seed | Bản đồ có thể xoay, phản chiếu, tịnh tiến hoặc scale | Căn chỉnh Procrustes và so kNN |
| Chỉ xem một random seed | Không biết bản đồ nhạy với khởi tạo đến đâu | Lặp nhiều seed và báo phân phối |
| Tăng n_neighbors với kỳ vọng tăng số cụm | Tham số điều chỉnh thang lân cận, không phải số cụm | Đánh giá nhiều giá trị và quan sát local/global structure |
| Giảm min_dist rồi kết luận cụm chặt hơn trong dữ liệu gốc | min_dist điều khiển bố trí embedding | Kiểm tra khoảng cách và mật độ trong không gian gốc |
| So sánh embedding trên các tập điểm khác nhau | Không có đối tượng chung để so tọa độ/láng giềng | Dùng cùng điểm tham chiếu hoặc intersection |
| Chỉ báo trustworthiness | Bỏ qua hàng xóm thật bị mất và stability giữa lần chạy | Kết hợp continuity/kNN overlap/Procrustes |
| Fit scaler trên toàn bộ dữ liệu trước split | Leakage khi embedding phục vụ đánh giá dự đoán | Fit preprocessing trên train trong pipeline |
| Dùng nhãn test cho supervised UMAP | Thông tin test đã tham gia tạo embedding | Chỉ dùng nhãn train và đánh giá trên test độc lập |
| Xem bản đồ 2D là đặc trưng không mất mát | Giảm chiều làm mất thông tin | Không thay thế kiểm tra trên đặc trưng gốc |

## 11. Quy trình đề xuất cho một nghiên cứu UMAP

1. **Xác định mục đích:** khám phá dữ liệu, trực quan hóa nhãn, kiểm tra drift hay tạo đặc trưng cho mô hình khác?
2. **Chọn đơn vị quan sát và đặc trưng:** bỏ ID thuần túy, xử lý missing và mã hóa danh mục có ý nghĩa.
3. **Chọn metric:** bảo đảm metric phản ánh khái niệm tương tự và xử lý thang đo phù hợp.
4. **Tạo baseline:** bắt đầu với một cấu hình UMAP hợp lý và lưu phiên bản/seed.
5. **Kiểm tra giữ lân cận:** tính trustworthiness, continuity hoặc kNN overlap ở vài giá trị k.
6. **Kiểm tra seed:** lặp nhiều random state và so sánh trên cùng điểm.
7. **Kiểm tra tham số:** thay n_neighbors, min_dist, metric hoặc init từng nhóm có kiểm soát.
8. **Kiểm tra sampling:** fit trên nhiều mẫu con và transform cùng tập tham chiếu.
9. **Diễn giải trong không gian gốc:** kiểm tra profile đặc trưng, khoảng cách gốc, mật độ và nhãn nếu có.
10. **Lưu kết quả:** ghi cấu hình, chỉ số, seed, thời gian và giới hạn diễn giải.

Nếu mục tiêu là trực quan hóa để ra quyết định nghiệp vụ, nên kiểm tra thêm độ ổn định theo thời gian và phân khúc. Nếu mục tiêu là giảm chiều trong pipeline dự đoán, phải đánh giá tác động của UMAP đến metric dự đoán bằng split/CV phù hợp; một embedding nhìn đẹp không đồng nghĩa mô hình dự đoán tốt hơn.

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Vai trò tham số

Một nhóm dùng UMAP với n_neighbors=10, min_dist=0.05, n_components=2.

1. n_neighbors ảnh hưởng cấu trúc nào?
2. min_dist ảnh hưởng cách bố trí điểm ra sao?
3. Vì sao không thể suy ra dữ liệu có đúng 10 cụm?
4. Nếu muốn quan sát cấu trúc rộng hơn, bạn sẽ thử điều chỉnh tham số nào?

### Bài 2 — Đọc hai bản đồ

Hai lần chạy trên cùng dữ liệu cho kết quả:

- Trustworthiness lần A: 0,97; lần B: 0,96.
- kNN overlap giữa A và B: 0,91.
- Procrustes disparity: 0,04.

Hãy diễn giải các con số. Chúng cho biết điều gì về local neighborhoods và hình dạng sau căn chỉnh? Chúng chưa chứng minh điều gì?

### Bài 3 — Chọn metric

Đề xuất metric ban đầu và cách preprocessing cho:

1. Dữ liệu số gồm tuổi, thu nhập, số giao dịch.
2. Tài liệu được biểu diễn bằng TF-IDF sparse.
3. Vector embedding văn bản đã được chuẩn hóa L2.
4. Dữ liệu có cả số và danh mục nominal.

Giải thích vì sao metric và encoding ảnh hưởng trực tiếp đến đồ thị lân cận.

### Bài 4 — Thiết kế kiểm tra seed và sampling

Bạn có 8.000 bản ghi khách hàng và muốn biết bản đồ UMAP có ổn định không.

Hãy đề xuất:

1. Số seed và cấu hình cố định để đo biến động ngẫu nhiên.
2. Cách tạo mẫu con và tập tham chiếu chung.
3. Chỉ số so sánh giữa các embedding.
4. Thông tin cần lưu để tái lập.

### Bài 5 — Trustworthiness và continuity

Một embedding có trustworthiness cao nhưng continuity thấp.

1. Điều đó có nghĩa gì?
2. Nêu một cách kiểm tra bổ sung.
3. Vì sao chỉ nhìn trustworthiness có thể dẫn tới kết luận thiếu?

### Bài 6 — Diễn giải thận trọng

Một bản đồ UMAP cho thấy ba đảo điểm tách biệt rõ. Nhóm dự án kết luận dữ liệu có ba phân khúc khách hàng và muốn triển khai ba chiến dịch khác nhau.

Hãy liệt kê các kiểm tra cần thực hiện trước khi chấp nhận kết luận: dữ liệu gốc, clustering, stability, profile cụm và tính hữu ích nghiệp vụ.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** n_neighbors điều chỉnh quy mô lân cận dùng để xây đồ thị; min_dist điều chỉnh mức các điểm có thể nằm sát nhau trong embedding. n_neighbors=10 không quy định số cụm. Để xem cấu trúc rộng hơn, thử tăng n_neighbors theo một số mức hợp lý và so sánh stability/giữ lân cận.

**Bài 2.** Cả hai embedding đều có trustworthiness cao, cho thấy ít hàng xóm giả theo k đã chọn. kNN overlap 0,91 cho thấy hai bản đồ giữ phần lớn hàng xóm chung. Procrustes disparity 0,04 cho thấy tọa độ khá giống sau căn chỉnh. Các số này không chứng minh khoảng cách toàn cục, diện tích cụm hoặc số cụm phản ánh chính xác dữ liệu gốc.

**Bài 3.** (1) Euclidean sau scaling cho biến số; xem xét ngoại lệ. (2) Cosine cho TF-IDF sparse. (3) Cosine hoặc Euclidean trên vector đã chuẩn hóa L2; thứ hạng láng giềng có quan hệ đơn điệu trong trường hợp này. (4) Dùng metric cho dữ liệu hỗn hợp hoặc thiết kế encoding/weighting có ý nghĩa; không gán số tùy ý cho nominal. Metric quyết định hàng xóm, nên thay metric có thể thay toàn bộ fuzzy graph.

**Bài 4.** Có thể bắt đầu với 5–10 seed, giữ dữ liệu/tham số/preprocessing cố định. Chia phát triển/tham chiếu, lấy nhiều mẫu con không hoàn lại, fit mapper trên mỗi mẫu và transform cùng reference. So sánh kNN overlap, Procrustes và trustworthiness. Lưu phiên bản thư viện, seed, tham số, preprocessing, ID/thứ tự điểm, số epoch, metric và thời gian.

**Bài 5.** Trustworthiness cao nghĩa embedding ít tạo hàng xóm giả; continuity thấp nghĩa nhiều hàng xóm thật trong không gian gốc bị đẩy ra khỏi k láng giềng trong embedding. Có thể tính kNN overlap hoặc continuity theo rank. Chỉ nhìn trustworthiness không đo được các láng giềng thật bị mất.

**Bài 6.** Kiểm tra metric và preprocessing trong không gian gốc; chạy clustering độc lập trên đặc trưng gốc và đánh giá validity; lặp UMAP qua seed, tham số và subsampling; so profile các nhóm bằng biến gốc; kiểm tra kích thước, độ ổn định theo thời gian, khả năng hành động và tác động của chiến dịch. Ba đảo trên hình chỉ là giả thuyết khám phá, chưa đủ để quyết định ba phân khúc.

</details>

## Tổng kết

- UMAP xây dựng fuzzy graph từ các láng giềng trong không gian gốc rồi tối ưu embedding để giữ các liên kết quan trọng.
- n_neighbors điều chỉnh quy mô lân cận; min_dist và spread ảnh hưởng bố trí điểm; metric quyết định đồ thị gốc; random_state giúp kiểm tra khả năng tái lập.
- UMAP ưu tiên cấu trúc cục bộ và không bảo toàn đầy đủ khoảng cách toàn cục. Đảo điểm trên hình không tự động là cụm thật.
- Đánh giá stability cần lặp seed, perturb tham số và lấy mẫu; so sánh trên cùng tập điểm hoặc cùng tập tham chiếu.
- Trustworthiness đo hàng xóm giả; continuity đo hàng xóm thật bị mất; kNN overlap đo mức giao láng giềng; Procrustes so sánh tọa độ sau căn chỉnh.
- Kết hợp nhiều chỉ số và kiểm tra dữ liệu gốc, profile nhóm, validity và mục tiêu nghiệp vụ. Bản đồ ổn định chưa chắc có ý nghĩa, và bản đồ đẹp chưa chắc giữ đúng cấu trúc.

Một bản đồ UMAP đáng tin cậy là bản đồ mà các quan hệ cần diễn giải được giữ đủ tốt và vẫn xuất hiện qua những thay đổi hợp lý của dữ liệu, seed và tham số. Hãy dùng trực quan hóa để đặt giả thuyết, rồi kiểm tra giả thuyết bằng các phép đo trên dữ liệu gốc.
