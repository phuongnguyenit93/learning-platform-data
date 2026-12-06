# Khởi tạo với nội dung hoặc sức chứa dự kiến

## 1. Hai ý nghĩa khác nhau khi khởi tạo StringBuilder

`StringBuilder` là chuỗi ký tự có thể thay đổi. Khi tạo một instance, cần phân biệt hai câu hỏi:

- **Nội dung ban đầu là gì?** Dùng constructor nhận `String` hoặc `CharSequence`.
- **Dự kiến sẽ chứa bao nhiêu ký tự?** Dùng constructor nhận `capacity` hoặc gọi `ensureCapacity()`.

Hai khái niệm này không thay thế nhau. Capacity là dung lượng vùng lưu trữ nội bộ, không phải số ký tự hiện có và cũng không tự tạo khoảng trắng trong chuỗi.

Ví dụ:

```java
StringBuilder withContent = new StringBuilder("Hello");
StringBuilder withCapacity = new StringBuilder(100);

System.out.println(withContent.length());   // 5
System.out.println(withContent.capacity()); // 21

System.out.println(withCapacity.length());   // 0
System.out.println(withCapacity.capacity()); // ít nhất 100
```

`withContent` bắt đầu với năm ký tự. `withCapacity` bắt đầu rỗng nhưng có sức chứa dự kiến ít nhất 100 ký tự.

## 2. Các constructor thường dùng

| Cách khởi tạo | Nội dung ban đầu | Capacity ban đầu |
| --- | --- | --- |
| `new StringBuilder()` | Rỗng | 16 |
| `new StringBuilder(capacity)` | Rỗng | Theo giá trị capacity truyền vào |
| `new StringBuilder(string)` | Bản sao nội dung String | Độ dài String cộng 16 |
| `new StringBuilder(charSequence)` | Nội dung của CharSequence | Độ dài CharSequence cộng 16 |

### 2.1. Constructor không tham số

```java
StringBuilder builder = new StringBuilder();
builder.append("order=");
builder.append(1024);
```

Constructor không tham số tạo builder rỗng với capacity ban đầu 16. Đây là lựa chọn đơn giản khi kích thước kết quả chưa rõ hoặc không đáng để ước lượng trước.

### 2.2. Constructor nhận capacity

```java
StringBuilder builder = new StringBuilder(256);

System.out.println(builder.length());   // 0
System.out.println(builder.capacity()); // 256
```

Constructor này dành cho trường hợp biết trước hoặc ước lượng được kích thước kết quả. Giá trị capacity phải không âm; số âm làm constructor ném `NegativeArraySizeException`.

Không hiểu `new StringBuilder(256)` là tạo chuỗi gồm 256 dấu cách hoặc 256 ký tự rỗng. Độ dài vẫn bằng 0 cho đến khi append hoặc thay đổi length.

### 2.3. Constructor nhận nội dung

```java
String header = "id,name,status";
StringBuilder builder = new StringBuilder(header);

builder.append(System.lineSeparator());
builder.append("101,An,ACTIVE");
```

Nội dung của `header` được đưa vào builder ngay khi khởi tạo. Builder là đối tượng mutable riêng; những thay đổi về sau trên builder không làm thay đổi String nguồn.

Với constructor nhận String hoặc CharSequence, capacity ban đầu được tính từ độ dài nội dung cộng thêm phần dự trữ mặc định 16 ký tự. Nếu cần dự trữ nhiều hơn, gọi `ensureCapacity()` sau khi khởi tạo.

### 2.4. Constructor nhận CharSequence

```java
CharSequence source = new StringBuilder("configuration");
StringBuilder copy = new StringBuilder(source);

copy.append("-backup");
System.out.println(copy);
```

Constructor nhận `CharSequence` hữu ích khi nguồn có thể là `String`, `StringBuilder` hoặc kiểu khác triển khai interface này. Builder nhận nội dung tại thời điểm khởi tạo; nó không trở thành view đồng bộ với nguồn.

