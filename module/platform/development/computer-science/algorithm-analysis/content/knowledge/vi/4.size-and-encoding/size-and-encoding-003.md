# Các tham số n, m, k và lý do không luôn gộp thành một biến

*Chương: Quy mô và mã hóa*

Khi phân tích thuật toán, ta thường dùng \(n\) để biểu diễn kích thước đầu vào. Cách viết này thuận tiện nếu bài toán có một đại lượng quy mô chính, chẳng hạn một mảng gồm \(n\) phần tử. Nhưng nhiều bài toán có nhiều chiều kích thước độc lập: hai mảng có độ dài \(n\) và \(m\), một ma trận có \(n\) hàng và \(m\) cột, đồ thị có \(V\) đỉnh và \(E\) cạnh, hoặc một văn bản dài \(n\) được tìm kiếm bằng mẫu dài \(m\).

Khi đó, thay mọi đại lượng bằng một chữ \(n\) có thể che mất cấu trúc của bài toán. Thuật toán có thể tuyến tính theo một tham số nhưng bậc hai theo tham số khác; một tham số có thể là số phần tử, một tham số khác là miền giá trị, số truy vấn hoặc kích thước kết quả. Việc giữ riêng các tham số giúp mô tả chính xác chi phí, nhận ra giả thiết nào đang được dùng và so sánh thuật toán trên nhiều dạng đầu vào.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong phạm vi đó, xác định đúng các tham số \(n\), \(m\), \(k\) và quan hệ giữa chúng là bước đầu để xây dựng mô hình chi phí đáng tin cậy.

## 1. Các ký hiệu n, m, k không có ý nghĩa cố định

\(n\), \(m\), \(k\) chỉ là tên biến toán học. Không có quy tắc phổ quát nói rằng \(n\) luôn là số phần tử, \(m\) luôn là số cạnh hay \(k\) luôn là số nhóm. Ý nghĩa của mỗi ký hiệu phải được định nghĩa theo bài toán.

Một số cách dùng thường gặp:

| Ký hiệu | Có thể biểu diễn | Ví dụ |
|---|---|---|
| \(n\) | Số phần tử, số đỉnh, độ dài văn bản, số bản ghi | Mảng \(n\) phần tử |
| \(m\) | Số phần tử của đầu vào thứ hai, số cạnh, số cột, độ dài mẫu | Ma trận có \(m\) cột |
| \(k\) | Số nhóm, số truy vấn, số giá trị khác nhau, kích thước bảng chữ cái, số lựa chọn | Có \(k\) khóa hoặc \(k\) truy vấn |

Đây là các ví dụ về vai trò, không phải quy ước bắt buộc. Một tài liệu có thể dùng \(V,E\) cho đồ thị, \(N,M\) cho kích thước ma trận, hoặc \(q\) cho số truy vấn. Điều quan trọng là định nghĩa ký hiệu trước khi dùng và giữ nguyên ý nghĩa trong toàn bộ phân tích.

### 1.1. Mô tả đầu vào bằng nhiều đại lượng

Giả sử một thuật toán nhận hai danh sách:

- Danh sách thứ nhất có \(n\) phần tử.
- Danh sách thứ hai có \(m\) phần tử.

Ta có thể biểu diễn thời gian bằng \(T(n,m)\). Cách viết này nói rõ thuật toán phụ thuộc vào cả hai độ dài.

Nếu chỉ viết \(T(n)\), người đọc không biết \(m\) được cố định, bằng \(n\), bị chặn bởi \(n\), hay có thể tăng độc lập. Một kết luận tiệm cận chỉ có ý nghĩa khi các tham số và quan hệ giữa chúng đã rõ.

### 1.2. Một tham số có thể không phải số phần tử

Với bài toán đếm tần suất, \(n\) có thể là số giá trị đầu vào còn \(k\) là số giá trị khác nhau có thể xuất hiện. Với thuật toán xử lý chuỗi, \(n\) và \(m\) có thể là độ dài văn bản và mẫu; \(k\) có thể là kích thước bảng chữ cái. Với bài toán đồ thị, \(V\) và \(E\) lần lượt là số đỉnh và số cạnh.

