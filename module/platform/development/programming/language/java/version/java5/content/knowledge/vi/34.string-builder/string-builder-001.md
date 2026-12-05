# Chuỗi có thể thay đổi và vai trò của StringBuilder

`String` trong Java là immutable: sau khi tạo, nội dung của object không thay đổi. Khi cần ghép nhiều mảnh văn bản qua nhiều bước, chỉnh sửa một vùng chuỗi hoặc xây dựng kết quả trong vòng lặp, `StringBuilder` cung cấp một vùng đệm ký tự có thể thay đổi. Ta có thể thêm, chèn, xóa, thay thế và đảo nội dung trên cùng builder rồi tạo một `String` kết quả bằng `toString()`.

`StringBuilder` không phải lựa chọn bắt buộc cho mọi phép nối. Với biểu thức nối đơn giản, toán tử `+` thường rõ ràng và compiler/JDK hiện đại có thể tối ưu hóa. Builder phát huy tác dụng khi quá trình tích lũy diễn ra qua nhiều thao tác hoặc nhiều vòng lặp mà ta muốn tránh tạo chuỗi trung gian không cần thiết.

Bài thuộc chương **StringBuilder** của module `JAVA_VERSION_JAVA5`. Nội dung hệ thống hóa tính bất biến của `String`, API thao tác nội dung, capacity, Unicode, hiệu năng và an toàn luồng; chỉ tập trung vào cách dùng còn phù hợp trong Java hiện đại.

## 1. Vì sao String immutable?

Một object `String` không cho phép thay đổi nội dung sau khi được tạo. Các thao tác như `concat()`, `replace()`, `substring()` hoặc `toUpperCase()` trả về một chuỗi kết quả; chúng không sửa object ban đầu.

```java
String text = "Java";
String changed = text.concat(" 5");

System.out.println(text);    // Java
System.out.println(changed); // Java 5
```

Tính bất biến giúp chuỗi dễ chia sẻ giữa nhiều phần của chương trình:

- Nội dung không bị thay đổi bất ngờ sau khi truyền cho method khác.
- Có thể dùng làm key trong map mà không lo key đổi nội dung sau khi chèn.
- String literal và chuỗi dùng chung có thể được tái sử dụng an toàn.
- Việc truyền chuỗi qua các ranh giới thread đơn giản hơn vì không có thao tác sửa nội dung.

Đổi lại, nếu liên tục tạo kết quả mới từ các mảnh chuỗi trong một vòng lặp, chương trình có thể tạo nhiều object trung gian. Đây là tình huống mà builder có thể giúp tích lũy nội dung hiệu quả hơn.

## 2. StringBuilder là vùng đệm có thể thay đổi

`StringBuilder` lưu chuỗi ký tự trong một vùng đệm có thể mở rộng. Các method như `append()`, `insert()`, `delete()` và `replace()` cập nhật chính builder rồi trả về builder để có thể nối chuỗi lời gọi. Một số method truy cập/sửa theo index như `setCharAt()` trả về `void`.

```java
StringBuilder builder = new StringBuilder();
builder.append("Java");
builder.append(' ');
builder.append(5);

String result = builder.toString();
System.out.println(result); // Java 5
```

Khác với `String`, các lời gọi `append()` không tạo ra một `String` kết quả mới sau mỗi thao tác. Chúng thay đổi nội dung bên trong builder.

Builder có thể được khởi tạo rỗng, từ một `String` hoặc với capacity ban đầu:

```java
StringBuilder empty = new StringBuilder();
StringBuilder fromText = new StringBuilder("Hello");
StringBuilder sized = new StringBuilder(128);
```

Capacity là dung lượng vùng đệm, không phải độ dài văn bản hiện tại. Một builder có thể có capacity lớn hơn length.

## 3. Khi nào nên dùng StringBuilder?

Dùng builder khi:

- Ghép nhiều phần trong vòng lặp.
- Xây dựng nội dung qua nhiều nhánh điều kiện.
- Tạo báo cáo, câu lệnh hiển thị hoặc nội dung nhiều dòng từ các trường.
- Chỉnh sửa một chuỗi nhiều lần tại cùng một vùng đệm.
- Cần truyền một vùng tích lũy qua nhiều helper method trong cùng một luồng xử lý.

