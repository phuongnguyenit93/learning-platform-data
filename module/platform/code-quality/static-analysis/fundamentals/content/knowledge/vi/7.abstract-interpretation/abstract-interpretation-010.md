# Đánh đổi giữa miền biểu diễn đơn giản và miền giữ quan hệ giữa biến

Trong **diễn giải trừu tượng** (*abstract interpretation*), một bộ phân tích tĩnh thay tập trạng thái có thể xảy ra của chương trình bằng một biểu diễn nhỏ hơn để tính toán được. Chọn biểu diễn nào quyết định hai điều quan trọng: **công cụ có thể chứng minh được những tính chất gì** và **phải bỏ ra bao nhiêu thời gian, bộ nhớ để chứng minh**.

Ví dụ, nếu công cụ biết `x` nằm trong khoảng từ 0 đến 10 và `y` nằm trong khoảng từ 1 đến 11, liệu nó có thể kết luận `y > x` không? **Chưa thể**: hai khoảng độc lập cho phép cả trạng thái `x = 10, y = 1`. Nhưng nếu công cụ còn giữ quan hệ **`y = x + 1`**, kết luận trở nên hiển nhiên.

Đó là sự khác biệt giữa **miền không giữ quan hệ giữa biến** (*non-relational domain*) và **miền giữ quan hệ giữa biến** (*relational domain*). Đây là một lựa chọn thiết kế nền tảng trong các công cụ phân tích tĩnh mã nguồn/bytecode Java, đặc biệt khi tìm lỗi số học, kiểm tra điều kiện biên, suy luận luồng dữ liệu và đánh giá cảnh báo có thể là *false positive*.

Sau bài học, bạn có thể:

1. Giải thích miền trừu tượng và ý nghĩa của **tính đúng đắn bảo thủ** (*sound over-approximation*).
2. Phân biệt miền dấu, khoảng, chẵn/lẻ với miền giữ ràng buộc giữa nhiều biến.
3. Đọc các quan hệ dạng `x - y ≤ c`, `x + y ≤ c` và ràng buộc tuyến tính tổng quát.
4. Tính tay một ví dụ tại điểm hợp nhất nhánh để thấy miền đơn giản tạo cảnh báo dư như thế nào.
5. Chọn độ chính xác phù hợp với chi phí phân tích, vòng lặp, kiểu số Java và nhu cầu trong IDE, build, CI.

## 1. Miền trừu tượng giữ lại thông tin gì?

Một chương trình Java có thể chạy trên rất nhiều đầu vào. Tại một điểm mã, ta gọi tập tất cả trạng thái có thể xảy ra là **tập trạng thái cụ thể**. Thay vì liệt kê chúng, phân tích tĩnh biểu diễn một **trạng thái trừu tượng** bằng dấu, khoảng số, tập nhãn, hệ bất đẳng thức, v.v.

Hãy xét tập trạng thái cụ thể của hai biến số nguyên:

```text
S = { (x=0, y=1), (x=1, y=2) }
```

Cùng tập `S` đó có thể được biểu diễn ở nhiều mức độ:

| Cách biểu diễn | Điều giữ lại | Những trạng thái thêm vào |
| --- | --- | --- |
| Miền dấu (*sign*) | `x ≥ 0`, `y > 0` | Cho phép `x` và `y` là nhiều số dương khác. |
| Miền khoảng (*interval*) | `x ∈ [0,1]`, `y ∈ [1,2]` | Cho phép `(x=1,y=1)` dù không thuộc `S`. |
| Miền hiệu (*difference constraints*) | `x ∈ [0,1]` và `y - x = 1` | Giữ được quan hệ chặt hơn giữa `x` và `y`. |
| Tập hữu hạn chính xác | Chỉ hai cặp trong `S` | Không thêm trạng thái nào, nhưng rất khó mở rộng cho dữ liệu lớn. |

**Một xấp xỉ bảo thủ phải bao phủ mọi trạng thái thật** của mô hình đang xét. Nếu `γ(a)` là tập các trạng thái cụ thể mà giá trị trừu tượng `a` mô tả (*concretization*), yêu cầu trực giác là:

\[
S \subseteq \gamma(a).
\]

Miền khoảng ở trên bao phủ `S` nhưng bao gồm cả `(1,1)`. Đó là **trạng thái giả** (*spurious state*) do mất thông tin tương quan, không phải dữ liệu thật của chương trình.

Một miền càng chính xác đối với cùng bài toán thì tập `γ(a)` càng sát với tập trạng thái có thể xảy ra. Nhưng **chính xác hơn không đồng nghĩa lúc nào cũng tốt hơn**: biểu diễn phức tạp hơn có thể làm quét một dự án Java lớn tốn nhiều thời gian và bộ nhớ.

