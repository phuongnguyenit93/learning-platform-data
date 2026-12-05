# PTAS và sự phụ thuộc của số mũ vào độ chính xác

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Định nghĩa một lược đồ xấp xỉ thời gian đa thức (PTAS).
- Phân biệt bảo đảm xấp xỉ nhân với sai số cộng.
- Giải thích ý nghĩa của cụm từ “đa thức khi \(\varepsilon\) cố định”.
- Phân tích vì sao số mũ của kích thước đầu vào có thể phụ thuộc vào \(1/\varepsilon\).
- Nhận diện trường hợp thời gian chạy không còn đa thức khi \(\varepsilon\) giảm theo kích thước đầu vào.
- Phân biệt PTAS, EPTAS và FPTAS.
- Đọc và diễn giải các cận thời gian như \(n^{O(1/\varepsilon)}\), \(f(1/\varepsilon)n^c\) và \(\operatorname{poly}(n,1/\varepsilon)\).
- Hiểu phép co giãn lợi nhuận trong FPTAS cho bài toán Knapsack.
- Chứng minh bảo đảm \((1-\varepsilon)\)-xấp xỉ của ví dụ Knapsack.
- Đánh giá sự đánh đổi giữa độ chính xác, thời gian, bộ nhớ và độ dài mã hóa đầu vào.

## 1. Vì sao cần lược đồ xấp xỉ?

Nhiều bài toán tối ưu có thể rất khó giải chính xác khi kích thước đầu vào lớn. Ví dụ, một bài toán có thể yêu cầu chọn tập con tốt nhất, lập lịch tối ưu hoặc tìm cấu trúc có chi phí nhỏ nhất. Nếu bài toán là NP-hard, thuật toán chính xác có thể cần thời gian tăng theo hàm mũ trong trường hợp xấu nhất.

Trong một số ứng dụng, nghiệm gần tối ưu đã đủ hữu ích. Ta có thể chấp nhận nghiệm có chi phí cao hơn tối ưu một tỷ lệ nhỏ, miễn là thuật toán chạy nhanh hơn đáng kể.

Một lược đồ xấp xỉ (approximation scheme) là một họ thuật toán nhận thêm tham số độ chính xác \(\varepsilon\). Người dùng chọn \(\varepsilon\), thuật toán trả về nghiệm khả thi với bảo đảm chất lượng phụ thuộc vào \(\varepsilon\).

Thông thường:

- \(\varepsilon\) nhỏ hơn cho nghiệm gần tối ưu hơn.
- \(\varepsilon\) lớn hơn cho phép thuật toán chạy nhanh hơn hoặc dùng ít bộ nhớ hơn.
- Mức tăng chi phí khi giảm \(\varepsilon\) phụ thuộc cấu trúc của lược đồ.

PTAS là một lớp lược đồ xấp xỉ có thời gian đa thức theo kích thước đầu vào khi \(\varepsilon\) được giữ cố định. Điểm tinh tế là bậc của đa thức có thể phụ thuộc vào \(\varepsilon\).

## 2. Bảo đảm xấp xỉ nhân

Gọi \(OPT(I)\) là giá trị tối ưu của một thể hiện bài toán \(I\). Một thuật toán xấp xỉ phải trả về nghiệm khả thi, không chỉ một con số gần với tối ưu.

Với bài toán **cực tiểu hóa** có chi phí không âm, bảo đảm thường được viết:

\[
\boxed{
ALG(I)\leq(1+\varepsilon)OPT(I).
}
\]

Điều này có nghĩa chi phí nghiệm trả về không vượt quá tối ưu quá một tỷ lệ \(\varepsilon\).

Với bài toán **cực đại hóa** có giá trị không âm, bảo đảm thường được viết:

\[
\boxed{
ALG(I)\geq(1-\varepsilon)OPT(I).
}
\]

Nghiệm thu được giữ lại ít nhất tỷ lệ \(1-\varepsilon\) giá trị tối ưu.

Ví dụ, nếu bài toán cực đại hóa có \(OPT=100\):

- Với \(\varepsilon=0.1\), thuật toán phải trả nghiệm có giá trị ít nhất 90.
- Với \(\varepsilon=0.02\), nghiệm phải có giá trị ít nhất 98.

Nếu bài toán cực tiểu hóa có \(OPT=100\):

- Với \(\varepsilon=0.1\), chi phí nghiệm không vượt quá 110.
- Với \(\varepsilon=0.02\), chi phí nghiệm không vượt quá 102.

Đây là bảo đảm theo tỷ lệ, còn gọi là sai số tương đối. Sai số tuyệt đối là một khái niệm khác.

## 3. Sai số cộng và sai số tương đối

Sai số tuyệt đối của một giá trị ước lượng \(A\) so với giá trị chuẩn \(OPT\) là:

\[
|A-OPT|.
\]

Sai số tương đối, khi \(OPT\ne0\), là:

\[
\frac{|A-OPT|}{|OPT|}.
\]

Một bảo đảm dạng:

\[
ALG\leq OPT+\delta
\]

là bảo đảm sai số cộng \(\delta\). Trong khi đó:

\[
ALG\leq(1+\varepsilon)OPT
\]

