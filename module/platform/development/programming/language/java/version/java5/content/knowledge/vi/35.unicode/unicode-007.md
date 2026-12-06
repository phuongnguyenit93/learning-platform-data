# String.codePointAt và String.codePointBefore

## 1. Bối cảnh và mục tiêu

Trong Java, String lưu nội dung theo UTF-16 code unit. Một char chỉ có 16 bit, vì vậy một Unicode code point ngoài Basic Multilingual Plane (BMP) được biểu diễn bằng hai char tạo thành surrogate pair. Nếu chỉ gọi charAt(), chương trình có thể đọc riêng high surrogate hoặc low surrogate thay vì lấy code point hoàn chỉnh.

Java 5 bổ sung hai phương thức String.codePointAt(int) và String.codePointBefore(int) để đọc code point tại một vị trí UTF-16 hoặc ngay trước vị trí đó. Cả hai trả về int, bởi code point có thể lớn hơn giới hạn của char.

Hai phương thức này vẫn là API nền tảng trong Java hiện đại. Chúng giúp duyệt chuỗi theo code point, kiểm tra ký tự supplementary, đọc ngược chuỗi và tránh xử lý một surrogate pair như hai ký tự riêng. Tuy nhiên, chúng không gộp combining mark hay emoji sequence thành một ký tự hiển thị; phạm vi của chúng là một code point.

Sau bài học, bạn có thể:

- Phân biệt charAt với codePointAt và codePointBefore.
- Hiểu index của hai phương thức là UTF-16 index, không phải thứ tự code point.
- Xác định khi nào phương thức ghép một surrogate pair và khi nào trả giá trị char đơn.
- Duyệt chuỗi theo code point theo cả hai chiều.
- Xử lý chính xác biên đầu/cuối và chuỗi có surrogate không ghép đôi.
- Nhận biết code point khác grapheme cluster.

## 2. Hai phương thức và chiều đọc

Chữ ký:

~~~java
int codePointAt(int index);
int codePointBefore(int index);
~~~

| Phương thức | Vị trí được đọc | Quy tắc surrogate |
| --- | --- | --- |
| codePointAt(index) | Code point bắt đầu tại UTF-16 index index. | Nếu char tại index là high surrogate và char kế tiếp là low surrogate, trả code point supplementary được ghép từ hai char. |
| codePointBefore(index) | Code point kết thúc ngay trước UTF-16 index index; index là vị trí exclusive. | Nếu char ngay trước index là low surrogate và char đứng trước nó là high surrogate, trả code point supplementary được ghép từ hai char. |

Hãy nhớ hai cách định vị:

~~~text
UTF-16 index:       0       1          2       3
String:             A    [high]     [low]      B
                          \_________/
                         một code point

codePointAt(1)  -> đọc từ high surrogate tại index 1, ghép index 1 và 2
codePointBefore(3) -> đọc lùi từ index 3, ghép index 1 và 2
~~~

codePointAt dùng index của ký tự bắt đầu. codePointBefore dùng index ngay sau ký tự cần đọc. Đây là khác biệt quan trọng khi viết vòng lặp tiến và lùi.

## 3. codePointAt: đọc từ một UTF-16 index

codePointAt(index) đọc char tại index:

- Nếu đó là high surrogate và ngay sau nó là low surrogate, trả về supplementary code point tương ứng.
- Trong các trường hợp khác, trả về giá trị char tại index được mở rộng thành int.

Ví dụ:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

System.out.println(text.length()); // 4 UTF-16 code units
System.out.println(text.codePointAt(0)); // 65: U+0041
System.out.println(Integer.toHexString(text.codePointAt(1))); // 1f600
System.out.println(text.codePointAt(3)); // 66: U+0042
~~~

Chuỗi gồm bốn UTF-16 code unit nhưng ba code point:

| UTF-16 index | Nội dung | codePointAt(index) |
| ---: | --- | --- |
| 0 | A | U+0041 |
| 1 | High surrogate của emoji | U+1F600, ghép index 1 và 2 |
| 2 | Low surrogate của emoji | Trả giá trị low surrogate nếu gọi trực tiếp tại index này |
| 3 | B | U+0042 |

Nếu index trỏ trực tiếp tới low surrogate, codePointAt không lùi về trước để tìm high surrogate. Phương thức đọc bắt đầu tại index đã cho; nó chỉ ghép theo hướng tiến khi vị trí đó là high surrogate hợp lệ theo cặp.

