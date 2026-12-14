# Phân tích có hoặc không giữ quan hệ giữa các biến

Khi xem mã Java, một công cụ phân tích tĩnh có thể biết `x ∈ [1, 10]` và `y ∈ [1, 10]`. Nhưng thông tin đó **không trả lời được** câu hỏi “`x` có luôn bằng `y` không?”. Hai biến có cùng khoảng giá trị vẫn có thể mang các giá trị khác nhau; hoặc chúng có thể luôn bằng nhau vì được tạo ra từ cùng một phép tính. Để phân biệt, analyzer cần quyết định có **giữ quan hệ giữa các biến** trong trạng thái trừu tượng hay không.

Đó là sự khác nhau giữa **phân tích phi quan hệ** (*non-relational analysis*) và **phân tích quan hệ** (*relational analysis*). Trong chương **Độ nhạy phân tích** thuộc module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, chủ đề này lý giải vì sao một bộ phân tích đã biết khoảng của từng biến vẫn có thể báo sai cảnh báo chia cho 0, điều kiện bất khả thi hoặc truy cập mảng; và tại sao việc tăng độ chính xác phải đánh đổi thời gian, bộ nhớ khi chạy trên mã nguồn, bytecode, IDE, build hoặc CI.

Bài tập trung vào **mối quan hệ giữa giá trị các biến**, đồng thời liên hệ tới CFG, luồng dữ liệu, diễn giải trừu tượng, aliasing, phương thức Java và cảnh báo bảo mật. Không nên đồng nhất “relational” với bất kỳ kỹ thuật nào có chữ “sensitivity”: quan hệ giá trị, độ nhạy đường đi, độ nhạy ngữ cảnh và độ nhạy heap là những trục thiết kế khác nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải ý nghĩa **non-relational domain** và **relational domain** bằng tập trạng thái cụ thể mà chúng biểu diễn.
2. Tính tay một ví dụ trong đó phân tích khoảng của từng biến giữ khả năng giả, còn quan hệ `x == y` hoặc `x - y = 1` cho phép loại đường đi không khả thi.
3. Phân biệt các miền **constant/sign/interval** với **equality, difference constraints, octagons, polyhedra** và hiểu giới hạn từng miền.
4. Giải thích cách **phép gán**, **điều kiện**, **join**, **vòng lặp** và **widening** làm phát sinh, thu hẹp hoặc mất quan hệ.
5. Nhận biết tình huống liên quan array bounds, overflow Java, alias và lời gọi phương thức cần nhiều thông tin hơn hai khoảng đơn.
6. Đánh giá false positive và chi phí độ chính xác khi cấu hình công cụ phân tích trong IDE, build, CI.

## 1. Trạng thái phi quan hệ và trạng thái quan hệ

### 1.1. Phân tích phi quan hệ giữ thông tin riêng cho từng biến

Một miền phi quan hệ điển hình lưu **một giá trị trừu tượng độc lập cho mỗi biến**. Với miền khoảng:

```text
x ∈ [1, 2]
y ∈ [1, 2]
```

Thông tin này cho phép các tổ hợp sau:

```text
(x, y) = (1,1), (1,2), (2,1), (2,2)
```

Dù chương trình thực tế có thể chỉ tạo `(1,1)` hoặc `(2,2)`, hai khoảng riêng lẻ không loại được hai cặp `(1,2)` và `(2,1)`.

**Điểm mạnh:** lưu và tính toán tương đối rẻ; phù hợp nhiều quy tắc cần biết cận riêng của một biến, ví dụ `x >= 0` hay biến nullable. **Điểm yếu:** khi cần so sánh **hai biến**, những tổ hợp giả có thể tạo thêm đường đi và cảnh báo không khả thi.

### 1.2. Phân tích quan hệ giữ ràng buộc giữa các biến

Một trạng thái quan hệ có thể bổ sung:

```text
1 ≤ x ≤ 2
1 ≤ y ≤ 2
x == y
```

Khi đó tập cặp số nguyên được mô tả chỉ còn:

```text
(x, y) = (1,1), (2,2)
```

Quan hệ `x == y` loại những trường hợp “`x=1, y=2`” hoặc “`x=2, y=1`”. Tính chất này hữu ích nếu code có `if (x != y)`, `x - y`, hoặc kiểm tra rằng chỉ số mảng bằng độ dài trừ một.

**Relational analysis không bắt buộc lưu mọi trạng thái cụ thể.** Nó có thể dùng vài bất đẳng thức hoặc phương trình mô tả **một tập trạng thái lớn**. Độ chính xác phụ thuộc **loại quan hệ được miền hỗ trợ**, không chỉ nhãn “relational”.

### 1.3. Tập trạng thái và phép cụ thể hóa

Viết `σ#` cho một trạng thái trừu tượng và `γ(σ#)` cho tập trạng thái cụ thể mà nó có thể đại diện.

Với trạng thái khoảng phi quan hệ:

\[
\gamma(\{x\mapsto[1,2],\,y\mapsto[1,2]\})
=\{(1,1),(1,2),(2,1),(2,2)\}.
\]

Với trạng thái quan hệ tương ứng:

\[
\gamma(\{1\le x\le2,\;1\le y\le2,\;x=y\})
=\{(1,1),(2,2)\}.
\]

Miền phi quan hệ kiểu **tích Descartes** (*Cartesian product*) không ghi được sự phụ thuộc giữa giá trị các biến. Miền quan hệ có thể biểu diễn **một phần** sự phụ thuộc ấy; có miền quan hệ mạnh hơn miền khác.

**Chú ý về soundness:** một phép phân tích bao trên (*over-approximation*) phải chứa mọi trạng thái thực sự khả thi theo mô hình. Loại các cặp `(1,2)` và `(2,1)` chỉ hợp lệ nếu có **bằng chứng** rằng chúng không thể xuất hiện. Miền quan hệ được thiết kế để giữ chứng cứ đó khi các phép chuyển và join cho phép.

## 2. Ví dụ Java: hai biến luôn bằng nhau nhưng khoảng không chứng minh được

Đoạn sau biên dịch được khi nằm trong một class Java:

```java
static int equalAfterBranches(boolean firstBranch) {
    int x;
    int y;

    if (firstBranch) {
        x = 1;
        y = 1;
    } else {
        x = 2;
        y = 2;
    }

    if (x != y) {
        throw new IllegalStateException("impossible");
    }
    return x - y;
}
```

