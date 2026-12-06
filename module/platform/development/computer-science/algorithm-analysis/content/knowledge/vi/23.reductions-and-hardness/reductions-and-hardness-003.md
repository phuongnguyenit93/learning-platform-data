# Chi phí biến đổi đầu vào và chuyển kết quả về bài toán gốc

Quy dẫn (reduction) cho phép dùng thuật toán giải một bài toán đã biết để giải một bài toán khác. Một quy dẫn thực tế thường có ít nhất hai bước: biến đổi đầu vào của bài toán gốc thành đầu vào của bài toán đích, rồi chuyển lời giải của bài toán đích trở lại thành lời giải cho bài toán gốc. Cả hai bước đều có chi phí và phải được tính vào độ phức tạp tổng thể.

Nếu chỉ chứng minh rằng hai bài toán có quan hệ về mặt logic mà bỏ qua kích thước đầu vào sau biến đổi hoặc chi phí khôi phục lời giải, ta có thể đánh giá sai hiệu quả của thuật toán được xây dựng. Một phép quy dẫn hữu ích cho phân tích độ phức tạp cần bảo đảm việc biến đổi chạy trong thời gian phù hợp, kích thước thể hiện mới không tăng quá nhanh và kết quả của bài toán đích có thể được diễn giải thành kết quả hợp lệ của bài toán gốc.

Bài học thuộc chương **Quy dẫn và độ khó** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Mô hình hóa phép quy dẫn bằng biến đổi đầu vào và ánh xạ lời giải.
- Tính tổng chi phí của thuật toán được xây dựng từ một bộ giải bài toán đích.
- Phân tích kích thước đầu vào sau biến đổi và mức tăng kích thước.
- Phân biệt quy dẫn quyết định, quy dẫn tìm kiếm và quy dẫn tối ưu.
- Chứng minh tính đúng đắn của bước chuyển lời giải.
- Nhận diện khi nào một quy dẫn bảo toàn thời gian đa thức.
- Tránh kết luận sai khi bỏ qua chi phí sao chép, mã hóa hoặc khôi phục lời giải.

## 1. Quy dẫn biến một bài toán thành bài toán khác

Giả sử có hai bài toán:

- \(A\): bài toán gốc mà ta muốn giải.
- \(B\): bài toán đích mà ta đã có thuật toán giải.

Một cách xây dựng thuật toán cho \(A\) là biến đổi một thể hiện \(x\) của \(A\) thành thể hiện \(f(x)\) của \(B\), gọi bộ giải của \(B\), rồi dùng kết quả thu được để tạo câu trả lời cho \(x\).

\[
x\in A
\xrightarrow{\ f\ }
y=f(x)\in B
\xrightarrow{\ \text{solve }B\ }
z
\xrightarrow{\ g\ }
w
\]

Ở đây:

- \(f\) là phép biến đổi đầu vào.
- \(z\) là câu trả lời hoặc lời giải của thể hiện \(y\).
- \(g\) là phép chuyển kết quả về bài toán gốc.
- \(w\) là câu trả lời hoặc lời giải cần trả cho thể hiện \(x\).

Với bài toán quyết định, kết quả thường chỉ là YES hoặc NO. Với bài toán tìm kiếm hoặc tối ưu, kết quả có thể là một cấu trúc như tập đỉnh, đường đi, phép gán biến hoặc lịch thực hiện. Bước \(g\) có vai trò đặc biệt quan trọng trong các bài toán cần trả về một chứng cứ cụ thể.

## 2. Hai điều kiện cốt lõi của một quy dẫn đúng

Một quy dẫn phải bảo đảm hai nhóm thuộc tính.

### 2.1. Bảo toàn câu trả lời

Với bài toán quyết định, điều kiện thường có dạng:

\[
x\in A\iff f(x)\in B
\]

Nghĩa là thể hiện gốc có câu trả lời YES khi và chỉ khi thể hiện đã biến đổi có câu trả lời YES.

Nếu chỉ có một chiều, chẳng hạn:

\[
x\in A\Rightarrow f(x)\in B
\]

thì có thể xuất hiện câu trả lời YES ở bài toán đích mà không tương ứng với câu trả lời YES ở bài toán gốc. Khi đó bộ giải \(B\) chưa đủ để quyết định \(A\).

Với bài toán tìm kiếm, cần bảo đảm lời giải của \(B\) có thể được chuyển thành lời giải hợp lệ của \(A\). Với bài toán tối ưu, còn phải xác định quan hệ giữa giá trị mục tiêu của hai lời giải.