> **Phạm vi:** “Đúng đắn bảo thủ” ở đây được hiểu trong mô hình ngữ nghĩa mà analyzer hỗ trợ. Nếu công cụ bỏ qua overflow, reflection, ngoại lệ hoặc lời gọi thư viện quan trọng, một miền rất chính xác về toán học vẫn có thể cho kết quả sai về chương trình Java thực tế.

## 2. Miền đơn giản: xử lý từng biến tương đối độc lập

Miền **không quan hệ** lưu thông tin cho từng biến mà không lưu đủ mối liên hệ giữa các biến. Thường trạng thái có dạng:

```text
state = {
    x -> thuộc tính của x,
    y -> thuộc tính của y,
    z -> thuộc tính của z
}
```

### 2.1. Miền dấu

Miền dấu có thể phân biệt `NEGATIVE`, `ZERO`, `POSITIVE` cùng các tổ hợp hoặc trạng thái chưa biết. Chẳng hạn, sau:

```java
static long absoluteLike(long value) {
    if (value >= 0) {
        return value;
    }
    return -value;
}
```

Một miền dấu đơn giản có thể suy luận từng nhánh của `value`. Nhưng với `long`, `-Long.MIN_VALUE` **vẫn âm** vì tràn số, nên một kết luận “kết quả luôn không âm” dựa trên số nguyên toán học là không hợp lệ cho Java. Phân tích chính xác phải mô hình hóa kiểu `long` hoặc có tiền điều kiện loại trừ giá trị đó.

Miền dấu hữu ích khi muốn biết có thể âm, bằng 0 hoặc dương, nhưng không biểu diễn chính xác giới hạn như `0 ≤ count ≤ 100`.

### 2.2. Miền khoảng (interval)

Miền khoảng gắn cho mỗi biến một cận dưới và cận trên:

\[
x \in [l_x,u_x],\qquad y \in [l_y,u_y].
\]

Ví dụ:

```java
static int addBonus(int score) {
    if (score < 0 || score > 100) {
        throw new IllegalArgumentException("invalid score");
    }
    return score + 5;
}
```

Ở nhánh chạy bình thường sau phép kiểm tra, có thể suy ra `score ∈ [0,100]` và kết quả trong `[5,105]`. Đây là dạng thông tin rất phù hợp với miền khoảng. Vì giới hạn đầu vào nhỏ, phép cộng này cũng không tràn `int`.

Miền khoảng rất có ích để phát hiện phép chia có thể nhận mẫu số 0, kiểm tra chỉ số vượt giới hạn số cố định hoặc tính cận của phép toán. Nhưng nó có một giới hạn cơ bản: hai biến có thể có **từng khoảng đúng** mà quan hệ giữa chúng lại bị mất.

### 2.3. Miền chẵn/lẻ và đồng dư

Miền chẵn/lẻ ghi một biến là `EVEN`, `ODD` hoặc chưa biết. Miền đồng dư (*congruence domain*) tổng quát hơn, ví dụ:

\[
x \equiv 2 \pmod{4}.
\]

Miền này có thể chứng minh một phép kiểm tra `x % 2 == 0` luôn đúng trong một số ngữ cảnh, điều mà miền khoảng `x ∈ [0,100]` không chứng minh được.

**Điểm cần nhớ:** “đơn giản” không có nghĩa “vô dụng”. Một miền đơn giản *đúng với thuộc tính cần kiểm tra* có thể cho kết quả tốt hơn một miền quan hệ đắt tiền nhưng không theo dõi loại thông tin phù hợp.

## 3. Khi cần giữ quan hệ giữa biến

Miền **quan hệ** (*relational domain*) mô tả các ràng buộc liên quan đồng thời đến hai hay nhiều biến. Thay vì chỉ biết `x ∈ [0,10]` và `y ∈ [1,11]`, công cụ có thể ghi nhận `y - x = 1`.

### 3.1. Miền ràng buộc hiệu: Difference-Bound Matrices (DBM)

Miền **difference-bound** biểu diễn những bất đẳng thức có dạng:

\[
x_i - x_j \leq c
\]

với `c` là hằng số. Hai bất đẳng thức:

\[
y-x \leq 1,\qquad x-y \leq -1
\]

kết hợp lại tương đương `y = x+1`. Nếu dùng một biến số 0 giả định, miền này còn mô tả được cận đơn `x ≤ 10` hoặc `x ≥ 0`.

Tên **DBM** đến từ cách lưu các cận của hiệu vào ma trận. Các thao tác như đóng bắc cầu (*closure*) giúp suy ra cận gián tiếp; ví dụ từ `x-y ≤ 3` và `y-z ≤ 2` suy ra `x-z ≤ 5`.

### 3.2. Miền octagon

Miền **octagon** biểu diễn các ràng buộc có dạng:

\[
\pm x_i \pm x_j \leq c.
\]

Nó biểu diễn được ràng buộc hiệu như `x-y ≤ 3`, và thêm cả tổng như `x+y ≤ 10` hoặc `-x-y ≤ -5`. Vì vậy, nó có thể hữu ích khi tính tổng hai biến phải nằm trong giới hạn.