**Hành vi thật:** trong nhánh `true`, cặp `(x,y) = (1,1)`; trong nhánh `false`, cặp `(x,y) = (2,2)`. Vì thế `x != y` **luôn sai**, ngoại lệ này không thể ném trên đường hoàn tất bình thường đến điều kiện và phương thức trả `0`.

### 2.1. Phân tích theo CFG

```text
                 [firstBranch?]
                  /          \
                true         false
                 |             |
           [x=1; y=1]     [x=2; y=2]
                 |             |
                 +------+------+
                        |
                    [J: join]
                        |
                    [x != y?]
                    /       \
                  true      false
                   |           |
                 [throw]   [return x-y]
```

Tại `J`, bộ phân tích phải hợp nhất thông tin từ hai nhánh. Nếu chỉ giữ hai khoảng:

| Điểm | `x` | `y` | Điều biết được |
|---|---|---|---|
| Sau nhánh `true` | `[1,1]` | `[1,1]` | `x == y` |
| Sau nhánh `false` | `[2,2]` | `[2,2]` | `x == y` |
| Sau join **phi quan hệ** | `[1,2]` | `[1,2]` | **Không chứng minh** `x == y` bằng hai khoảng độc lập |
| Sau join **có giữ quan hệ bằng nhau** | `[1,2]` | `[1,2]` | **Vẫn giữ** `x == y` |

Nếu tính `x - y` bằng phép trừ khoảng độc lập:

\[
[1,2]-[1,2]=[-1,1].
\]

Khoảng `[-1,1]` chứa các kết quả `-1` và `1` vốn **không bao giờ xảy ra** ở code này. Một analyzer chỉ dùng các khoảng ấy có thể xem nhánh `x != y` là khả thi và giữ cạnh `throw`. Nếu công cụ báo “possible exception” hoặc không loại được dead branch, đó có thể là **false positive do mất quan hệ khi join**.

Nếu giữ bất biến `x=y`, analyzer suy ra:

\[
x-y=0\quad\Rightarrow\quad (x\ne y)=\text{false}.
\]

Vì vậy, nhánh ném ngoại lệ có thể được loại bỏ.

### 2.2. Không nên suy luận rằng công cụ nào chỉ dùng interval cũng luôn báo sai

Một công cụ có thể lưu **hai trạng thái đường đi tách biệt**, áp dụng constant propagation, symbolic execution, SSA/def–use, hoặc một rule riêng nhận ra cả hai nhánh đều gán bằng nhau. Những kỹ thuật đó **cũng có thể chứng minh điều kiện bất khả thi** mà không nhất thiết sử dụng một miền polyhedra tổng quát.

Kết luận đúng là: **trạng thái chỉ gồm hai khoảng độc lập tại điểm hợp nhất không chứa đủ bằng chứng `x==y`**. Độ chính xác của **toàn công cụ** còn phụ thuộc những kỹ thuật khác mà nó kết hợp.

## 3. So sánh các miền trừu tượng

Trong diễn giải trừu tượng, **miền** quyết định loại thông tin được giữ và phép toán nào có thể diễn giải chính xác. Các tên sau chỉ những họ miền thông dụng, không có nghĩa mọi công cụ dùng đúng một trong chúng.

| Miền trừu tượng | Ví dụ thông tin có thể lưu | Quan hệ giữa nhiều biến? | Tình huống phù hợp |
|---|---|---|---|
| **Constant propagation** | `x = 5` hoặc `UNKNOWN` | Thường không, nếu chỉ lưu hằng riêng từng biến | Điều kiện hằng, dead branch |
| **Sign** | `x < 0`, `x = 0`, `x > 0` hoặc tổ hợp dấu | Không trong biểu diễn từng biến độc lập | Kiểm tra dấu, mẫu số bằng 0 |
| **Interval** | `x ∈ [0,10]` | Không trong một tích khoảng thuần túy | Kiểm tra cận, số âm, overflow gần đúng |
| **Congruence** theo biến | `x ≡ 0 (mod 2)` | Thường không nếu mỗi biến độc lập | Chẵn/lẻ, chia hết |
| **Equality / symbolic facts** | `x = y`, `z = x + 1` tùy hệ | Có, theo dạng quan hệ được hỗ trợ | Giữ quan hệ sao chép, giá trị suy dẫn |
| **Difference-Bound Matrices (DBM)** | `x - y ≤ 3` | Có: quan hệ hiệu hai biến | Cận hiệu, quan hệ thứ tự |
| **Octagon** | `±x ± y ≤ c` | Có: hiệu hoặc tổng hai biến với hệ số ±1 | Cận x+y, x-y, dấu |
| **Convex polyhedra** | `2x + 3y ≤ 20` | Có: bất đẳng thức tuyến tính tổng quát | Bất biến tuyến tính phức tạp |

### 3.1. Miền chênh lệch (difference constraints / DBM)

Miền DBM giữ các ràng buộc có dạng:

\[
x-y\le c.
\]

Một đẳng thức `x-y=1` được biểu diễn bằng **hai bất đẳng thức**:

\[
x-y\le1\qquad\text{và}\qquad y-x\le-1.
\]

DBM phù hợp để chứng minh `x<y` hay `x=y+1` khi thao tác và kiểu cho phép. Nhưng DBM thông thường không trực tiếp diễn tả `x+y=10` vì ràng buộc này chứa **tổng** hai biến.

### 3.2. Miền octagon

Miền octagon lưu bất đẳng thức:

\[
\pm x\pm y\le c.
\]

Nó có thể giữ `x+y=10` thông qua hai cận của tổng, hoặc giữ `x-y≤3`. Tuy nhiên, nó không biểu diễn trực tiếp mọi quan hệ như `2x+3y≤20`; ràng buộc tuyến tính đó cần miền tổng quát hơn hoặc một phép xấp xỉ.

### 3.3. Miền polyhedra

Convex polyhedra có thể giữ hệ bất đẳng thức tuyến tính:

\[
a_1x_1+a_2x_2+\cdots+a_nx_n\le c.
\]

Độ biểu đạt mạnh hơn thường kéo theo phép join, loại biến, kiểm tra rỗng và widening tốn kém hơn. Hơn nữa, **convex** nghĩa là miền có thể giữ thêm các điểm nằm trong bao lồi giữa những trạng thái thật sự. Miền quan hệ **không tự đồng nghĩa chính xác tuyệt đối**, nhất là khi tính trên số nguyên máy, có nhánh rời rạc, alias hoặc phi tuyến.

