# Kiểm thử đặc tả qua kết quả và tính chất có thể quan sát

Trong **Declarative Programming (lập trình khai báo)**, chương trình mô tả điều kiện, quy tắc hoặc trạng thái cần đạt. SQL mô tả tập hàng cần truy vấn; Java Stream mô tả chuỗi biến đổi dữ liệu; logic/constraint mô tả các mệnh đề phải thỏa; DSL mô tả chính sách theo ngôn ngữ miền; cấu hình desired state mô tả trạng thái hệ thống cần hội tụ tới.

Vì đặc tả tập trung vào kết quả mong muốn, kiểm thử cần trả lời một câu hỏi trung tâm: **với dữ liệu và trạng thái đầu vào đã cho, kết quả quan sát được có thỏa hợp đồng đã mô tả hay không?** Kết quả có thể là tập bản ghi, giá trị tính toán, quyết định đúng/sai, trạng thái tài nguyên, event được phát hoặc invariant vẫn được giữ sau khi thực thi.

Một bài test tốt không phụ thuộc quá nhiều vào cách engine triển khai nội bộ. Database có thể đổi query plan; Stream có thể chạy tuần tự hoặc song song; controller desired state có thể retry nhiều lần. Nếu kết quả và các tính chất được công bố vẫn đúng, cách thực thi có thể thay đổi mà không làm hỏng hợp đồng.

## 1. Kiểm thử đặc tả khác với kiểm tra từng bước thực thi

Giả sử yêu cầu là: chỉ lấy khách hàng đang hoạt động, thuộc Việt Nam và đã xác minh email.

Đặc tả:

~~~text
active AND country = "VN" AND emailVerified
~~~

Test nên xác nhận tập khách hàng trả về đúng với điều kiện đó. Một test quá gắn với implementation có thể kiểm tra:

- Repository gọi method A trước method B.
- Engine dùng một index cụ thể.
- Java Stream gọi lambda đúng số lần.
- SQL có đúng một hình thức whitespace hoặc ngoặc.

Những chi tiết này chỉ cần kiểm tra khi chúng là một phần của hợp đồng hoặc yêu cầu vận hành. Phần lớn test chức năng nên tập trung vào kết quả và hành vi quan sát được.

| Điều cần xác minh | Ví dụ kết quả quan sát |
|---|---|
| Truy vấn | ID và số lượng bản ghi trả về |
| Predicate | Đối tượng có thỏa điều kiện hay không |
| Constraint | Trạng thái hợp lệ hoặc vi phạm được báo |
| Stream pipeline | Giá trị, tập phần tử hoặc thứ tự kết quả |
| DSL | Kết quả đánh giá hoặc lỗi validation |
| Desired state | Trạng thái thực tế sau reconcile |
| Tác dụng phụ | Event, command hoặc thay đổi dữ liệu được ghi nhận |

Không có nghĩa test implementation detail luôn sai. Test ở tầng compiler, query builder hoặc adapter có thể cần xác minh SQL sinh ra, node IR hoặc số lần gọi backend. Nhưng các test đó nên bổ sung cho test hành vi ở ranh giới công khai.

## 2. Xác định oracle trước khi viết test

**Test oracle** là cách xác định kết quả nào được coi là đúng. Với đặc tả khai báo, oracle thường đến từ một quy tắc nghiệp vụ độc lập với implementation.

Ví dụ, nếu kiểm thử truy vấn khách hàng đủ điều kiện, có thể tạo fixture nhỏ và tự xác định ID mong đợi:

~~~java
List<Customer> customers = List.of(
    customer(1, true, "VN", true),
    customer(2, false, "VN", true),
    customer(3, true, "US", true),
    customer(4, true, "VN", false)
);

Set<Long> expectedIds = Set.of(1L);
~~~

Sau khi chạy specification, test so sánh ID thực tế với `expectedIds`.

Oracle không nên được tạo bằng cách gọi lại đúng implementation đang kiểm thử. Nếu test tạo `expected` bằng cùng một hàm predicate rồi so sánh với kết quả của hàm đó, cùng một bug có thể xuất hiện ở cả hai phía và test vẫn xanh.

Các nguồn oracle thường dùng:

- Ví dụ nghiệp vụ đã được chuyên gia xác nhận.
- Bảng chân trị của logic.
- Invariant toán học hoặc miền dữ liệu.
- Kết quả tham chiếu của một evaluator đơn giản, độc lập.
- Contract API hoặc schema đã công bố.
- Trạng thái mong muốn được mô tả trước khi reconcile.
- Tập dữ liệu chuẩn đã được review và lưu version.

Nếu không thể xác định kết quả chính xác cho mọi input, hãy kiểm tra các tính chất mà kết quả phải thỏa thay vì tự tạo một đáp án cụ thể không có căn cứ.

## 3. Bắt đầu bằng ví dụ cụ thể và fixture nhỏ

Test theo ví dụ (example-based testing) dễ đọc, dễ debug và phù hợp để khóa các quy tắc nghiệp vụ quan trọng.

Với specification khách hàng:

~~~java
Specification<Customer> eligible =
    isActive()
        .and(countryIs("VN"))
        .and(emailVerified());

List<Customer> result = repository.findAll(eligible);

assertThat(result)
    .extracting(Customer::id)
    .containsExactly(1L);
~~~

Fixture nên chứa:

- Một khách hàng thỏa mọi điều kiện.
- Một khách hàng inactive.
- Một khách hàng thuộc quốc gia khác.
- Một khách hàng chưa xác minh email.
- Một khách hàng có field nullable nếu miền dữ liệu cho phép.
- Các trường hợp biên như giá trị rỗng hoặc danh sách filter rỗng.

Không cần tạo fixture quá lớn để kiểm tra logic cơ bản. Một tập nhỏ có chủ đích giúp người đọc hiểu vì sao từng bản ghi được chọn hoặc bị loại.

### Arrange, Act, Assert

Một test dễ đọc thường có ba phần:

1. **Arrange:** tạo dữ liệu và điều kiện đầu vào.
2. **Act:** chạy đặc tả qua thành phần cần kiểm thử.
3. **Assert:** kiểm tra kết quả quan sát được.

