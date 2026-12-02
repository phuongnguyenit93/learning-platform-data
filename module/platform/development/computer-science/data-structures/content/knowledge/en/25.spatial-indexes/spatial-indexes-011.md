# Lời nguyền số chiều và giới hạn của giả định truy vấn nhanh

Một chỉ mục không gian có thể làm truy vấn rất nhanh khi dữ liệu nằm trong hai hoặc ba chiều: cây chia miền thành các vùng, dùng hộp giới hạn để loại bỏ phần lớn dữ liệu và chỉ kiểm tra những vùng có khả năng chứa kết quả. Nhưng khi số chiều tăng lên hàng chục, hàng trăm hoặc hàng nghìn, cách làm này có thể mất lợi thế. Nhiều vùng trở nên khó phân biệt, khoảng cách giữa các điểm có xu hướng gần nhau về mặt tương đối, và thuật toán phải thăm nhiều nhánh hơn.

Hiện tượng này thường được gọi là **lời nguyền số chiều (curse of dimensionality)**. Nó không phải một định luật nói rằng mọi thuật toán đều chậm khi tăng số chiều. Đây là tập hợp các hiệu ứng hình học, thống kê và tính toán khiến nhiều phương pháp dựa trên lân cận, phân vùng hoặc mật độ hoạt động kém hiệu quả khi số chiều tăng.

Một cây cân bằng vẫn có thể có chiều cao O(log n), nhưng truy vấn nearest-neighbor không nhất thiết chỉ đi qua O(log n) nút. Nếu cận dưới của nhiều vùng đều không đủ tốt để loại bỏ chúng, truy vấn có thể phải kiểm tra gần như toàn bộ n điểm. Vì vậy, khi làm việc với dữ liệu nhiều chiều, cần so sánh chỉ mục với quét tuần tự chính xác, đo chất lượng truy vấn và cân nhắc giảm chiều hoặc tìm kiếm gần đúng.

Bài thuộc chương **Chỉ mục không gian** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này giải thích sự tăng trưởng theo số chiều, tính thưa và tập trung khoảng cách, phân biệt số chiều biểu diễn với số chiều nội tại, phân tích giới hạn của các chỉ mục không gian và cách chọn chiến lược truy vấn phù hợp.

## 1. Số chiều biểu diễn và số chiều nội tại

Một điểm d chiều là vector:

\[
x=(x_1,x_2,\ldots,x_d).
\]

Mỗi tọa độ là một thuộc tính hoặc đặc trưng. Ví dụ:
- Điểm địa lý 2D có kinh độ và vĩ độ.
- Vật thể trong không gian 3D có x, y, z.
- Hồ sơ khách hàng có thể có hàng trăm thuộc tính.
- Một ảnh có thể được biểu diễn bởi vector đặc trưng gồm hàng trăm hoặc hàng nghìn thành phần.
- Một đoạn văn bản có thể được ánh xạ thành vector embedding nhiều chiều.

Cần phân biệt hai khái niệm:

- **Số chiều biểu diễn (ambient dimension):** số thành phần trong vector được lưu.
- **Số chiều nội tại (intrinsic dimension):** số bậc tự do cần thiết để mô tả cấu trúc biến thiên thực sự của dữ liệu, có thể nhỏ hơn nhiều so với số chiều biểu diễn.

Ví dụ, một đám mây điểm có tọa độ 3D nhưng tất cả điểm gần nằm trên một mặt phẳng. Dữ liệu được biểu diễn trong 3 chiều, song cấu trúc hình học gần 2 chiều. Tương tự, vector 100 chiều có thể nằm gần một mặt cong có số chiều nội tại thấp hơn.

Số chiều biểu diễn cao không tự động đồng nghĩa dữ liệu có số chiều nội tại cao. Tuy nhiên, chỉ mục dựa trên khoảng cách hoặc phân vùng thường chịu ảnh hưởng của cả hai: cách dữ liệu được biểu diễn và hình dạng phân bố thật của dữ liệu.

## 2. Thể tích tăng theo cấp số nhân

Giả sử mỗi chiều được chia thành b khoảng bằng nhau. Trong d chiều, số ô của lưới là:

\[
N_{cells}=b^d.
\]

Nếu chia mỗi chiều thành 10 khoảng:

| Số chiều d | Số ô 10^d |
| ---: | ---: |
| 2 | 100 |
| 3 | 1.000 |
| 4 | 10.000 |
| 6 | 1.000.000 |
| 10 | 10.000.000.000 |

