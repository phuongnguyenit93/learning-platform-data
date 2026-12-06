# Quy hoạch động theo giá trị và ranh giới giả đa thức

Quy hoạch động thường được mô tả bằng số trạng thái và số phép chuyển. Nhưng với bài toán chứa số nguyên lớn, chỉ đếm số phép toán có thể che khuất một vấn đề quan trọng: kích thước số được đo bằng số bit, trong khi thuật toán có thể lặp đến chính giá trị số đó.

Ví dụ, một thuật toán ba lô có thể chạy \(O(nW)\), trong đó \(W\) là sức chứa. Nếu \(W\) được mã hóa nhị phân, độ dài biểu diễn của nó chỉ là \(O(\log W)\). Vì vậy, \(O(nW)\) không nhất thiết là thời gian đa thức theo độ dài đầu vào. Đây là ví dụ điển hình của thuật toán **giả đa thức** (pseudo-polynomial).

Một cách khác cho bài toán ba lô là quy hoạch động theo tổng giá trị lợi nhuận \(P=\sum_i p_i\), với thời gian \(O(nP)\). Cách này có thể tốt hơn khi tổng giá trị nhỏ, nhưng vẫn phụ thuộc vào độ lớn số học của dữ liệu. Bài học này xây dựng quy hoạch động theo trọng lượng và theo giá trị, phân tích chi phí trong mô hình bit, giải thích ranh giới giữa đa thức và giả đa thức qua cách mã hóa nhị phân hoặc đơn phân, rồi liên hệ với NP-đầy đủ yếu, NP-đầy đủ mạnh và thuật toán xấp xỉ.

## 1. Độ dài đầu vào khác với giá trị số

Trong mô hình bit, kích thước đầu vào là số bit cần để mã hóa dữ liệu. Một số nguyên dương \(z\) có biểu diễn nhị phân cần:

\[
\ell(z)=\lfloor\log_2 z\rfloor+1
\]

bit.

Do đó, một số có giá trị gần \(2^{100}\) chỉ cần khoảng 101 bit để biểu diễn. Giá trị số có thể rất lớn trong khi độ dài mã hóa chỉ tăng theo logarit của giá trị.

Giả sử đầu vào gồm \(n\) số nguyên \(a_1,\ldots,a_n\), được mã hóa nhị phân. Độ dài đầu vào có dạng gần:

\[
L=\Theta\left(n+\sum_{i=1}^{n}\log(a_i+1)\right),
\]

ngoài các bit dùng để mã hóa cấu trúc và dấu phân cách.

Một thuật toán thực hiện \(O(a_1+\cdots+a_n)\) vòng lặp có thể cần thời gian mũ theo \(L\), dù biểu thức trông tuyến tính theo giá trị số. Vì thế, khi phân tích thuật toán có số nguyên, cần ghi rõ đang đo theo:

- Giá trị số của dữ liệu.
- Số bit dùng để biểu diễn dữ liệu.
- Hay số phép toán số học trong mô hình RAM giả định mỗi phép toán trên số nguyên là \(O(1)\).

## 2. Đa thức theo độ dài bit và giả đa thức

Một thuật toán có thời gian **đa thức theo đầu vào** nếu tồn tại hằng số \(c\) sao cho:

\[
T(L)=O(L^c),
\]

trong đó \(L\) là độ dài mã hóa đầu vào.

Một thuật toán được gọi là **giả đa thức** (pseudo-polynomial) khi thời gian của nó bị chặn bởi một đa thức theo số lượng phần tử và giá trị số của các tham số nguyên, nhưng không nhất thiết là đa thức theo độ dài mã hóa nhị phân của chúng.

Ví dụ:

\[
T(n,W)=O(nW)
\]

là đa thức theo \(n\) và giá trị số \(W\). Nhưng nếu \(W\) được mã hóa nhị phân, độ dài phần biểu diễn của \(W\) chỉ là \(O(\log W)\), nên \(O(nW)\) có thể tăng theo hàm mũ của độ dài bit.

### 2.1. Ví dụ về khoảng cách giữa giá trị và độ dài

Giả sử \(W=2^q\). Khi đó:

\[
\log_2 W=q
\]

và biểu diễn nhị phân của \(2^q\) cần \(q+1\) bit, nhưng một vòng lặp chạy từ 1 đến \(W\) thực hiện \(2^q\) bước.

Nếu \(q=40\), số bit để lưu \(W\) chỉ khoảng 41, trong khi số bước \(W\) đã vượt một nghìn tỷ. Đó là lý do một thuật toán đa thức theo \(W\) có thể không đa thức theo đầu vào được mã hóa nhị phân.

### 2.2. Giả đa thức không có nghĩa là thuật toán vô ích

Một thuật toán giả đa thức có thể rất hiệu quả khi các giá trị số nhỏ hoặc bị giới hạn bởi một đa thức theo kích thước đầu vào. Nó cũng thường là cơ sở để xây dựng thuật toán xấp xỉ.