~~~java
@Test
void returnsOnlyActiveVietnameseCustomersWithVerifiedEmail() {
    customerRepository.saveAll(List.of(
        customer(1, true, "VN", true),
        customer(2, false, "VN", true),
        customer(3, true, "US", true),
        customer(4, true, "VN", false)
    ));

    List<Customer> actual =
        customerRepository.findAll(eligibleCustomers());

    assertThat(actual)
        .extracting(Customer::id)
        .containsExactly(1L);
}
~~~

Ví dụ giả định test database được làm sạch giữa các test và helper tạo entity hợp lệ. Trong integration test, cần kiểm tra kết quả sau khi dữ liệu đã thực sự được persist và query bằng provider/database đang dùng.

## 4. Kiểm thử theo từng lớp của đặc tả

Đặc tả có thể đi qua nhiều lớp trước khi tạo ra kết quả. Nên chọn test ở đúng ranh giới:

| Lớp | Nội dung | Dạng test phù hợp |
|---|---|---|
| Input/API | Absent, null, empty, giá trị cụ thể | Unit/contract test |
| Predicate/Rule | Quy tắc đúng sai | Unit test, property test |
| Composition | AND, OR, NOT, identity | Unit và property test |
| DSL parser | Cú pháp và vị trí lỗi | Parser test |
| Semantic analyzer | Tên field, kiểu, nullability | Type-check test |
| Normalizer | Biến đổi bảo toàn semantics | Property/metamorphic test |
| Backend | SQL hoặc execution plan được sinh | Integration/differential test |
| Runtime | Kết quả trên dữ liệu thật | Integration/end-to-end test |
| Desired state controller | Hội tụ, retry và sửa drift | Reconciliation test |

Không nên chỉ kiểm tra một lớp rồi suy ra toàn pipeline đúng. Parser có thể đúng nhưng type checker sai; IR có thể đúng nhưng SQL backend xử lý NULL khác evaluator; controller có thể tính desired state đúng nhưng không xử lý được lỗi giữa chừng.

## 5. Kiểm thử tập kết quả: set, multiset và thứ tự

Trước khi so sánh kết quả truy vấn hoặc pipeline, cần xác định hợp đồng về collection.

- **Set semantics:** mỗi giá trị chỉ xuất hiện một lần, không quan tâm thứ tự.
- **Multiset/bag semantics:** số lần xuất hiện có ý nghĩa, nhưng thứ tự không có ý nghĩa.
- **Ordered sequence:** cả số lần xuất hiện lẫn vị trí đều có ý nghĩa.

SQL mặc định trả kết quả theo bag semantics. Hai hàng có cùng giá trị chiếu ra vẫn có thể xuất hiện hai lần nếu query không dùng DISTINCT. Vì vậy, so sánh như set có thể che giấu lỗi duplicate.

| Hợp đồng | Cách assert phù hợp |
|---|---|
| Không quan tâm thứ tự nhưng phải giữ duplicate | So sánh multiset hoặc `containsExactlyInAnyOrder` |
| Không quan tâm duplicate | Chuyển thành set có chủ đích rồi so sánh |
| Thứ tự được công bố | So sánh sequence bằng `containsExactly` |
| Thứ tự không được công bố | Không assert một thứ tự tình cờ |

Nếu query cần thứ tự, phải có ORDER BY với tie-breaker đủ để tạo thứ tự xác định. Nếu test pagination, dùng dữ liệu có nhiều hàng trùng khóa sắp xếp chính để xác nhận tie-breaker hoạt động.

## 6. Kiểm thử NULL, absent và collection rỗng

Các giá trị biên thường làm lộ lỗi semantics:

- Field không được gửi trong request.
- Field được gửi rõ ràng với null.
- Chuỗi rỗng.
- Danh sách rỗng.
- Danh sách có phần tử null.
- Predicate luôn đúng hoặc luôn sai.
- SQL expression trả UNKNOWN.

Ví dụ một filter country:

| Đầu vào | Hành vi mong đợi |
|---|---|
| Absent | Không thêm điều kiện country |
| Explicit null | Tìm bản ghi có country IS NULL nếu API hỗ trợ |
| "VN" | Chỉ lấy bản ghi country = VN |
| Empty string | Theo contract: từ chối, chuẩn hóa hoặc tìm chuỗi rỗng |

Với danh sách ID:

| Ngữ cảnh | Empty list |
|---|---|
| Allow-list quyền truy cập | Không cho phép bản ghi nào |
| Danh sách lựa chọn trong OR | Không có lựa chọn nào khớp |
| Bộ lọc tùy chọn mà API định nghĩa empty là bỏ qua | Không thêm predicate |
| Danh sách ID cần loại trừ | Không loại ID nào |

Test phải xác minh semantics theo nguồn gốc và mục đích của danh sách. Không dùng một helper chung rồi mặc định mọi empty collection đều mang cùng ý nghĩa.

### SQL có UNKNOWN

Khi cột nullable được so sánh với giá trị thường:

~~~sql
country_code = 'VN'
~~~

Hàng có `country_code IS NULL` cho kết quả UNKNOWN, và WHERE không giữ hàng đó. Phủ định điều kiện:

~~~sql
NOT (country_code = 'VN')
~~~

cũng vẫn là UNKNOWN với hàng NULL. Nếu nghiệp vụ muốn giữ cả hàng chưa có quốc gia, cần diễn đạt rõ:

~~~sql
country_code <> 'VN'
OR country_code IS NULL
~~~

Nên có test riêng cho NULL để bảo vệ logic ba giá trị của SQL.

## 7. Kiểm thử tính chất thay vì chỉ liệt kê ví dụ

Example-based test kiểm tra một số input cụ thể. Property-based testing kiểm tra một tính chất phải đúng với nhiều input được sinh tự động.

Ví dụ với predicate thuần:

- Nếu `activeOnly(customer)` đúng, khách hàng đó phải có active = true.
- Nếu `A AND B` đúng, cả A và B đều phải đúng.
- Nếu `A OR B` sai, cả A và B đều phải sai.
- `NOT(NOT(A))` phải có cùng kết quả với A theo logic mà DSL công bố.
- `allOf(empty)` phải có identity của AND.
- `anyOf(empty)` phải có identity của OR.

Những tính chất này kiểm tra cấu trúc logic rộng hơn một vài ví dụ cố định.

### Ví dụ với jqwik

~~~java
@Property
void andIsTrueOnlyWhenBothPredicatesAreTrue(
        @ForAll boolean a,
        @ForAll boolean b) {
    Rule<Integer> left = ignored -> a;
    Rule<Integer> right = ignored -> b;

    boolean actual = left.and(right).isSatisfiedBy(1);

    assertThat(actual).isEqualTo(a && b);
}

