# Ngữ nghĩa bằng nhau, so sánh, thứ tự và quy tắc địa phương hóa

Trong lập trình khai báo, ta thường viết điều kiện như “hai giá trị bằng nhau”, “lấy các bản ghi lớn hơn ngưỡng”, “sắp xếp theo tên” hoặc “chỉ chọn tài nguyên có trạng thái mong muốn”. Những biểu thức trông đơn giản này chỉ cho kết quả đáng tin cậy khi ta hiểu chính xác ý nghĩa của bằng nhau, phép so sánh, thứ tự và cách biểu diễn dữ liệu theo ngôn ngữ hoặc vùng văn hóa.

Hai chuỗi có thể khác byte nhưng được xem là cùng một chữ theo chuẩn Unicode; hai số tiền có cùng giá trị nhưng khác cách ghi số lẻ; hai thời điểm có cùng thời gian tuyệt đối nhưng hiển thị thành ngày khác nhau ở hai múi giờ. Ngược lại, hai tên nhìn giống nhau có thể là hai chuỗi ký tự khác nhau. Nếu đặc tả không nói rõ quy tắc, SQL, Java Stream, bộ suy luận, DSL và controller desired state có thể đưa ra kết quả khác nhau dù mỗi engine đều thực thi đúng ngữ nghĩa riêng của nó.

Bài học này tập trung vào bốn câu hỏi: **khi nào hai giá trị được xem là bằng nhau, phép so sánh có ý nghĩa gì, thứ tự được xác định theo quy tắc nào, và locale ảnh hưởng ra sao đến việc đọc/ghi/hiển thị dữ liệu**.

## 1. Bằng nhau không chỉ có một nghĩa

### Bằng nhau về giá trị và đồng nhất về đối tượng

Trong nhiều ngôn ngữ, cần phân biệt:

- **Đồng nhất (identity):** hai tham chiếu có trỏ tới cùng một đối tượng hay không.
- **Bằng nhau về giá trị (value equality):** hai đối tượng có chứa cùng giá trị theo quy tắc của kiểu dữ liệu hay không.
- **Bằng nhau về cấu trúc (structural equality):** các thành phần tương ứng của hai cấu trúc có bằng nhau theo quy tắc đã chọn hay không.

Ví dụ Java:

```java
String a = new String("hello");
String b = new String("hello");

boolean sameObject = (a == b);      // false: hai đối tượng khác nhau
boolean sameValue = a.equals(b);    // true: nội dung chuỗi bằng nhau
```

Toán tử `==` với kiểu tham chiếu kiểm tra hai tham chiếu có cùng trỏ tới một đối tượng hay không. Phương thức `equals` kiểm tra bằng nhau theo định nghĩa của lớp. Với kiểu nguyên thủy, `==` so sánh giá trị. Do đó, cần biết kiểu dữ liệu trước khi diễn giải một phép so sánh.

Trong một mô hình khai báo, điều kiện “khách hàng đã chọn có giống khách hàng đang đăng nhập không?” có thể mang nghĩa so sánh ID ổn định, so sánh toàn bộ hồ sơ hoặc kiểm tra cùng một đối tượng trong bộ nhớ. Đặc tả phải chọn đúng khái niệm. Thông thường, nghiệp vụ nên so sánh khóa định danh hoặc các thuộc tính có ý nghĩa, không dựa vào việc hai object có cùng địa chỉ bộ nhớ.

### Bằng nhau theo trường và theo ngữ nghĩa nghiệp vụ

Hai bản ghi có thể bằng nhau theo một số trường nhưng khác nhau theo những trường khác. Ví dụ, hai dòng đơn hàng có cùng `product_id` nhưng khác `warehouse_id`, `unit_price` hoặc `lot_number`. Chúng có được xem là cùng một dòng hàng hay không tùy mục đích.

Vì vậy, hãy xác định **khóa so sánh** cho từng nghiệp vụ:

- Khử trùng lặp khách hàng có thể dựa vào `customer_id`.
- Gom nhóm giao dịch có thể dựa vào tài khoản và ngày hạch toán.
- So sánh hai cấu hình triển khai có thể bỏ qua trường thời gian cập nhật tự động.
- So sánh hai địa chỉ có thể cần chuẩn hóa khoảng trắng, cách viết tắt và thành phần địa chỉ trước khi đối chiếu.

