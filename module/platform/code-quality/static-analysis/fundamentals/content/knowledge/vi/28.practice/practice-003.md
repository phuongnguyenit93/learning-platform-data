# Theo dõi reaching definitions, liveness và hằng qua nhánh, vòng lặp

## Mục tiêu học tập

Phân tích luồng dữ liệu thường phải trả lời ba câu hỏi khác nhau: **giá trị nào có thể được gán gần nhất trước một điểm dùng**, **biến nào còn có thể được dùng trong tương lai**, và **biểu thức nào chắc chắn giữ một giá trị hằng trên mọi đường đi**. Ba câu hỏi tương ứng với reaching definitions, liveness analysis và constant propagation.

Các phân tích này có vẻ đơn giản trong một đoạn code thẳng, nhưng trở nên thú vị khi có nhánh rẽ và vòng lặp. Tại điểm hợp nhất, analyzer phải kết hợp thông tin từ nhiều predecessor. Với vòng lặp, thông tin từ cuối thân quay lại đầu vòng; kết quả ở một lượt có thể thay đổi khi lượt tiếp theo được xét. Analyzer phải lặp transfer function cho đến khi đạt **fixed point**.

Bài thuộc chương **Thực hành tổng hợp**, học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Đây là workbook để tự dựng CFG, lập bảng IN/OUT, tính GEN/KILL hoặc USE/DEF, theo dõi từng vòng lặp của worklist và đối chiếu kết quả bằng Java. Các ví dụ cố ý nhỏ để có thể tính bằng tay, nhưng cùng nguyên tắc được dùng trong compiler, IDE và static analyzer thực tế.

Sau bài này, bạn có thể:

- Xây CFG đơn giản cho Java có if, else, while, break và điểm hợp nhất.
- Tính reaching definitions bằng tập GEN/KILL và phép hợp tại predecessor.
- Tính liveness bằng USE/DEF và phép hợp tại successor.
- Theo dõi constant propagation qua nhánh có cùng hoặc khác giá trị.
- Phân biệt phân tích **may** với **must**, thông tin chưa biết với giá trị không hằng.
- Tính các vòng lặp đến fixed point và giải thích vì sao một lượt quét chưa đủ.
- Phát hiện dead store, definition có thể tới một use và biến có thể được dùng trong tương lai.
- Hiểu giới hạn của merge theo tập hợp: thông tin đường đi có thể bị mất khi hợp nhánh.
- Kiểm tra kết quả bằng fixture, bảng dữ liệu và thay đổi code có kiểm soát.

## 1. Ba câu hỏi, ba phân tích

Hãy xét đoạn Java:

```java
int price = 100;
int discount = 10;

if (member) {
    discount = 20;
}

int payable = price - discount;
print(payable);
```

Tại dòng tính payable, ta muốn biết:

1. **Reaching definitions:** phép gán nào có thể cung cấp giá trị cho price và discount?
2. **Liveness:** trước câu lệnh, biến nào còn có thể được dùng về sau?
3. **Constant propagation:** price, discount hoặc payable có chắc chắn là hằng số không?

Mỗi phân tích giữ một loại thông tin khác nhau:

| Phân tích | Thông tin được giữ | Câu hỏi điển hình |
| --- | --- | --- |
| Reaching definitions | Tập định nghĩa có thể tới điểm hiện tại | Giá trị ở đây có thể đến từ phép gán nào? |
| Liveness | Tập biến có thể được dùng trước khi bị ghi đè | Nếu bỏ phép gán này, có thể mất giá trị cần dùng không? |
| Constant propagation | Giá trị hằng chắc chắn hoặc trạng thái không hằng | Có thể thay biểu thức bằng một hằng số an toàn không? |

Cả ba đều là dataflow analysis trên CFG, nhưng khác chiều truyền thông tin, phép hợp và ý nghĩa kết quả.

### 1.1. Một thuật ngữ cần phân biệt

Trong bài này:

- **Definition** là một phép gán tạo giá trị mới cho biến, ví dụ d1: x = 3.
- **Use** là nơi đọc giá trị, ví dụ print(x) hoặc y = x + 1.
- **Node/block** là một điểm hoặc khối lệnh trong CFG.
- **Predecessor** là node có cạnh đi vào node hiện tại.
- **Successor** là node có cạnh đi ra.
- **IN[B]** là thông tin ngay trước block B.
- **OUT[B]** là thông tin ngay sau block B.
- **Transfer function** là phép biến đổi thông tin qua block.
- **Join/merge** là phép hợp thông tin tại điểm có nhiều đường đi.
- **Fixed point** là trạng thái mà một vòng cập nhật nữa không làm thay đổi kết quả.

Trong reaching definitions, một definition là nhãn của phép gán, không phải giá trị runtime. d1: x=1 và d2: x=1 vẫn là hai definition khác nhau dù cùng ghi giá trị 1.

## 2. Chuẩn bị: dựng CFG trước khi tính

Đừng bắt đầu bằng cách nhìn cả method rồi đoán tập IN/OUT. Hãy chia code thành basic block và vẽ cạnh điều khiển.

Một basic block có một điểm vào, một điểm ra, không có nhánh rẽ vào giữa và không có nhánh rẽ ra giữa. Trong bài tập, ta thường gom nhiều câu lệnh tuần tự vào một block nếu không cần phân tích từng câu lệnh riêng.

Ví dụ:

```java
int x = 1;
int y = 2;

if (flag) {
    x = y + 1;
} else {
    y = x + 2;
}

int z = x + y;
```

Có thể chia thành:

- B0: hai phép gán ban đầu.
- B1: điều kiện flag.
- B2: nhánh then, gán lại x.
- B3: nhánh else, gán lại y.
- B4: điểm hợp nhất và phép gán z.

Sơ đồ:

```mermaid
flowchart TD
    B0["B0: x=1; y=2"] --> B1{"B1: flag?"}
    B1 -->|true| B2["B2: x=y+1"]
    B1 -->|false| B3["B3: y=x+2"]
    B2 --> B4["B4: z=x+y"]
    B3 --> B4
```

### 2.1. Ghi nhãn definition

Gắn nhãn riêng cho mỗi phép gán:

```text
d1: x = 1
d2: y = 2
d3: x = y + 1
d4: y = x + 2
d5: z = x + y
```

Nếu cùng một câu lệnh được thực thi nhiều lần trong vòng lặp, ta vẫn xem nó là **một static definition** có thể phát sinh ở nhiều lần thực thi. Reaching definitions theo dõi vị trí định nghĩa trong chương trình, không tạo nhãn mới cho từng iteration runtime.

### 2.2. Chọn mức block phù hợp

- Nếu cần biết definition nào tới một câu lệnh cụ thể, tách block tại câu lệnh đó.
- Nếu cần USE/DEF của cả đoạn tuần tự, có thể giữ một block.
- Tách node cho điều kiện, thân nhánh, update và điểm hợp nhất của loop để nhìn rõ cạnh back edge.
- Không đưa lệnh sau return hoặc throw vào một đường reachable giả định.