@Property
void doubleNegationPreservesResult(@ForAll boolean value) {
    Rule<Integer> rule = ignored -> value;

    assertThat(rule.not().not().isSatisfiedBy(1))
        .isEqualTo(value);
}
~~~

Đây là ví dụ cho Rule Boolean hai giá trị. Nếu evaluator dùng SQL three-valued logic, generator phải sinh cả TRUE, FALSE và UNKNOWN, rồi dùng bảng chân trị ba giá trị làm oracle.

### Shrinking giúp tìm ví dụ lỗi nhỏ nhất

Khi property thất bại, framework có thể thu nhỏ input để tìm trường hợp đơn giản nhất vẫn làm lộ lỗi. Ví dụ một cây biểu thức lớn có thể được rút thành `NOT(UNKNOWN)` hoặc `IN` với một phần tử NULL. Ví dụ nhỏ giúp sửa lỗi và thêm regression test dễ hơn.

Property test không thay thế ví dụ nghiệp vụ đã được review. Nó mở rộng phạm vi input và tìm các trường hợp mà người viết test chưa nghĩ tới.

## 8. Metamorphic testing: kiểm tra quan hệ giữa các lần chạy

Trong một số bài toán, khó biết kết quả chính xác cho mọi input. Metamorphic testing kiểm tra quan hệ giữa kết quả của hai hoặc nhiều biến thể input.

Với các đặc tả logic thuần, có thể kiểm tra:

| Biến đổi | Quan hệ kết quả cần giữ |
|---|---|
| Đổi `A AND B` thành `B AND A` | Cùng kết quả nếu AND có semantics giao hoán |
| Đổi `(A AND B) AND C` thành `A AND (B AND C)` | Cùng kết quả nếu AND kết hợp |
| Thêm `AND TRUE` | Không đổi kết quả |
| Thêm `OR FALSE` | Không đổi kết quả |
| Đổi `NOT(NOT(A))` thành A | Không đổi kết quả |
| Thêm điều kiện AND | Tập kết quả không được mở rộng |
| Thêm nhánh OR | Tập kết quả không được thu hẹp |

Các quan hệ tập con/tập cha ở hai dòng cuối cần so sánh theo định danh bản ghi và contract của truy vấn. Nếu query có duplicate hoặc projection phức tạp, hãy xác định rõ so sánh theo set hay bag.

### Ví dụ kiểm tra monotonicity của filter

Giả sử `result(A)` là tập ID được query theo điều kiện A. Khi thêm một điều kiện B bằng AND:

\[
result(A \land B) \subseteq result(A)
\]

Test có thể sinh dữ liệu ngẫu nhiên, chạy cả hai query và xác nhận mọi ID của kết quả chặt hơn đều có trong kết quả ban đầu.

Ngược lại, với OR:

\[
result(A) \subseteq result(A \lor B)
\]

Đây là những tính chất hữu ích để phát hiện lỗi composition hoặc backend lowering ngay cả khi chưa có oracle liệt kê mọi ID mong đợi.

### Chú ý semantics trước khi áp dụng luật biến đổi

Metamorphic relation phải xuất phát từ contract thật. Nếu DSL có predicate side-effecting, nondeterministic hoặc SQL NULL, không được áp dụng máy móc mọi luật Boolean hai giá trị. Ví dụ luật bài trung `A OR NOT A = TRUE` không đúng khi A là UNKNOWN trong SQL.

## 9. Differential testing giữa các cách thực thi

Một đặc tả có thể chạy qua nhiều backend:

- Evaluator Java trên object.
- SQL query trên database.
- Rule engine.
- DSL interpreter.

Differential testing chạy cùng đặc tả và cùng dữ liệu qua các backend rồi so sánh kết quả theo contract chung.

~~~text
                  ┌── Java evaluator ──┐
DSL -> Typed IR ───┼── SQL backend ─────┼── Compare observable results
                  └── Rule engine ─────┘
~~~

Ví dụ:

1. Tạo một tập customer có active, country, nullable email và tier.
2. Tạo một specification từ DSL.
3. Đánh giá IR bằng evaluator tham chiếu.
4. Lower IR thành SQL và query test database.
5. So sánh tập ID hoặc multiset ID theo hợp đồng.

Test này giúp phát hiện backend diễn giải khác nhau về NULL, collation, kiểu số, timezone hoặc empty collection.

### Reference evaluator phải đơn giản và độc lập

Evaluator tham chiếu nên có implementation nhỏ, dễ đọc và được kiểm tra riêng. Nếu reference evaluator dùng cùng hàm normalization hoặc cùng code generator với backend, nó có thể chia sẻ lỗi với implementation đang kiểm thử.

### Không ép backend tương đương khi contract cho phép khác biệt

Một số backend không hỗ trợ đầy đủ cùng kiểu dữ liệu hoặc semantics. Khi đó cần:

- Từ chối node không được hỗ trợ.
- Công bố phần semantics khác nhau.
- Chạy differential test trên tập tính năng chung.
- Test riêng các extension của từng backend.

Không âm thầm bỏ predicate hoặc ép kiểu gần đúng chỉ để test cho kết quả giống nhau.

## 10. Kiểm thử SQL và query plan trên database thật

Mock repository không kiểm tra được database thực thi predicate thế nào. Với SQL, integration test cần chạy trên database hoặc dialect gần với môi trường triển khai.

Test nên bao gồm:

- Dữ liệu nullable và các giá trị biên.
- Duplicate row và join cardinality.
- Empty IN/NOT IN theo cách query builder xử lý.
- ORDER BY, tie-breaker và pagination.
- Transaction commit/rollback.
- Constraint và unique index.
- Kiểu Decimal, timestamp, enum và collation.

### Dùng dữ liệu test có chủ đích

Ví dụ bảng customer:

~~~sql
INSERT INTO customer(id, active, country_code)
VALUES
  (1, TRUE, 'VN'),
  (2, FALSE, 'VN'),
  (3, TRUE, 'US'),
  (4, TRUE, NULL);
~~~

Query:

~~~sql
SELECT id
FROM customer
WHERE active = TRUE
  AND country_code <> 'VN';
~~~