Chỉ cần tăng số chiều từ 3 lên 10, số ô tăng từ một nghìn lên mười tỷ. Không thể tạo sẵn một ô cho mọi tổ hợp trong không gian nhiều chiều nếu số chiều đủ lớn.

### 2.1. Dữ liệu trở nên thưa

Giả sử có n điểm phân bố đều trên các ô. Số điểm trung bình trên một ô là:

\[
occupancy\approx\frac{n}{b^d}.
\]

Khi b^d lớn hơn n rất nhiều, phần lớn ô rỗng. Ta có thể lưu thưa bằng hash hoặc cây để không cấp phát mọi ô, nhưng điều đó không loại bỏ vấn đề hình học: mỗi điểm vẫn chiếm một vùng rất nhỏ so với toàn bộ không gian, và nhiều truy vấn cần xét nhiều vùng mới tìm được láng giềng phù hợp.

Đây là một lý do lưới đều thường hiệu quả trong 2D/3D với cell size phù hợp nhưng trở nên khó dùng khi số chiều tăng.

### 2.2. Ví dụ trực giác

Trong 2D, chia bản đồ thành 10×10 ô tạo 100 ô dễ quản lý. Trong 10D, cùng độ phân giải 10 mức mỗi chiều tạo 10 tỷ tổ hợp. Nếu chỉ có một triệu vector, gần như mọi tổ hợp đều không có dữ liệu.

Không nên nhầm “lưu cấu trúc thưa” với “không còn lời nguyền số chiều”. Cấu trúc thưa tiết kiệm bộ nhớ cho ô rỗng; nó không tự làm cho các truy vấn lân cận trở nên dễ phân biệt.

## 3. Khoảng cách giữa các điểm có xu hướng tập trung

Nhiều chỉ mục không gian dùng khoảng cách để quyết định vùng nào có thể chứa láng giềng gần nhất. Trong không gian nhiều chiều, khoảng cách giữa các điểm thường có **độ tương phản tương đối nhỏ hơn**: khoảng cách gần, trung bình và xa có thể trở nên gần nhau hơn theo tỷ lệ.

Để thấy một trường hợp cụ thể, xét hai điểm X và Y độc lập, mỗi tọa độ phân bố đều trong [0,1], và dùng khoảng cách Euclid:

\[
D^2(X,Y)=\sum_{j=1}^{d}(X_j-Y_j)^2.
\]

Với mô hình này:

\[
E[D^2]=\frac{d}{6},
\qquad
Var(D^2)=\frac{7d}{180}.
\]

Độ lệch chuẩn chia cho trung bình của bình phương khoảng cách là:

\[
\frac{\sigma(D^2)}{E[D^2]}
=\sqrt{\frac{7}{5d}}.
\]

Tỷ lệ này giảm theo 1/√d. Điều đó cho thấy bình phương khoảng cách tương đối tập trung quanh giá trị trung bình khi d tăng trong mô hình độc lập, phân bố đều này.

### 3.1. Vì sao điều này làm nearest-neighbor khó hơn?

Trong không gian thấp chiều, một điểm truy vấn có thể gần một cụm rõ rệt và xa phần lớn vùng còn lại. Một chỉ mục có thể dùng cận dưới khoảng cách tới hộp để loại bỏ nhiều vùng.

Trong không gian cao chiều, nhiều vùng có cận dưới khá giống nhau. Thuật toán khó chứng minh một vùng chắc chắn không chứa điểm tốt hơn ứng viên hiện tại. Nó phải mở rộng nhiều nhánh hơn, đôi khi gần như quét toàn bộ dữ liệu.

Đây là xu hướng thường gặp, không phải kết luận áp dụng cho mọi phân bố hoặc mọi metric. Dữ liệu có cấu trúc cụm rõ, số chiều nội tại thấp hoặc metric phù hợp vẫn có thể tạo ra độ tương phản hữu ích.

### 3.2. Khoảng cách không còn tự động là tín hiệu tốt

Nếu mọi điểm đều có khoảng cách gần nhau theo tỷ lệ, chỉ chọn điểm có khoảng cách nhỏ nhất có thể kém ý nghĩa hơn về mặt phân biệt. Một thay đổi nhỏ trong đặc trưng, chuẩn hóa hoặc metric có thể làm thay đổi thứ tự láng giềng.

