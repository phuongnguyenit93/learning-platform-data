# Tính vài vòng worklist đến điểm cố định trên CFG

## Mục tiêu thực hành

Phân tích tĩnh thường truyền thông tin qua các basic block của **Control Flow Graph (CFG)**. Một block có thể nhận dữ liệu từ nhiều predecessor; nếu có vòng lặp, thông tin từ cuối vòng quay lại đầu vòng. Vì thế analyzer cần lặp việc tính trạng thái IN và OUT cho các node cho đến khi không còn trạng thái nào thay đổi.

Kỹ thuật phổ biến là **worklist algorithm**: giữ một hàng đợi những node cần tính lại, lấy từng node ra, tính transfer function, rồi đưa các successor vào hàng đợi nếu OUT của node thay đổi. Khi hàng đợi rỗng và mọi phương trình dataflow đều ổn định, ta đạt **fixed point**.

Bài thực hành này thuộc chương **Thực hành tổng hợp** của module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Ta sẽ tự tính một bài **reaching definitions** trên CFG có vòng lặp, ghi từng lần lấy node khỏi worklist, cập nhật tập IN/OUT, và kiểm tra vì sao kết quả cuối là điểm cố định. Đây là một bài toán nhỏ nhưng thể hiện đúng cơ chế mà nhiều phân tích luồng dữ liệu trên source và bytecode sử dụng.

Sau bài học, bạn có thể:

1. Đọc CFG, xác định predecessor, successor và back edge.
2. Xác định miền dữ liệu, lattice, join operator và boundary condition.
3. Viết phương trình IN/OUT và GEN/KILL cho reaching definitions.
4. Tính từng vòng worklist mà không cập nhật nhầm thứ tự hoặc bỏ quên successor.
5. Xác định điều kiện dừng và kiểm tra kết quả đã là fixed point.
6. Giải thích vì sao thứ tự worklist ảnh hưởng số lần lặp nhưng không đổi nghiệm cố định trong điều kiện thích hợp.
7. Liên hệ phép tính với nullness, constant propagation, taint analysis và analyzer Java thực tế.

## 1. Bài toán: định nghĩa nào có thể đến một câu lệnh?

**Reaching definitions** trả lời câu hỏi:

> Tại một điểm trong chương trình, những phép gán nào có thể là phép gán gần nhất cho một biến trên ít nhất một đường đi tới điểm đó?

Ví dụ:

```java
int value = 10;       // d1
if (condition) {
    value = 20;       // d2
}
use(value);
```

Tại lệnh use, cả d1 và d2 có thể reaching:

- Nếu condition là false, d1 là định nghĩa gần nhất.
- Nếu condition là true, d2 là định nghĩa gần nhất.

Đây là **may analysis**: một định nghĩa được giữ lại nếu nó có thể đến từ ít nhất một predecessor. Khi nhiều đường hợp lại, ta dùng phép hợp tập (union) làm join.

Reaching definitions không tính giá trị cụ thể của biến. Nó cũng không chứng minh mọi đường đi đều khả thi. Nó chỉ truyền danh tính các phép gán qua CFG theo transfer function đã chọn.

## 2. Chương trình Java dùng trong bài

Ta xét một method có vòng lặp:

```java
void calculate() {
    int x = 0;                 // d1
    int y = 0;                 // d2

    while (shouldContinue()) {
        x = x + y;             // d3
        y = y + 1;             // d4
    }

    consume(x, y);             // use
}
```

Giả định shouldContinue() có thể trả true hoặc false ở mỗi lần kiểm tra và không sửa x, y. Vòng lặp có thể chạy zero lần hoặc nhiều lần. Method consume chỉ đọc hai biến.

Ta không phân tích giá trị của điều kiện hoặc constant propagation trong bài này. Mục tiêu chỉ là xác định những definition nào có thể reaching mỗi node.

### 2.1. Đặt tên các node

| Node | Nội dung | GEN | KILL |
| --- | --- | --- | --- |
| N1 | x = 0 (d1) | {d1} | {d3} |
| N2 | y = 0 (d2) | {d2} | {d4} |
| N3 | Kiểm tra shouldContinue() | ∅ | ∅ |
| N4 | x = x + y (d3) | {d3} | {d1} |
| N5 | y = y + 1 (d4) | {d4} | {d2} |
| N6 | consume(x, y) | ∅ | ∅ |

Universe của các definition:

\[
D = \{d1,d2,d3,d4\}
\]

Trong đó:

- d1 định nghĩa x tại đầu method.
- d2 định nghĩa y tại đầu method.
- d3 định nghĩa lại x trong loop body.
- d4 định nghĩa lại y trong loop body.

KILL của một definition gồm các definition khác của **cùng biến** trong toàn chương trình. Ví dụ d3 ghi x, nên nó kill d1, cũng ghi x; nó không kill d2 hoặc d4, vì hai definition đó ghi y.

