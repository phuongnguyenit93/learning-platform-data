# Tính kết hợp, giao hoán và các điều kiện cần kiểm tra

Khi ghép nhiều đặc tả khai báo, ta thường muốn thay đổi cách nhóm hoặc thứ tự ghép mà vẫn giữ nguyên ý nghĩa. Chẳng hạn, một điều kiện lọc có thể được viết thành nhiều điều kiện nhỏ; một tập constraint có thể được xây dựng từ nhiều module; cấu hình có thể được hợp nhất từ mặc định, môi trường và dòng lệnh; một pipeline có thể được chia thành các bước trung gian.

Những phép ghép này không tự động có cùng tính chất. Một phép toán có thể **kết hợp** nhưng không **giao hoán**. Một phép toán khác có thể vừa kết hợp vừa giao hoán. Có phép ghép chỉ đúng khi các đặc tả cùng miền, cùng schema hoặc thỏa một điều kiện tương thích. Và ngay cả khi kết quả toán học không đổi, thứ tự đánh giá, exception, tác dụng phụ, hiệu năng hoặc diagnostic vẫn có thể thay đổi.

Trong lập trình khai báo, các tính chất đại số giúp ta biết khi nào có thể chia nhỏ, nhóm lại, hợp nhất hoặc tối ưu một đặc tả. Chúng cũng giúp kiểm tra liệu một engine có thể đổi thứ tự đánh giá hay chạy các phần độc lập song song mà vẫn bảo toàn semantics hay không.

Điểm cốt lõi: **tính kết hợp và giao hoán là thuộc tính của một toán tử cùng ngữ nghĩa cụ thể, không phải thuộc tính mặc định của mọi đặc tả.**

## 1. Hợp thành đặc tả là gì?

Một đặc tả mô tả điều kiện, kết quả, quan hệ hoặc trạng thái mong muốn. Hợp thành đặc tả là cách kết hợp nhiều mô tả thành một mô tả lớn hơn.

Ví dụ, một đơn hàng hợp lệ khi:

- Có ít nhất một dòng hàng.
- Mọi số lượng đều lớn hơn 0.
- Tổng tiền lớn hơn 0.
- Khách hàng được phép đặt hàng.

Ta có thể biểu diễn mỗi điều kiện bằng một predicate rồi ghép chúng bằng phép AND:

~~~java
Predicate<Order> hasLines =
    order -> !order.lines().isEmpty();

Predicate<Order> positiveQuantities =
    order -> order.lines().stream()
        .allMatch(line -> line.quantity() > 0);

Predicate<Order> positiveTotal =
    order -> order.total().isPositive();

Predicate<Order> validOrder =
    hasLines
        .and(positiveQuantities)
        .and(positiveTotal);
~~~

Mỗi predicate là một đặc tả nhỏ. Predicate ghép là đặc tả lớn hơn.

Trong các lĩnh vực khác, hợp thành có hình thức khác:

| Lĩnh vực | Đặc tả nhỏ | Phép hợp thành thường gặp |
|---|---|---|
| Logic | Mệnh đề hoặc điều kiện | AND, OR, implication |
| SQL | Predicate, subquery, relation | AND, UNION, JOIN, projection |
| Java Stream | Function, Predicate, stage | map, filter, flatMap, reduce |
| Constraint solving | Constraint trên biến | Conjunction hoặc constraint set |
| Cấu hình | Giá trị mặc định, override | Merge theo precedence |
| Desired state | Resource hoặc policy | Apply, merge, overlay, reconciliation |
| DSL | Expression hoặc rule | Composition operator do DSL định nghĩa |

Muốn biết phép ghép có thể đổi nhóm hoặc đổi thứ tự hay không, trước tiên phải xác định chính xác toán tử đang dùng.

## 2. Tính kết hợp (associativity)

Một phép toán hai ngôi \(\circ\) có tính kết hợp nếu với mọi giá trị phù hợp \(a\), \(b\), \(c\):

\[
(a \circ b) \circ c = a \circ (b \circ c)
\]

Nói cách khác, thay đổi vị trí dấu ngoặc không làm thay đổi kết quả.

Ví dụ phép cộng số nguyên có tính kết hợp:

\[
(2 + 3) + 4 = 2 + (3 + 4) = 9
\]

Điều này cho phép chia một tập dữ liệu thành các nhóm, tính kết quả từng nhóm rồi kết hợp kết quả nhóm.

### 2.1. Vì sao tính kết hợp hữu ích?

Một engine có thể tận dụng tính kết hợp để:

- Chia dữ liệu thành các partition.
- Tính từng phần độc lập.
- Kết hợp kết quả theo cây.
- Giảm độ sâu hoặc tăng khả năng song song.
- Thay đổi cách nhóm phép tính mà không đổi semantics.

Ví dụ tổng hợp doanh thu:

~~~text
             sum
           /     \
        sum       sum
       /  \       /  \
      A    B     C    D
~~~

