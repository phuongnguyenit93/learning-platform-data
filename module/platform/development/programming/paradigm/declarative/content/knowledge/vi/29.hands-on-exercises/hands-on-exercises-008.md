# Thêm phép tối ưu hóa cho DSL và kiểm thử bảo toàn ngữ nghĩa

## Mục tiêu thực hành

Một DSL (Domain-Specific Language) thường bắt đầu bằng một bộ thông dịch đơn giản: phân tích biểu thức, tạo cây cú pháp và đánh giá từng node. Khi số lượng biểu thức hoặc dữ liệu tăng lên, ta muốn tối ưu để giảm phép tính, giảm lượng dữ liệu đọc và tận dụng khả năng của engine bên dưới. Mỗi phép tối ưu đều có nguy cơ làm thay đổi kết quả nếu nó bỏ qua quy tắc kiểu, giá trị null, thứ tự, độ chính xác số hoặc hành vi lỗi.

Bài thực hành này xây dựng một DSL truy vấn đơn hàng nhỏ, sau đó thêm các phép tối ưu hóa trên cây biểu thức và kế hoạch truy vấn. Ta dùng bộ đánh giá gốc làm chuẩn tham chiếu, so sánh kết quả trước và sau tối ưu, rồi bổ sung kiểm thử dựa trên thuộc tính và đo hiệu năng.

Sau bài học, bạn có thể:

- Xác định ngữ nghĩa của DSL trước khi viết optimizer.
- Biểu diễn biểu thức bằng AST có kiểu và tách parser, validator, evaluator, optimizer.
- Cài đặt constant folding, boolean simplification, common subexpression elimination, predicate pushdown và projection pruning.
- Nhận diện điều kiện khiến một phép biến đổi không an toàn, như null, overflow, hàm volatile, thứ tự hoặc tác dụng phụ.
- Kiểm thử optimizer bằng differential testing, property-based testing và các ca biên.
- Đo lợi ích hiệu năng và giữ khả năng giải thích nguồn gốc của kết quả.

## 1. Xác định DSL và hợp đồng ngữ nghĩa

Ta xây dựng DSL đọc đơn hàng với cú pháp minh họa:

```text
orders
  where status == "PAID"
    and total >= 100000
    and (country == "VN" or priority == true)
  select id, total, createdAt
  order by createdAt desc, id asc
  limit 50
```

DSL mô tả tập bản ghi cần lấy. Engine quyết định cách đọc dữ liệu, đánh giá điều kiện và tổ chức các phép toán vật lý. Để optimizer có thể biến đổi biểu thức một cách đáng tin cậy, ngữ nghĩa phải được ghi thành hợp đồng trước.

### 1.1. Ngữ nghĩa của dữ liệu và biểu thức

Trong phiên bản DSL này, ta quy định:

- `id` và `status` là chuỗi; `country` là chuỗi mã quốc gia; `priority` là boolean; `total` là số thập phân `Decimal`; `createdAt` là thời điểm có múi giờ.
- Không có chuyển kiểu ngầm giữa chuỗi, số nguyên, số thập phân và boolean. Hằng số tiền tệ được parse trực tiếp thành `Decimal`, không qua `double`.
- So sánh chuỗi là chính xác và phân biệt hoa thường; không tự chuẩn hóa Unicode, đổi locale hoặc dùng collation theo ngôn ngữ. Muốn so sánh không phân biệt hoa thường, DSL phải dùng hàm đã định nghĩa rõ ngữ nghĩa.
- Giá trị null được hỗ trợ và phép so sánh thông thường với null trả về `UNKNOWN`, theo logic ba giá trị kiểu SQL.
- `and`, `or`, `not` tuân theo bảng chân trị ba giá trị. Một bộ lọc chỉ giữ bản ghi khi điều kiện cho kết quả `TRUE`; `FALSE` và `UNKNOWN` đều bị loại.
- `order by` phải có quy tắc ổn định cho null và tie-break. Trong ví dụ, `createdAt desc` dùng null cuối cùng; nếu hai thời điểm bằng nhau thì sắp xếp tiếp theo `id asc`. `id` được giả định là duy nhất.
- `limit` là số nguyên không âm. `limit 0` trả về tập rỗng.
- Các biểu thức trong `where` chỉ được dùng toán tử và hàm đã đăng ký. DSL không cho phép biểu thức tùy ý thực hiện I/O hoặc thay đổi trạng thái.

