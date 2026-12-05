# Character.toChars và Character.toCodePoint

## 1. Chuyển đổi giữa Unicode code point và UTF-16

Trong Java, kiểu `char` biểu diễn một đơn vị mã UTF-16 có độ rộng 16 bit. Một code point trong Basic Multilingual Plane (BMP) thường được biểu diễn bằng một `char`; code point ngoài BMP cần một cặp surrogate gồm hai `char`.

Hai phương thức của `Character` giúp chuyển đổi giữa hai cách biểu diễn:

- `Character.toChars(int codePoint)` chuyển một code point thành mảng `char[]` UTF-16.
- `Character.toCodePoint(char high, char low)` ghép một high surrogate và một low surrogate thành giá trị code point.

Cả hai được cung cấp từ Java 5 và vẫn là API chuẩn trong Java hiện đại. Chúng đặc biệt hữu ích khi xử lý emoji, ký hiệu toán học, ký tự lịch sử và các ký tự supplementary khác.

Điểm quan trọng là code point và một đơn vị `char` không phải cùng một khái niệm. Không thể giả định mọi code point đều vừa trong một `char`. Đồng thời, `toCodePoint` chỉ thực hiện phép ghép theo hai giá trị được truyền vào; caller phải tự xác thực chúng là một cặp surrogate hợp lệ khi dữ liệu không đáng tin cậy.

Bài thuộc chương **Unicode** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào cách chuyển code point thành UTF-16, ghép surrogate, kiểm tra dữ liệu, duyệt chuỗi và tránh làm hỏng Unicode khi xử lý nội dung. Ví dụ giữ cú pháp tương thích Java 5 và chỉ sử dụng các API code point đã có từ phiên bản này.

## 2. Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| UTF-16 code unit | Một đơn vị 16 bit được Java biểu diễn bằng `char` | `'A'` hoặc một surrogate |
| Unicode code point | Một giá trị mã trong miền Unicode | `U+0041`, `U+1F680` |
| Grapheme cluster | Một đơn vị văn bản mà người dùng thường cảm nhận như một ký tự | Chữ cái cộng dấu kết hợp hoặc emoji ghép |

Miền code point của Unicode là từ `U+0000` đến `U+10FFFF`. Các code point từ `U+0000` đến `U+FFFF` thuộc BMP. Các code point từ `U+10000` trở lên là supplementary và được mã hóa bằng hai UTF-16 code unit.

### 2.1. BMP và supplementary

Ví dụ chữ A:

- Code point: `U+0041`.
- UTF-16: một `char` có giá trị `0x0041`.
- `Character.toChars(0x0041)` trả mảng có một phần tử.

Ví dụ ký hiệu rocket:

- Code point: `U+1F680`.
- UTF-16: high surrogate `0xD83D` và low surrogate `0xDE80`.
- `Character.toChars(0x1F680)` trả mảng có hai phần tử.

Các miền surrogate:

| Loại | Miền UTF-16 |
| --- | --- |
| High surrogate | `0xD800` đến `0xDBFF` |
| Low surrogate | `0xDC00` đến `0xDFFF` |
| Supplementary code point | `0x10000` đến `0x10FFFF` |

Một code point supplementary cần hai code unit. Vì vậy, `String.length()` và `StringBuilder.length()` đếm code unit UTF-16, không đếm code point.

### 2.2. Code point không đồng nghĩa ký tự hiển thị

Một code point có thể tương ứng với một ký tự hiển thị đơn giản, nhưng cũng có trường hợp một grapheme gồm nhiều code point:

- Chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc chữ cái cộng dấu kết hợp.
- Emoji có thể gồm code point cơ sở và variation selector.
- Emoji gia đình hoặc nghề nghiệp có thể gồm nhiều emoji nối bằng zero-width joiner.

`Character.toChars` và `Character.toCodePoint` chỉ chuyển đổi code point với UTF-16 code unit. Chúng không phân đoạn grapheme và không xác định ranh giới ký tự mà người dùng nhìn thấy.

## 3. Character.toChars(int): chuyển code point thành char[]

Phương thức:

```java
char[] chars = Character.toChars(codePoint);
```