### 3.4. Một phép join làm mất thông tin khác nhau ở các miền

Hai đường đi tạo `(x,y)=(0,10)` và `(10,0)`:

- **Interval:** `x∈[0,10]` và `y∈[0,10]`, không giữ quan hệ.
- **DBM hiệu đơn giản:** có thể giữ cận hiệu nhưng không diễn đạt trực tiếp `x+y=10`.
- **Octagon:** có thể giữ chính xác quan hệ `x+y=10` dưới dạng tổng và các cận bổ sung.
- **Polyhedra:** cũng có thể giữ `x+y=10`, nhưng bao lồi chứa các điểm trung gian; nếu chương trình chỉ cho phép hai cặp đầu mút, kết quả vẫn là xấp xỉ.

Một nhánh có thể là **không khả thi** dựa trên quan hệ tổng nhưng vẫn **khả thi theo mô hình DBM**. Chọn miền nên dựa vào **thuộc tính cần chứng minh**, không chỉ việc miền được gọi là relational.

## 4. Hàm chuyển cho phép gán: xây dựng và làm mất quan hệ

Một công cụ phân tích đi qua các thao tác chương trình bằng **hàm chuyển trừu tượng** (*abstract transfer functions*). Miền quan hệ cần cập nhật không chỉ giá trị của biến đích mà cả **những ràng buộc có chứa nó**.

### 4.1. Gán `y = x`

Giả sử trước phép gán:

```text
x ∈ [2, 5]
y ∈ [100, 200]
```

Sau `y = x`:

- Một phép phân tích khoảng biết `x∈[2,5]` và cập nhật `y∈[2,5]`.
- Một miền quan hệ còn có thể lưu `y = x`.

Đối với hai biến local `int` và không có thao tác ghi lại giữa hai lần đọc, fact `y=x` là **bằng chứng mạnh hơn** hai khoảng đồng cận. Nếu sau đó `x` đổi giá trị, phải **loại hoặc cập nhật** quan hệ tùy thao tác.

### 4.2. Gán `x = y + 1`

Nếu `y∈[0,10]`, theo **số nguyên toán học** và giả sử không tràn kiểu máy:

```text
y ∈ [0,10]
x = y + 1

Phi quan hệ:
    y ∈ [0,10]
    x ∈ [1,11]

Có quan hệ:
    y ∈ [0,10]
    x ∈ [1,11]
    x - y = 1
```

Khi gặp điều kiện `x <= y`:

- Hai khoảng cho phép các cặp giả, ví dụ `x=1, y=10`, nên **chưa chứng minh** điều kiện luôn sai.
- Quan hệ `x-y=1` suy ra `x>y`, do đó cạnh `x<=y` là **bất khả thi**.

Ví dụ Java có guard để kết luận không bị phá bởi overflow:

```java
static int positiveGap(int n) {
    if (n < 0 || n > 10) {
        return -1;
    }

    int y = n;
    int x = y + 1;

    if (x <= y) {
        throw new IllegalStateException("unreachable for n in [0,10]");
    }
    return x - y; // 1
}
```

Ở nhánh đi qua guard, `n∈[0,10]`, nên `y+1` thuộc `[1,11]` và không tràn `int`. Với mô hình quan hệ phù hợp, `x-y=1` là invariant đủ để loại nhánh ném ngoại lệ. Một analyzer có thể đạt kết luận tương tự qua symbolic substitution thay vì full DBM.

### 4.3. Gán lại một biến phải hủy ràng buộc cũ

```java
static boolean afterUpdate(int n) {
    int x = n;
    int y = x;

    x = x + 1;

    return x == y;
}
```

Ngay sau `y = x`, hai biến bằng nhau. Nhưng `x = x + 1` làm giá trị `x` mới khác `y` với số nguyên `int` Java (kể cả khi phép cộng tràn, `x` mới không bằng `x` cũ đối với cộng 1 modulo `2^32`). Analyzer **không được giữ fact cũ `x=y`** rồi suy ra kết quả `true`.

Hàm chuyển quan hệ đúng phải chuyển fact về dạng `x = y + 1` theo ngữ nghĩa số nguyên máy, hoặc nếu miền không xử lý được, **loại fact lỗi thời** và giữ mô hình bao trên. Khi gán vào một local xác định rõ, có thể mạnh dạn cập nhật local; với ghi heap qua nhiều alias, cần thận trọng hơn (mục 9).

## 5. Điều kiện là cơ hội thu hẹp quan hệ

Một điều kiện trong CFG tạo hai cạnh. Bộ phân tích áp dụng `assume#` hoặc phép lọc để giữ các trạng thái phù hợp trên từng cạnh.

```java
static int compare(int x, int y) {
    if (x < y) {
        return y - x;
    }
    return 0;
}
```

Ở cạnh `true` của `x<y`, điều đúng là `x-y≤-1` đối với `int` và khi hiểu quan hệ như trên các giá trị được đọc tại guard. Điều này giúp biết `y-x` là số dương **về mặt toán học**, nhưng cần cẩn thận vì phép trừ `int` Java vẫn có thể tràn số nếu hai toán hạng ở hai đầu miền. Đừng chuyển kết luận toán học trực tiếp thành “`return y-x` chắc chắn dương” khi chưa bảo đảm không overflow.

### 5.1. Lọc phi quan hệ chỉ thu hẹp từng cận

Giả sử `x∈[0,10]`, `y∈[0,10]` và đang ở nhánh `x<y`. Một phép lọc khoảng có thể suy ra:

```text
x ∈ [0,9]
y ∈ [1,10]
```

Đây là thu hẹp **hữu ích**, nhưng trạng thái khoảng vẫn chứa các cặp `x=9, y=1`, không thỏa `x<y`. Miền quan hệ có thể bổ sung:

```text
x - y <= -1
```

và giữ chúng đến những lệnh kế tiếp, trừ khi phép ghi hay join làm mất hiệu lực.

### 5.2. Short-circuit phải được mô hình đúng

```java
static boolean safe(String text) {
    return text != null && text.length() > 0;
}
```

Vế phải của `&&` chỉ chạy nếu `text != null`. Nullness là thuộc tính trên một reference, nhưng **quan hệ giữa điều kiện và trạng thái tại call site** mới cho biết có dereference null hay không. Một analyzer không nhất thiết cần polyhedra để chứng minh guard này: flow/path-sensitive nullness là đủ.

