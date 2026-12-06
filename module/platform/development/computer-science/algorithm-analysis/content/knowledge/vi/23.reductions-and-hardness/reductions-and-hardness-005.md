# Phân biệt thuật toán đa thức, giả đa thức và hàm mũ

Khi đánh giá độ phức tạp của một thuật toán, ta phải đo thời gian theo **độ dài biểu diễn của đầu vào**, không chỉ theo giá trị số mà đầu vào chứa. Sự phân biệt này đặc biệt quan trọng với các bài toán có số nguyên lớn như ba lô, tổng tập con, lập lịch hoặc phân hoạch.

Một thuật toán có thời gian \(O(nW)\), trong đó \(n\) là số vật và \(W\) là sức chứa ba lô, thường được gọi là **giả đa thức** (pseudo-polynomial). Nó đa thức theo giá trị số \(W\), nhưng nếu \(W\) được mã hóa nhị phân thì đầu vào chỉ cần \(\Theta(\log W)\) bit để biểu diễn \(W\). Vì vậy \(O(nW)\) có thể tăng theo hàm mũ của độ dài phần biểu diễn sức chứa.

Ngược lại, một thuật toán có thời gian \(O(L^c)\), với \(L\) là tổng số bit của đầu vào và \(c\) là hằng số, là thuật toán đa thức theo kích thước đầu vào. Thuật toán vét cạn \(O(2^n)\) thường là hàm mũ theo số phần tử \(n\), và do \(n\) cũng bị chặn bởi độ dài đầu vào, nó là thuật toán hàm mũ theo kích thước đầu vào trong mô hình mã hóa thông thường.

Bài học này phân biệt ba loại thời gian, giải thích ảnh hưởng của mã hóa nhị phân và đơn phân, phân tích quy hoạch động cho ba lô và tổng tập con, so sánh với vét cạn và meet-in-the-middle, rồi liên hệ với độ khó yếu/mạnh và thuật toán xấp xỉ. Mục tiêu là đọc đúng một biểu thức thời gian và xác định nó đa thức theo đại lượng nào.

Bài học thuộc chương **Quy dẫn và độ khó** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Khi phân loại thuật toán, cần nêu rõ mô hình tính toán, độ dài mã hóa đầu vào, tham số số học và loại bảo đảm đang xét. Không có ghi chú bổ sung cho bài học này.

## 1. Độ dài đầu vào mới là thước đo chuẩn

Giả sử đầu vào chứa \(n\) số nguyên:

\[
a_1,a_2,\ldots,a_n.
\]

Nếu các số được mã hóa nhị phân, số bit cần để biểu diễn một số không âm \(a_i\) là:

\[
\Theta(\log(a_i+1)).
\]

Bỏ qua dấu phân cách và một số chi tiết mã hóa, tổng độ dài đầu vào có dạng:

\[
L=\Theta\left(
n+\sum_{i=1}^{n}\log(a_i+1)
\right).
\]

Do đó, \(L\) phụ thuộc vào số lượng số và số bit của từng số, chứ không tỷ lệ với tổng giá trị số học của chúng.

### 1.1. Một số lớn có thể có biểu diễn ngắn

Ví dụ:

\[
W=1\,000\,000\,000.
\]

Giá trị này gần một tỷ, nhưng biểu diễn nhị phân chỉ cần khoảng 30 bit. Một thuật toán thực hiện \(W\) bước không thể được gọi là đa thức theo số bit của \(W\), vì số bước gần một tỷ trong khi độ dài biểu diễn chỉ khoảng 30.

Tương tự, số:

\[
W=2^b
\]

có biểu diễn nhị phân với \(b+1\) bit, nhưng một vòng lặp chạy \(W\) lần thực hiện \(2^b\) bước. Thời gian đó là hàm mũ theo \(b\).

### 1.2. Mã hóa nhị phân và mã hóa đơn phân

Có hai cách biểu diễn một số nguyên dương \(W\):

- **Nhị phân:** dùng \(\Theta(\log W)\) bit.
- **Đơn phân (unary):** dùng \(W\) ký hiệu, tức \(\Theta(W)\) bit.

Ví dụ với \(W=8\):

~~~text
Binary: 1000
Unary:  11111111
~~~

Một thuật toán có thời gian \(O(nW)\):

- Có thể là giả đa thức khi \(W\) được mã hóa nhị phân.
- Trở thành đa thức theo độ dài đầu vào nếu \(W\) được mã hóa đơn phân, vì độ dài mã hóa đã ít nhất tỷ lệ với \(W\).

Đây là lý do giả đa thức thường được mô tả là đa thức theo giá trị số của các tham số nguyên, thay vì đa thức theo số bit dùng để mã hóa chúng.

### 1.3. Vì sao phải ghi rõ tham số?

Giả sử hai thuật toán có thời gian:

\[
T_1(n,W)=O(nW)
\]

và:

\[
T_2(n,W)=O(n^3).
\]

Không thể kết luận thuật toán thứ nhất đa thức chỉ vì biểu thức \(nW\) có hai biến và mỗi biến xuất hiện với số mũ cố định. Nếu \(W\) có thể lớn theo hàm mũ của độ dài biểu diễn, thuật toán thứ nhất không đa thức theo kích thước đầu vào nhị phân.