là bảo đảm tương đối theo tỷ lệ tối ưu.

Hai bảo đảm có ý nghĩa khác nhau khi \(OPT\) rất lớn hoặc rất nhỏ. Chẳng hạn, sai số cộng 5 có thể rất tốt khi tối ưu là 10.000, nhưng rất lớn khi tối ưu chỉ là 6.

Với bài toán có \(OPT=0\), bảo đảm nhân cần được xử lý riêng. Trong nhiều bài toán cực tiểu hóa không âm, nếu tối ưu bằng 0 thì nghiệm có chi phí không quá \((1+\varepsilon)0=0\), tức phải đạt đúng 0. Một thuật toán xấp xỉ thường cần phát hiện hoặc xử lý trường hợp này theo cấu trúc bài toán.

## 4. Định nghĩa PTAS

Một PTAS (Polynomial-Time Approximation Scheme) là một họ thuật toán \(A_\varepsilon\) sao cho với mọi hằng số \(0<\varepsilon<1\) trong miền được quy định:

1. \(A_\varepsilon\) trả về một nghiệm khả thi.
2. Nghiệm thỏa bảo đảm xấp xỉ tương ứng.
3. Khi \(\varepsilon\) được cố định, thời gian chạy là đa thức theo kích thước đầu vào.

Gọi \(L\) là độ dài mã hóa của đầu vào. Điều kiện thời gian có thể được viết khái quát:

\[
T(L,\varepsilon)\leq L^{c(\varepsilon)}
\]

hoặc:

\[
T(L,\varepsilon)=O\left(L^{g(1/\varepsilon)}\right),
\]

với mỗi \(\varepsilon\) cố định, số mũ \(c(\varepsilon)\) hoặc \(g(1/\varepsilon)\) là một hằng số.

Hằng số và số mũ có thể tăng khi yêu cầu nghiệm chính xác hơn. PTAS không yêu cầu có một số mũ chung cho mọi giá trị \(\varepsilon\).

Cần đọc định nghĩa này theo đúng thứ tự: trước hết chọn \(\varepsilon\) là một hằng số; sau đó xét thời gian khi kích thước đầu vào \(L\) tăng.

## 5. Vì sao “đa thức với epsilon cố định” là điều kiện quan trọng?

Xét một cận thời gian minh họa:

\[
T(n,\varepsilon)=O\left(n^{1/\varepsilon}\right).
\]

Nếu chọn \(\varepsilon=1/2\), ta có:

\[
T(n,1/2)=O(n^2).
\]

Nếu chọn \(\varepsilon=1/5\), ta có:

\[
T(n,1/5)=O(n^5).
\]

Nếu chọn \(\varepsilon=1/10\), ta có:

\[
T(n,1/10)=O(n^{10}).
\]

Với mỗi giá trị \(\varepsilon\) cố định, thời gian vẫn là một đa thức theo \(n\). Tuy nhiên, số mũ tăng rất nhanh khi \(\varepsilon\) giảm.

Điều đó có thể khiến một PTAS khó sử dụng thực tế khi cần độ chính xác cao. Một thuật toán có bảo đảm đa thức về mặt lý thuyết vẫn có thể chạy quá lâu nếu số mũ lớn.

PTAS nói về dạng tăng trưởng theo kích thước đầu vào cho mỗi \(\varepsilon\) cố định. Nó không tự bảo đảm thuật toán nhanh với mọi mức chính xác.

## 6. Khi epsilon giảm theo kích thước đầu vào

Định nghĩa PTAS không cho phép ta tự động thay \(\varepsilon\) bằng một hàm tùy ý của \(n\) rồi vẫn kết luận thời gian đa thức.

Xét tiếp:

\[
T(n,\varepsilon)=n^{1/\varepsilon}.
\]

Nếu chọn:

\[
\varepsilon=\frac1{\log_2 n},
\]

thì số mũ là \(\log_2 n\), và:

\[
T(n,\varepsilon)
=
n^{\log_2 n}
=
2^{(\log_2 n)^2}.
\]

Đây là thời gian quasi-polynomial, không phải đa thức theo \(n\).

Nếu chọn:

\[
\varepsilon=\frac1n,
\]

thì:

\[
T(n,\varepsilon)=n^n,
\]

là thời gian tăng rất nhanh theo kích thước đầu vào.

Vì vậy, phát biểu “PTAS chạy trong thời gian đa thức” phải luôn đi cùng điều kiện “với mỗi \(\varepsilon\) cố định”. Nếu người dùng muốn \(\varepsilon\) tiến về 0 khi dữ liệu lớn lên, cần phân tích lại công thức thời gian cụ thể.

## 7. PTAS không nhất thiết là FPTAS

Sự khác biệt nằm ở cách thời gian phụ thuộc vào tham số độ chính xác.

Một PTAS có thể có thời gian:

\[
T(L,\varepsilon)=L^{O(1/\varepsilon)}.
\]

Với \(\varepsilon\) cố định, đây là đa thức theo \(L\). Nhưng nếu xem \(1/\varepsilon\) là một tham số đầu vào, số mũ của \(L\) phụ thuộc tham số đó.

Một FPTAS yêu cầu thời gian đa thức đồng thời theo kích thước đầu vào và \(1/\varepsilon\):

