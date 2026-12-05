# Phân tích công việc–độ sâu cho tổng, quét tiền tố và chia để trị

*Chương: Phân tích song song*

Một thuật toán song song cần được đánh giá bằng cả tổng lượng công việc và chiều dài chuỗi phụ thuộc. Hai thuật toán có thể thực hiện cùng số phép toán nhưng có thời gian song song rất khác nhau: một thuật toán gom phép tính thành cây cân bằng có thể có độ sâu logarithmic, trong khi một chuỗi tính toán nối tiếp có độ sâu tuyến tính.

Mô hình **công việc–độ sâu** (work-depth model) mô tả điều đó bằng:

- \(W(n)\): tổng work, tức tổng số phép toán hoặc tổng thời lượng của mọi tác vụ.
- \(D(n)\): depth/span, tức thời gian của đường phụ thuộc dài nhất trong mô hình tác vụ.
- \(P\): số bộ xử lý sẵn có.
- \(T_P(n)\): thời gian chạy trên \(P\) bộ xử lý.

Với tác vụ đơn vị, bộ xử lý đồng nhất và lịch lập lịch phù hợp, ta có cận dưới:

\[
T_P(n)\ge\max\left\{\frac{W(n)}P,D(n)\right\},
\]

và cận trên lập lịch tham lam theo định lý Brent:

\[
T_P(n)=O\left(\frac{W(n)}P+D(n)\right).
\]

Tổng tuần tự, phép quét tiền tố và các thuật toán chia để trị là ba ví dụ cho thấy cách xây dựng DAG ảnh hưởng trực tiếp đến \(W\), \(D\) và mức song song có thể khai thác. Mục tiêu thường là giữ work gần với thuật toán tuần tự tốt nhất, đồng thời làm cho depth nhỏ.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Work-depth là công cụ để phân tích hiệu quả song song cùng với chi phí bộ nhớ, giao tiếp và giới hạn tài nguyên.

## 1. DAG và hai thước đo work-depth

Một phép tính song song có thể được biểu diễn bằng đồ thị có hướng không chu trình (DAG):

\[
G=(V,E).
\]

Mỗi đỉnh là một tác vụ; cạnh \(u\to v\) nghĩa là tác vụ \(v\) phải chờ \(u\) hoàn tất. Các tác vụ không có quan hệ phụ thuộc có thể thực hiện đồng thời.

Với tác vụ đơn vị:

\[
W=|V|.
\]

Depth là số tác vụ trên đường có nhiều đỉnh nhất:

\[
D=\max_{\pi\text{ là đường trong DAG}}|\pi|.
\]

Nếu tác vụ có thời lượng \(w(v)\), ta dùng:

\[
W=\sum_{v\in V}w(v),
\qquad
D=\max_{\pi}\sum_{v\in\pi}w(v).
\]

Work đo tổng tài nguyên xử lý. Depth đo phần công việc bắt buộc phải đi qua tuần tự. Một thuật toán có work nhỏ vẫn có thể có depth lớn; một thuật toán có depth nhỏ nhưng work quá lớn cũng có thể lãng phí tài nguyên.

## 2. Từ work và depth đến thời gian trên P bộ xử lý

Trong \(T_P\) đơn vị thời gian, \(P\) bộ xử lý có thể thực hiện nhiều nhất \(P T_P\) đơn vị công việc. Vì phải hoàn tất \(W\) công việc:

\[
W\le P T_P
\quad\Rightarrow\quad
T_P\ge W/P.
\]

Mọi đường phụ thuộc dài \(D\) phải chạy theo thứ tự, nên:

\[
T_P\ge D.
\]

Kết hợp:

\[
\boxed{T_P\ge\max\{W/P,D\}.}
\]

Với lịch tham lam phù hợp trong mô hình work-depth, định lý Brent cho cận trên:

\[
T_P=O(W/P+D).
\]

Vì tổng \(a+b\) và giá trị \(\max(a,b)\) khác nhau tối đa hệ số 2, cận trên và cận dưới này khớp nhau về bậc tiệm cận. Đây là lý do hai đại lượng \(W,D\) đủ mạnh để dự đoán thời gian của một lịch song song tốt trong mô hình lý tưởng.

## 3. Tổng tuần tự và tổng bằng cây giảm