Điểm cần tránh là gọi nó là đa thức theo độ dài đầu vào khi chưa chứng minh được giá trị số bị chặn thích hợp.

## 3. Bài toán ba lô 0/1

Cho \(n\) món đồ. Món \(i\) có:

- Trọng lượng nguyên dương \(w_i\).
- Giá trị lợi nhuận nguyên không âm \(p_i\).

Ba lô có sức chứa \(W\). Mỗi món được chọn tối đa một lần. Ta cần chọn tập món \(S\) sao cho:

\[
\sum_{i\in S}w_i\le W
\]

và tối đa hóa:

\[
\sum_{i\in S}p_i.
\]

Đây là bài toán ba lô 0/1 (0/1 Knapsack). Phiên bản quyết định tương ứng hỏi liệu có tập món nào có tổng trọng lượng không quá \(W\) và tổng lợi nhuận ít nhất \(P_0\) hay không.

Ta giả sử trọng lượng và lợi nhuận là số nguyên được mã hóa nhị phân. Ký hiệu:

\[
P_{\mathrm{sum}}=\sum_{i=1}^{n}p_i,\qquad
W_{\mathrm{sum}}=\sum_{i=1}^{n}w_i.
\]

Các tổng này có thể lớn hơn nhiều so với độ dài bit của đầu vào.

## 4. Quy hoạch động theo trọng lượng

Định nghĩa:

\[
DP_i[c]
=\text{lợi nhuận lớn nhất khi dùng các món }1,\ldots,i
\text{ với trọng lượng không quá }c.
\]

Điều kiện đầu:

\[
DP_0[c]=0
\]

với mọi \(0\le c\le W\), vì không có món nào thì lợi nhuận bằng 0.

Với món \(i\), có hai lựa chọn:

1. Không chọn món \(i\), lợi nhuận là \(DP_{i-1}[c]\).
2. Chọn món \(i\), nếu \(w_i\le c\), lợi nhuận là \(p_i+DP_{i-1}[c-w_i]\).

Do đó:

\[
DP_i[c]=
\begin{cases}
DP_{i-1}[c],&c<w_i,\\[4pt]
\max\{DP_{i-1}[c],p_i+DP_{i-1}[c-w_i]\},&c\ge w_i.
\end{cases}
\]

Đáp án là \(DP_n[W]\).

### 4.1. Giả mã dùng mảng một chiều

~~~text
KNAPSACK-BY-WEIGHT(items, W):
    dp[0..W] = 0

    for each item i:
        for c = W down to w[i]:
            dp[c] = max(dp[c], dp[c - w[i]] + p[i])

    return dp[W]
~~~

Vòng lặp sức chứa phải chạy giảm dần. Khi đang xử lý món \(i\), giá trị dp tại \(c-w_i\) phải thuộc trạng thái trước khi dùng món \(i\). Nếu chạy tăng dần, trạng thái vừa cập nhật có thể được dùng lại trong cùng lượt, khiến một món bị chọn nhiều lần; khi đó thuật toán giải bài toán ba lô không giới hạn (unbounded knapsack), không còn là bài toán 0/1.

### 4.2. Độ phức tạp

Có \(n\) lượt, mỗi lượt xét tối đa \(W+1\) sức chứa:

\[
T(n,W)=O(nW)
\]

phép toán số học. Mảng một chiều cần:

\[
S(W)=O(W)
\]

ô nhớ.

Đây là cận giả đa thức khi \(W\) được mã hóa nhị phân. Nếu \(W\) nhỏ so với kích thước đầu vào, thuật toán vẫn có thể rất hữu ích.

## 5. Quy hoạch động theo tổng giá trị

Nếu sức chứa \(W\) rất lớn nhưng tổng lợi nhuận \(P_{\mathrm{sum}}\) nhỏ, ta có thể đổi chiều trạng thái. Thay vì hỏi lợi nhuận lớn nhất ở mỗi sức chứa, ta hỏi cần trọng lượng nhỏ nhất để đạt một mức lợi nhuận nhất định.

Định nghĩa:

\[
DP_i[v]
=\text{trọng lượng nhỏ nhất để đạt đúng tổng lợi nhuận }v
\]

bằng cách chỉ dùng các món \(1,\ldots,i\). Nếu không thể đạt \(v\), giá trị trạng thái là \(+\infty\).

Điều kiện đầu:

\[
DP_0[0]=0,\qquad
DP_0[v]=+\infty\quad(v>0).
\]

Với món \(i\), ta có:

\[
DP_i[v]=
\min\left(
DP_{i-1}[v],
DP_{i-1}[v-p_i]+w_i
\right),
\]

trong đó nhánh chọn món chỉ hợp lệ khi \(v\ge p_i\) và trạng thái trước đó hữu hạn.

Sau khi xử lý mọi món, đáp án là giá trị lớn nhất \(v\) thỏa:

\[
DP_n[v]\le W.
\]

Vì không thể đạt lợi nhuận lớn hơn tổng lợi nhuận của mọi món:

\[
0\le v\le P_{\mathrm{sum}}.
\]

### 5.1. Giả mã một chiều

~~~text
KNAPSACK-BY-VALUE(items, W):
    P = sum of all profits
    dp[0..P] = INFINITY
    dp[0] = 0

    for each item i:
        for v = P down to p[i]:
            if dp[v - p[i]] is finite:
                dp[v] = min(dp[v], dp[v - p[i]] + w[i])

    answer = 0
    for v = 0 to P:
        if dp[v] <= W:
            answer = v

    return answer
~~~

Vòng lặp lợi nhuận cũng chạy giảm dần để mỗi món chỉ được dùng một lần. Có thể giới hạn vòng lặp ở tổng lợi nhuận của các món đã xử lý để giảm thao tác thực tế.

### 5.2. Độ phức tạp

Mỗi món cập nhật tối đa \(P_{\mathrm{sum}}+1\) trạng thái:

\[
\boxed{T(n,P_{\mathrm{sum}})=O(nP_{\mathrm{sum}})}
\]

phép toán số học, và:

\[
\boxed{S(P_{\mathrm{sum}})=O(P_{\mathrm{sum}})}
\]

ô nhớ.

Đây cũng là thuật toán giả đa thức nếu lợi nhuận được mã hóa nhị phân. Tổng lợi nhuận có thể lớn theo giá trị số dù mỗi \(p_i\) chỉ cần ít bit để lưu.

## 6. Ví dụ tính bằng quy hoạch động theo giá trị

Có ba món:

| Món | Trọng lượng \(w_i\) | Lợi nhuận \(p_i\) |
|---|---:|---:|
| 1 | 2 | 3 |
| 2 | 3 | 4 |
| 3 | 4 | 5 |

Sức chứa \(W=5\). Tổng lợi nhuận:

\[
P_{\mathrm{sum}}=3+4+5=12.
\]

Ta tính trọng lượng nhỏ nhất cho từng tổng lợi nhuận:

| Tổng lợi nhuận \(v\) | Trọng lượng nhỏ nhất |
|---:|---:|
| 0 | 0 |
| 3 | 2 |
| 4 | 3 |
| 5 | 4 |
| 7 | 5 |
| 8 | 6 |
| 9 | 7 |
| 12 | 9 |

Các tổng lợi nhuận khác không thể đạt được nên có trọng lượng \(+\infty\). Với sức chứa 5, các giá trị khả thi là 0, 3, 4 và 7. Lợi nhuận lớn nhất là:

\[
\boxed{7}
\]

đạt được bằng cách chọn món 1 và món 2, có tổng trọng lượng 5.

Trong ví dụ này, \(W=5\) và \(P_{\mathrm{sum}}=12\), nên cả hai chiều DP đều nhỏ. Với dữ liệu khác, một chiều có thể nhỏ hơn chiều còn lại đáng kể.

## 7. Chọn chiều trạng thái theo miền số nhỏ hơn

Hai cách quy hoạch động cho cận:

\[
O(nW)\quad\text{và}\quad O(nP_{\mathrm{sum}}).
\]

Nếu chỉ cần giải chính xác và cả hai cách đều áp dụng được, ta có thể chọn chiều có miền trạng thái nhỏ hơn:

\[
O\left(n\min(W,P_{\mathrm{sum}})\right)
\]

phép toán số học, cùng bộ nhớ:

\[
O(\min(W,P_{\mathrm{sum}})).
\]

Điều này giúp chọn cách biểu diễn trạng thái phù hợp với dữ liệu. Nhưng nó không loại bỏ bản chất giả đa thức: cả \(W\) và \(P_{\mathrm{sum}}\) đều là giá trị số, có thể lớn theo cấp số mũ so với số bit đầu vào.

Một cách chọn trạng thái tốt có thể giảm thời gian đáng kể trong thực tế, nhưng không biến thuật toán thành đa thức theo độ dài bit nếu miền trạng thái vẫn có thể tăng theo hàm mũ của độ dài mã hóa.

## 8. Vì sao đây là giả đa thức trong mô hình bit?

Gọi \(L\) là tổng độ dài mã hóa nhị phân của toàn bộ đầu vào. Nếu \(W\) được lưu bằng nhị phân, ta chỉ biết:

\[
\log_2(W+1)=O(L),
\]

nên \(W\) có thể lớn đến:

\[
W=2^{O(L)}.
\]

Do đó:

\[
O(nW)
\]

có thể là thời gian mũ theo \(L\), không phải đa thức theo \(L\).

Tương tự, nếu mỗi lợi nhuận \(p_i\) có \(b_i\) bit thì:

\[
p_i<2^{b_i}.
\]

Tổng \(P_{\mathrm{sum}}\) có thể tăng theo hàm mũ của tổng số bit dùng để mã hóa lợi nhuận. Vì vậy, \(O(nP_{\mathrm{sum}})\) cũng không nhất thiết là thời gian đa thức theo đầu vào nhị phân.

