# Đồ thị tác vụ và các phụ thuộc giới hạn thực hiện đồng thời

Một thuật toán song song có thể chứa nhiều công việc, nhưng không phải mọi công việc đều có thể chạy cùng lúc. Một tác vụ chỉ được bắt đầu khi các kết quả mà nó phụ thuộc đã sẵn sàng. Đồ thị tác vụ biểu diễn các quan hệ trước-sau này bằng đỉnh và cạnh có hướng. Từ đồ thị, ta xác định tổng khối lượng công việc, đường găng, mức song song tiềm năng và giới hạn tốc độ khi chỉ có hữu hạn bộ xử lý.

Đồ thị tác vụ giúp phân biệt hai nguyên nhân khiến chương trình không tăng tốc: thiếu bộ xử lý hoặc thiếu công việc độc lập để giao cho các bộ xử lý. Nếu mọi tác vụ đều phụ thuộc nối tiếp, thêm bộ xử lý không rút ngắn được đường găng. Nếu có nhiều nhánh độc lập nhưng số tác vụ quá ít hoặc phân chia không cân bằng, một số bộ xử lý có thể phải chờ. Phân tích đúng cần tính cả phụ thuộc dữ liệu, đồng bộ, chi phí tạo tác vụ và trao đổi dữ liệu.

Bài học thuộc chương **Phân tích song song** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Mô hình hóa thuật toán bằng đồ thị tác vụ có hướng không chu trình.
- Diễn giải cạnh phụ thuộc và xác định tập tác vụ sẵn sàng.
- Tính work, span, đường găng và mức song song tiềm năng.
- Suy ra cận thời gian với \(P\) bộ xử lý.
- Phân biệt phụ thuộc dữ liệu thật với phụ thuộc phát sinh do cách cài đặt.
- Nhận diện các loại phụ thuộc đọc-ghi và phụ thuộc điều khiển.
- Đánh giá ảnh hưởng của kích thước tác vụ, đồng bộ, giao tiếp và mất cân bằng tải.

## 1. Từ thuật toán tuần tự đến tập tác vụ

Một thuật toán tuần tự thường được mô tả như một chuỗi thao tác. Khi chuyển sang song song, ta chia công việc thành các tác vụ (tasks). Mỗi tác vụ là một đơn vị công việc có thể được lập lịch độc lập khi các điều kiện tiên quyết đã thỏa mãn.

Ví dụ, để tính tổng bốn phần tử:

\[
S=a_1+a_2+a_3+a_4
\]

Ta có thể tính hai tổng con độc lập:

\[
x=a_1+a_2,\qquad y=a_3+a_4
\]

rồi tính:

\[
S=x+y
\]

Hai phép cộng đầu không phụ thuộc nhau và có thể chạy đồng thời. Phép cộng cuối phải chờ cả \(x\) và \(y\). Cấu trúc trước-sau này là thông tin quan trọng để phân tích song song.

## 2. Đồ thị tác vụ có hướng

Đồ thị tác vụ được biểu diễn:

\[
G=(V,E)
\]

Trong đó:

- \(V\) là tập đỉnh, mỗi đỉnh biểu diễn một tác vụ.
- \(E\) là tập cạnh có hướng, mỗi cạnh biểu diễn một quan hệ phụ thuộc.

Nếu có cạnh:

\[
(u,v)\in E
\]

thì tác vụ \(v\) chỉ được bắt đầu sau khi tác vụ \(u\) hoàn tất. Ta nói \(u\) là tiền nhiệm của \(v\), còn \(v\) là hậu nhiệm của \(u\).

Đồ thị tác vụ thường phải là đồ thị có hướng không chu trình (DAG). Nếu tồn tại chu trình phụ thuộc, chẳng hạn \(A\) chờ \(B\), \(B\) chờ \(C\), còn \(C\) chờ \(A\), không tác vụ nào trong chu trình có thể hoàn tất trước để mở khóa tác vụ tiếp theo.

### 2.1. Sơ đồ ví dụ

Giả sử tác vụ A và B độc lập; C cần cả A lẫn B; D chỉ cần A; E cần cả C và D:

~~~mermaid
flowchart LR
    A[A: chuẩn bị dữ liệu] --> C[C: kết hợp kết quả]
    B[B: tính nhánh phụ] --> C
    A --> D[D: kiểm tra]
    C --> E[E: tạo kết quả]
    D --> E
