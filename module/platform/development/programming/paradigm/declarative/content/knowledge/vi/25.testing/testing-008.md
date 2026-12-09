# Kiểm thử parser, kiểm tra ngữ nghĩa và bộ thực thi độc lập

Một DSL khai báo thường đi qua nhiều tầng trước khi tạo ra kết quả: văn bản đầu vào được phân tích thành AST, AST được kiểm tra ngữ nghĩa, sau đó engine đánh giá hoặc biên dịch đặc tả để thực thi. Nếu chỉ kiểm thử đầu ra cuối cùng, rất khó biết lỗi nằm ở grammar, type checking, optimizer hay backend.

Vì vậy, cần kiểm thử từng ranh giới:

1. **Parser:** văn bản hợp lệ tạo ra cấu trúc đúng; văn bản sai tạo diagnostic rõ ràng.
2. **Semantic validation:** AST có cú pháp hợp lệ nhưng tham chiếu sai field, sai kiểu hoặc vi phạm rule phải bị từ chối.
3. **Execution engine:** AST hợp lệ được đánh giá theo đúng semantics, độc lập với database hoặc backend cụ thể.

Các tầng cần có hợp đồng rõ và test riêng. Sau đó, integration test kiểm tra chúng kết hợp đúng với nhau. Cách tổ chức này giúp phát hiện lỗi gần nơi phát sinh, tạo test nhanh và đáng tin cậy, đồng thời cho phép thay parser hoặc backend mà vẫn giữ được semantics của DSL.

## 1. Kiến trúc cần kiểm thử

Một pipeline điển hình:

~~~text
DSL source text
      |
      v
Lexer / Parser
      |
      v
AST
      |
      v
Semantic Validator
      |
      v
Validated Specification
      |
      v
Planner / Optimizer
      |
      v
Execution Engine
      |
      v
Result / Diagnostic
~~~

Mỗi tầng có đầu vào, đầu ra và loại lỗi riêng:

| Tầng | Đầu vào | Đầu ra | Lỗi cần kiểm thử |
|---|---|---|---|
| Lexer | Ký tự | Token | Ký tự lạ, literal chưa đóng, escape sai |
| Parser | Token | AST | Thiếu token, sai grammar, precedence |
| Semantic validator | AST + schema/context | Validated AST hoặc diagnostics | Field không tồn tại, sai kiểu, scope, quyền |
| Planner/optimizer | Validated AST | Plan hoặc AST mới | Biến đổi không bảo toàn semantics |
| Evaluator/compiler | AST hoặc plan | Giá trị hoặc biểu diễn backend | Sai phép toán, null, parameter binding |
| Executor | Plan + runtime context | Kết quả và side effect | I/O, transaction, retry, cancellation |

Không phải DSL nào cũng có lexer riêng, optimizer hoặc compiler. Dù kiến trúc đơn giản hơn, vẫn nên xác định ranh giới tương đương để test.

## 2. Chọn một DSL nhỏ làm ví dụ xuyên suốt

Giả sử DSL mô tả điều kiện lọc đơn hàng:

~~~text
status == "PAID" AND total > 1000
~~~

Grammar rút gọn:

~~~text
expression   := orExpression
orExpression := andExpression ("OR" andExpression)*
andExpression := unaryExpression ("AND" unaryExpression)*
unaryExpression := "NOT" unaryExpression | comparison
comparison   := primary (("==" | ">" | "<") primary | "IS" "NULL")?
primary      := IDENTIFIER | NUMBER | STRING | "true" | "false"
              | "(" expression ")"
~~~

Grammar này quy định NOT có precedence cao hơn AND, và AND có precedence cao hơn OR vì các tầng được lồng theo thứ tự đó. Dấu ngoặc cho phép nhóm tường minh. Đây chỉ là grammar minh họa; DSL thực tế cần định nghĩa thêm null, function, list, escape, comment và các toán tử được hỗ trợ.

Ví dụ đầu vào:

~~~text
status == "PAID" AND total > 1000
~~~

AST mong đợi:

~~~text
And
├── EqualTo
│   ├── FieldRef("status")
│   └── StringLiteral("PAID")
└── GreaterThan
    ├── FieldRef("total")
    └── NumberLiteral(1000)
~~~

Kiểm thử parser cần xác nhận cấu trúc cây, không chỉ xác nhận chuỗi đầu vào không ném exception.

## 3. Tách parser khỏi semantic validation

Parser trả lời: văn bản có tuân theo grammar và có thể tạo AST không?

Semantic validator trả lời: AST đó có ý nghĩa trong schema và context hiện tại không?

Ví dụ:

~~~text
unknownField == "X"
~~~

Biểu thức này có thể hoàn toàn hợp lệ về cú pháp. Parser nên tạo FieldRef("unknownField"). Validator mới xác định field đó không tồn tại trong schema.

