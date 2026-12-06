# Vì sao NP-đầy đủ không phải chứng minh cận dưới hàm mũ vô điều kiện

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Định nghĩa P, NP, NP-hard và NP-complete cho bài toán quyết định.
- Giải thích vai trò của quy dẫn đa thức trong việc so sánh độ khó của bài toán.
- Chứng minh rằng nếu một bài toán NP-đầy đủ có thuật toán đa thức chính xác thì \(P=NP\).
- Phân biệt hệ quả có điều kiện \(P\ne NP\) với một cận dưới cụ thể dạng \(2^{\Omega(n)}\).
- Giải thích vì sao độ dài mã hóa nhị phân của số nguyên khác với giá trị số của nó.
- Phân biệt thời gian đa thức, giả đa thức, siêu đa thức và hàm mũ.
- Phân tích ví dụ quy hoạch động của Subset Sum và Knapsack.
- Phân biệt NP-đầy đủ yếu và NP-đầy đủ mạnh trong các bài toán có số nguyên.
- Hiểu vai trò của ETH và SETH như các giả thuyết độ khó có điều kiện.
- Đọc một kết quả quy dẫn mà không kết luận quá mức về thời gian chạy của mọi thuật toán.

## 1. Câu hỏi cận dưới cần được đặt đúng

Một bài toán NP-đầy đủ thường được xem là rất khó. Nhiều thuật toán tổng quát đã biết cho các bài toán này có thời gian hàm mũ, chẳng hạn thử mọi tập con hoặc mọi phép gán biến. Tuy nhiên, từ việc một bài toán là NP-đầy đủ không thể kết luận rằng mọi thuật toán phải mất thời gian hàm mũ.

Để hiểu giới hạn của kết luận, cần phân biệt ba phát biểu:

1. **NP-đầy đủ:** bài toán thuộc NP và mọi bài toán trong NP quy dẫn được về nó bằng quy dẫn đa thức.
2. **Nếu \(P\ne NP\):** không tồn tại thuật toán tất định thời gian đa thức giải chính xác bài toán NP-đầy đủ.
3. **Cận dưới hàm mũ:** mọi thuật toán trong mô hình đã nêu cần ít nhất \(2^{cn}\) bước với một hằng số \(c>0\), khi kích thước đầu vào đủ lớn.

Phát biểu thứ nhất là một phân loại độ khó bằng quy dẫn. Phát biểu thứ hai phụ thuộc vào giả thuyết \(P\ne NP\), hiện chưa được chứng minh. Phát biểu thứ ba mạnh hơn nhiều và không tự động suy ra từ hai phát biểu đầu.

Một thuật toán có thể chạy trong thời gian siêu đa thức nhưng dưới hàm mũ, ví dụ:

\[
T(n)=2^{\sqrt n}.
\]

Hàm này tăng nhanh hơn mọi đa thức cố định, nhưng:

\[
2^{\sqrt n}=2^{o(n)}.
\]

Do đó, ngay cả khi giả sử không có thuật toán đa thức, ta vẫn chưa loại trừ được một thuật toán dưới hàm mũ như vậy.

## 2. Độ dài đầu vào là thước đo của thời gian đa thức

Trong lý thuyết độ phức tạp, thời gian chạy thường được đo theo độ dài mã hóa của đầu vào, ký hiệu \(L\), chứ không trực tiếp theo giá trị số lớn nhất xuất hiện trong đầu vào.

Ví dụ, số nguyên dương \(W\) có:

- Mã hóa nhị phân dài \(\lfloor\log_2W\rfloor+1\) bit.
- Mã hóa unary dài \(W\) ký hiệu, nếu biểu diễn bằng một ký hiệu lặp lại.

Vì vậy, cùng một giá trị số có thể có độ dài biểu diễn rất khác nhau.

Nếu \(W=2^{40}\), mã hóa nhị phân cần khoảng 41 bit, trong khi mã hóa unary cần khoảng \(2^{40}\) ký hiệu. Một thuật toán chạy \(O(W)\) có thể rất nhanh theo độ dài unary nhưng rất chậm theo độ dài nhị phân.

Định nghĩa thời gian đa thức phải dựa trên \(L\):

\[
T(L)=O(L^c)
\]

với một hằng số \(c\) không phụ thuộc đầu vào.

Nếu một thuật toán có thời gian \(O(nW)\), không thể chỉ nhìn vào số mũ của \(n\) rồi gọi đó là đa thức. Cần kiểm tra \(W\) được mã hóa ra sao và có thể lớn đến mức nào so với \(L\).

## 3. Các lớp P và NP

### 3.1. Lớp P

P là tập các bài toán quyết định có thể giải bằng thuật toán tất định trong thời gian đa thức theo độ dài đầu vào.