Phân biệt vai trò này rất quan trọng vì các tham số thường chi phối những phần khác nhau của thuật toán. Một vòng lặp có thể chạy \(n\) lần, nhưng mỗi lần cần duyệt \(k\) nhóm; một cấu trúc có thể cần bộ nhớ tỷ lệ với \(k\), dù đầu vào có \(n\) phần tử.

## 2. Hàm chi phí nhiều biến

Với một tham số, ta thường viết \(T(n)\). Với nhiều tham số độc lập, hãy giữ chúng trong hàm:

\[
T(n,m,k)
\]

Đây là hàm chi phí theo ba đại lượng. Một ví dụ:

\[
T(n,m,k)=3n+2m+5k+nm
\]

Nếu \(n,m,k\) có thể thay đổi độc lập, không thể tùy ý thay \(m\) và \(k\) bằng \(n\). Cận trên đơn giản của biểu thức trên là \(O(n+m+k+nm)\), nhưng có thể rút gọn thêm khi biết các quan hệ cụ thể giữa tham số.

### 2.1. Ký pháp tiệm cận nhiều biến

Khi viết:

\[
T(n,m)=O(f(n,m))
\]

ta muốn nói tồn tại một hằng số \(c>0\) và một miền đủ lớn của các tham số sao cho:

\[
T(n,m)\le c\,f(n,m)
\]

trong miền đang xét. Hằng số \(c\) không được phụ thuộc vào \(n\) hoặc \(m\). Tương tự, \(\Omega(f(n,m))\) là cận dưới và \(\Theta(f(n,m))\) là cận chặt khi cả cận trên lẫn cận dưới cùng đúng trong miền đã nêu.

Với nhiều biến, cần nói rõ miền tham số. Ví dụ, một thuật toán chỉ nhận đầu vào thỏa \(1\le m\le n\) có thể có cận được phát biểu trên miền đó. Không nên lấy một kết luận đúng khi \(m\le n\) rồi áp dụng cho mọi cặp \(n,m\) độc lập.

### 2.2. Tổng, tích và giá trị lớn nhất

Một số biểu thức thường gặp:

| Biểu thức | Diễn giải điển hình |
|---|---|
| \(O(n+m)\) | Xử lý tuyến tính hai phần dữ liệu |
| \(O(nm)\) | Với mỗi phần tử của phần thứ nhất, xét toàn bộ phần thứ hai |
| \(O(n+m+k)\) | Xử lý ba tập dữ liệu riêng |
| \(O(nmk)\) | Ba vòng lặp lồng nhau hoặc một phép tính có ba chiều |
| \(O(\max(n,m))\) | Chi phí tỷ lệ với chiều lớn hơn |
| \(O(\log n+\log m)\) | Có các quá trình chia đôi theo từng tham số |

Với \(n,m\ge0\), ta có:

\[
n+m\le 2\max(n,m)
\]

và:

\[
\max(n,m)\le n+m
\]

Do đó \(O(n+m)\) và \(O(\max(n,m))\) là hai cách viết tương đương về bậc tiệm cận trên miền này. Tuy nhiên, \(O(nm)\) không tương đương với \(O(n+m)\); tích có thể tăng nhanh hơn rất nhiều khi cả hai tham số cùng tăng.

### 2.3. Cận trên không tự động là cận chặt

Nếu thuật toán thực hiện \(n+m\) thao tác, ta có thể nói \(O(n+m)\). Muốn nói \(\Theta(n+m)\), cần chứng minh thuật toán thực sự thực hiện ít nhất một lượng thao tác tỷ lệ với \(n+m\) trên miền đầu vào đang xét.

Tương tự, một thuật toán có thời gian \(O(nm)\) không nhất thiết cần \(\Theta(nm)\). Có thể cận trên đó chưa chặt, hoặc một nhánh điều kiện khiến nhiều trường hợp kết thúc sớm. Hãy phân biệt cận trên, cận dưới và cận chặt.

## 3. Vì sao không nên gộp mọi kích thước thành một biến?

Gộp tham số có thể làm biểu thức ngắn hơn, nhưng thường làm mất thông tin về cấu trúc đầu vào và điều kiện áp dụng.

### 3.1. Hai kích thước có thể tăng độc lập

Giả sử \(n\) là số bản ghi trong tệp A và \(m\) là số bản ghi trong tệp B. Có thể xảy ra:

- \(n=10\), \(m=1\,000\,000\).
- \(n=1\,000\,000\), \(m=10\).
- \(n=m=100\,000\).