~~~

Từ sơ đồ:

- A và B có thể bắt đầu cùng lúc.
- C chỉ sẵn sàng khi A và B hoàn tất.
- D chỉ cần chờ A.
- E chỉ sẵn sàng khi C và D hoàn tất.

Đồ thị mô tả điều kiện đúng đắn của lịch thực hiện, không quy định bộ xử lý cụ thể nào sẽ chạy tác vụ nào.

## 3. Tác vụ sẵn sàng và thứ tự topo

Một tác vụ \(v\) được gọi là sẵn sàng (ready) khi tất cả tiền nhiệm trực tiếp của nó đã hoàn tất. Tác vụ không có tiền nhiệm có thể sẵn sàng ngay từ đầu.

Tại một thời điểm:

- Nếu có nhiều tác vụ sẵn sàng, bộ lập lịch có thể phân phối chúng cho nhiều bộ xử lý.
- Nếu không có tác vụ sẵn sàng nhưng còn tác vụ chưa hoàn tất, có thể lịch đã gặp bế tắc do mô hình phụ thuộc sai hoặc tài nguyên bị khóa.
- Nếu chỉ có một tác vụ sẵn sàng, nhiều bộ xử lý khác phải chờ dù chúng vẫn còn năng lực tính toán.

Với DAG, tồn tại ít nhất một thứ tự topo: một thứ tự liệt kê các đỉnh sao cho mọi đỉnh đứng trước các hậu nhiệm của nó. Thứ tự topo chứng minh rằng có thể sắp xếp các tác vụ theo quan hệ trước-sau mà không vi phạm cạnh phụ thuộc.

Thứ tự topo không phải một lịch song song hoàn chỉnh. Nhiều thứ tự topo khác nhau có thể tồn tại, và bộ lập lịch cần chọn cách gán tác vụ vào thời gian và bộ xử lý.

## 4. Trọng số của tác vụ và cạnh

Trong mô hình đơn giản, mỗi tác vụ có thời gian thực hiện \(w(v)\). Đồ thị có trọng số cho phép các tác vụ có chi phí khác nhau:

\[
w(v)\geq0
\]

Một số mô hình còn gán trọng số cho cạnh để biểu diễn chi phí truyền dữ liệu, đồng bộ hoặc khởi động tác vụ. Nếu cạnh \(u\to v\) có chi phí truyền \(c(u,v)\), tác vụ \(v\) chỉ có thể bắt đầu sau khi kết quả từ \(u\) được chuyển đến nơi thực thi.

Khi bỏ qua chi phí giao tiếp, ta đang giả định dữ liệu được chia sẻ với chi phí không đáng kể hoặc đã được tính vào trọng số tác vụ. Khi chi phí giao tiếp đáng kể, phải đưa nó vào mô hình thay vì chỉ đếm số đỉnh.

## 5. Work: tổng khối lượng công việc

Work, ký hiệu \(W\), là tổng thời gian thực thi của tất cả tác vụ nếu cộng chi phí từng tác vụ:

\[
\boxed{W=\sum_{v\in V}w(v)}
\]

Trong mô hình tác vụ đơn vị, \(W=|V|\). Work thể hiện tổng lượng công việc mà hệ thống phải hoàn thành, bất kể có bao nhiêu bộ xử lý.

Nếu thuật toán chạy tuần tự theo cùng cách phân rã tác vụ và không có chi phí song song bổ sung, thời gian tuần tự tương ứng xấp xỉ \(W\). Trong thực tế, một bản tuần tự tối ưu có thể dùng thuật toán khác hoặc tránh một số chi phí tạo tác vụ; vì vậy cần nêu rõ \(W\) đang đo chương trình song song hay thuật toán tuần tự tương đương.

Work là cận dưới cho tổng tài nguyên tính toán. Thêm bộ xử lý có thể phân phối work, nhưng không xóa bỏ lượng công việc phải làm.

## 6. Span và đường găng

Span, ký hiệu \(S\), là độ dài của đường đi có tổng trọng số lớn nhất trong DAG:

\[
\boxed{
S=\max_{\pi\text{ là đường đi trong }G}
\sum_{v\in\pi}w(v)
}
\]