Ngược lại, `text == null && text.length() > 0` không an toàn khi `text` null. Đừng coi mọi điều kiện chứa `!= null` hoặc `== null` là bằng chứng an toàn mà không xem **cạnh nào dẫn tới phép gọi**.

### 5.3. Quan hệ phải gắn đúng đối tượng và đúng thời điểm

```java
static boolean safeOnce(java.util.function.Supplier<String> supplier) {
    String value = supplier.get();
    return value != null && value.length() > 0;
}

static boolean riskyTwice(java.util.function.Supplier<String> supplier) {
    return supplier.get() != null && supplier.get().length() > 0;
}
```

Ở `safeOnce`, guard và dereference dùng **cùng local `value`**. Ở `riskyTwice`, `get()` có thể trả hai giá trị khác nhau, kể cả null ở lần thứ hai. Không được coi hai lần gọi như cùng một giá trị chỉ vì **cùng tên method**. Phân tích quan hệ sound phải phân biệt kết quả của mỗi lần gọi và mọi side effect có liên quan.

## 6. Join, nhánh rời rạc và mất quan hệ

Trong CFG, hai đường đi có thể hợp nhất tại một block. Hàm `join#` phải giữ **bao phủ** tất cả trạng thái của các nhánh, nhưng không nhất thiết có khả năng biểu diễn **phép hợp chính xác**.

### 6.1. Quan hệ có thể được bảo toàn qua hai nhánh

Với ví dụ `equalAfterBranches`:

```text
Nhánh true:   (x,y) = (1,1)
Nhánh false:  (x,y) = (2,2)

Join intervals:
    x ∈ [1,2], y ∈ [1,2]
    // Mất x == y.

Join quan hệ giữ equality:
    1 ≤ x ≤ 2, 1 ≤ y ≤ 2, x = y
    // Chứng minh x != y luôn false.
```

Hai nhánh có cùng bất biến `x=y`, vì thế một phép join quan hệ hỗ trợ equality có thể giữ invariant chung ấy.

### 6.2. Quan hệ cũng có thể bị mất tại join

```java
static int choose(boolean flag) {
    int x;
    int y;
    if (flag) {
        x = 0;
        y = 10;
    } else {
        x = 10;
        y = 0;
    }
    return x + y;
}
```

Ở cả hai nhánh, `x+y=10` và giá trị trả về là `10`.

- Interval join: `x∈[0,10]`, `y∈[0,10]` → tính `x+y∈[0,20]`.
- Octagon/polyhedra có thể giữ `x+y=10` → suy ra kết quả `10`.
- Nhưng ngay cả miền polyhedra convex vẫn giữ **các điểm trung gian** trên đoạn thẳng `x+y=10` mà code này không tạo: kết quả về tổng vẫn chính xác, còn kết luận khác về từng giá trị có thể không chính xác.

Với những quan hệ mang tính **rời rạc hoặc phi lồi**, một miền convex có thể không chứng minh được mọi tính chất. Phân tích **disjunctive/path-sensitive** có thể giữ riêng hai trạng thái để tránh mất thông tin, đổi lại nguy cơ số đường đi tăng rất nhanh.

## 7. Vòng lặp: invariant quan hệ, fixpoint và widening

Nếu một phép lặp cập nhật nhiều biến cùng quy luật, **quan hệ giữa chúng** có thể là invariant mạnh nhất để kiểm tra an toàn, ngay cả khi mỗi biến riêng lẻ có khoảng khá rộng.

```java
static int loopTogether() {
    int x = 0;
    int y = 0;

    while (x < 10) {
        x++;
        y++;
    }

    if (x != y) {
        throw new AssertionError("same increments");
    }
    return y; // 10
}
```

Trong vòng lặp này:

1. Ban đầu `x=y=0`.
2. Nếu `x=y` trước thân vòng, cả `x` và `y` tăng 1, nên sau thân vòng vẫn `x=y`.
3. Guard `x<10` khiến vòng chỉ chạy 10 lần với các giá trị nhỏ, không overflow.
4. Sau cạnh thoát, `x=y=10`.

### 7.1. Phân tích phi quan hệ thấy gì?

Bằng miền khoảng, một solver có thể đạt trạng thái gần:

```text
Tại đầu vòng:
    x ∈ [0,10]
    y ∈ [0,10]

Tại cạnh thoát x >= 10:
    x = 10
    y ∈ [0,10]   // Nếu đã mất quan hệ x == y.
```

Khi đã gộp trạng thái, hai khoảng không đủ để kết luận `y=10` và nhánh `x!=y` bất khả thi. Đây là một **giới hạn precision**, không đồng nghĩa solver chưa hội tụ.

### 7.2. Phân tích quan hệ giữ invariant

Nếu miền lưu `x-y=0` và các hàm chuyển cho `x++`, `y++` bảo toàn mối quan hệ qua **toàn thân vòng**, nó có thể chứng minh:

```text
Invariant tại đầu vòng: x == y, 0 <= x <= 10

Exit: x >= 10
Suy ra: x = 10 và y = 10
```

Lưu ý **tại vị trí giữa hai lệnh tăng** trong thân vòng, `x` đã tăng còn `y` chưa tăng, nên `x==y` **không còn đúng tạm thời**. Bất biến được xét **ở đầu vòng** sau khi hoàn tất cả hai phép tăng, không phải ở mọi instruction của chương trình.

### 7.3. Widening cũng có thể làm mất quan hệ

Một solver dùng miền quan hệ mạnh nhưng áp dụng **widening** rộng tại đầu vòng có thể bỏ ràng buộc `x-y=0` để bảo đảm hội tụ. **Narrowing** sau đó có thể lấy lại một phần thông tin, nhưng không bảo đảm khôi phục mọi quan hệ đã mất.

Vì vậy, nhãn “relational” không bảo đảm mọi cảnh báo liên quan nhiều biến sẽ biến mất. Cần xem **transfer, join, widening, narrowing, vị trí áp dụng và chính sách theo dõi invariant**.

## 8. Cận mảng và độ dài: tình huống thực tế trong Java

Các quy tắc array-bounds cần chứng minh ràng buộc giữa **chỉ số** và **độ dài mảng**. Đây là một trường hợp mà giữ quan hệ thường mang giá trị rõ rệt.

