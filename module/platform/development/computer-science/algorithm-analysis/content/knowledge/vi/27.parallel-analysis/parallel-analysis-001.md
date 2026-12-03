# Tổng công việc W và đường phụ thuộc dài nhất S

Khi đánh giá một thuật toán song song, chỉ đếm tổng số phép toán là chưa đủ. Hai thuật toán có thể thực hiện cùng lượng công việc nhưng có khả năng chạy đồng thời rất khác nhau. Một thuật toán có nhiều thao tác độc lập có thể chia cho nhiều bộ xử lý; thuật toán còn lại có thể buộc các thao tác phải chờ nhau theo một chuỗi phụ thuộc dài.

Mô hình work-span mô tả hai đại lượng cốt lõi. **Tổng công việc `W` (work)** là tổng chi phí của tất cả thao tác mà thuật toán thực hiện. **Đường phụ thuộc dài nhất `S` (span)** là tổng chi phí trên đường đi tuần tự dài nhất trong đồ thị phụ thuộc của các thao tác. `W` cho biết tổng lượng tài nguyên tính toán; `S` cho biết giới hạn song song do phụ thuộc dữ liệu và điều khiển.

Với `P` bộ xử lý đồng nhất, thời gian chạy `T_P` luôn bị chặn dưới bởi cả `W/P` và `S`. Vì vậy, ngay cả khi có rất nhiều bộ xử lý, thuật toán cũng không thể chạy nhanh hơn đường phụ thuộc dài nhất. Bài học này xây dựng mô hình DAG, định nghĩa `W` và `S`, suy ra cận thời gian, parallelism và speedup, rồi minh họa bằng phép cộng giảm song song và cách đọc các giới hạn trong thực tế.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, các kết luận về hiệu năng cần gắn với mô hình máy và kích thước đầu vào. Phân tích work-span giúp tách lượng công việc cần làm khỏi mức độ có thể thực hiện đồng thời, từ đó đánh giá một thuật toán có sử dụng hiệu quả nhiều bộ xử lý hay không.

## 1. Đồ thị phụ thuộc của thuật toán

Ta biểu diễn một thuật toán song song bằng một đồ thị có hướng không chu trình (DAG — directed acyclic graph):

- Mỗi đỉnh biểu diễn một thao tác hoặc một tác vụ nhỏ.
- Một cạnh `u → v` có nghĩa thao tác `v` chỉ được bắt đầu sau khi `u` hoàn tất.
- Hai thao tác không có quan hệ phụ thuộc có thể chạy đồng thời nếu có bộ xử lý và tài nguyên phù hợp.

Ví dụ, để tính `z = (a+b) × (c+d)`, hai phép cộng có thể chạy song song; phép nhân phải chờ cả hai phép cộng:

```text
       a+b          c+d
         \          /
          \        /
            nhân
              |
              z
```

Nếu mỗi phép toán tốn một đơn vị thời gian, DAG có ba thao tác. Tổng công việc là `3`, còn đường phụ thuộc dài nhất gồm một phép cộng rồi đến phép nhân, nên span là `2`.

Một lịch chạy (schedule) gán các thao tác vào các bộ xử lý và các khoảng thời gian, đồng thời phải tuân thủ mọi cạnh phụ thuộc. DAG mô tả những gì có thể chạy đồng thời; scheduler quyết định cụ thể thao tác nào chạy trên bộ xử lý nào.

## 2. Tổng công việc W

Gọi `cost(v)` là chi phí của thao tác tương ứng với đỉnh `v`. Tổng công việc là:

\[
\boxed{W=\sum_{v\in V_D}cost(v)}
\]

Trong đó `V_D` là tập đỉnh của DAG. Nếu mọi thao tác có chi phí đơn vị, `W` chính là số đỉnh của DAG.

Work cho biết tổng lượng tính toán mà toàn bộ bộ xử lý phải thực hiện. Nếu chạy tuần tự trên một bộ xử lý và không tính overhead song song, thời gian tuần tự tương ứng là:

\[
T_1=W
\]

Trong mô hình có chi phí thao tác không đồng nhất, `W` là tổng trọng số các đỉnh thay vì chỉ đếm số đỉnh. Khi so sánh hai thuật toán, cần dùng cùng mô hình chi phí để kết luận về work.

## 3. Đường phụ thuộc dài nhất S