Octagon có khả năng mô tả nhiều quan hệ hơn miền khoảng và miền hiệu, nhưng **không** biểu diễn chính xác mọi hệ bất đẳng thức tuyến tính tùy ý.

### 3.3. Miền đa diện lồi (convex polyhedra)

Miền **đa diện lồi** có thể lưu hệ bất đẳng thức tuyến tính:

\[
a_1x_1+a_2x_2+\cdots+a_nx_n\leq c.
\]

Chẳng hạn:

\[
2x+3y\leq 30,\qquad x\geq0,\qquad y\geq0.
\]

Nó linh hoạt hơn interval, DBM và octagon đối với ràng buộc tuyến tính. Tuy nhiên, các phép giao, hợp lồi, chiếu biến và mở rộng miền có thể rất tốn kém khi số biến hoặc ràng buộc tăng. Miền đa diện lồi cũng không mô tả chính xác một **hợp không lồi** của các tập trạng thái nếu không dùng biểu diễn thêm.

### 3.4. Khả năng biểu diễn không phải là thứ tự thắng tuyệt đối

| Thuộc tính cần biết | Khoảng | DBM | Octagon | Đa diện lồi |
| --- | --- | --- | --- | --- |
| `0 ≤ x ≤ 10` | Có | Có | Có | Có |
| `y = x + 1` | Không trực tiếp | Có | Có | Có |
| `x + y ≤ 10` | Không trực tiếp | Không tổng quát | Có | Có |
| `2x + 3y ≤ 30` | Không trực tiếp | Không tổng quát | Không tổng quát | Có |
| `x % 2 == 0` | Không tổng quát | Không tổng quát | Không tổng quát | Không tổng quát |
| Quan hệ phi tuyến `z=x*y` với `x,y` biến thiên | Không chính xác tổng quát | Không chính xác tổng quát | Không chính xác tổng quát | Không chính xác tổng quát |

“Không trực tiếp” không có nghĩa công cụ không thể **suy ra cận gián tiếp** từ từng biến trong trường hợp dễ. Ví dụ `x ∈ [0,1]` và `y ∈ [5,6]` đã đủ chứng minh `y > x` dù không lưu quan hệ. Bảng so sánh **khả năng biểu diễn chính xác của từng họ miền**, không phải giới hạn tuyệt đối của mọi analyzer sử dụng chúng.

## 4. Ví dụ xuyên suốt: thông tin bị mất tại điểm hợp nhánh

Xét phương thức Java sau:

```java
static int chooseAndCheck(boolean chooseFirst) {
    int x;
    int y;

    if (chooseFirst) {
        x = 0;
        y = 1;
    } else {
        x = 1;
        y = 2;
    }

    if (y <= x) {
        throw new IllegalStateException("unexpected order");
    }
    return y;
}
```

Ở cả hai nhánh, **`y = x + 1`**; vì vậy điều kiện `y <= x` không bao giờ đúng trong chương trình này. Hãy xem điều gì xảy ra khi bộ phân tích dùng hai miền khác nhau.

### 4.1. Đường đi và điểm hợp nhất

```mermaid
flowchart TD
    A["Entry"] --> B{"chooseFirst?"}
    B -->|true| C["x = 0; y = 1"]
    B -->|false| D["x = 1; y = 2"]
    C --> E["Join: kiểm tra y <= x"]
    D --> E
    E -->|true| F["throw IllegalStateException"]
    E -->|false| G["return y"]
```

Tập trạng thái cụ thể tại điểm hợp nhất là:

```text
S = { (x = 0, y = 1), (x = 1, y = 2) }
```

### 4.2. Tính bằng miền khoảng không quan hệ

Mỗi nhánh chứa những hằng số đơn giản:

| Vị trí | Khoảng của `x` | Khoảng của `y` |
| --- | --- | --- |
| Cuối nhánh `chooseFirst == true` | `[0,0]` | `[1,1]` |
| Cuối nhánh `chooseFirst == false` | `[1,1]` | `[2,2]` |
| Sau **join** | `[0,1]` | `[1,2]` |

Với interval, join được tính **riêng từng biến**:

\[
[a,b]\sqcup[c,d]=[\min(a,c),\max(b,d)].
\]

Kết quả `x ∈ [0,1], y ∈ [1,2]` cho phép cả cặp giả `(x=1,y=1)`. Cặp này làm điều kiện `y <= x` đúng. Vì thế một phân tích khoảng đơn giản không đủ chứng minh nhánh `throw` không thể tới.

Nếu công cụ cảnh báo “có thể đi vào nhánh lỗi” chỉ vì trạng thái giả trên, đó có thể là một **false positive do mất tương quan tại join**. Cảnh báo này không khẳng định rằng Java thật sẽ chạy vào nhánh đó.