Nếu thuật toán có thời gian \(O(nm)\), ba trường hợp trên có chi phí khác nhau đáng kể. Việc đổi cả hai thành một biến mà không nêu cách ánh xạ sẽ làm mất khả năng phân biệt chúng.

### 3.2. Gộp bằng tổng có thể làm mất độ chính xác

Đặt \(N=n+m\). Khi đó:

\[
nm\le \frac{(n+m)^2}{4}=\frac{N^2}{4}
\]

Vì vậy \(O(nm)\) có thể được chặn trên bởi \(O(N^2)\). Nhưng \(O(N^2)\) có thể lỏng hơn nhiều: nếu \(n=1\) và \(m=N-1\), tích chỉ có bậc \(O(N)\), trong khi cận \(O(N^2)\) không thể hiện điều đó.

Ngược lại, nếu thuật toán quét cả hai danh sách một lần, \(O(n+m)\) mô tả chính xác hơn việc viết \(O(N)\), dù hai cách có cùng bậc khi \(N=n+m\). Giữ tên tham số ban đầu giúp người đọc thấy rõ công việc đến từ đâu.

### 3.3. Một tham số có thể chi phối một phần khác

Ví dụ, thuật toán xây bảng đếm từ \(n\) giá trị nằm trong miền \(0,\ldots,k-1\):

- Đọc và xử lý các giá trị: \(O(n)\).
- Khởi tạo bảng đếm có \(k\) ô: \(O(k)\).
- Bộ nhớ bảng: \(O(k)\).

Tổng thời gian là \(O(n+k)\), bộ nhớ phụ trợ là \(O(k)\). Nếu gộp \(n\) và \(k\), ta khó nhận ra rằng một đầu vào ngắn vẫn có thể yêu cầu bảng lớn khi miền giá trị \(k\) rộng.

## 4. Chỉ gộp tham số khi có quan hệ được chứng minh

Có thể rút gọn biểu thức nhiều biến nếu bài toán hoặc đặc tả cung cấp quan hệ giữa các tham số. Quan hệ đó phải được nêu rõ, không được suy đoán từ ví dụ.

### 4.1. Trường hợp \(m=n\)

Nếu hai mảng luôn có cùng độ dài, ta có thể đặt \(m=n\). Khi đó:

\[
O(n+m)=O(2n)=O(n)
\]

và:

\[
O(nm)=O(n^2)
\]

Phép thay thế hợp lệ vì \(m=n\) là điều kiện của bài toán.

### 4.2. Trường hợp \(m\le n\)

Nếu \(m\le n\), ta có:

\[
n+m\le 2n
\]

nên \(O(n+m)\) có thể rút gọn thành \(O(n)\). Nhưng không thể từ \(m\le n\) kết luận \(nm=\Theta(n^2)\). Ta chỉ có \(nm\le n^2\), tức \(O(nm)\) có thể được chặn trên bởi \(O(n^2)\). Nếu \(m\) nhỏ hơn nhiều so với \(n\), hai biểu thức khác nhau đáng kể.

### 4.3. Trường hợp \(k\) là hằng số

Nếu \(k\) bị chặn bởi một hằng số độc lập với đầu vào, \(O(n+k)\) rút gọn thành \(O(n)\). Nếu \(k\) chỉ “thường nhỏ” trong dữ liệu thử nghiệm nhưng không có cận cố định trong đặc tả, không được bỏ \(k\) khỏi phân tích tiệm cận.

### 4.4. Quan hệ do cấu trúc bài toán

Với đồ thị đơn vô hướng có \(V\) đỉnh:

\[
0\le E\le \frac{V(V-1)}{2}
\]

Do đó \(E=O(V^2)\). Nếu đồ thị được giả định là thưa và có \(E=O(V)\), ta có thể rút gọn \(O(V+E)\) thành \(O(V)\). Nhưng nếu không có giả thiết thưa, không gian danh sách kề vẫn phải được mô tả là \(O(V+E)\).

Một quan hệ khác thường gặp trong so khớp chuỗi là \(m\le n\), nếu ta chỉ xét trường hợp mẫu không dài hơn văn bản. Điều kiện này cho phép một số rút gọn, nhưng không có nghĩa \(m\) bằng \(n\).

## 5. Ví dụ 1: hai ma trận có kích thước không vuông

