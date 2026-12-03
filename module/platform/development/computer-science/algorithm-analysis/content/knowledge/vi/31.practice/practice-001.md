# Quy trình đọc mã, xác định tham số và chọn mô hình chi phí

Muốn phân tích độ phức tạp của một chương trình, trước hết phải hiểu chính xác chương trình làm gì, dữ liệu đầu vào có kích thước ra sao và đơn vị công việc nào đang được đếm. Chỉ nhìn vào số vòng lặp hoặc tên thuật toán thường chưa đủ: một vòng lặp có thể chạy theo số đỉnh, số cạnh, số bit hoặc số lần cập nhật; một phép toán có thể là hằng số trong mô hình RAM nhưng không hằng số trong mô hình bit hoặc mô hình I/O.

Một quy trình phân tích có hệ thống gồm ba việc liên tiếp:

1. Đọc mã và xác định cấu trúc công việc thực sự được thực hiện.
2. Chọn các tham số mô tả kích thước và hình dạng đầu vào.
3. Chọn mô hình chi phí phù hợp rồi cộng chi phí của các phần chương trình.

Bài học này đưa ra quy trình thực hành, các dấu hiệu cần tìm trong mã, cách nhận diện tham số, cách chọn mô hình RAM/bit/I/O/song song và cách áp dụng vào những đoạn mã quen thuộc. Mục tiêu là tạo ra một kết luận có giả định rõ ràng, có thể giải thích và kiểm tra lại.

## 1. Bắt đầu từ đặc tả, không bắt đầu từ ký hiệu Big-O

Trước khi đếm thao tác, cần trả lời chương trình phải giải quyết bài toán nào.

Đọc đặc tả và xác định:

- Đầu vào gồm những gì?
- Đầu ra cần chính xác điều gì?
- Có điều kiện hoặc lời hứa nào về dữ liệu không?
- Chương trình phải xử lý mọi đầu vào hợp lệ hay chỉ một lớp đầu vào?
- Có được phép trả lời gần đúng hoặc có xác suất sai không?
- Có bước tiền xử lý hoặc dữ liệu đã được chuẩn bị từ trước không?

Ví dụ, một hàm tìm kiếm trong mảng đã sắp xếp có thể dùng binary search. Nếu đặc tả không bảo đảm mảng đã sắp xếp, thuật toán đó không đúng trên mọi đầu vào. Tương tự, counting sort có thể hiệu quả khi miền khóa nhỏ, nhưng điều kiện về miền giá trị phải được nêu rõ.

Đặc tả quyết định tập đầu vào cần xét và loại bảo đảm cần chứng minh. Không thể phân tích chính xác một đoạn mã nếu chưa biết điều kiện nào được phép giả định.

## 2. Xác định kích thước đầu vào và các tham số liên quan

Tham số đầu tiên thường là \(n\), nhưng không phải bài toán nào cũng chỉ cần một tham số.

| Dữ liệu | Tham số cơ bản | Tham số cấu trúc có thể cần |
|---|---|---|
| Mảng | \(n\): số phần tử | Số nghịch thế \(I\), miền khóa \(K\), số giá trị phân biệt \(d\) |
| Đồ thị | \(V\): số đỉnh | \(E\): số cạnh, bậc lớn nhất \(\Delta\), số thành phần |
| Chuỗi | \(n\): độ dài | Bảng chữ cái, số mẫu, tỷ lệ lặp |
| Ma trận | \(m,n\): số hàng và cột | Số phần tử khác 0, kích thước tile |
| Cơ sở dữ liệu | Số bản ghi | Kích thước bản ghi, số truy vấn \(q\), selectivity |
| Số nguyên lớn | Số toán hạng | Độ dài bit \(b\) |
| Luồng dữ liệu | Số phần tử đã đọc \(N\) | Dung lượng bộ nhớ \(M\), block \(B\) |

Chọn tham số dựa trên những đại lượng mà vòng lặp, đệ quy và cấu trúc dữ liệu thực sự sử dụng.

Ví dụ, BFS trên đồ thị có thời gian \(O(V+E)\). Nếu chỉ viết \(O(V)\), ta bỏ qua số cạnh và có thể mô tả sai workload. Với insertion sort, thời gian có thể biểu diễn theo \(n\) và số nghịch thế \(I\), giúp phân biệt mảng gần sắp xếp với mảng đảo ngược.

## 3. Xác định kích thước biểu diễn