### 4.3. Tính bằng miền quan hệ DBM

Ở cả hai nhánh:

\[
y-x=1.
\]

Tức là cả hai ràng buộc `y - x ≤ 1` và `x - y ≤ -1` đều đúng. Khi hợp nhất hai trạng thái, một DBM thích hợp vẫn có thể giữ:

```text
x in [0, 1]
y in [1, 2]
y - x <= 1
x - y <= -1
```

Hai bất đẳng thức cuối bảo đảm `y-x=1`. Điều kiện nhánh lỗi `y<=x` tương đương `y-x<=0`, mâu thuẫn với `y-x=1`. Do đó bộ phân tích quan hệ có thể chứng minh:

```text
IN[throw-branch] = unreachable
```

Trong ví dụ này, miền DBM đủ sức loại một đường giả mà miền khoảng vẫn phải giữ. Không cần dùng một miền đa diện tổng quát nếu thuộc tính mục tiêu chỉ là **hiệu giữa hai biến**.

### 4.4. Cùng biến thể nhưng quan hệ khác

Nếu hai nhánh gán:

```java
if (chooseFirst) {
    x = 0;
    y = 10;
} else {
    x = 10;
    y = 0;
}
```

Quan hệ chung là `x + y = 10`. Miền khoảng nhận `x,y ∈ [0,10]`; DBM dạng hiệu thuần túy không thể giữ đẳng thức tổng đó một cách tổng quát; **octagon** hoặc **đa diện lồi** có thể giữ được.

Ngược lại, nếu hai nhánh tạo tập hai điểm `(0,0)` và `(2,2)`, một đa diện lồi có thể giữ quan hệ `x=y` nhưng thường cũng chứa điểm `(1,1)` trong bao lồi. Muốn giữ chính xác sự rời rạc `x∈{0,2}`, cần kiểu thông tin khác (ví dụ miền hữu hạn, đồng dư hoặc phân tách đường đi). **Miền quan hệ không tự động giữ mọi chi tiết của các nhánh.**

## 5. Chi phí tính toán và độ chính xác

Thực tế hiếm khi dùng một miền mạnh nhất cho toàn bộ chương trình. Chi phí tăng theo **số biến được theo dõi, số cạnh CFG, số lần lặp, độ phức tạp của lời gọi và miền trừu tượng**.

| Miền | Thông tin đại diện | Chi phí điển hình | Rủi ro mất độ chính xác |
| --- | --- | --- | --- |
| Dấu / nullability theo từng biến | Một vài nhãn cho mỗi biến | Nhỏ, dễ lan truyền | Không lưu quan hệ số học; có thể gộp trạng thái sớm |
| Khoảng | Hai cận cho mỗi biến | Thường gần tuyến tính theo số biến cho việc lưu trữ và nhiều phép toán cơ bản | Mất tương quan giữa biến; phép nhân/chia và nhánh phức tạp có thể thô |
| Đồng dư | Mô tả lớp số dư | Thường khá gọn trong những miền phổ biến | Không giữ đầy đủ cận và quan hệ khác |
| DBM / difference-bound | Cận của `x_i-x_j` | Bộ nhớ thường cỡ `O(n²)`; phép đóng ma trận điển hình `O(n³)` | Không biểu diễn tổng và hệ số tuyến tính tùy ý |
| Octagon | Cận của `±x_i±x_j` | Ma trận thường cỡ `O(n²)`; phép đóng điển hình `O(n³)` | Không biểu diễn mọi ràng buộc tuyến tính |
| Đa diện lồi | Hệ bất đẳng thức tuyến tính tổng quát | Có thể rất đắt; một số thao tác tăng trưởng theo cấp số mũ ở trường hợp xấu | Không biểu diễn chính xác phi tuyến, đồng dư, hợp không lồi |

`n` ở đây là số biến số học được đưa vào miền quan hệ. Các đánh giá chi phí là **mô tả điển hình**, không phải cam kết cho từng thư viện hoặc từng thao tác. Ví dụ, một implementation có thể dùng ma trận thưa, phân vùng biến, cache, cắt giới hạn hoặc chỉ tính closure khi cần; phân tích toàn dự án còn chịu chi phí call graph, heap và các phép hợp nhất.

### 5.1. Vì sao thêm một biến có thể đắt?

Với interval, thêm biến `z` thường chỉ bổ sung hai cận cho `z`. Với DBM, thêm `z` còn tạo các quan hệ khả dĩ giữa `z` và **mọi biến đã theo dõi**. Khi số biến tăng, số cặp và khối lượng suy luận tăng nhanh.

Với một phương thức gồm 5 biến số học, phép phân tích quan hệ có thể tương đối dễ chịu. Nhưng nếu đưa toàn bộ trường đối tượng, tham số, biến tạm và alias của nhiều phương thức vào cùng hệ ràng buộc, chi phí và độ phức tạp quản lý trạng thái có thể vượt khả năng của kiểm tra liên tục trong IDE.

