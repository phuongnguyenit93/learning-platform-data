# Mức song song khả dụng W/S

Khi một thuật toán được chạy trên nhiều bộ xử lý, câu hỏi quan trọng không chỉ là có bao nhiêu bộ xử lý, mà còn là tại mỗi thời điểm có bao nhiêu công việc độc lập sẵn sàng thực hiện. Một chương trình có thể chứa hàng triệu phép toán nhưng vẫn khó tăng tốc nếu phần lớn phép toán phải chờ kết quả của bước trước.

Mô hình work-span mô tả khả năng song song bằng hai đại lượng:

- **Work \(W\):** tổng khối lượng công việc của thuật toán, thường là tổng số phép toán hoặc tổng thời gian xử lý của tất cả tác vụ.
- **Span \(S\):** độ dài đường phụ thuộc dài nhất trong đồ thị tác vụ, còn gọi là critical path. Đây là thời gian tối thiểu khi có số bộ xử lý không giới hạn trong mô hình lý tưởng.

Tỷ số:

\[
\mathcal{P}=\frac{W}{S}
\]

được gọi là **mức song song khả dụng** (parallelism) của thuật toán. Nó biểu thị mức độ song song trung bình mà cấu trúc phụ thuộc của thuật toán có thể khai thác. Nếu \(W/S\) nhỏ, thêm nhiều bộ xử lý sẽ nhanh chóng gặp giới hạn do đường găng. Nếu \(W/S\) lớn, thuật toán có tiềm năng sử dụng nhiều bộ xử lý hơn, dù hiệu quả thực tế còn phụ thuộc cách lập lịch, kích thước tác vụ, giao tiếp và tranh chấp tài nguyên.

Bài học này xây dựng mô hình work-span, cách đọc đồ thị phụ thuộc, cách tính \(W\), \(S\) và \(W/S\), các cận thời gian trên \(P\) bộ xử lý, rồi áp dụng vào phép rút gọn song song, tổng mảng và các vòng lặp có phụ thuộc. Bài học cũng phân biệt parallelism trung bình với số tác vụ đồng thời tại một thời điểm, và giải thích vì sao một cận lý thuyết lớn chưa chắc tạo ra tốc độ tốt trên phần cứng thực tế.

Bài học thuộc chương **Phân tích song song** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Vì vậy, khi phân tích W/S cần xác định rõ mô hình tác vụ, chi phí mỗi tác vụ, quan hệ phụ thuộc, số bộ xử lý và các chi phí giao tiếp được tính hay bỏ qua. Không có ghi chú bổ sung cho bài học này.

## 1. Mô hình work-span

Mô hình work-span xem thuật toán song song như một tập các tác vụ có quan hệ phụ thuộc. Tác vụ chỉ được bắt đầu khi mọi tác vụ tiền nhiệm của nó đã hoàn thành.

### 1.1. Work \(W\)

Work là tổng công việc mà thuật toán phải thực hiện nếu cộng chi phí của tất cả tác vụ:

\[
W=\sum_{v\in V}w(v),
\]

trong đó \(V\) là tập tác vụ và \(w(v)\) là chi phí của tác vụ \(v\).

Nếu mọi tác vụ là một phép toán có chi phí đơn vị, \(W=|V|\), tức tổng số tác vụ.

Trên một bộ xử lý, không có hai tác vụ nào chạy đồng thời. Trong mô hình lý tưởng, thời gian chạy tuần tự là:

\[
T_1=W.
\]

Với tác vụ có trọng số khác nhau, work là tổng thời lượng xử lý tuần tự của mọi tác vụ, không đơn giản là số nút.

### 1.2. Span \(S\)

Span là tổng chi phí trên đường phụ thuộc dài nhất của đồ thị tác vụ:

\[
S=\max_{\pi}\sum_{v\in\pi}w(v),
\]

trong đó \(\pi\) chạy qua một đường hợp lệ từ tác vụ đầu đến tác vụ cuối.

Đường dài nhất này gọi là **critical path** hoặc đường găng. Một tác vụ trên đường găng không thể được bỏ qua bằng cách thêm bộ xử lý, vì tác vụ sau phải chờ tác vụ trước.

Nếu có vô hạn bộ xử lý và không có chi phí lập lịch, mọi tác vụ độc lập có thể chạy ngay khi sẵn sàng. Thời gian hoàn thành lý tưởng khi đó là:

\[
T_\infty=S.
\]

Do đó, work đo tổng lượng công việc, còn span đo giới hạn do phụ thuộc.

### 1.3. Một ví dụ nhỏ

Xét các tác vụ:

- \(A\) và \(B\) độc lập.
- \(C\) chỉ chạy sau khi \(A\) hoàn thành.
- \(D\) chỉ chạy sau khi cả \(B\) và \(C\) hoàn thành.

Nếu mỗi tác vụ tốn một đơn vị thời gian, work là:

\[
W=4.
\]

Đường dài nhất là \(A\rightarrow C\rightarrow D\), nên:

\[
S=3.
\]

Với vô hạn bộ xử lý, \(A\) và \(B\) chạy cùng lúc, tiếp theo \(C\), rồi \(D\). Thời gian lý tưởng là 3. Trên một bộ xử lý, cần 4 đơn vị thời gian.

### 1.4. Đồ thị tác vụ

Một đồ thị phụ thuộc thường được biểu diễn bằng DAG (directed acyclic graph):

- Nút là tác vụ.
- Cạnh \(u\rightarrow v\) có nghĩa \(v\) phải đợi \(u\).
- DAG không có chu trình vì một tác vụ không thể phụ thuộc vòng vào chính nó.

Ví dụ:

~~~text
       A       B
        \     /
          C
          |
          D