trả về mảng UTF-16 chứa cách biểu diễn của code point:

- Nếu code point thuộc BMP, mảng có một `char`.
- Nếu code point là supplementary, mảng có hai `char` tạo thành surrogate pair.

Ví dụ:

```java
int letterA = 0x0041;
int rocket = 0x1F680;

char[] aChars = Character.toChars(letterA);
char[] rocketChars = Character.toChars(rocket);

System.out.println(aChars.length);      // 1
System.out.println(rocketChars.length); // 2
```

Để tạo String:

```java
String a = new String(Character.toChars(0x0041));
String rocket = new String(Character.toChars(0x1F680));

System.out.println(a);
System.out.println(rocket);
```

Constructor `String(char[])` tạo String từ nội dung mảng tại thời điểm gọi. String là immutable; sửa mảng ban đầu sau đó không làm thay đổi String đã tạo.

### 3.1. Vì sao không ép code point sang char?

Cách sau chỉ giữ 16 bit thấp của giá trị:

```java
int rocket = 0x1F680;

char wrong = (char) rocket;
System.out.println(Integer.toHexString(wrong));
```

Phép ép kiểu này không tạo surrogate pair. Nó làm mất phần thông tin cần thiết để biểu diễn code point supplementary.

Khi nguồn dữ liệu là code point, dùng `Character.toChars` hoặc `StringBuilder.appendCodePoint` thay vì ép kiểu trực tiếp sang `char`.

### 3.2. Ghép vào StringBuilder

Có thể nối mảng `char[]` trả về:

```java
StringBuilder message = new StringBuilder();

message.append("Status: ");
message.append(Character.toChars(0x1F680));

System.out.println(message);
```

Hoặc dùng phương thức tiện ích `appendCodePoint(int)`:

```java
StringBuilder message = new StringBuilder("Status: ");
message.appendCodePoint(0x1F680);

System.out.println(message);
```

`appendCodePoint` cũng có từ Java 5. Nó nhận code point và thêm biểu diễn UTF-16 tương ứng vào builder. Đây là lựa chọn gọn khi mục tiêu là nối trực tiếp code point vào `StringBuilder`.

### 3.3. Kiểm tra code point trước khi tạo chuỗi

`Character.isValidCodePoint(int)` kiểm tra giá trị có nằm trong miền code point số học từ `0` đến `0x10FFFF` hay không. Phương thức này không đồng nghĩa kiểm tra Unicode scalar value.

Unicode scalar value loại trừ miền surrogate `0xD800` đến `0xDFFF`. Nếu dữ liệu ứng dụng yêu cầu văn bản Unicode well-formed, cần kiểm tra thêm miền này.

Ví dụ hàm chuyển scalar value thành String:

```java
static String stringFromScalarValue(int codePoint) {
    if (!Character.isValidCodePoint(codePoint)) {
        throw new IllegalArgumentException("code point out of range");
    }

    if (codePoint >= 0xD800 && codePoint <= 0xDFFF) {
        throw new IllegalArgumentException(
                "surrogate value is not a Unicode scalar value"
        );
    }

    return new String(Character.toChars(codePoint));
}
```

Không phải mọi API đều cần áp đặt chính sách scalar value ở cùng một tầng. Ví dụ công cụ kiểm tra dữ liệu UTF-16 có thể cần giữ lại code unit surrogate riêng lẻ để báo lỗi. Hãy chọn quy tắc theo hợp đồng dữ liệu của ứng dụng.

### 3.4. Ngoại lệ của toChars

`Character.toChars(int)` ném `IllegalArgumentException` nếu giá trị không phải code point hợp lệ theo miền số học mà API hỗ trợ.

Overload ghi vào mảng đích:

```java
int written = Character.toChars(
        codePoint,
        destination,
        destinationIndex
);
```

trả về số `char` đã ghi: một hoặc hai. Overload này có thể ném:

- `IllegalArgumentException` nếu code point không hợp lệ.
- `IndexOutOfBoundsException` nếu index âm hoặc mảng đích không đủ chỗ cho một hay hai đơn vị UTF-16.

Ví dụ ghi vào buffer có sẵn:

```java
char[] buffer = new char[8];

int count = Character.toChars(
        0x1F680,
        buffer,
        2
);

String value = new String(buffer, 2, count);
System.out.println(value);
```

Chỉ sử dụng đoạn `buffer[2..2+count)` đã được ghi. Các vị trí khác trong buffer có thể chưa được khởi tạo theo nội dung nghiệp vụ mong muốn.

## 4. Character.toCodePoint(high, low): ghép surrogate pair

Phương thức:

```java
int codePoint = Character.toCodePoint(high, low);
```

nhận high surrogate và low surrogate rồi tính code point supplementary tương ứng.

Công thức chuyển đổi:

```text
codePoint =
    ((high - 0xD800) << 10)
    + (low - 0xDC00)
    + 0x10000
```

Trong đó:

- `high` phải thuộc miền `0xD800` đến `0xDBFF`.
- `low` phải thuộc miền `0xDC00` đến `0xDFFF`.
- Kết quả nằm trong miền supplementary `0x10000` đến `0x10FFFF` nếu cặp đầu vào hợp lệ.

Ví dụ:

```java
char high = '\uD83D';
char low = '\uDE80';

int codePoint = Character.toCodePoint(high, low);

System.out.println(Integer.toHexString(codePoint)); // 1f680
```

Kết quả là code point `U+1F680`.

### 4.1. toCodePoint không tự xác thực cặp surrogate

Đây là chi tiết rất quan trọng: `Character.toCodePoint(high, low)` thực hiện phép tính dựa trên hai giá trị nhận được; phương thức không xác thực rằng tham số thứ nhất thực sự là high surrogate và tham số thứ hai thực sự là low surrogate.

Nếu đầu vào có thể sai, phải kiểm tra trước:

```java
if (!Character.isHighSurrogate(high)
        || !Character.isLowSurrogate(low)) {
    throw new IllegalArgumentException("invalid surrogate pair");
}

int codePoint = Character.toCodePoint(high, low);
```

Không gọi `toCodePoint` với hai `char` bất kỳ rồi mặc định kết quả là code point hợp lệ. Kết quả phép tính từ một cặp không hợp lệ có thể nằm ngoài miền supplementary hoặc biểu diễn một giá trị không đúng với dữ liệu ban đầu.

### 4.2. Phân biệt high và low surrogate

Hai loại surrogate có miền khác nhau:

```java
char high = '\uD83D';
char low = '\uDE80';

System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
```

Không đảo thứ tự hai đơn vị. Thứ tự UTF-16 luôn là high surrogate trước, low surrogate sau.

Nếu chuỗi có low surrogate đứng trước high surrogate hoặc một surrogate đứng riêng, chuỗi đó có UTF-16 không well-formed tại vị trí tương ứng. Không nên tự hoán đổi hoặc đoán phần bị thiếu; hãy từ chối, thay thế hoặc giữ dữ liệu lỗi theo chính sách đã định nghĩa.

## 5. Chuyển đổi hai chiều

Hai phương thức có thể kết hợp để kiểm tra round-trip:

```java
int original = 0x1F680;

char[] pair = Character.toChars(original);

int restored = Character.toCodePoint(pair[0], pair[1]);

System.out.println(
        original == restored
); // true
```

Trong ví dụ, code point ban đầu là supplementary nên mảng có hai phần tử. Với code point BMP không phải surrogate, `toChars` trả một `char`; không được truyền một code unit BMP đơn lẻ vào `toCodePoint` như thể nó là cặp surrogate.

### 5.1. Hàm round-trip có kiểm tra số lượng code unit

```java
static int roundTripSupplementary(int codePoint) {
    if (codePoint < Character.MIN_SUPPLEMENTARY_CODE_POINT
            || !Character.isValidCodePoint(codePoint)) {
        throw new IllegalArgumentException(
                "supplementary code point required"
        );
    }

    char[] pair = Character.toChars(codePoint);

    if (pair.length != 2
            || !Character.isHighSurrogate(pair[0])
            || !Character.isLowSurrogate(pair[1])) {
        throw new IllegalStateException(
                "unexpected UTF-16 representation"
        );
    }

    return Character.toCodePoint(pair[0], pair[1]);
}
```

