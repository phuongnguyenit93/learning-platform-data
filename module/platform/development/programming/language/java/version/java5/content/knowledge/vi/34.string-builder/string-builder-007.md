# charAt, setCharAt, substring và subSequence

## 1. Bốn thao tác trên chuỗi có thể thay đổi

`StringBuilder` là chuỗi ký tự có thể thay đổi (mutable) được đưa vào Java 5. Nó phù hợp khi chương trình cần xây dựng hoặc chỉnh sửa nội dung nhiều lần mà không tạo một đối tượng `String` mới sau mỗi thao tác nối.

Bốn phương thức trong bài giải quyết hai nhóm nhu cầu:

- `charAt(int index)` đọc một đơn vị `char` tại vị trí đã cho.
- `setCharAt(int index, char ch)` thay đơn vị `char` tại vị trí đó.
- `substring(int start, int end)` tạo một `String` từ một đoạn ký tự.
- `subSequence(int start, int end)` lấy đoạn ký tự theo hợp đồng `CharSequence`.

Điểm cần nắm vững là chỉ số của `StringBuilder` tính theo đơn vị UTF-16 `char`, không phải theo Unicode code point hay ký tự mà người dùng nhìn thấy. Vì vậy, thao tác theo chỉ số cần hiểu rõ biên, cặp surrogate và việc một phương thức có làm thay đổi builder hay tạo kết quả riêng.

Bài thuộc chương **StringBuilder** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào các API vẫn được dùng trong Java hiện đại, đồng thời giữ ví dụ tương thích Java 5: không dùng lambda, diamond operator hay cú pháp try-with-resources.

## 2. charAt(index): đọc một đơn vị char

`charAt(int index)` trả về đơn vị UTF-16 `char` tại vị trí `index`.

Ví dụ:

```java
StringBuilder text = new StringBuilder("Java");

char first = text.charAt(0);
char last = text.charAt(text.length() - 1);

System.out.println(first); // J
System.out.println(last);  // a
```

Chỉ số bắt đầu từ zero:

| Vị trí | Ký tự | Giá trị |
| ---: | --- | --- |
| 0 | J | `text.charAt(0)` |
| 1 | a | `text.charAt(1)` |
| 2 | v | `text.charAt(2)` |
| 3 | a | `text.charAt(3)` |

Nếu builder có độ dài `n`, chỉ số hợp lệ là từ `0` đến `n - 1`. Với builder rỗng, không có chỉ số hợp lệ cho `charAt`.

### 2.1. charAt không trả về toàn bộ Unicode code point

Một `char` trong Java là một đơn vị mã UTF-16. Nhiều ký tự phổ biến nằm trong một đơn vị, nhưng code point ngoài Basic Multilingual Plane được biểu diễn bằng một cặp surrogate gồm hai `char`.

Ví dụ rocket được biểu diễn bằng cặp surrogate:

```java
StringBuilder text = new StringBuilder("\uD83D\uDE80");

System.out.println(text.length()); // 2
System.out.println(Integer.toHexString(text.charAt(0))); // d83d
System.out.println(Integer.toHexString(text.charAt(1))); // de80
System.out.println(Integer.toHexString(text.codePointAt(0))); // 1f680
```

`charAt(0)` chỉ trả high surrogate; `charAt(1)` trả low surrogate. Muốn đọc code point tại một vị trí, dùng `codePointAt(index)` và di chuyển theo số đơn vị UTF-16 mà code point chiếm:

```java
int codePoint = text.codePointAt(0);
int nextIndex = text.offsetByCodePoints(0, 1);

System.out.println(
        new String(Character.toChars(codePoint))
);
System.out.println(nextIndex); // 2
```

`codePointAt` và `offsetByCodePoints` giúp xử lý code point, nhưng vẫn không đồng nghĩa với một ký tự hiển thị hoàn chỉnh. Một grapheme có thể gồm nhiều code point, ví dụ chữ cái cộng dấu kết hợp hoặc emoji ghép bằng zero-width joiner.

