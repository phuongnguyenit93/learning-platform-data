# Điều kiện khả thi và hàm mục tiêu

Trong bài toán ràng buộc, ta mô tả những lựa chọn được phép, các quy tắc mà lời giải phải tuân theo và tiêu chí dùng để đánh giá lời giải. Hai câu hỏi cần tách biệt là **có tồn tại lời giải thỏa mọi điều kiện hay không** và **trong các lời giải hợp lệ, lời giải nào tốt nhất theo tiêu chí đã chọn**. Câu hỏi thứ nhất thuộc về tính khả thi (feasibility); câu hỏi thứ hai thuộc về tối ưu hóa (optimization).

Một bộ giải (solver) nhận mô hình gồm biến quyết định, miền giá trị, ràng buộc và có thể có hàm mục tiêu. Nó tìm một phép gán giá trị thỏa mô hình, hoặc tìm phép gán tối ưu nếu bài toán có mục tiêu. Cách mô tả này mang tính khai báo: người xây dựng mô hình nêu điều gì được phép và điều gì được mong muốn; solver chọn giá trị biến và chiến lược tìm kiếm phù hợp.

## 1. Bốn thành phần của một mô hình ràng buộc

Một mô hình cơ bản thường có bốn thành phần:

1. **Biến quyết định** (decision variables): những giá trị mà solver cần chọn.
2. **Miền giá trị** (domains): tập giá trị mà mỗi biến được phép nhận.
3. **Ràng buộc** (constraints): các điều kiện mà phép gán phải thỏa mãn.
4. **Hàm mục tiêu** (objective function): thước đo dùng để xếp hạng các lời giải hợp lệ, nếu bài toán yêu cầu tối ưu.

Ví dụ, một xưởng sản xuất hai loại sản phẩm A và B. Ta cần quyết định sản xuất bao nhiêu sản phẩm mỗi loại trong một ngày:

- x: số sản phẩm A.
- y: số sản phẩm B.

Số lượng sản xuất phải là số nguyên không âm. Đây là miền giá trị:

\[
x,y \in \mathbb{Z}_{\ge 0}
\]

Nếu xưởng có giới hạn nguyên liệu, giờ máy và giới hạn nhu cầu, ta bổ sung các ràng buộc. Nếu mỗi sản phẩm A đem lại lợi nhuận 40 đơn vị và mỗi sản phẩm B đem lại 30 đơn vị, ta có thể tối đa hóa lợi nhuận:

\[
\max \; 40x + 30y
\]

Biến quyết định mô tả điều ta chưa biết; miền giá trị xác định phạm vi lựa chọn; ràng buộc xác định lựa chọn nào được chấp nhận; hàm mục tiêu đánh giá các lựa chọn được chấp nhận.

## 2. Tập nghiệm khả thi

Gọi D là tích các miền giá trị của mọi biến quyết định. Mỗi phần tử trong D là một phép gán giá trị cho tất cả biến. Các ràng buộc loại bỏ những phép gán không hợp lệ.

Nếu mô hình có các ràng buộc bất đẳng thức \(g_i(x) \le 0\) và đẳng thức \(h_j(x)=0\), tập nghiệm khả thi có thể viết:

\[
F = \{x \in D \mid g_i(x)\le 0,\; h_j(x)=0
      \text{ với mọi } i,j\}
\]

F được gọi là **miền khả thi** (feasible set) hoặc tập nghiệm khả thi.

- Nếu \(F\) có ít nhất một phần tử, bài toán khả thi.
- Nếu \(F\) rỗng, bài toán vô nghiệm (infeasible).
- Nếu miền giá trị không có giới hạn và mục tiêu có thể cải thiện mãi, bài toán có thể không bị chặn (unbounded), dù vẫn có nghiệm khả thi.

Một mô hình chỉ có ràng buộc và không có hàm mục tiêu là bài toán thỏa mãn ràng buộc (constraint satisfaction problem, CSP). Solver chỉ cần tìm một phép gán hợp lệ. Khi thêm hàm mục tiêu, bài toán trở thành bài toán tối ưu có ràng buộc.

### 2.1. Ràng buộc có thể thu hẹp miền lựa chọn

Giả sử:

\[
0 \le x \le 10,\qquad 0 \le y \le 8
\]

Đây là miền giá trị ban đầu. Thêm ràng buộc:

\[
x+y \le 12
\]

thì các cặp như (10, 8) bị loại, vì tổng bằng 18. Cặp (6, 6) vẫn hợp lệ. Mỗi ràng buộc thu hẹp miền khả thi bằng cách loại những phép gán vi phạm nó.

Trong bài toán liên tục, miền khả thi thường là một vùng hình học. Với bài toán tuyến tính, các ràng buộc tuyến tính tạo thành một đa diện lồi. Với biến nguyên, chỉ những điểm nguyên trong vùng đó mới là nghiệm được phép. Với CSP tổng quát, miền khả thi có thể rời rạc và không có hình dạng hình học đơn giản.

