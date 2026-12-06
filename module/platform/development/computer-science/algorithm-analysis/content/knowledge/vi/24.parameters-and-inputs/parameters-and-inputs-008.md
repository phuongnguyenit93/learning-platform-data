# Tham số và dữ liệu

## XP với số mũ của n có thể phụ thuộc tham số

Trong phân tích thuật toán có tham số, ta không chỉ đo thời gian theo kích thước đầu vào \(N\), mà còn theo một tham số \(k\) mô tả cấu trúc hoặc độ khó của thể hiện. Một thuật toán thuộc lớp **XP** có thời gian dạng:

\[
\boxed{T(N,k)=N^{g(k)}}
\]

trong đó \(N\) là kích thước toàn bộ đầu vào và \(g\) là một hàm tính được chỉ phụ thuộc vào tham số. Với mỗi giá trị k cố định, số mũ \(g(k)\) là hằng số, nên thuật toán chạy trong thời gian đa thức theo N trên lát cắt có tham số đó. Tuy nhiên, số mũ có thể tăng khi k tăng.

Điểm cần nhận ra là: “đa thức với mỗi k cố định” chưa có nghĩa là “một đa thức duy nhất áp dụng đồng đều cho mọi k”. Nếu k là một phần của đầu vào và có thể tăng cùng N, biểu thức \(N^{g(k)}\) có thể tăng rất nhanh. Đây là lý do XP được phân biệt với lớp FPT, trong đó thời gian có dạng \(f(k)N^c\), với số mũ c không phụ thuộc k.

Bài học thuộc chương **Tham số và dữ liệu** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Cách nhìn XP giúp đánh giá thuật toán khi một đặc trưng của đầu vào được giữ nhỏ hoặc được cố định, nhưng số mũ của kích thước dữ liệu còn phụ thuộc đặc trưng đó.

Sau bài học, người học có thể:

- Mô tả một bài toán có tham số \((\Pi,k)\) và phân biệt kích thước đầu vào N với tham số k.
- Định nghĩa lớp XP bằng thời gian \(N^{g(k)}\).
- Giải thích vì sao mỗi lát cắt k cố định có thời gian đa thức.
- Phân biệt XP với FPT bằng vị trí phụ thuộc của k trong biểu thức thời gian.
- Phân tích thuật toán vét cạn \(N^k\) và nhận diện nó thuộc XP.
- Xây dựng ví dụ k-Clique bằng cách liệt kê các tập đỉnh.
- Giải thích vì sao một thuật toán XP có thể trở nên rất chậm khi k tăng.
- Đọc đúng các trường hợp k hằng số, k tăng theo log N và k tăng theo N.
- Nhận biết ảnh hưởng của cách mã hóa đầu vào và cách chọn tham số.
- Tránh nhầm XP với thuật toán đa thức đồng đều hoặc thuật toán thực tế hiệu quả.

## 1. Vì sao cần phân tích theo tham số?

Phân tích độ phức tạp thông thường biểu diễn thời gian theo kích thước đầu vào N. Tuy nhiên, hai đầu vào có cùng N có thể khác nhau đáng kể về một đặc trưng quan trọng.

Ví dụ, một đồ thị có n đỉnh có thể được hỏi có chứa clique kích thước k hay không. Khi n cố định, trường hợp k=3 và trường hợp k=40 có thể rất khác nhau. Tương tự:

- Một bài toán lập lịch có số máy móc k.
- Một bài toán đồ thị có đỉnh phủ nhỏ nhất k.
- Một bài toán chuỗi có số ký hiệu phân biệt k.
- Một bài toán tối ưu có ngân sách hoặc số lựa chọn được phép k.
- Một bài toán mạng có cây phân rã với độ rộng k.

Tham số k thể hiện khía cạnh mà ta muốn theo dõi riêng. Phân tích có tham số đặt câu hỏi: thuật toán thay đổi ra sao khi N lớn nhưng k nhỏ?

### 1.1. Kích thước đầu vào và tham số là hai đại lượng khác nhau

Ký hiệu:

- N: độ dài mã hóa của toàn bộ đầu vào.
- k: giá trị tham số của thể hiện.
- \(\Pi\): bài toán nền.
- \((\Pi,k)\): bài toán \(\Pi\) được xét cùng một tham số k.

Với đồ thị có n đỉnh và m cạnh, kích thước đầu vào có thể là \(N=\Theta(n+m)\) trong biểu diễn danh sách cạnh hoặc kề phù hợp. Nếu tham số là kích thước clique cần tìm, thì k là số nguyên được cho kèm đầu vào.

Không nên mặc định N chính là số đỉnh n. Khi phân tích chính xác, hãy dùng độ dài mã hóa thực tế, nhất là khi đầu vào chứa số nguyên lớn, trọng số hoặc danh sách ràng buộc.

### 1.2. Tham số không nhất thiết là một hằng số

Tham số k có thể:

- Được giữ cố định trong một họ bài toán.
- Nhỏ hơn nhiều so với N nhưng vẫn tăng theo N.
- Bằng một phần của N.
- Được xác định từ cấu trúc đầu vào, như độ rộng cây hoặc số đỉnh cần xóa.

Khi k được cố định, ta có thể phân tích lát cắt tương ứng. Khi k thay đổi theo N, phải thay quan hệ đó vào công thức thời gian để đánh giá tốc độ tăng trưởng.

### 1.3. Cùng một bài toán, nhiều cách chọn tham số

