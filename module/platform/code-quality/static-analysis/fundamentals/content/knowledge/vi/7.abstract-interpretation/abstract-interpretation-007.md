# Phép join, meet và cách kết hợp thông tin

Trong chương **Diễn giải trừu tượng** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, hai phép toán **join** và **meet** là chìa khóa để bộ phân tích tĩnh kết hợp thông tin từ những đường chạy khác nhau. Chúng xuất hiện trong phân tích nullness, khoảng giá trị, lan truyền hằng, nguồn dữ liệu không tin cậy, biến đã khởi tạo, liveness và nhiều quy tắc phát hiện lỗi Java.

Mô-đun hướng tới việc hiểu phân tích tĩnh trên mã nguồn và bytecode, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, quy tắc lỗi và nguy cơ bảo mật; đồng thời biết đọc cảnh báo, phân biệt *false positive* và đưa bộ phân tích Java vào IDE, build, CI. Bài này tập trung vào **ý nghĩa toán học và cách áp dụng chính xác của join/meet**, vì sự nhầm lẫn giữa *hợp nhất luồng điều khiển*, *hợp nhất trạng thái* và *phép giao tập hợp* dễ dẫn đến kết luận sai.

## 1. Tại sao cần kết hợp thông tin?

Xét phương thức:

~~~java
static int length(boolean fromCache, String cached, String input) {
    String value;
    if (fromCache) {
        value = cached;
    } else {
        value = input;
    }
    return value.length();
}
~~~

Một công cụ phân tích tĩnh có thể biết `cached` là `NON_NULL`, còn `input` là `MAYBE_NULL`. Khi hai nhánh `if/else` gặp nhau trước `value.length()`, công cụ cần đưa ra **một mô tả duy nhất** đủ bao quát mọi giá trị mà `value` có thể mang:

~~~mermaid
flowchart TD
    A{"fromCache?"} -->|true| B["value = cached: NON_NULL"]
    A -->|false| C["value = input: MAYBE_NULL"]
    B --> D["Điểm hợp nhất: join"]
    C --> D
    D --> E["value: MAYBE_NULL"]
    E --> F["value.length(): cần kiểm tra nguy cơ null"]
~~~

Trong ví dụ, thông tin sau hợp nhất phải cho phép cả trường hợp `null` và không `null`. Nếu công cụ chỉ giữ kết quả an toàn của nhánh `true`, nó có thể bỏ sót `NullPointerException`. Nếu công cụ gộp quá thô, nó có thể phát ra cảnh báo cho một đường thực tế bất khả thi.

**Join** là phép kết hợp thông tin thường được dùng ở những điểm CFG có nhiều đường đi đến trong một phân tích *may* theo thứ tự độ chính xác phù hợp. **Meet** là phép kết hợp theo chiều còn lại của thứ tự đó; nó có thể diễn tả việc áp thêm ràng buộc hoặc là toán tử kết hợp trong những bài toán *must*, tùy cách chọn miền và thứ tự.

Không thể hiểu join/meet chỉ bằng câu “join là hợp, meet là giao” mà bỏ qua **miền trừu tượng và quan hệ thứ tự**.

## 2. Tập trạng thái cụ thể và sự trừu tượng hóa

Chương trình thực chạy với các giá trị **cụ thể**. Ví dụ, biến kiểu `String` tại một thời điểm có thể là `null`, chuỗi `"abc"`, chuỗi rỗng hoặc một trong vô số chuỗi khác. Bộ phân tích không thể liệt kê mọi đối tượng/đường chạy một cách tổng quát.

Thay vì vậy, nó dùng một **miền trừu tượng** (*abstract domain*) gồm ít trạng thái biểu đạt những đặc tính cần quan tâm. Với nullness, ta có thể chỉ cần:

- `NULL`: mọi giá trị được mô tả đều là `null`.
- `NON_NULL`: mọi giá trị được mô tả đều khác `null`.
- `MAYBE_NULL` hay `TOP`: có thể `null` hoặc không.
- `BOTTOM`: tập giá trị rỗng, nghĩa là **không có trạng thái cụ thể khả thi** tại vị trí ấy theo mô hình.

Tưởng tượng chỉ phân loại giá trị theo hai khả năng cụ thể là `null` và `non-null`:

| Trạng thái trừu tượng | Tập khả năng được biểu diễn |
|---|---|
| `BOTTOM`, ký hiệu `⊥` | `∅` |
| `NULL` | `{null}` |
| `NON_NULL` | `{non-null}` |
| `TOP` hoặc `MAYBE_NULL`, ký hiệu `⊤` | `{null, non-null}` |

**Cần phân biệt:** `BOTTOM` trong mô hình này là “không có trạng thái khả thi”, **không phải giá trị Java `null`**. `TOP` là “không biết đủ để phân biệt hai khả năng”, **không phải một giá trị runtime đặc biệt**.

