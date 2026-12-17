# Đánh giá chi phí lưu trữ và thời gian dự đoán

Trong chương **Láng giềng gần nhất** của học phần **AI_MACHINE_LEARNING**, thuật toán k láng giềng gần nhất (*k-nearest neighbors*, kNN) dự đoán cho một mẫu mới bằng cách tìm những mẫu đã biết gần nó nhất theo một độ đo khoảng cách. Cách tiếp cận này đơn giản và linh hoạt, nhưng có một đặc điểm quan trọng: phần lớn công việc được thực hiện **khi cần dự đoán**. Mô hình phải giữ dữ liệu tham chiếu và tìm kiếm trong dữ liệu đó, vì vậy chi phí lưu trữ và độ trễ suy luận có thể tăng nhanh khi số mẫu hoặc số chiều tăng.

Đánh giá kNN không chỉ là đo độ chính xác. Một hệ thống có thể đạt chất lượng dự đoán tốt nhưng không đáp ứng được giới hạn bộ nhớ, thời gian phản hồi, thông lượng hoặc chi phí cập nhật dữ liệu. Ngược lại, một chỉ mục tìm kiếm nhanh có thể bỏ sót láng giềng thật và làm giảm chất lượng dự đoán. Bài học này phân tích mối quan hệ giữa **bộ nhớ, thời gian xây dựng chỉ mục, latency, throughput và chất lượng tìm kiếm**.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học giúp lựa chọn cách triển khai kNN dựa trên quy mô dữ liệu, yêu cầu vận hành và kết quả đánh giá thực nghiệm.

Sau bài học, bạn có thể:

1. Ước lượng bộ nhớ cần để lưu tập tham chiếu và cấu trúc chỉ mục kNN.
2. Phân tích độ phức tạp lưu trữ, xây dựng và truy vấn của tìm kiếm brute force.
3. So sánh tìm kiếm chính xác với KD-tree, Ball tree và approximate nearest neighbors.
4. Đo latency, throughput, bộ nhớ và recall@k trong một benchmark có kiểm soát.
5. Hiểu ảnh hưởng của số mẫu, số chiều, kiểu dữ liệu, metric và batch size.
6. Đánh giá trade-off giữa tốc độ, bộ nhớ và chất lượng dự đoán.
7. Chọn cách lưu trữ, cập nhật và phục vụ truy vấn phù hợp với ràng buộc triển khai.

## 1. Vì sao kNN có chi phí suy luận đáng chú ý?

Với tập tham chiếu gồm $N$ mẫu, mỗi mẫu có $d$ đặc trưng:

$$
X=\{x_1,x_2,\ldots,x_N\},\qquad x_i\in\mathbb R^d,
$$

kNN cần tìm $k$ mẫu có khoảng cách nhỏ nhất đến truy vấn $q$. Với khoảng cách Euclidean:

$$
d(q,x_i)=\sqrt{\sum_{j=1}^{d}(q_j-x_{ij})^2}.
$$

Trong cách tìm kiếm brute force, thuật toán tính khoảng cách từ $q$ đến từng mẫu rồi chọn $k$ khoảng cách nhỏ nhất. Mỗi truy vấn cần lượng tính toán tăng theo cả số mẫu và số chiều.

Khác với nhiều mô hình tuyến tính chỉ cần lưu một vector hệ số, kNN thường phải giữ **toàn bộ hoặc một biểu diễn nén của dữ liệu tham chiếu**. Khi có truy vấn mới, hệ thống cần tìm láng giềng từ tập đó. Vì thế:

- Dữ liệu tham chiếu lớn làm tăng bộ nhớ.
- Nhiều mẫu làm tăng số khoảng cách cần tính khi brute force.
- Nhiều chiều làm mỗi phép tính khoảng cách tốn hơn.
- Chỉ mục có thể giảm số điểm phải xét nhưng thường cần thêm bộ nhớ và thời gian xây dựng.
- Tìm kiếm gần đúng có thể nhanh hơn nhưng có khả năng bỏ sót láng giềng thật.

### 1.1. Fit của kNN thường là lưu dữ liệu

Với kNN cơ bản, bước fit không tối ưu hàng nghìn hệ số như một mạng nơ-ron. Nó thường kiểm tra dữ liệu, lưu tập tham chiếu và có thể xây dựng cấu trúc tìm kiếm. Đây là một dạng *lazy learning*: nhiều công việc được trì hoãn đến lúc truy vấn.

Tuy nhiên, “fit nhanh” không đồng nghĩa toàn bộ hệ thống rẻ. Nếu tập tham chiếu có hàng chục triệu mẫu, lưu dữ liệu và tìm láng giềng có thể là phần chi phí chính.

### 1.2. Các thành phần thời gian cần phân biệt

| Thành phần | Công việc |
| --- | --- |
| Tiền xử lý dữ liệu | Làm sạch, mã hóa, chuẩn hóa hoặc tạo embedding. |
| Build/fit | Lưu dữ liệu, xây KD-tree/Ball tree hoặc chỉ mục ANN. |
| Query | Tìm các ứng viên gần truy vấn. |
| Distance/rerank | Tính lại khoảng cách chính xác cho ứng viên nếu cần. |
| Top-k | Chọn và sắp xếp k láng giềng. |
| Predict | Bỏ phiếu phân loại hoặc tổng hợp giá trị hồi quy. |
| Data access | Lấy nhãn, ID hoặc thuộc tính của các láng giềng. |

Khi đo thời gian dự đoán, cần nói rõ đang đo riêng truy vấn hay toàn bộ pipeline từ lúc nhận đầu vào đến lúc trả kết quả.

## 2. Chi phí lưu trữ tập tham chiếu

### 2.1. Ước lượng bộ nhớ thô

Nếu lưu ma trận đặc trưng dense có $N$ hàng, $d$ cột và mỗi phần tử chiếm $b$ byte, bộ nhớ dữ liệu thô xấp xỉ:

$$
M_X=N\times d\times b\text{ bytes}.
$$

Một số kiểu số thường gặp:

| Kiểu dữ liệu | Số byte/phần tử | Ghi chú |
| --- | ---: | --- |
| **float64** | 8 | Độ chính xác kép, thường là kiểu mặc định trong NumPy. |
| **float32** | 4 | Giảm một nửa bộ nhớ so với float64. |
| **float16** | 2 | Tiết kiệm hơn, nhưng cần kiểm tra độ chính xác và hỗ trợ tính toán. |
| **int8** | 1 | Có thể dùng cho lượng tử hóa, cần quy tắc scale/zero-point hoặc mã hóa phù hợp. |

Ví dụ, nếu có 1.000.000 mẫu, mỗi mẫu 128 chiều, lưu float32:

$$
M_X=1.000.000\times128\times4
=512.000.000\text{ bytes}.
$$

Tương đương khoảng 512 MB theo đơn vị thập phân (khoảng 488 MiB). Nếu dùng float64, lượng dữ liệu thô tăng gấp đôi lên khoảng 1,024 GB.

| Số mẫu | Số chiều | Kiểu | Bộ nhớ ma trận thô |
| ---: | ---: | --- | ---: |
| 100.000 | 64 | float32 | 25,6 MB |
| 1.000.000 | 128 | float32 | 512 MB |
| 5.000.000 | 128 | float32 | 2,56 GB |
| 1.000.000 | 768 | float32 | 3,072 GB |
| 1.000.000 | 128 | float64 | 1,024 GB |

Đây chỉ là bộ nhớ của ma trận đặc trưng, chưa bao gồm nhãn, ID, metadata, chỉ mục, bản sao dữ liệu, bộ đệm truy vấn và bộ nhớ của tiến trình.

### 2.2. Bộ nhớ ngoài ma trận đặc trưng

Một hệ thống kNN thường cần lưu thêm:

- **Nhãn hoặc giá trị mục tiêu:** một nhãn phân loại, một vector multi-label hoặc một giá trị hồi quy cho mỗi mẫu.
- **ID và metadata:** khóa mẫu, timestamp, nhóm, quyền truy cập hoặc thông tin cần trả về.
- **Bản sao/biểu diễn trung gian:** dữ liệu sau chuẩn hóa, chuyển kiểu hoặc đổi layout.
- **Chỉ mục:** cây phân hoạch, danh sách láng giềng, đồ thị tìm kiếm hoặc mã lượng tử hóa.
- **Bộ đệm:** batch query, khoảng cách tạm, candidate IDs và kết quả top-k.

Do đó, không nên cấp RAM chỉ bằng đúng $Ndb$. Cần đo bộ nhớ tiến trình thực tế trên cấu hình triển khai và dự phòng cho tải đồng thời, cập nhật, cache và hệ điều hành.

### 2.3. Dense và sparse

Nếu đặc trưng thưa (*sparse*), lưu ma trận dense có thể lãng phí bộ nhớ. Ví dụ dữ liệu văn bản dạng bag-of-words thường có rất nhiều số 0. Sparse matrix chỉ lưu giá trị khác 0 cùng chỉ số hàng/cột.

Tuy nhiên:

- Sparse storage có overhead cho chỉ số hàng/cột.
- Nếu dữ liệu không đủ thưa, sparse có thể không tiết kiệm hơn dense.
- Không phải mọi thuật toán tìm kiếm hoặc metric đều hỗ trợ sparse hiệu quả.
- Tính khoảng cách trên sparse matrix có thể có chi phí khác đáng kể so với dense.

Hãy đo kích thước thực tế và kiểm tra hỗ trợ của thư viện. Không mặc định sparse luôn nhanh hoặc luôn ít RAM hơn.

### 2.4. Bộ nhớ của nhãn và metadata

Nếu mỗi mẫu có nhãn số nguyên 64-bit, riêng nhãn chiếm khoảng $8N$ byte. Nếu có ID dạng chuỗi, chi phí thực tế còn phụ thuộc độ dài chuỗi, encoding và overhead đối tượng Python; lưu dạng mảng số nguyên hoặc dictionary ánh xạ có thể gọn hơn.

Nếu kNN trả về láng giềng để phục vụ giải thích, cần lưu ánh xạ từ row index sang ID nghiệp vụ và metadata. Có thể chỉ giữ ID cần thiết trong RAM, còn metadata đầy đủ được truy xuất từ kho dữ liệu sau khi có kết quả.

## 3. Chi phí thời gian của tìm kiếm brute force

### 3.1. Độ phức tạp một truy vấn

Để tính khoảng cách từ một truy vấn đến $N$ mẫu, mỗi mẫu có $d$ chiều, brute force cần xấp xỉ:

$$
O(Nd)
$$

phép tính cho khoảng cách Euclidean hoặc một metric có chi phí tuyến tính theo số chiều. Nếu metric phức tạp hơn, chi phí mỗi cặp có thể cao hơn.

Sau khi có $N$ khoảng cách, thuật toán cần chọn $k$ khoảng cách nhỏ nhất:

- Sắp xếp toàn bộ: $O(N\log N)$.
- Chọn phần tử nhỏ nhất bằng thuật toán chọn/partition: thường có thể đạt chi phí tuyến tính kỳ vọng, sau đó sắp xếp $k$ kết quả nếu cần thứ tự.
- Dùng heap kích thước $k$: $O(N\log k)$ trong cách triển khai tuần tự phổ biến.

Trong nhiều trường hợp, phần tính khoảng cách $O(Nd)$ chiếm phần lớn chi phí. Nhưng khi $k$ lớn, số chiều thấp hoặc dữ liệu được tối ưu hóa tốt, bước top-k và truy xuất dữ liệu cũng có thể đáng kể.

### 3.2. Chi phí theo số mẫu và số chiều

| Thay đổi | Tác động thường gặp với brute force |
| --- | --- |
| Tăng $N$ gấp đôi | Gần gấp đôi số điểm cần tính khoảng cách mỗi truy vấn. |
| Tăng $d$ gấp đôi | Gần gấp đôi số phép tính theo chiều cho mỗi điểm. |
| Tăng số truy vấn $Q$ gấp đôi | Tổng công việc tìm kiếm gần gấp đôi nếu xử lý độc lập. |
| Tăng $k$ | Có thể tăng chi phí top-k, bộ nhớ kết quả và chi phí dự đoán. |
| Đổi metric | Có thể thay đổi chi phí mỗi cặp và thứ tự láng giềng. |

Đây là xu hướng độ phức tạp, không phải dự báo thời gian chính xác. Thời gian thực tế còn phụ thuộc CPU/GPU, vectorization, băng thông bộ nhớ, cache, số luồng, layout dữ liệu và thư viện.

### 3.3. Ví dụ quy mô phép tính

Với 1.000.000 mẫu, 128 chiều và một truy vấn, brute force phải xem xét khoảng:

$$
1.000.000\times128=128.000.000
$$

thành phần chênh lệch giữa truy vấn và dữ liệu tham chiếu. Một phép Euclidean còn có bình phương, cộng dồn và căn bậc hai; thư viện có thể tối ưu phép tính bằng vector hóa hoặc công thức ma trận.

Nếu có 100 truy vấn độc lập, lượng công việc cơ bản tăng lên khoảng 12,8 tỷ thành phần. Con số này mô tả quy mô thao tác, **không phải thời gian chạy**; không thể suy ra latency chỉ từ phép nhân này.

### 3.4. Bộ nhớ tạm khi truy vấn

Một cách triển khai ngây thơ tạo ma trận hiệu giữa toàn bộ query và toàn bộ reference. Với $Q$ truy vấn, $N$ mẫu và $d$ chiều, mảng trung gian có thể cần $QNd$ phần tử, rất dễ vượt RAM.

Các thư viện thường dùng phép tính theo khối (*chunking/blocking*) hoặc công thức ma trận để tránh lưu toàn bộ tensor chênh lệch. Nếu tự viết brute force, hãy tính từng khối truy vấn hoặc khối reference và cập nhật top-k hiện tại, thay vì tạo một mảng ba chiều khổng lồ.

### 3.5. Batch query và throughput

Thay vì gọi tìm kiếm từng truy vấn riêng, có thể gom thành batch. Xử lý batch có một số lợi ích:

- Tận dụng phép toán ma trận và vector hóa.
- Giảm overhead gọi hàm lặp lại.
- Tăng throughput khi có nhiều truy vấn.

Nhưng batch lớn cũng:

- Cần nhiều bộ nhớ tạm.
- Có thể làm một truy vấn phải chờ các truy vấn khác trong batch.
- Tăng latency đầu-cuối nếu hệ thống chờ đủ batch.
- Không phù hợp với yêu cầu phản hồi tức thì từng yêu cầu.

Do đó, batch size là một tham số vận hành cần benchmark, không phải cứ lớn nhất là tốt nhất.

### 3.6. Top-k không đồng nghĩa dự đoán

Trong phân loại, sau khi tìm k láng giềng, kNN có thể bỏ phiếu theo nhãn. Trong hồi quy, nó có thể lấy trung bình hoặc trung bình có trọng số theo khoảng cách. Nếu chỉ benchmark bước tìm láng giềng, ta mới đo thời gian tìm kiếm; chưa đo toàn bộ dự đoán, truy xuất nhãn và chuyển kết quả.

Khi báo cáo hiệu năng hệ thống, hãy ghi rõ:

- Search latency: thời gian tìm ID và khoảng cách láng giềng.
- Prediction latency: thời gian search cộng bỏ phiếu/tổng hợp.
- End-to-end latency: thời gian từ đầu vào thô đến kết quả cuối cùng.

## 4. Chỉ mục tìm kiếm chính xác