\[
\boxed{
T(L,\varepsilon)=\operatorname{poly}(L,1/\varepsilon).
}
\]

Ví dụ một cận có dạng:

\[
O\left(\frac{L^3}{\varepsilon^2}\right)
\]

là đa thức theo cả \(L\) và \(1/\varepsilon\).

FPTAS mạnh hơn PTAS. Mọi FPTAS đều là PTAS, nhưng không phải mọi PTAS đều là FPTAS.

## 8. PTAS, EPTAS và FPTAS

Có thể phân biệt ba lớp như sau:

| Lược đồ | Dạng thời gian điển hình | Số mũ theo kích thước đầu vào |
|---|---|---|
| PTAS | \(L^{g(1/\varepsilon)}\) | Có thể phụ thuộc \(\varepsilon\) |
| EPTAS | \(f(1/\varepsilon)L^c\) | Hằng số \(c\) độc lập với \(\varepsilon\) |
| FPTAS | \(\operatorname{poly}(L,1/\varepsilon)\) | Độc lập với \(\varepsilon\), và phụ thuộc \(1/\varepsilon\) theo đa thức |

EPTAS (Efficient PTAS) tách phần phụ thuộc tham số ra thành một hàm \(f(1/\varepsilon)\), còn số mũ của kích thước đầu vào là hằng số không phụ thuộc \(\varepsilon\).

FPTAS (Fully Polynomial-Time Approximation Scheme) yêu cầu cả phần phụ thuộc vào \(1/\varepsilon\) cũng là đa thức.

Quan hệ bao hàm:

\[
\boxed{
\text{FPTAS}\subseteq\text{EPTAS}\subseteq\text{PTAS}.
}
\]

Ví dụ minh họa:

- \(L^{1/\varepsilon}\): dạng PTAS, nhưng không thể kết luận là EPTAS.
- \(2^{1/\varepsilon}L^3\): dạng EPTAS; số mũ của \(L\) cố định, nhưng phụ thuộc độ chính xác theo hàm mũ.
- \(L^3/\varepsilon^2\): dạng FPTAS.

Đây là các dạng thời gian minh họa, không phải khẳng định về một bài toán cụ thể.

## 9. Độ chính xác là một tham số thuật toán

Trong một lược đồ xấp xỉ, \(\varepsilon\) không chỉ là một hằng số xuất hiện trong chứng minh. Nó có thể ảnh hưởng trực tiếp đến:

- Kích thước lưới hoặc bước làm tròn.
- Số mức phân hoạch.
- Số trạng thái quy hoạch động.
- Số cấu hình cần xét.
- Kích thước tập ứng viên.
- Số vòng lặp hoặc số lần tinh chỉnh.
- Bộ nhớ cần để lưu trạng thái.

Ví dụ, nếu một thuật toán chia miền giá trị thành các khoảng có độ rộng tỷ lệ với \(\varepsilon\), giảm \(\varepsilon\) có thể làm số khoảng tăng theo \(1/\varepsilon\).

Nếu thuật toán thử mọi tổ hợp gồm \(O(1/\varepsilon)\) phần tử từ \(n\) ứng viên, số tổ hợp có thể là:

\[
\binom{n}{O(1/\varepsilon)}
\]

và được chặn bởi một biểu thức dạng \(n^{O(1/\varepsilon)}\).

Đây là một cơ chế thường làm số mũ phụ thuộc vào độ chính xác.

## 10. Đọc đúng một cận thời gian có tham số

Khi gặp biểu thức:

\[
T(n,\varepsilon)=O(n^{3+2/\varepsilon}),
\]

không nên rút gọn thành “thời gian đa thức” mà bỏ qua \(\varepsilon\).

Cần diễn giải:

- Với \(\varepsilon=1\), số mũ là 5.
- Với \(\varepsilon=1/2\), số mũ là 7.
- Với \(\varepsilon=1/10\), số mũ là 23.

Mỗi lựa chọn cố định vẫn cho một đa thức, nhưng yêu cầu chính xác hơn làm số mũ tăng.

Một cận dạng:

\[
T(n,\varepsilon)=O(2^{1/\varepsilon}n^3)
\]

có số mũ theo \(n\) không phụ thuộc \(\varepsilon\), nên có dạng EPTAS. Tuy nhiên, phần \(2^{1/\varepsilon}\) có thể rất lớn khi \(\varepsilon\) nhỏ; EPTAS không đồng nghĩa với FPTAS.

Một cận dạng:

\[
T(n,\varepsilon)=O(n^3/\varepsilon^2)
\]

là đa thức theo cả \(n\) và \(1/\varepsilon\), nên có dạng FPTAS.

## 11. Kích thước đầu vào phải được đo bằng độ dài mã hóa

Trong phân tích độ phức tạp, \(n\) đôi khi được dùng để chỉ số phần tử, số đỉnh hoặc số biến. Nhưng với dữ liệu số nguyên, kích thước đầu vào còn phụ thuộc số bit cần để biểu diễn các giá trị.

Gọi \(L\) là tổng độ dài mã hóa của đầu vào. Một thuật toán có thể đa thức theo số phần tử nhưng chưa đa thức theo \(L\) nếu nó lặp theo giá trị số rất lớn.

