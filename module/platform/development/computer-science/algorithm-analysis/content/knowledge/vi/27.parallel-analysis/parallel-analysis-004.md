# Cận dưới thời gian theo số bộ xử lý và đường phụ thuộc

Khi một thuật toán được chạy song song trên \(P\) bộ xử lý, tăng số bộ xử lý không đồng nghĩa thời gian chạy sẽ giảm theo tỷ lệ \(1/P\). Có hai giới hạn cơ bản: tổng lượng công việc mà các bộ xử lý phải hoàn thành và chuỗi phụ thuộc dài nhất mà không thể thực hiện đồng thời.

Trong mô hình work–span, ta biểu diễn phép tính bằng một đồ thị có hướng không chu trình (*directed acyclic graph*, DAG). Mỗi đỉnh là một thao tác, mỗi cạnh biểu thị quan hệ phụ thuộc. Hai đại lượng quan trọng là:

- **Work \(W\):** tổng số thao tác cần thực hiện.
- **Span \(D\):** độ dài đường phụ thuộc dài nhất, tức số thao tác trên đường đi dài nhất trong DAG.

Với \(P\) bộ xử lý, thời gian thực thi \(T_P\) phải thỏa:

\[
\boxed{T_P\geq\max\left(\frac WP,D\right)}
\]

Nếu mỗi thao tác có thời lượng một đơn vị và thời gian được tính theo bước rời rạc, có thể viết chặt hơn:

\[
\boxed{T_P\geq\max\left(\left\lceil\frac WP\right\rceil,D\right)}
\]

Cận thứ nhất đến từ năng lực xử lý hữu hạn của \(P\) bộ xử lý. Cận thứ hai đến từ các phụ thuộc không thể phá vỡ. Bài học này xây dựng hai cận đó, giải thích quan hệ với mức song song, tốc độ tăng tốc và định luật Amdahl, rồi chỉ ra những chi phí mà mô hình work–span chưa tính đến.

## 1. Vì sao cần cận dưới thời gian song song?

Giả sử một thuật toán tuần tự cần \(W\) thao tác. Một suy luận ban đầu có thể là: nếu có \(P\) bộ xử lý và công việc được chia đều, thời gian sẽ là \(W/P\).

Đây chỉ là một cận dưới lý tưởng từ tổng công việc. Nó bỏ qua khả năng một thao tác phải chờ kết quả của thao tác trước. Nếu toàn bộ phép tính có một chuỗi phụ thuộc dài, nhiều bộ xử lý có thể phải chờ dù vẫn còn thao tác chưa hoàn tất ở những phần khác.

Ví dụ, phép tính:

\[
x_1=f_1(x_0),\quad x_2=f_2(x_1),\quad\ldots,\quad x_n=f_n(x_{n-1})
\]

có \(n\) thao tác nhưng thao tác thứ \(i+1\) chỉ bắt đầu sau khi thao tác thứ \(i\) hoàn thành. Thêm bộ xử lý không thể rút ngắn chuỗi phụ thuộc này.

Ngược lại, nếu \(n\) phép tính độc lập, chúng có thể được thực hiện đồng thời trên nhiều bộ xử lý. Khi đó tổng công việc là giới hạn quan trọng hơn.

Vì thế, phân tích thời gian song song phải xét đồng thời:

1. Có bao nhiêu thao tác cần hoàn thành?
2. Những thao tác nào có thể chạy đồng thời?
3. Đường phụ thuộc dài nhất có bao nhiêu thao tác?
4. Có bao nhiêu bộ xử lý để thực thi các thao tác sẵn sàng?

## 2. Biểu diễn phép tính bằng DAG

Một DAG trong mô hình work–span mô tả thứ tự bắt buộc giữa các thao tác.

- Mỗi đỉnh biểu diễn một thao tác nguyên thủy, thường giả định có thời lượng một đơn vị.
- Cạnh \(u\to v\) nghĩa là thao tác \(v\) chỉ được thực hiện sau khi \(u\) hoàn thành.
- Hai đỉnh không có đường phụ thuộc giữa chúng có thể được thực hiện đồng thời, nếu tài nguyên cho phép.

Ví dụ, phép tính:

\[
z=(a+b)\cdot(c+d)
\]

có thể biểu diễn bằng ba thao tác:

1. \(u=a+b\)
2. \(v=c+d\)
3. \(z=u\cdot v\)

