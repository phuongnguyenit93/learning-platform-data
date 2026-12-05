# Đếm phép so sánh, lần cấp phát hoặc truy cập dữ liệu

Độ phức tạp tiệm cận mô tả tốc độ tăng của chi phí thuật toán khi kích thước đầu vào tăng. Để kiểm tra mô hình đó bằng thực nghiệm, ta cần quan sát những sự kiện cụ thể xảy ra khi chương trình chạy. Ba loại sự kiện thường hữu ích là phép so sánh, lần cấp phát bộ nhớ và lần truy cập dữ liệu.

Đếm các sự kiện này giúp trả lời những câu hỏi khác nhau. Số phép so sánh cho biết thuật toán thực hiện bao nhiêu lần kiểm tra thứ tự hoặc điều kiện. Số lần cấp phát và lượng byte được yêu cầu cho biết cách thuật toán sử dụng bộ nhớ động. Số lần đọc, ghi hoặc truy cập phần tử cho biết thuật toán di chuyển và sử dụng dữ liệu ra sao.

Các bộ đếm chỉ có ý nghĩa khi quy tắc đếm được định nghĩa rõ. Một lần gọi comparator có thể được tính là một phép so sánh ba ngôi, trong khi hai biểu thức quan hệ riêng có thể được tính thành hai phép so sánh. Một lần gọi allocator không đồng nghĩa với một cache miss. Một lần đọc phần tử trong mã nguồn cũng không nhất thiết tạo ra một lần truy cập DRAM, vì CPU có cache, prefetch và tối ưu hóa lệnh.

Bài học này xây dựng mô hình đếm sự kiện, hướng dẫn đặt bộ đếm trong mã, phân tích ví dụ tìm kiếm và sắp xếp, phân biệt số lần cấp phát với bộ nhớ đỉnh, rồi thiết lập quy trình đo có thể lặp lại. Mục tiêu là dùng số liệu thực nghiệm để kiểm tra giả thuyết về thời gian và bộ nhớ, đồng thời hiểu vì sao các bộ đếm khác nhau có thể dẫn đến kết luận khác nhau.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của bộ đếm sự kiện trong phân tích thuật toán.
- Định nghĩa chính xác một phép so sánh và chọn quy tắc đếm nhất quán.
- Đếm số lần gọi comparator trong tìm kiếm nhị phân và sắp xếp chèn.
- Phân biệt số lần cấp phát, số byte yêu cầu, số lần giải phóng và bộ nhớ đỉnh.
- Phân tích chi phí cấp phát khi mảng động tăng dung lượng.
- Phân biệt truy cập logic trong chương trình với truy cập bộ nhớ phần cứng.
- Đếm lần đọc, ghi và truy cập phần tử bằng các wrapper hoặc bộ đếm.
- Tránh đếm trùng hoặc bỏ sót sự kiện khi thêm instrumentation.
- So sánh bộ đếm giữa các kích thước và phân phối đầu vào.
- Chuẩn hóa số đếm theo n hoặc theo số thao tác nghiệp vụ.
- Nhận biết ảnh hưởng của instrumentation, tối ưu trình biên dịch và tính song song.
- Thiết kế thí nghiệm có thể lặp lại và báo cáo kết quả có đủ ngữ cảnh.

## 2. Vì sao cần đếm sự kiện?

### 2.1. Từ mô hình chi phí đến số liệu

Một mô hình phân tích có thể biểu diễn thời gian chạy dưới dạng:

\[
T(n)=aC(n)+bA(n)+cR(n)+dW(n)+T_0,
\]

trong đó:

- \(C(n)\): số phép so sánh.
- \(A(n)\): số lần cấp phát.
- \(R(n)\): số lần đọc dữ liệu.
- \(W(n)\): số lần ghi dữ liệu.
- a, b, c, d: chi phí trung bình tương ứng trong một môi trường cụ thể.
- \(T_0\): chi phí cố định như khởi tạo và gọi hàm.

Đây là mô hình gần đúng. Chi phí thực tế có thể phụ thuộc cache, phân nhánh, kích thước dữ liệu, bộ cấp phát, mức song song và trạng thái hệ thống. Tuy vậy, đếm sự kiện giúp tách một phần nguyên nhân khỏi thời gian tổng thể.

Ví dụ, hai thuật toán có thời gian gần nhau trên dữ liệu nhỏ nhưng số phép so sánh tăng theo các quy luật khác nhau. Khi n tăng, khác biệt có thể trở nên rõ hơn. Ngược lại, hai thuật toán có số phép so sánh tương đương vẫn có thể khác nhau về thời gian vì một thuật toán truy cập tuần tự còn thuật toán kia nhảy ngẫu nhiên qua bộ nhớ.

### 2.2. Bộ đếm trả lời câu hỏi nào?

| Bộ đếm | Câu hỏi chính | Điều không thể suy ra trực tiếp |
|---|---|---|
| So sánh | Bao nhiêu lần đánh giá quan hệ hoặc thứ tự? | Thời gian mỗi phép so sánh |
| Lần cấp phát | Bao nhiêu yêu cầu cấp phát động? | Bộ nhớ đỉnh hoặc số cache miss |
| Byte cấp phát | Tổng dung lượng được yêu cầu là bao nhiêu? | Dung lượng vật lý thực sự giữ lại |
| Lần đọc | Chương trình đọc bao nhiêu phần tử hoặc trường dữ liệu? | Số lần đọc từ DRAM |
| Lần ghi | Chương trình ghi bao nhiêu phần tử hoặc trường dữ liệu? | Số lần ghi xuống bộ nhớ chính |
| Cache miss | Bao nhiêu lần truy cập không tìm thấy trong một cấp cache? | Số truy cập logic của chương trình nếu không có ánh xạ phù hợp |

Không nên gộp các cột này thành một con số duy nhất nếu chúng mô tả các nguồn chi phí khác nhau.

### 2.3. Bộ đếm tĩnh và bộ đếm động

**Đếm tĩnh** xem xét cấu trúc mã hoặc số lần một câu lệnh có thể được thực thi theo mô hình. Nó hữu ích khi suy ra công thức lý thuyết.

**Đếm động** tăng bộ đếm khi sự kiện thực sự xảy ra trong một lần chạy. Kết quả phụ thuộc dữ liệu đầu vào, nhánh điều khiển và trạng thái chương trình.