Khi phân tích PTAS hoặc FPTAS, cần kiểm tra:

- Các số nguyên được mã hóa nhị phân hay unary.
- Phép cộng, nhân và so sánh có xử lý số nguyên lớn hay không.
- Độ dài biểu diễn của \(\varepsilon\).
- Kích thước trạng thái và kết quả trung gian.
- Chi phí tạo và xuất nghiệm.

Định nghĩa FPTAS thường yêu cầu thời gian đa thức theo kích thước mã hóa của thể hiện và theo \(1/\varepsilon\). Đây là bảo đảm mạnh hơn việc chỉ đa thức theo số lượng phần tử.

## 12. Ví dụ: bài toán Knapsack 0/1

Bài toán Knapsack 0/1 có \(n\) vật phẩm, trọng lượng và lợi nhuận là các số nguyên không âm, cùng sức chứa \(W\). Vật phẩm \(i\) có:

- Trọng lượng \(w_i\).
- Lợi nhuận \(p_i\).
- Quyết định chọn hoặc không chọn.

Bài toán yêu cầu chọn tập vật phẩm \(S\) sao cho:

\[
\sum_{i\in S}w_i\leq W
\]

và tối đa hóa:

\[
\sum_{i\in S}p_i.
\]

Quy hoạch động chính xác theo tổng lợi nhuận hoặc trọng lượng có thể là giả đa thức: thời gian phụ thuộc vào giá trị số \(W\) hoặc tổng lợi nhuận, trong khi các giá trị đó có thể rất lớn so với số bit mã hóa.

Knapsack có một FPTAS dựa trên việc co giãn và làm tròn lợi nhuận. Ví dụ này cho thấy tham số \(\varepsilon\) có thể biến một không gian trạng thái phụ thuộc vào giá trị lớn thành một không gian đa thức theo \(n\) và \(1/\varepsilon\).

## 13. Bước đầu của FPTAS Knapsack: loại vật phẩm không thể chọn

Trước hết, bỏ mọi vật phẩm có:

\[
w_i>W,
\]

vì chúng không thể nằm trong bất kỳ nghiệm khả thi nào.

Sau bước lọc, ký hiệu \(n\) tiếp tục chỉ số vật phẩm còn lại; các công thức và vòng lặp DP từ đây dùng số vật phẩm sau lọc.

Gọi:

\[
P_{\max}=\max_i p_i
\]

trên các vật phẩm còn lại.

Nếu không còn vật phẩm khả thi hoặc \(P_{\max}=0\), nghiệm rỗng là tối ưu với lợi nhuận 0 và có thể trả về ngay.

Với trường hợp còn lại, \(P_{\max}\) là lợi nhuận của một vật phẩm khả thi. Vì nghiệm tối ưu có thể chọn vật phẩm đó, ta có:

\[
P_{\max}\leq OPT.
\]

Bất đẳng thức này sẽ được dùng để chứng minh sai số tương đối.

## 14. Co giãn và làm tròn lợi nhuận

Chọn tham số:

\[
\boxed{
K=\frac{\varepsilon P_{\max}}{n}.
}
\]

Với mỗi vật phẩm, định nghĩa lợi nhuận đã co giãn:

\[
\boxed{
\tilde p_i=
\left\lfloor\frac{p_i}{K}\right\rfloor
=
\left\lfloor
\frac{np_i}{\varepsilon P_{\max}}
\right\rfloor.
}
\]

Các lợi nhuận mới là số nguyên nhỏ hơn nhiều so với lợi nhuận ban đầu.

Nếu \(\varepsilon\) được cung cấp dưới dạng phân số, có thể tính biểu thức làm tròn bằng phép chia số nguyên để tránh sai số dấu phẩy động. Chẳng hạn, với \(\varepsilon=a/b\), ta tính \(\left\lfloor np_i b/(aP_{\max})\right\rfloor\).

Vì \(p_i\leq P_{\max}\):

\[
\tilde p_i
\leq
\frac{P_{\max}}{K}
=
\frac n\varepsilon.
\]

Tổng lợi nhuận đã co giãn bị chặn:

\[
\boxed{
\sum_{i=1}^{n}\tilde p_i
\leq
\frac{n^2}{\varepsilon}.
}
\]

Đây là điểm mấu chốt: không gian trạng thái quy hoạch động theo tổng lợi nhuận đã làm tròn chỉ còn đa thức theo \(n\) và \(1/\varepsilon\).

## 15. Quy hoạch động trên lợi nhuận đã co giãn

Định nghĩa:

\[
DP[i,v]
\]

là tổng trọng lượng nhỏ nhất có thể đạt được khi chỉ dùng \(i\) vật phẩm đầu tiên và có tổng lợi nhuận co giãn đúng bằng \(v\).

Khởi tạo:

\[
DP[0,0]=0
\]

và:

\[
DP[0,v]=+\infty
\quad\text{với }v>0.
\]

Với vật phẩm \(i\), ta có hai lựa chọn:

- Không chọn vật phẩm: giữ \(DP[i-1,v]\).
- Chọn vật phẩm: nếu \(v\geq\tilde p_i\), dùng trạng thái \(DP[i-1,v-\tilde p_i]\) rồi cộng trọng lượng \(w_i\).