### 2.2. Biến đổi và chuyển kết quả có chi phí được kiểm soát

Hai hàm \(f\) và \(g\) phải tính được bằng thuật toán có thời gian phù hợp. Trong quy dẫn đa thức, cả hai bước cần chạy trong thời gian đa thức theo kích thước thể hiện gốc.

Không thể chỉ nói rằng một ánh xạ tồn tại về mặt toán học. Nếu để tính \(f(x)\) phải thử tất cả \(2^n\) khả năng, phép biến đổi đó có thể đã tốn thời gian mũ và không còn giúp chứng minh một thuật toán đa thức cho bài toán gốc.

Tương tự, nếu bộ giải \(B\) trả về một cấu trúc rất lớn và việc chuyển cấu trúc đó về lời giải của \(A\) cần thời gian vượt quá giới hạn cho phép, chi phí của bước cuối phải được cộng vào.

## 3. Kích thước đầu vào sau biến đổi

Gọi \(n=|x|\) là độ dài mã hóa của thể hiện gốc và:

\[
m=|f(x)|
\]

là độ dài mã hóa của thể hiện đích. Thời gian chạy của bộ giải \(B\) phụ thuộc vào \(m\), không nhất thiết phụ thuộc trực tiếp vào \(n\).

Giả sử:

\[
T_f(n)=\text{thời gian tạo }f(x)
\]

\[
T_B(m)=\text{thời gian giải thể hiện đích kích thước }m
\]

\[
T_g(n,m)=\text{thời gian chuyển lời giải về bài toán gốc}
\]

Khi bộ giải \(B\) chạy một lần và trả về kết quả có thể chuyển đổi, thời gian tổng thể bị chặn bởi:

\[
\boxed{
T_A(n)\leq
T_f(n)+T_B(m)+T_g(n,m)+O(1)
}
\]

Nếu thể hiện đích có kích thước:

\[
m\leq p(n)
\]

với \(p\) là một đa thức, và cả \(T_f,T_g,T_B\) đều đa thức theo kích thước đầu vào tương ứng, thuật toán xây dựng cho \(A\) vẫn chạy trong thời gian đa thức.

### 3.1. Không được thay \(m\) bằng \(n\) một cách tùy tiện

Giả sử bộ giải \(B\) có thời gian:

\[
T_B(m)=O(m^3)
\]

Nếu phép biến đổi tạo ra \(m=O(n^2)\), thì:

\[
T_B(m)=O((n^2)^3)=O(n^6)
\]

Không thể kết luận bộ giải chỉ tốn \(O(n^3)\) theo kích thước gốc.

Ngược lại, nếu \(m=O(n)\), bộ giải vẫn có cận \(O(n^3)\). Việc theo dõi kích thước sau biến đổi giúp tránh đánh giá thấp bậc thời gian.

## 4. Phân tích mức tăng kích thước

Mức tăng kích thước (size blow-up) mô tả thể hiện đích lớn hơn thể hiện gốc bao nhiêu.

Một số trường hợp:

| Kích thước sau biến đổi | Ý nghĩa |
|---|---|
| \(m=O(n)\) | Tăng tuyến tính |
| \(m=O(n\log n)\) | Tăng gần tuyến tính |
| \(m=O(n^2)\) | Tăng đa thức bậc hai |
| \(m=2^{O(n)}\) | Tăng theo hàm mũ |

Quy dẫn đa thức cho phép mức tăng đa thức. Nếu thể hiện đích dài theo hàm mũ của \(n\), một thuật toán đa thức theo \(m\) có thể trở thành thuật toán mũ theo \(n\).

### 4.1. Kích thước là độ dài mã hóa

Không phải lúc nào số lượng đối tượng cũng bằng độ dài đầu vào. Một đồ thị có \(V\) đỉnh và \(E\) cạnh cần mã hóa nhãn đỉnh, danh sách cạnh hoặc ma trận kề. Một số nguyên \(K\) được viết ở dạng nhị phân chỉ cần \(O(\log K)\) bit, dù giá trị số của nó là \(K\).

Khi một phép biến đổi thay đổi tham số số học, cần phân biệt:

- Giá trị của tham số.
- Số bit cần để biểu diễn tham số.
- Số đối tượng được tạo ra từ tham số đó.

Ví dụ, tạo \(K\) đỉnh từ một tham số \(K\) mã hóa nhị phân có thể cần thời gian tỷ lệ với \(K\), trong khi độ dài đầu vào chỉ là \(O(\log K)\). Nếu \(K\) có thể rất lớn so với độ dài mã hóa, bước tạo thể hiện không nhất thiết chạy trong thời gian đa thức theo đầu vào.

