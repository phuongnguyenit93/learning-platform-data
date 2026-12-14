# Mô phỏng phân tích null bằng miền trừu tượng đơn giản

Trong bài thực hành này, chúng ta sẽ tự mô phỏng một analyzer nhỏ để trả lời câu hỏi: **tại một điểm trong chương trình Java, biến tham chiếu chắc chắn là null, chắc chắn khác null, hay có thể rơi vào cả hai trường hợp?** Từ câu trả lời đó, ta quyết định có cần cảnh báo khi chương trình gọi method hoặc truy cập field trên biến hay không.

Bài học thuộc chương **Thực hành tổng hợp** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Nội dung kết hợp luồng điều khiển, luồng dữ liệu, miền trừu tượng, phép hợp nhất trạng thái, tinh chỉnh theo nhánh và fixed point. Chúng ta sẽ dùng một miền nullness nhỏ để phân tích code Java, ghi lại trạng thái ở từng nút, dự đoán cảnh báo, rồi kiểm tra các trường hợp có thể tạo false positive hoặc false negative.

**Phạm vi thực hành:** analyzer chỉ theo dõi nullness của biến cục bộ đã được khởi tạo. Nó không mô hình hóa đầy đủ heap, reflection, concurrency, method contracts hoặc aliasing phức tạp. Những giới hạn này được nêu rõ để kết quả mô phỏng không bị hiểu nhầm là một SAST engine hoàn chỉnh.

## 1. Mục tiêu và sản phẩm thực hành

Sau bài này, bạn có thể:

1. Định nghĩa miền trừu tượng nullness gồm các giá trị `NULL`, `NONNULL`, `MAYBE_NULL` và `BOTTOM`.
2. Mô tả phép join khi hai nhánh điều khiển nhập lại.
3. Tính abstract state sau assignment, method call và null check.
4. Vẽ CFG cho một method Java nhỏ.
5. Theo dõi state qua từng node và xác định điểm dereference nguy hiểm.
6. Hiểu vì sao loop cần lặp phân tích đến fixed point.
7. Viết test case positive và negative cho checker.
8. Phân biệt kết quả của mô hình đơn giản với giới hạn do heap, alias, method contracts và side effects.

Sản phẩm cuối cùng là **bảng mô phỏng** cho một method có nhánh, **kết luận cảnh báo** tại từng dereference và một bộ test ngắn để xác nhận quy tắc.

## 2. Bài toán Java cần phân tích

Xét method:

~~~java
static int lengthOrZero(boolean missing) {
    String name;

    if (missing) {
        name = null;
    } else {
        name = "ready";
    }

    return name.length();
}
~~~

Compiler chấp nhận code vì biến `name` được gán trên cả hai nhánh. Nhưng khi `missing == true`, `name` là null và lời gọi `length()` gây `NullPointerException`.

Một checker chỉ nhìn dòng `name.length()` mà không xét luồng điều khiển có thể không đủ thông tin. Một checker data-flow cần biết **những giá trị trừu tượng nào có thể đến được vị trí đó**.

Ta sẽ không chạy chương trình cho từng giá trị `missing`. Thay vào đó, ta mô tả nhiều trạng thái runtime bằng một trạng thái trừu tượng duy nhất.

## 3. Miền trừu tượng nullness

Dùng bốn giá trị:

| Ký hiệu | Tên | Ý nghĩa |
| --- | --- | --- |
| `BOTTOM` (⊥) | Không có trạng thái khả đạt | Nhánh không thể đi tới điểm này |
| `NULL` | Chắc chắn null | Mọi trạng thái concrete được biểu diễn đều có giá trị null |
| `NONNULL` | Chắc chắn khác null | Mọi trạng thái concrete được biểu diễn đều có tham chiếu khác null |
| `MAYBE_NULL` (⊤) | Có thể null hoặc non-null | Analyzer chưa thể loại trừ một trong hai khả năng |

Có thể hình dung lattice:

~~~mermaid
flowchart BT
    B["BOTTOM (⊥)"] --> N["NULL"]
    B --> NN["NONNULL"]
    N --> M["MAYBE_NULL (⊤)"]
    NN --> M
~~~

`NULL` và `NONNULL` là hai trạng thái không so sánh được với nhau trong lattice. `MAYBE_NULL` là phần tử tổng quát bao phủ cả hai.

Thứ tự trừu tượng có nghĩa: đi lên lattice thì **mất độ chính xác** vì trạng thái biểu diễn được nhiều khả năng concrete hơn.

