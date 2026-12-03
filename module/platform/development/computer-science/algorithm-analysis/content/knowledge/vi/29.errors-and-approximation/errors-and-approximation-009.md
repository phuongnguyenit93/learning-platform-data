# Bảo đảm xấp xỉ khác với hiệu quả quan sát của một phương pháp kinh nghiệm (heuristic)

Một thuật toán có thể thường xuyên tìm được nghiệm rất tốt trên dữ liệu thực tế mà không có bảo đảm toán học rằng nghiệm của nó luôn gần tối ưu. Ngược lại, một thuật toán xấp xỉ có thể có bảo đảm worst-case rõ ràng cho mọi instance hợp lệ, dù trong một số thí nghiệm nó không nhanh hoặc không cho nghiệm tốt bằng một heuristic được tinh chỉnh.

Hai loại bằng chứng này trả lời hai câu hỏi khác nhau. **Bảo đảm xấp xỉ** là một mệnh đề toán học về chất lượng nghiệm của thuật toán trên toàn bộ miền đầu vào được xác định. **Hiệu quả quan sát của heuristic** là kết quả thực nghiệm trên một tập workload, môi trường và quy trình đo cụ thể. Không thể thay thế một loại bằng chứng bằng loại còn lại.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc đánh giá thuật toán cần kết hợp tính đúng đắn, thời gian, bộ nhớ, sai số và hành vi trên dữ liệu thực. Bài học này tập trung vào cách định nghĩa tỷ lệ xấp xỉ cho bài toán tối thiểu hóa và tối đa hóa, phân biệt bảo đảm worst-case với chất lượng quan sát, và báo cáo trung thực khi chưa biết nghiệm tối ưu.

Sau bài học, người học có thể:

- Phân biệt thuật toán xấp xỉ có bảo đảm với heuristic được đánh giá bằng thực nghiệm.
- Định nghĩa approximation ratio cho bài toán tối thiểu hóa và tối đa hóa.
- Phân biệt bảo đảm nhân, bảo đảm cộng, bảo đảm kỳ vọng và bảo đảm xác suất cao.
- Giải thích vì sao một heuristic có kết quả trung bình tốt không tự động có bảo đảm worst-case.
- Chứng minh một thuật toán 2-approximation cho Vertex Cover bằng matching cực đại.
- Nhận diện một heuristic tô màu tham lam có thể dùng số màu lớn hơn tối ưu tùy thứ tự đỉnh.
- Đánh giá heuristic khi nghiệm tối ưu chưa biết bằng cận dưới, cận trên và nghiệm tốt nhất đã biết.
- Thiết kế benchmark và báo cáo giới hạn suy luận từ workload quan sát.

## 1. Nghiệm tối ưu, nghiệm khả thi và chất lượng nghiệm

Một bài toán tối ưu hóa có thể được mô tả bằng:

- Tập instance đầu vào \(I\).
- Tập nghiệm khả thi \(F(I)\) cho mỗi instance \(I\).
- Hàm mục tiêu \(c(I,S)\) hoặc \(v(I,S)\), đánh giá nghiệm \(S\).
- Nghiệm tối ưu \(S^*\), có giá trị mục tiêu tối ưu.

Với bài toán **tối thiểu hóa**:

\[
OPT(I)=\min_{S\in F(I)}c(I,S).
\]

Với bài toán **tối đa hóa**:

\[
OPT(I)=\max_{S\in F(I)}v(I,S).
\]

Thuật toán xấp xỉ hoặc heuristic phải tạo ra một nghiệm \(S_A\). Trước khi đánh giá chất lượng, cần kiểm tra nghiệm có thực sự thuộc \(F(I)\) hay không. Một kết quả không thỏa ràng buộc không thể được xem là nghiệm có tỷ lệ xấp xỉ tốt chỉ vì giá trị mục tiêu của nó nhỏ hoặc lớn.

Ví dụ:

- Trong Vertex Cover, nghiệm là một tập đỉnh chạm mọi cạnh.
- Trong bài toán ba lô, nghiệm phải tuân thủ sức chứa.
- Trong tô màu đồ thị, hai đỉnh kề nhau phải có màu khác nhau.
- Trong TSP, nghiệm phải là một chu trình hợp lệ đi qua các thành phố theo yêu cầu.

Chất lượng nghiệm được so sánh với \(OPT(I)\), không phải với một giá trị trung bình tùy ý. Khó khăn thực tế là \(OPT(I)\) thường không biết đối với instance lớn; khi đó phải dùng nghiệm tối ưu đã chứng minh được hoặc các cận có cơ sở.

## 2. Approximation ratio cho bài toán tối thiểu hóa

Với bài toán tối thiểu hóa, giá trị nghiệm khả thi không thể nhỏ hơn tối ưu:

\[
c(I,S_A)\ge OPT(I).
\]

Thuật toán là một \(\rho\)-approximation nếu với mọi instance hợp lệ:

\[
\boxed{c(I,S_A)\le \rho\cdot OPT(I)}
\]

với \(\rho\ge1\) là hằng số hoặc một hàm đã nêu theo kích thước đầu vào.

Tỷ lệ xấp xỉ trên một instance có \(OPT(I)>0\) được định nghĩa:

\[
R_A(I)=\frac{c(I,S_A)}{OPT(I)}.
\]

Vì đây là bài toán tối thiểu hóa, tỷ lệ càng gần 1 càng tốt. Nếu \(\rho=1\), thuật toán luôn trả nghiệm tối ưu. Nếu \(\rho=2\), chi phí nghiệm trả về không vượt quá hai lần tối ưu trên bất kỳ instance nào thuộc phạm vi định lý.

Ví dụ, nếu chi phí tối ưu là 100 và thuật toán trả nghiệm có chi phí 130, tỷ lệ instance đó là 1,3. Nếu định lý chứng minh thuật toán là 2-approximation, ta biết tỷ lệ không vượt 2 cho mọi instance, kể cả những instance chưa được thử nghiệm.

Cần phân biệt **tỷ lệ quan sát** 1,3 trên một instance với **bảo đảm** \(\rho=2\). Tỷ lệ quan sát mô tả một kết quả cụ thể; bảo đảm là cận đã được chứng minh cho toàn bộ miền đầu vào.

Nếu \(OPT(I)=0\), tỷ số \(c/OPT\) không xác định. Khi đó cần phát biểu bảo đảm trực tiếp bằng bất đẳng thức giá trị hoặc xử lý riêng các instance có tối ưu bằng 0. Không được âm thầm chia cho 0 hay bỏ các trường hợp biên khỏi định nghĩa.

## 3. Approximation ratio cho bài toán tối đa hóa

Với bài toán tối đa hóa, giá trị nghiệm khả thi không thể lớn hơn tối ưu:

\[
v(I,S_A)\le OPT(I).
\]

Một cách định nghĩa phổ biến là thuật toán có tỷ lệ \(\rho\ge1\) nếu:

\[
\boxed{v(I,S_A)\ge\frac{OPT(I)}{\rho}.}
\]

Tỷ lệ instance khi giá trị nghiệm dương là:

\[
R_A(I)=\frac{OPT(I)}{v(I,S_A)}.
\]

Tỷ lệ càng gần 1 càng tốt. Một thuật toán 2-approximation cho bài toán tối đa hóa luôn trả nghiệm có giá trị ít nhất một nửa tối ưu.

Các định nghĩa tỷ lệ nhân thông thường giả định hàm mục tiêu không âm và \(OPT(I)>0\) trên những instance được xét. Nếu mục tiêu có thể âm hoặc tối ưu bằng 0, tỷ số có thể mất ý nghĩa; khi đó cần phát biểu bất đẳng thức bảo đảm trực tiếp, dùng bảo đảm cộng hoặc xác định phép dịch mục tiêu hợp lệ trước khi dùng tỷ lệ.

Một số tài liệu dùng hệ số \(\alpha\in(0,1]\) thay cho \(\rho\), với bảo đảm:

\[
v(I,S_A)\ge\alpha\cdot OPT(I).
\]

Hai cách viết tương đương khi \(\alpha=1/\rho\). Vì vậy, khi đọc một kết quả, hãy kiểm tra tác giả đang dùng hệ số \(\rho\ge1\) hay \(\alpha\le1\); tránh so sánh trực tiếp hai con số mà không đổi quy ước.

Nếu \(OPT(I)=0\) hoặc nghiệm thuật toán có giá trị 0, tỷ lệ có thể không xác định. Cần xử lý trường hợp này bằng định nghĩa bảo đảm gốc hoặc một quy ước riêng đã công bố.

## 4. Bảo đảm nhân và bảo đảm cộng

Bảo đảm nhân giới hạn tỷ lệ giữa nghiệm và tối ưu. Với bài toán tối thiểu hóa:

\[
c(I,S_A)\le\rho OPT(I).
\]

Bảo đảm cộng giới hạn khoảng cách tuyệt đối. Với bài toán tối thiểu hóa:

\[
c(I,S_A)\le OPT(I)+\Delta.
\]

Với bài toán tối đa hóa, dạng cộng tương ứng là:

\[
v(I,S_A)\ge OPT(I)-\Delta.
\]