Hai phép cộng độc lập, nhưng phép nhân phụ thuộc cả hai phép cộng.

~~~text
a ----\
       (+) ----\
b ----/         \
                 (*) ---- z
c ----\         /
       (+) ----/
d ----/
~~~

Có ba thao tác trong DAG. Nếu các thao tác có thời lượng một đơn vị:

- Work \(W=3\).
- Span \(D=2\): một trong hai phép cộng, sau đó là phép nhân.

Với hai bộ xử lý, hai phép cộng có thể chạy cùng lúc ở bước đầu và phép nhân chạy ở bước tiếp theo. Thời gian là 2 đơn vị, đúng với cận span.

DAG không mô tả mọi chi tiết của phần cứng. Nó tập trung vào lượng công việc và quan hệ phụ thuộc logic của phép tính.

## 3. Work: tổng lượng công việc

Work \(W\) là tổng số thao tác trong DAG:

\[
\boxed{W=|V|}
\]

với \(V\) là tập đỉnh của đồ thị nếu mỗi thao tác được tính một đơn vị.

Work phản ánh tổng tài nguyên xử lý cần dùng, bất kể các thao tác được phân bố trên một hay nhiều bộ xử lý.

Nếu thuật toán có các thao tác với thời lượng khác nhau, dùng work có trọng số:

\[
W=\sum_{v\in V}w(v)
\]

trong đó \(w(v)\) là thời lượng hoặc chi phí của thao tác \(v\).

Một lịch thực thi trên \(P\) bộ xử lý không thể hoàn thành nhiều hơn \(P\) đơn vị công việc trong một đơn vị thời gian, theo giả định mỗi bộ xử lý chỉ thực hiện một thao tác đơn vị tại một thời điểm.

Do đó, work đặt ra một giới hạn về tổng năng lực xử lý cần có. Nếu \(W\) lớn, thuật toán cần đủ thời gian hoặc đủ bộ xử lý để hoàn thành toàn bộ công việc.

### Work của thuật toán tuần tự và song song

Nếu thuật toán song song thực hiện cùng các thao tác với thuật toán tuần tự, work có thể bằng nhau. Đây là trường hợp song song hiệu quả về công việc.

Một thuật toán song song cũng có thể thực hiện thêm thao tác để điều phối, đồng bộ, sao chép hoặc chia nhỏ dữ liệu. Khi đó:

\[
W_P>W_1
\]

trong đó \(W_P\) là work của thuật toán song song và \(W_1\) là work của thuật toán tuần tự được dùng làm mốc.

Work tăng không nhất thiết làm thuật toán song song vô ích, nhưng nó làm tăng cận dưới \(W_P/P\) và có thể giảm hiệu suất.

## 4. Span: đường phụ thuộc dài nhất

Span \(D\), còn gọi là depth hoặc critical-path length, là tổng thời lượng trên đường đi dài nhất trong DAG.

Với các thao tác đơn vị:

\[
\boxed{D=\max_{\pi}\ |\pi|}
\]

trong đó \(\pi\) chạy qua các đường đi có hướng trong DAG.

Với thao tác có trọng số:

\[
D=\max_{\pi}\sum_{v\in\pi}w(v)
\]

Một đường đạt giá trị lớn nhất được gọi là đường găng (*critical path*).

Các thao tác trên đường găng có quan hệ phụ thuộc nối tiếp. Không bộ xử lý bổ sung nào có thể thực hiện thao tác phía sau trước khi kết quả của thao tác phía trước sẵn sàng.

### Ví dụ chuỗi phụ thuộc

~~~text
A -> B -> C -> D -> E
~~~

DAG có 5 thao tác và span bằng 5. Dù có 1, 4 hay 100 bộ xử lý, thời gian thực thi không thể nhỏ hơn 5 đơn vị.

### Ví dụ các nhánh độc lập

~~~text
A -> C
B -> D
~~~

Có 4 thao tác, nhưng hai nhánh độc lập. Work bằng 4, span bằng 2. Với hai bộ xử lý, có thể thực hiện \(A,B\) cùng lúc rồi thực hiện \(C,D\) cùng lúc.

Span không phải tổng số thao tác. Nó đo phần công việc bắt buộc phải đi qua một chuỗi phụ thuộc dài nhất.

## 5. Cận dưới thứ nhất: thời gian ít nhất W/P