### 2.2. CFG

<text color="secondary" size="sm">Mũi tên từ N5 quay về N3 là back edge của vòng lặp.</text>

```mermaid
flowchart TD
    N1["N1: d1 — x = 0"] --> N2["N2: d2 — y = 0"]
    N2 --> N3{"N3: shouldContinue()?"}
    N3 -- "true" --> N4["N4: d3 — x = x + y"]
    N4 --> N5["N5: d4 — y = y + 1"]
    N5 --> N3
    N3 -- "false" --> N6["N6: consume(x, y)"]
    N6 --> EXIT["Exit"]
```

Predecessor và successor:

| Node | Pred | Succ |
| --- | --- | --- |
| N1 | ∅ (entry) | {N2} |
| N2 | {N1} | {N3} |
| N3 | {N2, N5} | {N4, N6} |
| N4 | {N3} | {N5} |
| N5 | {N4} | {N3} |
| N6 | {N3} | ∅ |

Điểm quan trọng: N3 có **hai predecessor**. Khi tính IN[N3], phải hợp kết quả của cả N2 (đường vào vòng lần đầu) và N5 (đường quay lại từ loop body).

## 3. Miền dữ liệu và lattice

Với reaching definitions, abstract value tại mỗi node là một tập con của D.

### 3.1. Domain

\[
L = \mathcal{P}(D)
\]

Với bốn definition, domain có \(2^4 = 16\) tập có thể có, từ tập rỗng đến toàn bộ D.

### 3.2. Thứ tự và join

Thứ tự lattice là quan hệ tập con:

\[
A \sqsubseteq B \iff A \subseteq B
\]

Join là phép hợp:

\[
A \sqcup B = A \cup B
\]

Bottom là tập rỗng:

\[
\bot = \varnothing
\]

Top là toàn bộ universe:

\[
\top = D = \{d1,d2,d3,d4\}
\]

Đây là may analysis: càng có nhiều definition có thể reaching, tập trừu tượng càng lớn.

### 3.3. Boundary condition

N1 là entry node và không có predecessor. Ta đặt:

\[
IN[N1] = \varnothing
\]

Mọi IN và OUT ban đầu đều là tập rỗng. Worklist bắt đầu với entry:

```text
IN[N1..N6]  = ∅
OUT[N1..N6] = ∅
Worklist    = [N1]
```

Khởi tạo từ entry sẽ truyền trạng thái tới các node reachable. Nếu CFG có nhiều entry point, cần đưa tất cả entry vào worklist hoặc thêm một synthetic entry node nối tới chúng.

## 4. Phương trình dataflow

Đây là **forward analysis**: thông tin đi theo chiều cạnh của CFG từ entry về exit.

### 4.1. Phương trình IN

Với node có predecessor:

\[
IN[n] = \bigcup_{p \in Pred(n)} OUT[p]
\]

Riêng entry N1 dùng boundary condition IN[N1] = ∅.

### 4.2. Phương trình OUT

Transfer function của mỗi node:

\[
OUT[n] = GEN[n] \cup (IN[n] \setminus KILL[n])
\]

Đọc theo thứ tự:

1. Lấy các definition có thể đến trước node.
2. Loại definition bị phép gán tại node ghi đè.
3. Thêm definition được sinh ra tại node.

Ví dụ ở N4:

\[
OUT[N4] = \{d3\} \cup (IN[N4] \setminus \{d1\})
\]

Vì N4 gán x, definition cũ d1 của x bị kill; d3 trở thành definition mới của x.

### 4.3. Tính chất cần giữ

- Phải hợp OUT của **mọi** predecessor.
- GEN và KILL được xác định từ statement/node, không thay đổi theo vòng lặp.
- Khi OUT[n] thay đổi, các successor của n có thể cần tính lại.
- Khi OUT[n] không đổi, không cần đưa successor vào worklist vì đầu vào của chúng không thay đổi do node này.

## 5. Thuật toán worklist

Pseudocode:

```text
for each node n:
    IN[n]  = {}
    OUT[n] = {}

worklist = [ENTRY]

while worklist is not empty:
    n = remove_one(worklist)

    newIN = union(OUT[p] for p in predecessors(n))
    if n is ENTRY:
        newIN = {}

    newOUT = GEN[n] union (newIN minus KILL[n])

    if newIN != IN[n] or newOUT != OUT[n]:
        IN[n] = newIN
        OUT[n] = newOUT

        for each successor s of n:
            if s is not already in worklist:
                add s to worklist
```

Ta dùng FIFO queue và thứ tự successor của N3 là N4 trước N6. Một implementation có thể dùng stack, priority queue hoặc thứ tự khác; số lần xử lý trung gian có thể khác.

Trong ví dụ, ta chỉ enqueue successor khi IN hoặc OUT đổi. Với transfer function xác định và predecessor OUT không đổi, IN cũng không đổi; điều kiện trên viết rõ cả hai để dễ kiểm tra.