```java
static int lastOrDefault(int[] values) {
    if (values == null || values.length == 0) {
        return -1;
    }

    int length = values.length;
    int index = length - 1;

    return values[index];
}
```

Đoạn code an toàn với mảng bất kỳ:

- Nếu `values == null`, `||` không đọc `values.length` và trả `-1`.
- Nếu `values.length == 0`, trả `-1`.
- Trên đường còn lại, `values != null` và `length >= 1`.
- `index = length - 1` nên `0 <= index < length`; phép truy cập mảng hợp lệ.
- Độ dài mảng Java không âm và `length >= 1` nên phép trừ 1 không overflow.

### 8.1. Vì sao giữ từng khoảng có thể chưa đủ?

Nếu analyzer chỉ biết `length∈[1,MAX]` rồi tính `index∈[0,MAX-1]`, hai khoảng độc lập **không ghi được ràng buộc `index = length - 1`**. Chúng vẫn mô tả các cặp giả như `length=1, index=100`. Do đó phép kiểm tra `index < length` có thể không được chứng minh bằng hai khoảng đơn thuần.

Một miền quan hệ với `index - length = -1` giải quyết bài toán trực tiếp. Một analyzer dùng SSA/symbolic substitution hoặc rule bounds riêng cũng có thể chứng minh mà không triển khai polyhedra tổng quát.

### 8.2. Thay đổi heap có thể làm mất điều kiện bảo vệ

Trong ví dụ trên, `values` là một local không bị gán lại, còn **độ dài của một array object Java không thay đổi** sau khi được tạo. Đó là các bảo đảm giúp lập luận `length` luôn đúng cho chính object được truy cập.

Nhưng với một getter trả mảng khác nhau hoặc một field chứa mảng có thể bị gán lại, ví dụ:

```java
static boolean hasLast(java.util.function.Supplier<int[]> source) {
    int[] first = source.get();
    if (first == null || first.length == 0) {
        return false;
    }

    int[] second = source.get();
    return second[first.length - 1] > 0;
}
```

Không thể áp dụng điều kiện về `first.length` cho `second`: `source.get()` lần hai có thể trả null hoặc một mảng ngắn hơn. **Quan hệ phải gắn với cùng object**, không chỉ hai lần nhìn thấy cùng cách viết `source.get()`. Đây là nơi relational value analysis cần kết hợp alias/points-to và mô hình lời gọi.

## 9. Quan hệ giá trị khác quan hệ alias và các loại độ nhạy khác

“Giữ quan hệ giữa biến” có thể nhắc tới hai nhóm khác nhau:

- **Quan hệ số/logic:** `x=y`, `x-y≤3`, `index < length`, `validated ⇒ inputIsSafe`.
- **Quan hệ tham chiếu và heap:** `a`, `b` có thể cùng trỏ một object; `a.value` và `b.value` có liên quan vì alias.

Một miền số học như DBM **không tự hiểu Java object identity**, reference `null`, field mutations hay dynamic dispatch. Ngược lại, points-to analysis biết những object có thể alias nhưng không mặc nhiên chứng minh `index = length - 1`.

### 9.1. Các trục phân tích không đồng nhất

| Trục thiết kế | Câu hỏi | Ví dụ |
|---|---|---|
| **Relational vs non-relational** | Có giữ ràng buộc **giữa các biến/giá trị** không? | `x-y=1` hay chỉ `x∈[1,11], y∈[0,10]` |
| **Flow-sensitive vs flow-insensitive** | Có phân biệt trạng thái **trước/sau mỗi lệnh** không? | `x=0; x=5;` tại hai điểm |
| **Path-sensitive vs path-insensitive** | Có giữ thông tin điều kiện và/hoặc các nhánh **riêng** không? | `if(flag)` tạo hai tập trạng thái |
| **Context-sensitive vs context-insensitive** | Có phân biệt cùng callee trong các **ngữ cảnh gọi** không? | `parse` gọi với dữ liệu tin cậy vs không tin cậy |
| **Field/heap-sensitive** | Có phân biệt field, object và vị trí heap không? | `a.value` vs `b.value` |
| **Object-/allocation-sensitive** | Có phân biệt allocation site hoặc ngữ cảnh object không? | Hai instance cùng class, khác điểm tạo |

Một analyzer có thể **flow-sensitive nhưng non-relational**, nghĩa là cập nhật khoảng của từng biến theo từng điểm lệnh nhưng không giữ `x=y`. Một analyzer **path-sensitive** có thể giữ hai trạng thái riêng sau `if`, nhờ vậy tạm thời bảo toàn một số quan hệ dưới dạng disjunction mà không sử dụng một miền số học relational tổng quát.

### 9.2. Quan hệ còn có thể là điều kiện logic

Ví dụ:

```java
static void guarded(String input, boolean shouldValidate) {
    boolean accepted = !shouldValidate || isValid(input);

    if (shouldValidate && accepted) {
        consume(input);
    }
}
```

Các hàm `isValid` và `consume` là API giả định. Từ cú pháp Boolean có thể suy luận rằng khi `shouldValidate==true` và `accepted==true`, lời gọi `isValid(input)` **đã trả true** (giả sử lời gọi hoàn tất bình thường). Đây là một **quan hệ logic qua các biến và kết quả lời gọi**.

Nhưng điều đó **không tự chứng minh** input an toàn: chỉ khi hợp đồng `isValid` thực sự xác nhận đúng chính sách mà `consume` yêu cầu mới có thể sử dụng quan hệ ấy trong phân tích bảo mật. Miền DBM số học không giải quyết trực tiếp hợp đồng validator; cần **predicate abstraction**, method summary, symbolic/path reasoning hoặc một bộ phân tích taint phù hợp.

## 10. Quan hệ qua ranh giới phương thức

Trong chương trình Java thực tế, các biến cần liên hệ có thể nằm trong **caller** và **callee** khác nhau.

```java
static int addOne(int n) {
    return n + 1;
}

static boolean compareFromCaller(int input) {
    if (input < 0 || input > 10) {
        return false;
    }

    int bigger = addOne(input);
    return bigger > input;
}
```

Nếu analyzer biết `input∈[0,10]` tại call site và summary liên phương thức giữ quan hệ:

```text
addOne(n):
    return = n + 1   (theo đường bình thường, giả sử không overflow)

Caller:
    bigger = input + 1
    bigger - input = 1
    bigger > input = true
```