Cặp toán tử **trừu tượng hóa** `α` và **cụ thể hóa** `γ` thường được dùng để diễn đạt quan hệ giữa mô tả trừu tượng và tập trạng thái cụ thể. Một phân tích bảo thủ cần mô tả trừu tượng **bao phủ** những trạng thái cụ thể mà chương trình có thể đạt tới trong phạm vi giả định. Đó là cơ sở của tính **sound** (*không bỏ sót khả năng thực theo mô hình đã xác định*), không có nghĩa mọi cảnh báo sẽ là lỗi thực.

## 3. Thứ tự độ chính xác và lattice

Để biết cách gộp hai trạng thái, trước hết cần xác định quan hệ thứ tự `⊑`.

Trong miền nullness ở trên, ta quy ước:

> `a ⊑ b` nghĩa là **mọi khả năng cụ thể được mô tả bởi a cũng được mô tả bởi b**. Khi ấy `a` thường chính xác hơn hoặc bằng `b`.

Ví dụ `NULL ⊑ TOP`, vì tập `{null}` nằm trong `{null, non-null}`. Nhưng `NULL` và `NON_NULL` **không so sánh được**: không tập nào chứa tập kia.

~~~mermaid
flowchart BT
    B["⊥ BOTTOM: không khả thi"] --> N["NULL"]
    B --> V["NON_NULL"]
    N --> T["⊤ TOP: MAYBE_NULL"]
    V --> T
~~~

Sơ đồ là một **lattice** (dàn có thứ tự) bốn phần tử. Hai phần tử bất kỳ đều có:

- **Join** (*least upper bound*, ký hiệu `a ⊔ b`): cận trên nhỏ nhất theo `⊑`, tức mô tả **ít mất độ chính xác nhất trong miền** nhưng vẫn bao phủ cả `a` lẫn `b`.
- **Meet** (*greatest lower bound*, ký hiệu `a ⊓ b`): cận dưới lớn nhất theo `⊑`, tức mô tả **lớn nhất còn nằm trong cả hai** miền khả năng.

Với cách hiểu bằng tập khả năng và thứ tự bao hàm, có thể hình dung join bằng phép hợp, meet bằng phép giao. Trong một miền trừu tượng khác, kết quả có thể cần **xấp xỉ** vì miền không biểu diễn được tập hợp chính xác.

### 3.1. Các quy tắc tính trong nullness lattice

| `a` | `b` | `a ⊔ b` (join) | `a ⊓ b` (meet) |
|---|---|---|---|
| `NULL` | `NON_NULL` | `TOP` | `BOTTOM` |
| `NULL` | `TOP` | `TOP` | `NULL` |
| `NON_NULL` | `TOP` | `TOP` | `NON_NULL` |
| `NULL` | `NULL` | `NULL` | `NULL` |
| `BOTTOM` | `NON_NULL` | `NON_NULL` | `BOTTOM` |
| `TOP` | `BOTTOM` | `TOP` | `BOTTOM` |

Chẳng hạn:

\[
NULL \sqcup NON\_NULL = TOP
\]

\[
TOP \sqcap NON\_NULL = NON\_NULL
\]

\[
NULL \sqcap NON\_NULL = BOTTOM
\]

Dòng cuối nói rằng **không có giá trị nào vừa chắc chắn `null` vừa chắc chắn khác `null`**. Điều này đặc biệt hữu ích khi lọc điều kiện nhánh. Nó không nói Java sẽ thực hiện một phép tính tên là `meet` ở runtime.

### 3.2. Tính chất đại số quan trọng

Trong một lattice, join và meet có các tính chất:

- **Giao hoán:** `a ⊔ b = b ⊔ a`, `a ⊓ b = b ⊓ a`.
- **Kết hợp:** `(a ⊔ b) ⊔ c = a ⊔ (b ⊔ c)`, và tương tự với meet.
- **Lũy đẳng:** `a ⊔ a = a`, `a ⊓ a = a`.
- **Hấp thụ:** `a ⊔ (a ⊓ b) = a` và `a ⊓ (a ⊔ b) = a`.

Với miền có `⊥` và `⊤`:

\[
a \sqcup \bot = a,\qquad a \sqcap \top = a
\]

\[
a \sqcup \top = \top,\qquad a \sqcap \bot = \bot
\]

Các tính chất này giúp thực hiện và tối ưu thuật toán worklist, nhưng **không thay thế** việc chứng minh hàm chuyển biểu diễn đúng ngữ nghĩa câu lệnh.

## 4. Join tại điểm hợp nhất CFG

Xét:

~~~java
String name;
if (useDefault) {
    name = "guest";               // NON_NULL
} else {
    name = lookupName();          // có thể null
}
System.out.println(name.length());
~~~

Nếu `lookupName()` có thể trả `null`, trạng thái tại hợp nhất là:

~~~text
Nhánh true:   name = NON_NULL
Nhánh false:  name = TOP
                         |
                     join ⊔
                         v
Sau if/else:  name = TOP
~~~

**Vì sao join với `TOP` vẫn là `TOP`?** Vì nhánh thứ hai đã chứa cả hai khả năng `null` và không `null`. Nhánh thứ nhất không loại bỏ khả năng `null` của nhánh thứ hai trong *tập tất cả đường chạy*.