- `NULL` chỉ biểu diễn trường hợp null.
- `NONNULL` chỉ biểu diễn trường hợp non-null.
- `MAYBE_NULL` biểu diễn hợp của hai trường hợp.
- `BOTTOM` biểu diễn không có execution nào đến được điểm đang xét.

### Vì sao cần BOTTOM?

Giả sử analyzer xét nhánh `if (name == null)` trong khi state hiện tại đã là `NONNULL`. Nhánh true không thể xảy ra. State của nhánh true là `BOTTOM`, và không được dùng nhánh này để tạo cảnh báo hoặc làm thay đổi state ở điểm merge.

## 4. Phép join khi hợp nhất hai đường đi

Khi hai nhánh CFG nhập lại, analyzer cần hợp nhất abstract state của chúng.

| join(a, b) | BOTTOM | NULL | NONNULL | MAYBE_NULL |
| --- | --- | --- | --- | --- |
| BOTTOM | BOTTOM | NULL | NONNULL | MAYBE_NULL |
| NULL | NULL | NULL | MAYBE_NULL | MAYBE_NULL |
| NONNULL | NONNULL | MAYBE_NULL | NONNULL | MAYBE_NULL |
| MAYBE_NULL | MAYBE_NULL | MAYBE_NULL | MAYBE_NULL | MAYBE_NULL |

Ví dụ quan trọng:

~~~text
join(NULL, NONNULL) = MAYBE_NULL
join(NONNULL, NONNULL) = NONNULL
join(NULL, NULL) = NULL
join(BOTTOM, NONNULL) = NONNULL
~~~

`join(NULL, NONNULL)` không có nghĩa biến “đôi khi null trong cùng một execution”. Nó có nghĩa **tập các execution đi tới điểm merge chứa cả hai khả năng**.

### Join trên một state gồm nhiều biến

Giả sử state là ánh xạ từ tên biến sang abstract value:

~~~text
S = {
  name: NONNULL,
  alias: MAYBE_NULL
}
~~~

Khi merge hai state khả đạt, join từng biến:

~~~text
joinState(S1, S2)[x] = join(S1[x], S2[x])
~~~

Trong bài này, các biến được khai báo và definite-assignment hợp lệ theo Java. Một analyzer đầy đủ còn phải mô hình hóa trạng thái chưa khởi tạo, field, heap và scope; ta không thêm các chiều đó vào bài tập chính.

## 5. Các transfer function cơ bản

Transfer function mô tả cách một câu lệnh biến đổi abstract state.

| Câu lệnh/biểu thức | Giá trị trừu tượng sau xử lý |
| --- | --- |
| `x = null;` | `x := NULL` |
| `x = "hello";` | `x := NONNULL` |
| `x = new Object();` | `x := NONNULL` |
| `x = y;` | `x := state(y)` |
| `x = readValue();` | `x := MAYBE_NULL` nếu chưa có contract |
| Dereference `x.length()` | Phát hiện theo state của `x` |

Để bài thực hành xác định, ta dùng quy ước:
- String literal và `new` trả về `NONNULL`.
- `null` là `NULL`.
- Method call không có contract nullness được xem là `MAYBE_NULL`.
- Assignment `x = y` sao chép abstract value tại thời điểm gán.
- Dereference `NULL` tạo cảnh báo chắc chắn.
- Dereference `MAYBE_NULL` tạo cảnh báo có thể xảy ra.
- Dereference `NONNULL` không tạo cảnh báo nullness.
- `BOTTOM` nghĩa là không có execution để kiểm tra.

Đây là **mô hình bài tập**, không phải quy tắc bắt buộc của mọi analyzer. Tool thực tế có thể dùng annotation, inferred summaries, external models hoặc interprocedural analysis để biết method call non-null.

## 6. Refinement theo điều kiện null check

Điều kiện `x == null` chia một state thành hai state theo cạnh true/false.

Nếu đầu vào là `MAYBE_NULL`:

~~~text
condition: x == null

true edge:  x := NULL
false edge: x := NONNULL
~~~

Nếu đầu vào đã là `NULL`:

~~~text
true edge:  NULL
false edge: BOTTOM
~~~

Nếu đầu vào đã là `NONNULL`:

~~~text
true edge:  BOTTOM
false edge: NONNULL
~~~

Với điều kiện `x != null`, hai cạnh được đảo ngược.