Ví dụ tích lũy danh sách:

```java
List<String> names = List.of("An", "Bình", "Chi");
StringBuilder output = new StringBuilder();

for (int i = 0; i < names.size(); i++) {
    if (i > 0) {
        output.append(", ");
    }
    output.append(names.get(i));
}

String result = output.toString();
```

Ở đây builder giữ toàn bộ kết quả trong một vùng đệm. Không cần tạo chuỗi mới cho mỗi bước nối trong vòng lặp.

Nếu chỉ có một biểu thức đơn giản như `String message = "Hello, " + name;`, toán tử `+` thường dễ đọc hơn. Không chuyển mọi phép nối thành builder theo một quy tắc máy móc.

## 4. Toán tử + và tối ưu hóa nối chuỗi hiện đại

Compiler Java có thể chuyển một biểu thức nối chuỗi thành cơ chế nối hiệu quả ở bytecode/runtime. Các JDK hiện đại dùng cơ chế nối chuỗi được tối ưu hóa; vì vậy, không nên mặc định rằng mọi biểu thức `+` đều tạo một chuỗi trung gian cho từng toán hạng.

Ví dụ:

```java
String label = "user=" + userId + ", state=" + state;
```

Biểu thức này ngắn, dễ đọc và là cách viết phù hợp. Dùng `StringBuilder` khi có quá trình tích lũy rõ ràng:

```java
StringBuilder report = new StringBuilder();
for (Record record : records) {
    report.append(record.id())
          .append(':')
          .append(record.status())
          .append('\n');
}
```

Không thay thế toán tử `+` chỉ vì một nhận định chung rằng builder luôn nhanh hơn. Hãy viết code rõ ràng trước; nếu nối chuỗi là điểm nóng hiệu năng, đo trên JDK và dữ liệu thực tế bằng benchmark phù hợp.

## 5. append() — thêm nội dung vào cuối

`append()` là method được dùng thường xuyên nhất. Builder hỗ trợ nhiều kiểu dữ liệu và kiểu tham chiếu:

```java
StringBuilder builder = new StringBuilder();

builder.append("count=").append(12);
builder.append(", active=").append(true);
builder.append(", ratio=").append(0.75);
builder.append(", marker=").append('X');

String text = builder.toString();
```

Các overload hữu ích:

| Method | Nội dung thêm |
| --- | --- |
| `append(String)` | Nội dung chuỗi |
| `append(CharSequence)` | Nội dung của chuỗi ký tự |
| `append(char)` | Một ký tự |
| `append(char[])` | Mảng ký tự |
| `append(Object)` | Biểu diễn từ `String.valueOf(object)` |
| `append(int)`, `append(long)` | Số nguyên |
| `append(float)`, `append(double)` | Số thực |
| `append(boolean)` | Giá trị boolean |

Có overload nhận khoảng ký tự, ví dụ `append(CharSequence, start, end)`, để thêm một đoạn mà không cần tạo substring trung gian.

Khi append một object, builder dùng biểu diễn chuỗi của object. Hãy bảo đảm `toString()` của object phù hợp với mục đích hiển thị và không làm lộ dữ liệu nhạy cảm.

## 6. insert() — chèn vào vị trí

`insert(index, value)` chèn nội dung tại vị trí chỉ định, đẩy phần phía sau sang phải:

```java
StringBuilder builder = new StringBuilder("Jva");
builder.insert(1, "a");

System.out.println(builder); // Java
```

Chỉ số được tính theo đơn vị UTF-16 code unit, tương tự chỉ số của `String`. Index hợp lệ nằm từ 0 đến length, bao gồm vị trí cuối chuỗi để chèn thêm.

Chèn gần đầu hoặc giữa builder thường cần dịch chuyển phần ký tự phía sau. Nếu thực hiện nhiều lần trên chuỗi rất dài, hãy cân nhắc thứ tự thao tác hoặc cách xây dựng kết quả từ đầu.

## 7. delete() và deleteCharAt() — xóa nội dung

`delete(start, end)` xóa đoạn từ start đến trước end; `deleteCharAt(index)` xóa một UTF-16 code unit:

```java
StringBuilder builder = new StringBuilder("Java 2025!");
builder.delete(4, 9);
System.out.println(builder); // Java!

builder.deleteCharAt(4);
System.out.println(builder); // Java
```