Hai kiểu bảo đảm có ý nghĩa khác nhau. Nếu \(OPT=10\) và \(\Delta=5\), bảo đảm cộng cho phép chi phí đến 15, tương đương tỷ lệ 1,5. Nhưng nếu \(OPT=10^6\), cùng sai số cộng 5 gần như không đáng kể. Ngược lại, bảo đảm nhân 1,5 cho phép sai số tuyệt đối tăng theo quy mô tối ưu.

Một số bài toán dùng bảo đảm hỗn hợp:

\[
c(I,S_A)\le \rho OPT(I)+\Delta.
\]

Khi báo cáo, phải nêu rõ đại lượng được chặn, đơn vị của \(\Delta\), phạm vi instance và liệu bảo đảm là worst-case, kỳ vọng hay xác suất cao.

## 5. Bảo đảm toán học nói điều gì?

Một định lý xấp xỉ thường có dạng:

> Với mọi instance hợp lệ \(I\) thuộc lớp đã xác định, thuật toán A chạy trong thời gian đã nêu và trả về một nghiệm khả thi có giá trị mục tiêu thỏa bất đẳng thức xấp xỉ.

Từ “mọi” là điểm cốt lõi. Chứng minh cần bao phủ cả instance xấu nhất trong miền định nghĩa, không chỉ dữ liệu ngẫu nhiên hoặc dữ liệu mà tác giả thường gặp.

Bảo đảm có thể phụ thuộc giả định:

- Đầu vào thuộc một lớp đặc biệt, ví dụ đồ thị metric hoặc đồ thị có trọng số không âm.
- Hàm mục tiêu thỏa tính chất cấu trúc như submodularity.
- Thuật toán được phép ngẫu nhiên hóa.
- Một giả thuyết phức tạp được chấp nhận khi phát biểu cận dưới.
- Giá trị đầu vào hoặc tham số nằm trong miền đã quy định.

Nếu giả định không đúng, định lý có thể không áp dụng. Ví dụ, một bảo đảm cho TSP metric không tự động áp dụng cho TSP tổng quát khi trọng số không thỏa bất đẳng thức tam giác.

Bảo đảm chất lượng nghiệm cũng không đồng nghĩa bảo đảm thời gian. Một thuật toán có thể trả nghiệm tối ưu nhưng mất thời gian mũ; một thuật toán khác có thể chạy nhanh nhưng chỉ có tỷ lệ xấp xỉ yếu. Cần báo cáo riêng chất lượng nghiệm, thời gian và bộ nhớ.

## 6. Ví dụ có chứng minh: Vertex Cover 2-approximation

Trong bài toán Vertex Cover, đầu vào là đồ thị vô hướng \(G=(V,E)\). Ta cần tìm tập đỉnh \(C\subseteq V\) sao cho mỗi cạnh có ít nhất một đầu mút thuộc \(C\), đồng thời tối thiểu hóa \(|C|\).

Một matching là tập cạnh đôi một không chung đầu mút. Matching là **cực đại** (maximal) nếu không thể thêm cạnh nào khác mà vẫn giữ tính chất matching; maximal không có nghĩa là matching lớn nhất (maximum).

Thuật toán:

    function vertex_cover_2_approx(G):
        M = empty set
        mark every vertex as unmatched

        for each edge (u, v) in any fixed order:
            if u and v are both unmatched:
                add (u, v) to M
                mark u and v as matched

        C = all endpoints of edges in M
        return C

Các cạnh được chọn tạo thành một matching cực đại. Thuật toán trả về cả hai đầu mút của mỗi cạnh được chọn.

**Tính khả thi.** Giả sử tồn tại cạnh \((x,y)\) không được phủ bởi \(C\). Khi đó cả \(x\) và \(y\) đều không là đầu mút của cạnh nào trong \(M\). Ta có thể thêm \((x,y)\) vào \(M\), trái với tính cực đại. Do đó \(C\) là một Vertex Cover hợp lệ.

**Cận so với tối ưu.** Các cạnh trong matching đôi một rời nhau. Mọi Vertex Cover phải chọn ít nhất một đầu mút của từng cạnh trong matching. Vì vậy:

\[
OPT(G)\ge |M|.
\]

Thuật toán chọn đúng hai đầu mút cho mỗi cạnh trong \(M\), nên:

\[
|C|=2|M|\le2OPT(G).
\]

Vậy thuật toán là 2-approximation cho Vertex Cover.

Nếu đồ thị được lưu bằng danh sách cạnh, việc đánh dấu đỉnh và quét mỗi cạnh một lần cần \(O(|V|+|E|)\) thời gian; tạo tập \(C\) từ các đầu mút cũng không vượt quá cận này. Như vậy thuật toán có cả bảo đảm chất lượng 2 và thời gian tuyến tính theo kích thước biểu diễn đồ thị.