**Refinement** giúp analyzer biết thêm thông tin nhờ nhánh đã được chọn. Nếu không có refinement, checker có thể cảnh báo ngay cả trong thân `if (x != null)` dù dereference ở đó an toàn.

## 7. Quy tắc phát hiện dereference

Tại biểu thức:

~~~java
value.length();
~~~

checker đọc abstract value của `value`:

| State | Kết luận của mô hình |
| --- | --- |
| `NULL` | Definite null dereference |
| `MAYBE_NULL` | Possible null dereference |
| `NONNULL` | Không có cảnh báo nullness |
| `BOTTOM` | Không reachable; bỏ qua |

Cần phân biệt:
- **Definite warning:** mọi execution được mô hình hóa tại điểm đó đều có receiver null.
- **Possible warning:** tồn tại ít nhất một execution được mô hình hóa có receiver null.
- **No warning:** mô hình chứng minh receiver non-null trên các execution đến được điểm đó.

“No warning” chỉ là kết luận trong **scope và assumptions của checker**. Nó không chứng minh mọi loại runtime failure đều không thể xảy ra.

## 8. Mô phỏng bài toán có hai nhánh

Quay lại:

~~~java
static int lengthOrZero(boolean missing) {
    String name;

    if (missing) {
        name = null;
    } else {
        name = "ready";
    }

    return name.length();
}
~~~

Tạo CFG khái niệm:

~~~mermaid
flowchart TD
    A["Entry"] --> B{"missing?"}
    B -->|true| C["name = null"]
    B -->|false| D["name = 'ready'"]
    C --> E["Merge"]
    D --> E
    E --> F["name.length()"]
    F --> G["Exit"]
~~~

Phân tích từng cạnh:

| Điểm | State của `name` |
| --- | --- |
| Entry | Chưa dùng; chưa có giá trị |
| Nhánh `missing == true` sau assignment | `NULL` |
| Nhánh `missing == false` sau assignment | `NONNULL` |
| Merge | `join(NULL, NONNULL) = MAYBE_NULL` |
| Trước `name.length()` | `MAYBE_NULL` |
| Kết luận | Possible null dereference |

**Cảnh báo mong đợi:** `name.length()` có thể ném `NullPointerException`.

Điểm quan trọng là lỗi không nằm ở câu lệnh gán nào riêng lẻ. Nó xuất hiện tại **điểm sử dụng sau merge**, nơi hai luồng dữ liệu hội tụ.

## 9. Sửa code và mô phỏng lại

Một cách sửa là xử lý nhánh null trước khi dereference:

~~~java
static int lengthOrZero(boolean missing) {
    String name;

    if (missing) {
        name = null;
    } else {
        name = "ready";
    }

    if (name == null) {
        return 0;
    }

    return name.length();
}
~~~

Sau merge đầu tiên, `name` vẫn là `MAYBE_NULL`. Nhưng điều kiện `name == null` tạo hai cạnh:

| Cạnh | State |
| --- | --- |
| True | `name = NULL`, sau đó `return 0` và kết thúc method |
| False | `name = NONNULL`, đi tiếp tới `name.length()` |

Tại dereference, chỉ cạnh false còn reachable và `name` đã được refine thành `NONNULL`.

**Kết luận:** Không có cảnh báo nullness tại `name.length()` theo mô hình này.

Một lựa chọn khác là fail-fast:

~~~java
static int lengthRequired(String name) {
    if (name == null) {
        throw new IllegalArgumentException("name is required");
    }
    return name.length();
}
~~~

Cạnh true kết thúc bằng exception; cạnh false được refine thành `NONNULL`.

## 10. Thực hành 1 — tự tính state trước khi xem đáp án

Phân tích method sau:

~~~java
static int readLength(String input) {
    String value = input;
    if (value != null) {
        return value.length();
    }
    return -1;
}
~~~

Giả sử tham số `input` không có annotation/contract và có thể null.

**Yêu cầu:**

1. Ghi abstract value của `input` tại entry.
2. Ghi abstract value của `value` sau assignment.
3. Chia state tại điều kiện `value != null`.
4. Xác định state ở cạnh true và false.
5. Kết luận tại `value.length()`.

Hãy tự điền:

| Điểm | State của `input` | State của `value` |
| --- | --- | --- |
| Entry | ... | Chưa gán |
| Sau `value = input` | ... | ... |
| True edge | ... | ... |
| False edge | ... | ... |
| Dereference | ... | ... |

### Đáp án

