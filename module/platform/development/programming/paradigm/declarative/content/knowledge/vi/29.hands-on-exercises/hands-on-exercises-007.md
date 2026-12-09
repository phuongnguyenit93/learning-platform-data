# Dựng cây biểu thức truy vấn bằng Java rồi thông dịch để lấy kết quả

Trong bài thực hành này, ta xây dựng một ngôn ngữ truy vấn nhỏ bằng Java. Người dùng sẽ tạo một **cây biểu thức** mô tả dữ liệu cần đọc, điều kiện lọc, cột cần chiếu, biểu thức tính toán, thứ tự sắp xếp và giới hạn kết quả. Một interpreter duyệt cây đó, áp dụng các phép toán lên dữ liệu mẫu và trả về kết quả.

Mục tiêu là trải nghiệm trực tiếp cách lập trình khai báo tách “muốn lấy dữ liệu gì” khỏi “thực hiện từng bước bằng cách nào”. Cây biểu thức là dữ liệu có cấu trúc; interpreter là engine hiểu dữ liệu đó. Khi đặc tả thay đổi, ta có thể tạo cây khác mà không phải viết lại toàn bộ thuật toán xử lý.

Bài dùng Java 17 trở lên để tận dụng `record`, `sealed interface` và pattern matching với `instanceof`. Không cần thư viện ngoài. Ví dụ chỉ xử lý danh sách đơn hàng trong bộ nhớ, nhưng cấu trúc có thể mở rộng thành DSL, SQL planner hoặc engine xử lý dữ liệu lớn.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Phân biệt query specification với query execution.
- Thiết kế AST có kiểu cho field, literal, phép tính và predicate.
- Dựng một query bằng cách kết hợp các node thay vì viết vòng lặp xử lý trực tiếp.
- Viết interpreter đánh giá AST trên từng record.
- Thực hiện filter, projection, computed field, ordering và limit.
- Kiểm thử kết quả, input rỗng, điều kiện lọc và phép tính số học.
- Nhận biết giới hạn của interpreter ban đầu và đề xuất optimizer hoặc backend mới.

## 2. Bài toán thực tế

Ta có danh sách đơn hàng với các trường:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| `id` | `long` | Mã đơn hàng |
| `customer` | `String` | Tên khách hàng |
| `status` | `String` | Trạng thái đơn |
| `quantity` | `long` | Số lượng sản phẩm |
| `unitPriceCents` | `long` | Đơn giá tính theo cent |

Yêu cầu báo cáo:

1. Chỉ lấy đơn có trạng thái `PAID`.
2. Chỉ giữ đơn có tổng tiền lớn hơn 2.000 cent.
3. Tính `totalCents = quantity * unitPriceCents`.
4. Trả về mã đơn, khách hàng và tổng tiền.
5. Sắp xếp tổng tiền giảm dần.
6. Chỉ lấy tối đa 10 hàng.

Ta có thể viết imperative code bằng vòng lặp, nhưng bài này sẽ mô tả các yêu cầu trên thành AST rồi để interpreter thực hiện.

## 3. Chuẩn bị môi trường

Cài JDK 17 trở lên và kiểm tra:

```bash
java -version
javac -version
```

Tạo file `DeclarativeQueryDemo.java`. Toàn bộ ví dụ có thể đặt trong một file để dễ chạy và quan sát. Không cần Maven hoặc Gradle.

## 4. Thiết kế các node của AST

AST (*Abstract Syntax Tree*) là biểu diễn có cấu trúc của đặc tả. Ta cần hai nhóm node:

- `ValueExpr<T>` biểu diễn giá trị như field, literal hoặc phép tính số học.
- `Predicate` biểu diễn điều kiện đúng/sai như so sánh, AND, OR và NOT.

Việc dùng generic `ValueExpr<T>` giúp compiler kiểm tra một phần tính tương thích kiểu. Ví dụ `GreaterThan` chỉ nhận hai biểu thức số `ValueExpr<Long>`; nó không nhận trực tiếp một biểu thức chuỗi.