Định lý này áp dụng cho mọi đồ thị vô hướng hợp lệ. Trong một benchmark, ta có thể thường xuyên quan sát tỷ lệ 1,1 hoặc 1,3; các số đó cho biết thuật toán hoạt động tốt trên workload đã thử. Bảo đảm toán học vẫn là 2, kể cả khi chưa từng quan sát instance có tỷ lệ gần 2.

## 7. Heuristic có thể rất tốt trên dữ liệu thử nhưng không có cận hằng

Xét heuristic tô màu tham lam first-fit: duyệt các đỉnh theo một thứ tự và gán cho mỗi đỉnh màu nhỏ nhất chưa được dùng bởi các đỉnh kề đã tô màu.

Một heuristic có thể dùng rất ít màu trên phần lớn đồ thị trong workload thực tế. Nhưng thứ tự đỉnh có thể làm thay đổi mạnh kết quả.

Xét đồ thị hai phía có hai tập đỉnh:

\[
U=\{u_1,\ldots,u_n\},\qquad
V=\{v_1,\ldots,v_n\}.
\]

Nối \(u_i\) với \(v_j\) khi \(i\ne j\), tức là có tất cả các cạnh giữa hai phía trừ các cặp tương ứng \((u_i,v_i)\). Đồ thị này là đồ thị hai phía và có ít nhất một cạnh khi \(n\ge2\), nên số màu tối ưu là:

\[
\chi(G)=2.
\]

Nếu first-fit duyệt theo thứ tự:

\[
u_1,v_1,u_2,v_2,\ldots,u_n,v_n,
\]

thì nó có thể dùng \(n\) màu:

- \(u_1\) nhận màu 1; \(v_1\) không kề \(u_1\), nên cũng nhận màu 1.
- \(u_2\) kề \(v_1\), nên không dùng màu 1 và nhận màu 2; \(v_2\) kề \(u_1\), nhưng không kề \(u_2\), nên nhận màu 2.
- Ở bước \(i\), đỉnh \(u_i\) kề các đỉnh \(v_1,\ldots,v_{i-1}\) đã mang các màu 1 đến \(i-1\), nên nhận màu \(i\). Đỉnh \(v_i\) tương tự kề \(u_1,\ldots,u_{i-1}\) và nhận màu \(i\).

Kết quả là heuristic dùng \(n\) màu trong khi tối ưu chỉ cần 2:

\[
R_A(G)=\frac{n}{2}.
\]

Tỷ lệ này tăng không giới hạn theo \(n\). Vì vậy, first-fit với thứ tự tùy ý không có bảo đảm xấp xỉ hằng số cho bài toán tô màu tổng quát, dù nó có thể cho kết quả rất tốt trên một tập dữ liệu cụ thể.

Ví dụ này không chứng minh mọi heuristic tô màu đều kém. Nó chỉ cho thấy kết quả thực nghiệm tốt không đủ để suy ra một cận worst-case; đồng thời, thứ tự xử lý là một phần của thuật toán và phải được mô tả trong benchmark.

## 8. Heuristic là gì và khi nào nên dùng?

Heuristic là phương pháp tìm nghiệm thực dụng, thường được thiết kế để nhanh, đơn giản hoặc khai thác cấu trúc dữ liệu thường gặp. Heuristic có thể dùng quy tắc tham lam, tìm kiếm cục bộ, khởi tạo ngẫu nhiên, mô phỏng luyện kim, tabu search hoặc kết hợp nhiều chiến lược.

Một heuristic hữu ích có thể:

- Tạo nghiệm khả thi nhanh khi bài toán khó.
- Cung cấp nghiệm ban đầu cho bộ giải chính xác.
- Tạo cận trên cho bài toán tối thiểu hóa hoặc cận dưới cho bài toán tối đa hóa.
- Khai thác cấu trúc của dữ liệu thực.
- Cân bằng chất lượng nghiệm với thời gian và bộ nhớ.

Heuristic không mặc nhiên là thiếu giá trị toán học. Một heuristic cụ thể có thể được phân tích và chứng minh bảo đảm sau này; khi đó nó trở thành thuật toán có bảo đảm theo định lý đã chứng minh. Ngược lại, một thuật toán có tên gọi “greedy” hoặc “local search” không tự động có hoặc không có bảo đảm. Phải xét đúng thuật toán, lớp instance và chứng minh.

Một heuristic cũng cần được kiểm tra tính khả thi. Nếu đôi lúc trả nghiệm vi phạm ràng buộc, báo cáo phải nêu tỷ lệ thất bại hoặc mô tả bước sửa nghiệm; không được tính chất lượng mục tiêu trên nghiệm không hợp lệ như thể đó là lời giải.

## 9. Hiệu quả quan sát được đo như thế nào?

Giả sử có một tập workload \(W=\{I_1,\ldots,I_m\}\). Nếu biết nghiệm tối ưu từng instance, có thể tính tỷ lệ thực nghiệm:

Với bài toán tối thiểu hóa:

\[
R_i=\frac{c(I_i,S_A)}{OPT(I_i)}.
\]

Với bài toán tối đa hóa:

\[
R_i=\frac{OPT(I_i)}{v(I_i,S_A)}.
\]

Có thể báo cáo trung bình, trung vị, phân vị 90/95, tỷ lệ instance đạt một ngưỡng và giá trị xấu nhất trong tập thử. Tuy nhiên, các thống kê này mô tả đúng tập instance đã chọn; chúng không chứng minh một cận cho mọi instance.

Cần ghi:

- Nguồn workload và cách chọn instance.
- Kích thước, phân phối, seed và thứ tự đầu vào.
- Phiên bản thuật toán, tham số, điều kiện dừng và số lần restart.
- Phần cứng, compiler/runtime, giới hạn thời gian và bộ nhớ.
- Số lần chạy, cách tổng hợp và quy tắc xử lý lỗi/outlier.
- Cách lấy \(OPT\), cận dưới hoặc nghiệm tham chiếu.
- Tỷ lệ instance không tạo được nghiệm khả thi.
- Mã nguồn, script và cấu hình để tái lập.

Nếu heuristic có yếu tố ngẫu nhiên, cần chạy nhiều seed. Một seed may mắn không đại diện cho phân phối kết quả. Báo cáo nên phân biệt biến thiên giữa các seed trên cùng instance với biến thiên giữa các instance khác nhau.

## 10. Khi không biết nghiệm tối ưu

Với instance lớn, tính \(OPT\) có thể khó hoặc tốn thời gian hơn chính heuristic. Khi đó không thể tính chính xác approximation ratio. Có một số cách đánh giá thận trọng.

### 10.1. So sánh với nghiệm tối ưu trên instance nhỏ

Dùng bộ giải chính xác hoặc vét cạn trên các instance nhỏ để biết \(OPT\). Từ đó đo tỷ lệ heuristic và kiểm tra xu hướng theo kích thước. Cần ghi giới hạn kích thước mà bộ giải chính xác có thể xử lý; không ngoại suy tỷ lệ đó thành định lý.

### 10.2. Dùng cận có chứng minh

Với bài toán tối thiểu hóa, nếu có cận dưới \(L\le OPT\) và heuristic tạo nghiệm khả thi có chi phí \(C\), thì:

\[
\frac{C}{OPT}\le\frac{C}{L}.
\]

Do đó \(C/L\) là một cận trên có thể chứng nhận cho tỷ lệ của nghiệm trên instance đó, miễn là \(L\) thật sự là cận dưới hợp lệ.

Với bài toán tối đa hóa, nếu có cận trên \(U\ge OPT\) và heuristic tạo nghiệm khả thi có giá trị \(V>0\), thì:

\[
\frac{OPT}{V}\le\frac{U}{V}.
\]

Cận càng chặt thì đánh giá càng hữu ích. Nếu \(L\) quá nhỏ hoặc \(U\) quá lớn, tỷ lệ chứng nhận có thể lỏng dù nghiệm thực tế tốt.

### 10.3. So sánh với nghiệm tốt nhất đã biết

Có thể so sánh với best-known solution, nhưng phải gọi đúng tên. Nghiệm tốt nhất đã biết không nhất thiết là tối ưu; nó chỉ là mốc tham chiếu hiện tại.

Một báo cáo có thể nói “heuristic nằm trong 2% so với nghiệm tốt nhất đã biết trên workload này”. Không nên đổi câu đó thành “heuristic có bảo đảm 1,02-approximation” nếu chưa chứng minh nghiệm tham chiếu là tối ưu hoặc chưa có cận phù hợp.

### 10.4. Báo cáo khoảng cách và giới hạn

Nếu biết cận dưới và cận trên cho tối ưu, có thể báo khoảng chứa \(OPT\), cùng khoảng tỷ lệ tương ứng. Nếu không có cận chứng nhận, hãy báo chênh lệch so với nghiệm tham chiếu và nói rõ mức tối ưu chưa được xác nhận.

## 11. Bảo đảm xác suất và bảo đảm kỳ vọng

Thuật toán ngẫu nhiên cần thêm một lớp phân biệt. Một bảo đảm có thể áp dụng cho mọi kết quả ngẫu nhiên, cho kỳ vọng hoặc với xác suất cao.

Ví dụ, với bài toán tối thiểu hóa, một thuật toán ngẫu nhiên có thể thỏa:

\[
E[c(I,S_A)]\le\rho OPT(I)
\]

cho mọi instance \(I\). Đây là bảo đảm kỳ vọng. Nó không nói mọi lần chạy đều đạt tỷ lệ \(\rho\); một số lần chạy có thể cho nghiệm kém hơn, miễn kỳ vọng vẫn thỏa.

