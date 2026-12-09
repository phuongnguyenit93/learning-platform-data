# Dữ liệu mẫu, tập rỗng, giá trị biên, dữ liệu trùng và null

Kiểm thử một chương trình khai báo không chỉ là đưa vào vài record bình thường rồi so sánh kết quả. Kết quả của SQL query, Java Stream pipeline, rule engine, constraint solver hoặc desired-state controller phụ thuộc mạnh vào hình dạng và đặc tính của dữ liệu đầu vào.

Một tập dữ liệu nhỏ nhưng được thiết kế có chủ đích có thể làm lộ nhiều lỗi khó thấy trong production: xử lý sai tập rỗng, nhầm null với giá trị mặc định, bỏ sót bản ghi trùng, sai điều kiện ở đúng ngưỡng, hoặc giả định rằng thứ tự đầu vào luôn ổn định.

Bài học này tập trung vào năm nhóm fixture nền tảng:

- **Dữ liệu mẫu:** tập record nhỏ, dễ hiểu, có expected result rõ.
- **Tập rỗng:** không có phần tử hoặc không có dòng thỏa điều kiện.
- **Giá trị biên:** giá trị ngay dưới, đúng tại và ngay trên ngưỡng.
- **Dữ liệu trùng:** phần tử lặp, khóa trùng hoặc nhiều record cùng thỏa điều kiện.
- **Null:** giá trị không xác định hoặc không có giá trị theo semantics của hệ thống; cần phân biệt với field không xuất hiện.

Các nhóm này cần được kiểm thử trong từng tầng: parser/schema validation, biểu thức logic, execution engine, connector và tích hợp với trạng thái bên ngoài. Một fixture tốt không chỉ cho biết chương trình trả kết quả gì, mà còn giúp giải thích vì sao kết quả đó đúng.

## 1. Vì sao chất lượng dữ liệu mẫu quan trọng?

Một test case có ba phần:

1. **Input:** dữ liệu, tham số, schema và trạng thái môi trường.
2. **Operation:** query, pipeline, rule, constraint hoặc desired state cần kiểm tra.
3. **Oracle:** kết quả mong đợi hoặc thuộc tính phải luôn đúng.

Ví dụ:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Nếu fixture chỉ có một khách hàng với một đơn hàng đã thanh toán, test có thể xác nhận query chạy được nhưng chưa kiểm tra được grouping, duplicates, empty input, null total hoặc boundary của filter.

Một fixture có chủ đích nên chứa các trường hợp phân biệt được những cách triển khai dễ nhầm:

- Hai khách hàng khác nhau để kiểm tra group key.
- Hai đơn của cùng khách hàng để kiểm tra aggregate.
- Một đơn không được thanh toán để kiểm tra filter.
- Một total bằng 0 để kiểm tra giá trị hợp lệ ở biên.
- Một total null để xác nhận chính sách null.
- Hai record giống nhau để xác nhận query dùng bag semantics hay loại trùng.

### Fixture nhỏ nên có tính phân biệt

Không cần tạo hàng nghìn record để kiểm tra mọi quy tắc. Một tập nhỏ có thể đủ nếu mỗi record được chọn để làm rõ một tình huống. Hãy tránh fixture mà nhiều trường hợp cùng tạo ra một expected result, vì khi test thất bại sẽ khó biết logic nào sai.

### Tách dữ liệu kiểm thử khỏi expected result

Expected result nên được viết độc lập với implementation đang kiểm tra. Nếu test tạo expected bằng cách gọi lại cùng hàm transform hoặc cùng query logic, lỗi có thể bị lặp ở cả implementation và oracle.

Với phép tính phức tạp, có thể dùng một oracle tham chiếu đơn giản, tính tay trên fixture nhỏ hoặc một implementation độc lập đã được kiểm chứng.

## 2. Xác định semantics trước khi tạo fixture

Trước khi viết dữ liệu, cần xác định hợp đồng:

- Tập dữ liệu có giữ duplicates hay được hiểu như set?
- Null là không biết, không áp dụng, thiếu field hay giá trị rỗng?
- Tập rỗng tạo kết quả rỗng, giá trị mặc định hay lỗi?
- Biên là inclusive hay exclusive?
- Thứ tự kết quả có được cam kết không?
- Aggregate bỏ qua null hay truyền null?
- Khi nhiều rule cùng khớp, chúng được kết hợp hay chọn một?
- Nếu desired state không có một resource, controller xóa, giữ nguyên hay báo lỗi?

Những câu hỏi này phải được trả lời từ semantics của DSL, database, API hoặc domain contract. Không nên chọn expected result chỉ dựa trên điều mà implementation hiện tại tình cờ làm.

### Phân biệt các khái niệm thường bị nhầm

| Khái niệm | Ý nghĩa điển hình | Ví dụ |
|---|---|---|
| Empty | Không có phần tử/dòng | Danh sách 0 phần tử |
| Null | Không có giá trị xác định | SQL NULL |
| Missing | Field không xuất hiện | JSON không có key |
| Blank | Chuỗi có nhưng không có ký tự hữu ích | Chuỗi rỗng hoặc chỉ có khoảng trắng |
| Zero | Giá trị số bằng 0 | Số lượng 0 |
| Duplicate | Một giá trị/record xuất hiện nhiều lần | Hai order có cùng nội dung |