Kích thước dữ liệu không phải lúc nào cũng bằng giá trị số học hoặc số đối tượng.

Một số nguyên dương \(x\) có độ dài biểu diễn nhị phân:

\[
b(x)=\lfloor\log_2 x\rfloor+1
\]

Nếu đầu vào chứa một số nguyên \(x\), vòng lặp chạy \(x\) lần có thời gian \(O(x)\) theo giá trị, nhưng có thể là thời gian mũ theo số bit \(b(x)\).

Ví dụ, nếu \(x=2^b\), thì:

\[
O(x)=O(2^b)
\]

Do đó, thuật toán phụ thuộc tuyến tính vào giá trị số nguyên có thể là giả đa thức khi đo theo độ dài biểu diễn.

Khi đọc mã có số nguyên lớn, cần hỏi:

- Phép cộng, nhân và chia đang xử lý số có bao nhiêu bit?
- Kiểu số có độ rộng cố định hay số nguyên độ dài tùy ý?
- Có thể xảy ra tràn số không?
- Chi phí một phép toán số học được xem là \(O(1)\) hay phụ thuộc số bit?

Đây là bước quyết định có cần mô hình bit hay không.

## 4. Đọc mã theo luồng điều khiển

Khi đọc mã, hãy đánh dấu các cấu trúc chính:

- Câu lệnh tuần tự.
- Nhánh điều kiện.
- Vòng lặp đơn hoặc lồng nhau.
- Đệ quy và lời gọi hàm.
- Truy cập cấu trúc dữ liệu.
- Đọc/ghi tệp, mạng hoặc thiết bị.
- Tạo đối tượng, cấp phát và sao chép dữ liệu.

Với mỗi cấu trúc, hỏi nó chạy bao nhiêu lần theo tham số nào.

Ví dụ:

    total = 0
    for i = 0 to n - 1:
        total += A[i]

Vòng lặp chạy đúng \(n\) lần. Nếu phép đọc phần tử, cộng và gán là \(O(1)\) trong mô hình RAM, thời gian là:

\[
T(n)=\Theta(n)
\]

Nếu tổng là số nguyên độ dài tùy ý và số bit của tổng tăng theo \(n\), chi phí cộng có thể cần phân tích riêng. Cận \(O(n)\) ở đây dựa trên giả định phép toán trên từ máy có chi phí hằng số.

## 5. Phân tích vòng lặp đơn

Với vòng lặp đơn, xác định:

1. Giá trị khởi đầu.
2. Điều kiện dừng.
3. Bước thay đổi biến lặp.
4. Số lần thân vòng lặp được thực thi.
5. Chi phí thân vòng lặp.

Ví dụ vòng lặp tăng một đơn vị:

    for i = 0 to n - 1:
        work()

Số lần lặp là \(n\). Nếu thân vòng lặp tốn \(C(n)\), tổng chi phí là:

\[
T(n)=\Theta(n\cdot C(n))
\]

Ví dụ vòng lặp nhân đôi:

    i = 1
    while i < n:
        work()
        i = 2 * i

Sau \(k\) lần, \(i=2^k\). Vòng lặp dừng khi \(2^k\geq n\), nên:

\[
k=\lceil\log_2 n\rceil
\]

Nếu thân vòng lặp \(O(1)\), thời gian là \(O(\log n)\).

Không nên chỉ nhìn thấy từ khóa while rồi đoán vòng lặp là tuyến tính. Phải giải điều kiện dừng và quan hệ cập nhật biến lặp.

## 6. Phân tích vòng lặp lồng nhau

Với hai vòng lặp lồng nhau, tổng số lần thân vòng lặp chạy phụ thuộc miền của cả hai biến.

Ví dụ:

    for i = 0 to n - 1:
        for j = 0 to n - 1:
            work()

Thân chạy \(n\cdot n=n^2\) lần, nên thời gian là \(\Theta(n^2)\) nếu work() có chi phí hằng số.

Nhưng không phải vòng lặp lồng nhau nào cũng có \(n^2\) lần lặp.

Ví dụ:

    for i = 0 to n - 1:
        for j = 0 to i - 1:
            work()

Tổng số lần thực hiện thân là:

\[
\sum_{i=0}^{n-1}i
=\frac{n(n-1)}2
=\Theta(n^2)
\]

Ví dụ khác:

    for i = 1 to n:
        j = i
        while j <= n:
            work()
            j = 2 * j