## 3. Capacity, length và nội dung

Ba khái niệm cần tách biệt:

| Thành phần | Ý nghĩa |
| --- | --- |
| `length()` | Số đơn vị `char` đang có trong chuỗi |
| `capacity()` | Sức chứa hiện tại trước khi cần mở rộng vùng lưu trữ |
| Nội dung | Các ký tự thực sự có thể đọc qua `charAt`, `toString` hoặc các thao tác chuỗi |

Thông thường:

```java
StringBuilder builder = new StringBuilder(80);
builder.append("Java");

int length = builder.length();       // 4
int capacity = builder.capacity();   // ít nhất 80
String value = builder.toString();   // "Java"
```

Capacity lớn hơn length không có nghĩa các vị trí còn lại là ký tự có thể đọc. `charAt(index)` chỉ hợp lệ khi `index` nằm trong khoảng từ 0 đến `length() - 1`.

Không dùng `capacity()` để xác định nội dung cần xử lý. Dùng `length()` cho số ký tự hiện có và `toString()` khi cần một String bất biến.

## 4. Ước lượng capacity theo kích thước kết quả

Nếu biết kết quả có phần mở đầu và một lượng nội dung sẽ nối thêm, có thể dự trù tổng số đơn vị `char`:

```java
String prefix = "report:";
int expectedAdditionalChars = 500;

int expectedCapacity =
        prefix.length() + expectedAdditionalChars;

StringBuilder builder = new StringBuilder(expectedCapacity);
builder.append(prefix);
```

Khi append phần còn lại, builder có cơ hội sử dụng vùng nhớ đã dự trù mà không phải mở rộng nhiều lần.

Một ví dụ tạo chuỗi từ nhiều dòng:

```java
int expectedRows = 100;
int averageCharsPerRow = 64;
int expectedCapacity = expectedRows * averageCharsPerRow;

StringBuilder report = new StringBuilder(expectedCapacity);
for (int row = 0; row < expectedRows; row++) {
    report.append("row-")
          .append(row)
          .append(": processed")
          .append(System.lineSeparator());
}
```

Con số trung bình chỉ là ước lượng. Nếu mỗi dòng có kích thước biến động mạnh, hãy chọn mức dự trù hợp lý thay vì cố đoán chính xác từng ký tự.

### 4.1. Tính capacity khi đã có nội dung

Nếu đã có nội dung và sau đó mới biết cần nối thêm bao nhiêu, dùng `ensureCapacity()`:

```java
String prefix = "SELECT id, name";
StringBuilder sql = new StringBuilder(prefix);

int expectedAdditionalChars = 300;
sql.ensureCapacity(sql.length() + expectedAdditionalChars);

sql.append(" FROM customers WHERE active = true");
```

Đây là cách rõ ràng khi constructor nội dung đã tiện lợi và phần bổ sung chỉ được ước lượng ở bước sau.

Nếu tự tính tổng capacity từ nhiều độ dài, chú ý giới hạn kiểu `int`. Với dữ liệu lớn hoặc số lượng phần tử do input kiểm soát, tránh phép cộng/nhân có thể overflow trước khi truyền vào constructor.

## 5. ensureCapacity và tự động mở rộng

Builder có thể tự mở rộng khi nội dung append vượt capacity hiện tại. Không cần tự cấp phát một builder mới mỗi lần vượt giới hạn.

`ensureCapacity(minimumCapacity)` yêu cầu builder có capacity ít nhất bằng giá trị truyền vào:

```java
StringBuilder builder = new StringBuilder(16);
builder.append("Java");

builder.ensureCapacity(128);

System.out.println(builder.length());   // vẫn là 4
System.out.println(builder.capacity()); // ít nhất 128
```

Các điểm quan trọng:

- Nếu capacity hiện tại đã đủ, lời gọi không cần mở rộng.
- Nếu chưa đủ, builder có thể cấp phát vùng lưu trữ lớn hơn.
- `ensureCapacity()` không thay đổi nội dung hoặc `length()`.
- Khi append vượt capacity, builder tự mở rộng để tiếp tục nhận dữ liệu.