Kết quả không chứa ID 4 vì phép so sánh với NULL cho UNKNOWN. Nếu yêu cầu nghiệp vụ khác, hãy sửa đặc tả và test để phản ánh đúng ý định.

### Kiểm tra plan là test phi chức năng

Execution plan có thể thay đổi theo phiên bản database, thống kê và kích thước dữ liệu. Tránh assert toàn bộ plan text nếu nó không phải contract ổn định.

Có thể kiểm tra các chỉ số có ý nghĩa hơn:

- Query không vượt ngưỡng latency trên dữ liệu đại diện.
- Số hàng đọc không tăng bất thường.
- Index hoặc access path được dùng khi yêu cầu vận hành đòi hỏi.
- Không xuất hiện full scan trên bảng lớn trong trường hợp đã xác định.
- Không tạo Cartesian product hoặc join explosion.

Plan assertion cần có ngưỡng và bối cảnh rõ. Một plan dùng sequential scan có thể tốt hơn index scan với bảng nhỏ hoặc khi phần lớn hàng được chọn.

## 11. Kiểm thử Java Stream tuần tự và song song

Với phép biến đổi thuần, chạy cùng pipeline ở chế độ tuần tự và song song rồi so sánh kết quả theo hợp đồng:

~~~java
List<Integer> sequential = input.stream()
    .filter(value -> value >= 0)
    .map(value -> value * 2)
    .toList();

List<Integer> parallel = input.parallelStream()
    .filter(value -> value >= 0)
    .map(value -> value * 2)
    .toList();

assertThat(parallel).containsExactlyElementsOf(sequential);
~~~

Với ordered source và pipeline/terminal operation giữ encounter order, so sánh sequence là phù hợp. Nếu pipeline bỏ order hoặc kết quả là multiset, hãy so sánh theo semantics đã công bố.

### Kiểm thử reduction

Với phép combine associative và identity đúng:

- Chia cùng dữ liệu thành nhiều nhóm khác nhau.
- Reduce từng nhóm.
- Combine các kết quả nhóm.
- So sánh với kết quả tham chiếu trên toàn bộ dữ liệu.

Property test có thể sinh nhiều partition size khác nhau, kể cả partition rỗng.

### Kiểm thử side effect

Không kiểm tra side effect bằng cách giả định số lần callback luôn bằng số phần tử trong pipeline song song có short-circuit. Engine có thể thực thi thêm một số callback trước khi biết kết quả cuối.

Nếu side effect là một phần của nghiệp vụ, kiểm tra kết quả bền vững như:

- Số command đã được ghi nhận.
- Mỗi command có idempotency key đúng.
- Không có bản ghi trùng theo unique key.
- Retry không tạo thêm tác động nghiệp vụ.
- Thứ tự event được giữ ở đúng phạm vi yêu cầu.

## 12. Kiểm thử logic và constraint

Với hệ thống constraint, test nên xác minh cả trường hợp hợp lệ và từng loại vi phạm.

Ví dụ:

~~~text
age >= 18
AND accountStatus = "ACTIVE"
AND country IN allowedCountries
~~~

Test matrix:

| Trường hợp | Kết quả |
|---|---|
| age = 18, ACTIVE, country được phép | Hợp lệ |
| age = 17 | Vi phạm age |
| status = SUSPENDED | Vi phạm trạng thái |
| country ngoài allow-list | Vi phạm phạm vi |
| allow-list rỗng | Không có country nào được phép |
| age bị thiếu | Lỗi validation hoặc kết quả theo null policy |

Nếu validator trả nhiều lỗi, test cần xác định hợp đồng về tập lỗi và thứ tự lỗi. Nếu thứ tự không có ý nghĩa, so sánh tập mã lỗi thay vì thứ tự danh sách.

### Kiểm tra invariant sau thao tác

Một invariant là điều kiện phải luôn đúng trước và sau thao tác được phép. Ví dụ:

- Số dư tài khoản không được âm.
- Tổng số lượng reservation đang hiệu lực không vượt tồn kho.
- Mỗi order chỉ có một payment capture thành công.
- Một resource chỉ thuộc một tenant.
- Mọi event hoàn tất đều tham chiếu đến aggregate tồn tại.

Test invariant nên kiểm tra trạng thái lưu bền vững sau khi transaction hoàn tất, không chỉ giá trị trả về của method.

## 13. Kiểm thử DSL: parser, type checker và evaluator

DSL có nhiều lớp nên test cần phân biệt lỗi cú pháp, lỗi kiểu và lỗi đánh giá.

### Parser test

Kiểm tra:

- Biểu thức hợp lệ tạo đúng cấu trúc AST.
- Precedence của AND, OR, NOT và toán tử so sánh đúng.
- Dấu ngoặc đóng/mở sai được báo ở vị trí phù hợp.
- String literal có escape được parse đúng.
- Token thừa hoặc thiếu không bị âm thầm bỏ qua.
- Alias cú pháp chỉ được chấp nhận nếu grammar quy định.

Ví dụ:

~~~java
@Test
void andHasHigherPrecedenceThanOr() {
    Expr ast = parser.parse("A OR B AND C");

    assertThat(ast).isEqualTo(
        or(field("A"), and(field("B"), field("C")))
    );
}
~~~

Nếu DSL chọn precedence khác, test phải khóa đúng quy tắc đó. Không suy ra precedence từ một ngôn ngữ quen thuộc mà không ghi trong grammar.

### Type-check test

Tạo test cho:

- Field tồn tại và field không tồn tại.
- So sánh cùng kiểu và khác kiểu.
- Enum value hợp lệ và không hợp lệ.
- Function có đúng số lượng/thứ tự tham số.
- Field nullable.
- Cast hợp lệ, cast mất thông tin và cast không thể thực hiện.
- Field bị cấm truy cập trong context hiện tại.

Test lỗi nên xác minh mã lỗi và source span nếu đây là hợp đồng của DSL. Tránh assert toàn bộ chuỗi thông báo nếu wording có thể được biên tập.

### Evaluator test

Sau khi parse và type-check, chạy IR trên các object fixture rồi so sánh kết quả với oracle. Bao gồm:

- Predicate TRUE/FALSE.
- Giá trị UNKNOWN hoặc null policy đã định nghĩa.
- AND/OR/NOT.
- IN rỗng và IN có null.
- Literal Decimal, timestamp và enum.
- Hàm deterministic và hàm bị giới hạn.

