# Ràng buộc cục bộ, toàn cục và quan hệ giữa các biến

Trong bài toán tìm nghiệm, ta thường biết một tập điều kiện mà lời giải phải thỏa, nhưng chưa biết giá trị cụ thể của từng biến. Ví dụ, khi xếp lịch cho nhân viên, ta biết mỗi người phải được gán một ca, một người không thể làm hai ca trùng giờ, một số ca cần người có kỹ năng phù hợp và tổng số nhân viên mỗi ca phải đạt mức tối thiểu. Ta muốn tìm một cách gán thỏa tất cả điều kiện đó.

Lập trình ràng buộc (*constraint programming*) diễn đạt bài toán bằng **biến, miền giá trị và các ràng buộc**. Người viết mô tả những quan hệ phải đúng; solver phân tích các quan hệ đó, thu hẹp miền giá trị và tìm phép gán thỏa mãn. Một ràng buộc có thể tác động lên một biến, một cặp biến hoặc cả nhóm biến. Hiểu phạm vi và cấu trúc của các quan hệ này giúp mô hình vừa chính xác vừa tạo điều kiện cho solver suy luận hiệu quả.

## 1. Mô hình cơ bản: biến, miền và ràng buộc

Một bài toán thỏa mãn ràng buộc (*Constraint Satisfaction Problem*, CSP) thường được mô tả bằng ba thành phần:

- **Biến** (X = \{X_1, X_2, \ldots, X_n\}\): các đại lượng cần xác định.
- **Miền giá trị** (D_i): những giá trị mà biến (X_i) được phép nhận.
- **Tập ràng buộc** (C = \{C_1, C_2, \ldots, C_m\}\): các điều kiện xác định tổ hợp giá trị nào là hợp lệ.

Một nghiệm là phép gán giá trị cho mọi biến sao cho tất cả ràng buộc đều đúng. Nếu có ít nhất một phép gán như vậy, bài toán khả thỏa (*satisfiable* hoặc *feasible*). Nếu không có phép gán nào thỏa toàn bộ điều kiện, bài toán vô nghiệm (*unsatisfiable* hoặc *infeasible*).

Ví dụ, xếp ba công việc vào ba khung giờ:

```text
startA, startB, startC là số nguyên
startA, startB, startC thuộc {1, 2, 3}
startA < startB
startB != startC
```

Ở đây, `startA`, `startB`, `startC` là biến; `{1, 2, 3}` là miền giá trị; hai điều kiện cuối là ràng buộc. Solver có thể tìm một phép gán như `startA = 1`, `startB = 2`, `startC = 1`. Nếu công việc B và C không được trùng giờ, nghiệm này không hợp lệ và điều kiện tương ứng phải được mô hình hóa.

Ràng buộc mô tả điều gì phải đúng, không nhất thiết chỉ ra thứ tự cập nhật từng biến. Solver có thể suy luận từ nhiều ràng buộc cùng lúc, thay đổi thứ tự xử lý hoặc quay lui khi một lựa chọn dẫn đến mâu thuẫn.

## 2. Phạm vi của một ràng buộc

Phạm vi (*scope*) của ràng buộc là tập biến mà ràng buộc đó tham chiếu. Có thể phân loại theo số biến tham gia:

| Loại | Phạm vi | Ví dụ |
|---|---|---|
| Đơn biến (*unary*) | Một biến | `age >= 18`, `color ∈ {red, blue}` |
| Hai biến (*binary*) | Hai biến | `startA < startB`, `x != y` |
| Nhiều biến (*n-ary*) | Ba biến trở lên | `x + y + z = 10`, `allDifferent(x, y, z)` |

Một ràng buộc đơn biến thường thu hẹp trực tiếp miền của một biến. Ràng buộc hai biến liên kết lựa chọn của hai biến. Ràng buộc nhiều biến biểu diễn điều kiện trên một tổ hợp lớn hơn; nếu tách thành nhiều điều kiện nhỏ, có thể phải thêm biến trung gian hoặc chấp nhận việc solver suy luận kém mạnh hơn.

Ví dụ:

```text
x thuộc {1, 2, 3, 4, 5}          # miền của một biến
x >= 3                           # ràng buộc đơn biến
x < y                            # ràng buộc hai biến
x + y + z = 12                   # ràng buộc ba biến
```

Sau khi áp dụng `x >= 3`, miền của `x` chỉ còn `{3, 4, 5}`. Điều kiện `x < y` có thể tiếp tục loại những giá trị không có giá trị hỗ trợ trong miền của `y`. Điều kiện tổng ba biến lại liên kết cả ba miền với nhau.

## 3. Ràng buộc cục bộ và ràng buộc toàn cục

Trong mô hình ràng buộc, thuật ngữ “cục bộ” và “toàn cục” có thể được dùng theo hai cách gần nhau nhưng không hoàn toàn đồng nhất. Cần phân biệt **phạm vi của ràng buộc trong mô hình** với **global constraint như một dạng toán tử chuyên biệt của solver**.

### 3.1. Ràng buộc cục bộ

Ràng buộc cục bộ thường chỉ liên quan đến một biến hoặc một nhóm nhỏ biến. Nó mô tả một điều kiện cụ thể, chẳng hạn:

- Một nhân viên phải có chứng chỉ để được xếp vào ca trực.
- Thời điểm bắt đầu của công việc A phải trước công việc B.
- Hai công việc dùng chung máy không được chạy đồng thời.
- Số lượng sản phẩm trong một đơn hàng phải lớn hơn 0.

Ví dụ với hai biến:

```text
startA thuộc {1, 2, 3, 4}
startB thuộc {1, 2, 3, 4}
startA < startB
```

Ràng buộc `startA < startB` chỉ liên kết hai biến. Solver có thể loại giá trị 4 khỏi miền `startA`, vì không có giá trị `startB` nào lớn hơn 4. Nếu miền của `startA` chỉ còn `{3, 4}`, miền của `startB` có thể bị thu hẹp thành `{4}`.

### 3.2. Ràng buộc toàn cục theo phạm vi mô hình

Trong cách nói thông thường, một điều kiện được gọi là toàn cục khi nó liên kết nhiều biến hoặc đặt giới hạn lên cả cấu hình. Ví dụ:

```text
x1 + x2 + x3 + x4 = 20
```

hoặc:

```text
Tổng số nhân viên trong mỗi ca >= 3
```

Những điều kiện này có thể phụ thuộc vào nhiều phần của mô hình. Một lựa chọn ở biến này có thể ảnh hưởng đến miền của nhiều biến khác thông qua các ràng buộc chung.

### 3.3. Global constraint như một toán tử chuyên biệt

Trong tài liệu constraint programming, **global constraint** còn là tên gọi cho một ràng buộc có cấu trúc đã biết và được solver hỗ trợ bằng thuật toán suy luận chuyên biệt. Ví dụ:

- `allDifferent(X1, ..., Xn)`: mọi biến phải nhận giá trị khác nhau.
- `cumulative(...)`: các công việc dùng tài nguyên có giới hạn không được vượt quá năng lực tại bất kỳ thời điểm nào.
- `noOverlap(...)`: các khoảng thời gian hoặc hình chữ nhật không được chồng lấn theo định nghĩa của bài toán.
- `element(index, values, result)`: giá trị `result` bằng phần tử được chọn bởi `index` trong một mảng.
- `circuit(...)`: các cung được chọn tạo thành một chu trình duy nhất theo mô hình được định nghĩa.
- `regular(sequence, automaton)`: chuỗi giá trị phải được chấp nhận bởi một automaton hữu hạn.

Global constraint thường có phạm vi nhiều biến và được cài đặt để khai thác cấu trúc của toàn bộ quan hệ. Không phải mọi điều kiện có nhiều biến đều tự động là global constraint chuyên biệt; một biểu thức tổng số học cũng có thể chỉ được solver xử lý như một ràng buộc tuyến tính thông thường.

## 4. Các dạng quan hệ giữa các biến

Ràng buộc xác định những tổ hợp giá trị được phép. Có một số dạng quan hệ thường gặp.

### 4.1. Quan hệ bằng và khác

```text
x = y
x != y
```