Ví dụ, vòng lặp tìm kiếm tuyến tính có thể đọc tối đa n phần tử. Trên dữ liệu có phần tử cần tìm ở đầu mảng, số lần đọc có thể chỉ là 1; trên dữ liệu không có phần tử đó, số lần đọc là n.

## 3. Định nghĩa một phép so sánh

### 3.1. So sánh là một sự kiện logic

Một phép so sánh là một lần thuật toán yêu cầu đánh giá quan hệ giữa hai giá trị hoặc giữa một giá trị với điều kiện. Trong phân tích sắp xếp, ta thường đếm lần gọi comparator để xác định thứ tự của hai khóa.

Ví dụ:

~~~text
if a < b:
    ...
~~~

có thể được tính là một phép so sánh.

Nhưng đoạn:

~~~text
if a < b:
    ...
else if a == b:
    ...
~~~

có thể thực hiện hai phép so sánh trên đường đi vào nhánh thứ hai. Quy tắc đếm phải phản ánh đúng số lần đánh giá thực tế.

### 3.2. Comparator ba ngôi

Một comparator có thể trả về:

- Giá trị âm nếu a đứng trước b.
- 0 nếu a tương đương b theo thứ tự.
- Giá trị dương nếu a đứng sau b.

Mỗi lần gọi comparator được tính là một sự kiện so sánh, dù phần triển khai bên trong có thể đọc nhiều trường dữ liệu.

Cách đếm này hữu ích khi so sánh các thuật toán sắp xếp, vì mỗi thuật toán gọi cùng một giao diện comparator.

Tuy nhiên, nếu comparator xử lý chuỗi, đối tượng lớn hoặc khóa nhiều trường, chi phí của một lần gọi có thể khác đáng kể. Khi đó có thể đếm thêm số ký tự, số trường hoặc số phép so sánh nguyên thủy bên trong comparator.

### 3.3. Không đếm nhầm phép gán là phép so sánh

Các thao tác sau có ý nghĩa khác nhau:

- So sánh hai khóa.
- Kiểm tra điều kiện vòng lặp.
- Gán giá trị.
- Tăng chỉ số.
- Đọc một phần tử.
- Ghi một phần tử.

Một mô hình có thể đếm tất cả chúng, nhưng phải đặt chúng vào các bộ đếm riêng. Nếu mục tiêu là đếm số phép so sánh khóa, không cộng phép gán chỉ số vào cùng bộ đếm.

### 3.4. Điều kiện vòng lặp

Điều kiện như i nhỏ hơn n cũng là một phép so sánh theo nghĩa máy thực thi đánh giá quan hệ. Nhưng trong phân tích thuật toán sắp xếp, người ta thường phân biệt:

- So sánh khóa: xác định thứ tự hai phần tử.
- So sánh điều khiển: kiểm tra chỉ số hoặc điều kiện dừng.

Nên báo cáo riêng nếu cả hai có ý nghĩa. Không thay đổi quy tắc giữa các thuật toán đang so sánh.

## 4. Đếm phép so sánh trong thuật toán tìm kiếm

### 4.1. Tìm kiếm tuyến tính

Tìm kiếm tuyến tính kiểm tra lần lượt các phần tử:

~~~text
LinearSearch(A, x):
    for i = 0 .. n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Nếu phần tử ở vị trí đầu tiên, chỉ có một phép so sánh khóa. Nếu phần tử ở vị trí cuối, có n phép so sánh. Nếu không tồn tại, cũng có n phép so sánh.

Với vị trí xuất hiện phân bố đều và giả sử chắc chắn có phần tử cần tìm, số phép so sánh trung bình là:

\[
\frac{1+2+\cdots+n}{n}
=
\frac{n+1}{2}.
\]

Nếu xác suất không tìm thấy cũng đáng kể, cần thêm trường hợp không tìm thấy vào mô hình trung bình.

### 4.2. Tìm kiếm nhị phân

Tìm kiếm nhị phân yêu cầu mảng đã được sắp xếp. Mỗi bước chọn phần tử giữa và loại bỏ khoảng không còn chứa khóa.

Nếu dùng một comparator ba ngôi cho mỗi phần tử giữa, mỗi vòng lặp tạo một lần gọi comparator.

Với cách chia đôi khoảng tìm kiếm, số lần so sánh trong trường hợp xấu nhất bị chặn bởi:

\[
C_{\max}(n)\le\lceil\log_2(n+1)\rceil.
\]

Nếu triển khai bằng hai phép kiểm tra riêng như so sánh nhỏ hơn rồi so sánh bằng, số phép so sánh nguyên thủy có thể lớn hơn số vòng lặp. Khi báo cáo, hãy nói rõ đang đếm comparator hay toán tử quan hệ.

### 4.3. So sánh hai phương pháp

| Kích thước n | Tuyến tính, trường hợp xấu nhất | Nhị phân, cận comparator |
|---:|---:|---:|
| 8 | 8 | 4 |
| 64 | 64 | 7 |
| 1.024 | 1.024 | 11 |
| 1.048.576 | 1.048.576 | 21 |

Bảng minh họa số sự kiện theo mô hình comparator ba ngôi. Tìm kiếm nhị phân còn cần dữ liệu được sắp xếp và chi phí tạo thứ tự đó có thể đáng kể. Không nên so sánh riêng thao tác tìm kiếm nếu ứng dụng phải sắp xếp dữ liệu trước mỗi truy vấn.

## 5. Đếm phép so sánh trong sắp xếp chèn

### 5.1. Mã giả

~~~text
InsertionSort(A):
    for i = 1 .. n - 1:
        key = A[i]
        j = i - 1

        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = key
~~~

Ta đếm riêng số lần comparator đánh giá quan hệ giữa A[j] và key. Điều kiện j không âm là so sánh điều khiển và được theo dõi riêng nếu cần.

### 5.2. Trường hợp tốt nhất

Nếu mảng đã tăng dần, mỗi vòng ngoài chỉ so sánh khóa một lần rồi dừng.

Với n phần tử:

\[
C_{\mathrm{best}}(n)=n-1.
\]

Do đó số phép so sánh khóa là \(\Theta(n)\).

### 5.3. Trường hợp xấu nhất

Nếu mảng giảm dần, ở vòng ngoài thứ i, khóa phải được so sánh với i phần tử trước đó.

Tổng số phép so sánh khóa là:

\[
C_{\mathrm{worst}}(n)
=
1+2+\cdots+(n-1)
=
\frac{n(n-1)}{2}.
\]

Do đó:

\[
C_{\mathrm{worst}}(n)=\Theta(n^2).
\]

### 5.4. Trường hợp trung bình

Nếu thứ tự đầu vào là hoán vị ngẫu nhiên và các khóa phân biệt, số lần dịch chuyển có liên hệ với số nghịch thế. Số nghịch thế kỳ vọng là:

\[
\mathbb{E}[I]=\frac{n(n-1)}{4}.
\]

Số so sánh khóa cũng tăng bậc \(\Theta(n^2)\), dù công thức chính xác còn phụ thuộc cách kiểm tra điều kiện biên và quy ước đếm.

### 5.5. Vì sao cần ghi rõ dữ liệu?

Nếu chỉ chạy trên mảng đã sắp xếp, ta sẽ quan sát gần n phép so sánh và có thể kết luận sai rằng thuật toán luôn tuyến tính. Muốn đánh giá đầy đủ, phải thử các phân phối như:

- Đã tăng dần.
- Giảm dần.
- Hoán vị ngẫu nhiên.
- Nhiều khóa trùng nhau.
- Gần tăng dần với một số phần tử lệch vị trí.

Đặc điểm đầu vào là một phần của kết quả thực nghiệm.

## 6. Đếm lần cấp phát bộ nhớ

### 6.1. Những đại lượng cần tách biệt

Khi nói về cấp phát, nên phân biệt ít nhất bốn đại lượng:

1. **Số yêu cầu cấp phát:** số lần chương trình gọi allocator.
2. **Tổng byte yêu cầu:** tổng dung lượng của các yêu cầu cấp phát trong toàn bộ lần chạy.
3. **Số lần giải phóng:** số lần chương trình trả vùng nhớ về allocator.
4. **Bộ nhớ đỉnh đang sống:** dung lượng vùng nhớ đã cấp phát nhưng chưa giải phóng tại thời điểm sử dụng cao nhất.

Ví dụ, chương trình cấp phát rồi giải phóng một vùng 1 MB một nghìn lần có thể có tổng byte yêu cầu khoảng 1 GB, nhưng bộ nhớ đỉnh không nhất thiết vượt 1 MB cộng phần phụ trợ.

Ngược lại, chương trình cấp phát một vùng lớn và giữ lại đến cuối có thể có tổng byte yêu cầu thấp hơn nhưng bộ nhớ đỉnh cao hơn.

### 6.2. Cấp phát động

Các thao tác thường cần quan sát:

- malloc, calloc, realloc trong C.
- new trong C++.
- Cấp phát vùng chứa khi vector tăng dung lượng.
- Tạo chuỗi, nút danh sách liên kết hoặc đối tượng.
- Cấp phát bộ đệm cho thao tác I/O.
- Cấp phát trong thư viện hoặc runtime.

Một lời gọi tạo đối tượng không nhất thiết tạo đúng một lần cấp phát heap. Đối tượng có thể chứa các vùng nhớ khác, hoặc allocator có thể dùng vùng đã giữ sẵn. Muốn đếm chính xác phải chọn tầng quan sát: lời gọi API trong mã, allocator thực tế hay yêu cầu bộ nhớ từ hệ điều hành.

### 6.3. Mảng động tăng dung lượng

Giả sử mảng động bắt đầu với dung lượng 1 và tăng gấp đôi mỗi khi đầy.

Khi thêm n phần tử, dung lượng có thể lần lượt là:

\[
1,2,4,8,\ldots,2^k
\]

với \(2^{k-1}<n\le2^k\).

Số lần cấp phát dung lượng mới là:

\[
O(\log n).
\]

Nếu mỗi lần tăng dung lượng phải tạo vùng mới và sao chép dữ liệu cũ, tổng số phần tử được sao chép là:

\[
1+2+4+\cdots+2^{k-1}<2^k<2n.
\]

Vì vậy, tổng công việc sao chép do tăng dung lượng là \(O(n)\), và chi phí chèn có thể được phân tích khấu hao là \(O(1)\) mỗi lần.

### 6.4. Số lần cấp phát không phải số byte

Với chính sách tăng gấp đôi, số lần cấp phát là \(O(\log n)\), nhưng tổng dung lượng các vùng mới được yêu cầu có thể là:

\[
1+2+4+\cdots+2^k=O(n).
\]

Cần báo cáo cả số lần và byte. Hai chương trình có thể cùng có 5 lần cấp phát nhưng một chương trình yêu cầu các vùng vài chục byte, chương trình kia yêu cầu nhiều gigabyte.

### 6.5. Bộ nhớ đỉnh và tổng byte

Nếu mỗi lần mở rộng tạo vùng mới trước khi giải phóng vùng cũ, trong thời gian chuyển đổi có thể tồn tại đồng thời hai vùng. Vì vậy bộ nhớ đỉnh có thể lớn hơn dung lượng cuối cùng.

Nếu dùng realloc, vùng nhớ có thể được mở rộng tại chỗ hoặc phải di chuyển; hành vi phụ thuộc allocator và trạng thái heap. Bộ đếm số byte yêu cầu không tự cho biết lượng RAM vật lý được sử dụng.

## 7. Đếm truy cập dữ liệu

### 7.1. Truy cập logic

Một lần truy cập logic là một lần chương trình đọc hoặc ghi một phần tử, trường hoặc vị trí dữ liệu theo mô hình đã định nghĩa.

Có thể tách:

- \(R(n)\): số lần đọc.
- \(W(n)\): số lần ghi.
- \(A_x(n)\): số lần truy cập tổng hợp, nếu \(A_x=R+W\) được định nghĩa rõ.

Ví dụ:

~~~text
x = A[i]       // một lần đọc phần tử
A[i] = x + 1   // một lần ghi phần tử
~~~

Trong thực tế, trình biên dịch có thể giữ giá trị trong thanh ghi, gộp hoặc loại bỏ lần đọc/ghi. Bộ đếm trong mã nguồn đo sự kiện logic được instrument, không nhất thiết đo lệnh tải/lưu thực sự của CPU.

### 7.2. Đọc và ghi khác nhau

Đọc dữ liệu thường không làm thay đổi trạng thái chương trình; ghi dữ liệu có thể gây chi phí khác do:

- Ghi bẩn cache line.
- Write allocate.
- Đồng bộ giữa lõi.
- Ghi xuống bộ nhớ hoặc thiết bị lưu trữ.
- Cập nhật cấu trúc dữ liệu phụ.