Khoảng xóa dùng quy ước nửa mở [start, end), giống nhiều API chuỗi và collection trong Java. Nếu start == end, không có ký tự nào bị xóa.

Khi xóa nội dung có ký tự ngoài BMP, không nên giả định một ký tự hiển thị tương ứng với một char; phần Unicode bên dưới sẽ giải thích sự khác biệt giữa code unit và code point.

## 8. replace() và reverse()

`replace(start, end, text)` thay thế một đoạn bằng nội dung mới:

```java
StringBuilder builder = new StringBuilder("Hello Java");
builder.replace(6, 10, "World");
System.out.println(builder); // Hello World
```

`reverse()` đảo thứ tự nội dung và trả về chính builder:

```java
StringBuilder builder = new StringBuilder("drawer");
builder.reverse();
System.out.println(builder); // reward
```

`reverse()` xử lý cặp surrogate để tránh đảo rời hai code unit của một surrogate pair hợp lệ. Tuy nhiên, đảo chuỗi theo code point vẫn không đồng nghĩa đảo đúng mọi grapheme cluster mà người dùng nhìn thấy; emoji kết hợp dấu, variation selector hoặc chuỗi ký tự ghép có thể gồm nhiều code point.

## 9. Đọc và sửa ký tự tại vị trí

`StringBuilder` có các method truy cập theo index:

| Method | Chức năng |
| --- | --- |
| `charAt(index)` | Đọc UTF-16 code unit tại vị trí |
| `setCharAt(index, ch)` | Thay UTF-16 code unit tại vị trí |
| `indexOf(text)` | Tìm vị trí xuất hiện đầu tiên |
| `lastIndexOf(text)` | Tìm vị trí xuất hiện cuối cùng |
| `substring(start, end)` | Tạo String từ một đoạn |
| `subSequence(start, end)` | Trả về CharSequence biểu diễn đoạn |

Ví dụ:

```java
StringBuilder builder = new StringBuilder("JXva");
builder.setCharAt(1, 'a');

int position = builder.indexOf("va");
String part = builder.substring(position);
System.out.println(builder); // Java
System.out.println(part);    // va
```

`substring()` không trả về một builder con để chỉnh sửa độc lập; nó trả về `String`. Nếu cần tiếp tục sửa đoạn con, tạo builder mới từ đoạn đó.

## 10. length() và capacity() khác nhau

Hai khái niệm cần phân biệt:

- `length()` là số UTF-16 code unit hiện đang chứa trong builder.
- `capacity()` là dung lượng vùng đệm có thể chứa trước khi cần mở rộng.

```java
StringBuilder builder = new StringBuilder(32);
builder.append("Java");

System.out.println(builder.length());   // 4
System.out.println(builder.capacity()); // ít nhất 32
```

Capacity không phải số ký tự còn trống, cũng không phải giới hạn độ dài cuối cùng. Builder có thể tự mở rộng khi cần.

Constructor không tham số tạo builder với capacity ban đầu 16. Constructor nhận String tạo capacity dựa trên độ dài chuỗi ban đầu cộng phần dự trữ. Đây là chi tiết khởi tạo; không nên phụ thuộc vào thuật toán tăng capacity cụ thể của JDK.

## 11. ensureCapacity() và trimToSize()

Nếu biết gần đúng kích thước kết quả, có thể cấp capacity trước để giảm số lần mở rộng:

```java
StringBuilder builder = new StringBuilder();
builder.ensureCapacity(10_000);

for (int i = 0; i < 1_000; i++) {
    builder.append("record-").append(i).append('\n');
}
```

`ensureCapacity(minimumCapacity)` bảo đảm capacity ít nhất bằng giá trị yêu cầu. Nếu builder đã đủ lớn, method không cần thay đổi vùng đệm.

`trimToSize()` yêu cầu giảm capacity về gần đúng length hiện tại:

```java
builder.trimToSize();
```

Không gọi `trimToSize()` sau mỗi lần append. Việc thu nhỏ rồi lại mở rộng có thể tạo thêm công việc cấp phát và sao chép. Chỉ cân nhắc khi builder sẽ được giữ lâu với phần capacity dư lớn và đã đo được lợi ích bộ nhớ.

## 12. setLength() và vùng đệm