Đường đạt giá trị lớn nhất được gọi là đường găng (critical path). Các tác vụ trên đường găng có quan hệ phụ thuộc khiến chúng không thể chồng lấp theo cách vi phạm thứ tự.

Ngay cả khi có vô hạn bộ xử lý, thời gian thực hiện không thể nhỏ hơn \(S\), vì mỗi tác vụ trên đường găng phải chờ tác vụ tiền nhiệm tương ứng.

Span không phải tổng work. Các nhánh độc lập có thể chạy cùng lúc nên thời gian vô hạn bộ xử lý được quyết định bởi đường găng, không phải tổng thời gian của mọi nhánh.

## 7. Ví dụ tính work và span

Xét DAG có bốn tác vụ:

- A mất 4 đơn vị thời gian.
- B mất 6 đơn vị thời gian.
- C mất 3 đơn vị thời gian và cần A, B hoàn tất.
- D mất 2 đơn vị thời gian và chỉ cần A hoàn tất.

Các cạnh:

\[
A\to C,\quad B\to C,\quad A\to D
\]

Work:

\[
W=4+6+3+2=15
\]

Các đường chính:

- A rồi C: \(4+3=7\).
- B rồi C: \(6+3=9\).
- A rồi D: \(4+2=6\).

Do đó:

\[
S=9
\]

Đường găng là B rồi C. Dù có thể chạy A và B cùng lúc, C vẫn phải chờ B hoàn tất; sau đó C cần thêm 3 đơn vị thời gian.

Với vô hạn bộ xử lý, có thể lập lịch:

- Thời điểm 0–4: A và B cùng chạy.
- Thời điểm 4–6: D chạy; B vẫn tiếp tục đến thời điểm 6.
- Thời điểm 6–9: C chạy.

Thời gian hoàn tất là 9, đúng bằng span.

## 8. Cận thời gian với P bộ xử lý

Giả sử có \(P\) bộ xử lý giống nhau, mỗi bộ xử lý chỉ chạy một tác vụ tại một thời điểm. Mọi lịch hợp lệ phải thỏa hai cận:

### 8.1. Cận theo work

Tổng năng lực xử lý trong thời gian \(T_P\) là \(P T_P\). Để hoàn thành work \(W\):

\[
P T_P\geq W
\]

Suy ra:

\[
T_P\geq\frac WP
\]

### 8.2. Cận theo span

Các tác vụ trên đường găng phải thực hiện tuần tự theo phụ thuộc. Do đó:

\[
T_P\geq S
\]

Kết hợp:

\[
\boxed{
T_P\geq\max\left(\frac WP,S\right)
}
\]

Đây là cận dưới cho mọi lịch trên \(P\) bộ xử lý. Nó cho thấy tăng số bộ xử lý chỉ có ích đến khi thành phần \(W/P\) không còn lớn hơn span.

## 9. Mức song song tiềm năng

Tỷ số:

\[
\boxed{\mathcal P=\frac WS}
\]

được gọi là parallelism hoặc average parallelism của DAG. Nó đo mức công việc trung bình có thể thực hiện song song dọc theo thời gian đường găng.

Nếu \(W/S=1\), DAG gần như hoàn toàn tuần tự: tổng work xấp xỉ span.

Nếu \(W/S\) lớn, có nhiều công việc độc lập so với độ sâu phụ thuộc.

Với ví dụ ở trên:

\[
\mathcal P=\frac{15}{9}=\frac53
\]

Nghĩa là mức song song trung bình bị giới hạn ở khoảng 1,67 bộ xử lý hữu ích theo mô hình work-span. Dù hệ thống có 8 bộ xử lý, DAG này không chứa đủ work độc lập để giữ cả 8 bộ xử lý bận trong toàn bộ thời gian.

## 10. Định luật Brent và lập lịch tham lam

Một kết quả cơ bản trong phân tích work-span cho biết có thể lập lịch DAG trên \(P\) bộ xử lý với thời gian bị chặn bởi:

\[
\boxed{T_P=O\left(\frac WP+S\right)}
\]

Đây thường được gọi là định luật Brent trong mô hình tính toán song song phù hợp. Kết hợp với cận dưới:

\[
\max(W/P,S)\leq T_P
\]

ta thấy work và span cùng xác định bậc thời gian khi có lịch lập lịch đủ tốt và overhead không chi phối.

