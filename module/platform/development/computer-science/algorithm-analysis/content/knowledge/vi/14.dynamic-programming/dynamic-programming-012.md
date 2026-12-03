# Bài toán ba lô và dấu hiệu độ phức tạp giả đa thức

Bài toán ba lô 0/1 là ví dụ kinh điển cho thấy một thuật toán quy hoạch động có thể chạy trong thời gian đa thức theo giá trị số của tham số, nhưng vẫn không phải là thuật toán đa thức theo kích thước biểu diễn đầu vào. Với \(n\) món đồ và sức chứa \(W\), cách quy hoạch động quen thuộc cần \(O(nW)\) thao tác. Nếu \(W\) được nhập dưới dạng nhị phân, số bit để biểu diễn \(W\) chỉ là khoảng \(\log_2 W\). Vì vậy, \(O(nW)\) có thể tăng theo hàm mũ của số bit đầu vào.

Kiểu thời gian này được gọi là **giả đa thức** (pseudo-polynomial). Để nhận diện đúng, ta cần hiểu trạng thái quy hoạch động, cách chuyển trạng thái, cách nén bảng nhớ và sự khác nhau giữa giá trị số với độ dài biểu diễn của giá trị đó.

## 1. Phát biểu bài toán ba lô 0/1

Có \(n\) món đồ. Giả sử trọng lượng, giá trị và sức chứa đều là các số nguyên; mỗi món \(i\) có:

- Trọng lượng \(w_i\), với \(w_i>0\).
- Giá trị \(v_i\), thường giả sử \(v_i\geq0\).

Ba lô có sức chứa tối đa \(W\). Mỗi món chỉ được chọn một lần hoặc không chọn. Mục tiêu là chọn một tập món có tổng trọng lượng không vượt quá \(W\), sao cho tổng giá trị lớn nhất.

Gọi \(x_i\in\{0,1\}\) cho biết có chọn món \(i\) hay không. Bài toán là:

\[
\max \sum_{i=1}^{n}v_i x_i
\]

với ràng buộc:

\[
\sum_{i=1}^{n}w_i x_i\leq W,\qquad x_i\in\{0,1\}
\]

Ví dụ, có ba món:

| Món | Trọng lượng | Giá trị |
|---|---:|---:|
| 1 | 2 | 3 |
| 2 | 3 | 4 |
| 3 | 4 | 5 |

Nếu sức chứa \(W=6\), có thể chọn món 1 và món 3, tổng trọng lượng bằng 6 và tổng giá trị bằng 8. Đây là phương án tối ưu.

Điểm quan trọng của biến thể 0/1 là mỗi món chỉ được dùng tối đa một lần. Nếu một món có thể được lấy nhiều lần, ta đang giải bài toán ba lô không giới hạn (unbounded knapsack), với cách cập nhật quy hoạch động khác.

## 2. Xây dựng trạng thái quy hoạch động

Ta xử lý các món theo thứ tự \(1,2,\ldots,n\). Định nghĩa:

\[
DP[i][c]
=\text{giá trị lớn nhất có thể đạt được khi xét }i
\text{ món đầu và sức chứa là }c
\]

Ở đây \(0\leq i\leq n\) và \(0\leq c\leq W\). Sức chứa là giới hạn trên; ba lô không cần được lấp đầy.

### Trường hợp cơ sở

Khi chưa xét món nào, giá trị tốt nhất luôn bằng 0:

\[
DP[0][c]=0\qquad(0\leq c\leq W)
\]

Khi sức chứa bằng 0 và trọng lượng các món dương, không thể chọn món nào:

\[
DP[i][0]=0\qquad(0\leq i\leq n)
\]

### Công thức chuyển trạng thái

Xét món thứ \(i\), có trọng lượng \(w_i\) và giá trị \(v_i\). Có hai lựa chọn:

1. Không chọn món \(i\): giá trị tốt nhất là \(DP[i-1][c]\).
2. Chọn món \(i\), nếu \(w_i\leq c\): còn sức chứa \(c-w_i\), giá trị là \(DP[i-1][c-w_i]+v_i\).

Do đó:

\[
DP[i][c]=
\begin{cases}
DP[i-1][c], & c<w_i\\[4pt]
\max\left(DP[i-1][c],DP[i-1][c-w_i]+v_i\right),
& c\geq w_i
\end{cases}
\]