Một bài toán quyết định có câu trả lời Có hoặc Không. Ví dụ:

- Có tồn tại đường đi từ \(s\) đến \(t\) có độ dài không vượt quá \(K\) không?
- Có tồn tại cây khung với tổng trọng số không vượt quá \(B\) không?
- Có tồn tại một thứ tự thỏa các ràng buộc đã cho không?

Nếu có thuật toán giải chính xác với thời gian \(O(L^3)\), bài toán thuộc P.

### 3.2. Lớp NP

NP là tập các bài toán quyết định mà với mỗi câu trả lời Có, tồn tại một chứng nhận có độ dài đa thức và có thể kiểm tra trong thời gian đa thức.

Ví dụ với bài toán Clique:

- Đầu vào là đồ thị \(G\) và số nguyên \(k\).
- Câu hỏi: đồ thị có clique gồm ít nhất \(k\) đỉnh không?
- Chứng nhận là danh sách \(k\) đỉnh.
- Ta kiểm tra mọi cặp đỉnh trong danh sách có cạnh nối hay không.

Việc kiểm tra chứng nhận tốn thời gian đa thức theo kích thước đầu vào.

P nằm trong NP:

\[
P\subseteq NP.
\]

Nếu giải được bài toán trong thời gian đa thức, ta cũng có thể kiểm tra câu trả lời trong thời gian đa thức.

Câu hỏi nổi tiếng là liệu:

\[
P=NP
\]

hay:

\[
P\ne NP.
\]

Đây là bài toán mở lớn của khoa học máy tính lý thuyết.

## 4. NP-hard và NP-complete

### 4.1. Quy dẫn đa thức

Cho hai bài toán quyết định \(A\) và \(B\). Ta nói \(A\) quy dẫn đa thức về \(B\), ký hiệu:

\[
A\leq_p B,
\]

nếu tồn tại phép biến đổi \(f\) có thể tính trong thời gian đa thức sao cho:

\[
x\in A
\iff
f(x)\in B.
\]

Nghĩa là ta có thể biến một đầu vào của \(A\) thành đầu vào của \(B\), rồi dùng lời giải cho \(B\) để giải \(A\).

Chiều quy dẫn rất quan trọng:

- \(A\leq_p B\) cho biết \(B\) ít nhất khó bằng \(A\) theo nghĩa giải đa thức.
- Nếu \(B\) có thuật toán đa thức thì \(A\) cũng có thuật toán đa thức.
- Để chứng minh \(B\) NP-hard, thường quy dẫn một bài toán đã biết NP-hard vào \(B\).

Quy dẫn không nhất thiết bảo toàn số bước chính xác. Nó chỉ bảo đảm phép biến đổi và kích thước đầu ra tăng không quá đa thức.

### 4.2. NP-hard

Một bài toán \(B\) là NP-hard nếu mọi bài toán \(A\in NP\) đều có thể quy dẫn đa thức về \(B\):

\[
\forall A\in NP,\quad A\leq_p B.
\]

Bài toán NP-hard không nhất thiết phải thuộc NP. Ví dụ, một bài toán tối ưu hóa hoặc một bài toán không có chứng nhận Có kiểm tra được trong thời gian đa thức vẫn có thể là NP-hard theo một định nghĩa quy dẫn thích hợp.

### 4.3. NP-complete

Một bài toán quyết định \(B\) là NP-complete nếu:

1. \(B\in NP\).
2. \(B\) là NP-hard.

Do đó, NP-complete là nhóm các bài toán quyết định vừa có chứng nhận kiểm tra được trong thời gian đa thức, vừa đại diện cho độ khó của toàn bộ lớp NP qua quy dẫn đa thức.

## 5. Hệ quả chính xác của NP-đầy đủ

Giả sử \(C\) là một bài toán NP-đầy đủ.

Nếu tồn tại thuật toán tất định thời gian đa thức giải \(C\), thì mọi bài toán \(A\in NP\) cũng giải được trong thời gian đa thức:

1. Vì \(C\) NP-hard, có phép quy dẫn đa thức \(A\leq_p C\).
2. Biến đổi đầu vào \(x\) thành \(f(x)\) trong thời gian đa thức.
3. Chạy thuật toán đa thức giải \(C\) trên \(f(x)\).
4. Nhờ tính đúng đắn của phép quy dẫn, nhận được câu trả lời cho \(A\).

Phép hợp thành của hai thuật toán đa thức vẫn là đa thức. Vì vậy:

\[
C\in P\implies P=NP.
\]

Ngược lại, nếu \(P=NP\), mọi bài toán trong NP, bao gồm mọi bài toán NP-đầy đủ, đều thuộc P.

Do đó, với bài toán NP-đầy đủ \(C\):