Với mỗi \(i\), vòng lặp trong chạy khoảng \(\log(n/i)+1\) lần. Tổng chi phí là:

\[
\sum_{i=1}^{n}O(\log(n/i)+1)=O(n)
\]

vì tổng \(\sum_{i=1}^{n}\log(n/i)\) có bậc \(\Theta(n)\). Đếm hai vòng lặp thành \(O(n\log n)\) trong trường hợp này sẽ quá lỏng.

## 7. Nhận diện các phép toán ẩn trong thân vòng lặp

Một vòng lặp chạy \(n\) lần không có nghĩa toàn hàm chạy \(O(n)\). Cần phân tích thao tác bên trong.

Ví dụ:

    for x in A:
        if x not in listOfSeen:
            listOfSeen.append(x)

Nếu listOfSeen là danh sách tuyến tính, phép kiểm tra thành viên có thể tốn \(O(n)\) trong trường hợp xấu. Khi mọi phần tử đều khác nhau, tổng chi phí có thể là:

\[
1+2+\cdots+n=\Theta(n^2)
\]

Nếu thay bằng hash set có thao tác thành viên \(O(1)\) kỳ vọng, tổng thời gian có thể là \(O(n)\) kỳ vọng, với giả định băm phù hợp.

Khi gặp lời gọi hàm hoặc phương thức trong vòng lặp, cần biết cận của thao tác đó. Không được mặc định mọi lời gọi đều là \(O(1)\).

## 8. Phân tích đệ quy bằng truy hồi

Khi hàm gọi lại chính nó, hãy viết truy hồi mô tả chi phí.

Ví dụ merge sort chia mảng thành hai nửa, sắp xếp đệ quy rồi trộn trong \(O(n)\):

\[
T(n)=2T(n/2)+\Theta(n)
\]

Theo định lý Master:

\[
T(n)=\Theta(n\log n)
\]

Một ví dụ khác là tìm kiếm nhị phân:

\[
T(n)=T(n/2)+\Theta(1)
\]

Suy ra:

\[
T(n)=\Theta(\log n)
\]

Khi viết truy hồi, cần xác định:

- Có bao nhiêu lời gọi đệ quy?
- Kích thước mỗi bài toán con?
- Công việc ngoài các lời gọi đệ quy là bao nhiêu?
- Trường hợp cơ sở tốn bao nhiêu?
- Đệ quy có tạo ra các bài toán con chồng lặp hay không?

Nếu các bài toán con chồng lặp, như Fibonacci đệ quy ngây thơ, cây đệ quy có thể tăng theo cấp số nhân. Memoization hoặc dynamic programming có thể thay đổi số trạng thái cần tính.

## 9. Phân tích cấu trúc dữ liệu được gọi

Mã nguồn thường dùng các thao tác trừu tượng như thêm, xóa, tìm kiếm, lấy min hoặc duyệt phần tử. Chi phí phụ thuộc cấu trúc dữ liệu bên dưới.

| Cấu trúc | Thao tác | Cận điển hình | Điều kiện |
|---|---|---:|---|
| Mảng | Truy cập theo chỉ số | \(O(1)\) | Chỉ số hợp lệ |
| Vector động | Thêm cuối | \(O(1)\) khấu hao | Có thể có lần cấp phát lại \(O(n)\) |
| Danh sách liên kết | Thêm đầu | \(O(1)\) | Đã có nút cần nối |
| Hash set | Tìm/thêm/xóa | \(O(1)\) kỳ vọng | Giả định băm và xử lý va chạm |
| Cây tìm kiếm cân bằng | Tìm/thêm/xóa | \(O(\log n)\) | Cây duy trì cân bằng |
| Binary heap | Insert/extract-min | \(O(\log n)\) | Heap có \(n\) phần tử |
| Ma trận kề | Kiểm tra cạnh | \(O(1)\) | Truy cập theo hai chỉ số |
| Danh sách kề | Duyệt láng giềng | \(O(\deg(v))\) | Danh sách của đỉnh \(v\) |

Khi phân tích mã, không chỉ đọc tên phương thức. Cần biết thư viện hoặc cấu trúc đang sử dụng và loại bảo đảm: worst-case, expected hay amortized.

## 10. Cộng chi phí tuần tự và nhánh điều kiện

Nếu chương trình thực hiện các đoạn tuần tự có chi phí \(T_1(n),T_2(n),\ldots,T_k(n)\), tổng chi phí là:

\[
T(n)=\sum_{i=1}^{k}T_i(n)
\]

Trong ký hiệu tiệm cận, tổng thường được chi phối bởi hạng tăng nhanh nhất.

Ví dụ:

    readInput(A)       // O(n)
    sort(A)            // O(n log n)
    scan(A)            // O(n)

Tổng là:

\[
O(n)+O(n\log n)+O(n)=O(n\log n)
\]

Với nhánh điều kiện, cần phân biệt worst-case và average-case. Nếu nhánh A tốn \(O(n)\), nhánh B tốn \(O(n^2)\), worst-case là \(O(n^2)\). Muốn tính trung bình, phải biết xác suất đi vào từng nhánh theo mô hình đầu vào.

Không thể tự gán xác suất 50/50 cho hai nhánh nếu đặc tả hoặc phân bố dữ liệu không hỗ trợ giả định đó.

## 11. Xác định mô hình RAM

Mô hình RAM (Random Access Machine) thường giả định:

- Truy cập một từ nhớ theo chỉ số có chi phí \(O(1)\).
- Phép toán số học trên từ máy có chi phí \(O(1)\).
- So sánh, gán và thao tác điều khiển cơ bản có chi phí hằng số.

Mô hình này phù hợp với nhiều phân tích thuật toán cơ bản khi dữ liệu và số nguyên nằm trong một số từ máy cố định.

Khi dùng mô hình RAM, hãy ghi rõ giả định:

- Giá trị có vừa trong một từ máy không?
- Mảng có truy cập ngẫu nhiên không?
- Phép băm hoặc phép toán thư viện có bảo đảm gì?
- Có bỏ qua cache miss và I/O không?

Mô hình RAM là lựa chọn tốt cho phân tích phép toán cơ bản, nhưng không phải mô hình phù hợp nhất cho mọi bài toán.

## 12. Khi nào cần mô hình bit?

Nếu dữ liệu chứa số nguyên lớn, phân số, số chính xác tùy ý hoặc phép toán phụ thuộc độ dài biểu diễn, nên phân tích theo số bit.

Gọi \(b\) là số bit của toán hạng. Chi phí cộng hai số nguyên \(b\)-bit thường là \(O(b)\); phép nhân số nguyên lớn phụ thuộc thuật toán nhân, có thể dùng cận \(M(b)\).

Ví dụ, nếu vòng lặp chạy \(n\) lần và mỗi lần nhân hai số có độ dài bit tăng đến \(b(n)\), tổng chi phí không thể tự động viết \(O(n)\). Cần cộng chi phí từng phép nhân theo kích thước toán hạng ở thời điểm đó.

Mô hình bit đặc biệt quan trọng với số học chính xác tùy ý, số nguyên lớn, phân số, thuật toán mật mã và chuyển đổi biểu diễn số.

## 13. Khi nào cần mô hình I/O?

Nếu dữ liệu lớn hơn RAM hoặc hiệu năng bị giới hạn bởi truyền dữ liệu, nên đếm số block I/O.

Gọi:

- \(N\): số phần tử dữ liệu.
- \(M\): số phần tử chứa được trong bộ nhớ trong.
- \(B\): số phần tử trong một block truyền.

Một lượt quét tuần tự qua \(N\) phần tử cần:

\[
\Theta\left(1+\frac NB\right)
\]

lần I/O.

Nếu mã đọc từng bản ghi tuần tự, chi phí I/O có thể gần số block. Nếu mã nhảy ngẫu nhiên giữa các page, số lần truyền có thể tăng đáng kể.

Mô hình I/O phù hợp khi phân tích sắp xếp ngoài bộ nhớ, tìm kiếm trong B-tree, quét bảng cơ sở dữ liệu, join dữ liệu lớn, đọc/ghi tệp và xử lý luồng.

Cần tính cả đọc lẫn ghi, tệp trung gian và số lượt quét.

## 14. Khi nào cần mô hình song song?

Nếu mã chạy trên nhiều lõi hoặc nhiều worker, cần phân biệt tổng công việc và thời gian song song.

- \(W(n)\): tổng số công việc (work).
- \(S(n)\): độ dài đường găng (span), tức chuỗi phụ thuộc dài nhất.
- \(P\): số bộ xử lý.

Một cận dưới thường dùng cho thời gian chạy là:

\[
T_P(n)\geq\max\left(\frac{W(n)}P,S(n)\right)
\]