Quan hệ bằng buộc hai biến có cùng giá trị. Quan hệ khác buộc chúng không nhận cùng giá trị. Ví dụ, hai nhân viên không được phụ trách cùng một vị trí trong một ca có thể được mô hình bằng `workerA != workerB`, nếu biến đại diện cho mã nhân viên.

### 4.2. Quan hệ thứ tự

```text
startA < startB
finishA <= startB
priorityA >= priorityB
```

Quan hệ thứ tự thường mô tả trước-sau, phụ thuộc hoặc mức ưu tiên. Trong lập lịch, `finishA <= startB` biểu diễn công việc B chỉ bắt đầu sau khi A hoàn tất.

### 4.3. Quan hệ số học

```text
x + y = 10
2*x + 3*y <= budget
total = price * quantity
```

Các quan hệ này mô tả tổng, hiệu, tỷ lệ hoặc giới hạn tài nguyên. Solver có thể dùng các kỹ thuật đại số, lan truyền tuyến tính hoặc giải hệ phương trình tùy miền giá trị và loại ràng buộc.

### 4.4. Quan hệ thành viên và bảng cho phép

```text
colorA thuộc {red, green, blue}
```

Hoặc xác định những bộ giá trị được phép:

```text
(shift, qualification) thuộc {
    (morning, basic),
    (evening, advanced),
    (night, advanced)
}
```

Ràng buộc bảng (*table constraint*) hữu ích khi quan hệ giữa các biến không dễ diễn tả bằng một công thức ngắn, nhưng ta có thể liệt kê các tổ hợp hợp lệ.

### 4.5. Quan hệ logic: AND, OR, NOT và implication

```text
(x >= 5) AND (y <= 10)
(mode = A) OR (mode = B)
(isManager = true) IMPLIES (hasApproval = true)
NOT (roomA = roomB AND timeA = timeB)
```

Quan hệ logic giúp kết hợp các điều kiện thành quy tắc nghiệp vụ. Phép kéo theo (A \Rightarrow B) có nghĩa nếu A đúng thì B phải đúng; nếu A sai thì B có thể đúng hoặc sai tùy các ràng buộc khác.

Một số solver hỗ trợ **reification**, tức gắn một biến Boolean với trạng thái đúng/sai của một ràng buộc. Ví dụ `b ↔ (x < y)` nghĩa `b` bằng true khi và chỉ khi `x < y`. Điều này cho phép đưa kết quả của một điều kiện vào các ràng buộc khác.

## 5. Ví dụ: tô màu đồ thị bằng ràng buộc cục bộ

Giả sử cần tô màu các vùng sao cho hai vùng có chung biên không được cùng màu. Mỗi vùng là một biến; miền của mỗi biến là tập màu được phép.

```text
colorA, colorB, colorC, colorD thuộc {red, green, blue}

colorA != colorB
colorA != colorC
colorB != colorC
colorB != colorD
colorC != colorD
```

Mỗi điều kiện `!=` là ràng buộc hai biến. Toàn bộ tập ràng buộc tạo thành mạng liên kết giữa các vùng. Một lựa chọn màu cho `colorA` có thể làm giảm lựa chọn của `colorB` và `colorC`; các lựa chọn đó tiếp tục ảnh hưởng đến `colorD`.

Ví dụ này cho thấy một bài toán có thể gồm nhiều ràng buộc cục bộ nhưng hiệu ứng kết hợp của chúng ảnh hưởng đến toàn bộ mô hình. Không cần viết một quy trình tô màu theo từng bước; ta chỉ cần khai báo màu được phép và các cặp không được trùng màu.

## 6. Ví dụ: allDifferent và sức mạnh của global constraint

Trong bài toán phân công, giả sử bốn công việc cần bốn người khác nhau:

```text
workerA, workerB, workerC, workerD thuộc {1, 2, 3, 4}
allDifferent(workerA, workerB, workerC, workerD)
```

`allDifferent` nói rằng mọi biến trong danh sách phải nhận giá trị đôi một khác nhau. Có thể diễn đạt logic tương đương bằng các ràng buộc nhị phân:

```text
workerA != workerB
workerA != workerC
workerA != workerD
workerB != workerC
workerB != workerD
workerC != workerD
```

Về tập nghiệm, hai cách diễn đạt này tương đương trong ví dụ đơn giản. Nhưng cách solver suy luận có thể khác. Global constraint `allDifferent` có thể dùng thuật toán dựa trên matching để phát hiện một tập biến đang cùng cạnh tranh cho một tập giá trị hạn chế, từ đó loại giá trị không thể tham gia nghiệm.

Ví dụ:

```text
x1 thuộc {1, 2}
x2 thuộc {1, 2}
x3 thuộc {1, 2, 3}
allDifferent(x1, x2, x3)
```

Hai biến `x1` và `x2` buộc phải dùng hai giá trị 1 và 2 theo một thứ tự nào đó. Vì vậy, `x3` chỉ có thể nhận 3. Một bộ lan truyền mạnh cho `allDifferent` có thể suy ra ngay điều này. Nếu chỉ dùng lan truyền cung riêng lẻ trên từng bất đẳng thức nhị phân, mỗi giá trị của `x3` có thể vẫn có một giá trị hỗ trợ trong từng biến khác xét riêng, nên solver có thể chưa loại được 1 và 2.

Đây là lý do nên dùng global constraint có sẵn khi nó phù hợp với ý nghĩa bài toán. Tách một quan hệ thành nhiều ràng buộc nhỏ có thể giữ nguyên tập nghiệm nhưng làm mất thông tin cấu trúc mà thuật toán chuyên biệt có thể khai thác.

## 7. Ví dụ: tổng và giới hạn tài nguyên

Một nhóm có bốn nhân viên, mỗi người được phân công số giờ trong khoảng 0 đến 8. Tổng số giờ cần đúng 24:

```text
h1, h2, h3, h4 thuộc {0, 1, ..., 8}
h1 + h2 + h3 + h4 = 24
```

Đây là ràng buộc tổng nhiều biến. Nếu `h1 = 8`, miền còn lại phải có tổng bằng 16. Nếu `h2` cũng bằng 8, hai biến còn lại phải cộng thành 8. Solver có thể thu hẹp miền dựa trên giới hạn tổng nhỏ nhất và lớn nhất.

Nếu mỗi ca cần ít nhất hai nhân viên:

```text
count(assignedToShift1) >= 2
count(assignedToShift2) >= 2
```

Đây là ràng buộc cardinality. Nếu solver có global constraint chuyên biệt cho số lượng phần tử thỏa điều kiện, nó có thể suy luận tốt hơn việc tự tạo một chuỗi biểu thức Boolean và cộng thủ công.

Trong lập lịch có thời lượng, `cumulative` thường biểu diễn nhiều công việc có thời điểm bắt đầu, thời lượng và mức tiêu thụ tài nguyên. Tổng mức tiêu thụ tại mọi thời điểm không được vượt quá sức chứa:

```text
cumulative(
    tasks = [taskA, taskB, taskC],
    capacity = 2
)
```

Nếu mỗi công việc chiếm một máy, `capacity = 2` cho phép tối đa hai công việc chạy đồng thời. Đây là quan hệ toàn cục theo thời gian; kiểm tra từng cặp công việc có thể dài và không tận dụng hết cấu trúc tài nguyên chung.

## 8. Mạng ràng buộc và mức độ liên kết giữa biến

Một CSP có thể được hình dung như mạng ràng buộc (*constraint network*):

- Nút biểu diễn biến.
- Cạnh biểu diễn ràng buộc hai biến.
- Siêu cạnh (*hyperedge*) biểu diễn ràng buộc có phạm vi ba biến trở lên.

Mức độ liên kết của mạng ảnh hưởng đến cách solver có thể phân rã bài toán và chọn thứ tự gán biến. Một mô hình có các nhóm biến gần như độc lập có thể dễ giải hơn một mô hình mà mọi biến đều liên kết với nhau.

```mermaid
flowchart TD
    X1[Biến X1] --- C1((X1 != X2))
    X2[Biến X2] --- C1
    X2 --- C2((X2 < X3))
    X3[Biến X3] --- C2
    X1 --- C3((X1 + X3 <= 10))
    X3 --- C3
    X1 --- C4{{allDifferent X1, X2, X3}}
    X2 --- C4
    X3 --- C4
```