Empty collection không phải là collection chứa một phần tử null. Chuỗi rỗng không phải null. Số 0 không phải missing. Test phải phân biệt chúng nếu domain có thể nhận các trạng thái đó.

## 3. Thiết kế một bộ dữ liệu mẫu cơ bản

Giả sử domain có khách hàng và đơn hàng. Một fixture nhỏ:

~~~text
Customers
customer_id | segment
------------|---------
C01         | MEMBER
C02         | GUEST
C03         | MEMBER

Orders
order_id | customer_id | status  | total
---------|-------------|---------|------
O01      | C01         | PAID    | 100
O02      | C01         | PAID    | 50
O03      | C02         | PENDING | 80
O04      | C03         | PAID    | 0
O05      | C03         | PAID    | NULL
~~~

Fixture này cho phép kiểm tra:

- C01 có nhiều order và tổng bằng 150.
- C02 không có order PAID.
- C03 có order total bằng 0 và một total null.
- Có thể kiểm tra inner join, left join và group key.
- Có thể kiểm tra COUNT(*), COUNT(total) và SUM(total) khác nhau.

Expected result cần ghi rõ giả định. Theo semantics SQL thông thường, SUM bỏ qua null; với nhóm chỉ có giá trị null, SUM trả null. COUNT(*) đếm dòng, COUNT(total) chỉ đếm giá trị total không null. Nếu muốn thay null bằng 0, phải viết COALESCE hoặc rule tương đương trong query.

### Tên fixture thể hiện mục đích

Nên đặt tên test theo hành vi:

- empty_orders_returns_no_groups
- paid_orders_group_by_customer
- sum_ignores_null_but_preserves_all_null_group
- duplicate_rows_are_counted_by_bag_semantics
- amount_at_limit_is_included

Tên này giúp reviewer hiểu test đang bảo vệ hợp đồng nào.

## 4. Kiểm thử tập rỗng

Tập rỗng là một đầu vào hợp lệ trong nhiều hệ thống. Nó thường làm lộ lỗi giả định rằng luôn có ít nhất một phần tử.

### Empty collection trong Java

~~~java
List<Integer> values = List.of();

long count = values.stream()
    .filter(value -> value > 10)
    .count();

int sum = values.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

Kết quả count là 0; sum của IntStream rỗng là 0. Nhưng reduce không identity có thể trả Optional.empty. Hãy xác định rõ operation nào có identity và operation nào cần biểu diễn không có kết quả.

~~~java
Optional<Integer> maximum = values.stream()
    .max(Integer::compareTo);
~~~

maximum không có giá trị. Không nên gọi get mà không kiểm tra Optional.

### Empty relation trong SQL

~~~sql
SELECT COUNT(*) FROM orders WHERE status = 'UNKNOWN';
~~~

COUNT(*) trên tập kết quả rỗng trả 0.

~~~sql
SELECT SUM(total) FROM orders WHERE status = 'UNKNOWN';
~~~

SUM trên tập rỗng trả NULL trong SQL. Đây là khác biệt quan trọng giữa COUNT và SUM/AVG/MIN/MAX.

Nếu ứng dụng mong muốn tổng bằng 0, cần biểu đạt điều đó rõ:

~~~sql
SELECT COALESCE(SUM(total), 0)
FROM orders
WHERE status = 'UNKNOWN';
~~~

Test nên phân biệt empty input với input có record nhưng mọi total đều null. Hai trường hợp có thể cho cùng SUM result nhưng COUNT(*) khác nhau.

### Empty trong logic và constraint

Trong logic, phép hội trên tập rỗng thường đúng theo quy ước chân lý hiển nhiên (vacuous truth), còn phép tuyển trên tập rỗng là sai. Trong lập trình, allMatch trên stream rỗng trả true và anyMatch trả false.

~~~java
boolean allPositive = values.stream()
    .allMatch(value -> value > 0);

boolean anyNegative = values.stream()
    .anyMatch(value -> value < 0);
~~~

Với values rỗng, allPositive là true còn anyNegative là false. Nếu domain muốn “phải có ít nhất một phần tử và tất cả đều dương”, cần kiểm tra cả non-empty.

~~~java
boolean nonEmptyAndAllPositive =
    !values.isEmpty() &&
    values.stream().allMatch(value -> value > 0);
~~~

Một tập constraint rỗng thường được xem là SAT vì không có ràng buộc nào bị vi phạm. Test cần phân biệt “không có nghiệm” với “không có điều kiện nào được khai báo”.

### Empty trong desired state

Với controller quản lý tài nguyên, danh sách desired resources rỗng có thể có nghĩa:

- Không cần tạo resource nào.
- Xóa các resource thuộc phạm vi quản lý.
- Không quản lý nhóm resource đó.