\[
C\in P\iff P=NP.
\]

Đây là kết luận mạnh và chính xác mà phân loại NP-đầy đủ cung cấp. Nó không nêu một cận dưới thời gian cụ thể như \(2^{n/2}\) hoặc \(2^{cn}\).

## 6. Vì sao P khác NP chưa cho cận dưới hàm mũ?

Giả sử \(P\ne NP\). Khi đó, một bài toán NP-đầy đủ không thể có thuật toán tất định thời gian đa thức.

Điều này loại trừ các cận dạng:

\[
O(n^2),\quad O(n^{10}),\quad O(n^{1000})
\]

với mọi số mũ cố định, nếu đó là thời gian worst-case của một thuật toán giải chính xác trên mọi đầu vào.

Nhưng vẫn còn nhiều hàm tăng nhanh hơn đa thức và chậm hơn hàm mũ tuyến tính. Ví dụ:

\[
2^{\sqrt n},\qquad
2^{n/\log n},\qquad
n^{\log n}.
\]

Các hàm này không phải đa thức theo \(n\), nhưng cũng không có dạng \(2^{\Omega(n)}\).

Vì thế, phát biểu:

> Nếu \(P\ne NP\), mọi bài toán NP-đầy đủ cần \(2^{\Omega(n)}\) thời gian.

là một kết luận vượt quá điều đã biết. \(P\ne NP\) chỉ loại trừ thuật toán đa thức; nó không cung cấp một tốc độ tăng siêu đa thức cụ thể.

Cận dưới hàm mũ tuyến tính đòi hỏi một giả thuyết mạnh hơn hoặc một chứng minh mới.

Trong mô hình tính toán tổng quát chuẩn, hiện chưa có chứng minh vô điều kiện rằng một bài toán NP-đầy đủ cụ thể cần \(2^{\Omega(n)}\) thời gian trên mọi thuật toán tất định. Có thể chứng minh cận dưới mạnh trong một số mô hình bị giới hạn, nhưng khi đó phải nêu rõ giới hạn của mô hình; không thể tự động chuyển kết quả đó thành cận dưới cho mọi thuật toán.

## 7. Phân biệt siêu đa thức và hàm mũ

Các khái niệm thường gặp:

| Loại thời gian | Ví dụ | Nhận xét |
|---|---|---|
| Đa thức | \(n^3\) | Thuộc dạng \(n^{O(1)}\) |
| Giả đa thức | \(nW\) | Đa thức theo giá trị số \(W\), chưa chắc theo số bit |
| Siêu đa thức dưới hàm mũ | \(2^{\sqrt n}\) | Lớn hơn mọi đa thức cố định nhưng là \(2^{o(n)}\) |
| Hàm mũ tuyến tính | \(2^{cn}\), \(c>0\) | Tăng theo hàm mũ tuyến tính của \(n\) |
| Giai thừa | \(n!\) | Theo Stirling, cuối cùng lớn hơn \(2^{cn}\) với mọi hằng số cố định \(c>0\) |

Trong thực hành, cụm “thuật toán hàm mũ” đôi khi được dùng rộng để chỉ thuật toán không đa thức. Trong chứng minh cận dưới, cần viết rõ dạng toán học thay vì dựa vào cách gọi không chính thức.

Ví dụ, hai phát biểu sau khác nhau:

\[
T(n)\notin n^{O(1)}
\]

và:

\[
T(n)\geq2^{cn}
\]

cho một hằng số \(c>0\).

Phát biểu thứ hai mạnh hơn nhiều.

## 8. Thuật toán giả đa thức là gì?

Một thuật toán giả đa thức (pseudo-polynomial) có thời gian chạy đa thức theo số phần tử và độ lớn các giá trị số trong đầu vào, nhưng không nhất thiết đa thức theo độ dài mã hóa nhị phân.

Ví dụ:

\[
T(n,W)=O(nW).
\]

Nếu \(W\) được mã hóa nhị phân, độ dài biểu diễn của nó chỉ là:

\[
\Theta(\log W).
\]

Vì vậy, \(O(nW)\) có thể lớn theo hàm mũ của số bit dùng để biểu diễn \(W\).

Một thuật toán giả đa thức không phải lúc nào cũng chậm. Nếu \(W\) bị giới hạn bởi một đa thức theo kích thước đầu vào, thuật toán có thể trở thành đa thức thực sự.

Điểm phân biệt nằm ở mối quan hệ giữa giá trị số và độ dài mã hóa của nó.

## 9. Ví dụ: quy hoạch động cho Subset Sum

Bài toán Subset Sum:

- Cho \(n\) số nguyên dương \(a_1,\ldots,a_n\).
- Cho một mục tiêu \(T\).
- Hỏi có tập con nào có tổng đúng bằng \(T\) không?