Muốn phân loại đúng, phải thay các tham số số học bằng quan hệ với độ dài mã hóa.

## 2. Thuật toán đa thức (polynomial-time)

Một thuật toán có thời gian đa thức theo độ dài đầu vào \(L\) nếu tồn tại hằng số \(c\) sao cho:

\[
T(L)=O(L^c).
\]

Các ví dụ quen thuộc:

\[
O(L),\quad O(L\log L),\quad O(L^2),\quad O(L^3),\quad O(L^{10}).
\]

Mọi số mũ đều phải là hằng số độc lập với đầu vào.

### 2.1. Đa thức theo số phần tử chưa chắc là đa thức theo đầu vào

Nếu mỗi phần tử là một số nguyên có thể rất lớn, một thuật toán \(O(n^2)\) với số phép toán số học đơn vị có thể chưa mô tả đầy đủ chi phí bit.

Trong mô hình bit, cộng hai số \(b\) bit thường cần \(O(b)\) thao tác bit; nhân số lớn có chi phí phụ thuộc thuật toán nhân. Vì vậy cần phân biệt:

- Số phép toán số học trên số nguyên.
- Chi phí bit để thực hiện các phép toán.
- Độ dài biểu diễn của dữ liệu trung gian.

Trong word-RAM, một phép toán trên từ có \(w\) bit có thể được tính \(O(1)\), nhưng các số phải vừa trong số từ được phép. Khi số lớn hơn một word, cần tính số từ hoặc chi phí bit.

### 2.2. Đa thức theo nhiều tham số

Một thuật toán có thời gian:

\[
O(n^2W^3)
\]

là đa thức theo \(n\) và giá trị số \(W\). Nhưng nếu \(W\) được mã hóa nhị phân, đây vẫn có thể là thời gian giả đa thức.

Để gọi thuật toán đa thức theo đầu vào, phải chứng minh:

\[
n^2W^3\le L^c
\]

với một hằng số \(c\) trên mọi đầu vào hợp lệ của mô hình. Nếu không có quan hệ như vậy, không thể kết luận đa thức.

### 2.3. Ví dụ thuật toán đa thức

Tìm phần tử lớn nhất trong \(n\) số nguyên cần \(n-1\) phép so sánh:

\[
T(n)=O(n).
\]

Nếu việc so sánh hai số có độ dài tối đa \(b\) bit tốn \(O(b)\) thao tác bit, tổng chi phí bit có thể là \(O(nb)\). Với \(L=\Omega(nb)\) trong trường hợp biểu diễn có độ dài tương đương, đây vẫn là thời gian đa thức theo \(L\).

Sắp xếp bằng merge sort cần \(O(n\log n)\) phép so sánh và di chuyển phần tử trong mô hình chi phí phần tử cố định. Nếu khóa có độ dài biến đổi, chi phí so sánh phải được tính thêm theo số bit.

## 3. Thuật toán giả đa thức (pseudo-polynomial)

Một thuật toán giả đa thức có thời gian đa thức theo số lượng phần tử và **giá trị số** của các tham số nguyên, nhưng không nhất thiết đa thức theo số bit dùng để mã hóa các tham số đó.

Một dạng điển hình:

\[
T(n,W)=O(nW^c)
\]

với \(c\) là hằng số, trong đó \(W\) là giá trị số nguyên được mã hóa nhị phân.

Từ “giả” không có nghĩa thuật toán sai hoặc không hữu ích. Nó chỉ nhấn mạnh rằng tính đa thức được đo theo đại lượng số học, không phải độ dài biểu diễn chuẩn.

### 3.1. Vì sao thời gian giả đa thức có thể là hàm mũ?

Nếu \(W\) được mã hóa bằng \(b\) bit thì:

\[
W<2^b.
\]

Một thuật toán \(O(nW)\) có thể cần:

\[
O(n2^b)
\]

bước trong trường hợp \(W\) gần \(2^b\). Đây là hàm mũ theo \(b\), dù biểu thức ban đầu tuyến tính theo \(W\).

### 3.2. Khi nào giả đa thức trở thành đa thức?

Nếu có giới hạn:

\[
W\le L^d
\]

với \(d\) là hằng số, thì:

\[
O(nW^c)=O(nL^{dc})
\]

là đa thức theo \(L\), miễn \(n\le L\).

Điều này thường xảy ra khi các giá trị số bị chặn bởi một đa thức theo số phần tử. Khi đó thuật toán giả đa thức cũng là đa thức trên lớp đầu vào bị giới hạn đó.

### 3.3. Giả đa thức không phải một loại hàm duy nhất

Một thuật toán có thể phụ thuộc vào nhiều đại lượng số:

\[
T(n,W,V)=O(nWV).
\]

Nó là giả đa thức nếu thời gian là đa thức theo các giá trị số \(W,V\) và số lượng phần tử, nhưng không được bảo đảm đa thức theo độ dài bit của \(W,V\).

Cũng có thuật toán phụ thuộc vào tổng giá trị:

\[
\Sigma=\sum_{i=1}^{n}a_i.
\]

Thời gian \(O(n\Sigma)\) là giả đa thức theo các giá trị đầu vào nếu \(\Sigma\) có thể lớn theo hàm mũ của độ dài mã hóa.