Giả sử có \(P\) bộ xử lý giống nhau. Mỗi bộ xử lý thực hiện tối đa một thao tác đơn vị trong một đơn vị thời gian.

Trong \(T_P\) đơn vị thời gian, tổng năng lực xử lý tối đa là:

\[
P T_P
\]

Nhưng DAG có tổng cộng \(W\) thao tác bắt buộc phải hoàn thành. Vì vậy:

\[
P T_P\geq W
\]

Suy ra:

\[
\boxed{T_P\geq\frac WP}
\]

Nếu thời gian được tính bằng số bước nguyên:

\[
\boxed{T_P\geq\left\lceil\frac WP\right\rceil}
\]

Đây là **cận dưới theo tổng công việc** (*work lower bound*).

### Diễn giải

Nếu có 1.000 thao tác và 10 bộ xử lý, dù mọi thao tác độc lập, hệ thống vẫn cần ít nhất 100 bước trong mô hình đơn vị.

Nếu chỉ có 2 bộ xử lý, cận dưới tăng thành 500 bước.

Cận này không khẳng định có thể đạt được \(W/P\). Phụ thuộc giữa các thao tác hoặc chi phí điều phối có thể làm thời gian lớn hơn.

## 6. Cận dưới thứ hai: thời gian ít nhất bằng span

Xét một đường phụ thuộc dài nhất gồm \(D\) thao tác:

\[
v_1\to v_2\to\cdots\to v_D
\]

Do có cạnh từ \(v_i\) đến \(v_{i+1}\), thao tác \(v_{i+1}\) chỉ được bắt đầu sau khi \(v_i\) hoàn thành.

Vì vậy, \(D\) thao tác trên đường này phải được thực hiện nối tiếp. Với thời lượng mỗi thao tác là một đơn vị:

\[
\boxed{T_P\geq D}
\]

Cận này không phụ thuộc số bộ xử lý \(P\). Khi đường găng dài, tăng \(P\) không thể làm thời gian nhỏ hơn độ dài đường găng.

Nếu thao tác có trọng số, cận là tổng thời lượng trên đường phụ thuộc dài nhất:

\[
T_P\geq D=\max_{\pi}\sum_{v\in\pi}w(v)
\]

### Diễn giải

Một phép tính có span 40 không thể hoàn thành trong 20 đơn vị thời gian nếu các thao tác trên đường găng đều cần một đơn vị và không thể chồng lấp.

Đây là cận dưới theo **đường phụ thuộc** (*span lower bound* hoặc *critical-path lower bound*).

## 7. Kết hợp hai cận dưới

Mọi lịch thực thi hợp lệ phải thỏa cả hai điều kiện:

\[
T_P\geq\frac WP
\]

và:

\[
T_P\geq D
\]

Do đó:

\[
\boxed{T_P\geq\max\left(\frac WP,D\right)}
\]

Với thời gian nguyên và thao tác đơn vị:

\[
\boxed{
T_P\geq
\max\left(
\left\lceil\frac WP\right\rceil,D
\right)
}
\]

Đây là cận dưới cơ bản của thời gian song song trong mô hình work–span.

Không được thay phép lấy cực đại bằng phép cộng \(W/P+D\), vì hai giới hạn có thể xảy ra đồng thời trên các phần khác nhau của DAG. Công thức \(W/P+D\) thường xuất hiện trong một cận **trên** về lịch thực thi phù hợp, không phải cận dưới kết hợp hai đại lượng.

### Hai chế độ giới hạn

- Nếu \(W/P\) lớn hơn \(D\), tổng công việc là yếu tố giới hạn chính.
- Nếu \(D\) lớn hơn \(W/P\), đường găng là yếu tố giới hạn chính.

Cận dưới cho biết dù tối ưu lịch đến đâu, thuật toán cũng không thể nhanh hơn mức này trong mô hình đã chọn.

## 8. Mức song song của một DAG

Tỷ số:

\[
\boxed{\mathcal P=\frac WD}
\]

được gọi là mức song song (*parallelism*) hoặc average parallelism của DAG.

Nó cho biết trung bình có bao nhiêu thao tác có thể được khai thác đồng thời nếu nhìn trên toàn bộ phép tính.

- \(W\) lớn và \(D\) nhỏ: có nhiều cơ hội song song.
- \(W\) gần \(D\): phần lớn công việc nằm trên một chuỗi phụ thuộc.
- \(W/D\) nhỏ: thêm nhiều bộ xử lý thường không đem lại lợi ích lớn.