Nếu phép gộp là phép cộng trên miền số và không có vấn đề tràn số hoặc sai số đáng kể, engine có thể tính tổng các nhóm rồi cộng kết quả nhóm.

Tuy nhiên, khả năng kết hợp phụ thuộc kiểu số và semantics thực tế. Phép cộng số nguyên Java có độ rộng cố định sẽ wrap khi overflow; theo số học modulo ở cùng độ rộng, phép cộng vẫn kết hợp và giao hoán, nhưng kết quả có thể khác ý nghĩa số học không giới hạn mà nghiệp vụ mong muốn. Nếu dùng checked hoặc saturating arithmetic, cần xét luật riêng của phép toán đó. Phép cộng floating point có sai số làm tròn nên thay đổi cách nhóm có thể tạo ra kết quả khác nhau. Không thể chỉ dựa vào ký hiệu toán học mà bỏ qua biểu diễn máy.

### 2.2. Hàm hợp thành có tính kết hợp

Với các hàm có miền và đối miền tương thích, phép hợp thành hàm có tính kết hợp:

\[
(f \circ g) \circ h = f \circ (g \circ h)
\]

Trong đó \(f \circ g\) nghĩa là chạy \(g\) trước, sau đó đưa kết quả cho \(f\).

Ví dụ:

- parse: String → Integer.
- doubleValue: Integer → Integer.
- format: Integer → String.

Ta có thể nhóm:

\[
format \circ (doubleValue \circ parse)
\]

hoặc:

\[
(format \circ doubleValue) \circ parse
\]

Cả hai mô tả cùng chuỗi biến đổi: parse, nhân đôi, rồi format.

Java:

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> doubleValue = value -> value * 2;
Function<Integer, String> format = value -> value.toString();

Function<String, String> first =
    parse.andThen(doubleValue).andThen(format);

Function<String, String> second =
    parse.andThen(doubleValue.andThen(format));
~~~

Với các function thuần, cả hai biểu thức cho cùng kết quả trên cùng input hợp lệ.

### 2.3. Kết hợp không có nghĩa là giao hoán

Từ tính kết hợp không thể suy ra tính giao hoán. Function composition thường kết hợp nhưng không giao hoán.

Ví dụ:

~~~java
Function<Integer, Integer> addOne = value -> value + 1;
Function<Integer, Integer> doubleIt = value -> value * 2;

int left = addOne.andThen(doubleIt).apply(3); // 8
int right = doubleIt.andThen(addOne).apply(3); // 7
~~~

Thứ tự biến đổi tạo ra kết quả khác nhau. Vì vậy, engine có thể thay đổi cách đặt ngoặc khi phép hợp thành kết hợp, nhưng không được tùy tiện đảo thứ tự các hàm.

## 3. Tính giao hoán (commutativity)

Một phép toán \(\circ\) có tính giao hoán nếu:

\[
a \circ b = b \circ a
\]

Nghĩa là đổi vị trí hai toán hạng không làm thay đổi kết quả.

Ví dụ phép cộng và phép nhân số thực lý tưởng có tính giao hoán:

\[
3 + 5 = 5 + 3
\]

\[
3 \times 5 = 5 \times 3
\]

Trong đặc tả khai báo, giao hoán có thể cho phép engine đổi thứ tự các điều kiện hoặc kết hợp các phần độc lập mà vẫn giữ kết quả.

### 3.1. AND logic có tính giao hoán

Với logic Boolean:

\[
P \land Q = Q \land P
\]

Ví dụ:

- P: đơn hàng có ít nhất một dòng.
- Q: tổng tiền lớn hơn 0.

Về giá trị chân lý, kiểm tra P rồi Q hay Q rồi P đều xác định cùng tập đơn hàng hợp lệ, miễn hai predicate được đánh giá thuần và toàn phần.

### 3.2. OR logic có tính giao hoán

Tương tự:

\[
P \lor Q = Q \lor P
\]

Ví dụ một request được chấp nhận nếu người dùng là quản lý hoặc là chủ sở hữu tài nguyên. Đổi thứ tự hai điều kiện không đổi kết quả Boolean.

### 3.3. Phép nối chuỗi không giao hoán

Nối chuỗi thường không giao hoán:

~~~java
String first = "declarative" + " programming";
String second = " programming" + "declarative";
~~~

Hai kết quả khác nhau. Tuy vậy, nối chuỗi theo thứ tự có tính kết hợp về nội dung:

\[
("a" + "b") + "c" = "a" + ("b" + "c")
\]

Do đó, phép ghép danh sách hoặc chuỗi có thể được nhóm lại nhưng không thể tùy ý đổi thứ tự phần tử.

## 4. Tính đồng nhất và tính lũy đẳng cũng cần được xét

Ngoài kết hợp và giao hoán, hai thuộc tính thường hữu ích khi hợp thành đặc tả là identity và idempotence.

### 4.1. Phần tử đồng nhất (identity)

Một phần tử \(e\) là identity của phép toán nếu:

\[
e \circ a = a \circ e = a
\]

Ví dụ:

- 0 là identity của phép cộng.
- 1 là identity của phép nhân.
- Hàm identity trả lại đầu vào khi hợp thành hàm.
- Predicate luôn đúng là identity của phép AND.
- Tập rỗng là identity của phép hợp tập hợp.

Identity giúp xử lý trường hợp không có đặc tả con hoặc tập dữ liệu rỗng mà không cần nhánh đặc biệt.

### 4.2. Tính lũy đẳng (idempotence)

Một phép toán hoặc phép áp dụng có tính lũy đẳng nếu:

\[
a \circ a = a
\]

Ví dụ:

- Hợp tập hợp với chính nó không thay đổi tập hợp.
- Predicate P AND P có cùng giá trị với P.
- Gán trạng thái mong muốn giống hệt trạng thái hiện tại không làm thay đổi kết quả trạng thái cuối.

Tính lũy đẳng đặc biệt hữu ích trong hệ thống retry hoặc reconciliation. Nếu cùng một yêu cầu được áp dụng nhiều lần mà kết quả cuối không đổi, hệ thống dễ phục hồi sau lỗi.

Nhưng cần phân biệt idempotence của **trạng thái cuối** với số lần tác dụng phụ được thực hiện. Một lệnh đặt desired state hai lần có thể tạo cùng trạng thái nhưng vẫn phát hai notification nếu implementation không được thiết kế idempotent.

## 5. Một phép hợp thành có thể có thuộc tính nào?

| Phép toán | Kết hợp? | Giao hoán? | Lũy đẳng? |
|---|---:|---:|---:|
| AND Boolean | Có | Có | Có |
| OR Boolean | Có | Có | Có |
| Cộng số nguyên toán học | Có | Có | Không nói chung |
| Nối chuỗi | Có | Không | Không nói chung |
| Hợp tập hợp | Có | Có | Có |
| Nối danh sách | Có | Không | Không nói chung |
| Function composition | Có | Không nói chung | Không nói chung |
| Right-biased map merge | Có với quy tắc merge nhất quán | Không | Có với cùng map |
| Thay thế cấu hình theo precedence | Phụ thuộc quy tắc | Thường không | Phụ thuộc semantics |

Bảng là mô tả theo các định nghĩa phổ biến. Với kiểu dữ liệu thực tế, cần kiểm tra overflow, equality, null, exception, side effect và quy tắc merge cụ thể.

## 6. Predicate composition trong Java

Predicate<T> mô tả một điều kiện nhận T và trả về boolean. Java cung cấp các phép ghép and, or và negate.

~~~java
Predicate<Order> hasLines =
    order -> !order.lines().isEmpty();

Predicate<Order> totalIsPositive =
    order -> order.total().isPositive();

Predicate<Order> isValid =
    hasLines.and(totalIsPositive);
~~~

Về logic, hai predicate được kết hợp bằng AND.

### 6.1. Khi nào có thể đổi thứ tự predicate?

Nếu cả hai predicate:

- Thuần (không thay đổi trạng thái bên ngoài).
- Xác định (cùng input luôn cho cùng kết quả).
- Toàn phần (không ném exception với input trong miền đã quy định).
- Không phụ thuộc thời gian hoặc dữ liệu biến đổi.

thì:

~~~java
Predicate<Order> first = hasLines.and(totalIsPositive);
Predicate<Order> second = totalIsPositive.and(hasLines);
~~~

có cùng kết quả Boolean trên cùng order.

Đây là cơ sở để tối ưu thứ tự điều kiện nếu engine có thể chứng minh các điều kiện an toàn.

### 6.2. Short-circuit làm thứ tự đánh giá quan trọng

Predicate.and đánh giá điều kiện bên trái trước. Nếu điều kiện trái là false, điều kiện phải không được gọi.

Giả sử:

~~~java
Predicate<Order> hasCustomer =
    order -> order.customer() != null;

Predicate<Order> customerCanBuy =
    order -> order.customer().canBuy();

Predicate<Order> valid =
    hasCustomer.and(customerCanBuy);
~~~

Đảo thứ tự có thể gây NullPointerException nếu customer là null:

~~~java
Predicate<Order> unsafe =
    customerCanBuy.and(hasCustomer);
~~~

Hai biểu thức không còn tương đương trên toàn bộ miền input vì một predicate không toàn phần. Điều kiện đầu tiên trong biểu thức gốc bảo vệ điều kiện thứ hai.

### 6.3. Side effect cũng làm thay đổi semantics

Nếu predicate ghi log, tăng counter, gọi API hoặc thay đổi state, đổi thứ tự có thể thay đổi số lần và thứ tự tác dụng phụ.

Khi đó, chỉ so sánh giá trị Boolean là chưa đủ. Cần xét toàn bộ observable behavior: kết quả, exception, log, request, mutation và thời gian.

### 6.4. Chi phí đánh giá có thể khác nhau

Ngay cả khi hai predicate thuần và toàn phần, thứ tự có thể ảnh hưởng hiệu năng vì short-circuit.