Điểm then chốt là cả hai lựa chọn đều tham chiếu hàng \(i-1\). Khi chọn món \(i\), phần còn lại chỉ được tạo từ \(i-1\) món trước đó, nên món hiện tại không thể bị dùng lần thứ hai.

Kết quả cuối cùng là:

\[
DP[n][W]
\]

## 3. Ví dụ lập bảng từng bước

Với ba món ở phần đầu và sức chứa \(W=6\), bảng ghi giá trị tối ưu cho từng sức chứa từ 0 đến 6.

| Số món đã xét | \(c=0\) | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Chưa xét món nào | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Chỉ xét món 1 \((w=2,v=3)\) | 0 | 0 | 3 | 3 | 3 | 3 | 3 |
| Xét món 1 và 2 \((w=3,v=4)\) | 0 | 0 | 3 | 4 | 4 | 7 | 7 |
| Xét cả ba món | 0 | 0 | 3 | 4 | 5 | 7 | 8 |

Ở sức chứa 6, kết quả là 8. Ta đạt được bằng cách chọn món 1 và món 3: \(2+4=6\) đơn vị trọng lượng, \(3+5=8\) đơn vị giá trị.

Bảng cũng cho thấy \(DP[i][c]\) là giá trị tốt nhất với sức chứa **tối đa** \(c\), chứ không phải bắt buộc dùng đúng \(c\) đơn vị trọng lượng. Vì vậy, các ô có sức chứa lớn hơn trọng lượng của phương án tối ưu có thể giữ nguyên giá trị.

## 4. Cài đặt quy hoạch động hai chiều

Một cách cài đặt trực tiếp theo công thức là:

    function knapsack_01(weights, values, n, W):
        dp = array(n + 1, W + 1, fill = 0)

        for i = 1 to n:
            for c = 0 to W:
                dp[i][c] = dp[i - 1][c]

                if weights[i] <= c:
                    take = dp[i - 1][c - weights[i]] + values[i]
                    dp[i][c] = max(dp[i][c], take)

        return dp[n][W]

Có \((n+1)(W+1)\) trạng thái. Mỗi trạng thái chỉ thực hiện một số phép toán hằng số, nên:

\[
T(n,W)=O(nW)
\]

Bảng có \((n+1)(W+1)\) ô, do đó bộ nhớ là:

\[
S(n,W)=O(nW)
\]

Đây là số phép toán số học theo mô hình mỗi phép cộng, so sánh và truy cập bảng có chi phí hằng số. Nếu giá trị \(v_i\) có số bit rất lớn, chi phí thao tác trên số nguyên lớn cần được tính thêm trong mô hình bit.

## 5. Nén bộ nhớ xuống O(W)

Mỗi hàng \(i\) chỉ phụ thuộc hàng \(i-1\). Vì vậy, nếu chỉ cần giá trị tối ưu, ta không phải lưu toàn bộ bảng hai chiều. Có thể dùng một mảng một chiều:

    function knapsack_01_optimized(weights, values, n, W):
        dp = array(W + 1, fill = 0)

        for i = 1 to n:
            for c = W down to weights[i]:
                take = dp[c - weights[i]] + values[i]
                dp[c] = max(dp[c], take)

        return dp[W]

Không gian được giảm còn:

\[
S(n,W)=O(W)
\]

Thời gian vẫn là:

\[
T(n,W)=O(nW)
\]

### Vì sao phải duyệt sức chứa giảm dần?

Trong bài toán 0/1, mỗi món chỉ được dùng một lần. Khi đang xử lý món \(i\), ta muốn trạng thái ở sức chứa \(c-w_i\) vẫn là kết quả của các món trước đó, tức trạng thái trước khi món \(i\) được xét.

Khi duyệt \(c\) từ lớn xuống nhỏ, vị trí \(c-w_i\) nhỏ hơn \(c\) và chưa được cập nhật ở vòng lặp hiện tại. Vì thế phép chuyển chỉ dùng trạng thái của các món trước, đúng với công thức hai chiều.

Nếu duyệt tăng dần, trạng thái ở sức chứa nhỏ hơn có thể đã chứa kết quả vừa dùng món \(i\). Khi đó thuật toán có thể lấy món \(i\) nhiều lần, biến bài toán thành một dạng ba lô không giới hạn.

### Lưu ý về việc truy vết các món được chọn