### 8.1. Minh họa

Giả sử chỉ có một món với lợi nhuận:

\[
p_1=2^{80}.
\]

Giá trị này chỉ cần 81 bit. Một DP có mảng từ 0 đến \(P_{\mathrm{sum}}\) sẽ có hơn \(2^{80}\) trạng thái, dù phần mã hóa lợi nhuận rất ngắn.

Độ lớn của miền trạng thái, không phải số bit cần để viết chỉ số cuối cùng, quyết định số ô phải xử lý.

## 9. Chi phí phép toán số học trong mô hình bit

Phân tích \(O(nP_{\mathrm{sum}})\) thường đếm mỗi phép cộng và so sánh số nguyên là một phép toán đơn vị. Đây là mô hình hữu ích để hiểu cấu trúc DP, nhưng trong mô hình bit, một số nguyên có \(b\) bit không nhất thiết được cộng hoặc so sánh trong \(O(1)\) bit thao tác.

Với phép cộng và so sánh số nguyên không âm có tối đa \(b\) bit, cận đơn giản là \(O(b)\) bit thao tác.

Trong DP theo giá trị:

- Chỉ số trạng thái \(v\) có tối đa \(O(\log(P_{\mathrm{sum}}+1))\) bit.
- Trọng lượng trong mỗi ô không vượt quá \(W_{\mathrm{sum}}\), nên có tối đa \(O(\log(W_{\mathrm{sum}}+1))\) bit.
- Mỗi lần chuyển trạng thái thực hiện một phép cộng và một phép so sánh trên các số nguyên có độ dài bit tương ứng.

Vì vậy, nếu tính cả chi phí thao tác trên số nguyên, một cận thô cho phần tính toán là:

\[
O\left(
nP_{\mathrm{sum}}
\left(\log(P_{\mathrm{sum}}+1)+
\log(W_{\mathrm{sum}}+1)\right)
\right)
\]

trong đó thừa số logarit là chi phí theo bit của chỉ số, phép cộng và phép so sánh tại mỗi lần chuyển. Viết gọn:

\[
O\left(nP_{\mathrm{sum}}\left(
\log(P_{\mathrm{sum}}+1)+
\log(W_{\mathrm{sum}}+1)\right)\right).
\]

Nếu các số trong đầu vào có độ dài bit không vượt quá \(L\), ta có thể rút gọn cận trên thành:

\[
O(nP_{\mathrm{sum}}\operatorname{poly}(L)).
\]

Hệ số đa thức theo \(L\) bao gồm chi phí cộng, so sánh, thao tác chỉ số và các chi tiết biểu diễn. Nó không làm mất tính giả đa thức nếu \(P_{\mathrm{sum}}\) vẫn có thể lớn theo hàm mũ của \(L\).

Tương tự, DP theo trọng lượng có \(O(nW)\) phép chuyển số học. Mỗi ô lưu lợi nhuận có tối đa \(O(\log(P_{\mathrm{sum}}+1))\) bit; chỉ số sức chứa cần \(O(\log(W+1))\) bit.

## 10. Mô hình mã hóa đơn phân và nhị phân

Một số nguyên \(z\) có thể được mã hóa theo hai cách:

**Nhị phân:** độ dài biểu diễn là \(\Theta(\log(z+1))\).

**Đơn phân (unary):** biểu diễn bằng \(z\) ký hiệu, nên độ dài là \(\Theta(z)\).

Ví dụ số 7:

~~~text
Nhị phân: 111
Đơn phân: 1111111
~~~

Nếu sức chứa \(W\) được mã hóa đơn phân, độ dài đầu vào đã ít nhất tỷ lệ với \(W\). Khi đó thuật toán \(O(nW)\) là đa thức theo độ dài đầu vào.

Nếu \(W\) được mã hóa nhị phân, độ dài chỉ tỷ lệ với \(\log W\), nên \(O(nW)\) có thể không đa thức theo độ dài đầu vào.

### 10.1. Hệ quả

Một thuật toán giả đa thức trở thành thuật toán đa thức theo đầu vào nếu các giá trị số liên quan được mã hóa đơn phân, hoặc nếu chúng được bảo đảm bị chặn bởi một đa thức theo độ dài đầu vào nhị phân.

Đây là ranh giới cốt lõi của khái niệm giả đa thức.

## 11. Khi nào DP giả đa thức thực sự là đa thức?

Giả sử đầu vào có độ dài \(L\) và một tham số số học \(W\) thỏa:

\[
W\le L^d
\]

với một hằng số \(d\). Khi đó:

\[
O(nW)=O(nL^d),
\]

là đa thức theo \(L\), nếu \(n\le L\).

Vì vậy, một thuật toán có dạng \(O(nW)\) có thể được xem là đa thức trong một miền đầu vào bị giới hạn, chẳng hạn:

- Sức chứa \(W\) được bảo đảm nhỏ theo kích thước đầu vào.
- \(W\) được mã hóa đơn phân.
- Bài toán ứng dụng đặt một giới hạn đa thức lên giá trị số.