Một thuật toán có tổng công việc lớn nhưng span nhỏ có thể hưởng lợi từ nhiều bộ xử lý. Ngược lại, nếu các bước phụ thuộc tuần tự, tăng số worker không giảm thời gian tương ứng.

Khi đọc mã song song, cần tìm vùng công việc có thể chạy đồng thời, điểm đồng bộ và khóa, tranh chấp dữ liệu, chi phí truyền dữ liệu giữa worker, cân bằng tải và số worker thực tế.

Không nên chia thời gian tuần tự cho số lõi rồi xem đó là thời gian song song chắc chắn đạt được.

## 15. Chọn loại bảo đảm cần báo cáo

Sau khi chọn mô hình chi phí, cần xác định loại phân tích:

| Loại bảo đảm | Câu hỏi cần trả lời |
|---|---|
| Worst-case | Đầu vào hợp lệ bất lợi nhất tốn bao nhiêu? |
| Best-case | Trường hợp thuận lợi nhất tốn bao nhiêu? |
| Average-case | Kỳ vọng theo phân bố đầu vào nào? |
| Expected | Kỳ vọng theo lựa chọn ngẫu nhiên nào của thuật toán? |
| Amortized | Tổng chi phí của một chuỗi thao tác được chặn ra sao? |
| High-probability | Xác suất vượt một ngưỡng chi phí bị chặn thế nào? |

Một cận không có nhãn loại bảo đảm dễ gây hiểu nhầm. Ví dụ, hash set thường có \(O(1)\) kỳ vọng, còn vector append có \(O(1)\) khấu hao; cả hai không phải cận worst-case \(O(1)\) cho từng thao tác.

Nếu đầu vào thỏa một lời hứa như đồ thị thưa hoặc mảng gần sắp xếp, phải ghi rõ cận có điều kiện đó.

## 16. Ví dụ tổng hợp: đọc và phân tích một đoạn mã

Xét mã giả:

    function processGraph(G):
        visited = array of false values
        for each vertex s in G.vertices:
            if not visited[s]:
                BFS(G, s)

Giả sử BFS dùng danh sách kề và mỗi đỉnh/cạnh được đánh dấu hoặc duyệt số lần hằng số.

**Bước 1 — Đặc tả:** chương trình duyệt tất cả thành phần liên thông của đồ thị.

**Bước 2 — Tham số:** \(V\) là số đỉnh, \(E\) là số cạnh.

**Bước 3 — Phân tích vòng ngoài:** vòng lặp kiểm tra mỗi đỉnh một lần, chi phí \(O(V)\).

**Bước 4 — Phân tích BFS:** các lần BFS trên những thành phần khác nhau không lặp lại việc duyệt một cạnh đã được xử lý. Tổng số đỉnh được đưa vào hàng đợi là \(V\), tổng số mục danh sách kề được duyệt là \(O(E)\).

**Bước 5 — Cộng chi phí:**

\[
T(V,E)=O(V)+O(V+E)=O(V+E)
\]

**Bước 6 — Bộ nhớ:** mảng visited là \(O(V)\), hàng đợi tối đa \(O(V)\); không tính bộ nhớ đồ thị đầu vào thì bộ nhớ phụ là \(O(V)\).

**Bước 7 — Chọn mô hình:** đây là phân tích RAM với danh sách kề. Nếu đồ thị được lưu ngoài bộ nhớ, cần phân tích thêm số block I/O; nếu dùng ma trận kề, chi phí duyệt láng giềng có thể đổi thành \(O(V^2)\).

Kết luận chỉ rõ mô hình, tham số và biểu diễn, nên người đọc biết \(O(V+E)\) áp dụng trong điều kiện nào.

## 17. Ví dụ tổng hợp: phân tích chi phí của nhiều truy vấn

Giả sử chương trình nhận mảng \(A\) gồm \(n\) phần tử và thực hiện \(q\) truy vấn tìm kiếm.

Có hai phương án:

**Phương án A — Tìm tuyến tính mỗi lần:**

Mỗi truy vấn có worst-case \(O(n)\). Tổng:

\[
T_A(n,q)=O(qn)
\]

**Phương án B — Sắp xếp một lần rồi tìm nhị phân:**

Sắp xếp tốn \(O(n\log n)\), mỗi truy vấn tốn \(O(\log n)\). Tổng:

\[
T_B(n,q)=O(n\log n+q\log n)
\]