Cần phân biệt **nút hợp nhất** trong đồ thị với **toán tử join** trên dữ liệu. Một nút CFG có nhiều cạnh vào; còn phép join xác định cách hợp nhất trạng thái phân tích **khi thông tin từ các cạnh tới đó**. Điểm hợp nhất có thể không nhận được một số nhánh vì chúng đã `return` hoặc `throw`.

### 4.1. Nhánh kết thúc sớm không tham gia join ở nơi không tới được

~~~java
static int safeLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
~~~

Đường `name == null` kết thúc trước `name.length()`. Trạng thái của nhánh đó **không được join vào trạng thái tại lời gọi** chỉ vì hai câu lệnh nằm trong cùng phương thức.

~~~text
Entry: name = TOP
              |
       name == null?
        /         \
  true: NULL   false: NON_NULL
  return 0      name.length()
       \          /
        [Exit tổng hợp]
~~~

Có thể có điểm hợp nhất tại một nút `Exit` tổng hợp, nhưng không có điểm hợp nhất hai nhánh **trước `name.length()`**. Một công cụ làm sai khả năng đi tới sẽ tạo *false positive* ở đây.

## 5. Meet để tinh chỉnh thông tin theo điều kiện

Trong mô hình **tập các khả năng**, có thể xem điều kiện nhánh như một **ràng buộc** cần giao với trạng thái đầu vào.

~~~java
static void submit(String value) {
    if (value != null) {
        send(value);
    }
}
~~~

Trước `if`, `value = TOP` (có thể null hoặc không). Trên cạnh điều kiện **đúng**, ràng buộc là `NON_NULL`:

\[
TOP \sqcap NON\_NULL = NON\_NULL
\]

Trên cạnh **sai**, ràng buộc là `NULL`:

\[
TOP \sqcap NULL = NULL
\]

Do đó, nếu không có phép gán lại làm mất thông tin, tại `send(value)` trên nhánh đúng bộ phân tích biết `value` khác `null`.

Một trường hợp mâu thuẫn:

~~~java
static void impossible(String value) {
    if (value == null) {
        if (value != null) {
            consume(value); // không khả thi nếu value không thay đổi
        }
    }
}
~~~

Trên nhánh ngoài, `value = NULL`; điều kiện bên trong đòi `NON_NULL`:

\[
NULL \sqcap NON\_NULL = BOTTOM
\]

Kết quả `BOTTOM` có nghĩa **nhánh bên trong không khả thi** theo mô hình đã dùng. Tuy nhiên, không được suy rộng rằng mọi kiểm tra điều kiện trong thực tế có thể thực hiện chỉ bằng meet của một biến: điều kiện về quan hệ giữa nhiều biến, alias, gọi hàm có tác dụng phụ, đa luồng hoặc overflow có thể yêu cầu miền phức tạp hơn.

**Lưu ý kỹ thuật:** việc lọc một nhánh thường được hiện thực bởi **hàm chuyển phụ thuộc cạnh** (*edge transfer/assume*). Phép meet với ràng buộc là ví dụ đúng cho miền tập khả năng ở trên, **không phải công thức cố định cho mọi abstract domain**.

## 6. Join và meet trong miền khoảng giá trị (interval)

Miền nullness chỉ phân biệt hai loại giá trị. Một miền khác phổ biến là **interval**, biểu diễn một tập số nguyên bằng một khoảng liên tục `[l, u]`.

Ví dụ:

- `[1, 5]` biểu diễn các số từ 1 đến 5.
- `[-∞, +∞]` biểu diễn mọi số trong phạm vi mô hình, thường là `TOP`.
- `∅` là `BOTTOM`, không có giá trị khả thi.

Ta dùng thứ tự theo bao hàm tập số nguyên được biểu diễn.

### 6.1. Join của hai khoảng

Với hai khoảng không rỗng:

\[
[l_1,u_1] \sqcup [l_2,u_2]
= [\min(l_1,l_2),\max(u_1,u_2)]
\]

Ví dụ:

\[
[0,2] \sqcup [5,8] = [0,8]
\]

**Giá trị 3 và 4 thực tế không thuộc khoảng nào đầu vào**, nhưng nằm trong `[0,8]`. Miền interval không lưu được tập rời rạc `{0,1,2,5,6,7,8}` chỉ bằng một khoảng. Join chọn **khoảng nhỏ nhất bao phủ cả hai**, chấp nhận mất độ chính xác.

Đó là lý do một phân tích interval bảo thủ đôi khi báo khả năng giá trị ở khoảng mà chương trình không bao giờ tạo ra.

### 6.2. Meet của hai khoảng

Meet tương đương giao hai tập số nguyên, vốn vẫn là khoảng hoặc rỗng:

\[
[l_1,u_1] \sqcap [l_2,u_2]
= [\max(l_1,l_2),\min(u_1,u_2)]
\]

Nếu cận dưới lớn hơn cận trên, kết quả là `BOTTOM`.

Ví dụ:

\[
[0,5] \sqcap [3,10] = [3,5]
\]

\[
[0,2] \sqcap [5,8] = \bot
\]

### 6.3. Diễn giải điều kiện bằng interval

~~~java
static int clampNonNegative(int x) {
    if (x < 0) {
        return 0;
    }
    return x;
}
~~~