## 3. Khung dataflow chung

Mỗi bài toán dataflow có năm thành phần:

1. **Domain:** loại thông tin được truyền, ví dụ tập definition hoặc tập biến.
2. **Direction:** forward hay backward.
3. **Boundary condition:** thông tin tại entry/exit.
4. **Join operator:** cách kết hợp thông tin từ nhiều predecessor/successor.
5. **Transfer function:** cách block thay đổi thông tin.

| Phân tích | Hướng | Merge | Mục tiêu |
| --- | --- | --- | --- |
| Reaching definitions | Forward | Union tại predecessor | Definition có thể tới |
| Liveness | Backward | Union tại successor | Biến có thể còn sống |
| Constant propagation | Forward | Join theo lattice hằng | Giá trị hằng chung trên mọi đường |

### 3.1. Forward và backward

- **Forward:** thông tin đi theo chiều thực thi, từ entry tới exit. Reaching definitions và constant propagation là ví dụ.
- **Backward:** thông tin đi ngược chiều thực thi, từ use/exit về các câu lệnh trước. Liveness là ví dụ.

Hướng truyền thông tin không đồng nghĩa với chiều đọc file. Nó được xác định bởi quan hệ dữ liệu mà phân tích cần tính.

### 3.2. May và must analysis

- **May analysis:** thuộc tính đúng nếu có ít nhất một đường đi làm nó đúng. Reaching definitions là may: definition có thể tới node trên một đường nào đó. Liveness cũng là may: biến có thể được dùng trong tương lai trên ít nhất một đường.
- **Must analysis:** thuộc tính cần được bảo đảm trên mọi đường đi đang xét. Constant propagation chỉ kết luận một biến là hằng c khi các đường reachable đều cho cùng c.

Đây là điểm quan trọng: reaching definitions và liveness thường dùng union để giữ mọi khả năng; constant propagation phải mất trạng thái hằng khi các nhánh bất đồng.

## 4. Reaching definitions: định nghĩa và phương trình

Một definition d **reaches** block B nếu tồn tại đường đi từ d tới B mà trên đường đó không có definition khác ghi đè cùng biến.

Với mỗi block B, xác định:

- GEN[B]: tập definition được tạo trong B và còn có thể là definition gần nhất ở cuối B.
- KILL[B]: tập definition khác bị một phép gán trong B ghi đè.
- IN[B]: tập definition có thể tới đầu B.
- OUT[B]: tập definition có thể tới cuối B.

Phương trình:

\[
IN[B] = \bigcup_{P \in pred(B)} OUT[P]
\]

\[
OUT[B] = GEN[B] \cup (IN[B] - KILL[B])
\]

Tại entry không có predecessor, đặt boundary theo các definition ban đầu cần mô hình hóa. Với ví dụ có các phép gán đầu tiên nằm trong B0, có thể đặt IN[B0] = ∅.

### 4.1. Cách tính GEN và KILL trong một block

Giả sử block:

```java
x = 1;  // d1
y = 2;  // d2
x = 3;  // d3
```

Ở cuối block:
- d1 không còn là definition gần nhất của x vì d3 ghi đè x.
- d2 vẫn là definition gần nhất của y.
- d3 là definition cuối cùng của x.

Do đó:

```text
GEN[B]  = {d2, d3}
KILL[B] = {mọi definition khác của x hoặc y trong universe}
```

Một cách tính an toàn là duyệt câu lệnh theo thứ tự, cập nhật tập definition cuối cùng của từng biến. GEN chỉ giữ definition còn sống ở cuối block; KILL loại những definition cũ bị thay thế.

### 4.2. Ví dụ một block có hai phép gán cùng biến

Universe có d1: x=10, d2: x=20, d3: y=5.

Block B:
```java
x = 1; // d4
x = 2; // d5
y = 3; // d6
```

Kết quả:
- GEN[B] = {d5,d6}.
- KILL[B] chứa d1,d2 vì d5 ghi x, và d3 vì d6 ghi y; nếu universe còn definition khác của x/y thì chúng cũng bị kill.
- d4 không nằm trong GEN vì d5 đã ghi đè nó ngay trong cùng block.

Không đưa mọi assignment trong block vào GEN. Chỉ những definition còn có thể reaching sau block mới được giữ.

## 5. Thực hành 1: reaching definitions qua nhánh rẽ

Xét code:

```java
int x = 1;        // d1
int y = 2;        // d2

if (flag) {
    x = y + 1;    // d3
} else {
    y = x + 2;    // d4
}

int z = x + y;    // d5
print(z);
```

CFG:

```mermaid
flowchart TD
    B0["B0: d1 x=1; d2 y=2"] --> B1{"B1: flag?"}
    B1 -->|true| B2["B2: d3 x=y+1"]
    B1 -->|false| B3["B3: d4 y=x+2"]
    B2 --> B4["B4: d5 z=x+y; print(z)"]
    B3 --> B4
```

Universe:

\[
D = \{d1,d2,d3,d4,d5\}
\]

Ở đây chỉ cần theo dõi các definition của x, y, z. B1 là điều kiện, không tạo definition.

### 5.1. Tính GEN/KILL

| Block | GEN | KILL |
| --- | --- | --- |
| B0 | {d1,d2} | {d3,d4} |
| B1 | ∅ | ∅ |
| B2 | {d3} | {d1} |
| B3 | {d4} | {d2} |
| B4 | {d5} | {mọi definition cũ của z} |

Nếu chỉ quan tâm x và y tại đầu B4, d5 không ảnh hưởng tới chúng. Trong ví dụ, B4 chỉ đọc x/y rồi tạo z.

### 5.2. Tính IN/OUT

B0 là entry:

\[
IN[B0]=\varnothing,\quad OUT[B0]=\{d1,d2\}
\]

B1 nhận từ B0:

\[
IN[B1]=\{d1,d2\},\quad OUT[B1]=\{d1,d2\}
\]

B2 là nhánh true:

\[
IN[B2]=\{d1,d2\}
\]

\[
OUT[B2]=\{d3\}\cup(\{d1,d2\}-\{d1\})=\{d2,d3\}
\]

B3 là nhánh false:

\[
IN[B3]=\{d1,d2\}
\]

\[
OUT[B3]=\{d4\}\cup(\{d1,d2\}-\{d2\})=\{d1,d4\}
\]

B4 nhận hợp từ hai predecessor:

\[
IN[B4]=OUT[B2]\cup OUT[B3]
\]

\[
IN[B4]=\{d2,d3\}\cup\{d1,d4\}
=\{d1,d2,d3,d4\}
\]

### 5.3. Diễn giải kết quả theo biến

Tại đầu B4:

- Definition có thể tới của x: {d1,d3}.
- Definition có thể tới của y: {d2,d4}.
- z chưa có definition tại đầu B4; d5 được tạo bên trong B4.

Đừng đọc tập {d1,d2,d3,d4} như thể cả bốn definition cùng xảy ra trên một lần thực thi. Nó là hợp của những definition có thể tới qua các đường khác nhau.