Nhưng nếu không có một trong các điều kiện đó, không được kết luận thời gian đa thức theo mã hóa nhị phân.

## 12. Bài toán tổng tập con và tính giả đa thức

Bài toán **Subset Sum** nhận các số nguyên dương \(a_1,\ldots,a_n\) và mục tiêu \(T\). Câu hỏi là có tập con nào có tổng đúng bằng \(T\) không?

Quy hoạch động có thể dùng:

\[
DP_i[s]=
\begin{cases}
\text{true},&\text{nếu có tập con của }1,\ldots,i
\text{ có tổng }s,\\
\text{false},&\text{ngược lại.}
\end{cases}
\]

Chuyển trạng thái:

\[
DP_i[s]=
\begin{cases}
DP_{i-1}[s],&s<a_i,\\
DP_{i-1}[s]\lor DP_{i-1}[s-a_i],&s\ge a_i.
\end{cases}
\]

Ta chỉ cần xét \(0\le s\le T\). Thuật toán dùng:

\[
O(nT)
\]

thời gian và \(O(T)\) bộ nhớ.

Nếu \(T\) được mã hóa nhị phân, đây là cận giả đa thức. Nếu \(T\) nhỏ hoặc mã hóa đơn phân, thuật toán trở thành đa thức theo độ dài đầu vào.

Subset Sum là ví dụ chuẩn của bài toán NP-đầy đủ yếu: nó NP-đầy đủ trong mã hóa nhị phân, nhưng có thuật toán giả đa thức.

## 13. NP-đầy đủ yếu và NP-đầy đủ mạnh

Đối với các bài toán có số nguyên, cách mã hóa có thể ảnh hưởng lớn đến độ khó.

Một bài toán số được gọi là **NP-khó yếu** (weakly NP-hard) khi nó NP-khó nhưng có thuật toán giả đa thức; với bài toán quyết định thuộc NP, ta gọi là NP-đầy đủ yếu. Trong các mô hình số nguyên chuẩn, thuật toán giả đa thức trở thành đa thức nếu các số được mã hóa đơn phân hoặc bị chặn bởi một đa thức theo kích thước cấu trúc.

Một bài toán là **NP-khó mạnh** (strongly NP-hard) nếu nó vẫn NP-khó ngay cả khi các giá trị số bị giới hạn đa thức theo kích thước cấu trúc, tương đương với việc xét mã hóa đơn phân trong các định nghĩa chuẩn. Nếu bài toán còn thuộc NP, ta gọi là NP-đầy đủ mạnh.

### 13.1. Liên hệ với thuật toán giả đa thức

Nếu một bài toán NP-đầy đủ có thuật toán giả đa thức, thì khi mã hóa các số bằng đơn phân, thuật toán đó trở thành đa thức theo độ dài đầu vào đơn phân.

Vì vậy, nếu một bài toán vừa NP-đầy đủ mạnh vừa có thuật toán giả đa thức theo các giá trị số liên quan, ta sẽ có thuật toán đa thức cho một bài toán NP-đầy đủ mạnh. Điều này kéo theo:

\[
P=NP.
\]

Do đó, trừ khi \(P=NP\), một bài toán NP-đầy đủ mạnh không thể có thuật toán giả đa thức theo nghĩa chuẩn.

### 13.2. Ví dụ 3-Partition

Bài toán 3-Partition cho \(3m\) số nguyên dương và một số đích \(B\), với tổng tất cả các số bằng \(mB\). Ta hỏi liệu có thể chia các số thành \(m\) bộ, mỗi bộ gồm đúng ba số và có tổng bằng \(B\) hay không.

Trong phiên bản chuẩn, mỗi số thỏa:

\[
\frac B4<a_i<\frac B2.
\]

3-Partition là NP-đầy đủ mạnh: bài toán vẫn NP-đầy đủ khi các giá trị số bị giới hạn đa thức theo số phần tử. Điều này giải thích vì sao không có một thuật toán giả đa thức tổng quát cho 3-Partition, trừ khi \(P=NP\).

Không nên suy ra rằng mọi bài toán có số nguyên đều NP-đầy đủ mạnh. Knapsack và Subset Sum là các ví dụ NP-đầy đủ yếu, có DP giả đa thức.

## 14. Vì sao thuật toán giả đa thức hữu ích cho xấp xỉ?

Một DP giả đa thức có thể xử lý chính xác khi giá trị số nhỏ. Khi giá trị lớn, ta có thể giảm độ chính xác có kiểm soát bằng cách làm tròn hoặc co giãn giá trị.

Với bài toán ba lô, ý tưởng là:

1. Chọn một hệ số co giãn \(K\) dựa trên \(\varepsilon\), số món và lợi nhuận lớn nhất của một món khả thi.
2. Thay mỗi lợi nhuận \(p_i\) bằng giá trị nguyên nhỏ hơn \(p_i/K\).
3. Chạy DP theo tổng lợi nhuận đã co giãn.
4. Trả về tập món khả thi có tổng lợi nhuận co giãn lớn nhất.