### 5.2. Độ chính xác phải đo theo thuộc tính cần chứng minh

Một miền đa diện mạnh về bất đẳng thức tuyến tính vẫn không biết `x` chẵn nếu không ghép thêm miền đồng dư. Một miền interval rất đơn giản lại đủ chứng minh `denominator∈[1,10]` nên không thể chia cho 0.

Hãy bắt đầu từ **truy vấn của rule**:

- Kiểm tra `arrayIndex < arrayLength` thường hưởng lợi từ khả năng giữ quan hệ giữa *chỉ số và độ dài*, nhất là khi cả hai cùng thay đổi.
- Kiểm tra `x != null` cần miền nullability và mô hình heap/lời gọi; đa diện số học không tự giải quyết vấn đề.
- Kiểm tra `x % 2 == 0` cần thông tin đồng dư hoặc phân tích tương đương.
- Kiểm tra `price + shipping <= budget` có thể cần một miền giữ tổng khi từng khoảng chưa đủ.
- Đường dữ liệu từ HTTP request đến SQL đòi hỏi mô hình source/propagation/sink và thường là taint analysis; chỉ nâng cấp từ interval lên octagon không phát hiện được injection.

## 6. Đánh đổi còn đến từ join, vòng lặp và widening

Miền quan hệ **có thể biểu diễn** ràng buộc chưa chắc thuật toán **giữ được** ràng buộc đó sau mọi bước. Độ chính xác còn bị ảnh hưởng bởi việc hợp nhánh, mở rộng miền, lời gọi và lựa chọn phân tích nhạy đường đi.

### 6.1. Join và tính lồi

Đối với interval, join là bao khoảng nhỏ nhất chứa hai khoảng đầu vào. Đối với đa diện lồi, join thường dùng **bao lồi** (*convex hull*) của hai đa diện. Nếu tập kết quả thực tế không lồi, bao lồi phải chứa thêm các điểm trung gian.

```text
Nhánh A: (x=0, y=0)
Nhánh B: (x=2, y=2)

Bao lồi chứa cả (x=1, y=1), dù đây không là trạng thái từ nhánh A/B.
```

Để giữ thông tin “A **hoặc** B”, analyzer có thể cần phân tích dạng **disjunctive domain** (hợp nhiều trạng thái), hoặc giữ các nhánh riêng lâu hơn. Điều này làm số trạng thái tăng; trong trường hợp xấu, số đường đi có thể tăng theo cấp số mũ.

### 6.2. Widening ở vòng lặp

```java
static long countUp(long upper) {
    long x = 0;
    while (x < upper) {
        x++;
    }
    return x;
}
```

Một phân tích khoảng giả định toán học không giới hạn có thể thấy các xấp xỉ tăng dần `[0,0]`, `[0,1]`, `[0,2]`, ... tại đầu vòng lặp. Để tránh lặp vô hạn trên miền không hữu hạn, công cụ có thể dùng **widening** đưa cận trên thành `+∞` (hoặc một xấp xỉ lớn hơn) và sau đó dùng **narrowing** hay điều kiện vòng lặp để tinh chỉnh nếu thuật toán hỗ trợ.

Trong chính ví dụ này, `x` bắt đầu từ 0 và chỉ tăng khi `x < upper` với `upper` nằm trong phạm vi `long`, nên vòng lặp **không gây tràn `long`**; khi `upper <= 0`, vòng lặp không chạy. Tuy nhiên, một phép widening thô vẫn có thể làm mất cận hữu hạn trước khi bộ phân tích dùng điều kiện dừng để tinh chỉnh. Với những vòng lặp khác không có bảo vệ giới hạn chặt, vẫn phải kiểm tra overflow trước khi áp dụng suy luận trên số nguyên toán học cho `long`.

Miền quan hệ cũng cần cơ chế hội tụ và thường bị **mất một số ràng buộc do widening**. Do đó nâng cấp miền không bảo đảm cảnh báo nào cũng biến mất.

### 6.3. Độ nhạy đường đi và ngữ cảnh gọi

**Path sensitivity** (phân biệt đường đi) và **context sensitivity** (phân biệt ngữ cảnh gọi) là các lựa chọn khác với họ miền số học. Một engine dùng interval nhưng giữ hai nhánh riêng có thể chứng minh một số tính chất mà một engine quan hệ đã hợp nhánh sớm không chứng minh được.

Tương tự, nếu một phương thức nhận `x` từ nhiều caller với hợp đồng khác nhau, ngay cả miền DBM cũng có thể mất thông tin nếu các ngữ cảnh gọi bị hợp lại quá sớm.

Độ chính xác thực tế là kết quả của **miền + mô hình luồng điều khiển + độ nhạy đường đi + mô hình lời gọi/heap + thuật toán hội tụ**.

## 7. Giới hạn ngữ nghĩa cần chú ý riêng với Java

