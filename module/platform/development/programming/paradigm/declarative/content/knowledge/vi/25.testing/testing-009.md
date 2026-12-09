# Kiểm thử hợp đồng giữa đặc tả với các bộ thực thi khác nhau

Một đặc tả khai báo mô tả kết quả, quan hệ hoặc quy tắc cần được giữ. Cùng một đặc tả có thể được thực thi bởi nhiều engine: SQL database, Java Stream, logic/rule engine, constraint solver hoặc controller desired-state. Nếu các engine được kỳ vọng thực hiện cùng một hợp đồng, chúng phải cho kết quả tương đương trên miền dữ liệu và điều kiện đã công bố.

Kiểm thử hợp đồng (contract testing) xác định rõ phần ngữ nghĩa mà đặc tả cam kết, rồi kiểm tra từng bộ thực thi có tuân thủ hay không. Differential testing chạy cùng input qua nhiều backend và so sánh kết quả; conformance testing chạy một bộ test chuẩn trên từng backend; property-based và metamorphic testing kiểm tra các quy luật tổng quát thay vì chỉ một vài ví dụ cố định.

Thách thức nằm ở chỗ các backend có semantics riêng. SQL có logic ba giá trị và không bảo đảm thứ tự hàng nếu thiếu ORDER BY; Java Stream thường làm việc với collection có thứ tự và dùng Boolean hai giá trị; constraint solver có thể trả nhiều nghiệm theo thứ tự không xác định; controller desired-state có thể hội tụ bất đồng bộ qua nhiều lần reconcile. Vì vậy, trước khi so sánh kết quả, phải xác định chính xác hợp đồng chung, miền portability và những khác biệt được phép.

## 1. Vì sao cần kiểm thử hợp đồng đa backend?

Giả sử một hệ thống lưu cùng một quy tắc tìm đơn hàng dưới dạng DSL:

~~~text
status = PAID AND total > money(500000, "VND")
~~~

Đặc tả này có thể được:

- Biên dịch thành SQL để database lọc đơn hàng.
- Chạy bằng Java Predicate hoặc Stream trên collection.
- Dịch thành rule cho một logic engine.
- Dùng làm điều kiện trong một pipeline xử lý sự kiện.

Nếu mỗi backend hiểu khác nhau về tiền tệ, null, kiểu số hoặc trạng thái PAID, cùng một đặc tả sẽ tạo ra kết quả khác nhau. Điều này đặc biệt nguy hiểm khi hệ thống chuyển backend theo cấu hình, chạy song song để đối chiếu, hoặc dùng một backend để kiểm thử backend khác.

Contract testing giúp phát hiện sự lệch nghĩa trước khi triển khai. Nó cũng làm rõ backend nào hỗ trợ đầy đủ đặc tả, backend nào chỉ hỗ trợ một phần và điều kiện nào phải bị từ chối.

## 2. Hợp đồng gồm những gì?

Một semantic contract không chỉ là ví dụ đầu vào và đầu ra. Nó cần định nghĩa:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Input domain | Những kiểu dữ liệu và trạng thái đầu vào nào hợp lệ? |
| Expression semantics | Mỗi operator, function và cấu trúc có ý nghĩa gì? |
| Type rules | Kiểu operand, conversion và kiểu kết quả ra sao? |
| Null/missing | Null, missing và empty được xử lý thế nào? |
| Collection semantics | Kết quả là set, bag hay sequence? Có giữ duplicate không? |
| Ordering | Khi nào thứ tự có ý nghĩa và được bảo đảm? |
| Numeric/time | Precision, rounding, timezone và boundary được định nghĩa thế nào? |
| Error contract | Lỗi nào được từ chối, lỗi nào là kết quả hợp lệ? |
| Side effects | Thực thi có được phép thay đổi trạng thái bên ngoài không? |
| Consistency | Kết quả phải đồng bộ ngay hay có thể hội tụ sau? |
| Capability | Backend phải hỗ trợ operator hoặc feature nào? |
| Version | Contract và schema được nhận diện bằng phiên bản nào? |

Nếu những điểm này không được định nghĩa, một test so sánh hai output có thể báo sai hoặc bỏ sót khác biệt quan trọng.

## 3. Specification và executor là hai đối tượng cần kiểm thử riêng

Specification mô tả ý nghĩa; executor triển khai ý nghĩa đó trong môi trường cụ thể:

~~~text
                  Semantic contract
                         |
              +----------+----------+
              |          |          |
              v          v          v
          SQL backend  Java backend  Rule backend
              |          |          |
              v          v          v
           Result A   Result B   Result C
              |          |          |
              +----------+----------+
                         |
                 Contract assertions
~~~

Có hai câu hỏi khác nhau:

1. Specification có mô tả đúng yêu cầu nghiệp vụ không?
2. Mỗi executor có thực hiện đúng semantics đã mô tả không?

Nếu cả SQL và Java backend đều trả cùng một kết quả sai vì DSL specification sai, differential test đơn thuần có thể vẫn pass. Vì vậy cần có test oracle độc lập, ví dụ kết quả được tính từ ví dụ nghiệp vụ đã xác nhận, hoặc một reference evaluator đơn giản và dễ kiểm tra.

## 4. Conformance testing và differential testing