- Entry: `input = MAYBE_NULL`.
- Sau assignment: `value = MAYBE_NULL`.
- True edge của `value != null`: `value = NONNULL`.
- False edge: `value = NULL`.
- `value.length()` chỉ nằm trên true edge, nên receiver là `NONNULL`.

**Không có possible null dereference** tại vị trí này. Nhánh false trả `-1`, không dereference.

## 11. Thực hành 2 — cảnh báo sau một nhánh không kết thúc

~~~java
static int readLength(String input) {
    if (input == null) {
        System.out.println("missing");
    }
    return input.length();
}
~~~

**Yêu cầu:** Có thể dùng refinement từ điều kiện `input == null` để kết luận dòng cuối non-null không?

### Đáp án

Không. Cả nhánh true và false đều tiếp tục tới `return input.length()`.

- True edge: `input = NULL`.
- False edge: `input = NONNULL`.
- Hai cạnh merge trước dereference.
- Join: `MAYBE_NULL`.

Vì thế, `input.length()` có possible null dereference. Chỉ kiểm tra null mà không return, throw hoặc chuyển điều khiển khỏi nhánh null **không làm receiver trở nên non-null ở phần code sau**.

## 12. Thực hành 3 — assignment trên hai nhánh

~~~java
static int length(boolean useFallback) {
    String value;

    if (useFallback) {
        value = "fallback";
    } else {
        value = null;
    }

    return value.length();
}
~~~

**Yêu cầu:** Vẽ CFG, tính join và xác định loại warning.

### Đáp án

- Nhánh true: `value = NONNULL`.
- Nhánh false: `value = NULL`.
- Merge: `join(NONNULL, NULL) = MAYBE_NULL`.
- Dereference: possible null dereference.

Việc đổi thứ tự hai nhánh không đổi kết quả join. Join không phụ thuộc nhánh nào được viết trước.

## 13. Thực hành 4 — giá trị được ghi đè trong nhánh

~~~java
static int length(String input, boolean reset) {
    String value = input;

    if (reset) {
        value = null;
    }

    return value.length();
}
~~~

**Yêu cầu:** Tính state sau `value = input`, sau nhánh `reset`, và tại dereference.

### Đáp án

- `input` không có contract: `MAYBE_NULL`.
- Sau `value = input`: `value = MAYBE_NULL`.
- Nhánh `reset == true`: assignment làm `value = NULL`.
- Nhánh `reset == false`: `value` giữ `MAYBE_NULL`.
- Merge: `join(NULL, MAYBE_NULL) = MAYBE_NULL`.
- Dereference: possible null dereference.

Ngay cả khi không có nhánh reset, `input` ban đầu vẫn có thể null. Nếu input có contract `NONNULL`, kết quả sẽ khác: nhánh reset tạo `NULL`, nhánh còn lại `NONNULL`, merge thành `MAYBE_NULL`.

## 14. Thực hành 5 — sao chép reference rồi gán lại biến khác

~~~java
static int length(String input) {
    String first = input;
    String second = first;

    first = null;

    return second.length();
}
~~~

**Yêu cầu:** Khi `first` được gán null, `second` có tự động trở thành null theo mô hình này không?

### Đáp án

Không. `second = first` sao chép abstract value tại thời điểm assignment. Việc gán lại biến cục bộ `first` không thay đổi giá trị đã lưu trong biến cục bộ `second`.

Vì `input` ban đầu là `MAYBE_NULL`, `second` vẫn là `MAYBE_NULL`, nên `second.length()` có possible null dereference.

Điều này không phải một phân tích alias tổng quát. Với object mutable và field/array, việc thay đổi heap qua một alias có thể ảnh hưởng giá trị được đọc qua alias khác. Mô hình bài tập chỉ theo dõi nullness của **biến cục bộ và phép gán reference đơn giản**.

## 15. Thực hành 6 — method call không có contract

~~~java
static String loadName() {
    return null;
}

static int length() {
    String name = loadName();
    return name.length();
}
~~~

Theo quy ước bài tập, method call không có contract được gán `MAYBE_NULL`, dù phần thân hiện tại trả null.

**Yêu cầu:** Vì sao mô hình này cảnh báo possible thay vì definite null dereference?

### Đáp án

Checker đang phân tích caller mà không inline hoặc suy ra summary từ thân `loadName`. Nó chỉ biết method call không có contract nên kết quả có thể null hoặc non-null.