Một quy hoạch động quen thuộc đặt:

\[
dp[s]=
\begin{cases}
true,&\text{nếu có tập con đạt tổng }s,\\
false,&\text{nếu không.}
\end{cases}
\]

Khởi tạo:

\[
dp[0]=true
\]

và các trạng thái khác là false.

Với mỗi số \(a_i\), cập nhật các tổng theo thứ tự giảm:

~~~text
subsetSum(a[1..n], T):
    dp[0..T] = false
    dp[0] = true

    for x in a:
        for s from T down to x:
            dp[s] = dp[s] OR dp[s - x]

    return dp[T]
~~~

Vòng lặp giảm dần bảo đảm mỗi phần tử chỉ được dùng tối đa một lần trong lượt cập nhật đó.

Có \(n\) phần tử và \(T+1\) trạng thái tổng. Vì vậy:

\[
T_{\text{DP}}=O(nT),
\qquad
S_{\text{DP}}=O(T).
\]

Đây là thuật toán giả đa thức theo mục tiêu \(T\).

Nếu \(T\) được mã hóa unary, độ dài đầu vào đã ít nhất tỷ lệ với \(T\), nên \(O(nT)\) là đa thức theo độ dài unary.

Nếu \(T\) được mã hóa binary, độ dài của \(T\) chỉ là \(O(\log T)\). Khi \(T\) rất lớn so với số bit biểu diễn, \(O(nT)\) có thể là siêu đa thức theo độ dài đầu vào.

## 10. Ví dụ số về mã hóa nhị phân

Giả sử mục tiêu là:

\[
T=2^{40}.
\]

Giá trị \(T\) cần khoảng 41 bit trong mã hóa nhị phân, nhưng một mảng DP có \(T+1\) trạng thái sẽ có hơn một nghìn tỷ vị trí.

Nếu số phần tử là \(n\), thời gian quy hoạch động là:

\[
O(n2^{40}).
\]

Chi phí này phụ thuộc vào giá trị \(T\), không phải chỉ vào số bit biểu diễn \(T\).

Nếu mã hóa unary, việc viết ra \(2^{40}\) ký hiệu tự nó đã tạo đầu vào khổng lồ. Khi đó, thuật toán \(O(nT)\) là đa thức theo kích thước đầu vào unary.

Ví dụ này cho thấy vì sao phải xác định cách mã hóa trước khi kết luận thuật toán là đa thức.

## 11. Knapsack và thời gian giả đa thức

Bài toán 0/1 Knapsack có:

- \(n\) vật phẩm.
- Trọng lượng \(w_i\).
- Giá trị \(v_i\).
- Sức chứa ba lô \(W\).

Mục tiêu tối đa hóa tổng giá trị trong khi tổng trọng lượng không vượt quá \(W\).

Một quy hoạch động theo sức chứa có thể chạy trong:

\[
O(nW)
\]

thời gian và:

\[
O(W)
\]

bộ nhớ với mảng một chiều.

Nếu \(W\) được mã hóa nhị phân, số bit để biểu diễn \(W\) là \(O(\log W)\). Vì vậy, cận \(O(nW)\) là giả đa thức.

Bài toán quyết định tương ứng, chẳng hạn hỏi có thể đạt giá trị ít nhất \(V\) trong sức chứa \(W\) hay không, là NP-đầy đủ. Thuật toán quy hoạch động không mâu thuẫn với NP-đầy đủ vì thời gian của nó phụ thuộc vào giá trị số \(W\), có thể lớn theo hàm mũ của độ dài mã hóa.

## 12. NP-đầy đủ yếu và NP-đầy đủ mạnh

Với các bài toán có số nguyên, thường phân biệt hai loại.

### 12.1. NP-đầy đủ yếu

Một bài toán được gọi là NP-đầy đủ yếu khi nó NP-đầy đủ nhưng có thuật toán giả đa thức đã biết.

Ví dụ tiêu biểu:

- Subset Sum.
- Partition.
- Bài toán quyết định Knapsack 0/1.

Nếu các số được mã hóa unary hoặc bị chặn bởi đa thức theo kích thước đầu vào, các thuật toán giả đa thức có thể trở thành thuật toán đa thức.

Điều này giải thích tại sao cách mã hóa số nguyên là một phần của mô hình độ phức tạp.

### 12.2. NP-đầy đủ mạnh

Một bài toán NP-đầy đủ mạnh vẫn NP-đầy đủ ngay cả khi các giá trị số được giới hạn ở mức đa thức theo kích thước đầu vào, tương đương với việc không thể làm cho độ lớn số trở thành nguồn duy nhất gây khó bằng cách đổi sang unary.

