# Duyệt cây biểu thức bằng đệ quy, pattern matching và phép gấp

Một biểu thức toán học như `(2 + x) * (-3)` không chỉ là một chuỗi ký tự. Ta có thể biểu diễn nó thành **cây cú pháp trừu tượng** (*Abstract Syntax Tree – AST*), trong đó mỗi nút mô tả một phép toán và các nhánh con chứa biểu thức thành phần. Khi cấu trúc đã là dữ liệu, ta có thể viết nhiều hàm để **tính giá trị, in lại biểu thức, đếm nút, đo độ sâu, tìm biến hoặc tối giản** mà không thay đổi cây.

Đây là bài thực hành của chương **Thực hành**, thuộc module **FUNCTIONAL_PROGRAMMING**. Ta sẽ kết nối ba kỹ thuật quan trọng:

1. **Đệ quy cấu trúc:** xử lý cây theo chính hình dạng của từng nút.
2. **Pattern matching:** nhận biết nút hiện tại thuộc biến thể nào và lấy dữ liệu có kiểu.
3. **Phép gấp (*fold*, *catamorphism*):** tách cách duyệt cây khỏi hành vi xử lý, để có thể dùng cùng một bộ duyệt cho nhiều mục tiêu.

Bài dùng **Java 17**. Ta sẽ dùng `sealed interface`, `record` và **pattern matching cho `instanceof`**. *Pattern matching trong `switch` chưa phải tính năng chính thức không cần preview của Java 17*, vì vậy những ví dụ chạy với Java 17 sử dụng `if (expr instanceof ...)` thay vì `switch` với pattern case của các phiên bản Java mới.

Mọi phép tính trong lõi ví dụ đều **không sửa AST**, không đọc đồng hồ và không làm I/O; môi trường giá trị biến được truyền tường minh. Khi đánh giá biểu thức số nguyên, ta dùng `Math.addExact`, `Math.multiplyExact` và `Math.negateExact` để tránh âm thầm bỏ qua tràn `long`.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài thực hành, bạn cần làm được:

- Mô hình hóa một AST có nút hằng số, biến, cộng, nhân và đổi dấu.
- Dựng cây từ các record lồng nhau và đọc đúng quan hệ cha–con.
- Viết hàm đệ quy dựa vào `instanceof` để **evaluate** và **render**.
- Phân biệt các phép duyệt **preorder**, **inorder** và **postorder**, cũng như tác động của thứ tự duyệt.
- Xây dựng `foldExpr` với một **algebra có kiểu** thay cho nhiều bản sao logic duyệt.
- Tái sử dụng `foldExpr` để tính giá trị, in biểu thức, đếm nút, đo độ sâu và tìm biến tự do.
- Tối giản cây bằng cách trả về **AST mới**, giữ nguyên cây đầu vào.
- Nhận diện luật viết lại nào an toàn và luật nào sai khi có lỗi biến không tồn tại hoặc overflow.
- Viết test xác nhận kết quả cụ thể, tính bất biến và sự tương đương giữa hai cách cài đặt.
- Giải thích độ phức tạp, giới hạn call stack và tình huống nên duyệt lặp bằng stack tường minh.

**Kết quả tối thiểu:** một chương trình Java 17 tự chạy với đầu vào cây `(2 + x) * (-3)`, môi trường `x = 4`, in ra giá trị `-18`, biểu diễn đầy đủ dấu ngoặc, **6 nút**, **độ sâu 3** và tập biến tự do chứa `x`.

## 2. Xem biểu thức như dữ liệu đệ quy

Ta định nghĩa ngữ pháp toán học:

~~~text
Expr ::= Num(value)
       | Var(name)
       | Add(Expr, Expr)
       | Mul(Expr, Expr)
       | Neg(Expr)
~~~

Mỗi nhánh tương ứng một loại nút:

| Nút | Ý nghĩa | Số biểu thức con |
| --- | --- | --- |
| `Num(2)` | Hằng số nguyên `2` | 0 |
| `Var("x")` | Tham chiếu biến tên `x` | 0 |
| `Add(a,b)` | Phép cộng hai biểu thức | 2 |
| `Mul(a,b)` | Phép nhân hai biểu thức | 2 |
| `Neg(e)` | Đổi dấu một biểu thức | 1 |

Đây là **kiểu dữ liệu đại số (algebraic data type)**: một giá trị `Expr` thuộc **một trong năm biến thể**, và một số biến thể lại chứa những giá trị `Expr` khác.

Ngữ pháp này **không chứa** phép chia, gán biến, lệnh lặp hay lệnh in. Ta sẽ mở rộng có kiểm soát ở phần bài tập, không tự mặc định các phép toán ấy tồn tại.

### Vì sao không lưu mọi nút bằng `Object[]`?

Một cấu trúc như `Object[] {"add", left, right}` có thể tạo ra nút sai số đối số hoặc sai kiểu mà trình biên dịch khó phát hiện. Record có tên và `sealed interface` giúp **mỗi biến thể có cấu trúc đúng ngay từ loại dữ liệu**.

## 3. Minh họa cây trước khi viết code

Với:

\[
E=(2+x)\times(-3)
\]

cây AST là:

~~~text
                   Mul
                 /     \
               Add     Neg
              /   \      \
           Num(2) Var(x) Num(3)
~~~

Gốc là `Mul`. Nhánh trái là `Add(Num(2),Var(x))`. Nhánh phải là `Neg(Num(3))`.

- Đánh giá với `x=4`: `(2+4)*(-3)=-18`.
- Duyệt preorder (*nút trước*): `Mul, Add, Num(2), Var(x), Neg, Num(3)`.
- Duyệt postorder (*con trước*): `Num(2), Var(x), Add, Num(3), Neg, Mul`.
- Có `6` nút tính theo số **lần xuất hiện** trong biểu thức.
- Độ sâu tính theo **số nút trên đường dài nhất từ gốc đến lá** là `3`.

**Chú ý:** một phép duyệt **inorder** trên cây có toán tử một ngôi như `Neg` cần quy ước riêng về việc đặt toán tử, nên không có cùng cách hiểu đơn giản như ở cây nhị phân chỉ gồm cộng/nhân.

## 4. Khai báo kiểu `Expr` bằng sealed interface và record

Đoạn sau là phần lõi của bài. Các record được khai báo **bên trong interface** nên có thể tham chiếu bằng `Expr.Num`, `Expr.Add`, ...

~~~java
import java.util.Objects;