Vì vậy, không nên gộp đọc và ghi nếu thuật toán có nhiều cập nhật.

### 7.3. Truy cập tuần tự và ngẫu nhiên

Hai thuật toán có cùng số lần đọc logic nhưng thời gian khác nhau nếu mẫu truy cập khác nhau.

**Tuần tự:** đọc A[0], A[1], A[2], ... thường tận dụng cache line và prefetch.

**Ngẫu nhiên:** nhảy đến các vị trí không liên tiếp có thể gây nhiều cache miss và TLB miss hơn.

**Con trỏ:** duyệt danh sách liên kết phải theo con trỏ đến nút kế tiếp, có thể gây pointer chasing và khó prefetch.

Do đó, cần ghi thêm đặc điểm mẫu truy cập, không chỉ số lần đọc.

### 7.4. Truy cập logic và truy cập phần cứng

Một lần đọc A[i] có thể:

- Được phục vụ từ thanh ghi nếu trình biên dịch giữ giá trị.
- Được phục vụ từ L1 cache.
- Được phục vụ từ L2 hoặc L3 cache.
- Phải lấy dữ liệu từ DRAM.

Một cache line có thể chứa nhiều phần tử, nên một lần lấy line phục vụ nhiều lần đọc logic sau đó.

Ngược lại, một lần đọc logic có thể dẫn đến nhiều thao tác phần cứng tùy kiến trúc và trạng thái cache.

Nếu muốn đo cache miss, cần dùng bộ đếm phần cứng hoặc công cụ profiler phù hợp. Không thể suy ra số cache miss chính xác chỉ từ số lần truy cập mảng trong mã.

## 8. Cách đặt bộ đếm trong chương trình

### 8.1. Cấu trúc bộ đếm

Một cấu trúc cơ bản có thể gồm:

~~~text
Counters:
    key_comparisons = 0
    control_comparisons = 0
    allocation_calls = 0
    allocated_bytes = 0
    deallocation_calls = 0
    logical_reads = 0
    logical_writes = 0
~~~

Các bộ đếm được khởi tạo lại trước mỗi lần chạy. Nếu cần thống kê theo từng giai đoạn, có thể lưu snapshot trước và sau giai đoạn.

### 8.2. Đếm comparator

~~~text
compare(a, b):
    counters.key_comparisons += 1
    if a < b:
        return LESS
    if a > b:
        return GREATER
    return EQUAL
~~~

Mỗi lần thuật toán gọi compare được tính đúng một lần theo quy ước comparator ba ngôi.

Nếu cần đếm số phép so sánh nguyên thủy bên trong, có thể thêm bộ đếm riêng cho các phép nhỏ hơn và lớn hơn. Không cộng cả số lần gọi comparator lẫn số phép so sánh bên trong vào một tổng duy nhất, vì sẽ đếm trùng.

### 8.3. Đếm cấp phát

~~~text
allocate(bytes):
    pointer = allocator(bytes)
    if pointer is valid:
        counters.allocation_calls += 1
        counters.allocated_bytes += bytes
    return pointer

deallocate(pointer):
    if pointer is valid:
        counters.deallocation_calls += 1
    allocator_release(pointer)
~~~

Trong chương trình thực tế, wrapper cần xử lý đúng trường hợp cấp phát thất bại, vùng nhớ rỗng và các API có ngữ nghĩa khác nhau. Nếu bộ cấp phát có thể cấp vùng lớn hơn yêu cầu, nên phân biệt byte yêu cầu với byte thực sự được allocator giữ.

### 8.4. Đếm đọc và ghi logic

~~~text
read_item(A, i):
    counters.logical_reads += 1
    return A[i]

write_item(A, i, value):
    counters.logical_writes += 1
    A[i] = value
~~~

Cách này giúp đo các vị trí được truy cập thông qua wrapper. Nếu một phần mã đọc mảng trực tiếp mà không đi qua wrapper, bộ đếm sẽ bỏ sót.

Với cấu trúc dữ liệu phức tạp, có thể instrument tại các phương thức get, set, find, insert hoặc tại lớp truy cập thấp hơn. Chọn một tầng và giữ nhất quán.

### 8.5. Mã giả tổng hợp

~~~text
run_experiment(input):
    reset_all_counters()

    result = algorithm(input)

    report:
        result
        key_comparisons
        control_comparisons
        allocation_calls
        allocated_bytes
        deallocation_calls
        logical_reads
        logical_writes
~~~

Không nên in log trong vòng lặp nóng. Hãy giữ bộ đếm trong bộ nhớ và chỉ xuất kết quả sau khi thuật toán hoàn thành.

## 9. Ví dụ kết hợp: tìm kiếm tuyến tính và nhị phân

### 9.1. Tìm kiếm tuyến tính

Mỗi vòng lặp đọc một phần tử rồi so sánh với khóa.

Nếu tìm thấy ở vị trí i, số lần đọc và số phép so sánh khóa là \(i+1\) nếu chỉ số bắt đầu từ 0.

Nếu không tìm thấy:

\[
R(n)=C(n)=n.
\]

### 9.2. Tìm kiếm nhị phân

Mỗi vòng lặp đọc phần tử giữa và gọi comparator. Số vòng lặp tối đa là \(O(\log n)\), nên số lần đọc phần tử giữa và số lần gọi comparator đều là \(O(\log n)\).

Tuy nhiên, các lần đọc không liên tiếp. Vì vậy số cache miss và thời gian thực tế không nhất thiết tỷ lệ trực tiếp với số lần đọc logic.

### 9.3. Chi phí chuẩn bị dữ liệu

Nếu dữ liệu ban đầu chưa được sắp xếp:

- Tìm kiếm tuyến tính có thể dùng trực tiếp.
- Tìm kiếm nhị phân cần bước sắp xếp trước hoặc một chỉ mục đã xây dựng.

Nếu có q truy vấn trên cùng một mảng, chi phí sắp xếp có thể được phân bổ qua q truy vấn. Cần đo cả chi phí xây dựng và chi phí truy vấn để so sánh công bằng.

### 9.4. Bảng minh họa

| n | Tuyến tính, không tìm thấy | Nhị phân, cận số vòng |
|---:|---:|---:|
| 16 | 16 | 5 |
| 256 | 256 | 9 |
| 4.096 | 4.096 | 13 |
| 65.536 | 65.536 | 17 |