Vì vậy, khi duyệt từ đầu chuỗi, phải tăng index bằng Character.charCount(codePoint) để bỏ qua cả hai code unit của một supplementary code point. Không tăng index đơn giản một đơn vị sau mỗi lần đọc.

## 4. codePointBefore: đọc lùi từ một UTF-16 index

codePointBefore(index) đọc code point kết thúc ngay trước index:

- Xét char tại index - 1.
- Nếu char đó là low surrogate và char trước nó là high surrogate, trả supplementary code point được ghép từ cặp.
- Nếu không, trả giá trị char tại index - 1 dưới dạng int.

Ví dụ:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

System.out.println(text.codePointBefore(1)); // U+0041
System.out.println(Integer.toHexString(text.codePointBefore(3))); // 1f600
System.out.println(text.codePointBefore(4)); // U+0042
~~~

Tại index 3, ký tự ngay trước index là low surrogate ở vị trí 2; phương thức kiểm tra vị trí 1 và nhận ra high surrogate, sau đó ghép thành U+1F600.

Nếu gọi codePointBefore(2), ký tự ngay trước index là high surrogate ở vị trí 1. Phương thức không nhìn về phía trước để tìm low surrogate, nên trả giá trị high surrogate đơn lẻ. Muốn đọc cặp hoàn chỉnh khi đi ngược, hãy đặt index ngay sau low surrogate, tức 3 trong ví dụ.

## 5. charAt khác codePointAt như thế nào?

charAt(index) luôn trả một char 16 bit. codePointAt(index) trả int và có thể ghép high/low surrogate thành một code point supplementary.

~~~java
String emoji = new String(Character.toChars(0x1F600));

char firstUnit = emoji.charAt(0);
char secondUnit = emoji.charAt(1);
int codePoint = emoji.codePointAt(0);

System.out.println(Integer.toHexString(firstUnit));  // d83d
System.out.println(Integer.toHexString(secondUnit)); // de00
System.out.println(Integer.toHexString(codePoint));  // 1f600
~~~

Hai char riêng lẻ là high surrogate U+D83D và low surrogate U+DE00. Code point hoàn chỉnh là U+1F600. Kiểu trả về int cho phép giữ toàn bộ giá trị supplementary.

Chọn API theo mục tiêu:

| Nhu cầu | API |
| --- | --- |
| Đọc một UTF-16 code unit cụ thể | charAt(index) |
| Đọc code point bắt đầu tại index | codePointAt(index) |
| Đọc code point ngay trước index | codePointBefore(index) |
| Đếm code point trong một khoảng UTF-16 | codePointCount(begin, end) |
| Dịch index theo số code point | offsetByCodePoints(index, offset) |
| Chuyển code point thành một hoặc hai char | Character.toChars(codePoint) |

## 6. Duyệt chuỗi xuôi bằng codePointAt

Mẫu vòng lặp chuẩn:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);
    System.out.println("U+" + Integer.toHexString(codePoint));
    index += Character.charCount(codePoint);
}
~~~

Character.charCount(codePoint) trả 1 nếu code point nằm trong BMP và 2 nếu code point supplementary. Nhờ đó, vòng lặp:

1. Đọc code point tại index hiện tại.
2. Xử lý giá trị int vừa nhận.
3. Tăng index đúng số UTF-16 code unit mà code point chiếm.

Nếu dùng index++ thay vì charCount, supplementary character sẽ bị đọc thành hai giá trị riêng: lần đầu là high surrogate, lần sau là low surrogate. Kết quả đếm hoặc xử lý ký tự sẽ sai.

### 6.1. Duyệt ngược bằng codePointBefore

Mẫu vòng lặp ngược:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = text.length(); index > 0;) {
    int codePoint = text.codePointBefore(index);
    System.out.println("U+" + Integer.toHexString(codePoint));
    index -= Character.charCount(codePoint);
}
~~~

Index bắt đầu tại length(), tức ngay sau code unit cuối cùng. Mỗi vòng:

1. Đọc code point kết thúc trước index.
2. Xử lý code point.
3. Lùi index theo charCount(codePoint).

Không dùng index-- khi muốn duyệt code point; thao tác đó có thể dừng giữa surrogate pair.

## 7. Xử lý surrogate không ghép đôi

String Java có thể chứa một high surrogate hoặc low surrogate không có cặp hợp lệ. Điều này có thể xuất hiện khi dữ liệu được tạo thủ công, cắt chuỗi sai vị trí hoặc nhận từ nguồn không được xác thực.