**Conformance testing** chạy cùng một bộ test chuẩn trên từng backend. Mỗi backend phải thỏa các assertion của contract.

**Differential testing** chạy cùng input qua hai hay nhiều backend rồi so sánh kết quả. Kỹ thuật này hữu ích khi không có oracle độc lập cho mọi trường hợp.

| Kỹ thuật | Mục tiêu | Điểm cần chú ý |
|---|---|---|
| Golden/example tests | Kiểm tra kết quả đã biết | Phụ thuộc chất lượng expected result |
| Conformance suite | Kiểm tra backend theo contract | Phải dùng chung test definitions |
| Differential tests | Phát hiện khác biệt giữa backend | Các backend có thể cùng sai |
| Property-based tests | Kiểm tra quy luật trên nhiều input | Cần generator và shrinker đúng miền |
| Metamorphic tests | Kiểm tra quan hệ giữa các lần chạy | Chỉ áp dụng luật semantics hợp lệ |
| Integration tests | Kiểm tra backend thật và transaction | Tốn thời gian, cần môi trường phù hợp |

Nên kết hợp các kỹ thuật thay vì dựa vào một loại test duy nhất.

## 5. Xác định portable semantic subset

Không phải mọi đặc tả đều có thể chạy tương đương trên mọi backend. Một hệ thống có thể công bố portable subset, tức tập operator, type và cấu trúc có semantics thống nhất giữa các executor được hỗ trợ.

Ví dụ:

| Feature | SQL | Java evaluator | Logic engine | Portable? |
|---|---|---|---|---|
| Equality trên non-null scalar | Có | Có | Có | Có |
| AND/OR Boolean | Có | Có | Có | Có, nếu null policy thống nhất |
| String collation cụ thể | Theo database | Theo Java/locale | Theo engine | Chỉ khi chuẩn hóa rõ |
| Regex engine-specific | Theo dialect | Theo library | Theo extension | Không mặc định |
| Unordered result | Có | Collection tùy loại | Tùy engine | Cần canonicalization |
| Side-effecting function | Không nên trong predicate | Có thể viết nhưng nguy hiểm | Tùy engine | Không nên portable |

Portable subset cần được mô tả và version hóa. Nếu một expression nằm ngoài subset, compiler nên báo UnsupportedFeature hoặc yêu cầu backend capability cụ thể; không âm thầm thay bằng semantics gần giống.

## 6. Capability matrix giúp chọn backend đúng

Một backend có thể hỗ trợ một phần DSL. Engine nên công bố capability:

~~~text
Backend: SQL-Postgres
  equality: yes
  interval-overlaps: yes
  regex: dialect-specific
  window-functions: yes
  recursive-rules: no

Backend: JavaEvaluator
  equality: yes
  interval-overlaps: yes
  regex: library-defined
  window-functions: no
  recursive-rules: limited
~~~

Capability matrix cần mô tả semantics, không chỉ ghi tên feature. Ví dụ regex có thể được hỗ trợ ở cả hai backend nhưng dialect, Unicode class và timeout behavior khác nhau.

Khi compile, engine có thể:

- Chấp nhận expression nếu backend đáp ứng đầy đủ contract.
- Rewrite bằng phép tương đương đã được chứng minh.
- Chia execution giữa backend và application nếu semantics được giữ.
- Từ chối với diagnostic rõ ràng.

Không nên tự động fallback sang Java evaluator nếu việc tải toàn bộ dữ liệu về ứng dụng làm thay đổi security, consistency hoặc resource contract.

## 7. Tạo một conformance test harness dùng chung

Một harness có thể định nghĩa interface cho từng backend:

~~~java
interface SpecificationExecutor {
    String backendId();
    Capabilities capabilities();
    ExecutionResult execute(
        CompiledSpecification specification,
        TestDataset dataset,
        ExecutionContext context
    );
}
~~~

Đây là API minh họa. Test harness tạo dataset, compile specification, chạy từng executor và chuẩn hóa kết quả trước khi so sánh.

Một test case có thể lưu:

~~~yaml
id: paid-orders-over-threshold
contractVersion: 1
expression: status = PAID AND total > money(500000, "VND")
dataset: orders-basic
expected:
  ids: [O-2, O-5]
assertions:
  resultKind: unordered-bag
  errors: none
~~~

Test case nên là dữ liệu có cấu trúc để có thể chạy trên nhiều backend. Không nên viết một bộ test riêng cho từng implementation rồi vô tình để mỗi backend kiểm tra một semantics khác nhau.

## 8. Chuẩn hóa output trước khi so sánh

Hai backend có thể trả cùng tập hàng theo thứ tự khác nhau. Nếu contract không quy định order, so sánh danh sách trực tiếp sẽ tạo false failure.

Có thể chuẩn hóa:

- Sort theo stable key khi kết quả không có order semantics.
- Giữ duplicate nếu contract là bag/multiset.
- Chuyển thành set chỉ khi contract khẳng định duplicate không có ý nghĩa.
- Chuẩn hóa decimal theo precision/scale đã công bố.
- Chuẩn hóa timestamp về instant hoặc timezone chuẩn.
- So sánh error code và category thay vì stack trace/message nội bộ.