## 6. Tính từng lần lấy node khỏi worklist

Ký hiệu tập:

- 12 nghĩa là {d1,d2}.
- 23 nghĩa là {d2,d3}.
- 34 nghĩa là {d3,d4}.
- 234 nghĩa là {d2,d3,d4}.
- 1234 nghĩa là {d1,d2,d3,d4}.
- Dấu gạch ngang nghĩa là tập rỗng.

Các ký hiệu chỉ rút gọn cách viết; không phải phép trừ số.

### 6.1. Trạng thái ban đầu

```text
IN  = [-, -, -, -, -, -]
OUT = [-, -, -, -, -, -]
W   = [N1]
```

### 6.2. Bảng diễn tiến

| Bước | Node lấy ra | IN mới | Tính OUT | OUT mới | Worklist sau xử lý |
| ---: | --- | --- | --- | --- | --- |
| 1 | N1 | - | {d1} ∪ (- \ {d3}) | 1 | [N2] |
| 2 | N2 | 1 | {d2} ∪ (1 \ {d4}) | 12 | [N3] |
| 3 | N3 | 12 ∪ - | ∅ ∪ (12 \ ∅) | 12 | [N4,N6] |
| 4 | N4 | 12 | {d3} ∪ (12 \ {d1}) | 23 | [N6,N5] |
| 5 | N6 | 12 | ∅ ∪ (12 \ ∅) | 12 | [N5] |
| 6 | N5 | 23 | {d4} ∪ (23 \ {d2}) | 34 | [N3] |
| 7 | N3 | 12 ∪ 34 | ∅ ∪ (1234 \ ∅) | 1234 | [N4,N6] |
| 8 | N4 | 1234 | {d3} ∪ (1234 \ {d1}) | 234 | [N6,N5] |
| 9 | N6 | 1234 | ∅ ∪ (1234 \ ∅) | 1234 | [N5] |
| 10 | N5 | 234 | {d4} ∪ (234 \ {d2}) | 34 | [] |

Ta cùng đi qua các bước quan trọng để tránh nhầm lẫn.

### 6.3. Bước 1 — N1 tạo d1

N1 là entry:

\[
IN[N1] = \varnothing
\]

N1 thực hiện x = 0, do đó:

\[
OUT[N1] = \{d1\} \cup (\varnothing \setminus \{d3\})
        = \{d1\}
\]

OUT[N1] thay đổi từ rỗng thành {d1}. Enqueue successor N2.

Worklist:

```text
[N2]
```

### 6.4. Bước 2 — N2 tạo d2

N2 có predecessor N1:

\[
IN[N2] = OUT[N1] = \{d1\}
\]

N2 gán y, sinh d2 và kill definition cũ d4 của y:

\[
OUT[N2] = \{d2\} \cup (\{d1\} \setminus \{d4\})
        = \{d1,d2\}
\]

Enqueue N3.

```text
[N3]
```

### 6.5. Bước 3 — Lần đầu tính N3

N3 có hai predecessor N2 và N5:

\[
IN[N3] = OUT[N2] \cup OUT[N5]
\]

Lúc này N5 chưa được xử lý, nên OUT[N5] = ∅:

\[
IN[N3] = \{d1,d2\} \cup \varnothing
        = \{d1,d2\}
\]

N3 chỉ kiểm tra điều kiện, không định nghĩa biến:

\[
OUT[N3] = IN[N3] = \{d1,d2\}
\]

Enqueue hai successor theo thứ tự N4, N6:

```text
[N4, N6]
```

### 6.6. Bước 4 — N4 ghi đè definition của x

N4 nhận:

\[
IN[N4] = OUT[N3] = \{d1,d2\}
\]

Node thực hiện x = x + y. Nó sinh d3 và kill d1:

\[
OUT[N4] = \{d3\} \cup
          (\{d1,d2\} \setminus \{d1\})
        = \{d2,d3\}
\]

Enqueue N5. Vì N6 đang chờ, worklist là:

```text
[N6, N5]
```

### 6.7. Bước 5 — N6 nhận đường thoát ban đầu

N6 có predecessor N3:

\[
IN[N6] = OUT[N3] = \{d1,d2\}
\]

Node chỉ sử dụng biến, không sinh/kill definition:

\[
OUT[N6] = \{d1,d2\}
\]

Không có successor nên worklist không đổi:

```text
[N5]
```

d1 và d2 có thể đến N6 vì điều kiện vòng lặp có thể false ngay lần kiểm tra đầu tiên.

### 6.8. Bước 6 — N5 tạo d4 và phát hiện back edge

N5 nhận:

\[
IN[N5] = OUT[N4] = \{d2,d3\}
\]

Node thực hiện y = y + 1, sinh d4 và kill d2:

\[
OUT[N5] = \{d4\} \cup
          (\{d2,d3\} \setminus \{d2\})
        = \{d3,d4\}
\]