~~~

Ở đây \(A\) và \(B\) độc lập; \(C\) chờ cả hai; \(D\) chờ \(C\). Nếu mỗi nút có chi phí một, \(W=4\), \(S=3\).

## 2. Mức song song khả dụng \(W/S\)

Mức song song khả dụng được định nghĩa:

\[
\boxed{\mathcal{P}=\frac{W}{S}}
\]

Đại lượng này không có đơn vị nếu \(W\) và \(S\) được đo cùng một đơn vị công việc hoặc thời gian.

### 2.1. Cách diễn giải

- \(W\) lớn nghĩa là thuật toán có nhiều công việc tổng cộng.
- \(S\) nhỏ nghĩa là công việc đó không bị xếp thành một chuỗi phụ thuộc quá dài.
- \(W/S\) lớn nghĩa là thuật toán có nhiều cơ hội khai thác thực thi đồng thời.
- \(W/S\) nhỏ nghĩa là phần phụ thuộc tuần tự chiếm tỷ lệ lớn.

Trong mô hình lý tưởng:

\[
\mathcal{P}=\frac{T_1}{T_\infty}.
\]

Vì \(T_1=W\) và \(T_\infty=S\), tỷ số này chính là tốc độ tăng tối đa giữa chạy tuần tự và chạy với số bộ xử lý không giới hạn.

### 2.2. Giới hạn của cách diễn giải

\(W/S\) là mức song song trung bình trên toàn bộ thời gian của đường găng. Nó không khẳng định rằng tại mọi thời điểm đều có đúng \(W/S\) tác vụ sẵn sàng.

Một DAG có thể có:

- Một giai đoạn đầu với hàng nghìn tác vụ độc lập.
- Một giai đoạn cuối chỉ có một chuỗi phụ thuộc dài.

Tỷ số \(W/S\) có thể lớn, nhưng số tác vụ sẵn sàng ở giai đoạn cuối vẫn rất nhỏ. Vì thế, cần xem cả hình dạng DAG và độ rộng của các lớp tác vụ, không chỉ tỷ số tổng.

### 2.3. Ví dụ tính nhanh

Giả sử một thuật toán có:

\[
W=1200,\qquad S=120.
\]

Khi đó:

\[
\mathcal{P}=\frac{1200}{120}=10.
\]

Thuật toán có mức song song khả dụng trung bình bằng 10. Điều đó cho biết tốc độ lý tưởng không thể vượt quá 10 lần so với chạy tuần tự, kể cả khi có vô hạn bộ xử lý.

Nếu có 4 bộ xử lý, có thể còn đủ công việc để giữ các bộ xử lý bận phần lớn thời gian. Nếu có 64 bộ xử lý, số bộ xử lý vượt xa mức song song trung bình và nhiều bộ xử lý có thể phải chờ.

## 3. Cận thời gian trên \(P\) bộ xử lý

Gọi \(T_P\) là thời gian hoàn thành thuật toán khi có \(P\) bộ xử lý giống nhau.

Hai cận dưới cơ bản là:

\[
T_P\ge\frac{W}{P}
\]

và:

\[
T_P\ge S.
\]

Kết hợp lại:

\[
\boxed{
T_P\ge\max\left(\frac{W}{P},S\right)
}
\]

### 3.1. Cận work

\(P\) bộ xử lý trong thời gian \(T_P\) có tổng năng lực xử lý tối đa \(PT_P\). Vì phải hoàn thành \(W\) đơn vị work:

\[
PT_P\ge W
\quad\Rightarrow\quad
T_P\ge W/P.
\]

Đây là cận do tổng khối lượng công việc.

### 3.2. Cận span

Các tác vụ trên đường găng phải được thực hiện theo đúng thứ tự phụ thuộc. Thêm bộ xử lý không thể chạy hai tác vụ phụ thuộc cùng lúc. Vì vậy:

\[
T_P\ge S.
\]

Đây là cận do cấu trúc tuần tự bắt buộc.

### 3.3. Cận kết hợp

Cận work và span cho biết thời gian không thể nhỏ hơn đại lượng nào lớn hơn:

\[
T_P\ge\max(W/P,S).
\]

Một cận trên thường dùng cho lịch tham lam (greedy/list scheduling) trong mô hình tác vụ lý tưởng là:

\[
T_P\le \frac{W}{P}+O(S).
\]

Với các giả định lập lịch thích hợp, có thể viết một dạng cụ thể hơn:

\[
T_P\le \frac{W}{P}+\left(1-\frac1P\right)S.
\]

Các hằng số và điều kiện áp dụng phụ thuộc định nghĩa scheduler và mô hình DAG. Ý nghĩa chính là thời gian có thể được chặn bởi tổng của phần work chia cho số bộ xử lý và phần span.

### 3.4. Định lý Brent

Định lý Brent cho phép chuyển một DAG có work \(W\) và span \(S\) thành lịch chạy trên \(P\) bộ xử lý với thời gian có cận dạng:

\[
T_P=O\left(\frac{W}{P}+S\right).
\]

Cận này cho thấy hai thành phần chi phối:

- \(\frac{W}{P}\): thời gian cần thiết để phân phối tổng work lên \(P\) bộ xử lý.
- \(S\): thời gian không thể tránh khỏi do phụ thuộc.

Nếu \(W/P\) lớn hơn \(S\), phần work là nút thắt. Nếu \(S\) lớn hơn \(W/P\), đường găng là nút thắt.

## 4. Speedup và hiệu suất

Tốc độ tăng tốc trên \(P\) bộ xử lý được định nghĩa:

\[
\operatorname{Speedup}(P)=\frac{T_1}{T_P}
=\frac{W}{T_P}.
\]