Nếu analyzer có interprocedural summary và phân tích được method body, nó có thể kết luận return là `NULL` và nâng cảnh báo thành definite. Nếu có annotation `@NonNull` hợp lệ, state có thể là `NONNULL`; nếu contract bị vi phạm, analyzer có thể báo ở nơi producer trả null.

**Bài học:** Độ chính xác phụ thuộc method summaries và contracts, không chỉ câu lệnh tại call site.

## 16. Thực hành 7 — loop và fixed point

~~~java
static int length(boolean repeat, boolean reset) {
    String value = "ready";

    while (repeat) {
        if (reset) {
            value = null;
        }
        repeat = false;
    }

    return value.length();
}
~~~

Ta cần xét:
- Loop có thể không chạy.
- Nếu loop chạy, `reset` có thể true hoặc false.
- Sau vòng lặp, `value` có thể giữ `"ready"` hoặc thành null.

### Phân tích khái niệm

**Lần đầu vào loop header:**

`value = NONNULL`.

**Phân tích body:**
- Nếu `reset` true: `value = NULL`.
- Nếu `reset` false: `value = NONNULL`.

Merge ở cuối body: `MAYBE_NULL`.

**Back edge về loop header:**
- Header nhận state từ entry (`NONNULL`) và back edge (`MAYBE_NULL`).
- Join: `MAYBE_NULL`.

**Exit edge:**
- Loop có thể không chạy, hoặc kết thúc sau body.
- State ở exit là join của các đường thoát và có thể là `MAYBE_NULL`.

Do đó `value.length()` có possible null dereference.

### Vì sao cần fixed point?

Loop có cạnh quay lại. State tại loop header phụ thuộc state từ body, trong khi body lại phụ thuộc state tại header. Analyzer lặp transfer và join cho tới khi state không thay đổi nữa.

~~~text
header_in_0 = NONNULL
body_out_0 = MAYBE_NULL
header_in_1 = join(NONNULL, MAYBE_NULL)
            = MAYBE_NULL
body_out_1 = MAYBE_NULL
header_in_2 = join(NONNULL, MAYBE_NULL)
            = MAYBE_NULL
~~~

Khi lần cập nhật tiếp theo không làm state thay đổi, ta đạt fixed point. Với miền hữu hạn và transfer/join đơn điệu, worklist analysis kiểu này có thể hội tụ.

## 17. Worklist algorithm ở mức khái niệm

Một analyzer data-flow thường duy trì:
- CFG nodes.
- Abstract state vào mỗi node.
- Transfer function cho node.
- Refinement trên cạnh điều kiện.
- Worklist chứa các node cần phân tích lại.

Pseudocode:

~~~text
in[entry] = initialState
worklist = {entry}

while worklist is not empty:
    node = removeOne(worklist)
    out = transfer(node, in[node])

    for each edge from node:
        edgeState = refine(out, edge.condition)
        successor = edge.target
        merged = join(in[successor], edgeState)

        if merged != in[successor]:
            in[successor] = merged
            add successor to worklist
~~~

Đây là thuật toán mô phỏng. Analyzer thực tế cần xử lý exception edges, return, break/continue, switch, finally, lambdas, method calls và nhiều loại node khác.

### Điều kiện quan trọng

- Entry state phải được khởi tạo.
- Node chỉ được xử lý khi có state khả đạt.
- Join phải là least upper bound theo lattice.
- Transfer function cần bảo toàn quan hệ trừu tượng.
- Refinement phải phù hợp semantics của điều kiện.
- Loop tiếp tục đến khi không có state nào thay đổi.
- Có chiến lược widening/limit nếu miền hoặc call graph không hữu hạn.

## 18. Mô phỏng bằng Java: biểu diễn miền nullness

Đoạn code dưới đây chỉ cài đặt lattice và phép join, chưa phải analyzer Java đầy đủ:

~~~java
enum Nullness {
    BOTTOM,
    NULL,
    NONNULL,
    MAYBE_NULL;

    static Nullness join(Nullness left, Nullness right) {
        if (left == BOTTOM) {
            return right;
        }
        if (right == BOTTOM) {
            return left;
        }
        if (left == right) {
            return left;
        }
        return MAYBE_NULL;
    }
}
~~~

Thử các trường hợp:

~~~java
System.out.println(Nullness.join(
    Nullness.NULL, Nullness.NONNULL));
// MAYBE_NULL

System.out.println(Nullness.join(
    Nullness.NONNULL, Nullness.NONNULL));
// NONNULL

System.out.println(Nullness.join(
    Nullness.BOTTOM, Nullness.NULL));