Ba ý nghĩa này khác nhau. Một cấu hình rỗng không được tự động hiểu là lệnh xóa nếu API phân biệt field missing, empty list và explicit delete.

### Ma trận test tập rỗng

| Đầu vào | Câu hỏi cần kiểm tra |
|---|---|
| Collection rỗng | Count, sum, all/any, min/max ra sao? |
| Query không có dòng | Aggregate trả 0 hay NULL? |
| Filter loại hết dòng | Có tạo group giả không? |
| Join không có match | Inner join và left join khác nhau thế nào? |
| Rule set rỗng | Default decision là gì? |
| Desired resource list rỗng | No-op hay delete? |

## 5. Kiểm thử giá trị biên

Lỗi thường xuất hiện tại ranh giới của điều kiện: lớn hơn hay lớn hơn hoặc bằng, min/max inclusive hay exclusive, overflow, độ dài tối đa hoặc thời điểm hết hạn.

Với ngưỡng T, hãy kiểm tra tối thiểu:

- T - 1 đơn vị biểu diễn.
- T.
- T + 1 đơn vị biểu diễn.

Đơn vị phải phù hợp với kiểu dữ liệu. Với integer có thể là 1; với decimal có thể là scale nhỏ nhất được domain chấp nhận; với timestamp có thể là 1 millisecond, microsecond hoặc tick tùy độ chính xác.

### Boundary của predicate

~~~sql
SELECT order_id
FROM orders
WHERE total >= 100;
~~~

Fixture nên có total 99, 100 và 101. Expected result gồm 100 và 101. Nếu query đổi thành total > 100, chỉ 101 được chọn.

### Boundary của khoảng

~~~sql
WHERE created_at >= :start_time
  AND created_at < :end_time
~~~

Đây là khoảng nửa mở [start, end). Test cần record đúng start, ngay trước end và đúng end. Cách dùng khoảng nửa mở thường giúp ghép các khoảng thời gian liên tiếp mà không chồng lấn.

Đặc biệt với timestamp, phải xác định timezone, độ chính xác lưu trữ và quy tắc chuyển đổi daylight saving nếu có. Giá trị được serialize với milliseconds nhưng database lưu microseconds có thể gây lỗi tại biên.

### Boundary của số và kiểu dữ liệu

Kiểm tra:

- Giá trị nhỏ nhất/lớn nhất của kiểu.
- Giá trị âm nếu domain có cho phép.
- Số 0.
- Decimal có scale tối đa.
- Phép nhân/cộng có nguy cơ overflow.
- NaN và positive/negative infinity nếu kiểu floating-point được sử dụng.
- Chuyển đổi giữa integer, decimal và floating-point.

Không dùng epsilon tùy tiện để kiểm tra decimal tài chính. Nếu domain yêu cầu decimal chính xác, dùng decimal type và rounding policy được quy định.

### Boundary của chuỗi và collection

Với minLength = 1 và maxLength = 20, test:

- Độ dài 0.
- Độ dài 1.
- Độ dài 20.
- Độ dài 21.
- Ký tự Unicode nhiều byte hoặc ký tự kết hợp.
- Chuỗi chỉ có khoảng trắng.
- Chuỗi chứa ký tự không hợp lệ theo pattern.

Độ dài có thể tính theo byte, UTF-16 code unit, Unicode code point hoặc grapheme cluster. Contract phải nói rõ đơn vị.

### Boundary của số lượng và concurrency

Với giới hạn batch size N, test N-1, N và N+1. Với max retries = 3, test 2, 3 và 4 lần thất bại. Với concurrency limit = 10, test 9, 10 và 11 request đồng thời.

Giá trị đúng tại giới hạn thường là trường hợp dễ bị bỏ sót do dùng sai toán tử hoặc kiểm tra trước/sau khi tăng bộ đếm.

## 6. Kiểm thử dữ liệu trùng

Dữ liệu trùng có nhiều dạng:

- Hai record giống hệt mọi field.
- Hai record cùng business key nhưng khác payload.
- Nhiều dòng có cùng group key.
- Hai rule cùng điều kiện.
- Hai event có cùng event ID.
- Hai resource desired có cùng identity.

Không nên gom mọi dạng thành một test “duplicate”. Mỗi dạng có semantics khác nhau.

### SQL dùng bag semantics mặc định

SQL query thông thường giữ duplicates. Ví dụ:

~~~sql
SELECT status FROM orders;
~~~

Nếu ba dòng có status PAID thì kết quả có ba dòng PAID. DISTINCT mới loại các giá trị trùng trong projection:

~~~sql
SELECT DISTINCT status FROM orders;
~~~

Test cần xác nhận query có chủ đích dùng DISTINCT hay cần giữ số lần xuất hiện.

### COUNT và COUNT DISTINCT

~~~sql
SELECT
  COUNT(*) AS row_count,
  COUNT(customer_id) AS non_null_customer_count,
  COUNT(DISTINCT customer_id) AS unique_customer_count
FROM orders;
~~~

Ba giá trị có thể khác nhau. COUNT(*) đếm dòng; COUNT(column) bỏ null; COUNT(DISTINCT column) đếm giá trị khác nhau không null.