thì có thể chứng minh `compareFromCaller` trả true trên nhánh qua guard.

Nếu summary chỉ nói `addOne` trả một số `int` chưa biết, quan hệ biến–return bị mất. Nếu analyzer trả khoảng `[1,11]` nhưng không giữ quan hệ `bigger=input+1`, so sánh `bigger>input` vẫn có thể không được chứng minh bằng hai khoảng.

Đây là ví dụ **độ chính xác của relational summary** và **context sensitivity** là hai vấn đề liên quan nhưng khác nhau. Một summary có quan hệ nhưng bị dùng với ngữ cảnh đầu vào quá rộng vẫn có thể không đủ để chứng minh một tính chất; ngược lại, inlining hoặc symbolic evaluation có thể phục hồi quan hệ trong một phương thức nhỏ.

### 10.1. Dynamic dispatch có thể làm summary trở nên rộng

Nếu `service.transform(input)` có nhiều implementation theo call graph, kết quả trừu tượng có thể phải hợp tác động của nhiều callee. Một implementation trả `input+1`, implementation khác trả `input-1`: chỉ nhìn kiểu interface chưa thể kết luận quan hệ tăng.

Points-to analysis và phân tích ngữ cảnh giúp chọn tập đích phù hợp. Điều kiện guard trong caller và các cạnh ngoại lệ của callee vẫn cần được mô hình. Giữ quan hệ giữa biến mà **chọn sai callee** không đủ để phân tích sound.

## 11. Điều kiện Java: overflow, số thực và ngoại lệ

Quan hệ toán học có thể không bảo toàn khi áp dụng máy móc cho mọi kiểu Java.

### 11.1. Overflow có thể phá bất đẳng thức

```java
static boolean greaterAfterIncrement(int n) {
    int x = n + 1;
    return x > n;
}
```

Với `n == Integer.MAX_VALUE`, `x == Integer.MIN_VALUE` do overflow `int`, nên phương thức trả `false`. Miền dùng quan hệ `x=n+1` theo **số nguyên toán học không giới hạn** rồi suy ra `x>n` cho mọi `int` là **không sound**.

Để an toàn, analyzer phải:

- Dùng ngữ nghĩa **bit-vector** phù hợp với Java `int`/`long`;
- Hoặc chứng minh không có overflow trong miền đầu vào;
- Hoặc nới kết quả về một tập đủ bao phủ giá trị có thể xảy ra.

Trong ví dụ `positiveGap` ở mục 4, guard `n∈[0,10]` là lý do phép suy luận `x=y+1` an toàn.

### 11.2. Số thực khác số nguyên

```java
static boolean sameBySubtraction(double x) {
    return x - x == 0.0;
}
```

Với `x == Double.NaN` hoặc `x` là vô cực, `x-x` cho `NaN` và phép so sánh với `0.0` trả `false`. Một phép biến đổi đại số `x-x=0` luôn đúng trên **số thực toán học** không phải luôn đúng cho `double` Java.

Ngoài `NaN` và vô cực, còn phải xét sai số làm tròn và `-0.0`. Nếu một analyzer lưu quan hệ theo miền số thực nhưng dùng để chứng minh hành vi `double` mà bỏ các trường hợp này, kết luận có thể sai.

### 11.3. Ngoại lệ làm rẽ đường và ảnh hưởng phép gán

```java
static int compute(int numerator, int denominator) {
    int result = 7;
    result = numerator / denominator;
    return result;
}
```

Nếu `denominator==0`, phép chia nguyên ném `ArithmeticException` **trước khi** phép gán `result` hoàn tất. Trên đường ngoại lệ, `result` vẫn có giá trị `7` nếu chưa có tác dụng phụ khác; trên đường bình thường, `result` nhận thương số.

Một phép phân tích quan hệ phải xử lý **đúng từng cạnh normal/exception**, giữ trạng thái cũ khi RHS chưa hoàn tất và không suy ra ràng buộc trên kết quả không bao giờ được tạo. Với lời gọi phương thức, side effect trước ngoại lệ cũng có thể thay đổi heap.

## 12. Liên hệ với cảnh báo lỗi và bảo mật

Không phải mọi rule đều cần miền quan hệ. Nhưng khi một cảnh báo phụ thuộc **tương quan nhiều biến hoặc nhiều giá trị**, một mô hình quá độc lập thường gây nhiễu.

| Cảnh báo | Quan hệ có ích | Khi không giữ quan hệ có thể xảy ra |
|---|---|---|
| Possible unreachable branch | `x == y` sau hai nhánh gán đồng thời | Giữ nhánh `x != y` không khả thi |
| Array index out of bounds | `index = length - 1` và `length > 0` | Không chứng minh được `index < length` |
| Division by zero | `denominator = numerator - numerator`, hoặc các ràng buộc guard | Không suy ra mẫu số hằng 0 hoặc khác 0 khi chỉ dùng khoảng rộng |
| Inconsistent comparison | `x = y+1` với no-overflow | Coi `x <= y` có thể xảy ra |
| Taint propagation | Quan hệ nguồn–giá trị–kết quả validator/sanitizer | Gộp dữ liệu sạch/bẩn từ các nhánh và báo nguy cơ không khả thi |
| Resource/state checks | Hai reference hoặc hai trạng thái logic liên hệ theo hợp đồng | Không thấy một thao tác trên object được chia sẻ ảnh hưởng lời gọi tiếp theo |

**Đối với bảo mật**, đừng coi false positive nhiều là lý do tắt mọi rule taint. Một đường dữ liệu độc hại chỉ cần khả thi **một lần** để thành rủi ro. Khi nghi ngờ cảnh báo giả, phải xem **đường dữ liệu và điều kiện khả thi** chứ không chỉ việc analyzer dùng non-relational domain.

### 12.1. Quan hệ giữa fact và phân tích may/must

Tại `P`, câu “`x` **có thể** bằng `y`” là một thông tin **may**. “`x` **chắc chắn** bằng `y` trên mọi đường tới `P`” là một thông tin **must**.

Hai khoảng trùng nhau không đủ chứng minh `must(x=y)`. Một miền quan hệ có thể lưu fact `x=y` như một **bất biến chung** của nhiều đường. Tuy vậy, **may-alias/must-alias** giữa các reference lại là bài toán về **danh tính object**; quan hệ số học `x-y=0` không thay thế points-to/heap analysis.

