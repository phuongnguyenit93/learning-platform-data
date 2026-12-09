# Constraint satisfaction problem và vai trò của solver

Một bài toán thường được mô tả tự nhiên bằng những điều kiện mà lời giải phải thỏa mãn: xếp lịch sao cho không trùng phòng, phân công nhân sự sao cho đủ kỹ năng, điền Sudoku sao cho mỗi hàng và cột không lặp số, hoặc phân bổ tài nguyên trong giới hạn ngân sách. Thay vì tự viết toàn bộ vòng lặp thử từng khả năng, ta có thể mô hình hóa biến, miền giá trị và các ràng buộc, rồi giao cho một bộ giải (*solver*) tìm lời giải.

Cách tiếp cận này thuộc lập trình ràng buộc (*constraint programming*). Nó phù hợp với tư duy khai báo: người viết nêu **điều kiện xác định một phương án hợp lệ**, còn solver lựa chọn cách suy luận và tìm kiếm để tìm phương án đáp ứng điều kiện.

Một mô hình ràng buộc đúng cần diễn đạt đầy đủ yêu cầu nghiệp vụ. Solver có thể tìm rất tốt lời giải của mô hình, nhưng không thể tự biết một quy tắc nghiệp vụ đã bị bỏ sót trong mô hình.

## 1. Constraint satisfaction problem là gì?

Bài toán thỏa mãn ràng buộc (*Constraint Satisfaction Problem*, CSP) thường được mô tả bằng bộ ba:

\[
\text{CSP} = (X, D, C)
\]

Trong đó:

- **Biến** \(X = \{X_1, X_2, \ldots, X_n\}\): những đại lượng cần xác định.
- **Miền giá trị** \(D = \{D_1, D_2, \ldots, D_n\}\): tập giá trị mà mỗi biến được phép nhận; \(X_i\) nhận giá trị trong \(D_i\).
- **Ràng buộc** \(C = \{C_1, C_2, \ldots, C_m\}\): các điều kiện giới hạn giá trị của một hoặc nhiều biến.

Một lời giải là phép gán giá trị cho các biến sao cho mọi biến nằm trong miền của nó và tất cả ràng buộc đều được thỏa mãn.

Ví dụ, cần xếp hai công việc A và B trên cùng một máy. A mất 2 giờ, B mất 3 giờ; mỗi công việc có thể bắt đầu trong khoảng giờ nguyên từ 0 đến 5. Ta có thể mô hình hóa:

\[
\begin{aligned}
start_A, start_B &\in \{0,1,2,3,4,5\} \\
start_A + 2 &\leq start_B \quad \text{hoặc} \\
start_B + 3 &\leq start_A
\end{aligned}
\]

Ràng buộc cuối bảo đảm hai công việc không chạy chồng lên nhau. Ví dụ `start_A = 0`, `start_B = 2` là một phương án hợp lệ. `start_A = 1`, `start_B = 2` không hợp lệ vì hai khoảng thời gian giao nhau.

Người viết mô tả điều kiện không chồng lấn. Solver quyết định thử giá trị nào trước, suy luận miền nào cần thu hẹp và khi nào cần quay lui.

## 2. Phân biệt biến, miền và ràng buộc

Ba thành phần này có vai trò khác nhau. Nhầm lẫn giữa chúng thường dẫn đến mô hình sai hoặc khó giải.

### 2.1. Biến biểu diễn điều cần quyết định

Biến không nhất thiết là một số. Nó có thể là:

- Phòng được gán cho một cuộc họp.
- Nhân viên phụ trách một ca làm.
- Thời điểm bắt đầu của một công việc.
- Màu được gán cho một vùng trên bản đồ.
- Máy chủ nhận một tác vụ.
- Giá trị đúng/sai của một lựa chọn.

Hãy tạo biến cho những quyết định mà solver cần đưa ra. Nếu một đại lượng có thể tính trực tiếp từ các biến khác, đôi khi không cần tạo thêm biến; tuy nhiên, biến phụ có thể giúp mô hình dễ đọc hoặc cải thiện khả năng lan truyền ràng buộc.