Không có một phép `equals` tổng quát phù hợp với mọi mục đích. Một đối tượng có thể bằng nhau theo ID nhưng khác nội dung; bằng nhau theo nội dung hiển thị nhưng khác ID; hoặc tương đương về mặt nghiệp vụ sau khi chuẩn hóa.

### Bằng nhau trong Java: equals và hashCode

Khi một lớp Java định nghĩa `equals`, lớp đó cần tuân thủ hợp đồng cơ bản: phản xạ, đối xứng, bắc cầu, nhất quán và không bằng `null`. Nếu đối tượng bằng nhau theo `equals`, chúng phải có cùng `hashCode`.

```java
record CustomerKey(String tenantId, String customerId) {}

CustomerKey k1 = new CustomerKey("north", "C-17");
CustomerKey k2 = new CustomerKey("north", "C-17");

System.out.println(k1.equals(k2)); // true
```

Với `record`, Java tạo sẵn `equals` và `hashCode` dựa trên các thành phần. Điều này thuận tiện cho khóa giá trị bất biến. Với lớp tự viết, cần chủ động chọn trường tham gia equality; không nên đưa trường có thể thay đổi vào `hashCode` nếu object đang được dùng làm khóa trong `HashMap` hoặc phần tử của `HashSet`.

Nếu hai object được xem là bằng nhau nhưng có `hashCode` khác nhau, các cấu trúc băm có thể không tìm thấy phần tử hoặc chứa bản sao ngoài ý muốn. Đây là lỗi ngữ nghĩa dữ liệu, không chỉ là vấn đề hiệu năng.

### Bằng nhau và thứ tự có thể không thống nhất

Java còn có `Comparable` và `Comparator` để xác định thứ tự. Một comparator có thể trả về 0 cho hai giá trị được xem là tương đương về thứ tự, dù `equals` trả về `false`.

Ví dụ kinh điển là `BigDecimal`:

```java
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.equals(y));       // false: scale khác nhau
System.out.println(x.compareTo(y));    // 0: giá trị số bằng nhau
```

`equals` của `BigDecimal` xét cả giá trị và scale; `compareTo` so sánh giá trị số. Điều này có hệ quả thực tế: `HashSet` dựa trên `equals/hashCode`, còn `TreeSet` dùng thứ tự comparator để nhận diện phần tử trùng theo kết quả so sánh bằng 0. Hai tập hợp có thể cho số phần tử khác nhau với cùng dữ liệu.

Khi định nghĩa kiểu dữ liệu, hãy quyết định liệu `compare(a,b) == 0` có nên tương đương với `a.equals(b)` hay không. Nếu không, ghi rõ hệ quả khi dùng kiểu đó trong sắp xếp, tập hợp có thứ tự và khóa dữ liệu.

## 2. Equality và NULL trong SQL

### NULL là chưa biết, không phải một giá trị thông thường

SQL sử dụng logic ba giá trị trong nhiều biểu thức điều kiện: `TRUE`, `FALSE` và `UNKNOWN`. Một phép so sánh thông thường với `NULL` thường cho `UNKNOWN`:

```sql
SELECT
  NULL = NULL AS ordinary_equality,
  NULL <> 5    AS ordinary_inequality;
```

Các kết quả trên không phải `TRUE` hay `FALSE` theo ngữ nghĩa SQL thông dụng; chúng là `UNKNOWN`. Vì vậy, không dùng `column = NULL` để kiểm tra giá trị thiếu. Hãy dùng:

```sql
SELECT *
FROM customers
WHERE email IS NULL;
```

Trong `WHERE`, chỉ các dòng có điều kiện là `TRUE` được giữ lại. Dòng có điều kiện `UNKNOWN` cũng không xuất hiện. Đây là lý do một phép lọc tưởng như đơn giản có thể loại bỏ dữ liệu mà người viết không dự đoán.

### So sánh null-safe

Một số hệ quản trị hỗ trợ toán tử `IS NOT DISTINCT FROM` để so sánh hai giá trị theo cách xem hai `NULL` là tương đương:

```sql
-- Cú pháp được hỗ trợ bởi một số hệ quản trị; kiểm tra dialect đang dùng.
SELECT *
FROM source_rows s
JOIN target_rows t
  ON s.external_code IS NOT DISTINCT FROM t.external_code;
```