Xét phép nhân ma trận:

- Ma trận \(A\) có \(n\) hàng và \(m\) cột.
- Ma trận \(B\) có \(m\) hàng và \(k\) cột.
- Kết quả \(C=A\times B\) có \(n\) hàng và \(k\) cột.

Phép nhân hợp lệ vì số cột của \(A\) bằng số hàng của \(B\).

Với cách nhân ma trận thông thường:

~~~python
def nhan_ma_tran(A, B, n, m, k):
    C = [[0 for _ in range(k)] for _ in range(n)]
    for i in range(n):
        for j in range(k):
            for t in range(m):
                C[i][j] += A[i][t] * B[t][j]
    return C
~~~

Ba vòng lặp có số lần lặp lần lượt là \(n\), \(k\) và \(m\). Mỗi bộ ba \((i,j,t)\) thực hiện một số cố định phép toán số học trong mô hình số thực hoặc số nguyên có kích thước cố định. Vì thế:

\[
T(n,m,k)=\Theta(nmk)
\]

Kích thước dữ liệu:

| Thành phần | Số phần tử |
|---|---:|
| Ma trận \(A\) | \(nm\) |
| Ma trận \(B\) | \(mk\) |
| Ma trận kết quả \(C\) | \(nk\) |

Nếu lưu cả hai đầu vào và ma trận kết quả, tổng số ô là \(\Theta(nm+mk+nk)\). Nếu chỉ xét bộ nhớ phụ trợ ngoài kết quả, cách cài đặt trên cần thêm các biến vòng lặp và biến tạm, còn ma trận \(C\) là đầu ra.

Chỉ khi ma trận vuông và cả ba kích thước bằng nhau, tức \(n=m=k\), ta mới viết thời gian \(\Theta(n^3)\). Nếu \(n=100\), \(m=10\,000\), \(k=20\), việc thay tất cả bằng một \(n\) duy nhất sẽ che mất kích thước thật của phép tính.

## 6. Ví dụ 2: đồ thị có số đỉnh và số cạnh

Đồ thị thường được mô tả bằng:

- \(V\): số đỉnh.
- \(E\): số cạnh.

Hai tham số này không thể luôn thay thế cho nhau. Một đồ thị có nhiều đỉnh nhưng ít cạnh rất khác một đồ thị có số đỉnh tương tự nhưng gần đầy đủ cạnh.

### 6.1. Biểu diễn đồ thị

Với danh sách kề, mỗi đỉnh có một danh sách các đỉnh kề:

\[
S_{\text{danh sách kề}}=O(V+E)
\]

Với ma trận kề, ta lưu một ô cho mỗi cặp đỉnh:

\[
S_{\text{ma trận kề}}=O(V^2)
\]

Trên đồ thị thưa, danh sách kề thường tiết kiệm bộ nhớ hơn. Trên đồ thị dày, hai cách biểu diễn có thể gần nhau về bậc hoặc ma trận có lợi thế cho thao tác kiểm tra cạnh.

### 6.2. Duyệt đồ thị

BFS trên danh sách kề xử lý mỗi đỉnh và mỗi cạnh một số lần hằng số, nên thời gian là:

\[
T(V,E)=O(V+E)
\]

Nếu dùng ma trận kề và với mỗi đỉnh đã thăm phải quét cả hàng \(V\) ô để tìm láng giềng, thời gian có thể là \(O(V^2)\).

Nếu đồ thị thưa với \(E=O(V)\), BFS trên danh sách kề có thời gian \(O(V)\). Nếu đồ thị dày với \(E=\Theta(V^2)\), cận \(O(V+E)\) trở thành \(O(V^2)\). Việc giữ cả \(V\) và \(E\) trong biểu thức cho phép nhìn thấy hai chế độ này.

## 7. Ví dụ 3: văn bản, mẫu và bảng chữ cái

Xét bài toán tìm một mẫu trong văn bản:

- \(n\): độ dài văn bản.
- \(m\): độ dài mẫu.
- \(k\): số ký tự có thể xuất hiện trong bảng chữ cái.

Với cách tìm kiếm ngây thơ, ta thử đặt mẫu tại từng vị trí hợp lệ trong văn bản rồi so sánh tối đa \(m\) ký tự:

\[
T(n,m)=O((n-m+1)m)
\]