Cho \(n\) số \(x_1,\ldots,x_n\), cần tính:

\[
S=x_1+x_2+\cdots+x_n.
\]

### Cách cộng tuần tự

Ta có thể tính:

~~~text
sum_sequential(x):
    s = 0
    for i = 1 to n:
        s = s + x[i]
    return s
~~~

Có \(n\) phép cộng, và phép cộng tiếp theo phải chờ kết quả trước:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(n).
\]

### Cây giảm song song

Nếu phép toán là kết hợp, ta có thể đổi cách đặt ngoặc mà vẫn giữ thứ tự phần tử. Với \(n\) là lũy thừa của 2, cộng các cặp ở tầng đầu, cộng các tổng cặp ở tầng tiếp theo, rồi tiếp tục đến một kết quả.

Ví dụ với tám phần tử:

\[
\begin{aligned}
&s_1=x_1+x_2,\quad s_2=x_3+x_4,\\
&s_3=x_5+x_6,\quad s_4=x_7+x_8,\\
&t_1=s_1+s_2,\quad t_2=s_3+s_4,\\
&S=t_1+t_2.
\end{aligned}
\]

Mỗi tầng có thể chạy song song. Cây có \(n-1\) nút cộng và \(\log_2 n\) tầng:

\[
\boxed{W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).}
\]

Work vẫn tuyến tính như cách tuần tự, nhưng depth giảm từ tuyến tính xuống logarithmic. Đây là một thuật toán **work-efficient**.

## 4. Điều kiện kết hợp và thứ tự phép toán

Cây giảm chỉ bảo toàn kết quả khi phép toán có tính kết hợp:

\[
(a\otimes b)\otimes c=a\otimes(b\otimes c).
\]

Nếu phép toán không giao hoán, ta vẫn có thể dùng cây cân bằng miễn là giữ nguyên thứ tự trái–phải của các phần tử. Tính kết hợp cho phép đổi cách đặt ngoặc; nó không cho phép hoán đổi tùy ý thứ tự phần tử.

Ví dụ:

- Cộng số nguyên không tràn là phép toán kết hợp.
- Nhân ma trận có tính kết hợp nhưng không giao hoán; cây phải giữ thứ tự nhân.
- Nối chuỗi có tính kết hợp về mặt nội dung, nhưng chi phí sao chép chuỗi cần được phân tích riêng.

Số thực dấu phẩy động có sai số làm tròn. Trong tính toán máy, \((a+b)+c\) có thể khác \(a+(b+c)\) do làm tròn, dù phép cộng thực chính xác có tính kết hợp. Vì vậy, reduction song song trên số thực có thể cho kết quả khác phép cộng tuần tự; ứng dụng cần chấp nhận sai số hoặc dùng phương pháp bảo đảm tính tái lập.

## 5. Cận dưới cho phép reduction

Với reduction nhị phân, mỗi phép toán kết hợp tối đa hai giá trị. Để kết hợp \(n\) giá trị thành một kết quả cần ít nhất \(n-1\) phép kết hợp:

\[
W(n)=\Omega(n).
\]

Vì cây nhị phân có fan-in 2, một đường sâu \(D\) chỉ có thể phụ thuộc vào tối đa \(2^D\) lá. Để kết hợp \(n\) đầu vào:

\[
2^D\ge n
\quad\Rightarrow\quad
D\ge\lceil\log_2 n\rceil.
\]

Cây cân bằng đạt cả hai cận:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).
\]

Cận depth này dựa trên giả định mỗi nút có fan-in bị chặn bởi 2. Nếu phần cứng cung cấp một phép reduction có fan-in lớn hơn, cần thay đổi mô hình và tính chi phí của thao tác đó.

## 6. Tổng theo khối trên P bộ xử lý

Một cách triển khai thực tế là chia mảng thành \(P\) đoạn gần bằng nhau:

1. Mỗi bộ xử lý cộng tuần tự đoạn của mình.
2. Các tổng cục bộ được đưa vào một cây reduction.

Mỗi đoạn có khoảng \(n/P\) phần tử. Work vẫn là:

\[
W(n)=\Theta(n).
\]

Đường dài nhất gồm phần cộng cục bộ và cây gom tổng:

\[
D_P(n)=O(n/P+\log P).
\]

Vì vậy, thời gian trên \(P\) bộ xử lý có thể đạt:

\[
T_P(n)=O(n/P+\log P)
\]

trong mô hình lý tưởng. Cách này giảm overhead so với tạo một tác vụ riêng cho từng cặp phần tử khi \(n\) rất lớn và \(P\) hữu hạn.

Nếu các đoạn có kích thước lệch nhau, bộ xử lý nhận đoạn dài nhất có thể quyết định thời gian pha cục bộ. Nên chia cân bằng hoặc dùng lịch động khi chi phí từng phần tử khác nhau.

## 7. Quét tiền tố là gì?

Cho dãy \(x_1,\ldots,x_n\) và phép toán kết hợp \(\otimes\). Prefix scan tạo tất cả kết quả tiền tố:

\[
y_i=x_1\otimes x_2\otimes\cdots\otimes x_i.
\]

Với phép cộng:

\[
y_i=\sum_{j=1}^{i}x_j.
\]

Ví dụ đầu vào:

\[
[3,1,4,2]
\]

có inclusive prefix sum:

\[
[3,4,8,10].
\]

Scan khác reduction:

- Reduction chỉ trả về một giá trị cuối cùng.
- Scan trả về \(n\) giá trị tiền tố.

Scan là nền tảng cho compact/filter, phân bổ vị trí ghi, xây histogram, radix sort, tính offset và nhiều thuật toán song song khác.

## 8. Inclusive scan và exclusive scan

Với phép toán có phần tử đơn vị \(e\), ta phân biệt:

**Inclusive scan:**

\[
y_i=x_1\otimes\cdots\otimes x_i.
\]

**Exclusive scan:**

\[
z_1=e,\qquad
z_i=x_1\otimes\cdots\otimes x_{i-1}\quad(i>1).
\]

Với phép cộng, phần tử đơn vị là 0. Ví dụ:

| Đầu vào | Inclusive scan | Exclusive scan |
|---|---|---|
| \([3,1,4,2]\) | \([3,4,8,10]\) | \([0,3,4,8]\) |

Exclusive scan rất hữu ích khi cần xác định vị trí ghi của từng phần tử được chọn. Nếu phần tử thứ \(i\) được giữ lại, giá trị prefix trước nó có thể cho biết số phần tử đã được ghi trước vị trí đó.

## 9. Vì sao scan khó hơn reduction?

Reduction chỉ cần một đường gom các kết quả về một nút gốc. Scan phải tạo tất cả \(n\) prefix, và mỗi prefix có quan hệ phụ thuộc với các phần tử đứng trước nó.

Một cách tuần tự tính:

~~~text
prefix_sequential(x):
    s = identity
    for i = 1 to n:
        s = s op x[i]
        output[i] = s
    return output
~~~

Thuật toán có:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(n).
\]

Ta muốn giữ work tuyến tính nhưng giảm depth xuống logarithmic. Cây scan song song đạt mục tiêu đó nhờ hai pha: upsweep để xây tổng các đoạn và downsweep để phân phối prefix cho từng đoạn.

## 10. Blelloch scan: ý tưởng hai pha

Blelloch scan sử dụng một cây nhị phân cân bằng.

**Pha upsweep (reduce):**

- Ghép các phần tử lân cận thành tổng đoạn.
- Ở tầng tiếp theo, ghép các tổng đoạn.
- Tiếp tục cho đến khi gốc chứa tổng của toàn bộ dãy.

**Pha downsweep:**

- Đặt prefix trước toàn dãy bằng phần tử đơn vị \(e\) ở gốc.
- Truyền prefix của đoạn trái xuống cây.
- Prefix của đoạn phải bằng prefix trước nút kết hợp với tổng đoạn trái.
- Tiếp tục cho đến các lá; mỗi lá nhận prefix đứng trước phần tử tương ứng.

Hai pha đều có \(\Theta(\log n)\) tầng. Mỗi tầng thực hiện tổng cộng \(O(n)\) công việc qua các nút đang hoạt động; tổng số nút của cây là \(O(n)\).

Do đó:

\[
\boxed{W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).}
\]

Đối với inclusive scan, sau khi có exclusive prefix \(z_i\), ta tính:

\[
y_i=z_i\otimes x_i.
\]

Phần chuyển đổi này cần \(O(n)\) work và \(O(1)\) depth bổ sung nếu các phép kết hợp cuối chạy song song.

## 11. Minh họa upsweep và downsweep

Với đầu vào:

\[
[a,b,c,d]
\]

và phép toán kết hợp \(\otimes\), upsweep tạo:

\[
u=a\otimes b,\qquad v=c\otimes d,
\]

sau đó:

\[
r=u\otimes v.
\]

Ở downsweep, gốc nhận prefix \(e\). Nhánh trái nhận \(e\), nhánh phải nhận:

\[
e\otimes u=u.
\]

Tiếp tục xuống lá:

- Lá \(a\) nhận \(e\).
- Lá \(b\) nhận \(e\otimes a=a\).
- Lá \(c\) nhận \(u=a\otimes b\).
- Lá \(d\) nhận \(u\otimes c\).

Đây là exclusive scan:

\[
[e,\ a,\ a\otimes b,\ a\otimes b\otimes c].
\]

Inclusive scan được tạo bằng cách kết hợp mỗi prefix với phần tử tương ứng. Nếu \(\otimes\) không giao hoán, thứ tự kết hợp phải luôn là prefix bên trái trước, đoạn hiện tại bên phải sau.

## 12. Mảng có số phần tử không phải lũy thừa của 2

Cây cân bằng đơn giản thường dễ mô tả khi \(n=2^k\). Nếu \(n\) không phải lũy thừa của 2, có thể:

1. Đệm đến lũy thừa của 2 tiếp theo bằng phần tử đơn vị \(e\); hoặc
2. Dùng cây nhị phân không hoàn chỉnh và ghép các đoạn có kích thước gần nhau.

Gọi \(q=2^{\lceil\log_2n\rceil}\). Ta có:

\[
n\le q<2n.
\]

Do đó, đệm làm kích thước cây tăng nhiều nhất một hệ số nhỏ hơn 2. Với phép toán có identity:

\[
W(n)=O(q)=O(n),\qquad D(n)=O(\log q)=O(\log n).
\]

Các lá đệm không làm thay đổi prefix của dữ liệu thật vì \(e\) là phần tử đơn vị:

\[
x\otimes e=e\otimes x=x.
\]

Nếu phép toán chỉ có tính kết hợp mà không có phần tử đơn vị, cần xử lý lá thiếu bằng cây không hoàn chỉnh hoặc một quy tắc riêng; không thể tự ý đệm bằng 0 cho mọi phép toán.

## 13. Hillis–Steele scan và đánh đổi work-depth

Một cách scan khác là Hillis–Steele. Ở vòng \(j\), mỗi vị trí \(i\) đủ xa sẽ kết hợp giá trị hiện tại với giá trị cách \(2^j\) vị trí trước đó.

Số vòng là:

\[
\lceil\log_2 n\rceil.
\]

Mỗi vòng có thể cập nhật \(O(n)\) vị trí song song. Vì vậy:

\[
W(n)=\Theta(n\log n),\qquad
D(n)=\Theta(\log n).
\]

Hillis–Steele có depth logarithmic nhưng work lớn hơn tuyến tính một hệ số \(\log n\). Blelloch scan giảm work xuống \(\Theta(n)\) trong khi vẫn giữ depth \(\Theta(\log n)\).

Đây là ví dụ quan trọng: chỉ tối thiểu hóa depth chưa đủ. Một thuật toán có depth thấp nhưng work quá lớn có thể cần nhiều tài nguyên hơn và kém hiệu quả hơn khi số bộ xử lý hữu hạn.

## 14. Cận dưới cho prefix scan

Với scan trên \(n\) phần tử, đầu ra có \(n\) prefix. Nếu cần xuất tường minh mọi kết quả, riêng việc ghi đầu ra cần:

\[
W(n)=\Omega(n).
\]

Trong mô hình phép toán kết hợp nhị phân, prefix cuối cùng là reduction của cả \(n\) đầu vào. Đường tính toán để kết hợp chúng có depth ít nhất:

\[
D(n)=\Omega(\log n).
\]

Blelloch scan đạt:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n),
\]