Canonicalization không được xóa đi khác biệt mà contract cần bảo vệ. Ví dụ, nếu query có ORDER BY thì thứ tự là một phần kết quả và không được sort lại trước khi so sánh. Nếu bag semantics giữ số lần xuất hiện, chuyển sang set sẽ che lỗi duplicate.

## 9. Phân biệt set, bag và sequence semantics

Ba mô hình collection phổ biến:

- **Set:** phần tử duy nhất, không có thứ tự.
- **Bag/multiset:** có thể có phần tử trùng, không có thứ tự.
- **Sequence:** có thứ tự và có thể có phần tử trùng.

SQL query thông thường có bag semantics: hai hàng giống nhau vẫn có thể xuất hiện hai lần nếu không dùng DISTINCT. Java List có sequence semantics; Java Set có set semantics; Stream có encounter order phụ thuộc nguồn và các operation.

Logic engine có thể trả các substitution hoặc fact theo thứ tự phụ thuộc chiến lược tìm kiếm. Constraint solver có thể tìm nghiệm theo thứ tự heuristic. Contract phải xác định kết quả thuộc mô hình nào.

## 10. SQL không bảo đảm thứ tự nếu thiếu ORDER BY

Query:

~~~sql
SELECT id
FROM orders
WHERE status = 'PAID';
~~~

không cam kết thứ tự hàng. Database có thể thay đổi thứ tự theo index, plan, parallel execution hoặc dữ liệu.

Nếu contract yêu cầu thứ tự:

~~~sql
SELECT id
FROM orders
WHERE status = 'PAID'
ORDER BY created_at, id;
~~~

Nên có tie-breaker ổn định như id nếu created_at có thể trùng. Trong Java backend, phải áp dụng comparator tương ứng. Nếu test canonicalize bằng cách sort trong khi specification không có ORDER BY, điều đó có thể chấp nhận; nếu specification có ORDER BY thì canonicalization không được ghi đè thứ tự đó.

## 11. NULL và logic ba giá trị là nguồn lệch phổ biến

SQL dùng TRUE, FALSE và UNKNOWN. Ví dụ:

~~~sql
email = 'a@example.com'
~~~

nếu email là NULL thì điều kiện là UNKNOWN. WHERE chỉ giữ hàng có điều kiện TRUE.

Java Predicate thường trả boolean true/false. Nếu Java evaluator coi null là false, một số biểu thức có thể cho kết quả giống SQL trong WHERE nhưng không nhất thiết giống trong NOT, OR hoặc projection.

Ví dụ:

~~~text
NOT (email = "a@example.com")
~~~

Với SQL, UNKNOWN bị NOT thành UNKNOWN. Nếu Java evaluator thay null comparison bằng false rồi phủ định, kết quả thành true. Đây là sai khác semantics.

Contract phải chọn một mô hình:

- Ba giá trị TRUE/FALSE/UNKNOWN.
- Cấm null ở các operand của predicate.
- Định nghĩa operator null-safe riêng.

Mọi backend phải thực hiện đúng mô hình đã chọn.

Nếu chọn logic ba giá trị, Java evaluator không thể biểu diễn toàn bộ expression bằng Predicate<T> trả boolean. Có thể dùng một kiểu kết quả riêng:

~~~java
enum TruthValue {
    TRUE, FALSE, UNKNOWN
}
~~~

Các toán tử AND, OR và NOT phải triển khai truth table của contract. Ở bước lọc hàng tương đương SQL WHERE, chỉ TruthValue.TRUE được giữ lại; FALSE và UNKNOWN đều không chọn hàng. Cách này tránh biến UNKNOWN thành false quá sớm rồi làm NOT cho kết quả khác SQL.

## 12. Missing, null và empty cần được test riêng

Ở ranh giới JSON hoặc cấu hình, các trạng thái sau khác nhau:

| Input | Ý nghĩa |
|---|---|
| Field missing | Không cung cấp field |
| Field null | Có field với giá trị null |
| Empty string | Có chuỗi rỗng |
| Empty list | Có collection rỗng |
| Value | Có giá trị cụ thể |

Một serializer có thể ánh xạ missing và null về cùng một giá trị Java nếu không giữ presence bit. Contract testing phải tạo fixture cho từng trường hợp và xác nhận từng backend/adapter xử lý giống nhau.

Với PATCH, missing có thể nghĩa là giữ nguyên; null có thể nghĩa là xóa; empty list có thể nghĩa là xóa toàn bộ phần tử. Nếu adapter làm mất sự khác biệt này, lỗi nằm ở boundary mapping chứ không nhất thiết ở predicate engine.

## 13. Numeric semantics: precision, overflow và rounding

Các backend có thể dùng kiểu số khác nhau:

- SQL DECIMAL/NUMERIC có precision và scale.
- Java BigDecimal giữ precision tùy giá trị và scale.
- Java double dùng floating point nhị phân.
- Solver có thể dùng integer domain hoặc rational arithmetic.

Không nên so sánh tiền bằng double nếu contract yêu cầu decimal chính xác. Phải xác định:

- Precision và scale.
- Rounding mode.
- Overflow behavior.
- Numeric promotion.
- So sánh scale có ảnh hưởng equality không.
- Unit/currency có được phép chuyển đổi không.