Ví dụ, một điều kiện rẻ loại bỏ phần lớn input nên đặt trước một điều kiện đắt có thể giảm số lần tính toán. Nhưng tối ưu này chỉ an toàn khi thứ tự không làm thay đổi semantics.

## 7. SQL: tính chất đại số của truy vấn có điều kiện

SQL dựa trên quan hệ và logic, nhưng kết quả truy vấn còn chịu ảnh hưởng của bag semantics, NULL, ordering và các toán tử như LIMIT.

### 7.1. AND trong WHERE

Hai predicate:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID'
  AND total > 0;
~~~

và:

~~~sql
SELECT *
FROM orders
WHERE total > 0
  AND status = 'PAID';
~~~

có cùng điều kiện lọc theo logic SQL ba giá trị (TRUE, FALSE, UNKNOWN). Về mặt kết quả tập hàng được giữ lại, AND có tính giao hoán.

Database optimizer có thể chọn thứ tự thực thi điều kiện khác với thứ tự viết trong source.

Không nên dựa vào thứ tự văn bản trong WHERE để bảo đảm một biểu thức nguy hiểm chỉ được gọi sau một điều kiện bảo vệ. SQL engine có thể tối ưu và đánh giá biểu thức theo cách khác. Hãy dùng biểu thức an toàn, phép chuyển đổi có kiểm tra hoặc cấu trúc truy vấn phù hợp với hệ quản trị.

### 7.2. Phép chọn quan hệ có thể kết hợp và giao hoán

Trong relational algebra, phép chọn \(\sigma_P\) lọc các hàng thỏa P. Với các predicate thuần:

\[
\sigma_P(\sigma_Q(R)) = \sigma_Q(\sigma_P(R))
\]

và:

\[
\sigma_P(\sigma_Q(R)) = \sigma_{P \land Q}(R)
\]

Do đó, hai phép lọc có thể gộp hoặc đổi thứ tự theo semantics quan hệ.

Đây là một trong những cơ sở để query optimizer đẩy điều kiện lọc xuống gần nguồn dữ liệu (predicate pushdown).

### 7.3. LIMIT và ORDER BY làm phép biến đổi nhạy cảm

Không thể tùy ý đổi thứ tự mọi toán tử SQL.

Ví dụ:

~~~sql
SELECT *
FROM orders
ORDER BY created_at DESC
LIMIT 10;
~~~

khác với việc lấy 10 hàng tùy ý trước rồi mới sắp xếp. LIMIT phụ thuộc tập hàng đầu vào và thứ tự được xác định.

Tương tự, đẩy filter qua LIMIT có thể thay đổi tập kết quả. Optimizer chỉ được thực hiện phép biến đổi khi chứng minh điều kiện tương đương.

### 7.4. UNION, UNION ALL và multiplicity

UNION loại bỏ hàng trùng theo semantics của SQL; UNION ALL giữ lại multiplicity. Nếu chỉ xét bag of rows, việc đổi hai nhánh UNION ALL thường không đổi multiplicity của kết quả, nhưng thứ tự hiển thị không được bảo đảm nếu thiếu ORDER BY.

Với UNION có loại trùng, equality và NULL semantics của database có vai trò. Không nên đồng nhất kết quả quan hệ không thứ tự với một danh sách có vị trí.

## 8. Java Stream: kết hợp stage và đổi thứ tự pipeline

Stream API cho phép ghép các phép biến đổi và lọc thành pipeline.

~~~java
List<String> result = names.stream()
    .filter(name -> !name.isBlank())
    .map(String::trim)
    .map(String::toUpperCase)
    .toList();
~~~

Pipeline biểu diễn một chuỗi thao tác. Mỗi stage có semantics riêng.

### 8.1. Function mapping có thể kết hợp theo thứ tự

Hai phép map có thể được kết hợp về mặt hàm:

~~~java
Function<String, String> trim = String::trim;
Function<String, String> upper = String::toUpperCase;

Function<String, String> combined =
    trim.andThen(upper);
~~~

Pipeline map(trim).map(upper) và map(combined) có thể cho cùng kết quả nếu function thuần, toàn phần và không quan sát được khác biệt về exception hoặc side effect.

### 8.2. Hai filter có thể đổi thứ tự khi predicate thuần

~~~java
stream
    .filter(isActive)
    .filter(hasPermission)
~~~

Về tập phần tử giữ lại, hai filter tương đương với filter dùng conjunction nếu predicate thuần và toàn phần.

Tuy nhiên, thứ tự có thể ảnh hưởng:

- Số lần predicate đắt được gọi.
- Short-circuit ở từng stage.
- Exception nếu predicate không an toàn với một số giá trị.
- Side effect nếu predicate có mutation hoặc logging.
- Thứ tự xử lý khi stream có encounter order.

### 8.3. map và filter thường không giao hoán

Giả sử map chuyển đổi dữ liệu rồi filter dựa trên giá trị đã chuyển đổi. Đổi thứ tự có thể không cùng kiểu hoặc cùng kết quả.

~~~java
stream
    .map(String::trim)
    .filter(value -> !value.isEmpty())