### 2.2. Kiểm tra chỉ số trước khi đọc

Nếu chỉ số đến từ dữ liệu bên ngoài, kiểm tra trước để đưa ra lỗi dễ hiểu:

```java
static char readAt(StringBuilder text, int index) {
    if (index < 0 || index >= text.length()) {
        throw new IndexOutOfBoundsException(
                "index=" + index + ", length=" + text.length()
        );
    }

    return text.charAt(index);
}
```

Bản thân `charAt` cũng kiểm tra biên và ném `StringIndexOutOfBoundsException` khi chỉ số không hợp lệ. Kiểm tra ở tầng nghiệp vụ hữu ích khi cần thông báo lỗi có ngữ cảnh; không cần lặp lại kiểm tra ở mọi lớp nếu đầu vào đã được xác thực rõ ràng.

## 3. setCharAt(index, ch): thay một đơn vị char tại chỗ

`setCharAt(int index, char ch)` thay ký tự UTF-16 tại vị trí đã cho. Phương thức sửa trực tiếp builder và không trả về một chuỗi mới.

Ví dụ:

```java
StringBuilder name = new StringBuilder("java");

name.setCharAt(0, 'J');
name.setCharAt(3, 'A');

System.out.println(name); // JavA
System.out.println(name.length()); // 4
```

Sau khi gọi `setCharAt`:

- Nội dung tại index được thay đổi.
- `length()` không thay đổi.
- Các vị trí sau index không dịch chuyển.
- Những tham chiếu khác tới cùng builder quan sát được nội dung đã sửa.

### 3.1. setCharAt không chèn hoặc xóa ký tự

Không dùng `setCharAt` khi mục tiêu là thêm hoặc loại bỏ ký tự. Phương thức chỉ thay một đơn vị đang tồn tại.

| Nhu cầu | Phương thức phù hợp |
| --- | --- |
| Đọc ký tự tại vị trí | `charAt(index)` |
| Thay một đơn vị char hiện có | `setCharAt(index, ch)` |
| Chèn nội dung | `insert(offset, value)` |
| Xóa một đơn vị char | `deleteCharAt(index)` |
| Xóa một đoạn | `delete(start, end)` |
| Thay một đoạn | `replace(start, end, value)` |

Ví dụ phân biệt:

```java
StringBuilder text = new StringBuilder("cat");

text.setCharAt(1, 'u'); // cut
text.insert(3, "er");   // cuter
text.deleteCharAt(0);   // uter

System.out.println(text);
```

Các thao tác chèn và xóa có thể làm thay đổi length và dịch chuyển chỉ số của phần nội dung phía sau. Sau một lần sửa cấu trúc, không dùng lại index cũ nếu vị trí của nội dung đã thay đổi.

### 3.2. setCharAt có thể phá vỡ cặp surrogate

Vì `setCharAt` thay đúng một đơn vị `char`, gọi nó vào giữa một cặp surrogate có thể tạo chuỗi UTF-16 không còn ghép cặp hợp lệ.

Ví dụ không an toàn:

```java
StringBuilder text = new StringBuilder("\uD83D\uDE80");

// Thay high surrogate, để lại low surrogate đứng riêng.
text.setCharAt(0, 'R');
```

Nếu muốn thay toàn bộ code point, xác định độ dài code point cũ rồi thay cả đoạn bằng `replace`:

```java
StringBuilder text = new StringBuilder("\uD83D\uDE80");

int index = 0;
int oldCodePoint = text.codePointAt(index);
int end = index + Character.charCount(oldCodePoint);

text.replace(
        index,
        end,
        new String(Character.toChars('R'))
);

System.out.println(text); // R
```

Trong ví dụ này, code point cũ chiếm hai đơn vị UTF-16; thao tác thay thế loại bỏ cả cặp surrogate và chèn ký tự mới.