Một bài toán có thể có nhiều tham số hợp lý. Chẳng hạn, với bài toán trên đồ thị, ta có thể chọn:

- Số đỉnh cần chọn.
- Số đỉnh cần xóa để đạt một tính chất.
- Độ rộng cây (treewidth).
- Số thành phần liên thông.
- Bậc cực đại.

Thuật toán có thể thuộc XP theo tham số này nhưng có hành vi khác khi dùng tham số khác. Vì vậy, phát biểu “bài toán thuộc XP” phải được hiểu cùng với cách tham số hóa đã chọn.

## 2. Định nghĩa lớp XP

Một bài toán tham số hóa \((\Pi,k)\) thuộc XP nếu tồn tại một thuật toán và một hàm tính được g sao cho thời gian chạy được chặn bởi:

\[
\boxed{T(N,k)=O(N^{g(k)})}
\]

Có thể có thêm một hệ số chỉ phụ thuộc k, ví dụ \(f(k)N^{g(k)}\). Với cách định nghĩa chuẩn và N đủ lớn, hệ số này có thể được hấp thụ vào số mũ bằng cách điều chỉnh g. Điều quan trọng là số mũ của N được phép phụ thuộc k.

Một cách phát biểu tương đương là: với mỗi giá trị k cố định, các thể hiện có tham số đúng bằng k có thể được giải trong thời gian đa thức theo N, và có một thuật toán chung thực hiện điều đó cho mọi k.

### 2.1. Vì sao gọi là “đa thức theo từng lát cắt”?

Với mỗi k cố định, \(g(k)\) trở thành một hằng số. Khi đó:

\[
T(N,k)=O(N^{c_k})
\]

với \(c_k=g(k)\).

Ta gọi tập các thể hiện có tham số k cố định là lát cắt k. Trên từng lát cắt, thuật toán chạy đa thức. Tuy nhiên, bậc đa thức \(c_k\) có thể khác nhau giữa các lát cắt.

Ví dụ:

\[
T(N,k)=N^{k+2}
\]

- Với k=1: thời gian \(O(N^3)\).
- Với k=2: thời gian \(O(N^4)\).
- Với k=5: thời gian \(O(N^7)\).
- Với k=10: thời gian \(O(N^{12})\).

Mỗi trường hợp k cố định là một đa thức, nhưng không có một số mũ cố định áp dụng cho mọi k.

### 2.2. Hàm số mũ phải tính được

Trong định nghĩa XP, hàm g phải là hàm tính được. Điều này yêu cầu số mũ được xác định bằng một quy tắc tính toán hữu hạn từ tham số; không yêu cầu g phải tính được trong thời gian đa thức theo k.

Định nghĩa không yêu cầu g phải là hàm đa thức, tuyến tính hay đơn điệu. Nó có thể tăng nhanh, chẳng hạn:

\[
g(k)=k,\qquad g(k)=k^2,\qquad g(k)=2^k
\]

Khi g tăng nhanh, thuật toán có thể rất tốn kém ngay cả với các giá trị k tương đối nhỏ.

### 2.3. Một thuật toán chung cho mọi k

XP không có nghĩa là ta viết riêng một chương trình cho từng hằng số k rồi dừng ở đó. Cần một thuật toán thống nhất nhận đầu vào và tham số, có thời gian được chặn theo \(N^{g(k)}\).

Việc cố định k trong phân tích chỉ giúp xác định bậc đa thức trên lát cắt tương ứng. Thuật toán vẫn phải xử lý mọi giá trị k hợp lệ.

## 3. So sánh XP và FPT

Lớp FPT (Fixed-Parameter Tractable) yêu cầu thời gian:

\[
\boxed{T(N,k)=f(k)\cdot N^c}
\]

trong đó f là một hàm chỉ phụ thuộc k, còn c là hằng số không phụ thuộc k.

Khác biệt nằm ở vị trí của tham số:

- XP cho phép k xuất hiện trong số mũ của N.
- FPT cho phép k xuất hiện trong hệ số f(k), nhưng số mũ của N phải cố định.

| Đặc điểm | XP | FPT |
|---|---|---|
| Dạng thời gian điển hình | \(N^{g(k)}\) | \(f(k)N^c\) |
| Số mũ của N | Có thể phụ thuộc k | Không phụ thuộc k |
| Với k cố định | Đa thức theo N | Đa thức theo N |
| Khi k tăng | Số mũ có thể tăng | Hệ số tham số tăng |
| Quan hệ lớp | Chứa FPT | Nằm trong XP |

Ta có bao hàm:

\[
\boxed{FPT\subseteq XP}
\]

Thật vậy, nếu thời gian là \(f(k)N^c\), ta có thể chọn một hàm g(k) đủ lớn để với N đủ lớn, biểu thức này bị chặn bởi \(N^{g(k)}\).

Trong lý thuyết độ phức tạp tham số, người ta tin rằng FPT nhỏ hơn XP một cách thực sự, nhưng việc chứng minh hai lớp khác nhau là một vấn đề mở trong khuôn khổ các giả thuyết chuẩn. Không nên trình bày sự khác nhau của hai định nghĩa như một chứng minh rằng hai lớp chắc chắn khác nhau.

### 3.1. Ví dụ so sánh

Xét hai thuật toán:

\[
T_1(N,k)=N^k
\]

và:

\[
T_2(N,k)=2^kN^3
\]