## 5. Chi phí chuyển kết quả về bài toán gốc

Sau khi giải thể hiện \(f(x)\), thuật toán cần trả lời bài toán ban đầu. Bước chuyển này có thể gồm:

- Đọc lời giải của bài toán đích.
- Ánh xạ các đỉnh, cạnh, biến hoặc chỉ số về đối tượng gốc.
- Bổ sung các phần tử hoặc cấu trúc phụ.
- Kiểm tra lời giải thu được có thỏa ràng buộc của bài toán gốc không.
- Mã hóa kết quả theo định dạng đầu ra yêu cầu.

Nếu lời giải đích có \(s\) phần tử, việc duyệt và ánh xạ từng phần tử thường cần ít nhất \(O(s)\) thời gian. Nếu phải xây dựng một cấu trúc mới hoặc sắp xếp kết quả, chi phí có thể cao hơn.

### 5.1. Cận dưới từ kích thước đầu ra

Nếu đầu ra cần chứa \(s\) phần tử hoặc \(L\) bit, chỉ riêng việc ghi đầu ra đã cần:

\[
\Omega(s)
\quad\text{hoặc}\quad
\Omega(L)
\]

theo mô hình thao tác hoặc mô hình bit tương ứng.

Vì vậy, không thể tuyên bố bước chuyển kết quả là \(O(1)\) nếu nó phải xuất một tập gồm hàng nghìn phần tử. Trường hợp kết quả chỉ là YES/NO có thể có chi phí đầu ra hằng số, nhưng vẫn phải tính chi phí đọc và diễn giải chứng cứ nếu thuật toán cần nó.

## 6. Ví dụ: Independent Set quy dẫn về Vertex Cover

Xét bài toán **Independent Set**:

- Đầu vào là đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\).
- Hỏi có tập đỉnh độc lập \(S\subseteq V\) với \(|S|\geq k\) hay không.
- Tập độc lập là tập không chứa đồng thời hai đầu mút của bất kỳ cạnh nào.

Xét bài toán **Vertex Cover**:

- Đầu vào là đồ thị \(G=(V,E)\) và số nguyên \(b\).
- Hỏi có tập đỉnh phủ \(C\subseteq V\) với \(|C|\leq b\) hay không.
- Tập phủ đỉnh phải chứa ít nhất một đầu mút của mỗi cạnh.

Đặt:

\[
b=|V|-k
\]

Phép biến đổi đầu vào:

\[
f(G,k)=(G,|V|-k)
\]

Đồ thị được giữ nguyên, chỉ thay ngưỡng số lượng đỉnh.

### 6.1. Chứng minh tương đương

Với một tập \(S\subseteq V\), đặt:

\[
C=V\setminus S
\]

Ta chứng minh:

\[
S\text{ là tập độc lập}
\iff
C\text{ là tập phủ đỉnh}
\]

**Chiều thuận:** Giả sử \(S\) độc lập. Với mọi cạnh \((u,v)\in E\), không thể có cả \(u,v\in S\). Vì vậy ít nhất một trong hai đầu mút nằm ngoài \(S\), tức nằm trong \(C\). Do đó \(C\) phủ mọi cạnh.

**Chiều ngược:** Giả sử \(C\) là tập phủ đỉnh và đặt \(S=V\setminus C\). Nếu có cạnh với cả hai đầu mút thuộc \(S\), cạnh đó không có đầu mút nào trong \(C\), trái với giả thiết \(C\) phủ mọi cạnh. Vậy \(S\) độc lập.

Hai tập bổ sung nhau nên:

\[
|S|=|V|-|C|
\]

Do đó:

\[
|S|\geq k
\iff
|C|\leq |V|-k=b
\]

Suy ra:

\[
(G,k)\in\text{Independent Set}
\iff
(G,|V|-k)\in\text{Vertex Cover}
\]

### 6.2. Chi phí biến đổi đầu vào

Nếu đồ thị được giữ nguyên bằng tham chiếu, phép biến đổi chỉ cần tính \(b=|V|-k\), có chi phí số học phụ thuộc độ dài biểu diễn của tham số.

Nếu phải sao chép đồ thị thành một cấu trúc độc lập, chi phí là:

\[
T_f=O(|V|+|E|)
\]

trong mô hình thao tác trên danh sách kề hoặc danh sách cạnh.