Sơ đồ cho thấy một biến có thể tham gia nhiều ràng buộc. Khi miền của `X1` thay đổi, thông tin có thể lan truyền qua `C1`, `C3` và `C4` để ảnh hưởng đến các biến khác.

## 9. Lan truyền ràng buộc: loại giá trị không thể tham gia nghiệm

Solver thường cố gắng thu hẹp miền biến trước hoặc trong khi tìm kiếm. Quá trình này gọi là lan truyền ràng buộc (*constraint propagation*).

Ví dụ:

```text
x thuộc {1, 2, 3, 4, 5}
y thuộc {1, 2, 3, 4, 5}
x < y
y <= 3
```

Từ `y <= 3`, miền của `y` còn `{1, 2, 3}`. Do `x < y`, `x` không thể là 3, 4 hoặc 5; miền của `x` còn `{1, 2}`. Giá trị `y = 1` cũng không thể có hỗ trợ từ `x` vì không có giá trị `x` nhỏ hơn 1; miền `y` tiếp tục còn `{2, 3}`.

Các bước lan truyền có thể kích hoạt lẫn nhau. Khi một miền thay đổi, solver đưa những ràng buộc liên quan vào hàng đợi để kiểm tra lại. Quá trình tiếp tục đến khi không còn giá trị nào bị loại hoặc phát hiện một miền rỗng.

### 9.1. Node consistency

Node consistency yêu cầu mỗi giá trị trong miền của một biến thỏa các ràng buộc đơn biến liên quan đến biến đó. Ví dụ `x >= 3` loại các giá trị nhỏ hơn 3 khỏi miền `x`.

### 9.2. Arc consistency

Với ràng buộc hai biến `C(X, Y)`, arc consistency theo hướng X yêu cầu mỗi giá trị trong miền X có ít nhất một giá trị hỗ trợ trong miền Y để cặp đó thỏa ràng buộc. Nếu không có hỗ trợ, giá trị đó bị loại.

Với `x < y`, nếu miền `x` là `{1, 2, 3}` và miền `y` là `{2, 3}`, giá trị `x = 3` không có giá trị `y` nào lớn hơn, nên bị loại. Giá trị `y = 2` vẫn có hỗ trợ `x = 1`.

Arc consistency không đồng nghĩa đã tìm ra nghiệm. Nó chỉ bảo đảm một mức nhất quán cục bộ đối với từng cặp biến và ràng buộc. Một mô hình có thể đạt arc consistency nhưng vẫn vô nghiệm do mâu thuẫn kết hợp trên nhiều biến.

### 9.3. Generalized arc consistency

Với ràng buộc nhiều biến, generalized arc consistency (GAC) yêu cầu mỗi giá trị của mỗi biến trong phạm vi ràng buộc có ít nhất một bộ giá trị hỗ trợ cho tất cả biến còn lại sao cho ràng buộc đúng. Thuật toán lan truyền mạnh hơn có thể loại nhiều giá trị hơn, nhưng thường tốn chi phí tính toán hơn.

Mức lan truyền mà solver hỗ trợ phụ thuộc vào loại ràng buộc và thuật toán. Global constraint chuyên biệt thường được thiết kế để đạt mức suy luận mạnh hơn so với việc chỉ xử lý từng điều kiện nhị phân riêng rẽ.

## 10. Kết hợp ràng buộc cục bộ và toàn cục trong một bài toán

Xét bài toán phân công ba ca cho ba nhân viên. Mỗi người có một ca; mỗi ca cần đúng một người; một số người không thể làm ca đêm; và nhân viên có chứng chỉ mới được phụ trách ca đặc biệt.

```text
shiftA, shiftB, shiftC thuộc {morning, evening, night}

allDifferent(shiftA, shiftB, shiftC)
shiftA != night
shiftC != night
shiftB = evening IMPLIES hasCertificateB = true
```