Ví dụ BigDecimal có thể biểu diễn 1.0 và 1.00 với scale khác nhau; equals và compareTo có hành vi khác nhau. Contract cần nói equality là numeric equality hay representation equality.

## 14. Date, time zone và clock semantics

Một expression như:

~~~text
createdAt >= startOfDay(today())
~~~

phụ thuộc timezone và clock. SQL database có thể dùng timezone session; Java backend có thể dùng ZoneId mặc định của JVM; một worker khác có thể chạy ở UTC.

Để có kết quả nhất quán:

- Inject Clock thay vì gọi system clock trực tiếp.
- Truyền ZoneId rõ ràng.
- Phân biệt Instant, LocalDate, LocalDateTime và ZonedDateTime.
- Xác định precision timestamp.
- Xác định DST gap/overlap policy.
- Dùng cùng reference time trong một lần test.

Không nên để test phụ thuộc thời điểm thực chạy. Dùng fixed clock hoặc tham số hóa thời điểm để cùng input tạo cùng kết quả.

## 15. String comparison và collation

String equality và ordering có thể khác do:

- Case sensitivity.
- Accent sensitivity.
- Unicode normalization.
- Locale-specific collation.
- Trailing spaces.
- Database collation.

Java String.equals so sánh chuỗi theo code unit; database có thể dùng collation không phân biệt hoa thường hoặc dấu. Một query name = "Lan" có thể trả khác giữa SQL và Java.

Nếu DSL yêu cầu semantics portable, có thể giới hạn so sánh ở normalized Unicode và case policy xác định, hoặc khai báo collation như một phần của expression. Không nên mặc định collation của database tương đương String.equals.

## 16. Floating-point và NaN

IEEE 754 có các giá trị như NaN, positive infinity và negative infinity. SQL database có thể xử lý NaN khác nhau tùy hệ quản trị; Java primitive double có quy tắc riêng; solver thường dùng domain số khác.

Nếu DSL cho phép floating-point, contract cần xác định:

- NaN có được chấp nhận không?
- NaN có bằng chính nó không?
- Infinity có hợp lệ không?
- So sánh gần đúng dùng epsilon nào?
- Có cho phép optimizer biến đổi phép toán dấu phẩy động không?

Các luật đại số như associativity không luôn đúng với floating-point. Ví dụ (a + b) + c có thể khác a + (b + c) do rounding. Optimizer không được áp dụng luật của số thực toán học lên floating-point mà không xét semantics.

## 17. Logic engine và closed-world/open-world assumptions

Logic engine có thể dùng quy tắc suy diễn:

~~~text
eligible(X) :-
    customer(X),
    paid_order(X),
    not blocked(X).
~~~

Một khác biệt lớn là giả định về thông tin:

- Closed-world assumption: điều không biết/không có trong database có thể được xem là false trong phạm vi mô hình.
- Open-world assumption: thiếu fact không chứng minh điều ngược lại; sự thật có thể chưa được biết.

SQL thường xử lý dữ liệu hiện có theo schema và NULL semantics; logic engine có thể dùng negation-as-failure hoặc semantics khác. Contract phải định nghĩa “không có fact” có nghĩa gì trước khi so sánh kết quả.

Không thể giả định NOT EXISTS trong SQL luôn tương đương với mọi dạng negation của logic engine nếu semantics về unknown, recursion và stratification khác nhau.

## 18. Constraint solver có thể trả nhiều nghiệm theo thứ tự không xác định

Một constraint specification mô tả miền và điều kiện:

~~~text
x in 1..10
y in 1..10
x + y = 10
~~~

Nhiều nghiệm hợp lệ. Một solver có thể trả (1,9) trước; solver khác trả (9,1). Nếu contract chỉ yêu cầu tìm một nghiệm bất kỳ, test không được đòi thứ tự cụ thể. Nếu cần tối ưu, phải thêm objective function và quy tắc tie-break.

Test nên kiểm tra:

- Nghiệm được trả thỏa mọi constraint.
- Không có nghiệm khi miền/ràng buộc mâu thuẫn.
- Nếu yêu cầu enumerate all solutions, tập nghiệm đầy đủ và không trùng.
- Nếu tối ưu, objective đạt giá trị đúng và tie-breaking được công bố.
- Solver timeout/unknown khác với proven unsatisfiable.

Không được coi “không tìm thấy nghiệm trong thời gian giới hạn” là “chứng minh không có nghiệm”.

## 19. Desired-state controller được kiểm thử theo hội tụ, không chỉ output tức thời

Một controller nhận desired replicas = 3 trong khi observed replicas = 1. Sau reconcile đầu tiên, observed có thể mới là 2 vì action bất đồng bộ hoặc resource chưa sẵn sàng.

Contract của controller thường là eventual convergence:

~~~text
Desired: replicas = 3
Observed: 1
      |
      v
Reconcile
      |
      v
Observed: 2
      |
      v
Reconcile again
      |
      v
Observed: 3
~~~

Không nên viết test đòi trạng thái cuối xuất hiện ngay sau một lần reconcile nếu runtime contract cho phép nhiều vòng. Thay vào đó, test trong một deadline hữu hạn rằng trạng thái hội tụ về desired, không vượt quá invariants và các lần reconcile lặp không tạo thay đổi dư.