### 2.2. Miền xác định giá trị được phép

Miền (*domain*) giới hạn các giá trị mà biến có thể nhận. Ví dụ:

- `room` thuộc `{A101, A102, B201}`.
- `shift` thuộc `{morning, afternoon, night}`.
- `startTime` thuộc các số nguyên từ 0 đến 23.
- `isAssigned` thuộc `{true, false}`.

Miền càng sát thực tế, solver càng ít phải xét các giá trị không thể xảy ra. Ví dụ, nếu một nhân viên không thể làm ca đêm, hãy loại ca đêm khỏi miền của biến phân công nhân viên đó, thay vì chỉ thêm một điều kiện phụ ở cuối.

### 2.3. Ràng buộc xác định tổ hợp hợp lệ

Ràng buộc có thể tác động lên một biến hoặc nhiều biến:

- Unary: `age >= 18`.
- Binary: `start_A != start_B`.
- Nhiều biến: tổng số người được phân ca bằng nhu cầu của từng ca.
- Ràng buộc toàn cục: mọi giá trị trong một nhóm biến phải khác nhau (`allDifferent`).

Ràng buộc nên phản ánh quy tắc nghiệp vụ bằng biểu thức có thể kiểm tra. Ví dụ, “mỗi phòng chỉ có một cuộc họp tại một thời điểm” phải được mô hình hóa trên các khoảng thời gian và phòng tương ứng; chỉ yêu cầu hai cuộc họp có mã khác nhau không đủ để ngăn trùng lịch.

## 3. Ví dụ mô hình hóa các bài toán quen thuộc

### 3.1. Sudoku

Với Sudoku 9 × 9:

- Có 81 biến, mỗi biến tương ứng một ô.
- Miền của mỗi ô chưa biết là các số nguyên từ 1 đến 9; ô đã cho có miền chỉ gồm giá trị cố định.
- Mỗi hàng, mỗi cột và mỗi khối 3 × 3 phải chứa các giá trị khác nhau.

Điều kiện “khác nhau” có thể được biểu diễn bằng ràng buộc toàn cục `allDifferent` cho từng hàng, cột và khối. Các số đã cho được đưa vào miền hoặc thành ràng buộc cố định.

Solver tìm phép gán cho các ô còn trống sao cho mọi nhóm đều thỏa điều kiện. Nếu không có phép gán nào, mô hình hoặc dữ liệu đầu vào mâu thuẫn. Nếu có nhiều nghiệm, đề bài có thể thiếu điều kiện để xác định duy nhất lời giải.

### 3.2. Bài toán tô màu bản đồ

Giả sử mỗi vùng trên bản đồ cần một màu trong `{đỏ, xanh, vàng}` và hai vùng có chung biên không được cùng màu.

- Mỗi vùng là một biến.
- Miền của mỗi biến gồm ba màu.
- Với mỗi cặp vùng kề nhau, thêm ràng buộc hai biến khác nhau.

Mô hình này không cần chỉ định tô vùng nào trước. Solver lựa chọn thứ tự gán và tìm cách thỏa tất cả quan hệ kề nhau.

### 3.3. Phân công nhân sự

Giả sử có nhân viên, ca làm và nhu cầu nhân lực:

- Biến có thể biểu diễn nhân viên được gán vào từng ca.
- Miền chỉ gồm những nhân viên đủ kỹ năng và có thể làm ca đó.
- Ràng buộc bảo đảm mỗi ca đủ người, một người không nhận hai ca trùng giờ và tổng số ca của một người không vượt giới hạn.
- Có thể thêm điều kiện cân bằng số ca hoặc ưu tiên nguyện vọng.

Điểm quan trọng là phân biệt điều kiện bắt buộc với mong muốn. “Một người không thể làm hai ca trùng giờ” là ràng buộc cứng. “Ưu tiên xếp ca sáng cho nhân viên A” thường là ràng buộc mềm hoặc một mục tiêu tối ưu.

## 4. Ràng buộc cứng, ràng buộc mềm và hàm mục tiêu