Hàm này giới hạn input vào supplementary code point, kiểm tra kết quả chuyển đổi và sau đó ghép lại. Trong code production, không nhất thiết phải xác thực lại output do `Character.toChars` tạo ra nếu không có lý do đặc biệt; ví dụ được viết để thể hiện hợp đồng của hai phương thức.

### 5.2. BMP không cần toCodePoint

Với code point BMP thông thường:

```java
int codePoint = 0x0041;
char[] chars = Character.toChars(codePoint);

if (chars.length == 1) {
    int restored = chars[0];
    System.out.println(restored == codePoint); // true
}
```

Không gọi `toCodePoint(chars[0], chars[1])` trong trường hợp này vì mảng chỉ có một phần tử. Khi xử lý một code point bất kỳ, hãy dùng độ dài do `toChars` trả về để biết nó cần một hay hai code unit.

## 6. Đọc một code point từ CharSequence

Trong nhiều tình huống, dữ liệu nằm trong `String`, `StringBuilder` hoặc một `CharSequence` khác. Có thể đọc code point tại index bằng `Character.codePointAt` hoặc phương thức tương ứng trên `String`/`StringBuilder`.

```java
String text = "A\uD83D\uDE80B";

int first = Character.codePointAt(text, 0);
int rocket = Character.codePointAt(text, 1);
int last = Character.codePointAt(text, 3);

System.out.println(Integer.toHexString(first));  // 41
System.out.println(Integer.toHexString(rocket)); // 1f680
System.out.println(Integer.toHexString(last));   // 42
```

Vị trí index vẫn là UTF-16 index:

| Nội dung | UTF-16 index | Code point |
| --- | ---: | --- |
| A | 0 | `U+0041` |
| Rocket high surrogate | 1 | Cùng code point tại cặp bắt đầu ở index 1 |
| Rocket low surrogate | 2 | Không phải điểm bắt đầu độc lập của code point |
| B | 3 | `U+0042` |

`Character.codePointAt` nhận biết high surrogate theo sau bởi low surrogate và trả code point kết hợp. Nếu gặp surrogate không ghép cặp, phương thức có thể trả chính giá trị surrogate code unit đó; nó không tự động từ chối toàn bộ chuỗi malformed.

### 6.1. Hàm đọc strict cho dữ liệu cần UTF-16 well-formed

Nếu hợp đồng dữ liệu yêu cầu từ chối surrogate không ghép cặp, có thể viết helper:

```java
static int strictCodePointAt(CharSequence text, int index) {
    if (text == null) {
        throw new NullPointerException("text");
    }

    if (index < 0 || index >= text.length()) {
        throw new IndexOutOfBoundsException("index=" + index);
    }

    char first = text.charAt(index);

    if (Character.isHighSurrogate(first)) {
        if (index + 1 >= text.length()) {
            throw new IllegalArgumentException(
                    "unpaired high surrogate"
            );
        }

        char second = text.charAt(index + 1);

        if (!Character.isLowSurrogate(second)) {
            throw new IllegalArgumentException(
                    "high surrogate is not followed by low surrogate"
            );
        }

        return Character.toCodePoint(first, second);
    }

    if (Character.isLowSurrogate(first)) {
        throw new IllegalArgumentException(
                "unpaired low surrogate or index inside a pair"
        );
    }

    return first;
}
```

Helper này yêu cầu index trỏ tới đầu một code point. Nếu index trỏ vào low surrogate của cặp hợp lệ, helper từ chối vì đó không phải điểm bắt đầu của code point.

### 6.2. Duyệt toàn bộ chuỗi theo code point

Khi chuỗi đã well-formed, có thể duyệt như sau:

```java
String text = "A\uD83D\uDE80B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.println(
            "U+" + Integer.toHexString(codePoint)
    );

    index += Character.charCount(codePoint);
}
```

`Character.charCount(codePoint)` trả một nếu code point nằm trong BMP và hai nếu là supplementary. Phương thức này tính số UTF-16 code unit cần dịch chuyển; nó không kiểm tra chuỗi nguồn có surrogate hợp lệ hay không.