### 2.2. Khả thi không đồng nghĩa với tối ưu

Nếu (6, 6) thỏa tất cả ràng buộc, nó là một nghiệm khả thi. Nhưng nó chưa chắc là nghiệm tốt nhất theo hàm mục tiêu.

Ví dụ, nếu lợi nhuận là:

\[
P(x,y)=40x+30y
\]

thì:

\[
P(6,6)=420
\]

Một phép gán khác như (8, 4) có lợi nhuận:

\[
P(8,4)=440
\]

Nếu (8, 4) cũng thỏa mọi ràng buộc, nó tốt hơn (6, 6) theo mục tiêu tối đa hóa lợi nhuận. Nghiệm khả thi chỉ bảo đảm hợp lệ; nghiệm tối ưu còn phải đạt giá trị mục tiêu tốt nhất trong toàn bộ tập F.

## 3. Ràng buộc cứng và ràng buộc mềm

### 3.1. Ràng buộc cứng

Ràng buộc cứng (hard constraint) phải được thỏa mãn trong mọi lời giải được chấp nhận. Ví dụ:

- Tổng số giờ làm của một nhân viên không vượt quá giới hạn pháp lý.
- Một phòng không được phân cho hai cuộc họp trùng thời gian.
- Số sản phẩm không thể âm.
- Một đơn hàng chỉ được giao sau khi đã được xác nhận thanh toán.

Nếu một phép gán vi phạm ràng buộc cứng, nó không thuộc tập nghiệm khả thi, dù có thể đạt điểm mục tiêu rất cao.

### 3.2. Ràng buộc mềm

Ràng buộc mềm (soft constraint) biểu đạt điều mong muốn nhưng có thể chấp nhận vi phạm với một mức phạt. Ví dụ:

- Ưu tiên xếp ca theo nguyện vọng nhân viên.
- Muốn giảm số lần đổi phòng giữa các cuộc họp.
- Muốn sản xuất gần mức nhu cầu dự báo.
- Muốn phân bổ khối lượng công việc cân bằng giữa các nhóm.

Ràng buộc mềm thường được chuyển thành chi phí hoặc điểm phạt trong hàm mục tiêu. Điều này giúp solver so sánh các lời giải hợp lệ theo mức độ đáp ứng mong muốn.

Không nên biến một yêu cầu bắt buộc thành ràng buộc mềm chỉ để solver dễ tìm lời giải. Nếu quy tắc là bắt buộc, vi phạm phải khiến lời giải bị loại. Ngược lại, nếu một mong muốn có thể đánh đổi, ép nó thành ràng buộc cứng có thể làm mô hình vô nghiệm khi dữ liệu thay đổi.

### 3.3. Ví dụ về ưu tiên lịch làm việc

Giả sử mỗi ca cần một nhân viên. Quy tắc bắt buộc là mỗi ca phải có đúng một người và một nhân viên không thể nhận hai ca trùng thời gian. Mong muốn là nhân viên được xếp vào ca họ đăng ký.

- Quy tắc phủ đủ ca và không trùng lịch là ràng buộc cứng.
- Việc ưu tiên nguyện vọng là ràng buộc mềm.

Nếu mọi nguyện vọng đều được coi là bắt buộc, một tuần thiếu nhân lực có thể khiến mô hình không có nghiệm. Nếu nguyện vọng được tính điểm, solver có thể tạo lịch hợp lệ và tối đa hóa số nguyện vọng được đáp ứng.

## 4. Hàm mục tiêu là gì?

Hàm mục tiêu (objective function) gán một giá trị số cho mỗi phép gán biến. Solver dùng giá trị đó để xác định lời giải nào tốt hơn.

Hai dạng cơ bản:

\[
\min_{x \in F} f(x)
\]

và

\[
\max_{x \in F} f(x)
\]

Trong đó F là tập nghiệm khả thi. Hàm mục tiêu chỉ được đánh giá trên các phép gán thuộc F. Một phép gán vi phạm ràng buộc cứng không trở thành hợp lệ chỉ vì có giá trị mục tiêu hấp dẫn.

Ví dụ:

- Tối thiểu hóa chi phí vận chuyển.
- Tối đa hóa lợi nhuận.
- Tối thiểu hóa tổng thời gian hoàn thành.
- Tối đa hóa số yêu cầu được phục vụ.
- Giảm mức chênh lệch tải giữa các máy.

Hàm mục tiêu phải phản ánh đúng điều tổ chức thực sự muốn tối ưu. Nếu chỉ tối ưu một đại lượng thay thế, solver có thể tìm được lời giải rất tốt theo mô hình nhưng không tốt theo ý nghĩa nghiệp vụ.

### 4.1. Mục tiêu cần có đơn vị và ý nghĩa rõ ràng

Giả sử muốn giảm chi phí và thời gian. Ta không thể cộng trực tiếp 100.000 đồng với 30 phút mà không định nghĩa cách quy đổi.

