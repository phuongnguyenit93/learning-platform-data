# Phân biệt tìm một nghiệm, mọi nghiệm và nghiệm tối ưu

Trong lập trình ràng buộc, ta mô tả biến, miền giá trị và những điều kiện mà lời giải phải thỏa mãn. Constraint solver tìm cách gán giá trị cho các biến sao cho tất cả ràng buộc đều đúng. Từ cùng một mô hình, ta có thể yêu cầu solver tìm một nghiệm bất kỳ, liệt kê mọi nghiệm hoặc tìm nghiệm tối ưu theo một mục tiêu.

Ba yêu cầu này có ý nghĩa và chi phí tính toán khác nhau:

- **Tìm một nghiệm:** chỉ cần một phép gán hợp lệ để chứng minh mô hình có nghiệm.
- **Tìm mọi nghiệm:** cần liệt kê đầy đủ tất cả phép gán hợp lệ trong phạm vi mô hình.
- **Tìm nghiệm tối ưu:** cần tìm nghiệm hợp lệ có giá trị mục tiêu tốt nhất và, nếu yêu cầu kết quả được chứng minh, phải xác nhận không có nghiệm nào tốt hơn.

Việc phân biệt rõ ba mục tiêu giúp chọn đúng chế độ giải, hiểu trạng thái trả về, dự trù thời gian và tránh nhầm một nghiệm tốt với nghiệm tối ưu đã được chứng minh.

## 1. Mô hình ràng buộc và khái niệm nghiệm

Một bài toán ràng buộc (Constraint Satisfaction Problem - CSP) thường gồm ba thành phần:

1. **Biến (variables):** những đại lượng cần xác định.
2. **Miền giá trị (domains):** các giá trị mỗi biến được phép nhận.
3. **Ràng buộc (constraints):** điều kiện giới hạn các tổ hợp giá trị được chấp nhận.

Ví dụ, cần phân ba công việc cho ba nhân viên. Mỗi công việc phải có đúng một người phụ trách, mỗi nhân viên chỉ nhận tối đa một công việc và một số công việc chỉ giao được cho người có kỹ năng tương ứng.

Ta có thể mô tả:

- Biến: người được giao cho từng công việc.
- Miền: những nhân viên đủ điều kiện cho công việc đó.
- Ràng buộc: mỗi công việc có người phụ trách và không nhân viên nào bị giao trùng.

~~~mermaid
flowchart TD
    A["Khai báo biến"] --> B["Khai báo miền giá trị"]
    B --> C["Khai báo ràng buộc"]
    C --> D["Mô hình CSP"]
    D --> E["Constraint solver"]
    E --> F["Một nghiệm"]
    E --> G["Mọi nghiệm"]
    E --> H["Nghiệm tối ưu"]
~~~

### 1.1. Phép gán và nghiệm khả thi

Một phép gán (assignment) gán một giá trị cho từng biến. Phép gán là **nghiệm khả thi (feasible solution)** nếu:

- Mỗi giá trị thuộc miền của biến tương ứng.
- Tất cả ràng buộc đều được thỏa mãn.

Ví dụ:

~~~text
x = 2
y = 5
z = 7
~~~

Nếu miền của x, y, z đều chứa các giá trị trên và các ràng buộc của bài toán đều đúng, đây là một nghiệm khả thi. Nếu chỉ một ràng buộc bị vi phạm, phép gán đó không phải nghiệm.

### 1.2. Tập nghiệm

Gọi X là tập tất cả phép gán có thể tạo từ các miền giá trị. Gọi C là tập ràng buộc. Tập nghiệm khả thi được định nghĩa:

\[
S = \{x \in X \mid \text{mọi ràng buộc trong C đều đúng tại x}\}
\]

Từ đây có ba trường hợp:

- S rỗng: bài toán vô nghiệm (infeasible/unsatisfiable).
- S có đúng một phần tử: bài toán có nghiệm duy nhất.
- S có nhiều phần tử: bài toán có nhiều nghiệm.

Yêu cầu tìm một nghiệm, tìm mọi nghiệm hay tìm nghiệm tối ưu đều bắt đầu từ cùng tập S, nhưng yêu cầu solver trả lời những câu hỏi khác nhau về tập đó.

## 2. Tìm một nghiệm: chỉ cần một phép gán hợp lệ

Khi chỉ cần biết bài toán có thể thực hiện được hay không, ta yêu cầu solver tìm một nghiệm khả thi.

Ví dụ:

- Tìm một cách xếp lịch không có nhân viên bị trùng ca.
- Tìm một cách phân công đáp ứng mọi điều kiện kỹ năng.
- Tìm một cấu hình tài nguyên không vượt giới hạn.
- Tìm một cách xếp quân cờ không vi phạm luật.

Solver có thể dừng ngay sau khi tìm được một phép gán thỏa mãn tất cả ràng buộc. Nó không cần tiếp tục kiểm tra xem còn nghiệm khác hay không.

### 2.1. Kết quả tìm một nghiệm nói lên điều gì?

Nếu solver trả về một nghiệm, ta biết:

- Mô hình có ít nhất một phép gán hợp lệ.
- Phép gán được trả về thỏa mãn các ràng buộc mà solver đã giải.
- Có thể dùng nghiệm đó làm phương án ban đầu cho bước xử lý tiếp theo.

Ta chưa biết:

- Có bao nhiêu nghiệm khác.
- Nghiệm được trả về có tốt hơn các nghiệm còn lại không.
- Nghiệm đó có duy nhất không.
- Có thể cải thiện chi phí, thời gian hoặc chất lượng hay không.

### 2.2. Nghiệm đầu tiên phụ thuộc chiến lược tìm kiếm

Solver có thể chọn biến, thứ tự giá trị và nhánh tìm kiếm theo heuristic. Vì thế, nghiệm đầu tiên phụ thuộc vào:

- Thứ tự biến và giá trị trong mô hình.
- Heuristic chọn biến hoặc giá trị.
- Cách solver chia nhánh.
- Cấu hình tìm kiếm, seed ngẫu nhiên và khả năng chạy song song.
- Phiên bản solver và các tùy chọn thực thi.