Quy tắc tăng capacity cụ thể là chi tiết triển khai. Không viết logic ứng dụng dựa vào một hệ số tăng cố định hoặc giả định capacity sau khi mở rộng luôn bằng một con số cụ thể.

## 6. Không nhầm ensureCapacity với setLength

`ensureCapacity()` thay đổi sức chứa tối thiểu; `setLength()` thay đổi độ dài nội dung. Hai phương thức có mục đích khác nhau.

```java
StringBuilder builder = new StringBuilder(100);
builder.append("Java");

builder.ensureCapacity(200);
System.out.println(builder.length()); // 4

builder.setLength(8);
System.out.println(builder.length()); // 8
```

Khi `setLength()` tăng độ dài, các vị trí mới được điền bằng ký tự NUL (U+0000). Khi giảm độ dài, phần nội dung phía sau bị loại bỏ. Không dùng `setLength(capacity())` chỉ để dự trữ vùng nhớ; điều đó biến các vị trí bổ sung thành nội dung thực sự.

## 7. Capacity và Unicode

Trong Java, `String.length()` và `StringBuilder.length()` đếm đơn vị mã UTF-16 (`char`), không đếm ký tự hiển thị hoặc grapheme. Capacity cũng được tính theo đơn vị `char`.

Ví dụ emoji thường cần một cặp surrogate:

```java
String emoji = "😀";
StringBuilder builder = new StringBuilder(emoji);

System.out.println(builder.length()); // 2
System.out.println(builder.capacity()); // 18
System.out.println(builder.codePointCount(0, builder.length())); // 1
```

Vì vậy, khi ước lượng capacity dựa trên dữ liệu Unicode, dùng `String.length()` hoặc tổng độ dài UTF-16 của các phần sẽ append. Đừng dùng số lượng ký tự nhìn thấy trên màn hình làm capacity nếu chuỗi có emoji hoặc ký tự ngoài Basic Multilingual Plane.

Nếu cần thao tác theo Unicode code point, có thể dùng `codePointCount`, `codePointAt` và `appendCodePoint`. Những API này không thay đổi cách `capacity()` và `length()` được đo.

## 8. trimToSize và khi nào nên giảm capacity

`trimToSize()` yêu cầu builder cố gắng giảm vùng lưu trữ về gần mức cần thiết cho nội dung hiện tại:

```java
StringBuilder builder = new StringBuilder(4096);
builder.append("small result");

builder.trimToSize();
```

Không nên gọi `trimToSize()` sau mỗi lần append hoặc trong vòng lặp xây dựng chuỗi. Nếu sau đó tiếp tục nối thêm nhiều ký tự, builder có thể phải mở rộng lại, tạo thêm cấp phát và sao chép.

Chỉ cân nhắc giảm capacity khi:

- Builder đã hoàn tất phần lớn thao tác xây dựng.
- Nội dung cuối nhỏ hơn nhiều so với vùng nhớ đã dự trù.
- Builder sẽ được giữ lâu trong bộ nhớ và việc giảm vùng lưu trữ có ích.

`trimToSize()` là yêu cầu tối ưu bộ nhớ, không phải thao tác bắt buộc để chuỗi đúng.

## 9. Chọn giữa khởi tạo rỗng, có nội dung và có capacity

| Tình huống | Cách khởi tạo |
| --- | --- |
| Chưa biết nội dung hoặc kích thước | `new StringBuilder()` |
| Biết trước kết quả gần đúng có N đơn vị `char` | `new StringBuilder(N)` |
| Có sẵn prefix hoặc nội dung ban đầu | `new StringBuilder(initialContent)` |
| Có nội dung ban đầu và dự kiến nối thêm nhiều | Khởi tạo từ nội dung rồi gọi `ensureCapacity()` |
| Có nhiều phần cần ghép nhưng chưa có nội dung ban đầu | Tính tổng độ dài dự kiến rồi dùng constructor capacity |
| Kết quả nhỏ và không lặp lại thường xuyên | Constructor mặc định thường đủ |