Một bộ lập lịch tham lam (greedy) không để bộ xử lý rảnh nếu vẫn còn tác vụ sẵn sàng thường đạt cận trên cùng bậc. Ý tưởng là tại mỗi thời điểm, nếu chưa có đủ \(P\) tác vụ sẵn sàng thì DAG đang bị giới hạn bởi các phụ thuộc trên một số đường đi; nếu có ít nhất \(P\) tác vụ sẵn sàng thì có thể dùng đủ năng lực xử lý.

Kết quả này là bảo đảm cho mô hình lý tưởng. Một runtime thực tế còn chịu chi phí tạo tác vụ, hàng đợi, di chuyển dữ liệu, đồng bộ và tranh chấp tài nguyên.

## 11. Lập lịch theo mức và độ rộng của DAG

Một cách trực quan để nhìn khả năng đồng thời là phân chia DAG thành các mức:

- Mức 0 gồm các tác vụ không có tiền nhiệm.
- Mức 1 gồm các tác vụ chỉ sẵn sàng sau khi các tiền nhiệm ở mức trước hoàn tất.
- Tiếp tục cho đến khi mọi tác vụ được gán mức.

Các tác vụ trong cùng một mức không nhất thiết luôn độc lập nếu có cạnh cùng mức; theo định nghĩa mức dựa trên độ sâu dài nhất, cạnh từ \(u\) sang \(v\) làm mức của \(v\) lớn hơn mức của \(u\), nên không có cạnh giữa hai tác vụ cùng mức.

Độ rộng của một mức là số tác vụ có thể chạy đồng thời ở mức đó. Độ rộng lớn nhất trong các mức cho biết có thể có bao nhiêu tác vụ sẵn sàng cùng lúc theo cách phân tầng này.

Tuy nhiên, độ rộng lớn nhất không đủ để xác định thời gian chạy. Một DAG có thể có một mức rất rộng nhưng các mức khác rất hẹp; tổng work và đường găng vẫn cần được tính.

## 12. Các loại phụ thuộc dữ liệu

Phụ thuộc dữ liệu xuất hiện khi một tác vụ đọc hoặc ghi dữ liệu mà tác vụ khác cũng sử dụng.

### 12.1. Read after write (RAW)

Đây là phụ thuộc thật: tác vụ B cần đọc giá trị do A tạo ra.

Ví dụ:

~~~text
A: x = compute()
B: y = x + 1
~~~

B phải chờ A ghi x xong. Ta cần cạnh:

\[
A\to B
\]

### 12.2. Write after read (WAR)

Tác vụ B ghi vào vị trí mà A phải đọc giá trị cũ trước đó.

Ví dụ:

~~~text
A: y = x + 1
B: x = 0
~~~

Nếu B ghi x trước khi A đọc x, kết quả có thể thay đổi. Vì vậy cần bảo đảm A đọc x trước B ghi x. Đây là phụ thuộc chống (anti-dependency), có thể phát sinh do tái sử dụng cùng vị trí lưu trữ.

### 12.3. Write after write (WAW)

Hai tác vụ ghi cùng một vị trí. Nếu thứ tự ghi ảnh hưởng kết quả cuối, cần xác định thứ tự:

~~~text
A: x = 1
B: x = 2
~~~

Nếu đặc tả yêu cầu giá trị cuối là 2, B phải ghi sau A. Nếu không có quy tắc thứ tự, kết quả có thể phụ thuộc lịch chạy.

### 12.4. Phụ thuộc điều khiển

Một nhánh tác vụ chỉ được thực hiện khi kết quả điều kiện đã biết:

~~~text
A: flag = test(input)
B: process_left()   if flag
C: process_right()  if not flag
~~~

B hoặc C chỉ được kích hoạt sau khi A xác định flag. Hai nhánh B và C không cần chạy đồng thời vì chỉ một nhánh được chọn trong một lần thực thi.

## 13. Phụ thuộc thật và phụ thuộc do cách cài đặt

Không phải mọi thứ tự tuần tự trong mã nguồn đều là phụ thuộc bắt buộc. Một vòng lặp có thể được viết tuần tự nhưng các vòng lặp độc lập về dữ liệu:

~~~text
for i = 0 to n - 1:
    B[i] = A[i] * 2
~~~