Không phải yêu cầu nào cũng có cùng mức độ bắt buộc.

### 4.1. Ràng buộc cứng

Ràng buộc cứng (*hard constraint*) phải được thỏa mãn trong mọi lời giải được chấp nhận. Ví dụ:

- Một phòng không thể tổ chức hai cuộc họp chồng thời gian.
- Tổng số hàng phân bổ không vượt số lượng tồn kho.
- Nhân viên không được làm hai ca trùng nhau.
- Một ô Sudoku chỉ nhận một giá trị trong miền cho phép.

Nếu các ràng buộc cứng mâu thuẫn, bài toán không có nghiệm khả thi (*infeasible*).

### 4.2. Ràng buộc mềm

Ràng buộc mềm (*soft constraint*) biểu diễn sở thích hoặc mục tiêu nên đạt được nhưng có thể vi phạm nếu cần để tìm phương án khả thi. Ví dụ:

- Ưu tiên nhân viên làm ca họ đăng ký.
- Hạn chế số lần đổi phòng.
- Giảm thời gian chờ giữa hai công việc.
- Phân bổ khối lượng công việc đồng đều.

Một cách phổ biến là gán chi phí hoặc điểm phạt cho mỗi vi phạm. Solver tối thiểu hóa tổng chi phí hoặc tối đa hóa mức độ hài lòng, đồng thời vẫn phải thỏa mọi ràng buộc cứng.

### 4.3. CSP và bài toán tối ưu ràng buộc

CSP thuần túy hỏi có phép gán nào thỏa tất cả ràng buộc không, hoặc tìm một hay nhiều phép gán như vậy. Bài toán tối ưu ràng buộc (*Constraint Optimization Problem*) bổ sung hàm mục tiêu để xếp hạng các lời giải khả thi.

Ví dụ:

\[
\text{Minimize } \sum_i penalty_i
\]

với điều kiện tất cả ràng buộc cứng vẫn đúng. Một lời giải khả thi không nhất thiết là lời giải tối ưu. Muốn tuyên bố tối ưu, solver cần chứng minh không tồn tại lời giải tốt hơn trong mô hình đã cho.

## 5. Solver làm gì?

Solver là engine nhận mô hình ràng buộc và tìm lời giải theo một chiến lược. Nó không chỉ đơn giản thử mọi tổ hợp theo thứ tự. Các solver thực tế thường kết hợp nhiều kỹ thuật suy luận và tìm kiếm.

Một quy trình khái quát có thể gồm:

1. Phân tích mô hình, kiểu dữ liệu, miền và ràng buộc.
2. Chuẩn hóa hoặc chuyển mô hình thành dạng nội bộ phù hợp.
3. Lan truyền ràng buộc để loại bỏ các giá trị không thể thuộc lời giải.
4. Nếu chưa giải quyết xong, chọn biến hoặc quyết định cần phân nhánh.
5. Thử một lựa chọn, tiếp tục suy luận; nếu phát hiện mâu thuẫn thì quay lui hoặc học từ xung đột.
6. Khi tìm được phép gán đầy đủ, kiểm tra các ràng buộc và trả trạng thái tương ứng.

Đây là mô hình tổng quát. Solver khác nhau có thể dùng kiến trúc, thuật toán và thứ tự các bước khác nhau.

## 6. Lan truyền ràng buộc: thu hẹp miền trước khi tìm kiếm

Lan truyền ràng buộc (*constraint propagation*) sử dụng các điều kiện đã biết để loại giá trị không thể tham gia vào bất kỳ lời giải nào phù hợp với mức suy luận đang áp dụng.

Ví dụ, có hai biến:

\[
x \in \{1,2,3,4\}, \qquad y \in \{1,2,3,4\}
\]

và ràng buộc:

\[
x < y
\]

Giá trị `x = 4` không thể hợp lệ vì không có giá trị `y` nào lớn hơn 4. Giá trị `y = 1` cũng không thể hợp lệ vì không có `x` nào nhỏ hơn 1. Solver có thể thu hẹp miền:

\[
x \in \{1,2,3\}, \qquad y \in \{2,3,4\}
\]

Việc thu hẹp này không cần thử mọi cặp đầy đủ. Nó sử dụng cấu trúc của ràng buộc để loại ứng viên không thể tham gia vào nghiệm.

### 6.1. Forward checking

Trong tìm kiếm, sau khi gán một biến, forward checking xem các biến chưa gán có còn giá trị phù hợp với ràng buộc liên quan hay không. Nếu miền của một biến trở thành rỗng, nhánh hiện tại chắc chắn không thể tạo lời giải và có thể bị loại sớm.

### 6.2. Arc consistency

Với ràng buộc nhị phân giữa hai biến, một giá trị trong miền của biến này được xem là có hỗ trợ nếu tồn tại ít nhất một giá trị trong miền biến kia giúp thỏa ràng buộc. Arc consistency loại các giá trị không có hỗ trợ.

Arc consistency mạnh hơn việc chỉ kiểm tra khi cả hai biến đã được gán. Tuy nhiên, nó không đảm bảo mọi bài toán sẽ được giải hoàn toàn mà không cần tìm kiếm. Một mô hình có thể còn nhiều tổ hợp cần phân nhánh dù đã đạt mức nhất quán này.

### 6.3. Ràng buộc toàn cục

Một ràng buộc như `allDifferent(X1, X2, ..., Xn)` nói rằng mọi biến trong nhóm phải nhận giá trị khác nhau. Nếu biểu diễn nó bằng nhiều ràng buộc đôi một, solver vẫn có thể xử lý được, nhưng một bộ lan truyền chuyên biệt cho `allDifferent` có thể suy luận mạnh hơn trong một số trường hợp.

Các ràng buộc toàn cục khác có thể mô tả tổng, số lượng, phân bổ tài nguyên hoặc không chồng lấn. Dùng ràng buộc chuyên biệt giúp solver nhận ra cấu trúc bài toán thay vì phải suy ra từ nhiều điều kiện nhỏ rời rạc.

## 7. Tìm kiếm, phân nhánh và quay lui

Lan truyền ràng buộc thường chưa đủ để xác định mọi biến. Solver cần chọn một quyết định, gán giá trị hoặc chia miền thành các trường hợp, rồi tiếp tục suy luận.

### 7.1. Backtracking

Backtracking là chiến lược tìm kiếm phổ biến:

1. Chọn một biến chưa được gán.
2. Chọn một giá trị còn trong miền của biến đó.
3. Áp dụng phép gán và lan truyền các ràng buộc liên quan.
4. Nếu không có mâu thuẫn, tiếp tục gán biến khác.
5. Nếu có mâu thuẫn, quay lui và thử lựa chọn khác.

Nếu mọi biến được gán và mọi ràng buộc đều thỏa, ta có một lời giải. Nếu toàn bộ các nhánh của một tìm kiếm đầy đủ đều bị loại, solver có thể kết luận không có lời giải, với điều kiện miền và thuật toán thuộc phạm vi mà solver xử lý đầy đủ.

### 7.2. Chọn biến có miền nhỏ nhất (MRV)

Heuristic *Minimum Remaining Values* ưu tiên biến chưa gán có ít giá trị hợp lệ nhất. Biến này dễ dẫn đến mâu thuẫn; xử lý nó sớm có thể giúp phát hiện nhánh sai trước khi đầu tư nhiều bước tìm kiếm.

### 7.3. Chọn biến có nhiều ràng buộc liên quan

Heuristic bậc (*degree heuristic*) ưu tiên biến có nhiều ràng buộc với các biến chưa gán. Gán biến đó có thể tác động đến nhiều phần còn lại và tăng hiệu quả lan truyền.

### 7.4. Chọn giá trị ít hạn chế các biến khác

Heuristic *Least Constraining Value* thử trước giá trị loại bỏ ít lựa chọn nhất của các biến khác. Điều này có thể giúp giữ lại nhiều đường tìm kiếm khả thi.