Thuật toán thứ nhất thuộc XP vì số mũ là k. Thuật toán thứ hai thuộc FPT vì hệ số \(2^k\) chỉ phụ thuộc k và số mũ 3 là cố định.

Khi k=2, cả hai có dạng đa thức bậc thấp. Khi k lớn, \(N^k\) có thể tăng nhanh hơn rất nhiều so với \(2^kN^3\).

Không thể chỉ nhìn vào một giá trị N và k nhỏ rồi kết luận lớp độ phức tạp. Phải xét dạng tiệm cận và vị trí tham số trong biểu thức.

### 3.2. Vì sao không thể hấp thụ \(N^k\) thành \(f(k)N^c\)?

Giả sử muốn viết:

\[
N^k=f(k)N^c
\]

với c cố định và f chỉ phụ thuộc k. Khi chia hai vế cho \(N^c\):

\[
N^{k-c}=f(k)
\]

Nếu k>c, vế trái còn phụ thuộc N. Không thể chọn một hệ số chỉ phụ thuộc k để đồng nhất biểu thức cho mọi N.

Vì vậy, số mũ phụ thuộc tham số là khác biệt thực chất, không phải một cách viết khác của hệ số tham số.

## 4. Ví dụ cơ bản: vét cạn các tập con kích thước k

Cho một tập có n phần tử. Bài toán yêu cầu kiểm tra có tồn tại tập con kích thước k thỏa một điều kiện nào đó hay không.

Một thuật toán đơn giản có thể liệt kê tất cả các tập con kích thước k:

1. Sinh một tập con S có k phần tử.
2. Kiểm tra điều kiện trên S.
3. Nếu thỏa, trả lời Có.
4. Nếu đã duyệt hết mà không tìm thấy, trả lời Không.

Số tập con cần xét là:

\[
\binom nk\le n^k
\]

Nếu kiểm tra mỗi tập con trong thời gian đa thức theo N và k, tổng thời gian có dạng:

\[
O(n^k\cdot \operatorname{poly}(N,k))
\]

Vì k nằm trong số mũ của n, đây là thuật toán XP theo tham số k.

### 4.1. Tại sao đây là XP?

Với k cố định, số tập con \(\binom nk\) là đa thức theo n có bậc k. Ví dụ:

- k=1: có n tập.
- k=2: có \(O(n^2)\) tập.
- k=3: có \(O(n^3)\) tập.
- k=4: có \(O(n^4)\) tập.

Mỗi lát cắt k cố định đều có thời gian đa thức. Nhưng khi k tăng, bậc đa thức tăng theo.

### 4.2. Không phải mọi phép liệt kê đều là XP

Nếu thuật toán liệt kê tất cả \(2^n\) tập con của một tập n phần tử, thời gian là \(O(2^n)\). Nếu tham số k không làm giảm số tập phải duyệt, ta không thể kết luận thuật toán thuộc XP theo k chỉ từ việc bài toán có một tham số.

Muốn chứng minh XP, phải đưa được cận dạng \(N^{g(k)}\), với g chỉ phụ thuộc k.

## 5. Ví dụ chuẩn: bài toán k-Clique

**Bài toán k-Clique:** Cho đồ thị vô hướng \(G=(V,E)\) và số nguyên k. Hỏi G có một clique gồm ít nhất k đỉnh không?

Một clique là tập đỉnh mà mọi cặp đỉnh khác nhau trong tập đều được nối bởi một cạnh.

Tham số ở đây là k, kích thước clique cần tìm.

### 5.1. Thuật toán vét cạn

Giả sử đồ thị có n đỉnh. Ta duyệt tất cả các tập S gồm đúng k đỉnh:

    k-Clique-XP(G, k):
        for each subset S of V with |S| = k:
            if every pair of distinct vertices in S is an edge:
                return YES
        return NO

Một tập S là clique khi mọi cặp đỉnh trong S đều có cạnh. Có \(\binom nk\) tập như vậy, và kiểm tra một tập cần \(O(k^2)\) phép tra cứu cạnh nếu dùng cấu trúc phù hợp.

Tổng thời gian:

\[
T(n,k)=O\left(\binom nk k^2\right)
\]

Dùng cận \(\binom nk\le n^k\):

\[
\boxed{T(n,k)=O(n^k k^2)}
\]

Nếu N là kích thước mã hóa đồ thị, biểu thức này được chặn bởi \(N^{g(k)}\) với một hàm g thích hợp. Do đó k-Clique thuộc XP theo tham số k.

### 5.2. Ví dụ số lượng ứng viên

Với n=100:

| k | Số tập cần xét tối đa theo \(\binom{100}{k}\) |
|---:|---:|
| 1 | 100 |
| 2 | 4.950 |
| 3 | 161.700 |
| 4 | 3.921.225 |
| 5 | 75.287.520 |

Số ứng viên tăng nhanh khi k tăng. Bảng này minh họa vì sao một thuật toán có bậc đa thức cố định theo từng k vẫn có thể không thực tế khi k không nhỏ.

### 5.3. Trường hợp k lớn hơn n

Nếu k>n, đồ thị không thể có clique kích thước k, nên thuật toán có thể trả lời Không ngay. Trường hợp k=0 hoặc k=1 có thể xử lý riêng theo quy ước của bài toán.

Các trường hợp biên này không làm thay đổi phân tích XP, nhưng cần được xử lý để thuật toán đúng trên mọi đầu vào.

### 5.4. Điều thuật toán này chứng minh và không chứng minh