### 5.4. Mất tương quan đường đi tại join

Ở ví dụ này, nếu flag true thì x đến từ d3 và y đến từ d2. Nếu flag false thì x đến từ d1 và y đến từ d4.

Tập reaching definitions theo từng biến không giữ quan hệ “x đến từ d3 thì y đến từ d2”. Nó lưu các khả năng riêng rồi hợp lại. Vì vậy nếu một phép phân tích tiếp theo kết hợp độc lập hai tập này, có thể xuất hiện tổ hợp không có đường thực thi tương ứng.

Đây là **path-insensitivity** của phân tích hợp tập đơn giản. Muốn giữ tương quan phải dùng phân tích nhạy đường đi, predicate abstraction, symbolic execution hoặc một mô hình giàu thông tin hơn; chi phí thường tăng đáng kể.

## 6. Thực hành 2: reaching definitions qua vòng lặp

Xét code:

```java
int x = 0;       // d1
int y = 1;       // d2
int i = 0;       // d3

while (i < n) {
    if (flag) {
        x = y + 1;  // d4
    } else {
        y = x + 2;  // d5
    }
    i = i + 1;      // d6
}

int z = x + y;  // d7
```

CFG dạng block:

```mermaid
flowchart TD
    B0["B0: d1 x=0; d2 y=1; d3 i=0"] --> H{"H: i<n?"}
    H -->|true| C{"C: flag?"}
    H -->|false| E["E: d7 z=x+y"]
    C -->|true| T["T: d4 x=y+1"]
    C -->|false| F["F: d5 y=x+2"]
    T --> I["I: d6 i=i+1"]
    F --> I
    I -->|back edge| H
```

Universe:

\[
D=\{d1,d2,d3,d4,d5,d6\}
\]

d7 nằm ở block exit và không cần thiết để tính reaching definitions của x/y tại chính câu lệnh tạo z.

### 6.1. Transfer functions

| Block | GEN | KILL |
| --- | --- | --- |
| B0 | {d1,d2,d3} | {d4,d5,d6} |
| H | ∅ | ∅ |
| C | ∅ | ∅ |
| T | {d4} | {d1} |
| F | {d5} | {d2} |
| I | {d6} | {d3} |
| E | ∅ | ∅ |

Các block H và C chỉ kiểm tra điều kiện, không gán biến trong mô hình này.

### 6.2. Vì sao một lượt tính chưa đủ?

Nếu chỉ đi từ entry tới exit một lần, tại H ta mới thấy d1, d2, d3. Khi tính thân loop, d4, d5 và d6 được tạo ra. Những definition này đi qua back edge từ I về H, nên H phải được cập nhật. Khi H đổi, các block T/F/I phải được tính lại.

Đây là lý do vòng lặp cần lặp transfer function đến fixed point.

### 6.3. Bảng lặp worklist

Để minh họa, ta dùng lượt quét theo thứ tự B0, H, C, T, F, I, E. Bảng dưới ghi OUT của các block quan trọng sau mỗi lượt hoàn tất; thứ tự duyệt khác có thể cần số lượt khác nhưng phải hội tụ về cùng fixed point.

| Lượt | IN[H] | OUT[T] | OUT[F] | OUT[I] |
| --- | --- | --- | --- | --- |
| 0: khởi tạo | ∅ | ∅ | ∅ | ∅ |
| 1 | {d1,d2,d3} | {d2,d3,d4} | {d1,d3,d5} | {d1,d2,d4,d5,d6} |
| 2 | {d1,d2,d3,d4,d5,d6} | {d2,d3,d4,d5,d6} | {d1,d3,d4,d5,d6} | {d1,d2,d4,d5,d6} |
| 3 | {d1,d2,d3,d4,d5,d6} | {d2,d3,d4,d5,d6} | {d1,d3,d4,d5,d6} | {d1,d2,d4,d5,d6} |

Ở lượt 1, IN[H] chỉ có definition từ B0 vì back edge chưa được đưa vào đầu H trong lượt đó. Cuối lượt, I tạo ra d4/d5/d6 có thể quay lại H. Lượt 2 thêm các definition đó vào IN[H]. Lượt 3 không thay đổi tập nào nữa.

### 6.4. Fixed point và kết quả tại exit

Tại fixed point:

\[
IN[H]=\{d1,d2,d3,d4,d5,d6\}
\]

Vì H có cạnh false đi tới E và không có transfer làm thay đổi các definition:

\[
IN[E]=\{d1,d2,d3,d4,d5,d6\}
\]

Tại câu lệnh z = x + y:
- x có thể được định nghĩa bởi d1 hoặc d4.
- y có thể được định nghĩa bởi d2 hoặc d5.
- i có d3 hoặc d6 nhưng không được dùng tại E.

### 6.5. Câu hỏi kiểm tra

Nếu vòng lặp chạy đúng một lần, d4 và d5 không thể cùng được thực thi trong cùng iteration vì nằm ở hai nhánh loại trừ. Vậy tại sao fixed point có thể giữ cả d4 và d5 ở exit?

**Đáp án:** loop có thể chạy nhiều iteration. Một iteration có thể đi nhánh true tạo d4, iteration sau đi nhánh false tạo d5. Reaching definitions là may analysis trên mọi đường đi có thể, nên cả hai definition có thể tới exit trong những lần thực thi khác nhau.

## 7. Liveness: định nghĩa và phương trình

Một biến là **live tại một điểm** nếu giá trị hiện tại của nó có thể được đọc trên ít nhất một đường đi tương lai trước khi biến bị ghi đè.

Nếu giá trị hiện tại chắc chắn không còn được dùng trước khi có assignment mới, biến là dead tại điểm đó.

Với mỗi block B:

- USE[B]: các biến được đọc trong B trước khi bị định nghĩa trong chính B.
- DEF[B]: các biến được định nghĩa trong B.
- IN[B]: biến live ngay trước B.
- OUT[B]: biến live ngay sau B.

Liveness là backward may analysis:

\[
OUT[B]=\bigcup_{S \in succ(B)} IN[S]
\]

\[
IN[B]=USE[B]\cup(OUT[B]-DEF[B])
\]

### 7.1. Cách tính USE và DEF

Xét:

```java
x = 10;
y = x + input;
x = 20;
print(y);
```

Duyệt từ trên xuống:
- x = 10: x được định nghĩa.
- y = x + input: x và input được dùng; y được định nghĩa.
- x = 20: x được định nghĩa lần nữa.
- print(y): y được dùng.

Ở cấp block, biến được tính vào USE nếu nó được đọc **trước lần định nghĩa đầu tiên trong block**. Vì x được gán trước khi đọc trong biểu thức tạo y, x không nằm trong USE của toàn block; input có nằm trong USE. DEF gồm x và y.

```text
USE[B] = {input}
DEF[B] = {x,y}
```

Lưu ý: nếu cần phân tích từng câu lệnh, hãy chia nhỏ block hoặc tính liveness tại instruction. USE/DEF block-level không cho biết mọi điểm nội bộ.