```java
sealed interface ValueExpr<T>
    permits TextField, TextLiteral, LongField, LongLiteral,
            MultiplyLong, AddLong {}

record TextField(TextColumn column) implements ValueExpr<String> {}
record TextLiteral(String value) implements ValueExpr<String> {}
record LongField(LongColumn column) implements ValueExpr<Long> {}
record LongLiteral(long value) implements ValueExpr<Long> {}

record MultiplyLong(ValueExpr<Long> left, ValueExpr<Long> right)
    implements ValueExpr<Long> {}

record AddLong(ValueExpr<Long> left, ValueExpr<Long> right)
    implements ValueExpr<Long> {}

sealed interface Predicate
    permits EqualsText, GreaterThan, And, Or, Not {}

record EqualsText(ValueExpr<String> left, ValueExpr<String> right)
    implements Predicate {}

record GreaterThan(ValueExpr<Long> left, ValueExpr<Long> right)
    implements Predicate {}

record And(Predicate left, Predicate right) implements Predicate {}
record Or(Predicate left, Predicate right) implements Predicate {}
record Not(Predicate inner) implements Predicate {}
```

`sealed interface` giới hạn những node được phép triển khai. Khi thêm loại biểu thức mới, ta phải khai báo rõ trong `permits`; điều này giúp interpreter biết tập node mà nó cần xử lý.

## 5. Khai báo schema cho record

Không nên cho query truy cập field bằng tên chuỗi tùy ý như `row.get("someField")`. Ta dùng enum để xác định field hợp lệ:

```java
enum TextColumn {
    CUSTOMER,
    STATUS
}

enum LongColumn {
    ID,
    QUANTITY,
    UNIT_PRICE_CENTS
}

record Order(
    long id,
    String customer,
    String status,
    long quantity,
    long unitPriceCents
) {}
```

Enum giúp tránh lỗi gõ sai tên cột và tạo một allowlist field mà DSL có thể truy cập. Trong hệ thống thật, schema có thể được sinh từ metadata hoặc registry, nhưng vẫn cần kiểm tra field và type trước khi execute.

## 6. Mô tả ordering và projection

Projection đặt tên cho một biểu thức đầu ra. Ví dụ `totalCents` là alias của phép nhân số lượng với đơn giá. Ordering xác định biểu thức sắp xếp và chiều tăng/giảm.

```java
enum Direction {
    ASC,
    DESC
}

record Projection(String alias, ValueExpr<?> expression) {
    Projection {
        Objects.requireNonNull(alias);
        Objects.requireNonNull(expression);
        if (alias.isBlank()) {
            throw new IllegalArgumentException("alias must not be blank");
        }
    }
}

record OrderBy(ValueExpr<Long> key, Direction direction) {
    OrderBy {
        Objects.requireNonNull(key);
        Objects.requireNonNull(direction);
    }
}
```

`ValueExpr<?>` cho phép projection trả về các kiểu khác nhau. Interpreter sẽ đánh giá từng expression và đặt kết quả vào map theo alias. Với hệ thống lớn hơn, có thể thay map bằng schema output có kiểu tĩnh.

## 7. Đóng gói toàn bộ query thành QueryPlan

QueryPlan chứa điều kiện, danh sách projection, ordering tùy chọn và giới hạn số hàng.

```java
record QueryPlan(
    Predicate where,
    List<Projection> projections,
    Optional<OrderBy> orderBy,
    long limit
) {
    QueryPlan {
        Objects.requireNonNull(where);
        projections = List.copyOf(projections);
        orderBy = Objects.requireNonNull(orderBy);

        if (projections.isEmpty()) {
            throw new IllegalArgumentException("at least one projection is required");
        }
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }

        Set<String> aliases = new HashSet<>();
        for (Projection projection : projections) {
            if (!aliases.add(projection.alias())) {
                throw new IllegalArgumentException(
                    "duplicate projection alias: " + projection.alias()
                );
            }
        }
    }
}
```

`List.copyOf` tạo danh sách bất biến từ input, tránh caller sửa projection sau khi query đã được dựng. Kiểm tra alias trùng giúp tránh việc một projection ghi đè kết quả của projection khác.

Ở ví dụ này, `where` là bắt buộc. Có thể mở rộng bằng `Optional<Predicate>` hoặc một node `AlwaysTrue` để biểu diễn query không có điều kiện lọc.

## 8. Viết interpreter cho ValueExpr

Interpreter nhận một node và một record, sau đó trả về giá trị của node trên record đó.