nên work và depth đều tối ưu về bậc trong mô hình này.

Cận depth phụ thuộc fan-in bị chặn và chi phí kết hợp đơn vị. Nếu phần cứng cung cấp phép toán scan chuyên dụng hoặc primitive có fan-in khác, cần nêu mô hình tương ứng.

## 15. Ứng dụng: compact/filter song song

Cho mảng \(x_1,\ldots,x_n\) và điều kiện giữ lại phần tử \(i\) nếu \(p_i=1\), ngược lại bỏ đi.

Ta cần xác định vị trí mới của từng phần tử được giữ. Tạo mảng cờ:

\[
p_i=
\begin{cases}
1,&\text{nếu giữ }x_i,\\
0,&\text{nếu bỏ }x_i.
\end{cases}
\]

Exclusive prefix sum:

\[
z_i=\sum_{j=1}^{i-1}p_j
\]

cho biết có bao nhiêu phần tử được giữ trước vị trí \(i\). Nếu \(p_i=1\), phần tử \(x_i\) được ghi vào vị trí \(z_i+1\) trong mảng kết quả đánh chỉ số từ 1.

Các bước:

1. Tính cờ \(p_i\) song song.
2. Scan để tính vị trí đích.
3. Ghi mỗi phần tử được giữ vào vị trí riêng.

Work là \(\Theta(n)\) nếu predicate có chi phí hằng số. Scan có depth \(\Theta(\log n)\); bước tính cờ và ghi có thể chạy song song. Tổng work vẫn \(\Theta(n)\), depth logarithmic trong mô hình lý tưởng.

## 16. Chia để trị: recurrence cho work

Một thuật toán chia để trị thường:

1. Chia bài toán thành các bài toán con.
2. Giải các bài toán con.
3. Kết hợp kết quả.

Nếu tạo \(a\) bài toán con kích thước \(n/b\), và phần chia/kết hợp có work \(g(n)\), recurrence work thường có dạng:

\[
W(n)=aW(n/b)+g(n).
\]

Đây là recurrence của tổng lượng công việc vì tất cả bài toán con đều phải được giải. Nếu các bài toán con độc lập, chúng có thể chạy đồng thời, nhưng tổng work vẫn cộng lại.

Ví dụ:

\[
W(n)=2W(n/2)+\Theta(n)
\]

có nghiệm:

\[
W(n)=\Theta(n\log n).
\]

Đây là tổng work của một thuật toán có hai nhánh con và phần kết hợp tuyến tính.

## 17. Chia để trị: recurrence cho depth

Nếu các bài toán con độc lập và có thể chạy đồng thời, thời gian của các nhánh con không cộng lại. Nhánh chậm nhất quyết định thời gian chờ trước khi kết hợp:

\[
D(n)=\max_i D_i(n/b)+h(n),
\]

trong đó \(h(n)\) là depth của phần chia/kết hợp nằm trên đường phụ thuộc.

Với \(a\) nhánh con cùng kích thước:

\[
\boxed{D(n)=D(n/b)+h(n).}
\]

Đây là khác biệt cốt lõi với recurrence work:

- Work cộng chi phí của mọi nhánh.
- Depth đi theo nhánh dài nhất, rồi cộng phần công việc phụ thuộc sau các nhánh.

Nếu các bài toán con không độc lập hoặc phần kết hợp phụ thuộc từng kết quả theo chuỗi, recurrence depth phải phản ánh các cạnh phụ thuộc thực tế thay vì dùng công thức song song một cách máy móc.

## 18. Ví dụ: parallel mergesort

Mergesort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai nửa đã sắp xếp.

Hai lời gọi đệ quy trên hai nửa độc lập và có thể chạy song song. Phần trộn cũng có thể được triển khai song song bằng một thuật toán merge work-efficient có:

\[
W_{\mathrm{merge}}(n)=\Theta(n),
\qquad
D_{\mathrm{merge}}(n)=\Theta(\log n).
\]

Khi đó work của mergesort:

\[
W(n)=2W(n/2)+\Theta(n)
=\Theta(n\log n).
\]

Depth:

\[
D(n)=D(n/2)+\Theta(\log n).
\]

Cộng qua \(\log n\) mức đệ quy:

\[
D(n)=\Theta(\log^2 n).
\]