### 7.2. Vì sao liveness dùng union?

Nếu có hai successor, chỉ cần một đường đi tương lai dùng biến trước khi ghi đè thì giá trị hiện tại vẫn có thể cần giữ. Vì vậy OUT là hợp của IN từ mọi successor.

Ví dụ sau một if:
- Nhánh true dùng left.
- Nhánh false dùng right.

Tại điểm trước điều kiện, cả left và right đều có thể live vì mỗi biến được dùng trên một nhánh.

## 8. Thực hành 3: liveness qua nhánh và phát hiện dead store

Xét code:

```java
int total = 0;       // d0
if (flag) {
    total = left;   // d1
} else {
    total = right;  // d2
}
print(total);
```

CFG:

```mermaid
flowchart TD
    B0["B0: total=0"] --> C{"C: flag?"}
    C -->|true| T["T: total=left"]
    C -->|false| F["F: total=right"]
    T --> J["J: print(total)"]
    F --> J
```

### 8.1. USE và DEF

| Block | USE | DEF |
| --- | --- | --- |
| B0 | ∅ | {total} |
| C | {flag} | ∅ |
| T | {left} | {total} |
| F | {right} | {total} |
| J | {total} | ∅ |

### 8.2. Tính từ cuối về đầu

Tại J:

\[
OUT[J]=\varnothing,\quad IN[J]=\{total\}
\]

Tại T:

\[
OUT[T]=IN[J]=\{total\}
\]

\[
IN[T]=\{left\}\cup(\{total\}-\{total\})=\{left\}
\]

Tại F:

\[
OUT[F]=\{total\}
\]

\[
IN[F]=\{right\}
\]

Tại C:

\[
OUT[C]=IN[T]\cup IN[F]=\{left,right\}
\]

\[
IN[C]=\{flag,left,right\}
\]

Tại B0:

\[
OUT[B0]=IN[C]=\{flag,left,right\}
\]

\[
IN[B0]=\varnothing\cup(\{flag,left,right\}-\{total\})
=\{flag,left,right\}
\]

### 8.3. Kết luận dead store

Phép gán total = 0 ở B0 bị ghi đè trên cả hai nhánh trước khi total được đọc ở J. Giá trị 0 không tới bất kỳ use nào. Vì vậy đây là dead store và có thể xóa nếu không có tác dụng phụ khác.

Một phép gán không phải dead chỉ vì biến được gán lại sau đó. Nó chỉ dead nếu giá trị vừa tạo không thể được đọc trên bất kỳ đường đi nào trước khi bị ghi đè.

## 9. Thực hành 4: liveness qua vòng lặp

Xét code:

```java
int i = 0;
int total = 0;

while (i < n) {
    if (flag) {
        total = total + a;
    } else {
        total = total + b;
    }
    i = i + 1;
}

print(total);
```

CFG:

```mermaid
flowchart TD
    B0["B0: i=0; total=0"] --> H{"H: i<n?"}
    H -->|true| C{"C: flag?"}
    H -->|false| E["E: print(total)"]
    C -->|true| T["T: total=total+a"]
    C -->|false| F["F: total=total+b"]
    T --> I["I: i=i+1"]
    F --> I
    I -->|back edge| H
```

### 9.1. USE/DEF theo block

| Block | USE | DEF |
| --- | --- | --- |
| B0 | ∅ | {i,total} |
| H | {i,n} | ∅ |
| C | {flag} | ∅ |
| T | {total,a} | {total} |
| F | {total,b} | {total} |
| I | {i} | {i} |
| E | {total} | ∅ |

Ở T, total được đọc trước khi ghi lại nên nằm trong USE. Tương tự ở F. Ở I, i được đọc để tính giá trị mới rồi mới ghi, nên i nằm trong USE.

### 9.2. Tính từ exit

Tại E:

\[
IN[E]=\{total\},\quad OUT[E]=\varnothing
\]

Tại I:

\[
OUT[I]=IN[H]
\]

\[
IN[I]=\{i\}\cup(IN[H]-\{i\})
\]

Tại T:

\[
OUT[T]=IN[I]
\]

\[
IN[T]=\{total,a\}\cup(OUT[T]-\{total\})
\]

Tại F:

\[
OUT[F]=IN[I]
\]

\[
IN[F]=\{total,b\}\cup(OUT[F]-\{total\})
\]

Tại C:

\[
OUT[C]=IN[T]\cup IN[F]
\]

\[
IN[C]=\{flag\}\cup OUT[C]
\]

Tại H:

\[
OUT[H]=IN[C]\cup IN[E]
\]

\[
IN[H]=\{i,n\}\cup OUT[H]
\]

Các phương trình có vòng phụ thuộc H → C → T/F → I → H. Cần lặp đến khi các tập ổn định.

### 9.3. Fixed point

Kết quả fixed point:

| Block | IN | OUT |
| --- | --- | --- |
| E | {total} | ∅ |
| I | {i,n,flag,total,a,b} | {n,flag,total,a,b} |
| T | {i,n,flag,total,a,b} | {i,n,flag,total,a,b} |
| F | {i,n,flag,total,a,b} | {i,n,flag,total,a,b} |
| C | {i,n,flag,total,a,b} | {i,n,flag,total,a,b} |
| H | {i,n,flag,total,a,b} | {i,n,flag,total,a,b} |
| B0 | {n,flag,a,b} | {i,total,n,flag,a,b} |

Tại B0, i và total không live **trước** block vì B0 gán cả hai trước khi đọc. Nhưng sau B0, chúng live vì loop cần chúng. a, b, flag, n live từ trước vì có thể được dùng trong loop.

### 9.4. Câu hỏi kiểm tra

Tại sao a và b đều live tại đầu vòng lặp dù mỗi iteration chỉ chạy một nhánh?

**Đáp án:** liveness là may analysis. Có một đường đi dùng a và một đường đi khác dùng b. Khi hợp successor tại branch, cả hai được giữ trong tập live.

## 10. Constant propagation: miền giá trị và phép hợp

Constant propagation theo dõi xem biến có chắc chắn bằng một hằng số tại một điểm hay không.

Một lattice đơn giản cho từng biến:

| Trạng thái | Ý nghĩa |
| --- | --- |
| UNDEF | Bottom: chưa có đường reachable cung cấp thông tin hoặc node chưa được xử lý; không đại diện cho một giá trị runtime chưa biết trên đường reachable |
| CONST(c) | Mọi đường reachable đã xét đều cho cùng hằng c |
| NAC | Not A Constant: không thể kết luận một hằng duy nhất |

UNDEF ở đây là trạng thái bottom của phân tích: chưa có đường reachable cung cấp thông tin (chẳng hạn predecessor chưa được xử lý hoặc node không reachable). Nó không có nghĩa Java cho phép dùng biến local chưa khởi tạo, và cũng không được dùng để biểu diễn một giá trị không rõ trên một đường reachable. Với tham số đầu vào hoặc giá trị runtime không được chứng minh là hằng, dùng NAC. Java compiler vẫn áp dụng definite assignment; ví dụ trong bài luôn khởi tạo local trước khi dùng.