Truy hồi:

\[
\boxed{
DP[i,v]=
\min\left(
DP[i-1,v],
DP[i-1,v-\tilde p_i]+w_i
\right)
}
\]

với nhánh thứ hai chỉ hợp lệ khi trạng thái trước tồn tại và \(v\geq\tilde p_i\).

Sau khi xử lý mọi vật phẩm, chọn giá trị \(v\) lớn nhất sao cho:

\[
DP[n,v]\leq W.
\]

Trạng thái này cho tập vật phẩm có lợi nhuận co giãn lớn nhất mà vẫn thỏa sức chứa.

## 16. Pseudocode FPTAS cho Knapsack

~~~text
knapsackFPTAS(items, capacity W, epsilon):
    remove every item with weight > W

    if no feasible item remains:
        return empty set

    Pmax = maximum profit among remaining items

    if Pmax == 0:
        return empty set

    K = epsilon * Pmax / n

    for each item i:
        scaledProfit[i] = floor(profit[i] / K)

    Psum = sum(scaledProfit)

    DP[0, 0] = 0
    DP[0, v > 0] = infinity

    for i from 1 to n:
        for v from 0 to Psum:
            DP[i, v] = DP[i - 1, v]

            if v >= scaledProfit[i]:
                candidate =
                    DP[i - 1, v - scaledProfit[i]] + weight[i]

                DP[i, v] = min(DP[i, v], candidate)

    vStar = largest v with DP[n, v] <= W
    reconstruct selected items from DP
    return selected items
~~~

Bảng DP đầy đủ dùng \(O(nP_{\text{sum}})\) bộ nhớ. Có thể dùng hai hàng hoặc một mảng cập nhật theo chiều giảm để giảm bộ nhớ lưu giá trị; khi cần xuất tập vật phẩm, phải lưu thêm thông tin truy vết hoặc dùng một chiến lược dựng lại nghiệm.

## 17. Phân tích thời gian và bộ nhớ

Ta đã có:

\[
P_{\text{sum}}
=
\sum_i\tilde p_i
\leq\frac{n^2}{\varepsilon}.
\]

Mỗi trong \(n\) vật phẩm cập nhật tối đa \(P_{\text{sum}}+1\) trạng thái.

Do đó, số phép chuyển trạng thái là:

\[
O(nP_{\text{sum}})
=
\boxed{O(n^3/\varepsilon)}.
\]

Với bảng DP hai chiều, bộ nhớ là:

\[
O(nP_{\text{sum}})
=
O(n^3/\varepsilon).
\]

Dùng hai hàng DP có thể giảm bộ nhớ giá trị xuống:

\[
O(P_{\text{sum}})
=
O(n^2/\varepsilon),
\]

nhưng cần lưu hoặc tái tạo thông tin để khôi phục tập vật phẩm.

Các phép toán trên trọng lượng và lợi nhuận gốc còn có chi phí phụ thuộc độ dài bit. Nếu \(L\) là kích thước mã hóa của đầu vào, chi phí bit cho mỗi phép cộng hoặc so sánh số nguyên cũng phải được tính. Dù vậy, số trạng thái là đa thức theo \(n\) và \(1/\varepsilon\), còn các số nguyên được xử lý có độ dài bit đa thức theo đầu vào.

Vì thế đây là FPTAS: thời gian là đa thức theo kích thước đầu vào và \(1/\varepsilon\).

## 18. Chứng minh bảo đảm \((1-\varepsilon)\)-xấp xỉ

Gọi \(S^*\) là tập vật phẩm tối ưu, với tổng lợi nhuận:

\[
\sum_{i\in S^*}p_i=OPT.
\]

Với từng vật phẩm:

\[
\tilde p_i
=
\left\lfloor\frac{p_i}{K}\right\rfloor
>
\frac{p_i}{K}-1.
\]

Cộng trên các vật phẩm trong \(S^*\), số vật phẩm không vượt quá \(n\):

\[
\sum_{i\in S^*}\tilde p_i
>
\frac{OPT}{K}-n.
\]

Quy hoạch động tìm tập khả thi có tổng lợi nhuận co giãn ít nhất bằng tập \(S^*\). Gọi \(S\) là tập thuật toán trả về:

\[
\sum_{i\in S}\tilde p_i
\geq
\sum_{i\in S^*}\tilde p_i.
\]

Mặt khác, do làm tròn xuống:

\[
p_i\geq K\tilde p_i.
\]

Suy ra:

\[
\begin{aligned}
\sum_{i\in S}p_i
&\geq K\sum_{i\in S}\tilde p_i\\
&\geq K\sum_{i\in S^*}\tilde p_i\\
&> OPT-nK.
\end{aligned}
\]

Theo cách chọn \(K\):

\[
nK=\varepsilon P_{\max}.
\]

Và vì \(P_{\max}\leq OPT\):

\[
OPT-nK
=
OPT-\varepsilon P_{\max}
\geq
(1-\varepsilon)OPT.
\]

Do đó:

\[
\boxed{
\sum_{i\in S}p_i
\geq(1-\varepsilon)OPT.
}
\]