Nếu trước điều kiện bộ phân tích biết `x ∈ [-10,10]`, trên cạnh `x >= 0` có thể tinh chỉnh bằng meet:

\[
[-10,10] \sqcap [0,+\infty] = [0,10]
\]

Sau đó, tại `return x` trên nhánh không âm, kết quả thuộc `[0,10]`. Tại `return 0` trên nhánh âm, giá trị trả về là `[0,0]`. Khi join thông tin giá trị trả về của **cả hai nhánh** (giả sử mô hình đưa chúng về một điểm kết quả tổng hợp), thu được `[0,10]`.

Để phân tích Java `int` thực tế, công cụ còn phải tính đúng **giới hạn kiểu 32-bit** và ngữ nghĩa overflow nếu có phép toán số học. Dùng các công thức khoảng trên số nguyên toán học mà không xét tràn số có thể làm suy luận không sound.

## 7. Một ví dụ Java có thể chạy: tính join và meet của nullness

Đoạn mã độc lập sau mô hình hóa bốn trạng thái nullness bằng **mặt nạ hai bit**: bit thứ nhất đại diện khả năng `null`, bit thứ hai đại diện khả năng `non-null`.

- `BOTTOM = 00`: không khả năng nào.
- `NULL = 01`.
- `NON_NULL = 10`.
- `TOP = 11`.

Với biểu diễn tập khả năng này, **OR theo bit** chính là join và **AND theo bit** chính là meet.

~~~java
public class NullnessLatticeDemo {
    enum Nullness {
        BOTTOM(0),
        NULL(1),
        NON_NULL(2),
        TOP(3);

        private final int mask;

        Nullness(int mask) {
            this.mask = mask;
        }

        static Nullness fromMask(int mask) {
            for (Nullness state : values()) {
                if (state.mask == mask) {
                    return state;
                }
            }
            throw new IllegalArgumentException("Invalid mask: " + mask);
        }

        Nullness join(Nullness other) {
            return fromMask(this.mask | other.mask);
        }

        Nullness meet(Nullness other) {
            return fromMask(this.mask & other.mask);
        }
    }

    public static void main(String[] args) {
        Nullness fromIf = Nullness.NON_NULL;
        Nullness fromElse = Nullness.NULL;

        Nullness merged = fromIf.join(fromElse);
        System.out.println("Join two branches: " + merged);

        Nullness whenNotNull = merged.meet(Nullness.NON_NULL);
        System.out.println("On x != null: " + whenNotNull);

        Nullness impossible = Nullness.NULL.meet(Nullness.NON_NULL);
        System.out.println("Contradiction: " + impossible);

        System.out.println("Join with BOTTOM: "
            + Nullness.BOTTOM.join(Nullness.NON_NULL));
    }
}
~~~

Biên dịch và chạy với JDK 11+:

~~~bash
javac NullnessLatticeDemo.java
java NullnessLatticeDemo
~~~

Kết quả dự kiến:

~~~text
Join two branches: TOP
On x != null: NON_NULL
Contradiction: BOTTOM
Join with BOTTOM: NON_NULL
~~~

Đây là **mô hình đại số** nhằm giải thích join/meet. Nó **không tự** đọc mã nguồn, xây CFG, xử lý alias hay chứng minh một lời gọi an toàn. Trong bộ phân tích thực, còn cần liên kết trạng thái tới biến, trường đối tượng, cạnh CFG và định nghĩa của từng thao tác Java.

## 8. Kết hợp nhiều biến: miền tích và tương quan bị mất

Trong một bộ phân tích thực, trạng thái tại nút không chỉ là một giá trị `NULL`. Nó thường là một **ánh xạ từ biến/biểu thức đến trạng thái trừu tượng**, ví dụ:

~~~text
State {
    userId -> NON_NULL
    token  -> MAYBE_NULL
    count  -> [0, 10]
}
~~~

Nếu các miền là độc lập, phép kết hợp thường được tính **theo từng thành phần**:

\[
(\text{x}_1,\text{y}_1) \sqcup (\text{x}_2,\text{y}_2)
= (\text{x}_1\sqcup\text{x}_2,\ \text{y}_1\sqcup\text{y}_2)
\]

Ví dụ:

~~~java
int x;
int y;
if (flag) {
    x = 0;
    y = 1;
} else {
    x = 1;
    y = 0;
}
consume(x, y);
~~~

Sau `if/else`, miền interval độc lập có thể cho:

~~~text
x ∈ [0,1]
y ∈ [0,1]
~~~

Tuy nhiên, hai cặp thực tế chỉ là `(0,1)` và `(1,0)`. Biểu diễn độc lập cũng cho phép `(0,0)` và `(1,1)` — những cặp **không phát sinh** từ hai nhánh này. Ta đã mất **tương quan** `x + y = 1`.

Một miền trừu tượng quan hệ (*relational domain*) có thể giữ bất biến ấy, nhưng thường tốn chi phí hơn. Đây là trao đổi giữa **độ chính xác, hiệu năng và khả năng mở rộng**. Phân tích càng chính xác ở một khía cạnh không có nghĩa tự động chính xác ở mọi khía cạnh khác.