```java
static Object evalValue(ValueExpr<?> expression, Order row) {
    if (expression instanceof TextField field) {
        return switch (field.column()) {
            case CUSTOMER -> row.customer();
            case STATUS -> row.status();
        };
    }

    if (expression instanceof TextLiteral literal) {
        return literal.value();
    }

    if (expression instanceof LongField field) {
        return switch (field.column()) {
            case ID -> row.id();
            case QUANTITY -> row.quantity();
            case UNIT_PRICE_CENTS -> row.unitPriceCents();
        };
    }

    if (expression instanceof LongLiteral literal) {
        return literal.value();
    }

    if (expression instanceof MultiplyLong multiply) {
        long left = (Long) evalValue(multiply.left(), row);
        long right = (Long) evalValue(multiply.right(), row);
        return Math.multiplyExact(left, right);
    }

    if (expression instanceof AddLong add) {
        long left = (Long) evalValue(add.left(), row);
        long right = (Long) evalValue(add.right(), row);
        return Math.addExact(left, right);
    }

    throw new IllegalArgumentException(
        "unsupported expression: " + expression.getClass().getName()
    );
}
```

Interpreter duyệt cây đệ quy. Với `MultiplyLong`, nó đánh giá hai node con rồi nhân kết quả. `Math.multiplyExact` và `Math.addExact` báo `ArithmeticException` khi overflow, thay vì âm thầm wrap số nguyên.

Để đơn giản, phương thức trả `Object` và ép kiểu ở node sử dụng. Một interpreter production có thể dùng visitor, typed evaluator hoặc bytecode để giảm ép kiểu runtime và tạo diagnostic tốt hơn.

## 9. Viết interpreter cho Predicate

Predicate được đánh giá thành boolean:

```java
static boolean test(Predicate predicate, Order row) {
    if (predicate instanceof EqualsText equals) {
        String left = (String) evalValue(equals.left(), row);
        String right = (String) evalValue(equals.right(), row);
        return Objects.equals(left, right);
    }

    if (predicate instanceof GreaterThan greaterThan) {
        long left = (Long) evalValue(greaterThan.left(), row);
        long right = (Long) evalValue(greaterThan.right(), row);
        return left > right;
    }

    if (predicate instanceof And and) {
        return test(and.left(), row) && test(and.right(), row);
    }

    if (predicate instanceof Or or) {
        return test(or.left(), row) || test(or.right(), row);
    }

    if (predicate instanceof Not not) {
        return !test(not.inner(), row);
    }

    throw new IllegalArgumentException(
        "unsupported predicate: " + predicate.getClass().getName()
    );
}
```

`&&` và `||` của Java có short-circuit: vế phải chỉ được đánh giá khi cần. Điều này có ý nghĩa khi mở rộng DSL với function có thể lỗi hoặc có effect. Trong bài này các expression thuần, nhưng interpreter vẫn giữ semantics short-circuit quen thuộc.

## 10. Viết projection và query executor

Projection tạo một map cho mỗi order:

```java
static Map<String, Object> project(QueryPlan plan, Order row) {
    Map<String, Object> values = new LinkedHashMap<>();
    for (Projection projection : plan.projections()) {
        values.put(
            projection.alias(),
            evalValue(projection.expression(), row)
        );
    }
    return Collections.unmodifiableMap(values);
}
```

Executor áp dụng các operator theo đúng thứ tự semantics: filter, sort, limit rồi project.

```java
static List<Map<String, Object>> execute(QueryPlan plan, List<Order> input) {
    Objects.requireNonNull(plan);
    Objects.requireNonNull(input);

    Stream<Order> rows = input.stream()
        .filter(row -> test(plan.where(), row));

    if (plan.orderBy().isPresent()) {
        OrderBy orderBy = plan.orderBy().orElseThrow();
        Comparator<Order> comparator = Comparator.comparingLong(
            row -> (Long) evalValue(orderBy.key(), row)
        );

        if (orderBy.direction() == Direction.DESC) {
            comparator = comparator.reversed();
        }

        rows = rows.sorted(comparator);
    }

    return rows
        .limit(plan.limit())
        .map(row -> project(plan, row))
        .toList();
}
```

Thứ tự `sort` trước `limit` là cần thiết để lấy top-N theo ordering. Nếu limit trước sort, kết quả chỉ là top-N trong một phần input tùy thứ tự nguồn, không phải top-N toàn bộ tập hợp phù hợp.

`Stream.toList()` có từ Java 16 và trả về list không sửa được. Với Java 8–15, thay bằng `.collect(Collectors.toList())` và import `java.util.stream.Collectors`.

## 11. Dựng cây truy vấn

Ta tạo expression `total = quantity * unitPriceCents`, sau đó dùng lại node đó trong filter, projection và ordering:

```java
ValueExpr<String> paidStatus = new TextLiteral("PAID");
ValueExpr<String> statusField = new TextField(TextColumn.STATUS);

ValueExpr<Long> total = new MultiplyLong(
    new LongField(LongColumn.QUANTITY),
    new LongField(LongColumn.UNIT_PRICE_CENTS)
);

Predicate where = new And(
    new EqualsText(statusField, paidStatus),
    new GreaterThan(total, new LongLiteral(2_000))
);

QueryPlan plan = new QueryPlan(
    where,
    List.of(
        new Projection("orderId", new LongField(LongColumn.ID)),
        new Projection("customer", new TextField(TextColumn.CUSTOMER)),
        new Projection("totalCents", total)
    ),
    Optional.of(new OrderBy(total, Direction.DESC)),
    10
);
```

Đoạn code này không duyệt `orders`. Nó chỉ tạo các object mô tả. Chưa có record nào được lọc, nhân hoặc sắp xếp. Ta có thể in `plan` để xem cấu trúc record/AST mà không cần chạy query.

## 12. Dữ liệu mẫu và kết quả mong đợi

```java
List<Order> orders = List.of(
    new Order(101, "An",   "PAID",      2, 1_500),
    new Order(102, "Binh", "PENDING",   1,   900),
    new Order(103, "Chi",  "PAID",      5,   800),
    new Order(104, "An",   "PAID",      1, 5_000),
    new Order(105, "Dung", "CANCELLED", 10, 5_000),
    new Order(106, "Hoa",  "PAID",      1, 1_200)
);
```

Tính tổng tiền:

| ID | Status | Quantity × Unit price | Total cents | Được giữ? |
|---:|---|---:|---:|---|
| 101 | PAID | 2 × 1.500 | 3.000 | Có |
| 102 | PENDING | 1 × 900 | 900 | Không: status |
| 103 | PAID | 5 × 800 | 4.000 | Có |
| 104 | PAID | 1 × 5.000 | 5.000 | Có |
| 105 | CANCELLED | 10 × 5.000 | 50.000 | Không: status |
| 106 | PAID | 1 × 1.200 | 1.200 | Không: total |

Kết quả sau khi sort giảm dần:

```text
{orderId=104, customer=An, totalCents=5000}
{orderId=103, customer=Chi, totalCents=4000}
{orderId=101, customer=An, totalCents=3000}
```

## 13. Chương trình hoàn chỉnh

Ghép các phần trên thành một file. Đây là bản có thể biên dịch trực tiếp bằng JDK 17+:

```java
import java.util.*;
import java.util.stream.Stream;

public class DeclarativeQueryDemo {
    record Order(
        long id,
        String customer,
        String status,
        long quantity,
        long unitPriceCents
    ) {}

    enum TextColumn { CUSTOMER, STATUS }
    enum LongColumn { ID, QUANTITY, UNIT_PRICE_CENTS }
    enum Direction { ASC, DESC }

    sealed interface ValueExpr<T>
        permits TextField, TextLiteral, LongField, LongLiteral,
                MultiplyLong, AddLong {}

    record TextField(TextColumn column) implements ValueExpr<String> {}
    record TextLiteral(String value) implements ValueExpr<String> {}
    record LongField(LongColumn column) implements ValueExpr<Long> {}
    record LongLiteral(long value) implements ValueExpr<Long> {}

    record MultiplyLong(ValueExpr<Long> left, ValueExpr<Long> right)
        implements ValueExpr<Long> {}
    record AddLong(ValueExpr<Long> left, ValueExpr<Long> right)
        implements ValueExpr<Long> {}

    sealed interface Predicate
        permits EqualsText, GreaterThan, And, Or, Not {}

    record EqualsText(ValueExpr<String> left, ValueExpr<String> right)
        implements Predicate {}
    record GreaterThan(ValueExpr<Long> left, ValueExpr<Long> right)
        implements Predicate {}
    record And(Predicate left, Predicate right) implements Predicate {}
    record Or(Predicate left, Predicate right) implements Predicate {}
    record Not(Predicate inner) implements Predicate {}

    record Projection(String alias, ValueExpr<?> expression) {
        Projection {
            Objects.requireNonNull(alias);
            Objects.requireNonNull(expression);
            if (alias.isBlank()) {
                throw new IllegalArgumentException("blank alias");
            }
        }
    }

    record OrderBy(ValueExpr<Long> key, Direction direction) {
        OrderBy {
            Objects.requireNonNull(key);
            Objects.requireNonNull(direction);
        }
    }

    record QueryPlan(
        Predicate where,
        List<Projection> projections,
        Optional<OrderBy> orderBy,
        long limit
    ) {
        QueryPlan {
            Objects.requireNonNull(where);
            projections = List.copyOf(projections);
            orderBy = Objects.requireNonNull(orderBy);
            if (projections.isEmpty()) {
                throw new IllegalArgumentException("no projections");
            }
            if (limit < 0) {
                throw new IllegalArgumentException("negative limit");
            }
            Set<String> aliases = new HashSet<>();
            for (Projection projection : projections) {
                if (!aliases.add(projection.alias())) {
                    throw new IllegalArgumentException("duplicate alias");
                }
            }
        }
    }

    static Object evalValue(ValueExpr<?> expression, Order row) {
        if (expression instanceof TextField field) {
            return switch (field.column()) {
                case CUSTOMER -> row.customer();
                case STATUS -> row.status();
            };
        }
        if (expression instanceof TextLiteral literal) {
            return literal.value();
        }
        if (expression instanceof LongField field) {
            return switch (field.column()) {
                case ID -> row.id();
                case QUANTITY -> row.quantity();
                case UNIT_PRICE_CENTS -> row.unitPriceCents();
            };
        }
        if (expression instanceof LongLiteral literal) {
            return literal.value();
        }
        if (expression instanceof MultiplyLong multiply) {
            long left = (Long) evalValue(multiply.left(), row);
            long right = (Long) evalValue(multiply.right(), row);
            return Math.multiplyExact(left, right);
        }
        if (expression instanceof AddLong add) {
            long left = (Long) evalValue(add.left(), row);
            long right = (Long) evalValue(add.right(), row);
            return Math.addExact(left, right);
        }
        throw new IllegalArgumentException("unsupported expression");
    }

    static boolean test(Predicate predicate, Order row) {
        if (predicate instanceof EqualsText equals) {
            Object left = evalValue(equals.left(), row);
            Object right = evalValue(equals.right(), row);
            return Objects.equals(left, right);
        }
        if (predicate instanceof GreaterThan greaterThan) {
            long left = (Long) evalValue(greaterThan.left(), row);
            long right = (Long) evalValue(greaterThan.right(), row);
            return left > right;
        }
        if (predicate instanceof And and) {
            return test(and.left(), row) && test(and.right(), row);
        }
        if (predicate instanceof Or or) {
            return test(or.left(), row) || test(or.right(), row);
        }
        if (predicate instanceof Not not) {
            return !test(not.inner(), row);
        }
        throw new IllegalArgumentException("unsupported predicate");
    }

    static Map<String, Object> project(QueryPlan plan, Order row) {
        Map<String, Object> values = new LinkedHashMap<>();
        for (Projection projection : plan.projections()) {
            values.put(projection.alias(), evalValue(projection.expression(), row));
        }
        return Collections.unmodifiableMap(values);
    }

    static List<Map<String, Object>> execute(QueryPlan plan, List<Order> input) {
        Stream<Order> rows = input.stream()
            .filter(row -> test(plan.where(), row));

        if (plan.orderBy().isPresent()) {
            OrderBy orderBy = plan.orderBy().orElseThrow();
            Comparator<Order> comparator = Comparator.comparingLong(
                row -> (Long) evalValue(orderBy.key(), row)
            );
            if (orderBy.direction() == Direction.DESC) {
                comparator = comparator.reversed();
            }
            rows = rows.sorted(comparator);
        }

        return rows.limit(plan.limit())
            .map(row -> project(plan, row))
            .toList();
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(101, "An",   "PAID",      2, 1_500),
            new Order(102, "Binh", "PENDING",   1,   900),
            new Order(103, "Chi",  "PAID",      5,   800),
            new Order(104, "An",   "PAID",      1, 5_000),
            new Order(105, "Dung", "CANCELLED", 10, 5_000),
            new Order(106, "Hoa",  "PAID",      1, 1_200)
        );

        ValueExpr<Long> total = new MultiplyLong(
            new LongField(LongColumn.QUANTITY),
            new LongField(LongColumn.UNIT_PRICE_CENTS)
        );

        Predicate where = new And(
            new EqualsText(
                new TextField(TextColumn.STATUS),
                new TextLiteral("PAID")
            ),
            new GreaterThan(total, new LongLiteral(2_000))
        );

        QueryPlan plan = new QueryPlan(
            where,
            List.of(
                new Projection("orderId", new LongField(LongColumn.ID)),
                new Projection("customer", new TextField(TextColumn.CUSTOMER)),
                new Projection("totalCents", total)
            ),
            Optional.of(new OrderBy(total, Direction.DESC)),
            10
        );

        // In AST inspection, the specification is displayed without execution.
        System.out.println("Plan: " + plan);

        List<Map<String, Object>> result = execute(plan, orders);
        result.forEach(System.out::println);

        check(result.size() == 3, "expected three rows");
        check(result.get(0).get("orderId").equals(104L), "first row must be 104");
        check(result.get(1).get("orderId").equals(103L), "second row must be 103");
        check(result.get(2).get("orderId").equals(101L), "third row must be 101");
        check(execute(plan, List.of()).isEmpty(), "empty input must return no rows");

        System.out.println("All checks passed.");
    }
}
```

