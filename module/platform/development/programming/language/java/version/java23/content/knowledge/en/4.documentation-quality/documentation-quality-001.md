# Viết mô tả hợp đồng API, đầu vào, đầu ra và ngoại lệ

> **Module:** `JAVA_VERSION_JAVA23` · **Chương:** Chất lượng tài liệu.
>
> **Mục tiêu:** viết Javadoc đủ chính xác để người dùng API biết **được phép truyền gì, nhận kết quả gì, những điều kiện nào khiến lời gọi thất bại**; phân biệt hợp đồng công khai và chi tiết triển khai; dùng Markdown documentation comments (`///`) chuẩn từ Java 23; kiểm tra chất lượng bằng `javadoc`, `javac` và tests dựa trên điều khoản tài liệu.

**Phạm vi hiện hành (29/11/2026):** **JEP 467 — Markdown Documentation Comments** được chuẩn hóa ngay ở **JDK 23** và tiếp tục hỗ trợ trên những JDK mới. Các Javadoc tag `@param`, `@return`, `@throws`, `{@link ...}` và các cách diễn tả precondition/postcondition vẫn có giá trị. **Không cần `--enable-preview`** cho `///`. Chúng ta không dùng API thử nghiệm, flag đã bị xóa hay kỹ thuật Security Manager cũ để kiểm tra hợp đồng.

**Thông điệp cốt lõi:** API documentation không phải phần giải thích code làm *thế nào*; nó là **hợp đồng giữa người gọi và người triển khai** về điều có thể trông đợi, kể cả các trường hợp lỗi. Một câu như “Trả về tổng tiền” là chưa đủ nếu không nói rõ **đơn vị tiền, giá trị âm, làm tròn, số chữ số thập phân, xử lý `null` và tác dụng phụ**.

## 1. Thế nào là một hợp đồng API đủ dùng?

Hợp đồng của một public API là tập những điều người gọi có quyền dựa vào khi tuân thủ các điều kiện được công bố. Chẳng hạn:

~~~text
                 NGƯỜI GỌI
                     │
           Đầu vào + trạng thái ban đầu
                     │
         ┌───────────▼──────────────┐
         │    API có hợp đồng       │
         │ Preconditions            │
         │ Behavior                 │
         │ Postconditions           │
         │ Errors / Exceptions      │
         │ Side effects             │
         └───────────┬──────────────┘
                     │
           Kết quả + trạng thái cuối
                     ▼
                 NGƯỜI GỌI
~~~

Một phương thức public tối thiểu nên trả lời:

| Câu hỏi | Dữ liệu cần diễn đạt | Ví dụ |
| --- | --- | --- |
| **Mục đích** | Hành vi quan sát được | “Tính phí vận chuyển dựa trên tổng đơn hàng.” |
| **Đầu vào hợp lệ** | `null`, khoảng, định dạng, đơn vị, độ dài, tính ổn định của dữ liệu | “`subtotal` không `null`, không âm, tối đa 2 chữ số thập phân.” |
| **Điều kiện tiên quyết** | Yêu cầu trước khi gọi | “`itemCount` trong [1, 100].” |
| **Giá trị trả về** | Meaning, range, `null`/empty, thứ tự, mutability | “Luôn trả `Quote` mới với số tiền scale 2.” |
| **Trạng thái/side effects** | Có ghi file, cập nhật DB, thay đổi input, mạng, logging? | “Không thay đổi collection đầu vào.” |
| **Ngoại lệ** | Loại và **điều kiện** gây ra | “`IllegalArgumentException` nếu quantity ngoài phạm vi.” |
| **Điều kiện môi trường** | Encoding, timezone, threads, I/O, implementation variance | “Đọc file dưới encoding UTF-8.” |
| **Tính đồng thời** | Thread-safety, blocking, caching hoặc synchronization | “Không thay đổi shared state; I/O có thể block.” |

Điều khoản hợp đồng nên **đủ rõ để chuyển thành test**. Nếu đọc một mô tả không thể nghĩ ra đầu vào hợp lệ, đầu vào không hợp lệ và kết quả cần kiểm tra, tài liệu đó thường còn quá mơ hồ.

### 1.1. Hợp đồng khác với lời kể lại source code

**Mô tả yếu:**

~~~java
/// Kiểm tra quantity rồi cộng phí.
public static BigDecimal calculate(BigDecimal subtotal, int quantity) {
    // ...
}
~~~

Câu này chỉ nói **implementation đang làm gì**; nó không giúp người dùng biết:

- Có chấp nhận `null`?
- Có chấp nhận quantity bằng `0` hoặc âm?
- Phí được cộng trước hay sau giảm giá?
- Kết quả có thể âm hoặc `null`?
- Lỗi input dẫn tới return giá trị mặc định hay exception?

**Mô tả theo hợp đồng:**

~~~java
/// Tính tổng cần thanh toán sau khi cộng phí xử lý.
///
/// Kết quả không âm, có đúng hai chữ số thập phân;
/// phương thức không thay đổi các đối tượng đầu vào.
///
/// @param subtotal số tiền trước phí, không `null`, không âm,
///        tối đa hai chữ số thập phân
/// @param quantity số lượng mặt hàng, từ 1 đến 100
/// @return tổng tiền sau phí, không `null`
/// @throws NullPointerException nếu `subtotal` là `null`
/// @throws IllegalArgumentException nếu `subtotal` âm,
///         có hơn hai chữ số thập phân hoặc `quantity` ngoài [1, 100]
public static BigDecimal calculate(
        BigDecimal subtotal, int quantity) {
    // Chỉ là ví dụ về documentation, không phải method hoàn chỉnh.
    throw new UnsupportedOperationException("illustration only");
}
~~~

**Chú ý:** phương thức ở đây **chỉ minh họa cách viết comment**; body `UnsupportedOperationException` chưa tuân thủ mô tả. **Không dùng nó làm code mẫu triển khai**. Phần 7 có một chương trình hoàn chỉnh, trong đó Javadoc và hành vi khớp nhau.

## 2. Precondition, postcondition, invariant và failure behavior

Đây là bốn lớp ý nghĩa nên phân biệt:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Precondition** | Người gọi phải bảo đảm điều gì? | Input không `null`, ngày đúng ISO, items không rỗng |
| **Postcondition** | Nếu lời gọi thành công thì điều gì đúng? | Tổng tiền bằng subtotal + phí; list được trả về không chứa `null` |
| **Invariant** | Điều gì luôn đúng về đối tượng ở trạng thái hợp lệ? | Một `Quote` có các khoản tiền không âm, scale 2 |
| **Failure behavior** | Khi vi phạm hoặc môi trường lỗi, điều gì xảy ra? | Ném `IllegalArgumentException` / `IOException`, không ghi output nửa chừng |

### 2.1. Phân biệt lời hứa “luôn đúng” và “thông thường”

- **Contractual:** “Kết quả **không bao giờ `null`**.”
- **Noncontractual:** “Implementation hiện tại thường dùng `HashMap`.” Không nên hứa thứ tự lặp nếu API không có yêu cầu sắp xếp.
- **Contractual:** “Nếu file không đọc được, ném `IOException`.”
- **Cần giới hạn:** “Phương thức không bao giờ ném exception nào khác.” Java có unchecked exceptions và errors mà thư viện không thể liệt kê tuyệt đối.

Không biến mọi dòng code hiện hành thành một lời hứa công khai. Việc **document một chi tiết triển khai** như tên collection cụ thể hoặc thuật toán cache có thể khiến thay thế implementation vô tình trở thành breaking change về mặt tài liệu, dù method signature không đổi.

### 2.2. Hợp đồng phải quan sát được

Một test đáng tin nên kiểm tra những điều như:

~~~text
Given input: subtotal = 120.00, quantity = 2, express = false
When: quote(...)
Then: fee = 0.00, total = 120.00
And: returned Quote is non-null, amounts scale 2
And: original BigDecimal/input unchanged
~~~

Nếu muốn kiểm tra hiệu năng, phải có **yêu cầu định lượng và bối cảnh đo**; đừng ghi “luôn nhanh”, “constant time” hoặc “thread-safe” khi chưa có cơ sở. Với API liên quan bảo mật/mật mã, claims như “constant time” cần bằng chứng chuyên môn, không chỉ qua Javadoc.

## 3. Viết câu mở đầu và cấu trúc Javadoc Markdown `///`

Trong JDK 23+, Markdown doc comment là các **dòng liên tiếp** bắt đầu bằng `///`. Dòng trống *bên trong* nội dung nên được viết thành một dòng `///` trống:

~~~java
/// Tìm một bản ghi theo mã định danh.
///
/// Kết quả rỗng nếu không tìm được; không ném lỗi khi
/// `id` hợp lệ nhưng chưa tồn tại.
///
/// @param id mã cần tìm, không `null` hoặc rỗng
/// @return một `Optional` chứa bản ghi nếu tìm thấy
/// @throws NullPointerException nếu `id` là `null`
/// @throws IllegalArgumentException nếu `id` rỗng
Optional<String> findById(String id) {
    // Đoạn minh họa cấu trúc comment, chưa phải implementation.
    throw new UnsupportedOperationException("illustration only");
}
~~~

**Quy tắc hiện hành:**

1. **Câu đầu** phải mô tả điều API thực hiện. JavaDoc dùng câu đầu ở **summary tables/index**, vì vậy nên ngắn gọn và có ý nghĩa.
2. Phần **main description** tiếp tục giải thích những cam kết mà caller cần biết: đơn vị, thứ tự, tác dụng phụ, quy tắc cạnh biên.
3. Sau **block tag đầu tiên** như `@param`, main description đã kết thúc; phần còn lại thuộc block tags.
4. Đặt `///` **trước annotation/modifier/token đầu tiên của khai báo**. Nếu comment bị chèn giữa `@Override` và `public`, nó không gắn đúng vào khai báo.
5. Markdown code spans, links và code fences không khiến `@param` trong vùng literal bị xử lý thành Javadoc tag.
6. `/** ... */` vẫn được hỗ trợ; không cần đổi toàn bộ tài liệu cũ ngay. Chỉ một comment gần declaration nhất được nhận làm tài liệu element.

**Không cần** `--enable-preview` cho `///` ở JDK 23 hoặc những JDK mới. Tính năng được chuẩn hóa theo **JEP 467**. Khi source dùng một preview feature khác, flag preview chỉ dành cho feature **đó**, không vì Javadoc Markdown.

### 3.1. Tóm tắt dễ đọc hơn tên phương thức

| Câu đầu yếu | Câu đầu tốt hơn |
| --- | --- |
| “Method để lấy invoice.” | “Trả về hóa đơn có ID đã cho nếu tồn tại.” |
| “Set giá trị.” | “Thay thế thời gian chờ của các request bắt đầu sau lời gọi này.” |
| “Tính toán price.” | “Tính tổng tiền bằng VND, làm tròn đến đồng gần nhất.” |
| “Parse ngày.” | “Phân tích ngày ISO-8601, từ chối ngày không hợp lệ.” |
| “Lưu file.” | “Ghi nội dung UTF-8 vào file đích và thay thế nội dung cũ.” |

Câu thứ hai vẫn phải được hỗ trợ bởi **các điều khoản chi tiết**: input bounds, failure, overwrite policy, locale/zone, scale hoặc rounding mode. Đừng chỉ thay cách viết câu đầu rồi tuyên bố hợp đồng đã đủ.

## 4. Tài liệu đầu vào: `@param` phải nói điều kiện, không nhắc lại kiểu

**Cú pháp** `@param name mô tả`; tên parameter phải khớp tên trong Java declaration. Với generic method, dùng `@param <T> mô tả type parameter`.

Ví dụ:

~~~java
/// Chọn các tên phù hợp tiền tố.
///
/// @param <T> kiểu đối tượng trong collection kết quả
/// @param values danh sách nguồn, không `null`,
///        không chứa phần tử `null`
/// @param prefix tiền tố để kiểm tra, không `null`;
///        chuỗi rỗng chọn mọi phần tử
/// @return danh sách mới, giữ thứ tự nguồn, không `null`
<T> List<T> filterByPrefix(List<T> values, String prefix) {
    throw new UnsupportedOperationException("illustration only");
}
~~~

Đây chỉ là **ví dụ về tag và mô tả**, không phải implementation; với kiểu generic bất kỳ, giả thiết “tên” cần thiết kế một `Function<T,String>` hoặc ràng buộc kiểu cụ thể trước khi triển khai. Đừng sao chép signature không đầy đủ đó vào production.

### 4.1. Bảng câu hỏi kiểm tra cho từng parameter

| Nhóm input | Cần ghi gì? | Ví dụ hợp đồng |
| --- | --- | --- |
| Object reference | `null` hợp lệ? Nếu không thì exception? | `customer` không được `null` |
| Text | Trimming, case sensitivity, blank, độ dài, Unicode? | Cho phép `"  A-01  "` và chuẩn hóa thành `"A-01"` |
| Number | Min/max, inclusive/exclusive, đơn vị, overflow? | `quantity` trong [1, 100] |
| Decimal | Scale, rounding, cách biểu diễn | `amount` không âm và có tối đa 2 chữ số thập phân |
| List/map | `null` elements, duplicates, empty, ordering? | Duplicates bị loại, giữ thứ tự xuất hiện đầu |
| Path/URI | Relative path, charset, schema, tác dụng phụ? | Đọc file bằng UTF-8; không tạo file |
| Time | `Instant`, `LocalDate`, `ZoneId`, DST semantics? | Deadline tính theo `Instant` UTC |
| Enum/flags | Giá trị nào hợp lệ, combinations? | `express=true` không áp dụng miễn phí vận chuyển |
| Callback | Có thể gọi bao nhiêu lần, có gọi lại đồng thời? | Callback có thể được gọi nhiều lần |
| Mutable object | Có sửa/giữ reference sau return? | Không sửa và không lưu reference collection của caller |

### 4.2. `null` và collection rỗng là hai trường hợp khác nhau

Không viết mơ hồ:

~~~text
@param items các phần tử cần xử lý
@return danh sách kết quả
~~~

Hãy viết theo một trong những chính sách **đã được code thực hiện thật**:

- **Chính sách A:** `items == null` → `NullPointerException`; `items.isEmpty()` → danh sách rỗng.
- **Chính sách B:** `items == null` và danh sách rỗng cùng được coi là “không có dữ liệu”. Chỉ chọn nếu nghiệp vụ thực sự cần và triển khai đúng.
- **Chính sách C:** phần tử `null` bị bỏ qua (hoặc bị từ chối), nhưng phải mô tả riêng, không suy từ chính sách collection `null`.

Không thể kết luận một method “hỗ trợ `null`” chỉ từ type reference trong Java; Java mặc định không gắn nullability vào type system cho mọi public API. Nếu dự án dùng nullness annotations của công cụ riêng, phải **nói rõ tập annotation/toolchain**; không giả định có một annotation `@NonNull` duy nhất trong Java SE.

### 4.3. Giá trị giới hạn và bao hàm biên

Với range, ghi rõ **có bao gồm endpoints không**:

- `count` trong **[1, 100]** là `1 <= count <= 100`.
- `rate` trong **[0, 1)** là `0 <= rate < 1`.
- `index` trong **[0, size)** là các chỉ số của collection.
- `amount` **không âm** khác **dương**: `0` có thể được chấp nhận.
- `LocalDate` là ngày lịch, **không** phải một thời điểm có múi giờ.

Một lỗi phổ biến là tài liệu ghi “count từ 1 đến 100” nhưng implementation dùng `count < 100`; đây là **lỗi hợp đồng**, không phải lỗi câu chữ. Chuyển từng boundary thành test.

## 5. Đầu ra và `@return`: ý nghĩa hơn kiểu dữ liệu

Với method trả giá trị khác `void`, tài liệu nên có `@return`. Những điều quan trọng không thể nhìn hết từ method signature:

| Dạng trả về | Điều cần nói |
| --- | --- |
| `int` hoặc `long` | Đơn vị, phạm vi, overflow/giới hạn, sentinel |
| `BigDecimal` | Currency/scale/rounding; giá trị có thể âm? |
| `String` | Encoding khi xuất ra ngoài, chuẩn hóa, case, có thể rỗng? |
| `Optional<T>` | `empty` nghĩa là “không tìm thấy” hay “chưa tính”? |
| `List<T>` | Thứ tự, duplicates, mutability, có thể chứa `null`? |
| `Map<K,V>` | Key/values `null`, ordering, snapshot/live view |
| `Stream<T>` | Lazy, single-use, thứ tự, đóng resource, side effects |
| `CompletableFuture<T>` | Kết quả khi hoàn tất, exceptional completion, cancellation |
| `Path`/`URI` | Absolute/relative, normalization, existence, ownership |
| `record` | Ý nghĩa từng component và các invariants của kết quả |

**Không hứa “trả về `ArrayList`” chỉ vì đang dùng `new ArrayList<>()`**, nếu caller không cần phụ thuộc implementation. Hãy hứa những tính chất có chủ đích như **modifiable/unmodifiable**, **thứ tự**, **snapshot** và **không chứa null**.