Một đường đi trong DAG là chuỗi thao tác mà mỗi thao tác sau phụ thuộc trực tiếp hoặc gián tiếp vào thao tác trước. **Span** là tổng chi phí lớn nhất trên mọi đường đi từ điểm bắt đầu đến điểm kết thúc:

\[
\boxed{S=\max_{\pi}\sum_{v\in\pi}cost(v)}
\]

Span còn được gọi là critical-path length (độ dài đường găng). Nó chính là thời gian tối thiểu của thuật toán trong mô hình có số bộ xử lý không giới hạn, giả sử không có overhead lập lịch và tài nguyên chia sẻ.

Nếu một DAG có nhiều nhánh độc lập, tổng work có thể lớn nhưng span ngắn. Nếu các thao tác tạo thành một chuỗi dài, span gần bằng work và khả năng song song bị hạn chế.

Không nên đồng nhất span với độ sâu đệ quy trong mọi thuật toán. Với một thuật toán đệ quy, các lời gọi con có thể chạy song song; khi đó span thường phụ thuộc vào nhánh con dài nhất cộng chi phí kết hợp, trong khi work cộng chi phí của tất cả các nhánh.

## 4. Hai cận dưới thời gian với P bộ xử lý

Giả sử có `P` bộ xử lý, mỗi bộ xử lý thực hiện tối đa một đơn vị công việc trong một đơn vị thời gian. Gọi `T_P` là thời gian hoàn thành thuật toán.

### Cận dưới từ tổng công việc

Trong thời gian `T_P`, `P` bộ xử lý có thể thực hiện tối đa `P·T_P` đơn vị công việc. Vì thuật toán cần tổng cộng `W` đơn vị, ta phải có:

\[
P T_P\geq W
\quad\Longrightarrow\quad
T_P\geq\frac{W}{P}
\]

Đây là **work law**: không thể hoàn thành tổng công việc nhanh hơn khả năng xử lý cộng dồn của `P` bộ xử lý.

### Cận dưới từ đường găng

Các thao tác trên một đường phụ thuộc phải chạy theo thứ tự. Dù có bao nhiêu bộ xử lý, một thao tác trên đường đó cũng không thể bắt đầu trước khi thao tác tiền nhiệm hoàn tất. Do đó:

\[
T_P\geq S
\]

Đây là **span law**: bộ xử lý bổ sung không thể rút ngắn chuỗi phụ thuộc bắt buộc.

Kết hợp hai cận:

\[
\boxed{T_P\geq\max\left(\frac{W}{P},S\right)}
\]

Đây là cận dưới cơ bản để đánh giá mọi lịch chạy hợp lệ trong mô hình work-span.

## 5. Parallelism: mức song song tối đa của DAG

Nếu có vô hạn bộ xử lý, thời gian lý tưởng là `S`. Trên một bộ xử lý, thời gian là `W`. Tỷ số:

\[
\boxed{\mathcal{P}=\frac{W}{S}}
\]

được gọi là parallelism (độ song song) của thuật toán.

Trực giác: `W/S` đo số bộ xử lý trung bình mà thuật toán có thể tận dụng nếu muốn hoàn tất trong thời gian gần span. Nó cũng là cận trên cho speedup trong mô hình lý tưởng.

- Nếu `W/S` nhỏ, DAG có ít cơ hội song song; thêm nhiều bộ xử lý sẽ nhanh chóng không còn hữu ích.
- Nếu `W/S` lớn, thuật toán có nhiều công việc độc lập so với chiều dài đường găng.
- Nếu `W=S`, toàn bộ công việc nằm trên một đường phụ thuộc; không có mức tăng tốc lý tưởng từ song song hóa.

Với `P` bộ xử lý, work law và span law cho:

\[
Speedup_P=\frac{W}{T_P}
\leq\min\left(P,\frac{W}{S}\right)
\]

Vì vậy, số bộ xử lý hữu ích không thể tăng mãi: khi `P` vượt xa `W/S`, đường găng trở thành giới hạn chính.

## 6. Định lý Brent và cận cho lịch chạy

Hai cận dưới cho biết thời gian không thể nhỏ hơn bao nhiêu. Định lý Brent cho một bảo đảm cận trên: với DAG gồm các thao tác đơn vị và một lịch chạy greedy (mỗi bước, bộ xử lý được cấp thao tác sẵn sàng sẽ thực hiện thao tác đó), thời gian trên `P` bộ xử lý thỏa dạng:

\[
\boxed{T_P=O\left(\frac{W}{P}+S\right)}
\]

Kết hợp với cận dưới:

\[
\max\left(\frac{W}{P},S\right)
\leq T_P
\leq O\left(\frac{W}{P}+S\right)
\]

Tổng của hai số không lớn hơn hai lần giá trị lớn hơn, nên cận trên này khớp với cận dưới về mặt tiệm cận trong mô hình lý tưởng. Điều đó cho thấy lịch greedy có thể đạt thời gian gần tối ưu theo `W` và `S`.

Kết quả này dựa trên mô hình thao tác và scheduler đã nêu. Chương trình thực tế còn có chi phí tạo tác vụ, đồng bộ, giao tiếp, tranh chấp bộ nhớ và mất cân bằng tải; những chi phí đó cần được đo hoặc mô hình hóa riêng.

## 7. Ví dụ: tính tổng mảng bằng phép cộng giảm song song

Cho mảng `A` có `n` phần tử và cần tính:

\[
sum(A)=\sum_{i=0}^{n-1}A[i]
\]

### Cách tuần tự

Một vòng lặp cộng lần lượt từng phần tử:

```python
def sum_sequential(a):
    total = 0
    for value in a:
        total += value
    return total
```

Có `n-1` phép cộng, nên:

\[
W=\Theta(n),\qquad S=\Theta(n)
\]

Toàn bộ phép cộng tạo thành chuỗi phụ thuộc vì phép cộng tiếp theo dùng kết quả tích lũy trước đó.

### Cách song song theo cây reduction

Thay vì cộng tuần tự, ta cộng các cặp phần tử cùng lúc, sau đó tiếp tục cộng các kết quả theo từng tầng:

```text
Tầng 0:  a0  a1  a2  a3  a4  a5  a6  a7
          \ /     \ /     \ /     \ /
Tầng 1:   s0       s1       s2       s3
            \      /          \      /
Tầng 2:       t0                 t1
                 \              /
Tầng 3:                  tổng
```

Mỗi tầng giảm số giá trị cần cộng khoảng một nửa. Có `Θ(log n)` tầng. Tổng số phép cộng vẫn là `n-1`, nhưng các phép cộng trong cùng một tầng độc lập:

\[
W=\Theta(n),\qquad S=\Theta(\log n)
\]

Parallelism là:

\[
\mathcal{P}=\frac{W}{S}
 =\Theta\left(\frac{n}{\log n}\right)
\]

Với `P` bộ xử lý, cận thời gian:

\[
T_P=\Omega\left(\max\left(\frac nP,\log n\right)\right)
\]

và lịch greedy đạt cận:

\[
T_P=O\left(\frac nP+\log n\right)
\]

Thuật toán reduction có work `Θ(n)`, cùng bậc với cách tuần tự, nên được gọi là work-efficient. Đồng thời, span giảm từ `Θ(n)` xuống `Θ(log n)`, tạo ra khả năng tăng tốc đáng kể khi có đủ bộ xử lý.

## 8. Ví dụ: phân tích work và span của merge sort song song

Merge sort chia mảng thành hai nửa, sắp xếp hai nửa rồi trộn. Nếu hai lời gọi đệ quy chạy đồng thời, work thỏa:

\[
W(n)=2W(n/2)+\Theta(n)
\]

Do thao tác trộn xử lý tổng cộng `n` phần tử, định lý Master cho:

\[
W(n)=\Theta(n\log n)
\]

Nếu phép trộn được thực hiện tuần tự, span thỏa:

\[
S(n)=S(n/2)+\Theta(n)
\]

Hai nhánh con chạy song song nên span lấy nhánh dài nhất, sau đó cộng chi phí trộn tuần tự. Giải truy hồi này cho `S(n)=Θ(n)`. Khi đó parallelism chỉ là:

\[
\frac{W(n)}{S(n)}=\Theta(\log n)
\]

Nếu dùng một thuật toán merge song song có work `Θ(n)` và span `Θ(log n)`, truy hồi span trở thành:

\[
S(n)=S(n/2)+\Theta(\log n)
\]

và cho `S(n)=Θ(log^2 n)`. Work vẫn là `Θ(n log n)`, nên parallelism tăng lên `Θ(n/log n)`. Ví dụ này cho thấy chỉ song song hóa hai lời gọi đệ quy chưa chắc đủ; thao tác kết hợp ở mỗi tầng cũng có thể là nút thắt.