Khi đó, cần hỏi:
- Khoảng cách có phản ánh khái niệm tương đồng của bài toán không?
- Những chiều nào có ý nghĩa, chiều nào chỉ là nhiễu?
- Có cần chuẩn hóa hoặc gán trọng số cho từng chiều không?
- Có thể đánh giá kết quả bằng nhãn hoặc phản hồi thực tế thay vì chỉ dựa vào khoảng cách hình học không?

## 4. Vì sao chỉ mục không gian mất khả năng prune?

Một chỉ mục tăng tốc truy vấn bằng cách chứng minh một vùng không thể chứa kết quả. Nếu cận dưới quá yếu, vùng đó không thể bị loại bỏ.

### 4.1. KD-tree

KD-tree chia dữ liệu bằng các siêu phẳng song song với trục tọa độ, thường luân phiên trục chia qua các mức.

Trong 2D hoặc 3D, các siêu phẳng và bounding box thường giúp loại bỏ nhiều nhánh. Trong d chiều:
- Tính khoảng cách tới hộp cần xét nhiều tọa độ.
- Một hộp có thể có cận dưới yếu so với khoảng cách tới ứng viên tốt nhất.
- Truy vấn nearest-neighbor có thể phải thăm nhiều nhánh hoặc nhiều lá.

Cây vẫn có thể cân bằng theo số điểm, nhưng số node được thăm trong một truy vấn không được bảo đảm là O(log n). Worst-case vẫn là O(n) điểm cần kiểm tra.

### 4.2. Quadtree và octree

Quadtree chia mỗi node thành 2² vùng; octree chia thành 2³ vùng. Nếu tổng quát hóa sang d chiều bằng cách chia đôi mỗi trục, một node có thể có:

\[
2^d
\]

vùng con. Số con tăng theo cấp số nhân, khiến chi phí node và quản lý cây nhanh chóng lớn.

Có thể dùng cấu trúc phân vùng nhị phân chỉ chia một trục mỗi lần, nhưng vấn đề prune yếu trong nhiều chiều vẫn tồn tại.

### 4.3. R-tree

R-tree tổ chức bounding box và cho phép các hộp ở cùng mức chồng lấn. Trong không gian thấp chiều, hộp thường loại bỏ được nhiều truy vấn không liên quan. Trong nhiều chiều:
- Bounding box của các nhóm dữ liệu có thể chồng lấn nhiều.
- Truy vấn giao nhiều hộp.
- Một truy vấn có thể phải mở rộng nhiều nhánh cùng lúc.

Cân bằng cây không đồng nghĩa với ít nhánh được thăm. Mức chồng lấn và độ chặt của bounding box quyết định khả năng prune.

### 4.4. Ball tree và metric tree

Ball tree bao các điểm bằng những quả cầu và dùng khoảng cách tới tâm/bán kính để tạo cận. Đây là cách tránh một số nhược điểm của phân vùng theo trục. Tuy nhiên, nếu khoảng cách giữa các điểm tập trung hoặc các quả cầu bao phủ phần lớn dữ liệu, cận cũng trở nên yếu và truy vấn có thể phải thăm nhiều node.

### 4.5. So sánh giới hạn

| Cấu trúc | Cách prune | Vấn đề khi số chiều cao |
| --- | --- | --- |
| KD-tree | Siêu phẳng và hộp theo trục | Nhiều nhánh có thể còn khả năng chứa kết quả |
| Quadtree/octree tổng quát | Phân chia mỗi chiều | Số con 2^d tăng nhanh |
| R-tree | Bounding box | Hộp chồng lấn và truy vấn giao nhiều nhánh |
| Ball tree | Cận khoảng cách tới quả cầu | Cận có thể yếu khi khoảng cách tập trung |
| Linear scan | Không prune | Chi phí dự đoán được O(nd), không có overhead chỉ mục |

## 5. Cây cân bằng không đồng nghĩa truy vấn nhanh

Một nhầm lẫn phổ biến là thấy cây có chiều cao O(log n) rồi kết luận mọi truy vấn cũng O(log n).

Chiều cao chỉ giới hạn số bước trên **một đường đi** từ gốc tới lá. Truy vấn nearest-neighbor có thể mở rộng nhiều đường:
- Đường chính chứa điểm ứng viên tốt nhất.
- Các nhánh khác vẫn có cận dưới nhỏ hơn khoảng cách ứng viên.
- Thuật toán phải kiểm tra chúng trước khi kết luận không còn điểm tốt hơn.

Nếu truy vấn thăm q node và kiểm tra c điểm, chi phí có thể được mô tả gần đúng là O(q·cost_bound + c·d), trong đó tính cận hoặc khoảng cách trong vector d chiều cũng tốn theo d. Khi q gần số node hoặc c gần n, lợi ích so với quét tuần tự giảm mạnh.