### 5.1. “Không trả `null`” và `Optional`

Một finder có thể chọn:

~~~java
/// Tìm đối tượng theo ID.
///
/// @param id mã đối tượng, không `null`
/// @return `Optional.empty()` khi ID hợp lệ nhưng không có kết quả;
///         ngược lại chứa đối tượng không `null`
/// @throws NullPointerException nếu `id` là `null`
Optional<Order> find(String id) { /* implementation */ }
~~~

Đoạn trên **chỉ minh họa hợp đồng**, trong đó `Order` và method body phải do project định nghĩa. **Không dùng `Optional` cho một argument bất hợp lệ** nếu contract nói trường hợp đó phải ném exception. `Optional.empty()` thường biểu diễn **sự vắng mặt hợp lệ**, không phải cơ chế giấu lỗi I/O.

### 5.2. Snapshot hay live view?

~~~text
List<String> result = api.getNames();

SNAPSHOT:
  result không thay đổi khi dữ liệu bên trong api tiếp tục thay đổi.

LIVE VIEW:
  result phản ánh các thay đổi của api và có thể có quy tắc
  đồng thời/iterator riêng.
~~~

Hai trường hợp có cùng chữ ký `List<String>`. Nếu thư viện cho phép caller thay đổi kết quả, phải mô tả tác động. Nếu kết quả là **unmodifiable snapshot**, nên ghi rõ:

> Trả về danh sách không thể sửa đổi, lưu theo thứ tự xuất hiện đầu tiên; thay đổi collection gốc sau lời gọi không ảnh hưởng kết quả.

Phương thức `List.copyOf(...)` là một lựa chọn hợp lệ để tạo unmodifiable list, nhưng nó **từ chối phần tử `null`** và với đầu vào đã unmodifiable có thể tái sử dụng instance; do đó không nên hứa **“luôn tạo một instance mới”** nếu code chỉ dùng `List.copyOf`.

### 5.3. Định dạng máy và chuỗi hiển thị

Tài liệu của API trả ngày/số/tiền cần nêu:

- Trả về **`Instant`** hay **`LocalDate`**? Hai type không thay thế nhau.
- Một số tiền là **VND/USD**, scale và rounding theo quy tắc nào?
- Một chuỗi ngày là **ISO-8601 machine format** hay định dạng theo `Locale`?
- Múi giờ mặc định lấy từ OS/JVM hay caller cung cấp `ZoneId`?

Các mẫu ngày, tên tháng và dấu phân tách số theo **CLDR/tzdb** có thể thay đổi theo bản JDK. Đừng công bố “luôn trả chuỗi giống nhau ở mọi JDK” nếu dùng `DateTimeFormatter.ofLocalized...` hoặc `NumberFormat` mà không cố định hợp đồng.

## 6. Ngoại lệ: `@throws` mô tả lý do xảy ra, không chỉ tên class

**Cú pháp:** `@throws ExceptionType điều kiện cụ thể`.

| Nhóm | Ví dụ | Cách viết hợp đồng |
| --- | --- | --- |
| **Checked** | `IOException`, `SQLException` | Khai báo `throws` trong signature; tài liệu giải thích trường hợp lỗi |
| **Unchecked — input** | `NullPointerException`, `IllegalArgumentException` | Mô tả điều kiện input khiến lỗi xuất hiện |
| **Unchecked — state** | `IllegalStateException` | Nêu trạng thái nào cấm hành động |
| **Unchecked — index** | `IndexOutOfBoundsException` | Nêu phạm vi index đúng |
| **Unchecked — unsupported** | `UnsupportedOperationException` | Chỉ khi một thao tác không được hỗ trợ theo contract |
| **Error** | `OutOfMemoryError`, `StackOverflowError` | Thường **không** đưa vào hợp đồng API thông thường, vì nằm ngoài tình trạng kiểm soát |

### 6.1. Checked exceptions phải được giải thích

Ví dụ:

~~~java
/// Đọc dòng đầu tiên của file văn bản bằng UTF-8.
///
/// @param path đường dẫn file, không `null`
/// @return `Optional.empty()` nếu file tồn tại nhưng rỗng;
///         ngược lại chứa dòng đầu tiên (có thể là chuỗi rỗng)
/// @throws NullPointerException nếu `path` là `null`
/// @throws IOException nếu không mở, giải mã hoặc đọc được file
public static Optional<String> firstLine(Path path) throws IOException {
    // implementation trong ví dụ hoàn chỉnh ở mục 7
    throw new UnsupportedOperationException("illustration only");
}
~~~

Chỉ ghi `@throws IOException lỗi I/O` là quá chung; ít nhất nên nói **mở, giải mã hoặc đọc file**. Nếu dùng mã máy quan trọng, có thể bổ sung policy về retry, partial file, encoding và đóng resource.

**Cơ chế của Javadoc:** nếu checked exception có trong `throws` clause nhưng thiếu `@throws`, standard doclet có thể vẫn đưa tên exception vào phần HTML **không có mô tả**. Một trang có tên exception **không đồng nghĩa tài liệu đã đủ chi tiết**.

### 6.2. Unchecked exceptions vẫn đáng được mô tả

~~~java
/// Truy cập một phần tử theo vị trí.
///
/// @param index chỉ số, trong [0, size)
/// @return phần tử tại vị trí đã cho
/// @throws IndexOutOfBoundsException nếu `index` nằm ngoài phạm vi
T get(int index);
~~~

Đoạn trên là **signature minh họa trong interface generic**. Không bắt buộc khai báo `throws IndexOutOfBoundsException` trong method signature vì đây là unchecked exception; vẫn có thể và nên viết `@throws` nếu caller cần biết/điều chỉnh input.

**Không suy rằng chỉ có các unchecked exceptions đã liệt kê mới được ném.** Ví dụ lỗi do resource, lỗi JVM hoặc các lớp bên dưới có thể phát sinh. Tài liệu cần mô tả các exceptions nằm trong **hợp đồng có chủ đích**, không phải cố đưa mọi exception từng xuất hiện trong stack trace vào API.

### 6.3. Phân biệt invalid input và absence

| Tình huống | Hợp đồng được đề xuất | Tại sao |
| --- | --- | --- |
| `id == null` nhưng contract yêu cầu ID | `NullPointerException` | Lỗi gọi API |
| `id == ""` và contract không cho rỗng | `IllegalArgumentException` | Sai precondition |
| ID hợp lệ nhưng không có bản ghi | `Optional.empty()` | Sự vắng mặt hợp lệ |
| Không thể kết nối DB | Exception hoặc exceptional completion | Lỗi hạ tầng, không phải “không tìm thấy” |
| File có tồn tại nhưng rỗng | `Optional.empty()` theo contract cụ thể | Không có dòng dữ liệu |
| File không tồn tại | `IOException` hoặc subtype `NoSuchFileException` | Không giả mạo empty content |
| Validation fail và có nhiều lỗi | Chọn mô hình exception/result rõ ràng | Caller có thể xử lý nhất quán |

Một API lẫn lộn “không tìm thấy”, “input sai” và “hạ tầng hỏng” bằng cách trả `null` cho tất cả sẽ khiến caller khó retry, log và phân biệt dữ liệu thực.

### 6.4. Exception conditions có thể chồng lấn

Giả sử `subtotal` vừa có scale lớn hơn 2 vừa mang giá trị âm. Hợp đồng có thể mô tả **cả hai điều kiện** dẫn tới `IllegalArgumentException`. Khi có nhiều điều kiện sai, API không nhất thiết bảo đảm **thứ tự kiểm tra** nếu contract không quy định. Đừng viết unit test phụ thuộc vào đúng **nội dung message** của exception nếu message không được công bố như public contract.

## 7. Chương trình mẫu hoàn chỉnh: tài liệu khớp hành vi Java 23

**Tệp:** `ApiContractDemo.java` · **Yêu cầu:** JDK 23+ · **Trạng thái:** Java chuẩn; Javadoc Markdown từ JDK 23. Không cần preview, external dependencies hay database.

Ví dụ bao gồm: phương thức tính phí, phương thức chuẩn hóa collection, phương thức đọc file có checked exception và một record kết quả. Tất cả điều khoản được triển khai để có thể chuyển thành kiểm thử.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

/// Các thao tác minh họa cách viết hợp đồng API rõ ràng.
///
/// Mỗi method công bố đầu vào hợp lệ, kết quả và ngoại lệ.
///
/// @since 1.0
public final class ApiContractDemo {
    private ApiContractDemo() { }

