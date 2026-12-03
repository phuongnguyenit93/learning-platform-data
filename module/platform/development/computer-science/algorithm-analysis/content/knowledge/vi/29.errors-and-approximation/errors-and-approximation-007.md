# FPTAS và yêu cầu đa thức theo cả kích thước đầu vào lẫn \(1/\varepsilon\)

Với một bài toán tối ưu khó, đôi khi ta chấp nhận nghiệm gần tối ưu để đổi lấy thời gian chạy ngắn hơn. Một **fully polynomial-time approximation scheme (FPTAS)** cung cấp nghiệm có sai số tương đối được điều khiển bởi \(\varepsilon\), đồng thời thời gian chạy là đa thức theo cả kích thước đầu vào và \(1/\varepsilon\).

Điểm quan trọng là thuật toán phải xử lý được khi yêu cầu độ chính xác tăng. Nếu \(\varepsilon\) giảm một nửa, thời gian có thể tăng, nhưng mức tăng phải bị chặn bởi một đa thức theo \(1/\varepsilon\). Bài học này phân biệt PTAS với FPTAS, giải thích vì sao cận đa thức theo riêng kích thước đầu vào chưa đủ, và xây dựng một FPTAS cho bài toán ba lô 0/1 bằng cách co giãn giá trị lợi nhuận.

## 1. Bài toán tối ưu và bảo đảm xấp xỉ

Một bài toán tối ưu yêu cầu tìm nghiệm khả thi có giá trị mục tiêu tốt nhất:

- Với bài toán **tối đa hóa**, \(OPT(I)\) là giá trị lớn nhất trên các nghiệm khả thi của đầu vào \(I\).
- Với bài toán **tối thiểu hóa**, \(OPT(I)\) là giá trị nhỏ nhất trên các nghiệm khả thi.

Thuật toán xấp xỉ trả về một nghiệm khả thi \(S\), nhưng không nhất thiết tối ưu. Với \(0<\varepsilon<1\), các bảo đảm thường dùng là:

- Tối đa hóa:

\[
ALG(I)\geq (1-\varepsilon)\,OPT(I).
\]

- Tối thiểu hóa:

\[
ALG(I)\leq (1+\varepsilon)\,OPT(I).
\]

Ở đây \(ALG(I)\) là giá trị nghiệm mà thuật toán trả về. Các bất đẳng thức trên là bảo đảm sai số tương đối; chúng không chỉ giới hạn sai số tuyệt đối.

Ví dụ, với bài toán tối đa hóa có \(OPT=1000\), đặt \(\varepsilon=0.05\) yêu cầu thuật toán trả về nghiệm có giá trị ít nhất 950. Nếu \(OPT=10\), cùng mức \(\varepsilon\) yêu cầu giá trị ít nhất 9.5. Sai số tuyệt đối được phép thay đổi theo quy mô của giá trị tối ưu.

## 2. PTAS: đa thức khi \(\varepsilon\) cố định

Một **polynomial-time approximation scheme (PTAS)** là một họ thuật toán xấp xỉ: với mọi \(\varepsilon>0\) cố định, thuật toán trả về nghiệm đạt bảo đảm xấp xỉ mong muốn trong thời gian đa thức theo kích thước đầu vào.

Tuy nhiên, bậc đa thức hoặc hệ số của thời gian chạy có thể phụ thuộc vào \(\varepsilon\). Chẳng hạn, một cận dạng:

\[
T(N,\varepsilon)=O\left(N^{1/\varepsilon}\right)
\]

là đa thức theo \(N\) khi giữ \(\varepsilon\) cố định. Nhưng khi \(\varepsilon\) nhỏ, số mũ \(1/\varepsilon\) tăng; cận này không phải đa thức theo đồng thời \(N\) và \(1/\varepsilon\).

Vì vậy, từ việc một thuật toán chạy đa thức khi \(\varepsilon\) được cố định, ta chưa thể kết luận nó là FPTAS.

## 3. FPTAS: đa thức theo cả \(N\) và \(1/\varepsilon\)

Một **FPTAS** là một PTAS có thời gian chạy bị chặn bởi một đa thức theo hai đại lượng:

\[
T(N,\varepsilon)=\operatorname{poly}\left(N,\frac{1}{\varepsilon}\right),
\]

trong đó \(N\) là độ dài mã hóa của đầu vào. Cụ thể, phải tồn tại các hằng số cố định \(a,b,c\) sao cho có thể viết một cận dạng:

\[
T(N,\varepsilon)
=O\left(N^a\left(\frac{1}{\varepsilon}\right)^b\right),
\]