Nhiều miền quan hệ được giới thiệu trên số nguyên **toán học** hoặc số thực. Java lại có các ngữ nghĩa phải được tính đến:

| Đặc điểm Java | Hệ quả đối với kết luận phân tích |
| --- | --- |
| `int`, `long` tràn số | `x + 1 > x` không luôn đúng; `Integer.MAX_VALUE + 1` thành `Integer.MIN_VALUE`. |
| Ép kiểu số | Chuyển `long` sang `int` có thể mất bit; quan hệ tuyến tính trước ép kiểu không còn giữ nguyên. |
| `float`/`double` | Có `NaN`, `±Infinity`, dấu âm của 0 và lỗi làm tròn; suy luận số thực chuẩn không tự động đúng. |
| Lời gọi thư viện | Một lời gọi có thể có hiệu ứng phụ, ngoại lệ hoặc hợp đồng chưa được mô hình hóa. |
| Tham chiếu và alias | `a.value`, `b.value` có thể là cùng vị trí nếu `a == b`; quan hệ giữa *biến cục bộ* chưa đủ cho heap. |
| Đồng thời | Thread khác có thể thay đổi trạng thái chia sẻ; quan hệ suy ra trong mô hình tuần tự cần điều kiện bổ sung. |
| Ngoại lệ và nhánh ngắn mạch | CFG/IR phải giữ đúng cạnh điều khiển, `finally`, thứ tự đánh giá. |

### Một phản ví dụ tràn `int`

```java
static boolean isGreater(int x) {
    int y = x + 1;
    return y > x;
}
```

Nếu `x == Integer.MAX_VALUE`, `y == Integer.MIN_VALUE` và kết quả là `false`. Một analyzer lưu `y-x=1` trên số nguyên toán học nhưng bỏ qua tràn số sẽ kết luận sai rằng kết quả luôn `true`.

Khi được giới hạn:

```java
static boolean isGreaterWhenSafe(int x) {
    if (x == Integer.MAX_VALUE) {
        throw new IllegalArgumentException("overflow would occur");
    }
    int y = x + 1;
    return y > x;
}
```

Trên những đường **kết thúc bình thường**, phép cộng không tràn và kết luận `y > x` là đúng. Điều kiện bảo vệ là một phần **hợp đồng** cần phân tích; việc một miền quan hệ giữ được đẳng thức toán học không thay thế bước kiểm tra này.

Với `float` hoặc `double`, các phép so sánh còn phải xét `NaN`: bất đẳng thức như `x <= y` có thể đều sai khi một toán hạng là `NaN`. Vì thế không nên giả định các quy tắc của miền khoảng số thực áp dụng nguyên vẹn cho mọi kiểu Java.

## 8. Chọn miền trong một bộ phân tích thực tế

Mục tiêu của analyzer là **đủ chính xác để đưa ra cảnh báo có ích với chi phí chấp nhận được**. Một chiến lược thường hiệu quả:

1. **Xác định thuộc tính và nguồn cảnh báo.** Luật kiểm tra giá trị nằm trong khoảng, quan hệ hai biến, tổng ngân sách, điều kiện mod, hay dữ liệu nhạy cảm?
2. **Dùng miền ít tốn kém nhất có khả năng diễn đạt thuộc tính.** Bắt đầu với nullability, dấu, khoảng, đồng dư hoặc tập trạng thái nhỏ nếu chúng đủ.
3. **Chỉ nâng cấp cho các điểm cần quan hệ.** Ví dụ, giữ ràng buộc `index < length` quanh logic duyệt mảng, thay vì đưa mọi biến của dự án vào đa diện chung.
4. **Phân vùng biến liên quan.** Những biến ít tương tác có thể phân tích riêng; cần thận trọng để không bỏ sót tương quan xuyên vùng.
5. **Giới hạn chi phí.** Đặt ngân sách thời gian/bộ nhớ hoặc giới hạn số ràng buộc, chọn widening thích hợp, và trả trạng thái bảo thủ khi hết ngân sách thay vì tự khẳng định an toàn.
6. **Đo kết quả trên mã thực.** So sánh số cảnh báo được xác nhận, false positive, thời gian quét, mức tiêu thụ bộ nhớ và số trường hợp lỗi thực bị bỏ sót.

### 8.1. Kết hợp nhiều miền

Một **tích** (*product*) của các miền có thể giữ thông tin từ nhiều góc nhìn. Ví dụ:

```text
Intervals:    x in [0, 100]
Congruences:  x is even
```

Hai thông tin này cùng được giữ; một **reduced product** còn cho phép truyền thông tin qua lại giữa các miền để loại bỏ trạng thái bất khả thi. Ví dụ, nếu khoảng bị thu hẹp thành `[3,3]` nhưng miền đồng dư yêu cầu `x` chẵn, bộ phân tích có thể kết luận trạng thái không tới được nếu reduction được triển khai phù hợp.