    /// Kết quả báo giá vận chuyển bất biến.
    ///
    /// Các khoản tiền không âm, có scale bằng 2.
    ///
    /// @param subtotal tiền hàng đã chuẩn hóa, không âm
    /// @param shippingFee phí vận chuyển, không âm
    /// @param grandTotal tổng tiền hàng và phí, không âm
    public record Quote(
            BigDecimal subtotal,
            BigDecimal shippingFee,
            BigDecimal grandTotal) {

        /// Tạo báo giá hợp lệ từ ba khoản tiền.
        ///
        /// @param subtotal tiền hàng, không âm, scale bằng 2
        /// @param shippingFee phí vận chuyển, không âm, scale bằng 2
        /// @param grandTotal tổng bằng hai khoản trên, scale bằng 2
        /// @throws NullPointerException nếu một khoản tiền là `null`
        /// @throws IllegalArgumentException nếu có khoản âm,
        ///         sai scale hoặc tổng không bằng tiền hàng cộng phí
        public Quote {
            Objects.requireNonNull(subtotal, "subtotal");
            Objects.requireNonNull(shippingFee, "shippingFee");
            Objects.requireNonNull(grandTotal, "grandTotal");
            if (subtotal.signum() < 0 || shippingFee.signum() < 0
                    || grandTotal.signum() < 0) {
                throw new IllegalArgumentException("negative amount");
            }
            if (subtotal.scale() != 2 || shippingFee.scale() != 2
                    || grandTotal.scale() != 2
                    || grandTotal.compareTo(
                            subtotal.add(shippingFee)) != 0) {
                throw new IllegalArgumentException("invalid quote");
            }
        }
    }

    /// Tính tổng tiền sau khi cộng phí vận chuyển.
    ///
    /// Đơn vị: **USD**, chỉ xét tổng tiền hàng; không tính thuế.
    /// Đơn tiêu chuẩn (không express) được miễn phí vận chuyển
    /// khi subtotal ít nhất 100.00 USD. Phí thường là 2.50 USD,
    /// phí express luôn là 8.00 USD.
    ///
    /// Kết quả luôn chứa tiền có scale 2; không tự làm tròn
    /// input có hơn hai chữ số thập phân.
    /// Không thay đổi trạng thái của caller.
    ///
    /// @param subtotal tiền hàng USD, không `null`, không âm,
    ///        có tối đa 2 chữ số thập phân
    /// @param itemCount số mặt hàng, từ 1 đến 100
    /// @param express `true` để chọn giao hàng nhanh, không miễn phí
    /// @return `Quote` không `null`, tổng bằng tiền hàng cộng phí
    /// @throws NullPointerException nếu `subtotal` là `null`
    /// @throws IllegalArgumentException nếu `subtotal` âm,
    ///         có hơn 2 chữ số thập phân hoặc `itemCount` ngoài [1, 100]
    public static Quote quote(
            BigDecimal subtotal, int itemCount, boolean express) {
        Objects.requireNonNull(subtotal, "subtotal");
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("negative subtotal");
        }
        if (subtotal.scale() > 2) {
            throw new IllegalArgumentException("too many decimal places");
        }
        if (itemCount < 1 || itemCount > 100) {
            throw new IllegalArgumentException("invalid itemCount");
        }

        BigDecimal normalized =
                subtotal.setScale(2, RoundingMode.UNNECESSARY);
        BigDecimal fee;
        if (express) {
            fee = new BigDecimal("8.00");
        } else if (normalized.compareTo(
                new BigDecimal("100.00")) >= 0) {
            fee = new BigDecimal("0.00");
        } else {
            fee = new BigDecimal("2.50");
        }
        return new Quote(normalized, fee, normalized.add(fee));
    }

    /// Chuẩn hóa mã, bỏ phần tử trùng và giữ thứ tự xuất hiện đầu.
    ///
    /// Mỗi mã được `strip()` hai đầu; so sánh mã **phân biệt**
    /// chữ hoa và chữ thường. Input rỗng trả danh sách rỗng.
    /// Không sửa collection truyền vào; kết quả là danh sách
    /// không thể sửa đổi, không chứa `null` và không phụ thuộc
    /// vào các thay đổi tiếp theo của input.
    ///
    /// @param input danh sách mã, không `null`; các phần tử
    ///        cũng không được `null` hoặc chỉ gồm whitespace
    /// @return danh sách không thể sửa đổi, giữ thứ tự mã đầu tiên
    /// @throws NullPointerException nếu list hoặc một mã là `null`
    /// @throws IllegalArgumentException nếu một mã rỗng sau `strip()`
    public static List<String> normalizedIds(List<String> input) {
        Objects.requireNonNull(input, "input");
        LinkedHashSet<String> unique = new LinkedHashSet<>();
        for (String raw : input) {
            Objects.requireNonNull(raw, "id");
            String id = raw.strip();
            if (id.isEmpty()) {
                throw new IllegalArgumentException("blank id");
            }
            unique.add(id);
        }
        return List.copyOf(unique);
    }

    /// Đọc dòng đầu tiên của file văn bản UTF-8.
    ///
    /// File tồn tại nhưng không có dòng nào được coi là
    /// kết quả vắng mặt; dòng đầu trống vẫn là chuỗi rỗng.
    /// Phương thức không tạo hoặc thay đổi file và đóng
    /// tài nguyên đọc trước khi trả về.
    ///
    /// @param file đường dẫn file, không `null`
    /// @return `Optional.empty()` nếu file rỗng; ngược lại
    ///         chứa dòng đầu tiên, không gồm ký tự kết thúc dòng
    /// @throws NullPointerException nếu `file` là `null`
    /// @throws IOException nếu không mở, giải mã hoặc đọc được file
    public static Optional<String> firstLine(Path file)
            throws IOException {
        Objects.requireNonNull(file, "file");
        try (BufferedReader reader = Files.newBufferedReader(
                file, StandardCharsets.UTF_8)) {
            return Optional.ofNullable(reader.readLine());
        }
    }

    /// Chạy một số tình huống hợp lệ để minh họa hợp đồng.
    ///
    /// @param args tham số dòng lệnh, không được sử dụng
    public static void main(String[] args) {
        Quote result = quote(new BigDecimal("120.00"), 2, false);
        System.out.println(result);
        System.out.println(normalizedIds(
                List.of(" A-01 ", "B-02", "A-01")));
    }
}
~~~

**Đầu ra dự kiến:**

~~~text
Quote[subtotal=120.00, shippingFee=0.00, grandTotal=120.00]
[A-01, B-02]
~~~

Lệnh học tập trên **full JDK 23** hoặc JDK mới hơn:

~~~bash
java --version
javac --release 23 -encoding UTF-8 ApiContractDemo.java
java ApiContractDemo
javadoc -encoding UTF-8 -Xdoclint:all -d docs ApiContractDemo.java
~~~

**Giải thích cách chạy:** `javac --release 23` cần compiler hỗ trợ Java 23; `javadoc` là tool thuộc **JDK bạn đang chạy lệnh** và có thể thêm checks theo phiên bản. Nếu project thực tế còn target JDK 21, **không** mang `///` vào toolchain Javadoc cũ rồi cho rằng JEP 467 đã tồn tại ở JDK 21.

### 7.1. Đối chiếu từng điều khoản với code

| Điều khoản Javadoc | Đường thực thi trong source |
| --- | --- |
| `subtotal` không được `null` | `Objects.requireNonNull(subtotal, ...)` |
| Không âm | `subtotal.signum() < 0` → `IllegalArgumentException` |
| Tối đa 2 chữ số thập phân | `subtotal.scale() > 2` → từ chối |
| `itemCount` trong [1, 100] | Range checks hai đầu |
| Không âm thầm làm tròn | `setScale(2, RoundingMode.UNNECESSARY)` sau validation |
| Miễn phí khi standard và từ 100.00 | `!express` nhánh chọn phí 0.00 |
| Express luôn có phí 8.00 | Nhánh `express` đi trước logic miễn phí |
| Kết quả scale 2 | `normalized` và `fee` đều scale 2 |
| Duplicates bị loại, giữ thứ tự đầu | `LinkedHashSet` |
| Kết quả list không sửa được | `List.copyOf(unique)` |
| File rỗng trả `Optional.empty()` | `Optional.ofNullable(reader.readLine())` |
| File không mở/đọc được ném `IOException` | `Files.newBufferedReader` / `readLine` |
| Reader được đóng | `try-with-resources` |