Vì vậy, cần đo **số node được thăm và số điểm được tính khoảng cách**, không chỉ đo chiều cao hoặc thời gian xây cây.

## 6. Quét tuần tự chính xác là baseline quan trọng

Với n vector, mỗi vector có d chiều, tìm nearest-neighbor chính xác bằng cách tính khoảng cách tới từng vector tốn:

\[
O(nd)
\]

thời gian và O(1) bộ nhớ phụ nếu chỉ giữ ứng viên tốt nhất. Với top-k, có thể giữ heap kích thước k để tốn O(n log k) thêm cho việc duy trì ứng viên, ngoài O(nd) tính khoảng cách.

Quét tuần tự nghe có vẻ chậm vì phải xem mọi điểm, nhưng có các lợi thế:
- Truy cập mảng liên tục, tận dụng cache và vectorization.
- Không có overhead duyệt node, con trỏ và bounding box.
- Dễ song song hóa trên CPU/GPU.
- Kết quả chính xác và đơn giản để kiểm chứng.
- Chi phí gần tuyến tính theo số phần tử, dễ dự đoán.

### 6.1. Ví dụ quy mô

Với 100.000 vector, mỗi vector 768 chiều, một lần quét cần khoảng:

\[
100{,}000\times768=76{,}800{,}000
\]

phép so sánh/thao tác thành phần tọa độ cho khoảng cách Euclid bình phương, chưa tính chi phí cộng và chọn ứng viên. Đây là khối lượng đáng kể, nhưng có thể vẫn cạnh tranh với một chỉ mục phải mở rộng nhiều node và truy cập bộ nhớ rời rạc.

Không có ngưỡng n hoặc d duy nhất mà tại đó scan luôn thắng. Kết quả phụ thuộc phần cứng, kiểu số, số truy vấn, tần suất cập nhật, batch size và chất lượng pruning của index.

### 6.2. Cài đặt baseline nearest-neighbor chính xác

~~~python
import heapq
import math


def squared_l2(a, b):
    if len(a) != len(b):
        raise ValueError("hai vector phải có cùng số chiều")

    return math.fsum(
        (float(x) - float(y)) ** 2
        for x, y in zip(a, b)
    )


def exact_top_k(points, query, k):
    query = tuple(query)

    if not isinstance(k, int) or isinstance(k, bool):
        raise TypeError("k phải là số nguyên")
    if k < 0:
        raise ValueError("k không được âm")
    if k == 0:
        return []

    def scored_points():
        for index, point in enumerate(points):
            if len(point) != len(query):
                raise ValueError("vector có số chiều không nhất quán")

            yield (
                squared_l2(point, query),
                index,
                point,
            )

    # Kết quả gồm (khoảng cách bình phương, chỉ số, vector).
    # Chỉ số giúp phân xử hòa khoảng cách một cách ổn định.
    return heapq.nsmallest(k, scored_points())
~~~

Hàm dùng khoảng cách Euclid bình phương vì căn bậc hai không làm thay đổi thứ tự khoảng cách không âm. Với k nhỏ, heap giữ số ứng viên giới hạn; chi phí tổng quát là O(nd+n log k), bộ nhớ phụ O(k). Nếu chỉ cần một láng giềng, có thể giữ một ứng viên tốt nhất trong vòng lặp và đạt O(nd) thời gian, O(1) bộ nhớ phụ.

Đây là baseline chính xác để:
- Đối chiếu kết quả của chỉ mục.
- Đo xem index có thực sự giảm số phép tính khoảng cách không.
- Tạo ground truth để đánh giá approximate nearest-neighbor.
- Quyết định có cần cấu trúc phức tạp hơn hay không.

## 7. Số chiều nội tại thấp có thể cứu chỉ mục

Dữ liệu có thể được lưu trong d chiều nhưng nằm gần một cấu trúc có số chiều nội tại m nhỏ hơn nhiều, với m << d.

Ví dụ:
- Vector 100 chiều được tạo từ 5 biến tiềm ẩn.
- Điểm 3D nằm gần một mặt phẳng.
- Dữ liệu cảm biến có nhiều kênh nhưng các kênh tương quan mạnh.
- Embedding có nhiều thành phần nhưng phần lớn biến thiên tập trung trong một không gian con.