trong trường hợp \(1\le m\le n\). Một cận trên đơn giản là \(O(nm)\).

Thuật toán KMP tiền xử lý mẫu rồi quét văn bản, đạt thời gian \(O(n+m)\) với phép so sánh ký tự được tính là hằng số. KMP không cần bảng chuyển trạng thái có kích thước \(k\), vì nó dùng cấu trúc tiền tố của chính mẫu.

Một thuật toán so khớp khác có thể xây dựng máy trạng thái cho từng ký tự trong bảng chữ cái. Khi đó, thời gian hoặc bộ nhớ tiền xử lý có thể phụ thuộc \(m\) và \(k\), chẳng hạn bảng chuyển trạng thái có \(O(mk)\) ô. Nếu bỏ \(k\), ta sẽ không thấy chi phí tăng theo kích thước bảng chữ cái.

Ví dụ này cho thấy cùng một bài toán có thể có các tham số khác nhau: số ký tự trong văn bản, số ký tự trong mẫu và số ký tự có thể có. Chúng tác động đến số vị trí thử, chi phí so sánh và kích thước cấu trúc tiền xử lý.

## 8. Ví dụ 4: số phần tử, miền giá trị và số nhóm

Giả sử có \(n\) số nguyên, mỗi số nằm trong miền \(0,\ldots,k-1\). Ta muốn đếm tần suất xuất hiện của từng giá trị.

~~~python
def dem_tan_suat(a, k):
    dem = [0] * k
    for x in a:
        dem[x] += 1
    return dem
~~~

Trong mô hình truy cập mảng và số nguyên máy:

- Khởi tạo bảng đếm: \(\Theta(k)\).
- Duyệt \(n\) phần tử: \(\Theta(n)\).
- Bộ nhớ bảng đếm: \(\Theta(k)\).

Vì vậy:

\[
T(n,k)=\Theta(n+k),\qquad S(n,k)=\Theta(k)
\]

Nếu \(k=O(n)\), thời gian rút gọn thành \(O(n)\). Nếu \(k\) lớn hơn rất nhiều so với \(n\), việc khởi tạo bảng có thể chi phối. Chẳng hạn chỉ có 100 giá trị đầu vào nhưng miền giá trị có hàng tỷ vị trí, bảng đếm đặc sẽ không phù hợp về bộ nhớ.

Nếu chỉ có \(d\) giá trị phân biệt thực sự xuất hiện, một bảng băm có thể lưu \(O(d)\) khóa và bộ đếm thay vì cấp phát \(k\) ô. Khi đó, cần phân biệt \(d\) (số giá trị khác nhau quan sát được) với \(k\) (kích thước miền giá trị). Thời gian tra cứu còn phụ thuộc giả thiết về bảng băm và kích thước khóa.

## 9. Số truy vấn và chi phí tiền xử lý

Một thuật toán có thể nhận dữ liệu một lần rồi trả lời nhiều truy vấn. Khi đó nên tách:

- \(n\): kích thước dữ liệu gốc.
- \(k\): số truy vấn.
- \(P(n)\): thời gian tiền xử lý.
- \(Q(n)\): thời gian trả lời một truy vấn.

Tổng thời gian cho \(k\) truy vấn có dạng:

\[
T(n,k)=P(n)+kQ(n)
\]

Ví dụ, nếu tiền xử lý mảng để tạo tổng tiền tố mất \(O(n)\), mỗi truy vấn tổng đoạn mất \(O(1)\), thì:

\[
T(n,k)=O(n+k)
\]

Nếu không tiền xử lý và mỗi truy vấn phải duyệt tối đa \(n\) phần tử, tổng thời gian có thể là:

\[
T(n,k)=O(nk)
\]

Với một truy vấn, tiền xử lý có thể không đáng giá. Với rất nhiều truy vấn, chi phí tiền xử lý có thể được bù lại. Giữ riêng \(n\) và \(k\) giúp xác định điểm đánh đổi theo số lượng truy vấn.

## 10. Kích thước dữ liệu và kích thước mã hóa

Một điểm dễ nhầm là giá trị của tham số không nhất thiết bằng số bit cần để biểu diễn tham số đó.

Ví dụ, số nguyên dương \(N\) được viết ở hệ nhị phân cần:

\[
\Theta(\log N)
\]