Một hàm mục tiêu có trọng số có thể là:

\[
\min \; 0.8 \cdot \text{costScore}
       + 0.2 \cdot \text{timeScore}
\]

Hai đại lượng cần được chuẩn hóa hoặc quy đổi về thang đo có ý nghĩa trước khi kết hợp. Các trọng số 0.8 và 0.2 thể hiện mức ưu tiên tương đối, không phải hằng số kỹ thuật mặc định.

## 5. Ví dụ đầy đủ: tối đa hóa lợi nhuận sản xuất

Một xưởng sản xuất hai loại sản phẩm A và B. Mỗi sản phẩm tiêu thụ tài nguyên và tạo ra lợi nhuận như sau:

| Đại lượng | Sản phẩm A | Sản phẩm B | Nguồn lực khả dụng |
|---|---:|---:|---:|
| Tài nguyên 1 | 2 | 1 | 100 |
| Tài nguyên 2 | 1 | 2 | 80 |
| Lợi nhuận | 40 | 30 | — |
| Nhu cầu tối đa | 40 | 30 | — |

Gọi x là số sản phẩm A và y là số sản phẩm B.

### 5.1. Biến và miền giá trị

\[
x,y \in \mathbb{Z}_{\ge 0}
\]

Giới hạn nhu cầu cho biết:

\[
x \le 40,\qquad y \le 30
\]

### 5.2. Ràng buộc nguồn lực

Tài nguyên 1:

\[
2x+y \le 100
\]

Tài nguyên 2:

\[
x+2y \le 80
\]

Giả sử xưởng cần sản xuất ít nhất 20 sản phẩm để đáp ứng hợp đồng:

\[
x+y \ge 20
\]

### 5.3. Hàm mục tiêu

Lợi nhuận cần tối đa hóa:

\[
\max P=40x+30y
\]

Toàn bộ mô hình:

\[
\begin{aligned}
\max\quad &40x+30y\\
\text{subject to}\quad
&2x+y\le100\\
&x+2y\le80\\
&x+y\ge20\\
&0\le x\le40\\
&0\le y\le30\\
&x,y\in\mathbb{Z}
\end{aligned}
\]

### 5.4. Một nghiệm tối ưu

Phép gán \(x=40, y=20\) thỏa các ràng buộc:

- Tài nguyên 1: \(2(40)+20=100\), vừa đủ giới hạn.
- Tài nguyên 2: \(40+2(20)=80\), vừa đủ giới hạn.
- Sản lượng: \(40+20=60\), lớn hơn mức tối thiểu 20.
- Nhu cầu: \(40\le40\), \(20\le30\).

Lợi nhuận:

\[
P(40,20)=40(40)+30(20)=2200
\]

Có thể chứng minh đây là nghiệm tối ưu bằng cách lấy tổ hợp có trọng số của hai ràng buộc tài nguyên. Nhân ràng buộc thứ nhất với \(50/3\), ràng buộc thứ hai với \(20/3\), rồi cộng lại:

\[
\frac{50}{3}(2x+y)+\frac{20}{3}(x+2y)
\le \frac{50}{3}(100)+\frac{20}{3}(80)
\]

\[
40x+30y\le2200
\]

Vì nghiệm \((40,20)\) đạt đúng cận trên 2200, không nghiệm khả thi nào có lợi nhuận cao hơn. Do đó đây là nghiệm tối ưu của mô hình.

## 6. Biểu diễn mô hình bằng MiniZinc

MiniZinc là một ngôn ngữ mô hình hóa ràng buộc. Người viết mô tả biến, miền giá trị, ràng buộc và mục tiêu; solver được chọn phía sau xử lý mô hình.

~~~minizinc
var 0..40: x;
var 0..30: y;

constraint 2 * x + y <= 100;
constraint x + 2 * y <= 80;
constraint x + y >= 20;

solve maximize 40 * x + 30 * y;

output [
  "A = ", show(x), "\n",
  "B = ", show(y), "\n",
  "Profit = ", show(40 * x + 30 * y), "\n"
];
~~~

Trong ví dụ này, miền 0..40 và 0..30 tạo biến nguyên không âm theo mặc định của MiniZinc. Ba dòng constraint mô tả điều kiện tài nguyên và sản lượng tối thiểu. Dòng solve xác định tiêu chí tối đa hóa lợi nhuận.

Mô hình không chỉ định solver phải thử x trước hay y trước, cũng không viết vòng lặp liệt kê từng phương án. Bộ giải có thể dùng propagation, tìm kiếm, phân nhánh hoặc các kỹ thuật phù hợp với loại bài toán.

Đối với mô hình cần chứng minh lời giải tối ưu, hãy đọc trạng thái kết thúc của solver. Nếu solver chỉ tìm thấy một lời giải tốt nhưng bị dừng do giới hạn thời gian, lời giải đó có thể khả thi nhưng chưa chắc tối ưu.