## 9. “Join là hợp, meet là giao” có luôn đúng?

**Không, nếu chưa chỉ rõ thứ tự lattice.** Đây là chỗ dễ nhầm khi đọc tài liệu phân tích luồng dữ liệu.

### 9.1. Với thứ tự theo bao hàm thông thường

Lấy tập các định nghĩa có thể tới một điểm, và quy ước:

\[
A \sqsubseteq B \iff A \subseteq B
\]

Khi đó:

\[
A \sqcup B = A \cup B
\]

\[
A \sqcap B = A \cap B
\]

Bài toán **reaching definitions** dạng *may* thường dùng **hợp** các tập đến từ nhiều tiền nhiệm. Một định nghĩa chỉ cần tới được trên **một** đường là có thể nằm trong kết quả.

### 9.2. Với thứ tự đảo ngược

Bài toán **definite assignment** hỏi biến nào **chắc chắn đã được gán trên mọi đường**. Ở một điểm hợp nhất, thông tin “đã gán chắc chắn” chỉ được giữ nếu xuất hiện ở **mọi** đường vào — nên phải dùng phép **giao tập hợp**.

Ví dụ:

~~~java
int number;
if (flag) {
    number = 1;
} else {
    number = 2;
}
use(number); // đã gán trên cả hai nhánh
~~~

Nếu nhánh thứ hai không gán `number`, ở điểm trước `use(number)` không thể chứng minh biến đã được gán chắc chắn.

Trong **lý thuyết lattice**, ta có thể chọn thứ tự **đảo ngược bao hàm** cho những tập dữ kiện kiểu *must*:

\[
A \sqsubseteq_{\mathrm{rev}} B \iff A \supseteq B
\]

Khi đó, xét đúng theo thứ tự đảo ngược, **join (cận trên nhỏ nhất) là phép giao tập hợp**; còn meet (cận dưới lớn nhất) là phép hợp tập hợp.

Vì vậy, tài liệu có thể nói “kết hợp các nhánh bằng meet” khi đang dùng **thứ tự tập hợp thông thường**, hoặc gọi phép kết hợp đó là **join của lattice đảo chiều**. Hai cách phát biểu có thể mô tả **cùng phép giao** mà không mâu thuẫn, miễn tác giả định nghĩa thứ tự rõ ràng.

### 9.3. Không đồng nhất ba trục phân loại

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Chiều phân tích:** tiến/lùi | Truyền dữ kiện theo chiều cạnh CFG nào? | Reaching definitions tiến, liveness lùi |
| **Định lượng đường đi:** may/must | Có ít nhất một đường hay mọi đường? | May-taint; definite assignment kiểu must |
| **Thứ tự lattice:** `⊑` | Trạng thái nào chính xác hơn/trừu tượng hơn? | Bao hàm hoặc bao hàm đảo ngược |
| **Join/meet toán học** | Cận trên nhỏ nhất/cận dưới lớn nhất theo `⊑`? | Join nullness hoặc meet của khoảng |

Một phân tích **lùi** có thể là *may* (live variables) hoặc *must* (very busy expressions). Một phân tích **tiến** cũng có thể là may hoặc must. **Hướng phân tích tự nó không quyết định join hay meet.**

## 10. Join trong thuật toán worklist và vòng lặp

CFG có vòng lặp dẫn đến chu trình phụ thuộc giữa các nút. Một lần duyệt không chắc đã truyền đủ thông tin. Bộ phân tích thường dùng **worklist** để cập nhật trạng thái cho đến khi đạt **điểm cố định** (*fixed point*).

Trong một phân tích tiến may trên miền có thứ tự theo bao hàm, phác thảo:

~~~text
Khởi tạo state[n] = BOTTOM cho các nút chưa tới
Gán state[entry] = initialState
Đưa entry vào worklist

while worklist chưa rỗng:
    n = lấy một nút
    out = transfer(n, state[n])

    for mỗi cạnh e từ n đến successor s:
        candidate = assume(e, out)   // lọc theo điều kiện nhánh nếu có
        next = join(state[s], candidate)

        if next != state[s]:
            state[s] = next
            đưa s vào worklist
~~~

Quy trình này giải thích vai trò từng phép:

- **Transfer:** mô tả hành động của câu lệnh, ví dụ `x = null` đặt trạng thái x thành `NULL`.
- **Assume/filter:** tinh chỉnh trên cạnh điều kiện, chẳng hạn `x != null` làm trạng thái x thành `NON_NULL` nếu khả thi.
- **Join:** đưa các khả năng từ đường mới vào thông tin đã có ở nút đích.
- **Worklist:** xử lý lại một nút nếu thông tin đầu vào thay đổi.

Đây là pseudocode **cho kiểu phân tích tiến may cụ thể**, không phải khuôn máy móc cho mọi phân tích. Với *must*, chiều truyền lùi, miền đảo thứ tự, nhiều exit hoặc trạng thái trừu tượng phức tạp, phép kết hợp và khởi tạo cần thay đổi cho phù hợp.

### 10.1. Ví dụ vòng lặp làm trạng thái mở rộng