Hiệu suất (efficiency) là:

\[
\operatorname{Efficiency}(P)
=
\frac{\operatorname{Speedup}(P)}{P}
=
\frac{W}{PT_P}.
\]

### 4.1. Cận speedup

Từ cận work:

\[
T_P\ge W/P
\]

suy ra:

\[
\operatorname{Speedup}(P)\le P.
\]

Đây là giới hạn tuyến tính: \(P\) bộ xử lý không thể tạo speedup lớn hơn \(P\) trong mô hình này.

Từ cận span:

\[
T_P\ge S
\]

suy ra:

\[
\operatorname{Speedup}(P)\le W/S.
\]

Do đó:

\[
\boxed{
\operatorname{Speedup}(P)
\le
\min\left(P,\frac{W}{S}\right)
}
\]

Đây là lý do \(W/S\) được xem là giới hạn speedup do cấu trúc thuật toán.

### 4.2. Cận hiệu suất

Từ cận speedup:

\[
\operatorname{Efficiency}(P)
\le
\min\left(1,\frac{W}{PS}\right).
\]

Nếu \(P\) lớn hơn nhiều so với \(W/S\), hiệu suất lý tưởng giảm. Khi đó thêm bộ xử lý không tạo ra mức tăng tốc tương ứng.

### 4.3. Ví dụ số

Cho:

\[
W=1000,\qquad S=100.
\]

Mức song song khả dụng:

\[
W/S=10.
\]

| Số bộ xử lý \(P\) | \(W/P\) | Cận dưới \(T_P\ge\max(W/P,S)\) | Speedup tối đa |
|---:|---:|---:|---:|
| 1 | 1000 | 1000 | 1 |
| 2 | 500 | 500 | 2 |
| 4 | 250 | 250 | 4 |
| 8 | 125 | 125 | 8 |
| 10 | 100 | 100 | 10 |
| 16 | 62,5 | 100 | 10 |
| 32 | 31,25 | 100 | 10 |
| 64 | 15,625 | 100 | 10 |

Bảng dùng cận lý tưởng, chưa tính overhead. Khi \(P\) tăng từ 1 lên 8, cận work vẫn chi phối. Từ khoảng 10 bộ xử lý trở lên, span chi phối và speedup tối đa bị chặn ở 10.

## 5. Tính W và S từ DAG

Để tính mức song song khả dụng, cần xác định work và span từ đồ thị tác vụ.

### 5.1. Work của DAG

Nếu mọi nút có chi phí một:

\[
W=|V|.
\]

Nếu nút có trọng số, cộng trọng số tất cả nút:

\[
W=\sum_{v\in V}w(v).
\]

Không cộng độ dài các cạnh trừ khi cạnh biểu diễn một thao tác có chi phí riêng, chẳng hạn truyền dữ liệu.

### 5.2. Span của DAG

Span là đường đi có tổng trọng số lớn nhất. Có thể tính bằng quy hoạch động trên thứ tự topo:

\[
D(v)=w(v)+\max_{u\in pred(v)}D(u),
\]

với \(D(v)=w(v)\) nếu \(v\) không có tiền nhiệm.

Khi đó:

\[
S=\max_{v\in V}D(v).
\]

### 5.3. Thuật toán tính span

~~~text
COMPUTE_WORK_SPAN(DAG):
    W = 0

    for each vertex v:
        W = W + weight(v)

    process vertices in topological order

    for each vertex v:
        if v has no predecessor:
            dist[v] = weight(v)
        else:
            dist[v] = weight(v) +
                      max(dist[u] for u in predecessors(v))

    S = max(dist[v] for all v)
    return W, S, W / S
~~~

Nếu DAG có \(V\) nút và \(E\) cạnh, việc tính thứ tự topo và đường dài nhất trên DAG có thể thực hiện trong:

\[
O(|V|+|E|)
\]

thời gian, sau khi biểu diễn trọng số và số học phù hợp.

### 5.4. Tác vụ có chi phí khác nhau

Nếu một tác vụ là nhân ma trận nhỏ còn tác vụ khác chỉ là phép gán, giả định tất cả nút có chi phí một có thể làm sai lệch kết quả. Có thể gán trọng số dựa trên cận thời gian hoặc mô hình chi phí đã chọn.

Trong phân tích song song thực tế, cũng cần phân biệt:

- Chi phí tính toán của nút.
- Chi phí truyền dữ liệu trên cạnh.
- Chi phí đồng bộ tại điểm hội tụ.
- Chi phí tạo và lập lịch tác vụ.

Nếu các chi phí này đáng kể, hãy đưa chúng vào DAG hoặc mô hình mở rộng.

## 6. Ví dụ: tính tổng mảng bằng reduction

Cho mảng \(n\) số và cần tính tổng tất cả phần tử.

### 6.1. Cộng tuần tự

~~~text
SUM_SEQUENTIAL(A):
    total = 0

    for i = 0 to n - 1:
        total = total + A[i]

    return total
~~~

Có \(n\) phép cộng, nên:

\[
W=\Theta(n).
\]

Các phép cộng phụ thuộc nối tiếp vì phép cộng tiếp theo dùng giá trị tổng hiện tại. Do đó:

\[
S=\Theta(n).
\]

Mức song song khả dụng:

\[
W/S=\Theta(1).
\]

Dù có nhiều phần tử, phiên bản này gần như không có song song nội tại ở cấp phép cộng.

### 6.2. Reduction dạng cây

Ta có thể cộng các cặp phần tử độc lập, rồi cộng các kết quả theo từng tầng:

~~~text
PARALLEL_SUM(A):
    while length(A) > 1:
        create a new array B

        in parallel for each pair (A[2i], A[2i + 1]):
            B[i] = A[2i] + A[2i + 1]

        if one element remains:
            copy it to B

        A = B

    return A[0]
~~~

Ở tầng đầu, có khoảng \(n/2\) phép cộng độc lập. Tầng tiếp theo có khoảng \(n/4\), rồi \(n/8\), cho đến khi còn một giá trị.

Tổng số phép cộng là:

\[
W=\frac n2+\frac n4+\cdots+1=\Theta(n).
\]

Số tầng là:

\[
S=\lceil\log_2 n\rceil
\]

nếu \(n\) là lũy thừa của 2; tổng quát vẫn là \(\Theta(\log n)\) với cây cân bằng.

Vì vậy:

\[
\frac WS=\Theta\left(\frac n{\log n}\right).
\]

Reduction dạng cây có mức song song khả dụng lớn hơn nhiều so với cộng tuần tự.

### 6.3. Ví dụ với 16 phần tử

Với \(n=16\):

- Tầng 1: 8 phép cộng song song.
- Tầng 2: 4 phép cộng.
- Tầng 3: 2 phép cộng.
- Tầng 4: 1 phép cộng.

Work là:

\[
W=8+4+2+1=15.
\]

Span là 4 tầng:

\[
S=4.
\]

Do đó:

\[
W/S=15/4=3{,}75.
\]

Giá trị không nguyên vì đây là mức song song trung bình, không phải số bộ xử lý cố định.

### 6.4. Vì sao cây cân bằng quan trọng?

Nếu mỗi bước chỉ gom một phần tử vào tổng trước đó, độ sâu cây là \(O(n)\). Nếu chia đều thành hai nhóm ở mỗi tầng, độ sâu là \(O(\log n)\).

Với cùng work \(\Theta(n)\), giảm span làm tăng \(W/S\). Đây là cách thiết kế thuật toán song song hiệu quả: giữ work thấp và rút ngắn critical path.

## 7. Ví dụ: map rồi reduce

Nhiều bài toán dữ liệu có hai giai đoạn:

1. Biến đổi từng phần tử độc lập.
2. Gộp kết quả.

Giả sử cần tính tổng các giá trị \(f(A[i])\).

~~~text
MAP_REDUCE(A):
    in parallel for i = 0 to n - 1:
        B[i] = f(A[i])

    return PARALLEL_SUM(B)
~~~

Giả sử mỗi lần gọi \(f\) có work \(w_f\) và span \(s_f\), đồng thời reduction dùng phép cộng đơn vị.

Work:

\[
W=nw_f+\Theta(n).
\]

Span:

\[
S=s_f+\Theta(\log n)
\]

nếu các phép tính \(f(A[i])\) độc lập và có cùng cận span.

Mức song song khả dụng:

\[
\mathcal P=
\frac{nw_f+\Theta(n)}
{s_f+\Theta(\log n)}.
\]

Nếu \(f\) tốn nhiều work nhưng có span nhỏ, giai đoạn map có thể cung cấp nhiều tác vụ độc lập. Nếu \(f\) chứa một chuỗi phụ thuộc dài, span của nó có thể trở thành nút thắt dù có nhiều phần tử.

## 8. Vòng lặp song song và phụ thuộc dữ liệu

Một vòng lặp có nhiều lần lặp chưa chắc có thể chạy song song.

### 8.1. Các lần lặp độc lập

~~~text
for i = 0 to n - 1:
    B[i] = A[i] * A[i]
~~~

Mỗi lần lặp đọc một phần tử và ghi một vị trí riêng. Nếu không có phụ thuộc ẩn, các lần lặp độc lập.

Với mỗi lần lặp có chi phí \(c\):

\[
W=nc,\qquad S=c.
\]

Do đó:

\[
W/S=n.
\]

Mức song song khả dụng tỷ lệ với số phần tử.

### 8.2. Vòng lặp phụ thuộc

~~~text
x = 1

for i = 1 to n:
    x = x * A[i]
~~~

Mỗi vòng lặp cần giá trị \(x\) từ vòng trước. Các lần lặp tạo thành chuỗi phụ thuộc:

\[
W=\Theta(n),\qquad S=\Theta(n),
\]

nên:

\[
W/S=\Theta(1).
\]

Tăng số bộ xử lý không tự động rút ngắn chuỗi này.

### 8.3. Phép quét song song

Một số phép toán kết hợp (associative) có thể chuyển từ chuỗi phụ thuộc sang cây hoặc scan song song. Ví dụ tổng, tích, min, max hoặc phép kết hợp trên một monoid.

Tuy nhiên, phép toán phải thực sự kết hợp theo ngữ nghĩa đang dùng. Với số thực dấu phẩy động, phép cộng không hoàn toàn kết hợp do sai số làm tròn; thay đổi thứ tự cộng có thể thay đổi kết quả. Khi cần kết quả bit-for-bit giống nhau, cần quy định thứ tự hoặc phép cộng chính xác.

### 8.4. Phụ thuộc đọc/ghi

Hai lần lặp có thể ghi vào cùng vị trí, hoặc một lần lặp đọc dữ liệu do lần khác ghi. Khi đó có phụ thuộc dữ liệu hoặc race condition.

Phân tích W/S chỉ đúng với DAG hợp lệ phản ánh mọi phụ thuộc cần thiết. Bỏ sót cạnh phụ thuộc có thể tạo ra lịch song song không đúng.

## 9. Mức song song trung bình và độ rộng tại từng thời điểm

\(W/S\) không đồng nghĩa với độ rộng cực đại của DAG.

### 9.1. Độ rộng (width)