## 14. Biên dịch và chạy

Trong thư mục chứa file:

```bash
javac --release 17 DeclarativeQueryDemo.java
java DeclarativeQueryDemo
```

Phần kết quả cần thấy:

```text
{orderId=104, customer=An, totalCents=5000}
{orderId=103, customer=Chi, totalCents=4000}
{orderId=101, customer=An, totalCents=3000}
All checks passed.
```

Dòng `Plan: ...` hiển thị cấu trúc record lồng nhau. Nó cho thấy query được biểu diễn thành data. Việc in plan không duyệt danh sách `orders`; chỉ lời gọi `execute(plan, orders)` mới chạy interpreter.

## 15. Theo dõi một record qua interpreter

Xét order `103`:

```text
Order(103, "Chi", "PAID", 5, 800)
```

Interpreter đánh giá:

1. `TextField(STATUS)` trả về `PAID`.
2. `EqualsText(PAID, PAID)` trả về `true`.
3. `LongField(QUANTITY)` trả về `5`.
4. `LongField(UNIT_PRICE_CENTS)` trả về `800`.
5. `MultiplyLong(5, 800)` trả về `4.000`.
6. `GreaterThan(4.000, 2.000)` trả về `true`.
7. `And(true, true)` giữ record.
8. Ordering dùng total `4.000`; projection tạo map đầu ra.

Với order `102`, predicate trạng thái trả về false. Do `And` dùng short-circuit, nhánh kiểm tra total không cần đánh giá. Record bị loại trước sort và projection.

## 16. Kiểm thử theo từng lớp

Chương trình đã có một số check trong `main`. Khi mở rộng, tách chúng thành unit test để xác định lỗi ở AST, interpreter hay executor.

| Nhóm | Case cần kiểm tra | Kết quả mong đợi |
|---|---|---|
| Value expression | Đọc `CUSTOMER`, `STATUS`, `ID` | Trả đúng field |
| Arithmetic | Nhân và cộng số | Trả đúng giá trị |
| Arithmetic boundary | Overflow với `multiplyExact` | Ném `ArithmeticException` |
| Predicate | Equals, GreaterThan, And, Or, Not | Đúng truth value |
| Short-circuit | Vế trái false của AND | Không đánh giá vế phải |
| Filter | Không có hàng phù hợp | List rỗng |
| Projection | Alias và computed field | Đúng key/value |
| Query validation | Alias trùng, limit âm | Từ chối khi tạo plan |
| Ordering | ASC và DESC | Thứ tự đúng |
| Limit | Limit 0, 1 và lớn hơn input | Đúng số hàng |
| Input | Danh sách rỗng | Không lỗi, trả list rỗng |

### 16.1. Test giới hạn số học

Có thể kiểm tra overflow:

```java
try {
    Math.multiplyExact(Long.MAX_VALUE, 2L);
    throw new AssertionError("overflow was expected");
} catch (ArithmeticException expected) {
    // Expected: interpreter must not silently wrap the value.
}
```

### 16.2. Test short-circuit

Trong test riêng, tạo một predicate test double hoặc mở rộng expression có counter để xác minh vế phải không được đánh giá khi vế trái đã quyết định kết quả. Không đưa counter/side effect vào business AST production chỉ để quan sát; instrumentation nên tách khỏi semantics.

### 16.3. Differential test với imperative reference