Brute force luôn kiểm tra toàn bộ tập tham chiếu, trong khi chỉ mục (*index*) tổ chức dữ liệu để có thể bỏ qua một số vùng mà không bỏ sót láng giềng gần nhất. Chỉ mục chính xác có thể giảm số phép tính trong điều kiện dữ liệu phù hợp, nhưng phải trả chi phí xây dựng và lưu trữ cấu trúc.

### 4.1. KD-tree

KD-tree phân hoạch không gian theo các chiều đặc trưng. Mỗi nút cây chia dữ liệu thành các vùng, thường dựa trên một chiều và một ngưỡng.

Ưu điểm:

- Có thể hiệu quả với dữ liệu số có số chiều thấp hoặc vừa.
- Hỗ trợ truy vấn láng giềng chính xác bằng cách duyệt nhánh cần thiết và cắt tỉa vùng không thể chứa điểm gần hơn.
- Có thể tái sử dụng chỉ mục cho nhiều truy vấn nếu dữ liệu tham chiếu ít thay đổi.

Hạn chế:

- Hiệu quả suy giảm khi số chiều tăng; nhiều vùng cần được kiểm tra.
- Dữ liệu có phân bố bất lợi hoặc nhiều điểm gần nhau làm cắt tỉa kém hiệu quả.
- Chèn/xóa động có thể phức tạp hoặc làm cây mất cân bằng tùy cách triển khai.

KD-tree không đảm bảo mọi truy vấn đều nhanh hơn brute force. Với số chiều cao, brute force được vector hóa có thể nhanh hơn do truy cập bộ nhớ tuần tự và tận dụng tốt phần cứng.

### 4.2. Ball tree

Ball tree chia dữ liệu thành các vùng hình cầu, thường được xây từ tâm và bán kính của từng nhóm điểm. Khi truy vấn, có thể dùng khoảng cách đến vùng để quyết định có cần duyệt vùng đó hay không.

Ball tree có thể phù hợp với một số phân bố dữ liệu và metric hơn KD-tree. Tuy vậy, nó vẫn có thể suy giảm hiệu quả trong không gian nhiều chiều hoặc khi các vùng chồng lấn nhiều.

### 4.3. So sánh các cách tìm kiếm chính xác

| Cách tìm | Cấu trúc phụ | Đặc điểm |
| --- | --- | --- |
| Brute force | Lưu ma trận tham chiếu | Dễ triển khai, dự đoán được, tận dụng tốt vector hóa; chi phí quét tăng theo $N$. |
| KD-tree | Cây phân hoạch theo chiều | Có thể nhanh ở số chiều thấp; nhạy với số chiều và phân bố. |
| Ball tree | Cây vùng hình cầu | Linh hoạt hơn với một số metric/phân bố; vẫn có thể suy giảm ở chiều cao. |

Chọn thuật toán dựa trên benchmark của dữ liệu thật. Không nên chọn KD-tree chỉ vì độ phức tạp lý thuyết có vẻ thấp hơn; cần đo cả thời gian build, query, bộ nhớ và độ chính xác.

### 4.4. Khi nào chỉ mục chính xác không có lợi?

- Số mẫu nhỏ: chi phí build và quản lý cây có thể lớn hơn lợi ích.
- Số chiều cao: cắt tỉa ít hiệu quả.
- Nhiều truy vấn: chỉ mục có thể được khấu hao qua nhiều lần dùng; ít truy vấn thì build có thể không đáng.
- Dữ liệu thay đổi liên tục: phải cập nhật hoặc xây lại chỉ mục thường xuyên.
- Metric không được cấu trúc hỗ trợ hiệu quả: thư viện có thể quay về brute force hoặc từ chối cấu hình.

Trong sklearn, tham số algorithm="auto" có thể chọn cách tìm dựa trên đặc điểm dữ liệu và cấu hình. Để benchmark có ý nghĩa, hãy ghi lại thuật toán thực tế và thử các lựa chọn được thư viện hỗ trợ.

## 5. Approximate Nearest Neighbors (ANN)

Khi dữ liệu rất lớn hoặc có nhiều chiều, tìm kiếm chính xác có thể quá chậm hoặc quá tốn tài nguyên. **Approximate Nearest Neighbors (ANN)** chấp nhận trả về các điểm gần truy vấn theo cách gần đúng để giảm latency hoặc tăng throughput.

ANN thường không bảo đảm tìm đúng toàn bộ $k$ láng giềng gần nhất. Chất lượng tìm kiếm cần được đo bằng cách so sánh với kết quả exact trên cùng tập tham chiếu.

### 5.1. Recall@k của tìm kiếm láng giềng

Gọi $N_k(q)$ là tập k láng giềng chính xác của truy vấn $q$, và $\hat N_k(q)$ là tập k láng giềng do ANN trả về. Recall@k:

$$
\operatorname{Recall@k}(q)=
\frac{|N_k(q)\cap\hat N_k(q)|}{k}.
$$

Trên tập truy vấn $Q$, lấy trung bình:

$$
\operatorname{MeanRecall@k}=
\frac{1}{|Q|}\sum_{q\in Q}\operatorname{Recall@k}(q).
$$

Recall@k = 1 nghĩa là ANN trả về đúng tập láng giềng top-k theo ground truth. Giá trị thấp hơn biểu thị có láng giềng chính xác bị bỏ sót.

Recall@k đo **chất lượng truy xuất**, không trực tiếp đo chất lượng dự đoán cuối cùng. Với phân loại, một láng giềng bị thay thế có thể không làm đổi nhãn đa số; hoặc ngược lại, bỏ sót một láng giềng quan trọng có thể làm đổi dự đoán. Vì vậy, cần đo cả recall@k và metric của bài toán downstream.

### 5.2. HNSW

**HNSW** (*Hierarchical Navigable Small World*) xây dựng một đồ thị nhiều tầng để hỗ trợ tìm kiếm gần đúng. Mỗi nút đại diện cho một vector; cạnh kết nối các vector được chọn theo quy tắc của cấu trúc. Tìm kiếm bắt đầu ở tầng cao thưa hơn, sau đó đi xuống tầng thấp để tinh chỉnh vị trí gần truy vấn.

Các tham số thường gặp:

- **M:** số kết nối tối đa hoặc mục tiêu số kết nối của mỗi nút trong các tầng; tăng M thường làm index lớn hơn và có thể tăng recall.
- **efConstruction:** quy mô tập ứng viên trong quá trình xây index; tăng có thể cải thiện chất lượng graph nhưng tốn thời gian build và bộ nhớ tạm.
- **efSearch:** quy mô ứng viên được xét khi query; tăng thường cải thiện recall nhưng tăng latency.

HNSW thường có hiệu năng tốt trên vector dense, nhưng chỉ mục cần thêm bộ nhớ cho liên kết graph và metadata. Với dữ liệu lớn, phần overhead này có thể đáng kể. Chi phí build và cập nhật cũng cần được tính vào vận hành.

### 5.3. IVF — Inverted File Index

IVF phân cụm vector thành nhiều vùng, thường bằng thuật toán như k-means. Khi truy vấn:

1. Tìm các centroid gần truy vấn.
2. Chỉ quét một số cụm được chọn.
3. Tính khoảng cách đến các vector trong các cụm đó.
4. Chọn top-k ứng viên.

Các tham số phổ biến:

- **nlist:** số cụm/centroid.
- **nprobe:** số cụm được quét cho mỗi truy vấn.

Tăng nprobe thường tăng recall vì tìm trong nhiều cụm hơn, nhưng cũng tăng latency. Nếu nprobe quá nhỏ, láng giềng thật có thể nằm trong cụm không được quét. Nếu nprobe gần nlist, hệ thống dần tiến gần quét toàn bộ các cụm.