### 3.3. Hàm thay code point có kiểm tra biên

Có thể đóng gói thao tác thay code point để tránh caller vô tình truyền index trỏ vào low surrogate của một cặp hợp lệ:

```java
static void replaceCodePointAt(
        StringBuilder text,
        int index,
        int replacementCodePoint) {

    if (text == null) {
        throw new NullPointerException("text");
    }

    if (!Character.isValidCodePoint(replacementCodePoint)
            || (replacementCodePoint >= 0xD800
                && replacementCodePoint <= 0xDFFF)) {
        throw new IllegalArgumentException("invalid Unicode scalar value");
    }

    if (index < 0 || index >= text.length()) {
        throw new IndexOutOfBoundsException("index=" + index);
    }

    if (index > 0
            && Character.isHighSurrogate(text.charAt(index - 1))
            && Character.isLowSurrogate(text.charAt(index))) {
        throw new IllegalArgumentException(
                "index points to the second unit of a surrogate pair"
        );
    }

    int oldCodePoint = text.codePointAt(index);
    int end = index + Character.charCount(oldCodePoint);

    text.replace(
            index,
            end,
            new String(Character.toChars(replacementCodePoint))
    );
}
```

Các API `Character.isValidCodePoint`, `Character.charCount`, `Character.toChars` và thao tác code point liên quan đã có trong Java 5. Hàm này thay một code point tại vị trí bắt đầu của nó; nó không giải quyết ranh giới grapheme mà người dùng nhìn thấy.

## 4. substring(start, end): lấy một đoạn thành String

`substring(int start, int end)` trả về một `String` chứa phần ký tự từ `start` đến trước `end`.

Quy ước range là **đóng ở đầu, mở ở cuối**:

```text
StringBuilder:  J  a  v  a  5
Index:          0  1  2  3  4  5
                |-----------|
                start=1, end=4
                Kết quả: "ava"
```

Với `start = 1` và `end = 4`, kết quả gồm index 1, 2, 3; không gồm index 4.

Ví dụ:

```java
StringBuilder text = new StringBuilder("Java 5");

String language = text.substring(0, 4);
String version = text.substring(5);

System.out.println(language); // Java
System.out.println(version);  // 5
```

Các overload thường dùng:

| Phương thức | Phạm vi |
| --- | --- |
| `substring(start)` | Từ start đến hết builder |
| `substring(start, end)` | Từ start đến trước end |

### 4.1. Điều kiện hợp lệ của range

Với builder có length là `n`, range hợp lệ cần thỏa:

- `start >= 0`.
- `end <= n`.
- `start <= end`.

Vì vậy:

| Lời gọi | Kết quả |
| --- | --- |
| `substring(0, length())` | Toàn bộ nội dung |
| `substring(length(), length())` | Chuỗi rỗng |
| `substring(2, 2)` | Chuỗi rỗng nếu index nằm trong biên |
| `substring(-1, 2)` | Ném lỗi chỉ số |
| `substring(0, length() + 1)` | Ném lỗi chỉ số |
| `substring(3, 1)` | Ném lỗi vì start lớn hơn end |

Khi range không hợp lệ, phương thức ném `StringIndexOutOfBoundsException`. Không dùng phép cắt để tự động kẹp index vào biên nếu điều đó có thể che giấu lỗi tính toán ở caller.

### 4.2. substring không sửa builder gốc

`substring` tạo một `String` riêng. Thay đổi builder sau đó không làm thay đổi chuỗi đã lấy:

```java
StringBuilder builder = new StringBuilder("service-ready");

String snapshot = builder.substring(0, 7);

builder.setCharAt(0, 'S');
builder.append("-v2");

System.out.println(snapshot); // service
System.out.println(builder);  // Service-ready-v2
```

Đặc tính này hữu ích khi cần tạo giá trị bất biến để trả về, làm key, lưu log hoặc truyền cho thành phần khác.