Vì vậy parallel mergesort work-efficient có:

\[
\boxed{
W(n)=\Theta(n\log n),\qquad
D(n)=\Theta(\log^2 n).
}
\]

Parallelism:

\[
\frac{W(n)}{D(n)}
=\Theta\left(\frac{n}{\log n}\right).
\]

Thuật toán có thể khai thác nhiều bộ xử lý, nhưng depth vẫn tăng theo \(\log^2 n\) do các pha trộn nối tiếp qua các mức đệ quy.

## 19. Nếu phần merge chạy tuần tự

Giả sử hai nửa được sắp xếp song song nhưng bước merge dùng thuật toán tuần tự có:

\[
W_{\mathrm{merge}}(n)=\Theta(n),
\qquad
D_{\mathrm{merge}}(n)=\Theta(n).
\]

Work vẫn:

\[
W(n)=2W(n/2)+\Theta(n)
=\Theta(n\log n).
\]

Nhưng depth:

\[
D(n)=D(n/2)+\Theta(n)
=\Theta(n).
\]

Do đó:

\[
\frac WD=\Theta(\log n).
\]

Parallelism giảm mạnh. Dù hai lời gọi sắp xếp con chạy đồng thời, một phép trộn tuần tự ở mỗi mức vẫn tạo đường phụ thuộc dài. Ví dụ này cho thấy phần kết hợp có thể quyết định khả năng song song của toàn bộ thuật toán.

## 20. Ví dụ recurrence depth với các kiểu kết hợp khác nhau

Giả sử có hai bài toán con kích thước \(n/2\):

| Phần kết hợp | Recurrence depth | Nghiệm điển hình |
|---|---|---|
| \(O(1)\) depth | \(D(n)=D(n/2)+O(1)\) | \(O(\log n)\) |
| \(O(\log n)\) depth | \(D(n)=D(n/2)+O(\log n)\) | \(O(\log^2 n)\) |
| \(O(n)\) tuần tự | \(D(n)=D(n/2)+O(n)\) | \(O(n)\) |

Trong cả ba trường hợp, work có thể giống nhau nếu phần kết hợp có cùng số phép toán. Depth khác nhau vì cấu trúc phụ thuộc của phần kết hợp khác nhau.

## 21. Work-efficiency

Một thuật toán song song được gọi là work-efficient nếu work của nó cùng bậc với thời gian của thuật toán tuần tự tốt nhất hoặc một thuật toán tuần tự tham chiếu phù hợp:

\[
W_{\mathrm{parallel}}(n)
=\Theta(T_{\mathrm{sequential}}(n)).
\]

Ví dụ:

- Cây reduction có work \(\Theta(n)\), cùng bậc với tổng tuần tự.
- Blelloch scan có work \(\Theta(n)\), cùng bậc với scan tuần tự.
- Hillis–Steele scan có work \(\Theta(n\log n)\), lớn hơn scan tuần tự tuyến tính một hệ số \(\log n\), nên không work-efficient theo tiêu chuẩn này.
- Parallel mergesort có work \(\Theta(n\log n)\), cùng bậc với comparison mergesort tuần tự.

Work-efficiency giúp tránh thuật toán tạo quá nhiều tác vụ hoặc phép toán chỉ để giảm depth. Tuy nhiên, work-efficient chưa chắc nhanh trên phần cứng thật nếu locality kém hoặc overhead giao tiếp lớn.

## 22. Brent và cách đọc recurrence work-depth

Sau khi có \(W(n)\) và \(D(n)\), ta có thể ước lượng thời gian trên \(P\) bộ xử lý:

\[
T_P(n)=O(W(n)/P+D(n)).
\]

Ví dụ với scan work-efficient:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n),
\]

nên:

\[
T_P(n)=O(n/P+\log n).
\]

Với parallel mergesort:

\[
T_P(n)=O(n\log n/P+\log^2 n).
\]

Các biểu thức này là cận trong mô hình lý tưởng. Khi số bộ xử lý vượt quá \(W/D\), thành phần depth chi phối và tăng thêm \(P\) không thể giảm thời gian dưới depth.

## 23. Tác vụ có chi phí không đồng nhất