`setLength(newLength)` điều chỉnh độ dài:

- Nếu độ dài mới nhỏ hơn length hiện tại, phần đuôi bị cắt.
- Nếu độ dài mới lớn hơn length hiện tại, các vị trí thêm vào được điền bằng ký tự null UTF-16 (U+0000).

Ví dụ:

```java
StringBuilder builder = new StringBuilder("JavaScript");
builder.setLength(4);
System.out.println(builder); // Java
```

Mở rộng length:

```java
StringBuilder builder = new StringBuilder("A");
builder.setLength(3);

System.out.println(builder.length()); // 3
System.out.println((int) builder.charAt(1)); // 0
```

Các ký tự null không giống dấu cách. Chỉ tăng length khi thực sự cần một vùng ký tự có giá trị khởi tạo như vậy; nếu mục tiêu là thêm văn bản, dùng `append()`.

## 13. Unicode: index là UTF-16 code unit

`StringBuilder` tương thích với mô hình chuỗi UTF-16 của Java. `length()`, `charAt()`, `insert()`, `delete()` và các index khác làm việc theo UTF-16 code unit, không phải số Unicode code point hoặc số ký tự người dùng nhìn thấy.

Ví dụ emoji thường dùng surrogate pair:

```java
String emoji = "😀";
StringBuilder builder = new StringBuilder(emoji);

System.out.println(builder.length()); // 2 code unit
System.out.println(builder.codePointCount(0, builder.length())); // 1 code point
```

Khi cần duyệt theo code point:

```java
StringBuilder builder = new StringBuilder("A😀B");

for (int i = 0; i < builder.length();) {
    int codePoint = builder.codePointAt(i);
    System.out.println(Character.toChars(codePoint));
    i += Character.charCount(codePoint);
}
```

`codePointAt(index)` đọc code point bắt đầu tại index, còn `Character.charCount(codePoint)` cho biết code point đó chiếm một hay hai UTF-16 code unit. Các method index vẫn nhận index theo code unit; cần tính đúng offset khi cắt hoặc sửa chuỗi Unicode.

Nếu cần thêm một Unicode code point từ số nguyên, dùng `appendCodePoint(int)`:

```java
StringBuilder builder = new StringBuilder("Hello ");
builder.appendCodePoint(0x1F600);

System.out.println(builder); // Hello 😀
```

Method này thêm đúng biểu diễn UTF-16 của code point. Trước khi dùng giá trị đến từ input, có thể kiểm tra bằng `Character.isValidCodePoint(codePoint)`.

## 14. Không giả định một code point là một ký tự hiển thị

Một ký tự người dùng nhìn thấy có thể gồm nhiều code point, ví dụ chữ cái kết hợp dấu hoặc emoji có skin tone/ZWJ sequence. Ngay cả duyệt code point cũng chưa đủ để chia chuỗi theo grapheme cluster.

Nếu yêu cầu nghiệp vụ liên quan đến ký tự hiển thị, giới hạn độ dài hiển thị hoặc cắt văn bản mà không tách emoji, cần dùng xử lý Unicode theo grapheme boundary phù hợp. Không dùng `length()` như số ký tự hiển thị.

Ví dụ:

```java
String text = "e\u0301"; // Chữ e và combining acute accent.
System.out.println(text.length()); // 2 UTF-16 code unit
System.out.println(text.codePointCount(0, text.length())); // 2 code point
```

Hai code point trong ví dụ có thể được hiển thị như một grapheme. Việc chuẩn hóa Unicode bằng `Normalizer` là một vấn đề riêng; normalization không thay thế thuật toán phân đoạn grapheme.

## 15. toString() tạo kết quả String

Sau khi xây dựng xong nội dung, gọi `toString()` để lấy `String`:

```java
StringBuilder builder = new StringBuilder();
builder.append("Hello").append(' ').append("Java");

String result = builder.toString();
```

Chuỗi trả về có nội dung tương ứng tại thời điểm gọi. Sau đó, tiếp tục sửa builder không làm thay đổi String đã nhận:

```java
StringBuilder builder = new StringBuilder("draft");
String snapshot = builder.toString();

builder.append("-updated");

System.out.println(snapshot); // draft
System.out.println(builder);  // draft-updated
```