IVF có thể giảm công việc truy vấn và hỗ trợ kết hợp với lượng tử hóa để giảm bộ nhớ. Tuy nhiên, cần huấn luyện centroid trên dữ liệu đại diện, kiểm soát thay đổi phân phối và đánh giá lại khi dữ liệu mới khác đáng kể.

### 5.4. Product Quantization (PQ)

**Product Quantization** chia vector thành nhiều đoạn con, sau đó lượng tử hóa mỗi đoạn bằng một codebook. Thay vì lưu toàn bộ vector float, hệ thống lưu mã đại diện cho các đoạn.

Ví dụ vector 128 chiều được chia thành 16 đoạn, mỗi đoạn 8 chiều. Nếu mỗi đoạn được mã hóa bằng 8 bit, mã cho một vector có thể chỉ cần 16 byte, chưa tính codebook, ID và overhead index. So với 512 byte cho vector float32 128 chiều, mức giảm dung lượng mã vector là rất lớn.

Đổi lại:

- Vector đã được nén không giữ nguyên mọi chi tiết.
- Khoảng cách có thể được ước lượng từ mã lượng tử hóa.
- Recall hoặc độ chính xác thứ hạng có thể giảm.
- Có thể dùng candidate retrieval rồi rerank bằng vector gốc cho một tập nhỏ ứng viên.

PQ phù hợp khi bộ nhớ là ràng buộc lớn và chấp nhận trade-off chất lượng. Cần đo cả kích thước index thực tế và chất lượng truy vấn; không chỉ nhân số byte mã với số vector rồi bỏ qua codebook và cấu trúc phụ.

### 5.5. Locality-Sensitive Hashing (LSH)

LSH dùng các hàm băm được thiết kế để các điểm gần nhau có xác suất rơi vào cùng bucket cao hơn các điểm xa nhau. Truy vấn chỉ cần xem một số bucket liên quan thay vì toàn bộ dữ liệu.

LSH có thể phù hợp với một số metric và cấu trúc dữ liệu, nhưng cần chọn số bảng băm, số bit/hash và quy tắc dò bucket. Tăng số bảng hoặc mở rộng vùng dò thường tăng recall đồng thời tăng bộ nhớ và thời gian query.

### 5.6. So sánh một số họ ANN

| Phương pháp | Cấu trúc | Đánh đổi chính |
| --- | --- | --- |
| HNSW | Đồ thị nhiều tầng | Recall/latency tốt trong nhiều trường hợp; tốn bộ nhớ cho cạnh và metadata. |
| IVF | Phân cụm và inverted lists | Quét một số cụm; nhạy với nprobe và chất lượng phân cụm. |
| IVF-PQ/PQ | Phân cụm kết hợp mã nén | Giảm mạnh bộ nhớ; khoảng cách gần đúng và recall có thể giảm. |
| LSH | Bảng băm nhạy với lân cận | Tăng tốc bằng bucket; bộ nhớ và recall phụ thuộc cấu hình hash. |

Không có ANN index tốt nhất cho mọi dữ liệu. Phân bố vector, số chiều, metric, kích thước tập, tần suất cập nhật và giới hạn bộ nhớ đều ảnh hưởng kết quả.

### 5.7. Tìm kiếm gần đúng và reranking

Một chiến lược phổ biến:

1. ANN lấy $L$ ứng viên, với $L>k$.
2. Truy xuất vector gốc của $L$ ứng viên.
3. Tính lại khoảng cách chính xác theo metric nghiệp vụ.
4. Chọn top-k cuối cùng.

Reranking có thể cải thiện thứ tự trong tập ứng viên và giảm sai số do lượng tử hóa. Tuy nhiên, nó **không thể phục hồi láng giềng thật đã không được ANN đưa vào tập ứng viên**. Vì thế recall của tập ứng viên vẫn là giới hạn quan trọng.

## 6. Những yếu tố làm thay đổi bộ nhớ và tốc độ

### 6.1. Số chiều và lời nguyền số chiều

Khi số chiều tăng:

- Mỗi phép tính khoảng cách cần nhiều thao tác hơn.
- Ma trận tham chiếu lớn hơn nếu giữ nguyên số mẫu.
- KD-tree/Ball tree thường cắt tỉa kém hiệu quả hơn.
- Khoảng cách giữa các điểm có thể trở nên ít phân biệt trong một số phân phối nhiều chiều.
- ANN cần index hoặc tham số phù hợp hơn để giữ recall.

Hiện tượng khoảng cách tập trung (*distance concentration*) là một biểu hiện của **lời nguyền số chiều**: trong một số điều kiện, khoảng cách gần nhất và xa nhất trở nên ít khác nhau tương đối khi số chiều tăng. Khi đó khái niệm “láng giềng gần” có thể kém sắc nét.

Giảm chiều bằng PCA hoặc chọn feature có thể giảm bộ nhớ và thời gian, nhưng có thể làm mất thông tin dự đoán. Cần fit phép biến đổi trên train, đánh giá lại chất lượng kNN và đo chi phí cả bước transform.

### 6.2. Chuẩn hóa đặc trưng

Khoảng cách Euclidean nhạy với thang đo. Nếu một feature đo thu nhập từ 0 đến hàng triệu, feature khác đo tỷ lệ từ 0 đến 1, feature thu nhập có thể chi phối khoảng cách.

Các lựa chọn phổ biến:

- Standardization: trừ trung bình, chia độ lệch chuẩn.
- Min-max scaling: đưa giá trị về một khoảng định trước.
- Robust scaling: dùng median và khoảng tứ phân vị khi có ngoại lệ.
- L2 normalization: chuẩn hóa vector về độ dài 1, thường dùng với cosine similarity.

Các tham số scale phải được fit trên tập train và áp dụng giống nhau cho reference, query và dữ liệu production. Nếu chuẩn hóa query khác reference, khoảng cách không còn nhất quán.

Chuẩn hóa cũng tạo ra chi phí tiền xử lý và có thể cần lưu tham số. Khi đo end-to-end latency, không được bỏ qua bước này nếu hệ thống production phải thực hiện nó cho mỗi query.

### 6.3. Metric khoảng cách

| Metric | Đặc điểm | Tác động vận hành |
| --- | --- | --- |
| Euclidean | Khoảng cách hình học theo căn tổng bình phương sai khác. | Chi phí tuyến tính theo số chiều; phổ biến với dense vector. |
| Manhattan | Tổng trị tuyệt đối sai khác theo chiều. | Chi phí tuyến tính theo số chiều; nhạy khác Euclidean với hình học dữ liệu. |
| Minkowski | Tổng quát hóa Euclidean và Manhattan theo tham số $p$. | Chi phí và hỗ trợ index tùy thư viện. |
| Cosine distance | Dựa trên góc giữa hai vector. | Có thể tối ưu bằng chuẩn hóa L2 và dot product. |
| Hamming | Tỷ lệ/vị trí khác nhau giữa chuỗi hoặc vector rời rạc. | Phù hợp dữ liệu nhị phân/rời rạc; không phải metric thay thế trực tiếp cho dữ liệu liên tục. |

Thay metric có thể thay đổi danh sách láng giềng, không chỉ tốc độ. Cần chọn metric theo ý nghĩa dữ liệu và đánh giá lại chất lượng dự đoán. Nếu dùng cosine, phải xác định cách xử lý vector zero vì cosine không xác định khi một vector có norm bằng 0.

### 6.4. Kiểu dữ liệu và độ chính xác

Chuyển float64 sang float32 giảm một nửa bộ nhớ ma trận và thường có thể tăng hiệu quả băng thông. Nhưng làm tròn có thể thay đổi khoảng cách, đặc biệt khi nhiều điểm có khoảng cách rất gần nhau hoặc feature có giá trị lớn/nhỏ khác biệt mạnh.

Với float16 hoặc int8, mức nén lớn hơn nhưng cần kiểm tra:

- Sai số lượng tử hóa trên từng feature.
- Ảnh hưởng lên thứ hạng láng giềng.
- Chất lượng phân loại/hồi quy downstream.
- Hỗ trợ của thư viện và phần cứng.

Không chỉ so sánh sai số trung bình của vector. Với kNN, thay đổi nhỏ ở khoảng cách quanh ranh giới top-k có thể làm thay đổi tập láng giềng. Hãy đo recall@k và metric dự đoán sau khi nén.

### 6.5. Số chiều sau mã hóa

One-hot encoding một biến phân loại có nhiều giá trị có thể làm số chiều tăng mạnh. Với dữ liệu sparse, lưu trữ sparse có thể giảm dung lượng, nhưng một số index ANN yêu cầu vector dense hoặc có hiệu quả thấp với sparse.

Trước khi đưa dữ liệu vào kNN, cần đánh giá:

- Số chiều sau encoding.
- Tỷ lệ phần tử khác 0.
- Bộ nhớ thực tế dense và sparse.
- Metric có phù hợp với feature đã mã hóa không.
- Có thể nhóm category hiếm hoặc dùng embedding/feature representation gọn hơn không.

### 6.6. Số láng giềng k

Tăng $k$ không làm thay đổi kích thước ma trận tham chiếu, nhưng có thể:

- Tăng số kết quả cần lưu và truyền về.
- Tăng chi phí top-k khi k lớn.
- Tăng chi phí truy xuất nhãn và bỏ phiếu.
- Thay đổi chất lượng dự đoán và độ nhạy với vùng lân cận.

Không chọn k chỉ vì query nhanh. Hãy chọn k bằng quy trình validation phù hợp và đo latency tại k cuối cùng.

### 6.7. Batch size, concurrency và cache

Trong hệ thống thực, một truy vấn đơn và hàng trăm truy vấn đồng thời có thể có latency rất khác nhau. Cần đo:

- Batch size khi xử lý nhiều query trong một lần gọi.
- Số request đồng thời.
- Số worker/thread và mức tranh chấp CPU.
- Cache nóng/lạnh của dữ liệu và chỉ mục.
- Bộ nhớ đệm khoảng cách hoặc kết quả nếu có.

Cache có thể giảm latency cho truy vấn lặp lại, nhưng phải có chính sách invalidation khi dữ liệu hoặc quyền truy cập thay đổi. Không benchmark chỉ với một truy vấn lặp lại nếu production chủ yếu nhận truy vấn mới.

## 7. Đo hiệu năng kNN một cách công bằng

Một benchmark hữu ích cần trả lời ba câu hỏi:

1. Hệ thống cần bao nhiêu bộ nhớ để lưu dữ liệu và index?
2. Một truy vấn mất bao lâu và hệ thống xử lý được bao nhiêu truy vấn mỗi giây?
3. Tốc độ đó đạt được với chất lượng láng giềng và chất lượng dự đoán nào?

### 7.1. Chỉ số cần báo cáo

| Chỉ số | Ý nghĩa |
| --- | --- |
| Raw data size | Kích thước ma trận tham chiếu và nhãn theo kiểu dữ liệu. |
| Index size | Bộ nhớ phụ cần cho cấu trúc tìm kiếm. |
| Build time | Thời gian fit hoặc xây index. |
| Query latency | Thời gian tìm láng giềng cho một truy vấn. |
| P50/P95/P99 latency | Các phân vị độ trễ, phản ánh trải nghiệm điển hình và đuôi phân phối. |
| Throughput/QPS | Số truy vấn xử lý mỗi giây trong cấu hình tải cụ thể. |
| Recall@k | Tỷ lệ láng giềng chính xác được ANN tìm lại. |
| Downstream metric | Chất lượng phân loại/hồi quy sau khi dùng các láng giềng. |
| Update cost | Thời gian và tài nguyên để thêm, xóa hoặc cập nhật dữ liệu. |

Không chỉ báo cáo thời gian trung bình. P95/P99 có thể quan trọng hơn khi hệ thống có SLA; một số ít truy vấn chậm có thể gây timeout hoặc làm trải nghiệm không ổn định.

### 7.2. Thiết kế benchmark

Một quy trình thực nghiệm nên:

1. Chốt tập reference và tập query độc lập.
2. Dùng cùng metric, cùng k và cùng cách tiền xử lý.
3. Đo build time riêng với query time.
4. Warm-up trước khi ghi thời gian để giảm ảnh hưởng khởi động thư viện/cache.
5. Chạy nhiều truy vấn, ghi latency từng truy vấn.
6. Đo batch throughput riêng với latency đơn.
7. Đo bộ nhớ ở trạng thái sau khi fit và sau khi tải index.
8. Lặp lại với nhiều quy mô N, d, batch size và cấu hình index.
9. So sánh chất lượng với exact ground truth.
10. Ghi cấu hình máy, phiên bản thư viện, số luồng và seed.

Để so sánh công bằng, các phương pháp phải dùng cùng tập reference và cùng tập query. Nếu một phương pháp được đo trên cache nóng, còn phương pháp khác vừa đọc dữ liệu từ đĩa, kết quả sẽ không phản ánh một phép so sánh tương đương.

### 7.3. Exact ground truth cho ANN

Để đo recall@k, trước tiên tính top-k chính xác bằng brute force trên cùng tập reference và một tập query đủ đại diện. Sau đó so sánh kết quả ANN với top-k đó.

Nếu reference quá lớn để brute force trên toàn bộ query, có thể tạo một benchmark con có thể tính exact ground truth, nhưng phải mô tả cách lấy mẫu và kiểm tra tính đại diện. Không được gọi kết quả recall trên tập con là recall chính xác của toàn bộ hệ thống mà không nêu giới hạn.

### 7.4. Đo memory

Có nhiều cách đo bộ nhớ:

- Tính kích thước mảng NumPy bằng số byte thực tế.
- Đo resident set size (RSS) của tiến trình trước và sau khi fit/load index.
- Đo kích thước file index trên đĩa.
- Đo peak memory khi build hoặc batch query.

RSS phản ánh bộ nhớ vật lý tiến trình đang giữ, nhưng chênh lệch RSS có thể chịu ảnh hưởng của allocator, cache, thư viện native và bộ nhớ đã được cấp phát trước. Tracing chỉ ở Python có thể bỏ sót bộ nhớ do C/C++ extension cấp phát. Vì vậy nên kết hợp số byte lý thuyết, RSS và file index.

### 7.5. Đo latency và throughput

Latency của một truy vấn nên đo bằng đồng hồ đơn điệu độ phân giải cao, ví dụ perf_counter. Ghi thời gian từng truy vấn sau warm-up, sau đó tính percentile.

Throughput cần được đo trong một khoảng đủ dài và với mức concurrency đại diện. QPS đo trong một vòng lặp tuần tự không tương đương QPS của dịch vụ nhiều worker. Cần ghi rõ benchmark là single-thread, batch hay concurrent.

### 7.6. End-to-end latency

Nếu hệ thống phải:

1. Nhận dữ liệu thô.
2. Mã hóa và scale.
3. Tìm ứng viên.
4. Rerank.
5. Truy xuất nhãn hoặc metadata.
6. Tổng hợp dự đoán.

thì latency production là tổng thời gian của toàn bộ các bước, bao gồm giao tiếp mạng và truy xuất lưu trữ nếu có. Tối ưu riêng kernel tìm kiếm không đảm bảo giảm end-to-end latency nếu bottleneck nằm ở tiền xử lý hoặc I/O.

## 8. Ví dụ benchmark với scikit-learn

Ví dụ sau đo ba thuật toán tìm kiếm chính xác được hỗ trợ trong scikit-learn: brute force, KD-tree và Ball tree. Dữ liệu giả lập dùng để minh họa cách đo; kết quả thực tế phụ thuộc môi trường.