Thuật toán vét cạn chứng minh k-Clique thuộc XP. Nó không chứng minh rằng k-Clique không thuộc FPT. Để chứng minh một bài toán không thuộc FPT, cần một lập luận độ khó tham số phù hợp; việc một thuật toán đã biết có số mũ phụ thuộc k chưa đủ.

## 6. Một bài toán có thể có cả thuật toán XP và FPT

Ví dụ k-Vertex-Cover: cho đồ thị G và số nguyên k, hỏi có thể chọn không quá k đỉnh sao cho mọi cạnh được phủ hay không. Một vertex cover là tập đỉnh chứa ít nhất một đầu mút của mỗi cạnh.

### 6.1. Thuật toán liệt kê là XP

Ta có thể liệt kê mọi tập S gồm không quá k đỉnh, rồi kiểm tra mỗi cạnh có ít nhất một đầu mút trong S hay không.

Số tập cần xét không vượt quá:

\[
\sum_{i=0}^{k}\binom ni
\le (k+1)n^k
\]

Một lần kiểm tra mất thời gian đa thức theo kích thước đồ thị. Vì vậy thuật toán có thời gian \(N^{O(k)}\), thuộc XP.

### 6.2. Thuật toán phân nhánh là FPT

Có một thuật toán đơn giản tốt hơn về mặt phụ thuộc tham số:

1. Nếu đồ thị không còn cạnh, trả lời Có.
2. Nếu k<0 mà vẫn còn cạnh, trả lời Không.
3. Chọn một cạnh uv chưa được phủ.
4. Mọi vertex cover phải chứa u hoặc v.
5. Tạo hai nhánh: chọn u và giảm k đi 1; hoặc chọn v và giảm k đi 1.

Mỗi nhánh giảm ngân sách k, nên độ sâu cây tìm kiếm không quá k. Cây có nhiều nhất \(2^k\) lá. Mỗi nút thực hiện công việc đa thức, chẳng hạn tìm một cạnh và cập nhật đồ thị.

Do đó thời gian có dạng:

\[
O(2^k\cdot \operatorname{poly}(N))
\]

Đây là FPT.

### 6.3. Bài học

Một thuật toán vét cạn có thể chỉ chứng minh XP, trong khi một thuật toán có cấu trúc tốt hơn đưa bài toán vào FPT. Phân tích tham số không dừng ở việc đếm số trường hợp; nó còn tìm cách giới hạn phần phụ thuộc k vào hệ số.

## 7. Đọc tốc độ tăng khi k thay đổi theo N

Cụm “k cố định” cần được hiểu cẩn thận. Trong một lát cắt, ta giữ k không đổi rồi cho N tăng. Trong ứng dụng, k có thể thay đổi cùng N. Khi đó thời gian phải được đánh giá theo quan hệ k(N).

Xét:

\[
T(N,k)=N^k
\]

### 7.1. k là hằng số

Nếu k=4 cho mọi đầu vào trong họ đang xét:

\[
T(N,4)=N^4
\]

Đây là thời gian đa thức bậc 4.

### 7.2. k tăng theo logarit

Nếu \(k=\log N\), thì:

\[
N^k=N^{\log N}
=2^{(\log_2N)^2}
\]

Đây là thời gian quasi-polynomial, lớn hơn mọi đa thức cố định nhưng nhỏ hơn \(2^{N^\epsilon}\) với mọi hằng số \(\epsilon>0\) khi N đủ lớn.

### 7.3. k tăng theo căn bậc hai

Nếu \(k=\sqrt N\), thì:

\[
N^k=2^{\sqrt N\log_2N}
\]

Đây là thời gian siêu đa thức và vẫn nhỏ hơn \(2^{N}\) khi N đủ lớn, nhưng có thể rất lớn trong thực tế.

### 7.4. k tăng tuyến tính theo N

Nếu \(k=\Theta(N)\), thì:

\[
N^k=2^{\Theta(N\log N)}
\]

Đây là thời gian lớn hơn dạng mũ \(2^{cN}\) với c hằng số.

### 7.5. Ý nghĩa của các trường hợp

| Quan hệ của k | Thời gian \(N^k\) | Diễn giải |
|---|---|---|
| k=O(1) | Đa thức bậc cố định | Có thể xử lý như thuật toán đa thức trên họ này |
| k=O(log N) | \(2^{O((\log N)^2)}\) | Quasi-polynomial |
| k=\(\sqrt N\) | \(2^{\Theta(\sqrt N\log N)}\) | Siêu đa thức |
| k=\(\Theta(N)\) | \(2^{\Theta(N\log N)}\) | Rất lớn, dạng mũ theo \(N\log N\) |

Đây là phân tích của dạng \(N^k\). Với XP tổng quát \(N^{g(k)}\), phải thay hàm g cụ thể trước khi kết luận tốc độ tăng.

## 8. XP và tính đa thức trên từng lát cắt

Có thể hình dung XP như một họ các bài toán con được tạo bằng cách cố định tham số.

Đặt:

\[
\Pi_k=\{x\mid \kappa(x)=k\}
\]

Trong đó \(\kappa(x)\) là giá trị tham số của đầu vào x.

Nếu \((\Pi,\kappa)\in XP\), thì với mỗi k cố định, có một đa thức \(p_k(N)\) sao cho thuật toán giải các đầu vào trong \(\Pi_k\) trong thời gian không vượt quá \(p_k(N)\).