Hãy gọi `toString()` tại ranh giới cần một giá trị immutable, chẳng hạn trả kết quả từ method, làm key, truyền cho API chỉ nhận String hoặc publish cho thread khác.

Không gọi `toString()` sau từng append nếu chưa cần kết quả trung gian; làm vậy có thể tạo nhiều String không cần thiết.

## 16. StringBuilder không thread-safe

`StringBuilder` không đồng bộ hóa các thao tác. Nếu nhiều thread cùng sửa một builder mà không có phối hợp, kết quả có thể sai hoặc các thao tác có thể quan sát trạng thái không nhất quán.

Mẫu phù hợp là tạo builder cục bộ cho mỗi lần xử lý:

```java
String buildMessage(String user, int count) {
    StringBuilder builder = new StringBuilder();
    builder.append("user=").append(user);
    builder.append(", count=").append(count);
    return builder.toString();
}
```

Mỗi lần gọi có builder riêng nên không có tranh chấp giữa các thread qua biến builder này. Nếu cần chia sẻ kết quả, publish String bất biến sau khi hoàn tất.

Nếu nhiều thread bắt buộc phải cập nhật cùng một builder, cần một cơ chế đồng bộ bao quanh toàn bộ chuỗi thao tác liên quan. Chỉ đồng bộ từng lời gọi riêng lẻ mà không bảo vệ invariant tổng thể có thể vẫn tạo kết quả sai về logic.

## 17. Ghép danh sách có delimiter

Nếu mục tiêu chỉ là ghép các chuỗi bằng dấu phân cách, API chuẩn có thể diễn đạt ý định rõ hơn việc tự quản lý builder:

```java
List<String> names = List.of("An", "Bình", "Chi");
String result = String.join(", ", names);
```

Với stream:

```java
String result = names.stream()
    .map(String::trim)
    .collect(Collectors.joining(", "));
```

`String.join()` phù hợp khi đã có các phần tử dạng CharSequence. `Collectors.joining()` phù hợp trong pipeline stream, có thể chỉ định delimiter, prefix và suffix. Dùng `StringBuilder` khi cần kiểm soát từng bước tích lũy hoặc nội dung được tạo từ nhiều nhánh logic.

## 18. Index và giới hạn thường gặp

Các method thao tác theo vị trí kiểm tra giới hạn index. Ví dụ, `charAt(index)` và `deleteCharAt(index)` yêu cầu index nằm trong khoảng từ 0 đến length - 1; `insert(index, value)` cho phép index bằng length; các method nhận đoạn yêu cầu start và end tạo thành khoảng hợp lệ.

```java
StringBuilder builder = new StringBuilder("Java");

builder.insert(builder.length(), " 5"); // Chèn ở cuối, hợp lệ.
builder.delete(0, 1);                   // Xóa ký tự đầu.
```

Nếu index không hợp lệ, method ném exception chỉ số chuỗi như `StringIndexOutOfBoundsException`. Đừng tự tính offset từ số ký tự hiển thị khi chuỗi có surrogate pair; hãy xác định rõ offset đang tính theo UTF-16 code unit hay code point.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `String` để cộng dồn trong vòng lặp lớn | Có thể tạo nhiều chuỗi trung gian | Dùng builder cục bộ khi profiling hoặc cấu trúc thuật toán cho thấy phù hợp |
| Dùng `StringBuilder` cho một biểu thức nối đơn giản | Code dài và khó đọc hơn | Giữ toán tử `+` khi biểu thức ngắn, rõ |
| Gọi `toString()` sau mỗi lần append | Tạo nhiều kết quả String trung gian | Chỉ tạo String ở ranh giới cần kết quả |
| Nhầm `capacity()` với `length()` | Dự đoán sai kích thước nội dung | Dùng length cho nội dung hiện có, capacity cho vùng đệm |
| Gọi `trimToSize()` liên tục | Có thể phát sinh cấp phát/sao chép không cần thiết | Chỉ cân nhắc khi builder được giữ lâu và capacity dư đáng kể |
| Chia sẻ builder giữa nhiều thread | Race condition và nội dung không nhất quán | Dùng builder riêng mỗi thread hoặc đồng bộ toàn bộ thao tác |
| Coi index là số ký tự hiển thị | Có thể cắt đôi surrogate pair hoặc grapheme | Phân biệt UTF-16 code unit, code point và grapheme |
| Dùng `deleteCharAt()` trên một nửa surrogate pair | Tạo chuỗi Unicode không hợp lệ | Duyệt và sửa theo code point khi cần |
| Dùng `setLength()` để thêm khoảng trắng | Có thể thêm ký tự null thay vì space | Dùng append với chuỗi/ký tự mong muốn |
| Dùng builder để ghép danh sách delimiter đơn giản | Phải tự xử lý dấu phân cách và phần tử đầu/cuối | Cân nhắc `String.join()` hoặc `Collectors.joining()` |