Mỗi vòng chỉ đọc A[i] và ghi B[i]. Nếu các vùng nhớ không chồng lấp và không có trạng thái dùng chung, các vòng có thể chạy song song.

Ngược lại:

~~~text
for i = 1 to n - 1:
    A[i] = A[i] + A[i - 1]
~~~

Mỗi vòng đọc giá trị mà vòng trước vừa cập nhật. Đây là phụ thuộc vòng lặp theo chuỗi và không thể tùy tiện thực hiện tất cả vòng cùng lúc.

Một số phụ thuộc chỉ tồn tại vì dùng chung biến tạm, khóa hoặc cấu trúc dữ liệu có cập nhật tuần tự. Có thể tái thiết kế dữ liệu hoặc dùng phép reduction để loại bỏ phụ thuộc nhân tạo, nhưng phải chứng minh ngữ nghĩa vẫn đúng.

## 14. Phụ thuộc vòng lặp và phép reduction

Nhiều phép tổng hợp có thể được biến đổi từ một chuỗi phụ thuộc thành cây giảm:

### Cộng tổng tuần tự

\[
s_1=a_1+a_2,\quad
s_2=s_1+a_3,\quad\ldots
\]

Mỗi bước phụ thuộc kết quả trước, nên span là \(\Theta(n)\).

### Cộng tổng theo cây

Chia dãy thành các cặp, cộng song song, rồi tiếp tục cộng các tổng con:

\[
W=\Theta(n),\qquad S=\Theta(\log n)
\]

Nếu phép cộng có tính kết hợp và kết quả được phép thay đổi thứ tự nhóm, cây reduction bảo toàn tổng về mặt toán học.

Với số thực dấu phẩy động, phép cộng không hoàn toàn kết hợp do làm tròn. Cây reduction có thể cho kết quả khác phép cộng tuần tự ở các bit cuối. Nếu yêu cầu tái lập chính xác theo thứ tự tuần tự, cần mô hình hóa ràng buộc đó hoặc dùng kỹ thuật cộng có bảo đảm phù hợp.

## 15. Tác vụ quá nhỏ và chi phí tạo tác vụ

Một đồ thị có hàng triệu tác vụ nhỏ không nhất thiết chạy nhanh hơn đồ thị có ít tác vụ lớn. Mỗi tác vụ có thể phát sinh:

- Chi phí tạo và đưa vào hàng đợi.
- Chi phí lấy tác vụ khỏi hàng đợi.
- Chi phí đồng bộ và đánh thức luồng.
- Chi phí truyền tham chiếu hoặc sao chép dữ liệu.
- Chi phí chuyển ngữ cảnh hoặc quản lý runtime.

Nếu công việc bên trong một tác vụ quá nhỏ, overhead có thể lớn hơn phần tính toán hữu ích.

Một cách giảm overhead là gộp nhiều thao tác nhỏ thành một tác vụ lớn hơn. Nhưng gộp quá nhiều có thể giảm số tác vụ sẵn sàng và làm mất khả năng cân bằng tải. Cần chọn kích thước tác vụ sao cho đủ lớn để bù chi phí quản lý, nhưng vẫn đủ nhỏ để phân phối công việc.

## 16. Mất cân bằng tải

Giả sử có bốn tác vụ độc lập với thời gian:

\[
1,\ 1,\ 1,\ 9
\]

Với bốn bộ xử lý, nếu mỗi bộ xử lý nhận một tác vụ, ba bộ xử lý hoàn thành sau 1 đơn vị nhưng bộ xử lý cuối phải chạy 9 đơn vị. Tổng thời gian vẫn là 9.

Nếu có thể chia tác vụ dài thành các phần độc lập, công việc có thể được phân phối đều hơn. Nhưng nếu tác vụ dài có phụ thuộc nội tại, việc chia nhỏ có thể không khả thi hoặc làm tăng overhead.

Đồ thị tác vụ giúp nhận ra:

- Nhánh nào có work lớn.
- Tác vụ nào nằm trên đường găng.
- Tác vụ nào có thể chia nhỏ.
- Điểm nào cần đồng bộ trước khi tiếp tục.

Một bộ lập lịch động có thể phân phối tác vụ sẵn sàng theo thời gian, giảm phụ thuộc vào phân chia tĩnh. Dù vậy, nó không thể vượt qua phụ thuộc thật của DAG.