Một lớp tác vụ đồng thời là tập các nút không phụ thuộc lẫn nhau trong cùng một lát lịch. Độ rộng lớn nhất của DAG liên quan đến số tác vụ có thể chạy cùng lúc tại một thời điểm.

Một DAG có thể có:

- Độ rộng cực đại rất lớn.
- Span cũng lớn.
- \(W/S\) chỉ ở mức vừa phải.

Ngược lại, một DAG có thể có nhiều work và span nhỏ nhưng các lớp tác vụ phân bố không đều.

### 9.2. Ví dụ hai giai đoạn

Giả sử có:

- Giai đoạn A: 900 tác vụ độc lập.
- Giai đoạn B: chuỗi 100 tác vụ phụ thuộc.

Work:

\[
W=1000.
\]

Span:

\[
S=100+1=101
\]

nếu các tác vụ A có thể hoàn thành trong một đơn vị thời gian và giai đoạn B bắt đầu sau A. Khi đó:

\[
W/S\approx9{,}9.
\]

Trong giai đoạn A, có thể khai thác gần 900 tác vụ đồng thời. Trong giai đoạn B, chỉ có một tác vụ sẵn sàng tại mỗi bước. Giá trị \(W/S\) khoảng 10 là trung bình qua toàn bộ critical path, không phải mức song song luôn tồn tại.

### 9.3. Hệ quả khi chọn P

Nếu \(P\) lớn hơn mức song song trung bình, có thể có những khoảng thời gian nhiều bộ xử lý rảnh. Nhưng nếu DAG có những giai đoạn rất rộng, số bộ xử lý lớn vẫn có thể hữu ích trong các giai đoạn đó.

Để dự đoán hiệu năng tốt hơn, hãy xem:

- Work và span toàn cục.
- Độ rộng của các tầng hoặc vùng của DAG.
- Độ dài các chuỗi phụ thuộc.
- Kích thước tác vụ và khả năng chia nhỏ.
- Thời gian chờ dữ liệu và đồng bộ.

## 10. Parallel slackness

Parallel slackness mô tả việc có nhiều tác vụ sẵn sàng hơn số bộ xử lý, giúp scheduler có lựa chọn khi một tác vụ bị chặn hoặc khi tải giữa các tác vụ không đồng đều.

Một thuật toán có \(W/S=P\) chỉ có mức song song trung bình bằng số bộ xử lý. Trong thực tế, để giữ \(P\) bộ xử lý bận ổn định, thường cần có nhiều tác vụ sẵn sàng hơn \(P\), tức có một lượng slack.

### 10.1. Vì sao cần slack?

- Tác vụ có thời gian chạy không đồng nhất.
- Một số tác vụ có thể chờ dữ liệu.
- Scheduler cần thời gian để phân phối công việc.
- Đồng bộ và giao tiếp làm một số bộ xử lý tạm thời rảnh.
- Một số nhánh có thể dài hơn nhánh khác.

Nếu chỉ có đúng \(P\) tác vụ sẵn sàng, một tác vụ chậm có thể khiến các bộ xử lý khác không có việc thay thế.

### 10.2. Slack không phải một hằng số phổ quát

Không có một hệ số slack duy nhất đúng cho mọi thuật toán và phần cứng. Số tác vụ dự phòng cần thiết phụ thuộc scheduler, phân bố thời gian tác vụ, độ trễ bộ nhớ và chi phí truyền thông.

W/S là chỉ số cấu trúc cơ bản. Slackness là yếu tố bổ sung khi chuyển từ mô hình lý tưởng sang hệ thống thực.

## 11. Định luật Amdahl và giới hạn tuần tự

Định luật Amdahl mô tả giới hạn tăng tốc khi một phần công việc không thể song song hóa.

Giả sử tỷ lệ \(f\) của thời gian tuần tự là phần bắt buộc tuần tự, còn \(1-f\) có thể chia đều lên \(P\) bộ xử lý. Speedup lý tưởng bị chặn bởi:

\[
\operatorname{Speedup}(P)
\le
\frac{1}{f+\frac{1-f}{P}}.
\]

Khi \(P\rightarrow\infty\):

\[
\operatorname{Speedup}_{\max}\le\frac1f.
\]

### 11.1. Liên hệ với span

Định luật Amdahl nhấn mạnh phần tuần tự của chương trình. Work-span tổng quát hơn vì span được xác định từ đường phụ thuộc dài nhất của DAG, có thể bao gồm các nhánh song song không cân bằng chứ không chỉ một đoạn tuần tự tách biệt.

Nếu DAG có một chuỗi phụ thuộc dài, \(S\) lớn và \(W/S\) nhỏ. Điều này tạo ra giới hạn speedup tương tự: không thể tăng tốc vượt quá \(W/S\).

### 11.2. Ví dụ

Nếu 10% thời gian là tuần tự, Amdahl cho giới hạn speedup:

\[
1/0{,}1=10.
\]

Thêm 100 hoặc 1000 bộ xử lý cũng không thể vượt giới hạn lý tưởng 10 lần trong mô hình này.

### 11.3. Dùng hai phân tích cùng nhau

- Dùng Amdahl khi biết tỷ lệ tuần tự của một chương trình theo mô hình phân chia tuần tự/song song.
- Dùng W/S khi có DAG hoặc có thể xây dựng work và critical path.
- Dùng cả hai để nhận ra giới hạn do phụ thuộc và giới hạn do phần việc không thể phân chia.

## 12. Chi phí tạo tác vụ và kích thước hạt

Work-span lý tưởng thường giả định tác vụ đủ nhỏ để phân phối miễn phí. Hệ thống thực phải trả chi phí tạo, đưa vào hàng đợi, lấy ra và đồng bộ tác vụ.

### 12.1. Tác vụ quá nhỏ