### GROUP BY và dữ liệu trùng

GROUP BY gom nhiều dòng cùng key. Nếu hai order có cùng customer_id, aggregate phải tính cả hai theo đúng semantics.

Một lỗi thường gặp là chuyển dữ liệu sang Set trước khi aggregate, vô tình loại record trùng. Nếu dữ liệu có event lặp nhưng mỗi event là một giao dịch riêng, deduplication có thể làm mất doanh thu hoặc số lượng.

### Join có thể nhân bản dòng

Nếu bảng trái có một record và bảng phải có hai record cùng join key, inner join tạo hai dòng kết quả. Nếu mong muốn một dòng, cần quy tắc chọn bản ghi hoặc aggregate rõ ràng.

Fixture join nên có:

- Một key chỉ có một match.
- Một key có nhiều match.
- Một key không có match.
- Null join key.

### Duplicates trong Java

List giữ thứ tự và duplicates; Set thường loại phần tử trùng theo equals/hashCode hoặc comparator. Test cần xác nhận collection type và equality semantics.

~~~java
List<String> values = List.of("A", "A", "B");

long listCount = values.stream().count();
long distinctCount = values.stream().distinct().count();
~~~

listCount là 3, distinctCount là 2. Nếu object equality không được override đúng, distinct có thể không nhận diện các object có cùng business key.

### Duplicates trong event và desired state

Consumer có thể nhận cùng event nhiều lần do at-least-once delivery. Test phải xác nhận idempotency/deduplication key. Desired-state controller có thể nhận cùng spec nhiều lần; reconcile lặp lại không nên tạo resource trùng nếu thao tác được thiết kế idempotent.

## 7. Kiểm thử null, missing và unknown

Null là nhóm dễ gây sai vì nhiều hệ thống dùng cùng một ký hiệu nhưng semantics khác nhau.

### SQL NULL và three-valued logic

Trong SQL, phép so sánh với NULL thường trả UNKNOWN, không phải TRUE hoặc FALSE:

~~~sql
SELECT *
FROM orders
WHERE total = NULL;
~~~

Predicate này không chọn dòng nào. Để kiểm tra null phải dùng:

~~~sql
WHERE total IS NULL
~~~

hoặc:

~~~sql
WHERE total IS NOT NULL
~~~

Trong WHERE, chỉ dòng có predicate TRUE được giữ; FALSE và UNKNOWN đều bị loại. Do đó:

~~~sql
WHERE NOT (total > 100)
~~~

không chọn dòng có total NULL, vì NOT UNKNOWN vẫn là UNKNOWN.

### NULL trong aggregate

SUM, AVG, MIN và MAX thường bỏ qua giá trị null; COUNT(column) cũng bỏ qua null; COUNT(*) đếm dòng bất kể cột null. Khi không có giá trị non-null, SUM/AVG/MIN/MAX trả NULL theo SQL semantics.

Test nên phân biệt:

- Không có dòng.
- Có dòng nhưng tất cả total null.
- Có cả total null và total bằng 0.
- Có một hoặc nhiều total hợp lệ.

### NULL trong join

Trong equality join thông thường, NULL không bằng NULL; hai null key không match với nhau. Nếu domain muốn null-safe equality, phải dùng toán tử hoặc cú pháp riêng được database hỗ trợ, và test phải gắn với dialect cụ thể.

GROUP BY có quy tắc khác equality join: các dòng có giá trị null ở cùng grouping key được đưa vào cùng một nhóm. Vì vậy, test null join key và test null group key phải là hai test riêng; không suy luận hành vi GROUP BY từ phép so sánh bằng.

### NULL trong constraint của database

Một CHECK constraint thường từ chối biểu thức FALSE, nhưng biểu thức UNKNOWN do NULL có thể được chấp nhận. Ví dụ CHECK (total >= 0) không thay thế NOT NULL nếu total bắt buộc phải có giá trị. Test cần thử total âm, total bằng 0 và total null.

Quy tắc UNIQUE với nhiều giá trị null có khác biệt giữa các database/dialect. Nếu uniqueness là invariant nghiệp vụ, hãy kiểm thử trên database thực tế và cân nhắc biểu diễn invariant rõ hơn thay vì dựa vào giả định chung về null.

### Null trong Java

Java reference có thể là null. Stream pipeline có thể ném NullPointerException nếu method reference hoặc lambda dereference giá trị null:

~~~java
List<String> names = Arrays.asList("Ada", null, "Lin");

long nonNullCount = names.stream()
    .filter(Objects::nonNull)
    .count();
~~~

Optional biểu diễn sự vắng mặt của một giá trị đơn, nhưng không tự thay thế mọi collection có thể chứa null. Optional.empty khác Optional.of("") và khác một field không được gửi trong JSON.

### Null trong JSON và API

Ba payload sau có thể có ý nghĩa khác:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": ""}
~~~