**Ranh giới minh bạch:** record `Quote` có **compact constructor** kiểm tra tất cả components ngay tại lúc tạo, kể cả khi caller dùng `new Quote(...)` thay vì `quote(...)`. Nhờ đó câu “các khoản tiền không âm, scale 2” là **invariant thật sự của kiểu dữ liệu**, không chỉ là điều kiện đúng ngẫu nhiên ở một factory. `Objects.requireNonNull` từ chối null; phần kiểm tra value, scale và phép cộng giữ invariant.

### 7.2. Phản ví dụ: viết invariant nhưng không bảo đảm khi tạo record

Nếu chỉ có record dưới đây mà lại **hứa trong Javadoc** “mọi đối tượng đều có tổng đúng và các khoản tiền không âm” thì đó là **hợp đồng sai**, vì canonical constructor mặc định không kiểm tra các quan hệ này:

~~~java
// Phản ví dụ: chỉ lưu dữ liệu, KHÔNG enforce business invariants.
record UncheckedQuote(
        BigDecimal subtotal,
        BigDecimal shippingFee,
        BigDecimal grandTotal) { }
~~~

Đây là **phản ví dụ rời** dùng để giải thích rủi ro, không phải code cần thay vào chương trình chính. Một caller hoàn toàn có thể viết `new UncheckedQuote(null, new BigDecimal("-1"), new BigDecimal("999"))` mà không được constructor này từ chối. Nếu cần invariant ở mức type, dùng compact constructor **có validation và Javadoc `@throws`** như `ApiContractDemo.Quote` ở mục 7.

**Điểm học được:** bất biến thuộc kiểu dữ liệu phải được cưỡng chế trong **mọi đường tạo kiểu dữ liệu**, không chỉ qua một factory method. Code và mô tả public contract phải khớp nhau.

## 8. Kiểm thử từ hợp đồng: valid, boundary, invalid và state

Một API có thể có các edge cases không được happy-path sample chạm tới. Với `ApiContractDemo`, đề xuất ma trận:

| ID | Đầu vào | Kỳ vọng hợp đồng |
| --- | --- | --- |
| Q01 | `quote(120.00, 2, false)` | `fee=0.00`, `total=120.00` |
| Q02 | `quote(99.99, 2, false)` | `fee=2.50`, `total=102.49` |
| Q03 | `quote(100.00, 1, false)` | `fee=0.00` |
| Q04 | `quote(100.00, 1, true)` | `fee=8.00`, `total=108.00` |
| Q05 | `quote(0, 1, false)` | Thành công, `subtotal=0.00` |
| Q06 | `quote(-1, 1, false)` | `IllegalArgumentException` |
| Q07 | `quote(1.234, 1, false)` | `IllegalArgumentException` (không làm tròn) |
| Q08 | `quote(null, 1, false)` | `NullPointerException` |
| Q09 | `quote(10.00, 0, false)` | `IllegalArgumentException` |
| Q10 | `quote(10.00, 101, false)` | `IllegalArgumentException` |
| N01 | `normalizedIds([" A ", "B", "A"])` | `["A", "B"]`, giữ thứ tự |
| N02 | `normalizedIds([])` | Empty unmodifiable list |
| N03 | `normalizedIds(null)` | `NullPointerException` |
| N04 | `normalizedIds(["A", null])` | `NullPointerException` |
| N05 | `normalizedIds([" A ", "   "])` | `IllegalArgumentException` |
| N06 | Sửa list đầu vào sau khi gọi | Snapshot kết quả không đổi |
| N07 | `result.add("X")` | `UnsupportedOperationException` |
| F01 | File UTF-8 có `hello` ở dòng đầu | `Optional.of("hello")` |
| F02 | File 0 byte | `Optional.empty()` |
| F03 | File có một dòng trống rồi nội dung | `Optional.of("")` |
| F04 | File không tồn tại | `IOException` hoặc subtype |
| F05 | `firstLine(null)` | `NullPointerException` |
| F06 | Bytes không hợp lệ theo UTF-8 | I/O decoding failure, có thể là `MalformedInputException` |

### 8.1. Không nên chỉ kiểm tra message exception

Tránh test:

~~~text
assert exception.getMessage().equals("invalid itemCount")
~~~

trừ khi **nội dung thông báo** được công bố như một phần API contract. Với ví dụ này, điều được hứa là **loại ngoại lệ và điều kiện gây ra**, không phải chính xác English string từ implementation.

Cũng không được bắt một exception quá rộng rồi coi bất kỳ lỗi nào là hợp lệ:

~~~java
try {
    ApiContractDemo.quote(new BigDecimal("-1.00"), 1, false);
    throw new AssertionError("Expected IllegalArgumentException");
} catch (RuntimeException ignored) {
    // SAI: có thể đã bắt nhầm một lỗi runtime hoàn toàn khác.
}
~~~

Phép thử tốt hơn là chỉ bắt **`IllegalArgumentException`** sau lời gọi mục tiêu và đặt fail check rõ:

~~~java
boolean failedAsDocumented = false;
try {
    ApiContractDemo.quote(new BigDecimal("-1.00"), 1, false);
} catch (IllegalArgumentException expected) {
    failedAsDocumented = true;
}
if (!failedAsDocumented) {
    throw new AssertionError("Negative amount must be rejected");
}
~~~

Đây là **đoạn test minh họa nằm trong một method/class**; không đòi JUnit. Trong dự án thực, có thể dùng JUnit 5 `assertThrows` nhưng **JUnit không phải thư viện có sẵn trong Java SE** và phải khai báo dependency.

### 8.2. Kiểm tra `equals` và scale của `BigDecimal`

Java `BigDecimal.equals` phân biệt scale:

~~~java
System.out.println(new BigDecimal("1.0")
        .equals(new BigDecimal("1.00"))); // false
System.out.println(new BigDecimal("1.0")
        .compareTo(new BigDecimal("1.00"))); // 0
~~~

Nếu hợp đồng hứa **scale đúng 2**, test cần kiểm tra `amount.scale() == 2` và giá trị numeric. Không so sánh một cách vô thức rồi kết luận code sai vì sử dụng `equals` khi chỉ quan tâm giá trị numeric.

### 8.3. Kiểm thử bất biến của record

Với **record `Quote` có compact constructor** của chương trình hoàn chỉnh ở mục 7:

- `new Quote(null, ..., ...)` phải fail.
- `new Quote(0.00, -1.00, -1.00)` phải fail.
- `new Quote(1.00, 2.00, 4.00)` phải fail vì tổng không khớp.
- `new Quote(1.00, 2.00, 3.00)` thành công.

Javadoc của compact constructor đã giải thích các lỗi này bằng `@throws`, vì vậy caller biết cách dự đoán hành vi ngay cả khi không dùng factory `quote(...)`.

## 9. Hợp đồng method, constructor, record và generic API

| Element | Tài liệu cần ghi |
| --- | --- |
| **Class/interface** | Vai trò, invariants, thread-safety, thời hạn sử dụng, khả năng mở rộng |
| **Constructor** | Preconditions cho state ban đầu, lỗi input và initialization failures |
| **Method** | Behavior, `@param`, `@return`, `@throws`, side effects |
| **Generic method** | `@param <T>` cho type parameter và ràng buộc thực tế |
| **Record** | `@param component` mô tả từng component, constructor invariants |
| **Overload** | Điểm khác nhau ở đơn vị, default behavior, exceptions |
| **Callback API** | Điều kiện gọi callback, exceptions từ callback, concurrent invocation |
| **Async API** | Nghĩa của kết quả hoàn thành/exceptional completion/cancellation |
| **Resources** | Caller hay callee đóng stream/channel, trạng thái sau close |

### 9.1. Constructors không có `@return`

~~~java
/// Tạo một bộ đếm với giá trị bắt đầu.
///
/// @param initial giá trị ban đầu, không âm
/// @throws IllegalArgumentException nếu `initial` âm
public Counter(int initial) {
    if (initial < 0) {
        throw new IllegalArgumentException("negative");
    }
    this.value = initial;
}
~~~

Đây là **đoạn code trong class `Counter`** có field `value` phù hợp; constructor không có return type và không có `@return`. Javadoc sẽ liên kết `@param`, `@throws` với constructor.

### 9.2. Method `void` vẫn có hậu điều kiện

~~~java
/// Đặt thời gian chờ cho những request mới bắt đầu.
///
/// Không thay đổi các request đã gửi.
///
/// @param timeout thời gian chờ, phải dương
/// @throws NullPointerException nếu `timeout` là `null`
/// @throws IllegalArgumentException nếu `timeout` không dương
public void setTimeout(Duration timeout) { /* ... */ }
~~~

Không có `@return`, nhưng **hậu điều kiện** và **side effects** quan trọng hơn bao giờ hết. Đoạn này là **signature minh họa**, cần code thực thi đúng contract.