Ví dụ tiêu biểu là 3-Partition.

Nếu một bài toán NP-đầy đủ mạnh có thuật toán giả đa thức theo các giá trị số, khi các giá trị đã bị chặn đa thức thì thuật toán đó sẽ chạy trong thời gian đa thức. Điều này kéo theo \(P=NP\).

Vì vậy, trừ khi \(P=NP\), bài toán NP-đầy đủ mạnh không thể có thuật toán giả đa thức thuộc dạng tương ứng.

Cần nhớ: “yếu” và “mạnh” là các phân loại thường dùng cho bài toán có tham số số nguyên. Không nên áp dụng chúng một cách máy móc cho mọi bài toán NP-đầy đủ.

## 13. Vì sao thuật toán giả đa thức không giải quyết P so với NP?

Giả sử Subset Sum có thuật toán \(O(nT)\). Điều này không chứng minh Subset Sum thuộc P theo mã hóa nhị phân, vì \(T\) có thể lớn theo hàm mũ của số bit đầu vào.

Để thuộc P, cần có một cận dạng:

\[
O(L^c)
\]

với \(L\) là tổng độ dài đầu vào và \(c\) là hằng số.

Nếu chỉ có:

\[
O(nT),
\]

ta cần thêm điều kiện như:

\[
T\leq L^d
\]

cho một hằng số \(d\), khi đó:

\[
O(nT)\leq O(L^{d+1})
\]

nếu \(n\leq L\).

Không có điều kiện giới hạn giá trị số, \(O(nT)\) không bảo đảm đa thức theo \(L\).

Ngược lại, một thuật toán giả đa thức vẫn rất hữu ích trên dữ liệu thực tế nếu tổng trọng lượng, sức chứa hoặc mục tiêu nhỏ. Phân loại độ phức tạp worst-case không nói rằng thuật toán không thể chạy tốt trên một tập đầu vào quan trọng.

## 14. Quy dẫn đa thức chỉ bảo toàn tính đa thức

Giả sử \(A\leq_p B\). Có một phép biến đổi \(f\) chạy trong thời gian đa thức và tạo đầu vào có độ dài không vượt quá một đa thức của độ dài đầu vào ban đầu.

Nếu \(B\) có thuật toán thời gian đa thức, ta giải \(A\) bằng cách:

1. Tính \(f(x)\).
2. Chạy thuật toán giải \(B\) trên \(f(x)\).
3. Trả về kết quả tương ứng.

Điều này chứng minh tính chất:

\[
B\in P\implies A\in P.
\]

Nhưng một quy dẫn đa thức không nhất thiết bảo toàn cận thời gian hàm mũ theo cùng tham số.

Ví dụ, nếu độ dài đầu ra của phép quy dẫn là \(N=O(n^3)\), một thuật toán \(2^{o(N)}\) cho bài toán đích chỉ cho một cận theo \(2^{o(n^3)}\) sau khi hợp thành. Cận này không nhất thiết là \(2^{o(n)}\).

Do đó, khi chuyển một giả thuyết cận dưới hàm mũ qua quy dẫn, phải theo dõi:

- Kích thước đầu vào nguồn.
- Kích thước đầu ra của phép quy dẫn.
- Tham số cấu trúc như số biến, số đỉnh hoặc số phần tử.
- Mức tăng của tham số qua phép biến đổi.

Một quy dẫn đa thức đủ để truyền tính NP-hardness, nhưng chưa chắc đủ để truyền một cận dưới hàm mũ có tham số cụ thể.

## 15. ETH: giả thuyết thời gian hàm mũ

Exponential Time Hypothesis (ETH) là giả thuyết cho rằng 3-SAT không có thuật toán tất định giải chính xác trong thời gian:

\[
2^{o(n)}
\]

với \(n\) là số biến của công thức.

Nói cách khác, ETH giả định tồn tại một rào cản dưới hàm mũ tuyến tính theo số biến cho 3-SAT, theo cách phát biểu chuẩn.

ETH chưa được chứng minh. Nó mạnh hơn phát biểu \(P\ne NP\) về tốc độ chạy: \(P\ne NP\) chỉ loại trừ đa thức, còn ETH loại trừ một lớp thuật toán dưới hàm mũ cho 3-SAT.

Nếu có quy dẫn từ 3-SAT sang một bài toán khác mà kích thước tham số được kiểm soát đủ chặt, ETH có thể suy ra cận dưới có điều kiện cho bài toán đó.

Không được gọi cận ETH là cận dưới vô điều kiện. Nó luôn phải được ghi rõ là kết luận dưới giả thuyết ETH.

## 16. SETH: giả thuyết hàm mũ mạnh