## 9. Work-efficient và đạt span thấp là hai mục tiêu khác nhau

Một thuật toán có thể giảm span bằng cách làm thêm công việc. Ví dụ, tạo nhiều bản sao, tính trước các trường hợp hoặc dùng phép toán phụ trợ có thể mở thêm nhánh song song nhưng làm `W` tăng.

Hai tiêu chí cần xem xét:

- **Work-efficient:** `W_parallel=Θ(T_sequential)` hoặc cùng bậc với thuật toán tuần tự tốt nhất đã biết.
- **Span-efficient:** `S` đủ nhỏ để khai thác số bộ xử lý mong muốn.

Một thuật toán có span rất nhỏ nhưng work tăng lên `Θ(n²)` có thể chạy kém hiệu quả nếu thuật toán tuần tự chỉ cần `Θ(n log n)`. Ngược lại, thuật toán giữ work tuyến tính nhưng có span tuyến tính có thể không tận dụng được nhiều bộ xử lý.

Mục tiêu thiết kế thường là giữ work gần tối ưu đồng thời giảm span. Không phải bài toán nào cũng đạt được cả hai cùng lúc; đôi khi tồn tại đánh đổi giữa lượng công việc, độ sâu phụ thuộc, bộ nhớ và giao tiếp.

## 10. Speedup và hiệu suất sử dụng bộ xử lý

Gọi `T_1` là thời gian tuần tự và `T_P` là thời gian trên `P` bộ xử lý. Speedup được định nghĩa:

\[
Speedup(P)=\frac{T_1}{T_P}
\]

Trong mô hình work-span lý tưởng, `T_1=W`, nên:

\[
Speedup(P)=\frac{W}{T_P}
\]

Hiệu suất (efficiency) là speedup chia cho số bộ xử lý:

\[
Efficiency(P)=\frac{Speedup(P)}{P}
\]

Với các cận work/span:

\[
Speedup(P)\leq\min\left(P,\frac WS\right)
\]

Nếu `P` nhỏ hơn parallelism, giới hạn work `W/P` thường chi phối và có thể đạt speedup gần `P`. Nếu `P` lớn hơn `W/S`, span chi phối; thêm bộ xử lý không làm speedup tăng tương ứng.

## 11. Mất cân bằng tải và chi phí thực tế

Work-span cơ bản giả định thao tác có chi phí đã biết và không tính một số overhead hệ thống. Khi triển khai thực tế, thời gian còn phụ thuộc:

- **Tạo và hủy tác vụ:** tác vụ quá nhỏ có thể tốn overhead lớn hơn công việc bên trong.
- **Đồng bộ:** barrier, lock, atomic operation hoặc chờ kết quả làm tăng thời gian.
- **Giao tiếp:** trao đổi dữ liệu giữa các lõi hoặc máy có độ trễ và băng thông hữu hạn.
- **Tranh chấp bộ nhớ:** nhiều bộ xử lý truy cập cùng cache line hoặc vùng dữ liệu có thể gây contention.
- **Mất cân bằng tải:** một số bộ xử lý hết việc sớm trong khi bộ xử lý khác còn nhánh dài.
- **Băng thông bộ nhớ:** tăng số lõi không giúp nếu các lõi cùng chờ dữ liệu từ bộ nhớ.

Vì vậy, `W/P+S` là hướng dẫn lý thuyết cho mô hình lý tưởng, không phải dự báo thời gian thực tế chính xác. Khi benchmark, cần đo cả thời gian tạo tác vụ, đồng bộ và di chuyển dữ liệu.

## 12. Quan hệ với định luật Amdahl

Định luật Amdahl mô tả giới hạn tăng tốc khi một phần chương trình không thể song song hóa. Nếu phần tuần tự chiếm tỷ lệ `s` trong thời gian tuần tự, phần còn lại có thể chia đều cho `P` bộ xử lý, speedup lý tưởng bị chặn bởi:

\[
Speedup(P)\leq\frac{1}{s+(1-s)/P}
\]