Phương án B có lợi khi số truy vấn đủ lớn, nhưng nếu \(q\) rất nhỏ, chi phí sắp xếp có thể không đáng. Cũng cần tính chi phí sao chép, cập nhật dữ liệu và yêu cầu giữ nguyên thứ tự ban đầu.

Ví dụ cho thấy phân tích phải bao gồm số lần sử dụng cấu trúc và chi phí tiền xử lý, không chỉ độ phức tạp của một truy vấn riêng lẻ.

## 18. Phân tích bộ nhớ cùng với thời gian

Đừng chỉ đọc các vòng lặp. Hãy ghi lại dữ liệu nào được tạo và tồn tại đồng thời:

- Mảng phụ có kích thước theo \(n\) không?
- Đệ quy có dùng stack sâu bao nhiêu?
- Có tạo bản sao hoặc chuỗi trung gian không?
- Hàng đợi hoặc heap có thể chứa tối đa bao nhiêu phần tử?
- Bộ đệm I/O có kích thước bao nhiêu?
- Chạy song song có nhân bản dữ liệu theo số worker không?

Ví dụ merge sort thường dùng \(O(n)\) bộ nhớ phụ cho mảng trộn và có stack đệ quy \(O(\log n)\). Quicksort có thể dùng stack \(O(\log n)\) kỳ vọng với cách phân hoạch phù hợp, nhưng worst-case có thể \(O(n)\) nếu phân hoạch lệch liên tục.

Bộ nhớ có thể là giới hạn trước khi thời gian trở thành vấn đề. Một thuật toán có thời gian tốt nhưng cần \(O(n^2)\) bộ nhớ có thể không phù hợp với dữ liệu lớn.

## 19. Xây dựng bảng phân tích trước khi kết luận

Một bảng ngắn giúp kiểm tra các thành phần đã được xét đầy đủ:

| Thành phần | Câu hỏi | Kết quả cần ghi |
|---|---|---|
| Đặc tả | Chương trình phải trả gì? | Đầu vào, đầu ra, điều kiện |
| Tham số | Công việc phụ thuộc vào đại lượng nào? | \(n,V,E,K,b,q,\ldots\) |
| Vòng lặp | Mỗi vòng chạy bao nhiêu lần? | Tổng số lần lặp |
| Lời gọi | Thao tác bên trong có chi phí gì? | Cận của cấu trúc dữ liệu/hàm |
| Đệ quy | Có bao nhiêu bài toán con? | Truy hồi và nghiệm |
| Mô hình | Đang đếm loại chi phí nào? | RAM, bit, I/O, song song |
| Bảo đảm | Xét trường hợp nào? | Worst, average, expected, amortized |
| Bộ nhớ | Dữ liệu phụ lớn nhất là bao nhiêu? | \(S(n)\) |
| Điều kiện | Có lời hứa về dữ liệu không? | Phạm vi áp dụng |
| Kết luận | Hạng chi phối là gì? | Cận cuối và giả định |

Nếu một hàng chưa có câu trả lời, cần quay lại mã hoặc đặc tả trước khi kết luận.

## 20. Những lỗi thường gặp khi phân tích mã

**Chỉ đếm số vòng lặp.** Một lời gọi hàm bên trong có thể tốn \(O(n)\) hoặc hơn.

**Coi mọi phép toán là hằng số.** Phép nhân số nguyên lớn, sao chép chuỗi hoặc thao tác I/O không nhất thiết là \(O(1)\).

**Dùng sai tham số.** BFS phụ thuộc \(V,E\); counting sort phụ thuộc \(n,K\); không nên chỉ viết \(n\) nếu thiếu tham số quan trọng.

**Bỏ qua chi phí khởi tạo.** Tạo mảng \(K\) ô hoặc đọc dữ liệu có thể chi phối thời gian.

**Nhầm cận khấu hao với worst-case từng thao tác.** Append vector có thể có một lần cấp phát lại tốn \(O(n)\).

**Nhầm expected với average-case.** Phải ghi rõ ngẫu nhiên đến từ đầu vào hay từ thuật toán.

**Bỏ qua biểu diễn dữ liệu.** Ma trận kề và danh sách kề có chi phí duyệt khác nhau.

**Chỉ phân tích thời gian.** Bộ nhớ, I/O và truyền dữ liệu có thể là giới hạn chính.