Tương tự, interval + DBM có thể phối hợp cận đơn và quan hệ hiệu. Tuy nhiên, ghép miền không tự động bảo đảm chi phí thấp; nó cũng có thể tạo thêm bước giảm và làm phép hợp nhất phức tạp hơn.

### 8.2. Phân tích phân tầng trong IDE, build và CI

| Vị trí chạy | Cách cân bằng thường hợp lý |
| --- | --- |
| **IDE** | Kiểm tra cú pháp, kiểu, nullability và các miền đơn giản để phản hồi nhanh; phân tích quan hệ cục bộ khi chi phí thấp. |
| **Build** | Chạy dataflow trên phương thức hoặc bytecode đã biên dịch với classpath, hợp đồng API đầy đủ. |
| **CI / pull request** | Có thể dành thêm ngân sách cho quy tắc quan trọng và phân tích quan hệ ở đoạn mã thay đổi; dùng bằng chứng để quyết định cảnh báo nào chặn tích hợp. |
| **Quét chuyên sâu** | Tăng phạm vi, nhạy đường đi/ngữ cảnh và miền quan hệ khi bài toán yêu cầu, có chiến lược xử lý timeout. |

Các cấu hình này là **gợi ý thiết kế**, không khẳng định một công cụ Java cụ thể tự sử dụng DBM, octagon hoặc polyhedra. Một số công cụ dùng symbolic execution, SMT, SSA, miền tự thiết kế hoặc heuristics. Cần xem tài liệu và cấu hình thật của công cụ; chạy `mvn verify` hoặc `gradlew check` chỉ kích hoạt các plugin/tác vụ đã được nối vào quy trình.

## 9. Đọc cảnh báo dựa trên mức thông tin đã bị mất

Khi công cụ báo rằng một nhánh nguy hiểm **có thể** xảy ra, hãy truy tìm:

- **Giá trị từng biến:** công cụ biết khoảng/cờ null/taint nào tại điểm sử dụng?
- **Quan hệ giữa các biến:** có bất biến như `y=x+1`, `index<size` hay `sum=price+shipping` mà miền đang dùng không lưu không?
- **Điểm hợp nhánh:** có phép join đã tạo cặp giá trị không xảy ra cùng nhau?
- **Vòng lặp:** widening có loại cận hoặc ràng buộc hữu ích?
- **Ngữ nghĩa Java:** kết luận có dựa trên giả định không tràn, không ngoại lệ hoặc không thay đổi heap?
- **Bằng chứng từ chương trình thật:** có thể tái hiện lỗi bằng đầu vào hợp lệ, hoặc chứng minh nhánh bị báo không khả thi theo hợp đồng?

Nếu cảnh báo là false positive do thiếu tương quan, lựa chọn tốt có thể là **cung cấp hợp đồng/invariant**, cấu trúc lại mã để bộ phân tích thấy rõ bất biến, dùng một checker thích hợp hơn hoặc suppress **đúng cảnh báo** kèm căn cứ. Không nên thay logic đúng chỉ để xóa cảnh báo.

Ngược lại, **không có cảnh báo** cũng không phải bằng chứng an toàn khi engine có giới hạn về kiểu số, lời gọi, bytecode, phân tích liên thủ tục hoặc mô hình thư viện. Miền mạnh hơn chỉ cải thiện một phần của bài toán.

## 10. Bài tập và lời giải

### Bài 1. Khoảng hay quan hệ hiệu?

```java
int x;
int y;
if (flag) {
    x = 2;
    y = 5;
} else {
    x = 7;
    y = 10;
}
if (y <= x) {
    reportProblem();
}
```

**Câu hỏi:** Miền khoảng suy ra các khoảng nào? Miền DBM giữ được quan hệ nào? Nhánh `reportProblem()` có thể thực sự chạy không?

**Lời giải:** Interval nhận `x∈[2,7]` và `y∈[5,10]`, nên vẫn cho phép `x=7,y=5` và không chứng minh được `y>x`. Hai nhánh đều có `y-x=3`; DBM có thể giữ đẳng thức này, chứng minh `y<=x` không thể đúng. Với các phép gán như trên và không có hiệu ứng khác, nhánh `reportProblem()` không thể chạy.

### Bài 2. Chọn miền phù hợp với bất biến

Với các thuộc tính sau, miền nào là lựa chọn trực tiếp phù hợp?

1. `0 <= attempts <= 3`.
2. `end - start <= 50`.
3. `x + y <= 100`.
4. `2*x + 3*y <= 100`.
5. `x % 2 == 0`.

**Lời giải:** (1) Interval; (2) DBM; (3) Octagon; (4) Polyhedra; (5) Parity/congruence. Các miền mạnh hơn có thể biểu diễn một số thuộc tính của miền yếu hơn, nhưng không cần trả chi phí đó nếu thuộc tính mục tiêu đã được chứng minh bằng miền đơn giản.