Các heuristic chủ yếu ảnh hưởng hiệu năng và thứ tự khám phá lời giải. Với solver đầy đủ và chạy đến kết luận, chúng không được làm thay đổi tập lời giải hợp lệ của mô hình.

## 8. Mô hình khai báo không quyết định một thuật toán duy nhất

Một điểm quan trọng của lập trình ràng buộc là mô hình hóa và chiến lược giải được tách biệt.

Người viết có thể khai báo:

- Biến nào cần xác định.
- Mỗi biến được phép nhận giá trị nào.
- Những tổ hợp nào bị cấm hoặc bắt buộc.
- Mục tiêu nào cần tối ưu, nếu có.

Solver có thể lựa chọn:

- Thứ tự gán biến.
- Giá trị hoặc nhánh được thử trước.
- Kỹ thuật lan truyền và mức nhất quán.
- Cách học từ xung đột.
- Chiến lược phân nhánh, song song hóa và giới hạn tài nguyên.

Điều này cho phép thay đổi chiến lược giải mà không cần viết lại ý nghĩa của bài toán. Tuy nhiên, nếu sử dụng giới hạn thời gian hoặc solver không đầy đủ, kết quả quan sát được có thể thay đổi; cần đọc trạng thái giải thay vì giả định luôn có kết luận đầy đủ.

## 9. CSP, SAT và SMT khác nhau thế nào?

Các họ kỹ thuật này có liên hệ chặt chẽ nhưng không hoàn toàn đồng nhất.

| Mô hình | Đối tượng chính | Ví dụ |
| --- | --- | --- |
| CSP / Constraint Programming | Biến, miền giá trị và các ràng buộc tổng quát | Lập lịch, phân công, Sudoku. |
| SAT | Biến Boolean và công thức logic mệnh đề | Kiểm tra một tổ hợp lựa chọn đúng/sai có thỏa công thức không. |
| SMT | Công thức logic kết hợp các lý thuyết như số nguyên, số thực, mảng hoặc bit-vector | Kiểm tra điều kiện số học và logic trong chương trình. |

Một số solver kết hợp SAT solving, constraint propagation, search và kỹ thuật chuyên biệt. CP-SAT là ví dụ về cách kết hợp công nghệ SAT với mô hình ràng buộc và tối ưu hóa trên miền số nguyên. Việc chọn solver phụ thuộc vào kiểu biến, lý thuyết ràng buộc, mục tiêu và yêu cầu hiệu năng.

Không nên chọn công nghệ chỉ vì tên gọi. Trước hết hãy xác định bài toán cần biểu diễn miền giá trị nào và loại điều kiện nào.

## 10. Ví dụ mô hình bằng MiniZinc

MiniZinc là một ngôn ngữ mô hình hóa ràng buộc. Nó cho phép mô tả biến, miền, ràng buộc và mục tiêu, sau đó dùng một solver tương thích để giải.

Ví dụ bài toán hai công việc trên cùng một máy:

```minizinc
int: horizon = 5;
var 0..horizon: startA;
var 0..horizon: startB;

constraint startA + 2 <= startB \/ startB + 3 <= startA;

solve satisfy;

output ["A starts at: ", show(startA), "\n",
        "B starts at: ", show(startB), "\n"];
```

Mô hình khai báo hai biến thời điểm bắt đầu, miền giá trị và điều kiện không chồng lấn. `solve satisfy` yêu cầu tìm một phép gán thỏa ràng buộc. Solver tương thích quyết định cách tìm kiếm.

Đây là ví dụ mô hình tối giản. Trong một bài toán lập lịch thực tế, cần xác định rõ đơn vị thời gian, thời hạn hoàn tất, lịch làm việc, tài nguyên dùng chung và cách xử lý các công việc không thể thực hiện.

## 11. Tìm một nghiệm, tìm mọi nghiệm và chứng minh không có nghiệm

Một solver có thể cung cấp các chế độ hoặc trạng thái khác nhau:

- **Tìm một nghiệm:** dừng khi tìm được một phép gán hợp lệ.
- **Liệt kê mọi nghiệm:** tiếp tục tìm cho đến khi không còn nghiệm nào khác trong phạm vi mô hình.
- **Kiểm tra khả thi:** kết luận có hoặc không có phép gán thỏa ràng buộc.
- **Tối ưu:** tìm nghiệm tốt nhất theo hàm mục tiêu và có thể cần chứng minh không còn nghiệm tốt hơn.

Không có nghiệm có thể xuất phát từ hai tình huống khác nhau:

1. Bài toán thực sự vô nghiệm vì các ràng buộc mâu thuẫn.
2. Solver chưa tìm được nghiệm hoặc chưa đủ cơ sở kết luận do hết thời gian, bộ nhớ hoặc giới hạn tìm kiếm.

Hai tình huống này không được đánh đồng. Trạng thái `UNKNOWN` hoặc timeout không có nghĩa là `INFEASIBLE`.

## 12. Đọc trạng thái trả về của solver

Tên trạng thái cụ thể phụ thuộc thư viện, nhưng nhiều solver phân biệt các kết quả tương tự sau:

| Trạng thái khái niệm | Ý nghĩa |
| --- | --- |
| `FEASIBLE` / `SAT` | Đã tìm được ít nhất một nghiệm thỏa mô hình. |
| `OPTIMAL` | Đã tìm được nghiệm tối ưu và có cơ sở chứng minh tối ưu theo mô hình. |
| `INFEASIBLE` / `UNSAT` | Đã chứng minh không có nghiệm trong mô hình đã xét. |
| `UNKNOWN` | Chưa có kết luận đầy đủ, chẳng hạn do giới hạn thời gian hoặc tài nguyên. |
| `MODEL_INVALID` | Mô hình không hợp lệ theo yêu cầu của solver. |

Với bài toán tối ưu, `FEASIBLE` có thể có nghĩa solver đã tìm được một phương án hợp lệ nhưng chưa chứng minh nó tốt nhất. Nếu ứng dụng chỉ cần một phương án dùng được, kết quả đó có thể hữu ích; nếu hợp đồng yêu cầu tối ưu toàn cục, cần trạng thái chứng minh tối ưu.

Khi nhận `UNKNOWN`, ứng dụng nên giữ thông tin rằng chưa có kết luận. Không tự chuyển nó thành “không có phương án” hoặc “đã tối ưu”.

## 13. Những nguyên nhân khiến mô hình khó giải

Một mô hình có thể đúng về logic nhưng rất khó giải về tính toán. Một số yếu tố thường làm tăng độ khó:

- Miền của biến quá rộng hoặc không có giới hạn hữu ích.
- Nhiều tổ hợp biến tương tác với nhau nhưng ràng buộc không giúp loại nhánh sớm.
- Mô hình thiếu ràng buộc cần thiết, khiến solver phải khám phá nhiều khả năng vô ích.
- Ràng buộc được biểu diễn bằng công thức rời rạc làm mất cấu trúc mà solver chuyên biệt có thể tận dụng.
- Hàm mục tiêu có nhiều nghiệm gần nhau, khiến việc chứng minh tối ưu tốn thời gian.
- Kích thước bài toán tăng nhanh theo số biến; không gian tìm kiếm có thể tăng theo cấp số mũ.

### 13.1. Thu hẹp miền hợp lệ

Nếu biết một nhân viên không thể làm ca đêm, loại ca đêm khỏi miền của biến đó. Nếu một công việc phải hoàn thành trước thời điểm 17 giờ và kéo dài 2 giờ, thời điểm bắt đầu muộn nhất là 15 giờ. Đưa thông tin này vào miền có thể giảm đáng kể số giá trị cần xét.

### 13.2. Khai báo các quan hệ mạnh và sát nghiệp vụ

Sử dụng ràng buộc toàn cục hoặc ràng buộc chuyên biệt khi solver hỗ trợ. Ví dụ, `allDifferent` có thể truyền đạt yêu cầu khác nhau rõ hơn một tập điều kiện tự viết.

