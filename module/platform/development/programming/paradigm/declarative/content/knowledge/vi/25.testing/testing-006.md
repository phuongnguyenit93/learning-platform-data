# Kiểm thử biến đổi tương đương trước và sau tối ưu hóa

Trong lập trình khai báo, người viết mô tả kết quả hoặc quy tắc cần thỏa mãn; engine quyết định cách thực thi. Để chạy nhanh hơn, engine có thể viết lại biểu thức, đẩy điều kiện lọc xuống nguồn dữ liệu, gộp các phép biến đổi, đổi thứ tự join, chuẩn hóa constraint hoặc biên dịch DSL sang một biểu diễn khác. Một tối ưu hóa chỉ đúng khi chương trình sau biến đổi giữ nguyên semantics mà người dùng có thể quan sát trong phạm vi hợp đồng đã công bố.

Vì vậy, kiểm thử optimizer không dừng ở việc xác nhận câu lệnh mới chạy thành công hoặc trả về một vài kết quả mẫu. Ta cần chứng minh bằng kiểm thử rằng biểu thức trước và sau biến đổi tương đương trên miền đầu vào liên quan, bao gồm cả giá trị biên, NULL, thứ tự, lỗi, thời gian và tác dụng phụ. Một phép viết lại có thể đúng với dữ liệu thông thường nhưng sai khi có NULL; đúng với stream tuần tự nhưng sai khi chạy song song; đúng về tập nghiệm nhưng làm thay đổi nghiệm được chọn hoặc thời hạn giải của constraint solver.

Bài viết xây dựng cách kiểm thử các phép biến đổi tương đương trước và sau tối ưu hóa. Ta phân biệt tương đương cú pháp, tương đương kết quả và tương đương hành vi quan sát được; thiết kế reference evaluator; dùng differential testing, property-based testing và metamorphic testing; kiểm tra các tối ưu SQL, Java Stream, constraint và DSL; rồi đưa kiểm thử vào regression gate để mỗi lần thay đổi optimizer đều có bằng chứng rõ ràng.

## 1. Vì sao tối ưu hóa cần kiểm thử tương đương?

Giả sử một truy vấn mô tả:

~~~sql
SELECT order_id, total
FROM orders
WHERE status = 'READY'
  AND total > 0;
~~~

Optimizer có thể đổi thứ tự hai điều kiện lọc, dùng index, hoặc đẩy filter xuống gần nguồn dữ liệu hơn. Kế hoạch thực thi thay đổi nhưng kết quả theo hợp đồng phải giữ nguyên.

Tương tự, một pipeline:

~~~java
events.stream()
        .map(Event::amount)
        .filter(amount -> amount.signum() > 0)
        .map(Money::from);
~~~

có thể được engine gộp các bước map/filter để giảm object trung gian. Nếu hàm thuần và semantics được bảo toàn, kết quả phải giống pipeline ban đầu.

### 1.1. Tối ưu hóa là một phép biến đổi chương trình

Ta có thể mô hình hóa:

\[
P \xrightarrow{T} P'
\]

Trong đó P là chương trình hoặc biểu thức ban đầu, T là optimizer pass và P' là chương trình sau biến đổi. Mục tiêu kiểm thử là xác nhận:

\[
Obs(P, x, c) = Obs(P', x, c)
\]

với input x và context c thuộc miền mà hợp đồng hỗ trợ. Obs biểu thị các kết quả quan sát được, có thể gồm giá trị trả về, lỗi, thứ tự output, trạng thái được ghi và các hiệu ứng đã công bố.

### 1.2. Chạy nhanh hơn không đủ để gọi là tối ưu đúng

Một phép biến đổi có thể giảm thời gian chạy nhưng bỏ mất một hàng, đổi cách xử lý NULL hoặc gửi một message hai lần. Khi đó optimizer nhanh hơn nhưng sai. Kiểm thử correctness phải tách khỏi benchmark hiệu năng.

### 1.3. Mỗi optimizer pass cần một hợp đồng

Với từng pass, ghi rõ:

- loại biểu thức được phép biến đổi;
- điều kiện tiên quyết;
- semantics cần bảo toàn;
- trường hợp không được áp dụng;
- dạng đầu ra mong đợi;
- bằng chứng kiểm thử và giới hạn đã biết.

Không nên để một pass áp dụng theo heuristic mà không có điều kiện an toàn có thể kiểm tra.

## 2. Các mức tương đương

Từ “tương đương” có thể mang nhiều nghĩa. Cần chọn mức phù hợp với loại engine và API.

| Mức | Điều được giữ nguyên | Ví dụ |
|---|---|---|
| Tương đương cú pháp | Cùng ý nghĩa theo grammar hoặc AST | Hai ký hiệu AND nếu DSL định nghĩa cùng operator |
| Tương đương logic | Cùng giá trị chân lý | NOT (p OR q) và NOT p AND NOT q trong Boolean hai giá trị |
| Tương đương kết quả | Cùng tập hoặc giá trị output | Hai truy vấn trả cùng tập hàng |
| Tương đương thứ tự | Cùng thứ tự output được cam kết | Stream ordered trả phần tử theo cùng encounter order |
| Tương đương lỗi | Cùng loại lỗi theo hợp đồng | Cả hai đều từ chối kiểu không hợp lệ |
| Tương đương hiệu ứng | Cùng tác động quan sát được | Cùng số lần ghi hoặc publish |
| Tương đương thời gian | Giữ semantics về timestamp/window/timeout | Event vẫn thuộc cùng cửa sổ |

### 2.1. Tương đương theo tập hợp và theo dãy

SQL thường mô tả kết quả như một tập hoặc bag các hàng; nếu không có ORDER BY, thứ tự hàng không được bảo đảm. Java Stream có thể có encounter order. Một phép biến đổi giữ cùng phần tử nhưng đổi thứ tự có thể hợp lệ trong một ngữ cảnh SQL không yêu cầu order, nhưng không hợp lệ với một API stream cam kết giữ thứ tự.

### 2.2. Tương đương theo giá trị không đủ khi có side effect

Hai pipeline có thể trả cùng danh sách nhưng một pipeline ghi audit hai lần. Nếu audit là hành vi được quan sát hoặc có ý nghĩa nghiệp vụ, hai pipeline không tương đương.

### 2.3. Tương đương cần gắn với context

Một phép biến đổi có thể đúng khi field không nullable, nhưng sai khi có NULL. Một phép biến đổi có thể đúng với locale cố định nhưng sai khi collation thay đổi. Hãy ghi điều kiện context vào hợp đồng của pass và test chính điều kiện đó.

## 3. Xác định miền đầu vào và giả định

Không thể kiểm thử tương đương nếu chưa biết input nào được phép xuất hiện.

Với một truy vấn lọc đơn hàng, miền đầu vào có thể gồm:

- bảng rỗng;
- một hoặc nhiều hàng;
- field có giá trị bình thường;
- field NULL;
- số âm, số 0, số rất lớn;
- chuỗi Unicode;
- giá trị trùng lặp;
- dữ liệu không tuân thủ constraint nếu hệ thống cho phép tồn tại dữ liệu cũ.

Với stream, còn cần:

- stream rỗng;
- stream có một phần tử;
- encounter order có hoặc không có;
- phần tử trùng;
- exception từ mapper;
- event đến trễ hoặc sai thứ tự;
- stream hữu hạn và vô hạn;
- xử lý tuần tự và song song.

### 3.1. Phân biệt invariant được bảo đảm với giả định của optimizer

Nếu schema database khai báo total NOT NULL, optimizer có thể dựa vào invariant đó khi truy vấn luôn đi qua schema này. Nhưng nếu cùng query engine cũng chạy trên nguồn dữ liệu không bảo đảm NOT NULL, pass phải kiểm tra metadata nguồn hoặc giữ semantics an toàn cho NULL.

### 3.2. Assumption phải kiểm tra được

Không viết điều kiện tiên quyết kiểu “dữ liệu thường không có NULL”. Hãy biểu diễn thành metadata, schema constraint, type information hoặc validation thực sự. Nếu không chứng minh được assumption, optimizer không nên áp dụng phép biến đổi phụ thuộc assumption đó.

### 3.3. Tách test hợp lệ và test ngoài hợp đồng

Input ngoài hợp đồng vẫn cần được kiểm tra nếu engine phải từ chối nó an toàn. Không nên so sánh hai chương trình trên dữ liệu không hợp lệ rồi kết luận optimizer sai khi một bên báo lỗi khác với hành vi chưa được định nghĩa.

## 4. Oracle: làm sao biết kết quả đúng?

Oracle là cơ chế xác định expected behavior. Kiểm thử optimizer thường cần nhiều oracle thay vì một nguồn duy nhất.

### 4.1. Reference implementation

Một evaluator đơn giản, ít tối ưu, có thể làm chuẩn đối chiếu. Ví dụ AST DSL được đánh giá bằng interpreter trực tiếp; optimizer tạo AST mới và cùng evaluator chạy kết quả.

### 4.2. Expected result được viết độc lập

Với các fixture nhỏ, có thể tự tính expected result hoặc viết query đơn giản làm đối chứng. Oracle không nên được sinh bằng chính optimizer đang kiểm thử vì hai bên có thể chia sẻ cùng lỗi.

### 4.3. Engine độc lập

Có thể chạy cùng biểu thức trên hai engine độc lập hoặc hai execution mode khác nhau. Cách này hữu ích cho SQL dialect hoặc query planner, nhưng cần chuẩn hóa khác biệt hợp lệ giữa các engine.

### 4.4. Metamorphic relation

Khi không dễ viết expected result cho dữ liệu lớn, ta kiểm tra quan hệ phải đúng giữa nhiều lần chạy. Ví dụ thêm một filter TRUE không được đổi kết quả; chạy lại cùng truy vấn trên snapshot không đổi phải cho cùng output.

### 4.5. Oracle cần độc lập với phép biến đổi

Nếu reference evaluator và optimizer dùng chung một helper xử lý NULL sai, differential test có thể báo pass dù cả hai cùng sai. Tách implementation quan trọng hoặc bổ sung expected fixtures theo semantics được định nghĩa.

## 5. Differential testing trước và sau tối ưu hóa

Differential testing chạy cùng input qua hai phiên bản:

1. biểu thức gốc hoặc engine không tối ưu;
2. biểu thức đã được optimizer biến đổi.

Sau đó so sánh output và các quan sát được cam kết.

~~~text
                  same input and context
                           |
                 +---------+---------+
                 |                   |
             Original P          Optimized P'
                 |                   |
              Output A             Output B
                 |                   |
                 +---------+---------+
                           |
                  Compare observations
                           |
                    Pass / mismatch
~~~

### 5.1. Ví dụ với AST

~~~java
Expr original = parser.parse(source);
Expr optimized = optimizer.optimize(original);

for (Order order : generatedOrders) {
    Value before = referenceEvaluator.evaluate(original, order);
    Value after = referenceEvaluator.evaluate(optimized, order);
    assertEquals(before, after);
}
~~~

Trong ví dụ này cùng một reference evaluator đánh giá AST trước và sau rewrite. Cách làm cô lập được lỗi ở optimizer pass; để kiểm tra backend riêng, cần thêm test chạy chương trình được compile hoặc SQL được sinh ra.

### 5.2. So sánh đúng cấu trúc output

Nếu output là tập hàng không có thứ tự, chuẩn hóa thành multiset hoặc map theo khóa trước khi so sánh. Không sort tùy tiện nếu thứ tự là một phần hợp đồng.

Nếu output có duplicate, so sánh set sẽ che mất lỗi mất hoặc nhân đôi hàng. Dùng bag/multiset khi multiplicity có ý nghĩa.

### 5.3. So sánh lỗi

Nếu cả hai chương trình đều thất bại, chưa chắc đã tương đương. Hãy so sánh loại lỗi, vị trí lỗi và thời điểm phát sinh theo hợp đồng. Một query ban đầu báo lỗi kiểu trước khi đọc dữ liệu nhưng query tối ưu lại thực hiện ghi dữ liệu rồi mới báo lỗi là khác hành vi.

## 6. Property-based testing

Property-based testing sinh nhiều input từ generator rồi kiểm tra một thuộc tính tổng quát thay vì chỉ chạy vài ví dụ cố định.

Ví dụ property cho filter:

\[
filter(q)(filter(p)(S)) = filter(x \mapsto p(x) \land q(x))(S)
\]

Property này chỉ áp dụng khi p và q là predicate thuần, cùng đánh giá một snapshot và semantics của lỗi tương thích.

### 6.1. Generator nên tạo cả dữ liệu bình thường và dữ liệu biên

Với Order:

- customerId có thể có hoặc thiếu nếu model cho phép;
- status từ enum và giá trị không biết;
- total âm, zero, dương, rất lớn hoặc null;
- danh sách item rỗng, một phần tử hoặc nhiều phần tử;
- item trùng hoặc có quantity biên.

Generator cần có trọng số đủ để thường xuyên tạo các trường hợp khó, không chỉ dữ liệu ngẫu nhiên đều.

### 6.2. Shrinking

Khi property thất bại, framework có thể thu nhỏ input để tìm ví dụ đơn giản nhất. Ví dụ từ 500 hàng giảm còn 2 hàng và một NULL làm lộ lỗi predicate pushdown.

Shrinking tốt giúp kỹ sư hiểu nguyên nhân và chuyển lỗi thành regression fixture dễ đọc.

### 6.3. Seed và khả năng tái lập

Ghi lại random seed, generator version, input đã thu nhỏ, source query và optimizer pass. Nếu không thể tái lập lỗi, việc sửa optimizer sẽ khó xác nhận.

### 6.4. Không nhầm số lượng test với chất lượng generator

Một triệu input chỉ chứa số dương không kiểm tra được lỗi liên quan NULL hoặc overflow. Generator phải phản ánh miền dữ liệu và boundary mà optimizer có thể gặp.

## 7. Metamorphic testing

Metamorphic testing kiểm tra quan hệ giữa các input/output có liên hệ, đặc biệt hữu ích khi không có oracle dễ tính.

Ví dụ:

- thêm điều kiện AND TRUE không đổi kết quả;
- thêm OR FALSE không đổi kết quả;
- nhân đôi một filter thuần không đổi tập kết quả;
- đổi thứ tự hai predicate thuần không đổi kết quả;
- thêm projection không dùng tới field không đổi field output được chọn;
- chạy lại trên cùng snapshot không đổi kết quả xác định.

### 7.1. Quan hệ phải đúng theo semantics cụ thể

Trong SQL ba giá trị, p AND TRUE vẫn tương đương p, nhưng một số luật Boolean hai giá trị không thể áp dụng trực tiếp khi có UNKNOWN. Metamorphic test phải dùng đúng logic của engine.

### 7.2. Metamorphic test cho stream

Với stream có encounter order:

- map(identity) phải giữ phần tử và thứ tự;
- hai filter thuần có thể đổi thứ tự;
- map(f).map(g) tương đương map(g compose f) nếu không có side effect;
- sorted().limit(n) không tương đương limit(n).sorted() nói chung.

### 7.3. Metamorphic test cho constraint

Thêm một constraint luôn đúng không nên đổi tập nghiệm. Hoán đổi thứ tự khai báo các constraint độc lập không nên đổi tập nghiệm. Tuy nhiên, nghiệm đầu tiên được solver trả về hoặc thời gian giải có thể đổi do heuristic; cần xác định test đang kiểm tra solution set hay selected solution.

## 8. Kiểm thử các phép biến đổi đại số trong optimizer

Optimizer thường dùng các luật đại số để viết lại biểu thức. Mỗi luật cần có test trực tiếp và test theo ngữ cảnh.

### 8.1. Constant folding

Biến biểu thức chỉ gồm literal thành giá trị:

~~~text
3 * (4 + 2)  ->  18
~~~

Test cần kiểm tra:

- kiểu số và độ chính xác;
- overflow;
- chia cho zero;
- quy tắc làm tròn;
- lỗi được phát sinh ở compile time hay runtime.

Nếu runtime ban đầu chỉ báo lỗi khi hàng được đánh giá, constant folding có thể làm lỗi xuất hiện sớm hơn. Điều đó chỉ tương đương nếu hợp đồng cho phép thay đổi thời điểm lỗi.

### 8.2. Boolean simplification

Các luật như:

~~~text
p AND TRUE  -> p
p OR FALSE  -> p
NOT (NOT p) -> p
~~~

có thể áp dụng trong Boolean hai giá trị. Với SQL NULL, cần kiểm tra theo truth table ba giá trị và đảm bảo kiểu của p là Boolean nullable phù hợp.

### 8.3. De Morgan

~~~text
NOT (p OR q) -> (NOT p) AND (NOT q)
NOT (p AND q) -> (NOT p) OR (NOT q)
~~~

Test cần sinh TRUE, FALSE và UNKNOWN cho từng vế nếu engine hỗ trợ NULL logic.

### 8.4. Predicate combination

Hai filter có thể gộp thành một predicate. Cần kiểm tra thứ tự short-circuit, exception và side effect. Nếu optimizer chỉ cho phép predicate thuần, test phải xác nhận metadata purity hoặc kiểm tra pass từ chối predicate không thuần.

### 8.5. Common subexpression elimination

Biểu thức lặp có thể được tính một lần rồi tái sử dụng:

~~~text
expensivePure(x) > 10 AND expensivePure(x) < 100
~~~

Chỉ an toàn nếu expensivePure thật sự thuần, xác định và không quan sát được số lần gọi. Không áp dụng với hàm đọc clock, random, sequence, mutable state hoặc có side effect.

## 9. SQL optimizer: các phép viết lại cần test

SQL optimizer có thể thay đổi join order, filter placement, projection, aggregation và subquery. Các phép biến đổi phải bảo toàn semantics của SQL dialect đang dùng.

### 9.1. Predicate pushdown

Đẩy filter gần nguồn dữ liệu:

~~~sql
SELECT *
FROM (
    SELECT *
    FROM orders
) AS source
WHERE total > 0;
~~~

có thể được viết lại thành truy vấn đơn giản hơn. Test cần kiểm tra:

- NULL;
- expression có thể lỗi;
- function volatile;
- LIMIT/OFFSET;
- aggregation;
- outer join và vị trí predicate trong ON so với WHERE.

Đẩy predicate qua outer join có thể làm mất hàng null-extended nếu không giữ đúng semantics.

### 9.2. Join reordering

Với inner join thuần theo điều kiện tương đương, optimizer có thể thay đổi thứ tự join để giảm intermediate result. Test phải có duplicate keys, không match, NULL join keys và các kiểu dữ liệu thực tế.

Outer join, lateral join và function có side effect có ràng buộc khác; không áp dụng luật inner join cho chúng.

### 9.3. Projection pushdown

Chỉ đọc các cột cần thiết có thể giảm I/O. Kiểm thử đảm bảo không loại bỏ field được dùng ở filter, join, grouping, ordering hoặc output.

### 9.4. Aggregate rewrite

Một số aggregate có thể được tính theo partition rồi merge. Cần kiểm tra identity, associativity, numeric precision và overflow. SUM trên integer, decimal và floating point có thể có semantics khác nhau.

### 9.5. Query result và query plan

Result equivalence là điều kiện correctness. Plan shape và runtime metrics là dữ liệu hiệu năng. Không nên assert một plan cụ thể nếu optimizer được phép chọn plan khác theo statistics hoặc version; thay vào đó kiểm tra property quan trọng như không full scan khi index được yêu cầu, hoặc đặt ngưỡng regression có kiểm soát.

## 10. NULL và logic ba giá trị

SQL dùng TRUE, FALSE và UNKNOWN. Optimizer áp dụng luật Boolean hai giá trị mà không xét NULL có thể làm kết quả sai.

| p | q | p AND q | p OR q |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | TRUE | UNKNOWN | TRUE |
| UNKNOWN | FALSE | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

### 10.1. Test truth table đầy đủ

Với mỗi luật Boolean, chạy mọi tổ hợp TRUE, FALSE, UNKNOWN. Ví dụ:

~~~sql
NOT (a = 1 OR b = 2)
~~~

phải tương đương với:

~~~sql
(NOT (a = 1)) AND (NOT (b = 2))
~~~

trong logic ba giá trị theo truth table. Không chỉ test các hàng mà a và b đều khác NULL.

### 10.2. NULL trong join và equality

NULL = NULL không trả TRUE trong SQL thông thường. Nếu engine có null-safe equality như IS NOT DISTINCT FROM, optimizer phải giữ đúng operator semantics.

### 10.3. Schema constraint có thể thu hẹp miền test, nhưng phải chứng minh

Nếu cột được bảo đảm NOT NULL bởi database constraint, có thể có tối ưu chỉ đúng trên miền đó. Test phải bao gồm schema metadata và một test âm xác nhận pass không áp dụng khi metadata thiếu hoặc nullable.

## 11. Floating point, decimal và overflow

Phép biến đổi đại số có thể thay đổi kết quả số học do cách biểu diễn.

### 11.1. Floating point không có tính kết hợp chính xác

~~~text
(a + b) + c
~~~

có thể khác:

~~~text
a + (b + c)
~~~

do rounding. Một optimizer đổi cách nhóm phép cộng có thể tạo sai khác nhỏ nhưng có ý nghĩa với ngưỡng quyết định.

### 11.2. Decimal vẫn có scale và rounding

BigDecimal hoặc SQL DECIMAL có semantics chính xác hơn binary floating point, nhưng phép chia, scale, rounding mode và precision giới hạn vẫn cần kiểm thử.

### 11.3. Integer overflow

Nếu kiểu integer có miền hữu hạn, a + b có thể overflow. Constant folding và reassociation phải theo đúng semantics của ngôn ngữ/engine: wrap, checked exception hay numeric promotion.

### 11.4. Tolerance phải có căn cứ

Không dùng epsilon tùy ý để làm test pass. Nếu hợp đồng cho phép sai số, xác định tolerance theo đơn vị, scale, thuật toán và tác động nghiệp vụ; nếu không, so sánh chính xác.

## 12. Thứ tự, duplicate và giới hạn kết quả

Một số tối ưu giữ cùng tập giá trị nhưng làm đổi thứ tự hoặc số lần xuất hiện.

### 12.1. Bag semantics

SQL mặc định thường giữ duplicate trừ khi DISTINCT được yêu cầu. So sánh kết quả bằng Set sẽ bỏ qua multiplicity và có thể che lỗi.

### 12.2. ORDER BY và stable ordering

Nếu query có ORDER BY, optimizer phải giữ thứ tự theo khóa và quy tắc tie. Nếu chỉ sắp xếp theo một field có nhiều giá trị bằng nhau, thứ tự giữa các hàng hòa có thể không được xác định; test nên chỉ yêu cầu điều hợp đồng bảo đảm.

### 12.3. LIMIT và TOP-N

Đổi vị trí sort, distinct, filter và limit thường làm thay đổi kết quả. Tạo fixture có duplicate, tie và phần tử ở ranh giới N.

### 12.4. Parallel execution

Kết quả có thể cùng tập phần tử nhưng thứ tự phát khác. Xác định API có cam kết encounter order hay không trước khi chuẩn hóa output để so sánh.

## 13. Thời gian và tính không xác định

Biểu thức phụ thuộc thời gian hiện tại, random, sequence hoặc trạng thái bên ngoài không thể luôn được xem là thuần.

### 13.1. Clock phải được cố định trong test

Thay vì gọi now() trong nhiều node, truyền một evaluatedAt cố định vào cả hai phiên bản. Nếu optimizer gộp hoặc hoãn evaluation, hai chương trình vẫn nhìn cùng thời điểm.

### 13.2. Time zone và daylight saving

Viết lại biểu thức ngày giờ cần test:

- UTC và offset;
- timezone có daylight saving;
- thời điểm chuyển ngày;
- khoảng thời gian nửa mở;
- precision timestamp;
- event đến trễ.

### 13.3. Random và sequence

Nếu biểu thức gọi random hoặc sequence, đổi số lần đánh giá sẽ đổi kết quả. Optimizer cần đánh dấu function volatility và không gộp/reorder chúng nếu semantics yêu cầu giữ số lần gọi.

### 13.4. Snapshot consistency

Hai nhánh differential test phải đọc cùng snapshot dữ liệu. Nếu dữ liệu thay đổi giữa hai lần chạy, khác biệt có thể do input chứ không phải optimizer.

## 14. Side effects và exception

Một optimizer pass thường dễ chứng minh hơn khi chỉ biến đổi biểu thức thuần. Với side effect, phải định nghĩa rõ thứ tự và số lần thực thi.

### 14.1. Không gộp hàm có side effect

~~~text
auditAndCheck(order) AND isEligible(order)
~~~

Nếu auditAndCheck bị loại bỏ do short-circuit hoặc được gọi số lần khác sau tối ưu, hành vi thay đổi. Hãy tách audit thành effect step sau khi quyết định được tạo.

### 14.2. Exception timing

Constant folding có thể chuyển lỗi từ runtime sang compile time. Predicate pushdown có thể khiến expression được đánh giá trên hàng mà trước đây không đi tới expression đó. Hãy xác định hợp đồng về exception và chỉ áp dụng rewrite khi hành vi lỗi tương thích.

### 14.3. Idempotency không thay thế equivalence

Một effect idempotent có thể an toàn khi retry, nhưng việc chạy nó nhiều lần vẫn có thể tạo log, chi phí hoặc audit event khác. Kiểm thử cần xác nhận cả output lẫn effect count khi hợp đồng yêu cầu.

## 15. Kiểm thử rewrite trên AST/IR

Nếu optimizer làm việc trên AST hoặc intermediate representation, có thể tạo test ở ba tầng.

### 15.1. Unit test cho từng rewrite rule

Đưa AST trước vào pass và xác nhận AST sau có hình dạng mong muốn:

~~~text
AND(x, TRUE)  -> x
OR(x, FALSE)  -> x
~~~

Test này kiểm tra pass có thực hiện rewrite hay không; nó chưa chứng minh rewrite đúng trên mọi input.

### 15.2. Semantic test

Đánh giá AST gốc và AST mới trên cùng generator dữ liệu, so sánh Obs. Đây mới là kiểm thử tương đương.

### 15.3. Negative applicability test

Đưa AST có volatile function, nullable field hoặc unsupported operator vào pass. Xác nhận optimizer không áp dụng rewrite không an toàn hoặc phát diagnostic phù hợp.

### 15.4. Idempotence của optimizer

Nhiều optimizer kỳ vọng chạy lại pass không tiếp tục thay đổi AST:

\[
T(T(P)) = T(P)
\]

Đây là property hữu ích nhưng không phải mọi pass đều bắt buộc idempotent riêng lẻ. Nếu pass có nhiều phase hoặc canonicalization lặp, hãy định nghĩa điểm dừng và test convergence thay vì giả định.

## 16. Kiểm thử nhiều optimizer pass

Một chương trình có thể đi qua chuỗi pass:

~~~text
Parse
  -> Type check
  -> Constant fold
  -> Predicate simplify
  -> Pushdown
  -> Join reorder
  -> Code generation
~~~

Mỗi pass có thể đúng riêng nhưng tổ hợp lại sai nếu pass sau hiểu sai metadata hoặc pass trước bỏ mất thông tin cần thiết.

### 16.1. Kiểm thử sau từng pass

Với pipeline debug, lưu IR sau mỗi pass và kiểm tra invariant:

- AST well-formed;
- type checking vẫn pass;
- không có reference tới field đã bị loại;
- effect/volatility metadata còn nguyên;
- source span hoặc lineage đủ để diagnostic.

### 16.2. Kiểm thử end-to-end

Chạy source ban đầu qua pipeline tối ưu đầy đủ và so sánh với reference interpreter. Điều này phát hiện lỗi tương tác giữa các pass.

### 16.3. Pass ordering

Một số pass cần chạy sau pass khác. Ví dụ type inference có thể cần hoàn tất trước rewrite phụ thuộc kiểu. Ghi rõ dependency và test thứ tự orchestration; không dựa vào thứ tự đăng ký tình cờ.

### 16.4. Randomize pass order khi hợp đồng cho phép

Nếu hai pass được tuyên bố độc lập, thử nhiều thứ tự áp dụng để phát hiện dependency ẩn. Chỉ làm vậy với các pass có điều kiện tương thích rõ; không randomize các pass có thứ tự bắt buộc.

## 17. Kiểm thử constraint solver

Trong constraint programming, một rewrite có thể giữ nguyên tập nghiệm nhưng làm thay đổi đường tìm kiếm.

### 17.1. Solution-set equivalence

Với miền hữu hạn nhỏ, liệt kê toàn bộ assignment và kiểm tra:

\[
Solutions(C) = Solutions(T(C))
\]

Đây là oracle mạnh cho rewrite constraint.

### 17.2. Chỉ so sánh một nghiệm là chưa đủ

Hai constraint có thể có cùng tập nghiệm nhưng solver trả về hai nghiệm khác nhau do heuristic. Nếu hợp đồng chỉ yêu cầu một nghiệm hợp lệ, điều đó có thể chấp nhận. Nếu cần nghiệm tối ưu hoặc tie-breaker ổn định, phải kiểm tra objective và selected solution.

### 17.3. Timeout và khả năng giải

Reordering constraint có thể giữ nguyên nghiệm nhưng làm solver chậm hơn đáng kể hoặc vượt timeout. Correctness và performance cần hai nhóm test riêng:

- tính đúng của tập nghiệm;
- thời gian, memory và trạng thái solved/unsolved theo giới hạn.

### 17.4. Unsat core và diagnostic

Nếu solver trả về lý do mâu thuẫn, rewrite có thể làm thay đổi cách giải thích hoặc tập constraint được nêu. Nếu unsat core là API được công bố, cần kiểm tra semantics/độ ổn định của diagnostic theo hợp đồng.

## 18. Test SQL và Java Stream bằng cùng một bộ dữ liệu

Một module có thể có nhiều backend cho cùng specification. Hãy tạo fixture chuẩn rồi chạy qua các backend.

~~~text
Specification
   |
   +--> SQL compiler --> Database result
   |
   +--> Java evaluator --> In-memory result
   |
   +--> Stream pipeline --> Stream result
~~~

### 18.1. Chuẩn hóa kiểu dữ liệu

Trước khi so sánh, xác định mapping giữa SQL DECIMAL, Java BigDecimal, timestamp, NULL và enum. Không ép tất cả về String vì có thể che lỗi kiểu hoặc precision.

### 18.2. So sánh duplicate và ordering

Chuẩn hóa theo bag nếu không có ORDER BY; giữ sequence nếu API có encounter order; so sánh key và value nếu output là record.

### 18.3. Chạy test trên database thật hoặc tương thích

Mock database không kiểm tra được query planner, NULL semantics, collation và dialect. Các test integration quan trọng nên chạy trên phiên bản database được hỗ trợ.

### 18.4. Không giả định SQL và Java có cùng semantics mặc định

Java Boolean không có UNKNOWN giống SQL. String comparison, timezone và numeric overflow cũng khác. Nếu muốn nhiều backend cùng thực hiện một specification, phải định nghĩa semantics trung lập và viết adapter nhất quán.

## 19. Test hiệu năng và phát hiện regression

Sau khi correctness pass, đo hiệu năng trên dữ liệu đại diện.

Các chỉ số có thể theo dõi:

- wall-clock latency;
- throughput;
- CPU time;
- memory peak;
- số lần đọc/ghi;
- số hàng trung gian;
- query plan và index usage;
- state size và checkpoint duration;
- compilation/optimization time.

### 19.1. Benchmark không chứng minh correctness

Một benchmark nhanh hơn không chứng minh kết quả đúng. Luôn chạy equivalence suite trước benchmark.

### 19.2. Dữ liệu benchmark phải đại diện

Bao gồm phân bố skew, cardinality, duplicate, NULL, kích thước payload, cache warm/cold và concurrency phù hợp. Query planner có thể chọn plan khác khi statistics thay đổi.

### 19.3. Dùng ngưỡng regression có kiểm soát

Không fail build vì dao động nhỏ của wall-clock trên runner dùng chung. Dùng benchmark ổn định, lặp nhiều lần, ngưỡng có căn cứ và theo dõi xu hướng.

## 20. Regression corpus và tái hiện lỗi

Mỗi lỗi optimizer tìm được nên trở thành fixture lâu dài.

Một regression case nên lưu:

- source query hoặc DSL;
- schema và metadata liên quan;
- input data nhỏ nhất tái hiện lỗi;
- optimizer pass và cấu hình;
- expected output hoặc invariant;
- random seed nếu sinh từ property test;
- engine/database version nếu ảnh hưởng semantics.

### 20.1. Giảm test thất bại thành ví dụ nhỏ

Khi property test phát hiện mismatch, dùng shrinking để giảm số bảng, hàng, field và node AST. Một case nhỏ giúp người review thấy rõ phép biến đổi sai.

### 20.2. Giữ test ở đúng tầng

Nếu lỗi do rewrite Boolean, thêm unit/semantic test cho pass đó. Nếu lỗi chỉ xuất hiện khi nhiều pass kết hợp, giữ thêm end-to-end regression test. Không chỉ thêm một fixture khổng lồ ở tầng integration.

### 20.3. Không xóa regression fixture chỉ vì pass đã sửa

Fixture là bằng chứng cho bug đã xảy ra. Chỉ loại bỏ khi semantics thay đổi có chủ đích và test được thay bằng hợp đồng mới rõ ràng.

## 21. Đưa kiểm thử vào optimizer pipeline

Một regression gate có thể chạy theo nhiều tầng:

1. Unit tests cho lexer/parser/AST và từng rewrite.
2. Property tests trên generator có seed cố định trong CI.
3. Differential tests với reference evaluator.
4. Integration tests trên backend thực tế.
5. Stress tests cho giới hạn tài nguyên và state.
6. Benchmarks sau khi correctness pass.

### 21.1. Gate theo rủi ro của pass

Pass thay đổi arithmetic, NULL hoặc join semantics cần test dày hơn pass chỉ đổi tên node. Pass mới có thể được bật sau feature flag, chạy shadow mode và so sánh kết quả trước khi trở thành mặc định.

### 21.2. Shadow execution

Trong shadow mode, hệ thống chạy cả đường cũ và đường tối ưu trên cùng snapshot nhưng chỉ dùng một kết quả để phục vụ người dùng. Kết quả còn lại dùng đối chiếu và ghi mismatch. Không chạy shadow cho pipeline có side effect không thể nhân đôi an toàn.

### 21.3. Canary và rollback

Khi triển khai optimizer mới, bật cho một tỷ lệ workload nhỏ, theo dõi mismatch, lỗi, latency và resource. Nếu vi phạm invariant, tắt pass hoặc rollback phiên bản.

## 22. Những lỗi kiểm thử thường gặp

- **Chỉ test AST output:** cấu trúc đúng kỳ vọng không chứng minh semantics tương đương.
- **Chỉ test vài fixture happy path:** bỏ sót NULL, duplicate, overflow và dữ liệu biên.
- **Dùng cùng implementation làm oracle:** hai bên có thể cùng mắc một lỗi.
- **So sánh Set khi duplicate có ý nghĩa:** che lỗi mất hoặc nhân đôi hàng.
- **Bỏ qua thứ tự output:** làm sai hợp đồng stream ordered.
- **Áp dụng Boolean laws cho SQL mà không xét UNKNOWN:** rewrite sai với NULL.
- **Bỏ qua function volatility:** gộp hoặc reorder hàm phụ thuộc clock/random.
- **Không cố định snapshot:** differential mismatch do dữ liệu thay đổi giữa hai lần chạy.
- **Dùng epsilon tùy tiện:** che sai lệch số học thực sự.
- **Coi cùng tập nghiệm là cùng nghiệm được chọn:** bỏ qua objective và tie-breaker.
- **Chỉ benchmark sau tối ưu:** không kiểm tra correctness trước.
- **Không lưu seed và minimized input:** lỗi khó tái hiện.
- **Chạy shadow có side effect:** nhân đôi ghi dữ liệu hoặc publish event.
- **Không kiểm thử tổ hợp pass:** từng pass đúng riêng nhưng chuỗi pass sai.

## 23. Quy trình kiểm thử một optimizer pass

Khi thêm hoặc sửa pass, thực hiện:

1. Viết mô tả rewrite trước/sau và điều kiện áp dụng.
2. Xác định observable semantics phải bảo toàn.
3. Ghi assumptions về schema, type, NULL, ordering, volatility và context.
4. Viết unit test xác nhận rewrite shape.
5. Viết negative test xác nhận pass từ chối trường hợp không an toàn.
6. Tạo reference evaluator hoặc oracle độc lập.
7. Sinh dữ liệu bằng property-based tests và kiểm tra differential equivalence.
8. Thêm metamorphic properties phù hợp với semantics.
9. Chạy regression corpus và end-to-end pipeline.
10. Đo performance riêng sau khi correctness pass.
11. Ghi seed, input tối thiểu và phiên bản engine cho mọi mismatch.
12. Chỉ bật pass khi các gate cần thiết đều đạt.

~~~mermaid
flowchart TD
    A["Optimizer rewrite rule"] --> B["State assumptions and contract"]
    B --> C["Unit test: expected rewrite"]
    C --> D["Negative applicability tests"]
    D --> E["Reference vs optimized execution"]
    E --> F["Property / differential / metamorphic tests"]
    F --> G["Regression and integration suite"]
    G --> H{"Equivalent?"}
    H -->|"No"| I["Minimize case and fix pass"]
    I --> C
    H -->|"Yes"| J["Benchmark performance"]
    J --> K["Canary / release gate"]
~~~

## 24. Bài tập tự kiểm tra

### Bài 1: Chọn mức tương đương

Một optimizer đổi thứ tự output nhưng giữ nguyên mọi hàng. Trường hợp nào pass? Trường hợp nào fail? Hãy phân biệt SQL không ORDER BY với Java Stream có encounter order.

### Bài 2: Oracle độc lập

Thiết kế reference evaluator cho DSL có AND, OR, NOT và comparison. Làm thế nào để tránh evaluator dùng chung chính helper đang được optimizer thay đổi?

### Bài 3: NULL semantics

Kiểm tra luật NOT (p OR q) = NOT p AND NOT q với p, q nhận TRUE, FALSE và UNKNOWN. Viết truth table cần dùng.

### Bài 4: Predicate pushdown

Một query có outer join và filter ở WHERE. Hãy tạo fixture có hàng không match ở phía phải và giải thích vì sao đẩy predicate vào ON/WHERE có thể thay đổi kết quả.

### Bài 5: Floating point

Tạo ba số khiến (a + b) + c khác a + (b + c). Nêu vì sao optimizer cần quy tắc riêng cho floating point.

### Bài 6: Property-based testing

Thiết kế generator cho Order có NULL, duplicate, total âm/0/dương và item list rỗng. Property nào dùng để so sánh filter trước và sau tối ưu?

### Bài 7: Constraint solver

Hai constraint có cùng tập nghiệm nhưng solver trả hai nghiệm khác nhau. Khi nào đây là pass, khi nào là fail? Xét objective và tie-breaker.

### Bài 8: Side effects

Một pass gộp hai lần gọi auditAndCheck. Hãy nêu điều kiện để rewrite an toàn và thiết kế negative test khi hàm không thuần.

### Bài 9: Regression gate

Đề xuất các tầng test cần chạy trước khi bật một join-reordering pass mới trong production. Giải thích vai trò của differential test, integration test và benchmark.

## 25. Ghi nhớ

Kiểm thử biến đổi tương đương phải xác định rõ semantics nào cần được bảo toàn: giá trị, tập hoặc thứ tự kết quả, lỗi, thời gian và side effects. AST sau rewrite có hình dạng đẹp hoặc benchmark nhanh hơn không đủ chứng minh optimizer đúng. Hãy dùng reference implementation độc lập, differential testing, property-based testing, metamorphic relations và regression corpus để kiểm tra trên cả miền dữ liệu bình thường lẫn các trường hợp biên.

Mỗi rewrite cần nêu điều kiện áp dụng và assumptions có thể kiểm tra. Đặc biệt chú ý SQL NULL, duplicate, ordering, numeric precision, overflow, function volatility, event time và stateful operations. Với constraint solver, phân biệt tập nghiệm với nghiệm được chọn; với pipeline có side effect, kiểm tra cả số lần và thứ tự hiệu ứng. Chỉ đo hiệu năng và bật optimizer sau khi các kiểm thử correctness phù hợp đã đạt.