Mức song song không có nghĩa tại mọi thời điểm đều có đúng \(W/D\) thao tác sẵn sàng. DAG có thể có một số giai đoạn rất rộng và một số giai đoạn rất hẹp. \(W/D\) là tỷ số tổng thể.

### Quan hệ với số bộ xử lý

Từ cận dưới:

\[
T_P\geq\max(W/P,D)
\]

Khi \(P\) tăng đến mức \(W/P\leq D\), cận span chi phối. Điều kiện này tương đương:

\[
P\geq\frac WD=\mathcal P
\]

Vì vậy, \(W/D\) là ngưỡng song song hữu ích: vượt xa ngưỡng này, cận dưới theo span không giảm nữa.

Đây không phải quy tắc rằng luôn cần đúng \(W/D\) bộ xử lý. Nó cho biết mức song song tối đa mà DAG có thể khai thác theo cận work–span.

## 9. Brent's theorem: cận trên để đối chiếu

Hai cận \(W/P\) và \(D\) là cận dưới. Chúng cho biết điều gì không thể vượt qua, nhưng chưa cho biết có lịch thực thi nào đạt gần mức đó hay không.

Trong mô hình DAG với thao tác đơn vị và bộ xử lý đồng nhất, định lý Brent cho một cận trên dạng:

\[
\boxed{T_P\leq\frac WP+O(D)}
\]

với một lịch thực thi phù hợp. Một dạng thường dùng trong mô hình lý tưởng là:

\[
T_P\leq\frac WP+D
\]

tùy quy ước lập lịch và làm tròn bước.

Kết hợp hai phía, ta có bức tranh:

\[
\max\left(\frac WP,D\right)
\leq T_P
\leq \frac WP+O(D)
\]

Cận trên này cho thấy có thể lập lịch DAG để thời gian nằm trong một hằng số của tổng hai thành phần work và span trong mô hình lý tưởng.

### Vì sao cần phân biệt?

- \(T_P\geq\max(W/P,D)\): mọi lịch đều phải tuân theo; đây là cận dưới.
- \(T_P\leq W/P+O(D)\): tồn tại lịch phù hợp đạt cận trên; đây là kết quả về khả năng lập lịch.

Không nên dùng định lý Brent như một cận dưới hoặc khẳng định mọi bộ lập lịch thực tế đều đạt đúng biểu thức đó khi có chi phí đồng bộ và giao tiếp.

## 10. Ví dụ: phép cộng giảm dần theo cây

Cho \(n\) số và cần tính tổng:

\[
S=\sum_{i=1}^{n}a_i
\]

### Cách cộng tuần tự

Cộng lần lượt:

\[
(((a_1+a_2)+a_3)+\cdots)+a_n
\]

Có \(n-1\) phép cộng và các phép cộng phụ thuộc nối tiếp.

\[
W=n-1,\qquad D=n-1
\]

Dù có nhiều bộ xử lý, đường găng vẫn có \(n-1\) phép cộng.

### Cách cộng theo cây cân bằng

Ở mỗi vòng, cộng các cặp độc lập. Kết quả của vòng trước được ghép ở vòng sau.

Với \(n\) là lũy thừa của 2, cây có:

\[
W=n-1,\qquad D=\log_2 n
\]

Với \(n\) bất kỳ, độ sâu có thể được chặn bởi:

\[
D=\lceil\log_2 n\rceil
\]

Work không đổi, nhưng span giảm từ \(n-1\) xuống \(O(\log n)\).

### Cận dưới với P bộ xử lý

Đối với cây cân bằng:

\[
T_P\geq
\max\left(
\left\lceil\frac{n-1}{P}\right\rceil,
\lceil\log_2 n\rceil
\right)
\]

Nếu \(n=1024\), ta có \(W=1023\), \(D=10\).

- Với \(P=4\): \(T_P\geq\max(256,10)=256\).
- Với \(P=64\): \(T_P\geq\max(16,10)=16\).
- Với \(P=256\): \(T_P\geq\max(4,10)=10\).
- Với \(P=1024\): \(T_P\geq\max(1,10)=10\).

Từ 256 lên 1.024 bộ xử lý, cận dưới không giảm nữa vì đường găng dài 10 bước.

Ví dụ cho thấy việc thay đổi cấu trúc phụ thuộc có thể quan trọng hơn chỉ tăng số bộ xử lý.