bit. Nếu một thuật toán thực hiện \(N\) vòng lặp, thời gian của nó là \(O(N)\) theo giá trị \(N\), nhưng có thể là hàm mũ theo độ dài mã hóa \(\ell=\Theta(\log N)\):

\[
O(N)=O(2^{\Theta(\ell)})
\]

Điều này dẫn đến khái niệm thuật toán **giả đa thức** (pseudo-polynomial): thời gian đa thức theo giá trị số của đầu vào nhưng có thể không đa thức theo độ dài mã hóa nhị phân của đầu vào.

### Ví dụ: thuật toán phụ thuộc dung lượng ba lô

Một thuật toán quy hoạch động cho bài toán ba lô có thể có thời gian \(O(nW)\), trong đó \(n\) là số vật và \(W\) là sức chứa nguyên của ba lô. Nếu \(W\) được mã hóa bằng \(\ell\) bit, giá trị \(W\) có thể gần \(2^\ell\). Vì thế \(O(nW)\) không nhất thiết là đa thức theo tổng độ dài mã hóa đầu vào.

Nếu sức chứa được cho bằng dạng đơn phân (unary), độ dài biểu diễn có bậc \(W\), và cùng thuật toán có thể là đa thức theo kích thước biểu diễn đó. Cách mã hóa đầu vào có ảnh hưởng trực tiếp đến việc phân loại độ phức tạp.

### Kích thước tổng của nhiều phần dữ liệu

Nếu đầu vào gồm hai mảng chứa số nguyên có kích thước từ cố định, lượng dữ liệu đầu vào tỷ lệ với \(n+m\). Nếu đầu vào gồm hai ma trận \(n\times m\) và \(m\times k\), số phần tử dữ liệu là \(nm+mk\), chưa kể phần mã hóa kích thước và dấu phân cách.

Không nên nhầm số lượng tham số với kích thước đầu vào. Ba con số \(n,m,k\) có thể chỉ là ba số nguyên ngắn trong phần mô tả, trong khi các cấu trúc mà chúng xác định chứa hàng triệu phần tử.

## 11. Phân biệt tham số đầu vào, đầu ra và tham số phụ

Một phân tích rõ ràng cần xác định tham số nào mô tả dữ liệu đầu vào, tham số nào mô tả kết quả và tham số nào chỉ là đặc tính bổ sung.

| Loại tham số | Ý nghĩa | Ví dụ |
|---|---|---|
| Kích thước đầu vào | Dữ liệu thuật toán nhận | \(n\) phần tử, \(V\) đỉnh, \(E\) cạnh |
| Kích thước đầu ra | Lượng kết quả cần tạo | \(r\) cặp được liệt kê, \(s\) phần tử thỏa điều kiện |
| Tham số miền | Số giá trị có thể xuất hiện | \(k\) ký tự hoặc \(k\) khóa |
| Tham số truy vấn | Số lần yêu cầu kết quả | \(q\) truy vấn |
| Tham số cấu trúc | Đặc điểm ảnh hưởng đến xử lý | Độ cao \(h\) của cây, số cạnh \(E\) |
| Tham số mã hóa | Độ dài biểu diễn | \(b\) bit của số nguyên, \(L\) ký tự của chuỗi |

Ví dụ, một thuật toán liệt kê mọi cặp không thứ tự gồm hai phần tử khác nhau thỏa điều kiện có thể có đầu vào \(n\) phần tử nhưng đầu ra \(r\) cặp, với \(0\le r\le n(n-1)/2\). Nếu phải vật chất hóa kết quả, bộ nhớ đầu ra là \(O(r)\). Nếu chỉ phát kết quả theo luồng, bộ nhớ phụ trợ có thể nhỏ hơn nhiều.

Giữ riêng tham số đầu ra giúp tránh tuyên bố một thuật toán có bộ nhớ tuyến tính theo \(n\) trong khi chính đặc tả yêu cầu tạo ra số lượng kết quả bậc \(n^2\).

## 12. Tham số k trong phân tích tham số hóa

Trong một số bài toán, \(k\) là tham số đặc biệt được kỳ vọng nhỏ hơn đáng kể so với kích thước tổng \(n\). Khi đó, ta có thể nghiên cứu thuật toán theo **tham số hóa**.

Một dạng thời gian thường được quan tâm là:

\[
T(n,k)=f(k)\,n^c
\]