Không cần tối ưu capacity cho mọi builder. Ước lượng trước có ích nhất trong vòng lặp lớn hoặc khi biết kết quả có thể dài; với chuỗi nhỏ, constructor mặc định thường dễ đọc hơn.

## 10. Ví dụ thực tế: tạo báo cáo có prefix

Giả sử một báo cáo bắt đầu bằng tiêu đề và có nhiều dòng kết quả. Ta biết số dòng dự kiến và kích thước trung bình:

```java
import java.util.List;

public final class ReportFormatter {
    public static String createReport(List<String> rows) {
        String header = "ORDER REPORT" + System.lineSeparator();
        int estimatedRowChars = 72;

        long estimate = (long) header.length()
                + (long) rows.size() * estimatedRowChars;

        if (estimate > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Report is too large");
        }

        StringBuilder report = new StringBuilder((int) estimate);
        report.append(header);

        for (String row : rows) {
            report.append(row)
                  .append(System.lineSeparator());
        }

        return report.toString();
    }
}
```

Ví dụ dùng `long` trong phép tính dự trù để tránh overflow ở phép nhân trước khi chuyển về `int`. Capacity vẫn bị giới hạn bởi kiểu int và bộ nhớ khả dụng; một ước lượng hợp lệ về số học không bảo đảm JVM có đủ heap để cấp phát.

Nếu dữ liệu đầu vào không đáng tin cậy, nên đặt giới hạn kích thước báo cáo và số dòng trước khi cấp phát. Không dùng capacity do người dùng gửi trực tiếp mà không kiểm tra.

## 11. StringBuilder có an toàn khi chia sẻ giữa nhiều thread?

`StringBuilder` không được bảo đảm thread-safe. Capacity ban đầu lớn hơn không làm builder an toàn hơn khi nhiều thread cùng append.

Các lựa chọn:

- Mỗi thread hoặc mỗi tác vụ dùng builder riêng, rồi chuyển kết quả thành `String`.
- Nếu cần chia sẻ buffer mutable, đồng bộ toàn bộ chuỗi thao tác bằng một lock chung.
- `StringBuffer` cung cấp các phương thức đồng bộ, nhưng nhiều thao tác ghép thành một nghiệp vụ vẫn có thể cần đồng bộ bên ngoài để giữ tính nguyên tử ở mức nghiệp vụ.

Đừng chia sẻ một `StringBuilder` toàn cục chỉ để tránh cấp phát. Trong nhiều trường hợp, builder cục bộ dễ kiểm soát và ít tranh chấp hơn.

## 12. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Nghĩ `new StringBuilder(100)` tạo 100 ký tự | Constructor chỉ đặt capacity; length vẫn bằng 0 | Dùng `append()` hoặc constructor nhận nội dung |
| Nghĩ capacity là số ký tự hiện có | Capacity chỉ là sức chứa | Dùng `length()` để biết nội dung |
| Cấp capacity quá lớn theo input | Có thể gây cấp phát lớn, tăng áp lực heap hoặc lỗi bộ nhớ | Validate và giới hạn ước lượng |
| Không dự trù khi nối rất nhiều phần | Có thể phát sinh nhiều lần mở rộng/copy | Ước lượng tổng độ dài hoặc gọi `ensureCapacity()` |
| Gọi `trimToSize()` liên tục | Có thể tạo chu kỳ thu nhỏ rồi mở rộng lại | Chỉ giảm capacity khi hoàn tất hoặc giữ builder lâu |
| Dùng `setLength()` để dự trữ vùng nhớ | Tạo nội dung null character thay vì chỉ tăng capacity | Dùng `ensureCapacity()` |
| Tính capacity bằng số ký tự nhìn thấy | Emoji và một số Unicode cần nhiều đơn vị UTF-16 | Ước lượng bằng `String.length()` |
| Dựa vào hệ số tăng capacity nội bộ | Chi tiết triển khai có thể thay đổi | Chỉ dựa vào hợp đồng `capacity()` và `ensureCapacity()` |
| Chia sẻ StringBuilder giữa thread | Các thao tác mutable không thread-safe | Builder riêng hoặc đồng bộ đúng phạm vi |