~~~python
import time
import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.neighbors import NearestNeighbors

X, y = make_classification(
    n_samples=30000,
    n_features=24,
    n_informative=12,
    n_redundant=4,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=7, stratify=y
)

# Chuyen sang float32 de minh hoa uoc luong bo nho.
X_train = np.ascontiguousarray(X_train, dtype=np.float32)
X_test = np.ascontiguousarray(X_test, dtype=np.float32)

N, d = X_train.shape
raw_bytes = X_train.nbytes
print(f"Reference shape: {N} x {d}")
print(f"Raw reference matrix: {raw_bytes / 1e6:.2f} MB")

k = 7
query_count = min(500, len(X_test))
queries = X_test[:query_count]

results = []
for algorithm in ["brute", "kd_tree", "ball_tree"]:
    model = NearestNeighbors(
        n_neighbors=k,
        algorithm=algorithm,
        metric="euclidean",
        n_jobs=-1,
    )

    start = time.perf_counter()
    model.fit(X_train)
    build_seconds = time.perf_counter() - start

    # Warm-up: khong dua lan goi dau vao percentile.
    model.kneighbors(queries[:min(10, query_count)])

    # Latency tung query, phu hop de tinh phan vi.
    latencies_ms = []
    for query in queries:
        start = time.perf_counter()
        model.kneighbors(query.reshape(1, -1))
        latencies_ms.append((time.perf_counter() - start) * 1000)

    # Throughput batch: do mot lan goi cho ca batch.
    start = time.perf_counter()
    model.kneighbors(queries)
    batch_seconds = time.perf_counter() - start
    qps = query_count / batch_seconds

    results.append({
        "algorithm": algorithm,
        "build_ms": build_seconds * 1000,
        "latency_p50_ms": np.percentile(latencies_ms, 50),
        "latency_p95_ms": np.percentile(latencies_ms, 95),
        "latency_p99_ms": np.percentile(latencies_ms, 99),
        "batch_qps": qps,
    })

benchmark = pd.DataFrame(results)
print(benchmark.to_string(index=False))
~~~

### 8.1. Diễn giải kết quả

- **build_ms** cho biết chi phí fit/build. Với brute force, bước này thường chủ yếu là lưu/kiểm tra dữ liệu; với tree, có thêm chi phí xây cấu trúc.
- **latency_p50_ms** phản ánh truy vấn điển hình trong vòng đo.
- **latency_p95_ms và p99_ms** phản ánh phần đuôi phân phối trong cấu hình benchmark.
- **batch_qps** phản ánh thông lượng khi gửi toàn bộ batch trong một lần gọi.
- **Raw reference matrix** chỉ là kích thước mảng đầu vào, không phải tổng RAM của model hoặc index.

Ví dụ này chưa đo RSS/peak memory và chưa so sánh ANN. Nếu muốn đánh giá memory thực tế, chạy từng cấu hình trong tiến trình riêng và đo RSS trước/sau khi fit; tránh so sánh chênh lệch RSS của các model liên tiếp trong cùng tiến trình vì bộ nhớ allocator có thể được giữ lại.

### 8.2. Đo recall@k giữa hai kết quả tìm kiếm

Khi đã có chỉ số láng giềng chính xác và gần đúng dưới dạng mảng hai chiều cùng số query:

~~~python
def mean_recall_at_k(exact_indices, approximate_indices):
    if exact_indices.shape != approximate_indices.shape:
        raise ValueError("Both arrays must have the same shape")

    recalls = []
    for exact_row, approx_row in zip(
        exact_indices, approximate_indices
    ):
        exact_set = set(exact_row.tolist())
        approx_set = set(approx_row.tolist())
        recalls.append(len(exact_set & approx_set) / len(exact_set))

    return float(np.mean(recalls))
~~~

Hàm trên giả định mỗi hàng có đúng k chỉ số khác nhau và hai kết quả dùng cùng ID/index tham chiếu. Nếu có tie ở khoảng cách biên, nhiều tập top-k có thể đều hợp lệ; cần quy định cách xử lý tie hoặc dùng metric có xét khoảng cách.

## 9. Lưu trữ, cập nhật và triển khai

### 9.1. Lưu index trong RAM hay trên đĩa?

**RAM** thường cho độ trễ thấp hơn vì truy cập dữ liệu nhanh, nhưng dung lượng có giới hạn và chi phí cao hơn. **SSD/disk-backed index** có thể lưu tập lớn hơn, nhưng latency phụ thuộc I/O, cache và cách tổ chức dữ liệu.

Một số hệ thống dùng kiến trúc hai tầng:

- RAM giữ metadata, centroid, graph links hoặc phần index nóng.
- SSD giữ vector/code hoặc partition ít được truy cập.
- Cache giữ các vector hoặc kết quả thường dùng.

Thiết kế này cần benchmark với workload thật, vì truy vấn có thể tạo nhiều lần đọc ngẫu nhiên trên đĩa.

### 9.2. Thêm và xóa mẫu

Tập tham chiếu thay đổi theo thời gian. Cần xem index hỗ trợ:

- Thêm vector mới trực tuyến hay phải rebuild?
- Xóa vector có thực sự giải phóng dung lượng hay chỉ đánh dấu không hoạt động?
- Cập nhật vector có cần xóa và thêm lại?
- Index có hỗ trợ snapshot hoặc rollback không?
- Có thể giữ dữ liệu mới trong buffer và định kỳ merge vào index chính không?

KD-tree/Ball tree thường cần xây lại hoặc có cơ chế cập nhật riêng. Một số ANN graph hỗ trợ thêm vector nhưng xóa/cập nhật có thể phức tạp hơn. Cơ chế cụ thể phụ thuộc thư viện và phiên bản.

### 9.3. Cập nhật dữ liệu và consistency

Nếu vector và nhãn được lưu ở hai hệ thống khác nhau, cần bảo đảm row index của index vẫn ánh xạ đúng nhãn/ID. Khi rebuild index:

- Gắn version hoặc snapshot ID.
- Tạo mapping ID ổn định.
- Kiểm tra số vector, số nhãn và checksum/manifest.
- Chuyển traffic sang index mới theo cách có thể rollback.
- Không trộn ID của hai phiên bản index trong cùng kết quả.

Nếu xóa một mẫu vì yêu cầu dữ liệu hoặc hết hạn, cần xóa cả vector, metadata, cache và bản sao index theo quy trình nhất quán.

### 9.4. Phân vùng dữ liệu

Với tập rất lớn, có thể chia reference theo tenant, khu vực, thời gian hoặc loại thực thể. Truy vấn chỉ tìm trong các phân vùng hợp lệ có thể giảm chi phí, đồng thời bảo đảm cách ly dữ liệu.

Tuy nhiên, phân vùng có thể làm bỏ sót láng giềng gần nhất nếu truy vấn cần tìm toàn cục mà hệ thống chỉ tìm một phân vùng. Cần xác định rõ:

- Phân vùng là ràng buộc nghiệp vụ bắt buộc hay tối ưu hiệu năng?
- Có tìm nhiều phân vùng rồi merge top-k không?
- Có cần cân bằng số mẫu giữa phân vùng?
- Một query có thể truy cập những tenant hoặc vùng nào?

### 9.5. Giám sát sau triển khai

Theo dõi tối thiểu:

- P50/P95/P99 latency và timeout rate.
- QPS và số truy vấn đồng thời.
- RSS, peak memory, disk usage và index size.
- Số vector, số mẫu mới/xóa và thời gian rebuild.
- Phân phối khoảng cách láng giềng và tỷ lệ query không đủ k kết quả.
- Recall@k trên tập kiểm tra định kỳ hoặc tập truy vấn gán nhãn.
- Metric downstream, drift và hiệu năng theo nhóm.