Kích thước đồ thị không tăng về số đỉnh và số cạnh. Tham số mới \(b\) có độ dài mã hóa cùng bậc với các tham số đầu vào.

### 6.3. Chi phí chuyển lời giải

Giả sử bộ giải Vertex Cover trả về tập \(C\). Ta tạo:

\[
S=V\setminus C
\]

Có thể đánh dấu các đỉnh trong \(C\) bằng mảng Boolean rồi quét các đỉnh của \(V\) để xuất những đỉnh không được đánh dấu. Chi phí:

\[
T_g=O(|V|+|C|)
=O(|V|)
\]

Với bộ giải Vertex Cover có thời gian \(T_{VC}(|V|,|E|)\), thuật toán giải Independent Set có tổng thời gian:

\[
T_{IS}
=O(|V|+|E|)
+T_{VC}(|V|,|E|)
+O(|V|)
\]

Nếu bộ giải Vertex Cover chạy trong thời gian đa thức, thuật toán xây dựng cho Independent Set cũng chạy trong thời gian đa thức.

## 7. Ví dụ có tăng kích thước: 3SAT quy dẫn về CLIQUE

Ví dụ này minh họa rằng thể hiện đích có thể lớn hơn đáng kể và bước chuyển lời giải cần được phân tích.

Cho công thức 3-CNF có \(r\) mệnh đề, mỗi mệnh đề gồm ba literal. Ta tạo đồ thị:

1. Với mỗi literal xuất hiện trong mỗi mệnh đề, tạo một đỉnh. Có tối đa \(3r\) đỉnh.
2. Không nối hai đỉnh thuộc cùng một mệnh đề.
3. Nối hai đỉnh thuộc hai mệnh đề khác nhau nếu hai literal tương ứng không mâu thuẫn, tức không phải một biến và phủ định của chính biến đó.
4. Đặt tham số clique mục tiêu bằng \(r\).

Đầu vào của CLIQUE là đồ thị \(H\) và số nguyên \(r\).

### 7.1. Vì sao phép biến đổi bảo toàn câu trả lời?

Nếu công thức 3SAT thỏa được, trong mỗi mệnh đề có ít nhất một literal đúng. Chọn một literal đúng ở mỗi mệnh đề. Các literal đã chọn không thể chứa một cặp mâu thuẫn, vì một biến không thể đồng thời đúng và sai trong cùng một phép gán. Do đó, mọi cặp đỉnh đã chọn ở các mệnh đề khác nhau đều có cạnh. Ta thu được clique kích thước \(r\).

Ngược lại, nếu đồ thị có clique kích thước \(r\), clique không thể chứa hai đỉnh cùng mệnh đề vì không có cạnh giữa chúng. Vì có \(r\) mệnh đề và \(r\) đỉnh, clique chọn đúng một literal từ mỗi mệnh đề. Các literal được chọn đôi một không mâu thuẫn, nên có thể gán giá trị biến để tất cả literal đã chọn đều đúng. Khi đó mỗi mệnh đề có ít nhất một literal đúng và công thức được thỏa.

Vì vậy:

\[
\varphi\in3SAT
\iff
(H,r)\in CLIQUE
\]

### 7.2. Chi phí và kích thước thể hiện đích

Đồ thị có:

\[
|V(H)|\leq3r
\]

Số cặp đỉnh cần kiểm tra khi tạo cạnh là \(O(r^2)\). Cách cài đặt trực tiếp có thời gian:

\[
T_f=O(r^2)
\]

và số cạnh cũng không vượt \(O(r^2)\). Vì vậy kích thước đồ thị là đa thức theo số mệnh đề. Nếu tính độ dài bit của mã hóa nhãn đỉnh và cạnh, có thêm hệ số logarit cho các chỉ số, nhưng vẫn là đa thức.

### 7.3. Chuyển clique về phép gán thỏa

Giả sử bộ giải CLIQUE trả về một clique \(K\) kích thước \(r\). Ta duyệt các đỉnh trong \(K\), đọc literal tương ứng và gán biến:

- Literal \(x_i\) được chọn thì đặt \(x_i=\text{true}\).
- Literal \(\neg x_i\) được chọn thì đặt \(x_i=\text{false}\).
- Biến không xuất hiện trong các literal được chọn có thể gán tùy ý.

Do clique không chứa cặp literal mâu thuẫn, các phép gán không xung đột. Việc duyệt \(r\) đỉnh và tạo phép gán cho các biến có chi phí tuyến tính theo số literal được chọn cộng số biến:

\[
T_g=O(r+v)
\]

với \(v\) là số biến trong công thức.