Nếu bài toán có nhiều nghiệm, hai lần chạy có thể trả về hai nghiệm khác nhau dù cùng mô hình. Nếu nghiệp vụ cần kết quả ổn định, hãy quy định tiêu chí chọn hoặc mục tiêu tối ưu thay vì dựa vào thứ tự tìm kiếm ngầm định.

### 2.3. Khi nào tìm một nghiệm là đủ?

Tìm một nghiệm thường phù hợp khi:

- Mục tiêu chỉ là xác nhận tính khả thi.
- Mọi phương án hợp lệ đều có giá trị tương đương với nghiệp vụ.
- Một phương án bất kỳ đã đủ để tiếp tục quy trình.
- Cần phản hồi nhanh để người dùng có thể chỉnh sửa hoặc xác nhận.
- Muốn tìm một nghiệm ban đầu trước khi chạy tối ưu hóa.

Không nên yêu cầu liệt kê mọi nghiệm chỉ để xác nhận có thể lập lịch hoặc phân công được. Số nghiệm có thể tăng rất nhanh khi số biến và kích thước miền tăng.

## 3. Tìm mọi nghiệm: liệt kê toàn bộ không gian khả thi

Khi cần biết toàn bộ phương án hợp lệ, ta yêu cầu solver tiếp tục tìm sau mỗi nghiệm, loại nghiệm vừa tìm khỏi phần tìm kiếm còn lại và lặp cho đến khi không còn nghiệm nào.

Ví dụ:

- Liệt kê mọi lịch làm việc hợp lệ để người quản lý chọn.
- Tìm mọi cách phân công nhân viên đáp ứng quy tắc.
- Tìm tất cả cấu hình thỏa một bộ tiêu chí kiểm tra.
- Xác định có bao nhiêu cách xếp lịch hoặc chia nhóm.

~~~mermaid
flowchart TD
    A["Bắt đầu tìm kiếm"] --> B{"Còn nhánh cần xét?"}
    B -->|Có| C["Tìm một nghiệm khả thi"]
    C --> D["Xuất nghiệm"]
    D --> E["Quay lui và xét các nhánh còn lại"]
    E --> B
    B -->|Không| F["Đã liệt kê hết nghiệm"]
~~~

### 3.1. Tìm mọi nghiệm khác với tìm một nghiệm nhiều lần

Chạy solver nhiều lần với cùng mô hình không tự động tạo ra danh sách đầy đủ:

- Solver có thể trả lại cùng một nghiệm.
- Heuristic có thể tiếp tục ưu tiên cùng một vùng tìm kiếm.
- Thay đổi seed không bảo đảm không bỏ sót nghiệm.
- Một số nghiệm có thể rất khó tìm và không xuất hiện trong số lần chạy giới hạn.

Để liệt kê đầy đủ, solver hoặc lớp điều phối phải có cơ chế enumeration được hỗ trợ. Sau mỗi nghiệm, nó cần tiếp tục tìm phần không gian còn lại cho đến khi chứng minh không còn nghiệm.

### 3.2. Điều kiện để nói đã tìm được mọi nghiệm

Chỉ có thể kết luận danh sách là đầy đủ khi:

1. Không gian tìm kiếm được mô hình hóa đúng.
2. Cơ chế enumeration bao phủ toàn bộ các phép gán cần xét.
3. Solver hoàn tất việc tìm kiếm, không dừng vì timeout hoặc giới hạn nghiệm.
4. Không có bộ lọc đầu ra vô tình loại nghiệm hợp lệ.
5. Quy tắc loại trùng và đối xứng được xác định rõ.

Nếu solver bị dừng giữa chừng, danh sách đã tìm được chỉ là một phần nghiệm. Không được gọi đó là mọi nghiệm.

### 3.3. Mọi nghiệm có thể rất nhiều

Với n biến, mỗi biến có d giá trị và chưa xét ràng buộc, không gian phép gán có thể có d mũ n tổ hợp. Ràng buộc giúp thu hẹp không gian, nhưng số nghiệm khả thi vẫn có thể tăng theo cấp số nhân.

Khi số nghiệm lớn, có thể cần:

- Giới hạn số nghiệm xuất ra.
- Phân trang hoặc xuất theo từng đợt.
- Đếm nghiệm thay vì lưu toàn bộ nghiệm.
- Tìm nghiệm đại diện theo nhóm.
- Dùng ràng buộc phá đối xứng nếu các phương án chỉ khác nhau do hoán vị tương đương.
- Thay yêu cầu liệt kê bằng câu hỏi tồn tại hoặc câu hỏi tối ưu nếu nghiệp vụ cho phép.

Giới hạn số nghiệm là quyết định ở tầng ứng dụng. Khi dừng sau k nghiệm, kết quả chỉ là k nghiệm đã tìm thấy, không chứng minh rằng chỉ có k nghiệm.

### 3.4. Miền hữu hạn và miền liên tục

Liệt kê mọi nghiệm phù hợp nhất với CSP có miền hữu hạn và rời rạc. Nếu biến nhận giá trị thực trong một khoảng, tập nghiệm có thể là vô hạn. Ví dụ:

\[
0 \leq x \leq 1
\]

Mọi số thực trong đoạn từ 0 đến 1 đều là nghiệm. Không thể liệt kê từng nghiệm theo cách thông thường.

Với miền liên tục, solver thường tìm một nghiệm, một nghiệm tối ưu hoặc biểu diễn miền nghiệm bằng khoảng, vùng hoặc một cấu trúc toán học khác. Cần xác định loại bài toán và khả năng của solver trước khi yêu cầu enumeration.

## 4. Tìm nghiệm tối ưu: thêm hàm mục tiêu

Khi các nghiệm khả thi có chất lượng khác nhau, ta bổ sung một **hàm mục tiêu (objective function)** để xếp hạng chúng.

Ví dụ:

- Tối thiểu hóa tổng chi phí nhân sự.
- Tối thiểu hóa thời gian hoàn thành công việc.
- Tối đa hóa doanh thu hoặc mức độ bao phủ.
- Tối thiểu hóa số lần đổi ca.
- Tối đa hóa số yêu cầu được đáp ứng trong giới hạn tài nguyên.

Gọi f(x) là hàm mục tiêu. Với bài toán tối thiểu hóa, nghiệm tối ưu là một nghiệm khả thi có giá trị f nhỏ nhất:

\[
x^* \in S,\qquad f(x^*) = \min_{x \in S} f(x)
\]

Với bài toán tối đa hóa:

\[
x^* \in S,\qquad f(x^*) = \max_{x \in S} f(x)
\]

Điều kiện quan trọng là nghiệm tối ưu vẫn phải thỏa tất cả ràng buộc. Một phương án có chi phí rất thấp nhưng vi phạm giới hạn nhân sự không phải nghiệm tối ưu của mô hình; nó không thuộc S.

### 4.1. Ràng buộc và mục tiêu là hai vai trò khác nhau

Hãy phân biệt:

- **Constraint:** điều kiện bắt buộc. Vi phạm thì phương án không hợp lệ.
- **Objective:** tiêu chí để so sánh các phương án hợp lệ.

Ví dụ lập lịch:

| Yêu cầu | Cách biểu đạt |
|---|---|
| Mỗi ca phải có ít nhất hai nhân viên | Ràng buộc |
| Một nhân viên không thể làm hai ca trùng thời gian | Ràng buộc |
| Nhân viên chỉ được làm ca phù hợp kỹ năng | Ràng buộc |
| Giảm tổng chi phí phụ cấp | Mục tiêu tối thiểu hóa |
| Giảm số lần đổi ca giữa hai ngày | Mục tiêu tối thiểu hóa |

Nếu đưa một yêu cầu bắt buộc thành một khoản phạt nhỏ trong objective, solver có thể vi phạm nó để đổi lấy điểm mục tiêu tốt hơn. Chỉ nên dùng penalty cho điều kiện thật sự có thể đánh đổi.

### 4.2. Nghiệm tốt nhất tìm thấy và nghiệm tối ưu đã chứng minh

Trong quá trình tối ưu, solver có thể tìm được một nghiệm khả thi có chi phí tốt. Tuy nhiên, điều đó chưa chứng minh không có nghiệm khác tốt hơn.

Với bài toán tối thiểu hóa, có thể hình dung:

- **Incumbent:** chi phí của nghiệm khả thi tốt nhất đã tìm được.
- **Lower bound:** với bài toán tối thiểu hóa, cận dưới cho biết objective của mọi nghiệm chưa xét không thể nhỏ hơn giá trị này.
- **Optimality gap:** khoảng cách giữa nghiệm tốt nhất hiện có và cận chứng minh.

Khi cận dưới bằng chi phí của incumbent (theo độ chính xác và quy ước của solver), solver có thể kết luận đã chứng minh tối ưu. Nếu hết thời gian trước khi khoảng cách về 0, solver có thể trả về một nghiệm khả thi cùng trạng thái chưa chứng minh tối ưu.

Ví dụ, bài toán tối thiểu hóa đã tìm được phương án có chi phí 42, trong khi cận dưới hiện tại là 37. Phương án 42 là nghiệm khả thi tốt nhất đã biết; vẫn có khả năng tồn tại phương án chi phí 40 hoặc 37. Không thể gọi 42 là tối ưu nếu chưa có chứng minh.

### 4.3. Có thể có nhiều nghiệm tối ưu

Nghiệm tối ưu không nhất thiết duy nhất. Nếu hai phương án khác nhau cùng đạt giá trị mục tiêu tốt nhất, cả hai đều là nghiệm tối ưu.

Gọi tập nghiệm tối ưu:

\[
S^* = \{x \in S \mid f(x) = f(x^*)\}
\]

Nếu chỉ cần một phương án tối ưu, solver có thể dừng sau khi chứng minh một phương án đạt giá trị tốt nhất. Nếu cần mọi phương án tối ưu, cần tiếp tục enumeration trong tập nghiệm có cùng giá trị mục tiêu tối ưu.

## 5. Ví dụ xuyên suốt: phân công ba công việc

Giả sử có ba công việc T1, T2, T3 và ba nhân viên An, Bình, Chi. Mỗi công việc được giao cho đúng một nhân viên; mỗi nhân viên chỉ nhận một công việc. Một số công việc giới hạn người có thể thực hiện:

| Công việc | Nhân viên có thể nhận |
|---|---|
| T1 | An hoặc Bình |
| T2 | An hoặc Chi |
| T3 | Bình hoặc Chi |

Các biến:

- assigned[T1] là nhân viên được giao T1.
- assigned[T2] là nhân viên được giao T2.
- assigned[T3] là nhân viên được giao T3.

Ràng buộc:

- assigned[T1] thuộc {An, Bình}.
- assigned[T2] thuộc {An, Chi}.
- assigned[T3] thuộc {Bình, Chi}.
- Ba biến assigned phải khác nhau từng đôi một.

Trong mô hình MiniZinc bên dưới, các ô chi phí bằng 0 ứng với cặp công việc/nhân viên không đủ điều kiện. Những tổ hợp đó đã bị loại bởi các ràng buộc miền ở trên nên giá trị 0 không thể được chọn trong một nghiệm.

Hai phép gán hợp lệ:

| Phương án | T1 | T2 | T3 |
|---|---|---|---|
| A | An | Chi | Bình |
| B | Bình | An | Chi |

Không có phương án hợp lệ thứ ba: nếu T1 giao An thì T2 buộc là Chi và T3 buộc là Bình; nếu T1 giao Bình thì T2 buộc là An hoặc Chi, nhưng T3 phải là người còn lại trong {Bình, Chi}, do Bình đã được dùng nên T3 là Chi và T2 phải là An.

### 5.1. Chỉ tìm một nghiệm

Yêu cầu solver tìm một cách phân công thỏa mãn. Solver có thể trả về phương án A hoặc B tùy chiến lược tìm kiếm.

Ta chỉ xác nhận được rằng có ít nhất một cách phân công hợp lệ. Nếu ứng dụng chỉ cần khởi tạo lịch để người quản lý xem xét, một nghiệm có thể đủ.

### 5.2. Tìm mọi nghiệm

Yêu cầu solver liệt kê toàn bộ phương án. Kết quả phải chứa cả A và B. Khi enumeration kết thúc và solver xác nhận không còn nhánh hợp lệ, ta biết mô hình có đúng hai nghiệm.