Trong phép phân tích bao trên sound, một trạng thái quá rộng có thể giữ khả năng `x≠y` dù thực tế không có đường nào như vậy, dẫn tới false positive. Nhưng thiếu mô hình cuộc gọi, reflection hoặc ngoại lệ có thể gây **false negative**, dù miền số học có mạnh đến đâu.

## 13. Chi phí và lựa chọn thực tế trong IDE, build, CI

Giữ nhiều ràng buộc không miễn phí. Với `n` biến số, ngay cả DBM dùng biểu diễn ma trận cũng có thể cần số ô **tỷ lệ bậc hai theo `n`**; các phép chuẩn hóa/đóng quan hệ (*closure*) tốn thời gian hơn so với cập nhật một khoảng riêng. Các miền polyhedra tổng quát có thể nặng đáng kể và đôi khi tăng rất nhanh ở trường hợp xấu. Path sensitivity tăng số trạng thái phải giữ khi chương trình có nhiều nhánh.

Một chiến lược thực tế là **chọn độ chính xác theo nhu cầu**:

1. Dùng phân tích khoảng/nullness rẻ cho nhiều rule cơ bản.
2. Bật quan hệ cục bộ ở nơi có phép so sánh giữa biến, bounds check hoặc chứng cứ guard.
3. Chỉ mở rộng context/path sensitivity hoặc symbolic reasoning cho những đường dữ liệu cần kiểm tra sâu.
4. Kết hợp miền (*reduced product*) để chia sẻ fact: nếu biết `x=y` và `x∈[2,5]`, có thể thu hẹp `y∈[2,5]`.
5. Giới hạn thời gian và bộ nhớ; khi vượt ngân sách, trả **unknown** hoặc kết quả bảo thủ theo chính sách công cụ, tránh tự khẳng định “an toàn”.
6. Định kỳ xem lại rule, false positive và version để cân bằng độ bao phủ với khả năng nhóm phát triển xử lý cảnh báo.

Bản chất sản phẩm khác nhau: tool chạy tức thời trong **IDE** thường cần nhanh; phân tích **build/CI** có thể chấp nhận chi phí lớn hơn cho kiểm tra nghiêm ngặt. Nhưng không có quy luật chung “IDE luôn non-relational, CI luôn relational”; cần xem kỹ tài liệu từng rule và cấu hình cụ thể.

### 13.1. Source, bytecode và IR cần thống nhất ngữ nghĩa

| Tầng biểu diễn | Thông tin quan trọng | Nguy cơ khi suy luận quan hệ |
|---|---|---|
| **AST + semantic model** | Symbol, khai báo, toán tử, guard, overload | Lẫn biến cùng tên khác scope hoặc bỏ qua thứ tự đánh giá |
| **JVM bytecode** | `iload`, `istore`, `iadd`, `if*`, `invoke*`, field/array opcodes | Không giữ đúng overflow, stack, exceptional edge |
| **CFG** | True/false, vòng lặp, join, return/throw | Nối trạng thái trên nhánh không khả thi hoặc mất invariant |
| **SSA/IR** | Value version, `phi`, def–use, heap operation | Tưởng `phi` là một giá trị độc lập không có nguồn nhánh; bỏ mất alias/heap |
| **Method summary** | Quan hệ tham số–return, side effects, ngoại lệ | Quên quan hệ qua callee hoặc áp dụng summary của sai implementation |

Khi chạy analyzer trên bytecode, các quan hệ ở mã nguồn vẫn có thể được khôi phục từ định nghĩa và use–def chain. Ngược lại, việc có AST giàu cấu trúc không tự bảo đảm phân tích giữ quan hệ qua mọi nhánh.

## 14. Hướng dẫn điều tra một cảnh báo có vẻ là false positive

Khi công cụ báo ở `if (x != y)`, `array[index]` hoặc tại một sink bảo mật, hãy truy tìm **bằng chứng bị mất ở đâu**:

1. **Xác định điểm chương trình:** cảnh báo ở trước hay sau join, trong nhánh nào, ở đầu vòng hay sau cạnh thoát?
2. **Viết điều kiện thực sự:** ví dụ `x=y` từ hai nhánh, `index=length-1`, hoặc `x=y+1` khi không overflow.
3. **Xem trạng thái công cụ:** nó chỉ lưu hai khoảng hay còn equality/DBM/SSA relation? Có path trace nào minh họa lỗi?
4. **Theo dõi từng phép gán:** quan hệ được tạo ở đâu, có bị kill khi một biến gán lại hoặc khi field bị mutate không?
5. **Kiểm tra join và vòng lặp:** phép hợp nhất có làm mất điều kiện chung, widening có xóa ràng buộc, có nhánh bất khả thi vẫn bị giữ không?
6. **Xác nhận ngữ nghĩa Java:** `int` overflow, `double` NaN, side effect, exception, getter gọi hai lần, array identity, concurrency.
7. **Xem nguồn ngoài và đích gọi:** dependency, classpath, reflection, dynamic dispatch và method summary có đầy đủ không?
8. **Kết luận có chứng cứ:** nếu đường lỗi thực sự khả thi, sửa code. Nếu không, ghi rõ bất biến/điều kiện loại đường giả, cân nhắc annotation, cấu hình hoặc suppression có giải thích.

Một kỹ thuật hữu ích là viết **test tập trung vào ranh giới** của invariant, chẳng hạn `n=0`, `n=10`, `n=Integer.MAX_VALUE` cho bài toán cộng 1. Test giúp kiểm tra giả thiết nhưng **không thay thế chứng minh tất cả đường đi**. Nếu analyzer không thể chứng minh một invariant do giới hạn miền, nhận diện đúng false positive phải dựa vào ngữ nghĩa chương trình, không phải chỉ vài lần chạy thử.

## 15. Bài tập tự kiểm tra

### Bài 1 — Cartesian product và quan hệ bằng nhau

Cho hai nhánh tạo lần lượt `(x,y)=(3,3)` và `(5,5)`. Tại điểm hợp nhất, miền khoảng phi quan hệ ghi gì? Nó còn giữ được `x=y` không? Một miền có quan hệ equality có thể giữ fact gì?

### Bài 2 — Phân tích `x = y + 1`

Giả sử `y∈[0,4]` và biết không overflow. Sau `x=y+1`, tính khoảng của `x` và `y`. Vì sao điều kiện `x<=y` có thể bị coi là khả thi với hai khoảng độc lập nhưng không khả thi khi giữ `x-y=1`?