Tương tự:

~~~text
total == "high"
~~~

Parser có thể tạo phép EqualTo giữa Number-like field reference và StringLiteral. Validator xác định hai kiểu không tương thích.

Nếu parser tự tra schema hoặc gọi database để kiểm tra field, hai tầng bị trộn lẫn. Điều đó làm parser khó tái sử dụng, khó test và khó phân biệt lỗi cú pháp với lỗi miền dữ liệu.

## 4. Thiết kế test corpus cho parser

Một test corpus là tập đầu vào được phân loại rõ:

- Biểu thức hợp lệ đơn giản.
- Biểu thức lồng nhiều cấp.
- Toán tử có precedence.
- Dấu ngoặc thay đổi grouping.
- Literal chuỗi, số, boolean và null nếu DSL hỗ trợ.
- Khoảng trắng, newline, comment.
- Identifier Unicode nếu grammar cho phép.
- Đầu vào sai ở từng vị trí token.
- Đầu vào rỗng hoặc chỉ có whitespace.
- Đầu vào quá dài hoặc quá sâu.

Nên lưu mỗi case với tên có ý nghĩa, source text và AST/diagnostic mong đợi. Test corpus có thể được dùng lại cho nhiều parser implementation hoặc phiên bản grammar.

Ví dụ bảng case:

| Nhóm | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Literal | true | BooleanLiteral(true) |
| Equality | status == "PAID" | EqualTo(FieldRef, StringLiteral) |
| Grouping | (A OR B) AND C | And(Or(A,B),C) |
| Precedence | A OR B AND C | Or(A,And(B,C)) |
| Invalid | status == | Diagnostic thiếu biểu thức |
| Invalid | (A AND B | Diagnostic thiếu dấu đóng ngoặc |
| Invalid | A B | Diagnostic token thừa |

## 5. Unit test cho parser hợp lệ

Ví dụ dùng JUnit 5:

~~~java
class ParserTest {
    private final Parser parser = new Parser();

    @Test
    void parsesEqualityAndConjunction() {
        Expr actual = parser.parse(
            "status == \"PAID\" AND total > 1000"
        );

        Expr expected = new And(List.of(
            new EqualTo(
                new FieldRef("status"),
                new StringLiteral("PAID")
            ),
            new GreaterThan(
                new FieldRef("total"),
                new NumberLiteral(1000)
            )
        ));

        assertEquals(expected, actual);
    }
}
~~~

Ví dụ giả định AST dùng immutable records nên equals() so sánh cấu trúc. Nếu AST là class thông thường, có thể so sánh node type và child bằng assertion helper hoặc AST matcher.

Không nên chỉ kiểm tra:

~~~java
assertNotNull(parser.parse(source));
~~~

Assertion đó chỉ chứng minh parser trả về một object. Nó không phát hiện parser đã nhóm AND/OR sai hoặc gán literal vào nhầm field.

## 6. Kiểm thử precedence và associativity

Precedence xác định toán tử nào được nhóm trước. Associativity xác định cách nhóm khi các toán tử cùng precedence xuất hiện liên tiếp.

Ví dụ nếu AND ưu tiên cao hơn OR:

~~~text
A OR B AND C
~~~

AST phải tương đương:

~~~text
Or(A, And(B, C))
~~~

Với phép toán cùng precedence, grammar có thể quy định left-associative:

~~~text
A - B - C
~~~

được nhóm thành:

~~~text
Subtract(Subtract(A, B), C)
~~~

Không nên suy luận grouping từ chuỗi output của pretty printer. Hãy kiểm tra AST trực tiếp. Cần có test cho cả biểu thức không ngoặc và biểu thức có ngoặc để phát hiện parser ưu tiên sai hoặc bỏ qua grouping.

## 7. Kiểm thử ngoặc và biểu thức lồng nhau

Các trường hợp nên có:

~~~text
A AND (B OR C)
(A AND B) OR C
((A))
NOT (A OR B)
~~~

Kiểm thử:

- Dấu ngoặc mở/đóng cân bằng.
- Ngoặc lồng nhiều cấp.
- Ngoặc rỗng.
- Thiếu ngoặc đóng ở cuối.
- Có ngoặc đóng thừa.
- Token sau ngoặc không hợp lệ.
- Grouping trong AST đúng với source.

Nên giới hạn độ sâu lồng nhau. Parser đệ quy có thể gặp StackOverflowError nếu đầu vào chứa hàng chục nghìn cặp ngoặc; test giới hạn cần bảo đảm parser trả lỗi kiểm soát được thay vì làm sập thread.

## 8. Kiểm thử lexer và literal

Nếu DSL có lexer riêng, kiểm thử token độc lập với parser:

| Source | Token mong đợi |
|---|---|
| total >= 100 | IDENTIFIER, GREATER_EQUAL, NUMBER |
| "paid" | STRING |
| AND | KEYWORD_AND |
| (status) | LEFT_PAREN, IDENTIFIER, RIGHT_PAREN |
| 1.25 | NUMBER |

Kiểm tra thêm:

- Chuỗi có dấu nháy escape.
- Backslash ở cuối chuỗi.
- Unicode và surrogate pair.
- Số âm, số thập phân, exponent nếu grammar hỗ trợ.
- Overflow số nguyên hoặc số thập phân.
- Identifier trùng keyword.
- Comment và whitespace.
- Token không kết thúc hoặc ký tự điều khiển bị cấm.

Lexer nên giữ source span (offset, line, column) để parser và validator có thể báo lỗi chính xác. Test location cần kiểm tra cả đầu vào nhiều dòng và ký tự Unicode, vì offset theo byte, code point và UTF-16 code unit không giống nhau.

## 9. Kiểm thử lỗi cú pháp và diagnostic

Test lỗi cần xác nhận nhiều hơn loại exception:

- Error code hoặc category.
- Vị trí token gây lỗi.
- Token đang mong đợi.
- Token thực tế.
- Source span.
- Thông điệp ổn định đủ để người dùng sửa.
- Parser có dừng đúng lúc hay phục hồi để báo nhiều lỗi.

Ví dụ:

~~~java
@Test
void reportsMissingRightOperand() {
    ParseException error = assertThrows(
        ParseException.class,
        () -> parser.parse("total >")
    );

    assertEquals("EXPECTED_EXPRESSION", error.code());
    assertEquals(7, error.position().offset());
}
~~~

Vị trí offset trong ví dụ là quy ước của parser mẫu; implementation cần định nghĩa rõ offset bắt đầu từ 0 hay 1 và tính theo UTF-16, code point hay byte.

Tránh assert toàn bộ câu thông báo dài nếu wording không phải public contract. Nên assert error code, vị trí và phần thông tin cốt lõi; snapshot message chỉ dùng khi format diagnostic là giao diện được cam kết.

## 10. Kiểm thử parser không tiêu thụ hết đầu vào

Parser có thể phân tích được prefix hợp lệ rồi bỏ qua phần còn lại. Đây là lỗi nguy hiểm:

~~~text
status == "PAID" DROP TABLE orders
~~~

Nếu parser chỉ trả AST cho prefix mà không báo token thừa, caller có thể nghĩ toàn bộ source đã được kiểm tra.

Parser top-level nên yêu cầu EOF sau expression:

~~~text
parseExpression()
expect(EOF)
~~~

Test cần xác nhận:

- Token thừa sau biểu thức bị từ chối.
- Hai biểu thức liền nhau không dấu phân cách bị từ chối.
- Comment cuối file được xử lý theo grammar.
- Whitespace cuối file không tạo lỗi giả.

Đây cũng là một kiểm tra bảo mật: parser không được âm thầm bỏ qua phần input chưa hiểu.

## 11. Round-trip: parse, print và parse lại

Nếu DSL có pretty printer, có thể kiểm thử:

~~~text
AST A
  -> prettyPrint
  -> source B
  -> parse
  -> AST B
~~~

Mong đợi:

\[
AST_A \equiv AST_B
\]

Tương đương có thể là equality cấu trúc hoặc semantic equivalence nếu printer chuẩn hóa whitespace, dấu ngoặc hoặc literal.

Round-trip phát hiện lỗi escaping, precedence và serialization. Tuy nhiên, nó không chứng minh parser và printer đều đúng nếu cả hai cùng mắc một lỗi. Cần thêm test với AST/source được viết độc lập, không chỉ sinh expected output bằng chính code đang kiểm thử.

## 12. Semantic validation cần kiểm tra điều gì?

Sau khi parser tạo AST, validator kiểm tra ý nghĩa trong một context cụ thể:

- Field có tồn tại trong schema không?
- Field có nằm trong scope được phép truy cập không?
- Kiểu dữ liệu của hai vế có tương thích không?
- Operator có áp dụng cho kiểu đó không?
- Function có tồn tại và nhận đúng số lượng/kiểu argument không?
- Biểu thức gốc có trả về Boolean không?
- Null semantics có rõ ràng không?
- Rule có tham chiếu biến đã khai báo không?
- Caller có quyền đọc field hoặc thực hiện action không?
- Độ sâu, số node và cost estimate có nằm trong giới hạn không?

Validator nên nhận AST cùng Schema/Context bất biến và trả về kết quả xác thực hoặc danh sách diagnostic. Không nên thực thi query hay gọi service ngoài trong lúc validation.

## 13. Kiểm thử symbol resolution và scope

Ví dụ schema:

~~~java
Schema schema = Schema.of(
    field("status", STRING),
    field("total", DECIMAL),
    field("createdAt", INSTANT)
);
~~~

Các test:

| Biểu thức | Kết quả |
|---|---|
| status == "PAID" | Hợp lệ |
| total > 1000 | Hợp lệ nếu numeric promotion được hỗ trợ |
| unknown == 1 | Unknown field |
| status > "A" | Không hỗ trợ ordering cho kiểu string nếu DSL không định nghĩa |
| createdAt > 1000 | Type mismatch |

Scope cũng quan trọng. Một field có thể tồn tại trong schema nhưng không được phép dùng ở context hiện tại, ví dụ field nội bộ chỉ dành cho admin. Validator nên phân biệt:

- Không tồn tại.
- Tồn tại nhưng không có trong scope.
- Tồn tại nhưng caller không có quyền.

Không tiết lộ tên field nhạy cảm trong error cho caller không có quyền nếu điều đó làm lộ schema nội bộ.

## 14. Kiểm thử type checking

Định nghĩa type rule tường minh:

~~~text
STRING == STRING       -> BOOLEAN
DECIMAL > DECIMAL      -> BOOLEAN
INSTANT >= INSTANT     -> BOOLEAN
BOOLEAN AND BOOLEAN    -> BOOLEAN
STRING AND BOOLEAN     -> TYPE_ERROR
DECIMAL IS NULL        -> BOOLEAN
~~~

Nếu hỗ trợ numeric promotion, cần test:

- INTEGER so với DECIMAL.
- INTEGER overflow khi convert.
- BigDecimal scale/precision.
- So sánh Instant với LocalDateTime.
- String collation/case sensitivity.
- Enum và literal.

Không để Java tự ép kiểu theo hành vi ngầm không được định nghĩa trong DSL. Semantics của DSL phải ổn định qua các backend.

## 15. Kiểm thử null và three-valued logic

SQL-like DSL có thể dùng ba giá trị TRUE, FALSE và UNKNOWN. Khi đó AND/OR/NOT cần bảng chân trị rõ.

Ví dụ:

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Với NOT:

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Test nên bao phủ mọi tổ hợp. Đặc biệt, field == null không được tự động compile thành SQL field = NULL; DSL phải dùng node IsNull hoặc định nghĩa null-safe equality riêng.

Nếu DSL chọn Boolean hai trạng thái thay vì SQL logic, cũng cần test cách xử lý missing/null: reject, false, default hoặc error. Không để từng backend tự quyết định.

## 16. Kiểm thử function registry và overload

Nếu DSL hỗ trợ function như lower(), contains(), dateAdd(), cần kiểm tra:

- Function có được đăng ký không?
- Số lượng argument có đúng không?
- Kiểu argument có hợp lệ không?
- Return type có đúng không?
- Overload được chọn theo rule nào?
- Function có thuần và deterministic không?
- Function có quyền gọi hệ thống ngoài không?

Ví dụ:

~~~text
lower("PAID") == "paid"
contains(tags, "urgent")
dateAdd(createdAt, 7) > now()
~~~

Function registry nên là dependency tường minh của validator/evaluator. Không dùng reflection để gọi method tùy ý theo tên do người dùng nhập.

Với function không thuần hoặc phụ thuộc thời gian, random, network, hãy đánh dấu semantics rõ. Optimizer không được reorder, cache hoặc loại bỏ function nếu điều đó làm thay đổi hành vi quan sát được.

## 17. Diagnostic của semantic validator

Validator có thể thu thập nhiều lỗi trong một lượt thay vì dừng ở lỗi đầu tiên, miễn là tiếp tục kiểm tra an toàn:

~~~java
ValidationResult result = validator.validate(ast, schema);

if (!result.isValid()) {
    result.issues().forEach(issue ->
        System.err.println(
            issue.code() + " at " + issue.path()
        )
    );
}
~~~

Một issue tốt nên có:

- Code ổn định.
- AST path hoặc source span.
- Expected type và actual type nếu liên quan.
- Field/function/operator liên quan.
- Severity.
- Gợi ý sửa nếu có thể.

Test không nên phụ thuộc vào thứ tự issue nếu API không cam kết thứ tự. Nếu thứ tự được cam kết, cần định nghĩa traversal order và kiểm thử nó.

## 18. Execution engine độc lập là gì?

Execution engine độc lập là evaluator hoặc interpreter có thể chạy AST trên context dữ liệu trong bộ nhớ mà không cần database, network hoặc hệ thống production.

Ví dụ:

~~~java
Map<String, Object> row = Map.of(
    "status", "PAID",
    "total", new BigDecimal("1500")
);

boolean matched = evaluator.evaluate(
    validatedExpression,
    EvaluationContext.of(row)
);
~~~

Engine độc lập hữu ích vì:

- Test semantics nhanh, không cần dựng database.
- So sánh kết quả giữa các phiên bản.
- Tạo reference implementation để đối chiếu backend.
- Kiểm thử null, type và edge cases.
- Chạy dry-run hoặc explain trong giới hạn an toàn.

Evaluator không nên nhận raw AST chưa validate nếu nó giả định field/type đã hợp lệ. Có thể dùng kiểu ValidatedExpr để buộc caller đi qua validation trước khi thực thi.

## 19. Tách evaluator thuần khỏi executor có side effect

Một evaluator thuần:

- Nhận AST và input/context.
- Trả giá trị xác định.
- Không sửa input.
- Không gọi network/database.
- Không ghi file hoặc gửi message.
- Không đọc đồng hồ hoặc random nếu không được truyền qua context.

Executor có thể thực hiện side effect như đọc database, gửi message hoặc ghi dữ liệu. Hai trách nhiệm cần tách:

~~~text
Validated AST + immutable context
             |
             v
      Pure evaluator
             |
             v
      Decision / Result
             |
             v
   Effectful executor
             |
             v
       External system
~~~

Tách như vậy giúp unit test evaluator không phụ thuộc môi trường. Integration test của executor có thể tập trung vào transaction, retry, timeout và failure handling.

## 20. Kiểm thử evaluator theo từng node

Mỗi AST node cần test:

| Node | Test chính |
|---|---|
| Literal | Trả đúng giá trị và type |
| FieldRef | Đọc đúng field từ context |
| EqualTo | So sánh theo type và null semantics |
| GreaterThan | Boundary, precision và type |
| And | TRUE/FALSE/UNKNOWN và short-circuit |
| Or | TRUE/FALSE/UNKNOWN và short-circuit |
| Not | Đảo Boolean hoặc giữ UNKNOWN |
| IsNull | Null và non-null |
| FunctionCall | Argument, return type và error |

Test cả boundary:

- 0, số âm, số lớn nhất/nhỏ nhất.
- Decimal có scale khác nhau.
- Chuỗi rỗng và Unicode.
- Missing field so với field có giá trị null.
- Collection rỗng.
- Giá trị sai kiểu do input không đáng tin cậy.

Không được đánh đồng missing với null nếu DSL phân biệt hai trạng thái đó.

## 21. Reference interpreter và backend compiler

Nếu DSL có nhiều backend, ví dụ evaluator Java và SQL compiler, nên có một implementation tham chiếu (reference interpreter) làm chuẩn semantics.

~~~text
                  Validated AST
                   /        \
                  v          v
         Reference evaluator  SQL compiler
                  |          |
                  v          v
          In-memory result  Database result
                  \          /
                   \        /
                 Differential test
~~~

Với cùng input dataset và cùng predicate, kết quả evaluator và SQL backend phải tương đương theo contract.

Khác biệt cần xử lý rõ:

- SQL có three-valued logic.
- Collation và case sensitivity.
- Decimal precision/rounding.
- Time zone và timestamp precision.
- Null ordering.
- Function semantics và locale.
- Numeric overflow.

Nếu evaluator dùng Java String.equals nhưng database dùng collation không phân biệt hoa thường, kết quả có thể khác. Test differential phải chọn dữ liệu làm lộ những khác biệt này.

## 22. Kiểm thử SQL compiler và parameter binding

Không chỉ assert SQL string. Cần kiểm tra:

- Literal được bind thành parameter.
- Identifier chỉ lấy từ schema/allow-list.
- Operator chỉ đến từ enum/AST node hợp lệ.
- Parameter order khớp placeholder order.
- Null được compile thành IS NULL hoặc semantics tương ứng.
- Dialect xử lý quoting và type conversion đúng.

Ví dụ test:

~~~java
CompiledQuery query = compiler.compile(
    parse("status == \"PAID\""),
    schema
);

assertEquals(
    "status = ?",
    query.sql()
);
assertEquals(List.of("PAID"), query.parameters());
~~~

Trong thực tế, SQL có thể thêm alias, quote identifier và parentheses theo dialect; nên test hợp đồng cấu trúc và parameter riêng. Không đưa input người dùng trực tiếp vào SQL string.

## 23. Property-based testing

Unit test kiểm tra các ví dụ được chọn trước. Property-based testing sinh nhiều input để kiểm tra các tính chất tổng quát.

Một số property cho DSL:

- Parse source hợp lệ không tạo AST null.
- Pretty-print rồi parse lại giữ semantics.
- Evaluator không sửa context đầu vào.
- Cùng AST và cùng context thuần luôn cho cùng kết quả.
- Normalize không đổi kết quả evaluator.
- Optimize không đổi kết quả.
- Compile sang backend giữ kết quả tương đương reference evaluator.
- AST được tạo luôn nằm trong giới hạn node/depth.

Ví dụ property:

~~~java
@Property
void normalizationPreservesEvaluation(
    @ForAll("validExpressions") Expr expr,
    @ForAll("validRows") Map<String, Object> row
) {
    Expr normalized = normalizer.normalize(expr);

    assertEquals(
        evaluator.evaluate(expr, row),
        evaluator.evaluate(normalized, row)
    );
}
~~~

Đây là skeleton minh họa phong cách jqwik; provider validExpressions và validRows phải sinh AST/context phù hợp schema. Nếu evaluator trả TruthValue, so sánh cả TRUE, FALSE và UNKNOWN.

## 24. Metamorphic testing

Metamorphic testing hữu ích khi khó biết output đúng cho mọi input. Ta áp dụng biến đổi có quan hệ đã biết rồi kiểm tra output có giữ quan hệ đó.

Ví dụ với logic Boolean hai trạng thái và predicate thuần:

\[
A \land B \equiv B \land A
\]

\[
A \lor (B \lor C) \equiv (A \lor B) \lor C
\]

Tuy nhiên, chỉ áp dụng law khi semantics cho phép. Với SQL three-valued logic, một số luật vẫn đúng nhưng phải xác nhận bảng chân trị; với predicate có side effect, reorder có thể không tương đương.

Metamorphic relation khác:

- Thêm ngoặc quanh một expression không đổi AST semantics.
- Thay whitespace không đổi AST.
- Normalize hai AST tương đương tạo canonical form giống nhau.
- Thêm một predicate TRUE vào AND không đổi kết quả nếu DSL định nghĩa identity element đó.
- Chạy evaluator hai lần trên immutable context cho cùng kết quả.

## 25. Differential testing

Differential testing chạy cùng test case qua hai implementation độc lập rồi so sánh:

- Parser cũ và parser mới.
- Reference evaluator và optimized evaluator.
- In-memory evaluator và SQL backend.
- Hai SQL dialect.
- Interpreter và compiled bytecode.

Ví dụ:

~~~java
Object expected = referenceEvaluator.evaluate(ast, row);
Object actual = optimizedEvaluator.evaluate(ast, row);

assertEquals(expected, actual);
~~~

Hai implementation không nên chia sẻ toàn bộ code path quan trọng, nếu không cùng một bug có thể xuất hiện ở cả hai và test vẫn pass.

Khi kết quả khác nhau, lưu lại source, AST, schema, row và backend/version để tái hiện. Không chỉ lưu một chuỗi báo lỗi.

## 26. Fuzz testing parser

Fuzz testing tạo đầu vào ngẫu nhiên hoặc biến đổi input hiện có để tìm crash, treo, tiêu thụ tài nguyên bất thường và lỗi parser.

Nguồn fuzz:

- Random byte hoặc Unicode string.
- Grammar-based generator tạo token hợp lệ rồi biến đổi.
- Mutation từ corpus đã biết.
- Chuỗi lồng ngoặc rất sâu.
- Literal rất dài.
- Escape sequence sai.
- Token lặp bất thường.
- Identifier chứa ký tự biên.

Parser nên có các giới hạn:

- Source length tối đa.
- Token count tối đa.
- AST node count tối đa.
- Nesting depth tối đa.
- Literal length tối đa.
- Parse time hoặc CPU budget.

Fuzz test cần xác định kết quả mong đợi: parser trả AST hợp lệ hoặc diagnostic có kiểm soát. Không được crash process, treo vô hạn hoặc cấp phát bộ nhớ không giới hạn.

## 27. Kiểm thử optimizer và AST transformation

Optimizer có thể flatten AND, loại bỏ điều kiện dư, đẩy predicate hoặc chọn execution plan. Mỗi rewrite cần test:

1. AST đầu vào.
2. AST sau rewrite.
3. Semantics trước và sau trên nhiều context.
4. Boundary như null, overflow và function không thuần.
5. Source span/diagnostic nếu rewrite giữ metadata.

Ví dụ:

~~~text
AND(A, AND(B, C))
~~~

có thể normalize thành:

~~~text
AND(A, B, C)
~~~

Test structural equality có thể xác nhận hình dạng mới; property/differential test mới chứng minh kết quả evaluator không đổi.

Optimizer không được reorder function volatile hoặc predicate có side effect trừ khi semantics của DSL cho phép rõ ràng. Với function thuần, deterministic và cùng context, có thể kiểm thử các phép biến đổi đại số.

## 28. Integration test cho parser → validator → engine

Sau khi unit test từng tầng, cần test pipeline thực:

~~~java
ExecutionResult result = dslService.execute(
    "status == \"PAID\" AND total > 1000",
    schema,
    testData
);

assertEquals(2, result.rows().size());
~~~

Integration test xác nhận:

- Parser output được chuyển đúng sang validator.
- Validator sử dụng đúng schema và function registry.
- Engine nhận validated specification.
- Context dữ liệu được truyền đúng.
- Diagnostic không bị mất source location.
- Không có side effect trước khi validation thành công.

Nên có test cho cả biểu thức hợp lệ và không hợp lệ. Với biểu thức không hợp lệ, xác nhận executor không được gọi.

Ví dụ với Mockito:

~~~java
@Test
void doesNotExecuteWhenSemanticValidationFails() {
    Expr ast = parser.parse("total > \"high\"");

    assertThrows(
        ValidationException.class,
        () -> dslService.execute(ast, schema, executor)
    );

    verifyNoInteractions(executor);
}
~~~

Test này bảo đảm validation là gate trước side effect. Nếu service trả ValidationResult thay vì ném exception, hãy assert result không hợp lệ và vẫn xác nhận executor không nhận lời gọi.

## 29. Contract test cho backend

Nếu engine có nhiều backend, định nghĩa một bộ contract test dùng chung:

- Equality và range.
- Null và missing.
- AND/OR/NOT.
- String comparison và collation.
- Decimal precision.
- Timestamp/time zone.
- Function registry.
- Error mapping.
- Parameter binding.
- Transaction behavior nếu backend có ghi dữ liệu.

Mỗi backend chạy cùng contract suite với adapter riêng. Khi backend không hỗ trợ một semantics, phải báo capability/unsupported rõ thay vì âm thầm trả kết quả khác.

## 30. Kiểm thử side effect và transaction

Execution engine có thể chỉ đánh giá biểu thức, hoặc có thể gọi action, ghi dữ liệu và gửi event. Cần test ranh giới:

- Validation thất bại thì không ghi database.
- Dry-run không gửi message.
- Transaction rollback khi một bước thất bại.
- Retry không tạo duplicate ngoài contract.
- Cancellation đóng cursor/connection.
- Timeout dừng hoặc cô lập công việc còn chạy.
- Audit event ghi đúng decision và correlation ID.

Dùng test double hoặc fake cho service bên ngoài trong unit test. Integration test dùng database/broker tạm hoặc môi trường kiểm thử riêng để xác minh transaction và driver behavior.

Rollback database không đảo được mọi side effect bên ngoài, ví dụ email hoặc HTTP request. Với workflow nhiều hệ thống, cần outbox, idempotency key hoặc saga tùy yêu cầu; test phải xác nhận semantics đó.

## 31. Kiểm thử thời gian, random và dependency ngoài

Evaluator và function registry có thể dùng clock, random hoặc external service. Nếu phụ thuộc này ẩn trong static call, test dễ flaky.

Hãy truyền dependency tường minh:

~~~java
EvaluationContext context = new EvaluationContext(
    row,
    Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC
    ),
    deterministicRandom
);
~~~