Viết một hàm imperative nhỏ thực hiện cùng yêu cầu trên dữ liệu mẫu. Chạy cả hai cách và so sánh output theo đúng semantics: cùng các hàng, cùng duplicate behavior và cùng ordering vì query này đã khai báo sort.

## 17. Tách builder khỏi interpreter

Hiện tại `main` vừa tạo dữ liệu, dựng AST, vừa chạy query. Trong ứng dụng thực tế nên tách các vai trò:

- **Model/schema:** định nghĩa record và field hợp lệ.
- **AST:** biểu diễn biểu thức và query plan.
- **Builder/parser:** chuyển API hoặc DSL source thành AST.
- **Validator:** kiểm tra type, alias, field và giới hạn tài nguyên.
- **Interpreter:** thực hiện AST trên backend cụ thể.
- **Observer:** ghi execution ID, operator metrics và diagnostic.

Sự tách biệt này cho phép nhiều frontend cùng dùng một AST, hoặc một AST chạy trên nhiều backend như in-memory interpreter, SQL generator và distributed executor.

## 18. Giới hạn của interpreter hiện tại

Ví dụ có chủ đích giữ nhỏ để tập trung vào cấu trúc. Nó chưa phải một database engine:

- Chỉ hỗ trợ một loại record `Order`.
- Không có join, group-by hoặc aggregate.
- Không có schema inference hoặc type coercion.
- Không hỗ trợ `NULL` theo three-valued logic của SQL.
- Không có parameter binding, index hoặc cost-based optimization.
- Sort dùng bộ nhớ của Java Stream và có thể materialize phần dữ liệu đã lọc.
- `evalValue` dùng `Object` và runtime cast.
- Chưa có authorization policy hoặc resource limit.
- Chưa có cancellation protocol cho execution bất đồng bộ.

Đặc biệt, biểu thức `total` được dùng ở filter, sort và projection nên interpreter có thể tính lại nó cho cùng một row. Trong ví dụ, biểu thức thuần và rẻ nên điều này chấp nhận được. Nếu biểu thức gọi dịch vụ ngoài hoặc có side effect, không được tự ý lặp đánh giá; cần effect model và materialization/memoization với cache scope rõ.

## 19. Bài tập mở rộng

Thực hiện từng yêu cầu và giữ các check cũ chạy được.

### Bài 1 — Thêm LessThan và GreaterOrEqual

Thêm predicate node mới và nhánh xử lý trong `test`. Viết test cho giá trị bằng ngưỡng và ở hai phía của ngưỡng.

### Bài 2 — Thêm field `createdAt`

Thêm kiểu thời gian vào `Order`, một expression node cho thời gian và predicate lọc theo khoảng. Xác định rõ timezone và kiểu `Instant` hay `LocalDate` trước khi triển khai.

### Bài 3 — Thêm nhiều khóa sắp xếp

Thay `OrderBy` đơn bằng `List<Ordering>`. Ví dụ sort `totalCents DESC`, sau đó `orderId ASC` để tie-break kết quả có tổng tiền bằng nhau.

### Bài 4 — Thêm `IsNull`

Cho phép field nullable. Quyết định semantics của predicate khi field null. Nếu muốn mô phỏng SQL, cần phân biệt `TRUE`, `FALSE` và `UNKNOWN`, thay vì dùng boolean hai giá trị.

### Bài 5 — Thêm Aggregate

Tạo node `GroupBy` và `Sum`. Xác định kiểu accumulator, overflow policy và cách xử lý group rỗng. Không cộng partial average bằng cách lấy trung bình các average; hãy giữ cặp `(sum, count)`.

### Bài 6 — In cây AST dễ đọc

Viết visitor hoặc pretty printer để in dạng cây thụt lề:

```text
QueryPlan
  Filter
    And
      EqualsText
        TextField(STATUS)
        TextLiteral(PAID)
      GreaterThan
        MultiplyLong
          LongField(QUANTITY)
          LongField(UNIT_PRICE_CENTS)
        LongLiteral(2000)
  Project
    orderId <- LongField(ID)
    customer <- TextField(CUSTOMER)
    totalCents <- MultiplyLong(...)
  OrderBy(total DESC)
  Limit(10)
```

### Bài 7 — Viết optimizer rule đơn giản

Nhận diện `And(p, AlwaysTrue)` và rút gọn thành `p`. Thêm node `AlwaysTrue`, rồi kiểm thử output trước và sau rewrite giống nhau trên nhiều input. Chỉ áp dụng rewrite khi không làm mất effect hoặc exception quan sát được.