Miền trạng thái sau co giãn bị chặn bởi một đa thức theo \(n\) và \(1/\varepsilon\), thay vì phụ thuộc trực tiếp vào tổng lợi nhuận ban đầu.

## 15. FPTAS cho bài toán ba lô 0/1

Một **FPTAS** (fully polynomial-time approximation scheme) là họ thuật toán tạo nghiệm gần tối ưu với tỷ lệ sai số \(\varepsilon\), có thời gian đa thức theo cả kích thước đầu vào và \(1/\varepsilon\).

Với ba lô 0/1, bỏ qua trước các món có \(w_i>W\), vì chúng không thể được chọn. Gọi \(p_{\max}\) là lợi nhuận lớn nhất trong các món còn lại. Nếu không có món khả thi hoặc \(p_{\max}=0\), trả về tập rỗng; lợi nhuận tối ưu khi đó bằng 0.

Chọn:

\[
K=\frac{\varepsilon p_{\max}}{n}
\]

với \(0<\varepsilon<1\), và định nghĩa lợi nhuận đã co giãn:

\[
p_i'=\left\lfloor\frac{p_i}{K}\right\rfloor.
\]

Ta chạy DP theo giá trị trên \(p_i'\), thay vì \(p_i\).

### 15.1. Vì sao số trạng thái được giới hạn?

Với mỗi món:

\[
p_i'\le\frac{p_{\max}}K
=\frac n\varepsilon.
\]

Do đó tổng lợi nhuận đã co giãn:

\[
P'_{\mathrm{sum}}
=\sum_i p_i'
\le\frac{n^2}{\varepsilon}.
\]

DP theo giá trị có thời gian:

\[
O(nP'_{\mathrm{sum}})
=O\left(\frac{n^3}{\varepsilon}\right)
\]

phép toán số học. Cận này đa thức theo \(n\) và \(1/\varepsilon\), ngoài các chi phí bit của số liệu.

### 15.2. Chứng minh tỷ lệ xấp xỉ

Gọi \(S^*\) là nghiệm tối ưu và:

\[
OPT=\sum_{i\in S^*}p_i.
\]

Mỗi món bị làm tròn xuống mất ít hơn \(K\) đơn vị lợi nhuận:

\[
Kp_i'>p_i-K.
\]

Nghiệm tối ưu có không quá \(n\) món, nên:

\[
K\sum_{i\in S^*}p_i'
>OPT-nK.
\]

Thay \(K=\varepsilon p_{\max}/n\):

\[
OPT-nK=OPT-\varepsilon p_{\max}.
\]

Vì món có lợi nhuận \(p_{\max}\) tự nó khả thi nên \(p_{\max}\le OPT\). Do đó:

\[
OPT-\varepsilon p_{\max}
\ge(1-\varepsilon)OPT.
\]

DP tìm nghiệm khả thi có tổng lợi nhuận đã co giãn ít nhất bằng nghiệm \(S^*\). Lợi nhuận thật của nghiệm trả về không nhỏ hơn \(K\) nhân tổng lợi nhuận đã co giãn. Vì vậy, nghiệm \(S\) được trả về thỏa:

\[
\boxed{p(S)\ge(1-\varepsilon)OPT.}
\]

Đây là bảo đảm xấp xỉ cho bài toán tối đa hóa. FPTAS không giải chính xác mọi đầu vào, nhưng cung cấp tỷ lệ chất lượng có thể điều chỉnh và thời gian đa thức theo \(1/\varepsilon\).

## 16. Phân biệt pseudo-polynomial với FPT

Hai khái niệm này cùng tách một loại chi phí, nhưng tách theo các biến khác nhau.

**Pseudo-polynomial** nói rằng thời gian đa thức theo giá trị số của các tham số nguyên, không nhất thiết đa thức theo độ dài bit của chúng.

**FPT** nói rằng thời gian có dạng:

\[
f(k)L^c,
\]

trong đó \(k\) là tham số, \(L\) là độ dài đầu vào và \(c\) là hằng số độc lập với \(k\).

Một thuật toán giả đa thức không tự động là FPT theo một tham số bất kỳ. Ngược lại, một thuật toán FPT cũng không nhất thiết giả đa thức. Cần xác định rõ tham số và biến đo độ dài đầu vào trước khi phân loại.

## 17. Chi phí bộ nhớ và truy vết nghiệm

DP theo giá trị có \(P_{\mathrm{sum}}+1\) trạng thái. Nếu chỉ cần giá trị tối ưu, một mảng một chiều dùng \(O(P_{\mathrm{sum}})\) ô nhớ.

Nếu cần khôi phục tập món đã chọn, có thể:

- Lưu quyết định hoặc bảng trạng thái theo từng món, cần \(O(nP_{\mathrm{sum}})\) ô.
- Lưu các điểm thay đổi và truy vết bằng kỹ thuật chia để trị.
- Dùng cấu trúc lưu cha nếu phù hợp với giới hạn bộ nhớ.

Trong mô hình bit, mỗi ô dp tại \(v\) có thể lưu một trọng lượng đến \(W_{\mathrm{sum}}\), cần \(O(\log(W_{\mathrm{sum}}+1))\) bit. Vì vậy, số ô và số bit trong mỗi ô là hai đại lượng khác nhau.

Một thuật toán có thời gian giả đa thức và bộ nhớ giả đa thức vẫn có thể vượt giới hạn tài nguyên nếu miền trạng thái quá lớn. Cần đánh giá cả hai trước khi triển khai.

## 18. Xử lý tràn số và biểu diễn trạng thái

Các DP theo giá trị thường cộng nhiều số nguyên. Cần chọn kiểu dữ liệu đủ rộng cho:

- Tổng trọng lượng \(W_{\mathrm{sum}}\).
- Tổng lợi nhuận \(P_{\mathrm{sum}}\).
- Giá trị vô cực dùng để biểu diễn trạng thái không đạt được.
- Chỉ số mảng và phép tính kích thước cấp phát.

Nếu dùng một hằng số INF, phải bảo đảm phép cộng INF với \(w_i\) không gây tràn số. Có thể kiểm tra trạng thái hữu hạn trước khi cộng hoặc dùng kiểu số nguyên đủ rộng.

Trước khi cấp phát mảng \(0,\ldots,P_{\mathrm{sum}}\), cần kiểm tra tổng lợi nhuận có thể biểu diễn bằng kiểu chỉ số và có nằm trong giới hạn bộ nhớ hay không. Một giá trị \(P_{\mathrm{sum}}\) hợp lệ về mặt toán học vẫn có thể quá lớn để cấp phát.

## 19. Khi nào nên dùng DP theo giá trị?

DP theo giá trị thường phù hợp khi:

- Tổng lợi nhuận \(P_{\mathrm{sum}}\) nhỏ hơn sức chứa \(W\).
- Các lợi nhuận là số nguyên không âm.
- Cần nghiệm chính xác và miền giá trị có thể duyệt được.
- Bộ nhớ \(O(P_{\mathrm{sum}})\) nằm trong giới hạn.

DP theo trọng lượng phù hợp hơn khi:

- \(W\) nhỏ.
- Tổng lợi nhuận rất lớn.
- Trạng thái theo sức chứa dễ biểu diễn.

Nếu cả \(W\) và \(P_{\mathrm{sum}}\) đều lớn theo giá trị số, cả hai DP có thể không khả thi. Khi đó, cần xem xét xấp xỉ, cấu trúc đặc biệt, tham số hóa khác hoặc thuật toán chuyên biệt.

## 20. Các ranh giới cần nhớ

| Tình huống | Cách hiểu độ phức tạp |
|---|---|
| \(O(nW)\), \(W\) mã hóa nhị phân không bị chặn | Giả đa thức, có thể mũ theo độ dài bit |
| \(O(nW)\), \(W\) mã hóa đơn phân | Đa thức theo độ dài đầu vào |
| \(O(nW)\), \(W\le L^c\) | Đa thức theo độ dài bit \(L\) |
| \(O(nP_{\mathrm{sum}})\), tổng lợi nhuận nhỏ | DP theo giá trị có thể thực dụng |
| \(O(nP_{\mathrm{sum}})\), lợi nhuận nhị phân rất lớn | Có thể giả đa thức và không khả thi |
| FPTAS \(O(n^3/\varepsilon)\) theo mô hình số học | Đa thức theo \(n\) và \(1/\varepsilon\), với bảo đảm xấp xỉ |

## 21. Những lỗi thường gặp

- **Đồng nhất giá trị số với độ dài mã hóa.** Số \(W\) có thể rất lớn nhưng chỉ cần \(O(\log W)\) bit.
- **Gọi \(O(nW)\) là đa thức mà không nêu cách mã hóa \(W\).** Với mã hóa nhị phân, đây có thể là thời gian mũ theo độ dài đầu vào.
- **Cho rằng DP theo giá trị luôn là đa thức.** Tổng lợi nhuận \(P_{\mathrm{sum}}\) cũng có thể lớn theo hàm mũ của số bit.
- **Nhầm pseudo-polynomial với FPT.** Hai khái niệm dùng các biến và điều kiện phân loại khác nhau.
- **Dùng vòng lặp tăng dần trong DP 0/1 một chiều.** Cách đó có thể dùng lại cùng món nhiều lần và giải nhầm bài toán không giới hạn.
- **Bỏ qua chi phí số học trên số nguyên lớn.** Cộng và so sánh số có nhiều bit không nhất thiết là \(O(1)\) trong mô hình bit.
- **Chỉ đếm số ô nhớ.** Cần xét cả số bit lưu trong mỗi ô.
- **Cấp phát mảng trước khi kiểm tra tổng giá trị.** Chỉ số hoặc kích thước mảng có thể tràn hoặc vượt bộ nhớ.
- **Cho rằng mọi bài toán NP-đầy đủ đều có DP giả đa thức.** Các bài toán NP-đầy đủ mạnh không có thuật toán giả đa thức trừ khi \(P=NP\).
- **Nhầm thuật toán xấp xỉ với thuật toán chính xác.** FPTAS bảo đảm tỷ lệ chất lượng, không nhất thiết trả về nghiệm tối ưu.
- **Bỏ qua tiền xử lý và khôi phục nghiệm.** Các bước này có thể làm tăng thời gian hoặc bộ nhớ ngoài phần tính bảng.

## 22. Quy trình phân tích một DP có tham số số học

Khi gặp một quy hoạch động có trạng thái là giá trị số, hãy thực hiện:

1. Xác định đầu vào và độ dài bit \(L\).
2. Ghi rõ các số nguyên được mã hóa nhị phân hay đơn phân.
3. Xác định miền trạng thái lớn nhất, chẳng hạn \(W\), \(T\) hoặc \(P_{\mathrm{sum}}\).
4. Đếm số trạng thái và số chuyển trên mỗi trạng thái.
5. Tính số phép toán số học theo giá trị số.
6. Phân tích số bit của các giá trị được lưu và các phép cộng, so sánh.
7. Kết luận cận là đa thức theo \(L\), giả đa thức hay chỉ hiệu quả dưới một giới hạn số học.
8. Tính riêng bộ nhớ, truy vết nghiệm và chi phí tiền xử lý.
9. Nếu miền trạng thái quá lớn, cân nhắc co giãn giá trị hoặc thuật toán xấp xỉ.
10. Nêu rõ điều kiện khiến thuật toán trở thành đa thức theo đầu vào.

## 23. Bài tập tự kiểm tra

**Câu 1.** Một số nguyên \(W\) được mã hóa nhị phân cần bao nhiêu bit?

**Đáp án:** \(\Theta(\log(W+1))\) bit.

**Câu 2.** Vì sao DP ba lô \(O(nW)\) là giả đa thức khi \(W\) mã hóa nhị phân?

**Đáp án:** Vì số bước tỷ lệ với giá trị \(W\), trong khi độ dài mã hóa của \(W\) chỉ tỷ lệ với \(\log W\). Giá trị \(W\) có thể tăng theo hàm mũ của số bit.

**Câu 3.** Trạng thái của DP theo giá trị trong ba lô lưu thông tin gì?

**Đáp án:** Trọng lượng nhỏ nhất cần để đạt đúng tổng lợi nhuận \(v\).

**Câu 4.** Vì sao vòng lặp cập nhật DP 0/1 một chiều phải chạy giảm dần?

**Đáp án:** Để trạng thái nguồn chưa bị cập nhật bởi cùng món trong lượt hiện tại, bảo đảm mỗi món chỉ được dùng một lần.

**Câu 5.** Khi nào \(O(nW)\) trở thành thời gian đa thức theo độ dài đầu vào?

**Đáp án:** Khi \(W\) được mã hóa đơn phân hoặc được bảo đảm bị chặn bởi một đa thức theo độ dài bit đầu vào.

**Câu 6.** NP-đầy đủ mạnh khác NP-đầy đủ yếu ở điểm nào?

**Đáp án:** Bài toán NP-đầy đủ mạnh vẫn NP-đầy đủ khi các giá trị số bị giới hạn đa thức hoặc mã hóa đơn phân; bài toán NP-đầy đủ yếu có thể giải đa thức trong cách mã hóa đơn phân và thường có DP giả đa thức.

**Câu 7.** FPTAS cho ba lô bảo đảm điều gì?

**Đáp án:** Với \(0<\varepsilon<1\), trả về nghiệm khả thi có lợi nhuận ít nhất \((1-\varepsilon)OPT\), trong thời gian đa thức theo kích thước đầu vào và \(1/\varepsilon\).

---

Quy hoạch động theo trọng lượng có thời gian \(O(nW)\), còn quy hoạch động theo giá trị có thời gian \(O(nP_{\mathrm{sum}})\). Cả hai có thể là giả đa thức vì \(W\) và \(P_{\mathrm{sum}}\) là giá trị số, trong khi mã hóa nhị phân của chúng chỉ cần số bit logarit theo giá trị. Nếu các số được mã hóa đơn phân hoặc bị chặn đa thức theo độ dài đầu vào, cận giả đa thức có thể trở thành đa thức thực sự. Sự phân biệt này giải thích ranh giới giữa NP-đầy đủ yếu như Knapsack và Subset Sum với NP-đầy đủ mạnh như 3-Partition. Khi miền trạng thái quá lớn, co giãn giá trị có thể tạo FPTAS với bảo đảm xấp xỉ rõ ràng; trong mọi trường hợp, phải tính cả chi phí số học theo bit, bộ nhớ và điều kiện mã hóa.