Ví dụ cho thấy không chỉ thời gian giải CLIQUE mà cả chi phí xây dựng đồ thị và khôi phục phép gán đều phải được tính.

## 8. Tổng thời gian của thuật toán dùng quy dẫn

Với một quy dẫn chạy bộ giải đích đúng một lần:

\[
T_A(n)
=T_f(n)+T_B(m)+T_g(n,m)
\]

Nếu các bước có thêm chi phí đọc đầu vào, cấp phát bộ nhớ hoặc ghi đầu ra, cần cộng chúng theo mô hình đang xét.

Giả sử:

\[
T_f(n)=O(n^a),\quad
m=O(n^b),\quad
T_B(m)=O(m^c),\quad
T_g(n,m)=O(n^d+m^e)
\]

thì:

\[
T_A(n)=
O(n^a+n^{bc}+n^d+n^{be})
\]

và bậc tổng thể là số mũ lớn nhất trong các thành phần.

### 8.1. Ví dụ tính bậc

Giả sử:

- Biến đổi đầu vào tốn \(O(n^2)\).
- Kích thước đích \(m=O(n^2)\).
- Bộ giải đích tốn \(O(m^3)\).
- Chuyển kết quả về tốn \(O(n^2)\).

Khi đó:

\[
T_A(n)=O(n^2+(n^2)^3+n^2)
=O(n^6)
\]

Chi phí bộ giải đích chi phối tổng thời gian. Bước biến đổi và bước chuyển kết quả vẫn phải được ghi nhận, dù trong ví dụ này chúng có bậc thấp hơn.

## 9. Quy dẫn quyết định, tìm kiếm và tối ưu

### 9.1. Quy dẫn quyết định

Với bài toán quyết định, ta chỉ cần bảo toàn câu trả lời YES/NO:

\[
x\in A\iff f(x)\in B
\]

Sau khi giải \(B\), câu trả lời có thể được trả về trực tiếp hoặc đảo theo một quy tắc đã chứng minh. Nếu không cần chứng cứ cụ thể, bước chuyển kết quả có thể chỉ là \(O(1)\).

### 9.2. Quy dẫn tìm kiếm

Với bài toán tìm kiếm, bài toán đích trả về một chứng cứ hoặc cấu trúc. Ta cần hàm \(g\) biến chứng cứ đó thành lời giải hợp lệ cho đầu vào gốc:

\[
z\in Sol_B(f(x))
\Rightarrow
g(x,z)\in Sol_A(x)
\]

Điều kiện này phải đúng với mọi lời giải hợp lệ mà bộ giải \(B\) có thể trả về, trừ khi quy dẫn quy định rõ bộ giải phải chọn một dạng lời giải đặc biệt.

### 9.3. Quy dẫn tối ưu

Với bài toán tối ưu, chỉ bảo toàn việc tồn tại lời giải là chưa đủ. Cần xem giá trị mục tiêu có được bảo toàn hoặc biến đổi theo công thức nào:

\[
OPT_A(x)=h(OPT_B(f(x)))
\]

Trong ví dụ Independent Set và Vertex Cover:

\[
\alpha(G)+\tau(G)=|V|
\]

với \(\alpha(G)\) là kích thước tập độc lập lớn nhất và \(\tau(G)\) là kích thước tập phủ đỉnh nhỏ nhất.

Do đó:

\[
\alpha(G)=|V|-\tau(G)
\]

Một lời giải tối ưu của bài toán này chuyển thành lời giải tối ưu của bài toán kia bằng phép lấy phần bù.

## 10. Quy dẫn có bảo toàn chất lượng xấp xỉ không?

Một quy dẫn đúng cho lời giải chính xác không tự động bảo toàn chất lượng của lời giải xấp xỉ.

Giả sử bài toán đích là tối thiểu hóa và bộ giải trả về lời giải có giá trị không quá:

\[
\rho\cdot OPT_B
\]

Muốn chuyển lời giải đó về bài toán gốc, cần chứng minh quan hệ giữa giá trị lời giải sau chuyển đổi và tối ưu gốc. Nếu ánh xạ làm thay đổi mục tiêu theo phép cộng, phép trừ hoặc một hàm phi tuyến, tỷ lệ xấp xỉ có thể thay đổi.

Một quy dẫn bảo toàn xấp xỉ phải nêu rõ:

- Lời giải gốc được tạo từ lời giải đích như thế nào.
- Giá trị mục tiêu của hai lời giải liên hệ ra sao.
- Cận tối ưu của hai bài toán liên hệ ra sao.
- Tỷ lệ hoặc sai số được bảo toàn ở mức nào.