Test có thể cố định clock, seed random và fake service response. Khi đó cùng input tạo cùng kết quả. Production có thể dùng clock/random thật qua adapter.

Nếu function đọc thời gian hiện tại, optimizer không được cache hoặc fold nó như literal cố định trừ khi semantics xác định thời điểm evaluation. Hãy phân biệt function deterministic, stable trong một query và volatile theo từng lần gọi.

## 32. Snapshot và golden tests

Golden test lưu output mong đợi cho một input:

- AST serialization.
- Pretty-printed DSL.
- SQL query và parameter list.
- Diagnostic report.
- Execution plan.

Snapshot hữu ích khi format output là public contract hoặc khi output lớn khó viết assertion thủ công. Tuy nhiên:

- Snapshot không giải thích vì sao output đúng.
- Một thay đổi formatting có thể tạo diff lớn nhưng không đổi semantics.
- Không nên cập nhật snapshot tự động khi test fail mà chưa review.
- Snapshot SQL không thay thế test parameter binding và execution result.

Kết hợp golden tests với assertion cấu trúc và semantic tests.

## 33. Mutation testing và chất lượng assertion

Mutation testing cố ý tạo thay đổi nhỏ trong code, ví dụ:

- Đổi AND thành OR.
- Đảo dấu lớn hơn thành nhỏ hơn.
- Bỏ một bước type check.
- Không kiểm tra EOF.
- Bỏ qua một child khi duyệt AST.
- Bỏ parameter khỏi danh sách bind.