## 11. Ví dụ DAG với work và span khác nhau

Xét một DAG có:

- Một chuỗi phụ thuộc dài 6 thao tác.
- Thêm 11 thao tác độc lập, không làm dài chuỗi đó.
- Tổng cộng \(W=17\), span \(D=6\).

Cận dưới:

\[
T_P\geq\max\left(\frac{17}{P},6\right)
\]

Với \(P=2\):

\[
T_2\geq\max(8.5,6)
\]

Vì thời gian rời rạc, cần ít nhất 9 bước.

Với \(P=4\):

\[
T_4\geq\max(4.25,6)=6
\]

Với \(P=8\):

\[
T_8\geq\max(2.125,6)=6
\]

Tăng từ 4 lên 8 bộ xử lý không làm cận dưới giảm, vì đường găng đã chi phối.

DAG này cũng cho thấy \(W/P\) và \(D\) là hai giới hạn khác nhau. Khi \(P\) nhỏ, năng lực xử lý tổng thể chi phối. Khi \(P\) đủ lớn, chuỗi phụ thuộc chi phối.

## 12. Speedup bị giới hạn bởi work và span

Trong mô hình lý tưởng, chạy DAG tuần tự cần:

\[
T_1=W
\]

Speedup trên \(P\) bộ xử lý là:

\[
S_P=\frac{T_1}{T_P}=\frac W{T_P}
\]

Từ cận dưới \(T_P\geq W/P\):

\[
S_P\leq P
\]

Từ cận dưới \(T_P\geq D\):

\[
S_P\leq\frac WD
\]

Kết hợp:

\[
\boxed{S_P\leq\min\left(P,\frac WD\right)}
\]

Speedup không thể vượt quá số bộ xử lý, và cũng không thể vượt quá mức song song vốn có của DAG.

### Hiệu suất song song

Hiệu suất được định nghĩa:

\[
E_P=\frac{S_P}{P}
\]

Từ cận trên của speedup:

\[
E_P\leq\min\left(1,\frac{W}{PD}\right)
\]

Nếu \(P\) lớn hơn nhiều so với \(W/D\), hiệu suất tối đa theo cận span giảm. Các bộ xử lý bổ sung có thể không tìm được đủ thao tác độc lập để thực hiện.

Cần nhớ rằng đây là giới hạn lý tưởng theo DAG. Hiệu suất thực tế còn bị giảm bởi giao tiếp, đồng bộ, tranh chấp bộ nhớ và chi phí lập lịch.

## 13. Định luật Amdahl và phần tuần tự

Định luật Amdahl xem một phép tính có phần tuần tự không thể song song hóa và phần còn lại có thể chia đều trên \(P\) bộ xử lý.

Gọi \(f\) là tỷ lệ thời gian tuần tự trong tổng thời gian chạy một bộ xử lý. Chuẩn hóa thời gian tuần tự thành 1:

- Phần tuần tự tốn \(f\).
- Phần có thể song song tốn \(1-f\), khi chia trên \(P\) bộ xử lý còn \((1-f)/P\).

Thời gian lý tưởng:

\[
T_P=f+\frac{1-f}{P}
\]

Do đó speedup tối đa:

\[
\boxed{S_P\leq\frac{1}{f+(1-f)/P}}
\]

Khi \(P\to\infty\):

\[
\boxed{S_{\infty}\leq\frac1f}
\]

Ngay cả khi có vô hạn bộ xử lý, phần tuần tự vẫn đặt ra một giới hạn.

### Ví dụ

Nếu 10% thời gian là tuần tự, \(f=0.1\). Với \(P=16\):

\[
S_{16}\leq
\frac{1}{0.1+0.9/16}
=6.4
\]

Có 16 bộ xử lý nhưng speedup tối đa chỉ 6,4 lần theo mô hình Amdahl.

Amdahl là một trường hợp mô hình hóa phần tuần tự. Span tổng quát của DAG cung cấp cận đường phụ thuộc ngay cả khi các nhánh tuần tự và song song đan xen phức tạp hơn.

## 14. Cận dưới số bộ xử lý để đạt thời hạn

Cận work cũng có thể đảo lại để trả lời câu hỏi: muốn hoàn thành trong tối đa \(T\) đơn vị thời gian thì cần ít nhất bao nhiêu bộ xử lý?

Từ:

\[
T\geq\frac WP
\]