~~~

khác với filter trên chuỗi gốc nếu chuỗi chứa khoảng trắng. Không thể đổi stage chỉ vì cả hai đều là intermediate operation.

### 8.4. Parallel stream yêu cầu phép reduce có luật hợp thành phù hợp

Một phép reduce song song thường chia dữ liệu thành các nhóm rồi gộp kết quả. Combiner phải phù hợp với accumulator và có tính chất đại số cần thiết để grouping không làm sai kết quả.

Nếu phép gộp không kết hợp, kết quả có thể phụ thuộc cách chia partition. Nếu phép gộp không giao hoán, thứ tự phần tử và encounter order cần được tôn trọng; không thể giả định engine được phép đảo thứ tự tùy ý.

Với phép cộng floating point, thay đổi cách nhóm có thể tạo sai khác do làm tròn. Với accumulator có mutation không an toàn, chạy song song có thể gây race condition.

## 9. Constraint composition: conjunction của các ràng buộc

Trong constraint solving, mỗi constraint xác định một tập nghiệm được phép. Ghép các constraint bằng AND tương ứng với giao của các tập nghiệm.

Giả sử:

- C1: tuổi từ 18 đến 65.
- C2: nhân viên có chứng chỉ.
- C3: nhân viên không trong thời gian nghỉ.

Nghiệm của C1 AND C2 AND C3 là những người thỏa cả ba.

Phép AND có tính kết hợp và giao hoán về semantics:

\[
(C_1 \land C_2) \land C_3
=
C_1 \land (C_2 \land C_3)
\]

\[
C_1 \land C_2 = C_2 \land C_1
\]

### 9.1. Constraint set có thể được chia module

~~~text
Eligibility constraints
    - age range
    - required certification

Availability constraints
    - work calendar
    - leave schedule

Resource constraints
    - capacity
    - equipment

Combined model
    = Eligibility AND Availability AND Resource
~~~

Mỗi nhóm có thể được phát triển và kiểm thử riêng, sau đó ghép thành model tổng.

### 9.2. Kết quả logic giống nhau nhưng hiệu năng solver có thể khác

Một solver có thể xử lý constraint theo thứ tự nội bộ, heuristic hoặc chiến lược propagation khác nhau. Thứ tự thêm constraint có thể ảnh hưởng:

- Thời gian tìm nghiệm.
- Số lần backtracking.
- Kích thước intermediate state.
- Diagnostic hoặc unsat core được trả về.
- Nghiệm đầu tiên tìm được khi có nhiều nghiệm.

Nếu mục tiêu chỉ là satisfiable/unsatisfiable, các thứ tự constraint tương đương về logic. Nhưng nếu yêu cầu một nghiệm cụ thể hoặc tối ưu, objective, tie-breaking và solver configuration cũng cần được xét.

### 9.3. Không nhầm kết quả chưa biết với không có nghiệm

Solver timeout hoặc trả UNKNOWN không có nghĩa constraint set vô nghiệm. Khi kết hợp các solver hoặc phân vùng model, cần giữ nguyên trạng thái kết luận: SAT, UNSAT hay UNKNOWN.

## 10. Hợp nhất cấu hình: precedence khiến giao hoán thường không đúng

Cấu hình thường được tạo từ nhiều lớp:

1. Giá trị mặc định.
2. Cấu hình của môi trường.
3. Giá trị do người triển khai cung cấp.
4. Tham số dòng lệnh hoặc override tạm thời.

Một quy tắc phổ biến là giá trị ở lớp sau ghi đè lớp trước.

~~~yaml
# defaults
service:
  replicas: 2
  logLevel: INFO
~~~

~~~yaml
# production
service:
  replicas: 5
  logLevel: WARN
~~~

Nếu merge theo quy tắc right-biased, production override defaults. Nhưng đổi thứ tự hai cấu hình sẽ cho kết quả khác.

### 10.1. Right-biased map merge

Giả sử phép merge chọn giá trị của map bên phải khi cùng key xuất hiện:

~~~text
defaults ⊕ production
~~~

Kết quả replicas là 5.

Ngược lại:

~~~text
production ⊕ defaults
~~~

Kết quả replicas là 2.

Do đó, merge có precedence không giao hoán.

### 10.2. Một số phép merge vẫn kết hợp

Với shallow right-biased map merge có quy tắc nhất quán, phần tử xuất hiện cuối cùng cho mỗi key thắng. Khi đó:

\[
(A \oplus B) \oplus C = A \oplus (B \oplus C)
\]

Vì với mỗi key, cả hai cách nhóm đều chọn giá trị từ map bên phải nhất có chứa key đó.

Nhưng tính chất này có thể không còn đúng với merge tùy biến như:

- Hợp nhất list theo vị trí.
- Xóa key bằng tombstone.
- Merge object lồng nhau theo nhiều chiến lược.
- Áp dụng default theo trạng thái null/missing.
- Thực hiện callback hoặc validation sau mỗi lần merge.

Cần kiểm tra đúng thuật toán merge của hệ thống.