Parser test xanh không chứng minh evaluator đúng; evaluator test xanh cũng không chứng minh SQL backend sinh cùng semantics. Cần kiểm tra các ranh giới riêng.

## 14. Kiểm thử normalization bằng tính tương đương

Normalizer biến đổi IR. Mỗi pass cần có test cục bộ và test tính bảo toàn kết quả.

Ví dụ các quan hệ:

~~~text
AND(A, TRUE)       -> A
OR(A, FALSE)       -> A
NOT(NOT(A))        -> A
AND(A, AND(B, C))  -> AND(A, B, C)
~~~

Test nên kiểm tra cả:

1. Cấu trúc IR sau normalization đúng dạng mong đợi.
2. Evaluator cho kết quả tương đương trước và sau normalization.
3. Chạy normalize lần thứ hai không làm thay đổi IR đã chuẩn hóa.
4. Metadata/source map vẫn có thể truy vết node gốc.

Tính idempotent:

\[
N(N(x)) = N(x)
\]

Đây là property hữu ích cho canonicalization. Nếu pass được thiết kế có chủ đích để chạy theo nhiều phase, hãy kiểm tra idempotence ở ranh giới canonical IR cuối cùng.

### Không dùng snapshot làm oracle duy nhất

Snapshot test của cây IR hoặc SQL sinh ra hữu ích khi review thay đổi cấu trúc. Tuy nhiên, snapshot có thể thay đổi vì format, alias hoặc thứ tự serialization dù semantics không đổi. Kết hợp snapshot với test đánh giá kết quả để tránh khóa quá chặt vào hình thức.

## 15. Kiểm thử desired state và reconciliation

Trong hệ thống desired state, đặc tả mô tả trạng thái cần đạt, còn controller quan sát actual state rồi thực hiện hành động để đưa hệ thống về gần desired state.

Ví dụ cấu hình:

~~~yaml
replicas: 3
image: app:v2
service:
  port: 8080
~~~

Test không chỉ xác nhận YAML parse thành object đúng. Cần kiểm tra controller quan sát actual state và hội tụ theo các tính chất đã công bố.

### Các thuộc tính quan trọng

| Thuộc tính | Câu hỏi kiểm thử |
|---|---|
| Convergence | Sau đủ lần reconcile thành công, actual state có đạt desired state không? |
| Idempotence | Reconcile lặp lại khi không có drift có tạo thay đổi không cần thiết không? |
| Drift correction | Khi actual state lệch, controller có đưa về desired state không? |
| Partial failure | Lỗi giữa chừng có được retry hoặc báo trạng thái rõ không? |
| Observability | Người vận hành có biết resource đang tiến triển hay bị kẹt không? |
| Safety | Controller có xóa hoặc thay đổi resource ngoài phạm vi không? |

### Idempotence của reconcile

Nếu actual state đã khớp desired state, chạy reconcile thêm lần nữa không nên tạo thay đổi nghiệp vụ mới:

~~~text
reconcile(desired, actual) -> actual
reconcile(desired, actual) -> actual
~~~

Test có thể xác minh:

- Resource version không tăng nếu API contract nói không có update khi không đổi.
- Không phát event "changed" khi không có thay đổi.
- Không tạo thêm resource trùng.
- Không restart workload nếu cấu hình không đổi.

Một controller có thể cập nhật metadata hoặc heartbeat theo thiết kế. Khi đó, test cần phân biệt cập nhật vận hành được phép với thay đổi desired state không cần thiết.

### Drift correction

1. Đặt desired state là ba replicas.
2. Khởi tạo actual state chỉ có hai replicas.
3. Chạy reconcile.
4. Xác nhận actual state đạt ba replicas.
5. Thay đổi actual state về hai replicas.
6. Chạy reconcile lần nữa và xác nhận drift được sửa.

Test này xác minh controller dựa vào trạng thái thực tế quan sát được, không chỉ tin rằng lần chạy trước đã thành công.

### Retry và trạng thái không xác định

Nếu controller gọi API bên ngoài rồi timeout, request có thể đã được thực hiện. Test cần mô phỏng:

- API trả lỗi trước khi thay đổi state.
- API thay đổi state nhưng response bị mất.
- Controller restart trước khi ghi checkpoint.
- Hai reconcile chạy đồng thời.
- Resource bị xóa bởi actor khác giữa lúc đọc và lúc ghi.

Controller cần đọc lại actual state, dùng resource version/optimistic concurrency nếu có, và retry theo contract. Không giả định timeout đồng nghĩa thao tác chưa xảy ra.

## 16. Kiểm thử side effect, transaction và event

Một đặc tả có thể dẫn tới hành động bên ngoài. Khi đó kết quả quan sát cần gồm cả state và side effect được công bố.

Ví dụ: khi đơn chuyển sang PAID, hệ thống cập nhật order và phát event `OrderPaid`.

Test nên xác minh:

- Order được lưu ở trạng thái PAID.
- Event được ghi hoặc phát theo contract.
- Event chứa đúng order ID và version.
- Nếu transaction rollback, event không được phát như thể commit thành công.
- Retry không tạo hai tác động nghiệp vụ.

### Outbox là ranh giới kiểm thử hữu ích

Nếu dùng transactional outbox, test integration có thể kiểm tra order row và outbox row được ghi trong cùng transaction:

~~~java
@Test
void orderAndOutboxAreCommittedTogether() {
    orderService.markPaid(orderId);

    assertThat(orderRepository.findStatus(orderId))
        .isEqualTo(PAID);
    assertThat(outboxRepository.findByAggregateId(orderId))
        .singleElement()
        .satisfies(event -> assertThat(event.type())
            .isEqualTo("OrderPaid"));
}
~~~

Test rollback riêng: cố ý làm transaction thất bại trước commit và xác nhận cả order change lẫn outbox row đều không được commit. Publisher có thể phát một outbox event nhiều hơn một lần khi retry; consumer cần idempotent và có test duplicate delivery.

### Test không nên phụ thuộc vào số lần gọi nội bộ khi không phải contract

Một publisher có thể poll theo batch, retry hoặc gộp nhiều event. Nếu hợp đồng là một event bền vững cho mỗi order transition, test nên kiểm tra nội dung và trạng thái cuối, không nhất thiết ép publisher phải gọi một method nội bộ đúng một lần.

## 17. Contract test giữa producer, consumer và backend