### Bài 8 — Tạo SQL backend

Thay interpreter bằng SQL generator cho subset node hiện có. Sinh SQL với placeholder `?` và danh sách bind parameter riêng; không nối literal do user cung cấp trực tiếp vào SQL text.

### Bài 9 — Đếm operator metrics

Ghi input row count, output row count và thời gian cho filter/sort/project trong cùng execution. Metrics không được chạy lại expression hoặc thêm subscription mới.

### Bài 10 — Chạy song song

Thử chia input thành nhiều partition rồi chạy filter/project riêng. Xác định operator nào có thể merge độc lập, operator nào cần global ordering và vì sao `limit` không thể chỉ áp dụng độc lập rồi nối kết quả tùy ý.

## 20. Gợi ý lời giải cho một số bài tập

### 20.1. Multi-key ordering

Comparator có thể ghép bằng `thenComparing`:

```java
Comparator<Order> comparator = Comparator
    .comparingLong((Order row) -> (Long) evalValue(total, row))
    .reversed()
    .thenComparingLong(Order::id);
```

Đây là ví dụ cho `total DESC, id ASC`. Khi chuyển thành node AST, lưu danh sách ordering thay vì giữ `Comparator` opaque để planner có thể inspect và chuyển sang backend khác.

### 20.2. Constant folding

Với node `AddLong(LongLiteral(2), LongLiteral(3))`, optimizer có thể tạo `LongLiteral(5)`. Test cả trường hợp overflow; nếu dùng `Math.addExact`, rewrite cũng phải báo overflow đúng semantics.

### 20.3. SQL generation

AST `EqualsText(TextField(STATUS), TextLiteral("PAID"))` có thể sinh:

```sql
status = ?
```

với bind list `["PAID"]`. Identifier `status` phải đến từ enum/schema allowlist; giá trị `PAID` là bind parameter. Không serialize credential hoặc sensitive parameter vào plan/debug output.

## 21. Đánh giá thiết kế

Sau khi hoàn thành, tự trả lời:

1. Vì sao dựng AST không tự chạy query?
2. `ValueExpr<Long>` giúp phát hiện lỗi nào trước runtime?
3. Vì sao `filter -> sort -> limit -> project` khác với `filter -> limit -> sort -> project`?
4. Node nào là cấu trúc dữ liệu, node nào là engine behavior?
5. Nếu thêm `DivideLong`, cần định nghĩa gì về chia cho 0 và numeric type?
6. Nếu biểu thức có side effect được dùng ở hai operator, interpreter cần thay đổi gì?
7. Vì sao `NULL` cần semantics riêng khi mô phỏng SQL?
8. Vì sao sort toàn cục không thể thay bằng sort riêng từng partition rồi nối tùy ý?
9. Làm thế nào để cùng AST chạy trên in-memory interpreter và SQL backend?
10. Những phép rewrite nào có thể thực hiện an toàn với expression thuần?

## 22. Checklist hoàn thành

- [ ] Dựng được AST cho field, literal, arithmetic và predicate.
- [ ] Dựng được `QueryPlan` gồm filter, projection, ordering và limit.
- [ ] Interpreter đánh giá đúng từng loại node.
- [ ] Query trả đúng ba order theo thứ tự tổng tiền giảm dần.
- [ ] Input rỗng trả list rỗng.
- [ ] Limit và alias validation hoạt động.
- [ ] Overflow được phát hiện thay vì âm thầm wrap.
- [ ] Đã phân biệt inspect plan với execute query.
- [ ] Đã giải thích vì sao biểu thức thuần có thể được tính lại và effectful expression cần quản lý riêng.
- [ ] Đã xác định các bước tiếp theo để thêm type checking, null semantics, optimizer và backend khác.

Bài thực hành đã dựng một query thành cây biểu thức Java và dùng interpreter để lấy kết quả. Cây AST lưu ý định khai báo; interpreter quyết định cách đánh giá từng node; executor kết hợp filter, sort, limit và projection thành pipeline. Khi tách ba phần này, ta có thể kiểm tra đặc tả độc lập, thêm optimizer hoặc thay backend mà vẫn giữ contract. Bản mẫu đủ nhỏ để chạy trực tiếp nhưng cũng chỉ rõ những phần cần bổ sung trước khi dùng cho dữ liệu lớn hoặc môi trường có side effect.