trong đó \(c\) là hằng số không phụ thuộc \(k\), còn \(f(k)\) chỉ phụ thuộc tham số \(k\). Dạng này được gọi là thời gian tham số hóa cố định (fixed-parameter tractable, FPT).

Ví dụ, nếu:

\[
T(n,k)=2^k n^2
\]

thì với \(k\) nhỏ, thuật toán có thể khả thi ngay cả khi \(n\) lớn. Nhưng nếu thời gian là \(n^k\), số mũ phụ thuộc \(k\), đây không phải dạng FPT theo định nghĩa trên.

Không phải bài toán nào cũng cần phân tích tham số hóa. Tuy nhiên, khi một đại lượng như số ngoại lệ, số đỉnh đặc biệt, số nhóm hoặc kích thước lời giải có thể nhỏ, giữ nó thành tham số riêng có thể cho thấy thuật toán hoạt động tốt trong miền đầu vào mà phân tích một biến không thể hiện.

## 13. Cách lập bảng tham số trước khi phân tích

Trước khi viết \(T(n,m,k)\), hãy lập một bảng ngắn:

| Câu hỏi | Nội dung cần ghi |
|---|---|
| Mỗi tham số đo gì? | Số phần tử, số cạnh, số truy vấn, số nhóm, độ dài chuỗi... |
| Đơn vị của tham số là gì? | Phần tử, bit, byte, nút, cạnh, khối, truy vấn... |
| Các tham số có độc lập không? | Có thể tăng riêng hay bị ràng buộc bởi đặc tả? |
| Có cận quan hệ nào? | \(m\le n\), \(E=O(V^2)\), \(k\le n\)... |
| Thao tác nào phụ thuộc tham số nào? | Vòng lặp ngoài theo \(n\), vòng lặp trong theo \(m\), bảng phụ theo \(k\)... |
| Đầu ra có kích thước riêng không? | Số kết quả \(r\), độ dài kết quả \(L\)... |
| Đang đo theo giá trị hay mã hóa? | Giá trị số \(N\) hay độ dài bit \(\log N\)? |

Sau khi trả lời, hãy viết hàm chi phí với các biến riêng. Chỉ thay thế hoặc rút gọn chúng khi quan hệ đã được chứng minh. Nếu nhiều tham số thực sự bị chặn bởi cùng một đại lượng, có thể định nghĩa thêm \(N\) để viết gọn, nhưng cần giữ lại định nghĩa \(N\) và giải thích thông tin nào được lược bỏ.

## 14. Ví dụ phân tích vòng lặp nhiều tham số

Xét hai danh sách có độ dài \(n\) và \(m\). Thuật toán kiểm tra mọi cặp phần tử:

~~~python
def kiem_tra_cap(A, B):
    ket_qua = []
    for x in A:
        for y in B:
            if thoa_dieu_kien(x, y):
                ket_qua.append((x, y))
    return ket_qua
~~~

Giả sử **thoa_dieu_kien** có chi phí hằng số, thao tác thêm kết quả có chi phí \(O(1)\) khấu hao (hoặc vùng kết quả đã được cấp đủ dung lượng), và số cặp thỏa điều kiện là \(r\).

- Vòng ngoài chạy \(n\) lần.
- Với mỗi lần vòng ngoài, vòng trong chạy \(m\) lần.
- Phép kiểm tra được thực hiện \(nm\) lần.
- Việc thêm kết quả có tổng cộng \(r\) lần.

Thời gian là \(O(nm+r)\). Vì \(r\le nm\), cận trên có thể rút gọn thành \(O(nm)\). Nếu kết quả được giữ trong danh sách, không gian đầu ra là \(O(r)\); nếu bỏ qua kết quả và chỉ đếm số cặp, không gian phụ trợ ngoài đầu vào có thể là \(O(1)\).