### 4.3. substring(start) và trường hợp start bằng length

`substring(start)` tương đương lấy từ start đến `length()`. Khi start bằng length, kết quả là chuỗi rỗng. Khi start lớn hơn length hoặc âm, phương thức ném lỗi chỉ số.

Điều này khác với `charAt(length())`: substring cho phép đoạn rỗng tại cuối builder, còn charAt yêu cầu một ký tự đang tồn tại.

## 5. subSequence(start, end): lấy đoạn theo CharSequence

`StringBuilder` triển khai `CharSequence`. Vì vậy nó cung cấp `subSequence(int start, int end)` để đáp ứng hợp đồng của interface này.

Ví dụ:

```java
StringBuilder builder = new StringBuilder("transaction-2026");

CharSequence prefix = builder.subSequence(0, 11);
CharSequence suffix = builder.subSequence(12, builder.length());

System.out.println(prefix); // transaction
System.out.println(suffix); // 2026
```

Khác biệt về kiểu trả về:

| Phương thức | Kiểu trả về |
| --- | --- |
| `substring(start, end)` | `String` |
| `subSequence(start, end)` | `CharSequence` |

Cả hai dùng cùng quy tắc biên: start được tính, end không được tính. `subSequence` được cung cấp để code làm việc với abstraction `CharSequence` mà không cần biết nguồn ban đầu là `String` hay `StringBuilder`.

### 5.1. Không nên ép kiểu kết quả thành String

`subSequence` có kiểu trả về `CharSequence`. Caller nên dựa vào kiểu hợp đồng này:

```java
CharSequence part = builder.subSequence(0, 5);
String text = part.toString();
```

Không viết code phụ thuộc vào việc ép kiểu trực tiếp kết quả sang `String`. Nếu cần chắc chắn có `String` để lưu hoặc truyền qua API yêu cầu String, gọi `toString()` một cách tường minh.

### 5.2. subSequence không phải cách tạo một view có thể sửa builder gốc

Không xem `subSequence` của `StringBuilder` như một cửa sổ sống (live view) để sửa ngược builder. Kết quả được trả về là đoạn ký tự độc lập theo hành vi của StringBuilder; thay đổi builder gốc sau đó không làm nội dung subsequence đã lấy thay đổi.

Nếu cần sửa trực tiếp builder gốc, dùng index cùng `setCharAt`, `insert`, `delete` hoặc `replace` trên chính builder.

## 6. Dùng chung range cho substring và subSequence

Hai phương thức có cùng quy tắc range, vì vậy một đoạn có thể được dùng theo hai cách:

```java
StringBuilder source = new StringBuilder("event=created");

int equalsIndex = source.indexOf("=");
int valueStart = equalsIndex + 1;

String key = source.substring(0, equalsIndex);
CharSequence value = source.subSequence(
        valueStart,
        source.length()
);

System.out.println(key);   // event
System.out.println(value); // created
```

Ở ví dụ này:

- `indexOf` tìm dấu phân cách.
- `substring` tạo key có kiểu String.
- `subSequence` tạo đoạn value có kiểu CharSequence.
- Builder ban đầu vẫn giữ nguyên nội dung.

Nếu dấu phân cách không tồn tại, `indexOf` trả `-1`. Phải kiểm tra trước khi tính range; nếu dùng trực tiếp `-1` làm end, substring sẽ ném lỗi chỉ số.

```java
int separator = source.indexOf("=");

if (separator < 0) {
    throw new IllegalArgumentException("missing '='");
}

String key = source.substring(0, separator);
String value = source.substring(separator + 1);
```

Kiểm tra dữ liệu trước khi tạo range giúp lỗi được báo tại đúng nơi phát sinh thay vì để exception chỉ số xuất hiện ở một thao tác cắt sau đó.

## 7. Chỉ số UTF-16 và các lỗi khi duyệt nội dung