N5 có successor là N3. Đây là lần đầu OUT[N5] có dữ liệu, nên N3 phải được tính lại:

```text
[N3]
```

### 6.9. Bước 7 — N3 hợp cả đường vào và back edge

Đây là bước thể hiện vai trò của worklist rõ nhất.

N3 phải lấy dữ liệu từ cả:

- N2: đường đi vào vòng lần đầu, OUT[N2] = {d1,d2}.
- N5: đường quay lại từ loop body, OUT[N5] = {d3,d4}.

Do đó:

\[
IN[N3] = \{d1,d2\} \cup \{d3,d4\}
        = \{d1,d2,d3,d4\}
\]

N3 không có GEN/KILL:

\[
OUT[N3] = \{d1,d2,d3,d4\}
\]

OUT[N3] đã tăng so với lần trước, vì vậy cả N4 và N6 cần tính lại:

```text
[N4,N6]
```

### 6.10. Bước 8 — N4 tính lại với dữ liệu từ vòng trước

Lần này N4 nhận toàn bộ definitions:

\[
IN[N4] = \{d1,d2,d3,d4\}
\]

Nó vẫn kill d1 và sinh d3:

\[
OUT[N4] =
\{d3\} \cup
(\{d1,d2,d3,d4\} \setminus \{d1\})
= \{d2,d3,d4\}
\]

OUT[N4] thay đổi từ {d2,d3} thành {d2,d3,d4}. Enqueue N5; N6 vẫn đang chờ:

```text
[N6,N5]
```

Lưu ý d4 được giữ qua N4 vì N4 chỉ ghi x; nó không ghi y.

### 6.11. Bước 9 — N6 cập nhật lần cuối

N6 nhận:

\[
IN[N6] = OUT[N3] = \{d1,d2,d3,d4\}
\]

Node chỉ sử dụng biến nên:

\[
OUT[N6] = \{d1,d2,d3,d4\}
\]

Worklist còn:

```text
[N5]
```

### 6.12. Bước 10 — N5 không thay đổi

N5 nhận:

\[
IN[N5] = OUT[N4] = \{d2,d3,d4\}
\]

Áp dụng transfer:

\[
OUT[N5] =
\{d4\} \cup
(\{d2,d3,d4\} \setminus \{d2\})
= \{d3,d4\}
\]

Đây chính là OUT[N5] đã có ở bước 6. Không có thay đổi, vì vậy không enqueue N3. Worklist rỗng:

```text
[]
```

Thuật toán dừng.

## 7. Kết quả fixed point

Tập IN và OUT cuối cùng:

| Node | IN cuối | OUT cuối |
| --- | --- | --- |
| N1 | ∅ | {d1} |
| N2 | {d1} | {d1,d2} |
| N3 | {d1,d2,d3,d4} | {d1,d2,d3,d4} |
| N4 | {d1,d2,d3,d4} | {d2,d3,d4} |
| N5 | {d2,d3,d4} | {d3,d4} |
| N6 | {d1,d2,d3,d4} | {d1,d2,d3,d4} |

### 7.1. Diễn giải theo biến tại điểm sử dụng

Tại N6, lệnh consume(x, y):

| Biến | Definitions có thể reaching | Lý do |
| --- | --- | --- |
| x | d1, d3 | Có thể thoát trước vòng lặp hoặc sau ít nhất một lần chạy body |
| y | d2, d4 | Có thể thoát trước vòng lặp hoặc sau ít nhất một lần chạy body |

Tập IN[N6] chứa cả bốn definition vì nó là hợp của definitions cho cả hai biến. Khi diễn giải, luôn nhớ d1, d3 định nghĩa x; d2, d4 định nghĩa y.

### 7.2. Vì sao đây là fixed point?

Kiểm tra lại phương trình tại các node:

- N1: IN = ∅, OUT = {d1} đúng boundary và transfer.
- N2: IN = OUT[N1] = {d1}, OUT = {d1,d2}.
- N3: IN = OUT[N2] ∪ OUT[N5] = {d1,d2} ∪ {d3,d4} = D, OUT = D.
- N4: IN = OUT[N3] = D, OUT = {d3} ∪ (D \ {d1}) = {d2,d3,d4}.
- N5: IN = OUT[N4] = {d2,d3,d4}, OUT = {d4} ∪ (IN \ {d2}) = {d3,d4}.
- N6: IN = OUT[N3] = D, OUT = D.

Mọi phương trình đều được thỏa mãn. Không còn node nào cần tính lại, nên trạng thái là fixed point của hệ phương trình dataflow này.

## 8. Vì sao phải chạy lại node khi predecessor đổi?

Một lỗi triển khai thường gặp là chỉ tính mỗi node đúng một lần theo thứ tự source. Trong CFG có vòng lặp, thứ tự đó không bảo đảm predecessor đã có trạng thái cuối.

Ở ví dụ:

- Lần đầu N3 được tính, OUT[N5] còn rỗng.
- Sau đó N5 sinh d4.
- Back edge N5 → N3 làm IN[N3] thay đổi.
- N3 thay đổi OUT, kéo theo N4 và N6 thay đổi.
- N4 thay đổi OUT, nên N5 cần được kiểm tra lại.

Nếu không enqueue successor sau khi OUT đổi, analyzer sẽ giữ kết quả cũ:

```text
IN[N3] = {d1,d2}
OUT[N3] = {d1,d2}
IN[N6] = {d1,d2}
```

Kết quả đó bỏ mất d3, d4 từ các vòng lặp và không thỏa phương trình tại N3.

**Worklist không chỉ là cách sắp xếp phép tính. Nó là cơ chế bảo đảm mọi phụ thuộc bị ảnh hưởng đều được tính lại.**

## 9. Kiểm tra tính đơn điệu và điều kiện dừng

### 9.1. Transfer function đơn điệu

Với reaching definitions:

\[
f_n(X) = GEN[n] \cup (X \setminus KILL[n])
\]

Nếu:

\[
A \subseteq B
\]

thì:

\[
f_n(A) \subseteq f_n(B)
\]

Vì loại cùng một tập KILL khỏi hai tập theo quan hệ bao hàm vẫn giữ quan hệ bao hàm, rồi hợp cùng GEN cố định.

Join bằng union cũng đơn điệu. Vì vậy các lần cập nhật từ bottom trong bài toán may analysis này chỉ thêm thông tin, không làm mất thông tin đã được hợp lệ truyền tới node.

### 9.2. Lattice hữu hạn

Universe chỉ có bốn definitions, nên mỗi OUT[n] là một trong 16 tập con. Với CFG hữu hạn và transfer monotone, thuật toán lặp sẽ hội tụ sau hữu hạn lần tăng thông tin.

Trong bài này không cần widening vì domain reaching definitions hữu hạn. Các miền như interval có thể có chuỗi tăng vô hạn; analyzer khi đó có thể cần widening hoặc một chiến lược hội tụ khác.

### 9.3. Điều kiện dừng chính xác

Điều kiện dừng không phải:

- Đã đi qua mỗi node một lần.
- Đã chạy một số vòng cố định.
- Không thấy finding mới trong một lần scan.
- Build command trả exit code 0.

Điều kiện dừng của worklist là:

1. Worklist rỗng.
2. Mọi node đã được tính lại sau lần thay đổi cuối cùng của predecessor.
3. Các phương trình IN và OUT đều ổn định.

Nếu giới hạn số iteration hoặc timeout trước khi đạt điều kiện này, kết quả phải được xem là partial/unknown theo chính sách analyzer, không tự tuyên bố fixed point.

## 10. Thứ tự worklist có làm đổi kết quả không?

Ta dùng FIFO và bắt đầu từ entry. Một implementation khác có thể:

- Dùng stack (LIFO).
- Ưu tiên reverse postorder cho forward analysis.
- Dùng priority queue theo loop depth.
- Bắt đầu với tất cả reachable nodes.

Các lựa chọn có thể làm số lần xử lý node khác nhau. Nếu xử lý N5 trước khi N3 có dữ liệu, node có thể được tính thêm lần nữa; nếu thứ tự tốt hơn, một số cập nhật trung gian có thể giảm.

Với cùng CFG, boundary conditions, domain và monotone transfer functions trên lattice thích hợp, một worklist schedule công bằng (không bỏ đói node luôn cần xử lý) sẽ hội tụ tới cùng least fixed point khi bắt đầu từ bottom theo phương pháp lặp chuẩn.

Không nên so sánh tốc độ hai analyzer chỉ bằng số lần dequeue trên CFG nhỏ. Analyzer thực tế còn có chi phí parse, call graph, heap abstraction, summary, cache, solver và report.

## 11. Từ reaching definitions tới các phân tích khác

Khung worklist vẫn giữ nguyên; thay đổi chủ yếu là domain, join và transfer function.

| Phân tích | Abstract value | Join thường gặp | Ví dụ transfer |
| --- | --- | --- | --- |
| Reaching definitions | Tập definition IDs | Union | GEN/KILL |
| Live variables | Tập biến còn cần dùng | Union | USE/KILL |
| Constant propagation | UNDEF, hằng số, NAC | So sánh/merge constant | Gán hằng hoặc tính biểu thức |
| Nullness | NULL, NON_NULL, MAYBE_NULL | Merge trạng thái | Assignment, null check |
| Taint | Nhãn dữ liệu không tin cậy | Union/merge labels | Source, propagation, sanitizer, sink |
| Interval | Khoảng [min,max] | Hull/join | Arithmetic và guard |

### 11.1. Nullness

Một node có thể nhận trạng thái:

```text
IN[n] = {x -> NON_NULL}
```