Khi một đặc tả hoặc event được dùng qua nhiều module, contract test giúp bảo đảm hai phía hiểu cùng schema và semantics.

Ví dụ event:

~~~json
{
  "eventId": "evt-123",
  "type": "OrderPaid",
  "aggregateId": "order-456",
  "version": 7
}
~~~

Contract có thể quy định:

- Field bắt buộc và kiểu dữ liệu.
- Field nullable hoặc optional.
- Version và khả năng tương thích.
- Quy tắc duplicate event.
- Thứ tự event trong cùng aggregate.
- Ý nghĩa của event khi producer retry.

Đối với backend DSL/SQL, contract test có thể xác minh:

- Tập node IR được hỗ trợ.
- Kiểu dữ liệu được ánh xạ.
- Null semantics.
- Parameter binding.
- Unsupported node được từ chối rõ.

Không chỉ test serialization/deserialization. Hai phía có thể parse cùng JSON nhưng diễn giải một field absent hoặc null khác nhau.

## 18. Kiểm thử property của tập hợp và quan hệ

Với các query/filter, có thể kiểm tra những quan hệ tổng quát:

| Property | Điều kiện |
|---|---|
| Filter không thêm hàng | Kết quả sau filter là tập con kết quả trước filter |
| DISTINCT không thêm giá trị | Tập giá trị sau DISTINCT là tập con các giá trị trước đó |
| AND giao hoán | A AND B và B AND A cùng kết quả |
| OR giao hoán | A OR B và B OR A cùng kết quả |
| AND với TRUE | Không đổi kết quả |
| OR với FALSE | Không đổi kết quả |
| Reconcile idempotent | Chạy lại khi đã hội tụ không đổi trạng thái nghiệp vụ |
| Normalize idempotent | Chuẩn hóa hai lần cho cùng canonical IR |

Một property có thể được áp dụng ở nhiều tầng. Ví dụ AND giao hoán có thể được test ở evaluator, normalizer và SQL backend. Nếu một tầng thất bại, dễ khoanh vùng hơn khi các tầng có test riêng.

### Kiểm tra tính chất không phải lúc nào cũng là kiểm tra tập con

Kết quả có thể là ordered sequence, multiset, scalar aggregate hoặc state transition. Hãy chọn quan hệ đúng:

- Query row: set/bag/sequence.
- Sum: bằng nhau trong precision và overflow policy đã định nghĩa.
- Average: bằng nhau theo tolerance hoặc rounding contract.
- Desired state: trạng thái thực tế thỏa invariant và tiến gần desired state.
- Event: số lượng, nội dung, partition ordering và deduplication theo contract.

## 19. Test dữ liệu biên và dữ liệu đối kháng

Đặc tả khai báo thường được áp dụng trên tập dữ liệu lớn và đa dạng. Test cần chủ động bao gồm:

- Collection rỗng.
- Một phần tử.
- Nhiều phần tử trùng nhau.
- Giá trị min/max của kiểu số.
- Overflow boundary.
- String rỗng, Unicode và chuỗi có escape.
- Timestamp sát ranh giới timezone hoặc daylight-saving nếu có.
- NULL và field thiếu.
- Enum value cũ hoặc không được hỗ trợ.
- Cây DSL sâu, nhiều node hoặc IN list lớn.
- Dữ liệu lệch phân phối (skew).
- Event đến trùng hoặc sai thứ tự.

Test đối kháng giúp phát hiện lỗi về giới hạn tài nguyên, parse, query complexity và điều kiện bảo mật. Ví dụ một allow-list rỗng không được trở thành unrestricted query.

## 20. Kiểm thử concurrency và tính ổn định

Race condition có thể không xuất hiện trong một lần chạy. Cần kiểm tra với concurrency và lịch thực thi đa dạng:

- Chạy cùng test nhiều lần.
- Tăng số worker và mức contention.
- Tạo nhiều request cùng cập nhật một aggregate.
- Kiểm tra optimistic locking và retry.
- Giả lập timeout, cancellation và worker crash.
- Xác nhận invariant sau khi mọi worker kết thúc.

Không nên dùng sleep cố định để giả lập thứ tự thread. Dùng latch, barrier hoặc test hook có kiểm soát để tạo điểm đồng bộ rõ ràng. Với hệ thống phân tán, dùng clock/test scheduler giả lập nếu có thể thay vì phụ thuộc thời gian thực.

### Test kết quả cuối cùng và trace khi cần

Kết quả cuối cùng xác minh nghiệp vụ. Trace hoặc event log giúp chẩn đoán thứ tự và concurrency. Đừng biến thứ tự log thành oracle nếu hệ thống không công bố thứ tự đó.

## 21. Mutation testing: kiểm tra test có phát hiện bug không

Mutation testing cố ý tạo thay đổi nhỏ trong implementation để xem test có thất bại hay không.

Ví dụ mutation:

- Đổi AND thành OR.
- Đổi `>=` thành `>`.
- Bỏ một predicate.
- Đổi empty allow-list từ match-none thành unrestricted.
- Bỏ `ORDER BY`.
- Thay `IS NULL` bằng `= NULL`.
- Bỏ unique constraint hoặc idempotency check.
- Không sửa drift trong reconcile.

Nếu test vẫn xanh sau mutation làm thay đổi semantics, bộ test có thể thiếu assertion quan trọng hoặc fixture chưa bao phủ tình huống.

Mutation score không phải mục tiêu duy nhất. Một mutation tương đương về semantics có thể không làm test thất bại; cần review mutation sống sót để phân biệt thiếu test với mutation không có tác dụng.

## 22. Tổ chức test suite theo chi phí và độ tin cậy

Một test suite tốt có nhiều tầng, mỗi tầng trả lời một nhóm câu hỏi:

| Tầng | Mục tiêu | Đặc điểm |
|---|---|---|
| Unit | Predicate, algebra, parser và helper | Nhanh, nhiều trường hợp |
| Property | Tính chất với nhiều input | Sinh dữ liệu và thu nhỏ counterexample |
| Component | Repository, controller hoặc backend riêng | Kiểm tra tích hợp trong một ranh giới |
| Integration | Database, message broker, external adapter | Xác minh semantics thật của hạ tầng |
| End-to-end | Luồng nghiệp vụ hoàn chỉnh | Ít hơn, tập trung các đường đi quan trọng |
| Performance | Latency, throughput và tài nguyên | Chạy trên dữ liệu/môi trường đại diện |