`StringBuilder.length()` trả số đơn vị UTF-16, không phải số code point. Do đó vòng lặp:

```java
for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    process(ch);
}
```

duyệt từng đơn vị `char`. Với ký tự supplementary, vòng lặp sẽ gọi xử lý hai lần: một lần cho high surrogate và một lần cho low surrogate.

Nếu logic cần xử lý theo code point:

```java
for (int i = 0; i < text.length();) {
    int codePoint = text.codePointAt(i);
    processCodePoint(codePoint);
    i += Character.charCount(codePoint);
}
```

Cách này xử lý code point đúng khi builder chứa các cặp surrogate hợp lệ. Nếu dữ liệu có thể chứa surrogate không ghép cặp, ứng dụng cần quy định rõ có chấp nhận, thay thế hay từ chối chúng.

### 7.1. Code point chưa phải grapheme

Một ký tự mà người dùng nhìn thấy có thể chứa nhiều code point. Ví dụ chữ e có thể được biểu diễn:

- Dạng dựng sẵn: một code point.
- Dạng phân rã: chữ e cộng dấu sắc kết hợp.

Emoji có thể gồm nhiều code point kết hợp bằng variation selector, modifier hoặc zero-width joiner. Vì vậy:

- Dùng `charAt` khi cần xử lý đơn vị UTF-16.
- Dùng `codePointAt` khi cần xử lý Unicode code point.
- Dùng cơ chế phân đoạn grapheme phù hợp khi thao tác con trỏ, xóa hoặc chọn ký tự hiển thị trong giao diện.

Không cắt một chuỗi hiển thị theo `char` hoặc code point một cách tùy tiện nếu yêu cầu là giữ nguyên grapheme mà người dùng nhìn thấy.

## 8. Kết hợp các thao tác trong một ví dụ

Ví dụ sau đọc một builder, lấy mã loại sự kiện, sửa ký tự đầu và tạo hai đoạn kết quả:

```java
public class StringBuilderRangeDemo {

    public static void main(String[] args) {
        StringBuilder record =
                new StringBuilder("event:created:2026");

        int firstSeparator = record.indexOf(":");
        int secondSeparator =
                record.indexOf(":", firstSeparator + 1);

        if (firstSeparator < 0 || secondSeparator < 0) {
            throw new IllegalArgumentException("invalid record");
        }

        String category =
                record.substring(0, firstSeparator);

        record.setCharAt(0, 'E');

        CharSequence action = record.subSequence(
                firstSeparator + 1,
                secondSeparator
        );

        String year = record.substring(secondSeparator + 1);

        System.out.println("category=" + category);
        System.out.println("action=" + action);
        System.out.println("year=" + year);
        System.out.println("record=" + record);
    }
}
```

Kết quả:

```text
category=event
action=created
year=2026
record=Event:created:2026
```

`category` vẫn giữ nội dung ban đầu vì đó là String được tạo trước khi builder thay đổi. `action` và `year` cũng là kết quả tách riêng; builder hiện tại đã thay ký tự đầu thành E.

Ví dụ này minh họa việc chọn đúng thời điểm lấy snapshot. Nếu lấy một đoạn sau khi sửa builder, kết quả sẽ phản ánh nội dung mới tại thời điểm gọi phương thức.

## 9. Hiệu năng và cấp phát đối tượng

`charAt` và `setCharAt` thao tác trực tiếp trên builder. Chúng không tạo chuỗi kết quả mới. Ngược lại, `substring` tạo một `String`, còn `subSequence` của StringBuilder cung cấp nội dung đoạn theo hợp đồng CharSequence và không nên được dùng như một view để tránh cấp phát.

Một số nguyên tắc:

- Dùng `charAt` để kiểm tra từng đơn vị khi thuật toán thực sự làm việc với UTF-16 code unit.
- Dùng `codePointAt` nếu cần semantics Unicode code point.
- Chỉ gọi `substring` khi cần giữ một giá trị String độc lập.
- Tránh tạo nhiều substring tạm trong vòng lặp nóng nếu có thể xử lý bằng index.
- Đo bằng benchmark trên JDK và dữ liệu mục tiêu trước khi tối ưu.