**Kết luận không nêu giả định.** Một cận chỉ có ý nghĩa khi biết mô hình, đầu vào và loại bảo đảm.

## 21. Quy trình thực hành hoàn chỉnh

1. **Đọc đặc tả.** Xác định đầu vào, đầu ra, tính đúng và điều kiện dữ liệu.
2. **Đọc toàn bộ luồng mã.** Theo dõi lời gọi hàm, nhánh, vòng lặp, đệ quy và thao tác I/O.
3. **Định nghĩa tham số.** Chọn kích thước biểu diễn và các tham số cấu trúc như \(V,E,K,I,b,q\).
4. **Lập bảng chi phí thành phần.** Ghi số lần thực hiện và cận của từng thao tác.
5. **Giải vòng lặp và truy hồi.** Tính tổng số lần lặp, cây đệ quy hoặc phương trình truy hồi.
6. **Chọn mô hình.** RAM cho phép toán cơ bản; bit cho số lớn; I/O cho dữ liệu ngoài bộ nhớ; song song cho nhiều worker.
7. **Chọn loại bảo đảm.** Worst-case, average-case, expected, amortized hoặc high-probability.
8. **Cộng chi phí.** Tính tổng tuần tự, nhánh, vòng lặp và tiền xử lý; giữ các tham số quan trọng.
9. **Phân tích bộ nhớ.** Tính cấu trúc phụ, stack, buffer và dữ liệu nhân bản.
10. **Kiểm tra trường hợp biên.** Đầu vào rỗng, nhỏ nhất, lớn nhất, lệch, trùng lặp và bất lợi.
11. **Viết kết luận có điều kiện.** Nêu cận, mô hình, biểu diễn và giả định.
12. **Đối chiếu thực nghiệm khi cần.** Dùng benchmark để kiểm tra hằng số, locality và hành vi trên workload thật.

## 22. Bài tập tự luyện

1. Với một vòng lặp tăng \(i\) thêm 3 cho đến khi \(i\geq n\), hãy xác định số lần lặp và thời gian nếu thân vòng lặp \(O(1)\).
2. Phân tích tổng số lần thực hiện của hai vòng lặp có giới hạn \(j<i\), với \(0\leq i<n\).
3. Một vòng lặp \(n\) lần gọi hàm tìm kiếm tuyến tính trên danh sách hiện có tối đa \(n\) phần tử. Hãy xác định cận worst-case tổng thể.
4. Một hàm đệ quy gọi hai bài toán con kích thước \(n/2\) và làm thêm \(O(n)\) công việc. Viết truy hồi và giải.
5. Vì sao BFS cần hai tham số \(V,E\) khi dùng danh sách kề?
6. Một thuật toán chạy \(O(n+K)\), trong đó \(K\) được mã hóa nhị phân. Hãy giải thích khi nào cận này là giả đa thức.
7. Với một số nguyên \(b\)-bit, vì sao phép cộng không nên luôn được tính \(O(1)\) trong mô hình bit?
8. Một chương trình đọc tuần tự \(N\) bản ghi, mỗi block chứa \(B\) bản ghi. Tính số lần I/O và so sánh với truy cập ngẫu nhiên.
9. Một thuật toán có work \(W(n)=n^2\), span \(S(n)=n\) và chạy trên \(P\) bộ xử lý. Nêu cận dưới cho thời gian song song.
10. Một mảng được sắp xếp trước rồi nhận \(q\) truy vấn. So sánh tổng chi phí tìm tuyến tính và tìm nhị phân; khi nào cần tính chi phí sắp xếp?
11. Phân biệt \(O(1)\) kỳ vọng của hash set với \(O(1)\) khấu hao của append vector.
12. Chọn một đoạn mã thực tế. Hãy viết đặc tả, xác định tham số, phân tích từng thành phần, chọn mô hình chi phí, tính thời gian và bộ nhớ, rồi nêu rõ giả định.

Phân tích mã hiệu quả bắt đầu từ đặc tả và kết thúc bằng một kết luận có phạm vi rõ ràng. Cần xác định tham số phản ánh đầu vào, đếm công việc của từng cấu trúc điều khiển, tính chi phí các lời gọi và chọn mô hình phù hợp với tài nguyên đang quan tâm. Một kết luận tốt nêu cả cận thời gian, bộ nhớ, loại bảo đảm và giả định về dữ liệu, thay vì chỉ đưa ra một ký hiệu Big-O tách rời chương trình.