### 13.3. Tránh thêm biến và ràng buộc dư thừa không cần thiết

Biến phụ có thể giúp mô hình dễ đọc hoặc tăng khả năng lan truyền, nhưng cũng làm tăng kích thước mô hình. Ràng buộc dư thừa có thể hữu ích nếu nó là hệ quả logic và cải thiện suy luận; ngược lại, các biểu thức lặp lại không cần thiết có thể làm mô hình khó bảo trì. Hãy đo và so sánh thay vì mặc định càng nhiều ràng buộc càng tốt.

### 13.4. Phân biệt mô hình hóa với tinh chỉnh solver

Trước khi thay heuristic hoặc tham số tìm kiếm, hãy kiểm tra xem mô hình đã biểu đạt đúng miền và điều kiện chưa. Một mô hình sai không thể được sửa bằng cách chọn chiến lược tìm kiếm nhanh hơn.

## 14. Kiểm thử mô hình ràng buộc

Kiểm thử CSP không chỉ xác nhận solver trả về một giá trị. Cần xác nhận cả mô hình và kết quả.

### 14.1. Kiểm tra mọi ràng buộc trên nghiệm

Viết bộ kiểm tra độc lập để xác nhận:

- Mỗi biến nằm trong miền cho phép.
- Tất cả ràng buộc cứng đều đúng.
- Các điều kiện nghiệp vụ quan trọng không bị bỏ sót.
- Hàm mục tiêu được tính đúng từ nghiệm.

Một bộ kiểm tra độc lập giúp phát hiện lỗi mô hình hóa hoặc lỗi tích hợp giữa ứng dụng và solver.

### 14.2. Kiểm tra trường hợp biên

Thử các tình huống:

- Miền của biến chỉ có một giá trị.
- Miền rỗng hoặc dữ liệu đầu vào mâu thuẫn.
- Không có nghiệm, có đúng một nghiệm và có nhiều nghiệm.
- Tài nguyên ít hơn nhu cầu tối thiểu.
- Tất cả công việc có cùng thời hạn hoặc cùng tài nguyên.
- Giới hạn thời gian quá thấp khiến solver trả trạng thái chưa kết luận.

### 14.3. Kiểm tra tối ưu riêng với khả thi

Nếu có hàm mục tiêu, hãy kiểm tra nghiệm có thỏa ràng buộc cứng và giá trị mục tiêu có được tính đúng không. Nếu solver báo `OPTIMAL`, kiểm tra trạng thái theo API. Nếu chỉ báo `FEASIBLE`, không nên ghi nhận kết quả như đã chứng minh tối ưu.

### 14.4. So sánh với cách giải đơn giản trên bài toán nhỏ

Với mô hình nhỏ, có thể liệt kê mọi phép gán bằng một chương trình brute-force độc lập rồi so sánh tập nghiệm với solver. Cách này giúp xác nhận mô hình và cấu hình solver trước khi chạy dữ liệu lớn.

### 14.5. Đo hiệu năng và ghi nhận cấu hình

Ghi nhận phiên bản solver, seed nếu có, số biến, kích thước miền, số ràng buộc, thời gian chạy, trạng thái kết thúc và giới hạn tài nguyên. Khi solver hỗ trợ, xem thống kê số nhánh, xung đột, lần lan truyền và khoảng cách tối ưu (*optimality gap*).

## 15. Tác dụng phụ và tích hợp solver vào ứng dụng

Phần giải CSP thường là một phép tính trên mô hình và dữ liệu đầu vào. Tuy nhiên, ứng dụng xung quanh có thể có tác dụng phụ như đọc dữ liệu từ database, ghi lịch phân công, gửi thông báo hoặc cập nhật trạng thái công việc.

Nên tách các bước:

1. Lấy dữ liệu và tạo mô hình từ một snapshot xác định.
2. Gọi solver với giới hạn và cấu hình đã chọn.
3. Diễn giải trạng thái trả về.
4. Kiểm tra nghiệm độc lập trước khi sử dụng.
5. Chỉ ghi kết quả hoặc thực hiện tác động bên ngoài khi trạng thái đáp ứng yêu cầu nghiệp vụ.

