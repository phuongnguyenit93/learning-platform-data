# Duyệt chuỗi theo code point mà không cắt cặp surrogate

Ở cấp API, String dùng mô hình chỉ số UTF-16: length(), charAt() và substring() làm việc với UTF-16 code unit. Cách runtime lưu trữ nội bộ có thể khác nhau giữa các JDK, nhưng hợp đồng chỉ số của API vẫn như vậy. Một char là một code unit 16 bit, không phải lúc nào cũng là một code point hoàn chỉnh. Ký tự ngoài BMP cần hai char tạo thành cặp surrogate.

Từ Java 5, String và Character cung cấp codePointAt(), codePointBefore(), codePointCount(), offsetByCodePoints() và charCount() để duyệt theo code point mà không tách đôi cặp surrogate hợp lệ.

## 1. Phân biệt char, code unit, code point và grapheme cluster

Có ba lớp khái niệm cần tách biệt:

| Khái niệm | Ý nghĩa | Java API liên quan |
| --- | --- | --- |
| UTF-16 code unit | Một đơn vị 16 bit được lưu trong char | charAt(), length() |
| Unicode code point | Một giá trị trong không gian mã Unicode, từ U+0000 đến U+10FFFF | codePointAt(), codePointCount() |
| Grapheme cluster | Một đơn vị văn bản mà người dùng thường cảm nhận là một ký tự | Cần xử lý theo quy tắc phân đoạn Unicode |

Các code point từ U+0000 đến U+FFFF nằm trong BMP và thường được biểu diễn bằng một UTF-16 code unit. Các code point từ U+10000 trở lên cần hai code unit:

- High surrogate nằm trong khoảng U+D800 đến U+DBFF.
- Low surrogate nằm trong khoảng U+DC00 đến U+DFFF.
- Một high surrogate ngay trước một low surrogate tạo thành một cặp biểu diễn một code point bổ sung.

Ví dụ chuỗi gồm chữ A, emoji U+1F600 và chữ B:

```java
String text = "A\uD83D\uDE00B";

System.out.println(text.length()); // 4 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 3 code points
```

Hai escape \uD83D và \uDE00 là một cặp surrogate, nên chuỗi có bốn code unit nhưng chỉ có ba code point.

## 2. Vì sao duyệt bằng charAt() có thể sai?

Cách duyệt sau đi qua từng UTF-16 code unit:

```java
String text = "A\uD83D\uDE00B";

for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    System.out.printf("U+%04X%n", (int) ch);
}
```

Với emoji trong ví dụ, vòng lặp nhìn thấy high surrogate và low surrogate ở hai lượt riêng. Nếu logic coi mỗi char là một ký tự hoàn chỉnh, nó có thể:

- Cắt chuỗi ngay giữa cặp surrogate.
- Đếm một ký tự bổ sung thành hai phần tử.
- So sánh hoặc phân loại hai nửa thay vì code point đầy đủ.
- Tạo output chứa surrogate không ghép cặp khi chỉ sao chép một nửa.

charAt() vẫn phù hợp khi bài toán thực sự làm việc ở mức UTF-16 code unit, chẳng hạn kiểm tra một đơn vị trong cấu trúc nội bộ. Khi cần xử lý Unicode code point, hãy dùng API code point.

## 3. Duyệt xuôi bằng codePointAt() và charCount()

String.codePointAt(index) trả về code point bắt đầu tại UTF-16 index. Nếu vị trí đó là high surrogate và ngay sau là low surrogate, phương thức kết hợp chúng thành một code point. Nếu không có cặp hợp lệ, nó trả về giá trị của code unit tại vị trí đó.

Character.charCount(codePoint) trả về số UTF-16 code unit cần dùng để biểu diễn code point: 1 với giá trị trong BMP và 2 với giá trị bổ sung.

Kết hợp hai API để tăng index đúng số code unit:

```java
String text = "A\uD83D\uDE00B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.printf("U+%04X%n", codePoint);

    index += Character.charCount(codePoint);
}
```

Vòng lặp xử lý mỗi code point một lần. Chỉ số index vẫn là UTF-16 index, vì String và substring() dùng hệ chỉ số code unit. charCount() cho biết cần tiến một hay hai đơn vị để tới code point tiếp theo.

### 3.1. Viết helper duyệt code point

Có thể đóng gói quy tắc duyệt xuôi để tái sử dụng:

```java
static void printCodePoints(String text) {
    for (int index = 0; index < text.length();) {
        int codePoint = text.codePointAt(index);
        printCodePoint(codePoint);
        index += Character.charCount(codePoint);
    }
}
```

Điều kiện index < text.length() bảo đảm không gọi codePointAt() ở vị trí ngoài chuỗi. Nếu text có thể null, kiểm tra null tại biên method hoặc quy định rõ caller phải truyền chuỗi khác null.

## 4. Duyệt ngược bằng codePointBefore()

Khi duyệt từ cuối về đầu, dùng String.codePointBefore(index). Tham số là vị trí ngay sau code point cần đọc:

```java
String text = "A\uD83D\uDE00B";

for (int end = text.length(); end > 0;) {
    int codePoint = text.codePointBefore(end);

    System.out.printf("U+%04X%n", codePoint);

    end -= Character.charCount(codePoint);
}
```

Nếu end đang ở sau low surrogate của một cặp hợp lệ, codePointBefore() đọc cả cặp và trả về một code point. Sau đó trừ charCount() để lùi qua một hoặc hai code unit.

Không thay codePointBefore(end) bằng charAt(end - 1) nếu cần xử lý code point bổ sung; cách đó chỉ lấy code unit cuối của cặp.

## 5. Đếm code point bằng codePointCount()

String.codePointCount(beginIndex, endIndex) đếm số code point trong đoạn UTF-16 có chỉ số từ beginIndex đến trước endIndex:

```java
String text = "A\uD83D\uDE00B";

int codeUnits = text.length();
int codePoints = text.codePointCount(0, text.length());

System.out.println(codeUnits); // 4
System.out.println(codePoints); // 3
```

Phạm vi dùng chỉ số UTF-16, không phải số thứ tự code point. Điều này quan trọng khi tính một đoạn con hoặc kiểm tra giới hạn.

### 5.1. Đếm trong một đoạn

```java
String text = "X\uD83D\uDE00YZ";

int count = text.codePointCount(1, 3);
System.out.println(count); // 1
```

Đoạn [1, 3) bao trọn hai code unit của cặp surrogate nên có một code point. Nếu caller đưa ranh giới nằm giữa một cặp surrogate, phương thức đếm phần code unit không ghép được trong phạm vi đó như một giá trị riêng. Vì thế, khi cần đoạn theo code point, hãy tính ranh giới bằng offsetByCodePoints() thay vì tự cộng số vào UTF-16 index.

## 6. Tìm ranh giới bằng offsetByCodePoints()

String.offsetByCodePoints(index, codePointOffset) dịch từ một UTF-16 index theo số lượng code point và trả về UTF-16 index mới:

```java
String text = "A\uD83D\uDE00BC";

int endOfFirstTwoCodePoints =
        text.offsetByCodePoints(0, 2);

String firstTwo = text.substring(0, endOfFirstTwoCodePoints);
System.out.println(firstTwo); // A + emoji
```

Ở đây 2 là số code point, còn giá trị trả về là UTF-16 index. Không truyền trực tiếp 2 cho substring() nếu muốn lấy hai code point đầu, vì hai code point đó có thể chiếm ba code unit.

Phương thức cũng hỗ trợ offset âm để đi lùi:

```java
String text = "A\uD83D\uDE00BC";
int end = text.length();
int startOfLastTwo = text.offsetByCodePoints(end, -2);

String lastTwo = text.substring(startOfLastTwo, end);
```

index phải nằm trong [0, length()]; nếu vị trí đích vượt khỏi chuỗi hoặc index ban đầu không hợp lệ, phương thức ném IndexOutOfBoundsException.

Để đi qua code point theo nghĩa đầy đủ, hãy bắt đầu từ một ranh giới code point. Nếu index trỏ vào low surrogate ở giữa một cặp, phương thức coi phần còn lại từ vị trí đó theo nội dung tại index; nó không tự lùi về high surrogate trước đó. Tương tự, codePointBefore() chỉ kết hợp cặp khi end nằm ngay sau low surrogate. Các vòng lặp xuôi/ngược ở trên luôn giữ index/end tại ranh giới hợp lệ.

### 6.1. Cắt chuỗi theo số code point

Ví dụ helper lấy N code point đầu:

```java
static String firstCodePoints(String text, int count) {
    if (count < 0) {
        throw new IllegalArgumentException("count must be non-negative");
    }

    int available = text.codePointCount(0, text.length());
    int actual = Math.min(count, available);
    int end = text.offsetByCodePoints(0, actual);
    return text.substring(0, end);
}
```