Số vòng nhị phân minh họa cận \(\lceil\log_2(n+1)\rceil\) cho một comparator ba ngôi mỗi vòng. Nếu mã nguồn dùng nhiều toán tử quan hệ, số phép so sánh nguyên thủy sẽ khác.

## 10. Ví dụ kết hợp: sắp xếp và cấp phát

### 10.1. Sắp xếp chèn tại chỗ

Insertion sort thường không cần cấp phát một mảng phụ kích thước n. Nó sử dụng một biến tạm cho khóa và dịch các phần tử trong mảng.

Với mô hình cấp phát heap, số lần cấp phát phụ có thể bằng 0. Nhưng thuật toán vẫn thực hiện nhiều lần đọc, ghi và so sánh.

Trên đầu vào giảm dần, số phép so sánh khóa là:

\[
\frac{n(n-1)}{2}.
\]

Số lần dịch chuyển phần tử cũng tăng bậc \(\Theta(n^2)\).

### 10.2. Merge sort

Merge sort thường cần bộ đệm phụ để trộn hai nửa. Cách quản lý bộ đệm ảnh hưởng số lần cấp phát:

- Cấp phát một bộ đệm n phần tử và tái sử dụng: thường chỉ cần một lần cấp phát chính.
- Cấp phát bộ đệm mới ở mỗi lần merge: số yêu cầu cấp phát có thể tăng theo số nút trong cây đệ quy, thường là \(O(n)\) với cách triển khai đơn giản.
- Cấp phát theo từng nhánh và giữ vùng nhớ đến khi đệ quy kết thúc có thể làm bộ nhớ đỉnh khác với tổng byte đã yêu cầu.

Cùng một thuật toán có thể có số lần cấp phát khác nhau tùy thiết kế triển khai. Vì vậy, số lần cấp phát là thuộc tính của chương trình và allocator cụ thể, không chỉ của ý tưởng thuật toán.

### 10.3. Đọc và ghi trong bước merge

Khi trộn hai dãy đã sắp xếp, thuật toán đọc phần tử đầu chưa xử lý của mỗi dãy, so sánh chúng, rồi ghi phần tử nhỏ hơn vào vùng kết quả.

Với một merge có tổng cộng m phần tử, số lần ghi vào vùng kết quả là m. Số lần đọc phụ thuộc cách cài đặt và cách tính việc đọc lại phần tử; số phép so sánh tối đa thường không vượt m-1 nếu hai dãy đều còn phần tử và phép so sánh chọn một trong hai.

Nếu merge vào bộ đệm phụ rồi sao chép ngược về mảng gốc, số lần ghi có thể gần gấp đôi số phần tử được trộn. Nếu dùng một cách triển khai khác, con số sẽ thay đổi.

## 11. Đo bộ nhớ đúng cách

### 11.1. Tổng byte đã yêu cầu

Tổng byte yêu cầu là:

\[
B_{\mathrm{total}}
=
\sum_{j=1}^{m}b_j
\]

với \(b_j\) là kích thước yêu cầu của lần cấp phát thứ j.

Đại lượng này đo lưu lượng cấp phát tích lũy. Nó không đo số byte đang được giữ cùng lúc.

### 11.2. Bộ nhớ đang sống

Nếu vùng cấp phát j có kích thước \(b_j\), thời điểm cấp phát \(t_j^a\) và giải phóng \(t_j^f\), bộ nhớ đang sống tại thời điểm t là:

\[
B_{\mathrm{live}}(t)
=
\sum_j b_j
\mathbf{1}[t_j^a\le t<t_j^f].
\]

Bộ nhớ đỉnh là:

\[
B_{\mathrm{peak}}=\max_t B_{\mathrm{live}}(t).
\]

Trong thực tế, allocator có thể giữ lại block đã giải phóng để tái sử dụng. Vì vậy, bộ nhớ đang sống theo chương trình và bộ nhớ heap mà tiến trình giữ từ hệ điều hành cũng có thể khác nhau.

### 11.3. Bộ nhớ đỉnh không chỉ là heap

Nếu mục tiêu là đo tổng bộ nhớ tiến trình, cần xem xét:

- Stack của các luồng.
- Heap.
- Bộ đệm thư viện.
- Bộ nhớ ánh xạ tệp.
- Bộ nhớ dùng chung.
- Bộ nhớ của runtime hoặc máy ảo.
- Bộ nhớ GPU nếu thuật toán dùng thiết bị tăng tốc.

Một bộ đếm wrapper quanh malloc không thể đại diện cho toàn bộ bộ nhớ tiến trình.

### 11.4. Phân biệt số lần cấp phát với chi phí cấp phát

Một lần cấp phát nhỏ có thể rất nhanh nếu allocator lấy block từ pool có sẵn. Một lần cấp phát lớn có thể cần yêu cầu thêm trang bộ nhớ từ hệ điều hành.

Ngoài số lần, nên đo byte yêu cầu, thời gian trong allocator và bộ nhớ đỉnh nếu các đại lượng đó quan trọng với ứng dụng.

## 12. Thiết kế thí nghiệm để số đếm có thể so sánh

### 12.1. Xác định giả thuyết

Ví dụ:

- Số phép so sánh của insertion sort tăng bậc hai trên dữ liệu giảm dần.
- Số lần gọi comparator của binary search tăng theo log n.
- Mảng động tăng gấp đôi chỉ cấp phát lại \(O(\log n)\) lần.
- Một thuật toán duyệt tuần tự có nhiều lần đọc logic nhưng ít cache miss hơn một thuật toán truy cập ngẫu nhiên có cùng số lần đọc.

Mỗi giả thuyết cần gắn với bộ đếm tương ứng.

### 12.2. Cố định đầu vào

Ghi rõ:

- Kích thước n.
- Phân phối dữ liệu.
- Seed sinh số ngẫu nhiên.
- Tỷ lệ khóa trùng.
- Trạng thái đã sắp xếp hay chưa.
- Trạng thái cache hoặc cách khởi tạo dữ liệu.
- Số truy vấn hoặc số thao tác nghiệp vụ.

Dùng cùng một tập dữ liệu khi so sánh hai thuật toán, trừ khi thí nghiệm chủ ý nghiên cứu các phân phối khác nhau.

### 12.3. Chọn cách instrument

Xác định rõ sự kiện nào được tính và ở tầng nào.

Ví dụ:

- Comparator được tính ở mỗi lần gọi hàm so sánh.
- Cấp phát được tính ở mỗi yêu cầu allocator thành công.
- Truy cập logic được tính ở mỗi lần wrapper đọc hoặc ghi phần tử.
- Cache miss được lấy từ bộ đếm phần cứng riêng.

Không thay quy tắc giữa các phiên bản.

### 12.4. Tách đo đếm và đo thời gian

Instrumentation có thể làm chương trình chậm đi do:

- Tăng biến đếm.
- Gọi wrapper.
- Thêm nhánh điều kiện.
- Gây tranh chấp giữa các luồng.
- Làm thay đổi khả năng inline hoặc tối ưu hóa.

Một cách thực hành tốt là có hai chế độ:

1. Chế độ đếm sự kiện để thu thập số liệu logic.
2. Chế độ đo thời gian không có bộ đếm can thiệp vào đường chạy nóng.

Cả hai chế độ phải dùng cùng thuật toán và workload. Nếu instrumentation làm thay đổi hành vi hoặc tối ưu hóa đáng kể, hãy ghi rõ hạn chế.

### 12.5. Lặp lại

Thực hiện nhiều lần chạy để giảm ảnh hưởng của nhiễu hệ thống. Báo cáo:

- Số lần lặp.
- Trung vị hoặc trung bình.
- Độ phân tán, chẳng hạn khoảng tứ phân vị hoặc độ lệch chuẩn.
- Giá trị nhỏ nhất và lớn nhất nếu có ích.
- Các lần chạy bị loại và lý do.

Bộ đếm logic có thể giống nhau giữa các lần chạy nếu đầu vào và đường thực thi giống nhau. Thời gian chạy thường dao động nhiều hơn.

### 12.6. Ghi môi trường

Một báo cáo thực nghiệm nên nêu:

- CPU và số lõi.
- RAM.
- Hệ điều hành.
- Trình biên dịch hoặc runtime.
- Mức tối ưu hóa.
- Phiên bản thư viện.
- Cấu hình allocator nếu có.
- Chế độ chạy đơn luồng hay đa luồng.
- Công cụ profiler hoặc bộ đếm phần cứng.

Thiếu thông tin môi trường có thể làm kết quả khó tái lập.

## 13. Phân tích xu hướng từ các bộ đếm

### 13.1. So sánh số đếm khi nhân đôi n

Nếu một đại lượng có dạng \(C(n)=an\), khi nhân đôi n ta kỳ vọng:

\[
\frac{C(2n)}{C(n)}\approx2.
\]

Nếu \(C(n)=an^2\), tỷ số kỳ vọng gần 4.

Nếu \(C(n)=an\log n\), tỷ số gần:

\[
\frac{C(2n)}{C(n)}
=
2\frac{\log(2n)}{\log n}.
\]

Khi n lớn, tỷ số này tiến gần 2 nhưng lớn hơn 2 một chút.

Các tỷ số thực nghiệm có thể lệch do thành phần bậc thấp, ngưỡng nhánh, dữ liệu và cách instrument.

### 13.2. Chuẩn hóa theo kích thước

Một số đại lượng hữu ích:

\[
\frac{C(n)}{n},
\qquad
\frac{C(n)}{n\log_2 n},
\qquad
\frac{A(n)}{n},
\qquad
\frac{R(n)+W(n)}{n}.
\]

Nếu \(C(n)=\Theta(n)\), tỷ số \(C(n)/n\) có thể tiến đến một hằng số. Nếu \(C(n)=\Theta(n\log n)\), chuẩn hóa theo \(n\log n\) có thể giúp so sánh các cỡ dữ liệu.

Không nên chọn mẫu số sau khi nhìn kết quả chỉ để tạo ra một đường biểu diễn phẳng. Hãy xác định mô hình cần kiểm tra trước.

### 13.3. Khớp mô hình

Có thể so sánh các mô hình ứng viên:

- \(a n+b\).
- \(a n\log n+b\).
- \(a n^2+bn+c\).

Dùng nhiều kích thước đầu vào và xem phần dư. Một mô hình khớp tốt trên một khoảng n không chứng minh đó là bậc tiệm cận thật. Kết quả thực nghiệm bổ sung bằng chứng, không thay thế chứng minh.

### 13.4. Đọc các bộ đếm cùng nhau

Ví dụ, nếu một thuật toán có:

- Số phép so sánh thấp.
- Số lần đọc cao.
- Số lần cấp phát thấp.

thì có thể nó đổi chi phí so sánh lấy truy cập dữ liệu.

Nếu một thuật toán có tổng byte cấp phát cao nhưng bộ nhớ đỉnh thấp, có thể nó cấp phát và giải phóng nhiều vùng theo từng giai đoạn.

Một bộ đếm riêng lẻ hiếm khi giải thích đầy đủ thời gian hoặc bộ nhớ.

## 14. Instrumentation trong chương trình song song

### 14.1. Bộ đếm dùng chung

Nếu nhiều luồng cùng tăng một biến đếm, thao tác cập nhật có thể cần atomic hoặc khóa. Điều này tạo tranh chấp và làm thay đổi thời gian chạy.

### 14.2. Bộ đếm theo luồng

Một cách khác là mỗi luồng giữ bộ đếm riêng:

~~~text
thread_local Counters local

worker():
    thực hiện công việc và cập nhật local

sau khi các luồng kết thúc:
    cộng các bộ đếm local
~~~

Cách này giảm tranh chấp trong vùng nóng. Cần xử lý đúng luồng tạo mới, luồng kết thúc và các công việc được chuyển giữa luồng.

### 14.3. Tổng sự kiện và thời gian đồng hồ

Trong chương trình song song:

- Tổng số phép so sánh là tổng qua các luồng.
- Thời gian chạy thực tế là thời gian trôi qua của toàn chương trình.
- Tổng thời gian CPU qua các luồng có thể lớn hơn thời gian trôi qua.
- Bộ đếm atomic có thể làm tăng đồng bộ hóa.

Không được dùng tổng số sự kiện để suy ra trực tiếp speedup. Cần đo thời gian và mô tả bộ đếm riêng.

### 14.4. Đếm sự kiện bị nhân đôi do công việc lặp

Nếu một thuật toán song song thử lại công việc sau lỗi hoặc dùng speculative execution, một số phép tính có thể được thực hiện nhưng kết quả bị bỏ. Cần quyết định có đếm mọi sự kiện đã thực hiện hay chỉ đếm sự kiện đóng góp vào kết quả cuối.

Cả hai cách đều có thể hữu ích, nhưng phải được đặt tên rõ.