Ví dụ Independent Set và Vertex Cover có quan hệ bù theo số đỉnh, nhưng tỷ lệ xấp xỉ cho bài toán cực đại và cực tiểu không tự động giống nhau. Phép trừ khỏi \(|V|\) không bảo toàn tỷ lệ một cách trực tiếp.

## 11. Quy dẫn nhiều lần gọi bộ giải

Không phải mọi quy dẫn đều gọi bộ giải \(B\) đúng một lần. Một thuật toán có thể:

- Tạo nhiều thể hiện đích.
- Gọi bộ giải \(B\) nhiều lần.
- Dùng kết quả trước để quyết định thể hiện tiếp theo.
- Kết hợp các câu trả lời để xây dựng kết quả cuối.

Nếu có \(q(n)\) lần gọi, với thể hiện thứ \(i\) có kích thước \(m_i\), tổng thời gian có dạng:

\[
T_A(n)
=T_{\text{setup}}(n)
+\sum_{i=1}^{q(n)}T_B(m_i)
+T_{\text{combine}}(n)
\]

Để bảo toàn thời gian đa thức, cần:

- \(q(n)\) là đa thức.
- Mọi \(m_i\) đều bị chặn bởi một đa thức theo \(n\).
- Chi phí tạo từng thể hiện và kết hợp câu trả lời là đa thức.

Đây là mô hình thường gặp trong quy dẫn Turing, nơi thuật toán được phép hỏi bộ giải đích nhiều lần, có thể thích nghi. Nó khác quy dẫn many-one, vốn biến đổi một lần thành một thể hiện đích.

## 12. Quy dẫn many-one và quy dẫn Turing

| Thuộc tính | Many-one (Karp) | Turing |
|---|---|---|
| Số thể hiện đích | Một | Có thể nhiều |
| Cách dùng bộ giải đích | Một câu trả lời quyết định | Có thể gọi như oracle nhiều lần |
| Phụ thuộc giữa các lần gọi | Không có | Có thể thích nghi |
| Bảo toàn đa thức | Biến đổi đơn và kích thước đa thức | Số lần gọi, kích thước từng truy vấn và phần xử lý đều đa thức |

Với quy dẫn many-one cho bài toán quyết định, một hàm \(f\) phải tính được trong thời gian đa thức và thỏa:

\[
x\in A\iff f(x)\in B
\]

Với quy dẫn Turing, thuật toán giải \(A\) được phép đặt nhiều truy vấn cho bộ giải \(B\). Khi phân tích thời gian, không được chỉ đếm số truy vấn; phải cộng thời gian giải từng truy vấn và chi phí tạo, xử lý chúng.

## 13. Tính đúng của bước chuyển lời giải

Một lỗi phổ biến là chứng minh rằng nếu bài toán gốc có lời giải thì bài toán đích có lời giải, nhưng không chứng minh rằng một lời giải bất kỳ do bộ giải đích trả về có thể chuyển ngược.

Với bài toán tìm kiếm, cần chứng minh mệnh đề:

\[
\forall z\in Sol_B(f(x)):
\quad g(x,z)\in Sol_A(x)
\]

Nếu chỉ có:

\[
\exists z\in Sol_B(f(x)):
\quad g(x,z)\in Sol_A(x)
\]

thì bộ giải đích có thể trả về một lời giải khác không chuyển được.

Một thiết kế quy dẫn tốt thường tạo ra cấu trúc sao cho mọi lời giải hợp lệ của thể hiện đích đều chứa đủ thông tin để khôi phục lời giải gốc.

## 14. Chi phí bộ nhớ và dữ liệu trung gian

Thời gian không phải đại lượng duy nhất cần tính. Quy dẫn có thể tạo ra thể hiện đích lớn, lời giải trung gian hoặc bảng ánh xạ.

Gọi:

- \(M_f(n)\): bộ nhớ cần khi tạo thể hiện đích.
- \(M_B(m)\): bộ nhớ bộ giải đích sử dụng.
- \(M_g(n,m,s)\): bộ nhớ để chuyển lời giải có kích thước \(s\).

Nếu các vùng nhớ được dùng nối tiếp và có thể giải phóng sau mỗi giai đoạn, bộ nhớ đỉnh có thể bị chặn bởi:

\[
M_A=O(\max(M_f,M_B,M_g))
\]

Nếu cần giữ đầu vào gốc, thể hiện đích và lời giải đích cùng lúc, phải cộng các vùng nhớ còn sống:

\[
M_A=O(n+m+s+M_B(m))
\]

Tùy cách triển khai, một phép biến đổi có thể dùng tham chiếu đến dữ liệu gốc để tránh sao chép. Nhưng nếu bộ giải đích cần một định dạng độc lập hoặc thay đổi dữ liệu, vẫn phải tính chi phí vật chất hóa cấu trúc.

## 15. Chi phí I/O và mã hóa

Trong mô hình I/O, dữ liệu được chuyển giữa bộ nhớ ngoài và bộ nhớ trong theo block. Một quy dẫn tạo ra thể hiện đích lớn có thể cần nhiều lần ghi và đọc, ngay cả khi số phép toán CPU thấp.

Khi đánh giá:

- Tính số byte hoặc số block cần ghi để tạo thể hiện đích.
- Tính chi phí đọc thể hiện đích vào bộ giải.
- Xem bộ giải có thể làm việc trên luồng hoặc truy cập theo tham chiếu không.
- Tính kích thước lời giải trung gian và chi phí xuất kết quả.
- Tránh tạo bản sao toàn bộ nếu có thể dùng biểu diễn lười mà vẫn giữ đúng ngữ nghĩa.

Một quy dẫn đa thức theo số phép toán vẫn có thể không phù hợp với hệ thống giới hạn I/O nếu nó làm tăng dữ liệu lên một hệ số rất lớn. Cần phân biệt bảo đảm lý thuyết đa thức với hiệu quả triển khai.

## 16. Đo thực nghiệm chi phí quy dẫn

Nếu triển khai một thuật toán bằng quy dẫn, nên đo riêng các thành phần:

1. Thời gian phân tích đầu vào.
2. Thời gian tạo thể hiện đích.
3. Kích thước thể hiện đích theo số đối tượng và số byte.
4. Thời gian chạy bộ giải đích.
5. Kích thước lời giải mà bộ giải trả về.
6. Thời gian chuyển lời giải về bài toán gốc.
7. Thời gian kiểm tra kết quả cuối.
8. Bộ nhớ đỉnh và số byte I/O.

Đo tổng thời gian là cần thiết để đánh giá người dùng cuối, nhưng đo từng giai đoạn giúp xác định chi phí nằm ở đâu. Một bộ giải đích rất nhanh có thể không tạo ra thuật toán gốc nhanh nếu bước tạo thể hiện hoặc chuyển lời giải chiếm phần lớn thời gian.

Nên thử nhiều kích thước đầu vào và ghi lại quan hệ giữa \(n\) và \(m\). Nếu \(m\) tăng gần \(n^2\), việc chỉ vẽ thời gian theo \(n\) có thể che khuất nguyên nhân khiến bộ giải đích chậm.

## 17. Quy trình phân tích một quy dẫn

Khi đánh giá một phép quy dẫn, hãy làm theo các bước:

1. Xác định bài toán gốc \(A\) và bài toán đích \(B\).
2. Nêu rõ loại quy dẫn: quyết định, tìm kiếm, tối ưu, many-one hay Turing.
3. Định nghĩa hàm biến đổi đầu vào \(f\).
4. Chứng minh \(f\) bảo toàn câu trả lời hoặc cấu trúc nghiệm cần thiết.
5. Tính thời gian tạo \(f(x)\).
6. Tính kích thước mã hóa \(m=|f(x)|\) theo \(n=|x|\).
7. Xác định số lần gọi bộ giải đích và kích thước từng truy vấn.
8. Định nghĩa hàm chuyển kết quả \(g\).
9. Chứng minh mọi kết quả hợp lệ của \(B\) được chuyển thành kết quả hợp lệ của \(A\).
10. Tính thời gian và bộ nhớ của bước chuyển.
11. Cộng tất cả thành phần để có cận tổng thể.
12. Nếu là bài toán xấp xỉ, chứng minh riêng quan hệ chất lượng nghiệm.

Một quy dẫn chỉ được dùng để kết luận về độ phức tạp sau khi cả tính đúng đắn lẫn chi phí thực hiện đã được thiết lập.

## 18. Những lỗi thường gặp