Helper này không cắt giữa cặp surrogate hợp lệ. Nó giả định text khác null; nếu API cần chấp nhận null, hãy quy định kết quả hoặc exception tại contract của method.

## 7. Character API để kiểm tra và chuyển đổi surrogate

Lớp Character cung cấp các hàm làm việc trực tiếp với surrogate:

| API | Ý nghĩa |
| --- | --- |
| Character.isHighSurrogate(char) | Kiểm tra high surrogate |
| Character.isLowSurrogate(char) | Kiểm tra low surrogate |
| Character.isSurrogatePair(high, low) | Kiểm tra hai char tạo thành cặp hợp lệ |
| Character.toCodePoint(high, low) | Kết hợp cặp surrogate thành code point |
| Character.charCount(codePoint) | Số UTF-16 code unit cần cho code point |
| Character.toChars(codePoint) | Chuyển code point thành một hoặc hai char |

Các API này có từ Java 5 và vẫn là nền tảng hữu ích khi xử lý UTF-16.

Ví dụ kiểm tra một cặp:

```java
char high = '\uD83D';
char low = '\uDE00';

if (Character.isSurrogatePair(high, low)) {
    int codePoint = Character.toCodePoint(high, low);
    System.out.printf("U+%X%n", codePoint);
}
```

Khi đã có code point hợp lệ, có thể tạo các code unit tương ứng:

```java
int codePoint = 0x1F600;
char[] pair = Character.toChars(codePoint);

String text = new String(pair);
```

toChars() ném IllegalArgumentException nếu đầu vào không phải code point hợp lệ. Nó trả về một char cho BMP hoặc hai char cho code point bổ sung.

## 8. Code point API không tự xác thực chuỗi UTF-16

Một String Java có thể chứa surrogate không ghép cặp. Ví dụ:

```java
String malformed = "A\uD83DB";
int value = malformed.codePointAt(1);

System.out.printf("U+%04X%n", value);
```

Nếu high surrogate không được theo sau bởi low surrogate, codePointAt() trả về giá trị code unit surrogate đó. Tương tự, low surrogate đứng riêng cũng được trả về như một giá trị đơn. codePointCount() vẫn tính mỗi surrogate không ghép cặp là một đơn vị trong phạm vi.

Điều này giúp các API có thể duyệt mọi nội dung UTF-16 mà không tự ý xóa dữ liệu, nhưng không chứng minh chuỗi là dãy Unicode scalar value hợp lệ. Nếu ứng dụng cần từ chối surrogate không ghép cặp, phải xác thực riêng.

### 8.1. Xác thực cặp surrogate

Có thể duyệt và từ chối surrogate lỗi bằng Character.isHighSurrogate() và Character.isLowSurrogate():

```java
static void validateSurrogates(String text) {
    for (int i = 0; i < text.length(); i++) {
        char current = text.charAt(i);

        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                throw new IllegalArgumentException(
                        "Unpaired high surrogate at index " + i);
            }
            i++; // Bỏ qua low surrogate của cặp hợp lệ.
        } else if (Character.isLowSurrogate(current)) {
            throw new IllegalArgumentException(
                    "Unpaired low surrogate at index " + i);
        }
    }
}
```

Đây là kiểm tra cấu trúc UTF-16, không phải kiểm tra mọi quy tắc nghiệp vụ hoặc mọi yêu cầu của giao thức. Nếu đầu vào đến từ decoder byte, cũng cần cấu hình charset decoder phù hợp để xử lý byte sequence sai ngay ở ranh giới decoding.

## 9. Code point không phải grapheme cluster

Một code point có thể là một ký tự cơ sở, dấu kết hợp, thành phần emoji hoặc một phần của chuỗi emoji. Một grapheme cluster có thể gồm nhiều code point:

- Chữ e cộng dấu sắc kết hợp U+0301 có thể hiển thị như một chữ é.
- Cờ quốc gia thường được tạo từ hai regional indicator code point.
- Emoji gia đình có thể gồm nhiều emoji code point nối bằng ZERO WIDTH JOINER (ZWJ).

Vì vậy:

- String.length() đếm UTF-16 code unit.
- codePointCount() đếm code point.
- Không API nào trong các phương thức trên trực tiếp đếm grapheme cluster theo cách người dùng cảm nhận.

Nếu giao diện cần giới hạn số ký tự hiển thị, cắt con trỏ văn bản hoặc đặt con trỏ theo grapheme, cần dùng thuật toán phân đoạn grapheme theo Unicode Standard Annex #29 hoặc thư viện phù hợp. Duyệt code point chỉ bảo đảm không tách cặp surrogate hợp lệ; nó không bảo đảm không tách một grapheme cluster.