## 13. Bài tập tự kiểm tra

### Bài 1: Capacity có phải length?

`new StringBuilder(80)` có `length()` bằng bao nhiêu ngay sau khi tạo?

**Đáp án:** Bằng 0. Capacity là 80 hoặc lớn hơn theo hợp đồng constructor; nội dung vẫn rỗng.

### Bài 2: Khởi tạo từ String

Nếu `source` có độ dài 12, `new StringBuilder(source)` có nội dung ban đầu thế nào?

**Đáp án:** Nội dung ban đầu là bản sao ký tự của `source`. Capacity ban đầu theo hợp đồng constructor là độ dài nội dung cộng 16.

### Bài 3: Dự trù phần nối thêm

Một builder đã có prefix dài 20 đơn vị `char`, dự kiến nối thêm 300 đơn vị nữa. Capacity tối thiểu cần yêu cầu là bao nhiêu?

**Đáp án:** Ít nhất 320. Có thể gọi `ensureCapacity(builder.length() + 300)`.

### Bài 4: ensureCapacity

Gọi `ensureCapacity(500)` có làm `length()` tăng lên 500 không?

**Đáp án:** Không. Phương thức chỉ bảo đảm capacity tối thiểu, không tạo nội dung.

### Bài 5: setLength

Gọi `setLength(10)` trên builder đang có length 3 tạo ra điều gì?

**Đáp án:** Length trở thành 10; bảy vị trí mới được điền bằng ký tự null. Đây không phải cách dự trữ capacity.

### Bài 6: Unicode

Vì sao một emoji có thể làm `String.length()` trả về 2 dù người dùng nhìn thấy một biểu tượng?

**Đáp án:** Emoji ngoài BMP thường được biểu diễn bằng cặp surrogate UTF-16. Capacity của StringBuilder cũng tính theo đơn vị `char`, không theo glyph hiển thị.

### Bài 7: trimToSize

Có nên gọi `trimToSize()` sau mỗi lần append trong vòng lặp không?

**Đáp án:** Không. Việc thu nhỏ liên tục có thể buộc builder cấp phát lại khi append tiếp. Chỉ cân nhắc sau khi hoàn tất hoặc khi giữ builder lâu với capacity dư thừa đáng kể.

### Bài 8: Chọn constructor

Bạn có sẵn prefix và dự kiến nối thêm nhiều nội dung. Cách nào rõ ràng?

**Đáp án:** Dùng `new StringBuilder(prefix)` rồi `ensureCapacity(builder.length() + expectedAdditionalChars)`, hoặc tính tổng capacity trước rồi tạo builder rỗng và append prefix.

## 14. Tài liệu đối chiếu

- [Java SE 25 API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): constructor, `length()`, `capacity()`, `ensureCapacity()` và `trimToSize()`.
- [Java SE 25 API — AbstractStringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AbstractStringBuilder.html): các hành vi nền tảng dùng chung cho builder mutable.
- [Java SE 25 API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): độ dài UTF-16, code point và các thao tác chuỗi.
- [Java SE 25 API — CharSequence](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/CharSequence.html): abstraction chuỗi ký tự cho constructor nhận nội dung.

**Ghi nhớ:** Constructor nhận String/CharSequence để đặt nội dung ban đầu; constructor nhận int để đặt capacity cho một builder rỗng. Dùng `length()` để biết số đơn vị char đang có, `capacity()` để quan sát sức chứa và `ensureCapacity()` khi dự kiến nối thêm nhiều. Ước lượng theo độ dài UTF-16, giới hạn cấp phát theo dữ liệu thực tế và không phụ thuộc thuật toán tăng capacity nội bộ.