## 7. Kiểm tra tính khả thi trước khi tối ưu

Một quy trình mô hình hóa hữu ích là kiểm tra xem các ràng buộc có thể đồng thời được thỏa mãn hay không trước khi thêm mục tiêu phức tạp.

Ví dụ, chỉ xét:

\[
x\ge 8,\qquad x\le5
\]

Hai điều kiện mâu thuẫn nên không có giá trị x nào thỏa cả hai. Tập nghiệm khả thi rỗng.

Nếu mô hình đầy đủ có nhiều biến và nhiều ràng buộc, mâu thuẫn có thể không dễ nhận ra bằng mắt. Có thể kiểm tra theo các cách:

- Chạy bài toán chỉ với ràng buộc, chưa có mục tiêu.
- Thêm từng nhóm ràng buộc theo từng giai đoạn để tìm nhóm làm mô hình chuyển từ khả thi sang vô nghiệm.
- Kiểm tra đơn vị, dấu bất đẳng thức, giới hạn và dữ liệu đầu vào.
- Dùng tính năng giải thích vô nghiệm của solver nếu có.

Khi mô hình không khả thi, thay đổi hàm mục tiêu thường không giải quyết được nguyên nhân. Cần tìm ràng buộc xung đột hoặc miền giá trị bị khai báo quá hẹp.

### 7.1. Kiểm tra các nhóm ràng buộc

Trong bài toán phân ca:

- Mỗi ca phải có đủ nhân viên.
- Mỗi nhân viên chỉ làm tối đa một ca tại cùng thời điểm.
- Một số nhân viên không thể làm vào ngày đã đăng ký nghỉ.
- Mỗi ca cần kỹ năng chuyên môn nhất định.

Nếu lịch không có nghiệm, có thể lần lượt kiểm tra nhóm nhu cầu nhân lực, nhóm giới hạn thời gian, nhóm nghỉ phép và nhóm kỹ năng. Cách phân nhóm giúp xác định liệu vấn đề đến từ thiếu người, thiếu kỹ năng hay một quy tắc nhập sai.

### 7.2. Unsatisfiable core và IIS

Một số công cụ có thể trả về một tập con ràng buộc đã đủ để chứng minh mô hình vô nghiệm:

- **Unsatisfiable core** thường xuất hiện trong solver SAT/SMT và chỉ ra một nhóm điều kiện không thể đồng thời đúng.
- **Irreducible Infeasible Subsystem (IIS)** trong tối ưu tuyến tính hoặc hỗn hợp chỉ ra một hệ con vô nghiệm mà khi bỏ bất kỳ ràng buộc nào trong hệ con đó thì nó không còn là IIS.

Khả năng cung cấp và cách diễn giải các thông tin này phụ thuộc solver. Chúng giúp khoanh vùng xung đột, nhưng người xây dựng mô hình vẫn phải quyết định quy tắc nghiệp vụ nào cần sửa.

## 8. Slack variable và mức độ vi phạm

Slack variable (biến dư hoặc biến nới lỏng) giúp đo mức chênh lệch so với một giới hạn hoặc mục tiêu.

Với giới hạn tài nguyên:

\[
2x+y\le100
\]

ta có thể định nghĩa lượng tài nguyên chưa dùng là:

\[
s=100-(2x+y),\qquad s\ge0
\]

Ở đây s là phần dư, không phải phần vi phạm. Nếu s lớn, xưởng còn nhiều tài nguyên chưa dùng; nếu s bằng 0, giới hạn được sử dụng hết.

Nếu muốn biểu diễn mức vượt quá một giới hạn mềm, có thể dùng biến vi phạm v:

\[
2x+y\le100+v,\qquad v\ge0
\]

v đo lượng vượt giới hạn. Khi giới hạn này là ràng buộc mềm, ta có thể phạt v trong mục tiêu:

\[
\min \; \text{productionCost}+\lambda v
\]

Trong đó \(\lambda\) là mức phạt cho mỗi đơn vị vi phạm. Nếu giới hạn là ràng buộc cứng, không đưa v vào để cho phép vượt; phải giữ nguyên điều kiện \(2x+y\le100\).

Đối với mục tiêu sản lượng tối thiểu, có thể biểu diễn thiếu hụt bằng biến không âm u:

\[
x+y+u\ge20,\qquad u\ge0
\]

và phạt u trong hàm mục tiêu. Khi u bằng 0, yêu cầu được đáp ứng; khi u lớn hơn 0, mô hình cho biết mức thiếu hụt mà nó chấp nhận theo mức phạt đã chọn.

Slack variable là một công cụ mô hình hóa, không tự động biến ràng buộc cứng thành ràng buộc mềm. Ý nghĩa của biến và việc có phạt nó hay không phải được định nghĩa rõ.

## 9. Chọn trọng số cho ràng buộc mềm

Giả sử lập lịch có hai mong muốn:

- Giảm số ca nhân viên phải làm ngoài nguyện vọng.
- Giảm số lần thay đổi phòng làm việc.

Có thể định nghĩa:

\[
\min \; 10\cdot v_1 + 3\cdot v_2
\]

Trong đó:

- \(v_1\) là số nguyện vọng không được đáp ứng.
- \(v_2\) là số lần đổi phòng.

Trọng số 10 và 3 thể hiện một đơn vị vi phạm nguyện vọng được coi là đắt hơn một lần đổi phòng. Tuy nhiên, cần cân nhắc phạm vi giá trị của mỗi đại lượng. Nếu \(v_1\) thường chỉ từ 0 đến 2 nhưng \(v_2\) có thể lên đến hàng trăm, tổng điểm vẫn có thể bị chi phối bởi \(v_2\).

Các trọng số cần được chọn dựa trên:

- Mức độ ưu tiên thực tế của từng tiêu chí.
- Đơn vị và khoảng giá trị của các biến vi phạm.
- Phân tích độ nhạy: nghiệm thay đổi thế nào khi trọng số thay đổi.
- Thảo luận với người sở hữu quy tắc nghiệp vụ.

Không nên chọn trọng số chỉ để làm solver trả về một kết quả mong muốn mà không giải thích được ý nghĩa.

## 10. Tối ưu nhiều mục tiêu

Trong thực tế, một bài toán có thể đồng thời muốn:

- Giảm chi phí.
- Rút ngắn thời gian.
- Tăng chất lượng.
- Cân bằng tải.
- Tăng mức độ hài lòng.

Các mục tiêu này có thể xung đột. Chẳng hạn, giao hàng nhanh hơn thường làm chi phí vận chuyển tăng. Không có một nghiệm duy nhất tốt nhất theo mọi tiêu chí.

### 10.1. Weighted sum

Một cách kết hợp là cộng các mục tiêu đã chuẩn hóa với trọng số:

\[
\min \; w_1 f_1(x)+w_2 f_2(x)+\cdots+w_n f_n(x)
\]

Phương pháp này tạo ra một điểm tổng hợp. Nó dễ triển khai nhưng kết quả phụ thuộc vào cách chuẩn hóa và trọng số. Nếu mục tiêu có thang đo khác nhau, một đại lượng có thể lấn át các đại lượng còn lại.

### 10.2. Tối ưu từ điển (lexicographic)

Khi có thứ tự ưu tiên rõ ràng, có thể tối ưu lần lượt:

1. Tối đa hóa số ca được phủ.
2. Trong các nghiệm đạt mức phủ tối đa, giảm số vi phạm nguyện vọng.
3. Trong các nghiệm còn lại, giảm chi phí.

Mục tiêu thứ hai chỉ được xét sau khi mục tiêu thứ nhất đã đạt mức tốt nhất; mục tiêu thứ ba chỉ được xét sau hai mục tiêu trước. Cách này tránh phải chọn một trọng số rất lớn để mô phỏng ưu tiên tuyệt đối.

Một số solver hỗ trợ tối ưu nhiều tầng hoặc mục tiêu từ điển trực tiếp. Nếu không, có thể giải theo từng giai đoạn: tối ưu mục tiêu đầu, cố định giá trị tối ưu vừa tìm được thành ràng buộc, rồi tối ưu mục tiêu tiếp theo.

### 10.3. Pareto frontier

Một lời giải là Pareto tối ưu nếu không thể cải thiện một mục tiêu mà không làm xấu ít nhất một mục tiêu khác. Tập các lời giải như vậy tạo thành biên Pareto.

Ví dụ:

| Phương án | Chi phí | Thời gian |
|---|---:|---:|
| A | 100 | 8 giờ |
| B | 120 | 6 giờ |
| C | 150 | 5 giờ |
| D | 160 | 7 giờ |

Phương án D bị phương án C lấn át vì C vừa rẻ hơn vừa nhanh hơn. A, B và C có thể đều nằm trên biên Pareto vì mỗi phương án đánh đổi chi phí với thời gian.

Biên Pareto hữu ích khi người ra quyết định cần xem các đánh đổi thay vì để một trọng số duy nhất quyết định thay họ.

## 11. Khác biệt giữa bài toán khả thi, tối ưu, vô nghiệm và không bị chặn

| Trạng thái | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| Feasible | Tìm được ít nhất một phép gán thỏa ràng buộc | Có thể sử dụng nghiệm nếu chỉ cần một lời giải |
| Optimal | Có lời giải và đã chứng minh đạt mục tiêu tốt nhất theo mô hình | Đánh giá giá trị mục tiêu và kiểm tra nghiệp vụ |
| Infeasible | Không có phép gán nào thỏa mọi ràng buộc | Tìm ràng buộc xung đột hoặc miền giá trị sai |
| Unbounded | Có thể cải thiện mục tiêu vô hạn theo hướng tối ưu | Kiểm tra thiếu giới hạn hoặc sai dấu trong mô hình |
| Unknown / chưa kết luận | Solver chưa chứng minh được khả thi, vô nghiệm hoặc tối ưu trong giới hạn đã đặt | Xem giới hạn thời gian, trạng thái tìm kiếm và incumbent nếu có |