Controller cũng cần test drift: khi observed state bị thay đổi ngoài ý muốn, reconcile phải đưa hệ thống trở lại desired state theo policy.

## 20. Idempotency và side effects là một phần của contract

Hai executor có thể trả cùng kết quả dữ liệu nhưng tạo side effect khác nhau:

- Gửi email hai lần.
- Ghi audit record khác số lượng.
- Tạo resource trùng.
- Thực hiện update database ngoài transaction.

Nếu specification chỉ mô tả predicate thuần, side effect nên nằm ngoài contract đánh giá predicate. Nếu DSL mô tả action, contract cần định nghĩa:

- Khi nào action được kích hoạt.
- Idempotency key.
- Retry semantics.
- Transaction boundary.
- Compensation khi thất bại.
- Event delivery guarantee.

Test không chỉ so sánh output mà còn kiểm tra số lần side effect, thứ tự và trạng thái sau retry/cancellation.

## 21. Error contract giữa backend

Các backend có thể biểu diễn lỗi khác nhau: SQLException, Java exception, solver timeout hoặc unsupported rule. Không nên so sánh message/stack trace trực tiếp.

Chuẩn hóa thành error category:

| Contract category | Ví dụ |
|---|---|
| InvalidSyntax | DSL không parse được |
| UnknownSymbol | Field/function không tồn tại |
| TypeMismatch | Operand sai kiểu |
| ConstraintViolation | Input vi phạm miền giá trị |
| UnsupportedFeature | Backend không hỗ trợ operator |
| Unsatisfiable | Đã chứng minh không có nghiệm |
| Unknown | Không đủ thời gian/tài nguyên để kết luận |
| Timeout | Vượt deadline thực thi |
| Cancelled | Caller yêu cầu dừng |
| BackendUnavailable | Database/service không khả dụng |

Test contract nên xác minh category, retryability và source location khi có thể. Một timeout của solver phải khác với unsatisfiable; một backend unavailable phải khác với query trả tập rỗng.

## 22. Determinism và reproducibility

Một specification được kỳ vọng deterministic nếu cùng input, context và version cho cùng kết quả. Nhưng function như now(), random(), UUID generation hoặc đọc environment có thể phá tính chất đó.

Để test tái lập:

- Inject clock và random source.
- Cố định timezone/locale.
- Cố định schema và extension registry version.
- Dùng dataset snapshot.
- Kiểm soát concurrency hoặc seed.
- Ghi nhận backend/dialect version.
- Tách function pure khỏi side-effecting function.

Nếu contract cho phép nondeterminism, test phải kiểm tra invariants thay vì exact output. Ví dụ solver được phép trả bất kỳ nghiệm hợp lệ; controller được phép mất nhiều vòng reconcile; event consumer có thể xử lý song song nhưng vẫn phải bảo đảm invariant theo key.

## 23. Differential testing với reference evaluator

Một reference evaluator nên đơn giản, minh bạch và ưu tiên correctness hơn performance. Nó thực thi một portable subset trên cấu trúc dữ liệu test:

~~~text
Test specification + fixture
            |
            +----> Reference evaluator -> Expected
            |
            +----> SQL backend --------> Actual A
            |
            +----> Java backend -------> Actual B
            |
            +----> Rule engine --------> Actual C
~~~

So sánh từng actual với expected. Nếu chỉ so SQL với Java, hai backend có thể cùng sai theo một cách giống nhau. Reference evaluator cũng phải được kiểm thử bằng golden examples và property tests để không trở thành nguồn sai duy nhất.

Với backend không hỗ trợ toàn bộ portable subset, chỉ chạy các test mà capability matrix cho phép. Những test bị skip cần ghi rõ lý do; không tính unsupported feature là pass.

## 24. Canonical result model

Một harness có thể chuyển kết quả backend về mô hình chuẩn:

~~~java
record CanonicalResult(
    ResultKind kind,
    List<CanonicalRow> rows,
    List<ContractError> errors,
    CompletionStatus completion
) {}
~~~

Mô hình này là ví dụ minh họa. ResultKind có thể là ORDERED_SEQUENCE, UNORDERED_BAG hoặc SET; CompletionStatus có thể là COMPLETE, PARTIAL, TIMED_OUT hoặc CANCELLED.

Canonicalization phải giữ:

- Duplicate count nếu contract dùng bag semantics.
- Thứ tự nếu query có ordering contract.
- Decimal precision theo rule.
- Timestamp theo instant và precision đã định nghĩa.
- Null/missing state.
- Error category và completion status.

Không chuẩn hóa tất cả về string vì việc stringify có thể làm mất kiểu, scale, timezone hoặc phân biệt null/missing.

## 25. Property-based testing cho specification

Property-based testing tạo nhiều input trong miền hợp lệ và kiểm tra các luật:

- Nếu thêm một row không thỏa predicate, kết quả lọc không đổi.
- Nếu tăng total của một order từ dưới lên trên ngưỡng, order có thể đi từ không có sang có trong kết quả.
- Nếu AND thêm điều kiện C, tập kết quả không thể lớn hơn tập trước đó với cùng semantics.
- Nếu OR thêm điều kiện C, tập kết quả không thể nhỏ hơn tập trước đó.
- Nếu đảo thứ tự operand của equality thuần, kết quả không đổi.
- Nếu hai backend cùng hỗ trợ contract, canonical outputs phải tương đương.