### 10.3. Missing, null và empty phải có semantics rõ

Một trường bị bỏ qua, trường có giá trị null và trường có collection rỗng có thể mang ba ý nghĩa khác nhau:

- Missing: giữ giá trị mặc định.
- Null: xóa hoặc vô hiệu hóa giá trị, tùy contract.
- Empty list: đặt danh sách thành rỗng.

Nếu merge engine xử lý ba trường hợp khác nhau, kết quả hợp thành có thể phụ thuộc vào cách nhóm và thứ tự.

### 10.4. Ghi rõ precedence trong tài liệu

Một hệ thống cấu hình nên định nghĩa thứ tự ưu tiên, ví dụ:

~~~text
defaults < environment < deployment file < command line
~~~

Dấu nhỏ hơn biểu thị lớp bên phải có quyền override cao hơn. Không nên để precedence chỉ được suy ra từ thứ tự load file trong code.

## 11. Desired state: hợp thành resource và policy

Trong hệ thống desired state, nhiều manifest hoặc policy có thể được ghép để mô tả trạng thái của ứng dụng.

Ví dụ:

- Một đặc tả khai báo số replica.
- Một đặc tả khai báo image version.
- Một policy yêu cầu resource limit.
- Một policy bảo vệ không cho chạy image không được tin cậy.

Về mặt logic, các policy có thể được ghép bằng AND. Nhưng việc merge hai resource có cùng identity có thể phụ thuộc precedence và patch semantics.

### 11.1. Tách composition của policy khỏi composition của object

Policy composition:

\[
Allowed = P_1 \land P_2 \land P_3
\]

Nếu policy thuần và cùng ngữ nghĩa, thứ tự logic không ảnh hưởng kết quả.

Object merge:

~~~text
base manifest
    + environment overlay
    + deployment patch
~~~

Kết quả có thể phụ thuộc thứ tự override. Đây là một phép toán khác và không nên áp dụng luật giao hoán của AND cho nó.

### 11.2. Reconciliation có tác dụng phụ theo thời gian

Controller có thể đọc desired state, so sánh observed state rồi tạo hoặc sửa resource. Nếu cùng một desired state được áp dụng lại, trạng thái cuối có thể không đổi.

Tuy nhiên, controller có thể:

- Gọi API ngoài.
- Tạo event.
- Ghi audit.
- Retry.
- Xóa resource cũ.
- Cập nhật status hoặc timestamp.

Do đó, tính idempotent của desired-state operation cần được đánh giá cả ở trạng thái cuối và các observable side effects.

### 11.3. Thứ tự áp dụng manifest có thể quan trọng

Nếu resource B cần resource A tồn tại trước, engine phải có dependency hoặc readiness condition. Việc hai manifest cùng nằm trong một thư mục không bảo đảm thứ tự tạo tài nguyên.

Một controller tốt thường mô tả dependency và retry khi prerequisite chưa sẵn sàng, thay vì dựa vào thứ tự file tình cờ.

## 12. Các điều kiện cần kiểm tra trước khi áp dụng luật đại số

Không nên áp dụng associativity hoặc commutativity chỉ vì phép toán có tên như merge, combine, and, union hoặc reduce.

### 12.1. Cùng miền và kiểu dữ liệu

Các toán hạng có cùng kiểu hoặc cùng domain semantics không? Nếu một predicate kiểm tra Order còn predicate khác kiểm tra Customer, cần định nghĩa cách chuyển đổi hoặc kết hợp trước.

Function composition chỉ hợp lệ khi kiểu đầu ra của function trước phù hợp với kiểu đầu vào của function sau.

### 12.2. Xác định toán tử chính xác

AND, OR, union, list concatenation, right-biased merge, function composition và transaction sequence có luật khác nhau.

Không nên nói “hợp thành đặc tả có tính kết hợp” mà không chỉ rõ phép hợp thành.

### 12.3. Equality đang dùng là gì?

Hai kết quả được xem là bằng nhau theo tiêu chí nào?

- Cùng giá trị scalar?
- Cùng tập phần tử?
- Cùng thứ tự danh sách?
- Cùng multiplicity?
- Cùng cấu trúc nhưng bỏ qua metadata?
- Cùng trạng thái cuối?
- Cùng toàn bộ side effects?

Ví dụ hai truy vấn có thể trả cùng tập hàng nhưng thứ tự khác nhau. Nếu caller quan sát thứ tự, hai kết quả không tương đương.

### 12.4. Có tác dụng phụ không?

Các function hoặc predicate có:

- Ghi database?
- Gọi HTTP?
- Gửi message?
- Ghi log hoặc metric?
- Tăng counter?
- Đọc clock?
- Thay đổi mutable state?

Nếu có, đổi thứ tự hoặc chạy song song có thể thay đổi observable behavior.

### 12.5. Có toàn phần và xác định không?

Một phép toán toàn phần cho mọi input trong miền đã định. Một phép toán xác định cho cùng input và cùng context luôn cho cùng kết quả.