Bảng chân trị cần được giữ nhất quán trong parser, evaluator và optimizer:

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Ví dụ, `country == "VN"` khi `country` là null sẽ cho `UNKNOWN`, không tự chuyển thành `FALSE`. Nếu đổi cách xử lý null, tập kết quả của truy vấn có thể thay đổi.

### 1.2. Tách các giai đoạn xử lý

Một pipeline xử lý nên có các giai đoạn riêng:

1. **Parse:** chuyển văn bản DSL thành AST, giữ vị trí nguồn để báo lỗi.
2. **Validate và type check:** xác nhận field tồn tại, kiểu toán hạng tương thích, hàm được phép và giới hạn tài nguyên.
3. **Normalize:** chuyển các cách viết tương đương về một dạng AST chuẩn.
4. **Optimize:** áp dụng các phép biến đổi đã có quy tắc và điều kiện an toàn.
5. **Plan:** chọn cách thực thi, ví dụ evaluator trong tiến trình hoặc đẩy một phần truy vấn xuống database.
6. **Execute:** chạy kế hoạch và tạo kết quả.

```mermaid
flowchart TD
    A[Văn bản DSL] --> B[Parser]
    B --> C[AST]
    C --> D[Validate và type check]
    D --> E[AST chuẩn hóa]
    E --> F[Optimizer]
    F --> G[Optimized AST hoặc logical plan]
    G --> H[Planner]
    H --> I[Execution plan]
    I --> J[Engine thực thi]
    J --> K[Kết quả]
```

Không tối ưu AST chưa qua kiểm tra kiểu. Nếu `total` là Decimal mà AST lại chứa phép cộng với chuỗi, validator phải báo lỗi trước khi optimizer cố gắng gấp hằng số hoặc suy luận kiểu.

## 2. Xây dựng biểu diễn AST tối thiểu

AST là cấu trúc dữ liệu biểu diễn ý nghĩa của DSL. Nó không nên phụ thuộc vào cách người dùng viết khoảng trắng hay tên biến tạm trong văn bản gốc.

Ví dụ Java 17 rút gọn:

```java
enum ValueType {
    BOOLEAN, DECIMAL, STRING, INSTANT
}

sealed interface Expr permits BoolLiteral, DecimalLiteral,
        StringLiteral, FieldRef, Eq, Gte, Add, And, Or, Not {}

record BoolLiteral(boolean value) implements Expr {}
record DecimalLiteral(BigDecimal value) implements Expr {}
record StringLiteral(String value) implements Expr {}
record FieldRef(String name, ValueType type) implements Expr {}
record Eq(Expr left, Expr right) implements Expr {}
record Gte(Expr left, Expr right) implements Expr {}
record Add(Expr left, Expr right) implements Expr {}
record And(Expr left, Expr right) implements Expr {}
record Or(Expr left, Expr right) implements Expr {}
record Not(Expr inner) implements Expr {}
```

Trong triển khai thực tế, mỗi node có thể mang thêm `SourceSpan` để liên kết với vị trí trong tài liệu DSL. Validator xác nhận `Eq` nhận hai toán hạng tương thích, `Gte` chỉ áp dụng cho kiểu có thứ tự và `And`/`Or` chỉ nhận biểu thức boolean. `ValueType` trong ví dụ giúp minh họa; có thể thay bằng type system giàu hơn với nullable type và kiểu miền nghiệp vụ.

Một truy vấn có thể được biểu diễn thành các toán tử quan hệ:

```text
Project(id, total, createdAt,
  Limit(50,
    Sort(createdAt DESC NULLS LAST, id ASC,
      Filter(predicate,
        Scan(orders)))))
```

`Scan`, `Filter`, `Project`, `Sort` và `Limit` tạo thành logical plan. Logical plan mô tả ý nghĩa truy vấn. Planner có thể chuyển nó thành physical plan như index scan, table scan, hash filter hoặc database query.

## 3. Thiết lập bộ đánh giá gốc làm chuẩn tham chiếu

Trước khi thêm optimizer, hãy có một evaluator đơn giản và dễ đọc. Evaluator này sẽ là oracle tham chiếu trong kiểm thử. Nó có thể chưa nhanh, nhưng phải tuân theo ngữ nghĩa đã công bố.

Một kiểu biểu diễn kết quả boolean ba giá trị:

```java
enum Truth {
    TRUE, FALSE, UNKNOWN
}

static Truth and(Truth a, Truth b) {
    if (a == Truth.FALSE || b == Truth.FALSE) return Truth.FALSE;
    if (a == Truth.UNKNOWN || b == Truth.UNKNOWN) return Truth.UNKNOWN;
    return Truth.TRUE;
}

static Truth or(Truth a, Truth b) {
    if (a == Truth.TRUE || b == Truth.TRUE) return Truth.TRUE;
    if (a == Truth.UNKNOWN || b == Truth.UNKNOWN) return Truth.UNKNOWN;
    return Truth.FALSE;
}

static Truth not(Truth value) {
    return switch (value) {
        case TRUE -> Truth.FALSE;
        case FALSE -> Truth.TRUE;
        case UNKNOWN -> Truth.UNKNOWN;
    };
}
```

Hàm so sánh cần xử lý null trước khi so sánh giá trị:

```java
static Truth decimalGte(BigDecimal left, BigDecimal right) {
    if (left == null || right == null) return Truth.UNKNOWN;
    return left.compareTo(right) >= 0 ? Truth.TRUE : Truth.FALSE;
}
```

Khi lọc một bản ghi, chỉ giữ bản ghi nếu kết quả đúng bằng `Truth.TRUE`:

```java
if (evaluatePredicate(predicate, row) == Truth.TRUE) {
    result.add(row);
}
```

Để kiểm thử có giá trị, evaluator gốc phải độc lập với optimizer. Không nên dùng chung hàm rewrite hoặc cùng một đoạn logic đã tối ưu cho cả hai phía so sánh; nếu không, một lỗi trong optimizer có thể bị lặp lại trong oracle và không bị phát hiện.

## 4. Phép tối ưu hóa thứ nhất: constant folding

Constant folding tính trước các biểu thức chỉ chứa hằng số. Ví dụ:

```text
total >= (40000 + 60000)
```

có thể được chuyển thành:

```text
total >= 100000
```

Với AST, quy tắc có dạng:

```text
Add(DecimalLiteral(a), DecimalLiteral(b))
    -> DecimalLiteral(a + b)

Gte(FieldRef(total), DecimalLiteral(100000))
    -> giữ nguyên
```

Ví dụ hàm rewrite rút gọn:

```java
Expr fold(Expr expr) {
    if (expr instanceof Add add) {
        Expr left = fold(add.left());
        Expr right = fold(add.right());
        if (left instanceof DecimalLiteral a
                && right instanceof DecimalLiteral b) {
            return new DecimalLiteral(a.value().add(b.value()));
        }
        return new Add(left, right);
    }

    if (expr instanceof And and) {
        return new And(fold(and.left()), fold(and.right()));
    }

    if (expr instanceof Or or) {
        return new Or(fold(or.left()), fold(or.right()));
    }

    if (expr instanceof Not not) {
        Expr inner = fold(not.inner());
        if (inner instanceof BoolLiteral literal) {
            return new BoolLiteral(!literal.value());
        }
        return new Not(inner);
    }

    if (expr instanceof Eq eq) {
        Expr left = fold(eq.left());
        Expr right = fold(eq.right());
        if (left instanceof StringLiteral a && right instanceof StringLiteral b) {
            return new BoolLiteral(a.value().equals(b.value()));
        }
        if (left instanceof BoolLiteral a && right instanceof BoolLiteral b) {
            return new BoolLiteral(a.value() == b.value());
        }
        return new Eq(left, right);
    }

    if (expr instanceof Gte gte) {
        Expr left = fold(gte.left());
        Expr right = fold(gte.right());
        if (left instanceof DecimalLiteral a
                && right instanceof DecimalLiteral b) {
            return new BoolLiteral(a.value().compareTo(b.value()) >= 0);
        }
        return new Gte(left, right);
    }

    return expr;
}
```

Đây chỉ là lát cắt minh họa; một optimizer đầy đủ cần visitor hoặc pattern matcher bao phủ mọi node và xử lý kiểu trả về của phép so sánh ba giá trị. Constant folding chỉ được thực hiện khi phép tính có cùng quy tắc số học với runtime. Không được thay phép tính Decimal bằng `double`, làm tròn ở một bước khác hoặc gấp một hàm phụ thuộc thời gian thành hằng số.

Các hàm trong DSL nên có metadata. Chỉ hàm `pure`, `deterministic` và `total` mới đủ điều kiện để constant folding. `now()`, `random()` hoặc hàm đọc trạng thái ngoài không phải hằng số dù không có tham số.

## 5. Phép tối ưu hóa thứ hai: boolean simplification

Có thể đơn giản hóa một số biểu thức logic theo bảng chân trị đã xác định:

```text
x AND TRUE  -> x
x OR FALSE  -> x
x AND FALSE -> FALSE
x OR TRUE   -> TRUE
NOT NOT x   -> x
```

Các quy tắc này vẫn đúng với logic ba giá trị đã nêu. Chẳng hạn `UNKNOWN AND FALSE` cho `FALSE`, còn `UNKNOWN OR TRUE` cho `TRUE`. Tuy nhiên, tính đúng của bảng chân trị chưa đủ để bảo đảm an toàn khi biểu thức có thể lỗi. `x AND FALSE` và `x OR TRUE` loại bỏ việc đánh giá `x`, vì vậy chỉ được áp dụng nếu `x` là biểu thức thuần, xác định và total (không ném lỗi trên miền kiểu hợp lệ). `x AND TRUE`, `x OR FALSE` và `NOT NOT x` vẫn giữ việc đánh giá `x`.

Ví dụ:

```text
(status == "PAID") AND TRUE AND (total >= 100000)
```

được rút gọn thành:

```text
(status == "PAID") AND (total >= 100000)
```

Không nên tự ý đổi thứ tự các biểu thức chỉ vì một biểu thức có vẻ rẻ hơn. Nếu DSL có hàm có thể lỗi, hàm volatile hoặc callback có tác dụng phụ, đổi thứ tự có thể làm thay đổi lỗi hoặc số lần đánh giá. Trong DSL của bài này, biểu thức được phép trong predicate phải thuần và không có tác dụng phụ; nếu mở rộng sang hàm không thuần, optimizer cần giữ thứ tự và không loại bỏ hay nhân bản lời gọi đó.

## 6. Phép tối ưu hóa thứ ba: predicate pushdown

Predicate pushdown đưa bộ lọc đến gần nguồn dữ liệu hơn để giảm số bản ghi phải chuyển qua các toán tử tiếp theo. Với truy vấn đơn hàng, điều kiện `status == "PAID"` và `total >= 100000` có thể được gửi xuống database nếu database thực hiện chúng với cùng ngữ nghĩa.

Logical plan ban đầu:

```text
Project(id, total, createdAt,
  Limit(50,
    Sort(createdAt DESC, id ASC,
      Filter(predicate,
        Scan(orders)))))
```

Nếu `Scan(orders)` là adapter database hỗ trợ predicate tương ứng, planner có thể tạo physical plan:

```text
Project(id, total, createdAt,
  Limit(50,
    Sort(createdAt DESC, id ASC,
      DatabaseScan(orders, pushedPredicate=predicate))))
```

Kết quả quan hệ không đổi, nhưng database có thể lọc sớm và chỉ trả về những hàng cần thiết. Đây là tối ưu có lợi khi predicate chọn lọc tốt và chi phí truyền dữ liệu đáng kể.

Không được đẩy điều kiện xuống nguồn nếu hai engine khác nhau về ngữ nghĩa. Cần xem xét:

- So sánh chuỗi có thể khác do collation hoặc phân biệt hoa thường.
- Null và logic ba giá trị phải được xử lý tương đương.
- Múi giờ, kiểu timestamp và độ chính xác thời gian phải giống nhau.
- Decimal, scale và phép làm tròn phải giống nhau.
- Hàm được gọi trong predicate phải có cùng định nghĩa ở cả hai engine.
- Kiểu dữ liệu và ép kiểu ngầm của database không được làm đổi kết quả.

Nếu không chứng minh được tương đương, giữ predicate trong evaluator của DSL. Tối ưu hiệu năng không cho phép thay đổi tập bản ghi.

## 7. Phép tối ưu hóa thứ tư: projection pruning

Projection pruning loại bỏ các cột không cần thiết để giảm I/O và bộ nhớ. Trong ví dụ, kết quả cuối chỉ cần `id`, `total`, `createdAt`; các cột như địa chỉ thanh toán hoặc ghi chú nội bộ không cần được tải nếu không tham gia điều kiện hay sắp xếp.

Tuy nhiên, optimizer phải giữ lại cả cột trung gian cần cho predicate và sort. Nếu predicate dùng `status` và sort dùng `createdAt`, kế hoạch đọc nguồn tối thiểu vẫn cần `id`, `total`, `createdAt`, `status`:

```text
Project(id, total, createdAt,
  Limit(50,
    Sort(createdAt DESC, id ASC,
      Filter(status == "PAID" AND total >= 100000,
        ScanColumns(orders,
          id, total, createdAt, status)))))
```