## 4. Thuật toán hàm mũ (exponential-time)

Một thuật toán có thời gian hàm mũ theo tham số \(n\) nếu thời gian tăng như:

\[
T(n)=2^{\Theta(n)}
\]

hoặc tổng quát hơn:

\[
T(n)=c^n
\]

với \(c>1\) là hằng số.

Ví dụ:

- \(2^n\).
- \(3^n\).
- \(1.5^n\).
- \(2^{n/2}\).

Các thuật toán này thường xuất hiện khi duyệt mọi tập con, mọi cách gán hoặc mọi thứ tự của \(n\) đối tượng.

### 4.1. Vét cạn tập con

Một tập có \(n\) phần tử có \(2^n\) tập con. Nếu kiểm tra từng tập con với chi phí đa thức, tổng thời gian thường là:

\[
O(2^n\operatorname{poly}(L)).
\]

Đây là thuật toán hàm mũ theo số phần tử.

### 4.2. Hàm mũ theo độ dài đầu vào

Nếu \(n\le L\), thuật toán \(2^n\) là hàm mũ theo \(L\) trong trường hợp xấu nhất. Tuy nhiên, trong các bài toán số học, cần kiểm tra tham số đang nằm trong số mũ.

Ví dụ:

\[
2^{\log W}=W.
\]

Biểu thức này là hàm mũ theo \(\log W\), nhưng chỉ tuyến tính theo giá trị \(W\). Nếu \(\log W\) là độ dài mã hóa nhị phân, thì \(W\) là hàm mũ theo độ dài đầu vào. Một biểu thức có thể được gọi là hàm mũ theo một tham số và giả đa thức theo cách đo khác.

### 4.3. Không phải mọi thuật toán chậm đều là hàm mũ

Các lớp tăng trưởng cần phân biệt:

| Dạng thời gian | Phân loại điển hình theo \(n\) |
|---|---|
| \(O(n^2)\) | Đa thức |
| \(O(n^5)\) | Đa thức |
| \(O(n^{\log n})\) | Siêu đa thức, không phải hàm mũ \(c^n\) cố định |
| \(O(2^{\sqrt n})\) | Dưới hàm mũ theo \(n\), nhưng siêu đa thức |
| \(O(2^n)\) | Hàm mũ |
| \(O(n!)\) | Siêu hàm mũ |

Không nên gom mọi thời gian không đa thức vào cùng một nhóm “hàm mũ”. Có các mức trung gian như \(n^{\log n}\) hoặc \(2^{\sqrt n}\).

## 5. Bảng phân biệt ba loại

| Loại thuật toán | Đa thức theo đại lượng nào? | Ví dụ | Có thể là hàm mũ theo độ dài bit? |
|---|---|---|---|
| Đa thức | Độ dài mã hóa đầu vào \(L\) | \(O(L^3)\) | Không, theo định nghĩa |
| Giả đa thức | Số lượng phần tử và giá trị số của tham số | \(O(nW)\) | Có |
| Hàm mũ | Một tham số kích thước xuất hiện trong số mũ | \(O(2^n)\) | Có, nếu tham số liên hệ tuyến tính với \(L\) |

### 5.1. Cùng một biểu thức, cách phân loại phụ thuộc mã hóa

Xét thuật toán chạy \(O(nW)\).

- Nếu \(W\) được mã hóa đơn phân, độ dài đầu vào chứa \(\Theta(W)\) ký hiệu; thuật toán có thể là đa thức theo đầu vào.
- Nếu \(W\) được mã hóa nhị phân, độ dài chỉ chứa \(\Theta(\log W)\) bit; thuật toán là giả đa thức và có thể là hàm mũ theo phần mã hóa \(W\).
- Nếu bài toán bảo đảm \(W\le n^3\), thuật toán là đa thức trên lớp đầu vào đó.

Không nên phân loại một biểu thức mà không nêu cách mã hóa và giới hạn tham số.

## 6. Ví dụ trọng tâm: bài toán ba lô 0/1

Có \(n\) vật. Vật thứ \(i\) có:

- Trọng lượng \(w_i\), là số nguyên dương.
- Giá trị \(v_i\), là số nguyên không âm.

Ba lô có sức chứa \(W\). Mỗi vật được chọn tối đa một lần. Mục tiêu là chọn tập vật có tổng trọng lượng không vượt \(W\) và tổng giá trị lớn nhất.

### 6.1. Quy hoạch động theo sức chứa

Đặt:

\[
DP[i][c]
\]

là giá trị lớn nhất có thể đạt được khi xét \(i\) vật đầu tiên với sức chứa tối đa \(c\).

Cơ sở:

\[
DP[0][c]=0.
\]

Với vật thứ \(i\):

\[
DP[i][c]=
\begin{cases}
DP[i-1][c],&w_i>c,\\
\max(DP[i-1][c],DP[i-1][c-w_i]+v_i),&w_i\le c.
\end{cases}
\]

Có \((n+1)(W+1)\) trạng thái, mỗi trạng thái tính trong thời gian hằng số theo mô hình số học đơn vị:

\[
T(n,W)=O(nW).
\]

Bộ nhớ bảng đầy đủ là:

\[
S(n,W)=O(nW).
\]

### 6.2. Tối ưu bộ nhớ xuống một chiều