Nếu một predecessor cho x = NULL, join ở merge node có thể thành:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
```

Rule null dereference sử dụng trạng thái này để quyết định có thể báo hay không. Khi một null check hoặc assignment thay đổi trạng thái, successor cần được enqueue tương tự ví dụ reaching definitions.

### 11.2. Taint analysis

Một source như request parameter có thể tạo taint label. Khi dữ liệu đi qua method, transfer function truyền nhãn; sanitizer hợp lệ có thể biến đổi nhãn trong một context cụ thể; sink kiểm tra dữ liệu đến.

Nếu model thư viện thay đổi, transfer function hoặc method summary có thể thay đổi, kéo theo nhiều node downstream phải tính lại. Cache summary không được dùng lại nếu model/version input đã đổi.

### 11.3. Constant propagation

Nếu một biến nhận hai giá trị khác nhau ở hai nhánh, join có thể chuyển trạng thái thành NAC (not a constant) trong miền constant propagation. Nếu loop thay đổi giá trị mỗi vòng, worklist phải truyền trạng thái qua back edge cho tới khi ổn định hoặc dùng widening/abstraction phù hợp.

## 12. Những lỗi thường gặp khi tự tính worklist

| Lỗi | Vì sao sai? | Cách kiểm tra |
| --- | --- | --- |
| Quên predecessor back edge | Bỏ thông tin từ vòng lặp | Với mỗi node, liệt kê đầy đủ Pred |
| Chỉ lấy một predecessor | Mất nhánh tại merge | Tính union/intersection theo đúng analysis |
| Nhầm GEN và KILL | Giữ definition đã bị ghi đè hoặc loại nhầm biến khác | Ghi rõ biến mà mỗi definition ghi |
| Kill mọi definition trong node | Có thể loại definition của biến không liên quan | KILL chỉ gồm definition cạnh tranh của cùng biến |
| Không enqueue successor | Trạng thái downstream bị stale | Mỗi lần OUT đổi phải xét Succ |
| Enqueue cả graph mỗi lần | Có thể đúng nhưng tốn công và che phụ thuộc | Chỉ enqueue successor bị ảnh hưởng |
| Dừng sau một pass | Loop chưa hội tụ | Kiểm tra phương trình tại mọi node |
| Coi unknown là empty | Mất thông tin chưa biết | Phân biệt bottom với unknown/top theo domain |
| Nhầm may và must analysis | Dùng join sai | Xác định câu hỏi “có thể” hay “chắc chắn” |
| So sánh set theo thứ tự chuỗi | Set không có thứ tự | So sánh tập theo membership |

### 12.1. Bottom không phải unknown

Trong reaching definitions:

- ∅ là không có definition nào được biết là reaching theo trạng thái hiện tại/boundary.
- D là tất cả definition trong universe có thể reaching — top của domain.

Trong analyzer khác, unknown có thể là một abstract value riêng hoặc được biểu diễn bằng top. Không tùy tiện dùng tập rỗng để biểu diễn “không resolve được method”; điều đó có thể làm mất taint/alias hoặc nullness flow.

## 13. Thực hành tự tính với một nhánh merge

Trước khi xem đáp án, thử bài nhỏ:

```java
int score = 0;       // a
if (premium) {
    score = 10;      // b
} else {
    score = 5;       // c
}
use(score);
```

CFG có node entry A, branch B/C và merge D.

Universe:

\[
D_f = \{a,b,c\}
\]

GEN/KILL:

| Node | GEN | KILL |
| --- | --- | --- |
| A | {a} | {b,c} |
| B | {b} | {a,c} |
| C | {c} | {a,b} |
| D | ∅ | ∅ |

Tại merge:

\[
IN[D] = OUT[B] \cup OUT[C]
\]

Vì hai nhánh độc lập:

\[
OUT[B] = \{b\}, \quad OUT[C] = \{c\}
\]

Do đó:

\[
IN[D] = \{b,c\}
\]

a không reaching D vì cả hai nhánh đều gán lại score. Đây là ví dụ cho thấy join union giữ định nghĩa có thể đến từ ít nhất một predecessor, còn KILL được áp dụng riêng trong từng nhánh.

## 14. Bài tập có hướng dẫn: tự điền worklist

Hãy tự tính lại ví dụ vòng lặp ở mục 2 bằng cách che bảng kết quả mục 6. Với mỗi lần dequeue, ghi:

```text
Step:
Node:
IN from predecessors:
GEN:
KILL:
OUT:
OUT changed?:
Successors enqueued:
Queue after update:
```

Gợi ý:

1. Đừng xử lý N3 lần thứ hai trước khi N5 tạo d4.
2. Khi quay lại N3, phải union OUT[N2] và OUT[N5].
3. Khi N4 nhận d4, nó không kill d4, vì N4 chỉ ghi x.
4. N5 lần cuối có thể được xử lý nhưng không làm thay đổi OUT.
5. Dừng khi queue rỗng, rồi thay kết quả cuối vào từng phương trình để kiểm tra.

### 14.1. Đáp án kiểm tra nhanh

Worklist FIFO từ entry cho chuỗi node:

```text
N1, N2, N3, N4, N6, N5, N3, N4, N6, N5
```

OUT cuối:

```text
N1 = {d1}
N2 = {d1,d2}
N3 = {d1,d2,d3,d4}
N4 = {d2,d3,d4}
N5 = {d3,d4}
N6 = {d1,d2,d3,d4}
```

Nếu chuỗi dequeue của bạn khác, chưa chắc sai: thứ tự successor, FIFO/LIFO và cách khởi tạo worklist có thể khác. Hãy so fixed point và xác nhận mọi phương trình, thay vì chỉ so thứ tự bước.

## 15. Bài tập mở rộng

### Bài 1 — Thêm một phép gán trong loop

Thêm x = 100 giữa N4 và N5, đặt definition mới d5.

Hãy:

1. Cập nhật universe.
2. Tính KILL của d5.
3. Thêm node vào CFG.
4. Chạy worklist lại.
5. Xác định d3 có thể reaching N6 trong trường hợp nào.

**Gợi ý đáp án:** d5 ghi x, nên nó kill d1 và d3. d3 có thể reaching N6 nếu một đường thoát xảy ra sau N4 nhưng trước node mới, nếu CFG có đường như vậy. Nếu mọi đường từ N4 tới exit đều qua node d5, thì d3 không reaching exit.

### Bài 2 — Chuyển sang live variables

Với cùng CFG, thay câu hỏi bằng: biến nào còn được sử dụng trong tương lai tại mỗi node?

Hãy xác định:

- Đây là backward analysis hay forward analysis?
- OUT[n] được tính từ successor hay predecessor?
- Join dùng union hay intersection cho live-variable may analysis?
- Transfer function dùng USE và DEF như thế nào?

**Gợi ý đáp án:** Live variables là backward may analysis:

\[
OUT[n] = \bigcup_{s \in Succ(n)} IN[s]
\]

\[
IN[n] = USE[n] \cup (OUT[n] \setminus DEF[n])
\]

Worklist nên enqueue predecessor khi IN của node thay đổi.

### Bài 3 — Thêm một branch

Trong loop body, thay x = x + y bằng:

```java
if (reset) {
    x = 0;       // d3
} else {
    x = x + y;   // d5
}
```

Tạo node riêng cho hai nhánh và một merge trước N5. Tính reaching definitions ở merge và ở back edge.

**Gợi ý đáp án:** Hai nhánh sinh definition khác nhau của cùng biến x. Tại merge, IN là union của hai OUT; cả hai definition có thể reaching. Khi có loop, union đó tiếp tục truyền qua back edge.

## 16. Kiểm tra fixed point bằng code giả

Có thể dùng đoạn pseudocode sau để tự kiểm tra bảng tính tay:

```text
changed = true