Nếu test vẫn pass, suite có thể thiếu assertion hoặc thiếu case quan trọng. Mutation score là tín hiệu về độ nhạy của test, không phải bằng chứng tuyệt đối về correctness.

Đặc biệt với DSL, mutation test rất hữu ích để kiểm tra parser precedence, null logic và optimizer rewrite.

## 34. Test data và fixture có kiểm soát

Fixture nên nhỏ, rõ và bao phủ boundary:

~~~java
List<Map<String, Object>> rows = List.of(
    row("status", "PAID", "total", new BigDecimal("1500")),
    row("status", "PENDING", "total", new BigDecimal("800")),
    row("status", "PAID", "total", new BigDecimal("1000")),
    row("status", null, "total", new BigDecimal("2000"))
);
~~~

Với fixture này, biểu thức status == "PAID" AND total > 1000 chỉ match dòng đầu nếu DSL dùng semantics tương ứng.

Hàm row(...) ở đây là test helper tự viết, tạo map có thể chứa null. Không thay bằng Map.of cho dòng cuối vì Map.of từ chối key hoặc value null.

Không dùng fixture chỉ có dữ liệu bình thường. Cần có:

- Giá trị bằng ngưỡng và sát ngưỡng.
- Null và missing.
- Chuỗi rỗng, Unicode, case khác nhau.
- Số rất lớn/nhỏ và decimal scale.
- Duplicate và skew.
- Field thiếu hoặc sai kiểu.
- Collection rỗng và nhiều phần tử.