Ta chỉ cần hàng \(i-1\) để tính hàng \(i\), nên có thể dùng một mảng:

~~~text
KNAPSACK_01(weights, values, W):
    dp[0..W] = 0

    for i = 1 to n:
        for c = W downto weights[i]:
            dp[c] = max(
                dp[c],
                dp[c - weights[i]] + values[i]
            )

    return dp[W]
~~~

Duyệt \(c\) giảm dần để mỗi vật chỉ được dùng một lần. Nếu duyệt tăng dần, một vật có thể bị dùng nhiều lần trong cùng lượt, tương ứng với biến thể ba lô không giới hạn.

Độ phức tạp:

\[
T(n,W)=O(nW),
\qquad
S(n,W)=O(W).
\]

Thuật toán này vẫn giả đa thức khi \(W\) được mã hóa nhị phân.

### 6.3. Vì sao \(O(nW)\) không nhất thiết là đa thức?

Giả sử sức chứa:

\[
W=2^b-1.
\]

Độ dài biểu diễn nhị phân của \(W\) là \(b\) bit. Thuật toán có thời gian:

\[
O(n2^b).
\]

Nếu \(n\) và \(b\) là các đại lượng tỷ lệ với độ dài đầu vào, thời gian có thể tăng theo hàm mũ của số bit.

Đây là ví dụ kinh điển về thuật toán giả đa thức: số trạng thái phụ thuộc vào giá trị số của sức chứa, không chỉ số bit để biểu diễn nó.

### 6.4. Khi nào thuật toán này thực tế?

Quy hoạch động \(O(nW)\) có thể rất hiệu quả khi:

- \(W\) vừa phải.
- \(W\) bị chặn bởi một đa thức nhỏ theo \(n\).
- Giới hạn thời gian và bộ nhớ cho phép lưu \(W+1\) trạng thái.
- Các trọng lượng là số nguyên không âm.

Nó có thể không khả thi khi \(W\) rất lớn, dù số vật \(n\) không nhiều.

## 7. Ví dụ thứ hai: tổng tập con (Subset Sum)

Cho các số nguyên dương:

\[
a_1,a_2,\ldots,a_n
\]

và mục tiêu \(T\). Hỏi có tập con nào có tổng đúng bằng \(T\) không?

### 7.1. Quy hoạch động

Đặt:

\[
DP[i][s]=
\begin{cases}
\text{true},&\text{nếu có tập con của }i\text{ số đầu có tổng }s,\\
\text{false},&\text{nếu không.}
\end{cases}
\]

Cơ sở:

\[
DP[0][0]=\text{true},
\qquad
DP[0][s]=\text{false}\quad(s>0).
\]

Công thức:

\[
DP[i][s]
=
DP[i-1][s]
\lor
\left(s\ge a_i\land DP[i-1][s-a_i]\right).
\]

Có \(O(nT)\) trạng thái, nên:

\[
T(n,T)=O(nT).
\]

Bộ nhớ có thể tối ưu xuống \(O(T)\) bằng cách cập nhật tổng giảm dần.

### 7.2. Cập nhật một chiều

~~~text
SUBSET_SUM(A, T):
    reachable[0..T] = false
    reachable[0] = true

    for x in A:
        for s = T downto x:
            reachable[s] =
                reachable[s] OR reachable[s - x]

    return reachable[T]
~~~

Duyệt giảm dần bảo đảm mỗi phần tử chỉ được dùng một lần. Nếu duyệt tăng dần, phần tử hiện tại có thể được tái sử dụng trong cùng vòng lặp.

Thuật toán có thời gian giả đa thức \(O(nT)\) và bộ nhớ \(O(T)\).

### 7.3. Tổng mục tiêu được mã hóa nhị phân

Nếu \(T\) có \(b\) bit, \(T\) có thể gần \(2^b\). Khi đó \(O(nT)\) có thể là hàm mũ theo \(b\).

Một biểu thức tuyến tính theo \(T\) không đồng nghĩa tuyến tính theo độ dài biểu diễn của \(T\).

## 8. Vét cạn và meet-in-the-middle

Quy hoạch động giả đa thức không phải lựa chọn duy nhất cho ba lô hoặc tổng tập con.

### 8.1. Vét cạn tất cả tập con

Với \(n\) phần tử, có \(2^n\) tập con. Ta có thể duyệt từng tập, tính tổng và kiểm tra điều kiện.

~~~text
SUBSET_SUM_BRUTE_FORCE(A, T):
    for each subset S of A:
        if sum(S) == T:
            return true

    return false
~~~

Thời gian thường là:

\[
O(2^n\operatorname{poly}(L)),
\]

với bộ nhớ có thể là \(O(n)\) nếu duyệt theo DFS và không lưu tất cả tập con.

Đây là thời gian hàm mũ theo số phần tử.

### 8.2. Meet-in-the-middle

Chia \(n\) phần tử thành hai nửa, mỗi nửa khoảng \(n/2\) phần tử.

1. Sinh tất cả tổng tập con của nửa thứ nhất.
2. Sinh tất cả tổng tập con của nửa thứ hai.
3. Sắp xếp một danh sách tổng.
4. Với mỗi tổng ở danh sách thứ nhất, tìm tổng bù cần thiết ở danh sách thứ hai.