while changed:
    changed = false

    for n in nodes:
        oldIN = IN[n]
        oldOUT = OUT[n]

        if n == ENTRY:
            IN[n] = {}
        else:
            IN[n] = union(OUT[p] for p in Pred[n])

        OUT[n] = GEN[n] union (IN[n] minus KILL[n])

        if IN[n] != oldIN or OUT[n] != oldOUT:
            changed = true
```

Đây là cách lặp toàn bộ node đơn giản để đối chiếu. Nó không phải worklist tối ưu, nhưng với CFG nhỏ có thể giúp phát hiện lỗi trong phép tính tay.

Khác biệt:

- **Full sweep:** mỗi vòng duyệt mọi node, kể cả node không bị ảnh hưởng.
- **Worklist:** chỉ tính lại node được đưa vào queue vì một predecessor liên quan đã đổi.

Hai cách có thể cho cùng fixed point nếu dùng cùng equations, initialization và schedule hội tụ. Worklist thường tiết kiệm hơn trên CFG lớn/sparse.

## 17. Checklist khi giải một bài worklist

Trước khi tính:

- Vẽ CFG và đánh dấu entry/exit.
- Liệt kê tất cả cạnh, đặc biệt back edge.
- Ghi Pred và Succ của từng node.
- Xác định forward hay backward analysis.
- Xác định may hay must analysis.
- Chốt abstract domain, order và join.
- Tính GEN/KILL hoặc transfer function.
- Đặt boundary condition và initial state.
- Chọn chính sách worklist.

Trong khi tính:

- Tính IN từ đúng các predecessor/successor theo hướng phân tích.
- Áp dụng transfer function theo đúng thứ tự.
- So sánh state cũ và mới.
- Chỉ enqueue các node phụ thuộc bị ảnh hưởng.
- Không bỏ qua node đang có trong queue để tạo bản sao không cần thiết.
- Ghi lại queue để tránh mất dấu thứ tự.

Khi dừng:

- Queue rỗng.
- Không còn state thay đổi.
- Thay state cuối vào mọi phương trình.
- Kiểm tra boundary condition.
- Ghi rõ giới hạn abstraction và path feasibility.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Reaching definitions trả lời câu hỏi gì?

**Đáp án:** Những phép gán nào có thể là định nghĩa gần nhất của biến tại một node trên ít nhất một đường đi tới node đó.

**Câu 2.** Vì sao reaching definitions là may analysis?

**Đáp án:** Nó giữ một definition nếu definition đó có thể đến qua ít nhất một predecessor; join thường là union.

**Câu 3.** Domain của ví dụ có bao nhiêu abstract values?

**Đáp án:** Có bốn definition, nên powerset domain có 2^4 = 16 tập con.

**Câu 4.** IN[N3] được tính từ những node nào?

**Đáp án:** N2 và N5, vì cả hai là predecessor của N3; N5 là back edge.

**Câu 5.** Vì sao d3 kill d1 nhưng không kill d2?

**Đáp án:** Cả d3 và d1 đều định nghĩa x; d2 định nghĩa y, không bị phép gán cho x ghi đè.

**Câu 6.** Khi nào phải enqueue successor?

**Đáp án:** Khi OUT của node hiện tại thay đổi và successor có thể nhận IN mới.

**Câu 7.** Ở bước 7, vì sao IN[N3] có đủ bốn definition?

**Đáp án:** Nó là union của {d1,d2} từ N2 và {d3,d4} từ N5.

**Câu 8.** Vì sao OUT[N5] không đổi ở bước 10?

**Đáp án:** IN[N5] đã là {d2,d3,d4}; transfer kill d2 rồi gen d4, vẫn cho {d3,d4}.

**Câu 9.** d1 và d2 có thể đến N6 vì sao?

**Đáp án:** Vòng lặp có thể chạy zero lần, nên đường false từ N3 có thể đi thẳng tới N6.

**Câu 10.** Worklist rỗng có ý nghĩa gì?

**Đáp án:** Không còn node chờ xử lý; nếu mỗi lần state đổi đều enqueue phụ thuộc và không bị bỏ đói, mọi phương trình đã ổn định.

**Câu 11.** Chạy mỗi node đúng một lần có đủ cho CFG có loop không?

**Đáp án:** Không. Back edge có thể mang thông tin mới về node đã xử lý, yêu cầu tính lại.

**Câu 12.** FIFO và LIFO có nhất thiết cho cùng số lần dequeue không?

**Đáp án:** Không. Thứ tự xử lý trung gian có thể khác.

**Câu 13.** Với lattice và transfer monotone phù hợp, lịch worklist công bằng có thể hội tụ cùng least fixed point không?

**Đáp án:** Có, khi initialization và hệ phương trình giống nhau, và thuật toán tiếp tục xử lý mọi node bị ảnh hưởng cho tới khi ổn định.

**Câu 14.** Vì sao reaching definitions không cho biết giá trị cụ thể của x tại N6?

**Đáp án:** Domain chỉ lưu definition IDs, không lưu constant hoặc biểu thức giá trị.

**Câu 15.** Nếu timeout trước khi queue rỗng, có được ghi fixed point không?

**Đáp án:** Không. Kết quả là partial/unknown theo chính sách; chưa chứng minh các phương trình đã ổn định.

**Câu 16.** Live variables truyền thông tin theo hướng nào?

**Đáp án:** Backward, từ successor về predecessor; khi IN đổi thì enqueue predecessor.

**Câu 17.** ∅ có luôn có nghĩa unknown không?

**Đáp án:** Không. Trong reaching definitions, ∅ là bottom/tập không có definition; unknown phải được biểu diễn theo domain riêng.

**Câu 18.** Vì sao full-sweep có thể cho cùng kết quả nhưng tốn hơn worklist?

**Đáp án:** Full-sweep tính lại mọi node ở mỗi vòng; worklist chỉ tính các node bị ảnh hưởng.

## Ghi nhớ

- **Worklist lặp lại transfer function theo phụ thuộc CFG**; khi OUT của một node đổi, successor có thể phải được tính lại.
- Với reaching definitions, IN là union OUT của mọi predecessor; OUT = GEN ∪ (IN − KILL).
- **Back edge làm thông tin quay lại node đã xử lý**; không thể dừng sau một pass qua source order.
- Fixed point đạt được khi worklist rỗng và mọi phương trình IN/OUT đều được thỏa mãn; timeout hoặc iteration cap không phải bằng chứng hội tụ.
- Thứ tự FIFO/LIFO ảnh hưởng số lần xử lý trung gian; với điều kiện lattice/transfer phù hợp và lịch công bằng, nghiệm fixed point không phụ thuộc thứ tự đó.
- Cùng cơ chế này được dùng trong nullness, constant propagation, taint và nhiều phân tích source/bytecode; domain, join và transfer function quyết định ý nghĩa kết quả.