Nếu cả hai mã đều `NULL`, điều kiện null-safe này có thể xem chúng là khớp. Nếu hệ quản trị không hỗ trợ cú pháp đó, cần dùng biểu thức tương đương phù hợp dialect. Đừng tự thay bằng `COALESCE(column, 'UNKNOWN')` nếu `'UNKNOWN'` có thể là một giá trị hợp lệ hoặc làm hai giá trị khác nhau bị gộp lại.

### NULL ảnh hưởng đến tổng hợp và khử trùng lặp

Các hàm tổng hợp như `SUM` thường bỏ qua giá trị `NULL`; `COUNT(column)` đếm các giá trị không null, còn `COUNT(*)` đếm dòng. `GROUP BY` và `DISTINCT` cũng có quy tắc xử lý `NULL` riêng theo SQL. Khi viết báo cáo, cần xác định “không biết số tiền” có được bỏ qua, xem là 0 hay làm cho tổng không hợp lệ.

Ví dụ:

```sql
SELECT
  COUNT(*) AS row_count,
  COUNT(discount_amount) AS known_discount_count,
  SUM(discount_amount) AS total_known_discount
FROM order_discounts;
```

Ba cột trên trả lời ba câu hỏi khác nhau. Đặc tả cần chọn câu hỏi nghiệp vụ muốn trả lời trước khi chọn hàm SQL.

## 3. So sánh chuỗi: ký tự, chuẩn Unicode và quy tắc collation

### Chuỗi giống mắt nhìn chưa chắc giống dữ liệu

Unicode cho phép một ký tự có thể được biểu diễn theo nhiều chuỗi mã. Ví dụ, chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng ký tự cơ sở kết hợp với dấu. Hai chuỗi có thể hiển thị giống nhau nhưng khác dãy code point và khác byte UTF-8.

Để so sánh nhất quán, ứng dụng có thể chuẩn hóa chuỗi về một dạng Unicode như NFC trước khi lưu hoặc so sánh:

```java
import java.text.Normalizer;

String canonical(String value) {
    return Normalizer.normalize(value, Normalizer.Form.NFC);
}
```

Chuẩn hóa Unicode không đồng nghĩa với bỏ dấu, bỏ khoảng trắng hoặc chuyển chữ thường. Đó là những quy tắc khác và chỉ nên áp dụng khi nghiệp vụ yêu cầu. Chẳng hạn, tên người cần giữ dấu; mã định danh có thể áp dụng quy tắc chữ hoa/chữ thường riêng.

### Collation quyết định cách so sánh và sắp xếp văn bản

Collation là tập quy tắc xác định cách so sánh chuỗi, thường bao gồm thứ tự chữ cái, phân biệt hoa/thường và dấu, cùng một số quy ước theo ngôn ngữ hoặc vùng. So sánh nhị phân (binary) dựa trên biểu diễn mã có thể khác với so sánh theo ngôn ngữ.

Ví dụ, thứ tự của `a`, `A`, `á`, `ă`, `đ` hoặc `z` phụ thuộc quy tắc collation. Một số collation xem `A` và `a` tương đương khi so sánh không phân biệt hoa thường; một số collation phân biệt chúng. Một số collation coi chuỗi có dấu gần với chữ cơ sở ở cấp so sánh nhất định, nhưng vẫn phân biệt ở cấp phụ.

Trong SQL, collation có thể được đặt ở cấp cơ sở dữ liệu, bảng, cột hoặc biểu thức tùy hệ quản trị. Cú pháp và hành vi khác nhau giữa các dialect. Vì vậy, không nên giả định mọi cột `VARCHAR` đều được so sánh theo cùng một quy tắc trên mọi môi trường.

```sql
-- Ví dụ khái niệm; tên collation cụ thể phụ thuộc hệ quản trị.
SELECT customer_name
FROM customers
ORDER BY customer_name;
```

Truy vấn trên chỉ có thứ tự theo collation đang áp dụng. Nếu cần thứ tự ổn định cho phân trang hoặc xuất dữ liệu, hãy thêm tiêu chí phụ duy nhất như `customer_id`:

```sql
SELECT customer_id, customer_name
FROM customers
ORDER BY customer_name, customer_id;
```

### Không dùng lower-case như một giải pháp universal