Generator phải tạo dữ liệu đúng kiểu, đồng thời chủ động tạo biên như null, empty, min/max, decimal scale, timestamp boundary và duplicate rows. Shrinker nên rút gọn failing case để tìm ví dụ nhỏ nhất làm lộ khác biệt.

## 26. Metamorphic testing khi không có expected output dễ viết

Metamorphic test kiểm tra quan hệ giữa nhiều lần thực thi:

~~~text
Q(data) = result
Q(data + unrelatedRow) = result
~~~

Nếu unrelatedRow không thỏa predicate và không ảnh hưởng join/aggregate, kết quả phải giữ nguyên.

Ví dụ khác:

- Thêm predicate TRUE vào AND không đổi kết quả.
- Đổi cách nhóm ngoặc tương đương theo luật Boolean không đổi kết quả trên miền hai giá trị.
- Chạy cùng specification trên snapshot giống nhau và context giống nhau phải cho cùng kết quả nếu contract deterministic.
- Reconcile desired state hai lần liên tiếp không tạo thêm mutation sau khi đã hội tụ.

Phải cẩn thận với SQL NULL, floating-point, side effect và bag semantics; không áp dụng luật biến đổi khi assumptions của luật không đúng.

## 27. Kiểm thử optimizer bằng equivalence

Optimizer có thể rewrite specification hoặc physical plan. Contract cần bảo đảm rewrite không đổi observable result:

~~~text
Original expression
       |
       +----> Execute original -> Result A
       |
       +----> Optimize/rewrite -> Execute optimized -> Result B

Assert A equivalent to B
~~~

Equivalence cần xét cả:

- Tập hàng và multiplicity.
- Ordering nếu được cam kết.
- Null semantics.
- Error behavior nếu expression có thể lỗi.
- Side effects nếu optimizer được phép xử lý expression có side effect.
- Completion status và partial result.

Trong nhiều DSL, expression được yêu cầu pure để optimizer có thể reorder hoặc eliminate. Contract nên nêu rõ điều đó và reject hoặc cô lập extension side-effecting.

## 28. Kiểm thử query SQL trên database thật

Mock JDBC hoặc kiểm tra SQL string không đủ để xác minh database semantics. Integration tests cần chạy trên database/dialect mục tiêu để kiểm tra:

- NULL và three-valued logic.
- Collation và case sensitivity.
- Decimal precision/scale.
- Timestamp precision và timezone.
- JOIN duplicate và DISTINCT.
- ORDER BY tie-breaking.
- Transaction isolation và snapshot.
- Parameter binding.
- Native function/operator và dialect behavior.

Nếu production hỗ trợ nhiều database, cần chạy conformance suite trên từng dialect. Testcontainers hoặc môi trường database tương đương có thể giúp tái tạo behavior gần production; không nên dùng H2 thay cho PostgreSQL/MySQL/SQL Server rồi giả định semantics giống nhau.

## 29. Kiểm thử Java Stream và evaluator trong bộ nhớ

Java backend cần xác minh:

- Encounter order có được giữ khi contract yêu cầu không.
- Parallel stream có làm thay đổi kết quả không.
- Predicate có pure và không phụ thuộc invocation order không.
- Null handling có tương đương contract không.
- BigDecimal equality/ordering dùng đúng rule.
- Collection duplicates được giữ hay loại theo semantics.
- Stream không bị reuse sau terminal operation.
- Exception được ánh xạ đúng error category.

Parallel execution có thể làm lộ race condition nếu predicate hoặc accumulator có mutable shared state. Một specification thuần nên cho kết quả không phụ thuộc thứ tự xử lý song song.

## 30. Kiểm thử logic engine và constraint solver

Với logic engine:

- Kiểm tra fact/rule và kết quả suy diễn.
- Kiểm tra negation và closed/open-world assumptions.
- Kiểm tra recursion, duplicate proof và termination.
- Kiểm tra thứ tự kết quả chỉ khi contract quy định.
- Kiểm tra update/retract fact và invalidation.

Với constraint solver:

- Kiểm tra mọi nghiệm trả về đều thỏa constraints.
- Kiểm tra UNSAT chỉ khi solver chứng minh không có nghiệm.
- Phân biệt SAT, UNSAT và UNKNOWN/TIMEOUT.
- Kiểm tra objective value và tie-break.
- Không phụ thuộc thứ tự nghiệm nếu không được cam kết.
- Kiểm tra giới hạn thời gian và cancellation.

Một solver trả UNKNOWN do hết budget không được coi là vi phạm contract unsatisfiable; đó là trạng thái chưa kết luận.

## 31. Kiểm thử desired-state controller

Controller có contract khác query engine: nó phải đưa observed state tiến về desired state và giữ invariants.

Test nên xác minh:

- Desired state hợp lệ được chấp nhận.
- Drift trong observed state được phát hiện.
- Reconcile tạo đúng action cần thiết.
- Lặp reconcile sau khi hội tụ không tạo mutation dư.
- Event duplicate hoặc coalesced không làm sai state.
- Resource dependency được xử lý đúng thứ tự.
- Failure giữa chừng có thể retry hoặc tiếp tục reconcile.
- Generation/version cũ không được đánh dấu hoàn tất cho desired state mới.
- Controller không vượt qua security boundary.