Sau khi filter và sort hoàn tất, cột `status` có thể bị loại khỏi kết quả cuối. Cột trung gian này đôi khi được gọi là hidden column trong execution plan.

Không được đẩy `Project` qua `Sort`, `Limit`, `Aggregate` hoặc phép biến đổi khác nếu chưa chứng minh được các cột cần thiết và ngữ nghĩa vẫn được giữ nguyên. Projection có biểu thức tính toán cũng cần xem xét liệu biểu thức đó có thuần, xác định và không lỗi hay không.

## 8. Các phép biến đổi phải giữ đúng thứ tự

Một optimizer có thể áp dụng nhiều rewrite, nhưng không phải hai toán tử nào cũng hoán đổi được.

### 8.1. Filter và Limit

Thông thường:

```text
Limit(n, Filter(p, R))
```

không tương đương với:

```text
Filter(p, Limit(n, R))
```

Ví dụ nguồn có 100 hàng, 10 hàng đầu tiên không thỏa điều kiện nhưng hàng thứ 11 thỏa. Lọc trước rồi limit có thể trả đủ n hàng phù hợp; limit trước rồi lọc có thể trả ít hơn hoặc không có hàng nào. Vì vậy không được đẩy filter qua limit theo cách này.

### 8.2. Filter và Sort

Với predicate thuần, xác định và không lỗi, lọc trước khi sắp xếp thường cho cùng tập kết quả với sắp xếp trước rồi lọc, miễn là cả hai thao tác dùng cùng quy tắc so sánh. Tuy nhiên, khi có `Limit`, việc thay đổi thứ tự các toán tử có thể làm thay đổi tập bản ghi. Optimizer cần biến đổi cả cây và chứng minh kết quả, không chỉ nhìn từng node riêng lẻ.

### 8.3. Filter và Project

Có thể đẩy filter qua projection nếu mọi field mà predicate cần vẫn tồn tại trong projection trung gian và có thể ánh xạ chính xác. Nếu projection đã loại bỏ `status`, optimizer không thể đánh giá `status == "PAID"` trên kết quả đó. Nếu projection đổi tên hoặc tính toán field, cần rewrite tham chiếu theo đúng ánh xạ.

### 8.4. Reorder các điều kiện AND

Nếu mọi điều kiện là thuần, xác định và không lỗi, `p AND q` có thể được sắp xếp lại theo chi phí hoặc độ chọn lọc mà vẫn giữ kết quả theo bảng chân trị. Nếu `p` có thể ném lỗi hoặc `q` có tác dụng phụ, đổi thứ tự có thể thay đổi hành vi quan sát được. Một optimizer an toàn phải kiểm tra metadata của expression trước khi áp dụng phép rewrite.

## 9. Gắn metadata cho hàm DSL

Khi DSL hỗ trợ hàm mở rộng, optimizer cần biết thuộc tính của hàm. Ví dụ metadata:

```java
record FunctionMetadata(
    boolean pure,
    boolean deterministic,
    boolean total,
    boolean mayThrow
) {}
```

Ví dụ cách phân loại:

| Hàm | Pure | Deterministic | Total | Có thể constant fold |
|---|---:|---:|---:|---:|
| `lower("ABC")` | Có | Có | Có với chuỗi hợp lệ | Có |
| `abs(Decimal)` | Có | Có | Có với miền Decimal đã định nghĩa | Có |
| `now()` | Không | Không | Có | Không |
| `random()` | Không | Không | Có | Không |
| `lookupCustomer(id)` | Không đảm bảo | Không đảm bảo | Có thể lỗi I/O | Không |
| `sendNotification(x)` | Không | Không | Có thể lỗi | Không được phép trong predicate |

`total` có nghĩa là hàm không lỗi với mọi đầu vào hợp lệ theo kiểu đã khai báo; validator nên từ chối metadata mâu thuẫn, chẳng hạn `total=true` đồng thời `mayThrow=true`. Metadata phải do registry đáng tin cậy cung cấp, không lấy từ khai báo tự do trong policy. Hàm không thuần nên chỉ xuất hiện ở execution stage có quyền và hợp đồng riêng; không trộn lẫn nó vào AST predicate có thể được engine đánh giá lại hoặc chạy song song.

## 10. Phép tối ưu hóa thứ năm: common subexpression elimination

Common subexpression elimination (CSE) nhận diện một biểu thức lặp lại trong cùng phạm vi và tính nó một lần. Ví dụ:

```text
(total + 10000 >= 200000)
  and (total + 10000 <= 300000)
```