suy ra điều kiện cần:

\[
\boxed{P\geq\frac WT}
\]

Với thời gian rời rạc:

\[
P\geq\left\lceil\frac WT\right\rceil
\]

Nhưng điều kiện này chưa đủ. Cần đồng thời:

\[
\boxed{D\leq T}
\]

Nếu \(D>T\), không có số bộ xử lý nào giúp DAG hoàn thành trong thời hạn \(T\) khi giữ nguyên các phụ thuộc và thời lượng thao tác.

### Ví dụ

Một DAG có \(W=10.000\), \(D=80\). Muốn hoàn thành trong \(T=100\):

\[
P\geq\left\lceil\frac{10.000}{100}\right\rceil=100
\]

và \(80\leq100\), nên hai điều kiện cần đều thỏa.

Nếu muốn hoàn thành trong 60 đơn vị thời gian, dù cấp 1.000 bộ xử lý, vẫn không thể đạt vì \(D=80>60\).

Đây là lý do cần giảm span hoặc thay đổi thuật toán nếu đường găng vượt thời hạn.

## 15. Work inflation trong thuật toán song song

Một thuật toán song song đôi khi thực hiện nhiều công việc hơn thuật toán tuần tự để tạo thêm cơ hội song song.

Gọi:

- \(W_1\): work của thuật toán tuần tự tham chiếu.
- \(W_P\): work của thuật toán song song.
- \(D_P\): span của thuật toán song song.

Cận dưới thời gian song song là:

\[
T_P\geq\max\left(\frac{W_P}{P},D_P\right)
\]

Nếu \(W_P\) lớn hơn nhiều so với \(W_1\), một phần lợi ích song song có thể bị tiêu hao bởi công việc bổ sung.

### Ví dụ

Một thuật toán tuần tự tốn \(W_1=1.000\) thao tác. Thuật toán song song tốn \(W_P=1.500\) thao tác vì cần chia đoạn, sao chép và hợp nhất.

Với \(P=100\), cận work của thuật toán song song là:

\[
\frac{W_P}{P}=15
\]

Nếu span là 40, thời gian không thể nhỏ hơn 40. Dù có 100 bộ xử lý, đường găng vẫn chi phối.

Khi đánh giá speedup so với thuật toán tuần tự, phải dùng đúng thời gian tuần tự tham chiếu và ghi rõ thuật toán song song có work inflation hay không.

Một thuật toán được gọi là work-efficient thường có:

\[
W_P=O(W_1)
\]

Trong thực tế, người thiết kế thường mong \(W_P\) cùng bậc và hệ số không quá lớn.

## 16. Vì sao cận work–span chưa mô tả hết phần cứng?

Mô hình work–span lý tưởng thường giả định:

- Các thao tác có chi phí đã xác định.
- Bộ xử lý có năng lực tương đương.
- Một thao tác sẵn sàng có thể được gán cho bộ xử lý phù hợp.
- Chi phí truyền dữ liệu và đồng bộ không được tính riêng hoặc đã được gộp vào thao tác.

Máy thực có thêm nhiều giới hạn:

### Giao tiếp

Dữ liệu có thể phải truyền giữa lõi CPU, socket hoặc nút mạng. Nếu có \(Q\) byte phải đi qua liên kết có băng thông \(\beta\), thời gian truyền có cận dưới:

\[
T_{\text{comm}}\geq\frac Q\beta
\]

### Độ trễ đồng bộ

Nếu có \(r\) vòng đồng bộ phụ thuộc nối tiếp và mỗi vòng có độ trễ tối thiểu \(\alpha\), ta có:

\[
T_{\text{sync}}\geq r\alpha
\]

### Băng thông bộ nhớ

Nếu phải chuyển \(Q_m\) byte qua hệ thống bộ nhớ có băng thông hữu hiệu \(\beta_m\):

\[
T_{\text{memory}}\geq\frac{Q_m}{\beta_m}
\]

Các cận này phụ thuộc mô hình phần cứng và cách phân bố dữ liệu. Khi có các cận bổ sung, thời gian thực tế phải thỏa tất cả, ví dụ:

\[
T_P\geq
\max\left(
\frac{W}{P},
D,
\frac{Q}{\beta},
\frac{Q_m}{\beta_m}
\right)
\]

Chỉ đưa một thành phần vào công thức khi đã xác định rõ lượng dữ liệu hoặc số vòng đồng bộ bắt buộc.