Do runtime bất đồng bộ, dùng fake clock, fake API và eventual assertion có deadline thay vì sleep cố định. Test phải dừng nếu deadline hết và báo observed state cuối cùng.

## 32. Kiểm thử error contract và cancellation

Ngoài kết quả thành công, cần kiểm tra:

- Syntax/type/constraint error được phát hiện trước execute.
- Unsupported backend feature không bị bỏ qua.
- Timeout khác với empty result.
- Cancellation không được báo nhầm là success.
- Partial result được đánh dấu.
- Backend unavailable có retryability đúng.
- Unknown solver result không bị đổi thành UNSAT.
- Cleanup connection, cursor, subscription và transaction xảy ra khi lỗi.
- Retry không tạo side effect trùng.

Đặc biệt, test timeout nên xác minh tài nguyên downstream đã được giải phóng hoặc cancellation được truyền đi; chỉ kiểm tra response trả về 504 là chưa đủ.

## 33. Contract versioning và compatibility suite

Khi semantics thay đổi, cần biết test nào thuộc phiên bản nào:

- Language version.
- Schema version.
- Function/operator extension version.
- Backend capability version.
- Canonicalization policy version.

Một expression đã lưu từ phiên bản cũ phải được test với contract tương ứng. Nếu thay đổi null policy, numeric conversion hoặc ordering semantics, không nên chỉ cập nhật expected output mà không ghi nhận breaking change.

Compatibility suite nên giữ lại các fixture quan trọng qua nhiều release. Khi nâng backend database hoặc library, chạy lại suite để phát hiện semantic drift.

## 34. Tổ chức bộ test data và fixture

Fixture tốt nên nhỏ nhưng bao phủ boundary:

~~~yaml
dataset: orders-boundaries
schema:
  total: Money<VND>
  currency: VND
rows:
  - id: O-1
    status: PAID
    total: 500000.00
  - id: O-2
    status: PAID
    total: 500000.01
  - id: O-3
    status: PENDING
    total: 900000.00
  - id: O-4
    status: PAID
    total: null
~~~

Test:

~~~text
status = PAID AND total > money(500000, "VND")
~~~

Expected IDs: O-2, nếu contract xác định null comparison là UNKNOWN và WHERE chỉ giữ TRUE.

Fixture nên có tên mô tả mục đích, version và expected semantics. Tránh dùng một dataset lớn khó hiểu cho mọi test; fixture nhỏ giúp failing case dễ phân tích và shrink.

## 35. Test matrix theo backend và semantics

Một test matrix có thể tổ chức:

| Contract feature | SQL | Java | Logic | Solver | Controller |
|---|---|---|---|---|---|
| Equality | Conformance | Conformance | Nếu hỗ trợ | Không áp dụng | Không áp dụng |
| Boolean composition | Conformance | Conformance | Rule semantics | Constraint form | Policy |
| Null behavior | 3-valued | Contract adapter | World assumption | Domain-dependent | Field policy |
| Ordering | ORDER BY | Comparator | Search strategy | Solution order | Reconcile sequence |
| Numeric precision | DECIMAL | BigDecimal | Engine-specific | Domain type | Resource quantity |
| Error category | SQL mapping | Exception mapping | Rule failure | SAT/UNSAT/UNKNOWN | Retry/reconcile |
| Side effect | Transaction | Application | Action engine | Usually none | Mutations |

Không áp dụng một assertion giống nhau cho mọi cột. Matrix giúp thấy rõ feature nào portable và nơi nào cần contract riêng hoặc không hỗ trợ.

## 36. Chạy test theo nhiều tầng trong CI

Một pipeline có thể gồm:

1. Static contract/schema validation.
2. Unit tests cho reference evaluator và type rules.
3. Conformance suite nhanh cho từng backend.
4. Differential/property tests với seed cố định.
5. Database integration tests theo dialect.
6. Controller/stream tests với fake clock và scheduler.
7. Concurrency, retry và cancellation tests.
8. Performance/regression tests theo budget.
9. Compatibility suite của expression đã lưu.

Test ngẫu nhiên nên ghi seed và failing fixture để có thể tái lập. Test chậm hoặc phụ thuộc môi trường có thể chạy ở stage riêng, nhưng không nên bỏ qua trong release gate nếu chúng bảo vệ contract quan trọng.

## 37. Quản lý flaky tests

Flaky test thường xuất hiện khi phụ thuộc:

- Thứ tự hàng không được bảo đảm.
- Clock thực và timezone mặc định.
- Thread scheduling.
- Event delivery timing.
- Retry/backoff ngẫu nhiên.
- Solver heuristic hoặc solution order.
- Shared mutable state.

Không giải quyết flaky test bằng cách tăng sleep vô hạn hoặc retry test cho đến khi pass. Hãy xác định nondeterminism có được phép theo contract không, rồi cố định clock/seed, dùng eventual assertion có deadline, canonicalize đúng semantics hoặc sửa race condition.