có thể chuyển thành dạng IR có biến tạm:

```text
let adjustedTotal = total + 10000
in adjustedTotal >= 200000 and adjustedTotal <= 300000
```

Chỉ dùng CSE khi biểu thức lặp lại thuần, xác định, total và nhận cùng đầu vào trong cùng snapshot facts. Không chia sẻ kết quả của `now()`, `random()` hoặc hàm đọc trạng thái ngoài. Không đưa biểu thức ra khỏi nhánh điều kiện nếu việc đó khiến nó được đánh giá trong những trường hợp trước đây nó không được đánh giá. Nếu AST có scope hoặc binding, CSE phải tôn trọng phạm vi biến và vòng đời dữ liệu.

## 11. Xây dựng optimizer theo các pass nhỏ

Không nên viết một hàm rewrite lớn chứa mọi quy tắc. Hãy tạo các pass độc lập, có tên và có thể kiểm thử:

1. **Normalize:** chuẩn hóa biểu diễn literal, kiểu và cấu trúc AST.
2. **Constant folding:** tính trước các biểu thức hằng an toàn.
3. **Boolean simplification:** rút gọn biểu thức logic theo truth table.
4. **Common subexpression elimination:** chia sẻ kết quả của biểu thức thuần, xác định và total trong cùng scope.
5. **Predicate pushdown:** chuyển filter đến nguồn dữ liệu nếu adapter xác nhận ngữ nghĩa tương đương.
6. **Projection pruning:** chỉ đọc các cột cần cho kết quả và toán tử trung gian.
7. **Plan selection:** chọn physical operator dựa trên khả năng nguồn dữ liệu và thống kê.

```java
OptimizedPlan optimize(ValidatedQuery query, Catalog catalog) {
    Expr normalized = normalize(query.predicate());
    Expr folded = constantFold(normalized);
    Expr simplified = simplifyBoolean(folded);

    LogicalPlan logical = buildLogicalPlan(query, simplified);
    LogicalPlan pushed = pushPredicates(logical, catalog.capabilities());
    LogicalPlan pruned = pruneColumns(pushed, query.requiredColumns());

    return choosePhysicalPlan(pruned, catalog.statistics());
}
```

Đây là cấu trúc minh họa; mỗi pass cần trả về node mới hoặc node cũ bất biến, không sửa AST đầu vào tại chỗ. Có thể ghi lại số node trước/sau, số predicate đã push, số cột đã loại và lý do một rewrite bị từ chối để hỗ trợ quan sát.

Một số optimizer cần chạy lặp đến khi không còn rewrite. Khi đó cần tiêu chí dừng rõ ràng: số vòng lặp tối đa, phát hiện plan hash đã thấy hoặc thứ tự pass bảo đảm tiến tới dạng chuẩn. Nếu rewrite có thể tạo ra cấu trúc cũ, optimizer có nguy cơ lặp vô hạn.

## 12. Kiểm thử bảo toàn ngữ nghĩa

Kiểm thử optimizer phải trả lời hai câu hỏi độc lập:

- **Đúng:** kết quả của plan sau tối ưu có giống kết quả của plan gốc theo toàn bộ hợp đồng ngữ nghĩa không?
- **Có ích:** plan sau tối ưu có giảm chi phí thực thi trên workload mục tiêu không?

### 12.1. Golden tests cho từng phép rewrite

Tạo các cặp AST đầu vào/đầu ra kỳ vọng cho mỗi pass. Ví dụ:

```text
Input:
  And(Eq(Field(status), String("PAID")), BoolLiteral(true))

Expected:
  Eq(Field(status), String("PAID"))
```

Với predicate pushdown, kiểm tra cấu trúc logical plan trước và sau, đồng thời xác nhận các điều kiện bị từ chối khi adapter không hỗ trợ null hoặc collation tương ứng.

### 12.2. Differential testing

Chạy cùng một query và cùng một tập dữ liệu qua hai đường thực thi:

1. Parser/validator rồi chạy evaluator gốc, không bật optimizer.
2. Parser/validator, chạy optimizer rồi thực thi optimized plan.

So sánh kết quả theo đúng semantics: nội dung hàng, số lượng hàng, thứ tự nếu có `order by`, giá trị null và lỗi. Nếu truy vấn không khai báo thứ tự, không so sánh thứ tự hàng; hãy so sánh như multiset vì SQL và nhiều engine không bảo đảm thứ tự mặc định.