### Bài 3. Khi đa diện lồi vẫn mất thông tin

Hai nhánh tạo `(x=0,y=0)` hoặc `(x=2,y=2)`.

**Câu hỏi:** Một miền đa diện lồi có giữ được `x=y` không? Có chứng minh `x != 1` chỉ từ bao lồi không?

**Lời giải:** Có thể giữ `x=y` vì mọi điểm trên đoạn nối hai trạng thái đều có `x=y`. Không thể chứng minh `x!=1` từ bao lồi đó vì điểm `(1,1)` nằm trong bao lồi, dù không phải trạng thái thật. Cần miền rời rạc, đồng dư hoặc phân tách nhánh để giữ thêm chi tiết.

### Bài 4. Đánh đổi với tràn số Java

```java
static boolean test(int n) {
    int m = n + 1;
    return m > n;
}
```

**Câu hỏi:** Có thể dùng ràng buộc toán học `m=n+1` để chứng minh kết quả luôn đúng không?

**Lời giải:** Không. Với `n == Integer.MAX_VALUE`, phép cộng tràn về `Integer.MIN_VALUE`, nên kết quả `false`. Bộ phân tích cần mô hình toán học bitvector hoặc kiểm tra điều kiện không tràn. Một miền quan hệ trên số nguyên vô hạn mà không xét kiểu Java có thể không sound cho tính chất này.

### Bài 5. Miền mạnh hơn có giải quyết mọi cảnh báo?

Một bộ phân tích đang dùng interval và thường báo sai về `index < length`. Nhóm chuyển sang DBM nhưng cảnh báo vẫn tồn tại khi `length` là một trường mutable được thay đổi qua lời gọi thư viện.

**Câu hỏi:** Vì sao đổi miền chưa đủ?

**Lời giải:** DBM có thể giữ quan hệ `index-length<0` **nếu** engine biết các giá trị và cập nhật của chúng. Nếu `length` thay đổi qua alias/lời gọi chưa được mô hình hóa, bộ phân tích vẫn phải coi quan hệ là không chắc chắn. Cần thêm mô hình heap, hợp đồng lời gọi hoặc thông tin về quyền sở hữu và thay đổi trạng thái.

### Bài 6. Cân đối chi phí trong CI

Một dự án lớn có nhiều cảnh báo về giới hạn số học. Miền polyhedra toàn dự án vượt ngân sách quét, trong khi interval chạy rất nhanh nhưng báo dư ở một số hàm tính chỉ số.

**Câu hỏi:** Phương án nào cân bằng độ chính xác và chi phí?

**Lời giải:** Giữ interval cho số đông quy tắc/biến, kích hoạt phân tích quan hệ theo cụm biến ở những hàm liên quan đến chỉ số/độ dài, giới hạn số biến và thời gian, dùng widening hay fallback bảo thủ khi cần. Đo số cảnh báo hữu ích và tài nguyên tiêu thụ trên mã thật trước khi mở rộng phạm vi.

## 11. Tổng kết

1. **Miền không quan hệ** như dấu, khoảng, đồng dư theo từng biến có chi phí thường thấp, nhưng dễ mất các bất biến phụ thuộc nhiều biến.
2. **Miền quan hệ** lưu ràng buộc giữa biến: DBM cho hiệu, octagon cho hiệu/tổng dạng đơn giản, polyhedra cho hệ bất đẳng thức tuyến tính tổng quát.
3. Tại **join**, interval có thể tạo trạng thái giả từ việc ghép độc lập các khoảng; miền quan hệ có thể loại một số false positive nếu giữ được bất biến tương ứng.
4. **Giữ được quan hệ không có nghĩa giữ được mọi đường đi**: bao lồi, widening, thông tin bị hợp ở lời gọi và miền không hỗ trợ phi tuyến vẫn có thể làm mất độ chính xác.
5. **Chi phí tăng theo độ mạnh và số biến**. Chọn miền theo thuộc tính cần chứng minh, theo ngân sách và theo vị trí chạy công cụ.
6. **Ngữ nghĩa Java phải đúng:** overflow, ép kiểu, số thực, alias, ngoại lệ và thư viện có thể làm hỏng kết luận dù miền toán học rất mạnh.
7. Khi đọc cảnh báo, hãy hỏi **ràng buộc nào giữa các biến đã bị mất và vì sao** trước khi sửa mã hoặc đánh giá false positive.

**Kết luận:** Không có miền trừu tượng duy nhất tối ưu cho mọi chương trình và mọi luật. Miền đơn giản giúp phân tích mở rộng quy mô; miền quan hệ cho phép chứng minh các bất biến mà miền đơn giản bỏ lỡ. Giá trị của một công cụ phân tích tĩnh Java nằm ở việc chọn mức trừu tượng **đủ đúng, đủ chính xác và đủ nhanh** cho thuộc tính cần kiểm tra trong IDE, build và CI.