codePointAt và codePointBefore không tự động xác thực toàn bộ chuỗi. Nếu tại vị trí đọc không có surrogate pair hợp lệ theo chiều tương ứng, chúng trả giá trị char đơn lẻ dưới dạng int.

Ví dụ high surrogate đơn lẻ:

~~~java
String malformed = String.valueOf((char) 0xD83D);

int value = malformed.codePointAt(0);
System.out.println(Integer.toHexString(value)); // d83d
System.out.println(Character.isHighSurrogate((char) value)); // true
~~~

Giá trị trả về vẫn nằm trong vùng surrogate. Nó không phải Unicode scalar value hợp lệ để biểu diễn một ký tự độc lập trong văn bản Unicode well-formed.

Nếu dữ liệu cần được xác thực, hãy kiểm tra cặp surrogate:

~~~java
public static boolean hasWellFormedSurrogates(String text) {
    for (int i = 0; i < text.length(); i++) {
        char ch = text.charAt(i);

        if (Character.isHighSurrogate(ch)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return false;
            }
            i++;
        } else if (Character.isLowSurrogate(ch)) {
            return false;
        }
    }
    return true;
}
~~~

Đoạn kiểm tra này duyệt code unit vì cần xác nhận cấu trúc surrogate. High surrogate phải có low surrogate ngay sau; low surrogate không được xuất hiện đơn lẻ hoặc đứng trước high surrogate.

## 8. Biên hợp lệ và exception

Hai phương thức có điều kiện index khác nhau:

| Phương thức | Index hợp lệ | Lý do |
| --- | --- | --- |
| codePointAt(index) | 0 <= index < length() | Phải có ít nhất một code unit tại index. |
| codePointBefore(index) | 1 <= index <= length() | Phải có ít nhất một code unit trước index. |

Các trường hợp biên:

~~~java
String text = "Java";

text.codePointAt(0);      // Hợp lệ: J
text.codePointAt(3);      // Hợp lệ: a
text.codePointAt(4);      // StringIndexOutOfBoundsException

text.codePointBefore(4); // Hợp lệ: a
text.codePointBefore(1); // Hợp lệ: J
text.codePointBefore(0); // StringIndexOutOfBoundsException
~~~

Với chuỗi rỗng, không có index hợp lệ cho codePointAt hoặc codePointBefore. Hãy kiểm tra length hoặc giới hạn vòng lặp trước khi gọi.

Trong code xử lý input không tin cậy, không bắt exception để thay cho việc kiểm tra index ở mỗi vòng lặp. Thiết kế điều kiện vòng lặp đúng sẽ rõ ràng và ít tốn chi phí hơn.

## 9. Code point không phải grapheme cluster

codePointAt và codePointBefore xử lý một code point tại một vị trí. Chúng không coi một chuỗi nhiều code point là một ký tự hiển thị duy nhất.

Ví dụ chữ e kèm combining acute accent:

~~~java
String text = "e\u0301";

System.out.println(text.length()); // 2 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 2 code points
System.out.println(Integer.toHexString(text.codePointAt(0))); // 65
System.out.println(Integer.toHexString(text.codePointAt(1))); // 301
~~~

Người dùng thường nhìn thấy một chữ e có dấu, nhưng chuỗi chứa hai code point: U+0065 và U+0301. codePointAt(0) trả chữ e; codePointAt(1) trả combining mark.

Emoji có thể có variation selector, skin-tone modifier hoặc ZERO WIDTH JOINER để kết hợp nhiều code point thành một grapheme cluster. Vì vậy:

- Dùng codePointAt/codePointBefore khi cần xử lý code point.
- Dùng codePointCount khi yêu cầu đếm code point.
- Dùng BreakIterator hoặc thư viện hỗ trợ Unicode grapheme segmentation khi cần thao tác theo ký tự người dùng nhìn thấy.

Không dùng hai phương thức này để cắt tên hiển thị theo số grapheme cluster.

## 10. Ví dụ: đọc code point và phân loại

Ví dụ sau duyệt chuỗi, in code point và xác định supplementary character:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = 0; index < text.length();) {
    int cp = text.codePointAt(index);

    System.out.println(
            "U+" + Integer.toHexString(cp)
            + ", supplementary=" + (cp > 0xFFFF));

    index += Character.charCount(cp);
}
~~~

