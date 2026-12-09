# Biểu thức chính quy như đặc tả mẫu của chuỗi

Trong **Declarative Programming (lập trình khai báo)**, người viết mô tả điều kiện mà kết quả cần thỏa mãn; engine chịu trách nhiệm đánh giá điều kiện đó. **Biểu thức chính quy (regular expression, regex)** là một cách khai báo mẫu của chuỗi: ta mô tả hình dạng, thứ tự và số lần xuất hiện của các ký tự, rồi dùng regex engine để kiểm tra, tìm kiếm, trích xuất hoặc thay thế phần văn bản phù hợp.

Ví dụ, mã đơn hàng có dạng hai chữ cái in hoa, dấu gạch ngang và bốn chữ số có thể được mô tả bằng mẫu:

~~~regex
^[A-Z]{2}-[0-9]{4}$
~~~

Mẫu này nói rằng toàn bộ chuỗi phải bắt đầu bằng một chữ cái từ `A` đến `Z`, tiếp theo là một chữ cái in hoa, dấu `-`, bốn chữ số và kết thúc ngay sau đó. Ta không cần tự viết vòng lặp để kiểm tra từng vị trí ký tự; regex engine thực hiện việc khớp mẫu.

Regex rất hữu ích khi kiểm tra định dạng đầu vào, tìm mẫu trong văn bản, tách trường, trích xuất nhóm dữ liệu và chuẩn hóa chuỗi. Tuy nhiên, regex mô tả cú pháp của chuỗi chứ không tự xác nhận mọi quy tắc nghiệp vụ. Một chuỗi có đúng hình dạng ngày tháng vẫn có thể chứa ngày không tồn tại; một mã đúng cấu trúc vẫn có thể không được cấp trong hệ thống.

~~~mermaid
flowchart LR
    A[Chuỗi đầu vào] --> B[Regex pattern]
    B --> C[Regex engine]
    C --> D{Khớp theo chế độ được yêu cầu?}
    D -->|Có| E[Boolean / vị trí / nhóm trích xuất]
    D -->|Không| F[Không khớp]
~~~

## 1. Regex là một ngôn ngữ đặc tả mẫu

Một regex được tạo từ các thành phần nhỏ:

- **Literal:** ký tự thông thường cần khớp chính nó, ví dụ `cat` khớp chuỗi `cat`.
- **Character class:** tập ký tự được phép tại một vị trí, ví dụ `[0-9]`.
- **Concatenation:** đặt các thành phần cạnh nhau để yêu cầu chúng xuất hiện theo thứ tự, ví dụ `[A-Z][0-9]`.
- **Alternation:** chọn một trong nhiều nhánh, dùng `|`, ví dụ `cat|dog`.
- **Quantifier:** chỉ định số lần lặp, ví dụ `\d{4}`.
- **Grouping:** gom một biểu thức thành đơn vị, ví dụ `(ab)+`.
- **Anchor và boundary:** ràng buộc vị trí, ví dụ `^`, `$`, `\b`.

Một regex không mô tả các bước xử lý tuần tự theo cách thủ công. Nó mô tả quan hệ giữa mẫu và chuỗi được kiểm tra. Engine có thể phân tích mẫu thành cấu trúc nội bộ rồi tìm cách khớp theo chiến lược riêng.

Ví dụ:

~~~regex
INV-[0-9]{6}
~~~

Mẫu này mô tả chuỗi con gồm `INV-` theo sau bởi sáu chữ số. Nếu cần cả chuỗi chỉ chứa đúng mã đó, phải thêm ràng buộc đầu và cuối:

~~~regex
^INV-[0-9]{6}$
~~~

## 2. Ký tự literal và ký tự đặc biệt

Nhiều ký tự trong regex đại diện cho chính chúng. Chẳng hạn, `abc` khớp ba ký tự `a`, `b`, `c` theo đúng thứ tự. Một số ký tự có ý nghĩa đặc biệt:

| Ký tự | Ý nghĩa phổ biến |
|---|---|
| `.` | Một ký tự bất kỳ, ngoại trừ line terminator trong chế độ mặc định |
| `^` | Đầu chuỗi hoặc đầu dòng khi bật multiline |
| `$` | Cuối chuỗi hoặc cuối dòng theo quy tắc engine |
| `*` | Lặp 0 lần trở lên |
| `+` | Lặp 1 lần trở lên |
| `?` | Lặp 0 hoặc 1 lần; hoặc thay đổi chế độ của quantifier |
| `{m,n}` | Lặp từ m đến n lần |
| `[]` | Character class |
| `()` | Nhóm biểu thức |
| `|` | Lựa chọn giữa các nhánh |
| `\` | Escape hoặc mở đầu một ký hiệu đặc biệt |

Nếu muốn khớp chính ký tự đặc biệt, cần escape nó hoặc đặt trong character class khi cú pháp cho phép. Ví dụ, `\.` khớp dấu chấm; `\+` khớp dấu cộng.

~~~regex
^file\.[a-z]{3,4}$
~~~

Mẫu này khớp tên có phần đầu `file.`, sau đó là phần mở rộng gồm 3 hoặc 4 chữ cái thường, ví dụ `file.txt`. Dấu chấm được escape nên nó mang nghĩa literal thay vì “một ký tự bất kỳ”.

Nếu cần đưa một chuỗi do người dùng nhập vào regex như một literal, không nên tự nối chuỗi vào pattern mà không escape. Trong Java, dùng `Pattern.quote(userText)` để biến nội dung đó thành một đoạn literal an toàn trong regex.

## 3. Character class: mô tả tập ký tự

Character class dùng dấu ngoặc vuông để mô tả một ký tự được chọn từ tập cho trước:

~~~regex
[abc]
~~~

Mẫu này khớp đúng một ký tự là `a`, `b` hoặc `c`.

### Khoảng ký tự

~~~regex
[A-Z]
[a-z]
[0-9]
~~~

Các khoảng trên thường dùng để biểu diễn chữ cái Latin in hoa, chữ cái Latin thường và chữ số ASCII. Có thể kết hợp nhiều khoảng:

~~~regex
[A-Za-z0-9_]
~~~

Mẫu này khớp một chữ cái Latin, chữ số hoặc dấu gạch dưới.

### Phủ định character class

Đặt `^` ngay sau dấu `[` để mô tả tập ký tự không được phép:

~~~regex
[^0-9]
~~~

Mẫu này khớp một ký tự không phải chữ số ASCII. Dấu `^` trong character class có nghĩa phủ định; ở ngoài character class, nó thường là anchor đầu chuỗi/dòng.

### Các lớp viết tắt thường gặp

| Ký hiệu | Ý nghĩa trong Java Pattern mặc định |
|---|---|
| `\d` | Chữ số ASCII, tương đương `[0-9]` |
| `\D` | Ký tự không phải chữ số ASCII |
| `\w` | Ký tự word theo bộ ký tự mặc định của Java, chủ yếu là chữ Latin, chữ số và `_` |
| `\W` | Ký tự không thuộc lớp `\w` |
| `\s` | Whitespace ASCII trong chế độ mặc định |
| `\S` | Ký tự không thuộc lớp whitespace trên |

Khi xử lý văn bản đa ngôn ngữ, không nên mặc định `\w` hoặc `\d` bao phủ mọi chữ cái và chữ số Unicode. Có thể dùng Unicode character property như `\p{L}` cho chữ cái, `\p{N}` cho ký tự thuộc nhóm số và `\p{M}` cho dấu kết hợp:

~~~regex
^\p{L}[\p{L}\p{M} ]*$
~~~

Mẫu này cho phép tên bắt đầu bằng chữ cái Unicode, tiếp theo là chữ cái, dấu kết hợp hoặc khoảng trắng. Quy tắc thực tế có thể cần giới hạn khoảng trắng, dấu nối và dấu nháy theo miền dữ liệu.

Java hỗ trợ chế độ `UNICODE_CHARACTER_CLASS` để thay đổi ý nghĩa một số lớp viết tắt theo Unicode. Có thể bật bằng flag `Pattern.UNICODE_CHARACTER_CLASS` hoặc inline flag `(?U)`. Hành vi cụ thể phụ thuộc regex dialect; khi chuyển pattern sang JavaScript, .NET, Python hoặc database, cần kiểm tra lại.

### Character class kết hợp

Java Pattern cho phép giao các lớp ký tự bằng `&&`:

~~~regex
[a-z&&[^aeiou]]
~~~

Mẫu này mô tả chữ cái thường ASCII nhưng loại các nguyên âm `a`, `e`, `i`, `o`, `u`, nên còn các phụ âm. Đây là cú pháp hữu ích nhưng không được hỗ trợ giống nhau trong mọi regex engine.

## 4. Quantifier: mô tả số lần xuất hiện

Quantifier áp dụng cho phần tử ngay trước nó:

| Quantifier | Ý nghĩa |
|---|---|
| `*` | 0 lần trở lên |
| `+` | 1 lần trở lên |
| `?` | 0 hoặc 1 lần |
| `{3}` | Chính xác 3 lần |
| `{2,5}` | Từ 2 đến 5 lần |
| `{2,}` | Ít nhất 2 lần |
| `{0,4}` | Tối đa 4 lần |

Ví dụ:

~~~regex
^\d{4}$
~~~

Mẫu này khớp chuỗi gồm đúng bốn chữ số theo định nghĩa `\d` của engine và flag đang dùng.

~~~regex
^[A-Z]{2,4}\d{3,6}$
~~~

Mẫu này yêu cầu 2 đến 4 chữ cái in hoa theo khoảng ASCII, tiếp theo là 3 đến 6 chữ số.

Quantifier không tự giới hạn toàn chuỗi. Nếu thiếu anchor hoặc không dùng API kiểm tra toàn chuỗi, engine có thể tìm một đoạn con phù hợp bên trong chuỗi dài hơn.

## 5. Greedy, reluctant và possessive quantifier

Các quantifier trong nhiều engine phổ biến có ba biến thể:

- **Greedy:** cố gắng lấy nhiều ký tự nhất có thể rồi trả lại ký tự khi phần sau không khớp.
- **Reluctant/lazy:** thử lấy ít ký tự nhất có thể rồi tăng dần khi phần sau cần thêm ký tự.
- **Possessive:** lấy phần phù hợp và không trả lại ký tự cho engine thử cách chia khác.

| Biến thể | Ví dụ | Cách thử |
|---|---|---|
| Greedy | `.*` | Lấy nhiều trước, có thể backtrack |
| Reluctant | `.*?` | Lấy ít trước, tăng dần |
| Possessive | `.*+` | Lấy nhiều nhưng không backtrack qua phần đã nhận |

Ví dụ với chuỗi:

~~~text
<item>one</item><item>two</item>
~~~

Pattern greedy:

~~~regex
<item>.*</item>
~~~

có thể khớp từ `<item>` đầu tiên đến `</item>` cuối cùng, vì `.*` cố lấy nhiều nhất rồi điều chỉnh để phần `</item>` cuối pattern khớp.

Pattern reluctant:

~~~regex
<item>.*?</item>
~~~

thường khớp đến thẻ đóng gần nhất, nên lần khớp đầu tiên là `<item>one</item>`. Nếu cần lấy từng mục, dùng `Matcher.find()` để tìm lần lượt các đoạn phù hợp.

Possessive quantifier như `\d++` không cho phép engine trả lại chữ số đã nhận. Nó có thể cải thiện hiệu năng khi biết rằng backtracking là không cần thiết, nhưng cũng có thể làm pattern không khớp trong trường hợp cần chia lại chuỗi.

## 6. Anchor và ranh giới

Anchor ràng buộc vị trí của một mẫu mà không tiêu thụ ký tự:

| Anchor | Ý nghĩa khái quát |
|---|---|
| `^` | Đầu chuỗi; hoặc đầu dòng với multiline |
| `$` | Cuối chuỗi/dòng theo quy tắc engine |
| `\A` | Đầu input tuyệt đối trong Java |
| `\z` | Cuối input tuyệt đối trong Java |
| `\Z` | Cuối input, có quy tắc đặc biệt với line terminator cuối |
| `\b` | Ranh giới word |
| `\B` | Vị trí không phải ranh giới word |

Ví dụ tìm mã sản phẩm ở đầu chuỗi:

~~~regex
^SKU-[A-Z]{3}-\d{5}$
~~~

Mẫu này đặt điều kiện cho cả chuỗi theo anchor `^` và `$`. Trong Java, nếu cần khẳng định đầu và cuối input tuyệt đối, `\A` và `\z` thường diễn đạt rõ hơn, đặc biệt khi pattern có thể được dùng với multiline hoặc dữ liệu chứa line terminator.

### Word boundary

~~~regex
\bcat\b
~~~

Mẫu này tìm từ `cat` như một word độc lập theo định nghĩa word character của engine. Nó không khớp `concatenate` vì trước/sau `cat` không tạo ranh giới phù hợp. Với ngôn ngữ có quy tắc tách từ phức tạp, `\b` không nhất thiết trùng với ranh giới từ ngôn ngữ tự nhiên.

## 7. Alternation và grouping

Alternation `|` biểu diễn lựa chọn giữa các nhánh:

~~~regex
cat|dog
~~~

Mẫu này khớp `cat` hoặc `dog`. Grouping dùng ngoặc tròn để gom một biểu thức thành đơn vị:

~~~regex
(cat|dog)s?
~~~

Mẫu này khớp `cat`, `cats`, `dog` hoặc `dogs`. Dấu `?` áp dụng cho chữ `s` cuối; nhóm `(cat|dog)` xác định phần lựa chọn.

Thứ tự và phạm vi của alternation rất quan trọng:

~~~regex
^cat|dog$
~~~

Mẫu này không có nghĩa “toàn chuỗi là cat hoặc dog”. Nó có nghĩa nhánh đầu có thể khớp `cat` ở đầu chuỗi, hoặc nhánh sau khớp `dog` ở cuối chuỗi. Để ràng buộc toàn chuỗi theo một trong hai lựa chọn, dùng:

~~~regex
^(cat|dog)$
~~~

Hoặc dùng nhóm không capture:

~~~regex
^(?:cat|dog)$
~~~

## 8. Capturing group và non-capturing group

Nhóm bắt giữ (capturing group) dùng ngoặc tròn và lưu lại phần chuỗi đã khớp để có thể truy xuất hoặc tham chiếu lại:

~~~regex
^([A-Z]{2})-(\d{4})$
~~~

Với chuỗi `AB-2026`, nhóm 1 là `AB`, nhóm 2 là `2026`. Trong Java, có thể lấy bằng `Matcher.group(1)` và `Matcher.group(2)`.

Nếu chỉ cần gom nhóm để áp dụng quantifier hoặc alternation, không cần lưu kết quả, dùng non-capturing group `(?:...)`:

~~~regex
^(?:https?|ftp)://
~~~

Nhóm này gom `http`, `https` hoặc `ftp` mà không làm thay đổi chỉ số capturing group phía sau.

### Named capturing group

Java Pattern hỗ trợ nhóm có tên:

~~~regex
^(?<prefix>[A-Z]{2})-(?<serial>\d{4})$
~~~

Có thể lấy bằng `matcher.group("prefix")` và `matcher.group("serial")`. Tên nhóm giúp code rõ nghĩa hơn so với các chỉ số `1`, `2`, đặc biệt khi pattern có nhiều nhóm.

### Backreference

Backreference yêu cầu một phần chuỗi lặp lại đúng nội dung đã được một nhóm bắt giữ:

~~~regex
^([A-Za-z]+)\s+\1$
~~~

Mẫu này khớp hai từ giống hệt nhau, ngăn cách bởi whitespace, ví dụ `hello hello`. `\1` tham chiếu nội dung nhóm bắt giữ số 1. Backreference mạnh hơn kiểm tra một tập ký tự đơn giản vì nó phụ thuộc vào nội dung đã khớp trước đó.

Backreference cũng có thể khiến việc tối ưu hóa khó hơn và làm một số pattern không còn phù hợp với các engine chỉ hỗ trợ automata đơn giản.

## 9. Lookahead và lookbehind

Lookaround kiểm tra điều kiện ở vị trí hiện tại mà không đưa phần ký tự được kiểm tra vào đoạn match:

| Cú pháp | Ý nghĩa |
|---|---|
| `(?=...)` | Positive lookahead: phía sau phải khớp mẫu |
| `(?!...)` | Negative lookahead: phía sau không được khớp mẫu |
| `(?<=...)` | Positive lookbehind: phía trước phải khớp mẫu |
| `(?<!...)` | Negative lookbehind: phía trước không được khớp mẫu |

Ví dụ, tìm số có đơn vị `kg` theo sau mà không lấy phần đơn vị vào match:

~~~regex
\d+(?=kg)
~~~

Với chuỗi `25kg`, đoạn match là `25`.

Ví dụ negative lookahead:

~~~regex
^(?!admin$)[a-z][a-z0-9_]{2,15}$
~~~

Mẫu này cho phép tên người dùng gồm chữ thường, chữ số và `_`, độ dài từ 3 đến 16 ký tự, đồng thời loại chính xác tên `admin`.

Lookbehind có quy tắc độ dài và khả năng hỗ trợ khác nhau giữa các engine và phiên bản. Java hiện đại hỗ trợ nhiều dạng lookbehind hơn một số engine cũ, nhưng vẫn nên kiểm tra dialect mục tiêu thay vì giả định mọi pattern đều chạy ở mọi nền tảng.

## 10. Regex trong Java: hai lớp cú pháp cần phân biệt

Khi viết regex trong mã Java, chuỗi pattern đi qua hai bộ phân tích:

1. Java compiler phân tích string literal.
2. Regex engine phân tích nội dung chuỗi sau khi Java đã xử lý escape.

Ví dụ, regex cần ký hiệu `\d{4}`. Trong Java string literal, dấu `\` phải được escape thêm một lần:

~~~java
Pattern yearPattern = Pattern.compile("\\d{4}");
~~~

Regex engine nhận chuỗi pattern `\d{4}`. Nếu viết `"\d{4}"`, mã Java không hợp lệ vì `\d` không phải escape sequence hợp lệ của string literal Java.

Với regex có `\b`, cần chú ý Java dùng `\b` trong string literal cho backspace, nên muốn regex engine nhận word boundary phải viết `"\\b"`:

~~~java
Pattern word = Pattern.compile("\\bcat\\b");
~~~

Có thể kiểm tra nhanh bằng `String.matches`, nhưng cần hiểu nó kiểm tra toàn chuỗi:

~~~java
boolean valid = "AB-2026".matches("[A-Z]{2}-\\d{4}");
~~~

`String.matches(regex)` tương đương việc tạo matcher và gọi `matches()`: toàn bộ chuỗi phải khớp. Nếu muốn tìm một đoạn con trong chuỗi, dùng `Matcher.find()`.

## 11. matches, lookingAt và find trong Java

Java `Matcher` cung cấp ba cách kiểm tra khác nhau:

| Phương thức | Hành vi |
|---|---|
| `matches()` | Toàn bộ vùng input phải khớp pattern |
| `lookingAt()` | Pattern phải khớp từ đầu vùng input, không cần đi đến cuối |
| `find()` | Tìm đoạn con tiếp theo khớp pattern ở bất kỳ vị trí nào |

Ví dụ:

~~~java
Pattern pattern = Pattern.compile("\\d{4}");
Matcher matcher = pattern.matcher("order-2026-ready");

boolean whole = matcher.matches(); // false

matcher.reset();
boolean starts = matcher.lookingAt(); // false

matcher.reset();
boolean found = matcher.find(); // true
String year = matcher.group();  // "2026"
~~~

Khi dùng `find()` nhiều lần, matcher tiếp tục tìm các lần khớp kế tiếp:

~~~java
Pattern number = Pattern.compile("\\d+");
Matcher matcher = number.matcher("A12 B305 C7");

while (matcher.find()) {
    System.out.println(matcher.group());
}
~~~

Kết quả là `12`, `305`, `7`. Cần gọi `find()` thành công trước khi truy cập `group()`, nếu không sẽ phát sinh `IllegalStateException`.

## 12. Flags: thay đổi cách engine diễn giải pattern

Flags bổ sung chế độ khớp mà không nhất thiết phải viết lại cấu trúc regex:

| Flag Java | Ý nghĩa |
|---|---|
| `Pattern.CASE_INSENSITIVE` | Không phân biệt hoa thường theo quy tắc mặc định |
| `Pattern.UNICODE_CASE` | Dùng quy tắc Unicode cho case-insensitive matching |
| `Pattern.UNICODE_CHARACTER_CLASS` | Mở rộng các predefined character class theo Unicode |
| `Pattern.MULTILINE` | `^` và `$` làm việc theo ranh giới từng dòng |
| `Pattern.DOTALL` | `.` có thể khớp cả line terminator |
| `Pattern.COMMENTS` | Cho phép khoảng trắng định dạng và comment trong pattern ở những vị trí phù hợp |
| `Pattern.LITERAL` | Xem toàn bộ pattern là literal, không diễn giải cú pháp regex |

Ví dụ không phân biệt hoa thường:

~~~java
Pattern status = Pattern.compile("paid", Pattern.CASE_INSENSITIVE);
~~~

Nếu cần case folding Unicode, có thể kết hợp `CASE_INSENSITIVE` và `UNICODE_CASE`. Đừng nhầm `CASE_INSENSITIVE` với chuẩn hóa Unicode: hai chuỗi có cùng ký tự nhìn thấy nhưng biểu diễn bằng code point khác nhau vẫn có thể không so sánh như mong muốn.

### Multiline và DOTALL

`MULTILINE` thay đổi cách `^` và `$` nhận diện đầu/cuối dòng. `DOTALL` thay đổi `.` để khớp cả line terminator. Hai flag này giải quyết hai vấn đề khác nhau:

~~~java
Pattern lineStart = Pattern.compile("^ERROR", Pattern.MULTILINE);
Pattern acrossLines = Pattern.compile("BEGIN.*END", Pattern.DOTALL);
~~~

Khi xử lý log nhiều dòng, cần quyết định rõ muốn tìm trong từng dòng hay trong toàn khối văn bản. Bật nhầm flag có thể khiến pattern khớp quá rộng hoặc bỏ sót kết quả.

## 13. Unicode, ký tự nhìn thấy và chuẩn hóa

Một ký tự người dùng nhìn thấy không phải lúc nào cũng tương ứng với một code point duy nhất. Ví dụ, chữ có dấu có thể được biểu diễn bằng:

- Một code point dựng sẵn (composed character).
- Một chữ cái theo sau bởi combining mark (decomposed sequence).

Regex kiểm tra code point hoặc đơn vị mã theo cách engine quy định; nó không tự động chuẩn hóa mọi chuỗi thành cùng một dạng Unicode. Nếu cần so sánh tương đương về mặt văn bản, có thể chuẩn hóa chuỗi trước bằng `java.text.Normalizer`:

~~~java
String normalized = Normalizer.normalize(input, Normalizer.Form.NFC);
~~~

Sau đó mới áp dụng regex. Cần chọn NFC, NFD hoặc dạng chuẩn hóa khác theo yêu cầu hệ thống. Chuẩn hóa không thay thế kiểm tra ký tự hợp lệ; nó chỉ đưa các biểu diễn tương đương về dạng chuẩn được chọn.

Với tên người, địa chỉ hoặc dữ liệu đa ngôn ngữ, hãy tránh giả định `[A-Za-z]` đại diện cho mọi chữ cái. Có thể dùng `\p{L}` và `\p{M}` trong Java Pattern, đồng thời xác định rõ khoảng trắng, dấu nối, dấu nháy và độ dài mong muốn.

## 14. Ví dụ thực tế: đặc tả mã đơn hàng

Giả sử mã đơn hàng có định dạng:

- Hai chữ cái in hoa biểu thị khu vực.
- Dấu gạch ngang.
- Bốn chữ số biểu thị năm.
- Dấu gạch ngang.
- Sáu chữ số tuần tự.

Pattern:

~~~regex
^[A-Z]{2}-\d{4}-\d{6}$
~~~

Java:

~~~java
private static final Pattern ORDER_CODE =
    Pattern.compile("^[A-Z]{2}-\\d{4}-\\d{6}$");

static boolean isValidOrderCode(String value) {
    return value != null && ORDER_CODE.matcher(value).matches();
}
~~~

Ví dụ:

| Input | Kết quả cú pháp |
|---|---|
| `HN-2026-000123` | Hợp lệ |
| `HCM-2026-000123` | Không hợp lệ vì tiền tố có 3 chữ cái |
| `hn-2026-000123` | Không hợp lệ vì chữ thường |
| `HN-26-000123` | Không hợp lệ vì năm chỉ có 2 chữ số |
| `HN-2026-123` | Không hợp lệ vì phần tuần tự thiếu chữ số |
| `HN-2026-000123-extra` | Không hợp lệ vì còn phần dư |

Regex chỉ xác nhận cấu trúc. Nếu nghiệp vụ yêu cầu năm nằm trong khoảng cụ thể, khu vực phải thuộc danh sách đã đăng ký hoặc số tuần tự phải tồn tại trong database, cần kiểm tra thêm sau khi regex khớp.

## 15. Ví dụ trích xuất dữ liệu từ văn bản

Giả sử log có dạng:

~~~text
2026-12-09 INFO requestId=ab12 durationMs=45
2026-12-09 WARN requestId=cd34 durationMs=210
~~~

Có thể trích xuất mức log, request ID và thời gian:

~~~regex
^(?<date>\d{4}-\d{2}-\d{2})\s+(?<level>INFO|WARN|ERROR)\s+requestId=(?<requestId>[A-Za-z0-9]+)\s+durationMs=(?<duration>\d+)$
~~~

Java:

~~~java
Pattern logPattern = Pattern.compile(
    "^(?<date>\\d{4}-\\d{2}-\\d{2})\\s+" +
    "(?<level>INFO|WARN|ERROR)\\s+" +
    "requestId=(?<requestId>[A-Za-z0-9]+)\\s+" +
    "durationMs=(?<duration>\\d+)$"
);

Matcher matcher = logPattern.matcher(line);
if (matcher.matches()) {
    String level = matcher.group("level");
    String requestId = matcher.group("requestId");
    long durationMs = Long.parseLong(matcher.group("duration"));
}
~~~

Pattern này phù hợp khi định dạng log ổn định. Nếu log có thể chứa message tùy ý, dấu cách không cố định hoặc trường có dấu nháy/escape, nên cân nhắc parser theo grammar hoặc định dạng log có cấu trúc như JSON thay vì kéo dài regex thành một parser khó bảo trì.

## 16. Thay thế chuỗi và escape dữ liệu

Regex không chỉ kiểm tra và tìm kiếm; nó còn có thể thay thế phần khớp:

~~~java
String masked = input.replaceAll("\\d{4}", "****");
~~~

Mã trên thay mọi đoạn gồm bốn chữ số bằng `****`. Nếu cần dùng nội dung của nhóm bắt giữ trong replacement, Java hỗ trợ `$1`, `$2` hoặc tên nhóm:

~~~java
String normalized = "2026-12-09".replaceAll(
    "^(\\d{4})-(\\d{2})-(\\d{2})$",
    "$3/$2/$1"
);
~~~

Kết quả là `09/12/2026`.

Nếu replacement chứa chuỗi do người dùng cung cấp, cần phân biệt escape của **pattern** và escape của **replacement**. `Pattern.quote()` dành cho literal trong regex; `Matcher.quoteReplacement()` dành cho replacement để `$` và `\` không bị hiểu là cú pháp đặc biệt.

~~~java
String safeReplacement = Matcher.quoteReplacement(userText);
String result = matcher.replaceAll(safeReplacement);
~~~

## 17. Regex là một phần của đặc tả, không phải toàn bộ xác thực nghiệp vụ

Regex có thể kiểm tra hình dạng chuỗi nhưng không nên gánh mọi loại kiểm tra:

- Regex ngày tháng có thể kiểm tra `YYYY-MM-DD`, nhưng `2026-02-31` vẫn sai về lịch.
- Regex email quá phức tạp dễ không tương thích với chuẩn thực tế; kiểm tra cú pháp đơn giản rồi xác nhận bằng quy trình gửi thư thường hữu ích hơn.
- Regex số tiền có thể kiểm tra dấu phân cách và số chữ số, nhưng quy tắc tiền tệ còn phụ thuộc locale, scale và loại tiền.
- Regex mã sản phẩm có thể xác nhận định dạng, nhưng chỉ database mới biết mã đó có tồn tại hoặc đang hoạt động.
- Regex HTML/XML không phải công cụ phù hợp để phân tích cấu trúc lồng nhau tổng quát; nên dùng parser chuyên dụng.

Một pipeline xác thực tốt thường gồm:

1. Kiểm tra đầu vào có tồn tại và có giới hạn độ dài hợp lý.
2. Chuẩn hóa dữ liệu nếu quy tắc yêu cầu.
3. Dùng regex kiểm tra cú pháp.
4. Chuyển sang kiểu dữ liệu miền, ví dụ `LocalDate`, `BigDecimal` hoặc enum.
5. Kiểm tra quy tắc nghiệp vụ và trạng thái bên ngoài.
6. Trả lỗi có vị trí và lý do đủ rõ để người dùng sửa.

Tách các lớp này giúp regex đơn giản và tránh biến một pattern thành nơi chứa mọi chính sách.

## 18. Regex engine: cách đặc tả được thực thi

Regex là ngôn ngữ mô tả; regex engine quyết định cách đánh giá pattern trên chuỗi. Nhiều engine phổ biến sử dụng chiến lược backtracking: thử một nhánh, ghi nhận lựa chọn, tiếp tục khớp và quay lại lựa chọn trước nếu phần sau thất bại. Một số engine hoặc thư viện sử dụng automata/DFA hay chiến lược bảo đảm thời gian tuyến tính với tập tính năng giới hạn hơn.

Điều này có nghĩa hai regex có cùng ý nghĩa logic có thể có chi phí thực thi khác nhau tùy engine, input và cấu trúc pattern. Những tính năng như backreference và lookaround có thể làm giới hạn tối ưu hóa hoặc khả năng chuyển đổi giữa các engine khác nhau.

### Backtracking và ví dụ chi phí tăng mạnh

Pattern:

~~~regex
^(a+)+$
~~~

trên chuỗi gồm nhiều ký tự `a` và một ký tự cuối không phải `a` có thể khiến engine backtracking thử nhiều cách chia chuỗi thành các nhóm `a+` khác nhau trước khi kết luận thất bại. Số cách thử có thể tăng rất nhanh theo độ dài input.

Nếu yêu cầu chỉ là một chuỗi gồm một hay nhiều chữ `a`, pattern đơn giản:

~~~regex
^a+$
~~~

diễn đạt trực tiếp hơn và tránh cấu trúc lặp lồng nhau không cần thiết.

### ReDoS

**Regular Expression Denial of Service (ReDoS)** xảy ra khi một pattern có thể làm engine tiêu tốn CPU rất lớn với input được thiết kế bất lợi. Nguy cơ thường xuất hiện khi:

- Quantifier lồng nhau hoặc các nhánh alternation chồng lấn.
- Engine backtracking phải thử rất nhiều cách chia chuỗi.
- Input đến từ người dùng và không có giới hạn độ dài.
- Pattern chạy trên request đồng bộ, làm chiếm worker hoặc thread.

Biện pháp giảm rủi ro:

- Viết pattern đơn giản, tránh lặp lồng nhau không cần thiết.
- Giới hạn độ dài input trước khi chạy regex.
- Dùng quantifier possessive hoặc atomic group chỉ khi hiểu rõ ngữ nghĩa và chứng minh không làm mất kết quả hợp lệ.
- Kiểm thử với chuỗi dài và trường hợp gần khớp nhưng cuối cùng thất bại.
- Nếu hệ thống cần bảo đảm thời gian tuyến tính, cân nhắc engine có giới hạn tính năng phù hợp, đồng thời kiểm tra khác biệt dialect.

Java `Pattern` không cung cấp timeout tổng quát cho từng lần match. Vì vậy, không nên dựa vào timeout của request để thay thế thiết kế pattern an toàn; cần kiểm soát pattern và kích thước dữ liệu ngay từ đầu.

## 19. Khác biệt dialect và khả năng di chuyển

“Regex” không phải một cú pháp duy nhất giống hệt trên mọi nền tảng. Java Pattern, JavaScript, Python, .NET, PCRE và engine trong database có những khác biệt về:

- Character class và Unicode properties.
- Lookbehind và giới hạn độ dài lookbehind.
- Named group và cú pháp backreference.
- Atomic group, possessive quantifier và inline flags.
- Anchor, line terminator và cách xử lý newline.
- Escape của chuỗi nguồn và escape của regex.
- Hỗ trợ recursive pattern hoặc extension riêng.

Nếu pattern được lưu trong cấu hình và chạy ở nhiều ngôn ngữ, hãy xác định dialect, phiên bản engine và bộ test tương ứng. Không nên coi một regex copy từ internet là portable nếu chưa chạy trên engine đích.

## 20. Kiểm thử và bảo trì regex

Regex thường ngắn nhưng có thể khó đọc. Hãy kiểm thử theo các lớp:

1. **Positive cases:** các chuỗi chắc chắn phải khớp.
2. **Negative cases:** chuỗi gần giống nhưng phải bị loại.
3. **Boundary cases:** độ dài nhỏ nhất/lớn nhất, ngưỡng số lần lặp, chuỗi rỗng.
4. **Unicode cases:** chữ có dấu, combining mark, ký tự ngoài ASCII và chuẩn hóa.
5. **Line cases:** newline, nhiều dòng, cuối dòng và flag multiline/DOTALL.
6. **Extraction cases:** số lượng nhóm, tên nhóm và nội dung từng nhóm.
7. **Replacement cases:** dấu `$`, `\`, chuỗi thay thế chứa dữ liệu người dùng.
8. **Performance cases:** input dài, input gần khớp nhưng thất bại và trường hợp adversarial.

Ví dụ test JUnit:

~~~java
@Test
void acceptsValidOrderCode() {
    assertTrue(isValidOrderCode("HN-2026-000123"));
}

@Test
void rejectsExtraSuffix() {
    assertFalse(isValidOrderCode("HN-2026-000123-extra"));
}

@Test
void rejectsLowercasePrefix() {
    assertFalse(isValidOrderCode("hn-2026-000123"));
}
~~~

Với pattern phức tạp, nên đặt tên hằng, chia thành các đoạn dễ đọc, thêm comment giải thích nhóm và quantifier, đồng thời lưu bộ test mẫu. Trong Java có thể dùng `Pattern.COMMENTS` để viết pattern nhiều dòng có khoảng trắng và comment:

~~~java
Pattern orderCode = Pattern.compile(
    """
    ^                 # Đầu input
    [A-Z]{2}          # Mã khu vực
    -                 # Dấu phân cách
    \\d{4}            # Năm
    -                 # Dấu phân cách
    \\d{6}            # Số tuần tự
    $                 # Cuối input
    """,
    Pattern.COMMENTS
);
~~~

Text block yêu cầu Java 15 trở lên. Với phiên bản cũ hơn, có thể nối các chuỗi literal và bật `Pattern.COMMENTS`. Trong chế độ comments, whitespace và comment bắt đầu bằng `#` được bỏ qua theo quy tắc của Java Pattern; khi cần khớp literal, phải escape hoặc đặt đúng ngữ cảnh.

## 21. Regex trong bức tranh các mô hình khai báo

Regex là một ngôn ngữ khai báo chuyên cho mẫu chuỗi. Nó cùng chia sẻ ý tưởng “mô tả điều kiện, để engine đánh giá” với các mô hình khác, nhưng đối tượng và loại kết quả khác nhau:

| Mô hình | Đặc tả mô tả điều gì? | Engine đánh giá trên |
|---|---|---|
| Regex | Hình dạng và vị trí ký tự trong chuỗi | Chuỗi hoặc vùng văn bản |
| SQL | Hàng, cột, quan hệ và điều kiện truy vấn | Bảng và quan hệ dữ liệu |
| Java Stream | Các phép lọc, biến đổi và kết hợp phần tử | Luồng phần tử trong ứng dụng |
| Logic/rules | Facts, quan hệ và điều kiện suy ra kết luận | Cơ sở tri thức và truy vấn |
| Constraint | Miền giá trị và các điều kiện phải đồng thời thỏa | Biến và miền nghiệm |
| DSL | Quy tắc trong một miền nghiệp vụ cụ thể | Interpreter/compiler của DSL |
| Desired state | Trạng thái hệ thống cần đạt | Controller và vòng reconcile |

Ví dụ, regex `^[A-Z]{2}-\d{4}$` mô tả hình dạng mã; SQL `WHERE status = 'PAID'` mô tả hàng cần giữ; Java Stream `filter(...).map(...)` mô tả pipeline phần tử; rule logic mô tả cách suy ra quan hệ mới. Mỗi mô hình đều khai báo ý định ở một mức trừu tượng, nhưng engine có cách thực thi và giới hạn riêng.

Điểm quan trọng khi thiết kế là chọn đúng ngôn ngữ đặc tả cho cấu trúc dữ liệu. Regex phù hợp với chuỗi có cấu trúc tuyến tính và quy tắc cục bộ. Khi cần quan hệ lồng nhau phức tạp, kiểm tra ngữ nghĩa miền hoặc suy luận giữa nhiều đối tượng, nên kết hợp regex với parser, SQL, logic/rules hoặc constraint solver phù hợp.

## 22. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| `.` khớp mọi ký tự trong mọi chế độ | Trong Java mặc định, `.` không khớp line terminator; dùng DOTALL nếu cần. |
| `String.matches()` tìm một đoạn con | `matches()` yêu cầu toàn bộ chuỗi khớp; dùng `find()` để tìm đoạn con. |
| `^...$` luôn giống `\A...\z` | `^` và `$` chịu ảnh hưởng của multiline và quy tắc line terminator; `\A`/`\z` là ranh giới tuyệt đối trong Java. |
| `\d` luôn bao gồm mọi chữ số Unicode | Trong Java mặc định, `\d` là chữ số ASCII; cần chọn Unicode class/property phù hợp. |
| Greedy nghĩa là luôn khớp nhiều nhất cuối cùng | Greedy thử nhiều trước nhưng có thể backtrack để phần sau khớp. |
| Non-capturing group không ảnh hưởng cách nhóm | Nó vẫn nhóm biểu thức; chỉ không lưu nội dung thành capture. |
| Regex xác nhận ngày/email/mã tồn tại là hợp lệ nghiệp vụ | Regex chủ yếu xác nhận cú pháp; cần kiểm tra kiểu dữ liệu và quy tắc miền riêng. |
| Regex chạy giống nhau trên mọi ngôn ngữ | Dialect và phiên bản engine có thể khác nhau đáng kể. |
| Pattern ngắn thì chắc chắn nhanh | Một pattern ngắn với backtracking bất lợi vẫn có thể tạo ReDoS. |

## 23. Câu hỏi tự kiểm tra

Một hệ thống cần xác nhận mã giao dịch theo định dạng: tiền tố `TX`, dấu gạch ngang, ngày dạng tám chữ số `YYYYMMDD`, dấu gạch ngang và sáu chữ số tuần tự. Hãy viết regex cho toàn chuỗi, sau đó giải thích:

- Vì sao cần anchor đầu và cuối?
- Nên dùng `[0-9]` hay `\d` nếu chỉ cho phép chữ số ASCII?
- Nếu cần trích xuất ngày và số tuần tự, nên dùng capturing group hay named group?
- `matches()` và `find()` tạo khác biệt gì khi kiểm tra mã nằm trong log?
- Regex có thể phát hiện ngày như `20260231` sai lịch không? Nếu không, cần bước nào tiếp theo?
- Vì sao một pattern có quantifier lồng nhau có thể tạo rủi ro ReDoS?
- Nếu cùng pattern được chạy trong Java và JavaScript, cần kiểm tra những khác biệt nào?

Khi xem regex như một đặc tả mẫu, ta có thể mô tả điều kiện chuỗi cần thỏa một cách ngắn gọn, kiểm thử được và tái sử dụng được. Để dùng an toàn, cần hiểu dialect, Unicode, cách engine thực thi và ranh giới giữa kiểm tra cú pháp với xác thực nghiệp vụ. Đó là cách kết hợp lợi ích khai báo của regex với khả năng vận hành đáng tin cậy trong ứng dụng.