sealed interface Expr permits
    Expr.Num, Expr.Var, Expr.Add, Expr.Mul, Expr.Neg {

    record Num(long value) implements Expr {}

    record Var(String name) implements Expr {
        public Var {
            Objects.requireNonNull(name, "name");
            if (name.isBlank()) {
                throw new IllegalArgumentException(
                    "variable name must not be blank"
                );
            }
        }
    }

    record Add(Expr left, Expr right) implements Expr {
        public Add {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Mul(Expr left, Expr right) implements Expr {
        public Mul {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Neg(Expr inner) implements Expr {
        public Neg {
            Objects.requireNonNull(inner, "inner");
        }
    }
}
~~~

### Vì sao mô hình này an toàn hơn?

1. **Sealed:** chỉ những loại được liệt kê trong `permits` mới được trực tiếp triển khai `Expr` theo quy tắc Java.
2. **Record:** các thành phần được khai báo rõ; record có `equals`/`hashCode` theo giá trị.
3. **Compact constructor:** loại null con hoặc tên biến rỗng ngay khi dựng nút.
4. **Bất biến:** không có setter; cây chỉ gồm record/`String` và primitive nên không có state mutable nội bộ để vô tình thay đổi.
5. **Đệ quy có kiểu:** compiler biết `left`, `right` và `inner` luôn là một `Expr`, không cần cast từ `Object`.

Các record này **không bảo đảm cây luôn hữu hạn** nếu người dùng thay mô hình sang object mutable/circular trong phiên bản khác; với chính cấu trúc record bất biến và constructor như trên, cách tạo thông thường sẽ tạo cây hữu hạn nếu quá trình dựng kết thúc.

### Tự dựng cây

~~~java
Expr expression = new Expr.Mul(
    new Expr.Add(
        new Expr.Num(2),
        new Expr.Var("x")
    ),
    new Expr.Neg(new Expr.Num(3))
);
~~~

Đừng nhầm **cây AST** với phép tính đã thực hiện: đoạn trên chỉ **tạo dữ liệu**, chưa tính `2+x` và chưa tra giá trị `x`. Điều này rất hữu ích khi muốn sử dụng cùng biểu thức cho nhiều bộ diễn giải khác nhau.

## 5. Đệ quy cấu trúc: làm việc theo loại nút

Một hàm đệ quy điển hình có hai phần:

- **Trường hợp lá** như `Num` và `Var`: trả kết quả trực tiếp.
- **Trường hợp nội bộ** như `Add`, `Mul` và `Neg`: gọi lại hàm trên cây con rồi kết hợp kết quả.

Sơ đồ:

~~~text
evaluate(Add(a,b), env)
        │
        ├─ evaluate(a, env) → left
        ├─ evaluate(b, env) → right
        └─ addExact(left, right)
                    │
                    ▼
                 kết quả
~~~

Ta có thể lập **một hàm cho mỗi mục tiêu**: đánh giá, in, đếm, thu thập tên biến. Vấn đề là những hàm ấy thường lặp lại **cùng cấu trúc duyệt**. Phép gấp sẽ giúp rút cấu trúc duyệt đó về một nơi.

Trước tiên, hãy viết ít nhất một hàm đệ quy trực tiếp để hiểu cơ chế; nếu học fold trước khi hiểu đệ quy, code generic dễ trở thành một abstraction khó debug.

## 6. Pattern matching cho `instanceof` trong Java 17

Java 17 hỗ trợ cú pháp:

~~~java
if (expr instanceof Expr.Num number) {
    return number.value();
}
~~~

Sau khi pattern khớp, biến `number` có kiểu `Expr.Num` và nằm trong phạm vi hợp lệ của nhánh. Không cần viết:

~~~java
if (expr instanceof Expr.Num) {
    Expr.Num number = (Expr.Num) expr;
    return number.value();
}
~~~

Pattern matching ở đây giúp kết hợp **kiểm tra loại** và **gán biến có kiểu**.

### Giới hạn theo phiên bản Java

Đừng viết ví dụ sau rồi khẳng định chạy như Java 17 không preview:

~~~java
// Minh họa cú pháp của Java mới hơn; KHÔNG dùng trong
// bài Java 17 chạy mặc định:
//
// return switch (expr) {
//     case Expr.Num n -> n.value();
//     case Expr.Neg n -> -evaluate(n.inner(), env);
//     // ...
// };
~~~

**Pattern matching for switch** trở thành tính năng chính thức ở Java 21; trong Java 17 nó còn ở trạng thái preview. Vì thế ta dùng chuỗi `if (expr instanceof ...)` để ví dụ biên dịch bằng `javac` Java 17 thông thường.

## 7. Viết bộ đánh giá đệ quy trực tiếp

Môi trường biến là một `Map<String,Long>` bất biến/được đối xử như chỉ đọc. Hàm nhận cả **AST** và **environment**:

~~~java
import java.util.Map;
import java.util.Objects;

static long evaluate(
    Expr expr,
    Map<String, Long> environment
) {
    Objects.requireNonNull(expr, "expr");
    Objects.requireNonNull(environment, "environment");

    if (expr instanceof Expr.Num n) {
        return n.value();
    }

    if (expr instanceof Expr.Var v) {
        Long value = environment.get(v.name());
        if (value == null) {
            throw new IllegalArgumentException(
                "unknown variable: " + v.name()
            );
        }
        return value;
    }

    if (expr instanceof Expr.Add a) {
        long left = evaluate(a.left(), environment);
        long right = evaluate(a.right(), environment);
        return Math.addExact(left, right);
    }

    if (expr instanceof Expr.Mul m) {
        long left = evaluate(m.left(), environment);
        long right = evaluate(m.right(), environment);
        return Math.multiplyExact(left, right);
    }

    if (expr instanceof Expr.Neg n) {
        long value = evaluate(n.inner(), environment);
        return Math.negateExact(value);
    }

    throw new IllegalStateException(
        "unhandled expression subtype"
    );
}
~~~

**Lưu ý về phạm vi code:** đây là phương thức `static` đặt trong một class như `ExpressionLab`, không phải câu lệnh độc lập ở mức top-level của tệp Java.

Với:

~~~java
long result = evaluate(
    expression,
    Map.of("x", 4L)
);
System.out.println(result); // -18
~~~

### Thứ tự đánh giá được cố ý giữ rõ

Ở `Add` và `Mul`, ta tính **nhánh trái trước nhánh phải**, rồi kết hợp:

~~~java
long left = evaluate(node.left(), environment);
long right = evaluate(node.right(), environment);
~~~

Ngay cả khi phép cộng/nhân có tính giao hoán trong toán học, **thứ tự gặp lỗi** có thể khác. Nếu nhánh trái tham chiếu biến chưa có và nhánh phải gây overflow, thứ tự nào được tính trước có thể ảnh hưởng exception được quan sát.

## 8. Xác định rõ hợp đồng lỗi của phép đánh giá

Trong ví dụ:

| Tình huống | Hành vi |
| --- | --- |
| `Num(-5)` | Trả `-5` |
| `Var("x")` với `x=4` | Trả `4` |
| `Var("missing")` chưa có giá trị | `IllegalArgumentException` |
| `Add(Num(Long.MAX_VALUE),Num(1))` | `ArithmeticException` |
| `Mul(Num(Long.MAX_VALUE),Num(2))` | `ArithmeticException` |
| `Neg(Num(Long.MIN_VALUE))` | `ArithmeticException` |
| `expr` hoặc `environment` null | `NullPointerException` |

Hàm này **không phải evaluator của số thực hay số nguyên vô hạn**. Java `long` có miền hữu hạn và các phép exact ném lỗi khi tràn.

Một cách phát triển khác là trả `Result<Long,EvaluationError>` với biến thể `UnknownVariable`, `Overflow`, `InvalidOperation`. Đó là lựa chọn thiết kế để **biểu diễn lỗi như dữ liệu**, không bắt buộc trong bản thực hành tối thiểu.

Không nên bắt mọi `RuntimeException` rồi trả 0: **biểu thức không tính được** hoàn toàn khác với **biểu thức có giá trị 0**.

## 9. Đệ quy để hiển thị lại biểu thức

Đối với cây, trình bày biểu thức bằng một chuỗi là một phép diễn giải khác:

~~~java
static String render(Expr expr) {
    if (expr instanceof Expr.Num n) {
        return Long.toString(n.value());
    }
    if (expr instanceof Expr.Var v) {
        return v.name();
    }
    if (expr instanceof Expr.Add a) {
        return "(" +
            render(a.left()) + " + " +
            render(a.right()) + ")";
    }
    if (expr instanceof Expr.Mul m) {
        return "(" +
            render(m.left()) + " * " +
            render(m.right()) + ")";
    }
    if (expr instanceof Expr.Neg n) {
        return "(-" + render(n.inner()) + ")";
    }
    throw new IllegalStateException("unhandled expression");
}
~~~

~~~java
System.out.println(render(expression));
// ((2 + x) * (-3))
~~~

Dùng **dấu ngoặc đầy đủ** giúp biểu diễn không mơ hồ; nó không tối ưu theo quy tắc ưu tiên toán tử hay dễ nhìn nhất. Khi hiển thị chuẩn hơn, cần quy định ưu tiên, tính kết hợp và trường hợp số âm; đó là bài mở rộng về **pretty-printing**.

### Phép diễn giải khác nhau nhưng cùng AST

`evaluate(expression, env)` trả `long`; `render(expression)` trả `String`. Cả hai kiểm tra **cùng năm loại nút**, chỉ khác xử lý mỗi loại. Đây chính là tình huống mà một **fold** tổng quát sẽ giúp loại bỏ phần lặp về cấu trúc duyệt.

## 10. Preorder, inorder và postorder

Với cây nhị phân thông thường:

- **Preorder (NLR):** xử lý *nút*, rồi *trái*, rồi *phải*.
- **Inorder (LNR):** duyệt *trái*, xử lý *nút*, rồi *phải*.
- **Postorder (LRN):** duyệt *trái*, rồi *phải*, rồi xử lý *nút*.

Với AST hiện tại còn có `Neg` là **toán tử một ngôi**. Ta định nghĩa:

- Preorder: ghi `Neg` trước cây con.
- Postorder: ghi `Neg` sau cây con.
- Inorder cho `Neg` cần chọn nơi ghi toán tử; ta sẽ **đặt `Neg` trước cây con** để mô phỏng dấu âm tiền tố.

Ví dụ preorder:

~~~text
Mul → Add → Num(2) → Var(x) → Neg → Num(3)
~~~

Ví dụ postorder:

~~~text
Num(2) → Var(x) → Add → Num(3) → Neg → Mul
~~~

Phần lớn phép đánh giá số học đệ quy theo hướng **tính kết quả con trước, rồi xử lý nút cha**, tức gần với **postorder**. Tuy nhiên, khi kết hợp bằng phép toán có lỗi hoặc tác dụng phụ, **thứ tự** vẫn cần là một phần của hợp đồng.

## 11. Bài thực hành nhỏ: thu thập nhãn theo preorder

Ta dùng một danh sách mutable **chỉ tồn tại trong lời gọi** để ghi lại thứ tự, sau đó trả snapshot bất biến:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> preorder(Expr expr) {
    List<String> labels = new ArrayList<>();
    visitPreorder(expr, labels);
    return List.copyOf(labels);
}

private static void visitPreorder(
    Expr expr,
    List<String> out
) {
    out.add(label(expr));

    if (expr instanceof Expr.Add a) {
        visitPreorder(a.left(), out);
        visitPreorder(a.right(), out);
    } else if (expr instanceof Expr.Mul m) {
        visitPreorder(m.left(), out);
        visitPreorder(m.right(), out);
    } else if (expr instanceof Expr.Neg n) {
        visitPreorder(n.inner(), out);
    }
}

private static String label(Expr expr) {
    if (expr instanceof Expr.Num n) {
        return "num:" + n.value();
    }
    if (expr instanceof Expr.Var v) {
        return "var:" + v.name();
    }
    if (expr instanceof Expr.Add) {
        return "add";
    }
    if (expr instanceof Expr.Mul) {
        return "mul";
    }
    if (expr instanceof Expr.Neg) {
        return "neg";
    }
    throw new IllegalStateException("unknown expression");
}
~~~

Với cây mẫu, kỳ vọng:

~~~text
[mul, add, num:2, var:x, neg, num:3]
~~~

**Mutable local list không trái với tư duy hàm một cách máy móc.** Danh sách được tạo mới trong lời gọi, không chia sẻ ra bên ngoài cho tới khi chuyển thành `List.copyOf`. Bản thân AST không bị sửa và caller chỉ nhận danh sách bất biến. Đây là một đánh đổi triển khai có thể chấp nhận khi mục tiêu chính là **kết quả của phép duyệt dễ suy luận**.

## 12. Postorder và ý nghĩa của phép đánh giá

Đổi vị trí ghi nhãn sang **sau** khi duyệt các con:

~~~java
static List<String> postorder(Expr expr) {
    List<String> labels = new ArrayList<>();
    visitPostorder(expr, labels);
    return List.copyOf(labels);
}

private static void visitPostorder(
    Expr expr,
    List<String> out
) {
    if (expr instanceof Expr.Add a) {
        visitPostorder(a.left(), out);
        visitPostorder(a.right(), out);
    } else if (expr instanceof Expr.Mul m) {
        visitPostorder(m.left(), out);
        visitPostorder(m.right(), out);
    } else if (expr instanceof Expr.Neg n) {
        visitPostorder(n.inner(), out);
    }

    out.add(label(expr));
}
~~~

Kết quả trên cây mẫu:

~~~text
[num:2, var:x, add, num:3, neg, mul]
~~~

Ở đây `label` và `ArrayList` được định nghĩa ở mục trước; đây là **phần mở rộng trong cùng lớp**.

Tại sao postorder tự nhiên cho đánh giá cây? Để tính `Add(a,b)`, ta cần kết quả của `a` và `b`. Như vậy **kết quả con phải có trước khi kết hợp ở cha**. Đây cũng là nguyên tắc của structural fold mà ta sắp xây dựng.

### Inorder trong cây biểu thức

Với biểu thức `a+b`, inorder cho ra `a, add, b`; nhưng nếu chỉ nối token mà không có ngoặc, phép cộng/nhân lồng nhau có thể bị hiểu sai. Chẳng hạn, cây `Mul(Add(a,b),c)` phải in `(a+b)*c`, không chỉ `a+b*c`. Vì vậy **inorder là thứ tự duyệt**, không tự động là một pretty-printer đúng ngữ nghĩa.

## 13. Đếm nút và tính độ sâu bằng đệ quy

Hai phép đo hình dạng cây:

~~~java
static int countNodes(Expr expr) {
    if (expr instanceof Expr.Num ||
        expr instanceof Expr.Var) {
        return 1;
    }
    if (expr instanceof Expr.Add a) {
        return Math.addExact(
            1,
            Math.addExact(
                countNodes(a.left()),
                countNodes(a.right())
            )
        );
    }
    if (expr instanceof Expr.Mul m) {
        return Math.addExact(
            1,
            Math.addExact(
                countNodes(m.left()),
                countNodes(m.right())
            )
        );
    }
    if (expr instanceof Expr.Neg n) {
        return Math.addExact(1, countNodes(n.inner()));
    }
    throw new IllegalStateException("unknown expression");
}

static int depth(Expr expr) {
    if (expr instanceof Expr.Num ||
        expr instanceof Expr.Var) {
        return 1;
    }
    if (expr instanceof Expr.Add a) {
        return 1 + Math.max(
            depth(a.left()), depth(a.right())
        );
    }
    if (expr instanceof Expr.Mul m) {
        return 1 + Math.max(
            depth(m.left()), depth(m.right())
        );
    }
    if (expr instanceof Expr.Neg n) {
        return 1 + depth(n.inner());
    }
    throw new IllegalStateException("unknown expression");
}
~~~

Với cây `(2+x)*(-3)`:

~~~java
System.out.println(countNodes(expression)); // 6
System.out.println(depth(expression));      // 3
~~~

**Quy ước độ sâu:** lá có độ sâu `1`, cha có độ sâu `1 + max(độ sâu các con)`. Một số tài liệu định nghĩa độ cao theo **số cạnh** nên lá có chiều cao `0`; nếu dùng quy ước đó, hãy ghi rõ và điều chỉnh test, không gọi hai kết quả khác nhau là bug.

### Nhận ra cấu trúc trùng lặp

`countNodes` và `depth` đều kiểm tra lại năm loại nút, gọi đệ quy xuống con và **chỉ đổi công thức gộp**. Khi thêm `Div` hoặc `Pow`, ta phải sửa nhiều hàm. Ta cần một abstraction mô tả **cách xử lý từng loại nút** trong khi giữ logic duyệt chung.

## 14. Từ đệ quy tới fold: ý tưởng “thay constructor bằng phép xử lý”

Với nút:

~~~java
new Expr.Add(left, right)
~~~

ta muốn sau khi xử lý cây con nhận được hai giá trị `R`:

~~~text
fold(left)  ──► R_left
fold(right) ──► R_right
                      │
                      ▼
            algebra.add(R_left, R_right)
                      │
                      ▼
                     R
~~~

Tương tự:

~~~text
Num(value)    → algebra.literal(value)
Var(name)     → algebra.variable(name)
Neg(inner)    → algebra.negate(fold(inner))
Add(left,right) → algebra.add(fold(left),fold(right))
Mul(left,right) → algebra.multiply(fold(left),fold(right))
~~~

Ta chỉ cần một **algebra** (bộ phép xử lý cho năm constructor) và một **foldExpr** đệ quy.

Nếu `R = Long`, algebra có thể **đánh giá biểu thức**. Nếu `R = String`, algebra có thể **in biểu thức**. Nếu `R = Integer`, algebra có thể **đếm nút hoặc đo độ sâu**. Nếu `R = Expr`, algebra có thể **tạo một cây đã biến đổi**.

### Liên hệ với Functor và catamorphism

Trong mô hình ngôn ngữ hàm, cấu trúc cây đệ quy có thể được mô tả bằng *base functor*, và **catamorphism** thay việc dựng một nút bằng phép gộp tương ứng. Ta không cần triển khai higher-kinded types trong Java 17 để học ý tưởng: **“thay các constructor bằng các hàm của một algebra”** đã là một biểu hiện rất cụ thể của fold trên cây.

Fold không phải chỉ là một vòng lặp hay một tên mới cho `reduce` trên danh sách. Nó thể hiện **quy tắc đệ quy của toàn bộ cấu trúc dữ liệu**.

## 15. Khai báo `Algebra<R>`

~~~java
interface Algebra<R> {
    R literal(long value);

    R variable(String name);

    R add(R left, R right);

    R multiply(R left, R right);

    R negate(R inner);
}
~~~

Ở đây:

- `literal` nhận payload của nút `Num`.
- `variable` nhận payload của nút `Var`.
- `add` nhận **kết quả đã fold** của hai con, không phải hai `Expr` gốc.
- `multiply` cũng nhận hai kết quả kiểu `R`.
- `negate` nhận kết quả đã fold của một con.

Hợp đồng này **có nhiều abstract method**, nên không phải functional interface một phương thức (SAM). Trong Java, dùng một anonymous class hoặc class có tên làm implementation là bình thường; không nên ép tất cả vào một `Function<Object,Object>` để trông giống “phong cách hàm”.

### Một kiểu R cho mọi kết quả con

Nếu `R=String`, mọi nút đều phải cho một `String`. Nếu `R=Long`, mỗi nút cho một `Long`. Đây là một **fold đồng nhất** trong đó mỗi bước ghép những giá trị đã qua duyệt.

Với thuật toán cần biết **nút gốc ban đầu** hoặc cần truy cập **cây con chưa đánh giá**, algebra này có thể chưa đủ; ta sẽ nêu giới hạn ở phần về nhánh điều kiện, môi trường biến và lỗi.

## 16. Viết duy nhất một hàm `foldExpr`

~~~java
import java.util.Objects;

static <R> R foldExpr(
    Expr expr,
    Algebra<R> algebra
) {
    Objects.requireNonNull(expr, "expr");
    Objects.requireNonNull(algebra, "algebra");

    if (expr instanceof Expr.Num n) {
        return algebra.literal(n.value());
    }

    if (expr instanceof Expr.Var v) {
        return algebra.variable(v.name());
    }

    if (expr instanceof Expr.Add a) {
        R left = foldExpr(a.left(), algebra);
        R right = foldExpr(a.right(), algebra);
        return algebra.add(left, right);
    }

    if (expr instanceof Expr.Mul m) {
        R left = foldExpr(m.left(), algebra);
        R right = foldExpr(m.right(), algebra);
        return algebra.multiply(left, right);
    }

    if (expr instanceof Expr.Neg n) {
        R inner = foldExpr(n.inner(), algebra);
        return algebra.negate(inner);
    }

    throw new IllegalStateException(
        "unhandled expression subtype"
    );
}
~~~

Hàm này:

1. Xác định nút bằng pattern matching của Java 17.
2. Nếu là lá, gọi phép xử lý tương ứng.
3. Nếu có con, gọi **chính `foldExpr`** trên các con.
4. Gọi phép xử lý nút hiện tại bằng các kết quả con đã được tính.
5. Không biết trước `R` là số, chuỗi, tập hợp, AST hay một hàm.

### Fold là postorder về mặt kết hợp

Lệnh `algebra.add(left,right)` chỉ được gọi **sau** khi `left` và `right` đã được tính. Đó là một dạng **bottom-up traversal**. Java đánh giá biểu thức/lời gọi theo thứ tự xác định, và code ở đây chủ động tính con trái rồi con phải, nên khi xảy ra exception ở con trái, con phải chưa được xử lý.

**Hạn chế quan trọng:** khi `R` là giá trị đã tính ngay (ví dụ `Long`), fold này xử lý **cả hai con** của phép toán nhị phân trước khi gọi `algebra.add`/`multiply`. Nó không tự cung cấp cơ chế đánh giá lười hoặc short-circuit.

## 17. Dùng fold để tính giá trị

Một algebra với `R = Long`:

~~~java
import java.util.Map;
import java.util.Objects;

static long evaluateWithFold(
    Expr expr,
    Map<String, Long> environment
) {
    Objects.requireNonNull(environment, "environment");

    Algebra<Long> evaluator = new Algebra<>() {
        public Long literal(long value) {
            return value;
        }

        public Long variable(String name) {
            Long value = environment.get(name);
            if (value == null) {
                throw new IllegalArgumentException(
                    "unknown variable: " + name
                );
            }
            return value;
        }

        public Long add(Long left, Long right) {
            return Math.addExact(left, right);
        }

        public Long multiply(Long left, Long right) {
            return Math.multiplyExact(left, right);
        }

        public Long negate(Long inner) {
            return Math.negateExact(inner);
        }
    };

    return foldExpr(expr, evaluator);
}
~~~

Đầu ra:

~~~java
System.out.println(
    evaluateWithFold(expression, Map.of("x", 4L))
); // -18
~~~

Điều quan trọng không phải giảm số dòng Java trong lần đầu triển khai — anonymous class có thể dài hơn một hàm đệ quy trực tiếp. **Lợi ích nằm ở việc nhiều bài toán cùng tái sử dụng một bộ duyệt cấu trúc**, và mỗi algebra chỉ thể hiện chính sách xử lý nút.

### Có “tính thuần” không?

Khi `environment` là dữ liệu ổn định (ví dụ `Map.of` bất biến) và algebra chỉ tính số, cùng input trả cùng kết quả hoặc cùng loại lỗi; không đọc hoặc ghi state ngoài. Nếu caller truyền một `HashMap` rồi sửa đồng thời trong lúc đánh giá, **kiểu `Map` không tự bảo đảm bất biến hoặc thread safety**. Nên truyền snapshot bất biến, hoặc quy định caller không được sửa environment trong lời gọi.

## 18. Dùng fold để render, không thêm một lần duyệt mới

~~~java
static String renderWithFold(Expr expr) {
    Algebra<String> printer = new Algebra<>() {
        public String literal(long value) {
            return Long.toString(value);
        }

        public String variable(String name) {
            return name;
        }

        public String add(String left, String right) {
            return "(" + left + " + " + right + ")";
        }

        public String multiply(String left, String right) {
            return "(" + left + " * " + right + ")";
        }

        public String negate(String inner) {
            return "(-" + inner + ")";
        }
    };

    return foldExpr(expr, printer);
}
~~~

~~~java
System.out.println(renderWithFold(expression));
// ((2 + x) * (-3))
~~~

`foldExpr` hoàn toàn không đổi. Chỉ `Algebra<R>` thay đổi từ tính `Long` sang nối `String`. Đây là ví dụ trực tiếp của **độc lập cơ chế duyệt và ngữ nghĩa diễn giải**.

### Cần tránh đánh đồng render với parse

`renderWithFold` bảo đảm biểu diễn theo quy ước dấu ngoặc đang viết, không tự chứng minh rằng chuỗi có thể được parse bởi một parser bất kỳ. Nếu sau này có parser tương ứng, một luật round-trip có thể kiểm tra:

\[
\operatorname{parse}(\operatorname{render}(e))
\simeq e
\]

với một phép tương đương AST được xác định; phép kiểm tra này cần xét cả tên biến, dấu âm, ưu tiên và associativity.

## 19. Cùng fold để đếm nút và đo độ sâu

Trả về `Integer` cho cả hai bài toán, nhưng algebra có công thức khác nhau.

Đếm nút:

~~~java
static int countNodesWithFold(Expr expr) {
    Algebra<Integer> count = new Algebra<>() {
        public Integer literal(long value) {
            return 1;
        }
        public Integer variable(String name) {
            return 1;
        }
        public Integer add(Integer left, Integer right) {
            return Math.addExact(1, Math.addExact(left, right));
        }
        public Integer multiply(Integer left, Integer right) {
            return Math.addExact(1, Math.addExact(left, right));
        }
        public Integer negate(Integer inner) {
            return Math.addExact(1, inner);
        }
    };

    return foldExpr(expr, count);
}
~~~

Độ sâu:

~~~java
static int depthWithFold(Expr expr) {
    Algebra<Integer> depth = new Algebra<>() {
        public Integer literal(long value) {
            return 1;
        }
        public Integer variable(String name) {
            return 1;
        }
        public Integer add(Integer left, Integer right) {
            return 1 + Math.max(left, right);
        }
        public Integer multiply(Integer left, Integer right) {
            return 1 + Math.max(left, right);
        }
        public Integer negate(Integer inner) {
            return 1 + inner;
        }
    };

    return foldExpr(expr, depth);
}
~~~

Kết quả với cây mẫu:

~~~java
System.out.println(countNodesWithFold(expression)); // 6
System.out.println(depthWithFold(expression));      // 3
~~~

**Không thể suy mục tiêu từ kiểu kết quả alone.** Cả hai có `R=Integer` nhưng khác **algebra**; đếm dùng tổng số nút, độ sâu dùng `max`. Đây là lý do tên `countNodesWithFold` và `depthWithFold` vẫn cần thiết, dù có abstraction generic.

## 20. Tập biến được tham chiếu cũng là một fold

Một bài toán hữu ích khi xây trình biên dịch hoặc bộ kiểm tra quy tắc là **thu thập những tên biến mà biểu thức tham chiếu**:

~~~java
import java.util.HashSet;
import java.util.Set;

static Set<String> unionImmutable(
    Set<String> first,
    Set<String> second
) {
    Set<String> merged = new HashSet<>(first);
    merged.addAll(second);
    return Set.copyOf(merged);
}

static Set<String> referencedVariables(Expr expr) {
    Algebra<Set<String>> collect = new Algebra<>() {
        public Set<String> literal(long value) {
            return Set.of();
        }
        public Set<String> variable(String name) {
            return Set.of(name);
        }
        public Set<String> add(
            Set<String> left,
            Set<String> right
        ) {
            return unionImmutable(left, right);
        }
        public Set<String> multiply(
            Set<String> left,
            Set<String> right
        ) {
            return unionImmutable(left, right);
        }
        public Set<String> negate(Set<String> inner) {
            return inner;
        }
    };

    return foldExpr(expr, collect);
}
~~~

Với cây mẫu:

~~~java
System.out.println(referencedVariables(expression).contains("x"));
// true
System.out.println(referencedVariables(expression).size());
// 1
~~~

`Set` chỉ giữ tên **khác nhau**: nếu `x` xuất hiện ba lần, kết quả vẫn là tập `{"x"}`. Không nên assert thứ tự duyệt khi in một `Set` không có bảo đảm thứ tự iteration. Nếu cần thứ tự dễ đọc, có thể sắp tên khi trình bày:

~~~java
System.out.println(
    new java.util.TreeSet<>(
        referencedVariables(expression)
    )
);
// [x]
~~~

### Tên “biến tự do” và “biến được tham chiếu”

Trong ngôn ngữ hiện tại **không có nút khai báo hoặc ràng buộc biến**, nên mọi biến được tham chiếu cũng là biến tự do. Nếu sau này thêm `Let("x", value, body)`, ta phải phân biệt **biến xuất hiện** và **biến tự do chưa bị binding trong phạm vi**; phép hợp tập đơn giản ở trên không tự xử lý shadowing/scope.

### Vẫn dùng mutation, nhưng bị cô lập

`unionImmutable` dùng `HashSet` mutable **cục bộ** để gộp hiệu quả ở từng bước, rồi trả snapshot `Set.copyOf`. Nó không sửa AST hay một tập dùng chung do caller cung cấp. Vì mỗi bước có thể copy tập kết quả của hai con, chi phí tổng có thể lớn hơn tuyến tính nếu số biến nhiều và cây lệch; không nên khẳng định mọi algebra đều có độ phức tạp `O(n)` chỉ vì `foldExpr` thăm mỗi nút một lần.

## 21. Fold có thể trả về một hàm thay vì kết quả đã tính

Ở `evaluateWithFold`, kiểu `R=Long` khiến giá trị được tính **ngay khi fold**. Nhưng `R` có thể là:

\[
R = Map<String,Long>\rightarrow Long
\]

Tức mỗi nút được diễn giải thành **một hàm nhận environment rồi trả kết quả**. Cách này cho phép “biên dịch” AST thành một hàm Java có thể gọi với nhiều môi trường mà không dựng lại cây:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

static Function<Map<String, Long>, Long>
buildEvaluator(Expr expr) {

    Algebra<Function<Map<String, Long>, Long>> alg =
        new Algebra<>() {

        public Function<Map<String, Long>, Long>
        literal(long value) {
            return env -> value;
        }

        public Function<Map<String, Long>, Long>
        variable(String name) {
            return env -> {
                Long value = env.get(name);
                if (value == null) {
                    throw new IllegalArgumentException(
                        "unknown variable: " + name
                    );
                }
                return value;
            };
        }

        public Function<Map<String, Long>, Long> add(
            Function<Map<String, Long>, Long> left,
            Function<Map<String, Long>, Long> right
        ) {
            return env -> Math.addExact(
                left.apply(env),
                right.apply(env)
            );
        }

        public Function<Map<String, Long>, Long> multiply(
            Function<Map<String, Long>, Long> left,
            Function<Map<String, Long>, Long> right
        ) {
            return env -> Math.multiplyExact(
                left.apply(env),
                right.apply(env)
            );
        }

        public Function<Map<String, Long>, Long> negate(
            Function<Map<String, Long>, Long> inner
        ) {
            return env -> Math.negateExact(inner.apply(env));
        }
    };

    Function<Map<String, Long>, Long> evaluator =
        foldExpr(expr, alg);

    return env -> evaluator.apply(
        Objects.requireNonNull(env, "environment")
    );
}
~~~

~~~java
var evaluator = buildEvaluator(expression);
System.out.println(evaluator.apply(Map.of("x", 4L))); // -18
System.out.println(evaluator.apply(Map.of("x", 5L))); // -21
~~~

`buildEvaluator` không tạo bytecode hay mã máy; nó **tạo một cấu trúc hàm Java** từ AST. Hàm trả về có thể dùng lại với những environment khác nhau.

**Lợi ích khái niệm:** fold hoạt động trên cấu trúc, còn việc có được một **giá trị cuối** hay một **hàm chờ dữ liệu tiếp** phụ thuộc lựa chọn `R`. Đây là cách tiếp cận quen thuộc của FP: biến một phép tính thành một giá trị hàm để hợp thành.

**Cảnh báo về bộ nhớ:** bản thân hàm đã dựng có thể giữ các closure tương ứng với các nhánh; không kết luận nó luôn rẻ hơn gọi evaluator đệ quy. Ngoài ra, environment truyền vào phải không bị sửa ngoài ý muốn trong lúc thực thi.

## 22. Dùng `R = Expr` để tối giản cây

Fold cũng có thể trả về **một biểu thức mới**. Ta muốn tối giản một số quy tắc giữ nguyên ngữ nghĩa:

\[
0+x \rightarrow x,\qquad x+0\rightarrow x
\]

\[
1\times x \rightarrow x,\qquad x\times1\rightarrow x
\]

Và nếu hai con đều là hằng số, ta có thể thực hiện **constant folding** khi phép tính không tràn `long`.

~~~java
static Expr simplify(Expr expr) {
    Algebra<Expr> rewrite = new Algebra<>() {
        public Expr literal(long value) {
            return new Expr.Num(value);
        }

        public Expr variable(String name) {
            return new Expr.Var(name);
        }

        public Expr add(Expr left, Expr right) {
            if (left instanceof Expr.Num n &&
                n.value() == 0L) {
                return right;
            }
            if (right instanceof Expr.Num n &&
                n.value() == 0L) {
                return left;
            }
            if (left instanceof Expr.Num a &&
                right instanceof Expr.Num b) {
                try {
                    return new Expr.Num(
                        Math.addExact(a.value(), b.value())
                    );
                } catch (ArithmeticException overflow) {
                    return new Expr.Add(left, right);
                }
            }
            return new Expr.Add(left, right);
        }

        public Expr multiply(Expr left, Expr right) {
            if (left instanceof Expr.Num n &&
                n.value() == 1L) {
                return right;
            }
            if (right instanceof Expr.Num n &&
                n.value() == 1L) {
                return left;
            }
            if (left instanceof Expr.Num a &&
                right instanceof Expr.Num b) {
                try {
                    return new Expr.Num(
                        Math.multiplyExact(
                            a.value(), b.value()
                        )
                    );
                } catch (ArithmeticException overflow) {
                    return new Expr.Mul(left, right);
                }
            }
            return new Expr.Mul(left, right);
        }

        public Expr negate(Expr inner) {
            if (inner instanceof Expr.Num n) {
                try {
                    return new Expr.Num(
                        Math.negateExact(n.value())
                    );
                } catch (ArithmeticException overflow) {
                    return new Expr.Neg(inner);
                }
            }
            return new Expr.Neg(inner);
        }
    };

    return foldExpr(expr, rewrite);
}
~~~

Thử:

~~~java
Expr before = new Expr.Add(
    new Expr.Mul(
        new Expr.Num(1),
        new Expr.Var("x")
    ),
    new Expr.Num(0)
);

Expr after = simplify(before);

System.out.println(render(before)); // ((1 * x) + 0)
System.out.println(render(after));  // x

System.out.println(evaluate(before, Map.of("x", 7L)));
System.out.println(evaluate(after, Map.of("x", 7L)));
// Cả hai là 7.
~~~

### Vì sao fold tiện cho việc viết lại?

Khi algebra được gọi tại một nút, **các con đã là những AST được tối giản**. Vì vậy một luật ở nút cha có thể khai thác kết quả con, không cần lập trình viên tự quản lý thêm các vòng duyệt để “tối giản cây từ dưới lên”.

Hàm `simplify` giữ nguyên `before`: nó chỉ tạo/có thể tái sử dụng những giá trị `Expr` để trả về `after`. Bản AST là bất biến, nên có thể so sánh hai kết quả mà không sợ quá trình tối giản làm đổi dữ liệu dùng để debug.

### Constant folding với overflow

Nếu `Add(Num(Long.MAX_VALUE), Num(1))`, evaluator phải ném `ArithmeticException`. Hàm đơn giản hóa ở trên **không** biến nó thành một số bị wrap; khi `Math.addExact` ném lỗi, phép viết lại giữ nguyên `Add`. Điều này giúp sự tương đương về hành vi lỗi được bảo toàn cho trường hợp đó.

## 23. Luật toán học chưa chắc bảo toàn hành vi Java

Trong số học thông thường:

\[
0 \times x = 0
\]

Ta có nên viết lại `Mul(Num(0), Var("missing"))` thành `Num(0)`?

**Không**, nếu yêu cầu giữ nguyên hành vi của evaluator hiện tại:

~~~java
Expr problematic = new Expr.Mul(
    new Expr.Num(0),
    new Expr.Var("missing")
);

// evaluate(problematic, Map.of()) ném lỗi unknown variable.
// evaluate(new Expr.Num(0), Map.of()) trả 0.
~~~

Việc rút gọn `0*x→0` đã **bỏ qua việc đánh giá x**, nên làm biến mất lỗi biến không tồn tại. Trong một ngôn ngữ **đánh giá nghiêm ngặt** có phép tính không hoàn toàn xác định cho mọi input, hai biểu thức có thể không tương đương theo mọi quan sát.

### Tương tự: bỏ hai lần đổi dấu có thể sai vì overflow

~~~java
Expr doubleNegation = new Expr.Neg(
    new Expr.Neg(
        new Expr.Num(Long.MIN_VALUE)
    )
);
~~~

Trong số học vô hạn, `-(-x)=x`. Nhưng `Math.negateExact(Long.MIN_VALUE)` ném `ArithmeticException` ngay ở lần đổi dấu trong, nên tối giản thành `Num(Long.MIN_VALUE)` sẽ thay lỗi thành giá trị thành công.

### Tránh luật phân phối tùy tiện khi có exact arithmetic

\[
a\times(b+c) = a\times b + a\times c
\]

là một đẳng thức đại số, nhưng **hai cách nhóm phép toán trên `long` với `Math.*Exact`** có thể gặp overflow ở những giá trị trung gian khác nhau. Một phương án có thể hoàn thành, phương án kia thất bại, dù kết quả toán học cuối cùng ở miền hợp lệ.

Muốn tối ưu an toàn, phải định nghĩa **mô hình số học và điều kiện áp dụng luật**: số nguyên vô hạn, wraparound, checked overflow, số thực hoặc số hữu tỉ dẫn đến các hợp đồng khác nhau.

**Bài học FP cốt lõi:** không chỉ hỏi “hai biểu thức bằng nhau về đại số?”, mà còn hỏi “hai phép biến đổi có **bằng nhau theo mọi hành vi quan sát được** của hệ thống này không?”.

## 24. Fold và tính lười: giới hạn của algebra trên giá trị

Giả sử AST được mở rộng thêm:

~~~text
IfZero(condition, whenZero, otherwise)
~~~

Nếu evaluator tính **cả hai nhánh** trước khi chọn:

~~~text
algebra.ifZero(
    fold(condition),
    fold(whenZero),
    fold(otherwise)
)
~~~

thì nhánh **không được chọn** vẫn có thể ném lỗi vì biến không tồn tại. Như vậy nó **không phù hợp** với ngữ nghĩa nhánh điều kiện chỉ đánh giá phần cần thiết.

Các cách thiết kế đúng hơn gồm:

- Dùng evaluator đệ quy trực tiếp để chọn một nhánh trước khi gọi đệ quy lên nhánh đó.
- Chọn `R = Supplier<Long>` và để algebra tạo phép tính **hoãn thực thi**; chỉ gọi supplier của nhánh được chọn.
- Chọn `R = Function<Environment, Result>` để vừa truyền environment vừa quyết định khi nào tính nhánh.
- Dùng một recursion scheme phù hợp hơn nếu cần mang context từ cha xuống con, memoization hoặc phạm vi biến.

Ngay cả khi `foldExpr` **đã đi qua cấu trúc** và dựng các supplier/hàm cho mọi nhánh, nó chưa nhất thiết **đánh giá giá trị** của các nhánh ấy. Sự khác biệt này là nền tảng của lazy evaluation và hàm bậc cao.

### Thêm `Let` cần suy luận về phạm vi

Nút `Let(name, valueExpr, bodyExpr)` phải đánh giá phần body trong environment đã được mở rộng bằng giá trị của biến `name`, đồng thời xử lý shadowing. Algebra `R=Long` với một environment cố định không đủ tự động diễn đạt hiệu ứng **truyền môi trường khác xuống con body**. Một algebra trả **hàm nhận environment** hoặc evaluator có context là hướng tiếp cận phù hợp hơn.

Không cố nhét mọi AST extension vào một fold cũ bằng các cast `Object`. **Tên kiểu và kiểu R** phải tiếp tục phản ánh mô hình đánh giá đang cần.

## 25. Chương trình Java 17 hoàn chỉnh để chạy và kiểm tra

Các đoạn trước được trình bày theo từng bước, không phải đều đặt trực tiếp ở top-level. Sau đây là một phiên bản **tự chứa**, có thể lưu bằng tên `ExpressionLab.java` để biên dịch với Java 17. Nó dùng **một hàm fold** để in, đếm nút, đo độ sâu và thu thập tên biến; đồng thời giữ evaluator đệ quy trực tiếp để đối chiếu.

~~~java
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ExpressionLab {
    private ExpressionLab() {}

    sealed interface Expr permits
        Expr.Num, Expr.Var, Expr.Add, Expr.Mul, Expr.Neg {

        record Num(long value) implements Expr {}

        record Var(String name) implements Expr {
            public Var {
                Objects.requireNonNull(name);
                if (name.isBlank()) {
                    throw new IllegalArgumentException("blank name");
                }
            }
        }

        record Add(Expr left, Expr right) implements Expr {
            public Add {
                Objects.requireNonNull(left);
                Objects.requireNonNull(right);
            }
        }

        record Mul(Expr left, Expr right) implements Expr {
            public Mul {
                Objects.requireNonNull(left);
                Objects.requireNonNull(right);
            }
        }

        record Neg(Expr inner) implements Expr {
            public Neg {
                Objects.requireNonNull(inner);
            }
        }
    }

    interface Algebra<R> {
        R literal(long value);
        R variable(String name);
        R add(R left, R right);
        R multiply(R left, R right);
        R negate(R inner);
    }

    static <R> R foldExpr(Expr expr, Algebra<R> algebra) {
        Objects.requireNonNull(expr);
        Objects.requireNonNull(algebra);

        if (expr instanceof Expr.Num n) {
            return algebra.literal(n.value());
        }
        if (expr instanceof Expr.Var v) {
            return algebra.variable(v.name());
        }
        if (expr instanceof Expr.Add a) {
            R left = foldExpr(a.left(), algebra);
            R right = foldExpr(a.right(), algebra);
            return algebra.add(left, right);
        }
        if (expr instanceof Expr.Mul m) {
            R left = foldExpr(m.left(), algebra);
            R right = foldExpr(m.right(), algebra);
            return algebra.multiply(left, right);
        }
        if (expr instanceof Expr.Neg n) {
            return algebra.negate(foldExpr(n.inner(), algebra));
        }
        throw new IllegalStateException("unknown Expr subtype");
    }

    static long evaluate(
        Expr expr,
        Map<String, Long> env
    ) {
        Objects.requireNonNull(expr);
        Objects.requireNonNull(env);

        if (expr instanceof Expr.Num n) {
            return n.value();
        }
        if (expr instanceof Expr.Var v) {
            Long value = env.get(v.name());
            if (value == null) {
                throw new IllegalArgumentException(
                    "unknown variable: " + v.name()
                );
            }
            return value;
        }
        if (expr instanceof Expr.Add a) {
            long left = evaluate(a.left(), env);
            long right = evaluate(a.right(), env);
            return Math.addExact(left, right);
        }
        if (expr instanceof Expr.Mul m) {
            long left = evaluate(m.left(), env);
            long right = evaluate(m.right(), env);
            return Math.multiplyExact(left, right);
        }
        if (expr instanceof Expr.Neg n) {
            return Math.negateExact(
                evaluate(n.inner(), env)
            );
        }
        throw new IllegalStateException("unknown Expr subtype");
    }

    static long evaluateByFold(
        Expr expr,
        Map<String, Long> env
    ) {
        Objects.requireNonNull(env);
        Algebra<Long> algebra = new Algebra<>() {
            public Long literal(long v) {
                return v;
            }
            public Long variable(String name) {
                Long found = env.get(name);
                if (found == null) {
                    throw new IllegalArgumentException(
                        "unknown variable: " + name
                    );
                }
                return found;
            }
            public Long add(Long a, Long b) {
                return Math.addExact(a, b);
            }
            public Long multiply(Long a, Long b) {
                return Math.multiplyExact(a, b);
            }
            public Long negate(Long value) {
                return Math.negateExact(value);
            }
        };
        return foldExpr(expr, algebra);
    }

    static String render(Expr expr) {
        Algebra<String> algebra = new Algebra<>() {
            public String literal(long v) {
                return Long.toString(v);
            }
            public String variable(String name) {
                return name;
            }
            public String add(String a, String b) {
                return "(" + a + " + " + b + ")";
            }
            public String multiply(String a, String b) {
                return "(" + a + " * " + b + ")";
            }
            public String negate(String value) {
                return "(-" + value + ")";
            }
        };
        return foldExpr(expr, algebra);
    }

    static int countNodes(Expr expr) {
        Algebra<Integer> algebra = new Algebra<>() {
            public Integer literal(long v) {
                return 1;
            }
            public Integer variable(String name) {
                return 1;
            }
            public Integer add(Integer a, Integer b) {
                return Math.addExact(1, Math.addExact(a, b));
            }
            public Integer multiply(Integer a, Integer b) {
                return Math.addExact(1, Math.addExact(a, b));
            }
            public Integer negate(Integer value) {
                return Math.addExact(1, value);
            }
        };
        return foldExpr(expr, algebra);
    }

    static int depth(Expr expr) {
        Algebra<Integer> algebra = new Algebra<>() {
            public Integer literal(long v) {
                return 1;
            }
            public Integer variable(String name) {
                return 1;
            }
            public Integer add(Integer a, Integer b) {
                return 1 + Math.max(a, b);
            }
            public Integer multiply(Integer a, Integer b) {
                return 1 + Math.max(a, b);
            }
            public Integer negate(Integer value) {
                return 1 + value;
            }
        };
        return foldExpr(expr, algebra);
    }

    static Set<String> referencedVariables(Expr expr) {
        Algebra<Set<String>> algebra = new Algebra<>() {
            public Set<String> literal(long v) {
                return Set.of();
            }
            public Set<String> variable(String name) {
                return Set.of(name);
            }
            public Set<String> add(
                Set<String> a,
                Set<String> b
            ) {
                return union(a, b);
            }
            public Set<String> multiply(
                Set<String> a,
                Set<String> b
            ) {
                return union(a, b);
            }
            public Set<String> negate(Set<String> value) {
                return value;
            }
        };
        return foldExpr(expr, algebra);
    }

    private static Set<String> union(
        Set<String> a,
        Set<String> b
    ) {
        Set<String> merged = new HashSet<>(a);
        merged.addAll(b);
        return Set.copyOf(merged);
    }

    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Expr sample = new Expr.Mul(
            new Expr.Add(
                new Expr.Num(2),
                new Expr.Var("x")
            ),
            new Expr.Neg(new Expr.Num(3))
        );

        Map<String, Long> env = Map.of("x", 4L);
        long direct = evaluate(sample, env);
        long folded = evaluateByFold(sample, env);
        String printed = render(sample);
        int nodes = countNodes(sample);
        int height = depth(sample);
        Set<String> variables = referencedVariables(sample);

        require(direct == -18L, "direct evaluation");
        require(folded == direct, "fold evaluation");
        require(
            printed.equals("((2 + x) * (-3))"),
            "render"
        );
        require(nodes == 6, "node count");
        require(height == 3, "depth");
        require(variables.equals(Set.of("x")), "variables");

        System.out.println("expr = " + printed);
        System.out.println("value = " + direct);
        System.out.println("nodes = " + nodes);
        System.out.println("depth = " + height);
        System.out.println(
            "vars = " + new java.util.TreeSet<>(variables)
        );
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Chạy trong thư mục có file vừa lưu:

~~~bash
javac --release 17 ExpressionLab.java
java ExpressionLab
~~~

Kết quả mong đợi:

~~~text
expr = ((2 + x) * (-3))
value = -18
nodes = 6
depth = 3
vars = [x]
ALL CHECKS PASSED
~~~

**Không cần thư viện ngoài hoặc bật preview features.** Khi muốn dùng `simplify` ở mục 22, thêm phương thức ấy vào bên trong `ExpressionLab`; nó dùng đúng `Expr`, `Algebra` và `foldExpr` ở trên.

Chương trình có dùng vài `HashSet` trong bước gộp tên biến, nhưng mutation chỉ tồn tại bên trong hàm và caller nhận `Set.copyOf`. Các phép tính và AST còn lại không thay đổi dữ liệu đầu vào.

## 26. Từng bước chạy workshop

Nếu không muốn sao chép toàn bộ chương trình ngay, hãy làm tuần tự để hiểu *vì sao* mỗi bước cần thiết:

| Chặng | Thứ cần làm | Dấu hiệu hoàn thành |
| --- | --- | --- |
| A | Định nghĩa năm record và dựng cây mẫu | Dựng được `(2+x)*(-3)`, không cần tính |
| B | Viết `evaluate` với `instanceof` | `x=4` cho `-18` |
| C | Viết `render`, preorder và postorder | Chuỗi/danh sách đúng thứ tự |
| D | Viết `countNodes` và `depth` | `6` và `3` |
| E | Tạo `Algebra<R>` và `foldExpr` | Một lần duyệt dùng được nhiều `R` |
| F | Viết evaluator và printer từ algebra | Kết quả bằng bản đệ quy |
| G | Thu biến, dựng evaluator dạng hàm | Tập biến `{"x"}`; `x=5` trả `-21` |
| H | Tối giản AST không sửa cây gốc | `(1*x)+0` trở thành `x` |
| I | Test lỗi, luật tương đương, giới hạn stack | Không bỏ qua lỗi/overflow |

Mỗi chặng có một **oracle** (kỳ vọng) để so sánh. Đừng bắt đầu tối ưu độ sâu/GC khi chưa chứng minh evaluator và algebra trả kết quả đúng.

### Giữ đầu vào cố định ở các chặng đầu

Thử lần lượt:

~~~text
Num(7)                         → 7
Add(Num(2), Num(3))            → 5
Neg(Num(8))                    → -8
Mul(Add(Num(2),Var(x)),Neg(3)) → -18 với x=4
~~~

Khi code đúng với các ca nhỏ, mới thử cây sâu, overflow, biến thiếu và nhiều nhánh. Tách tình huống giúp tìm được lỗi ở case mới thêm.

## 27. Gỡ lỗi recursion: theo dõi đường đi từ gốc đến nút lỗi

Một lỗi `unknown variable: z` nói biến nào thiếu nhưng chưa nói nó nằm ở **nhánh nào trong AST**. Với cây lớn, có thể bổ sung **đường đi có cấu trúc**:

~~~text
root/mul.left/add.right/var:z
~~~

Một cách đơn giản là truyền tham số `path` vào evaluator đệ quy:

~~~java
static long evaluateWithPath(
    Expr expr,
    Map<String, Long> env,
    String path
) {
    if (expr instanceof Expr.Num n) {
        return n.value();
    }
    if (expr instanceof Expr.Var v) {
        Long value = env.get(v.name());
        if (value == null) {
            throw new IllegalArgumentException(
                "unknown variable " + v.name() +
                " at " + path
            );
        }
        return value;
    }
    if (expr instanceof Expr.Add a) {
        long left = evaluateWithPath(
            a.left(), env, path + "/add.left"
        );
        long right = evaluateWithPath(
            a.right(), env, path + "/add.right"
        );
        return Math.addExact(left, right);
    }
    if (expr instanceof Expr.Mul m) {
        long left = evaluateWithPath(
            m.left(), env, path + "/mul.left"
        );
        long right = evaluateWithPath(
            m.right(), env, path + "/mul.right"
        );
        return Math.multiplyExact(left, right);
    }
    if (expr instanceof Expr.Neg n) {
        return Math.negateExact(
            evaluateWithPath(
                n.inner(), env, path + "/neg.inner"
            )
        );
    }
    throw new IllegalStateException("unknown Expr subtype");
}
~~~

Với `evaluateWithPath(expression, Map.of(), "root")`, lỗi đầu tiên là biến `x` tại `root/mul.left/add.right`.

Đoạn này tập trung vào lỗi **biến thiếu**; với overflow, đường dẫn chưa được đính vào `ArithmeticException`. Nếu cần truy vết đầy đủ, có thể thiết kế `EvaluationError` chứa `path`, loại lỗi và thông tin hợp lệ để debug. Tránh ghi nguyên biểu thức người dùng hoặc dữ liệu nhạy cảm vào log nếu không có chính sách bảo vệ.

### Vì sao không cần `System.out.println` trong từng nút?

In ra console trong fold có thể làm thay đổi chi phí, trộn thứ tự khi chạy nhiều thread và gây nhiễu test. Một **trả về trace như dữ liệu** hoặc **exception có path** có thể tốt hơn. Khi log thực sự là tác dụng phụ cần thiết, đặt nó ở boundary với correlation ID phù hợp.

## 28. Giới hạn call stack: cây sâu khác cây lớn

Hàm `foldExpr` dùng **lời gọi đệ quy của Java**. Mỗi lần đi xuống một mức cây, call stack cần lưu trạng thái của lời gọi chưa hoàn tất. Với cây quá sâu, JVM có thể ném `StackOverflowError` dù AST hợp lệ về cấu trúc.

Hãy phân biệt:

- Cây **rộng nhưng cân bằng**: rất nhiều nút, đường sâu nhất ngắn.
- Cây **lệch**: rất nhiều phép toán xếp liên tiếp trên một nhánh, đường sâu nhất dài.

~~~text
Cân bằng:              Lệch:
       Add                Add
      /   \              /
    Add   Add          Add
   / \     / \         /
 ... ... ... ...      Add
                       /
                     ...
~~~

Nếu có `n` nút:

- Đệ quy duyệt **mỗi nút một lần** nên chi phí duyệt lõi thường `O(n)`.
- Số frame đệ quy đồng thời tỷ lệ với **chiều cao h**: `O(h)`.
- Cây cân bằng có thể có `h = O(log n)`.
- Cây lệch có thể có `h = O(n)`, dễ vượt call stack.

### Không dùng `depth` đệ quy để chống tràn stack

Nếu cây quá sâu, gọi `depth(expression)` có thể đã bị `StackOverflowError` trước khi trả độ sâu. Nếu AST đến từ input không tin cậy, hãy giới hạn kích thước/độ sâu ngay từ parser hoặc dùng một phép duyệt **lặp có stack tường minh**.

Tạo nhiều chục nghìn nút lồng nhau để chứng minh stack overflow không cần thiết trên máy đang chạy dịch vụ: độ sâu chịu ảnh hưởng kích thước stack của JVM và cấu hình runtime, không có một ngưỡng cố định áp dụng mọi môi trường.

## 29. Đếm nút bằng stack tường minh

Khi không muốn dùng call stack của Java, có thể dùng `Deque<Expr>`:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;

static int countNodesIteratively(Expr root) {
    Objects.requireNonNull(root, "root");

    Deque<Expr> pending = new ArrayDeque<>();
    pending.push(root);
    int count = 0;

    while (!pending.isEmpty()) {
        Expr current = pending.pop();
        count = Math.addExact(count, 1);

        if (current instanceof Expr.Add a) {
            pending.push(a.right());
            pending.push(a.left());
        } else if (current instanceof Expr.Mul m) {
            pending.push(m.right());
            pending.push(m.left());
        } else if (current instanceof Expr.Neg n) {
            pending.push(n.inner());
        }
    }

    return count;
}
~~~

~~~java
System.out.println(countNodesIteratively(expression)); // 6
~~~

Ta đẩy **con phải trước con trái**, vì stack là LIFO và muốn xử lý con trái trước. Nút `Num`/`Var` không có con nên không đẩy gì.

### Đây là stack, không phải queue

`push`/`pop` trên `ArrayDeque` tạo duyệt **depth-first**. Nếu dùng `addLast`/`removeFirst` và thêm con vào cuối, ta có một phép duyệt **breadth-first**. Chọn cấu trúc dữ liệu theo **thứ tự duyệt cần thiết**, không phải chỉ vì nó thay thế được recursion.

### Có hoàn toàn tránh dùng bộ nhớ phụ không?

Không. Ta chuyển phần lưu trạng thái từ **call stack** sang **heap** của `ArrayDeque`. Trong trường hợp xấu nhất, stack tường minh vẫn có thể chiếm `O(n)` bộ nhớ, nhưng dễ áp dụng hạn mức, kiểm soát độ sâu hoặc cơ chế dừng theo ứng dụng hơn. Với một fold postorder tổng quát, cần thêm cấu trúc để nhớ **nút đã mở rộng và kết quả con**, chứ không chỉ stack nút như phép đếm preorder.

## 30. Tree và DAG: đếm lần xuất hiện khác đếm object duy nhất

Vì các record là bất biến, có thể **chia sẻ cùng một object con** trong nhiều vị trí của biểu thức:

~~~java
Expr shared = new Expr.Add(
    new Expr.Num(1),
    new Expr.Var("x")
);

Expr repeated = new Expr.Mul(shared, shared);
~~~

Đồ thị tham chiếu lúc này có cấu trúc **Directed Acyclic Graph (DAG)** với node `shared` được tham chiếu hai lần. Về ngữ nghĩa biểu thức, đó là:

\[
(1+x)\times(1+x)
\]

`countNodes(repeated)` và `countNodesIteratively(repeated)` trả `7` theo **số lần xuất hiện khi khai triển cây**:

~~~text
Mul                  = 1 occurrence
Add được dùng 2 lần   = 2 occurrences
Num(1) được dùng 2 lần = 2 occurrences
Var(x) được dùng 2 lần = 2 occurrences
Tổng                  = 7
~~~

Trong bộ nhớ chỉ có **4 object AST khác nhau theo identity**: `Mul`, `Add`, `Num`, `Var`. Đây là hai câu hỏi khác nhau:

- **Expanded node count:** biểu thức khi khai triển có bao nhiêu lần xuất hiện? → `7`.
- **Distinct object count:** có bao nhiêu object duy nhất? → `4`.

Nếu muốn đếm theo identity, dùng một tập identity-được-định-nghĩa phù hợp, không dùng `HashSet<Expr>` thông thường để nhầm **đẳng thức theo giá trị của record** với **identity object**.

### Memoization không phải lúc nào cũng an toàn

Với biểu thức thuần và cùng environment ổn định, có thể memoize kết quả của một subtree dùng nhiều lần. Nhưng nếu evaluator đọc random/clock hoặc environment thay đổi, cache có thể trả sai. Nếu có scope như `Let`, cùng node cũng có thể được đánh giá trong **những môi trường khác nhau**; khóa cache phải tính đến ngữ cảnh hoặc tránh cache.

**Tối ưu hóa cần giữ đúng ngữ nghĩa, không chỉ tiết kiệm số lời gọi.**

## 31. Độ phức tạp: bộ duyệt chung không tự làm mọi algebra nhanh

Đặt:

- `n` = số lần xuất hiện nút mà bộ duyệt phải xử lý.
- `h` = độ cao/độ sâu theo số nút trên đường dài nhất.

| Bài toán | Số lần duyệt | Chi phí bổ sung cần lưu ý |
| --- | --- | --- |
| Đánh giá `Long` | Một lượt từ dưới lên | Thường `O(n)` thời gian, `O(h)` call stack |
| Đếm nút | Một lượt | `O(n)`, `O(h)` stack |
| Đo độ sâu | Một lượt | `O(n)`, `O(h)` stack |
| In chuỗi bằng phép cộng String | Một lượt hình thức | Sao chép chuỗi có thể tạo chi phí vượt `O(n)` ở cây lệch |
| Gộp tập biến bằng `Set.copyOf` | Một lượt hình thức | Copy các tập con có thể khiến chi phí vượt tuyến tính |
| Tối giản trả AST mới | Một lượt | `O(n)` thao tác cục bộ trong ví dụ; allocation tùy số nút |
| Duyệt lặp với `Deque` | Một lượt | `O(n)` thời gian, bộ nhớ heap theo số nút chờ |

Điểm cần nhớ: **“fold duyệt mỗi nút một lần” không có nghĩa phép gộp ở mỗi nút có chi phí O(1).**

### Ví dụ tạo String

Mỗi `algebra.add(left,right)` nối hai chuỗi kết quả. Java `String` bất biến, nên tạo chuỗi mới có thể sao chép nội dung. Với cây rất lệch, một số ký tự có thể bị sao chép qua nhiều mức tổ tiên, làm chi phí gần `O(n^2)` theo độ dài chuỗi.

Nếu render AST cực lớn, hãy cân nhắc `StringBuilder` được cấp phát **một lần cho thao tác render**, rồi duyệt append hoặc dùng một cấu trúc `Doc` cho pretty-printing; đó là một tối ưu triển khai, không thay đổi mục tiêu mô hình giá trị bất biến.

### Đọc đúng giới hạn của performance

Một AST vài chục nút phục vụ kiểm tra điều kiện nghiệp vụ thường ưu tiên **dễ kiểm tra và tính đúng**. Chỉ tối ưu memoization, stack tường minh hoặc algebra tích lũy phức tạp khi **quy mô AST và số liệu đo** thực sự đòi hỏi.

## 32. Bảng test cơ bản trước khi mở rộng ngữ pháp

| AST | Environment | Kết quả cần kiểm tra |
| --- | --- | --- |
| `Num(7)` | Rỗng | `7` |
| `Var("x")` | `x = -4` | `-4` |
| `Add(Num(2),Num(3))` | Rỗng | `5` |
| `Mul(Num(6),Num(7))` | Rỗng | `42` |
| `Neg(Num(8))` | Rỗng | `-8` |
| `Mul(Add(2,x),Neg(3))` | `x = 4` | `-18` |
| `Var("missing")` | Rỗng | `IllegalArgumentException` |
| `Add(Num(Long.MAX_VALUE),Num(1))` | Rỗng | `ArithmeticException` |
| `Neg(Num(Long.MIN_VALUE))` | Rỗng | `ArithmeticException` |
| `Add(Num(0),Var("x"))` | `x = 5` | `5`; sau simplify vẫn `5` |
| `Mul(Num(0),Var("missing"))` | Rỗng | Vẫn lỗi biến thiếu; không rewrite thành `Num(0)` |

Đây là những **test oracle**: giá trị mong đợi được xác định theo hợp đồng chứ không lấy từ kết quả của chính `evaluate` đang kiểm thử.

### Một số assertions Java không cần JUnit

~~~java
Expr e = new Expr.Add(
    new Expr.Num(2),
    new Expr.Num(3)
);

if (evaluate(e, Map.of()) != 5L) {
    throw new AssertionError("2 + 3 must be 5");
}

boolean overflowDetected = false;

try {
    evaluate(
        new Expr.Add(
            new Expr.Num(Long.MAX_VALUE),
            new Expr.Num(1)
        ),
        Map.of()
    );
} catch (ArithmeticException expected) {
    overflowDetected = true;
}

if (!overflowDetected) {
    throw new AssertionError(
        "overflow must be reported"
    );
}
~~~

Các câu lệnh trên đặt trong một method như `main` hoặc một test case. Với JUnit 5, có thể thay bằng `assertEquals` và `assertThrows`; không bắt buộc cài thư viện ngoài để hiểu tinh thần kiểm thử.

## 33. Kiểm tra quan hệ giữa các cách diễn giải

Với một AST và environment mà biểu thức đánh giá thành công, ta muốn:

\[
evaluate(e,env)
=
evaluateByFold(e,env)
\]

Nếu áp dụng luật tối giản an toàn:

\[
evaluate(e,env)
=
evaluate(simplify(e),env)
\]

Những luật này **có tiền đề** về lỗi/overflow. Khi biểu thức có thể thất bại, cần xác minh cả **cùng trạng thái thành công/thất bại và loại lỗi**, không chỉ so hai giá trị khi thành công.

### Test vài môi trường với cùng AST

~~~java
Expr sample = new Expr.Mul(
    new Expr.Add(
        new Expr.Num(2),
        new Expr.Var("x")
    ),
    new Expr.Neg(new Expr.Num(3))
);

for (long x : new long[]{-10, 0, 4, 5, 100}) {
    Map<String, Long> env = Map.of("x", x);

    long recursive = evaluate(sample, env);
    long folded = evaluateByFold(sample, env);

    if (recursive != folded) {
        throw new AssertionError(
            "evaluator mismatch at x=" + x
        );
    }
}
~~~

Test này so hai implementation độc lập về **cách duyệt**, nhưng cần thêm **expected cụ thể** (như `x=4 → -18`) để tránh trường hợp cả hai cùng có một bug công thức. Với số nguyên ngẫu nhiên lớn, có thể gặp overflow, nên bộ test property-based phải **định nghĩa trường hợp lỗi** rõ thay vì bỏ qua mọi exception.

### Kiểm tra structural equality của cây gốc

~~~java
Expr original = new Expr.Add(
    new Expr.Mul(
        new Expr.Num(1),
        new Expr.Var("x")
    ),
    new Expr.Num(0)
);

Expr snapshot = original;
Expr simplified = simplify(original);

if (!original.equals(snapshot)) {
    throw new AssertionError("original tree changed");
}

if (!simplified.equals(new Expr.Var("x"))) {
    throw new AssertionError("rewrite failed");
}
~~~

Với record bất biến, `snapshot = original` chỉ giữ cùng tham chiếu; test `original.equals(snapshot)` là **kiểm tra minh họa rất yếu** (gần như hiển nhiên với cùng object), không phải bằng chứng tổng quát cho mọi chương trình. Để bắt lỗi thật ở các cấu trúc mutable, có thể lưu một **giá trị/biểu diễn expected độc lập trước phép biến đổi** và so sau khi chạy. Ở mô hình `Expr` record hiện tại, việc không có setter và không chứa mutable field là cơ sở mạnh hơn cho tính bất biến.

## 34. Các bài tập thực hành theo mức độ

Hãy viết code dùng **Java 17 không bật preview features**, dựa trên AST `Expr` của mục 4 và hàm `foldExpr` của mục 16. Với mỗi bài, nộp **kiểu dữ liệu, phương thức, test giá trị và test lỗi** khi thích hợp. Không lấy output của chính implementation đang test làm expected duy nhất.

### Bài 1 — Tự vẽ và dựng AST

Biểu thức:

\[
(5+x)\times(2+(-y))
\]

Hãy:

1. Vẽ cây gồm `Mul`, hai `Add`, `Neg`, `Num` và `Var`.
2. Dựng bằng các record Java.
3. Dự đoán `render`, số nút và độ sâu trước khi chạy.
4. Tính với `x=3`, `y=1`.

**Tự kiểm tra:** giá trị bằng `8`; số nút bằng `8`; độ sâu bằng `4` theo quy ước lá là `1`.

### Bài 2 — Đệ quy và pattern matching

Viết lại `evaluate` không nhìn code mẫu, chỉ dựa vào ngữ pháp năm constructor. Dùng `if (expr instanceof Expr.Add add)` của Java 17. Tạo riêng test cho mỗi constructor; test nhánh con bên trái được xử lý trước bên phải nếu cả hai có thể ném lỗi.

### Bài 3 — Lỗi biến chưa khai báo

Dựng `Add(Var("x"), Var("y"))` và môi trường chỉ có `x=3`. Hãy xác định thông báo lỗi, kiểm tra evaluator không tự thay `y` bằng `0`. Viết một biến thể `Result` hoặc sealed error type để caller phân biệt `UnknownVariable` và `Overflow`.

### Bài 4 — Render và dấu ngoặc

Với:

~~~text
Mul(Add(Num(1), Num(2)), Num(3))
~~~

Hãy viết `render` trả `"((1 + 2) * 3)"`. Giải thích vì sao chuỗi `"1 + 2 * 3"` có thể cho cách hiểu khác; sau đó bổ sung quy tắc ưu tiên toán tử để giảm dấu ngoặc **mà vẫn bảo toàn cấu trúc ý nghĩa**.

### Bài 5 — Preorder và postorder

Viết hai hàm duyệt xuất `List<String>` như mục 11–12; không dùng biến static accumulator. Tạo test so sánh chính xác thứ tự nhãn với cây `(2+x)*(-3)`. Giải thích vì sao phép đánh giá số học tự nhiên cần kết quả con trước nút cha.

### Bài 6 — Inorder với toán tử một ngôi

Định nghĩa quy tắc inorder cho `Neg` là ghi dấu trừ **trước** cây con, và cho `Add/Mul` là trái–toán tử–phải. Viết một hàm trả danh sách token (không chỉ chuỗi), minh họa sự khác nhau giữa inorder traversal và render có dấu ngoặc đúng.

### Bài 7 — Đếm nút và độ sâu

Viết `countNodes`, `depth` theo đệ quy trực tiếp. Tạo ít nhất ba cây: một nút, cây chỉ có `Neg` lồng nhau, cây cộng/nhân cân bằng. So test theo quy ước độ sâu lá `1`, không trộn số **cạnh** với số **nút**.

### Bài 8 — Tự xây Algebra

Khai báo `interface Algebra<R>` với năm phương thức, triển khai `foldExpr` bằng `instanceof`. Chứng minh bằng một ví dụ `R=String` và một ví dụ `R=Integer` rằng **cơ chế duyệt không đổi khi đổi mục tiêu**.

### Bài 9 — Fold tính toán và tính đúng đắn

Viết algebra `R=Long` có `Math.addExact`/`multiplyExact`/`negateExact`. Kiểm tra `evaluateByFold(e,env) == evaluate(e,env)` với những cây tính được và so loại lỗi trong các ca overflow.

### Bài 10 — Thu thập tên biến

Viết algebra `R=Set<String>`. Với:

~~~text
Add(Var("x"), Mul(Var("x"), Var("y")))
~~~

Kỳ vọng tập `{"x","y"}` và số phần tử là `2`, không phải `3`. Giải thích vì sao kết quả Set không có bảo đảm thứ tự, và so chi phí của việc copy tập sau mỗi nút.

### Bài 11 — Fold trả về một hàm

Xây `Algebra<Function<Map<String,Long>,Long>>` tương tự `buildEvaluator`. Dùng **cùng một evaluator** với `x=4` và `x=5` rồi so kết quả với đệ quy trực tiếp. Giải thích tại sao hàm tạo ra là một giá trị có thể truyền tiếp, nhưng không phải compiled bytecode.

### Bài 12 — Tối giản an toàn

Viết `simplify` với các luật:

~~~text
0 + e → e
e + 0 → e
1 * e → e
e * 1 → e
Num(a) + Num(b) → Num(addExact(a,b))  nếu không overflow
Num(a) * Num(b) → Num(multiplyExact(a,b)) nếu không overflow
Neg(Num(a)) → Num(negateExact(a)) nếu không overflow
~~~

Với `Add(Mul(Num(1),Var("x")),Num(0))`, kỳ vọng `Var("x")`. Kiểm tra cây gốc vẫn giữ giá trị và cấu trúc ban đầu.

### Bài 13 — Phản ví dụ cho luật `0*x=0`

Dựng `Mul(Num(0),Var("missing"))`, đánh giá với environment rỗng và giải thích vì sao rewrite thành `Num(0)` là **sai theo hợp đồng lỗi** của evaluator. Từ đó, đề xuất điều kiện bổ sung để dùng luật này (ví dụ chứng minh nhánh còn lại luôn đánh giá thành công trên mọi môi trường liên quan).

### Bài 14 — Hai lần đổi dấu và overflow

Thử:

~~~text
Neg(Neg(Num(Long.MIN_VALUE)))
~~~

So hành vi của evaluator với việc rewrite thành `Num(Long.MIN_VALUE)`. Vì sao không thể áp dụng vô điều kiện luật `-(-x)=x` khi có `Math.negateExact`?

### Bài 15 — Thêm phép trừ

Mở rộng AST bằng `Sub(Expr left,Expr right)`:

1. Cập nhật `permits` và record.
2. Thêm phép `subtract(R left,R right)` vào `Algebra<R>`.
3. Cập nhật `foldExpr`.
4. Cập nhật evaluator dùng `Math.subtractExact`, renderer, counter, depth, collector tên biến và simplifier.
5. Test tính **không giao hoán**: `Sub(Num(7),Num(2))=5` nhưng đổi thứ tự cho `-5`.

Nếu không sửa một algebra đã dùng, Java sẽ báo lỗi compile do implementation thiếu abstract method mới. Đây là một dạng hỗ trợ phát hiện chỗ cần cập nhật khi mở rộng các biến thể của ADT.

### Bài 16 — Thêm phép chia an toàn

Thêm `Div(left,right)`, định nghĩa chính sách **chia nguyên làm tròn về 0**, từ chối chia cho `0` và xử lý rõ `Long.MIN_VALUE / -1` (trường hợp phép chia Java mặc định bị overflow theo nghĩa toán học). Không được tự nhận `a / b` trong Java luôn ném lỗi cho mọi overflow.

Viết test cho:

~~~text
Div(Num(7),Num(2))       → 3
Div(Num(-7),Num(2))      → -3
Div(Num(7),Num(0))       → lỗi
Div(Num(Long.MIN_VALUE),Num(-1)) → lỗi theo policy
~~~

Xem xét vì sao các luật đại số về phép chia cần điều kiện về chia hết, miền giá trị và xử lý lỗi.

### Bài 17 — Nhánh điều kiện có đánh giá lười

Thêm `IfZero(condition,whenZero,otherwise)`. Dựng:

~~~text
IfZero(Num(0), Num(42), Var("missing"))
~~~

Kết quả mong muốn là `42`, không phải lỗi biến thiếu. Tạo evaluator đệ quy chỉ đánh giá nhánh được chọn; sau đó thử một algebra trả `Supplier<Long>` hoặc `Function<Environment,Long>` để trì hoãn tính nhánh. Giải thích vì sao algebra `R=Long` đánh giá sẵn cả hai nhánh không đáp ứng ngữ nghĩa.

### Bài 18 — Binding và biến tự do

Mở rộng với `Let("x",Num(2),Add(Var("x"),Var("y")))`. Phân biệt:

- **Tên biến xuất hiện:** `x` và `y`.
- **Biến tự do của toàn bộ biểu thức:** chỉ `y`.

Viết evaluator hỗ trợ shadowing (không sửa map do caller cung cấp) và trình bày vì sao phép gộp tập tên đơn giản của mục 20 không xử lý chính xác binding.

### Bài 19 — Duyệt không đệ quy và cây sâu

Viết `countNodesIteratively` dùng `ArrayDeque`. So với `countNodesWithFold` trên những cây nhỏ và trung bình. Tạo cây lệch có độ sâu được **giới hạn trong môi trường thử nghiệm**, kiểm tra vì sao stack tường minh có thể hữu ích. Không cố tình gây `StackOverflowError` trên dịch vụ đang chạy chung.

### Bài 20 — Tree so với DAG

Tạo `shared = Add(Num(1),Var("x"))` rồi `Mul(shared,shared)`. Giải thích tại sao expanded node count là `7` nhưng distinct object count là `4`. Đề xuất thuật toán đếm unique objects bằng identity, và thảo luận khi nào memoization an toàn nếu cùng subtree được sử dụng trong nhiều environment.

### Bài 21 — Kiểm tra quy luật bằng dữ liệu sinh

Sinh ngẫu nhiên những AST nhỏ có chiều sâu tối đa `4`, số literal trong khoảng `-5..5`, environment cố định. Với mỗi cây được phép đánh giá thành công:

~~~text
evaluate(e, env) == evaluateByFold(e, env)
evaluate(e, env) == evaluate(simplify(e), env)
~~~

Giữ seed để tái lập test; nếu biểu thức có lỗi, kiểm tra loại lỗi hoặc loại input đó theo một **tiền đề đã công bố**, không âm thầm bỏ qua.

### Bài 22 — Viết báo cáo thiết kế

So sánh ba hướng:

1. Viết một hàm đệ quy riêng cho mọi mục tiêu.
2. Dùng một `foldExpr` với nhiều `Algebra<R>`.
3. Dùng visitor pattern theo hướng đối tượng.

Đánh giá **nơi phải thay đổi code khi thêm loại nút mới**, khi thêm một phép diễn giải mới, tính an toàn kiểu, khả năng debug và giới hạn recursion. Không chọn chỉ theo số dòng Java ít nhất.

## 35. Gợi ý kiểm tra bài làm

Tự chấm theo những tiêu chí có thể quan sát:

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| AST có kiểu | Sealed hierarchy chỉ cho phép năm nút đã định; constructor không nhận con null |
| Cú pháp Java 17 | Không dùng pattern-switch mà không bật preview; project biên dịch trên Java 17 |
| Đệ quy đúng | Mỗi loại nút có trường hợp xử lý; có điều kiện cơ sở |
| Kết quả số | Cây mẫu với `x=4` cho `-18` |
| Render | Chuỗi `((2 + x) * (-3))` |
| Duyệt | Preorder/postorder đúng các nhãn |
| Đếm và độ sâu | `6` nút, độ sâu `3` |
| Algebra tổng quát | `foldExpr` không cần biết kiểu kết quả cụ thể |
| Nhiều bộ diễn giải | Giá trị, chuỗi, đếm, độ sâu và tập tên biến dùng cùng fold |
| Lỗi rõ ràng | Biến thiếu và overflow không bị đổi thành giá trị 0 |
| Tối giản bảo toàn nghĩa | Có test giá trị và lỗi, không dùng luật nguy hiểm |
| Bất biến | Phép tính/viết lại không sửa AST đầu vào |
| Giới hạn tài nguyên | Nhận diện stack overflow và chi phí gộp String/Set |
| Test độc lập | Expected được tính từ hợp đồng, không chỉ so hai code có thể cùng sai |

### Lỗi thường được phát hiện nhờ các test biên

- Bỏ quên nhánh `Neg` trong `foldExpr`.
- Tính `Mul` bằng cộng hoặc đảo tham số trong phép trừ mới thêm.
- Dùng `+`, `*` không kiểm soát overflow khi contract yêu cầu exact arithmetic.
- Biến thiếu trả null rồi bị unbox ngoài ý muốn, tạo `NullPointerException` khó hiểu.
- Dùng `Set<String>` nhưng đếm số lần xuất hiện như số biến phân biệt.
- Nhầm độ sâu số cạnh với độ sâu số nút.
- Dùng `HashSet<Expr>` để đếm object theo identity thay vì theo giá trị.
- Tối giản `0 * unknownVar` rồi che lỗi.
- Xóa hai `Neg` liên tiếp mà quên trường hợp `Long.MIN_VALUE`.
- Tin fold eager tự hỗ trợ nhánh điều kiện lazy.

**Một bài làm tốt phải giải thích vì sao từng phép biến đổi đúng, không chỉ in ra đúng đáp số của một ví dụ.**

## 36. Những lỗi tư duy thường gặp khi học fold trên cây

| Hiểu nhầm | Điều cần sửa |
| --- | --- |
| “Fold chỉ dùng cho danh sách.” | Fold áp dụng cho nhiều kiểu dữ liệu đệ quy, gồm AST |
| “Fold là một loop ẩn.” | Fold theo cấu trúc cây và algebra xử lý constructor; không nhất thiết là vòng lặp tuyến tính |
| “Pattern matching tự tạo thuật toán.” | Pattern matching chỉ phân biệt biến thể; **đệ quy và công thức** do ta xác định |
| “Sealed interface giúp mọi match tự exhaustive trong if.” | Chuỗi if vẫn cần xử lý mọi biến thể; Java không tự kiểm chứng exhaustive như switch pattern chính thức của JDK mới |
| “Record làm mọi object bất biến sâu.” | Record ngăn thay reference field, không tự copy collection mutable |
| “Fold luôn O(n) cho mọi bài toán.” | Algebra gộp String/Set có thể có chi phí lớn ở mỗi nút |
| “Mọi luật đại số đều hợp lệ cho long.” | Checked overflow và lỗi biến thiếu thay đổi phép tương đương quan sát |
| “0*x luôn có thể rewrite thành 0.” | Eager evaluator vẫn phải đánh giá x, có thể phát sinh lỗi |
| “Hai lần đổi dấu luôn rút gọn được.” | `Long.MIN_VALUE` gây overflow với `negateExact` |
| “Hàm thuần không bao giờ ném exception.” | Hàm thuần vẫn có thể có hợp đồng lỗi xác định |
| “Không dùng mutation ở bất cứ đâu.” | Mutation cục bộ được cô lập có thể là chi tiết triển khai hợp lý |
| “Environment chỉ là global map.” | Truyền môi trường tường minh giúp test, scope và concurrency dễ suy luận |
| “Dùng fold là bắt buộc cho mọi AST.” | Đệ quy trực tiếp có thể rõ hơn khi chỉ có một mục tiêu hoặc khi cần xuống con theo context |
| “Mọi nhánh trong fold đều lazy.” | Fold với `R=Long` ở bài là eager; cần thunk/function để hoãn đánh giá |
| “Cây nhiều nút chắc chắn làm tràn stack.” | Độ sâu của cây, không chỉ số nút, chi phối lượng call stack |
| “Một node shared chỉ được tính một lần.” | Fold bình thường xử lý mỗi lần xuất hiện; memoization cần thiết kế riêng |
| “JDK 17 dùng pattern switch mặc định.” | Pattern matching trong `instanceof` ổn định; switch pattern ở Java 17 còn preview |
| “Chỉ cần test evaluator trên x=4.” | Cần ca lá, lỗi, overflow, biên và luật tương đương |

## 37. Checklist trước khi coi bài thực hành hoàn tất

1. Đã viết ngữ pháp AST với các biến thể và số con đúng chưa?
2. Record có bảo vệ tên biến, con null và các bất biến được công bố không?
3. Java 17 có biên dịch mà không cần preview features không?
4. Các hàm có trường hợp lá rõ ràng để kết thúc đệ quy không?
5. `evaluate` có nhận environment tường minh và không sửa nó không?
6. Biến không có giá trị có tạo lỗi rõ ràng thay vì mặc định 0 không?
7. Có kiểm soát `long` overflow bằng chính sách nhất quán không?
8. `render` có bảo vệ ý nghĩa ưu tiên toán tử bằng ngoặc không?
9. Preorder/postorder có đúng thứ tự và được test độc lập không?
10. Độ sâu được đo bằng số nút hay số cạnh, và test có dùng cùng quy ước không?
11. `foldExpr` có đúng năm trường hợp và gọi con trước khi áp algebra không?
12. Mỗi `Algebra<R>` có mục tiêu/kiểu trả rõ ràng không?
13. Evaluator đệ quy và evaluator dùng fold có trả cùng kết quả ở các ca hợp lệ không?
14. Các ca lỗi của hai evaluator có nhất quán theo hợp đồng không?
15. Tập biến có giữ tên phân biệt và không phụ thuộc thứ tự Set không?
16. Hàm `simplify` có giữ nguyên input và không làm biến mất lỗi đang được quan sát không?
17. Có tránh luật `0*x` và double-negation nguy hiểm dưới checked arithmetic không?
18. Nếu thêm `IfZero`, có giữ đánh giá lười cho nhánh không chọn không?
19. Nếu thêm `Let`, có mô hình hóa scope/biến tự do chính xác không?
20. Có giới hạn độ sâu hoặc kế hoạch duyệt lặp cho AST quá sâu không?
21. Khi subtree được chia sẻ, có phân biệt expanded count và unique identity không?
22. Có nhận diện chi phí nối String và copy Set ở các nút không?
23. Có test với cây tự dựng và expected độc lập, không chỉ so hai code có thể cùng sai không?
24. Có nêu rõ phiên bản Java, lệnh chạy, ví dụ output và cách báo lỗi không?
25. Có tách mọi I/O/debug logging ra ngoài lõi xử lý AST khi có thể không?

## 38. Ghi nhớ

**Cây biểu thức là một kiểu dữ liệu đệ quy.** `sealed interface` và `record` trong Java 17 giúp biểu diễn các biến thể `Num`, `Var`, `Add`, `Mul`, `Neg` một cách có kiểu và không cần sửa state. **Pattern matching cho `instanceof`** giúp xử lý từng loại nút; **đệ quy cấu trúc** kết hợp kết quả của các cây con để tính giá trị, in chuỗi và đo hình dạng cây.

**Phép gấp (`foldExpr`) trừu tượng hóa phần duyệt, còn `Algebra<R>` diễn đạt ngữ nghĩa của mỗi constructor.** Chọn `R=Long` để đánh giá, `R=String` để render, `R=Integer` để đếm/đo độ sâu, `R=Set<String>` để thu biến, `R=Expr` để tối giản, hoặc `R=Function<Environment,Long>` để tạo một evaluator trì hoãn. Đây là một ứng dụng cụ thể của hàm bậc cao, kiểu dữ liệu đại số và tư duy lập trình hàm.

**Tính đúng không chỉ là bằng nhau về toán học.** Với `long` có checked overflow, biến chưa khai báo và ngữ nghĩa đánh giá nghiêm ngặt, những luật như `0*x→0` hoặc `-(-x)→x` có thể thay đổi lỗi quan sát được. Hãy kiểm tra cả **giá trị, lỗi, thứ tự và ranh giới hiệu ứng** khi biến đổi cây; đồng thời cân nhắc độ sâu recursion, chia sẻ subtree và chi phí algebra khi làm việc với AST lớn.

Qua bài thực hành, điều quan trọng không phải thuộc lòng tên *catamorphism* mà là biết **biến cấu trúc đệ quy thành những phép biến đổi có kiểu, dễ kiểm thử, có thể tái sử dụng và đủ rõ để mở rộng mà không phá bất biến**. Đó là nền tảng để áp dụng phong cách hàm vào parser, trình biên dịch, bộ quy tắc, biểu thức truy vấn và các mô hình dữ liệu đệ quy trong phần mềm thực tế.