Nếu mỗi tác vụ chỉ thực hiện vài phép toán nhưng scheduler phải tốn thời gian đáng kể để quản lý nó, overhead có thể lớn hơn phần tính toán hữu ích.

Ví dụ, tạo một task cho từng phần tử của mảng một triệu phần tử có thể tạo quá nhiều tác vụ nhỏ.

### 12.2. Tác vụ quá lớn

Nếu gom quá nhiều phần tử vào một tác vụ, số tác vụ có thể ít hơn số bộ xử lý. Khi đó một số bộ xử lý không có việc để chạy, dù tổng work lớn.

### 12.3. Chọn grain size

Một cách thường dùng là chia dữ liệu thành các khối:

- Mỗi task xử lý một đoạn đủ lớn.
- Có nhiều task hơn số bộ xử lý để cân bằng tải.
- Overhead lập lịch được khấu hao trên nhiều phép toán.
- Kích thước khối không quá lớn để tránh mất song song.

Không có kích thước khối tối ưu chung. Cần đo trên workload và phần cứng mục tiêu.

### 12.4. Work-span có tính overhead

Nếu tạo task, đồng bộ hoặc truyền dữ liệu có chi phí đáng kể, hãy bổ sung chúng vào work và span hoặc dùng mô hình chi phí mở rộng. Không nên so sánh một cận W/S lý tưởng trực tiếp với thời gian chạy thực mà không giải thích các chi phí bị bỏ qua.

## 13. Ví dụ: nhân ma trận theo các ô độc lập

Cho hai ma trận vuông \(n\times n\), cần tính tích \(C=AB\).

Mỗi phần tử:

\[
C_{ij}=\sum_{k=1}^{n}A_{ik}B_{kj}.
\]

Nếu tính từng ô độc lập:

- Có \(n^2\) tác vụ tính ô.
- Mỗi tác vụ thực hiện \(n\) phép nhân và khoảng \(n-1\) phép cộng.
- Các ô khác nhau độc lập nếu chỉ đọc A, B và ghi vị trí riêng trong C.

Work:

\[
W=\Theta(n^3).
\]

Nếu mỗi ô được tính tuần tự, span của một tác vụ là \(\Theta(n)\). Các ô chạy song song, nên:

\[
S=\Theta(n).
\]

Do đó:

\[
W/S=\Theta(n^2).
\]

Mô hình này cho thấy có thể khai thác song song ở cấp ô. Tuy nhiên, truy cập bộ nhớ, cache, băng thông và việc phân chia dữ liệu có thể làm thời gian thực khác đáng kể.

### 13.1. Giảm span bên trong mỗi ô

Có thể dùng reduction cây để tính tổng \(n\) tích trong mỗi ô. Khi đó span của một ô giảm từ \(\Theta(n)\) xuống \(\Theta(\log n)\), nhưng work vẫn là \(\Theta(n)\).

Nếu mọi ô có thể chạy đồng thời, DAG lý tưởng có:

\[
W=\Theta(n^3),\qquad S=\Theta(\log n),
\]

nên:

\[
W/S=\Theta\left(\frac{n^3}{\log n}\right).
\]

Đây là mức song song lý thuyết lớn, nhưng cần nhiều tác vụ nhỏ và có chi phí tạo/đồng bộ reduction. Cách triển khai tốt có thể nhóm các phép toán để cân bằng overhead và locality bộ nhớ.

## 14. Work efficiency và chi phí tuần tự

Một thuật toán song song được gọi là work-efficient nếu work của nó có cùng bậc với thuật toán tuần tự tốt nhất hoặc thuật toán tuần tự được dùng làm chuẩn.

Ví dụ, tính tổng mảng bằng reduction cây có:

\[
W=\Theta(n),
\]

cùng bậc với cộng tuần tự. Nó giảm span từ \(\Theta(n)\) xuống \(\Theta(\log n)\) mà không làm tăng bậc work.

Ngược lại, một thuật toán có thể tạo rất nhiều bản sao hoặc tính lại dữ liệu để giảm span, khiến work tăng mạnh. Khi đó speedup thực tế có thể không tốt dù critical path ngắn.

### 14.1. Work overhead

Gọi \(W_s\) là work của thuật toán tuần tự tham chiếu và \(W_p\) là work của thuật toán song song. Tỷ lệ:

\[
\frac{W_p}{W_s}
\]

cho biết mức work overhead so với chuẩn.

Nếu tỷ lệ này tăng theo kích thước đầu vào, thuật toán song song có thể phải thực hiện ngày càng nhiều công việc dư thừa.

### 14.2. So sánh công bằng

Khi so sánh thuật toán song song và tuần tự, cần dùng cùng:

- Định nghĩa đầu vào và đầu ra.
- Độ chính xác và yêu cầu tính đúng.
- Mô hình chi phí số học.
- Phương pháp đo và loại phần cứng.
- Phạm vi tính thời gian khởi tạo, đọc dữ liệu và ghi kết quả.

Nếu thuật toán song song thực hiện nhiều work hơn, speedup đo được cần được giải thích cùng work overhead.

## 15. Chi phí giao tiếp, đồng bộ và bộ nhớ

Mô hình W/S cơ bản thường tập trung vào phụ thuộc tính toán. Trong hệ thống thực, dữ liệu phải di chuyển và các bộ xử lý có thể tranh chấp tài nguyên.

### 15.1. Giao tiếp

Nếu một tác vụ cần dữ liệu từ bộ xử lý khác, thời gian truyền có thể phụ thuộc:

- Số byte truyền.
- Độ trễ cố định mỗi thông điệp.
- Băng thông.
- Vị trí bộ nhớ và topology mạng.