Tên trạng thái cụ thể thay đổi giữa các solver. Một số solver phân biệt lời giải khả thi tốt nhất hiện có với lời giải tối ưu đã được chứng minh. Nếu dừng do hết thời gian, phải phân biệt “đã tìm thấy lời giải tốt” với “đã chứng minh không còn lời giải tốt hơn”.

### 11.1. Có nghiệm khả thi nhưng chưa tối ưu

Trong bài toán tối ưu lớn, solver có thể tìm thấy một nghiệm hợp lệ khá sớm. Sau đó nó tiếp tục tìm cách cải thiện nghiệm và chứng minh cận. Nếu bị dừng giữa chừng, ta có thể nhận được:

- Một nghiệm khả thi (incumbent).
- Giá trị mục tiêu của nghiệm đó.
- Một cận tốt nhất đã chứng minh.
- Khoảng cách tối ưu (optimality gap), nếu solver cung cấp.

Thông tin này hữu ích cho quyết định vận hành: một phương án hợp lệ có thể được chấp nhận tạm thời, nhưng không được báo cáo là tối ưu nếu chưa có chứng minh.

## 12. Tại sao mô hình có thể vô nghiệm?

Một số nguyên nhân thường gặp:

**Ràng buộc mâu thuẫn.** Một biến bị yêu cầu đồng thời lớn hơn 8 và nhỏ hơn 5.

**Miền giá trị quá hẹp.** Một biến chỉ được phép nhận 0..3 trong khi ràng buộc yêu cầu ít nhất 5.

**Thiếu nguồn lực.** Tổng nhu cầu nhân sự, thời gian hoặc nguyên liệu vượt khả năng cung cấp.

**Dữ liệu đầu vào sai đơn vị.** Một thời lượng được nhập bằng phút nhưng mô hình hiểu là giờ; một số tiền được lưu theo đồng nhưng mục tiêu hiểu là nghìn đồng.

**Mô hình hóa quan hệ sai.** Một ràng buộc dùng dấu bằng thay vì nhỏ hơn hoặc bằng; một quan hệ loại trừ bị áp dụng cho các đối tượng không liên quan.

**Quy tắc nghiệp vụ bị hiểu sai.** Ví dụ, một nhân viên chỉ được làm tối đa năm ca mỗi tuần nhưng mô hình lại yêu cầu đủ bảy ca cho mỗi người.

Khi solver báo infeasible, không nên nới lỏng ngẫu nhiên nhiều ràng buộc cùng lúc. Hãy kiểm tra dữ liệu, đơn vị, dấu bất đẳng thức và ý nghĩa của từng nhóm điều kiện.

## 13. Vì sao mô hình có thể không bị chặn?

Một bài toán tối đa hóa có thể không bị chặn nếu biến được phép tăng vô hạn và không có ràng buộc giới hạn mục tiêu.

Ví dụ:

\[
\max x \quad \text{subject to } x\ge0
\]

Với mọi giá trị x, ta có thể chọn một giá trị lớn hơn và vẫn thỏa ràng buộc. Không tồn tại giá trị lớn nhất hữu hạn.

Trong mô hình kinh doanh, điều này thường cho thấy thiếu giới hạn nhu cầu, năng lực, ngân sách hoặc một điều kiện cân bằng. Cũng có thể do nhập sai chiều bất đẳng thức.

Không bị chặn khác với vô nghiệm:

- Vô nghiệm: không có phép gán hợp lệ nào.
- Không bị chặn: có phép gán hợp lệ, nhưng mục tiêu có thể cải thiện vô hạn.

## 14. Solver tìm nghiệm như thế nào?

Người viết mô hình không cần chỉ định toàn bộ thứ tự thử từng giá trị. Solver sử dụng các thuật toán phù hợp với loại mô hình.

### 14.1. Constraint propagation

Constraint propagation lan truyền hệ quả của các ràng buộc để thu hẹp miền giá trị. Ví dụ:

\[
x+y=10,\qquad x\in[0,4],\quad y\in[0,10]
\]

Vì x không thể lớn hơn 4, solver suy ra y phải ít nhất là 6. Nếu một miền trở thành rỗng, nhánh hiện tại không thể có nghiệm và có thể bị loại.

Lan truyền mạnh giúp loại lựa chọn sớm trước khi thử các tổ hợp cụ thể.

### 14.2. Backtracking và branching

Với biến rời rạc, solver có thể chọn một biến, chia miền của nó thành các trường hợp, rồi tiếp tục suy luận. Nếu một nhánh dẫn đến mâu thuẫn, solver quay lui (backtracking) và thử nhánh khác.