Chuyển mọi chuỗi thành chữ thường trước khi so sánh có vẻ đơn giản, nhưng phép chuyển chữ có thể phụ thuộc locale. Một số ngôn ngữ có quy tắc đặc biệt cho chữ `I` và `i`. Java `String.toLowerCase()` không tham số sử dụng locale mặc định của môi trường; nếu mục tiêu là chuẩn hóa mã kỹ thuật không phụ thuộc ngôn ngữ, cần dùng `Locale.ROOT` hoặc một quy tắc case-folding được xác định rõ.

```java
String normalizedCode = code.toLowerCase(Locale.ROOT);
```

Ngay cả `Locale.ROOT` cũng không thay thế đầy đủ cho Unicode case folding trong mọi yêu cầu so khớp ngôn ngữ. Với tìm kiếm tên người, tên địa danh hoặc văn bản đa ngôn ngữ, nên chọn collation/search analyzer phù hợp thay vì tự viết phép bỏ dấu và chuyển chữ.

### Ký tự hiển thị và ký tự kỹ thuật

Một chuỗi có thể chứa khoảng trắng thường, non-breaking space, zero-width character hoặc ký tự nhìn giống nhau từ các bảng chữ cái khác nhau. Điều này quan trọng khi kiểm tra username, mã sản phẩm, tên miền hoặc mã định danh. Đặc tả nên nói rõ có trim khoảng trắng không, cho phép ký tự điều khiển không, có chuẩn hóa Unicode không và cách phát hiện ký tự gây nhầm lẫn.

Đặc biệt, không nên bỏ qua các ký tự vô hình trong khóa định danh hoặc kiểm tra bảo mật. Hai mã trông giống nhau trên màn hình có thể là hai giá trị khác nhau và dẫn tới lỗi đối chiếu hoặc giả mạo.

## 4. Thứ tự và phép so sánh có thể là toàn phần hoặc từng phần

### Thứ tự toàn phần

Một thứ tự toàn phần cho phép so sánh mọi cặp phần tử: với hai giá trị A và B, ta xác định A đứng trước, B đứng trước hoặc hai giá trị tương đương theo thứ tự. Số nguyên, ngày đã chuẩn hóa và chuỗi theo một collation xác định thường có thể được sắp xếp theo thứ tự toàn phần.

Khi cần sắp xếp, hãy xác định:

- Khóa sắp xếp và chiều tăng/giảm.
- Quy tắc xử lý giá trị null hoặc thiếu.
- Tiêu chí phụ khi hai phần tử bằng nhau ở khóa chính.
- Quy tắc collation nếu khóa là văn bản.
- Độ ổn định của thứ tự khi các khóa bằng nhau.

Trong Java, comparator có thể ghép nhiều tiêu chí:

```java
Comparator<Customer> byRegionThenName =
    Comparator.comparing(Customer::region)
              .thenComparing(Customer::name, String.CASE_INSENSITIVE_ORDER)
              .thenComparing(Customer::id);
```

Đây là ví dụ minh họa. `String.CASE_INSENSITIVE_ORDER` không phải collation ngôn ngữ đầy đủ; nếu tên cần sắp xếp theo tiếng Việt hoặc ngôn ngữ khác, có thể dùng `Collator` với locale phù hợp và thêm ID làm tiêu chí phụ để ổn định thứ tự.

### Thứ tự ổn định và tie-breaker

Một thuật toán sắp xếp ổn định giữ nguyên thứ tự tương đối của phần tử có khóa so sánh bằng nhau trong đầu vào. Tuy nhiên, điều đó không bảo đảm kết quả ổn định giữa các lần chạy nếu thứ tự đầu vào ban đầu không được xác định.