// NULL
~~~

`BOTTOM` ở đây là giá trị abstract của một đường không reachable. Nếu viết state engine, thường nên biểu diễn unreachable ở cấp state để tránh nhầm một biến không có giá trị với một biến Java chưa khởi tạo.

## 19. Mô phỏng refinement

Một hàm khái niệm có thể tinh chỉnh state trên cạnh của điều kiện `x == null`:

~~~java
enum Branch {
    TRUE,
    FALSE
}

static Nullness refineEqualsNull(
        Nullness current, Branch branch) {
    if (current == Nullness.BOTTOM) {
        return Nullness.BOTTOM;
    }

    if (branch == Branch.TRUE) {
        if (current == Nullness.NULL) {
            return Nullness.NULL;
        }
        if (current == Nullness.NONNULL) {
            return Nullness.BOTTOM;
        }
        return Nullness.NULL;
    }

    if (current == Nullness.NONNULL) {
        return Nullness.NONNULL;
    }
    if (current == Nullness.NULL) {
        return Nullness.BOTTOM;
    }
    return Nullness.NONNULL;
}
~~~

Ví dụ:

~~~java
refineEqualsNull(MAYBE_NULL, TRUE)  == NULL
refineEqualsNull(MAYBE_NULL, FALSE) == NONNULL
refineEqualsNull(NONNULL, TRUE)     == BOTTOM
~~~

Hàm này chỉ xử lý điều kiện trực tiếp trên một biến cục bộ. Nó chưa xử lý:
- `obj.getName() == null`.
- `x == y`.
- Boolean expression lồng nhau.
- Pattern matching.
- Side effects trong condition.
- Method contracts hoặc aliasing.

## 20. Bảng test cho checker nullness

Một rule cần cả positive và negative cases.

| Fixture | Input state | Kết quả mong đợi |
| --- | --- | --- |
| Dereference biến gán null | `NULL` | Definite warning |
| Dereference tham số không có contract | `MAYBE_NULL` | Possible warning |
| Dereference sau `if (x != null)` ở true branch | `NONNULL` | No warning |
| Dereference sau `if (x == null) return` | `NONNULL` | No warning |
| Merge `NULL` và `NONNULL` | `MAYBE_NULL` | Possible warning |
| Merge hai nhánh `NONNULL` | `NONNULL` | No warning |
| Dereference trên cạnh `BOTTOM` | `BOTTOM` | Không reachable |
| Method call không có model | `MAYBE_NULL` | Possible warning |
| Method call có contract non-null | `NONNULL` | No warning nếu contract đáng tin |
| Loop có thể gán null | `MAYBE_NULL` sau fixed point | Possible warning |

Không nên chỉ assert tổng số warning. Cần kiểm tra rule ID, vị trí dereference và loại cảnh báo.

## 21. Thiết kế test positive/negative bằng code

### Positive: dereference chắc chắn null

~~~java
final class DefiniteNullCase {
    int run() {
        String value = null;
        return value.length();
    }
}
~~~

Kỳ vọng: definite null dereference tại `value.length()`.

### Positive: dereference có thể null

~~~java
final class PossibleNullCase {
    int run(String value) {
        return value.length();
    }
}
~~~

Kỳ vọng: possible null dereference nếu tham số không có non-null contract.

### Negative: guard trả sớm