Chiến lược chọn biến và giá trị có ảnh hưởng lớn đến tốc độ tìm kiếm. Solver thường dùng heuristic để ưu tiên biến khó hoặc biến có ảnh hưởng lớn đến nhiều ràng buộc.

### 14.3. Branch and bound

Trong tối ưu nguyên hoặc hỗn hợp, branch and bound kết hợp phân nhánh với cận mục tiêu:

- Một nghiệm khả thi tốt nhất hiện tại tạo ra incumbent.
- Cận cho biết một nhánh còn có thể tốt đến mức nào.
- Nếu cận của nhánh không thể vượt incumbent, solver loại nhánh đó.
- Khi mọi nhánh còn lại bị loại hoặc chứng minh không thể tốt hơn, solver có thể xác nhận tối ưu.

### 14.4. Linear programming và mixed-integer programming

Với bài toán tuyến tính liên tục, solver có thể dùng simplex hoặc interior-point methods. Khi có biến nguyên hoặc nhị phân, bài toán trở thành integer hoặc mixed-integer programming; solver thường kết hợp relaxation, branching và cutting planes.

Không phải mọi mô hình ràng buộc đều là bài toán tuyến tính. CSP, SAT, SMT, constraint programming và tối ưu phi tuyến có các kỹ thuật riêng. Chọn mô hình và solver cần dựa vào cấu trúc biến, miền giá trị và biểu thức ràng buộc.

## 15. Cách đọc kết quả solver

Không nên chỉ đọc danh sách giá trị biến. Một kết quả cần được hiểu cùng trạng thái và thông tin mục tiêu:

- **Status:** solver đã tìm thấy nghiệm, chứng minh tối ưu, chứng minh vô nghiệm hay chưa kết luận?
- **Variable assignment:** từng biến nhận giá trị nào?
- **Objective value:** giá trị hàm mục tiêu tại nghiệm là bao nhiêu?
- **Best bound:** cận tốt nhất đã biết là bao nhiêu, nếu có?
- **Gap:** khoảng cách giữa nghiệm hiện tại và cận tối ưu là bao nhiêu?
- **Runtime:** solver đã chạy bao lâu và có dừng vì giới hạn nào?

Với mô hình nhiều mục tiêu, cần biết mục tiêu nào được tối ưu trước, trọng số nào đã dùng và các giá trị riêng của từng mục tiêu. Một điểm tổng hợp duy nhất có thể che giấu việc một tiêu chí bị hy sinh quá nhiều.

Sau khi nhận kết quả, nên kiểm tra lại các ràng buộc quan trọng bằng một bộ xác thực độc lập. Điều này giúp phát hiện lỗi trong phần chuyển đổi dữ liệu, ánh xạ biến hoặc diễn giải kết quả.

## 16. Kiểm thử mô hình ràng buộc

Mô hình cần được kiểm thử giống như mã chương trình. Một số nhóm kiểm thử hữu ích:

### 16.1. Kiểm thử nghiệm khả thi đã biết

Tạo một bộ dữ liệu nhỏ mà con người có thể xác định một nghiệm hợp lệ. Kiểm tra solver tìm được nghiệm thỏa mọi ràng buộc.

### 16.2. Kiểm thử trường hợp vô nghiệm có chủ đích

Tạo dữ liệu với hai điều kiện mâu thuẫn rõ ràng. Xác minh solver báo infeasible. Điều này kiểm tra rằng các ràng buộc thực sự được đưa vào mô hình.

### 16.3. Kiểm thử biên

Thử giá trị đúng bằng giới hạn, thấp hơn một đơn vị, cao hơn một đơn vị, miền rỗng và tập dữ liệu không có phần tử. Những trường hợp này dễ làm lộ lỗi dùng nhầm dấu <, <=, > hoặc >=.

### 16.4. Kiểm thử bất biến

Sau khi solver trả nghiệm, xác minh:

- Biến nguyên có giá trị nguyên.
- Biến nằm trong miền cho phép.
- Mỗi ràng buộc cứng đều đúng.
- Tổng tài nguyên sử dụng không vượt năng lực.
- Các biến phụ và biến vi phạm có quan hệ đúng với đại lượng chúng đại diện.
- Giá trị mục tiêu được tính lại khớp với kết quả solver trong sai số cho phép.

### 16.5. Kiểm thử tính ổn định

Nếu có nhiều nghiệm tối ưu, solver có thể trả về nghiệm khác nhau giữa các lần chạy hoặc phiên bản. Nếu nghiệp vụ yêu cầu kết quả ổn định, hãy bổ sung tiêu chí phá hòa (tie-break) hoặc quy tắc chọn nghiệm thứ hai, thay vì dựa vào thứ tự duyệt nội bộ của solver.

## 17. Độ chính xác số và đơn vị

Các solver tuyến tính thường xử lý số thực với sai số dấu phẩy động và dung sai số. Vì vậy, một điều kiện lý thuyết bằng nhau có thể được đánh giá trong một tolerance nhất định.