Mảng một chiều đủ để tính giá trị tối ưu, nhưng không tự lưu lại toàn bộ quyết định tại từng trạng thái. Nếu cần xuất danh sách món đã chọn, có thể:

- Lưu thêm thông tin quyết định hoặc bảng truy vết, thường cần thêm \(O(nW)\) bộ nhớ.
- Dùng kỹ thuật chia để trị hoặc tính lại một số trạng thái để khôi phục lựa chọn, tùy yêu cầu bộ nhớ và thời gian.

Không nên khẳng định rằng nén bảng luôn giữ nguyên khả năng truy vết mà không có chi phí bổ sung.

## 6. Phân biệt 0/1 knapsack và unbounded knapsack

Hai biến thể có công thức gần giống nhau nhưng thứ tự cập nhật một chiều khác nhau.

| Biến thể | Mỗi món được dùng | Hướng duyệt sức chứa | Lý do |
|---|---|---|---|
| 0/1 knapsack | Tối đa một lần | Giảm dần | Ngăn trạng thái hiện tại dùng lại món đang xét |
| Unbounded knapsack | Có thể nhiều lần | Tăng dần | Cho phép dùng kết quả vừa cập nhật để lấy thêm cùng món |

Với unbounded knapsack, nếu \(dp[c]\) là giá trị tốt nhất ở sức chứa tối đa \(c\), một cách cập nhật là:

    for each item i:
        for c = weights[i] to W:
            dp[c] = max(dp[c], dp[c - weights[i]] + values[i])

Ở đây duyệt tăng dần có chủ đích: trạng thái ở sức chứa nhỏ hơn có thể đã dùng món \(i\), và việc dùng lại trạng thái đó cho phép chọn thêm món cùng loại. Không được đổi hướng duyệt mà không xem lại ý nghĩa trạng thái và công thức chuyển.

## 7. Vì sao O(nW) là giả đa thức?

Độ phức tạp \(O(nW)\) là đa thức theo hai giá trị số \(n\) và \(W\). Nhưng thuật toán thường nhận \(W\) dưới dạng số nhị phân. Số bit cần để biểu diễn một số nguyên không âm \(W\) là:

\[
L_W=\lfloor\log_2 W\rfloor+1
\]

với \(W\geq1\). Vì thế:

\[
W=\Theta(2^{L_W})
\]

Một thuật toán mất \(O(nW)\) thời gian có thể mất thời gian tăng theo hàm mũ của số bit dùng để biểu diễn sức chứa.

Đây là khác biệt giữa:

- **Giá trị số:** độ lớn của \(W\), quyết định số cột của bảng quy hoạch động.
- **Kích thước biểu diễn:** số bit cần để ghi \(W\), quyết định một phần độ dài đầu vào theo mô hình bit.

Một thuật toán có thời gian đa thức theo giá trị số nhưng không nhất thiết đa thức theo số bit đầu vào được gọi là giả đa thức.

## 8. Ví dụ sức chứa lớn nhưng biểu diễn ngắn

Giả sử sức chứa là:

\[
W=2^{30}
\]

Giá trị này chỉ cần 31 bit để biểu diễn ở dạng nhị phân. Tuy nhiên, bảng quy hoạch động có hơn một tỷ mức sức chứa cho mỗi hàng món đồ. Nếu có \(n=1.000\) món, số trạng thái theo mô hình \(nW\) xấp xỉ:

\[
1.000\cdot2^{30}\approx1{,}07\times10^{12}
\]

trạng thái. Đây là khối lượng quá lớn đối với nhiều hệ thống, dù phần biểu diễn của \(W\) rất ngắn.

Nếu \(W\) được mã hóa bằng unary, tức ghi một ký hiệu cho mỗi đơn vị sức chứa, độ dài biểu diễn sẽ tỷ lệ với \(W\). Khi đó thuật toán \(O(nW)\) là đa thức theo độ dài biểu diễn unary. Trong đầu vào nhị phân thông thường, nó chỉ là giả đa thức.

## 9. Đa thức theo giá trị không đồng nghĩa đa thức theo đầu vào

Một thuật toán chạy trong \(O(nW)\) có thể được gọi là đa thức theo \(n\) và \(W\), nhưng thuật ngữ “thời gian đa thức” trong phân tích độ phức tạp thường nói đến đa thức theo tổng số bit của đầu vào.

Ví dụ, nếu \(W\) có \(m\) bit thì \(W\) có thể lớn đến gần \(2^m\). Khi đó:

\[
O(nW)=O(n2^m)
\]

không bị chặn bởi một đa thức theo \(m\). Do đó, không thể dùng riêng kết quả \(O(nW)\) để nói bài toán được giải trong thời gian đa thức theo kích thước đầu vào nhị phân.

Sự khác biệt này giải thích vì sao một bài toán có thuật toán giả đa thức vẫn có thể khó về mặt độ phức tạp tính toán. Với bài toán ba lô 0/1, phiên bản quyết định tiêu chuẩn là NP-đầy đủ yếu (weakly NP-complete); thuật toán quy hoạch động giả đa thức phù hợp với đặc điểm “yếu” đó. Cần phân biệt nhận xét này với kết luận rằng mọi bài toán NP-đầy đủ đều có thuật toán giả đa thức.

## 10. Nhận diện một thuật toán giả đa thức

Khi xem xét một thuật toán, hãy kiểm tra:

1. Thuật toán có dùng một giá trị số như sức chứa, tổng tiền, tổng trọng lượng hoặc mục tiêu tổng làm kích thước bảng không?
2. Số trạng thái có tỷ lệ với chính giá trị số đó hay không?
3. Giá trị số được mã hóa nhị phân hay unary?
4. Độ dài biểu diễn của tham số là \(\log W\) hay \(W\)?
5. Khi viết độ phức tạp theo số bit đầu vào, thuật toán có còn là đa thức không?

Một dấu hiệu phổ biến là bảng DP có chỉ số từ 0 đến một giá trị số \(W\), \(S\) hoặc \(C\). Nếu số trạng thái tăng tuyến tính theo giá trị đó trong khi giá trị chỉ cần số bit logarit để biểu diễn, cần kiểm tra khả năng đây là thuật toán giả đa thức.

Không phải mọi bảng có \(W\) cột đều tự động là giả đa thức. Nếu \(W\) được bảo đảm là đa thức theo độ dài đầu vào bởi ràng buộc của bài toán, thời gian có thể vẫn là đa thức. Phân loại phải dựa trên cách tham số được mã hóa và các ràng buộc đầu vào.

## 11. Một quy hoạch động khác theo tổng giá trị

Có thể xây dựng DP theo tổng giá trị thay vì sức chứa. Gọi:

\[
V_{\mathrm{sum}}=\sum_{i=1}^{n}v_i
\]

Định nghĩa:

\[
DP[x]=\text{trọng lượng nhỏ nhất cần để đạt tổng giá trị }x
\]

Khởi tạo \(DP[0]=0\), các giá trị khác là vô cùng. Khi xét món \((w_i,v_i)\), cập nhật:

\[
DP_{\mathrm{new}}[x]
=\min\left(DP_{\mathrm{old}}[x],
DP_{\mathrm{old}}[x-v_i]+w_i\right)
\]

với điều kiện \(x\geq v_i\). Sau khi xử lý mọi món, đáp án là giá trị \(x\) lớn nhất thỏa \(DP[x]\leq W\).

Nếu dùng bảng hai chiều, thời gian là:

\[
O(nV_{\mathrm{sum}})
\]

và có thể nén bộ nhớ xuống \(O(V_{\mathrm{sum}})\) bằng cách duyệt tổng giá trị giảm dần trong bài toán 0/1.

Cách này có lợi khi tổng giá trị nhỏ hơn sức chứa. Tuy nhiên, nếu \(V_{\mathrm{sum}}\) được mã hóa bằng nhị phân và có thể rất lớn so với số bit biểu diễn, thuật toán vẫn là giả đa thức. Đổi trục DP không tự động biến thuật toán thành đa thức theo kích thước đầu vào.

## 12. So sánh hai cách lập bảng

| Cách lập DP | Trạng thái chính | Thời gian | Bộ nhớ một chiều | Khi có lợi |
|---|---|---:|---:|---|
| Theo sức chứa | Trọng lượng tối đa \(W\) | \(O(nW)\) | \(O(W)\) | \(W\) tương đối nhỏ |
| Theo tổng giá trị | \(V_{\mathrm{sum}}\) | \(O(nV_{\mathrm{sum}})\) | \(O(V_{\mathrm{sum}})\) | Tổng giá trị tương đối nhỏ |