## 17. Phân biệt mô hình work–span, PRAM và máy thật

Các mô hình tính toán song song dùng những giả định khác nhau.

### Work–span

Tập trung vào tổng work và critical path của DAG. Đây là cách nhìn hữu ích để tách khả năng song song của thuật toán khỏi số bộ xử lý.

### PRAM

PRAM (*Parallel Random Access Machine*) giả định nhiều bộ xử lý truy cập một bộ nhớ chung theo các quy tắc nhất định. Các biến thể thường gặp:

- **EREW:** không cho phép nhiều bộ xử lý cùng đọc hoặc ghi một ô trong cùng bước.
- **CREW:** cho phép nhiều bộ xử lý cùng đọc nhưng không cùng ghi.
- **CRCW:** cho phép nhiều bộ xử lý cùng đọc và có quy tắc xử lý ghi đồng thời.

Cận thời gian phụ thuộc biến thể PRAM và giả định chi phí truy cập bộ nhớ.

### Máy thật

Máy thật có cache, NUMA, băng thông hữu hạn, mạng liên kết, hàng rào đồng bộ và bộ lập lịch luồng. Một bước PRAM không nhất thiết tương ứng với một bước thời gian phần cứng.

Do đó, khi báo cáo cận dưới, phải ghi rõ mô hình. Không nên lấy cận trong mô hình PRAM rồi diễn giải như thời gian mili giây trên một máy cụ thể.

## 18. Cận dưới của một thuật toán và cận dưới của bài toán

Đây là một phân biệt quan trọng.

Nếu xây dựng DAG cho một thuật toán cụ thể và tính được \(W,D\), ta có:

\[
T_P\geq\max(W/P,D)
\]

Đây là cận dưới cho **việc thực thi DAG của thuật toán đó**.

Muốn chứng minh cận dưới cho **mọi thuật toán giải bài toán**, cần chứng minh rằng mọi thuật toán hợp lệ đều phải có ít nhất một lượng work hoặc một đường phụ thuộc tối thiểu nào đó trong mô hình đã chọn.

Một thuật toán khác có thể:

- Dùng ít work hơn.
- Có span ngắn hơn.
- Dùng phép biến đổi toán học khác.
- Khai thác cấu trúc dữ liệu hoặc phần cứng khác.

Vì vậy, không được lấy \(D\) của một thuật toán cụ thể rồi kết luận mọi thuật toán giải bài toán đều cần ít nhất \(D\) bước song song.

### Cách diễn đạt chính xác

- “DAG của thuật toán A có work \(W\) và span \(D\), nên thời gian của A trên \(P\) bộ xử lý không nhỏ hơn \(\max(W/P,D)\).”
- “Trong mô hình X, mọi thuật toán cho bài toán Y cần ít nhất \(L(n)\) thao tác song song.” — phát biểu này cần một chứng minh cận dưới độc lập cho toàn bộ bài toán.

## 19. Quy trình phân tích cận dưới thời gian song song

Có thể áp dụng quy trình sau:

1. Xác định bài toán và thuật toán cụ thể cần phân tích.
2. Chọn mô hình tính toán: work–span, PRAM hoặc mô hình phần cứng có chi phí truyền dữ liệu.
3. Xác định thao tác nguyên thủy và thời lượng của chúng.
4. Xây dựng DAG, trong đó mỗi cạnh biểu diễn phụ thuộc bắt buộc.
5. Đếm tổng work \(W\).
6. Tìm đường phụ thuộc dài nhất và tính span \(D\).
7. Với \(P\) bộ xử lý, tính cận work \(W/P\).
8. Kết hợp hai cận bằng phép lấy cực đại.
9. Tính mức song song \(W/D\) và ngưỡng mà span bắt đầu chi phối.
10. Nếu cần, dùng Brent để so sánh với một cận trên lịch thực thi.
11. Xem work inflation khi so với thuật toán tuần tự.
12. Bổ sung cận giao tiếp, đồng bộ và băng thông nếu mô hình yêu cầu.
13. Ghi rõ cận đang áp dụng cho một thuật toán hay cho mọi thuật toán của bài toán.
14. So sánh cận lý thuyết với số đo thực nghiệm mà không đồng nhất hai loại kết quả.

## 20. Những lỗi thường gặp

**Chỉ dùng \(W/P\) làm thời gian song song.** Cần xét cả span \(D\); đường phụ thuộc có thể chi phối.