Một số thực hành tốt:

- Dùng số nguyên khi đại lượng có bản chất rời rạc như số người, số sản phẩm hoặc phút nguyên.
- Chuẩn hóa đơn vị trước khi tạo mô hình.
- Tránh hệ số quá lớn hoặc quá nhỏ nếu có thể biểu diễn lại bằng thang đo hợp lý.
- Không so sánh số thực với kỳ vọng chính xác tuyệt đối nếu solver dùng tolerance.
- Kiểm tra nghiệm sau khi chuyển đổi từ kiểu số nội bộ sang kiểu nghiệp vụ.

Với tiền tệ, có thể dùng đơn vị nhỏ nhất phù hợp (ví dụ đồng hoặc xu) dưới dạng số nguyên nếu độ chính xác và phạm vi cho phép. Với thời gian, có thể dùng phút hoặc giây nguyên thay vì số giờ thập phân.

## 18. Mô hình hóa mục tiêu có thể tạo hành vi ngoài dự kiến

Solver tối ưu đúng biểu thức được cung cấp, không tự hiểu mục đích sâu xa của tổ chức. Nếu hàm mục tiêu thiếu một yếu tố, solver có thể khai thác khoảng trống đó.

Ví dụ:

- Tối đa hóa số cuộc họp được xếp nhưng không phạt lịch quá dày, dẫn đến lịch không có thời gian nghỉ.
- Tối thiểu hóa chi phí nhưng không có giới hạn chất lượng, dẫn đến phương án chất lượng thấp.
- Tối đa hóa sản lượng nhưng không tính chi phí lưu kho, dẫn đến sản xuất vượt nhu cầu.
- Cân bằng tải bằng cách giảm chênh lệch nhưng không giới hạn tổng tải, khiến mọi nhóm đều bị giao quá nhiều việc.

Để giảm rủi ro:

1. Liệt kê các kết quả không mong muốn có thể phát sinh.
2. Biến yêu cầu bắt buộc thành ràng buộc cứng.
3. Biến mong muốn có thể đánh đổi thành mục tiêu hoặc ràng buộc mềm.
4. Kiểm tra nghiệm bằng các chỉ số nghiệp vụ ngoài hàm mục tiêu.
5. Thử các kịch bản dữ liệu và trọng số khác nhau.
6. Cho người sở hữu quy tắc xác nhận các đánh đổi.

## 19. Quy trình xây dựng bài toán từ yêu cầu nghiệp vụ

Một quy trình thực tế có thể đi theo các bước:

1. **Xác định quyết định cần đưa ra.** Viết rõ những giá trị mà hệ thống phải chọn.
2. **Xác định miền giá trị.** Mỗi biến là số nguyên, số thực, Boolean, tập hữu hạn hay một cấu trúc khác?
3. **Liệt kê quy tắc bắt buộc.** Chuyển từng quy tắc thành ràng buộc cứng có thể kiểm tra.
4. **Liệt kê ưu tiên có thể đánh đổi.** Quy định điểm phạt, trọng số hoặc thứ tự ưu tiên.
5. **Định nghĩa mục tiêu.** Chọn min/max, đơn vị và cách tính.
6. **Kiểm tra tính khả thi.** Chạy mô hình chỉ với ràng buộc và kiểm tra các trường hợp mẫu.
7. **Chọn solver phù hợp.** Cân nhắc loại biến, cấu trúc ràng buộc, quy mô và thời gian đáp ứng.
8. **Đánh giá kết quả.** Xem status, giá trị biến, mục tiêu, cận và khoảng cách tối ưu.
9. **Xác thực độc lập.** Kiểm tra lại ràng buộc và chỉ số nghiệp vụ.
10. **Theo dõi khi dữ liệu thay đổi.** Ràng buộc từng khả thi có thể trở nên xung đột khi nhu cầu hoặc nguồn lực thay đổi.

## 20. Kết luận

Điều kiện khả thi xác định tập các phép gán được chấp nhận; hàm mục tiêu xếp hạng những phép gán đó theo tiêu chí cần tối ưu. Ràng buộc cứng bảo vệ quy tắc bắt buộc, còn ràng buộc mềm thể hiện ưu tiên có thể đánh đổi. Slack variable, trọng số, tối ưu từ điển và biên Pareto là những công cụ giúp biểu diễn mức độ vi phạm và các đánh đổi rõ ràng hơn.

Solver tìm nghiệm bằng các kỹ thuật như lan truyền ràng buộc, tìm kiếm, phân nhánh, cận và tối ưu toán học. Người xây dựng mô hình cần phân biệt nghiệm khả thi với nghiệm tối ưu đã được chứng minh, chẩn đoán vô nghiệm hoặc không bị chặn, kiểm thử các trường hợp biên và xác thực kết quả theo ý nghĩa nghiệp vụ. Một mô hình tốt làm rõ điều gì bắt buộc, điều gì được đánh đổi và thế nào là một kết quả tốt.