Nếu function có thể ném exception, timeout hoặc đọc dữ liệu thay đổi, các luật đại số cần được giới hạn theo miền hoặc điều kiện rõ ràng.

### 12.6. Có short-circuit hoặc evaluation order không?

AND/OR trong nhiều ngôn ngữ có short-circuit. Một nhánh có thể không được đánh giá nếu nhánh trước đã quyết định kết quả.

Nếu nhánh có exception hoặc side effect, thứ tự là một phần semantics.

### 12.7. Null, missing và unknown được xử lý thế nào?

SQL có UNKNOWN; cấu hình có thể phân biệt missing với null; JSON có thể thiếu field; domain object có thể chứa optional value.

Không thể áp dụng luật của Boolean hai giá trị nếu semantics thực tế có thêm trạng thái hoặc giá trị đặc biệt mà chưa chứng minh luật tương ứng.

### 12.8. Có thứ tự và multiplicity không?

Set không giữ thứ tự và loại trùng; list giữ thứ tự và có thể lặp; bag/multiset giữ số lần xuất hiện nhưng không nhất thiết giữ thứ tự.

Một phép ghép có thể giao hoán trên set nhưng không giao hoán trên list.

### 12.9. Có phụ thuộc thời gian hoặc trạng thái ngoài không?

Ví dụ:

- Đọc thời gian hiện tại.
- Kiểm tra quyền thay đổi theo session.
- Đọc tồn kho.
- Gọi API trả dữ liệu mới.
- Quan sát file đang bị tiến trình khác cập nhật.

Cùng đặc tả có thể cho kết quả khác ở hai thời điểm. Cần cố định snapshot hoặc truyền context rõ ràng nếu muốn áp dụng luật đại số.

### 12.10. Có overflow, precision hoặc rounding không?

Phép cộng số học lý tưởng có thể kết hợp và giao hoán, nhưng kiểu dữ liệu máy có giới hạn.

- Integer có thể overflow theo semantics của ngôn ngữ.
- Floating point có sai số làm tròn.
- Decimal có precision/scale và rounding policy.
- Money cần currency và quy tắc làm tròn rõ.

Tối ưu thay đổi thứ tự tính toán có thể làm kết quả khác ở mức bit hoặc đơn vị tiền nhỏ nhất.

## 13. Một ví dụ tổng hợp về điều kiện tương đương

Giả sử cần lọc các đơn hàng hợp lệ theo ba điều kiện:

- Có dòng hàng.
- Tổng tiền dương.
- Khách hàng đang hoạt động.

Ta muốn so sánh:

~~~java
Predicate<Order> a =
    hasLines.and(totalIsPositive)
        .and(customerIsActive);

Predicate<Order> b =
    hasLines.and(
        totalIsPositive.and(customerIsActive)
    );
~~~

Để kết luận hai đặc tả tương đương, cần xác nhận:

1. Cả ba predicate nhận cùng loại Order.
2. Chúng không thay đổi order hoặc dữ liệu ngoài.
3. Cùng input luôn trả cùng Boolean.
4. Chúng không ném exception ngoài miền input đã xác định.
5. Không có logging/counter/API call mà số lần gọi được quan sát.
6. Cách so sánh kết quả chỉ xét giá trị Boolean.

Nếu customerIsActive có thể dereference một customer null, cả hai biểu thức vẫn giữ cùng thứ tự đánh giá từ trái sang phải trong ví dụ trên; nhưng việc nhóm lại không tự làm điều kiện null an toàn. Nếu đổi thứ tự, có thể tạo exception.

## 14. Kiểm thử các luật đại số

Các tính chất kết hợp và giao hoán phù hợp với property-based testing: sinh nhiều bộ input và xác nhận luật đúng trên miền được chọn.

### 14.1. Test tính kết hợp

Với phép combine:

~~~java
assertEquals(
    combine(combine(a, b), c),
    combine(a, combine(b, c))
);
~~~

Test cần dùng các giá trị đại diện cho miền hợp lệ, bao gồm biên, empty, null nếu được hỗ trợ và trường hợp exception.

### 14.2. Test tính giao hoán

~~~java
assertEquals(
    combine(a, b),
    combine(b, a)
);
~~~

Nếu kết quả là list, cần quyết định so sánh list có thứ tự hay so sánh tập/multiset. Không được dùng một assertion bỏ qua thứ tự nếu thứ tự là một phần contract.

### 14.3. Test identity và idempotence

~~~java
assertEquals(a, combine(identity, a));
assertEquals(a, combine(a, identity));
assertEquals(a, combine(a, a));
~~~

Hai assertion cuối chỉ phù hợp nếu phép toán được kỳ vọng có identity hai phía và idempotence. Không phải mọi phép toán đều có cả hai.

### 14.4. Test side effects riêng

Ngoài kết quả, ghi nhận:

- Số lần gọi function.
- Thứ tự gọi.
- Exception được ném.
- Số message phát ra.
- Số lần ghi database.
- Thời gian hoặc resource được đọc.