### 5.3. Thêm chi phí và tìm nghiệm tối ưu

Giả sử chi phí giao việc như sau:

| Công việc | An | Bình | Chi |
|---|---:|---:|---:|
| T1 | 3 | 2 | Không đủ điều kiện |
| T2 | 1 | Không đủ điều kiện | 4 |
| T3 | Không đủ điều kiện | 2 | 1 |

Chi phí của hai phương án:

- Phương án A: T1 giao An, T2 giao Chi, T3 giao Bình. Tổng chi phí = 3 + 4 + 2 = 9.
- Phương án B: T1 giao Bình, T2 giao An, T3 giao Chi. Tổng chi phí = 2 + 1 + 1 = 4.

Nếu mục tiêu là tối thiểu hóa tổng chi phí, phương án B là nghiệm tối ưu với chi phí 4.

~~~mermaid
flowchart TD
    M["Mô hình phân công"] --> S["Tập nghiệm khả thi: A, B"]
    S --> C["Tính chi phí từng nghiệm"]
    C --> A["A: chi phí 9"]
    C --> B["B: chi phí 4"]
    B --> O["Nghiệm tối ưu: B"]
~~~

Ví dụ này cho thấy cùng một tập ràng buộc có thể trả lời ba câu hỏi khác nhau. Tìm một nghiệm dừng khi có A hoặc B; tìm mọi nghiệm phải trả về A và B; tối ưu hóa phải so sánh chi phí và xác nhận B có chi phí nhỏ nhất.

## 6. Mô hình MiniZinc minh họa

MiniZinc là một ngôn ngữ mô hình hóa ràng buộc. Ví dụ dưới đây mô tả bài toán phân công ở phần trước:

~~~minizinc
include "globals.mzn";

enum Employee = {An, Binh, Chi};
enum Task = {T1, T2, T3};

array[Task] of var Employee: assigned;

constraint assigned[T1] = An \/ assigned[T1] = Binh;
constraint assigned[T2] = An \/ assigned[T2] = Chi;
constraint assigned[T3] = Binh \/ assigned[T3] = Chi;
constraint all_different(assigned);

array[Task, Employee] of int: cost =
    [| 3, 2, 0
     | 1, 0, 4
     | 0, 2, 1 |];

var int: total_cost =
    sum(task in Task)(cost[task, assigned[task]]);

solve satisfy;

output [
    "T1 -> ", show(assigned[T1]), "\n",
    "T2 -> ", show(assigned[T2]), "\n",
    "T3 -> ", show(assigned[T3]), "\n",
    "Total cost = ", show(total_cost), "\n"
];
~~~

Có thể thay dòng solve theo mục tiêu cần giải:

**Tìm một nghiệm khả thi:**

~~~minizinc
solve satisfy;
~~~

**Tìm nghiệm tối ưu theo chi phí:**

~~~minizinc
solve minimize total_cost;
~~~

**Liệt kê mọi nghiệm khả thi:** giữ solve satisfy và dùng tùy chọn liệt kê mọi nghiệm của MiniZinc CLI, ví dụ:

~~~text
minizinc --all-solutions assignment.mzn
~~~

Tùy chọn CLI và cách solver hiển thị kết quả có thể khác theo phiên bản hoặc backend. Với mô hình tối ưu, cần đọc trạng thái kết thúc để biết solver đã chứng minh optimal hay chỉ tìm được một incumbent.

## 7. Tìm một nghiệm, mọi nghiệm và mọi nghiệm tối ưu

Có ba khái niệm cần tách riêng:

| Yêu cầu | Tập kết quả | Điều kiện dừng có ý nghĩa |
|---|---|---|
| Một nghiệm khả thi | Một phần tử bất kỳ của S | Tìm được một nghiệm hoặc chứng minh S rỗng |
| Mọi nghiệm khả thi | Toàn bộ S | Đã duyệt hết không gian cần xét |
| Một nghiệm tối ưu | Một phần tử của S* | Tìm được nghiệm tối ưu và chứng minh không có nghiệm tốt hơn |
| Mọi nghiệm tối ưu | Toàn bộ S* | Đã chứng minh giá trị tối ưu và liệt kê mọi nghiệm đạt giá trị đó |

Mọi nghiệm tối ưu là yêu cầu mạnh hơn việc chỉ tìm một nghiệm tối ưu. Một solver có thể chứng minh giá trị tối ưu mà không cần liệt kê mọi cách đạt giá trị đó.

Ví dụ, có 20 cách phân công cùng đạt chi phí 100. Nếu chỉ cần một lịch tốt nhất, một trong 20 phương án là đủ. Nếu cần để người quản lý lựa chọn giữa mọi lịch có chi phí 100, cần liệt kê cả 20 phương án.

## 8. Trạng thái solver và cách diễn giải kết quả

Tên trạng thái cụ thể khác nhau theo solver, nhưng các ý nghĩa thường gặp gồm:

| Trạng thái | Ý nghĩa | Có thể kết luận gì? |
|---|---|---|
| SAT / FEASIBLE | Đã tìm được nghiệm thỏa ràng buộc | Có ít nhất một nghiệm |
| UNSAT / INFEASIBLE | Đã chứng minh không có nghiệm | Mô hình hiện tại vô nghiệm |
| OPTIMAL | Đã tìm và chứng minh nghiệm đạt mục tiêu tốt nhất | Giá trị mục tiêu là tối ưu theo mô hình |
| UNKNOWN | Chưa xác định được trong giới hạn thực thi | Chưa thể kết luận có hay không có nghiệm |
| TIMEOUT / INTERRUPTED | Dừng do giới hạn thời gian hoặc bị ngắt | Có thể đã tìm được nghiệm, nhưng chưa chắc đã hoàn tất yêu cầu |
| UNBOUNDED | Giá trị mục tiêu có thể cải thiện vô hạn theo hướng tối ưu | Không có giá trị tối ưu hữu hạn trong mô hình hiện tại |

Không nên gom FEASIBLE và OPTIMAL thành một trạng thái. Với bài toán tối ưu, FEASIBLE có thể chỉ ra solver đã tìm được một phương án nhưng chưa chứng minh nó là tốt nhất.

### 8.1. Phân biệt vô nghiệm và chưa tìm thấy nghiệm