## 10. Stream codePoints() từ Java 8

Từ Java 8, String.codePoints() trả về IntStream gồm các code point của chuỗi:

```java
String text = "A\uD83D\uDE00B";

text.codePoints().forEach(codePoint ->
        System.out.printf("U+%04X%n", codePoint));
```

Đây là cách gọn khi ứng dụng đã dùng Stream API. Stream kết hợp surrogate pair hợp lệ thành một code point; surrogate không ghép cặp được đưa qua như giá trị đơn, tương tự các API code point khác.

codePoints() có từ Java 8, không có trong baseline Java 5. Với code cần tương thích Java 5, dùng vòng lặp codePointAt() kết hợp Character.charCount().

Phân biệt:

| API | Phần tử trả về | Có từ |
| --- | --- | --- |
| String.chars() | IntStream của từng UTF-16 code unit | Java 8 |
| String.codePoints() | IntStream của từng Unicode code point | Java 8 |
| String.codePointAt(index) | Một code point tại UTF-16 index | Java 5 |

Không dùng chars() nếu mục tiêu là một phần tử cho mỗi code point bổ sung; chars() vẫn phát ra hai giá trị surrogate riêng.

## 11. Ví dụ tổng hợp: duyệt, đếm và lấy đoạn an toàn

Ví dụ dưới đây dùng các API có từ Java 5:

```java
public final class UnicodeTraversal {

    public static void print(String text) {
        for (int index = 0; index < text.length();) {
            int codePoint = text.codePointAt(index);
            System.out.printf("U+%04X%n", codePoint);
            index += Character.charCount(codePoint);
        }
    }

    public static String prefix(String text, int codePointLimit) {
        if (codePointLimit < 0) {
            throw new IllegalArgumentException("negative limit");
        }

        int count = text.codePointCount(0, text.length());
        int selected = Math.min(codePointLimit, count);
        int end = text.offsetByCodePoints(0, selected);
        return text.substring(0, end);
    }

    public static void main(String[] args) {
        String text = "A\uD83D\uDE00B";
        print(text);
        System.out.println(prefix(text, 2));
    }
}
```

prefix(text, 2) lấy chữ A và emoji, không cắt đôi cặp surrogate. Ví dụ giả định text khác null; trong API production, cần xác định rõ hợp đồng null và giới hạn kích thước đầu vào.

## 12. Kiểm thử ranh giới Unicode

Không chỉ kiểm thử chuỗi ASCII. Hãy thêm dữ liệu có BMP, supplementary code point, combining mark và surrogate lỗi:

| Dữ liệu | Điều cần xác nhận |
| --- | --- |
| "Java" | length() và codePointCount() cùng bằng 4 |
| "A\uD83D\uDE00B" | 4 code unit, 3 code point |
| Một code point bổ sung ở đầu chuỗi | Duyệt xuôi tăng index 2 sau code point đầu |
| Cùng chuỗi duyệt ngược | codePointBefore() trả đúng code point theo thứ tự ngược |
| "e\u0301" | 2 code point nhưng thường hiển thị thành một grapheme |
| High surrogate đứng riêng | API code point trả giá trị surrogate; validator phải từ chối |
| Low surrogate đứng riêng | API code point trả giá trị surrogate; validator phải từ chối |

Ví dụ kiểm tra số lượng và prefix:

```java
String text = "A\uD83D\uDE00B";

if (text.length() != 4) {
    throw new AssertionError("Unexpected UTF-16 length");
}
if (text.codePointCount(0, text.length()) != 3) {
    throw new AssertionError("Unexpected code point count");
}

int boundary = text.offsetByCodePoints(0, 2);
String prefix = text.substring(0, boundary);
if (!"A\uD83D\uDE00".equals(prefix)) {
    throw new AssertionError("Prefix split a surrogate pair");
}
```