Nếu cần strict validation, dùng helper kiểm tra high/low surrogate trước khi tăng index. Không dựa vào `codePointAt` đơn lẻ để chứng minh toàn bộ input well-formed.

## 7. Xây dựng văn bản từ danh sách code point

Một ứng dụng có thể nhận các code point từ dữ liệu số, cấu hình hoặc giao thức rồi tạo chuỗi:

```java
int[] codePoints = new int[] {
        0x004A,
        0x0061,
        0x0076,
        0x0061,
        0x0020,
        0x1F680
};

StringBuilder result = new StringBuilder();

for (int i = 0; i < codePoints.length; i++) {
    int codePoint = codePoints[i];

    if (!Character.isValidCodePoint(codePoint)
            || (codePoint >= 0xD800 && codePoint <= 0xDFFF)) {
        throw new IllegalArgumentException(
                "invalid Unicode scalar at index " + i
        );
    }

    result.append(Character.toChars(codePoint));
}

System.out.println(result);
```

Ví dụ dùng `toChars` để biến mỗi số thành một hoặc hai code unit, rồi thêm vào builder. Việc kiểm tra scalar value bảo đảm chuỗi được xây dựng không chứa surrogate code point đơn lẻ từ dữ liệu số đầu vào.

Nếu nguồn code point lớn, có thể tính trước tổng số code unit để khởi tạo capacity phù hợp. Mỗi BMP scalar cần một đơn vị, mỗi supplementary scalar cần hai đơn vị.

### 7.1. Tính capacity theo code unit

```java
int[] values = new int[] { 0x0041, 0x1F680, 0x0042 };

int capacity = 0;

for (int i = 0; i < values.length; i++) {
    int cp = values[i];

    if (!Character.isValidCodePoint(cp)
            || (cp >= 0xD800 && cp <= 0xDFFF)) {
        throw new IllegalArgumentException("invalid scalar");
    }

    capacity += Character.charCount(cp);
}

StringBuilder text = new StringBuilder(capacity);

for (int i = 0; i < values.length; i++) {
    text.appendCodePoint(values[i]);
}
```

Capacity là số code unit dự kiến. Nếu 100 code point đều supplementary, cần ít nhất 200 code unit để chứa UTF-16 representation, chưa tính phần nội dung khác.

## 8. Những lỗi thường gặp khi chuyển đổi Unicode

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Ép trực tiếp `int` code point sang `char` | Mất phần thông tin của supplementary code point | Dùng `Character.toChars` hoặc `appendCodePoint` |
| Giả định mọi code point tạo một `char` | Cắt hoặc duyệt sai supplementary character | Dùng độ dài mảng và `Character.charCount` |
| Gọi `toCodePoint` với hai char bất kỳ | Có thể tạo kết quả số không phản ánh cặp hợp lệ | Kiểm tra high/low surrogate trước |
| Đảo thứ tự high và low surrogate | Không còn cặp UTF-16 hợp lệ | High đứng trước low |
| Dùng `isValidCodePoint` như kiểm tra scalar value | Không loại trừ miền surrogate | Kiểm tra thêm `0xD800..0xDFFF` nếu yêu cầu scalar |
| Coi code point là grapheme | Có thể tách dấu kết hợp hoặc emoji sequence | Dùng xử lý grapheme phù hợp |
| Dùng `length()` làm số code point | Kết quả lớn hơn với supplementary character | Dùng `codePointCount` |
| Tăng index một đơn vị sau mọi code point | Lần tiếp theo có thể trỏ vào low surrogate | Tăng bằng `Character.charCount` |
| Nghĩ `toChars` xác thực dữ liệu nguồn | Không kiểm tra chuỗi gốc có surrogate ghép cặp hay không | Xác thực nguồn trước khi chuyển đổi |
| Nghĩ `codePointAt` luôn từ chối surrogate lẻ | Chuỗi malformed có thể vẫn trả code unit surrogate | Dùng strict validation nếu hợp đồng yêu cầu |
| Dùng code point không hợp lệ từ input ngoài | Có thể nhận exception hoặc dữ liệu sai | Kiểm tra miền và chính sách scalar value |