Số tập con mỗi nửa là khoảng:

\[
2^{n/2}.
\]

Thời gian và bộ nhớ điển hình:

\[
T(n)=O(2^{n/2}\operatorname{poly}(n)),
\qquad
S(n)=O(2^{n/2}).
\]

Đây vẫn là thuật toán hàm mũ theo \(n\), nhưng nhanh hơn vét cạn \(2^n\) về số mũ.

### 8.3. So sánh ba cách giải

| Phương pháp | Thời gian điển hình | Bộ nhớ phụ | Phân loại |
|---|---:|---:|---|
| Vét cạn | \(O(2^n\operatorname{poly}(L))\) | \(O(n)\) với DFS | Hàm mũ theo \(n\) |
| Meet-in-the-middle | \(O(2^{n/2}\operatorname{poly}(n))\) | \(O(2^{n/2})\) | Hàm mũ theo \(n\) |
| DP theo mục tiêu \(T\) | \(O(nT)\) | \(O(T)\) | Giả đa thức theo \(T\) |

Không có một phương pháp luôn tốt nhất. Nếu \(n\) nhỏ nhưng \(T\) rất lớn, meet-in-the-middle có thể tốt hơn DP. Nếu \(T\) vừa phải, DP thường phù hợp.

## 9. Độ khó yếu và độ khó mạnh

Sự tồn tại của thuật toán giả đa thức liên hệ với cách phân loại NP-hard của các bài toán số học.

### 9.1. NP-hard yếu (weakly NP-hard)

Một bài toán số học được gọi là NP-hard yếu trong cách dùng phổ biến nếu:

- Bài toán là NP-hard khi các số được mã hóa nhị phân.
- Có thuật toán giả đa thức cho biến thể chính xác tương ứng.

Ví dụ điển hình:

- Subset Sum.
- Knapsack 0/1 ở dạng quyết định hoặc tối ưu phù hợp.

Quy hoạch động \(O(nT)\) hoặc \(O(nW)\) là thuật toán giả đa thức. Nó không chứng minh bài toán có thuật toán đa thức theo mã hóa nhị phân, vì \(T,W\) có thể lớn theo hàm mũ của số bit.

### 9.2. NP-hard mạnh (strongly NP-hard)

Một bài toán là NP-hard mạnh nếu độ khó vẫn tồn tại ngay cả khi các giá trị số bị chặn bởi một đa thức theo số phần tử, theo định nghĩa và phiên bản bài toán đang xét.

Một cách diễn giải thường dùng: bài toán vẫn NP-hard khi các số được mã hóa đơn phân.

Ví dụ kinh điển là 3-Partition. Bài toán vẫn NP-hard mạnh dưới các ràng buộc số học chuẩn của nó.

### 9.3. Vì sao phân biệt này quan trọng?

Nếu một bài toán có thuật toán giả đa thức và các số bị chặn đa thức theo \(n\), thuật toán đó trở thành đa thức theo đầu vào. Vì thế, với các bài toán NP-hard mạnh, sự tồn tại của thuật toán giả đa thức tổng quát sẽ dẫn đến hệ quả mạnh như \(P=NP\) trong các mô hình chuẩn.

Ngược lại, một bài toán NP-hard yếu có thể có DP giả đa thức nhưng vẫn không có thuật toán đa thức theo mã hóa nhị phân nếu \(P\ne NP\).

### 9.4. Không suy luận quá mức

Các thuật ngữ weakly và strongly NP-hard có định nghĩa kỹ thuật phụ thuộc lớp bài toán và cách mã hóa. Không nên kết luận một bài toán là NP-hard yếu chỉ vì đã tìm thấy một thuật toán giả đa thức cho một biến thể khác; cần bảo đảm đó là cùng bài toán, cùng yêu cầu chính xác và cùng miền đầu vào.

## 10. Đa thức, giả đa thức và mạnh/ yếu: mối liên hệ

| Khái niệm | Câu hỏi chính |
|---|---|
| Polynomial-time | Thời gian có đa thức theo số bit của đầu vào không? |
| Pseudo-polynomial-time | Thời gian có đa thức theo giá trị số của các tham số nguyên không? |
| Weakly NP-hard | Bài toán NP-hard nhưng có thuật toán giả đa thức theo cách phân loại chuẩn |
| Strongly NP-hard | Độ khó vẫn còn khi giá trị số bị chặn đa thức hoặc mã hóa đơn phân theo biến thể chuẩn |
| Exponential-time | Thời gian có tăng theo hàm mũ của tham số kích thước đang xét không? |

### 10.1. Một sơ đồ suy luận

Với một bài toán số học:

~~~text
Có thuật toán O(n^c * W^d)?
        |
        v
W có bị chặn bởi poly(L)?
        |
   +----+----+
   |         |
  Có       Không
   |         |
   v         v
Polynomial  Pseudo-polynomial
            theo W
                 |
                 v
        Có thể exponential
        theo bit-length log W
~~~

Sơ đồ này giúp phân loại thuật toán, nhưng không thay thế việc xác định chính xác \(L\), \(n\), \(W\) và các giới hạn đầu vào.

## 11. Thuật toán xấp xỉ và FPTAS