Nếu solver trả `UNKNOWN` hoặc timeout, không nên ghi một phép gán chưa hoàn chỉnh như một lịch đã được xác nhận. Nếu nhiều người dùng cùng cập nhật dữ liệu nguồn, cần xem xét tính nhất quán giữa snapshot đã giải và trạng thái hiện tại trước khi áp dụng nghiệm.

Với bài toán có nhiều nghiệm, kết quả có thể thay đổi khi phiên bản solver, seed, số luồng hoặc heuristic thay đổi. Nếu ứng dụng cần tái lập, hãy ghi nhận các yếu tố đó và bổ sung quy tắc chọn nghiệm phù hợp.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| CSP chỉ là liệt kê mọi tổ hợp. | Solver thường kết hợp lan truyền ràng buộc, heuristic, tìm kiếm và học từ xung đột. |
| Có biến và miền là đủ. | Ràng buộc phải biểu đạt đầy đủ điều kiện hợp lệ của bài toán. |
| Lan truyền ràng buộc luôn tìm được nghiệm. | Lan truyền có thể thu hẹp miền nhưng vẫn cần phân nhánh hoặc tìm kiếm. |
| Solver trả về một nghiệm nghĩa là nghiệm duy nhất. | Có thể tồn tại nhiều nghiệm; muốn duy nhất phải kiểm tra hoặc thêm điều kiện. |
| Không tìm thấy nghiệm nghĩa là bài toán vô nghiệm. | Timeout hoặc `UNKNOWN` chỉ cho biết chưa có kết luận. |
| Có nghiệm khả thi nghĩa là đã tối ưu. | Khả thi và tối ưu là hai kết luận khác nhau. |
| Solver tự hiểu các quy tắc nghiệp vụ. | Solver chỉ giải mô hình đã khai báo; quy tắc bị bỏ sót sẽ không được tự bổ sung. |
| Mô hình khai báo luôn chạy nhanh. | Không gian tìm kiếm có thể rất lớn; cần thiết kế miền, ràng buộc và đo hiệu năng. |

## 17. Quy trình xây dựng một mô hình CSP

Khi chuyển yêu cầu nghiệp vụ thành mô hình, có thể đi theo trình tự:

1. **Nêu rõ quyết định cần đưa ra:** những biến nào cần được xác định?
2. **Xác định miền hợp lệ:** mỗi biến có thể nhận giá trị nào và vì sao?
3. **Liệt kê ràng buộc cứng:** điều kiện nào tuyệt đối không được vi phạm?
4. **Xác định ràng buộc mềm hoặc mục tiêu:** phương án nào được ưu tiên hơn?
5. **Chọn solver và biểu diễn:** bài toán dùng miền hữu hạn, Boolean, số nguyên, số thực hay cấu trúc chuyên biệt nào?
6. **Chạy và đọc trạng thái:** nghiệm khả thi, tối ưu, vô nghiệm hay chưa có kết luận?
7. **Kiểm tra nghiệm độc lập:** xác nhận mọi ràng buộc và quy tắc nghiệp vụ.
8. **Đánh giá vận hành:** thời gian, bộ nhớ, khả năng tái lập và cách xử lý timeout.

## Kết luận

Constraint satisfaction problem mô hình hóa một bài toán bằng biến, miền giá trị và các ràng buộc. Solver nhận mô hình đó, dùng lan truyền ràng buộc và chiến lược tìm kiếm để tìm một hoặc nhiều phép gán hợp lệ, hoặc đưa ra kết luận theo khả năng và giới hạn của engine.

Lập trình ràng buộc giúp tách ý nghĩa bài toán khỏi thuật toán tìm lời giải. Để sử dụng hiệu quả, cần mô hình hóa đúng yêu cầu, phân biệt ràng buộc cứng với mục tiêu mềm, hiểu lan truyền và tìm kiếm, đọc đúng trạng thái solver, rồi kiểm tra nghiệm trước khi tạo tác động trong hệ thống thực tế.