### 9.3. Overloads: đừng viết chung mơ hồ

~~~java
/// Phân tích ngày theo ISO-8601.
///
/// @param text chuỗi ngày, không `null`
/// @return ngày được phân tích
/// @throws DateTimeParseException nếu text không là ngày ISO hợp lệ
LocalDate parseDate(String text);

/// Phân tích ngày bằng bộ định dạng được cung cấp.
///
/// @param text chuỗi ngày, không `null`
/// @param formatter formatter không `null`
/// @return ngày được phân tích
/// @throws NullPointerException nếu argument là `null`
/// @throws DateTimeParseException nếu text không khớp formatter
LocalDate parseDate(String text, DateTimeFormatter formatter);
~~~

Đây là **hai khai báo mẫu trong một interface**; source muốn chạy được phải đặt chúng vào interface/class và khai báo imports. Khi overload có thể khác behavior, tài liệu phải chỉ ra khác biệt, không chỉ viết “Giống method trên”.

## 10. API đồng bộ, bất đồng bộ và điều kiện ngoại lệ

Một method đồng bộ ném `IOException`:

~~~java
String read(Path path) throws IOException;
~~~

mang nghĩa khác với một method bất đồng bộ trả `CompletableFuture<String>`:

~~~java
CompletableFuture<String> readAsync(Path path);
~~~

Cái thứ hai có thể:

- Ném exception **ngay khi gọi** để từ chối input/configuration.
- Hoàn thành future **bằng exception** sau khi bắt đầu I/O.
- Chịu cancellation mà caller cần xử lý.
- Hoàn thành ở thread/executor cụ thể hoặc không cam kết executor.
- Có callback diễn ra đồng thời và có quy tắc resource lifetime riêng.

Vì vậy **không viết** `@throws IOException` lên async method chỉ để suy rằng lỗi file sẽ xuất hiện đồng bộ. Phải nêu rõ exception nào được ném **ngay**, exception nào nằm trong **exceptional completion**.

### 10.1. Ví dụ hợp đồng async (minh họa)

~~~java
/// Bắt đầu tải nội dung UTF-8 từ nguồn dữ liệu đã cấu hình.
///
/// Future hoàn thành với nội dung đã tải, hoặc hoàn thành
/// exceptionally nếu I/O lỗi. Nội dung không bị thay đổi
/// sau khi future hoàn thành.
///
/// @param key mã nguồn dữ liệu, không `null` hoặc blank
/// @return future không `null`; nếu hoàn thành bình thường,
///         chứa nội dung không `null`
/// @throws NullPointerException nếu `key` là `null`
/// @throws IllegalArgumentException nếu `key` blank
CompletableFuture<String> loadAsync(String key);
~~~

Đây là **signature minh họa**, chưa có implementation. Nếu contract cần nói đến `CompletionException`, `CancellationException`, retry hoặc timeouts, ghi cụ thể theo **implementation/API đã quyết định**. Không tự hứa “tự động retry ba lần” nếu code chưa có.

## 11. Contract chung, `@apiNote`, `@implSpec` và `@implNote`

Cần phân biệt ba tầng mô tả:

| Khu vực | Mục đích | Thông tin nên đưa vào |
| --- | --- | --- |
| **Main API specification** | Nghĩa vụ mà **mọi implementation hợp lệ** phải tuân thủ | Pre/postconditions, results, exceptions, nullability, side effects |
| **`@apiNote`** | Giải thích, ví dụ dùng, lý do thiết kế; **không thêm điều kiện bắt buộc** | Lưu ý cách gọi dễ hiểu, use cases |
| **`@implSpec`** | Nghĩa vụ hoặc cách hoạt động **của implementation mặc định/cụ thể** | Mô tả default method xử lý như thế nào |
| **`@implNote`** | Ghi chú triển khai có thể thay đổi | Cache, algorithm/heuristics hoặc performance characteristic không được bảo đảm |

Đây là các tag mở rộng được dùng trong tài liệu JDK; **không phải ba tag nằm trong danh sách standard tags phổ quát** của JavaDoc Comment Specification. Nếu sử dụng trong tài liệu project với standard doclet, hãy **cấu hình custom tags** để tên và nhãn được hiển thị đúng.

Ví dụ (source minh họa trong một interface):

~~~java
/// Trả về tên service có thể hiển thị cho người dùng.
///
/// Kết quả không `null` và không trống.
///
/// @apiNote
/// Dùng tên này trong UI, không dùng làm identity của service.
///
/// @implSpec
/// Implementation mặc định trả về `id()`.
///
/// @implNote
/// Một implementation có thể cache tên đã được tính.
default String displayName() {
    return id();
}
~~~

**Cần đặt trong interface có method `String id()` và các loại import phù hợp.** Để tạo HTML bằng standard doclet hỗ trợ ba tag trên, ví dụ Bash:

~~~bash
javadoc -d docs -Xdoclint:all \
  -tag "apiNote:a:API Note:" \
  -tag "implSpec:a:Implementation Requirements:" \
  -tag "implNote:a:Implementation Note:" \
  Service.java
~~~