Trong trường hợp đó, một phép biến đổi phù hợp có thể biểu diễn dữ liệu bằng ít chiều hơn mà vẫn giữ thông tin quan trọng.

Tuy nhiên, số chiều nội tại thấp không bảo đảm mọi index đều hoạt động tốt:
- Cấu trúc có thể cong hoặc phi tuyến.
- Một phép chiếu tuyến tính có thể làm méo khoảng cách.
- Trục phân vùng của KD-tree có thể không căn theo manifold.
- Nhiễu ở các chiều còn lại vẫn làm suy yếu cận.

Cần đánh giá trên phân bố thật thay vì chỉ đếm số cột của ma trận.

## 8. Giảm chiều và chọn đặc trưng

Giảm chiều nhằm loại bỏ thông tin dư thừa hoặc biểu diễn dữ liệu trong không gian nhỏ hơn. Một số phương pháp:

### 8.1. Feature selection

Chọn một tập con đặc trưng có ý nghĩa:
- Loại cột hằng hoặc gần hằng.
- Loại đặc trưng trùng lặp hoặc tương quan quá cao nếu chúng không mang thông tin bổ sung.
- Dùng kiến thức miền để bỏ đặc trưng không liên quan.
- Dùng tiêu chí thống kê hoặc mô hình có giám sát để chọn đặc trưng.

Ưu điểm là kết quả vẫn có ý nghĩa theo các thuộc tính gốc. Nhược điểm là có thể bỏ mất tổ hợp thông tin chỉ xuất hiện khi kết hợp nhiều chiều.

### 8.2. PCA

Principal Component Analysis (PCA) tìm các hướng tuyến tính giải thích nhiều phương sai của dữ liệu, rồi chiếu vector vào một số thành phần chính.

PCA hữu ích khi:
- Nhiều chiều tương quan tuyến tính.
- Dữ liệu có phương sai tập trung ở một số hướng.
- Cần giảm kích thước vector trước khi xây index.

Nhưng PCA tối đa hóa phương sai được giữ lại, không trực tiếp tối ưu thứ hạng nearest-neighbor. Một chiều có phương sai thấp vẫn có thể mang thông tin phân biệt quan trọng cho truy vấn.

Sau PCA, phải đo lại chất lượng nearest-neighbor hoặc truy vấn ứng dụng; không chỉ dựa vào tỷ lệ phương sai giữ lại.

### 8.3. Random projection

Random projection ánh xạ vector sang không gian thấp hơn bằng một ma trận chiếu ngẫu nhiên. Với một tập hữu hạn n điểm và metric Euclid, bổ đề Johnson–Lindenstrauss cho biết có thể chọn số chiều mới cỡ:

\[
k=O\left(\frac{\log n}{\varepsilon^2}\right)
\]

để giữ khoảng cách từng cặp điểm trong sai số tương đối khoảng (1±ε), với xác suất cao và các điều kiện của định lý.

Ý nghĩa:
- Có thể giảm số chiều mà vẫn giữ tương đối khoảng cách giữa các điểm trong tập.
- Chi phí tính toán và bộ nhớ cho vector có thể giảm.
- Không phải phép chiếu tùy ý nào cũng bảo toàn khoảng cách.
- Hằng số, phân bố dữ liệu và ε ảnh hưởng kích thước cần dùng.

Random projection bảo toàn khoảng cách trong một mức sai số, không bảo đảm mọi thứ hạng nearest-neighbor sẽ không đổi khi các khoảng cách gần nhau.

## 9. Chọn metric và chuẩn hóa đặc trưng

Trong không gian nhiều chiều, metric quyết định điều gì được coi là gần. Không nên mặc định Euclidean luôn phù hợp.

### 9.1. Chuẩn hóa

Nếu một chiều đo thu nhập theo hàng triệu và một chiều đo số lần truy cập từ 0 đến 10, Euclidean distance có thể bị chiều thu nhập chi phối chỉ vì thang đo lớn hơn.

Các cách xử lý:
- Standardization: trừ trung bình, chia độ lệch chuẩn.
- Min-max scaling: đưa giá trị vào một khoảng đã chọn.
- L2 normalization: chuẩn hóa vector về độ dài 1.
- Gán trọng số theo ý nghĩa nghiệp vụ.

Chuẩn hóa phải dựa trên semantics. Nếu độ lớn tuyệt đối là tín hiệu quan trọng, L2 normalization có thể làm mất thông tin.

### 9.2. Euclidean và cosine

Euclidean đo độ dài chênh lệch vector. Cosine similarity đo góc giữa hai vector:

\[
cos(x,y)=\frac{x\cdot y}{\|x\|\|y\|}.
\]

Với hai vector đã chuẩn hóa L2 về độ dài 1:

\[
\|x-y\|^2=2-2cos(x,y).
\]

Vì vậy, xếp hạng theo Euclidean distance và cosine similarity tương đương trên các vector đơn vị. Nếu vector chưa chuẩn hóa, hai tiêu chí có thể xếp hạng khác nhau.

### 9.3. Metric khác

- Manhattan (L1): tổng trị tuyệt đối chênh lệch từng chiều.
- Minkowski: họ metric tổng quát hóa L1 và L2.
- Hamming: số vị trí khác nhau, phù hợp vector rời rạc hoặc bit.
- Cosine distance/similarity: thường dùng cho hướng vector.
- Mahalanobis: xét covariance và tương quan giữa các chiều, nếu ma trận covariance được ước lượng ổn định.

Metric phải phù hợp bài toán. Đổi metric có thể cải thiện chất lượng tương đồng nhưng cũng thay đổi khả năng prune và cấu trúc index phù hợp.

## 10. Tìm kiếm gần đúng (Approximate Nearest Neighbor)

Nếu truy vấn chính xác phải kiểm tra quá nhiều điểm, có thể chấp nhận trả về các láng giềng rất gần thay vì bảo đảm chính xác tuyệt đối. Đây là bài toán **Approximate Nearest Neighbor (ANN)**.

Một hệ thống ANN thường:
1. Xây index hoặc phân cụm dữ liệu.
2. Dùng cấu trúc đó để lấy một tập ứng viên nhỏ.
3. Tính lại khoảng cách chính xác trên các ứng viên.
4. Trả về top-k theo metric gốc.

### 10.1. Các hướng tiếp cận

| Phương pháp | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| Locality-Sensitive Hashing (LSH) | Điểm gần có xác suất rơi vào cùng bucket cao hơn | Nhiều bảng hash tăng recall nhưng tốn bộ nhớ/thời gian |
| HNSW | Đồ thị láng giềng nhiều tầng để điều hướng tới vùng gần | Tốn bộ nhớ cho liên kết; cập nhật và tham số ảnh hưởng chất lượng |
| IVF | Chia vector thành các cụm, chỉ dò một số cụm gần query | Dò ít cụm nhanh hơn nhưng có thể bỏ sót cụm chứa láng giềng thật |
| Product Quantization (PQ) | Nén vector thành mã ngắn để tính khoảng cách xấp xỉ | Giảm bộ nhớ nhưng có sai số lượng tử hóa |
| Graph-based ANN | Duyệt đồ thị láng giềng theo greedy/best-first | Hiệu năng phụ thuộc chất lượng đồ thị và tham số tìm kiếm |

Không có phương pháp ANN nào bảo đảm recall tuyệt đối trong mọi dữ liệu với chi phí thấp. Cần điều chỉnh số ứng viên, số cụm, độ rộng tìm kiếm hoặc số bảng hash theo yêu cầu.

### 10.2. Recall@k

Nếu kết quả chính xác là tập E_k và kết quả gần đúng là A_k, với k phần tử được yêu cầu, có thể đo:

\[
Recall@k=\frac{|A_k\cap E_k|}{k}.
\]

Recall cao nghĩa là phần lớn láng giềng thật nằm trong kết quả gần đúng. Cần đo cùng latency và bộ nhớ vì tăng recall thường đòi hỏi mở rộng nhiều ứng viên hơn.

### 10.3. Exact reranking

Một chiến lược phổ biến là dùng index xấp xỉ để lấy nhiều hơn k ứng viên, rồi tính khoảng cách chính xác trên vector gốc và chọn top-k. Bước reranking không khôi phục được một điểm đã bị index bỏ sót, nhưng giúp thứ tự trong tập ứng viên chính xác theo metric gốc.

## 11. Cách đánh giá index nhiều chiều

Một benchmark có ích nên so sánh ít nhất:
- Linear scan chính xác.
- Index chính xác nếu có.
- ANN với vài mức tham số recall/latency.

Các chỉ số nên ghi:
- Build time: thời gian xây index.
- Query latency: p50, p95 hoặc p99, không chỉ trung bình.
- Throughput: số truy vấn mỗi giây khi chạy batch/concurrent.
- Recall@k hoặc precision@k nếu dùng ANN.
- Memory footprint: dữ liệu gốc, index và metadata.
- Update cost: chi phí insert/delete hoặc rebuild.
- Số điểm thực sự được tính khoảng cách.
- Số node/bucket được thăm nếu cấu trúc cho phép đo.