Trong thực tế, phép toán không nhất thiết có cùng thời lượng. Ví dụ, một phép nhân số nguyên lớn có thể đắt hơn phép cộng; một nhánh đệ quy có thể xử lý dữ liệu lớn hơn nhánh còn lại.

Khi đó:

- Work là tổng chi phí của mọi tác vụ.
- Depth là tổng chi phí trên đường phụ thuộc đắt nhất.
- Recurrence work cộng chi phí mọi bài toán con.
- Recurrence depth lấy nhánh con chậm nhất nếu các nhánh chạy song song.

Nếu thời lượng của các nhánh khác nhau:

\[
D(n)=\max\{D_1(n),D_2(n),\ldots,D_a(n)\}+h(n).
\]

Không thể thay max bằng một nhánh trung bình nếu muốn chứng minh worst-case. Với thuật toán ngẫu nhiên hoặc dữ liệu phân phối, kỳ vọng có thể được phân tích riêng nhưng phải nêu rõ loại bảo đảm.

## 24. Overhead tạo tác vụ và ngưỡng song song

Work-depth cơ bản thường xem việc tạo và lập lịch tác vụ là miễn phí. Trong hệ thống thật, mỗi task có thể phát sinh:

- Chi phí tạo task và đưa vào hàng đợi.
- Chi phí đồng bộ khi chờ kết quả.
- Chi phí truyền dữ liệu giữa lõi hoặc thiết bị.
- Chi phí chuyển ngữ cảnh và tranh chấp bộ nhớ.

Nếu mỗi tác vụ chỉ làm vài phép toán, overhead có thể lớn hơn công việc hữu ích. Một cách phổ biến là gom nhiều phần tử thành một block để mỗi task xử lý một đoạn.

Khi phân tích block size, cần cân bằng:

- Block quá nhỏ: nhiều task, overhead lập lịch cao.
- Block quá lớn: ít task, bộ xử lý có thể nhàn rỗi hoặc mất cân bằng tải.
- Block vừa phải: đủ task để lấp đầy máy nhưng mỗi task có đủ công việc để bù overhead.

Vì vậy, cận \(O(W/P+D)\) nên được xem là mốc lý tưởng; benchmark cần đo thêm overhead thực.

## 25. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ đếm work mà bỏ depth | Không thấy chuỗi phụ thuộc giới hạn song song | Vẽ DAG và tìm critical path |
| Cộng work của các nhánh để tính depth | Các nhánh độc lập chạy đồng thời | Dùng max depth của các nhánh |
| Dùng max thay cho tổng work | Mọi nhánh vẫn phải thực hiện | Cộng work của tất cả nhánh |
| Cho rằng reduction có \(O(1)\) depth | Fan-in hữu hạn tạo cây nhiều tầng | Tính độ sâu cây, thường \(\Theta(\log n)\) |
| Dùng scan Hillis–Steele rồi gọi work tuyến tính | Mỗi vòng cập nhật nhiều vị trí | Tính \(W=\Theta(n\log n)\) |
| Dùng đệm 0 cho phép toán bất kỳ | Phần tử đơn vị phụ thuộc phép toán | Xác định identity hoặc dùng cây không hoàn chỉnh |
| Đổi thứ tự toán hạng khi phép toán không giao hoán | Kết quả có thể thay đổi | Giữ thứ tự trái–phải trong cây |
| Xem phép cộng số thực luôn kết hợp | Làm tròn dấu phẩy động có thể thay đổi kết quả | Nêu quy tắc sai số/tính tái lập |
| Chỉ tối ưu depth | Work có thể tăng quá nhiều | Đánh giá cả work-efficiency |
| Bỏ overhead task và đồng bộ | Cận lý tưởng có thể xa thực tế | Đo và tính chi phí triển khai |
| Dùng recurrence depth của nhánh con tuần tự | Bỏ qua khả năng chạy song song giữa các nhánh | Dùng max khi các nhánh độc lập |

## 26. Quy trình phân tích work-depth

Với một thuật toán tổng, scan hoặc chia để trị:

1. **Xác định mô hình.** Tác vụ đơn vị hay có trọng số; phép toán có kết hợp không?
2. **Vẽ DAG.** Biểu diễn tác vụ và các cạnh phụ thuộc.
3. **Tính work.** Cộng số tác vụ hoặc tổng trọng số.
4. **Tính depth.** Tìm đường phụ thuộc dài nhất.
5. **Lập recurrence work.** Cộng work của mọi bài toán con và phần chia/kết hợp.
6. **Lập recurrence depth.** Lấy nhánh chậm nhất khi các nhánh độc lập, rồi cộng phần kết hợp phụ thuộc.
7. **Giải recurrence.** Dùng cây đệ quy hoặc định lý phù hợp cho work và depth riêng.
8. **Kiểm tra work-efficiency.** So sánh với thuật toán tuần tự tham chiếu.
9. **Tính parallelism.** Dùng \(W/D\) để ước lượng mức song song.
10. **Ước lượng thời gian trên P bộ xử lý.** Dùng cận dưới \(\max(W/P,D)\) và cận trên Brent \(O(W/P+D)\).
11. **Xét chi phí thực.** Giao tiếp, bộ nhớ, I/O, đồng bộ và lập lịch.
12. **Xác minh bằng thực nghiệm.** Đo work, span ước lượng, speedup, efficiency và overhead.

## 27. Bài tập tự kiểm tra

### Bài 1

Một reduction nhị phân trên \(n\) phần tử có work và depth tối ưu theo bậc nào?

**Đáp án:**

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).
\]

### Bài 2

Vì sao cây reduction có thể giữ thứ tự kết quả cho phép toán kết hợp nhưng không giao hoán?

**Đáp án:** Cây chỉ thay đổi cách đặt ngoặc; nếu luôn giữ các đoạn trái trước đoạn phải thì thứ tự toán hạng không đổi.

### Bài 3

Blelloch scan có work và depth theo bậc nào?

**Đáp án:**

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).
\]

### Bài 4

Hillis–Steele scan có \(O(\log n)\) vòng và mỗi vòng cập nhật \(O(n)\) vị trí. Work là bao nhiêu?

**Đáp án:**

\[
\Theta(n\log n).
\]

### Bài 5

Với parallel mergesort dùng parallel merge có work \(\Theta(n)\) và depth \(\Theta(\log n)\), work và depth của toàn thuật toán là bao nhiêu?

**Đáp án:**

\[
W(n)=\Theta(n\log n),\qquad D(n)=\Theta(\log^2 n).
\]

### Bài 6

Nếu phần merge của mergesort chạy tuần tự với depth \(\Theta(n)\), depth toàn thuật toán có bậc nào?

**Đáp án:**

\[
D(n)=D(n/2)+\Theta(n)=\Theta(n).
\]

### Bài 7

Với \(W=10^6\), \(D=100\), \(P=1000\), cận dưới và cận trên Brent có bậc ra sao?

**Đáp án:** Cận dưới là \(\max(1000,100)=1000\). Cận trên là \(O(1000+100)=O(1100)\), cùng bậc với cận dưới trong mô hình lý tưởng.

## 28. Kết luận

Phân tích work-depth tách tổng công việc khỏi chuỗi phụ thuộc dài nhất. Với \(P\) bộ xử lý, mọi lịch phải thỏa:

\[
T_P\ge\max\{W/P,D\},
\]

và lịch tham lam phù hợp có cận trên \(O(W/P+D)\) trong mô hình lý tưởng. Cây reduction và Blelloch scan đạt work tuyến tính cùng depth logarithmic; Hillis–Steele scan có depth logarithmic nhưng work tăng lên \(\Theta(n\log n)\). Trong chia để trị, work cộng chi phí mọi nhánh, còn depth đi theo nhánh chậm nhất khi các nhánh độc lập rồi cộng phần kết hợp phụ thuộc. Parallel mergesort minh họa cách depth của bước merge quyết định parallelism của toàn thuật toán.

Một phân tích tốt phải nêu giả định về tính kết hợp, fan-in, thời lượng tác vụ, thứ tự toán hạng và chi phí giao tiếp. Work-efficiency là điều kiện quan trọng để thuật toán song song không tiêu tốn quá nhiều phép toán; depth thấp giúp khai thác nhiều bộ xử lý. Cuối cùng, overhead lập lịch, đồng bộ, bộ nhớ và I/O cần được xem xét khi chuyển từ mô hình lý thuyết sang triển khai thực tế.