Đoạn đó là **mẫu cấu hình tùy project**, không phải yêu cầu bắt buộc khi chỉ dùng `@param`, `@return` và `@throws`. Trên Windows PowerShell, viết một dòng hoặc dùng cú pháp xuống dòng PowerShell; không sao chép dấu `\` của Bash như một escape PowerShell.

### 11.1. Đừng giấu cam kết trong ghi chú triển khai

**SAI:**

~~~text
@implNote Các kết quả không bao giờ null.
~~~

Nếu caller phải dựa vào điều đó, nó là **API contract** và cần nằm ở **main description hoặc @return**. Không để một sự bảo đảm public chỉ xuất hiện trong ghi chú có thể thay đổi của implementation.

**Cũng không nên** dùng `@implSpec` để yêu cầu tất cả implementations độc lập đều có một bộ nhớ cache hoặc dùng cùng thuật toán sorting, trừ khi API thật sự có contract như vậy.

## 12. Kế thừa tài liệu trong interface và override

Javadoc hỗ trợ `{@inheritDoc}` để kế thừa phần description/`@param`/`@return`/`@throws` từ phương thức được override. Việc này hữu ích khi implementation **giữ nguyên hợp đồng**.

~~~java
interface Repository<T> {
    /// Tìm bản ghi theo khóa.
    ///
    /// @param key khóa, không `null`
    /// @return `Optional.empty()` nếu không tìm thấy
    /// @throws NullPointerException nếu `key` là `null`
    Optional<T> find(String key);
}

final class InMemoryRepository<T> implements Repository<T> {
    /// {@inheritDoc}
    @Override
    public Optional<T> find(String key) {
        Objects.requireNonNull(key, "key");
        return Optional.empty();
    }
}
~~~

Đây là **hai type mẫu trong cùng package**, cần imports `java.util.Optional` và `java.util.Objects` nếu muốn biên dịch. Implementation chỉ biểu diễn repository luôn trống, giúp minh họa contract. Việc thừa kế docs là hợp lệ vì hành vi **không phá hợp đồng interface**.

**Cẩn trọng:**

- `{@inheritDoc}` không tự sửa một implementation vi phạm contract.
- Nếu override bổ sung một checked exception vào method signature (khi Java cho phép), phải tài liệu hóa đúng ngoại lệ.
- Không dùng inheritDoc nếu override có semantics khác quan trọng cần caller biết, như tính blocking/caching hoặc đồng thời được cam kết.
- `{@inheritDoc}` có thể dùng trong một số phần cụ thể của Javadoc, **không phải mọi vị trí/tags tùy ý đều cho phép**.
- Đối với các type thuộc package/module khác, thông tin liên kết có thể cần build config phù hợp; kiểm tra HTML thực tế.

## 13. Các điều khoản phi chức năng có thể là hợp đồng

### 13.1. Side effects và data ownership

Một API thao tác file/DB cần xác định:

- Có tạo file mới không? Có ghi đè không? Có ghi theo kiểu atomic không?
- Nếu xảy ra lỗi giữa chừng, file có bị ghi một phần không?
- Ai đóng stream hoặc connection?
- Có giữ reference input cho các tác vụ về sau không?
- Có phát event/log/audit hay gửi request mạng không?

Không hứa “atomic write” chỉ vì dùng `Files.writeString`. Nếu thực sự cần atomic file replacement, thiết kế riêng file tạm, `Files.move` với tùy chọn thích hợp, xử lý file system support và failure modes. Các điều kiện đó cần được **kiểm chứng trên OS/filesystem hỗ trợ**, không suy từ Javadoc đơn thuần.

### 13.2. Thread-safety và consistency

Một API có thể:

- Thread-safe, linearizable, immutable hoặc chỉ hỗ trợ truy cập tuần tự.
- Có snapshot semantics hoặc weakly consistent iterator.
- Call callback trên thread người gọi hoặc executor khác.
- Làm thay đổi state được chia sẻ ở mức request/application.

**Không ghi “thread-safe” theo cảm giác.** Cần mô tả phạm vi bảo đảm, ví dụ “các lời gọi `get` có thể đồng thời; cập nhật đồng bộ với mỗi lần gọi `put`”, và viết concurrency tests thích hợp. `final` trên class hoặc `record` không tự chứng minh mọi referenced objects bất biến theo chiều sâu.

### 13.3. Locale, múi giờ và thời gian

Ví dụ:

~~~java
/// Trả về ngày lập hóa đơn tại múi giờ đã chỉ định.
///
/// @param instant thời điểm tuyệt đối, không `null`
/// @param zone múi giờ IANA/offset dùng để diễn giải, không `null`
/// @return ngày lịch tương ứng với `instant` trong `zone`
/// @throws NullPointerException nếu một argument là `null`
LocalDate invoiceDate(Instant instant, ZoneId zone);
~~~

Mã cần thực hiện `instant.atZone(zone).toLocalDate()`. Đừng dùng `ZoneId.systemDefault()` mà tài liệu lại hứa “luôn theo múi giờ của tenant”. Quy tắc DST/tzdb có thể khác giữa JDK builds; hợp đồng phải chọn **zone ID** rõ thay vì dựa vào default JVM mơ hồ.

### 13.4. Bảo mật và lỗi xác thực

Một API thao tác dữ liệu nhạy cảm phải mô tả authorization theo **user/tenant identity**, xử lý thiếu quyền, exposure của message/log, timeout và rate limit nếu đó là phần public contract. Không dùng cách kiểm soát dựa vào **Security Manager** cho code mới: **JEP 486** đã vô hiệu hóa nó từ **JDK 24**. Nguyên tắc an toàn còn dùng được là **least privilege, service authorization, process/container isolation** theo threat model.

## 14. Cách review tài liệu theo hai phía của API

**Góc nhìn người gọi:**

1. Tôi biết ngay lúc nào nên gọi method này không?
2. Tôi biết toàn bộ input hợp lệ và cách xử lý `null`/empty không?
3. Tôi có thể hiểu đơn vị, normalization, return, ordering và mutability không?
4. Tôi biết phân biệt absence hợp lệ với lỗi I/O/hệ thống không?
5. Tôi biết exception nào là do caller, exception nào cần retry/log không?
6. Tôi biết cần đóng resource hoặc callback có thể được gọi khi nào không?

**Góc nhìn người triển khai:**

1. Có thể thay implementation mà **không phá cam kết** không?
2. Có điều khoản nào ghi nhầm một chi tiết triển khai thành API requirement không?
3. Các methods override có giữ preconditions/postconditions theo interface không?
4. Trường hợp input sai được xử lý nhất quán không?
5. Có race/TOCTOU/resource leak khiến doc đã hứa không thể đảm bảo không?
6. Có tests chứng minh boundaries và failure modes quan trọng không?

### 14.1. Ví dụ review sự khác nhau giữa spec và test

| Javadoc nói | Code thực hiện | Kết luận |
| --- | --- | --- |
| “Trả list không thể sửa đổi” | `return new ArrayList<>(...)` | **Sai hợp đồng** |
| “Nếu không tìm thấy thì `Optional.empty`” | `return null` | **Sai hợp đồng** |
| “Nếu input null thì NPE” | `Objects.requireNonNull(input)` | Phù hợp |
| “Đọc UTF-8” | `Files.newBufferedReader(path, UTF_8)` | Phù hợp |
| “Không bao giờ ghi file” | `Files.writeString(...)` | **Sai hợp đồng** |
| “Không làm tròn âm thầm” | `setScale(2, HALF_UP)` | **Sai nếu nhận scale>2 mà không báo** |
| “Giữ thứ tự đầu” | Trả kết quả từ `HashSet` | **Không có bảo đảm thứ tự** |
| “Không có tác dụng phụ” | Tăng counter toàn cục | **Sai hoặc chưa tài liệu hóa** |

Đừng đổi Javadoc để “khớp code” nếu code đang vi phạm **business requirement**. Ngược lại, cũng đừng sửa implementation chỉ để bảo vệ một câu hứa **không có chủ đích** từ tác giả tài liệu trước đây. Cần xác định **nguồn chân lý về hành vi mong muốn** của API và các consumers đang phụ thuộc vào nó.

## 15. Tooling: compiler warnings, DocLint và kiểm tra hành vi

Lệnh trên **JDK 23+**:

~~~bash
# Kiểm tra syntax và vị trí documentation comment.
javac --release 23 -encoding UTF-8 \
      -Xlint:dangling-doc-comments ApiContractDemo.java

# Kiểm tra nội dung Javadoc và tạo HTML.
javadoc -encoding UTF-8 -Xdoclint:all \
        -d docs ApiContractDemo.java
~~~

**Phân biệt tác dụng:**

| Công cụ | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| `javac -Xlint:dangling-doc-comments` | Phát hiện nhiều documentation comments lạc vị trí | Nội dung `@param` có đúng business rule không |
| `javadoc -Xdoclint:all` | Kiểm tra missing tags, bad links, HTML/Markdown syntax và tham chiếu theo doclet | Tất cả exception conditions được thực thi như đã mô tả |
| IDE Javadoc inspection | Nhận diện sai tên params, thiếu tags, doc readability tùy plugin | Binary/runtime behavior mọi JDK |
| Unit tests/contract tests | Behavior của các test cases đã chạy | Tất cả inputs và tất cả implementations |
| Integration tests | I/O, network, database, OS policies và runtime behavior | Toàn bộ edge cases chưa được thử |
| API review và semantic diff | Phát hiện thay đổi nghĩa của public contract | Thay thế hoàn toàn việc test |

**Tại sao DocLint không đủ?** Nó có thể xác nhận có `@throws IOException` nhưng không chứng minh code thực sự ném `IOException` đúng điều kiện, hoặc không ném `IllegalStateException` ngoài dự kiến. Kiểm thử dựa trên tài liệu và code review vẫn bắt buộc.

### 15.1. Javadoc HTML cần kiểm tra thêm

- Đoạn summary có **đúng ý** và không bị cắt ở dấu câu không mong muốn?
- `@param` hiển thị đúng tên từng parameter và type parameter?
- `@return` nêu tính chất của giá trị chứ không chỉ nhắc lại kiểu?
- `@throws` xuất đúng exceptions có ý nghĩa cho caller?
- Markdown bảng/code fences có hiển thị rõ ràng, không mất indentation?
- Links như `[BigDecimal]` hoặc `{@link java.util.Optional}` có resolve?
- Các methods overload có trang/mục chi tiết đúng?
- Private members bị ẩn do **scope xuất tài liệu**, không phải lỗi comment placement?
- Custom `@apiNote`/`@implSpec` nếu dùng được cấu hình tags phù hợp?

Đừng tắt toàn bộ `-Xdoclint` chỉ để tránh vài warnings từ code cũ; tốt hơn sửa dần những API docs có rủi ro cao, có owner và thời hạn.

## 16. Các sai lầm phổ biến trong hợp đồng API

| Sai lầm | Tác động | Sửa |
| --- | --- | --- |
| Chỉ viết “Gets value” | Caller không biết nullability/meaning | Viết behavior và range |
| `@param` chỉ lặp tên/type | Không có precondition | Ghi bounds, null, units, normalization |
| `@return` chỉ viết “result” | Không biết mutability/order/empty | Ghi postconditions |
| Không tài liệu checked exception | Caller không biết lỗi I/O xảy ra khi nào | `@throws IOException` và điều kiện |
| Không ghi unchecked exceptions quan trọng | Caller khó phân biệt input lỗi với trạng thái lỗi | `@throws IAE/NPE/ISE` theo hợp đồng |
| Liệt kê mọi exception trên stack trace | Bị khóa vào implementation | Chỉ tài liệu exceptions có ý nghĩa |
| Dùng `null` thay cho absence, lỗi mạng, invalid input | Nuốt lỗi và khó retry | Tách Optional/exception rõ ràng |
| Hứa luôn trả instance mới khi dùng `List.copyOf` | Không đúng guarantees | Hứa unmodifiable snapshot |
| Không nói có ghi file hoặc gọi network | Caller bất ngờ gặp side effect | Nêu I/O và failure behavior |
| Hứa thứ tự với `HashMap/HashSet` không order | Test flakiness | Chọn ordered collection hoặc bỏ cam kết |
| Viết “thread-safe” mà không đo/thiết kế | Rủi ro concurrency | Xác định semantics và test |
| Đặt comment sau `@Override` | Javadoc không nhận đúng method | Di chuyển `///` lên trước annotation |
| Dòng trống thật giữa `///` | Documentation bị tách nhóm | Chèn một dòng `///` trống |
| Nhầm `@apiNote` thành phần spec bắt buộc | Consumer hiểu sai hợp đồng | Cam kết vào main description/tags |
| Chỉ dựa vào `javadoc -Xdoclint` | Sai behavior vẫn không phát hiện | Bổ sung contract tests |
| Đánh đồng JDK 23 với preview | Dùng flags không cần | JEP467 **standard từ JDK23** |
| Tuyên bố Java 23 vẫn là runtime nên dùng cho production mới | Bỏ qua vòng đời hỗ trợ | Dùng JDK có support policy phù hợp |