`allDifferent` là ràng buộc toàn cục trên ba biến ca. `shiftA != night` và `shiftC != night` là các ràng buộc cục bộ. Quan hệ kéo theo gắn điều kiện về chứng chỉ với lựa chọn ca của nhân viên B.

Các ràng buộc cục bộ có thể thu hẹp miền trước: `shiftA` và `shiftC` chỉ còn `morning` hoặc `evening`. Khi kết hợp `allDifferent`, solver có thể suy luận `shiftB` phải nhận `night` nếu mỗi người cần một ca khác nhau. Nhưng điều kiện chứng chỉ của B không được mô hình hóa đúng nếu biến `hasCertificateB` không phản ánh dữ liệu thực tế. Kết quả solver chỉ đúng trong phạm vi mô hình được cung cấp.

## 11. Mô hình hóa ràng buộc đúng và đủ

Solver không tự hiểu ý nghĩa nghiệp vụ ẩn sau tên biến. Nếu thiếu một điều kiện, solver có thể trả về một nghiệm hợp lệ về mặt toán học nhưng không hợp lệ trong thực tế.

Ví dụ, yêu cầu “mỗi nhân viên chỉ được nhận một ca” phải được biểu diễn bằng ràng buộc phù hợp. Nếu chỉ khai báo mỗi biến ca nhận một nhân viên mà không ràng buộc nhân viên không bị phân công trùng, solver có thể gán cùng một người cho nhiều ca.

Một số lỗi mô hình thường gặp:

- **Thiếu ràng buộc:** nghiệm thỏa mô hình nhưng vi phạm quy tắc nghiệp vụ chưa được khai báo.
- **Ràng buộc quá chặt:** một điều kiện bị viết mạnh hơn yêu cầu thực tế, làm mất nghiệm hợp lệ.
- **Miền sai:** bỏ sót giá trị hợp lệ hoặc cho phép giá trị không thể xảy ra.
- **Sai đơn vị:** trộn phút với giờ, tiền nguyên với tiền lẻ hoặc thời điểm với khoảng thời lượng.
- **Sai dấu biên:** dùng `<` thay vì `<=`, hoặc ngược lại.
- **Sai quan hệ điều kiện:** dùng AND khi nghiệp vụ yêu cầu OR, hoặc viết implication theo chiều ngược.
- **Nhầm quan hệ tự thân:** không xác định rõ một nút có thể liên hệ với chính nó hay không.
- **Phân rã global constraint quá sớm:** thay ràng buộc chuyên biệt bằng nhiều điều kiện nhỏ làm solver mất cơ hội suy luận mạnh.

Nên viết lại mỗi yêu cầu nghiệp vụ thành một mệnh đề có thể kiểm tra, xác định biến và miền liên quan, rồi mới chuyển thành ràng buộc. Với các quy tắc quan trọng, hãy lưu lại diễn giải bằng ngôn ngữ tự nhiên để reviewer có thể đối chiếu.

## 12. Ràng buộc trong solver và ràng buộc dữ liệu trong cơ sở dữ liệu

Ràng buộc trong CSP và ràng buộc toàn vẹn dữ liệu trong SQL có điểm chung: đều mô tả điều kiện phải đúng. Tuy nhiên, vai trò của chúng khác nhau.

| Khía cạnh | CSP / constraint solver | SQL database constraints |
|---|---|---|
| Mục tiêu | Tìm phép gán thỏa nhiều điều kiện | Bảo vệ tính hợp lệ của dữ liệu được lưu |
| Biến | Các biến quyết định cần tìm | Cột và hàng dữ liệu |
| Ví dụ | `allDifferent`, tổng tài nguyên, lịch không chồng lấn | `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK` |
| Kết quả | Một hoặc nhiều nghiệm, hoặc chứng minh vô nghiệm | Chấp nhận hoặc từ chối thao tác ghi vi phạm ràng buộc |
| Lan truyền/tìm kiếm | Solver thu hẹp miền và tìm nghiệm | DBMS kiểm tra ràng buộc khi thực hiện thao tác dữ liệu |

Ví dụ `UNIQUE(email)` trong SQL bảo đảm dữ liệu lưu không có hai hàng vi phạm tính duy nhất theo quy tắc hệ quản trị. Nó không tự tìm cách gán email thay thế cho người dùng. Solver có thể dùng một ràng buộc tương tự để tìm cách phân công giá trị duy nhất cho nhiều biến.