Khi bài toán NP-hard có thuật toán giả đa thức, đôi khi có thể xây dựng thuật toán xấp xỉ chạy đa thức theo kích thước đầu vào và độ chính xác yêu cầu.

Một **FPTAS** (fully polynomial-time approximation scheme) là họ thuật toán nhận tham số \(\varepsilon>0\), trả nghiệm có chất lượng gần tối ưu theo một bảo đảm xấp xỉ, với thời gian đa thức theo kích thước đầu vào và \(1/\varepsilon\).

Với bài toán tối đa hóa, một bảo đảm thường có dạng:

\[
\text{value(solution)}
\ge
(1-\varepsilon)\operatorname{OPT}.
\]

Với bài toán tối thiểu hóa, dạng thường gặp là:

\[
\text{value(solution)}
\le
(1+\varepsilon)\operatorname{OPT}.
\]

Cần kiểm tra định nghĩa cụ thể của bài toán và hệ số xấp xỉ.

### 11.1. FPTAS cho knapsack

Bài toán knapsack 0/1 có FPTAS dựa trên việc co giãn hoặc làm tròn giá trị để giảm số trạng thái cần xét. Thay vì giải chính xác với toàn bộ giá trị, thuật toán tạo một bài toán đã được làm tròn sao cho nghiệm thu được có chất lượng ít nhất \(1-\varepsilon\) lần tối ưu.

Điểm cần phân biệt:

- DP giả đa thức cho nghiệm chính xác phụ thuộc vào \(W\) hoặc tổng giá trị.
- FPTAS cho nghiệm gần tối ưu, với thời gian đa thức theo \(n\) và \(1/\varepsilon\).
- FPTAS không chứng minh bài toán chính xác thuộc P.

### 11.2. Xấp xỉ không phải lời giải chính xác

Nếu ứng dụng yêu cầu nghiệm tối ưu tuyệt đối, một FPTAS không thay thế được thuật toán chính xác. Nếu sai số nhỏ được chấp nhận, nó có thể là lựa chọn thực tế hơn so với DP giả đa thức trên các số rất lớn.

## 12. Phân biệt giả đa thức với thuật toán tham số

Trong phân tích tham số, đầu vào có kích thước \(L\) và một tham số \(k\). Thuật toán fixed-parameter tractable (FPT) có thời gian:

\[
T(L,k)=f(k)L^c,
\]

trong đó \(c\) là hằng số không phụ thuộc \(k\).

Hàm \(f(k)\) có thể là hàm mũ, ví dụ \(2^k\). Thuật toán vẫn là FPT vì phần phụ thuộc kích thước đầu vào \(L\) có số mũ cố định.

### 12.1. FPT không đồng nghĩa giả đa thức

- Giả đa thức phụ thuộc vào giá trị số của các tham số nguyên, như \(W\).
- FPT phụ thuộc vào một tham số cấu trúc \(k\), với thời gian \(f(k)L^c\).
- Một tham số số học có thể được dùng làm tham số FPT, nhưng khi đó phải phân tích đúng định nghĩa FPT và quan hệ giữa \(k\), giá trị số và độ dài mã hóa.

Ví dụ, \(O(2^kL^3)\) là FPT theo \(k\). Nếu \(k=\log W\), biểu thức trở thành \(O(WL^3)\), có thể là giả đa thức theo \(W\). Cách phân loại phụ thuộc tham số nào được chọn và cách nó được mã hóa.

### 12.2. XP

Một thuật toán XP có dạng:

\[
T(L,k)=L^{f(k)}.
\]

Với mỗi giá trị cố định của \(k\), thời gian là đa thức theo \(L\), nhưng số mũ phụ thuộc \(k\). Đây không phải dạng FPT tổng quát vì FPT yêu cầu số mũ của \(L\) là hằng số độc lập với \(k\).

Không nên gọi \(L^k\) là FPT chỉ vì \(k\) nhỏ trong một số thử nghiệm.

## 13. Cách đọc một biểu thức độ phức tạp

Khi gặp một biểu thức thời gian, hãy thực hiện các bước sau:

1. Xác định độ dài mã hóa \(L\).
2. Liệt kê số phần tử \(n\) và các giá trị số \(W,T,V,\Sigma\).
3. Xác định các số được mã hóa nhị phân hay đơn phân.
4. Viết lại giá trị số theo số bit, ví dụ \(W<2^{b_W}\).
5. Thay quan hệ đó vào biểu thức thời gian.
6. Kiểm tra có tồn tại số mũ hằng số theo \(L\) hay không.
7. Ghi rõ thời gian đo bằng phép toán số học, word-RAM hay bit-complexity.
8. Nếu thuật toán xấp xỉ, ghi thêm bảo đảm sai số.
9. Nếu có tham số \(k\), kiểm tra có phải dạng FPT hoặc XP không.
10. Kết luận đa thức, giả đa thức, hàm mũ hoặc siêu đa thức theo đúng tham số.

### 13.1. Ví dụ phân loại