~~~java
int i = 0;
while (i < limit) {
    i++;
}
consume(i);
~~~

Nếu bộ phân tích giữ từng giá trị cụ thể của `i`, các đường qua vòng lặp có thể sinh vô số trạng thái (xét miền số nguyên toán học không bị chặn). Ở miền interval, bắt đầu có thể là `[0,0]`; khi lan truyền qua vòng, có thể sinh các xấp xỉ `[0,1]`, `[0,2]`, ... nếu thiếu thông tin/giới hạn đủ mạnh. Một chuỗi như vậy không tự ổn định sau hữu hạn lần.

Đối với Java `int`, miền giá trị thực là hữu hạn nhưng cực lớn; lặp từng cận vẫn không thực tế. Vì thế, các bộ phân tích thường cần kỹ thuật tăng tốc hội tụ.

### 10.2. Widening khác join

**Widening** (*mở rộng tăng tốc*, ký hiệu thường là `▽`) có thể thay đổi trạng thái mạnh hơn join để buộc các chuỗi xấp xỉ dừng sau hữu hạn bước. Với interval, một quy tắc widening đơn giản có thể nới cận đang tăng thành `+∞` và cận đang giảm thành `-∞`.

Ví dụ khái niệm:

~~~text
trạng thái cũ: [0, 3]
trạng thái mới: [0, 4]

join:        [0, 4]
widening:    [0, +∞]  (với một chính sách widening đơn giản)
~~~

Widening **cố ý mất thêm độ chính xác** để phân tích kết thúc. Một số bộ phân tích dùng **narrowing** sau widening để thu hẹp xấp xỉ, nhưng không có bảo đảm luôn phục hồi được khoảng chính xác nhất.

Điều quan trọng: **widening không phải meet**, và không nên hoán đổi nó với join mà không hiểu yêu cầu về soundness/hội tụ của thuật toán.

## 11. Join/meet trong phân tích bảo mật (taint)

Một bộ phân tích taint đánh dấu giá trị có thể chứa dữ liệu **không tin cậy** và theo dõi cách dữ liệu ấy truyền đến những API nhạy cảm (*sink*).

Trong miền đơn giản có hai khả năng `CLEAN` và `TAINTED`, ta có thể dùng cùng ý tưởng tập khả năng như nullness:

~~~text
⊥                  : không có đường khả thi
CLEAN              : chắc chắn sạch trong mô hình
TAINTED            : chắc chắn có taint trong mô hình
MAYBE_TAINTED (⊤)  : có thể sạch hoặc có taint
~~~

Khi hai nhánh gặp nhau:

~~~java
String filter;
if (acceptInput) {
    filter = userInput;     // giả sử TAINTED
} else {
    filter = "active = 1";  // CLEAN
}
String sql = "SELECT * FROM users WHERE " + filter;
statement.executeQuery(sql);
~~~

Kết hợp theo kiểu may-taint:

\[
TAINTED \sqcup CLEAN = MAYBE\_TAINTED
\]

Nếu `userInput` thực sự là nguồn dữ liệu không tin cậy, có đường từ nguồn qua phép nối chuỗi đến `Statement.executeQuery(String)`. Công cụ có thể báo nguy cơ SQL injection. **Cảnh báo chỉ nói có đường rủi ro**, không khẳng định mỗi lần thực thi đều có payload tấn công.

Muốn kết luận đúng cần thêm:

1. **Phân giải ký hiệu/kiểu:** `executeQuery` có thật là API JDBC cần kiểm tra không?
2. **Luồng dữ liệu:** taint có đi qua các phép gán, nối chuỗi và lời gọi đến đối số SQL không?
3. **Luồng điều khiển:** đường đi từ nhánh nhận input đến sink có khả thi không?
4. **Mô hình sanitizer/API:** thao tác nào thực sự xử lý an toàn dữ liệu theo đúng ngữ cảnh? `trim()` không chống SQL injection; bind tham số qua `PreparedStatement` có ý nghĩa khác phép ghép chuỗi SQL.
5. **Tập trạng thái trừu tượng:** phép join có làm một trạng thái sạch và một trạng thái tainted thành `MAYBE_TAINTED` không?

Một mô hình taint quá thô có thể tạo *false positive* nếu bỏ qua biện pháp bảo vệ thật; mô hình thiếu nguồn, sink hoặc các đường gọi có thể tạo *false negative*.

## 12. Chọn phép kết hợp khi thiết kế một quy tắc

Để thiết kế phân tích trừu tượng, nên xác định lần lượt:

| Quyết định | Câu hỏi thiết kế | Ví dụ |
|---|---|---|
| **Đặc tính cần theo dõi** | Muốn biết điều gì tại mỗi điểm? | Có thể `null`, giá trị số, taint, biến sống |
| **Miền trừu tượng** | Những trạng thái trừu tượng nào tồn tại? | Nullness 4 trạng thái; interval |
| **Ý nghĩa của `⊑`** | Trạng thái nào bao phủ/chính xác hơn trạng thái khác? | Quan hệ bao hàm các tập khả năng |
| **Join và meet** | Cận trên/cận dưới theo thứ tự đó là gì? | Nullness dùng hợp/giao tập khả năng |
| **Điều kiện biên** | Entry/exit bắt đầu với thông tin gì? | Tham số có thể `MAYBE_NULL` |
| **Hàm chuyển** | Lệnh gán, gọi hàm, điều kiện làm thay đổi trạng thái ra sao? | `x = new Object()` đặt `NON_NULL` |
| **Điều kiện tại cạnh** | Ràng buộc `if` tinh chỉnh ra sao? | `x != null` loại `NULL` trên nhánh đúng |
| **Chiến lược hội tụ** | Có vòng lặp, miền vô hạn, widening không? | Interval với cận tăng |
| **Phạm vi và hiệu năng** | Nội thủ tục hay liên thủ tục, có alias không? | Phân tích field/heap đắt hơn biến cục bộ |

### 12.1. Nguyên tắc cho phép kết hợp sound

Trong miền **may** theo bao hàm, kết quả join phải **bao phủ tất cả khả năng** mà các trạng thái đầu vào biểu diễn. Không được chọn tùy tiện nhánh “có vẻ phổ biến hơn”, vì như vậy có thể bỏ sót lỗi.

Nếu dùng **meet để lọc**, chỉ được loại bỏ các khả năng **thật sự mâu thuẫn** với điều kiện đã biết. Ví dụ `x != null` hợp lệ để loại null khi không có thao tác khiến giả định mất hiệu lực; nhưng không thể tự khẳng định một lời gọi không có tác dụng phụ chỉ vì tên phương thức gợi ý như vậy.

### 12.2. Vì sao chọn miền khác nhau tạo kết quả khác nhau?

~~~java
int x;
if (flag) {
    x = 0;
} else {
    x = 2;
}
if (x == 1) {
    warn();
}
~~~

- **Miền interval**: sau join, `x ∈ [0,2]`. Giá trị `1` nằm trong khoảng, nên nếu chỉ dùng interval, công cụ có thể chưa loại được nhánh `warn()`.
- **Miền tập hữu hạn** có thể giữ `x ∈ {0,2}`; giao với điều kiện `x == 1` cho tập rỗng, nên nhánh không khả thi.
- **Miền hằng đơn giản** có thể gộp hai hằng khác nhau thành `TOP`, còn kém chính xác hơn interval trong tình huống này.

Điều đó minh họa **báo sai do miền trừu tượng chưa đủ biểu đạt** — không phải công cụ đã tính join sai. Một abstract interpreter sound có thể báo **quá nhiều khả năng**.

## 13. Đọc cảnh báo và tích hợp vào quy trình Java

Một cảnh báo giả định:

~~~text
OrderService.java:42
POSSIBLE_NULL_DEREFERENCE:
value can be null at value.length()
Evidence:
  branch A: value = getDefault() -> NON_NULL
  branch B: value = lookup()     -> MAYBE_NULL
  merge:    value              -> MAYBE_NULL
~~~

Cách đọc:

1. **Kiểm tra nguồn của từng trạng thái:** `getDefault()` có thật luôn khác null? `lookup()` có thể null theo annotation, hợp đồng hoặc mô hình công cụ không?
2. **Kiểm tra điểm hợp nhất:** cả hai nhánh có thực sự tới `value.length()` không? Một nhánh có `return`, `throw` hoặc điều kiện mâu thuẫn có thể không tham gia join.
3. **Kiểm tra phép kết hợp:** trong nullness lattice, `NON_NULL ⊔ MAYBE_NULL = MAYBE_NULL` là kết quả đúng. Phản biện cảnh báo cần dựa vào bối cảnh hoặc mô hình thiếu, không phải mong join chọn `NON_NULL`.
4. **Đọc giới hạn phân tích:** thiếu classpath, bytecode, annotation, mô hình wrapper, alias hoặc đường ngoại lệ có thể ảnh hưởng kết quả.
5. **Xử lý:** nếu giá trị thật có thể null, sửa guard/contract/luồng gán. Nếu là *false positive*, ghi rõ lý do và giới hạn suppression; nếu phát hiện tình huống bị bỏ sót, xem lại domain và transfer.

Trong **IDE**, một bộ phân tích có thể dùng miền nhẹ cho phản hồi nhanh, đôi khi chấp nhận `TOP` vì mã đang gõ dở. Trong **build/CI**, công cụ có thêm classpath, bytecode, thư viện và cấu hình thống nhất nên có thể cho cảnh báo ổn định hơn; tuy nhiên điều đó không bảo đảm mọi quan hệ dữ liệu đều chính xác.

Các công cụ Java như **PMD, Error Prone, SpotBugs** và các bộ phân tích bảo mật có các mô hình/khả năng khác nhau tùy phiên bản, quy tắc và đầu vào. Không phải mọi công cụ đều hỗ trợ truy xuất trực tiếp một lattice hay đường join/meet. Đối với các quy tắc cần diễn giải chứng cứ, hãy ưu tiên công cụ có thể báo vị trí, đường liên quan và nguyên nhân cảnh báo.

## 14. Bài tập tự kiểm tra