### 10.1. Phép join tại nhánh

Quy tắc join:

```text
UNDEF ⊔ CONST(c) = CONST(c)
CONST(c) ⊔ CONST(c) = CONST(c)
CONST(c1) ⊔ CONST(c2) = NAC       nếu c1 khác c2
NAC ⊔ bất kỳ trạng thái nào = NAC
```

Ý nghĩa:
- Một predecessor không reachable hoặc còn ở bottom UNDEF, nhánh reachable còn lại cho hằng 5: giữ 5.
- Hai nhánh đều cho 5: giữ 5.
- Một nhánh cho 5, nhánh kia cho 7: không còn một hằng chung.
- Một nhánh reachable có giá trị không biết (NAC): kết quả không thể là một hằng được chứng minh trên mọi đường.

Một số tài liệu dùng tên TOP, BOTTOM, NONCONST hoặc ký hiệu lattice khác. Hãy hiểu semantics trước khi so sánh ký hiệu.

### 10.2. Transfer function cho phép gán

Nếu block có:

```java
x = 5;
```

thì trạng thái x sau block là CONST(5).

Nếu:

```java
x = y + 2;
```

- Nếu y là CONST(3), x thành CONST(5).
- Nếu phép toán có thể ném exception hoặc overflow theo semantics cần mô hình, analyzer phải xử lý đúng.
- Nếu y là NAC, x thường thành NAC.
- Nếu y là UNDEF vì chưa có đường reachable cung cấp thông tin, kết quả vẫn ở bottom cho tới khi predecessor reachable được xử lý; nếu y là NAC trên một đường reachable thì x không thể được kết luận là hằng.

Với phép gán x = input, nếu input không được chứng minh là hằng thì x thành NAC.

### 10.3. Phép hợp ở merge

Khác reaching definitions, constant propagation không hợp bằng cách giữ mọi giá trị như một danh sách hằng. Nó cần trả lời “có một hằng duy nhất đúng trên mọi đường hay không?”.

Ví dụ:

```java
int x;
if (flag) {
    x = 10;
} else {
    x = 10;
}
print(x);
```

Tại join: CONST(10) ⊔ CONST(10) = CONST(10). Có thể thay x bằng 10 nếu không có yếu tố khác làm thay đổi semantics.

Nếu nhánh else gán 20, join là NAC và không được thay x bằng 10.

## 11. Thực hành 5: hằng qua nhánh có cùng giá trị

Code:

```java
int limit = 10;
int step;

if (fastMode) {
    step = 2;
} else {
    step = 2;
}

int result = limit + step;
print(result);
```

### 11.1. Gán nhãn block

- B0: limit=10.
- C: điều kiện fastMode.
- T: step=2.
- F: step=2.
- J: result=limit+step.

### 11.2. Theo dõi abstract state

Trước branch:
```text
limit = CONST(10)
step  = UNDEF
```

Sau T:
```text
limit = CONST(10)
step  = CONST(2)
```

Sau F:
```text
limit = CONST(10)
step  = CONST(2)
```

Tại J:

\[
step = CONST(2)\sqcup CONST(2)=CONST(2)
\]

limit không bị ghi trong nhánh nên vẫn là CONST(10).

Transfer tại J:
\[
result = 10 + 2 = CONST(12)
\]

Vì vậy result có thể được constant-fold thành 12 nếu không có side effect hoặc điều kiện ngữ nghĩa khác.

### 11.3. Biến thể: hai nhánh khác nhau

Đổi nhánh else thành step = 3.

Tại J:
\[
CONST(2)\sqcup CONST(3)=NAC
\]

step không còn là hằng duy nhất. result cũng không thể kết luận là một hằng chỉ từ thông tin này.

### 11.4. Biến thể: chỉ một nhánh gán

```java
int step = 2;
if (fastMode) {
    step = 2;
}
int result = step + 10;
```

Cả đường true và false đều cho step=2; trạng thái vẫn là CONST(2). Một definition mới có cùng giá trị không làm mất tính hằng.

## 12. Constant propagation qua vòng lặp

Vòng lặp có thể làm một hằng mất tính hằng vì biến thay đổi qua các iteration.

```java
int x = 0;

while (running) {
    x = 1;
}

print(x);
```

Ở entry trước loop, x là CONST(0). Trong thân loop, x được gán CONST(1). Tại header, merge giữa đường vào lần đầu và back edge:

\[
CONST(0)\sqcup CONST(1)=NAC
\]

Tại điểm sau loop, có hai khả năng:
- Loop chạy 0 lần: x vẫn 0.
- Loop chạy ít nhất 1 lần: x bằng 1.

Do đó x không phải hằng duy nhất sau loop.

### 12.1. Ví dụ vòng lặp tăng dần

```java
int i = 0;
while (i < 3) {
    i = i + 1;
}
print(i);
```

Một constant propagation đơn giản:
- Entry: i=CONST(0).
- Sau thân với input 0: i=CONST(1).
- Join tại header giữa 0 và 1: NAC.
- Khi input là NAC, biểu thức i+1 cũng là NAC.
- Trạng thái giữ NAC ở các lượt sau.

Phân tích đơn giản không tự suy ra i=3 chỉ vì điều kiện là i<3. Muốn suy ra chính xác giới hạn vòng lặp cần phân tích khoảng giá trị, symbolic execution hoặc reasoning mạnh hơn. Constant propagation cơ bản chỉ theo dõi hằng số đơn.

### 12.2. Hằng bất biến trong loop

```java
int limit = 100;
int i = 0;

while (i < limit) {
    i++;
}
```

Nếu limit không bị gán lại, constant propagation có thể giữ limit=100 qua loop. i không còn là hằng sau khi vòng lặp có thể chạy.

Đừng đánh đồng “biến không đổi trong loop” với “mọi biểu thức trong loop là hằng”. Một biến có thể là invariant, trong khi biến khác thay đổi qua mỗi iteration.

## 13. Đặt ba phân tích cạnh nhau

Xét:

```java
int x = 4;          // d1
int y = 0;          // d2

if (flag) {
    x = 8;          // d3
}

int z = x + y;      // d4
print(z);
```

Tại điểm z = x + y:

| Phân tích | Kết quả | Diễn giải |
| --- | --- | --- |
| Reaching definitions của x | {d1,d3} | x có thể đến từ gán ban đầu hoặc nhánh true |
| Reaching definitions của y | {d2} | y chỉ đến từ gán ban đầu |
| Liveness trước phép gán z | {x,y} | x và y được dùng ngay trong biểu thức |
| Constant của x | NAC | Có thể là 4 hoặc 8 |
| Constant của y | CONST(0) | Mọi đường đều giữ y=0 |
| Constant của z sau phép gán | NAC | x không hằng, nên tổng không hằng |

Lưu ý liveness của z sau phép gán phụ thuộc vào việc có use sau đó hay không. Trong ví dụ, print(z) làm z live ngay sau d4.