Phải dùng cùng:
- Tập dữ liệu và query set.
- Metric và cách chuẩn hóa.
- k và điều kiện lọc.
- Phần cứng, batch size và chế độ concurrency.
- Quy trình warm-up và đo lặp.

Không nên so một index đã warm cache với một scan lạnh, hoặc so metric khác nhau rồi kết luận cấu trúc nào tốt hơn.

## 12. Chọn cấu trúc theo số chiều và workload

| Tình huống | Lựa chọn nên thử | Lý do |
| --- | --- | --- |
| 2D/3D, dữ liệu phân bố không quá lệch | Quadtree/octree, grid, R-tree | Phân vùng hình học có khả năng prune tốt |
| Dữ liệu nhiều chiều nhưng intrinsic dimension thấp | KD-tree, ball tree sau biến đổi phù hợp | Có thể khai thác cấu trúc thấp chiều |
| Vector vài chục chiều, n vừa | Benchmark KD-tree/ball tree với scan | Hiệu quả phụ thuộc phân bố và n |
| Vector hàng trăm/hàng nghìn chiều, n vừa | Exact vectorized scan | Sequential access có thể cạnh tranh với index |
| Vector nhiều chiều, n rất lớn, cần latency thấp | ANN như HNSW, IVF/PQ hoặc LSH | Giảm số ứng viên phải so sánh |
| Dữ liệu nhiều chiều có feature dư thừa | Feature selection, PCA hoặc random projection | Giảm chi phí mỗi khoảng cách |
| Cần kết quả chính xác tuyệt đối | Linear scan hoặc index có thể chứng minh prune đúng | Không chấp nhận bỏ sót láng giềng |
| Cập nhật liên tục | Cân nhắc chi phí cập nhật/rebuild của index | Index tĩnh có thể không phù hợp |

Bảng chỉ là điểm khởi đầu. Cần benchmark với dữ liệu và truy vấn thật; không chọn chỉ dựa vào số chiều.

## 13. Những lỗi thường gặp

1. **Cho rằng cây cân bằng thì nearest-neighbor luôn O(log n).** Truy vấn có thể thăm nhiều nhánh.
2. **Dùng lưới đều với số chiều lớn mà không tính b^d.** Số ô tăng theo cấp số nhân.
3. **Tin rằng sparse storage loại bỏ lời nguyền số chiều.** Nó tiết kiệm ô rỗng nhưng không bảo đảm pruning hiệu quả.
4. **Mặc định Euclidean distance luôn có ý nghĩa.** Metric phải phản ánh khái niệm tương đồng của bài toán.
5. **Bỏ qua scale của từng đặc trưng.** Chiều có biên độ lớn có thể chi phối khoảng cách.
6. **Dùng PCA rồi cho rằng nearest-neighbor được bảo toàn.** PCA giữ phương sai, không tối ưu trực tiếp thứ hạng lân cận.
7. **Nhầm ambient dimension với intrinsic dimension.** Số cột của vector không cho biết đầy đủ cấu trúc hình học.
8. **Báo O(log n) chỉ từ chiều cao cây.** Phải tính số nhánh và số điểm thực tế được thăm.
9. **Không có linear scan baseline.** Có thể dùng một index phức tạp nhưng chậm hơn quét mảng.
10. **Đánh giá ANN chỉ bằng latency.** Cần đo recall@k cùng bộ nhớ và throughput.
11. **So sánh benchmark không cùng metric hoặc chuẩn hóa.** Kết quả không còn công bằng.
12. **Dùng khoảng cách tới tâm hộp làm cận dưới.** Cận an toàn phải dựa trên khoảng cách tối thiểu tới toàn bộ vùng.
13. **Chỉ dùng số chiều để chọn cấu trúc.** Cần xét n, phân bố, số chiều nội tại, số truy vấn và tần suất cập nhật.
14. **Bỏ qua chi phí build và update.** Một index query nhanh nhưng xây lại quá đắt có thể không phù hợp.
15. **Giả định ANN luôn trả kết quả chính xác.** ANN đánh đổi recall để giảm thời gian và số ứng viên.

## 14. Bài tập tự luyện và gợi ý

**Bài 1.** Mỗi chiều được chia thành 10 khoảng. Có bao nhiêu ô trong không gian 5 chiều?

*Gợi ý:* 10^5 = 100.000 ô.