Fixture cần deterministic, độc lập với thứ tự của HashMap hoặc dữ liệu production biến động.

## 35. Test hiệu năng và resource limits

Parser và evaluator là code có thể chạy trên input người dùng; cần đo:

- Thời gian parse theo source length.
- Thời gian validate theo số node.
- Thời gian evaluate theo số node và số row.
- Bộ nhớ theo AST depth/size.
- Số lần cấp phát object.
- Behavior với expression lồng sâu hoặc nhiều OR/AND.

Benchmark không thay unit test. Dùng JMH hoặc công cụ phù hợp để đo throughput/latency trong môi trường ổn định; không dùng assertion thời gian quá chặt trong test CI thông thường vì dễ flaky.

Test resource limit cần kiểm tra hệ thống trả diagnostic như SOURCE_TOO_LARGE hoặc MAX_DEPTH_EXCEEDED, thay vì OutOfMemoryError hoặc StackOverflowError.

## 36. CI pipeline cho DSL

Một pipeline CI có thể chạy theo thứ tự:

1. Compile và static analysis.
2. Unit test lexer/parser.
3. Parser corpus và malformed-input tests.
4. Semantic validation tests.
5. Evaluator/reference interpreter tests.
6. Property-based và differential tests với seed có thể tái hiện.
7. Optimizer rewrite tests.
8. Backend contract/integration tests.
9. Security/fuzz regression corpus.
10. Benchmark smoke hoặc performance regression suite riêng.