## 15. Sai số và giới hạn của phép đếm

### 15.1. Bộ đếm có thể làm thay đổi chương trình

Thêm một phép tăng biến đếm vào mỗi lần đọc có thể làm mã nguồn:

- Khó vector hóa hơn.
- Không còn inline.
- Có thêm truy cập bộ nhớ cho chính bộ đếm.
- Tạo tranh chấp luồng.
- Thay đổi lịch CPU.

Vì vậy, số đếm nên được xem là số liệu từ một phiên bản instrument, còn thời gian chính nên đo trên phiên bản phù hợp với mục tiêu triển khai.

### 15.2. Trình biên dịch tối ưu hóa

Một lần đọc trong mã nguồn có thể bị loại bỏ nếu không ảnh hưởng kết quả. Một giá trị có thể được giữ trong thanh ghi. Một phép so sánh có thể được kết hợp với nhánh máy.

Nếu mục tiêu là số sự kiện logic, instrumentation phải đặt ở tầng mã phù hợp. Nếu mục tiêu là số lệnh máy, cần dùng công cụ phân tích mã máy hoặc bộ đếm phần cứng.

### 15.3. Bộ cấp phát có thể gộp hoặc tái sử dụng

Một chương trình có thể gọi allocator nhiều lần nhưng allocator tái sử dụng các block đã có. Ngược lại, runtime có thể cấp phát thêm bộ nhớ nội bộ mà wrapper ở tầng ứng dụng không nhìn thấy.

Cần nêu rõ bộ đếm đang đo lời gọi API, sự kiện allocator hay yêu cầu bộ nhớ từ hệ điều hành.

### 15.4. Không suy ra cache miss từ số lần đọc

Số lần đọc logic cao không nhất thiết đồng nghĩa cache miss cao. Nếu các lần đọc tập trung trên một vùng nhỏ, dữ liệu có thể nằm trong cache.

Số lần đọc logic thấp cũng không bảo đảm ít cache miss nếu mỗi lần truy cập nhảy tới một vùng bộ nhớ mới.

### 15.5. Bộ đếm không thay thế kiểm tra tính đúng đắn

Một thuật toán có ít phép so sánh hoặc ít lần cấp phát vẫn có thể trả kết quả sai. Trước khi diễn giải hiệu năng, cần xác nhận các phiên bản đang so sánh giải cùng bài toán và trả lời đúng trên dữ liệu kiểm tra.

## 16. Quy trình thực hành hoàn chỉnh

Có thể dùng quy trình sau khi đánh giá một thuật toán:

**Bước 1: Định nghĩa bài toán và đầu vào.**

Ghi rõ n, phân phối, ràng buộc và kết quả cần tạo.

**Bước 2: Chọn mô hình sự kiện.**

Quy định thế nào là một phép so sánh, một lần cấp phát, một byte được yêu cầu, một lần đọc và một lần ghi.

**Bước 3: Đặt instrumentation.**

Dùng wrapper hoặc bộ đếm tại một tầng nhất quán. Tránh đếm trùng giữa các lớp.

**Bước 4: Kiểm tra bộ đếm.**

Dùng đầu vào nhỏ có thể tính tay để xác nhận bộ đếm tăng đúng.

**Bước 5: Tạo workload.**

Sinh nhiều kích thước n và nhiều phân phối đầu vào có ý nghĩa.

**Bước 6: Thu thập số liệu.**

Lưu bộ đếm, thời gian, bộ nhớ và cấu hình môi trường.

**Bước 7: Lặp lại và tổng hợp.**

Dùng nhiều lần chạy, báo cáo trung vị hoặc thống kê phù hợp và lưu seed.

**Bước 8: So sánh mô hình.**

Kiểm tra số đếm có phù hợp với \(O(n)\), \(O(n\log n)\), \(O(n^2)\) hoặc mô hình đã dự đoán hay không.

**Bước 9: Giải thích chênh lệch.**

Nếu số phép so sánh giống nhau nhưng thời gian khác, kiểm tra truy cập bộ nhớ, cấp phát, cache, phân nhánh và song song.

**Bước 10: Báo cáo giới hạn.**

Nêu rõ tầng instrumentation, chi phí bộ đếm, môi trường và các sự kiện không được quan sát.

## 17. Ví dụ báo cáo kết quả

Giả sử hai cách triển khai cùng sắp xếp n phần tử. Bảng sau là ví dụ minh họa định dạng báo cáo, không phải số đo của một máy cụ thể:

| Chỉ số | Triển khai A | Triển khai B |
|---|---:|---:|
| So sánh khóa | 120.000 | 95.000 |
| Lần cấp phát | 1 | 18 |
| Tổng byte yêu cầu | 800.000 | 1.600.000 |
| Đọc logic | 450.000 | 620.000 |
| Ghi logic | 300.000 | 410.000 |
| Bộ nhớ đỉnh đo được | 1,2 MB | 1,8 MB |

Có thể rút ra một số nhận xét có giới hạn:

- B dùng ít phép so sánh hơn.
- B yêu cầu cấp phát nhiều lần hơn.
- B có nhiều lần đọc và ghi logic hơn.
- A có bộ nhớ đỉnh thấp hơn trong lần đo này.

Chưa thể kết luận A nhanh hơn chỉ từ bảng. Cần đo thời gian trên cùng workload, cùng môi trường, lặp lại nhiều lần và xem chi phí mỗi loại sự kiện. Nếu B dùng truy cập tuần tự còn A dùng truy cập ngẫu nhiên, thời gian có thể không đi theo thứ tự số lần đọc.

## 18. Những lỗi thường gặp