Một dạng khác là:

\[
P(c(I,S_A)\le\rho OPT(I))\ge1-\delta.
\]

Đây là bảo đảm với xác suất ít nhất \(1-\delta\), trên các lựa chọn ngẫu nhiên của thuật toán cho mỗi instance đã cố định.

Các mệnh đề này khác với việc “95% instance trong benchmark có tỷ lệ dưới \(\rho\)”. Mệnh đề thứ nhất cố định instance rồi xét xác suất do thuật toán ngẫu nhiên; mệnh đề thứ hai lấy mẫu instance từ một workload. Hai nguồn ngẫu nhiên khác nhau và phải được mô tả riêng.

Với heuristic ngẫu nhiên, nên báo cả phân phối chất lượng qua các seed và thời gian chạy. Nếu chọn kết quả tốt nhất trong \(k\) lần restart, phải tính chi phí của cả \(k\) lần chạy và nêu quy tắc chọn nghiệm.

## 12. PTAS và FPTAS: bảo đảm xấp xỉ có tham số sai số

Một **Polynomial-Time Approximation Scheme (PTAS)** cho bài toán tối thiểu hóa nhận tham số \(\varepsilon>0\) và với mỗi \(\varepsilon\) cố định trả nghiệm thỏa:

\[
c(I,S_A)\le(1+\varepsilon)OPT(I)
\]

trong thời gian đa thức theo kích thước đầu vào. Số mũ hoặc hệ số của đa thức có thể phụ thuộc vào \(1/\varepsilon\), vì vậy không được tự động kết luận thời gian đa thức đồng thời theo cả \(n\) và \(1/\varepsilon\).

Một **Fully Polynomial-Time Approximation Scheme (FPTAS)** cũng đạt bảo đảm \(1+\varepsilon\), nhưng thời gian chạy đa thức theo cả kích thước đầu vào và \(1/\varepsilon\).

Với bài toán tối đa hóa, dạng bảo đảm thường viết:

\[
v(I,S_A)\ge(1-\varepsilon)OPT(I).
\]

PTAS và FPTAS có bảo đảm định lượng theo mọi instance trong phạm vi định lý. Điều này khác với heuristic có chất lượng trung bình tốt trên workload. Một heuristic có thể đạt tỷ lệ 1,01 trên benchmark mà không có scheme hay bảo đảm nào; một PTAS có thể dùng thời gian dài khi \(\varepsilon\) rất nhỏ nhưng vẫn có bảo đảm được chứng minh.

## 13. So sánh hai loại bằng chứng

| Khía cạnh | Bảo đảm xấp xỉ | Hiệu quả quan sát của heuristic |
|---|---|---|
| Cơ sở | Chứng minh toán học | Dữ liệu thực nghiệm |
| Phạm vi | Mọi instance trong lớp đã nêu | Workload và cấu hình đã thử |
| So sánh với | Nghiệm tối ưu hoặc cận được chứng minh | OPT, cận, hoặc nghiệm tham chiếu |
| Kết luận | Cận worst-case, kỳ vọng hoặc xác suất rõ ràng | Thống kê của các mẫu quan sát |
| Vai trò của seed | Chỉ khi thuật toán ngẫu nhiên | Cần ghi nếu workload hoặc thuật toán ngẫu nhiên |
| Khả năng suy rộng | Theo giả định và định lý | Chỉ trong phạm vi workload có cơ sở đại diện |
| Hạn chế chính | Có thể lỏng hoặc thời gian chạy lớn | Có thể bỏ sót instance xấu và chịu sai lệch mẫu |

Một thuật toán có thể có cả hai loại bằng chứng. Ví dụ, Vertex Cover 2-approximation có định lý worst-case và vẫn có thể được benchmark để xem tỷ lệ thực tế thường gần 1 đến đâu. Báo cáo nên trình bày hai kết quả thành hai mục riêng.

## 14. Cách thiết kế benchmark cho heuristic

Một benchmark đáng tin cậy cần tránh chọn dữ liệu chỉ có lợi cho heuristic.