Hai trường hợp sau khác nhau:

- Solver đã duyệt đủ không gian và chứng minh không có phép gán hợp lệ: UNSAT.
- Solver hết thời gian trước khi tìm được nghiệm hoặc chứng minh vô nghiệm: UNKNOWN/TIMEOUT.

Timeout không chứng minh bài toán vô nghiệm. Tương tự, việc solver chưa trả nghiệm trong một khoảng thời gian ngắn không có nghĩa mô hình không có nghiệm.

### 8.2. Trạng thái khi tối ưu bị giới hạn thời gian

Giả sử solver tìm được phương án có chi phí 4, nhưng chưa chứng minh được không có phương án chi phí 3. Phương án chi phí 4 là nghiệm khả thi tốt nhất đã tìm thấy, song trạng thái tối ưu chưa được xác nhận.

Ứng dụng nên lưu riêng:

- Nghiệm khả thi tốt nhất hiện có.
- Giá trị objective của nghiệm.
- Cận dưới hoặc cận trên nếu solver cung cấp.
- Optimality gap.
- Trạng thái kết thúc và giới hạn đã chạm.

Nhờ đó, người dùng biết phương án có thể dùng ngay nhưng mức độ chắc chắn về tối ưu vẫn còn giới hạn.

## 9. Cách solver tìm kiếm và chứng minh

Solver không nhất thiết thử mọi tổ hợp một cách ngây thơ. Nó thường kết hợp propagation, branching, search và các kỹ thuật cắt nhánh.

### 9.1. Constraint propagation

Propagation dùng ràng buộc để thu hẹp miền giá trị của biến. Khi một biến bị gán hoặc miền bị thu hẹp, solver cập nhật các biến liên quan.

Ví dụ:

- A, B, C là ba nhân viên.
- Công việc T1 chỉ có thể giao A hoặc B.
- Nếu T1 đã giao A, ràng buộc all-different loại A khỏi miền của những công việc còn lại.
- Những miền mới có thể khiến một công việc chỉ còn một lựa chọn.

Propagation giúp phát hiện mâu thuẫn sớm và giảm số nhánh phải tìm kiếm.

### 9.2. Branching và backtracking

Khi propagation không đủ để xác định nghiệm, solver chọn một biến và chia thành các nhánh, chẳng hạn:

- Nhánh 1: assigned[T1] = An.
- Nhánh 2: assigned[T1] = Bình.

Solver tiếp tục propagation trong từng nhánh. Nếu một nhánh dẫn đến mâu thuẫn, nó quay lui (backtrack) và thử nhánh khác.

### 9.3. Tìm một nghiệm

Trong chế độ satisfaction, solver có thể dừng ở nhánh đầu tiên tạo ra nghiệm. Nó không cần chứng minh các nhánh còn lại vô nghiệm.

### 9.4. Tìm mọi nghiệm

Trong chế độ enumeration, solver phải quay lui sau mỗi nghiệm để tiếp tục xét các nhánh còn lại. Khi không còn nhánh nào có thể tạo nghiệm, enumeration mới hoàn tất.

### 9.5. Tối ưu hóa và branch-and-bound

Với bài toán tối thiểu hóa, branch-and-bound duy trì nghiệm tốt nhất đã biết và cận dưới cho các nhánh chưa xét. Nếu cận dưới của một nhánh không thể tốt hơn nghiệm hiện tại, solver có thể cắt bỏ nhánh đó.

Ví dụ:

- Nghiệm khả thi tốt nhất hiện có có chi phí 20.
- Một nhánh chưa xét có cận dưới 23.
- Vì nhánh đó không thể tạo chi phí thấp hơn 20, solver có thể loại nhánh.

Khi tất cả nhánh còn lại đã bị loại hoặc được chứng minh không thể tốt hơn incumbent, solver có thể xác nhận tối ưu.

~~~mermaid
flowchart TD
    A["Chọn nhánh"] --> B["Propagation"]
    B --> C{"Có mâu thuẫn?"}
    C -->|Có| D["Cắt nhánh"]
    C -->|Không| E{"Đã có nghiệm?"}
    E -->|Có| F["Cập nhật nghiệm tốt nhất"]
    E -->|Không| G["Chia nhánh tiếp"]
    F --> H["So sánh cận với incumbent"]
    H --> I{"Có thể cải thiện?"}
    I -->|Không| D
    I -->|Có| G
    D --> J["Tiếp tục nhánh còn lại"]
    G --> A
    J --> K["Hết nhánh: kiểm tra optimality"]
~~~

Đây là mô hình khái niệm. Các solver CP, SAT, SMT và MILP có thuật toán, cách biểu diễn cận và chiến lược tìm kiếm khác nhau.

## 10. Đếm nghiệm, kiểm tra tính duy nhất và loại đối xứng

### 10.1. Kiểm tra có nghiệm duy nhất

Một cách kiểm tra tính duy nhất:

1. Tìm một nghiệm x.
2. Thêm ràng buộc loại đúng phép gán x vừa tìm.
3. Chạy solver lần nữa.
4. Nếu không còn nghiệm, x là nghiệm duy nhất; nếu tìm được nghiệm khác, bài toán có ít nhất hai nghiệm.

Ràng buộc chặn phải áp dụng lên các biến quyết định xác định một phương án nghiệp vụ. Nếu mô hình có biến phụ trợ có thể nhận nhiều giá trị cho cùng một phương án, chặn toàn bộ biến có thể khiến một cách biểu diễn khác của cùng phương án bị tính nhầm là nghiệm thứ hai.

Với các biến x1, x2, ..., xn, ràng buộc loại một phép gán cụ thể có dạng:

\[
(x_1 \ne a_1) \lor (x_2 \ne a_2) \lor \cdots \lor (x_n \ne a_n)
\]

Đây thường được gọi là no-good constraint hoặc blocking clause. Nó loại đúng tổ hợp vừa tìm, vẫn giữ các nghiệm khác.

### 10.2. Đếm nghiệm

Nếu cần biết số nghiệm nhưng không cần lưu toàn bộ, solver hoặc công cụ hỗ trợ có thể đếm nghiệm. Tuy nhiên, đếm chính xác vẫn có thể tốn thời gian tương đương hoặc lớn hơn enumeration tùy bài toán và thuật toán.