Field missing có thể có nghĩa giữ giá trị cũ trong PATCH; explicit null có thể yêu cầu xóa giá trị; empty string có thể là một giá trị chuỗi hợp lệ hoặc bị validation từ chối. API contract phải quy định rõ.

### Null trong constraint

Một schema có thể cho phép null như một type alternative, hoặc cấm null nhưng vẫn cho phép field optional. Optional field và nullable field là hai trục khác nhau:

- Optional: field có thể không xuất hiện.
- Nullable: nếu xuất hiện, giá trị có thể là null.

Ví dụ JSON Schema:

~~~json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"]
    }
  }
}
~~~

Schema trên cho phép nickname bị thiếu hoặc có giá trị string/null vì field không nằm trong required. Nếu cần bắt buộc field nhưng vẫn nullable, thêm nickname vào required.

## 8. Bảng ma trận dữ liệu kiểm thử

Một ma trận cơ bản có thể dùng làm điểm xuất phát:

| Nhóm | Fixture | Câu hỏi |
|---|---|---|
| Empty | 0 record, filter loại hết | Kết quả rỗng hay default? |
| Singleton | 1 record | Có lỗi giả định nhiều phần tử? |
| Boundary low | Ngay dưới min | Có bị chấp nhận sai? |
| Boundary exact | Đúng min/max | Inclusive hay exclusive? |
| Boundary high | Ngay trên max | Có bị từ chối đúng? |
| Duplicate exact | Hai dòng giống hệt | Có giữ multiplicity? |
| Duplicate key | Cùng key, khác payload | Chọn, gộp hay báo conflict? |
| Null field | Field có giá trị null | Unknown, bỏ qua hay lỗi? |
| Missing field | Không có key | Default, giữ nguyên hay lỗi? |
| Mixed null | Có null và non-null | Aggregate/predicate ra sao? |
| Reordered | Cùng dữ liệu, thứ tự khác | Kết quả có phụ thuộc order? |
| Large/skewed | Nhiều record, key lệch | Có vượt tài nguyên hoặc sai plan? |

Ma trận không phải checklist cứng. Hãy chọn trường hợp theo semantics và rủi ro của domain.

## 9. Tạo fixture có thể tái lập

Một test tốt cần chạy lại được với cùng input và môi trường tương đương.

### Dùng dữ liệu cố định cho test đơn vị

- Ghi rõ record và expected output.
- Dùng ID ổn định.
- Dùng timestamp cố định thay vì clock hiện tại.
- Dùng timezone rõ ràng.
- Không phụ thuộc thứ tự row nếu query không có ORDER BY.
- Không phụ thuộc dữ liệu thật trên môi trường developer.

### Seed cho dữ liệu sinh tự động

Property-based test hoặc performance test có thể sinh dữ liệu. Dùng seed cố định để tái lập lỗi:

~~~java
Random random = new Random(20261209L);
~~~

Khi test thất bại, ghi seed và dữ liệu tối thiểu gây lỗi. Với generator phức tạp, lưu shrunk example để hồi quy.

### Fixture theo builder/factory

Builder giúp tạo dữ liệu rõ mục đích:

~~~java
Order paidOrder(String id, String customerId, BigDecimal total) {
    return new Order(id, customerId, Status.PAID, total);
}
~~~

Không nên ẩn quá nhiều giá trị mặc định trong factory. Test cần đọc được những field nào quan trọng và field nào đang dùng default.

### Tách fixture khỏi môi trường

Integration test có thể cần database hoặc service thật. Dùng container hoặc test environment cô lập, migration/schema version cố định và cleanup rõ. Không để test phụ thuộc record tồn tại từ lần chạy trước.

## 10. Expected result và test oracle

Oracle có thể là:

- Expected rows hoặc collection.
- Expected count hoặc aggregate.
- Expected error code.
- Invariant phải đúng.
- State transition mong đợi.
- Plan property như không tạo duplicate resource.

### So sánh kết quả không phụ thuộc thứ tự

Nếu query không có ORDER BY, SQL không bảo đảm thứ tự output. Test nên so sánh multiset hoặc sort kết quả trong test trước khi so sánh, đồng thời vẫn giữ multiplicity.

Không dùng Set nếu duplicates có ý nghĩa. Set có thể che lỗi query trả thừa hoặc thiếu dòng trùng.

### Kiểm tra kiểu và nullability

Không chỉ so sánh text hiển thị. Kiểm tra data type, decimal scale, timestamp precision, nullability và encoding nếu contract yêu cầu.

### Kiểm tra lỗi

Test negative case nên xác nhận đúng loại lỗi và vị trí phát sinh. Ví dụ constraint violation cần khác parse error; null không hợp lệ cần khác field missing nếu API phân biệt hai trường hợp.

## 11. Kiểm thử SQL query

SQL cần fixture bao phủ bag semantics, null logic, join cardinality và aggregate behavior.

### Ví dụ COUNT và SUM

~~~sql
SELECT
    customer_id,
    COUNT(*) AS rows_count,
    COUNT(total) AS totals_present,
    SUM(total) AS total_sum
FROM orders
GROUP BY customer_id;
~~~

Với fixture:

~~~text
customer_id | total
------------|------
C01         | 100
C01         | 50
C02         | NULL
~~~

Expected:

~~~text
customer_id | rows_count | totals_present | total_sum
------------|------------|----------------|----------
C01         | 2          | 2              | 150
C02         | 1          | 0              | NULL
~~~

Thêm một test không có dòng để kiểm tra aggregate không có GROUP BY: COUNT(*) là 0 và SUM(total) là NULL.

### Join cardinality

Tạo hai dòng cùng customer_id ở bảng bên phải để xác nhận join nhân bản kết quả như mong đợi. Tạo một customer không có order để phân biệt inner join và left join.

### DISTINCT và duplicate

So sánh query có và không có DISTINCT. Nếu dữ liệu đầu vào là event, cần kiểm tra event ID trùng có được deduplicate theo contract hay vẫn được tính hai lần.

### Dialect-specific behavior

Một số chi tiết như null-safe equality, collation, timestamp type và boolean semantics khác nhau giữa database. Test tích hợp phải chạy trên dialect thực tế, không chỉ mock JDBC result.

## 12. Kiểm thử Java Stream và collection pipeline

Java Stream cần test:

- Empty stream.
- Singleton.
- Duplicate values.
- Null element nếu collection cho phép.
- Encounter order.
- Stateful operation.
- Sequential và parallel behavior nếu có.
- Reduction identity và associativity.

### Reduce và identity

~~~java
int sum = values.stream()
    .reduce(0, Integer::sum);
~~~

Với tập rỗng, kết quả là identity 0. Nếu dùng reduce không identity:

~~~java
Optional<Integer> sum = values.stream()
    .reduce(Integer::sum);
~~~

Tập rỗng trả Optional.empty. Hai API có semantics khác nhau và test phải phản ánh lựa chọn đó.

### Duplicate và distinct

Test List giữ duplicate, distinct loại theo equality semantics, và custom object equality theo đúng business key.

### Parallel reduction

Accumulator/combiner cần thỏa contract của collector. Test nhiều cách partition hoặc dùng parallel stream để phát hiện reduction không associative, shared mutable state hoặc phụ thuộc encounter order ngoài ý muốn.

## 13. Kiểm thử logic rules và constraint solver

Với logic/rule engine, fixture nên bao phủ:

- Không có fact.
- Một fact.
- Nhiều fact trùng nhau.
- Fact có field null hoặc thiếu.
- Hai rule cùng khớp.
- Rule không khớp.
- Điều kiện đúng tại biên.
- Constraint mâu thuẫn.
- Nhiều nghiệm và không có nghiệm.

### Phân biệt SAT, UNSAT và UNKNOWN

Một solver có thể trả:

- SAT: tìm được nghiệm.
- UNSAT: chứng minh không có nghiệm.
- UNKNOWN/timeout: chưa xác định được trong giới hạn hiện tại.

UNKNOWN không đồng nghĩa UNSAT. Test phải xác nhận timeout hoặc resource limit không bị diễn giải nhầm thành “không có nghiệm”.

### Duplicate facts

Một số rule engine xem fact như multiset và có thể kích hoạt rule nhiều lần; engine khác loại trùng theo identity hoặc equality. Hãy kiểm tra multiplicity và rule firing count.

### Null và missing facts

Không giả định mọi logic engine dùng SQL three-valued logic. Có engine xem missing là false, có engine dùng unknown, có engine từ chối dữ liệu thiếu. Contract và test phải theo engine cụ thể.

## 14. Kiểm thử DSL và schema validation

Với DSL, JSON/YAML config hoặc schema:

- Tập rỗng có hợp lệ không?
- Field optional có được bỏ không?
- Field nullable có chấp nhận null không?
- Unknown field bị reject hay ignore?
- Duplicate key trong YAML/JSON được xử lý ra sao?
- Boundary của number, string, array có đúng không?
- Enum và pattern có kiểm tra đúng?
- Hai rule trùng tên hoặc hai route trùng điều kiện có conflict không?

Một parser có thể chấp nhận tài liệu về cú pháp nhưng semantic validator phải từ chối do constraint. Test nên phân biệt hai tầng.

### Duplicate key trong document

Một số parser JSON/YAML có thể chấp nhận key trùng và chọn giá trị cuối, trong khi parser khác báo lỗi. Đây là nguồn gây khác biệt giữa validator và runtime. Chọn policy rõ và test bằng parser thật sẽ dùng trong production.

## 15. Kiểm thử desired state và reconcile

Desired-state system nhận mô tả trạng thái mong muốn rồi so sánh với observed state để quyết định hành động.

Fixture cần có:

- Desired rỗng và observed rỗng.
- Desired có resource, observed thiếu.
- Desired và observed khớp.
- Resource tồn tại nhưng cấu hình lệch.
- Resource trùng identity.
- Resource dư không còn trong desired.
- Field missing/null/default.
- API trả timeout hoặc trạng thái quan sát chưa cập nhật.

### Reconcile idempotency