```java
List<Row> reference = referenceEngine.execute(query, dataset);
List<Row> optimized = optimizedEngine.execute(query, dataset);

assertEquals(reference, optimized);
```

Đoạn assertion trên chỉ đúng nếu query có thứ tự kết quả xác định. Với query không có `order by`, cần chuẩn hóa hoặc so sánh multiset để không coi khác biệt thứ tự là lỗi ngữ nghĩa.

### 12.3. Property-based testing

Sinh ngẫu nhiên AST hợp lệ và dataset nhỏ có các kiểu dữ liệu, null và giá trị biên. Với mỗi trường hợp:

- Chạy evaluator tham chiếu và evaluator tối ưu.
- So sánh kết quả theo semantics của truy vấn.
- Khi phát hiện khác biệt, thu nhỏ input (shrinking) để tìm AST hoặc dataset nhỏ nhất tái hiện lỗi.
- Lưu trường hợp lỗi thành regression test cố định.

Các generator nên tạo có chủ đích những cấu trúc khó: predicate lồng nhau, nhiều điều kiện cùng đúng, `UNKNOWN`, `limit 0`, sort có tie, Decimal ở sát ngưỡng và projection bỏ field đang được dùng ở filter.

### 12.4. Metamorphic testing

Ngay cả khi chưa có kết quả chuẩn cho mọi query, có thể kiểm tra quan hệ phải đúng:

- Tối ưu hai lần phải cho plan tương đương với tối ưu một lần (idempotence của optimizer).
- `x AND TRUE` phải có kết quả giống `x` trên mọi giá trị TRUE/FALSE/UNKNOWN.
- Constant folding không được thay đổi kết quả của biểu thức hằng.
- Projection pruning không được loại bỏ field cần cho filter, sort hoặc group.
- Tắt optimizer phải tái tạo được đường thực thi tham chiếu.

### 12.5. Boundary và regression tests

Ít nhất cần có các trường hợp:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Field bằng null | So sánh trả UNKNOWN; filter loại hàng |
| Decimal đúng ngưỡng | `>=` và `>` khác nhau đúng tại biên |
| `limit 0` | Không trả hàng |
| Nhiều hàng có cùng sort key | Tie-break bằng `id` ổn định |
| AND/OR lồng nhau | Kết quả theo bảng chân trị ba giá trị |
| Predicate tham chiếu field bị prune | Optimizer giữ field trung gian cần thiết |
| Adapter có collation khác | Không pushdown predicate không tương đương |
| Hàm volatile | Không constant fold, reorder hoặc CSE sai |
| Lỗi parse/type | Cả hai đường đều trả lỗi theo hợp đồng trước khi thực thi |

## 13. Kiểm thử hiệu năng và chất lượng kế hoạch

Kết quả giống nhau chưa chứng minh optimizer có ích. Hãy đo trên dataset đại diện với nhiều kích thước và độ phân bố khác nhau.

Theo dõi các chỉ số:

- Thời gian parse, validate, optimize và execute riêng biệt.
- Số hàng đọc từ nguồn, số hàng sau filter và số hàng trả về.
- Số cột đọc, kích thước dữ liệu truyền và lượng bộ nhớ trung gian.
- Số node AST trước/sau, số phép rewrite thành công và số lần fallback.
- Chi phí tạo plan so với lợi ích khi tái sử dụng plan đã cache.

Ví dụ benchmark nên so sánh cùng một query trên dataset nhỏ, trung bình và lớn; chạy warm-up; lặp đủ số lần; báo median và percentile thay vì chỉ lấy một lần đo. Dùng cùng database, index, statistics và cache state khi so sánh hai kế hoạch. Không kết luận một phép tối ưu tốt chỉ vì một lần chạy nhanh hơn.

Nếu optimizer dùng thống kê để chọn index scan hay table scan, kết quả có thể thay đổi khi dữ liệu tăng hoặc phân bố khác. Đây là quyết định chi phí, nhưng vẫn phải bảo toàn kết quả. Khi thống kê thiếu hoặc quá cũ, planner có thể chọn kế hoạch kém hiệu quả; cần theo dõi actual rows so với estimated rows và cập nhật thống kê khi phù hợp.

## 14. Theo dõi và giải thích các rewrite

Khi một truy vấn chậm hoặc trả kết quả bất ngờ, người vận hành cần hiểu optimizer đã làm gì. Hãy cung cấp chế độ `EXPLAIN` hoặc diagnostic output cho thấy:

- AST hoặc logical plan sau validate.
- Mỗi rewrite đã áp dụng, node trước/sau và lý do đủ điều kiện.
- Rewrite bị bỏ qua vì lý do gì, ví dụ adapter không hỗ trợ collation hoặc hàm không thuần.
- Physical plan được chọn và ước lượng chi phí.
- Thống kê thực thi như số hàng đọc, số hàng lọc bỏ và thời gian từng operator.

Thông tin nguồn như `SourceSpan` nên được giữ hoặc ánh xạ qua các node được tạo mới để lỗi runtime và cảnh báo optimizer có thể trỏ về biểu thức DSL ban đầu. Diagnostic không nên tiết lộ dữ liệu nhạy cảm trong literal hoặc fact; cần có cơ chế che giá trị khi log.

## 15. Quy trình thêm một phép tối ưu mới

Khi muốn bổ sung rewrite, thực hiện theo thứ tự:

1. Viết rõ ngữ nghĩa node liên quan và điều kiện cần để phép biến đổi hợp lệ.
2. Xác định các trường hợp ngoại lệ: null, kiểu số, lỗi, hàm volatile, thứ tự và giới hạn adapter.
3. Viết golden test cho AST trước/sau và test ngữ nghĩa với dữ liệu nhỏ.
4. Triển khai pass bất biến, có điều kiện áp dụng tường minh và lý do từ chối.
5. Chạy differential và property-based tests trên evaluator gốc và plan tối ưu.
6. Benchmark workload đại diện và xác nhận lợi ích thực tế.
7. Ghi diagnostic, thêm regression case và phát hành sau khi quan sát được hành vi.

Nếu không thể chứng minh một phép rewrite giữ nguyên semantics, hãy giữ plan ban đầu. Optimizer có thể bỏ lỡ một cơ hội tăng tốc; một optimizer làm thay đổi ý nghĩa truy vấn sẽ làm mất niềm tin vào DSL.

## 16. Bài tập vận dụng

Cho truy vấn:

```text
orders
  where (status == "PAID" and true)
    and (total >= (40000 + 60000))
    and country == "VN"
  select id, total
  order by createdAt desc, id asc
  limit 20
```

Hãy thực hiện các nhiệm vụ:

1. Vẽ AST ban đầu và ghi rõ kiểu của từng node.
2. Áp dụng constant folding và boolean simplification; ghi AST sau mỗi pass.
3. Xác định predicate nào có thể push xuống database nếu adapter hỗ trợ cùng ngữ nghĩa Decimal, null và chuỗi.
4. Xác định các cột tối thiểu cần đọc để filter, sort và tạo kết quả cuối.
5. Chứng minh vì sao không được chuyển `Limit` xuống trước `Filter`.
6. Tạo dataset có status null, country null, total sát ngưỡng, nhiều hàng trùng `createdAt` và hơn 20 hàng phù hợp.
7. Chạy differential tests giữa evaluator gốc và optimized plan; so sánh cả thứ tự vì truy vấn có `order by` và tie-break đã quy định.
8. Đề xuất benchmark để chứng minh số hàng và số cột đọc giảm, đồng thời kết quả vẫn giữ nguyên.

## 17. Checklist trước khi bật optimizer

- [ ] Ngữ nghĩa kiểu, null, Decimal, thứ tự, limit và lỗi đã được đặc tả.
- [ ] AST chỉ được tối ưu sau parse, validation và type checking.
- [ ] Mỗi rewrite có điều kiện áp dụng và lý do từ chối rõ ràng.
- [ ] Hàm volatile hoặc không thuần không bị fold, reorder, loại bỏ hay nhân bản.
- [ ] Predicate pushdown xác nhận tương đương ngữ nghĩa giữa DSL và nguồn dữ liệu.
- [ ] Projection pruning giữ mọi field cần cho filter, sort, group và kết quả.
- [ ] Có evaluator tham chiếu độc lập với optimizer.
- [ ] Có golden, differential, property-based, metamorphic và regression tests.
- [ ] So sánh kết quả không giả định thứ tự khi DSL không khai báo `order by`.
- [ ] Benchmark đo riêng chi phí optimize và execute trên workload đại diện.
- [ ] Có diagnostic để giải thích rewrite, physical plan và lý do fallback.

Khi hoàn thành bài thực hành, bạn có thể thêm tối ưu hóa theo từng bước nhỏ, chứng minh tính tương đương với evaluator tham chiếu và đo được lợi ích của mỗi thay đổi. Ngữ nghĩa của DSL là hợp đồng mà mọi engine và mọi phiên bản optimizer phải giữ nguyên.