Nếu chỉ dừng sau một giới hạn thời gian, số nghiệm đã đếm được là số nghiệm tìm thấy đến thời điểm đó, không phải tổng số nghiệm.

### 10.3. Đối xứng trong nghiệm

Một số mô hình có nhiều nghiệm chỉ khác nhau do đổi tên hoặc hoán vị các đối tượng tương đương. Ví dụ, nếu ba máy giống hệt nhau được gán cho ba công việc, đổi nhãn máy có thể tạo các phép gán khác nhau nhưng cùng ý nghĩa nghiệp vụ.

**Symmetry breaking** thêm ràng buộc để chỉ giữ một đại diện trong mỗi lớp nghiệm tương đương. Cách này giảm tìm kiếm, nhưng thay đổi ý nghĩa của enumeration:

- Nếu muốn mọi phép gán có nhãn, không được loại các hoán vị đó.
- Nếu chỉ cần mọi phương án khác nhau về ý nghĩa, có thể loại đối xứng sau khi định nghĩa rõ quan hệ tương đương.

Không nên thêm ràng buộc phá đối xứng một cách tùy tiện vì có thể loại cả phương án hợp lệ mà nghiệp vụ phân biệt.

## 11. Nhiều nghiệm tối ưu và mục tiêu nhiều tiêu chí

### 11.1. Nhiều nghiệm cùng giá trị tốt nhất

Nếu nhiều nghiệm có cùng giá trị objective tối ưu, chúng đều là nghiệm tối ưu. Ví dụ, hai lịch có cùng tổng chi phí và cùng thỏa mọi ràng buộc.

Nếu cần mọi nghiệm tối ưu:

1. Tìm và chứng minh giá trị tối ưu f*.
2. Thêm điều kiện f(x) = f*.
3. Liệt kê tất cả nghiệm thỏa điều kiện mới.

Điều này chỉ phù hợp khi miền và số nghiệm cho phép enumeration.

### 11.2. Weighted sum

Khi có nhiều tiêu chí, có thể kết hợp chúng thành một objective có trọng số:

\[
\min \; 5 \cdot Cost + 2 \cdot Overtime + 10 \cdot PreferencePenalty
\]

Trọng số biểu đạt mức độ ưu tiên tương đối. Tuy nhiên, cần chú ý:

- Các tiêu chí có thể khác đơn vị và thang đo.
- Trọng số quá nhỏ khiến tiêu chí gần như không có tác dụng.
- Trọng số quá lớn có thể chi phối toàn bộ kết quả.
- Một lựa chọn trọng số có thể che khuất các phương án cân bằng khác.

Weighted sum phù hợp khi nghiệp vụ chấp nhận đánh đổi giữa các tiêu chí và có thể giải thích trọng số.

### 11.3. Lexicographic optimization

Tối ưu từ điển xử lý mục tiêu theo thứ tự ưu tiên:

1. Tối thiểu hóa số ca thiếu nhân sự.
2. Trong các phương án đạt mức tốt nhất ở tiêu chí 1, tối thiểu hóa làm thêm giờ.
3. Trong các phương án còn lại, tối thiểu hóa số lần đổi ca.

Tiêu chí ưu tiên cao không được đánh đổi để cải thiện tiêu chí thấp hơn. Cách này phù hợp khi thứ tự ưu tiên nghiệp vụ rõ ràng.

### 11.4. Pareto optimality

Với tối ưu đa mục tiêu, có thể không tồn tại một nghiệm tốt nhất duy nhất cho mọi tiêu chí. Một nghiệm là Pareto-optimal nếu không có nghiệm khác cải thiện ít nhất một tiêu chí mà không làm xấu đi tiêu chí nào khác.

Tập nghiệm Pareto giúp người ra quyết định nhìn thấy các đánh đổi, chẳng hạn lịch ít chi phí nhưng nhiều ca đêm so với lịch đắt hơn nhưng cân bằng hơn. Nó khác với một nghiệm tối ưu theo weighted sum, vốn phụ thuộc trọng số đã chọn.

## 12. Chọn chế độ giải theo câu hỏi nghiệp vụ

| Câu hỏi nghiệp vụ | Chế độ phù hợp | Điều cần xác nhận |
|---|---|---|
| Có thể xếp được lịch không? | Tìm một nghiệm | Có ít nhất một phương án hợp lệ |
| Có những lịch hợp lệ nào? | Tìm mọi nghiệm | Enumeration hoàn tất và phạm vi nghiệm được định nghĩa |
| Lịch có duy nhất không? | Tìm một nghiệm rồi tìm nghiệm thứ hai | Không có nghiệm thứ hai sau khi chặn nghiệm đầu |
| Phương án nào ít chi phí nhất? | Tối thiểu hóa objective | Solver chứng minh optimality |
| Phương án nào có doanh thu cao nhất? | Tối đa hóa objective | Hàm mục tiêu và giới hạn được mô hình hóa đúng |
| Có bao nhiêu cách phân công? | Đếm nghiệm | Đếm đã hoàn tất, không bị giới hạn |
| Có những phương án tốt nhất ngang nhau? | Tối ưu rồi enumerate nghiệm tối ưu | Đã chứng minh giá trị tối ưu và liệt kê đủ các nghiệm đạt giá trị đó |
| Có những đánh đổi giữa chi phí và chất lượng? | Pareto hoặc tối ưu đa mục tiêu | Tiêu chí và quan hệ ưu tiên rõ ràng |

Hãy xác định người dùng cần một phương án để hành động, một danh sách để lựa chọn hay bằng chứng rằng phương án đạt chất lượng tốt nhất. Đây là quyết định về yêu cầu sản phẩm trước khi chọn solver.

## 13. Rủi ro khi mô hình hóa sai

Solver chỉ giải đúng mô hình được cung cấp. Nó không tự biết yêu cầu nghiệp vụ nào bị bỏ sót.

### 13.1. Thiếu ràng buộc bắt buộc

Nếu quên ràng buộc mỗi nhân viên chỉ được làm một ca tại một thời điểm, solver có thể trả về lịch vi phạm quy tắc thật. Kết quả vẫn có thể là OPTIMAL đối với mô hình thiếu sót.