Bậc của \(p_k\) có thể phụ thuộc k.

### 8.1. Ví dụ các lát cắt

Với thuật toán k-Clique vét cạn, khi cố định k:

- Lát cắt k=2: kiểm tra mọi cặp đỉnh.
- Lát cắt k=3: kiểm tra mọi bộ ba đỉnh.
- Lát cắt k=4: kiểm tra mọi bộ bốn đỉnh.

Mỗi lát cắt là một bài toán có thời gian đa thức theo số đỉnh. Nhưng bậc đa thức không được chặn bởi một hằng số chung khi k tăng.

### 8.2. Tính đồng nhất của thuật toán

Cần phân biệt hai phát biểu:

- Với mỗi k, tồn tại một thuật toán đa thức riêng giải lát cắt k.
- Tồn tại một thuật toán chung, nhận k làm đầu vào, có cận thời gian \(N^{g(k)}\).

Định nghĩa XP dùng phát biểu thứ hai. Việc chỉ chứng minh từng lát cắt có một thuật toán nào đó mà không mô tả một cách thống nhất để thực hiện không đủ để xây dựng một thuật toán XP.

### 8.3. Hàm g có thể tăng rất nhanh

Nếu \(g(k)=2^k\), thời gian là:

\[
N^{2^k}
\]

Với mỗi k cố định, đây vẫn là đa thức theo N. Nhưng khi k tăng, số mũ có thể vượt xa mức có thể thực hiện.

Do đó, việc biết một bài toán thuộc XP chỉ là một kết quả về dạng phụ thuộc tham số; nó không đảm bảo thuật toán hữu ích với tham số lớn.

## 9. Tham số nào làm cho thuật toán thuộc XP?

Một bài toán không có một tham số duy nhất. Chọn tham số là một phần của mô hình hóa bài toán.

### 9.1. Tham số kích thước lời giải

Ví dụ, k là số đỉnh cần chọn trong clique, vertex cover hoặc tập độc lập. Vét cạn các tập kích thước k thường tạo ra cận \(N^{O(k)}\), vì vậy cho một thuật toán XP tự nhiên.

### 9.2. Tham số cấu trúc

Các tham số như treewidth, pathwidth, số chu trình độc lập hoặc số đỉnh cần xóa có thể mô tả mức độ phức tạp cấu trúc của đồ thị.

Một thuật toán quy hoạch động trên cây phân rã có thể có số trạng thái dạng \(N^{O(k)}\). Khi đó thuật toán thuộc XP theo tham số cấu trúc k.

### 9.3. Tham số số lượng đối tượng đặc biệt

Một bài toán có thể dùng k là số máy, số loại tài nguyên, số màu, số ràng buộc đặc biệt hoặc số biến được phép thay đổi.

Nếu thuật toán liệt kê cách gán cho k đối tượng và xử lý phần còn lại đa thức, ta có thể nhận được cận XP.

### 9.4. Cùng một thuật toán, tham số khác nhau

Giả sử thời gian một thuật toán là \(N^{k+2}\). Nếu ta chọn k là số đối tượng đặc biệt, thuật toán có thể thuộc XP. Nhưng nếu k được định nghĩa là một đại lượng khác không kiểm soát được số mũ, biểu thức này không chứng minh XP theo tham số mới.

Tham số phải xuất hiện đúng trong cận thời gian.

## 10. Từ thuật toán XP đến một mô tả cận rõ ràng

Khi chứng minh XP, không nên chỉ viết “với k cố định, thuật toán chạy đa thức”. Hãy nêu cụ thể:

1. Kích thước đầu vào N.
2. Tham số k.
3. Số trạng thái, ứng viên hoặc nhánh cần xét.
4. Chi phí xử lý mỗi trạng thái.
5. Tổng thời gian.
6. Hàm số mũ g(k).
7. Lý do g là hàm tính được.

Ví dụ, nếu có \(N^{2k}\) trạng thái và mỗi trạng thái được xử lý trong thời gian \(O(N^3)\), tổng thời gian là:

\[
O(N^{2k+3})
\]

Ta có thể chọn:

\[
g(k)=2k+3
\]

và kết luận thuật toán thuộc XP.

### 10.1. Cộng và nhân các chi phí

Nếu thuật toán thực hiện hai pha với thời gian \(N^{g_1(k)}\) và \(N^{g_2(k)}\), tổng thời gian:

\[
N^{g_1(k)}+N^{g_2(k)}
=O(N^{\max(g_1(k),g_2(k))})
\]

Nếu hai vòng lặp lồng nhau tạo số trường hợp \(N^{g_1(k)}\) và mỗi trường hợp có \(N^{g_2(k)}\) thao tác, tổng thời gian:

\[
N^{g_1(k)+g_2(k)}
\]

Vẫn là XP nếu các số mũ chỉ phụ thuộc k.

### 10.2. Hệ số phụ thuộc tham số

Giả sử thời gian:

\[
T(N,k)=k!\cdot N^{k+2}
\]

Hệ số \(k!\) chỉ phụ thuộc k. Biểu thức này vẫn có dạng XP. Trong thực tế, hệ số k! có thể làm thuật toán khó chạy ngay cả với N nhỏ.

Khi báo cáo độ phức tạp, nên giữ hệ số này để người đọc thấy chi phí tham số thực tế, dù định nghĩa lớp có thể hấp thụ nó vào hàm số mũ.

### 10.3. Chi phí bộ nhớ