Trong xử lý thực tế, có thể dùng các phương thức Character nhận int để phân loại code point thay vì ép về char. Ví dụ Character.isLetter(int), Character.isDigit(int) và Character.getType(int) làm việc với code point supplementary.

Không ép một code point supplementary về char để gọi API chỉ nhận char; phép ép sẽ làm mất phần thông tin cần thiết. Hãy ưu tiên overload nhận int nếu có.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| index là thứ tự code point. | index của String là UTF-16 code unit index. |
| codePointAt luôn đọc hai char. | Nó đọc hai char chỉ khi index trỏ high surrogate có low surrogate ngay sau; trường hợp khác trả một char. |
| codePointBefore nhận index của ký tự cần đọc. | index là vị trí exclusive ngay sau code point cần đọc. |
| Gọi codePointAt tại low surrogate sẽ tự tìm high surrogate trước đó. | Không; phương thức đọc theo chiều tiến từ index đã cho. |
| Gọi codePointBefore tại high surrogate sẽ tìm low surrogate phía sau. | Không; phương thức đọc lùi từ index và chỉ ghép low surrogate với high surrogate đứng trước. |
| Kiểu trả về char là đủ cho mọi code point. | Supplementary code point cần int. |
| Hai phương thức xác thực toàn bộ UTF-16. | Surrogate đơn lẻ vẫn được trả như giá trị char nếu không tạo thành cặp theo chiều đọc. |
| Một code point luôn là một ký tự hiển thị. | Combining sequence và emoji sequence có thể gồm nhiều code point. |
| Duyệt code point có thể luôn dùng index++. | Phải tăng/lùi theo Character.charCount(codePoint). |
| Chỉ cần kiểm tra codePointAt là đủ cho dữ liệu Unicode không tin cậy. | Cần xác thực surrogate pair và quy tắc dữ liệu ở tầng phù hợp. |

## 12. Bài tập tự kiểm tra

**Câu 1.** codePointAt(1) trả gì nếu index 1 trỏ high surrogate và index 2 là low surrogate?

**Đáp án:** Trả supplementary code point được ghép từ hai UTF-16 code unit.

**Câu 2.** codePointBefore(3) đọc vị trí nào?

**Đáp án:** Đọc code point kết thúc ngay trước UTF-16 index 3; index 3 không thuộc phần được đọc.

**Câu 3.** Vì sao codePointAt(2) có thể trả low surrogate đơn lẻ trong ví dụ emoji ở index 1 và 2?

**Đáp án:** Vì phương thức bắt đầu tại index 2 và không lùi về trước để tìm high surrogate.

**Câu 4.** Vì sao vòng lặp code point phải tăng theo Character.charCount(cp)?

**Đáp án:** Vì một code point chiếm một hoặc hai UTF-16 code unit; tăng một đơn vị có thể đọc lại nửa surrogate pair.

**Câu 5.** codePointBefore(0) có hợp lệ không?

**Đáp án:** Không. Phải có ít nhất một code unit trước index; index hợp lệ bắt đầu từ 1.

**Câu 6.** codePointAt có tự sửa high surrogate không có low surrogate không?

**Đáp án:** Không. Nó trả giá trị char đơn lẻ dưới dạng int; muốn xác thực cần kiểm tra cấu trúc surrogate.

**Câu 7.** Chuỗi e cộng combining acute accent có bao nhiêu code point?

**Đáp án:** Hai code point, dù thường hiển thị như một grapheme cluster.

## Ghi nhớ

String.codePointAt(index) đọc code point bắt đầu tại UTF-16 index; String.codePointBefore(index) đọc code point kết thúc ngay trước index. Cả hai trả int và chỉ ghép surrogate pair theo chiều đọc tương ứng: codePointAt ghép high rồi low, codePointBefore ghép low rồi high khi đọc lùi. Index không phải thứ tự code point. Khi duyệt xuôi hoặc ngược, tăng/lùi theo Character.charCount(cp). Surrogate đơn lẻ không tự được sửa hoặc xác thực; code point cũng không đồng nghĩa grapheme cluster.

### Tài liệu tham khảo

- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): hợp đồng codePointAt, codePointBefore, codePointCount và offsetByCodePoints.
- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): code point, surrogate pair, charCount và phân loại code point.
- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): appendCodePoint để thêm code point vào chuỗi mutable.
- [Unicode Standard](https://www.unicode.org/versions/latest/): không gian mã Unicode và Unicode scalar values.