### 13.2. Đưa điều kiện bắt buộc thành penalty

Nếu điều kiện “mỗi ca phải có người phụ trách” chỉ được cộng điểm phạt, solver có thể chọn phương án thiếu người khi lợi ích từ các tiêu chí khác lớn hơn penalty. Điều kiện không thể vi phạm nên được mô hình hóa thành hard constraint.

### 13.3. Sai đơn vị hoặc hệ số mục tiêu

Trộn chi phí theo giờ với chi phí theo tháng mà không chuẩn hóa sẽ làm objective không còn ý nghĩa. Trọng số không hợp lý có thể tạo nghiệm tối ưu về mặt toán học nhưng không đúng ưu tiên nghiệp vụ.

### 13.4. Nhầm trạng thái timeout với vô nghiệm

Khi solver bị ngắt, không được kết luận mô hình vô nghiệm chỉ vì chưa nhận được solution. Cần đọc status, incumbent và thông tin tìm kiếm.

### 13.5. Bỏ qua các nghiệm tương đương

Symmetry breaking hoặc lọc trùng ở tầng ứng dụng có thể làm mất phương án mà người dùng cần phân biệt. Cần xác định rõ một nghiệm được coi là khác nghiệm khác theo những biến nào.

## 14. Chẩn đoán khi solver không tìm được nghiệm

Nếu solver trả về UNSAT hoặc INFEASIBLE, hãy kiểm tra:

1. Miền giá trị có vô tình rỗng không?
2. Có hai ràng buộc trực tiếp mâu thuẫn không?
3. Khóa, định danh hoặc điều kiện phân công có đúng không?
4. Có ràng buộc nào dùng sai dấu, sai ngưỡng hoặc sai đơn vị không?
5. Có giới hạn nguồn lực quá chặt so với nhu cầu không?
6. Có dữ liệu đầu vào thiếu hoặc không nhất quán không?

Một số solver cung cấp unsatisfiable core hoặc conflict explanation để chỉ ra tập ràng buộc liên quan đến mâu thuẫn. Tập đó có thể chưa phải nguyên nhân duy nhất hay tập nhỏ nhất, nhưng giúp thu hẹp phạm vi điều tra.

Nếu solver trả về UNKNOWN hoặc TIMEOUT, hãy kiểm tra:

- Kích thước miền và số biến.
- Số lượng ràng buộc và mức liên kết giữa các biến.
- Chiến lược branching và propagation.
- Giới hạn thời gian, bộ nhớ và số luồng.
- Thống kê số nhánh, số xung đột, incumbent và bound.
- Mô hình có chứa đối xứng hoặc ràng buộc yếu khiến solver khó suy luận hay không.

Không nên nới ràng buộc chỉ để có kết quả nếu chưa xác nhận điều kiện nào thực sự có thể thay đổi theo nghiệp vụ.

## 15. Kiểm thử ba chế độ giải

Một mô hình cần được kiểm tra cả ngữ nghĩa lẫn chế độ giải.

| Kiểm thử | Cách làm | Kết quả mong đợi |
|---|---|---|
| Có nghiệm | Dùng dữ liệu mẫu có phương án đã biết | Solver tìm được ít nhất một nghiệm |
| Vô nghiệm | Tạo dữ liệu khiến các miền hoặc ràng buộc mâu thuẫn | Solver chứng minh UNSAT |
| Nhiều nghiệm | Dùng mô hình nhỏ có thể tính bằng tay | Enumeration trả đủ các nghiệm |
| Duy nhất | Chặn nghiệm đầu rồi tìm tiếp | Không có nghiệm thứ hai |
| Tối ưu | Tạo mô hình nhỏ với objective có thể tính tay | Giá trị objective khớp đáp án |
| Nhiều nghiệm tối ưu | Tạo hai phương án cùng giá trị tốt nhất | Tối ưu và enumeration nhận diện cả hai |
| Timeout | Đặt giới hạn nhỏ cho bài toán lớn | Trạng thái chưa hoàn tất được diễn giải đúng |
| Thay đổi dữ liệu | Thêm hoặc bớt một lựa chọn | Tập nghiệm thay đổi đúng theo mô hình |

Với mô hình nhỏ, nên xây dựng một bộ dữ liệu có thể kiểm tra thủ công. Ví dụ phân công ba công việc ở trên có đúng hai nghiệm và một nghiệm tối ưu chi phí 4. Bộ dữ liệu như vậy giúp xác nhận cả enumeration lẫn objective.

### 15.1. Kiểm tra nghiệm độc lập

Sau khi solver trả nghiệm, nên kiểm tra lại các điều kiện quan trọng bằng một validator độc lập:

- Mọi biến có giá trị thuộc miền cho phép.
- Mọi ràng buộc bắt buộc đều đúng.
- Các giới hạn tài nguyên và thời gian được giữ.
- Objective được tính lại từ dữ liệu gốc.
- Kết quả được ánh xạ đúng sang thực thể nghiệp vụ.

Validator giúp phát hiện lỗi ở tầng chuyển đổi dữ liệu, biểu diễn mô hình hoặc diễn giải kết quả. Nó không thay thế chứng minh tối ưu của solver, nhưng kiểm tra được tính hợp lệ của nghiệm được ứng dụng nhận.

## 16. Hiệu năng và giới hạn thực tế

Chi phí của ba chế độ giải thường khác nhau:

| Chế độ | Công việc chính | Chi phí thường gặp |
|---|---|---|
| Một nghiệm | Tìm một nhánh khả thi | Có thể dừng sớm; nhưng bài toán khó vẫn có thể cần tìm lâu |
| Mọi nghiệm | Tìm và xuất toàn bộ phép gán hợp lệ | Có thể rất lớn vì số nghiệm và chi phí xuất |
| Tối ưu | Tìm incumbent và chứng minh không còn nghiệm tốt hơn | Có thể phải xét nhiều nhánh dù đã tìm được nghiệm tốt |
| Mọi nghiệm tối ưu | Chứng minh giá trị tốt nhất rồi liệt kê tất cả nghiệm đạt giá trị đó | Kết hợp chi phí tối ưu hóa và enumeration |