Ví dụ này phân biệt rõ ba đại lượng: \(n\) và \(m\) là kích thước hai đầu vào, còn \(r\) là kích thước kết quả. Không nên gộp chúng trước khi biết quan hệ và mục đích đo.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi bài toán đều có thể dùng một \(n\) | Nhiều bài toán có nhiều chiều độc lập; giữ riêng các tham số giúp mô tả đúng cấu trúc |
| \(n\) và \(m\) thường gần bằng nhau nên có thể thay bằng nhau | Chỉ thay khi đặc tả bảo đảm quan hệ đó |
| Đặt \(N=n+m\) luôn giữ nguyên độ chính xác | Có thể tạo cận trên lỏng, che khuất trường hợp một tham số nhỏ và tham số kia lớn |
| \(m\le n\) đồng nghĩa \(m=\Theta(n)\) | \(m\) có thể nhỏ hơn \(n\) rất nhiều; chỉ có quan hệ cận trên |
| \(k\) nhỏ trong dữ liệu thử thì có thể xem là hằng số | Cần cận độc lập với kích thước đầu vào trong đặc tả |
| \(O(nm)\) luôn là \(\Theta(nm)\) | Cận trên không tự chứng minh cận dưới |
| Số tham số bằng kích thước mã hóa đầu vào | Tham số có thể là giá trị số; độ dài biểu diễn nhị phân của nó chỉ là \(O(\log n)\) |
| Kích thước đầu vào và đầu ra luôn cùng bậc | Đầu ra có thể nhỏ hơn, lớn hơn hoặc được phát theo luồng |
| Bỏ một tham số không ảnh hưởng kết luận | Tham số bị bỏ có thể chi phối thời gian, bộ nhớ hoặc điều kiện khả thi |

## 16. Bài tập tự kiểm tra

### Bài 1

Một thuật toán nhận hai mảng có độ dài \(n\) và \(m\), rồi duyệt mỗi mảng đúng một lần. Cận thời gian theo hai tham số là gì?

**Đáp án:** \(O(n+m)\). Chỉ khi đặc tả cho biết \(m=n\) mới rút gọn thành \(O(n)\).

### Bài 2

Một thuật toán có ba vòng lặp lồng nhau, lần lượt chạy \(n\), \(m\) và \(k\) lần. Thân trong có chi phí hằng số. Cận thời gian là gì?

**Đáp án:** \(\Theta(nmk)\) nếu cả ba vòng luôn chạy đủ số lần. Nếu số lần chạy phụ thuộc dữ liệu hoặc có điều kiện dừng sớm, cần đếm theo cấu trúc thực tế.

### Bài 3

Một đồ thị đơn vô hướng có \(V\) đỉnh và \(E\) cạnh. Có thể kết luận \(E=O(V)\) không?

**Đáp án:** Không trong mọi đồ thị đơn. Cận tổng quát là \(E\le V(V-1)/2=O(V^2)\). Chỉ với giả thiết đồ thị thưa hoặc \(E=O(V)\) mới rút gọn được.

### Bài 4

Một thuật toán trả lời \(q\) truy vấn, mỗi truy vấn quét tối đa \(n\) phần tử. Tổng thời gian là bao nhiêu nếu không có tiền xử lý?

**Đáp án:** \(O(nq)\). Giữ \(q\) riêng giúp thấy chi phí tăng theo số truy vấn.

### Bài 5

Một thuật toán chạy \(O(nW)\), trong đó \(W\) là số nguyên được mã hóa bằng nhị phân. Vì sao không thể chỉ gọi đây là thời gian đa thức theo kích thước đầu vào?

**Đáp án:** Độ dài mã hóa của \(W\) là \(\Theta(\log W)\), nên giá trị \(W\) có thể lớn theo hàm mũ của độ dài biểu diễn. Thời gian đa thức theo giá trị \(W\) có thể là giả đa thức theo kích thước mã hóa.

## 17. Kết luận

Các ký hiệu \(n\), \(m\), \(k\) giúp mô tả những chiều kích thước khác nhau của đầu vào, đầu ra hoặc cấu trúc dữ liệu. Chúng không có ý nghĩa cố định và không nên được gộp nếu các đại lượng có thể thay đổi độc lập hoặc chi phối những phần khác nhau của thuật toán.

Hãy định nghĩa từng tham số, đơn vị đo, quan hệ ràng buộc và cách mã hóa trước khi lập hàm chi phí. Giữ biểu thức nhiều biến như \(T(n,m,k)\) cho đến khi có căn cứ để thay thế hoặc rút gọn. Cách làm này giúp phân tích chính xác hơn các vòng lặp lồng nhau, đồ thị, ma trận, chuỗi, truy vấn, cấu trúc dữ liệu và thuật toán phụ thuộc tham số; đồng thời tránh nhầm lẫn giữa kích thước theo giá trị và kích thước mã hóa của đầu vào.