### 13.1. Từ reaching definitions tới liveness

Reaching definitions cho biết assignment nào có thể cung cấp giá trị. Liveness cho biết giá trị hiện tại có thể được dùng không. Kết hợp hai thông tin giúp nhận diện dead store:
- Một definition không còn reaching tới use nào có thể là dead.
- Một biến không live sau assignment có thể khiến assignment đó không cần thiết.
- Tuy nhiên, assignment có thể có side effect trong RHS; không được xóa biểu thức nếu nó gọi method/I/O hoặc có thể ném exception.

Ví dụ:
```java
int x = compute();
x = 10;
print(x);
```

Giá trị từ compute() không được dùng, nhưng lời gọi compute() có thể có side effect hoặc exception. Chỉ có thể xóa toàn bộ câu lệnh nếu chứng minh RHS không có hiệu ứng quan sát được và việc bỏ nó không đổi semantics.

### 13.2. Từ constant propagation tới tối ưu hóa

Nếu một biến là hằng:
```java
int width = 4;
int area = width * 5;
```

analyzer/compiler có thể suy ra area=20. Nhưng tối ưu hóa chỉ an toàn nếu:
- Giá trị thật sự hằng trên mọi đường.
- Phép toán giữ đúng semantics Java.
- Không bỏ qua side effect/exception.
- Không làm thay đổi hành vi quan sát được theo hợp đồng.

## 14. Worklist algorithm: cách analyzer hội tụ

Một cách triển khai phổ biến là worklist. Không cần quét lại mọi block vô hạn; chỉ đưa successor hoặc predecessor vào hàng đợi khi thông tin thay đổi.

### 14.1. Forward analysis

Khung tổng quát cho reaching definitions:

```text
initialize IN[B], OUT[B] for every block
set entry boundary
worklist = all reachable blocks

while worklist is not empty:
    remove B
    newIN  = join OUT[P] for each predecessor P
    newOUT = transfer(B, newIN)

    if newIN or newOUT changed:
        IN[B]  = newIN
        OUT[B] = newOUT
        add successors(B) to worklist
```

Với reaching definitions, join là union và transfer là GEN ∪ (IN - KILL).

### 14.2. Backward analysis

Khung cho liveness:

```text
initialize IN[B], OUT[B] for every block
set exit boundary
worklist = all reachable blocks

while worklist is not empty:
    remove B
    newOUT = join IN[S] for each successor S
    newIN  = USE[B] union (newOUT - DEF[B])

    if newIN or newOUT changed:
        IN[B]  = newIN
        OUT[B] = newOUT
        add predecessors(B) to worklist
```

### 14.3. Constant propagation

Constant propagation dùng domain/lattice thay vì set union thuần:

```text
initialize abstract state for each block
set entry state from parameters and initial assignments
worklist = reachable blocks

while worklist is not empty:
    remove B
    newIN = latticeJoin OUT[P] for each predecessor P
    newOUT = evaluateAssignments(B, newIN)

    if state changed:
        store newIN and newOUT
        add successors(B) to worklist
```

Khi một state chuyển từ CONST(c) sang NAC, analyzer không được quay lại coi nó là hằng ở các vòng sau nếu lattice/transfer được thiết kế đơn điệu.

### 14.4. Vì sao thuật toán dừng?

Trong ví dụ finite:
- Reaching definitions chỉ có hữu hạn definition labels.
- Liveness chỉ có hữu hạn biến.
- Constant propagation với tập hằng được giới hạn trong chương trình có domain hữu hạn nếu mỗi biến chỉ có các constant abstract value đã sinh cùng UNDEF/NAC.

Transfer functions đơn điệu trên lattice hữu hạn và worklist chỉ cập nhật khi state thay đổi, nên quá trình hội tụ. Nếu domain có khoảng vô hạn hoặc symbolic values, analyzer có thể cần widening, giới hạn iteration hoặc chiến lược hội tụ khác.

## 15. Cách lập bảng bằng tay không bỏ sót

Khi làm bài:

1. Viết code và đánh dấu từng definition/use.
2. Chia basic block tại điều kiện, nhánh, loop header, back edge và exit.
3. Vẽ đủ cạnh, đặc biệt cạnh quay về loop header.
4. Chọn universe/domain.
5. Tính GEN/KILL hoặc USE/DEF cho từng block.
6. Ghi boundary condition.
7. Viết phương trình IN/OUT.
8. Lặp theo thứ tự rõ ràng; ghi từng lượt thay đổi.
9. Dừng khi mọi IN/OUT không đổi.
10. Diễn giải kết quả theo biến/câu lệnh, không chỉ chép tập hợp.

### 15.1. Mẫu bảng reaching definitions

| Block | Pred | GEN | KILL | IN | OUT |
| --- | --- | --- | --- | --- | --- |
| B0 | ∅ | ... | ... | ... | ... |
| B1 | B0, I | ... | ... | ... | ... |
| B2 | B1 | ... | ... | ... | ... |
| B3 | B1 | ... | ... | ... | ... |
| I | B2, B3 | ... | ... | ... | ... |

### 15.2. Mẫu bảng liveness

| Block | Succ | USE | DEF | OUT | IN |
| --- | --- | --- | --- | --- | --- |
| E | ∅ | ... | ... | ... | ... |
| I | H | ... | ... | ... | ... |
| T | I | ... | ... | ... | ... |
| F | I | ... | ... | ... | ... |
| H | C,E | ... | ... | ... | ... |

Với liveness, thường thuận tiện tính từ exit ngược về entry.

### 15.3. Mẫu bảng constant propagation

| Block | IN state | Transfer | OUT state | Thay đổi so lượt trước? |
| --- | --- | --- | --- | --- |
| Entry | ... | ... | ... | ... |
| Header | ... | ... | ... | ... |
| Then | ... | ... | ... | ... |
| Else | ... | ... | ... | ... |
| Join | ... | ... | ... | ... |

Ghi trạng thái theo biến, ví dụ {x=CONST(5), y=NAC}. Không trộn UNDEF với null: null là một giá trị Java hợp lệ có thể được mô hình hóa riêng như constant null.

## 16. Các lỗi tính toán thường gặp