Ví dụ, truy vấn SQL phân trang chỉ sắp xếp theo `created_at` có thể trả các đơn hàng cùng thời điểm theo thứ tự khác nhau giữa các lần truy vấn. Thêm `order_id` duy nhất vào `ORDER BY` tạo ra thứ tự xác định hơn:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
OFFSET 0 ROWS FETCH NEXT 50 ROWS ONLY;
```

Cú pháp phân trang thay đổi theo hệ quản trị, nhưng nguyên tắc vẫn vậy: khóa sắp xếp cần đủ để tạo thứ tự mà ứng dụng dựa vào.

### Thứ tự từng phần

Trong một thứ tự từng phần (partial order), không phải mọi cặp phần tử đều có thể so sánh. Ví dụ, quan hệ “là tập con của” giữa hai tập hợp: `{a}` là tập con của `{a,b}`, nhưng `{a}` và `{b}` không có quan hệ trước/sau theo tiêu chí này.

Tương tự, các trạng thái hoặc ràng buộc trong một hệ logic có thể không có thứ tự tự nhiên. Nếu engine cần sắp xếp để hiển thị, ta phải chọn một tiêu chí bổ sung; không nên giả vờ rằng quan hệ nghiệp vụ vốn có một thứ tự duy nhất.

Trong mô hình constraint, có thể có nhiều nghiệm cùng hợp lệ mà không có nghiệm nào “lớn hơn” nghiệm khác. Khi đó, engine cần mục tiêu tối ưu hoặc quy tắc tie-breaker nếu ứng dụng yêu cầu một kết quả duy nhất.

### Thứ tự không đồng nghĩa với mức ưu tiên

`ORDER BY` sắp xếp kết quả; priority trong scheduler quyết định công việc nào được cấp tài nguyên trước. Hai khái niệm này có thể liên quan nhưng không thay thế nhau. Một truy vấn có thể sắp xếp đơn hàng theo giá trị giảm dần mà không hàm ý đơn giá trị cao phải được xử lý trước trong hệ thống. Đặc tả nên đặt tên riêng cho thứ tự hiển thị, thứ tự xử lý và mức ưu tiên.

## 5. Locale và địa phương hóa ảnh hưởng đến dữ liệu thế nào?

Locale thường kết hợp thông tin ngôn ngữ, vùng và đôi khi hệ chữ viết hoặc biến thể. Ví dụ các locale tag theo BCP 47 như `vi-VN`, `en-US`, `en-GB` có thể chọn quy tắc định dạng, collation và cách hiển thị phù hợp. Locale là ngữ cảnh trình bày và xử lý văn bản; nó không nên tự ý thay đổi ý nghĩa của một giá trị nghiệp vụ đã lưu.

### Số và dấu phân cách

Các vùng khác nhau có thể dùng dấu thập phân và dấu phân nhóm khác nhau. `1,234.56` và `1.234,56` có thể biểu diễn cùng một giá trị số theo hai quy ước. Nếu chương trình parse chuỗi bằng locale mặc định của máy, cùng một đầu vào có thể được hiểu khác nhau khi chạy trên máy khác.

Trong Java, dùng locale tường minh khi phân tích hoặc định dạng dữ liệu dành cho con người:

```java
NumberFormat format = NumberFormat.getNumberInstance(Locale.forLanguageTag("vi-VN"));
String display = format.format(1234567.89);
```

Giá trị nội bộ nên được lưu dưới kiểu số, không lưu chuỗi đã định dạng rồi đem so sánh từ điển. Nếu nhận dữ liệu từ người dùng, parse theo locale đã chọn, kiểm tra lỗi và chuyển thành kiểu số chuẩn trước khi áp dụng quy tắc.

### Tiền tệ và làm tròn

Định dạng tiền tệ phụ thuộc locale và currency: ký hiệu, vị trí ký hiệu, số chữ số thập phân và quy tắc hiển thị. Nhưng tính toán tiền cần dựa trên mã tiền tệ và chính sách làm tròn đã quy định, không dựa vào chuỗi hiển thị.

Ví dụ, `1.234,50 €` là cách trình bày; giá trị nghiệp vụ nên được biểu diễn bằng số thập phân chính xác và mã tiền tệ `EUR`. Không thể so sánh trực tiếp số `100` VND với `100` USD chỉ vì cùng trị số. Cần quy định đơn vị, tỷ giá và thời điểm quy đổi nếu so sánh xuyên tiền tệ.

```java
BigDecimal amount = new BigDecimal("1234.50");
Currency currency = Currency.getInstance("EUR");
```

Không tạo `BigDecimal` từ `double` cho giá trị tiền cần chính xác vì biểu diễn nhị phân của số thực có thể không đúng giá trị thập phân mong muốn. Hãy dùng chuỗi thập phân hoặc một kiểu tiền tệ chuyên dụng và xác định scale/rounding mode ở ranh giới nghiệp vụ.

### Ngày, lịch và múi giờ

Ngày tháng có thể được hiển thị theo thứ tự ngày/tháng/năm hoặc tháng/ngày/năm; một số locale dùng lịch hoặc quy ước khác. Một ngày lịch (`LocalDate`) không giống một thời điểm tuyệt đối (`Instant`). Một thời điểm có thể được hiển thị thành ngày khác nhau tùy múi giờ.

Ví dụ, sự kiện xảy ra gần nửa đêm UTC có thể thuộc ngày hôm trước hoặc hôm sau tại một vùng khác. Nếu đặc tả nói “đơn hàng trong ngày 9”, cần xác định ngày theo múi giờ nào. Nếu nói “trong 24 giờ gần nhất”, đó là khoảng thời gian tương đối so với một instant, không phải ngày lịch.

```java
LocalDate businessDate = LocalDate.now(ZoneId.of("Asia/Ho_Chi_Minh"));
Instant createdAt = Instant.now();
```

Định dạng ngày để hiển thị nên dùng locale phù hợp, nhưng lưu trữ và trao đổi giữa dịch vụ cần định dạng có quy tắc rõ như ISO 8601 cùng offset hoặc UTC. Không parse chuỗi ngày mơ hồ mà không biết locale và múi giờ.

### Ngôn ngữ, chữ hoa/thường và sắp xếp tên

Tên người, địa danh và văn bản tự do cần xử lý khác với mã kỹ thuật. Cùng một tên có thể có dấu, biến thể viết hoa hoặc quy ước thứ tự họ/tên khác nhau. Tìm kiếm không phân biệt hoa thường hoặc bỏ dấu có thể hữu ích, nhưng phải được thiết kế như một chính sách tìm kiếm riêng, tránh ghi đè dữ liệu gốc.

Một cách làm an toàn là giữ nguyên văn bản gốc, tạo khóa tìm kiếm đã chuẩn hóa theo chính sách được công bố, và lưu rõ locale nếu cần. Khi hiển thị, dùng dữ liệu gốc và định dạng theo ngữ cảnh người dùng. Khi định danh, dùng ID ổn định thay cho tên đã địa phương hóa.

### Không dùng bản dịch làm khóa dữ liệu

Tên trạng thái hiển thị như “Đang hoạt động”, “Active” hoặc “Actif” là nhãn cho người dùng. Chúng không nên trở thành giá trị khóa dùng trong logic. Hãy lưu mã ổn định như `ACTIVE` hoặc enum tương ứng rồi ánh xạ sang nhãn theo locale.

Ví dụ:

```json
{
  "status": "ACTIVE",
  "labels": {
    "vi-VN": "Đang hoạt động",
    "en-US": "Active"
  }
}
```

Trong ứng dụng thực tế, bản dịch thường nằm trong resource bundle hoặc hệ thống localization riêng. Điểm chính là biểu thức nghiệp vụ so sánh mã ổn định; locale chỉ chọn nhãn và cách trình bày.

## 6. Cách các engine khai báo áp dụng quy tắc so sánh

### SQL: kiểu dữ liệu, collation và ORDER BY

SQL cho phép so sánh số, ngày, chuỗi và giá trị null theo ngữ nghĩa kiểu dữ liệu. Khi cột là văn bản, collation có thể ảnh hưởng cả equality, phép so sánh và sắp xếp tùy hệ quản trị. Khi cột là số, so sánh phải là số học; tránh lưu số dưới dạng chuỗi nếu cần lọc theo ngưỡng hoặc sắp xếp số.

```sql
SELECT customer_id, display_name
FROM customers
WHERE account_balance >= 1000000
ORDER BY display_name, customer_id;
```

Điều kiện `account_balance >= 1000000` có ý nghĩa số học nếu cột là kiểu số. Nếu cột lưu chuỗi, phép so sánh có thể trở thành so sánh văn bản hoặc cần ép kiểu, gây lỗi dữ liệu và ảnh hưởng chỉ mục. `ORDER BY display_name` phụ thuộc collation; `customer_id` tạo tiêu chí phụ ổn định.

### Java Stream: Comparator và Collator

Java Stream sử dụng các quy tắc so sánh do kiểu dữ liệu hoặc comparator cung cấp. Với thứ tự ngôn ngữ, `Collator` cho phép chọn locale:

```java
Collator vietnamese = Collator.getInstance(Locale.forLanguageTag("vi-VN"));