## 9. Ví dụ tổng hợp: chuyển đổi và kiểm tra dữ liệu

Ví dụ dưới đây đọc một chuỗi, duyệt từng code point, xác thực surrogate pair, rồi tạo lại chuỗi bằng `toChars`.

```java
public class UnicodeConversionDemo {

    public static void main(String[] args) {
        String source = "Java \uD83D\uDE80";

        StringBuilder rebuilt = new StringBuilder();

        for (int index = 0; index < source.length();) {
            char first = source.charAt(index);
            int codePoint;

            if (Character.isHighSurrogate(first)) {
                if (index + 1 >= source.length()) {
                    throw new IllegalArgumentException(
                            "unpaired high surrogate"
                    );
                }

                char second = source.charAt(index + 1);

                if (!Character.isLowSurrogate(second)) {
                    throw new IllegalArgumentException(
                            "invalid surrogate pair"
                    );
                }

                codePoint = Character.toCodePoint(first, second);
            } else if (Character.isLowSurrogate(first)) {
                throw new IllegalArgumentException(
                        "unpaired low surrogate"
                );
            } else {
                codePoint = first;
            }

            char[] encoded = Character.toChars(codePoint);
            rebuilt.append(encoded);

            index += Character.charCount(codePoint);
        }

        System.out.println(rebuilt.toString());
    }
}
```

Luồng xử lý:

1. Đọc code unit tại index.
2. Nếu là high surrogate, xác nhận còn đơn vị kế tiếp và nó là low surrogate.
3. Ghép cặp bằng `toCodePoint`.
4. Nếu là low surrogate đứng riêng, từ chối dữ liệu.
5. Nếu là BMP code unit không phải surrogate, dùng giá trị đó làm code point.
6. Chuyển code point thành UTF-16 bằng `toChars`.
7. Tăng index theo số code unit của code point vừa xử lý.

Ví dụ giữ nguyên nội dung hợp lệ và dừng ngay khi gặp UTF-16 malformed. Trong ứng dụng thực tế, có thể thay chính sách ném exception bằng thay thế ký tự, ghi lỗi hoặc quarantine record; cần quyết định rõ để tránh âm thầm làm sai dữ liệu.

## 10. API liên quan và phạm vi sử dụng

| API | Vai trò |
| --- | --- |
| `Character.toChars(int)` | Chuyển code point thành `char[]` |
| `Character.toChars(int, char[], int)` | Ghi biểu diễn UTF-16 vào buffer có sẵn |
| `Character.toCodePoint(char, char)` | Ghép high/low surrogate thành code point |
| `Character.isHighSurrogate(char)` | Kiểm tra high surrogate |
| `Character.isLowSurrogate(char)` | Kiểm tra low surrogate |
| `Character.isValidCodePoint(int)` | Kiểm tra miền số học code point |
| `Character.charCount(int)` | Số UTF-16 code unit của code point |
| `Character.codePointAt(...)` | Đọc code point từ chuỗi hoặc mảng |
| `Character.codePointCount(...)` | Đếm code point trong một range |
| `Character.offsetByCodePoints(...)` | Dịch index theo số code point |
| `StringBuilder.appendCodePoint(int)` | Nối code point vào builder |

Các API trên thuộc nền tảng Java hiện hành; những API chuyển đổi code point và surrogate đã có từ Java 5. Cần phân biệt phiên bản ngôn ngữ/API gốc với các tiện ích mới hơn của JDK. Ví dụ `String.codePoints()` và stream code point chỉ xuất hiện từ Java 8, không dùng trong ví dụ yêu cầu tương thích Java 5.

### 10.1. Khi nào dùng toChars?

Dùng `toChars` khi:

- API đích nhận `char[]`.
- Cần tạo `String` từ một code point.
- Cần ghi vào buffer UTF-16 có sẵn.
- Cần kiểm tra rõ code point được mã hóa thành một hay hai code unit.
- Cần tương thích với API Java 5.

Nếu chỉ cần nối vào `StringBuilder`, `appendCodePoint` thường gọn hơn.

### 10.2. Khi nào dùng toCodePoint?