Chạy reconcile nhiều lần với cùng desired và observed state đã ổn định không nên tiếp tục tạo thay đổi không cần thiết. Test nên xác nhận lần đầu tạo/update, lần sau no-op nếu state đã khớp.

### Missing, null và default

Trong một API cấu hình, field không xuất hiện có thể có nghĩa giữ giá trị hiện tại; null có thể có nghĩa xóa; giá trị default có thể được áp dụng khi tạo mới. Test cần bao phủ cả ba.

### Drift và eventual consistency

Observed state có thể cập nhật chậm. Một lần reconcile có thể gửi lệnh tạo resource nhưng lần đọc ngay sau đó vẫn chưa thấy resource. Test cần phân biệt eventual consistency với lỗi thực sự và tránh tạo duplicate do retry mù.

## 16. Boundary kết hợp với duplicates và null

Các nhóm dữ liệu không nên luôn test riêng lẻ. Lỗi phức tạp thường nằm ở giao điểm:

- Hai record trùng key, một record null amount.
- Tập có đúng một record ở max boundary.
- Tập rỗng nhưng parameter là null.
- Nhiều rule cùng priority và một condition unknown.
- Một resource desired có field missing, observed có explicit null.
- Timestamp đúng end boundary và duplicate event ID.

Ví dụ SQL:

~~~sql
SELECT customer_id, COUNT(*), SUM(total)
FROM orders
WHERE total >= :minimum
GROUP BY customer_id;
~~~

Fixture nên có total bằng ngưỡng, một giá trị ngay dưới, hai dòng trùng key, một total null và trường hợp không có dòng thỏa predicate. Một test có thể phát hiện đồng thời lỗi inclusive boundary, duplicate counting và null handling.

Tuy nhiên, không nên làm mọi test quá phức tạp. Giữ test đơn giản cho từng semantics, rồi bổ sung một số test kết hợp để kiểm tra tương tác.

## 17. Property-based testing và generator

Test thủ công phù hợp với ví dụ dễ hiểu. Property-based testing sinh nhiều input để kiểm tra invariant.

Ví dụ property:

- Filter không tạo record mới ngoài input.
- Distinct không tăng số lượng phần tử.
- Sorting giữ nguyên multiset input.
- Sum sau khi chia input thành các partition rồi combine vẫn bằng sum toàn bộ nếu phép toán associative theo semantics.
- Reconcile lặp lại với cùng state ổn định không phát sinh thay đổi mới.
- Constraint solver không báo SAT cho assignment vi phạm constraint.

### Generator cần tạo dữ liệu có cấu trúc

Random data thuần túy có thể ít tạo ra trường hợp biên hoặc duplicates. Generator nên chủ động tạo:

- Tập rỗng và singleton.
- Giá trị sát ngưỡng.
- Duplicate key với payload giống và khác.
- Null/missing theo tỷ lệ có kiểm soát.
- Skewed distribution.
- Chuỗi Unicode và độ dài biên.
- Timestamp sát boundary.

### Shrinking

Khi property thất bại, framework nên rút gọn input để tìm ví dụ nhỏ nhất còn tái hiện lỗi. Lưu lại ví dụ sau shrinking thành regression test cố định.

### Seed và reproducibility

Ghi seed, generator version và input đã shrink. Nếu test phụ thuộc clock, random hoặc external service, inject fixed clock/random/provider giả lập để tái lập.

## 18. Metamorphic testing

Một số query hoặc solver không dễ có expected output cho input lớn. Metamorphic testing kiểm tra quan hệ giữa kết quả của các lần chạy.

Ví dụ:

- Thêm một record không thỏa filter không làm thay đổi output.
- Hoán vị input không làm thay đổi kết quả của phép aggregate không phụ thuộc thứ tự.
- Thêm duplicate record làm COUNT tăng đúng một nếu query giữ bag semantics.
- Thêm record có amount null không làm SUM thay đổi theo SQL semantics, nhưng COUNT(*) tăng.
- Thêm một constraint mới chỉ có thể giữ hoặc thu hẹp tập nghiệm, không mở rộng tập nghiệm.
- Chạy reconcile lần nữa sau khi state đã hội tụ không tạo thêm action.

Metamorphic relation phải dựa trên semantics. Với phép cộng floating-point hoặc query có ORDER BY, hoán vị input có thể không giữ nguyên output theo bit hoặc thứ tự.

## 19. Test data quality và fixture lifecycle

Fixture cũng có thể sai. Trước khi dùng, kiểm tra:

- Primary/business key có duy nhất khi contract yêu cầu.
- Foreign key trỏ tới record tồn tại.
- Timestamp và timezone hợp lệ.
- Decimal không vượt precision/scale.
- Nullability đúng schema.
- Duplicate được tạo có chủ đích.
- Expected output không bị stale khi schema thay đổi.

Khi schema evolution, cập nhật fixture cùng migration. Không dùng một fixture khổng lồ cho mọi test nếu điều đó làm test phụ thuộc lẫn nhau.

### Isolation và cleanup

Integration test nên tạo dữ liệu trong transaction hoặc namespace riêng, cleanup sau khi chạy và không dùng chung ID có thể xung đột với test khác.