~~~java
final class GuardedCase {
    int run(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
~~~

Kỳ vọng: không có nullness warning tại `value.length()`.

### Negative: guard bao quanh dereference

~~~java
final class GuardedBlockCase {
    int run(String value) {
        if (value != null) {
            return value.length();
        }
        return -1;
    }
}
~~~

Kỳ vọng: không có nullness warning trong true branch.

## 22. False positive và giới hạn mô hình

Một analyzer đơn giản có thể báo warning dù runtime invariant bảo đảm non-null. Ví dụ:

~~~java
final class User {
    private String name;

    User(String name) {
        this.name = java.util.Objects.requireNonNull(name);
    }

    String name() {
        return name;
    }
}
~~~

Nếu analyzer không theo dõi constructor invariant và field, nó có thể coi `user.name()` là `MAYBE_NULL`. Đây có thể là false positive do **model thiếu**, không nhất thiết là lỗi trong source.

Ngược lại, một analyzer chỉ kiểm tra local variable có thể bỏ sót lỗi qua field/alias. Đó là giới hạn coverage, không phải bằng chứng code an toàn.

Các nguồn làm giảm độ chính xác:
- Field có thể thay đổi qua method khác.
- Reference alias và heap mutation.
- Reflection hoặc dependency injection.
- Native methods.
- Concurrency và data races.
- Callback/framework lifecycle.
- Method contract/annotation thiếu hoặc sai.
- Exception paths chưa được mô hình hóa.
- Parser recovery hoặc unresolved types.

Khi đọc warning, hãy xem evidence và assumptions thay vì chỉ nhìn label `possible null`.

## 23. Lỗi mô hình thường gặp khi tự viết checker

| Lỗi | Hậu quả |
| --- | --- |
| Không có `BOTTOM` | Nhánh không reachable có thể tạo warning giả |
| Join `NULL` với `NONNULL` thành `NONNULL` | Bỏ sót null dereference |
| Không refine nhánh `x != null` | False positive trong guard |
| Refine cả hai nhánh thành `NONNULL` | False negative |
| Không copy state khi fork branch | Một nhánh làm nhiễm state của nhánh kia |
| Dùng state sau merge cho mọi nhánh | Mất path sensitivity |
| Không xử lý back edge | Loop có thể bị phân tích thiếu |
| Coi mọi method call là `NONNULL` | Bỏ sót lỗi từ API trả null |
| Coi mọi method call là `NULL` | Cảnh báo quá nhiều |
| Dùng summary không đúng version | Phân tích dựa trên contract cũ |
| Chỉ kiểm tra report count | Không phát hiện warning sai location hoặc loại |

Một bài thực hành tốt cần giải thích được **vì sao** kết quả là `NULL`, `NONNULL` hay `MAYBE_NULL`, chứ không chỉ in một nhãn.

## 24. Bài tập mở rộng — miền trừu tượng equality đơn giản

Nếu muốn thực hành thêm một miền khác, có thể theo dõi số nguyên so với hằng 0. Đây là **miền equality đơn giản**, không phải symbolic execution tổng quát.

Dùng bốn giá trị:

| Giá trị | Ý nghĩa |
| --- | --- |
| `BOTTOM` | Không có execution |
| `ZERO` | Biến chắc chắn bằng 0 |
| `NONZERO` | Biến chắc chắn khác 0 |
| `UNKNOWN` | Có thể bằng 0 hoặc khác 0 |

Join:
- `join(ZERO, ZERO) = ZERO`
- `join(NONZERO, NONZERO) = NONZERO`
- `join(ZERO, NONZERO) = UNKNOWN`
- `join(BOTTOM, x) = x`

Transfer:
- `x = 0` → `ZERO`
- `x = 7` → `NONZERO`
- `x = readInt()` → `UNKNOWN` nếu không có contract/range.
- Condition `x == 0`: true edge `ZERO`, false edge `NONZERO` khi đầu vào là `UNKNOWN`.

Ví dụ:

~~~java
static int ratio(int divisor) {
    if (divisor == 0) {
        return 0;
    }
    return 100 / divisor;
}
~~~

Nếu `divisor` ban đầu là `UNKNOWN`, true edge là `ZERO` và false edge là `NONZERO`. Phép chia nằm ở false edge nên không có cảnh báo chia cho 0 theo miền này.

Nếu code là:

~~~java
static int ratio(int divisor) {
    if (divisor == 0) {
        System.out.println("zero");
    }
    return 100 / divisor;
}
~~~

Hai nhánh đều tiếp tục; join là `UNKNOWN`, nên có possible division-by-zero warning.

### Giới hạn của miền equality

Miền này chỉ biết zero/nonzero cho một biến. Nó không biết:
- `x == y`.
- `x == 10`.
- Quan hệ giữa nhiều biến.
- Giá trị cụ thể của biểu thức phức tạp.
- Range như `1 <= x <= 100`.

Muốn biểu diễn các quan hệ đó cần miền phong phú hơn như constant propagation, intervals, relational domains hoặc symbolic constraints.

## 25. Bài tập tổng hợp để tự làm

Không xem đáp án ngay. Với mỗi đoạn code:
1. Xác định abstract state ở entry.
2. Tính state sau từng assignment.
3. Chia state ở các branch.
4. Tính join tại merge.
5. Xác định warning tại dereference hoặc phép chia.
6. Ghi rõ giả định về method contracts.

### Bài A — hai biến và hai guard

~~~java
static int sumLengths(String left, String right) {
    if (left == null) {
        return 0;
    }

    if (right == null) {
        return left.length();
    }

    return left.length() + right.length();
}
~~~

Câu hỏi:
- `left` có state gì tại lần dereference thứ nhất?
- `right` có state gì tại lần dereference thứ hai?
- Có warning nào theo miền nullness không?

### Bài B — kiểm tra nhưng không thoát nhánh

~~~java
static int size(String value, boolean log) {
    if (value == null && log) {
        System.out.println("missing");
    }
    return value.length();
}
~~~

Câu hỏi:
- Có đường đi nào đưa `NULL` đến dereference không?
- Vì sao condition có hai toán hạng không đủ để chứng minh non-null?

### Bài C — loop có reset

~~~java
static int size(boolean reset) {
    String value = "ok";
    while (reset) {
        value = null;
        reset = false;
    }
    return value.length();
}
~~~

Câu hỏi:
- Loop có thể không chạy không?
- Back edge có state nào?
- State tại exit là gì?

### Bài D — equality với zero

~~~java
static int inverse(int divisor) {
    if (divisor != 0) {
        return 100 / divisor;
    }
    return 0;
}
~~~

Câu hỏi:
- Dùng miền `ZERO/NONZERO/UNKNOWN`, state tại phép chia là gì?
- Có cảnh báo division by zero không?

## 26. Đáp án bài tập tổng hợp

### Bài A

- `left` ban đầu `MAYBE_NULL`.
- Sau nhánh `if (left == null) return 0`, đường tiếp tục refine `left = NONNULL`.
- Nếu `right == null`, `left.length()` vẫn an toàn.
- Trên nhánh còn lại, `right = NONNULL`, `left` cũng non-null.
- Không có nullness warning trong các dereferences theo mô hình.

### Bài B

- `value` ban đầu `MAYBE_NULL`.
- Khi `value == null && log`, nhánh body chỉ được đi vào nếu cả hai điều kiện true.
- Nhưng nếu điều kiện false, có thể do `value != null` hoặc `log == false`.
- Code không return/throw trong body, nên mọi đường vẫn đi tới dereference.
- Có đường `value == null` tới `value.length()`, vì vậy possible warning.

### Bài C

- Nếu loop không chạy: `value = NONNULL`.
- Nếu loop chạy: body gán `value = NULL`, sau đó thoát.
- Join ở exit: `MAYBE_NULL`.
- Có possible null dereference.

### Bài D

- Entry `divisor = UNKNOWN`.
- True edge của `divisor != 0` refine thành `NONZERO`.
- Phép chia chỉ nằm trên true edge, nên không có division-by-zero warning theo miền này.
- False edge là `ZERO` và trả 0.

## 27. Cách đánh giá kết quả mô phỏng

Một kết quả thực hành tốt cần có:

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Domain | Nêu đúng ý nghĩa và thứ tự của các phần tử |
| Transfer | Gán literal, copy và method call đúng quy ước |
| Branch refinement | Tách true/false đúng |
| Join | Hợp nhất state không làm mất khả năng null |
| CFG | Có node merge và edge rõ |
| Dereference | Phân biệt definite/possible/no warning |
| Loop | Có back edge và lặp đến fixed point |
| Test | Có positive và negative fixtures |
| Limitations | Ghi rõ heap, alias, contract và scope chưa hỗ trợ |

Nếu hai người có bảng state khác nhau, hãy so sánh từng transfer và edge trước khi tranh luận warning cuối. Một sai lệch ở branch refinement có thể làm toàn bộ state sau merge sai.

## 28. Ghi nhớ

Miền trừu tượng nullness nhỏ đã đủ để mô phỏng một nguyên lý quan trọng của static analysis: **tính thông tin trừu tượng dọc CFG, refine theo điều kiện, rồi join ở những điểm các đường đi hội tụ**. `NULL` và `NONNULL` khi nhập lại tạo `MAYBE_NULL`; một guard chỉ loại bỏ đường null nếu control flow thực sự không cho đường đó đi tới dereference. Loop cần lặp transfer/join đến fixed point để tính được state ổn định.

Thực hành cũng cho thấy độ chính xác phụ thuộc vào assumptions. Nếu method call không có contract, analyzer có thể phải dùng `MAYBE_NULL`; nếu không mô hình hóa field, alias hoặc framework, warning có thể thiếu chính xác. Vì vậy, khi đọc một cảnh báo Java, hãy lần theo **state vào điểm sử dụng, nhánh nào dẫn tới đó, phép join nào tạo ra trạng thái hiện tại và giới hạn nào của model đang được áp dụng**.