Thuật toán luôn trả về tập khả thi vì DP chỉ chọn trạng thái có tổng trọng lượng không vượt \(W\). Đồng thời, lợi nhuận đạt ít nhất tỷ lệ \(1-\varepsilon\) của tối ưu. Đây là bảo đảm cần có của FPTAS cho bài toán cực đại hóa Knapsack.

## 19. Ví dụ số về phép co giãn

Giả sử có:

- \(n=5\) vật phẩm khả thi.
- Lợi nhuận lớn nhất \(P_{\max}=100\).
- Độ chính xác yêu cầu \(\varepsilon=0.1\).

Khi đó:

\[
K=\frac{0.1\times100}{5}=2.
\]

Lợi nhuận đã co giãn của một vật phẩm có lợi nhuận 37 là:

\[
\tilde p=\left\lfloor\frac{37}{2}\right\rfloor=18.
\]

Với vật phẩm có lợi nhuận 100:

\[
\tilde p=\left\lfloor\frac{100}{2}\right\rfloor=50.
\]

Mỗi vật phẩm mất ít hơn \(K=2\) đơn vị lợi nhuận khi quy đổi ngược từ giá trị đã làm tròn. Tổng mức mất trên tối đa 5 vật phẩm nhỏ hơn:

\[
nK=5\times2=10.
\]

Vì \(P_{\max}\leq OPT\), tổng mất không vượt \(\varepsilon OPT\). Do đó nghiệm đạt ít nhất 90% tối ưu.

Tổng lợi nhuận co giãn có cận:

\[
P_{\text{sum}}\leq\frac{5^2}{0.1}=250.
\]

Quy hoạch động chỉ cần xét tối đa khoảng 251 giá trị tổng lợi nhuận co giãn, thay vì phụ thuộc vào tổng lợi nhuận gốc có thể rất lớn.

## 20. So sánh một PTAS và một FPTAS

Giả sử hai lược đồ đều trả nghiệm có chất lượng ít nhất \(1-\varepsilon\) so với tối ưu.

Lược đồ A có thời gian:

\[
T_A(n,\varepsilon)=O(n^{2+1/\varepsilon}).
\]

Lược đồ B có thời gian:

\[
T_B(n,\varepsilon)=O(n^3/\varepsilon^2).
\]

Với mọi \(\varepsilon\) cố định, cả hai đều đa thức theo \(n\). Nhưng:

- Lược đồ A có số mũ phụ thuộc \(\varepsilon\), nên chỉ từ cận này có thể kết luận dạng PTAS.
- Lược đồ B đa thức theo cả \(n\) và \(1/\varepsilon\), nên có dạng FPTAS.

Với \(\varepsilon=0.1\):

\[
T_A=O(n^{12}),
\qquad
T_B=O(100n^3).
\]

Các biểu thức bỏ qua hằng số và không đủ để dự đoán thời gian thực tế chính xác, nhưng cho thấy mức độ nhạy khác nhau đối với độ chính xác.

Một FPTAS không nhất thiết luôn chạy nhanh hơn mọi PTAS trên mọi đầu vào; hằng số, bộ nhớ và cấu trúc triển khai vẫn quan trọng. Khác biệt ở đây là bảo đảm dạng tăng trưởng theo tham số.

## 21. Khi nào không nên giảm epsilon quá nhỏ?

Giảm \(\varepsilon\) luôn làm bảo đảm xấp xỉ chặt hơn, nhưng chi phí tính toán có thể tăng mạnh.

Trước khi chọn \(\varepsilon\), nên xem:

- Mức sai số mà ứng dụng thực sự có thể chấp nhận.
- Độ nhạy của quyết định cuối cùng đối với sai số.
- Thời gian tối đa được phép.
- Bộ nhớ sẵn có.
- Kích thước đầu vào dự kiến.
- Dạng phụ thuộc của thuật toán vào \(1/\varepsilon\).
- Sai số do dữ liệu, đo lường hoặc mô hình vốn đã tồn tại.

Nếu dữ liệu đầu vào có sai số lớn hơn nhiều so với \(\varepsilon\), giảm tham số xuống rất nhỏ có thể không tạo giá trị thực tế.

Với PTAS có số mũ phụ thuộc \(\varepsilon\), cần ước lượng thời gian ở giá trị \(\varepsilon\) cụ thể trước khi chạy trên dữ liệu lớn.

Với FPTAS, thời gian đa thức theo \(1/\varepsilon\) vẫn có thể lớn nếu \(1/\varepsilon\) rất lớn. “Fully polynomial” là phân loại tiệm cận, không phải cam kết mọi cấu hình đều nhanh.

## 22. PTAS không tự động có nghĩa là có thể đạt nghiệm chính xác

Một PTAS cho phép chọn \(\varepsilon\) dương tùy ý nhỏ, nhưng thời gian có thể tăng theo số mũ phụ thuộc \(1/\varepsilon\).

Đặt \(\varepsilon=0\) không hợp lệ trong định nghĩa thông thường. Khi \(\varepsilon\) tiến về 0, thời gian có thể tiến đến vô hạn hoặc vượt xa mọi ngân sách tính toán thực tế.