Test song song phải tránh chia sẻ mutable fixture hoặc database state không cô lập.

## 20. Lỗi thường gặp khi thiết kế test data

**Chỉ test dữ liệu bình thường.** Lỗi empty, boundary, duplicate và null không được phát hiện. Bổ sung fixture theo nhóm semantics.

**Nhầm empty với null.** Một tập không có record khác tập có record nhưng field null. Tạo test riêng.

**Dùng Set để so sánh mọi kết quả.** Set che duplicate output. Dùng list có thứ tự hoặc multiset tùy contract.

**Không test đúng ngưỡng.** Dùng giá trị ngay dưới, đúng tại và ngay trên threshold.

**Expected result được tạo bằng cùng logic implementation.** Oracle có thể lặp lại cùng lỗi. Tính expected độc lập.

**Fixture phụ thuộc thứ tự ngẫu nhiên.** Chỉ assert order khi DSL/query cam kết order.

**Dùng clock hiện tại.** Test dễ flaky tại ngày mới, timezone hoặc daylight saving. Inject fixed clock.

**Dùng random không seed.** Lỗi khó tái lập. Ghi seed và lưu failing example.

**Mock connector quá đơn giản.** Mock có thể không phản ánh null, pagination, collation hoặc transaction của backend thật. Bổ sung adapter contract tests.

**Bỏ qua duplicates do retry.** Event hoặc reconcile có thể chạy lại. Test idempotency và deduplication.

## 21. Quy trình xây dựng test matrix

Một quy trình thực tế:

1. Đọc contract của operation và liệt kê semantics cần bảo vệ.
2. Phân biệt empty, missing, null, blank và zero.
3. Xác định threshold, min/max, precision và khoảng thời gian.
4. Xác định equality, business key và duplicate policy.
5. Tạo fixture nhỏ cho từng hành vi riêng.
6. Viết expected result độc lập.
7. Thêm test kết hợp các nhóm có rủi ro tương tác.
8. Bổ sung property-based/metamorphic tests cho invariant.
9. Chạy integration test trên connector/dialect thực tế.
10. Lưu seed và minimized example của mọi lỗi đã phát hiện.

### Ví dụ ma trận cho một operation

Operation: tính tổng total của các order PAID có total lớn hơn hoặc bằng minimum.

| Case | Dữ liệu | Expected |
|---|---|---|
| Empty | Không có order | GROUP BY trả 0 dòng; aggregate scalar trả SUM NULL hoặc 0 nếu dùng COALESCE |
| Below boundary | total = minimum - unit | Không được tính |
| Exact boundary | total = minimum | Được tính nếu điều kiện >= |
| Above boundary | total = minimum + unit | Được tính |
| Duplicate | Hai order riêng có cùng total | Cả hai được tính nếu không deduplicate |
| Null total | Order PAID nhưng total NULL | Bị loại khỏi comparison; COUNT(*) và SUM cần phân biệt |
| Wrong status | Order PENDING có total cao | Không được tính |
| All null | Chỉ có order PAID với total NULL | SUM là NULL nếu không COALESCE |
| No match | Có dữ liệu nhưng không order nào thỏa | Không tạo group nếu query GROUP BY không có row |

Ma trận này có thể được hiện thực bằng fixture SQL, collection Java hoặc data generator cho query engine.

## 22. Tự kiểm tra mức độ hiểu

1. Vì sao fixture nhỏ nhưng có tính phân biệt thường hữu ích hơn fixture lớn không có chủ đích?
2. Phân biệt empty, null, missing, blank và zero.
3. Vì sao COUNT(*) và SUM khác nhau trên tập rỗng?
4. Với threshold T, nên test những giá trị nào?
5. SQL bag semantics ảnh hưởng cách so sánh expected result ra sao?
6. Join có thể tạo duplicate output trong trường hợp nào?
7. SQL NULL ảnh hưởng WHERE, NOT và JOIN thế nào?
8. Optional field khác nullable field ra sao?
9. Desired-state controller cần test idempotency và empty desired state như thế nào?
10. Property-based testing và metamorphic testing bổ sung cho fixture thủ công ra sao?
11. Vì sao expected result không nên được tạo bằng cùng implementation đang kiểm thử?
12. Khi nào cần adapter contract test thay vì chỉ mock connector?

Kiểm thử dữ liệu khai báo cần bắt đầu từ semantics, sau đó chọn fixture có thể phân biệt các cách xử lý đúng và sai. Tập rỗng, giá trị biên, duplicates và null là những nhóm nhỏ nhưng có sức phát hiện lỗi lớn; chúng cần được kiểm tra riêng và ở một số tổ hợp có rủi ro cao. Khi kết hợp fixture cố định, property-based testing, metamorphic relation và integration tests trên backend thật, nhóm có thể xác nhận không chỉ rằng chương trình chạy được mà còn rằng nó giữ đúng hợp đồng khi dữ liệu thiếu, lặp, nằm sát ngưỡng hoặc không có giá trị.