Có thể mô hình hóa một cạnh truyền dữ liệu với trọng số hoặc cộng một tác vụ giao tiếp vào DAG.

### 15.2. Đồng bộ

Barrier, lock, atomic operation hoặc rendezvous có thể làm các tác vụ phải chờ nhau. Các điểm đồng bộ có thể tạo thêm cạnh phụ thuộc và làm tăng span.

### 15.3. Tranh chấp bộ nhớ

Nhiều tác vụ có thể cùng truy cập một cache line, một vùng nhớ hoặc một kênh bộ nhớ. False sharing và contention có thể làm thời gian tăng dù DAG cho thấy các tác vụ độc lập.

### 15.4. I/O

Nếu thuật toán đọc/ghi dữ liệu lớn, tốc độ có thể bị giới hạn bởi băng thông lưu trữ hoặc mạng. Thêm CPU không làm tăng tương ứng tốc độ I/O.

Khi chi phí I/O chi phối, cần dùng mô hình I/O hoặc external-memory để bổ sung cho W/S.

## 16. Cách sử dụng W/S để lựa chọn số bộ xử lý

Giả sử đã ước lượng được \(W\) và \(S\). Có thể dùng các bước sau để đánh giá \(P\).

1. Tính parallelism \(\mathcal P=W/S\).
2. So sánh \(P\) với \(\mathcal P\).
3. Tính cận work \(W/P\).
4. Tính cận span \(S\).
5. Dùng \(\max(W/P,S)\) làm cận dưới thời gian.
6. Ước lượng cận lập lịch \(O(W/P+S)\).
7. Nếu \(P\) lớn hơn nhiều so với \(W/S\), dự đoán lợi ích biên sẽ nhỏ.
8. Kiểm tra độ rộng từng giai đoạn của DAG để phát hiện khoảng thiếu tác vụ.
9. Ước lượng overhead task, giao tiếp, đồng bộ và I/O.
10. Đo thực nghiệm trên cấu hình mục tiêu.

### 16.1. Ví dụ lựa chọn

Giả sử:

\[
W=10^8,\qquad S=10^5.
\]

Khi đó:

\[
W/S=10^3.
\]

Một cấu hình 16 bộ xử lý thấp hơn nhiều mức song song trung bình, nên work chia cho P có thể còn chi phối. Cấu hình 256 bộ xử lý vẫn dưới mức 1000 nhưng có thể gặp giới hạn do độ rộng từng giai đoạn. Cấu hình 4096 bộ xử lý vượt mức song song trung bình; span sẽ là nút thắt trong mô hình lý tưởng.

Đây là phân tích sơ bộ, không phải dự đoán thời gian chính xác. Cần biết phân bố tác vụ, overhead và phần cứng.

## 17. Đo W, S và parallelism trong chương trình

Trong chương trình thực tế, không phải lúc nào cũng có DAG tĩnh dễ đọc. Có thể xây dựng hoặc ước lượng DAG từ cấu trúc fork-join, task runtime hoặc trace thực thi.

### 17.1. Đếm work

Có thể đếm số thao tác hoặc tổng thời gian tác vụ nếu mỗi loại tác vụ có chi phí khác nhau. Cần dùng cùng một mô hình cho mọi lần đo.

### 17.2. Ước lượng span

Span khó đo trực tiếp trên một lần chạy với nhiều bộ xử lý vì lịch thực thi đã xen kẽ các tác vụ. Một cách tiếp cận là phân tích DAG hoặc dùng instrumentation để ghi nhận quan hệ tạo task, hoàn thành và phụ thuộc.

### 17.3. Ước lượng bằng thời gian

Trong mô hình lý tưởng:

\[
W=T_1,\qquad S=T_\infty.
\]

Thời gian chạy với một bộ xử lý có thể xấp xỉ work nếu overhead runtime nhỏ. Span có thể được ước lượng bằng đường găng trong DAG hoặc bằng mô phỏng lịch với số bộ xử lý rất lớn, nhưng cần tránh nhầm thời gian đo thực với span thuần lý thuyết.

### 17.4. So sánh với thời gian thực

Đo \(T_P\) trên nhiều giá trị P, rồi tính:

\[
\operatorname{Speedup}(P)=T_1/T_P
\]

và:

\[
\operatorname{Efficiency}(P)=T_1/(PT_P).
\]

Nếu speedup thấp hơn cận lý tưởng, nguyên nhân có thể là span, overhead, mất cân bằng tải, băng thông hoặc đồng bộ. Cần dùng profile và trace để xác định thành phần nào chi phối.

## 18. Những nhầm lẫn thường gặp

- **Coi W/S là số bộ xử lý cần dùng chính xác.** Đây là mức song song trung bình và giới hạn speedup lý tưởng, không phải cấu hình tối ưu luôn đúng.
- **Coi W/S là số tác vụ sẵn sàng ở mọi thời điểm.** DAG có thể có các giai đoạn rất rộng và các giai đoạn gần tuần tự.
- **Chỉ đếm tổng số vòng lặp để kết luận song song.** Các vòng lặp có thể phụ thuộc dữ liệu.
- **Bỏ qua critical path.** Tổng work lớn không giúp nếu span cũng lớn.
- **Giảm span bằng cách nhân work mà không đo chi phí.** Thuật toán có thể tạo nhiều công việc dư thừa.
- **Dùng cận W/P mà quên cận S.** Thời gian không thể nhỏ hơn critical path.
- **Cho rằng thêm bộ xử lý luôn tăng speedup tuyến tính.** Speedup bị chặn bởi cả P và W/S.
- **Nhầm work với thời gian chạy trên P bộ xử lý.** Work là tổng công việc, còn \(T_P\) phụ thuộc lịch và số bộ xử lý.
- **Không tính overhead tạo task.** Task quá nhỏ có thể tốn nhiều thời gian quản lý hơn tính toán.
- **Không tính giao tiếp và đồng bộ.** Các chi phí này có thể làm tăng work hoặc span thực tế.
- **Bỏ qua băng thông bộ nhớ và I/O.** CPU rảnh khi dữ liệu không đến kịp.
- **Nhầm parallelism với efficiency.** \(W/S\) là mức song song khả dụng; efficiency còn phụ thuộc P và thời gian lịch thực tế.
- **Dùng Amdahl thay cho mọi phân tích DAG.** Amdahl mô hình hóa phần tuần tự; W/S phản ánh đường găng tổng quát.
- **Giả định phép toán luôn kết hợp.** Thay đổi thứ tự reduction có thể làm thay đổi kết quả số thực.
- **So sánh các thuật toán có work khác nhau mà không ghi rõ.** Speedup cần đi cùng work overhead và cùng chuẩn đo.