Có thể chọn cách lập bảng có miền trạng thái nhỏ hơn trong hai cách, nhưng cần tính đúng cả chi phí số học và bộ nhớ. Nếu cả \(W\) và \(V_{\mathrm{sum}}\) đều rất lớn, hai cách đều có thể không khả thi.

## 13. Liên hệ với bài toán tổng tập con

Bài toán tổng tập con (Subset Sum) hỏi có tồn tại một tập con các số nguyên dương \(a_1,\ldots,a_n\) có tổng đúng bằng mục tiêu \(S\) hay không.

Định nghĩa \(DP[i][s]\) là liệu có thể tạo tổng \(s\) bằng cách chọn trong \(i\) phần tử đầu tiên. Đặt \(DP[0][0]=\text{true}\) và \(DP[0][s]=\text{false}\) khi \(s>0\). Công thức:

\[
DP[i][s]
=DP[i-1][s]\lor DP[i-1][s-a_i]
\]

trong đó nhánh thứ hai chỉ được xét nếu \(s\geq a_i\). Bảng có \(O(nS)\) trạng thái và có thể nén xuống \(O(S)\) bộ nhớ bằng cách duyệt \(s\) giảm dần.

Đây cũng là thuật toán giả đa thức: thời gian đa thức theo giá trị mục tiêu \(S\), nhưng \(S\) có thể lớn theo hàm mũ so với số bit dùng để biểu diễn nó.

## 14. Khi nào DP giả đa thức vẫn hữu ích?

Giả đa thức không có nghĩa là vô dụng. Thuật toán \(O(nW)\) có thể rất thực tế khi:

- Sức chứa \(W\) nhỏ hoặc vừa.
- Dữ liệu có giới hạn nghiệp vụ rõ ràng, chẳng hạn tổng ngân sách hoặc tải tối đa không lớn.
- Cần nghiệm tối ưu chính xác và số trạng thái có thể lưu trong bộ nhớ.
- Các trọng lượng có thể được chuẩn hóa bằng ước chung để giảm kích thước bảng. Nếu \(g\) là ước chung của mọi trọng lượng, chia từng \(w_i\) cho \(g\) và thay sức chứa bằng \(\lfloor W/g\rfloor\); cách đổi này giữ nguyên các tập món khả thi.

Trước khi triển khai, có thể kiểm tra:

- Tổng số ô \(n(W+1)\) có vừa ngân sách bộ nhớ không?
- Số lần cập nhật có nằm trong giới hạn thời gian không?
- Có thể chia các trọng lượng cho ước chung \(g\) và thay sức chứa bằng \(\lfloor W/g\rfloor\) để giảm kích thước bảng mà không đổi tập phương án khả thi không?
- Có thể dùng DP theo tổng giá trị hoặc một mô hình trạng thái khác nhỏ hơn không?
- Có cần nghiệm chính xác, hay một nghiệm gần tối ưu là đủ?

Nếu cần xấp xỉ, bài toán ba lô có các thuật toán xấp xỉ thời gian đa thức hoàn toàn (FPTAS) dựa trên việc co giãn giá trị. Chúng cho phép điều khiển sai số tương đối bằng tham số \(\varepsilon\), đổi lại không bảo đảm nghiệm tối ưu tuyệt đối. Việc chọn thuật toán chính xác hay xấp xỉ phụ thuộc yêu cầu của ứng dụng.

## 15. Những lỗi thường gặp

**Gọi \(O(nW)\) là thời gian đa thức theo kích thước đầu vào nhị phân.** Đây là đa thức theo giá trị số \(W\), nhưng có thể là hàm mũ theo số bit biểu diễn \(W\).

**Nhầm sức chứa tối đa với trọng lượng phải dùng đúng.** Trạng thái \(DP[i][c]\) thường biểu diễn sức chứa không vượt quá \(c\), nên phương án không cần lấp đầy ba lô.

**Duyệt sức chứa tăng dần trong 0/1 knapsack.** Cách này có thể dùng lại cùng món nhiều lần. Với mảng một chiều, phải duyệt giảm dần.

**Dùng hướng duyệt giảm dần cho unbounded knapsack.** Điều này có thể ngăn việc dùng một món nhiều lần, làm sai biến thể bài toán.

**Cho rằng memoization hoặc nén bộ nhớ làm giảm thời gian giả đa thức thành đa thức theo số bit.** Nén bảng giảm không gian, không thay đổi số lượng trạng thái \(O(nW)\).