XP là phân loại thời gian, nhưng cũng cần phân tích bộ nhớ riêng. Nếu thuật toán lưu \(N^{g(k)}\) trạng thái, bộ nhớ có thể có dạng XP. Nếu chỉ duyệt tuần tự và lưu một trạng thái kích thước đa thức, bộ nhớ có thể thấp hơn nhiều.

Không được suy ra bộ nhớ XP chỉ từ thời gian XP hoặc ngược lại.

## 11. XP trong quy hoạch động

Một số thuật toán quy hoạch động có số chiều của bảng phụ thuộc tham số.

Giả sử trạng thái có k tọa độ, mỗi tọa độ có tối đa N giá trị. Khi đó số trạng thái có thể là:

\[
N^k
\]

Nếu mỗi trạng thái được tính trong thời gian đa thức, tổng thời gian có dạng:

\[
N^{k+c}
\]

với c cố định. Đây là XP theo k.

### 11.1. Ví dụ bảng k chiều

Giả sử một bài toán có trạng thái:

\[
DP[i_1,i_2,\ldots,i_k]
\]

với mỗi \(i_j\in\{0,\ldots,N\}\). Bảng có tối đa \((N+1)^k\) ô.

Nếu mỗi ô được cập nhật trong O(k) thời gian:

\[
T(N,k)=O(k(N+1)^k)
\]

Đây là XP. Khi k cố định, bảng có kích thước đa thức; khi k tăng, số ô tăng rất nhanh.

### 11.2. Tối ưu bộ nhớ không nhất thiết đổi lớp thời gian

Ta có thể chỉ lưu một số lớp của bảng để giảm bộ nhớ. Nếu số trạng thái cần tính vẫn là \(N^k\), thời gian vẫn có thể là XP.

Tương tự, nén trạng thái hoặc dùng cấu trúc dữ liệu tốt hơn có thể giảm hệ số nhưng không loại bỏ k khỏi số mũ.

### 11.3. Khi nào cần tìm thuật toán khác?

Nếu tham số thường có giá trị lớn, bảng \(N^k\) có thể không thực tế. Ta nên tìm:

- Cấu trúc trạng thái nhỏ hơn.
- Phân nhánh có độ sâu phụ thuộc k.
- Kernelization để giảm kích thước dữ liệu.
- Quy hoạch động có số trạng thái \(f(k)\operatorname{poly}(N)\).
- Một tham số khác phản ánh cấu trúc tốt hơn.

Các kỹ thuật này có thể chuyển thuật toán từ XP sang FPT nếu số mũ của N trở thành hằng số độc lập với k.

## 12. XP và lựa chọn thuật toán trong thực tế

Thuộc XP không đồng nghĩa thuật toán có thể chạy được cho mọi giá trị tham số. Một thuật toán XP có thể rất hữu ích nếu k luôn nhỏ trong dữ liệu thực tế, nhưng không đủ khi k thường tăng.

### 12.1. Khi k nhỏ

Nếu k thường nằm trong một tập nhỏ như 1, 2, 3 hoặc 4, một thuật toán \(N^k\) có thể có hiệu năng chấp nhận được. Cần đo thực nghiệm trên kích thước đầu vào đại diện để xác nhận.

### 12.2. Khi k tăng

Nếu k tăng theo kích thước đầu vào, thời gian có thể chuyển từ đa thức sang siêu đa thức hoặc mũ. Không nên dùng cụm “đa thức” mà bỏ điều kiện k cố định.

### 12.3. Chi phí tham số trong hệ thống

Một hệ thống thực tế cần xem xét:

- Phân bố giá trị k trên dữ liệu thật.
- Giá trị lớn nhất của k.
- Bộ nhớ cho trạng thái hoặc ứng viên.
- Chi phí sinh tổ hợp.
- Chi phí truy cập dữ liệu và I/O.
- Thời gian tiền xử lý.
- Khả năng dừng sớm khi tìm thấy nghiệm.

Đo thực nghiệm giúp xác định miền k mà thuật toán XP còn phù hợp. Nó không thay thế chứng minh tiệm cận nhưng bổ sung thông tin về hằng số và dữ liệu thực tế.

### 12.4. Đa luồng không loại bỏ số mũ

Có thể song song hóa việc kiểm tra các tập con. Điều đó có thể giảm thời gian thực tế nếu có đủ bộ xử lý, nhưng tổng số ứng viên vẫn là \(\binom nk\).

Cần phân biệt tổng công việc (work), độ sâu (span) và số bộ xử lý. Một thuật toán XP tuần tự không tự động trở thành FPT chỉ vì nhiều ứng viên được kiểm tra đồng thời.

## 13. Cách chứng minh một bài toán thuộc XP

Một chứng minh có thể theo mẫu sau:

**Bước 1 — Nêu tham số.** Xác định k đo đại lượng nào và N là kích thước đầu vào.

**Bước 2 — Mô tả thuật toán.** Nêu các bước xử lý cho mọi đầu vào hợp lệ.

**Bước 3 — Đếm số trường hợp.** Chứng minh số tập con, trạng thái, nhánh hoặc cấu hình cần xét không vượt quá \(N^{g_1(k)}\).

**Bước 4 — Tính chi phí mỗi trường hợp.** Chứng minh một trường hợp được xử lý trong \(N^{g_2(k)}\) hoặc một đa thức cố định.