### Bài 1. Join trạng thái nullness

~~~java
String id;
if (flag) {
    id = "known";
} else {
    id = null;
}
audit(id);
~~~

**Hỏi:** Trạng thái nullness của `id` tại `audit(id)` là gì? Vì sao không thể kết luận `NON_NULL`?

### Bài 2. Meet trên nhánh điều kiện

Biết trước `if` rằng `x = TOP` (có thể null hoặc không). Trên nhánh `if (x != null)`, tính `TOP ⊓ NON_NULL`. Nếu trước `if` đã biết `x = NULL` thì nhánh đúng có trạng thái nào?

### Bài 3. Join/meet của interval

Tính:

- `[1,4] ⊔ [7,9]`
- `[1,4] ⊓ [3,8]`
- `[1,4] ⊓ [7,9]`

Giá trị nào mới xuất hiện vì miền interval không lưu khoảng rời rạc?

### Bài 4. Giao tập hợp nhưng gọi là join?

Trong definite assignment, hai nhánh mang tập biến chắc chắn được gán lần lượt là `{a,b}` và `{a,c}`. Tại điểm hợp nhất, kết quả cần là gì? Nếu chọn thứ tự đảo ngược bao hàm cho miền kiểu must, kết quả ấy là join hay meet theo định nghĩa lattice?

### Bài 5. Tương quan bị mất

~~~java
int a;
int b;
if (flag) {
    a = 1;
    b = 2;
} else {
    a = 2;
    b = 1;
}
check(a == b);
~~~

Nếu hai biến được theo dõi bằng hai interval độc lập, bộ phân tích có thể nghĩ `a == b` có khả năng đúng không? Trong thực tế của đoạn mã này, điều kiện có bao giờ đúng không?

### Bài 6. Vòng lặp và widening

Vì sao join thông thường trên miền interval không phải lúc nào cũng đủ để thuật toán kết thúc nhanh khi có vòng lặp làm cận trên tăng liên tiếp? Widening giúp gì và phải trả giá điều gì?

### Gợi ý đáp án

1. `NON_NULL ⊔ NULL = TOP/MAYBE_NULL`. Có nhánh gán `null` nên một lời gọi sau hợp nhất phải xét khả năng này.
2. `TOP ⊓ NON_NULL = NON_NULL`. Nếu trạng thái ban đầu là `NULL`, meet với ràng buộc `NON_NULL` cho `BOTTOM`, nghĩa là nhánh đúng không khả thi theo giả định biến không thay đổi.
3. Join là `[1,9]`; meet thứ hai là `[3,4]`; meet cuối là `BOTTOM`. Join theo interval còn bao gồm các giá trị `5` và `6` vốn không thuộc hai khoảng đầu.
4. Kết quả là `{a}` vì chỉ `a` có ở cả hai đường. Theo **thứ tự đảo ngược bao hàm**, phép giao tập hợp này là **join** (least upper bound), dù theo thứ tự bao hàm thông thường nó là meet.
5. Miền interval độc lập cho `a ∈ [1,2]` và `b ∈ [1,2]`, nên có thể không loại được `a == b`. Thực tế chỉ có `(a,b) = (1,2)` hoặc `(2,1)`, nên điều kiện luôn sai. Cần giữ quan hệ/tập cặp giá trị để chứng minh.
6. Cận interval có thể tăng qua nhiều vòng cập nhật, tạo chuỗi xấp xỉ dài hoặc vô hạn trong miền toán học. **Widening** nới cận để hội tụ nhanh và bảo đảm kết thúc theo thiết kế, đổi lại **độ chính xác** có thể giảm.

## 15. Ghi nhớ

- **Join (`⊔`) là cận trên nhỏ nhất**, **meet (`⊓`) là cận dưới lớn nhất** theo **thứ tự lattice đã chọn**.
- Trong miền biểu diễn **tập các khả năng** theo thứ tự bao hàm, join tương ứng phép hợp các khả năng và meet tương ứng phép giao; ở miền interval, join là **khoảng bao phủ nhỏ nhất**, có thể chứa giá trị không có ở đầu vào.
- Ở điểm hợp nhất CFG, một phân tích may thường join để giữ mọi khả năng; ở cạnh điều kiện, có thể lọc/tinh chỉnh trạng thái dựa trên ràng buộc. **Không được đưa trạng thái từ nhánh không tới được vào điểm hợp nhất**.
- **Phép giao tập hợp trong phân tích must** có thể được gọi là **join** nếu lattice dùng thứ tự đảo ngược bao hàm. Hãy xem định nghĩa `⊑` trước khi diễn giải tài liệu.
- **Widening** phục vụ hội tụ, **khác join và meet**; độ chính xác của cảnh báo còn phụ thuộc miền trừu tượng, luồng điều khiển, luồng dữ liệu, mô hình thư viện và cách xử lý đường chạy khả thi.

Khi đọc một cảnh báo Java tại nơi hai nhánh gặp nhau, hãy hỏi: **“Công cụ mô tả những khả năng nào trên từng nhánh, kết hợp chúng bằng thứ tự nào, và đã giữ hoặc loại bỏ những khả năng nào?”**