| Lỗi | Vì sao sai | Cách kiểm tra |
| --- | --- | --- |
| Chỉ tính một lượt với loop | Bỏ qua back edge | Kiểm tra predecessor/successor sau mỗi lượt |
| GEN chứa mọi assignment trong block | Assignment sau có thể kill assignment trước | Duyệt lệnh theo thứ tự |
| KILL chỉ chứa definition trong block | Phải loại các definition cũ của cùng biến ở nơi khác | Dùng universe toàn CFG |
| Liveness chỉ dùng biến đọc trong block | Phải tính cả use ở successor | Áp dụng phương trình backward |
| USE chứa biến được gán trước khi đọc | Giá trị cũ không được đọc trong block | Tính USE theo thứ tự câu lệnh |
| Hợp hằng 5 và 7 thành “có thể 5 hoặc 7” rồi tối ưu như 5 | Không còn một hằng duy nhất | Join thành NAC |
| Nhầm UNDEF với biến local Java chưa khởi tạo | UNDEF là trạng thái phân tích | Kiểm tra definite assignment của Java riêng |
| Bỏ cạnh false/exit của loop | Bỏ đường loop chạy 0 lần hoặc kết thúc | Vẽ đủ hai cạnh từ điều kiện |
| Không tính branch condition use | Biến điều kiện có thể live | Đưa USE của predicate vào block |
| Coi mọi tổ hợp reaching definitions là khả thi | Join mất tương quan đường đi | Kiểm tra path correlation |
| Xóa dead assignment có RHS side effect | Giá trị dead không đồng nghĩa biểu thức thuần | Kiểm tra call, I/O và exception |
| Dừng khi bảng “trông ổn” | Có thể còn block thay đổi | So sánh chính xác IN/OUT liên tiếp |

## 17. Bài tập tự làm A — reaching definitions không có loop

Cho code:

```java
int a = 1;      // d1
int b = 2;      // d2

if (condition) {
    a = 3;      // d3
    b = a + 1;  // d4
} else {
    a = 4;      // d5
}

int c = a + b;  // d6
```

**Yêu cầu:**
1. Vẽ CFG với các block entry, condition, then, else và join.
2. Liệt kê universe D.
3. Tính GEN/KILL cho từng block.
4. Tính IN/OUT tại join.
5. Liệt kê reaching definitions của a và b trước d6.

**Đáp án:**

- D={d1,d2,d3,d4,d5}.
- Entry tạo d1,d2.
- Then tạo d3 cho a và d4 cho b; vì d4 đọc a sau d3, d3 là definition hiện hành của a trong nhánh then.
- Else tạo d5 cho a, còn b vẫn từ d2.
- Tại join, IN={d2,d3,d4,d5}.
- Reaching definitions của a: {d3,d5}.
- Reaching definitions của b: {d2,d4}.

d1 bị kill ở cả hai nhánh vì a được gán lại trên mỗi nhánh. d2 vẫn có thể tới qua nhánh else.

## 18. Bài tập tự làm B — reaching definitions với loop

Cho code:

```java
int value = 0;       // d1
int index = 0;       // d2

while (index < size) {
    if (replace) {
        value = index;  // d3
    }
    index = index + 1;  // d4
}

consume(value);
```

**Yêu cầu:**
1. Vẽ loop header, branch, body, increment, exit.
2. Viết GEN/KILL.
3. Tính IN tại loop header qua ít nhất hai lượt.
4. Xác định definition có thể tới consume(value).

**Đáp án:**

Universe {d1,d2,d3,d4}.

- Entry tạo {d1,d2}.
- Nhánh true tạo d3 và kill d1.
- Nhánh false không định nghĩa value.
- Increment tạo d4 và kill d2.
- Back edge đưa d3/d4 trở lại header.

Fixed point tại header có thể chứa {d1,d2,d3,d4}. Tại exit, definition của value có thể là {d1,d3}: loop có thể không chạy hoặc không bao giờ đi nhánh replace, và cũng có đường chạy nhánh replace. Definition của index không liên quan đến consume(value).

## 19. Bài tập tự làm C — liveness và dead store

Cho code:

```java
int cache = loadCache();
int answer = 0;

if (useRemote) {
    answer = remoteValue;
} else {
    answer = cache;
}

send(answer);
```

**Yêu cầu:**
1. Tính USE/DEF cho từng block.
2. Xác định cache có live tại đầu if không.
3. Xác định assignment answer=0 có dead store không.
4. Có thể xóa cache = loadCache() không?

**Đáp án:**

- cache được dùng trên nhánh else, nên live trước if.
- answer=0 bị ghi đè ở cả hai nhánh trước khi send, nên giá trị 0 là dead store.
- Không thể tự động kết luận xóa cache=loadCache() an toàn. loadCache() có thể có side effect hoặc ném exception; liveness chỉ chứng minh giá trị cache được dùng trên nhánh else, còn việc bỏ lời gọi phải xét semantics RHS.

## 20. Bài tập tự làm D — liveness qua loop

Cho code:

```java
int i = 0;
int checksum = 0;

while (i < count) {
    checksum += data[i];
    i++;
}

write(checksum);
```

**Yêu cầu:**
1. Xác định USE/DEF của header, body, increment và exit.
2. Tính IN/OUT tại header.
3. Giải thích vì sao data và count live trước loop.
4. Giải thích vì sao i và checksum không live trước block khởi tạo.

**Đáp án:**

- Header dùng i và count.
- Body dùng checksum, data và i; body định nghĩa checksum.
- Increment dùng i và định nghĩa i.
- Exit dùng checksum.
- Fixed point tại header giữ {i,count,checksum,data}.
- Trước block khởi tạo, i và checksum không live vì bị gán trước lần dùng đầu tiên; data/count vẫn live vì được dùng trong loop.

## 21. Bài tập tự làm E — constant propagation qua nhánh

Cho code:

```java
int base = 40;
int offset;

if (premium) {
    offset = 2;
} else {
    offset = 2;
}

int result = base + offset;
```

**Yêu cầu:** xác định state tại join và giá trị result.

**Đáp án:**

- Trước branch: base=CONST(40), offset=UNDEF.
- Hai nhánh đều gán offset=CONST(2).
- Join giữ offset=CONST(2).
- result=CONST(42).

Nếu nhánh else đổi thành offset=3, offset và result trở thành NAC.

## 22. Bài tập tự làm F — constant propagation qua loop

Cho code:

```java
int retry = 0;

while (shouldRetry) {
    retry = retry + 1;
}

log(retry);
```

**Yêu cầu:**
1. State retry tại entry.
2. State sau thân khi đầu vào là CONST(0).
3. Join tại loop header.
4. Analyzer constant propagation đơn giản có thể kết luận retry bằng bao nhiêu sau loop không?

**Đáp án:**

- Entry: retry=CONST(0).
- Sau thân ở lượt đầu: retry=CONST(1).
- Join header: CONST(0) ⊔ CONST(1) = NAC.
- Khi đầu vào thân là NAC, retry+1 cũng NAC.
- Sau loop có thể là 0 hoặc một số dương; constant propagation cơ bản không suy ra một hằng duy nhất.

## 23. Bài tập tổng hợp G — ba phân tích trên cùng CFG

Cho code:

```java
int x = 5;        // d1
int y = 1;        // d2
int i = 0;        // d3

while (i < n) {
    if (flag) {
        x = 5;    // d4
    } else {
        y = 2;    // d5
    }
    i++;          // d6
}

int result = x + y;
print(result);
```

**Yêu cầu:**
1. Tính reaching definitions của x/y tại result.
2. Tính liveness tại loop header.
3. Tính constant propagation của x/y sau loop.
4. Nêu điều gì bị mất khi hợp nhánh.

**Đáp án:**