**Bỏ qua chi phí của giá trị lớn.** Nếu giá trị \(v_i\) có rất nhiều bit, phép cộng và so sánh số nguyên không còn nhất thiết có chi phí hằng số trong mô hình bit.

**Đổi sang DP theo tổng giá trị rồi kết luận đã hết giả đa thức.** \(V_{\mathrm{sum}}\) cũng là một giá trị số có thể lớn theo hàm mũ so với độ dài biểu diễn.

## 16. Quy trình phân tích bài toán ba lô

Khi gặp bài toán ba lô hoặc một DP có tham số số học lớn, hãy thực hiện:

1. **Xác định biến thể:** mỗi món dùng một lần, nhiều lần hay có số lượng giới hạn?
2. **Định nghĩa trạng thái:** ghi rõ số món đã xét, sức chứa hoặc tổng giá trị đang theo dõi.
3. **Viết trường hợp cơ sở và chuyển trạng thái:** bảo đảm mỗi món được dùng đúng số lần cho phép.
4. **Đếm số trạng thái:** chẳng hạn \((n+1)(W+1)\).
5. **Đếm chi phí mỗi trạng thái:** số phép chuyển, so sánh và phép toán số học.
6. **Phân tích bộ nhớ:** bảng hai chiều, mảng một chiều và phần truy vết nếu cần.
7. **Đo kích thước biểu diễn:** số bit của \(W\), trọng lượng và giá trị.
8. **Phân loại thời gian:** đa thức theo độ dài đầu vào hay giả đa thức theo giá trị số?
9. **Xem xét cách lập bảng khác:** theo sức chứa hoặc tổng giá trị.
10. **Đối chiếu giới hạn thực tế:** số trạng thái, thời gian, bộ nhớ và yêu cầu nghiệm chính xác.

## 17. Bài tập tự kiểm tra

**Bài 1.** Bài toán ba lô 0/1 có \(n\) món và sức chứa \(W\). Bảng DP hai chiều có bao nhiêu trạng thái?

Đáp án: \((n+1)(W+1)=O(nW)\) trạng thái.

**Bài 2.** Vì sao thời gian \(O(nW)\) được gọi là giả đa thức khi \(W\) nhập ở dạng nhị phân?

Đáp án: Vì \(W\) cần khoảng \(\log_2 W\) bit để biểu diễn, trong khi thuật toán có thời gian tuyến tính theo giá trị \(W\). Giá trị \(W\) có thể tăng theo hàm mũ của số bit.

**Bài 3.** Trong 0/1 knapsack dùng mảng một chiều, vì sao duyệt sức chứa từ lớn xuống nhỏ?

Đáp án: Để trạng thái \(dp[c-w_i]\) chưa bị cập nhật bởi món hiện tại, nhờ đó mỗi món chỉ được dùng tối đa một lần.

**Bài 4.** Nếu tổng giá trị \(V_{\mathrm{sum}}\) nhỏ hơn \(W\), cách lập DP theo tổng giá trị có thể có lợi thế gì?

Đáp án: Bảng có \(O(nV_{\mathrm{sum}})\) trạng thái thay vì \(O(nW)\), nên có thể giảm thời gian và bộ nhớ. Cách này vẫn có thể là giả đa thức theo giá trị số.

**Bài 5.** Nén bảng từ \(O(nW)\) xuống \(O(W)\) có làm thời gian \(O(nW)\) trở thành đa thức theo số bit của \(W\) không?

Đáp án: Không. Nén bảng chỉ giảm bộ nhớ; số lượt cập nhật theo sức chứa vẫn là \(O(nW)\).

## 18. Kết luận

Bài toán ba lô 0/1 có thuật toán quy hoạch động thời gian \(O(nW)\), với \(O(nW)\) bộ nhớ cho bảng hai chiều hoặc \(O(W)\) khi nén còn một chiều. Khi nén bảng, phải duyệt sức chứa giảm dần để bảo đảm mỗi món chỉ được chọn một lần.

Thuật toán này là giả đa thức nếu sức chứa \(W\) được biểu diễn bằng nhị phân: thời gian phụ thuộc vào giá trị \(W\), trong khi độ dài biểu diễn chỉ phụ thuộc vào \(\log W\). Muốn đánh giá đúng độ phức tạp, cần phân biệt giá trị số với số bit đầu vào, đếm số trạng thái thực tế và kiểm tra giới hạn tài nguyên trước khi chọn cách lập bảng.