Nếu một bài toán có giá trị mục tiêu nguyên và có khoảng cách giữa các giá trị khả thi đủ lớn, đôi khi một mức xấp xỉ rất chặt có thể buộc thuật toán trả nghiệm tối ưu. Nhưng việc chọn mức đó có thể phụ thuộc vào cận giá trị và độ dài mã hóa, và không tự động tạo ra thuật toán chính xác đa thức.

Không nên suy ra “có PTAS” đồng nghĩa “giải được tối ưu trong thời gian đa thức”.

## 23. Ràng buộc lý thuyết và sự tồn tại của lược đồ

Không phải mọi bài toán tối ưu đều có PTAS hoặc FPTAS.

Khả năng tồn tại lược đồ phụ thuộc cấu trúc bài toán và các giả định độ phức tạp. Một số bài toán có FPTAS, như Knapsack 0/1; một số bài toán có PTAS nhưng không biết FPTAS; một số bài toán không có PTAS trừ khi các lớp độ phức tạp quen thuộc trùng nhau.

Với nhiều bài toán NP-hard mạnh, sự tồn tại của FPTAS thường kéo theo hệ quả rất mạnh như \(P=NP\) dưới các điều kiện chuẩn. Tuy nhiên, phải xét đúng bài toán, miền giá trị và giả định; không thể áp dụng kết luận này cho mọi bài toán NP-hard.

Khi đọc một kết quả nghiên cứu, cần kiểm tra:

- Bài toán là cực đại hóa hay cực tiểu hóa.
- Đầu vào có bị giới hạn đặc biệt không.
- Bảo đảm là nhân hay cộng.
- Lược đồ là xác định hay ngẫu nhiên.
- Thời gian phụ thuộc vào \(n\), độ dài mã hóa hay \(1/\varepsilon\).
- Các giả định lý thuyết được dùng trong định lý.

## 24. Lược đồ xác định và lược đồ ngẫu nhiên

PTAS và FPTAS thường được dùng cho lược đồ xác định, trừ khi tác giả nói rõ có ngẫu nhiên hóa.

Một số thuật ngữ gần gũi:

- **PTAS:** lược đồ xấp xỉ thời gian đa thức.
- **FPTAS:** lược đồ xấp xỉ thời gian đa thức đầy đủ.
- **RPTAS:** lược đồ xấp xỉ thời gian đa thức ngẫu nhiên, thường có bảo đảm thành công với xác suất cao.
- **FPRAS:** lược đồ xấp xỉ ngẫu nhiên thời gian đa thức đầy đủ.

RPTAS thường trả nghiệm khả thi của bài toán tối ưu với bảo đảm xấp xỉ đạt được theo xác suất quy định. FPRAS thường dùng cho bài toán đếm hoặc ước lượng một đại lượng không âm, chẳng hạn số nghiệm; nó không nhất thiết trả về một nghiệm khả thi của bài toán tối ưu.

Với lược đồ ngẫu nhiên, cần nêu xác suất thuật toán trả kết quả thỏa bảo đảm hoặc xác suất sai lệch cho phép. Không nên bỏ qua xác suất thất bại khi so sánh với thuật toán xác định.

Tên gọi và quy ước chính xác có thể khác đôi chút giữa các tài liệu; hãy đọc định nghĩa được dùng trong kết quả cụ thể.

## 25. Quy trình đánh giá một PTAS

Khi đọc hoặc thiết kế một lược đồ xấp xỉ, hãy thực hiện:

1. Xác định mục tiêu cực đại hóa hay cực tiểu hóa.
2. Ghi rõ bảo đảm nhân hoặc sai số cộng.
3. Xác định miền hợp lệ của \(\varepsilon\).
4. Xác định kích thước đầu vào bằng độ dài mã hóa \(L\).
5. Viết thời gian chạy dưới dạng \(T(L,\varepsilon)\).
6. Tìm xem số mũ của \(L\) có phụ thuộc vào \(\varepsilon\) không.
7. Kiểm tra thuật toán là PTAS, EPTAS hay FPTAS.
8. Nếu là FPTAS, xác định bậc đa thức theo \(1/\varepsilon\).
9. Tính số trạng thái hoặc số cấu hình phụ thuộc độ chính xác.
10. Tính bộ nhớ và kích thước các số trung gian.
11. Kiểm tra trường hợp \(OPT=0\) hoặc giá trị mục tiêu âm nếu bài toán cho phép.
12. Kiểm tra nghiệm trả về có thực sự khả thi không.
13. Ước lượng thời gian tại các giá trị \(\varepsilon\) thực tế.
14. So sánh chất lượng nghiệm với OPT trên trace nhỏ hoặc bộ kiểm thử có thể giải chính xác.
15. Ghi rõ mọi giả định về dữ liệu, số học và xác suất.

## 26. Những lỗi thường gặp