## 17. Speedup và hiệu suất sử dụng bộ xử lý

Gọi \(T_1\) là thời gian chạy trên một bộ xử lý và \(T_P\) là thời gian chạy trên \(P\) bộ xử lý.

Speedup:

\[
\boxed{S_P=\frac{T_1}{T_P}}
\]

Hiệu suất:

\[
\boxed{E_P=\frac{S_P}{P}}
\]

Nếu \(T_1\approx W\), speedup lý tưởng là \(P\), còn hiệu suất lý tưởng là 1.

Từ cận span:

\[
T_P\geq S
\]

nên:

\[
S_P\leq\frac WS=\mathcal P
\]

Mức song song tiềm năng \(\mathcal P=W/S\) giới hạn speedup ngay cả khi có nhiều bộ xử lý.

Nếu \(P\) vượt xa \(W/S\), phần lớn bộ xử lý không thể được giữ bận liên tục. Khi đó tăng thêm bộ xử lý thường đem lại ít lợi ích.

## 18. Liên hệ với định luật Amdahl

Nếu một phần \(f\) của chương trình bắt buộc chạy tuần tự và phần còn lại có thể song song hoàn hảo, speedup trên \(P\) bộ xử lý bị chặn bởi:

\[
S_P\leq
\frac{1}{f+\frac{1-f}{P}}
\]

Khi \(P\to\infty\):

\[
S_P\leq\frac1f
\]

Đường găng trong DAG tổng quát hóa ý tưởng này: không chỉ một đoạn tuần tự duy nhất mà có thể có nhiều chuỗi phụ thuộc, các nhánh và điểm hội tụ. Work-span cho phép phân tích cấu trúc đó chi tiết hơn.

## 19. Tính đúng đắn khi chạy đồng thời

Một DAG đúng cần biểu diễn đủ mọi phụ thuộc có ảnh hưởng đến kết quả. Nếu thiếu cạnh, hai tác vụ có thể chạy đồng thời dù một tác vụ cần dữ liệu mà tác vụ kia chưa tạo xong.

Các vấn đề cần kiểm tra:

- **Race condition:** hai tác vụ truy cập cùng dữ liệu, trong đó ít nhất một tác vụ ghi, mà không có đồng bộ phù hợp.
- **Atomicity:** cập nhật cần được thực hiện như một thao tác nguyên tử nếu nhiều luồng cùng thay đổi trạng thái.
- **Visibility:** kết quả ghi phải được nhìn thấy bởi tác vụ hậu nhiệm sau khi quan hệ đồng bộ hoàn tất.
- **Deadlock:** các tác vụ hoặc luồng chờ lẫn nhau theo chu trình tài nguyên.
- **Determinism:** lịch chạy khác nhau có thể làm thay đổi kết quả nếu phép toán hoặc thứ tự cập nhật không được kiểm soát.

Không phải mọi truy cập chung đều tạo phụ thuộc. Nhiều tác vụ có thể cùng đọc một dữ liệu bất biến. Vấn đề xuất hiện khi có ghi hoặc khi kết quả phụ thuộc thứ tự quan sát cập nhật.

## 20. Tác vụ động và đồ thị phụ thuộc lúc chạy

Một số thuật toán không biết toàn bộ đồ thị tác vụ trước khi chạy. Tác vụ mới có thể được sinh ra dựa trên dữ liệu vừa xử lý:

- Duyệt đồ thị: khi xử lý một đỉnh mới, thuật toán phát hiện các đỉnh lân cận.
- Chia để trị: mỗi tác vụ sinh ra hai bài toán con.
- Tìm kiếm nhánh-cận: trạng thái được mở rộng tùy theo cận và dữ liệu.
- Xử lý luồng: tác vụ mới xuất hiện khi có dữ liệu đầu vào.

Trong trường hợp này, DAG là mô hình logic của các phụ thuộc thực tế, còn runtime xây dựng hoặc cập nhật hàng đợi tác vụ trong lúc chạy.

Phân tích cần xét cả:

- Tổng số tác vụ được sinh ra.
- Độ sâu phụ thuộc lớn nhất.
- Kích thước work ở từng nhánh.
- Chi phí tạo tác vụ và đồng bộ.
- Khả năng sinh quá nhiều tác vụ nhỏ hoặc quá ít tác vụ song song.