- **Chỉ chứng minh tương đương YES/NO mà bỏ qua chi phí biến đổi.** Một phép biến đổi có thể tốn thời gian lớn hơn bộ giải đích.
- **Không tính kích thước thể hiện đích.** Thời gian \(O(m^3)\) của bộ giải phải được viết lại theo \(n\).
- **Bỏ qua bước chuyển lời giải.** Bài toán tìm kiếm cần trả về chứng cứ gốc, không chỉ một câu trả lời trừu tượng.
- **Chứng minh tồn tại một lời giải đích có thể chuyển được.** Bộ giải có thể trả về lời giải hợp lệ khác; cần bảo đảm mọi lời giải nó có thể trả đều chuyển được, hoặc quy định cách chọn.
- **Nhầm giá trị tham số với độ dài mã hóa.** Tạo \(K\) đối tượng từ một số \(K\) mã hóa nhị phân có thể tốn thời gian mũ theo số bit của \(K\).
- **Cho rằng quy dẫn đa thức chỉ cần bộ giải đích đa thức.** Biến đổi, kích thước tăng và chuyển kết quả cũng phải đa thức.
- **Đếm số truy vấn mà không cộng kích thước truy vấn.** Mỗi lần gọi oracle có thể có chi phí khác nhau.
- **Cho rằng quy dẫn chính xác bảo toàn tỷ lệ xấp xỉ.** Quan hệ giá trị mục tiêu cần được chứng minh riêng.
- **Không tính bộ nhớ trung gian.** Thể hiện đích và lời giải có thể cùng tồn tại với dữ liệu gốc.
- **Dùng thời gian CPU để đại diện toàn bộ chi phí.** Tạo thể hiện, ghi file và I/O có thể chi phối thời gian thực tế.

## 19. Bài tập tự luyện

**Bài 1.** Một quy dẫn biến đầu vào kích thước \(n\) thành thể hiện đích có kích thước \(m=O(n^2)\). Bộ giải đích chạy trong \(O(m^3)\), còn hai phép biến đổi đầu và cuối chạy trong \(O(n^2)\). Hãy cho cận tổng thời gian theo \(n\).

**Gợi ý đáp án:**

\[
T_A(n)=O(n^2+(n^2)^3+n^2)=O(n^6)
\]

**Bài 2.** Trong quy dẫn Independent Set sang Vertex Cover, nếu bộ giải đích trả về tập phủ \(C\), ta tạo tập độc lập như thế nào? Chi phí chuyển kết quả là bao nhiêu?

**Gợi ý đáp án:** Lấy \(S=V\setminus C\). Dùng mảng đánh dấu các đỉnh thuộc \(C\), rồi quét \(V\) để lấy phần bù. Chi phí \(O(|V|+|C|)=O(|V|)\).

**Bài 3.** Vì sao quy dẫn tìm kiếm phải chứng minh mọi lời giải hợp lệ của bài toán đích có thể chuyển về lời giải gốc?

**Gợi ý đáp án:** Bộ giải đích có thể trả về bất kỳ lời giải hợp lệ nào. Nếu chỉ chứng minh tồn tại một lời giải chuyển được, kết quả thực tế mà bộ giải trả về có thể không chuyển được. Cần bảo đảm ánh xạ nghiệm áp dụng cho mọi lời giải hợp lệ theo quy tắc của quy dẫn.

**Bài 4.** Một tham số \(K\) được mã hóa nhị phân. Phép biến đổi tạo \(K\) đỉnh mới. Vì sao bước này chưa chắc chạy trong thời gian đa thức theo độ dài đầu vào?

**Gợi ý đáp án:** Độ dài biểu diễn của \(K\) chỉ là \(O(\log K)\), trong khi tạo \(K\) đỉnh cần ít nhất \(\Omega(K)\) thao tác. \(K\) có thể tăng theo hàm mũ của số bit đầu vào, nên bước tạo thể hiện có thể không đa thức theo kích thước mã hóa.

## Kết luận

Một quy dẫn tạo thuật toán cho bài toán gốc bằng cách biến đổi đầu vào sang bài toán đích, giải thể hiện mới rồi chuyển lời giải trở lại. Phân tích đúng phải cộng chi phí của cả ba giai đoạn và tính thời gian bộ giải đích theo kích thước sau biến đổi \(m\), không chỉ kích thước gốc \(n\). Với quy dẫn đa thức, phép biến đổi, mức tăng kích thước, số lần gọi bộ giải và bước khôi phục lời giải đều phải được kiểm soát bởi đa thức. Đối với bài toán tìm kiếm và tối ưu, cần chứng minh ánh xạ lời giải và quan hệ giá trị mục tiêu, chứ không chỉ bảo toàn câu trả lời YES/NO. Chỉ khi tính đúng đắn và toàn bộ chi phí đều được chứng minh, quy dẫn mới hỗ trợ một kết luận đáng tin cậy về độ phức tạp.