Span cung cấp một cách nhìn cấu trúc hơn: nó tính cả chuỗi phụ thuộc bắt buộc trong DAG. Phần tuần tự không nhất thiết chỉ là một đoạn mã tách biệt; phụ thuộc có thể nằm rải rác qua nhiều tầng của thuật toán. Khi `P` tăng rất lớn, giới hạn Amdahl tiến tới `1/s`, trong khi work-span cho giới hạn speedup tối đa `W/S`.

Hai cách phân tích bổ sung cho nhau: Amdahl nhấn mạnh tỷ lệ công việc tuần tự, còn span đo tổng độ dài đường phụ thuộc dài nhất.

## 13. Cách tính W và S từ giả mã hoặc truy hồi

Khi phân tích một thuật toán song song, có thể làm theo quy trình:

1. **Tách thao tác:** xác định các phép tính nguyên tử hoặc tác vụ cơ bản.
2. **Ghi phụ thuộc:** thao tác nào cần kết quả của thao tác nào? Biểu diễn thành DAG hoặc mô tả quan hệ tiền nhiệm.
3. **Tính work:** cộng chi phí của tất cả thao tác, kể cả các nhánh chạy song song.
4. **Tính span:** trên mỗi nhánh song song, lấy đường dài nhất; sau đó cộng các giai đoạn phụ thuộc tuần tự.
5. **Viết truy hồi:** với các lời gọi con song song, work cộng tất cả nhánh còn span lấy nhánh dài nhất rồi cộng chi phí kết hợp.
6. **Tính parallelism:** lấy `W/S` để ước lượng mức song song có sẵn.
7. **Tính cận thời gian:** dùng `T_P≥max(W/P,S)` và định lý lập lịch phù hợp để có cận trên.
8. **Đánh giá work-efficiency:** so sánh `W` với thuật toán tuần tự tốt nhất.
9. **Bổ sung overhead:** nếu cần dự báo thực tế, mô hình hóa đồng bộ, giao tiếp, bộ nhớ và tạo tác vụ.

Với một đoạn song song gồm hai nhánh độc lập `A` và `B`, sau đó là đoạn `C` phải chờ cả hai:

\[
W=W_A+W_B+W_C
\]

\[
S=\max(S_A,S_B)+S_C
\]

Nếu `A` và `B` chạy tuần tự thay vì song song, span sẽ là `S_A+S_B+S_C`. Quy tắc này là nền tảng khi lập truy hồi work và span cho thuật toán chia để trị.

## 14. Những lỗi thường gặp

- **Chỉ đếm work và bỏ qua span:** hai thuật toán cùng `W` có thể có mức song song rất khác.
- **Cộng span của các nhánh độc lập:** nếu hai nhánh chạy song song, span lấy nhánh dài nhất, không cộng cả hai.
- **Lấy max cho work của các nhánh:** work phải cộng công việc của mọi nhánh, kể cả nhánh chạy đồng thời.
- **Cho rằng thêm bộ xử lý luôn giảm thời gian theo tỷ lệ:** span và parallelism giới hạn speedup.
- **Nhầm `W/P` là thời gian chắc chắn đạt được:** đây là cận dưới; scheduler và overhead quyết định cận trên thực tế.
- **Quên chi phí kết hợp:** merge, reduction hoặc đồng bộ có thể chi phối span.
- **Đồng nhất span với số tầng đệ quy:** mỗi tầng có thể chứa nhiều thao tác tuần tự.
- **Cho rằng work nhỏ luôn có nghĩa chạy song song tốt:** DAG có thể có đường găng dài.
- **Dùng định lý Brent ngoài giả định mô hình:** chi phí thao tác, scheduler và tài nguyên chia sẻ cần phù hợp với định lý.
- **Bỏ qua chi phí giao tiếp và bộ nhớ:** chúng có thể làm hiệu năng thực tế khác xa mô hình lý tưởng.

`W` đo tổng công việc của mọi thao tác; `S` đo chi phí của đường phụ thuộc dài nhất. Với `P` bộ xử lý, thời gian không thể thấp hơn `max(W/P,S)`, còn một lịch greedy trong mô hình work-span có cận trên `O(W/P+S)`. Tỷ số `W/S` cho biết mức song song tối đa của DAG và giới hạn speedup. Muốn thiết kế thuật toán song song hiệu quả, cần giữ work gần thuật toán tuần tự tốt nhất, giảm span và tính cả chi phí đồng bộ, giao tiếp cùng truy cập bộ nhớ khi chuyển từ phân tích lý thuyết sang triển khai thực tế.