**Bước 5 — Nhân các chi phí.** Suy ra tổng thời gian không vượt quá \(N^{g(k)}\), với g chỉ phụ thuộc k.

**Bước 6 — Kiểm tra tính tính được.** Chỉ ra g là hàm tính được.

**Bước 7 — Kết luận đúng phạm vi.** Nêu bài toán thuộc XP theo tham số k. Không tự kết luận thuộc FPT.

### 13.1. Ví dụ chứng minh cho k-Clique

- Tham số: k, kích thước clique cần tìm.
- Kích thước dữ liệu: N, mã hóa đồ thị.
- Số tập đỉnh kích thước k: \(\binom nk\le n^k\le N^k\).
- Chi phí kiểm tra mỗi tập: \(O(k^2)\).
- Tổng thời gian: \(O(N^k k^2)\).
- Chọn \(g(k)=k+2\) sau khi hấp thụ các hệ số đa thức theo k vào số mũ thích hợp.

Vì vậy, k-Clique thuộc XP theo k.

### 13.2. Không kết luận quá mức

Từ thuật toán trên, ta chỉ chứng minh được có một thuật toán XP. Không thể suy ra:

- Bài toán không thuộc FPT.
- Mọi thuật toán đều cần \(N^{\Omega(k)}\).
- Không thể có thuật toán tốt hơn vét cạn.
- Thuật toán sẽ chậm trên mọi đầu vào.
- Bài toán khó theo mọi tham số hóa.

Các kết luận này cần chứng minh riêng.

## 14. Những lỗi thường gặp

1. **Nhầm XP với FPT.** \(N^k\) là dạng XP; \(2^kN^3\) là dạng FPT.
2. **Gọi \(N^k\) là đa thức đồng đều.** Nó chỉ là đa thức khi k được cố định; số mũ thay đổi theo k.
3. **Không nêu tham số.** Một cận có số mũ phụ thuộc k chỉ có ý nghĩa khi k được định nghĩa rõ.
4. **Dùng n không rõ nghĩa.** Cần phân biệt số đỉnh, số phần tử và độ dài mã hóa toàn bộ N.
5. **Chỉ chứng minh từng lát cắt riêng.** Cần có thuật toán chung và hàm số mũ tính được.
6. **Bỏ qua chi phí kiểm tra mỗi ứng viên.** Số ứng viên không phải toàn bộ thời gian nếu mỗi lần kiểm tra còn tốn công.
7. **Bỏ qua hệ số k phụ thuộc tham số.** Hệ số có thể lớn và ảnh hưởng mạnh đến khả năng chạy thực tế.
8. **Cho rằng XP có nghĩa là dễ.** XP chỉ bảo đảm đa thức trên từng lát cắt tham số cố định.
9. **Cho rằng thuật toán XP không thể cải thiện thành FPT.** Một thuật toán khác có thể chuyển k khỏi số mũ.
10. **Suy ra bài toán không thuộc FPT từ một thuật toán vét cạn.** Thuật toán hiện có không chứng minh cận dưới cho mọi thuật toán.
11. **Bỏ qua cách mã hóa tham số.** Kích thước mã hóa số nguyên và giá trị số nguyên có thể khác nhau đáng kể.
12. **Nhầm song song hóa với FPT.** Chạy nhiều nhánh cùng lúc không thay đổi tự động tổng work hoặc dạng phụ thuộc tham số.
13. **Dùng cận theo k nhưng kết luận cho tham số khác.** Mỗi tham số hóa cần một phân tích riêng.
14. **Không xét trường hợp biên.** Các trường hợp k=0, k>n hoặc dữ liệu rỗng cần được xử lý đúng.
15. **Kết luận thời gian thực tế chỉ từ ký hiệu.** Cần xem hằng số, phân bố k, bộ nhớ và I/O.

## 15. Bài tập tự kiểm tra

### Bài 1: Nhận diện XP

Một thuật toán có thời gian \(N^{k+3}\). Nó có thuộc XP theo k không?

**Đáp án:**

Có. Chọn \(g(k)=k+3\), là hàm tính được chỉ phụ thuộc k.

### Bài 2: Nhận diện FPT

Một thuật toán có thời gian \(3^kN^4\). Nó thuộc lớp nào trong hai lớp XP và FPT?

**Đáp án:**

Thuộc FPT vì số mũ của N là 4, không phụ thuộc k. Do FPT nằm trong XP, nó cũng thuộc XP.

### Bài 3: So sánh hai dạng

Vì sao \(N^k\) không thể viết thành \(f(k)N^3\) với f chỉ phụ thuộc k cho mọi N và k?

**Đáp án:**

Khi chia cho \(N^3\), ta cần \(f(k)=N^{k-3}\), nhưng vế phải còn phụ thuộc N nếu k>3. Vì vậy không thể chọn f chỉ phụ thuộc k.

### Bài 4: Số ứng viên

Có n=20 phần tử và cần liệt kê các tập con kích thước k=2. Có bao nhiêu tập?

**Đáp án:**

\[
\binom{20}{2}=\frac{20\cdot19}{2}=190
\]

### Bài 5: Kiểm tra clique

Một tập k đỉnh cần kiểm tra bao nhiêu cặp đỉnh để xác nhận là clique?

**Đáp án:**

\[
\binom{k}{2}=O(k^2)
\]

### Bài 6: Kết luận XP cho k-Clique

Nếu có \(\binom nk\) tập cần xét và mỗi tập kiểm tra trong \(O(k^2)\), thời gian tổng là gì?