Một phép biến đổi có cùng output nhưng gọi API hai lần thay vì một lần không nhất thiết tương đương về hành vi.

### 14.5. Test với engine thực tế

Nếu query optimizer, stream runtime, constraint solver hoặc desired-state controller có thể biến đổi đặc tả, hãy test cả kết quả và các điều kiện vận hành quan trọng trong engine thực tế.

Property test của toán tử thuần không thay thế integration test cho semantics của framework.

## 15. Khi nào engine được phép tối ưu thứ tự hoặc cách nhóm?

Engine chỉ được thay đổi cách đánh giá nếu phép biến đổi bảo toàn semantics theo contract của nó.

Một số ví dụ:

| Tối ưu | Điều kiện cần |
|---|---|
| Gộp nhiều predicate AND | Predicate có semantics tương đương, không phụ thuộc thứ tự quan sát được |
| Đổi thứ tự filter | Predicate thuần/toàn phần hoặc engine bảo đảm semantics tương đương |
| Chia reduce thành nhiều partition | Accumulator/combiner thỏa luật kết hợp và hợp đồng của API |
| Push SQL predicate xuống nguồn | Phép biến đổi quan hệ hợp lệ, giữ NULL/limit/join semantics |
| Merge constraint modules | Cùng variable/domain semantics; conjunction không bị thay đổi |
| Merge config layers | Precedence và merge strategy được giữ nguyên |
| Reconcile lại desired state | Apply an toàn, idempotency và side effects được kiểm soát |

### 15.1. Tối ưu về kết quả và tối ưu về tác dụng phụ

Một engine khai báo thường được quyền tối ưu dựa trên semantics của kết quả, không dựa trên thứ tự tình cờ của source. Nếu người viết đưa side effect vào biểu thức mà engine xem là thuần, việc tối ưu có thể làm thay đổi số lần hoặc thứ tự thực thi.

Vì vậy, không nên giấu side effect trong predicate, comparator, mapper hoặc biểu thức mà engine có thể đánh giá lại, bỏ qua hay chạy song song.

### 15.2. Hợp đồng của DSL phải nói rõ

Một DSL nên quy định:

- Toán tử composition.
- Equality và ordering semantics.
- Có cho phép side effect không.
- Short-circuit có được bảo đảm không.
- Engine được phép reorder hay parallelize không.
- Exception và unknown được xử lý thế nào.
- Cách merge default, override và conflict.
- Tính idempotent của thao tác apply.

Nếu những điều này không rõ, người dùng DSL không thể biết phép biến đổi nào an toàn.

## 16. Quy trình phân tích một phép hợp thành

1. **Xác định toán hạng.** Mỗi đặc tả đại diện cho điều kiện, tập dữ liệu, function, constraint hay resource nào?
2. **Xác định toán tử.** Ghép bằng AND, OR, function composition, union, list append hay override?
3. **Xác định miền và kiểu.** Các toán hạng có tương thích không?
4. **Định nghĩa equality.** So sánh giá trị, tập, danh sách, multiplicity, trạng thái hay toàn bộ hành vi?
5. **Kiểm tra associativity.** So sánh hai cách nhóm trên toàn miền hợp lệ.
6. **Kiểm tra commutativity.** Đổi vị trí toán hạng có giữ kết quả và semantics không?
7. **Kiểm tra identity/idempotence nếu cần.** Có phần tử rỗng hoặc apply lặp lại an toàn không?
8. **Kiểm tra purity và determinism.** Có đọc state ngoài, clock, random hoặc thực hiện side effect không?
9. **Kiểm tra evaluation semantics.** Short-circuit, exception, NULL, missing và thứ tự có ảnh hưởng không?
10. **Kiểm tra dữ liệu có cấu trúc.** Ordering, duplicates, precision và version có được giữ không?
11. **Viết property tests.** Sinh input đại diện và kiểm tra luật đại số.
12. **Xác nhận trên engine thật.** Đo kết quả, diagnostic, hiệu năng và tác dụng phụ khi tối ưu.

## 17. Nguyên tắc ghi nhớ

Tính kết hợp cho phép thay đổi cách nhóm toán hạng; tính giao hoán cho phép đổi vị trí toán hạng. Hai tính chất độc lập: function composition có thể kết hợp nhưng không giao hoán; AND logic thuần thường vừa kết hợp vừa giao hoán; merge cấu hình có precedence thường không giao hoán. Identity và idempotence bổ sung các luật hữu ích cho xử lý tập rỗng và retry.

Trong SQL, Java Stream, constraint solving, cấu hình và desired state, cần xét đúng semantics của từng toán tử. Giá trị logic có thể không đổi trong khi thứ tự đánh giá, exception, side effect, multiplicity, ordering hoặc hiệu năng thay đổi.

**Chỉ áp dụng luật đại số sau khi xác định toán tử, miền giá trị, equality và các điều kiện quan sát được.** Đây là cơ sở để chia nhỏ đặc tả, tối ưu pipeline, chạy song song và hợp nhất cấu hình mà không vô tình thay đổi hành vi chương trình.