Nếu nhánh tìm kiếm phụ thuộc kết quả trước, đồ thị thực thi có thể khác nhau giữa các đầu vào. Khi đó cần phân tích theo đầu vào hoặc kỳ vọng theo mô hình dữ liệu.

## 21. Giao tiếp và truyền dữ liệu giữa các tác vụ

Một cạnh phụ thuộc có thể yêu cầu chuyển dữ liệu từ bộ xử lý chạy tác vụ tiền nhiệm sang bộ xử lý chạy hậu nhiệm.

Nếu dữ liệu có kích thước \(s\), chi phí truyền có thể được mô hình hóa đơn giản:

\[
T_{\mathrm{comm}}=\alpha+\beta s
\]

Trong đó:

- \(\alpha\) là độ trễ cố định cho một lần truyền.
- \(\beta\) là chi phí trên mỗi đơn vị dữ liệu.
- \(s\) là kích thước dữ liệu được truyền.

Nếu hai tác vụ chạy trên cùng bộ xử lý, dữ liệu có thể được truyền qua bộ nhớ cục bộ hoặc cache với chi phí thấp hơn. Nếu chạy trên hai nút máy khác nhau, có thể phát sinh giao tiếp mạng.

Một DAG có nhiều cạnh không nhất thiết luôn tốn giao tiếp lớn; cần xem kích thước dữ liệu trên cạnh và cách ánh xạ tác vụ lên bộ xử lý. Ngược lại, một số ít cạnh có thể mang dữ liệu rất lớn và trở thành nút thắt.

## 22. Đo thực nghiệm work, span và thời gian

Để đánh giá một chương trình song song:

1. Ghi tổng số tác vụ và tổng work ước lượng.
2. Xác định đường găng hoặc ước lượng span từ DAG thực thi.
3. Đo thời gian trên một bộ xử lý làm mốc.
4. Đo thời gian với nhiều giá trị \(P\).
5. Tính speedup và efficiency.
6. Ghi số tác vụ sẵn sàng theo thời gian.
7. Đo thời gian chờ đồng bộ và chi phí giao tiếp.
8. Đo độ lệch giữa các bộ xử lý để phát hiện mất cân bằng tải.
9. Lặp lại trên các kích thước và loại đầu vào khác nhau.
10. Báo cáo cả thời gian trung bình và phân vị khi độ trễ biến động.

Không nên chỉ đo thời gian tổng rồi kết luận thuật toán có khả năng song song tốt hay kém. Work, span, số tác vụ sẵn sàng, overhead và giao tiếp giúp giải thích nguyên nhân.

## 23. Quy trình phân tích một đồ thị tác vụ

Khi nhận một thuật toán song song, hãy thực hiện:

1. Xác định các tác vụ cơ bản và trọng số của chúng.
2. Xác định mọi quan hệ trước-sau bắt buộc.
3. Vẽ DAG và kiểm tra không có chu trình.
4. Xác định tác vụ sẵn sàng và các mức của đồ thị.
5. Tính work \(W\) bằng tổng trọng số đỉnh.
6. Tính span \(S\) bằng đường đi dài nhất.
7. Tính parallelism \(W/S\).
8. Dùng \(\max(W/P,S)\) làm cận dưới thời gian.
9. Ước lượng cận trên với lịch tham lam theo work-span.
10. Bổ sung chi phí tạo tác vụ, đồng bộ, truyền dữ liệu và I/O.
11. Kiểm tra race condition và tính đúng đắn của các cạnh phụ thuộc.
12. Đối chiếu mô hình với speedup và efficiency đo được.

Một DAG có ít cạnh chưa chắc song song tốt; một DAG có nhiều cạnh cũng chưa chắc kém. Điều quan trọng là cấu trúc phụ thuộc, trọng số tác vụ, độ sâu đường găng và chi phí thực hiện các cạnh.

## 24. Những lỗi thường gặp