Nếu thứ tự thực sự không được bảo đảm, test phải so sánh set/bag; nếu thứ tự là contract, test cần bắt được vi phạm chứ không được sort output để che nó.

## 38. Test observability và diagnostic consistency

Các backend không cần dùng cùng một message, nhưng cần cung cấp đủ thông tin theo error contract:

- Stable error code/category.
- Backend identifier và version.
- Specification/contract version.
- Source span nếu lỗi phát sinh từ DSL.
- Retryability và completion status.
- Trace/correlation ID.
- Resource usage nếu vượt budget.

Test có thể xác minh API mapping không làm mất category. Ví dụ solver timeout phải đến client dưới dạng UNKNOWN/TIMEOUT chứ không phải UNSAT; SQL timeout không được đổi thành empty list.

Không so sánh stack trace hoặc text message nội bộ vì chúng thay đổi theo thư viện và locale.

## 39. Ví dụ end-to-end: cùng một specification trên ba executor

Specification:

~~~text
orders where status = PAID
  and total > money(500000, "VND")
select id, total
~~~

Test dataset có các đơn đã thanh toán, chưa thanh toán, tổng tiền đúng ngưỡng, lớn hơn ngưỡng và null.

Harness:

~~~text
                Specification + Dataset
                           |
            +--------------+--------------+
            |              |              |
            v              v              v
       SQL executor   Java evaluator  Rule engine
            |              |              |
            v              v              v
        Raw rows        Raw rows        Facts
            |              |              |
            +--------------+--------------+
                           |
                   Canonicalization
                           |
                           v
                  Contract assertions
                           |
                           v
                 PASS / semantic diff
~~~

Contract:

- Predicate chỉ giữ hàng có kết quả TRUE.
- Null total không thỏa điều kiện lớn hơn ngưỡng.
- Kết quả là unordered bag, duplicate giữ nguyên.
- Money dùng decimal precision đã định nghĩa và currency phải là VND.
- Backend không hỗ trợ Money comparison phải từ chối compile.

Nếu SQL trả O-2 hai lần còn Java chỉ một lần, canonicalization theo bag semantics sẽ phát hiện duplicate mismatch. Nếu Java trả null như false trong khi contract ba giá trị yêu cầu UNKNOWN, test null-specific sẽ phát hiện.

## 40. Những lỗi thiết kế thường gặp

- Chỉ so sánh hai backend mà không có oracle độc lập.
- Không định nghĩa portable subset và capability.
- So sánh list trực tiếp khi contract không có ordering.
- Chuyển bag thành set làm mất duplicate mismatch.
- Bỏ qua SQL NULL và Java null semantics.
- Không cố định decimal precision, timezone, locale và clock.
- Giả định collation database giống String.equals.
- Coi solver timeout là unsatisfiable.
- Đòi controller hội tụ sau một lần reconcile.
- Không kiểm tra side effect, retry và idempotency.
- So sánh error message thay vì error category.
- Dùng mock database thay cho dialect production mà không có integration tests.
- Cập nhật expected output khi contract thay đổi mà không version hóa.
- Bỏ qua unsupported tests nhưng báo backend pass toàn bộ.
- Chữa flaky test bằng sleep hoặc retry mù.

## 41. Checklist kiểm thử hợp đồng đa backend

Trước khi công bố một specification có thể chạy trên nhiều executor, hãy xác nhận:

1. Semantic contract có định nghĩa input domain, type và operator không?
2. Null, missing, empty và unknown có semantics rõ không?
3. Result kind là set, bag hay ordered sequence?
4. Numeric, string, date/time và timezone rules có thống nhất không?
5. Portable subset và backend capability matrix đã công bố chưa?
6. Mỗi backend có chạy cùng conformance suite không?
7. Có reference evaluator hoặc oracle độc lập không?
8. Differential tests canonicalize đúng mà không che khác biệt không?
9. Property/metamorphic tests có kiểm tra luật semantics hợp lệ không?
10. SQL integration tests chạy trên database/dialect mục tiêu chưa?
11. Java evaluator có test parallelism, order và null handling không?
12. Logic engine có test negation/world assumptions và recursion không?
13. Solver có phân biệt SAT, UNSAT và UNKNOWN/TIMEOUT không?
14. Controller có test eventual convergence, drift và idempotency không?
15. Error, cancellation, partial result và retry có đúng contract không?
16. Optimizer rewrite có equivalence tests không?
17. Contract/schema/backend versions có được ghi lại không?
18. CI có compatibility suite, seed và fixture tái lập không?

Kiểm thử hợp đồng giữa đặc tả với các bộ thực thi khác nhau giúp bảo đảm một ý nghĩa khai báo không bị thay đổi khi chuyển từ SQL sang Java, logic engine, solver hoặc desired-state controller. Muốn so sánh đúng, trước hết phải định nghĩa semantics về kiểu, null, collection, ordering, số học, thời gian, lỗi và consistency. Sau đó dùng conformance suite, reference evaluator, differential/property tests và integration tests cho backend thật. Khác biệt không thể portable cần được công bố qua capability và contract version; không được che bằng canonicalization hoặc fallback làm thay đổi kết quả. Khi contract rõ và test được chia sẻ, engine có thể phát triển độc lập mà vẫn giữ hành vi mà người viết đặc tả mong đợi.