- **Nói PTAS là đa thức đồng đều theo \(n\) và \(1/\varepsilon\).** Điều đó là yêu cầu của FPTAS, không phải PTAS tổng quát.
- **Bỏ qua sự phụ thuộc của số mũ vào \(\varepsilon\).** Một cận \(n^{1/\varepsilon}\) có thể rất lớn khi \(\varepsilon\) nhỏ.
- **Thay \(\varepsilon\) bằng \(1/n\) rồi vẫn kết luận đa thức.** Định nghĩa PTAS chỉ bảo đảm đa thức với \(\varepsilon\) cố định.
- **Nhầm sai số cộng với sai số tương đối.** Hai bảo đảm có ý nghĩa khác nhau khi OPT thay đổi độ lớn.
- **Chỉ trả giá trị mục tiêu mà không tạo nghiệm khả thi.** Lược đồ xấp xỉ phải trả lời bài toán tối ưu với một nghiệm hợp lệ.
- **Bỏ qua trường hợp OPT bằng 0.** Tỷ lệ xấp xỉ cần quy ước hoặc xử lý riêng.
- **Chỉ đếm số phần tử mà bỏ qua độ dài bit.** Các số nguyên lớn có thể làm tăng chi phí số học.
- **Gọi một heuristic là PTAS.** Cần có bảo đảm xấp xỉ được chứng minh cho mọi thể hiện thuộc phạm vi định nghĩa.
- **Cho rằng EPTAS và FPTAS giống nhau.** EPTAS cho phép hàm bất kỳ \(f(1/\varepsilon)\); FPTAS yêu cầu đa thức theo \(1/\varepsilon\).
- **Dùng cận thời gian cho một \(\varepsilon\) mà không nói rõ.** Phải ghi mức chính xác đang được yêu cầu.
- **Bỏ qua bộ nhớ.** Một thuật toán có thời gian đa thức vẫn có thể cần quá nhiều trạng thái hoặc bộ nhớ.
- **Quên xác suất thành công của lược đồ ngẫu nhiên.** RPTAS và FPRAS cần ghi rõ bảo đảm xác suất.

## 27. Tự kiểm tra

### Câu 1

PTAS bảo đảm điều gì về thời gian chạy?

**Đáp án:** Với mỗi \(\varepsilon>0\) cố định, thời gian chạy là đa thức theo kích thước đầu vào. Số mũ của đa thức có thể phụ thuộc vào \(\varepsilon\).

### Câu 2

Với cận \(T(n,\varepsilon)=O(n^{1/\varepsilon})\), nếu \(\varepsilon=0.1\), số mũ của \(n\) là bao nhiêu?

**Đáp án:** \(1/\varepsilon=10\), nên cận là \(O(n^{10})\).

### Câu 3

Vì sao một PTAS có thời gian \(n^{1/\varepsilon}\) không tự động bảo đảm đa thức nếu \(\varepsilon=1/\log n\)?

**Đáp án:** Khi thay tham số, số mũ trở thành \(\log n\), tạo thời gian \(n^{\log n}\), là quasi-polynomial chứ không phải đa thức.

### Câu 4

FPTAS khác PTAS ở điểm nào?

**Đáp án:** FPTAS có thời gian đa thức đồng thời theo kích thước mã hóa đầu vào và \(1/\varepsilon\). PTAS chỉ yêu cầu đa thức theo kích thước đầu vào khi \(\varepsilon\) cố định.

### Câu 5

Trong FPTAS Knapsack, vì sao đặt \(K=\varepsilon P_{\max}/n\)?

**Đáp án:** Mỗi vật phẩm mất ít hơn \(K\) lợi nhuận do làm tròn xuống. Một nghiệm có tối đa \(n\) vật phẩm nên tổng mất nhỏ hơn \(nK=\varepsilon P_{\max}\leq\varepsilon OPT\), tạo bảo đảm \((1-\varepsilon)\)-xấp xỉ.

### Câu 6

Một thuật toán có thời gian \(2^{1/\varepsilon}n^3\) thuộc dạng lược đồ nào theo cận đã cho?

**Đáp án:** Đây là dạng EPTAS vì số mũ của \(n\) là hằng số 3, còn phụ thuộc vào \(1/\varepsilon\) nằm trong hàm \(2^{1/\varepsilon}\). Cận này không phải FPTAS vì phần phụ thuộc độ chính xác là hàm mũ.

## Kết luận

PTAS cho phép điều chỉnh chất lượng nghiệm bằng tham số \(\varepsilon\), nhưng chỉ bảo đảm thời gian đa thức theo kích thước đầu vào khi \(\varepsilon\) được giữ cố định. Số mũ của đa thức có thể tăng khi yêu cầu độ chính xác cao hơn; vì vậy, nếu \(\varepsilon\) giảm theo kích thước đầu vào, thời gian có thể trở thành quasi-polynomial hoặc lớn hơn. EPTAS giữ số mũ của kích thước đầu vào độc lập với \(\varepsilon\), còn FPTAS yêu cầu thời gian đa thức cả theo kích thước mã hóa và \(1/\varepsilon\). FPTAS Knapsack minh họa cách làm tròn lợi nhuận để giới hạn số trạng thái ở \(O(n^2/\varepsilon)\), tạo thời gian \(O(n^3/\varepsilon)\) cho quy hoạch động và bảo đảm giá trị ít nhất \((1-\varepsilon)OPT\). Khi đánh giá một lược đồ, cần đọc đầy đủ bảo đảm xấp xỉ, dạng phụ thuộc tham số, độ dài mã hóa, bộ nhớ và chi phí số học; nhãn “đa thức” một mình chưa đủ để dự đoán hiệu năng thực tế.