Strong Exponential Time Hypothesis (SETH) là một giả thuyết mạnh hơn ETH, liên quan đến độ phức tạp của \(k\)-SAT khi \(k\) tăng.

Một cách diễn đạt trực quan là: với mọi \(\varepsilon>0\), tồn tại một \(k\) đủ lớn sao cho không có thuật toán giải \(k\)-SAT trong thời gian:

\[
O(2^{(1-\varepsilon)n})
\]

với \(n\) là số biến.

SETH được dùng để chứng minh các cận dưới có điều kiện cho nhiều bài toán, đặc biệt khi quy dẫn bảo toàn kích thước đầu vào hoặc tham số đủ tốt.

Cả ETH và SETH đều là giả thuyết. Chúng cung cấp nền tảng cho các kết quả “không thể nhanh hơn” có điều kiện, nhưng không biến một kết quả NP-đầy đủ thành chứng minh vô điều kiện.

## 17. Ba tầng kết luận cần tách biệt

| Kết quả | Điều được kết luận | Trạng thái |
|---|---|---|
| Bài toán \(C\) NP-đầy đủ | Mọi bài toán NP quy dẫn đa thức về \(C\) | Định lý nếu chứng minh phân loại hợp lệ |
| \(P\ne NP\) | \(C\) không có thuật toán tất định đa thức | Hệ quả có điều kiện |
| ETH hoặc SETH | Một số thuật toán dưới hàm mũ bị loại trừ theo tham số cụ thể | Hệ quả có điều kiện từ giả thuyết |

Một bài viết học thuật cần nói rõ đang sử dụng tầng kết luận nào.

Ví dụ, câu “3-SAT là NP-đầy đủ nên cần thời gian hàm mũ” là không chính xác. Có thể thay bằng:

“3-SAT là NP-đầy đủ. Nếu \(P\ne NP\), không có thuật toán tất định đa thức giải chính xác 3-SAT. Một cận dưới dưới hàm mũ tuyến tính theo số biến thường được phát biểu dưới giả thuyết ETH.”

## 18. Thuật toán hàm mũ là cận trên, không phải cận dưới

Một thuật toán thử tất cả \(2^n\) phép gán biến cho SAT cho cận trên:

\[
T(n)=O(2^n\operatorname{poly}(n)).
\]

Đây là một thuật toán cụ thể. Nó chứng minh bài toán có thể giải trong thời gian không vượt cận đó.

Nó không chứng minh mọi thuật toán phải chạy ít nhất \(2^n\).

Để chứng minh cận dưới, cần lập luận áp dụng cho mọi thuật toán trong mô hình đã nêu. Một thuật toán brute force chỉ cung cấp upper bound.

Đối với nhiều bài toán NP-đầy đủ, có thuật toán chính xác nhanh hơn vét cạn thuần túy, chẳng hạn giảm hệ số mũ, branching, dynamic programming, meet-in-the-middle hoặc khai thác cấu trúc đầu vào. Những cải tiến này vẫn có thể là hàm mũ nhưng cho thấy không nên đồng nhất một cận trên đơn giản với cận dưới tối ưu.

## 19. Độ khó worst-case không đồng nghĩa mọi đầu vào đều khó

NP-đầy đủ là phân loại worst-case thông qua quy dẫn. Nó không nói mọi đầu vào của bài toán đều khó.

Một bộ giải SAT có thể giải rất nhanh nhiều công thức thực tế nhờ:

- Ràng buộc đơn giản hóa.
- Propagation.
- Heuristic chọn biến.
- Học mệnh đề.
- Cấu trúc đặc biệt của dữ liệu.
- Tiền xử lý và phân rã bài toán.

Vẫn có thể tồn tại các đầu vào khó buộc thuật toán mất nhiều thời gian. Độ khó worst-case tập trung vào những đầu vào như vậy.

Khi đánh giá ứng dụng, nên tách:

- Cận worst-case lý thuyết.
- Thời gian trung bình theo một phân bố đầu vào đã nêu.
- Hiệu năng trên bộ dữ liệu thực tế.
- Thời gian tham số hóa theo một đặc trưng nhỏ.
- Chất lượng nghiệm nếu dùng thuật toán xấp xỉ.

Không có mâu thuẫn giữa việc một bài toán NP-đầy đủ và một bộ giải thực tế hoạt động tốt trên nhiều trường hợp.

## 20. Thuật toán tham số hóa và vai trò của tham số

Một bài toán có thể khó theo kích thước tổng thể \(L\), nhưng dễ khi một tham số \(k\) nhỏ.

Thuật toán fixed-parameter tractable (FPT) có thời gian:

\[
T(L,k)=f(k)L^c
\]

trong đó \(c\) là hằng số không phụ thuộc \(k\), còn \(f(k)\) có thể là hàm mũ.