Ví dụ tìm dấu phân cách mà không tạo chuỗi tạm:

```java
int separator = builder.indexOf(":");

if (separator >= 0) {
    for (int i = 0; i < separator; i++) {
        char ch = builder.charAt(i);
        inspect(ch);
    }
}
```

Nếu cần truyền một đoạn cho API nhận `CharSequence`, có thể cân nhắc truyền builder cùng start/end nếu API đó hỗ trợ range. Không tự xây dựng một lớp view tùy tiện nếu chưa xác định rõ lifetime và việc builder có thể bị sửa trong khi view được sử dụng.

## 10. StringBuilder và an toàn luồng

`StringBuilder` không thread-safe. Các thao tác `charAt`, `setCharAt`, `substring` và `subSequence` không tự đồng bộ với thao tác sửa từ thread khác.

Ví dụ nguy hiểm:

- Thread A đọc `length()` và tính range.
- Thread B xóa hoặc chèn nội dung.
- Thread A gọi `substring(start, end)` với range được tính từ trạng thái cũ.

Kết quả có thể sai hoặc ném exception. Nếu nhiều thread cần truy cập cùng nội dung:

- Ưu tiên mỗi thread sở hữu builder riêng.
- Chỉ chia sẻ String bất biến sau khi hoàn tất.
- Nếu bắt buộc chia sẻ builder, đồng bộ toàn bộ chuỗi thao tác liên quan bằng cùng một lock.
- Không chỉ đồng bộ riêng `length()` hoặc `charAt()` rồi giả định một nhóm thao tác nhiều bước là atomic.

`StringBuffer` cung cấp đồng bộ cho các thao tác instance, nhưng nếu cần tính nhất quán của một quy trình gồm nhiều lời gọi, vẫn cần đồng bộ vùng thao tác ở mức phù hợp. Trong thiết kế thông thường, builder cục bộ và String bất biến khi chia sẻ thường đơn giản hơn.

## 11. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `charAt(length())` | Index nằm ngoài range | Dùng index nhỏ hơn length |
| Gọi `setCharAt` để chèn ký tự | Length không tăng, nội dung bị thay tại chỗ | Dùng `insert` |
| Gọi `setCharAt` để xóa ký tự | Không xóa hoặc dịch chuyển phần sau | Dùng `deleteCharAt` hoặc `delete` |
| Coi `charAt` là đọc một Unicode code point | Có thể chỉ lấy một nửa surrogate pair | Dùng `codePointAt` |
| Thay một surrogate bằng `setCharAt` | Có thể phá cặp surrogate | Thay cả range code point bằng `replace` |
| Nhầm end của substring là inclusive | Lấy thừa một đơn vị | Nhớ range `[start, end)` |
| Cho start lớn hơn end | Ném lỗi chỉ số | Kiểm tra range trước khi cắt |
| Nghĩ substring thay đổi builder | Dùng sai kết quả sau mutation | Ghi nhớ substring trả String riêng |
| Ép kiểu subSequence thành String | Phụ thuộc implementation cụ thể | Dùng `CharSequence` hoặc gọi `toString()` |
| Coi subSequence là live view | Kỳ vọng thay đổi builder làm đổi kết quả đã lấy | Dùng thao tác trực tiếp trên builder nếu cần sửa |
| Tạo substring tạm liên tục trong hot loop | Tăng allocation và GC pressure | Dùng index và benchmark |
| Chia sẻ builder giữa nhiều thread | Đọc/sửa không nhất quán | Thread confinement hoặc đồng bộ toàn thao tác |

## 12. Checklist trước khi thao tác theo index

Trước khi gọi bốn phương thức trong bài, hãy kiểm tra:

1. Builder có null không?
2. Index có nằm trong khoảng `0..length-1` cho `charAt` và `setCharAt` không?
3. Range có thỏa `0 <= start <= end <= length` không?
4. End có được hiểu là exclusive không?
5. Logic đang xử lý UTF-16 code unit, code point hay grapheme?
6. `setCharAt` có thể làm vỡ surrogate pair không?
7. Có cần sửa builder hay chỉ cần tạo snapshot?
8. Cần kiểu String hay abstraction CharSequence?
9. Có tạo nhiều substring tạm trong vòng lặp không?
10. Có thread khác sửa builder trong khi đang tính range không?
11. Có kiểm tra kết quả `indexOf` trước khi dùng làm range không?
12. Dữ liệu sau khi sửa có được công bố thành String bất biến khi chia sẻ không?

## 13. Bài tập tự kiểm tra

1. `charAt(index)` trả về kiểu dữ liệu nào?
2. Index hợp lệ cuối cùng của builder có length là 8 là bao nhiêu?
3. `setCharAt(index, ch)` có làm thay đổi length không?
4. Khi nào nên dùng `insert` thay vì `setCharAt`?
5. `substring(start, end)` có bao gồm ký tự tại end không?
6. Vì sao `substring(length(), length())` hợp lệ?
7. `substring` trả về String hay StringBuilder?
8. `subSequence` trả về kiểu khai báo nào?
9. Vì sao không nên ép kiểu kết quả `subSequence` thành String?
10. Chỉ số của StringBuilder được tính theo code point hay UTF-16 code unit?
11. Một code point supplementary thường chiếm bao nhiêu đơn vị char?
12. Vì sao `setCharAt` có thể phá vỡ surrogate pair?
13. Dùng phương thức nào để lấy code point tại index?
14. Vì sao code point vẫn chưa tương đương grapheme?
15. Vì sao substring trong vòng lặp nóng có thể gây allocation?
16. Cách nào an toàn hơn khi nhiều thread cần dùng chung dữ liệu đã tạo từ builder?

**Gợi ý đáp án:**

1. `char`.
2. Index 7.
3. Không; nó chỉ thay đơn vị char hiện có.
4. Khi cần chèn nội dung và dịch chuyển phần sau.
5. Không; end là exclusive.
6. Vì đó là range rỗng ở cuối chuỗi.
7. String.
8. CharSequence.
9. Vì kiểu hợp đồng là CharSequence; hãy gọi `toString()` nếu cần String.
10. UTF-16 code unit.
11. Hai đơn vị char.
12. Vì phương thức chỉ thay một đơn vị trong cặp hai đơn vị.
13. `codePointAt(index)`.
14. Một grapheme có thể gồm nhiều code point.
15. Vì mỗi lần cắt tạo một String mới.
16. Chia sẻ String bất biến sau khi hoàn tất builder hoặc đồng bộ đúng vùng thao tác.

## 14. Tài liệu tham khảo

- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): `charAt`, `setCharAt`, `substring`, `subSequence` và các thao tác chỉnh sửa.
- [Java SE API — CharSequence](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/CharSequence.html): hợp đồng truy cập chuỗi ký tự và `subSequence`.
- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): UTF-16 surrogate, code point và `charCount`.
- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): chuỗi bất biến, substring và thao tác code point.

**Ghi nhớ:** `charAt` đọc một UTF-16 code unit; `setCharAt` thay đúng một code unit tại chỗ; `substring` trả String; `subSequence` trả CharSequence. Hai phương thức cắt dùng range `[start, end)`, không sửa builder gốc. Khi dữ liệu có Unicode ngoài BMP, phân biệt code unit với code point và thay cả surrogate pair nếu cần thay một code point. Giữ builder trong phạm vi sở hữu rõ ràng, kiểm tra index/range và chỉ tạo String snapshot khi cần chia sẻ hoặc lưu kết quả.