**Cộng \(W/P+D\) rồi gọi đó là cận dưới.** Cận dưới cơ bản là cực đại của hai đại lượng. Tổng thường xuất hiện trong cận trên lập lịch.

**Cho rằng thêm bộ xử lý luôn làm thời gian giảm.** Khi \(P\) đủ lớn, span đặt ra sàn thời gian.

**Nhầm work với span.** Work là tổng số thao tác; span là độ dài đường phụ thuộc dài nhất.

**Đếm số đỉnh nhưng bỏ qua trọng số.** Nếu thao tác có thời lượng khác nhau, cần tính work và span có trọng số.

**Xem \(W/D\) là số thao tác sẵn sàng ở mọi thời điểm.** Đây là mức song song trung bình của DAG, không phải độ rộng tại từng bước.

**Lấy span của một thuật toán làm cận dưới cho mọi thuật toán.** Cận đó chỉ áp dụng cho DAG đang xét trừ khi có chứng minh tổng quát hơn.

**Bỏ qua work inflation.** Thuật toán song song có thể thực hiện thêm công việc so với thuật toán tuần tự.

**Dùng định luật Amdahl thay cho mọi phân tích DAG.** Amdahl mô hình hóa phần tuần tự cố định; span mô tả phụ thuộc tổng quát hơn.

**Bỏ qua giao tiếp và đồng bộ.** Cận work–span lý tưởng có thể đánh giá thấp thời gian trên máy phân tán hoặc NUMA.

**So sánh cận của các mô hình khác nhau.** Cần nêu rõ PRAM, work–span hay phần cứng thực tế.

**Nhầm cận dưới với dự đoán thời gian chính xác.** Cận dưới cho biết mức không thể vượt qua, không nhất thiết là thời gian thuật toán sẽ đạt được.

## 21. Tự kiểm tra

**Câu 1.** Work \(W\) của một DAG biểu diễn điều gì?

**Gợi ý:** Tổng số thao tác cần thực hiện, hoặc tổng trọng số thao tác nếu dùng thời lượng khác nhau.

**Câu 2.** Span \(D\) là gì?

**Gợi ý:** Độ dài hoặc tổng thời lượng của đường phụ thuộc dài nhất trong DAG.

**Câu 3.** Vì sao \(T_P\geq W/P\)?

**Gợi ý:** \(P\) bộ xử lý chỉ thực hiện tối đa \(P\) thao tác đơn vị trong một đơn vị thời gian; cần hoàn thành tổng cộng \(W\) thao tác.

**Câu 4.** Vì sao \(T_P\geq D\)?

**Gợi ý:** Các thao tác trên đường găng phụ thuộc nối tiếp nên không thể chạy đồng thời.

**Câu 5.** Cận dưới kết hợp hai đại lượng là gì?

**Gợi ý:** \(T_P\geq\max(W/P,D)\), hoặc dùng \(\lceil W/P\rceil\) khi thời gian nguyên.

**Câu 6.** Mức song song \(W/D\) cho biết điều gì?

**Gợi ý:** Mức song song trung bình của DAG và ngưỡng mà cận span có thể bắt đầu chi phối khi tăng số bộ xử lý.

**Câu 7.** Nếu \(W=1.000\), \(D=20\), \(P=100\), cận dưới thời gian là bao nhiêu?

**Gợi ý:** \(\max(1.000/100,20)=20\) đơn vị thời gian.

**Câu 8.** Vì sao không thể kết luận mọi thuật toán giải cùng bài toán đều có span \(D\) chỉ từ DAG của một thuật toán?

**Gợi ý:** Thuật toán khác có thể có DAG, work hoặc cấu trúc phụ thuộc khác; cần chứng minh cận dưới cho mọi thuật toán trong mô hình.

**Câu 9.** Định lý Brent khác cận work–span phía dưới như thế nào?

**Gợi ý:** \(\max(W/P,D)\) là cận dưới cho mọi lịch; \(W/P+O(D)\) là cận trên đạt được bởi một lịch phù hợp trong mô hình lý tưởng.

**Câu 10.** Khi nào cần bổ sung cận giao tiếp hoặc băng thông?

**Gợi ý:** Khi lượng dữ liệu bắt buộc phải truyền qua liên kết hoặc hệ thống bộ nhớ có thể chi phối thời gian và chưa được tính trong work–span.