## 20. Bài thực hành

### Bài 1: Phân biệt String và StringBuilder

```java
String text = "Java";
text.concat(" 5");

StringBuilder builder = new StringBuilder("Java");
builder.append(" 5");
```

**Câu hỏi:** Sau hai đoạn lệnh, nội dung của text và builder là gì?

**Đáp án:** `text` vẫn là `"Java"` vì kết quả của `concat()` không được gán lại. `builder` chứa `"Java 5"` vì `append()` sửa builder.

### Bài 2: Capacity và length

```java
StringBuilder builder = new StringBuilder(100);
builder.append("abc");
```

**Câu hỏi:** length và capacity khác nhau như thế nào?

**Đáp án:** length bằng 3; capacity ít nhất bằng 100. Capacity mô tả dung lượng vùng đệm, không phải số ký tự hiện có.

### Bài 3: Chèn và xóa theo khoảng

```java
StringBuilder builder = new StringBuilder("abcdef");
builder.insert(3, "-");
builder.delete(1, 3);
```

**Câu hỏi:** Nội dung cuối là gì?

**Đáp án:** Sau insert là `"abc-def"`; delete(1, 3) xóa hai ký tự tại index 1 và 2, kết quả là `"a-def"`.

### Bài 4: Unicode code point

Một builder chứa chuỗi `"A😀B"`.

**Câu hỏi:** Vì sao length lớn hơn số code point?

**Đáp án:** Emoji trong ví dụ được biểu diễn bằng surrogate pair gồm hai UTF-16 code unit nhưng là một Unicode code point. length đếm code unit.

### Bài 5: Chọn API

Một method cần ghép tên của một danh sách bằng dấu phẩy và khoảng trắng.

**Gợi ý:** Dùng `String.join(", ", names)` hoặc `Collectors.joining(", ")` nếu đang ở stream pipeline. Chỉ dùng builder khi cần logic tích lũy tùy chỉnh.

## 21. Quy tắc áp dụng trong Java hiện đại

1. Hiểu `String` immutable và `StringBuilder` mutable; các method sửa builder cập nhật cùng object.
2. Dùng builder cho tích lũy qua nhiều bước hoặc vòng lặp; giữ toán tử `+` cho biểu thức nối ngắn và dễ đọc.
3. Dùng `append()`, `insert()`, `delete()`, `replace()` và `reverse()` theo đúng index UTF-16.
4. Phân biệt `length()` với `capacity()`; chỉ đặt capacity trước khi xây dựng nếu có ước lượng hữu ích.
5. Không phụ thuộc thuật toán tăng capacity cụ thể; dùng `ensureCapacity()` khi cần bảo đảm dung lượng tối thiểu.
6. Chỉ dùng `trimToSize()` khi có lý do về bộ nhớ và đã đo tác động.
7. Dùng `appendCodePoint()` và các API code point khi xử lý code point ngoài BMP; không đồng nhất code point với grapheme.
8. Gọi `toString()` ở ranh giới cần String immutable và tránh tạo snapshot trung gian không cần thiết.
9. Giữ builder ở phạm vi một thread; publish String sau khi hoàn tất nếu cần chia sẻ.
10. Dùng `String.join()` hoặc `Collectors.joining()` cho bài toán ghép phần tử có delimiter đơn giản.

`StringBuilder` là công cụ tích lũy và chỉnh sửa văn bản trong một vùng đệm có thể thay đổi. Dùng nó khi quá trình xây dựng chuỗi có nhiều bước, quản lý đúng index và Unicode, giữ builder trong phạm vi an toàn luồng, rồi chuyển sang String immutable tại ranh giới cần kết quả ổn định.