## 19. Bài tập tự kiểm tra

1. Work \(W\) là gì trong mô hình work-span?
2. Span \(S\) được xác định từ đồ thị tác vụ như thế nào?
3. Vì sao \(T_1=W\) và \(T_\infty=S\) trong mô hình lý tưởng?
4. Định nghĩa mức song song khả dụng \(W/S\).
5. Vì sao \(W/S\) có thể không bằng số tác vụ sẵn sàng tại một thời điểm?
6. Nêu hai cận dưới của \(T_P\) trên \(P\) bộ xử lý.
7. Phát biểu cận thời gian theo work và span thường dùng cho lịch greedy.
8. Speedup bị chặn bởi những đại lượng nào?
9. Hiệu suất song song được tính ra sao?
10. Một DAG có \(W=1200\), \(S=120\). Tính parallelism.
11. Với \(W=1000\), \(S=100\), speedup lý tưởng tối đa là bao nhiêu?
12. Tính work và span của reduction cây trên \(n\) phần tử.
13. Vì sao cộng tuần tự có parallelism ở bậc \(\Theta(1)\)?
14. Vòng lặp ghi các phần tử vào vị trí riêng có thể song song khi nào?
15. Vì sao vòng lặp cập nhật một biến tích lũy thường có span tuyến tính?
16. Phân biệt parallelism trung bình và độ rộng cực đại của DAG.
17. Parallel slackness giúp scheduler như thế nào?
18. Định luật Amdahl giới hạn speedup ra sao khi có phần tuần tự tỷ lệ \(f\)?
19. Vì sao task quá nhỏ có thể làm hiệu năng kém?
20. Nêu các chi phí thực tế cần bổ sung khi dùng W/S để dự đoán thời gian.

**Đáp án gợi ý**

1. Tổng chi phí của tất cả tác vụ trong thuật toán.
2. Là tổng trọng số lớn nhất trên một đường phụ thuộc hợp lệ của DAG.
3. Một bộ xử lý thực hiện toàn bộ work tuần tự; vô hạn bộ xử lý vẫn phải đi theo đường găng.
4. \(\mathcal P=W/S\).
5. Nó là tỷ số trung bình toàn cục; độ rộng và số tác vụ sẵn sàng có thể thay đổi theo thời điểm.
6. \(T_P\ge W/P\) và \(T_P\ge S\), nên \(T_P\ge\max(W/P,S)\).
7. \(T_P\le W/P+O(S)\) dưới các giả định lập lịch thích hợp.
8. \(P\) và \(W/S\): speedup không vượt quá \(\min(P,W/S)\).
9. \(\operatorname{Efficiency}=W/(PT_P)=\operatorname{Speedup}/P\).
10. \(1200/120=10\).
11. \(W/S=10\) lần.
12. \(W=\Theta(n)\), \(S=\Theta(\log n)\).
13. Work và span đều \(\Theta(n)\), nên tỷ số là hằng số.
14. Khi không có phụ thuộc đọc/ghi hoặc race giữa các lần lặp.
15. Mỗi vòng cần kết quả của vòng trước.
16. Parallelism là trung bình work/span; width là số tác vụ độc lập lớn nhất trong một lớp.
17. Có nhiều tác vụ dự phòng để bộ xử lý khác nhận việc khi tác vụ hiện tại chậm hoặc bị chặn.
18. Speedup không vượt quá \(1/(f+(1-f)/P)\), và giới hạn vô hạn bộ xử lý là \(1/f\).
19. Overhead tạo, phân phối và đồng bộ có thể lớn hơn phần tính toán của task.
20. Giao tiếp, đồng bộ, lập lịch, mất cân bằng tải, bộ nhớ, I/O và chi phí khởi tạo.

## 20. Ghi nhớ

Work \(W\) là tổng công việc; span \(S\) là đường phụ thuộc dài nhất. Tỷ số \(W/S\) đo mức song song khả dụng trung bình và giới hạn speedup lý tưởng do cấu trúc DAG:

\[
\operatorname{Speedup}(P)\le\min(P,W/S).
\]

Thời gian trên \(P\) bộ xử lý luôn có cận dưới:

\[
T_P\ge\max(W/P,S),
\]

và với lịch tham lam thích hợp có cận trên dạng \(O(W/P+S)\). Vì vậy, muốn tăng tốc cần vừa giữ work hợp lý vừa rút ngắn span. Khi triển khai thực tế, phải xem độ rộng từng giai đoạn, kích thước tác vụ, lập lịch, giao tiếp, đồng bộ, bộ nhớ và I/O; \(W/S\) là công cụ phân tích cấu trúc, không phải lời hứa về speedup đo được.