- **Nhầm work với span.** Work là tổng chi phí mọi tác vụ; span là chi phí đường phụ thuộc dài nhất.
- **Cho rằng nhiều đỉnh đồng nghĩa nhiều song song.** Nếu các đỉnh nối thành một chuỗi, chúng vẫn phải chạy tuần tự.
- **Bỏ sót cạnh phụ thuộc dữ liệu.** DAG thiếu cạnh có thể cho lịch chạy sai kết quả.
- **Thêm cạnh không cần thiết.** Phụ thuộc nhân tạo làm giảm số tác vụ sẵn sàng và giới hạn concurrency.
- **Dùng thứ tự topo như lịch chạy.** Thứ tự topo chỉ bảo đảm tính hợp lệ, không tối ưu thời gian trên \(P\) bộ xử lý.
- **Lấy \(W/P\) làm thời gian chạy chính xác.** Span có thể lớn hơn và trở thành giới hạn.
- **Tính parallelism \(W/S\) rồi xem đó là speedup chắc chắn.** Đây là giới hạn tiềm năng trong mô hình, không phải bảo đảm của triển khai.
- **Bỏ qua tác vụ quá nhỏ.** Overhead quản lý có thể lớn hơn công việc hữu ích.
- **Bỏ qua mất cân bằng tải.** Một nhánh dài có thể giữ thời gian hoàn tất dù nhiều bộ xử lý đã rảnh.
- **Coi mọi truy cập chung là phụ thuộc.** Nhiều tác vụ cùng đọc dữ liệu bất biến vẫn có thể chạy song song.
- **Bỏ qua giao tiếp trên cạnh.** Dữ liệu lớn hoặc truyền qua mạng có thể làm span thực tế tăng.
- **Cho rằng kết quả reduction luôn giống hệt thứ tự tuần tự.** Số thực dấu phẩy động có thể thay đổi do thứ tự nhóm phép cộng.

## 25. Bài tập tự luyện

**Bài 1.** Một DAG có ba tác vụ A, B, C với thời gian lần lượt là 5, 7, 2. A và B độc lập; C cần cả A và B. Tính work, span và parallelism.

**Gợi ý đáp án:**

\[
W=5+7+2=14
\]

Đường dài nhất là B rồi C:

\[
S=7+2=9
\]

Do đó:

\[
\mathcal P=W/S=14/9
\]

**Bài 2.** Với DAG ở Bài 1, có \(P=4\) bộ xử lý. Cận dưới thời gian chạy là bao nhiêu?

**Gợi ý đáp án:**

\[
T_P\geq\max(W/P,S)
=\max(14/4,9)=9
\]

Span chi phối, nên thêm bộ xử lý không thể làm thời gian thấp hơn 9.

**Bài 3.** Hai tác vụ A và B cùng đọc biến x; không tác vụ nào ghi x. Có nhất thiết phải thêm cạnh phụ thuộc giữa chúng không? Giải thích.

**Gợi ý đáp án:** Không. Nếu x bất biến trong thời gian cả hai tác vụ đọc, các thao tác đọc có thể chạy đồng thời. Cạnh phụ thuộc chỉ cần khi có quan hệ trước-sau bắt buộc, chẳng hạn một tác vụ ghi x và tác vụ kia phải đọc giá trị mới.

**Bài 4.** Một chương trình có \(W=1\,200\) và \(S=60\). Mức song song tiềm năng là bao nhiêu? Với 40 bộ xử lý, cận dưới theo work và span là bao nhiêu?

**Gợi ý đáp án:**

\[
\mathcal P=W/S=20
\]

Với \(P=40\):

\[
T_P\geq\max(1200/40,60)=\max(30,60)=60
\]

Span chi phối; 40 bộ xử lý vượt mức song song trung bình của DAG.

## Kết luận

Đồ thị tác vụ biểu diễn công việc bằng các đỉnh và quan hệ trước-sau bằng cạnh có hướng. Work \(W\) là tổng chi phí mọi tác vụ, còn span \(S\) là độ dài đường găng. Trên \(P\) bộ xử lý, mọi lịch đều cần ít nhất \(\max(W/P,S)\) thời gian; một lịch tham lam phù hợp có cận trên cùng bậc \(O(W/P+S)\) trong mô hình work-span lý tưởng. Các phụ thuộc RAW, WAR, WAW và phụ thuộc điều khiển quyết định tác vụ nào thực sự có thể chạy đồng thời. Phân tích triển khai còn phải tính kích thước tác vụ, mất cân bằng tải, đồng bộ, giao tiếp và I/O, đồng thời bảo đảm DAG giữ đủ phụ thuộc để kết quả song song đúng.