1. **Xác định miền ứng dụng.** Nêu loại instance mà hệ thống thực sự cần giải.
2. **Tách workload đại diện và workload đối kháng.** Workload đại diện phản ánh sử dụng thực tế; workload đối kháng kiểm tra điểm yếu có thể dự đoán.
3. **Chọn nhiều kích thước.** Đo cả thời gian và chất lượng nghiệm theo kích thước.
4. **Giữ tập instance công bằng.** Các thuật toán nhận cùng instance và cùng quy tắc tiền xử lý.
5. **Ghi tham số và seed.** Bao gồm số restart, ngưỡng dừng, nhiệt độ hoặc kích thước lân cận nếu có.
6. **Định nghĩa ngân sách.** So sánh theo thời gian, số phép đánh giá, số vòng lặp hoặc ngân sách tài nguyên phù hợp.
7. **Kiểm tra tính khả thi.** Xác minh mọi nghiệm trước khi tính tỷ lệ hoặc điểm chất lượng.
8. **Dùng nghiệm tham chiếu có nguồn gốc rõ.** Ghi OPT đã chứng minh, cận hoặc best-known solution.
9. **Báo phân phối, không chỉ trung bình.** Nêu trung vị, phân vị xấu, tỷ lệ thất bại và độ biến thiên giữa seed.
10. **Công khai giới hạn.** Nêu workload chưa có, quy mô chưa thử và giả định chưa kiểm chứng.

Nếu thuật toán A chạy lâu gấp đôi B nhưng cho nghiệm tốt hơn, không thể kết luận A tốt hơn mà không xác định mục tiêu. Có thể so sánh chất lượng theo thời gian (quality-versus-time), hoặc so sánh thời gian để đạt một ngưỡng chất lượng cố định.

## 15. Ví dụ cách diễn đạt kết quả đúng

Giả sử trên 500 instance tô màu đồ thị, heuristic H có trung vị tỷ lệ số màu là 1,04 so với nghiệm tham chiếu tốt nhất đã biết. Trên 20 instance nhỏ có thể giải tối ưu, tỷ lệ trung bình so với OPT là 1,08. Trên một đồ thị hai phía được sắp thứ tự đối kháng, first-fit dùng \(n\) màu trong khi tối ưu là 2.

Cách báo cáo phù hợp:

- “Trên 500 instance thuộc workload đã mô tả, H đạt trung vị tỷ lệ 1,04 so với nghiệm tham chiếu tốt nhất đã biết.”
- “Trên 20 instance nhỏ có OPT được xác nhận, tỷ lệ trung bình là 1,08.”
- “Heuristic first-fit không có bảo đảm xấp xỉ hằng số cho mọi thứ tự đầu vào; họ đồ thị đối kháng cho tỷ lệ \(n/2\).”

Cách diễn đạt không phù hợp:

- “H là 1,04-approximation” chỉ dựa trên trung vị benchmark.
- “H luôn gần tối ưu” khi chưa có định lý bao phủ mọi instance.
- “Nghiệm tham chiếu là OPT” khi bộ giải chỉ tìm được nghiệm tốt nhất trong giới hạn thời gian.

Tên của thống kê, tập instance và nguồn của nghiệm tham chiếu cần đi cùng con số. Điều này giúp người đọc phân biệt một kết quả đo tốt với một bảo đảm được chứng minh.

## 16. Những lỗi thường gặp

**Đồng nhất trung bình benchmark với bảo đảm worst-case.** Trung bình tốt trên mẫu không giới hạn chất lượng trên instance chưa thử.

**Dùng tỷ lệ ngược cho bài toán tối đa hóa.** Với tối thiểu hóa, tỷ lệ thường là nghiệm/OPT; với tối đa hóa, thường là OPT/nghiệm. Phải nêu quy ước.

**So sánh nghiệm không khả thi.** Một nghiệm vi phạm ràng buộc không phải ứng viên hợp lệ để tính approximation ratio.

**Gọi best-known solution là tối ưu.** Chỉ được gọi là OPT khi có chứng minh hoặc bộ giải đã xác nhận tối ưu theo tiêu chuẩn được nêu.

**Bỏ qua instance có OPT bằng 0.** Tỷ số có thể không xác định; cần xử lý riêng.

**Không tính chi phí restart.** Nếu chạy heuristic nhiều lần rồi chọn nghiệm tốt nhất, phải tính tổng thời gian và ngân sách.

**Chỉ báo trung bình.** Heuristic có thể có một số lần chạy rất tệ; cần báo phân vị, giá trị xấu và tỷ lệ thất bại.

**Nhầm xác suất trên seed với xác suất trên instance.** Cần nêu rõ đang lấy ngẫu nhiên từ thuật toán hay từ workload.

**Cho rằng heuristic không thể có bảo đảm.** Một phương pháp ban đầu mang tính kinh nghiệm vẫn có thể được phân tích và chứng minh cận sau đó.

**Cho rằng thuật toán xấp xỉ luôn tốt hơn heuristic.** Bảo đảm worst-case có thể lỏng; heuristic có thể cho nghiệm tốt hơn trên workload cụ thể. Cần so sánh cả chất lượng, thời gian và phạm vi bảo đảm.

## 17. Quy trình đánh giá một phương pháp kinh nghiệm

Khi đánh giá một heuristic, hãy làm theo quy trình:

1. **Định nghĩa bài toán và hàm mục tiêu.** Ghi rõ tối thiểu hóa hay tối đa hóa, ràng buộc và đơn vị.
2. **Xác minh tính khả thi.** Kiểm tra nghiệm đầu ra trước khi đo chất lượng.
3. **Tìm bảo đảm đã biết.** Nếu có định lý, ghi lớp instance, giả định và loại bảo đảm.
4. **Xác định nguồn OPT.** Dùng nghiệm tối ưu đã chứng minh, cận dưới/cận trên hoặc best-known solution; không đánh đồng chúng.
5. **Chọn workload.** Kết hợp dữ liệu đại diện, trường hợp biên và instance đối kháng.
6. **Cố định ngân sách.** Ghi thời gian, số vòng lặp, số restart, seed và điều kiện dừng.
7. **Chạy nhiều mẫu.** Tách biến thiên giữa instance và biến thiên giữa các seed.
8. **Tính thống kê chất lượng.** Báo tỷ lệ hoặc khoảng cách, trung vị, phân vị và giá trị xấu.
9. **Đo tài nguyên.** Ghi thời gian, bộ nhớ và chi phí tiền xử lý.
10. **Phân tích đánh đổi.** So sánh chất lượng theo thời gian hoặc thời gian đạt ngưỡng.
11. **Nêu giới hạn.** Chỉ kết luận trong phạm vi dữ liệu và giả định đã công bố.

## 18. Tự kiểm tra cách hiểu

**Tình huống 1.** Với bài toán tối thiểu hóa, thuật toán là \(\rho\)-approximation nghĩa là gì? Với mọi instance hợp lệ, nó trả nghiệm khả thi có chi phí không quá \(\rho OPT\).

**Tình huống 2.** Với bài toán tối đa hóa, dạng bảo đảm \(\rho\) thường viết thế nào? Giá trị nghiệm ít nhất \(OPT/\rho\).

**Tình huống 3.** Một heuristic đạt tỷ lệ trung vị 1,05 trên benchmark có phải là 1,05-approximation không? Không. Đó là thống kê trên workload đã thử, trừ khi có chứng minh bảo đảm cho mọi instance.

**Tình huống 4.** Vì sao matching cực đại cho Vertex Cover tạo ra 2-approximation? Matching có \(m\) cạnh rời nhau buộc mọi cover có ít nhất \(m\) đỉnh; thuật toán chọn \(2m\) đầu mút và tạo một cover hợp lệ.

**Tình huống 5.** Một đồ thị hai phía có tối ưu tô màu bằng bao nhiêu? Bằng 2 nếu có ít nhất một cạnh; first-fit vẫn có thể dùng nhiều màu tùy thứ tự đỉnh.

**Tình huống 6.** Nếu chưa biết OPT, có thể gọi nghiệm tốt nhất đã biết là OPT không? Không. Phải ghi đó là best-known solution hoặc dùng cận có chứng minh.

**Tình huống 7.** Với bài toán tối thiểu hóa, nếu \(L\le OPT\) là cận dưới và nghiệm khả thi có chi phí \(C\), tỷ lệ được chặn thế nào? \(C/OPT\le C/L\).

**Tình huống 8.** Bảo đảm kỳ vọng có nghĩa mọi lần chạy đều đạt cận không? Không. Nó giới hạn giá trị kỳ vọng trên các lựa chọn ngẫu nhiên.

**Tình huống 9.** PTAS và FPTAS khác nhau ở đâu? PTAS đa thức theo kích thước đầu vào với mỗi \(\varepsilon\) cố định; FPTAS đa thức đồng thời theo kích thước đầu vào và \(1/\varepsilon\).

**Tình huống 10.** Vì sao phải báo cả chất lượng nghiệm và thời gian? Vì một heuristic có thể cho nghiệm tốt hơn nhưng cần nhiều thời gian hơn; mục tiêu ứng dụng quyết định đánh đổi nào phù hợp.

## Kết luận

Bảo đảm xấp xỉ là cận chất lượng nghiệm được chứng minh cho mọi instance thuộc phạm vi đã nêu, với định nghĩa rõ ràng cho bài toán tối thiểu hóa hoặc tối đa hóa. Hiệu quả quan sát của heuristic là thống kê trên workload, seed và môi trường cụ thể; nó có thể rất tốt nhưng không tự tạo ra bảo đảm worst-case. Khi nghiệm tối ưu chưa biết, cần phân biệt OPT, cận có chứng minh và nghiệm tốt nhất đã biết. Một báo cáo đúng phải xác minh tính khả thi, mô tả workload, công bố cách lấy mẫu và ngân sách, đồng thời trình bày riêng bảo đảm toán học với kết quả thực nghiệm.