| Thời gian | Điều kiện | Nhận xét |
|---|---|---|
| \(O(n^2)\) | \(n\le L\) | Đa thức theo \(L\) |
| \(O(nW)\) | \(W\) nhị phân, không bị chặn đa thức | Giả đa thức; có thể hàm mũ theo \(\log W\) |
| \(O(nW)\) | \(W\le n^3\) | Đa thức trên lớp đầu vào bị giới hạn |
| \(O(n2^n)\) | \(n\) là số phần tử | Hàm mũ theo \(n\) |
| \(O(2^{n/2})\) | \(n\) là số phần tử | Hàm mũ, nhưng meet-in-the-middle cải thiện số mũ |
| \(O(2^kL^3)\) | \(k\) là tham số | FPT theo \(k\) |
| \(O(L^k)\) | \(k\) là tham số | XP, chưa chắc FPT |
| \(O(n^3+W^2)\) | \(W\) nhị phân | Có thành phần giả đa thức |

## 14. Mã hóa đầu vào có thể thay đổi độ phức tạp

Một bài toán có thể dễ hơn hoặc khó hơn khi thay đổi cách biểu diễn số.

### 14.1. Mã hóa đơn phân

Nếu một số \(W\) được biểu diễn bằng \(W\) ký hiệu, thuật toán \(O(W)\) là tuyến tính theo phần biểu diễn đó.

Nhưng mã hóa đơn phân không phải cách biểu diễn thông dụng cho số nguyên lớn vì rất tốn không gian. Nó hữu ích trong lý thuyết để phân biệt độ khó yếu và mạnh.

### 14.2. Mã hóa nhị phân

Mã hóa nhị phân biểu diễn số lớn gọn hơn. Đây là lý do các bài toán số học có thể NP-hard khi số được mã hóa nhị phân, dù có thuật toán giả đa thức.

### 14.3. Ràng buộc giá trị nhỏ

Nếu đề bài cam kết:

\[
W\le n^c
\]

với \(c\) cố định, thì thuật toán \(O(nW)\) chạy trong:

\[
O(n^{c+1}),
\]

là đa thức theo \(n\).

Do đó, hai phiên bản cùng tên của một bài toán có thể có độ phức tạp khác nhau nếu một phiên bản giới hạn giá trị số.

## 15. Chi phí bộ nhớ của thuật toán giả đa thức

Thuật toán giả đa thức thường cũng dùng bộ nhớ phụ thuộc giá trị số.

Ví dụ DP knapsack:

- Bảng hai chiều: \(O(nW)\) ô.
- Bảng một chiều: \(O(W)\) ô.

Nếu mỗi ô lưu một giá trị có \(b_v\) bit, bộ nhớ bit có thể là \(O(Wb_v)\), chưa kể chỉ số và cấu trúc phụ.

Một bảng có \(W+1\) phần tử không có nghĩa chỉ tốn \(O(\log W)\) bit. Số ô là \(W+1\), mỗi ô cần ít nhất một số bit để biểu diễn trạng thái.

Khi \(W\) được mã hóa nhị phân, bộ nhớ \(O(W)\) cũng có thể là hàm mũ theo độ dài biểu diễn của \(W\).

## 16. Những nhầm lẫn cần tránh

- **Nhìn thấy số mũ hằng và kết luận đa thức.** \(O(nW)\) không đa thức theo đầu vào nhị phân nếu \(W\) có thể lớn theo hàm mũ của số bit.
- **Đo theo giá trị thay vì độ dài mã hóa.** Phân loại thời gian chuẩn dùng độ dài biểu diễn đầu vào.
- **Gọi thuật toán giả đa thức là thuật toán đa thức.** Cần nêu rõ tham số số học và cách mã hóa.
- **Cho rằng giả đa thức luôn là hàm mũ.** Nó có thể là đa thức nếu các giá trị số bị chặn đa thức hoặc được mã hóa đơn phân.
- **Gộp mọi thời gian siêu đa thức thành hàm mũ.** \(n^{\log n}\) và \(2^{\sqrt n}\) không phải \(c^n\) với hằng số \(c>1\).
- **Nhầm \(O(2^{n/2})\) với đa thức.** Nó vẫn là hàm mũ theo \(n\), dù nhanh hơn \(2^n\).
- **Bỏ qua chi phí bit của số lớn.** Một phép cộng số nguyên không luôn là \(O(1)\) trong bit model.
- **Nhầm DP chính xác với FPTAS.** FPTAS trả nghiệm xấp xỉ theo bảo đảm, không nhất thiết tối ưu tuyệt đối.
- **Nhầm weakly NP-hard với strongly NP-hard.** Hai khái niệm mô tả độ khó dưới các ràng buộc mã hóa và giới hạn số khác nhau.
- **Suy ra bài toán thuộc P từ một DP giả đa thức.** Điều này chỉ đúng khi giá trị số được chặn đa thức theo độ dài đầu vào.
- **Nhầm FPT với XP.** FPT có số mũ của \(L\) cố định; XP cho phép số mũ phụ thuộc tham số.
- **Bỏ qua bộ nhớ.** DP giả đa thức có thể có bảng quá lớn ngay cả khi thời gian tính từng trạng thái đơn giản.
- **So sánh thuật toán trên các lớp đầu vào khác nhau.** Một thuật toán có thể đa thức khi \(W\) nhỏ nhưng không có bảo đảm đó trên đầu vào tổng quát.

## 17. Bài tập tự kiểm tra