Nếu latency tăng nhưng N không đổi, nguyên nhân có thể là tải đồng thời, cache, I/O, cấu hình luồng hoặc phân phối query thay đổi. Không nên kết luận ngay rằng thuật toán tìm kiếm đã chậm hơn.

## 10. Chọn kiến trúc theo ràng buộc thực tế

### 10.1. Bắt đầu từ ngân sách bộ nhớ

Một ước lượng sơ bộ cho ngân sách lưu trữ:

$$
M_{\mathrm{total}}\approx
M_{\mathrm{vectors}}+
M_{\mathrm{labels}}+
M_{\mathrm{metadata}}+
M_{\mathrm{index}}+
M_{\mathrm{runtime}}.
$$

Trong đó:

- $M_{\mathrm{vectors}}$ là dữ liệu tham chiếu gốc hoặc vector nén.
- $M_{\mathrm{labels}}$ và $M_{\mathrm{metadata}}$ là nhãn, ID và thông tin cần trả về.
- $M_{\mathrm{index}}$ là cấu trúc cây/graph/hash/quantization.
- $M_{\mathrm{runtime}}$ là bộ nhớ tạm, cache, batch query và overhead thư viện.

Nếu chỉ có ngân sách RAM $B$, không nên đặt $M_{\mathrm{total}}=B$ khi thiết kế. Cần dành khoảng trống cho peak memory khi build/reload, concurrency, hệ điều hành và tăng trưởng dữ liệu. Tỷ lệ dự phòng phải dựa trên phép đo của hệ thống, không có một phần trăm cố định phù hợp mọi triển khai.

### 10.2. Ma trận lựa chọn sơ bộ

| Điều kiện | Phương án nên benchmark đầu tiên | Lý do |
| --- | --- | --- |
| Tập nhỏ, latency chưa nghiêm ngặt | Brute force | Đơn giản, ít overhead index. |
| Số chiều thấp/vừa, dữ liệu ổn định | KD-tree và Ball tree | Có thể cắt tỉa không gian hiệu quả. |
| Vector dense nhiều chiều, tập lớn | Brute force vector hóa và HNSW | Exact scan có thể vẫn cạnh tranh; HNSW thường là ứng viên ANN. |
| RAM là ràng buộc chính | IVF-PQ hoặc mã hóa vector | Giảm dung lượng lưu vector/index, cần đo recall. |
| Dữ liệu cập nhật thường xuyên | Brute force/buffer hoặc ANN hỗ trợ cập nhật | Tránh rebuild toàn bộ quá thường xuyên. |
| Cần kết quả chính xác tuyệt đối | Brute force hoặc index exact đã kiểm chứng | Không chấp nhận bỏ sót láng giềng. |
| Chấp nhận gần đúng với SLA thấp | ANN và reranking | Có thể giảm latency, đổi lại recall cần kiểm soát. |

Đây là hướng bắt đầu benchmark, không phải quyết định tự động. Một tập 20 chiều có thể phân bố khó cho tree; một tập 500 chiều có thể vẫn phù hợp với brute force trên GPU nếu kích thước và tải cho phép.

### 10.3. Chọn theo tần suất truy vấn

Giả sử thời gian build index là $T_b$, brute force mỗi query tốn $T_f$, còn index tốn $T_i$ với $T_i<T_f$. Nếu chỉ có ít truy vấn, chi phí build có thể không được bù lại. Điểm hòa vốn lý tưởng hóa:

$$
Q_{\mathrm{break-even}}=
\frac{T_b}{T_f-T_i}.
$$

Đây là công thức ước lượng đơn giản, giả định build chỉ tính một lần và bỏ qua cập nhật, bộ nhớ, chi phí vận hành. Nếu index phải rebuild nhiều lần, cần cộng cả thời gian rebuild và chi phí duy trì vào tổng chi phí vòng đời.

### 10.4. Chọn theo SLA và chất lượng

Không nên tối ưu một chỉ số đơn lẻ. Một cấu hình có thể:

- Nhanh nhưng recall@k thấp.
- Recall cao nhưng P99 latency vượt SLA.
- Latency tốt nhưng index vượt RAM.
- RAM thấp nhưng build quá lâu hoặc cập nhật quá tốn kém.

Có thể đặt ràng buộc:

$$
\begin{aligned}
\min\quad & \text{latency hoặc chi phí vận hành}\\
\text{subject to}\quad
& \operatorname{Recall@k}\ge r_{\min},\\
& P99\le L_{\max},\\
& M_{\mathrm{total}}\le B_{\max}.
\end{aligned}
$$

Trong đó $r_{\min}$, $L_{\max}$ và $B_{\max}$ phải xuất phát từ yêu cầu nghiệp vụ và hạ tầng. Sau đó benchmark các cấu hình thỏa ràng buộc và so sánh metric downstream.

### 10.5. Khi nào nên cân nhắc mô hình khác?

Nếu kNN không thể đáp ứng đồng thời chất lượng, bộ nhớ và latency, hãy so sánh với mô hình đã học tham số như logistic regression, linear regression, decision tree hoặc gradient boosting. Các mô hình này thường không cần lưu toàn bộ tập huấn luyện để dự đoán.

Một mô hình tham số có thể dùng ít bộ nhớ và suy luận nhanh hơn, nhưng có thể không biểu diễn được cấu trúc cục bộ mà kNN khai thác. Cần so sánh chất lượng trên cùng split, cùng metric và cùng pipeline, đồng thời tính chi phí huấn luyện/cập nhật của mô hình thay thế.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ tính bộ nhớ ma trận đặc trưng | Thiếu nhãn, ID, index, buffer và overhead runtime. | Đo raw size, index size và RSS/peak memory. |
| Cho rằng fit nhanh nghĩa là hệ thống rẻ | Bỏ qua chi phí truy vấn lặp lại. | Đo build, query, prediction và update riêng. |
| Chỉ đo latency trung bình | Che giấu truy vấn chậm ở đuôi phân phối. | Báo P50/P95/P99 và timeout rate. |
| So sánh batch QPS với latency đơn | Hai cấu hình workload khác nhau. | Báo batch size, concurrency và cách đo. |
| Cho rằng KD-tree luôn nhanh hơn brute force | Tree có thể suy giảm ở chiều cao hoặc phân bố bất lợi. | Benchmark trên dữ liệu và metric thật. |
| Gọi ANN là exact nearest neighbor | Bỏ qua việc có thể bỏ sót láng giềng. | Đo recall@k so với exact ground truth. |
| Chỉ đo recall, không đo dự đoán | Recall cao không bảo đảm metric downstream tăng. | Đo cả chất lượng truy xuất và chất lượng bài toán. |
| Nén vector mà không kiểm tra thứ hạng | Lượng tử hóa có thể đổi top-k. | Đo recall và downstream metric sau nén. |
| Fit scaler trên toàn bộ dữ liệu trước khi chia | Rò rỉ thông tin từ validation/test. | Fit preprocessing trên train trong pipeline. |
| Benchmark query trùng reference | Có thể trả về chính mẫu đó và làm sai đánh giá. | Dùng query độc lập hoặc loại self-match theo thiết kế. |
| Chỉ benchmark cache nóng | Hiệu năng không đại diện cho truy vấn mới hoặc cold start. | Đo cả trạng thái cache nóng/lạnh phù hợp production. |
| Không tính chi phí cập nhật | Index nhanh nhưng quá đắt để duy trì. | Đo insert/delete/rebuild và độ trễ dữ liệu mới. |
| Dùng một metric cho mọi dữ liệu | Láng giềng không còn mang ý nghĩa nghiệp vụ. | Chọn metric và scaling theo dữ liệu, validation. |
| Chọn cấu hình bằng test set | Kết quả test bị dùng để tối ưu, mất tính độc lập. | Chọn trên train/validation; chỉ đánh giá test cuối. |

## 12. Bài tập tự luyện

### Bài 1 — Tính bộ nhớ thô