### Bài 3 — Chọn miền phù hợp

Trong những tính chất sau, tính chất nào biểu diễn trực tiếp bằng DBM dạng `x-y≤c`, tính chất nào cần miền hỗ trợ tổng hoặc hệ số phức tạp hơn?

1. `x-y=4`.
2. `x+y=20`.
3. `2x+3y≤30`.

### Bài 4 — Giữ invariant khi vòng lặp

Trong `loopTogether` ở mục 7, vì sao `x=y` đúng ở **đầu mỗi vòng** nhưng có thể sai **giữa hai lệnh tăng**? Khi nào solver khoảng độc lập có thể báo nhầm nhánh `x!=y` sau vòng?

### Bài 5 — Array bounds

Trong `lastOrDefault`, hãy chỉ ra những điều kiện phải đúng để `values[index]` an toàn. Quan hệ nào giữa `index` và `length` bị mất nếu analyzer chỉ giữ các khoảng độc lập?

### Bài 6 — Overflow và relational analysis

```java
int x = n + 1;
boolean larger = x > n;
```

Cho `n=Integer.MAX_VALUE`. Kết quả `x` và `larger` là gì? Vì sao không được dùng quan hệ số nguyên toán học để kết luận `larger==true` trong mọi trường hợp?

### Bài 7 — Phân biệt các loại độ nhạy

Một công cụ lưu hai trạng thái riêng của mỗi nhánh `if` nhưng chỉ lưu interval cho từng biến trong mỗi trạng thái. Có thể gọi nó **path-sensitive** không? Có nhất thiết là một **relational numerical domain** không?

### Bài 8 — Cảnh báo có thể sai

Một tool báo “possible array index out of bounds” ở `values[length - 1]` sau guard `values != null && values.length > 0`, với `length = values.length` và biến `values` không bị đổi. Nêu ít nhất ba điều cần kiểm tra trước khi xác nhận false positive, và một cách cải thiện thông tin cho analyzer.

### Gợi ý đáp án

- **Bài 1:** Miền khoảng lưu `x∈[3,5]`, `y∈[3,5]` và có thể chứa tổ hợp giả `(3,5)`. Equality domain có thể giữ `x=y` vì cả hai nhánh đều bảo đảm quan hệ ấy.
- **Bài 2:** `x∈[1,5]`, `y∈[0,4]`. Các khoảng cho phép cặp giả `(1,4)`, nhưng `x-y=1` suy ra `x>y` trên mọi cặp thật.
- **Bài 3:** (1) DBM biểu diễn bằng hai bất đẳng thức hiệu. (2) DBM hiệu thông thường không trực tiếp biểu diễn tổng; octagon làm được. (3) Polyhedra tuyến tính tổng quát hoặc miền mạnh tương đương phù hợp hơn.
- **Bài 4:** Sau `x++` nhưng trước `y++`, `x=y+1` tạm thời; sau cả hai lần tăng, invariant `x=y` được khôi phục. Nếu join/widening chỉ giữ `x,y∈[0,10]` mà mất quan hệ, có thể không loại được `x!=y`.
- **Bài 5:** Cần `values≠null`, `length=values.length`, `length>0` và `index=length-1` để suy ra `0≤index<values.length`. Các khoảng riêng không giữ sự phụ thuộc index–length.
- **Bài 6:** `x=Integer.MIN_VALUE`, `larger=false`. Cộng `int` tràn và quấn quanh, khác số nguyên toán học; muốn chứng minh bất đẳng thức phải loại overflow hoặc mô hình bit-vector.
- **Bài 7:** Có thể path-sensitive vì nó giữ những đường điều khiển riêng. Không bắt buộc là relational domain: mỗi trạng thái vẫn là tích của các interval từng biến; việc giữ disjunction có thể cải thiện precision mà không lưu ràng buộc đại số trực tiếp.
- **Bài 8:** Kiểm tra (i) `values` có giữ cùng reference và khác null không, (ii) `length` có thực sự lấy từ đúng array object không, (iii) phép tính `length-1` không overflow và guard loại mảng rỗng không, (iv) method/side effect có thay biến hoặc dữ liệu không, (v) rule dùng quan hệ/SSA/array length model nào. Dùng local ổn định, thêm annotation/contract thích hợp hoặc cải thiện mô hình bounds có thể hỗ trợ analyzer.

## 16. Tóm tắt nguyên tắc

| Câu hỏi | Cách trả lời đúng |
|---|---|
| Hai biến có cùng khoảng, chúng có chắc chắn bằng nhau? | **Không**; cần relation `x=y` hoặc chứng cứ tương đương |
| Một miền quan hệ có luôn chính xác? | **Không**; phụ thuộc dạng ràng buộc, join, widening và ngữ nghĩa Java |
| Giữ `x-y=1` giúp làm gì? | Chứng minh `x>y` khi mô hình số học hợp lệ |
| DBM có biểu diễn trực tiếp `x+y=10` không? | Không theo dạng hiệu chuẩn; octagon/polyhedra có thể |
| Path-sensitive có đồng nghĩa relational không? | **Không**; hai trục độc lập và có thể bổ trợ nhau |
| Tại sao một warning bảo thủ có thể sai? | Trạng thái trừu tượng giữ cặp giá trị/đường đi không khả thi |
| Vì sao cần xét Java bytecode và kiểu? | Overflow, NaN, exceptional edges, alias và calls quyết định quan hệ thực sự |
| Khi nào nên trả giá cho miền mạnh hơn? | Khi quan hệ giữa biến là bằng chứng thiết yếu và lợi ích precision đáng chi phí |

**Ghi nhớ:** phân tích **phi quan hệ** thường biết “`x` có thể nằm ở đâu” và “`y` có thể nằm ở đâu”, nhưng không biết **chúng phụ thuộc nhau như thế nào**. Phân tích **quan hệ** có thể giữ `x=y`, `x-y=1` hoặc các ràng buộc tuyến tính khác, từ đó loại đường đi không khả thi và giảm false positive. Dù vậy, độ chính xác còn phụ thuộc CFG, join, widening, alias, lời gọi và ngữ nghĩa Java. Khi đánh giá một cảnh báo phân tích tĩnh, hãy tìm **quan hệ nào cần để chứng minh**, **bộ phân tích có lưu được nó không**, và **liệu quan hệ ấy thật sự đúng trên mọi đường liên quan**.