Hai loại ràng buộc có thể phối hợp: solver tìm lịch làm việc hợp lệ, ứng dụng lưu lịch vào cơ sở dữ liệu, còn các khóa và constraint SQL bảo vệ bất biến dữ liệu khi có cập nhật đồng thời. Kết quả solver không thay thế việc kiểm tra toàn vẹn ở nơi lưu trữ.

## 13. Kiểm thử mô hình ràng buộc

Kiểm thử không chỉ xác nhận solver có trả về một nghiệm. Cần xác minh nghiệm đúng với yêu cầu, mô hình có đủ điều kiện và solver xử lý đúng trường hợp không có nghiệm hoặc có nhiều nghiệm.

Các trường hợp nên kiểm tra:

1. **Trường hợp khả thi:** có ít nhất một phép gán thỏa mọi ràng buộc.
2. **Trường hợp vô nghiệm:** tạo mâu thuẫn có chủ đích, ví dụ `x < 2` và `x > 5` với miền số nguyên hữu hạn.
3. **Nhiều nghiệm:** xác nhận solver không bị hiểu nhầm rằng nghiệm đầu tiên là nghiệm duy nhất.
4. **Miền rỗng:** phát hiện ngay khi một biến không còn giá trị hợp lệ.
5. **Giá trị biên:** kiểm tra đúng tại giới hạn trên/dưới và các điều kiện bằng nhau.
6. **Ràng buộc global:** kiểm tra trường hợp `allDifferent`, tổng hoặc tài nguyên có tương tác giữa nhiều biến.
7. **Dữ liệu thiếu hoặc không hợp lệ:** bảo đảm mô hình không tự gán ý nghĩa cho dữ liệu chưa được xác định.
8. **Tính độc lập:** xác minh kết quả vẫn đúng khi thay đổi thứ tự khai báo ràng buộc hoặc cách solver duyệt biến, trong phạm vi hợp đồng cho phép.

Với mỗi nghiệm trả về, có thể dùng một hàm kiểm tra độc lập để đánh giá lại tất cả điều kiện trên phép gán cuối cùng. Cách này giúp phát hiện lỗi trong mô hình hóa hoặc lỗi chuyển đổi giữa dữ liệu đầu vào và solver.

## 14. Checklist khi thiết kế ràng buộc

1. Những biến nào cần xác định và miền hợp lệ của từng biến là gì?
2. Mỗi điều kiện liên quan đến một biến, hai biến hay nhiều biến?
3. Quan hệ giữa biến là bằng, khác, thứ tự, số học, logic hay bảng cho phép?
4. Có global constraint chuyên biệt nào diễn đạt trực tiếp nghiệp vụ không?
5. Việc tách một global constraint thành ràng buộc nhỏ có làm suy yếu lan truyền không?
6. Các nhóm biến có độc lập tương đối hay liên kết thành một mạng dày?
7. Có thể loại giá trị không hợp lệ bằng node, arc hoặc generalized arc consistency không?
8. Ràng buộc có đúng chiều, đúng dấu biên và đúng đơn vị không?
9. Có điều kiện nào bị thiếu hoặc vô tình làm mô hình quá chặt không?
10. Nghiệm được kiểm tra lại độc lập và các trường hợp vô nghiệm/nhiều nghiệm đã được thử chưa?

Ràng buộc cục bộ mô tả những điều kiện trên một hoặc một nhóm nhỏ biến; ràng buộc toàn cục có thể liên kết nhiều biến và khai thác cấu trúc của cả nhóm. Khi mô hình hóa đúng phạm vi, miền giá trị và quan hệ giữa các biến, solver có thể lan truyền thông tin, loại lựa chọn không thể tham gia nghiệm và tìm một cấu hình thỏa toàn bộ yêu cầu. Chất lượng lời giải phụ thuộc trực tiếp vào chất lượng mô hình: mọi điều kiện nghiệp vụ quan trọng phải được diễn đạt rõ và có thể kiểm chứng.