## 13. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi char là một Unicode character hoàn chỉnh | Code point bổ sung bị tách thành hai surrogate | Dùng codePointAt() và charCount() |
| Tăng index thêm 1 sau mỗi code point | Lượt kế tiếp có thể đọc low surrogate riêng | Tăng theo Character.charCount(codePoint) |
| Dùng charAt(length - 1) để lấy ký tự cuối | Có thể chỉ lấy low surrogate | Dùng codePointBefore(length) |
| Coi codePointCount() nhận chỉ số code point | Truyền sai ranh giới vì tham số là UTF-16 index | Dùng offsetByCodePoints() để tìm index |
| Dùng kết quả code point làm substring index | Cắt sai hoặc tách cặp surrogate | Chuyển số code point thành UTF-16 index |
| Cho rằng code point API xác thực UTF-16 | Surrogate không ghép cặp vẫn được trả về như giá trị đơn | Validate bằng isHighSurrogate()/isLowSurrogate() |
| Nhầm code point với ký tự người dùng nhìn thấy | Có thể cắt combining sequence hoặc emoji ZWJ | Dùng grapheme segmentation khi UI yêu cầu |
| Dùng String.chars() để duyệt code point | Supplementary character vẫn thành hai phần tử | Dùng codePoints() từ Java 8 hoặc loop Java 5 |
| Dùng lambda codePoints() trong code Java 5 | Không tương thích baseline | Dùng vòng lặp chỉ số và Character API |
| Chỉ kiểm thử ASCII | Không phát hiện lỗi surrogate | Thêm supplementary, combining mark và malformed surrogate |

## 14. Bài tập thực hành

### Bài 1 — Đếm code unit và code point

Với chuỗi "A\uD83D\uDE00B", length() và codePointCount(0, length()) trả về bao nhiêu?

**Đáp án:** length() trả 4 UTF-16 code unit; codePointCount() trả 3 code point.

### Bài 2 — Duyệt xuôi

Vì sao vòng lặp code point cần tăng index bằng Character.charCount(codePoint)?

**Đáp án:** một code point có thể chiếm một hoặc hai UTF-16 code unit. charCount() giúp chuyển tới đúng ranh giới tiếp theo.

### Bài 3 — Duyệt ngược

Muốn đọc code point cuối cùng của chuỗi, nên dùng charAt(length - 1) hay codePointBefore(length)?

**Đáp án:** dùng codePointBefore(length) để nhận cả cặp surrogate nếu code point cuối nằm ngoài BMP.

### Bài 4 — Cắt hai code point đầu

Vì sao không thể luôn dùng substring(0, 2) để lấy hai code point đầu?

**Đáp án:** substring() nhận UTF-16 index; hai code point đầu có thể chiếm ba code unit. Tính end bằng offsetByCodePoints(0, 2).

### Bài 5 — Surrogate lỗi

codePointAt() gặp high surrogate không có low surrogate tiếp theo sẽ làm gì?

**Đáp án:** trả về giá trị code unit surrogate đó như một giá trị đơn; không tự xác thực hoặc loại bỏ. Nếu cần từ chối, validate cặp surrogate riêng.

### Bài 6 — Code point và grapheme

Chuỗi e cộng combining acute accent có thể có bao nhiêu code point và bao nhiêu grapheme cluster?

**Đáp án:** hai code point nhưng thường được hiển thị như một grapheme cluster.

### Bài 7 — Java 5 và Java 8

Một module phải chạy trên Java 5 có thể dùng String.codePoints().forEach(...) không?

**Đáp án:** không. codePoints() và Stream API có từ Java 8. Dùng codePointAt() kết hợp Character.charCount() trong vòng lặp để tương thích Java 5.

## Ghi nhớ

- String.length() và charAt() làm việc với UTF-16 code unit; một code point ngoài BMP chiếm hai char.
- Duyệt xuôi bằng codePointAt(index), sau đó tăng index theo Character.charCount(codePoint).
- Duyệt ngược bằng codePointBefore(end), sau đó giảm end theo Character.charCount(codePoint).
- codePointCount(begin, end) nhận hai UTF-16 index; offsetByCodePoints() đổi số code point thành UTF-16 index an toàn.
- Các API codePointAt, codePointBefore, codePointCount, offsetByCodePoints và Character.charCount có từ Java 5.
- codePointAt() không xác thực chuỗi: surrogate không ghép cặp được trả về như giá trị đơn; cần validator riêng nếu hợp đồng yêu cầu Unicode scalar value hợp lệ.
- Code point không đồng nghĩa grapheme cluster; UI cần phân đoạn grapheme theo quy tắc Unicode khi giới hạn hoặc di chuyển theo ký tự người dùng nhìn thấy.
- String.codePoints() có từ Java 8; code Java 5 dùng vòng lặp thủ công với Character API.
- Kiểm thử cả supplementary code point, combining mark và surrogate không ghép cặp, không chỉ chuỗi ASCII.