List<String> sortedNames = names.stream()
    .sorted(vietnamese)
    .toList();
```

Mức phân biệt dấu và hoa/thường có thể điều chỉnh bằng strength của `Collator`. Cần kiểm thử với tập tên đại diện cho ngôn ngữ và chính sách thực tế. Nếu cần thứ tự tái lập giữa các phiên bản JDK hoặc môi trường khác nhau, cần kiểm soát phiên bản dữ liệu locale/ICU hoặc dùng khóa sắp xếp được chuẩn hóa theo hợp đồng đã chọn.

### Logic và constraint: equality là một phần của mô hình

Trong logic, equality có thể biểu đạt hai term cùng chỉ một giá trị hoặc một quan hệ đồng nhất theo mô hình. Trong Prolog, unification tìm cách làm hai term khớp nhau bằng cách gán biến; unification khác với so sánh giá trị đã được đánh giá. Trong constraint solver, ràng buộc `x = y` buộc hai biến có cùng giá trị trong nghiệm; `x < y` xác định quan hệ thứ tự trên miền giá trị.

Nếu biến là chuỗi tên, solver vẫn cần biết so sánh theo code point, chuẩn hóa hay collation. Nếu biến là số tiền, đơn vị và currency phải nằm trong mô hình hoặc được kiểm tra trước. Nếu bỏ qua những điều này, solver có thể tìm nghiệm đúng về mặt toán học nhưng sai với ý nghĩa nghiệp vụ.

### DSL và desired state: tách mã ổn định khỏi nhãn hiển thị

Một DSL nên xác định kiểu dữ liệu, phép so sánh, nullability, locale và mặc định một cách tường minh. Không nên để `>` trên chuỗi được hiểu khác nhau giữa hai môi trường do collation mặc định.

Với desired state, engine so sánh trạng thái thực tế và trạng thái mong muốn. Nếu một trường được chuẩn hóa trước khi so sánh, quy tắc chuẩn hóa phải ổn định. Ví dụ, khác thứ tự key trong JSON có thể không có ý nghĩa; khác thứ tự phần tử trong array có thể có ý nghĩa hoặc không tùy schema. So sánh byte nguyên trạng đôi khi tạo ra thay đổi giả, khiến controller liên tục cập nhật một tài nguyên dù trạng thái ngữ nghĩa không đổi.

## 7. Thiết kế quy tắc equality và localization có thể kiểm thử

### Bước 1: Chọn kiểu dữ liệu đúng

Lưu số dưới kiểu số, ngày dưới kiểu ngày/thời gian, tiền dưới kiểu decimal kèm currency, trạng thái dưới enum hoặc mã ổn định và văn bản theo Unicode. Kiểu dữ liệu giúp engine áp dụng phép toán đúng và tránh so sánh chuỗi theo thứ tự từ điển khi cần thứ tự số học.

### Bước 2: Định nghĩa equality cho từng mục đích

Ghi rõ hai đối tượng được xem là bằng nhau theo ID, theo tập trường, theo nội dung đã chuẩn hóa hay theo collation. Nêu rõ cách xử lý `NULL`, giá trị thiếu, khoảng trắng, hoa/thường, dấu và ký tự Unicode tương đương.

### Bước 3: Định nghĩa thứ tự và tie-breaker

Ghi rõ khóa sắp xếp, chiều, null placement, collation, độ ổn định và khóa phụ. Với phân trang, kết quả nên có thứ tự đủ xác định để không lặp hoặc bỏ sót dòng giữa các trang khi dữ liệu không đổi.

### Bước 4: Tách dữ liệu chuẩn khỏi dữ liệu trình bày

Lưu giá trị chuẩn và mã ổn định. Chỉ định dạng số, ngày, tiền tệ và nhãn theo locale ở ranh giới hiển thị hoặc nhập liệu. Không dùng chuỗi đã dịch làm khóa, không dùng chuỗi định dạng để tính toán.

### Bước 5: Kiểm thử theo locale và trường hợp biên

Tạo bộ dữ liệu gồm:

- Chuỗi Unicode dựng sẵn và chuỗi ký tự kết hợp nhưng hiển thị giống nhau.
- Chữ hoa/thường, dấu, khoảng trắng đặc biệt và ký tự nhìn giống nhau.
- Tên có ký tự đặc thù của ngôn ngữ cần hỗ trợ.
- Số có dấu thập phân và phân nhóm theo nhiều locale.
- Ngày gần nửa đêm, thời điểm chuyển ngày và thời điểm đổi giờ mùa hè ở vùng có áp dụng.
- Giá trị null, giá trị bằng ngưỡng, số tiền có scale khác nhau và nhiều currency.
- Nhiều bản ghi có cùng khóa sắp xếp chính để kiểm tra tie-breaker.

Kiểm tra cả tính đúng của kết quả lẫn tính nhất quán giữa các thành phần: ứng dụng, database, batch job, API và controller. Cùng một quy tắc không nên được triển khai thành nhiều cách hiểu khác nhau.

### Bước 6: Kiểm tra thay đổi môi trường và phiên bản

Locale mặc định của máy, collation của database và dữ liệu Unicode có thể thay đổi theo hệ điều hành, runtime, thư viện hoặc phiên bản nâng cấp. Hãy đặt locale rõ ràng trong cấu hình, ghi nhận collation/version cần thiết và chạy kiểm thử hồi quy khi nâng cấp. Nếu thứ tự sắp xếp được dùng trong phân trang, báo cáo hoặc chữ ký dữ liệu, thay đổi collation có thể làm kết quả thay đổi đáng kể.

## 8. Những hiểu lầm thường gặp

**“Hai chuỗi nhìn giống nhau thì bằng nhau.”** Không luôn đúng. Unicode cho phép nhiều cách mã hóa tương đương về hiển thị; ký tự vô hình và ký tự từ bảng chữ cái khác nhau cũng có thể trông giống nhau.

**“`==` và `equals` trong Java là một.”** Không đúng với object reference. `==` kiểm tra cùng đối tượng; `equals` kiểm tra equality theo định nghĩa lớp.

**“Comparator trả về 0 nghĩa là equals trả về true.”** Không bắt buộc. `BigDecimal` là ví dụ điển hình; cấu trúc có thứ tự như `TreeSet` dùng comparator để quyết định phần tử tương đương.

**“`NULL = NULL` là true trong SQL.”** Không đúng với phép so sánh thông thường. Kết quả là `UNKNOWN`; dùng `IS NULL` hoặc toán tử null-safe phù hợp khi cần.

**“Sắp xếp ổn định luôn cho cùng kết quả giữa các lần chạy.”** Không nếu thứ tự đầu vào không ổn định hoặc comparator không có tie-breaker đủ xác định.

**“Chỉ cần chuyển chuỗi sang chữ thường để so sánh không phân biệt hoa thường.”** Không đủ cho mọi ngôn ngữ. Case mapping và collation phụ thuộc locale và quy tắc Unicode.

**“Locale chỉ ảnh hưởng cách hiển thị.”** Locale còn có thể ảnh hưởng parsing, collation, quy tắc chữ hoa/thường và cách diễn giải ngày tháng. Phải xác định nơi nào dùng locale và nơi nào cần dữ liệu chuẩn không phụ thuộc locale.

**“Có thể dùng chuỗi đã định dạng để tính toán.”** Không nên. Hãy parse về kiểu dữ liệu chuẩn trước khi tính, so sánh hoặc lưu trữ.

## 9. Tự kiểm tra mức độ hiểu

1. Vì sao hai object Java có thể có cùng nội dung nhưng `==` trả về `false`?
2. `BigDecimal("2.0")` và `BigDecimal("2.00")` khác nhau thế nào khi dùng `equals`, `compareTo`, `HashSet` và `TreeSet`?
3. Vì sao `WHERE column = NULL` không thay thế được `WHERE column IS NULL`?
4. Hai chuỗi Unicode có thể hiển thị giống nhau nhưng không bằng nhau theo byte. Ta nên chuẩn hóa ở đâu và cần giữ lại dữ liệu gốc nào?
5. Vì sao `ORDER BY created_at` có thể chưa đủ để phân trang ổn định? Tiêu chí phụ nên là gì?
6. Khi parse `1.234,56`, vì sao phải biết locale? Giá trị sau parse nên được lưu dưới dạng nào?
7. Vì sao trạng thái `ACTIVE` nên được dùng trong logic thay cho nhãn “Đang hoạt động” hoặc “Active”?
8. Khi nâng cấp database hoặc runtime, những kiểm thử nào giúp phát hiện thay đổi collation hoặc locale ngoài ý muốn?

Quy tắc equality, comparison, ordering và localization là một phần của ngữ nghĩa dữ liệu. Khi đặc tả chúng tường minh và nhất quán giữa các engine, truy vấn, pipeline, bộ giải và controller sẽ đưa ra kết quả có thể dự đoán, kiểm thử và vận hành ở nhiều ngôn ngữ, vùng và môi trường khác nhau.