**Bài 2.** Nếu có n=1.000 điểm và lưới 10 ô trên mỗi chiều trong không gian 6D, số điểm trung bình trên một ô là bao nhiêu?

*Gợi ý:* Có 10^6 ô; occupancy trung bình là 1.000/1.000.000 = 0,001.

**Bài 3.** Với X,Y độc lập và đều trên [0,1]^d, kỳ vọng bình phương khoảng cách Euclid là bao nhiêu?

*Gợi ý:* d/6.

**Bài 4.** Vì sao một KD-tree cân bằng vẫn có thể truy vấn nearest-neighbor gần O(n)?

*Gợi ý:* Cận dưới của nhiều vùng không đủ lớn để prune; thuật toán phải mở rộng nhiều nhánh.

**Bài 5.** Tại sao quadtree tổng quát hóa sang d chiều có thể có quá nhiều con?

*Gợi ý:* Chia đôi mỗi trục tạo 2^d vùng con tại một node.

**Bài 6.** Phân biệt ambient dimension và intrinsic dimension bằng ví dụ điểm 3D nằm trên mặt phẳng.

*Gợi ý:* Ambient dimension là 3; intrinsic dimension gần 2.

**Bài 7.** Nếu vector đã được chuẩn hóa L2, quan hệ giữa Euclidean distance và cosine similarity là gì?

*Gợi ý:* ||x-y||² = 2 - 2cos(x,y), nên hai tiêu chí xếp hạng tương đương.

**Bài 8.** PCA giữ phương sai lớn nhất. Vì sao điều đó không bảo đảm giữ nguyên nearest-neighbor?

*Gợi ý:* Chiều phương sai nhỏ vẫn có thể mang thông tin phân biệt; PCA không tối ưu trực tiếp thứ hạng lân cận.

**Bài 9.** ANN trả về 8 trong 10 láng giềng chính xác khi yêu cầu k=10. Recall@10 bằng bao nhiêu?

*Gợi ý:* 8/10 = 0,8 hay 80%.

**Bài 10.** Một tập dữ liệu 768 chiều chỉ có vài nghìn vector. Có nên mặc định xây HNSW không?

*Gợi ý:* Không. Hãy benchmark exact scan trước; quy mô vừa và truy cập tuần tự có thể đủ nhanh, đơn giản và chính xác.

## 15. Ghi nhớ trọng tâm

- Lời nguyền số chiều là tập hợp hiệu ứng khiến nhiều phương pháp dựa trên khoảng cách, mật độ và phân vùng khó hoạt động hiệu quả khi số chiều tăng.
- Nếu chia mỗi chiều thành b mức, số ô tăng thành b^d; lưới 10 mức trong 10 chiều có 10 tỷ ô.
- Với nhiều phân bố, khoảng cách tương đối giữa các điểm có xu hướng tập trung khi số chiều tăng; cận prune vì thế có thể yếu.
- Chiều cao O(log n) của cây không đồng nghĩa nearest-neighbor query chỉ thăm O(log n) node.
- KD-tree, R-tree, ball tree và quadtree/octree đều có thể suy giảm pruning trong không gian cao chiều theo những cách khác nhau.
- Ambient dimension là số chiều biểu diễn; intrinsic dimension mô tả số bậc tự do thực sự của dữ liệu.
- Linear scan chính xác có chi phí O(nd), truy cập tuần tự và là baseline bắt buộc nên đo.
- Feature selection, PCA và random projection có thể giảm chi phí nhưng phải đánh giá mức bảo toàn thông tin và thứ hạng lân cận.
- Metric và chuẩn hóa phải phản ánh semantics của bài toán; Euclidean và cosine tương đương về thứ hạng trên vector đơn vị.
- ANN giảm số ứng viên bằng cách chấp nhận khả năng bỏ sót; đo recall@k cùng latency, throughput và bộ nhớ.
- Chọn index theo n, d, intrinsic dimension, phân bố, metric, workload cập nhật và yêu cầu chính xác; không dựa riêng vào số chiều.

Khi một chỉ mục không gian bắt đầu chậm ở dữ liệu nhiều chiều, hãy kiểm tra số node và số vector thực sự được thăm trước khi thay cấu trúc. So sánh với exact scan, xác định metric và số chiều nội tại, rồi mới thử giảm chiều hoặc ANN. Cách đánh giá đó giúp biết liệu vấn đề nằm ở hình học dữ liệu, phép đo tương đồng hay chi phí của chính cấu trúc chỉ mục.