Ví dụ:

\[
T(L,k)=2^kL^3.
\]

Nếu \(k\) nhỏ, thuật toán có thể chạy nhanh dù bài toán NP-hard theo kích thước tổng thể.

Cần phân biệt:

- \(2^kL^3\) là đa thức theo \(L\) khi \(k\) được cố định.
- Nếu \(k\) có thể tăng theo \(L\), thời gian tổng thể có thể là hàm mũ.
- FPT không chứng minh bài toán thuộc P khi \(k\) là một phần không giới hạn của đầu vào.

Phân tích tham số là một cách mô tả chính xác hơn cho những bài toán mà độ khó tập trung vào một đặc trưng nhỏ.

## 21. Khi nào cận giả đa thức trở thành đa thức?

Giả sử thuật toán có thời gian:

\[
T(n,W)=O(nW).
\]

Nếu có một bảo đảm:

\[
W\leq n^c
\]

với hằng số \(c\), thì:

\[
T(n,W)=O(n^{c+1}),
\]

là đa thức theo \(n\).

Nếu đầu vào có độ dài \(L\) và \(n\leq L\), đồng thời \(W\leq L^c\), ta có:

\[
T(L)=O(L^{c+1}).
\]

Nhưng nếu \(W\) được mã hóa nhị phân và có thể đạt \(2^{\Theta(L)}\) trong một mô hình đầu vào phù hợp, thì \(O(nW)\) không còn là đa thức theo \(L\).

Do đó, khi đọc một thuật toán giả đa thức, hãy tìm điều kiện ràng buộc giá trị số. Nếu miền số bị giới hạn đa thức, thuật toán có thể hiệu quả theo nghĩa P; nếu không, chỉ có bảo đảm giả đa thức.

## 22. Một ví dụ phân tích độ dài đầu vào

Giả sử đầu vào Subset Sum gồm \(n\) số nguyên dương và mục tiêu \(T\), tất cả được mã hóa nhị phân.

Một cách ước lượng độ dài là:

\[
L=
\Theta\left(
n+\sum_{i=1}^{n}\log(a_i+1)+\log(T+1)
\right).
\]

Quy hoạch động \(O(nT)\) phụ thuộc vào \(T\), trong khi \(L\) phụ thuộc vào \(\log T\).

Nếu:

\[
T=2^b,
\]

thì số bit biểu diễn \(T\) là \(b+1\), còn số trạng thái DP là xấp xỉ \(2^b\).

Vì vậy:

\[
O(nT)=O(n2^b).
\]

Khi \(b\) tăng, số trạng thái tăng theo hàm mũ của số bit biểu diễn mục tiêu. Đây là lý do thuật toán được gọi là giả đa thức.

Nếu thay đổi cách mã hóa sang unary, độ dài đầu vào chứa một lượng ký hiệu tỷ lệ với \(T\). Khi đó, bảng DP \(O(nT)\) là đa thức theo kích thước unary.

## 23. Quy trình đọc một tuyên bố về NP-đầy đủ

Khi gặp tuyên bố “bài toán này khó”, hãy kiểm tra:

1. Bài toán được phát biểu dưới dạng quyết định hay tối ưu hóa?
2. Nếu là quyết định, chứng nhận Có là gì và kiểm tra trong thời gian nào?
3. Bài toán thuộc NP, NP-hard hay NP-complete?
4. Quy dẫn xuất phát từ bài toán nào và đi theo chiều nào?
5. Phép quy dẫn có chạy trong thời gian đa thức không?
6. Kích thước đầu ra của quy dẫn tăng bao nhiêu?
7. Thời gian thuật toán được đo theo số bit hay giá trị số?
8. Thuật toán được nêu là đa thức, giả đa thức hay hàm mũ?
9. Kết luận cận dưới dựa trên \(P\ne NP\), ETH, SETH hay một định lý vô điều kiện?
10. Nếu có tham số, cận được đo theo \(L\), \(k\) hay cả hai?
11. Cận đang nói về worst-case, average-case hay một phân bố cụ thể?
12. Có cấu trúc đầu vào đặc biệt hoặc thuật toán xấp xỉ được xét hay không?

Quy trình này giúp tránh biến một kết quả quy dẫn thành tuyên bố mạnh hơn bằng chứng thực sự cho phép.

## 24. Những lỗi thường gặp