- **Không định nghĩa một phép so sánh.** Số đếm giữa hai chương trình không còn so sánh được.
- **Gộp so sánh khóa và so sánh điều khiển.** Hai sự kiện có vai trò khác nhau.
- **Đếm comparator lẫn phép so sánh bên trong.** Có thể dẫn đến đếm trùng.
- **Chỉ đếm số lần cấp phát.** Bỏ qua byte yêu cầu và bộ nhớ đỉnh.
- **Coi tổng byte cấp phát là bộ nhớ đỉnh.** Hai đại lượng đo các khía cạnh khác nhau.
- **Coi một lần đọc logic là một cache miss.** Cache line và tối ưu CPU làm hai đại lượng khác nhau.
- **Instrument không đầy đủ.** Các truy cập trực tiếp không đi qua wrapper có thể bị bỏ sót.
- **In log trong vòng lặp nóng.** I/O của log có thể lấn át chi phí thuật toán.
- **Dùng bộ đếm atomic trong mọi thao tác song song.** Bộ đếm có thể tạo tranh chấp lớn.
- **Chỉ chạy một kích thước đầu vào.** Không đủ để nhận diện xu hướng tăng trưởng.
- **Chỉ dùng dữ liệu thuận lợi.** Kết quả có thể che giấu trường hợp xấu hoặc phân phối khác.
- **Đo thời gian trên bản instrument mà không đối chiếu.** Bộ đếm có thể làm thay đổi mã máy và lịch chạy.
- **So sánh hai thuật toán giải hai bài toán khác nhau.** Cần cùng ngữ nghĩa và cùng điều kiện đầu vào.
- **Coi số đếm là bằng chứng tính đúng đắn.** Bộ đếm đo hành vi, không chứng minh kết quả đúng.
- **Kết luận bậc tiệm cận từ vài điểm đo.** Cần kết hợp chứng minh hoặc lập luận lý thuyết.

## 19. Bài tập tự kiểm tra

### Bài 1: Tìm kiếm tuyến tính

Một mảng có 40 phần tử và khóa không tồn tại. Tìm kiếm tuyến tính thực hiện bao nhiêu phép so sánh khóa?

**Lời giải.** Mỗi phần tử được kiểm tra một lần, nên có 40 phép so sánh khóa.

### Bài 2: Tìm kiếm nhị phân

Với n = 1.023, cận số comparator theo \(\lceil\log_2(n+1)\rceil\) là bao nhiêu?

**Lời giải.**

\[
\lceil\log_2(1024)\rceil=10.
\]

Cận là 10 lần gọi comparator theo mô hình đã nêu.

### Bài 3: Sắp xếp chèn

Với n = 6 và đầu vào giảm dần, số phép so sánh khóa trong insertion sort là bao nhiêu?

**Lời giải.**

\[
\frac{6\cdot5}{2}=15.
\]

### Bài 4: Trường hợp tốt nhất

Với n = 20 và đầu vào tăng dần, insertion sort thực hiện bao nhiêu phép so sánh khóa theo mã giả trong bài?

**Lời giải.**

\[
n-1=19.
\]

### Bài 5: Cấp phát mảng động

Một mảng bắt đầu dung lượng 1 và tăng gấp đôi. Để chứa 100 phần tử, dung lượng cuối tối thiểu theo chính sách này là bao nhiêu?

**Lời giải.** Dãy dung lượng là 1, 2, 4, 8, 16, 32, 64, 128. Dung lượng cuối là 128.

### Bài 6: Số lần cấp phát

Với cùng chính sách tăng gấp đôi từ dung lượng 1 đến 128, có bao nhiêu lần cấp phát dung lượng nếu tính cả lần cấp phát đầu tiên?

**Lời giải.** Có 8 dung lượng: 1, 2, 4, 8, 16, 32, 64, 128, nên có 8 lần cấp phát nếu mỗi dung lượng tương ứng một yêu cầu mới.

### Bài 7: Tổng byte

Một chương trình cấp phát các vùng 100, 200 và 400 byte rồi giải phóng từng vùng trước khi cấp phát vùng kế tiếp. Tổng byte yêu cầu là bao nhiêu?

**Lời giải.**

\[
100+200+400=700\text{ byte}.
\]

Bộ nhớ đỉnh do các vùng này sử dụng chỉ là 400 byte nếu không có vùng nào khác đang sống.

### Bài 8: Đọc và ghi

Một đoạn mã đọc A[i], cộng 1 rồi ghi lại A[i]. Nếu tính truy cập logic theo wrapper riêng, có bao nhiêu lần đọc và ghi?

**Lời giải.** Một lần đọc và một lần ghi, giả sử giá trị đọc được lưu vào biến tạm và không đọc lại A[i].

### Bài 9: Cache

Hai thuật toán cùng có 1.000 lần đọc logic. Có thể kết luận chúng có cùng số cache miss không?

**Lời giải.** Không. Mẫu truy cập, cache line, locality, prefetch và trạng thái cache có thể khác nhau.

### Bài 10: Nhân đôi kích thước

Một bộ đếm tăng từ 10.000 lên 20.100 khi n tăng gấp đôi. Xu hướng này gần với mô hình nào hơn: tuyến tính hay bậc hai?

**Lời giải.** Tỷ số \(20.100/10.000=2,01\), gần 2 nên phù hợp hơn với xu hướng tuyến tính trong khoảng đo đó. Đây chưa phải chứng minh bậc tiệm cận.

### Bài 11: Instrumentation song song

Vì sao tăng một bộ đếm atomic dùng chung trong mỗi lần truy cập dữ liệu có thể làm sai lệch thời gian chạy?

**Lời giải.** Nhiều luồng phải đồng bộ trên cùng vị trí bộ nhớ. Tranh chấp và thao tác atomic làm tăng chi phí, thay đổi lịch chạy và có thể che lấp hiệu năng thuật toán.

## 20. Kết luận

Đếm phép so sánh, lần cấp phát và truy cập dữ liệu giúp biến mô hình phân tích thuật toán thành các đại lượng có thể quan sát. Phép so sánh phản ánh số lần đánh giá quan hệ; bộ đếm cấp phát phản ánh yêu cầu bộ nhớ động; số lần đọc và ghi phản ánh hành vi truy cập logic của chương trình.

Muốn số liệu có ý nghĩa, phải định nghĩa rõ tầng đo và quy tắc đếm. Số lần cấp phát khác tổng byte và bộ nhớ đỉnh. Truy cập logic khác cache miss và truy cập DRAM. Comparator ba ngôi khác số toán tử quan hệ bên trong. Instrumentation cũng có thể làm thay đổi thời gian chạy, nhất là trong chương trình song song.

Một thí nghiệm tốt kết hợp bộ đếm với thời gian, bộ nhớ, nhiều kích thước và nhiều phân phối đầu vào. Hãy kiểm tra bộ đếm trên trường hợp nhỏ có thể tính tay, lặp lại phép đo, ghi cấu hình môi trường và so sánh xu hướng với mô hình lý thuyết. Khi các số liệu không khớp, hãy dùng chúng để đặt câu hỏi về cấu trúc dữ liệu, locality, cấp phát và tối ưu hóa thay vì vội kết luận từ một con số duy nhất.