**Đáp án:**

\[
O\left(\binom nk k^2\right)
\subseteq O(n^k k^2)
\]

Đây là cận XP theo k.

### Bài 7: Lát cắt cố định

Với \(T(N,k)=N^{2k+1}\), khi k=3 thì thời gian là bao nhiêu?

**Đáp án:**

\[
T(N,3)=N^7
\]

Đây là đa thức bậc 7 trên lát cắt k=3.

### Bài 8: k tăng theo log N

Với \(T(N,k)=N^k\) và \(k=\log_2N\), viết lại thời gian dưới dạng lũy thừa cơ số 2.

**Đáp án:**

\[
N^{\log_2N}=2^{(\log_2N)^2}
\]

Đây là quasi-polynomial.

### Bài 9: XP có đồng nghĩa không FPT?

Một thuật toán vét cạn chạy \(N^k\) cho một bài toán. Có thể kết luận bài toán không thuộc FPT không?

**Đáp án:**

Không. Ta chỉ biết thuật toán cụ thể này thuộc XP. Có thể tồn tại một thuật toán khác chạy \(f(k)N^c\).

### Bài 10: Phân nhánh vertex cover

Trong thuật toán chọn một cạnh uv rồi phân nhánh chọn u hoặc v, cây tìm kiếm sâu tối đa k có bao nhiêu lá?

**Đáp án:**

Nhiều nhất \(2^k\) lá. Nếu mỗi nút xử lý đa thức theo N, thời gian có dạng \(O(2^k\operatorname{poly}(N))\), là FPT.

### Bài 11: Hàm số mũ

Một thuật toán chạy \(N^{2^k}\). Nó có thuộc XP không?

**Đáp án:**

Có. Chọn \(g(k)=2^k\), là hàm tính được. Tuy nhiên, số mũ tăng rất nhanh nên thuật toán có thể khó sử dụng khi k tăng.

### Bài 12: Tham số không được dùng

Một thuật toán chạy \(2^N\), trong khi bài toán có tham số k nhưng cận thời gian không phụ thuộc k. Có thể kết luận nó thuộc XP theo k không?

**Đáp án:**

Không thể từ cận này. XP yêu cầu thời gian được chặn bởi \(N^{g(k)}\). \(2^N\) không được chặn bởi một đa thức theo N với số mũ chỉ phụ thuộc k cố định.

### Bài 13: Kích thước mã hóa

Một đầu vào có n đỉnh và m cạnh. Vì sao không nên luôn thay N bằng n trong cận thời gian?

**Đáp án:**

Vì độ dài mã hóa còn phụ thuộc số cạnh và cách biểu diễn. Trong đồ thị dày, m có thể là \(\Theta(n^2)\), nên N có thể lớn hơn n đáng kể.

### Bài 14: Chọn tham số

Một thuật toán có thời gian \(N^{k+2}\), trong đó k là số ràng buộc đặc biệt. Nếu đổi tham số thành số đỉnh của đồ thị nhưng không có quan hệ kiểm soát với k, cận này có đủ chứng minh XP theo tham số mới không?

**Đáp án:**

Không. Cần biểu diễn số mũ bằng một hàm tính được chỉ phụ thuộc tham số mới. Nếu k không được chặn theo tham số mới, cận cũ không chứng minh được điều đó.

### Bài 15: Hệ số tham số

Thời gian \(k!\,N^{k+1}\) có thuộc XP không?

**Đáp án:**

Có. Hệ số \(k!\) chỉ phụ thuộc k và số mũ \(k+1\) cũng chỉ phụ thuộc k. Có thể giữ nguyên biểu thức để thấy chi phí thực tế.

### Bài 16: Diễn giải lớp

Một thuật toán XP có bảo đảm chạy nhanh với mọi k nhỏ hơn N không?

**Đáp án:**

Không. XP chỉ bảo đảm dạng đa thức khi cố định k. Nếu k tăng theo N, số mũ có thể tăng và thời gian có thể rất lớn.

## 16. Kết luận về XP với số mũ phụ thuộc tham số

XP mô tả các thuật toán có thời gian dạng \(N^{g(k)}\), trong đó N là kích thước đầu vào, k là tham số và g là hàm tính được. Khi cố định k, g(k) trở thành một hằng số, nên mỗi lát cắt tham số có thời gian đa thức. Nhưng bậc đa thức thay đổi theo k.

Ví dụ vét cạn k-Clique xét tối đa \(\binom nk\le n^k\) tập đỉnh và kiểm tra mỗi tập trong \(O(k^2)\), vì vậy có thời gian \(O(n^k k^2)\), thuộc XP. k-Vertex-Cover cũng có thuật toán liệt kê thuộc XP, nhưng có thể dùng phân nhánh để đạt thời gian \(O(2^k\operatorname{poly}(N))\), thuộc FPT.

Khác biệt cốt lõi giữa XP và FPT là vị trí của tham số trong biểu thức thời gian:

\[
XP:\quad N^{g(k)}
\qquad
FPT:\quad f(k)N^c
\]

FPT nằm trong XP. Một thuật toán XP có thể hữu ích khi k rất nhỏ, nhưng không bảo đảm hiệu quả khi k tăng cùng kích thước đầu vào. Vì vậy, khi phân tích một thuật toán có tham số, phải nêu rõ cách chọn k, kích thước mã hóa N, số mũ phụ thuộc k và hành vi khi k thay đổi theo N.