hoặc một đa thức tương đương theo \(N\) và \(1/\varepsilon\). Các số mũ \(a,b\) không được tăng theo \(N\) hay theo \(1/\varepsilon\).

Điều kiện này có hai phần:

1. Khi giữ \(\varepsilon\) cố định, thời gian là đa thức theo kích thước đầu vào.
2. Khi yêu cầu nghiệm chính xác hơn, chi phí tăng đa thức theo \(1/\varepsilon\).

Ví dụ, \(O(N^3/\varepsilon)\) là dạng FPTAS. Ngược lại, \(O(N^{1/\varepsilon})\) là dạng PTAS nhưng không đáp ứng điều kiện FPTAS từ chính cận đã nêu.

| Loại thuật toán | Bảo đảm nghiệm | Thời gian |
|---|---|---|
| Thuật toán xấp xỉ | Một tỷ lệ hoặc sai số được chỉ rõ | Có thể không đa thức |
| PTAS | Đạt sai số \(\varepsilon\) với mỗi \(\varepsilon\) cố định | Đa thức theo \(N\), số mũ có thể phụ thuộc \(\varepsilon\) |
| FPTAS | Đạt sai số \(\varepsilon\) | Đa thức theo cả \(N\) và \(1/\varepsilon\) |

FPTAS mạnh hơn PTAS về bảo đảm thời gian. Mọi FPTAS đều là PTAS, nhưng một PTAS không nhất thiết là FPTAS.

## 4. Vì sao phải đo theo độ dài mã hóa?

Trong phân tích độ phức tạp bit, kích thước đầu vào là số bit cần để biểu diễn dữ liệu, không phải giá trị số học lớn nhất xuất hiện trong dữ liệu.

Giả sử một bài toán có dung lượng \(W\) được mã hóa nhị phân. Độ dài biểu diễn của \(W\) chỉ là \(\Theta(\log W)\). Một thuật toán chạy trong \(O(W)\) là giả đa thức (pseudo-polynomial): thời gian đa thức theo giá trị \(W\), nhưng có thể hàm mũ theo số bit dùng để mã hóa \(W\).

Điều này thường xuất hiện trong quy hoạch động cho bài toán ba lô. Nếu bảng DP có \(W+1\) trạng thái dung lượng, thuật toán \(O(nW)\) chưa phải thuật toán đa thức theo độ dài mã hóa khi \(W\) rất lớn.

Một cách xây dựng FPTAS là co giãn giá trị mục tiêu để giới hạn số trạng thái DP bằng một đa thức theo \(n\) và \(1/\varepsilon\), thay vì phụ thuộc trực tiếp vào một giá trị số lớn được mã hóa nhị phân.

## 5. Ví dụ: bài toán ba lô 0/1

Cho \(n\) vật phẩm. Vật phẩm \(i\) có:

- Trọng lượng \(w_i\geq0\).
- Lợi nhuận \(v_i\geq0\).

Ba lô có sức chứa \(W\). Mỗi vật phẩm chỉ được chọn hoặc không chọn. Mục tiêu là tìm tập \(S\) sao cho:

\[
\sum_{i\in S}w_i\leq W
\]

và tối đa hóa:

\[
\sum_{i\in S}v_i.
\]

Gọi \(OPT\) là lợi nhuận tối ưu. Quy hoạch động theo tổng lợi nhuận có thể tìm nghiệm tối ưu, nhưng tổng lợi nhuận có thể rất lớn theo giá trị số học và chỉ được mã hóa bằng ít bit. Ta sẽ thay lợi nhuận thật bằng lợi nhuận đã co giãn để giới hạn kích thước bảng DP.

## 6. Xây dựng FPTAS bằng co giãn lợi nhuận

Giả sử \(0<\varepsilon<1\). Trước tiên, loại những vật phẩm có \(w_i>W\), vì chúng không thể thuộc nghiệm khả thi. Gọi \(V_{\max}\) là lợi nhuận lớn nhất trong các vật phẩm còn lại. Nếu không còn vật phẩm nào hoặc \(V_{\max}=0\), trả về tập rỗng.

Đặt hệ số co giãn:

\[
K=\frac{\varepsilon V_{\max}}{n}.
\]

Với mỗi vật phẩm, định nghĩa lợi nhuận nguyên đã co giãn:

\[
v'_i=\left\lfloor\frac{v_i}{K}\right\rfloor
=\left\lfloor\frac{n v_i}{\varepsilon V_{\max}}\right\rfloor.
\]

Sau đó, dùng quy hoạch động theo tổng lợi nhuận co giãn. Gọi:

\[
DP[i,p]
\]