Test nhanh chạy trên mọi commit. Fuzz dài, integration với nhiều database và benchmark có thể chạy theo lịch hoặc trước release. Khi property test fail, ghi seed và minimized counterexample để tái hiện.

## 37. Quy trình thiết kế test từ một tính năng DSL mới

Khi thêm operator IN:

1. Viết grammar và xác định token.
2. Thêm parser positive/negative cases.
3. Thêm AST node và kiểm tra grouping.
4. Định nghĩa semantics với empty list, null và type mismatch.
5. Thêm validator rules và diagnostics.
6. Thêm evaluator/reference implementation.
7. Thêm compiler cho từng backend.
8. Thêm differential tests giữa evaluator và backend.
9. Thêm property/fuzz cases nếu grammar hoặc semantics phức tạp.
10. Kiểm tra optimizer không làm thay đổi semantics.
11. Thêm contract test và tài liệu hóa.
12. Đo resource use nếu operator có thể tạo truy vấn tốn kém.

Đây là cách giữ parser, validator và engine đồng bộ khi DSL phát triển.

## 38. Checklist review

Trước khi phát hành DSL hoặc thay đổi grammar, hãy kiểm tra:

- Parser tiêu thụ toàn bộ input và giữ source location.
- Precedence, associativity và grouping có test.
- Malformed input trả diagnostic ổn định, không crash.
- Semantic validator kiểm tra field, type, scope, function và authorization.
- Null/missing semantics được định nghĩa và test.
- Evaluator thuần, deterministic trong context đã cho.
- Side effect chỉ xảy ra tại executor.
- Reference evaluator và backend có differential/contract tests.
- Optimizer có property tests chứng minh bảo toàn semantics.
- SQL compiler dùng parameter binding và allow-list identifier.
- Fuzz/resource limits bảo vệ input lớn hoặc sâu.
- Clock, random và dependency ngoài có thể được kiểm soát trong test.
- CI lưu seed và counterexample để tái hiện lỗi.

## Ghi nhớ

Kiểm thử DSL cần tách parser, semantic validator và execution engine. Parser chứng minh văn bản tạo đúng AST và từ chối input sai; validator chứng minh AST phù hợp schema, type, scope và quyền; evaluator độc lập chứng minh semantics mà không phụ thuộc backend. Sau đó, integration, contract, property-based, metamorphic, differential và fuzz tests kiểm tra các tầng phối hợp, optimizer bảo toàn kết quả và backend không lệch reference semantics. Giữ evaluator thuần, side effect ở executor, test data deterministic và giới hạn tài nguyên rõ ràng sẽ giúp DSL phát triển mà vẫn an toàn và có thể kiểm chứng.