## 17. Checklist xuất bản API documentation

Trước khi merge một public API, review:

1. Mô tả câu đầu **ngắn và chính xác**.
2. Main description thể hiện **behavior quan sát được**.
3. Mỗi parameter có **`@param`** và tên khớp signature.
4. Generic type params có **`@param <T>`** khi áp dụng.
5. Đầu vào reference có quy tắc `null` và empty rõ.
6. Number/string có **range**, scale, units, case/Unicode nếu cần.
7. Collection nêu policy `null` elements, duplicate/order và input mutability.
8. Với non-`void`, có **`@return`** nói meaning/null/empty/mutability.
9. Với records/constructors, các invariants được **code thực thi**.
10. Checked exceptions và các unchecked exceptions quan trọng có **`@throws`** và điều kiện.
11. Có ghi side effects, I/O, blocking, timeouts và resource ownership nếu có.
12. Có ghi threading/cancellation/async contract nếu API hỗ trợ.
13. Không dùng internal classes, flags legacy hoặc preview APIs không cần thiết.
14. `///` đặt đúng trước declaration, blank lines được viết đúng prefix.
15. Compiler lint và Javadoc DocLint chạy thành công trên JDK đích.
16. Có test cases cho normal, boundary, invalid, exception, concurrency nếu cần.
17. Có review **HTML generated** và links.
18. Có xem **semantic compatibility** nếu sửa một public API đang có consumers.

Một tiêu chí hữu dụng: reviewer nên có thể **viết test từ tài liệu mà không cần xem method body**. Nếu không làm được, hãy bổ sung hợp đồng trước khi đánh dấu tài liệu “đủ”.

## 18. Bài tập và tình huống tự kiểm tra

**Bài 1 — cải thiện mô tả.** Viết lại tài liệu `int percentage(int part, int total)` với range, quy tắc chia cho 0, rounding, `@return` và `@throws`. Chưa biết business rounding policy thì phải hỏi/định nghĩa, không tự đoán.

**Bài 2 — null/empty.** Thiết kế `List<String> parseIds(String text)`: `null` có được phép không, chuỗi rỗng xử lý thế nào, duplicates/order? Viết ít nhất 5 test cases tương ứng.

**Bài 3 — BigDecimal.** Dựa vào `ApiContractDemo.quote`, kiểm tra các giá trị `0`, `0.00`, `99.99`, `100.00`, `120.00`, `-1`, `1.234`. Đối chiếu scale của kết quả.

**Bài 4 — input không mutate.** Gọi `normalizedIds` với mutable `ArrayList`, sửa input sau đó. Kiểm tra kết quả giữ nguyên và không thể thêm phần tử.

**Bài 5 — checked vs unchecked.** Chạy `firstLine` với file 0 byte, file có dòng trống, file không tồn tại, path `null` và dữ liệu UTF-8 hỏng. Phân loại `Optional.empty`, `IOException`, `NullPointerException`.

**Bài 6 — record invariant.** So hai phiên bản `Quote` trong mục 7/7.2. Chứng minh vì sao record ban đầu chưa cấm caller tạo total không khớp. Bổ sung documentation của compact constructor.

**Bài 7 — exception order.** Một số arguments cùng sai. Hãy xác định có nên hứa thứ tự validation không; nếu không, viết tests chỉ yêu cầu **loại lỗi đã công bố** và tránh phụ thuộc exception message.

**Bài 8 — async.** Thiết kế hợp đồng một `CompletableFuture<byte[]> download(URI uri)`, phân biệt exception xảy ra trước khi trả future và exceptional completion về sau; nêu policy size/time/cancellation.

**Bài 9 — inheritance.** Viết interface repository có `find` và implementation `{@inheritDoc}`. Thêm một precondition chặt hơn ở implementation rồi giải thích vì sao có thể phá hợp đồng interface.

**Bài 10 — tags mở rộng.** Tạo interface có default method, tách main spec, `@apiNote`, `@implSpec`, `@implNote`. Dùng tùy chọn `javadoc -tag` phù hợp và kiểm tra HTML.

**Bài 11 — contract vs implementation.** Một API tài liệu “trả list có thứ tự nhập vào”, implementation dùng `HashSet`. Đề xuất sửa code hoặc hợp đồng dựa vào yêu cầu thực tế, không tự tuyên bố bộ nào cũng có thứ tự.

**Bài 12 — Javadoc Markdown.** Viết một method có `///`, `@param`, `@return`, `@throws` và Markdown code fence; thử đặt comment sau `@Override` rồi chạy `-Xlint:dangling-doc-comments` để phát hiện.

**Bài 13 — timezone.** Thiết kế `LocalDate invoiceDate(Instant timestamp, ZoneId zone)`. Vì sao không lấy default timezone theo OS? Test với hai zone khác nhau ở cùng một instant.

**Bài 14 — CI.** Thiết kế pipeline gồm compiler, Javadoc DocLint, contract tests và API review. Nêu trường hợp tài liệu đủ tags nhưng logic vẫn sai mà DocLint không phát hiện.

**Bài 15 — review compatibility.** API cũ trả `null` khi không có bản ghi, API mới muốn trả `Optional.empty`. Đây là thay đổi gì đối với source/binary/behavioral contracts? Lập kế hoạch migration cho consumers.

## 19. Nguồn chính thức còn giá trị

1. [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` là cú pháp standard từ Java 23, không cần preview.
2. [Oracle JDK 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): cấu trúc main description, `@param`/`@return`/`@throws`, override/inheritDoc và Markdown.
3. [Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): đối chiếu các quy tắc vẫn áp dụng tại JDK mới.
4. [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): CommonMark, inline links/tags, Markdown code spans, code fences và custom tags.
5. [Oracle JDK 23 — The javadoc Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): cách tạo HTML, `-Xdoclint`, `-tag` và các tùy chọn xuất tài liệu.
6. [Oracle JDK 23 — The javac Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): compiler `-Xlint:dangling-doc-comments` và source/release modes.
7. [Oracle — Requirements for Writing Java API Specifications](https://www.oracle.com/java/technologies/javase/api-specifications.html): mô tả behavior, null/argument ranges, return ranges, state changes và exception causes.
8. [Oracle — How to Write Doc Comments for the Javadoc Tool](https://www.oracle.com/java/technologies/javase/writing-doc-comments.html): hướng dẫn về first sentence, exception contract và cách đặt tags (đọc với bối cảnh tài liệu có từ trước JDK 23; dùng spec hiện hành làm chuẩn).
9. [Oracle JDK 23 — BigDecimal API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/math/BigDecimal.html): scale, compareTo/equals và rounding semantics.
10. [Oracle JDK 23 — List API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/List.html): `List.copyOf` và bảo đảm unmodifiable/null handling.
11. [Oracle JDK 23 — Optional API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/Optional.html): biểu diễn sự vắng mặt thay vì giả vờ là lỗi hạ tầng.
12. [Oracle JDK 23 — Files API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/nio/file/Files.html): I/O, UTF-8 và checked IOException.

**Ghi nhớ:** một Javadoc chất lượng phải định nghĩa **preconditions cho `@param`**, **postconditions cho `@return`**, **điều kiện gây `@throws`**, cùng side effects, mutability, ordering và threading khi có liên quan. **`///` là standard từ JDK 23**, phù hợp cả JDK hiện đại mà không cần preview. Công cụ `javadoc`/DocLint có thể bắt lỗi cấu trúc, **không thể chứng minh lời hứa nghiệp vụ đúng**. Vì thế, hãy biến từng điều khoản thành test và kiểm tra code thực hiện được nó trước khi công bố API.