là trọng lượng nhỏ nhất cần để đạt đúng tổng lợi nhuận co giãn \(p\) khi chỉ xét \(i\) vật phẩm đầu tiên. Nếu không thể đạt tổng đó, giá trị được xem là vô hạn.

Khởi tạo:

\[
DP[0,0]=0,\qquad DP[0,p]=\infty\quad(p>0).
\]

Với vật phẩm thứ \(i\), cập nhật:

\[
DP[i,p]=
\min\left(
DP[i-1,p],
DP[i-1,p-v'_i]+w_i
\right),
\]

trong đó nhánh thứ hai chỉ hợp lệ khi \(p\geq v'_i\). Nếu \(v'_i=0\), vật phẩm không cần thiết cho mục tiêu lợi nhuận co giãn và có thể bỏ qua trong bảng DP.

Cuối cùng, chọn tổng lợi nhuận co giãn lớn nhất \(p\) sao cho \(DP[n,p]\leq W\), rồi truy vết các vật phẩm tạo ra trạng thái đó.

~~~text
KnapsackFPTAS(items, W, epsilon):
    remove items with weight > W
    if no feasible item or Vmax == 0:
        return empty set

    K = epsilon * Vmax / n
    for each item i:
        scaled[i] = floor(value[i] / K)

    DP[0] = 0
    DP[p > 0] = infinity

    for each item i:
        update minimum weight for every scaled-profit sum
        using either skip i or take i

    choose largest p with DP[p] <= W
    reconstruct and return its item set
~~~

DP có thể dùng hai hàng hoặc cập nhật theo thứ tự giảm của tổng lợi nhuận để tiết kiệm bộ nhớ. Phần truy vết cần lưu thông tin lựa chọn hoặc một cấu trúc tương đương.

## 7. Chứng minh bảo đảm \(1-\varepsilon\)

Gọi \(S^*\) là một nghiệm tối ưu. Vì mỗi vật phẩm có trọng lượng không vượt quá \(W\) đều có thể được chọn riêng lẻ, ta có:

\[
V_{\max}\leq OPT.
\]

Từ định nghĩa phép làm tròn xuống:

\[
\left\lfloor\frac{v_i}{K}\right\rfloor
\geq \frac{v_i}{K}-1.
\]

Nhân hai vế với \(K\) và cộng trên các vật phẩm trong \(S^*\):

\[
K\sum_{i\in S^*}v'_i
\geq
\sum_{i\in S^*}v_i-|S^*|K.
\]

Vì \(|S^*|\leq n\), ta được:

\[
K\sum_{i\in S^*}v'_i
\geq OPT-nK
=OPT-\varepsilon V_{\max}.
\]

Thuật toán DP tìm một nghiệm khả thi \(S\) có tổng lợi nhuận co giãn lớn nhất. Do đó:

\[
\sum_{i\in S}v'_i
\geq
\sum_{i\in S^*}v'_i.
\]

Mặt khác, với mọi vật phẩm, \(v_i\geq K v'_i\), nên:

\[
\sum_{i\in S}v_i
\geq K\sum_{i\in S}v'_i.
\]

Kết hợp các bất đẳng thức:

\[
\begin{aligned}
ALG
&=\sum_{i\in S}v_i\\
&\geq K\sum_{i\in S}v'_i\\
&\geq K\sum_{i\in S^*}v'_i\\
&\geq OPT-\varepsilon V_{\max}\\
&\geq (1-\varepsilon)OPT.
\end{aligned}
\]

Vì \(S\) luôn được chọn từ các trạng thái có trọng lượng không vượt \(W\), nó là nghiệm khả thi. Vậy thuật toán đạt bảo đảm xấp xỉ:

\[
ALG\geq(1-\varepsilon)OPT.
\]

## 8. Phân tích thời gian và bộ nhớ

Với mọi vật phẩm còn lại, \(v_i\leq V_{\max}\), nên:

\[
v'_i
\leq
\left\lfloor\frac{n}{\varepsilon}\right\rfloor.
\]

Tổng lợi nhuận co giãn của tất cả vật phẩm bị chặn bởi:

\[
P'=\sum_i v'_i=O\left(\frac{n^2}{\varepsilon}\right).
\]

DP có \(n\) lớp và \(O(P')\) trạng thái trong mỗi lớp. Do đó số phép cập nhật là:

\[
O(nP')=O\left(\frac{n^3}{\varepsilon}\right).
\]

Bảng hai hàng cần \(O(P')=O(n^2/\varepsilon)\) ô nhớ; nếu lưu toàn bộ bảng để truy vết trực tiếp, bộ nhớ là \(O(nP')\).

Trong phân tích bit, mỗi ô DP lưu một trọng lượng hoặc giá trị vô hạn. Trọng lượng là tổng của các số đầu vào, nên số bit của nó bị chặn đa thức theo độ dài mã hóa đầu vào. Các giá trị co giãn có kích thước \(O(n^2/\varepsilon)\), do đó độ dài biểu diễn của chúng cũng đa thức theo đầu vào và \(1/\varepsilon\). Chi phí số học chính xác phụ thuộc phép cộng, so sánh và biểu diễn số, nhưng vẫn là đa thức theo các đại lượng này.

Vì vậy thuật toán có thời gian đa thức theo kích thước mã hóa của đầu vào và \(1/\varepsilon\). Đây là FPTAS cho bài toán ba lô 0/1.

## 9. Điều gì xảy ra khi \(\varepsilon\) nhỏ?

Giảm \(\varepsilon\) làm \(K\) nhỏ hơn, vì thế các giá trị lợi nhuận co giãn lớn hơn và bảng DP có nhiều trạng thái hơn. Bảo đảm nghiệm tốt hơn đi kèm chi phí tăng.

Ví dụ:

- Với \(\varepsilon=0.1\), nghiệm tối đa hóa có giá trị ít nhất \(90\%\) của \(OPT\).
- Với \(\varepsilon=0.01\), nghiệm có giá trị ít nhất \(99\%\) của \(OPT\).

Trong cận \(O(n^3/\varepsilon)\), giảm \(\varepsilon\) từ 0.1 xuống 0.01 làm thành phần \(1/\varepsilon\) tăng từ 10 lên 100, tức tăng khoảng 10 lần nếu các yếu tố khác giữ nguyên.

Điều này khác với một thuật toán PTAS có thời gian \(O(n^{1/\varepsilon})\): khi giảm \(\varepsilon\), số mũ của \(n\) cũng tăng. FPTAS giữ số mũ của kích thước đầu vào cố định.

## 10. Những lỗi thường gặp khi phân loại FPTAS

1. **Chỉ chứng minh thời gian đa thức khi \(\varepsilon\) cố định.** Điều này đủ cho PTAS, chưa đủ cho FPTAS.
2. **Để số mũ của \(n\) phụ thuộc \(1/\varepsilon\).** Cận \(n^{1/\varepsilon}\) không phải đa thức đồng thời theo \(n\) và \(1/\varepsilon\).
3. **Đếm theo giá trị số thay vì độ dài mã hóa.** Một thuật toán \(O(W)\) có thể là giả đa thức nếu \(W\) được mã hóa nhị phân.
4. **Không chứng minh nghiệm trả về là khả thi.** Bảo đảm xấp xỉ phải áp dụng cho một nghiệm thỏa mọi ràng buộc của bài toán.
5. **Chỉ phân tích số phép toán số học.** Trong mô hình bit, cần tính số bit của trọng lượng, lợi nhuận, hệ số co giãn và các phép so sánh.
6. **Bỏ qua trường hợp biên.** Cần xử lý không có vật phẩm khả thi, \(V_{\max}=0\), hoặc giá trị co giãn bằng 0.

## 11. Quy trình kiểm tra một tuyên bố FPTAS

Khi đọc hoặc xây dựng một thuật toán xấp xỉ, hãy kiểm tra:

1. Bài toán là tối đa hóa hay tối thiểu hóa? Bảo đảm xấp xỉ được viết theo đúng chiều chưa?
2. Nghiệm thuật toán trả về có luôn khả thi không?
3. Sai số tương đối có được chứng minh cho mọi đầu vào hợp lệ không?
4. Thời gian chạy được viết theo cả kích thước mã hóa \(N\) và \(1/\varepsilon\) chưa?
5. Các số mũ của \(N\) và \(1/\varepsilon\) có cố định không?
6. Thuật toán có vô tình phụ thuộc vào giá trị số học lớn như \(W\) hoặc \(V_{\max}\) thay vì số bit mã hóa không?
7. Chi phí bit của phép cộng, nhân, chia, so sánh và truy vết đã được tính chưa?

FPTAS cho phép điều chỉnh chất lượng nghiệm bằng \(\varepsilon\) mà vẫn giữ thời gian đa thức theo cả dữ liệu đầu vào và \(1/\varepsilon\). Trong ví dụ ba lô, co giãn lợi nhuận làm số trạng thái DP phụ thuộc vào \(n^2/\varepsilon\), nhờ đó tránh phụ thuộc trực tiếp vào tổng lợi nhuận hoặc dung lượng có thể rất lớn theo giá trị số học.