Không nên đưa mọi test qua database thật nếu chỉ đang kiểm tra bảng chân trị AND/OR. Ngược lại, không nên mock toàn bộ database khi cần xác minh NULL, join, transaction hoặc dialect.

### Chọn test theo rủi ro

- Lỗi composition logic: unit/property test.
- Lỗi SQL dialect hoặc NULL: integration test trên database.
- Lỗi hội tụ desired state: reconciliation test với actual state giả lập có điều khiển, sau đó có integration test cho API thật.
- Lỗi event trùng: integration test publisher/consumer và durable storage.
- Lỗi hiệu năng: benchmark riêng, không biến benchmark thành unit test.

## 23. Tính xác định và flaky test

Flaky test là test lúc xanh lúc đỏ dù code không thay đổi. Với đặc tả khai báo, nguyên nhân thường gặp:

- Test giả định thứ tự khi query không có ORDER BY.
- Dùng shared mutable state trong parallel test.
- Dựa vào thời gian thực hoặc sleep.
- Không làm sạch dữ liệu giữa các test.
- Test chạy đồng thời trên cùng database/schema.
- So sánh floating point bằng equality tuyệt đối dù contract cho phép sai số.
- Test phụ thuộc resource version hoặc timestamp do hệ thống tự sinh.

Để giảm flaky test:

- Tạo fixture độc lập và khóa dữ liệu đầu vào.
- Dùng thứ tự xác định nếu thứ tự là yêu cầu.
- Dùng fake clock hoặc controllable scheduler.
- Chờ theo condition/event thay vì sleep cố định.
- Cô lập transaction và database namespace.
- Xác định tolerance số học theo nghiệp vụ.
- Không assert chi tiết không thuộc contract.

Khi test thất bại ngẫu nhiên, không chỉ thêm retry cho test. Hãy tìm nguồn nondeterminism và xác định nó là lỗi trong implementation hay một giả định sai trong test.

## 24. Coverage không chứng minh đặc tả đúng

Line coverage cho biết dòng code đã được thực thi; branch coverage cho biết nhánh điều khiển đã được đi qua. Chúng không chứng minh kết quả logic là đúng.

Ví dụ, một test có thể chạy cả nhánh `if (ids.isEmpty())` nhưng không xác minh nhánh đó trả match-none hay unrestricted. Code coverage cao vẫn có thể bỏ sót lỗi semantics nghiêm trọng.

Nên kết hợp:

- Branch/condition coverage cho các nhánh xử lý.
- Property test cho tính chất đại số.
- Boundary test cho null, empty và giá trị biên.
- Mutation testing cho khả năng phát hiện thay đổi semantics.
- Differential test cho backend tương đương.
- Integration test cho trạng thái và side effect bền vững.

Coverage giúp chỉ ra vùng chưa được chạy. Oracle và assertion mới xác định test có phát hiện được kết quả sai hay không.

## 25. Golden test và version hóa đặc tả

Một số hệ thống lưu đặc tả DSL hoặc cấu hình thành artifact có version. Golden test lưu input và output đã được review để phát hiện thay đổi ngoài ý muốn.

Ví dụ:

~~~text
fixtures/
  active-vietnamese-customer.dsl
  active-vietnamese-customer.expected-ids.json
  active-vietnamese-customer.expected-errors.json
~~~

Golden test hữu ích khi:

- Parser hoặc grammar được thay đổi.
- Canonical IR serialization cần ổn định.
- Bộ quy tắc nghiệp vụ có nhiều ví dụ đã được xác nhận.
- API cần giữ tương thích với phiên bản đặc tả cũ.

Khi cập nhật golden file, cần review thay đổi về semantics và ghi rõ lý do. Không tự động chấp nhận mọi output mới chỉ vì test đang đỏ.

### Version và migration

Nếu semantics của DSL thay đổi, cùng một chuỗi source có thể tạo kết quả khác. Hãy lưu DSL version hoặc schema version cùng đặc tả đã phát hành. Test migration cần xác minh:

- Đặc tả cũ vẫn được diễn giải theo version cũ nếu contract yêu cầu.
- Migration sang version mới tạo IR tương đương hoặc thay đổi có chủ đích.
- Field bị đổi tên hoặc xóa được báo lỗi phù hợp.
- Cache key không dùng nhầm plan từ schema/version khác.

## 26. Ví dụ xuyên suốt: kiểm thử một đặc tả tìm khách hàng

Giả sử API tìm khách hàng nhận:

~~~json
{
  "activeOnly": true,
  "country": "VN",
  "verifiedEmail": true
}
~~~

Yêu cầu: trả khách hàng active, ở VN và đã xác minh email. API không cam kết thứ tự.

### Bước 1: Xác định contract

- `activeOnly` absent nghĩa là không lọc active.
- `country` absent nghĩa là không lọc country.
- `country: null` được từ chối trong version API này.
- `verifiedEmail` absent nghĩa là không lọc email.
- Kết quả là bag các customer row; caller không dựa vào thứ tự.
- Authorization tenant luôn được áp dụng, kể cả khi allow-list rỗng.

### Bước 2: Tạo fixture

| ID | Active | Country | Email verified | Tenant allowed |
|---|---|---|---|---|
| 1 | true | VN | true | true |
| 2 | false | VN | true | true |
| 3 | true | US | true | true |
| 4 | true | VN | false | true |
| 5 | true | VN | true | false |
| 6 | true | NULL | true | true |

Với request trên và allow-list tenant có hiệu lực, kết quả mong đợi là ID 1.

### Bước 3: Test ví dụ và biên

- Request đủ ba filter trả ID 1.
- Bỏ country filter cho phép ID 3 nếu các điều kiện khác đúng.
- Bỏ tất cả filter tìm kiếm không bỏ authorization.
- Allow-list rỗng trả tập rỗng.
- Gửi country null bị từ chối theo contract.
- Country NULL không khớp country = VN.

### Bước 4: Test property

- Thêm một filter AND không được làm tập ID rộng hơn.
- Đổi thứ tự ghép các filter AND không đổi kết quả.
- Bỏ filter tùy chọn không làm thay đổi authorization scope.
- Chạy query tuần tự và evaluator tham chiếu cho cùng ID.

### Bước 5: Test backend

- Chạy integration test trên database cùng dialect triển khai.
- Xác minh parameter binding.
- Xác minh NULL và allow-list rỗng.
- Xác minh query không trả tenant ngoài phạm vi.
- Nếu API cần pagination, thêm ORDER BY và test tie-breaker riêng.