Dùng `toCodePoint` khi:

- Đã có high surrogate và low surrogate riêng biệt.
- Đang đọc UTF-16 theo index và đã xác nhận cặp.
- Cần chuyển cặp UTF-16 thành một số code point.
- Cần kiểm tra round-trip giữa code point và surrogate pair.

Không dùng `toCodePoint` để xác thực input. Việc kiểm tra cặp thuộc trách nhiệm caller.

## 11. Bài tập tự kiểm tra

1. `Character.toChars(int)` trả về kiểu dữ liệu nào?
2. Một code point BMP thông thường được biểu diễn bằng bao nhiêu `char`?
3. Một supplementary code point được biểu diễn bằng bao nhiêu UTF-16 code unit?
4. Miền của high surrogate là gì?
5. Miền của low surrogate là gì?
6. `Character.toCodePoint(high, low)` thực hiện nhiệm vụ gì?
7. Vì sao cần kiểm tra `isHighSurrogate` và `isLowSurrogate` trước `toCodePoint`?
8. `Character.isValidCodePoint` có đồng nghĩa với kiểm tra Unicode scalar value không?
9. Vì sao ép `int` code point sang `char` không đúng với supplementary character?
10. `Character.charCount(codePoint)` trả về điều gì?
11. Vì sao index của `String` vẫn tính theo UTF-16 code unit khi dùng `codePointAt`?
12. `codePointAt` có tự từ chối mọi surrogate không ghép cặp không?
13. Vì sao code point không đồng nghĩa grapheme cluster?
14. Khi nào nên dùng `StringBuilder.appendCodePoint` thay cho `toChars`?
15. Overload `toChars(codePoint, destination, index)` có thể ném lỗi nào?
16. Nếu dữ liệu cần Unicode well-formed, nên xử lý surrogate code point trong nguồn số như thế nào?

**Gợi ý đáp án:**

1. `char[]`.
2. Một `char`.
3. Hai `char`, một high surrogate và một low surrogate.
4. `0xD800` đến `0xDBFF`.
5. `0xDC00` đến `0xDFFF`.
6. Ghép cặp surrogate thành một code point supplementary.
7. Vì `toCodePoint` không tự xác thực thứ tự và miền surrogate.
8. Không. `isValidCodePoint` kiểm tra miền số học; scalar value còn loại trừ surrogate range.
9. Phép ép kiểu chỉ giữ một đơn vị 16 bit và làm mất phần còn lại.
10. Một hoặc hai UTF-16 code unit cần cho code point.
11. Vì index của Java String/CharSequence là vị trí UTF-16.
12. Không; surrogate lẻ có thể được trả về như giá trị code unit.
13. Một grapheme có thể gồm nhiều code point.
14. Khi mục tiêu là nối trực tiếp code point vào builder.
15. `IllegalArgumentException` hoặc `IndexOutOfBoundsException`.
16. Từ chối giá trị từ `0xD800` đến `0xDFFF` nếu yêu cầu scalar value.

## 12. Tài liệu tham khảo

- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): `toChars`, `toCodePoint`, surrogate, code point và các phương thức kiểm tra.
- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): UTF-16 index, `codePointAt`, `codePointCount` và `offsetByCodePoints`.
- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): `appendCodePoint` và xây dựng chuỗi mutable.
- [Unicode Standard — UTF-16](https://www.unicode.org/versions/latest/core-spec/chapter-3/): cách mã hóa code point supplementary bằng surrogate pair.
- [Unicode Standard — Code Points and Scalar Values](https://www.unicode.org/versions/latest/core-spec/chapter-3/): phân biệt code point và scalar value.

**Ghi nhớ:** `Character.toChars` chuyển code point thành một hoặc hai UTF-16 `char`; `Character.toCodePoint` ghép high/low surrogate thành code point. Hãy xác thực cặp surrogate trước khi ghép, phân biệt miền code point với Unicode scalar value, và nhớ rằng Java index tính theo UTF-16 code unit. Hai API này không phân đoạn grapheme; khi xử lý văn bản hiển thị, cần thêm quy tắc Unicode phù hợp với yêu cầu giao diện.