Một tập tham chiếu có 2.000.000 mẫu, mỗi mẫu 64 đặc trưng, lưu bằng float32.

a. Tính số byte của ma trận đặc trưng.

b. Đổi sang GB thập phân và GiB.

c. Nếu chuyển sang float64, bộ nhớ thô thay đổi thế nào?

### Bài 2 — Ước lượng độ phức tạp brute force

Một hệ thống có 500.000 mẫu, 200 chiều và cần xử lý 50 query.

a. Ước lượng số thành phần chênh lệch cần xét nếu xử lý độc lập.

b. Nếu số mẫu tăng gấp đôi, chi phí cơ bản thay đổi ra sao?

c. Vì sao không thể chuyển trực tiếp số thành phần thành số mili giây?

### Bài 3 — Chọn exact index

Bạn có 80.000 mẫu, 12 chiều, dữ liệu tham chiếu ít thay đổi và có nhiều truy vấn.

Hãy đề xuất ít nhất hai thuật toán cần benchmark và nêu lý do. Có thể kết luận KD-tree chắc chắn nhanh hơn brute force không?

### Bài 4 — Đánh giá ANN

Với $k=5$, kết quả exact là {A, B, C, D, E}; ANN trả về {A, B, C, F, G}.

a. Tính recall@5.

b. Nếu ANN nhanh hơn 4 lần nhưng recall@5 là 0,6, có nên triển khai không? Cần thêm thông tin nào?

### Bài 5 — Tính điểm hòa vốn

Một index mất 120 giây để build. Brute force tốn 20 ms/query, index tốn 5 ms/query.

a. Tính số query tối thiểu theo mô hình hòa vốn đơn giản.

b. Nếu index phải rebuild mỗi ngày, cần xem thêm chi phí nào?

### Bài 6 — Đo latency và throughput

Một benchmark xử lý 1.000 query trong batch mất 0,5 giây. Một truy vấn đơn có latency P50 = 4 ms và P99 = 30 ms.

a. Tính batch throughput theo QPS.

b. Vì sao không thể kết luận latency đơn bằng 0,5 ms chỉ từ batch QPS?

c. Chỉ số nào phù hợp để kiểm tra SLA 20 ms?

### Bài 7 — Chọn cách nén

Một vector có 256 chiều, float32. Nếu dùng PQ với 32 đoạn con, mỗi đoạn được mã hóa bằng 8 bit:

a. Mã cho mỗi vector chiếm bao nhiêu byte?

b. So với vector float32 ban đầu, tỷ lệ giảm dung lượng mã vector là bao nhiêu?

c. Vì sao chưa thể kết luận index tổng thể chỉ cần đúng số byte đó cho mỗi vector?

### Bài 8 — Thiết kế benchmark

Bạn cần so sánh brute force, KD-tree và HNSW cho một tập dữ liệu nhiều chiều.

Hãy mô tả cách tạo train/reference và query, cách đo build time, memory, P95 latency, QPS, recall@k và metric dự đoán cuối cùng. Nêu những yếu tố phải giữ cố định.

### Gợi ý tự đối chiếu

1. (a) $2.000.000\\times64\\times4=512.000.000$ byte. (b) 512 MB thập phân; chia cho $2^{30}$ được khoảng 0,477 GiB. (c) Float64 cần 1.024.000.000 byte, gấp đôi.
2. (a) $500.000\\times200\\times50=5.000.000.000$ thành phần. (b) Gần gấp đôi thành phần nếu các yếu tố khác giữ nguyên. (c) Thời gian phụ thuộc phần cứng, vectorization, memory bandwidth, metric, thư viện, top-k và concurrency.
3. Benchmark brute force và KD-tree; có thể thêm Ball tree nếu metric hỗ trợ. 12 chiều và nhiều query có thể là vùng tree hữu ích, nhưng không thể khẳng định chắc chắn nếu chưa đo trên phân bố thực tế.
4. (a) Có 3 phần tử giao nhau trên 5, recall@5 = 0,6. (b) Chưa đủ thông tin; cần downstream metric, SLA, P99, memory, QPS, loại lỗi do bỏ sót và chi phí vận hành.
5. (a) $120/(0{,}020-0{,}005)=8.000$ query. (b) Cộng thời gian/chi phí rebuild, downtime hoặc chuyển phiên bản, cập nhật dữ liệu và tài nguyên build.
6. (a) $1.000/0{,}5=2.000$ QPS trong batch benchmark. (b) Batch throughput không phải latency của một query; batch tận dụng vectorization và đo theo workload khác. (c) P99 là chỉ số quan trọng để kiểm tra yêu cầu phần đuôi 20 ms; P99 hiện tại 30 ms vượt ngưỡng.
7. (a) 32 đoạn × 1 byte = 32 byte. (b) Vector gốc là $256\\times4=1.024$ byte; mã PQ nhỏ hơn 32 lần, giảm khoảng 96,875% dung lượng phần mã. (c) Còn codebook, ID, inverted lists/graph, metadata, alignment và overhead index.
8. Dùng cùng reference/query, metric, k, preprocessing và phần cứng; build index riêng, warm-up, đo latency từng query và batch QPS, RSS/file size, exact ground truth bằng brute force trên query benchmark, recall@k và metric downstream. Ghi seed, version thư viện, số luồng, cache, concurrency và cách cập nhật.

## 13. Checklist đánh giá kNN trước triển khai

- [ ] Đã tính bộ nhớ ma trận tham chiếu theo N, d và dtype?
- [ ] Đã cộng nhãn, ID, metadata, index, buffer và runtime overhead?
- [ ] Đã kiểm tra dense/sparse và đo kích thước thực tế?
- [ ] Đã đo riêng preprocessing, build, query, prediction và end-to-end latency?
- [ ] Đã báo P50/P95/P99, throughput, batch size và concurrency?
- [ ] Đã benchmark brute force cùng các index exact phù hợp?
- [ ] Nếu dùng ANN, đã đo recall@k so với exact ground truth?
- [ ] Đã đánh giá metric downstream sau tìm kiếm gần đúng hoặc nén?
- [ ] Đã kiểm tra tác động của số chiều, metric, scaling và dtype?
- [ ] Đã đo bộ nhớ sau build và peak memory khi build/query?
- [ ] Đã đánh giá chi phí insert/delete/rebuild và độ mới dữ liệu?
- [ ] Đã kiểm tra SLA, RAM, disk, cold-start và tải đồng thời?
- [ ] Đã dùng validation để chọn cấu hình và giữ test độc lập?
- [ ] Đã ghi lại phiên bản dữ liệu, index, thư viện và cấu hình benchmark?

## 14. Tổng kết

kNN thường lưu tập tham chiếu và tìm láng giềng khi dự đoán. Với ma trận dense $N\\times d$, bộ nhớ vector thô tăng theo $O(Nd)$; brute force cần khoảng $O(Nd)$ công việc cho mỗi truy vấn, chưa kể top-k, truy xuất nhãn và tiền xử lý. Vì thế, số mẫu, số chiều, dtype, metric và batch size đều ảnh hưởng chi phí.

Brute force đơn giản và chính xác; KD-tree/Ball tree có thể tăng tốc trong một số không gian; ANN như HNSW, IVF, PQ và LSH đổi một phần độ chính xác truy xuất lấy tốc độ hoặc bộ nhớ. **Recall@k** giúp đo chất lượng tìm kiếm gần đúng, nhưng cần đánh giá thêm metric dự đoán cuối cùng.

Quyết định triển khai cần dựa trên benchmark có kiểm soát: bộ nhớ thực tế, thời gian build, P50/P95/P99 latency, throughput, recall, downstream quality và chi phí cập nhật. **Phương án phù hợp là phương án đáp ứng đồng thời chất lượng dự đoán, SLA, ngân sách bộ nhớ và khả năng vận hành trên workload thật.**