Reaching definitions:
- x: {d1,d4}.
- y: {d2,d5}.
- i: {d3,d6} tại các điểm thích hợp của loop.

Liveness:
- Tại header, i, n, flag, x, y có thể live vì được dùng trong điều kiện/nhánh hoặc qua các iteration.
- Sau loop, x/y live vì result đọc cả hai.

Constant propagation:
- x luôn bằng 5 vì cả d1 và d4 đều gán 5; x có thể giữ CONST(5).
- y có thể là 1 nếu loop không chạy/nhánh không gán y, hoặc 2 nếu nhánh else được thực hiện; y là NAC.
- result là NAC vì y không hằng, dù x hằng.

Merge theo tập reaching definitions không giữ tương quan giữa việc flag chọn nhánh nào qua từng iteration. Constant propagation vẫn có thể giữ x=5 vì mọi definition có thể của x đều ghi cùng hằng 5.

## 24. Bài tập tổng hợp H — phát hiện lỗi trong lời giải

Một bạn học đưa ra kết quả:

- Reaching definitions tại join là giao của hai predecessor.
- Liveness tại join là giao của hai successor.
- Constant propagation gộp CONST(2) và CONST(3) thành “một trong hai hằng”, rồi thay biến bằng 2.
- Với loop, chỉ cần tính block theo thứ tự source một lần.

**Yêu cầu:** chỉ ra bốn lỗi và sửa lại.

**Đáp án:**

1. Reaching definitions là may analysis, dùng union tại predecessor.
2. Liveness cũng là may analysis, dùng union tại successor.
3. CONST(2) join CONST(3) thành NAC; không thể thay bằng 2.
4. Loop có back edge, phải lặp tới fixed point; một lượt source-order không đủ.

Giao thường xuất hiện trong một số must analyses, nhưng không phải công thức của hai phân tích may đang học ở đây.

## 25. Kiểm tra kết quả bằng test fixture

Một bài toán dataflow nên có fixture nhỏ, mỗi fixture kiểm tra một thuộc tính cụ thể:

| Fixture | Kết quả mong đợi |
| --- | --- |
| Assignment tuần tự cùng biến | Definition sau cùng thay definition trước |
| Hai nhánh cùng gán một biến | Reaching set giữ cả hai definition |
| Hai nhánh cùng gán cùng hằng | Constant propagation giữ hằng |
| Hai nhánh gán hằng khác nhau | Join thành NAC |
| Loop có assignment | Back edge làm thay đổi IN header |
| Assignment bị ghi đè trước mọi use | Liveness hỗ trợ nhận diện dead store |
| Use chỉ ở một nhánh | Biến vẫn live trước branch |
| Loop có thể chạy 0 lần | Definition entry vẫn có thể reach exit |
| RHS có method call | Dead value không đủ để xóa side effect |
| Generated/unreachable block | Không trộn node unreachable vào kết quả reachable |

### 25.1. Test theo từng tầng

- **CFG test:** node và edge đúng, có back edge và exit edge.
- **Transfer test:** GEN/KILL hoặc USE/DEF đúng cho block.
- **Join test:** union/lattice join đúng.
- **Iteration test:** worklist hội tụ và không dừng quá sớm.
- **Semantic test:** finding/optimization được diễn giải đúng tại source use.
- **Regression test:** thay đổi code không làm kết quả trước/sau lệch ngoài dự kiến.

### 25.2. Test canary cho loop

Có thể thêm một fixture loop đơn giản với một definition ở thân và xác nhận definition đó reach loop header sau iteration. Nếu bỏ cạnh back edge, test phải thất bại. Đây là cách kiểm tra CFG construction chứ không chỉ kiểm tra transfer function.

## 26. Checklist giải một bài dataflow

- [ ] Đã đánh dấu tất cả definition và use.
- [ ] Đã chia basic block đúng tại branch, join, loop header và exit.
- [ ] Đã vẽ mọi cạnh, bao gồm back edge và đường loop chạy 0 lần.
- [ ] Đã xác định universe/domain.
- [ ] Reaching definitions: GEN chỉ chứa definition còn hiệu lực cuối block.
- [ ] Reaching definitions: KILL chứa definition cũ của biến được gán.
- [ ] Liveness: USE chỉ chứa biến đọc trước khi bị định nghĩa trong block.
- [ ] Liveness: DEF chứa biến được định nghĩa trong block.
- [ ] Constant propagation: phân biệt UNDEF, CONST(c), NAC.
- [ ] Dùng đúng merge: union cho may analyses, lattice join cho constant.
- [ ] Boundary condition tại entry/exit được ghi rõ.
- [ ] Đã lặp worklist đến khi mọi IN/OUT ổn định.
- [ ] Không coi một tập hợp hợp nhánh là một đường thực thi duy nhất.
- [ ] Đã kiểm tra biến/biểu thức ở đúng điểm use.
- [ ] Không xóa assignment có RHS side effect chỉ dựa vào dead value.
- [ ] Đã có fixture cho branch, loop, zero-iteration và join.
- [ ] Kết quả được ghi cùng giả định về reachability và path sensitivity.

## 27. Tổng kết

1. **Reaching definitions là forward may analysis.** Nó dùng union để tìm mọi definition có thể tới một điểm mà chưa bị ghi đè.
2. **Liveness là backward may analysis.** Nó dùng USE/DEF và union để giữ biến có thể được đọc trên ít nhất một đường đi tương lai.
3. **Constant propagation dùng lattice join.** Chỉ giữ CONST(c) khi mọi đường reachable đều thống nhất một hằng; giá trị khác nhau làm state thành NAC.
4. **Nhánh rẽ tạo điểm merge.** Hợp tập giữ các khả năng nhưng có thể làm mất tương quan giữa các đường đi.
5. **Vòng lặp tạo back edge.** Phải lặp transfer function/worklist đến fixed point; số lượt phụ thuộc thứ tự duyệt nhưng kết quả hội tụ phải ổn định.
6. **GEN/KILL và USE/DEF phải tính theo thứ tự trong block.** Definition bị ghi đè ngay trong block không còn thuộc GEN; use sau definition trong block không nhất thiết thuộc USE.
7. **Dead store là kết luận về giá trị, không tự động cho phép xóa RHS.** Side effect và exception vẫn phải được bảo toàn.
8. **Constant propagation cơ bản không thay thế interval analysis hoặc symbolic execution.** Nó không tự suy ra mọi giới hạn vòng lặp hay quan hệ giữa các biến.
9. **Fixture tốt kiểm tra cả branch, loop, zero-iteration, join và back edge.** Một ví dụ thẳng duy nhất không đủ kiểm chứng analyzer.

Khi tự giải một bài, hãy hỏi theo đúng thứ tự: **CFG có đủ cạnh chưa, domain là gì, transfer function thay đổi thông tin ra sao, merge có đúng loại phân tích không, và fixed point đã thực sự ổn định chưa?**. Nếu trả lời được năm câu hỏi đó, bạn có thể theo dõi reaching definitions, liveness và hằng qua các nhánh và vòng lặp một cách có hệ thống.