### Bước 6: Kiểm thử vận hành

Đo latency trên dữ liệu đại diện, kiểm tra execution plan khi query chậm, theo dõi số hàng đọc và xác nhận cache không dùng nhầm authorization context.

Ví dụ này cho thấy một test case duy nhất không đủ để bảo vệ contract. Cần test các giá trị biên, tính chất composition, backend thật và ranh giới bảo mật.

## 27. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Test chỉ cần kiểm tra method trả true | Cần xác định oracle và kết quả nghiệp vụ |
| Mock repository là đủ cho SQL | Mock không kiểm tra NULL, join, dialect hay transaction |
| So sánh query result như set luôn đúng | SQL có bag semantics và duplicate có thể quan trọng |
| Test có coverage cao là đúng | Coverage không chứng minh assertion phát hiện sai semantics |
| Chạy một lần là đủ cho parallel code | Race condition và nondeterminism có thể xuất hiện ngẫu nhiên |
| Thứ tự log là thứ tự thực thi được đảm bảo | Log có thể xen kẽ; chỉ test thứ tự thuộc contract |
| Test retry chỉ cần xác nhận lần gọi thứ hai thành công | Cần xác minh không có side effect trùng |
| Timeout nghĩa là thao tác chưa xảy ra | Hệ thống ngoài có thể đã xử lý request |
| Reconcile chạy lại luôn là lỗi | Reconcile lặp là bình thường; cần idempotence |
| Snapshot output là oracle đầy đủ | Snapshot không thay thế kiểm tra semantics |
| Mọi backend phải hỗ trợ mọi node | Backend phải từ chối rõ khi không thể bảo toàn semantics |
| Mutation score cao đồng nghĩa không còn bug | Mutation chỉ đo một phần khả năng phát hiện lỗi |

## 28. Checklist thiết kế test cho đặc tả khai báo

Trước khi hoàn tất test suite, hãy xác nhận:

1. Hợp đồng đầu vào và kết quả đã được viết rõ chưa?
2. Test oracle có độc lập với implementation không?
3. Đã xác định kết quả là set, bag hay ordered sequence chưa?
4. Đã test absent, null, empty và giá trị biên chưa?
5. Đã test identity, absorbing element và composition chưa?
6. Đã xác minh SQL UNKNOWN và nullable field chưa?
7. Đã so sánh evaluator với backend trên dữ liệu chung chưa?
8. Đã test parser, type checker và normalization riêng chưa?
9. Đã test desired state convergence, drift correction và idempotence chưa?
10. Đã kiểm tra side effect, retry, duplicate và transaction chưa?
11. Đã test concurrency và tính xác định chưa?
12. Đã có integration test trên database/dialect phù hợp chưa?
13. Đã đo hiệu năng trên dữ liệu đại diện chưa?
14. Đã xem xét mutation test cho các lỗi logic quan trọng chưa?
15. Đã giữ test độc lập, dễ đọc và không dựa vào thứ tự tình cờ chưa?

## 29. Liên hệ với lập trình khai báo

Lập trình khai báo mô tả điều kiện hoặc trạng thái mong muốn. Kiểm thử đặc tả xác nhận engine biến mô tả đó thành kết quả đúng và giữ các tính chất đã công bố, bất kể engine chọn query plan, chia partition, retry hay reconcile như thế nào.

| Kiểu đặc tả | Kết quả cần quan sát | Tính chất nên kiểm thử |
|---|---|---|
| SQL query | Tập hàng, bag và thứ tự nếu có ORDER BY | NULL, duplicate, pagination, constraint |
| Java Stream | Giá trị hoặc collection đầu ra | Encounter order, reduction, purity |
| Logic/constraint | Quyết định và tập vi phạm | Bảng chân trị, invariant, empty input |
| DSL | AST/IR hợp lệ và kết quả đánh giá | Grammar, typing, normalization, backend parity |
| Desired state | Actual state sau reconcile | Convergence, drift correction, idempotence |
| Workflow có side effect | State và event/command bền vững | Retry, deduplication, transaction và ordering |

Test tốt không cần biết mọi bước engine thực hiện. Nó cần biết điều gì phải đúng, quan sát điều gì để chứng minh điều đó, và những biến đổi nào được phép mà không làm thay đổi hợp đồng.

## 30. Câu hỏi tự kiểm tra

Một hệ thống có DSL tìm khách hàng và có thể chạy đặc tả trên Java evaluator hoặc SQL backend. Hệ thống cũng có controller desired state để cấu hình các worker xử lý dữ liệu.

Hãy thiết kế bộ test để:

- Xác minh predicate active AND country = VN với fixture có NULL và duplicate.
- Phân biệt absent, explicit null và empty collection.
- Kiểm tra identity của AND/OR và các tính chất giao hoán, kết hợp.
- Sinh ngẫu nhiên cây biểu thức và kiểm tra normalization bảo toàn kết quả.
- Chạy differential test giữa Java evaluator và SQL database.
- Xác minh query có ORDER BY khi API cam kết thứ tự.
- Kiểm tra allow-list rỗng không mở rộng quyền truy cập.
- Kiểm tra controller hội tụ desired state và sửa drift.
- Giả lập timeout sau side effect và xác minh retry idempotent.
- Kiểm tra invariant sau transaction và sau khi các worker kết thúc.

Sau đó giải thích:

- Vì sao test oracle không nên gọi lại implementation đang kiểm thử?
- Khi nào cần so sánh set, multiset hoặc sequence?
- Vì sao property-based và metamorphic testing bổ sung cho example-based testing?
- Vì sao mock không thể thay thế integration test SQL?
- Làm thế nào phát hiện khác biệt NULL giữa Java và SQL?
- Vì sao reconcile cần idempotence?
- Làm thế nào kiểm thử side effect khi execution order không được đảm bảo?
- Vì sao coverage và mutation score không tự chứng minh đặc tả đúng?

Kiểm thử đặc tả tập trung vào kết quả có thể quan sát và các tính chất mà kết quả phải giữ. Khi oracle rõ, dữ liệu biên được bao phủ và các backend được so sánh theo cùng contract, hệ thống có thể thay đổi cách thực thi mà vẫn giữ được hành vi mà người dùng và nghiệp vụ mong đợi.