Không có quy tắc rằng tìm một nghiệm luôn nhanh hoặc tối ưu luôn chậm hơn theo một tỷ lệ cố định. Độ khó phụ thuộc cấu trúc ràng buộc, miền, heuristic và solver. Một bài toán tối ưu có cận tốt có thể được chứng minh nhanh; một CSP satisfaction có thể rất khó tìm nghiệm đầu tiên.

### 16.1. Dừng sớm có chủ đích

Ứng dụng có thể đặt giới hạn:

- Thời gian tối đa.
- Số nghiệm tối đa.
- Mức optimality gap chấp nhận được.
- Ngưỡng chất lượng đủ tốt để sử dụng.

Các giới hạn này cần được lưu cùng trạng thái kết quả. Ví dụ, “đã tìm được 100 nghiệm đầu tiên” không đồng nghĩa “tổng số nghiệm là 100”; “gap dưới 2%” không đồng nghĩa “đã chứng minh optimal” nếu solver chưa kết thúc theo điều kiện yêu cầu.

### 16.2. Tái sử dụng nghiệm khả thi

Trong một số bài toán tối ưu, có thể cung cấp nghiệm khả thi ban đầu (warm start hoặc hint) để solver bắt đầu từ phương án tốt đã biết. Điều này có thể giúp cải thiện incumbent sớm và tăng khả năng tìm được kết quả hữu ích khi thời gian có hạn.

Warm start không chứng minh nghiệm ban đầu là tối ưu. Solver vẫn cần cải thiện hoặc chứng minh không có phương án tốt hơn.

## 17. Quy trình thiết kế yêu cầu giải

Trước khi triển khai, hãy trả lời:

1. **Nghiệm là gì?** Xác định đầy đủ biến và phép gán được coi là một phương án.
2. **Ràng buộc nào bắt buộc?** Tách hard constraints khỏi các ưu tiên có thể đánh đổi.
3. **Miền giá trị có hữu hạn không?** Điều này ảnh hưởng khả năng enumeration.
4. **Người dùng cần gì?** Một nghiệm, mọi nghiệm, nghiệm duy nhất, một nghiệm tối ưu hay mọi nghiệm tối ưu?
5. **Nếu tối ưu, mục tiêu là gì?** Minimize, maximize, weighted sum, lexicographic hay Pareto?
6. **Có cần chứng minh tối ưu không?** Hay chỉ cần phương án tốt trong giới hạn thời gian?
7. **Giới hạn thực thi là gì?** Thời gian, bộ nhớ, số nghiệm, số luồng và gap.
8. **Khi không có kết quả thì sao?** Phân biệt UNSAT với UNKNOWN/TIMEOUT.
9. **Có cần giải thích kết quả không?** Lưu objective, bound, trạng thái và các ràng buộc quan trọng.
10. **Ai kiểm tra nghiệm?** Có validator độc lập và dữ liệu kiểm thử chuẩn không?

Quy trình này giúp chọn chế độ giải dựa trên nhu cầu thật, đồng thời làm rõ điều gì được bảo đảm trong kết quả.

## 18. Bài tập tự kiểm tra

### Bài 1: Một nghiệm hay mọi nghiệm?

Một nhóm có ba nhân viên và hai ca làm. Mỗi ca cần một người và một nhân viên không thể làm cả hai ca. Hãy xác định khi nào chỉ cần tìm một nghiệm và khi nào cần liệt kê mọi cách phân công.

### Bài 2: Kiểm tra tính duy nhất

Sau khi tìm được một lịch hợp lệ, hãy mô tả cách thêm no-good constraint để kiểm tra còn lịch thứ hai hay không. Điều kiện nào cho phép kết luận lịch ban đầu là duy nhất?

### Bài 3: Tối ưu chi phí

Có ba công việc với chi phí giao cho từng nhân viên. Hãy mô hình hóa biến, miền và ràng buộc, sau đó viết objective tối thiểu hóa tổng chi phí. Giải thích vì sao phương án rẻ nhất nhưng vi phạm kỹ năng không được chấp nhận.

### Bài 4: Phân biệt FEASIBLE và OPTIMAL

Solver tìm được nghiệm có chi phí 120 rồi hết thời gian khi cận dưới là 105. Hãy mô tả điều gì đã được chứng minh và điều gì vẫn chưa được chứng minh.

### Bài 5: Nhiều nghiệm tối ưu

Hai phương án cùng đạt chi phí tối thiểu 50. Nếu ứng dụng chỉ cần một phương án, chế độ giải nào đủ? Nếu người dùng cần mọi phương án chi phí 50, cần thêm bước gì?

### Bài 6: Đối xứng

Ba máy giống hệt nhau được gán cho ba công việc. Đổi tên máy tạo ra nhiều phép gán khác nhau nhưng không thay đổi ý nghĩa vận hành. Hãy giải thích symmetry breaking giúp gì và vì sao phải xác định rõ mục tiêu enumeration trước khi áp dụng.

### Bài 7: Timeout và vô nghiệm

Một mô hình chưa tìm được nghiệm sau giới hạn 10 giây. Có thể kết luận mô hình vô nghiệm không? Cần đọc trạng thái và thông tin nào để đưa ra kết luận đúng?

## 19. Ghi nhớ

Tìm một nghiệm trả về một phép gán hợp lệ và có thể dừng sớm. Tìm mọi nghiệm phải liệt kê đầy đủ tập nghiệm trong phạm vi đã định nghĩa. Tìm nghiệm tối ưu bổ sung hàm mục tiêu và cần phân biệt nghiệm tốt nhất hiện có với nghiệm tối ưu đã được chứng minh. Nếu có nhiều nghiệm cùng đạt giá trị tối ưu, yêu cầu liệt kê mọi nghiệm tối ưu còn cần một bước enumeration riêng.

Khi thiết kế mô hình, hãy tách rõ biến, miền, ràng buộc và mục tiêu; xác định ý nghĩa của trạng thái SAT, UNSAT, FEASIBLE, OPTIMAL và UNKNOWN; kiểm tra nghiệm độc lập và đặt giới hạn thực thi phù hợp. Solver chỉ có thể bảo đảm điều mà mô hình và chế độ giải thực sự yêu cầu.