- **Nói NP-đầy đủ đồng nghĩa với hàm mũ.** NP-đầy đủ chỉ cho biết độ khó tương đối qua quy dẫn đa thức.
- **Dùng \(P\ne NP\) để khẳng định \(2^{\Omega(n)}\).** Giả thuyết này chỉ loại trừ thuật toán đa thức.
- **Quên đo theo độ dài mã hóa.** Đa thức theo giá trị số không nhất thiết là đa thức theo số bit.
- **Gọi \(O(nW)\) là đa thức mà không nêu cách mã hóa \(W\).** Đây có thể chỉ là thời gian giả đa thức.
- **Nhầm thuật toán brute force với cận dưới.** Vét cạn cho cận trên, không chứng minh mọi thuật toán cần cùng thời gian.
- **Đảo chiều quy dẫn.** Muốn chứng minh \(B\) khó, thường cần quy dẫn bài toán đã biết khó \(A\) về \(B\).
- **Cho rằng mọi bài toán NP-hard đều thuộc NP.** NP-hard không yêu cầu điều kiện thành viên NP.
- **Bỏ qua độ lớn đầu ra của quy dẫn.** Cận hàm mũ không tự động truyền qua mọi quy dẫn đa thức.
- **Coi ETH hoặc SETH là định lý đã chứng minh.** Đây là giả thuyết.
- **Đánh đồng worst-case với hiệu năng thực tế.** Nhiều đầu vào thực tế có thể được giải nhanh.
- **Nhầm NP-đầy đủ yếu với mạnh.** Thuật toán giả đa thức là dấu hiệu quan trọng trong phân loại các bài toán số nguyên.
- **Quên tham số hóa.** Một thuật toán \(f(k)L^c\) có thể hữu ích khi tham số \(k\) nhỏ.

## 25. Tự kiểm tra

### Câu 1

Nếu một bài toán NP-đầy đủ có thuật toán tất định đa thức chính xác, điều gì xảy ra?

**Đáp án:** Khi đó mọi bài toán trong NP cũng giải được trong thời gian đa thức nhờ quy dẫn đa thức. Suy ra \(P=NP\).

### Câu 2

Nếu giả sử \(P\ne NP\), có thể kết luận mọi thuật toán giải một bài toán NP-đầy đủ cần \(2^{\Omega(n)}\) thời gian không?

**Đáp án:** Không. \(P\ne NP\) chỉ loại trừ thời gian đa thức. Một thuật toán siêu đa thức dưới hàm mũ như \(2^{\sqrt n}\) vẫn chưa bị giả thuyết này loại trừ.

### Câu 3

Vì sao thuật toán Subset Sum \(O(nT)\) được gọi là giả đa thức khi \(T\) mã hóa nhị phân?

**Đáp án:** Vì độ dài mã hóa của \(T\) chỉ là \(O(\log T)\), trong khi thời gian phụ thuộc trực tiếp vào giá trị \(T\). Giá trị \(T\) có thể lớn theo hàm mũ của số bit biểu diễn.

### Câu 4

Nếu \(T\leq L^3\), thuật toán \(O(nT)\) có thể là đa thức theo \(L\) không?

**Đáp án:** Có. Vì \(n\leq L\), ta có \(O(nT)\leq O(L^4)\).

### Câu 5

ETH khác \(P\ne NP\) ở điểm nào?

**Đáp án:** \(P\ne NP\) loại trừ thuật toán đa thức cho bài toán NP-đầy đủ. ETH giả định mạnh hơn về tốc độ: 3-SAT không có thuật toán \(2^{o(n)}\) theo số biến.

### Câu 6

Một quy dẫn đa thức có đủ để truyền mọi cận dưới hàm mũ theo tham số không?

**Đáp án:** Không. Cần theo dõi mức tăng kích thước hoặc tham số qua phép quy dẫn. Một quy dẫn có thể làm đầu vào tăng từ \(n\) lên \(n^3\), khiến cận \(2^{o(N)}\) ở bài toán đích không chuyển thành \(2^{o(n)}\) ở bài toán nguồn.

## Kết luận

NP-đầy đủ mô tả độ khó tương đối của bài toán thông qua quy dẫn đa thức. Nếu một bài toán NP-đầy đủ có thuật toán tất định đa thức chính xác thì \(P=NP\); vì vậy, dưới giả thuyết \(P\ne NP\), không có thuật toán đa thức cho nó. Nhưng kết luận này không chứng minh cận dưới hàm mũ \(2^{\Omega(n)}\): các thuật toán siêu đa thức dưới hàm mũ vẫn chưa bị loại trừ. Thuật toán giả đa thức như quy hoạch động Subset Sum \(O(nT)\) cho thấy độ dài mã hóa nhị phân và giá trị số phải được phân biệt. ETH và SETH cung cấp các cận dưới hàm mũ có điều kiện, còn quy dẫn đa thức chỉ truyền độ khó tương đối trừ khi kiểm soát thêm mức tăng kích thước tham số. Khi đánh giá độ khó, cần nêu rõ mô hình tính toán, cách mã hóa, tham số, loại cận và giả thuyết đang sử dụng.