1. Độ dài biểu diễn nhị phân của số nguyên dương \(W\) có bậc bao nhiêu?
2. Vì sao thuật toán \(O(nW)\) có thể không đa thức theo kích thước đầu vào?
3. Phân biệt mã hóa nhị phân và đơn phân.
4. Khi nào thuật toán \(O(nW)\) trở thành đa thức theo \(n\)?
5. Một thuật toán \(O(2^n)\) thuộc loại nào nếu \(n\) là số phần tử đầu vào?
6. \(O(n^{\log n})\) có phải thời gian đa thức không?
7. Vì sao \(O(2^{n/2})\) vẫn là hàm mũ?
8. Nêu công thức quy hoạch động knapsack theo sức chứa.
9. Vì sao vòng lặp cập nhật knapsack 0/1 phải duyệt sức chứa giảm dần?
10. Độ phức tạp thời gian và bộ nhớ của DP knapsack một chiều là gì?
11. Nêu công thức DP cho Subset Sum.
12. Vì sao DP Subset Sum \(O(nT)\) là giả đa thức khi \(T\) mã hóa nhị phân?
13. Meet-in-the-middle giảm số mũ của vét cạn như thế nào?
14. Phân biệt weakly NP-hard và strongly NP-hard.
15. Vì sao một bài toán NP-hard mạnh thường không có thuật toán giả đa thức tổng quát nếu \(P\ne NP\), theo các định nghĩa chuẩn?
16. FPTAS khác DP chính xác ở điểm nào?
17. Phân biệt FPT và XP.
18. Vì sao phải tính chi phí bit của phép toán trên số nguyên lớn?
19. Nếu \(W\le n^4\), thuật toán \(O(nW)\) có phân loại gì theo \(n\)?
20. Nếu \(W=2^b\), thời gian \(O(nW)\) được viết theo \(b\) như thế nào?

**Đáp án gợi ý**

1. \(\Theta(\log W)\) bit.
2. Vì \(W\) có thể lớn theo hàm mũ của số bit dùng để biểu diễn nó.
3. Nhị phân dùng \(\Theta(\log W)\) bit; đơn phân dùng \(\Theta(W)\) ký hiệu.
4. Khi \(W\) bị chặn bởi một đa thức theo \(n\) hoặc theo độ dài đầu vào.
5. Hàm mũ theo \(n\).
6. Không; đây là thời gian siêu đa thức.
7. Vì \(2^{n/2}=(\sqrt2)^n\), với cơ số lớn hơn 1.
8. \(DP[i][c]=\max(DP[i-1][c],DP[i-1][c-w_i]+v_i)\) khi \(w_i\le c\), nếu không giữ giá trị cũ.
9. Để không dùng cùng một vật nhiều lần trong một lượt cập nhật.
10. \(O(nW)\) thời gian, \(O(W)\) bộ nhớ phụ.
11. \(DP[i][s]=DP[i-1][s]\lor DP[i-1][s-a_i]\) khi \(s\ge a_i\), cùng các trạng thái cơ sở.
12. Vì \(T\) có thể gần \(2^b\) dù chỉ cần \(b\) bit để biểu diễn.
13. Chia thành hai nửa và liệt kê khoảng \(2^{n/2}\) tổng cho mỗi nửa.
14. Weakly NP-hard có thuật toán giả đa thức trong cách phân loại chuẩn; strongly NP-hard vẫn NP-hard khi các giá trị số bị chặn đa thức hoặc mã hóa đơn phân theo biến thể chuẩn.
15. Vì khi các số bị chặn đa thức, thuật toán giả đa thức sẽ trở thành đa thức, mâu thuẫn với NP-hardness nếu \(P\ne NP\).
16. FPTAS cho nghiệm xấp xỉ với sai số \(\varepsilon\), thời gian đa thức theo \(L\) và \(1/\varepsilon\); DP chính xác trả nghiệm tối ưu và có thể phụ thuộc giá trị số lớn.
17. FPT có dạng \(f(k)L^c\) với \(c\) độc lập \(k\); XP có dạng \(L^{f(k)}\).
18. Vì số bit của toán hạng có thể tăng theo đầu vào và phép toán có thể cần nhiều thao tác bit.
19. \(O(n^5)\), là đa thức theo \(n\).
20. \(O(n2^b)\), hàm mũ theo số bit \(b\) trong trường hợp \(W=2^b\).

## 18. Ghi nhớ

- **Đa thức:** thời gian đa thức theo độ dài mã hóa đầu vào.
- **Giả đa thức:** thời gian đa thức theo số phần tử và giá trị số của các tham số nguyên; có thể là hàm mũ theo số bit của chúng.
- **Hàm mũ:** thời gian như \(2^{\Theta(n)}\) hoặc \(c^n\) theo tham số kích thước đang xét.

Mã hóa nhị phân làm số lớn có biểu diễn ngắn, nên thuật toán lặp theo giá trị số có thể tốn thời gian rất lớn. Knapsack và Subset Sum minh họa rõ điều này qua DP \(O(nW)\) hoặc \(O(nT)\). Khi giá trị số bị chặn đa thức, thuật toán giả đa thức có thể trở thành đa thức. Phân biệt đúng các lớp này giúp hiểu quan hệ giữa độ khó yếu/mạnh, thuật toán chính xác, thuật toán xấp xỉ và giả thuyết độ phức tạp.
