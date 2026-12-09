# Thứ tự lựa chọn, tham lam và ảnh hưởng đến kết quả so khớp

Biểu thức chính quy (*regular expression*, regex) mô tả một mẫu mà chuỗi đầu vào cần thỏa mãn. Một mẫu có thể chứa nhiều nhánh lựa chọn, nhóm lặp, nhóm tùy chọn và các điều kiện nối tiếp. Khi một chuỗi phù hợp với nhiều cách diễn giải, engine phải quyết định cách nào được ưu tiên và khi nào cần quay lui để thử lựa chọn khác.

Vì vậy, hai biểu thức có vẻ tương đương về tập chuỗi được chấp nhận vẫn có thể trả về **đoạn khớp khác nhau**, **nhóm bắt khác nhau** hoặc **thời gian thực thi khác nhau**. Thứ tự nhánh, lượng từ tham lam và chiến lược quay lui là một phần quan trọng của ngữ nghĩa quan sát được của regex.

Bài học dùng cú pháp Java `Pattern` làm ví dụ cụ thể. Nhiều engine kiểu Perl cũng dùng chiến lược ưu tiên nhánh từ trái sang phải (*leftmost-first*), nhưng không phải mọi engine regex đều giống nhau. Một số engine theo chuẩn POSIX chọn kết quả dài nhất tại vị trí bắt đầu sớm nhất (*leftmost-longest*). Khi chuyển biểu thức giữa các ngôn ngữ hoặc công cụ, cần kiểm tra hợp đồng của engine đích.

## 1. Một mẫu có thể có nhiều cách khớp

Xét chuỗi `catalog` và mẫu:

```regex
cat|catalog
```

Dấu `|` biểu thị lựa chọn: khớp `cat` hoặc `catalog`. Trong Java, khi dùng `find()`, engine tìm vị trí bắt đầu sớm nhất; tại cùng vị trí, nó thử nhánh bên trái trước. Vì `cat` đã khớp, kết quả tìm được là `cat`, dù nhánh `catalog` cũng có thể khớp dài hơn.

```java
Pattern pattern = Pattern.compile("cat|catalog");
Matcher matcher = pattern.matcher("catalog");

if (matcher.find()) {
    System.out.println(matcher.group()); // cat
}
```

Nếu đổi thứ tự nhánh:

```regex
catalog|cat
```

thì `find()` trả về `catalog`. Tập chuỗi mà hai biểu thức có thể nhận diện có thể giống nhau trong nhiều ngữ cảnh, nhưng đoạn khớp mà ứng dụng nhận được đã thay đổi.

Đây là lý do thứ tự lựa chọn quan trọng trong bộ tách token, bộ phân tích log, định tuyến cú pháp và các mẫu nhận diện có tiền tố chung.

## 2. Leftmost-first và thứ tự các nhánh thay thế

Trong engine Java, toán tử thay thế `|` có ưu tiên thử nhánh từ trái sang phải tại vị trí đang xét. Engine chọn nhánh đầu tiên cho phép toàn bộ phần mẫu còn lại hoàn thành theo yêu cầu của thao tác match.

Điểm cuối rất quan trọng: engine có thể quay lui khỏi một nhánh nếu phần còn lại của mẫu không khớp. Ví dụ:

```java
Pattern pattern = Pattern.compile("cat|catalog");
Matcher matcher = pattern.matcher("catalog");

System.out.println(matcher.find());   // true
System.out.println(matcher.group());  // cat

System.out.println(pattern.matcher("catalog").matches()); // true
```

`find()` chấp nhận một đoạn con nên nhánh `cat` đã đủ để tạo kết quả. `matches()` yêu cầu toàn bộ vùng đầu vào phải khớp. Nhánh `cat` để lại `alog`, nên không hoàn thành được yêu cầu; engine thử nhánh tiếp theo `catalog` và thành công.

Có thể hình dung chiến lược ưu tiên nhánh như sau:

```mermaid
flowchart TD
    A[Đến vị trí bắt đầu] --> B[Thử nhánh trái]
    B --> C{Phần còn lại của mẫu khớp?}
    C -->|Có| D[Chấp nhận kết quả theo nhánh này]
    C -->|Không| E[Quay lui và thử nhánh kế tiếp]
    E --> F{Còn nhánh khác?}
    F -->|Có| B
    F -->|Không| G[Thử vị trí bắt đầu tiếp theo hoặc thất bại]
```

Sơ đồ mô tả khái quát hành vi backtracking của engine kiểu Java; chi tiết tối ưu nội bộ có thể khác, nhưng kết quả phải tuân theo hợp đồng so khớp.

### 2.1. Đặt nhánh cụ thể trước nhánh tổng quát

Khi một nhánh là tiền tố của nhánh khác, thường nên đặt nhánh cụ thể hoặc dài hơn trước nếu ứng dụng muốn nhận token dài nhất:

```regex
==|=|!=|<=|<|>=|>
```

Ví dụ, nếu đặt `=` trước `==`, `find()` trên chuỗi `==` có thể chỉ nhận token `=` đầu tiên. Đặt `==` trước `=` thể hiện rõ ưu tiên toán tử hai ký tự.

Tuy nhiên, “nhánh dài hơn trước” là quy tắc thiết kế phổ biến, không phải luật bắt buộc cho mọi regex. Nếu ngữ nghĩa nghiệp vụ muốn ưu tiên một nhánh ngắn hơn, hãy viết đúng thứ tự đó và kiểm thử kết quả.

### 2.2. Ưu tiên nhánh khác với chọn kết quả dài nhất

Trong Java, thứ tự nhánh là một phần của ưu tiên so khớp. Engine không mặc định so sánh tất cả nhánh rồi chọn nhánh tạo ra chuỗi dài nhất. Với `find()`, nhánh đầu tiên thành công tại vị trí bắt đầu sớm nhất có thể quyết định kết quả.

Một số engine POSIX áp dụng quy tắc leftmost-longest: chọn vị trí bắt đầu sớm nhất, sau đó chọn kết quả dài nhất tại vị trí đó theo quy tắc chuẩn. Vì vậy, cùng một regex có thể tạo đoạn khớp khác nhau giữa Java/Perl-like engine và POSIX engine.

## 3. matches(), lookingAt() và find() thay đổi phạm vi so khớp

Thứ tự lựa chọn còn phụ thuộc thao tác mà ứng dụng gọi trên `Matcher`.

| Phương thức | Yêu cầu | Ví dụ ý nghĩa |
|---|---|---|
| `matches()` | Toàn bộ vùng đầu vào phải khớp | Xác thực toàn bộ chuỗi mã bưu chính |
| `lookingAt()` | Khớp bắt đầu từ đầu vùng, không cần dùng hết chuỗi | Đọc token ở đầu chuỗi |
| `find()` | Tìm đoạn khớp tiếp theo ở bất kỳ vị trí nào | Tìm email hoặc mã trong văn bản |

Ví dụ:

```java
Pattern pattern = Pattern.compile("cat|catalog");

Matcher a = pattern.matcher("catalog");
System.out.println(a.matches());   // true: toàn chuỗi khớp qua nhánh catalog

Matcher b = pattern.matcher("catalog");
System.out.println(b.lookingAt()); // true: nhánh cat khớp từ đầu
System.out.println(b.group());     // cat

Matcher c = pattern.matcher("my catalog");
System.out.println(c.find());      // true
System.out.println(c.group());     // cat
```

Nếu cần xác thực toàn bộ đầu vào, dùng `matches()` hoặc neo mẫu bằng `^` và `$` theo ngữ cảnh phù hợp. Nếu dùng `find()` để trích token hoặc đoạn con, hãy thiết kế thứ tự nhánh và ranh giới token có chủ đích.

## 4. Lượng từ tham lam: ưu tiên lấy nhiều nhất có thể

Các lượng từ thông dụng trong Java regex mặc định là tham lam (*greedy*):

| Lượng từ | Ý nghĩa |
|---|---|
| `X?` | Không hoặc một lần X |
| `X*` | Không hoặc nhiều lần X |
| `X+` | Một hoặc nhiều lần X |
| `X{m,n}` | Từ m đến n lần X |

Lượng từ tham lam thử lấy số lần lặp lớn nhất có thể trước, sau đó engine có thể quay lui nếu phần còn lại của mẫu không khớp.

Ví dụ với chuỗi:

```text
BEGIN one END two END
```

Mẫu:

```regex
BEGIN.*END
```

`.*` tham lam. Nó có thể nuốt đến `END` cuối cùng, nên đoạn khớp là:

```text
BEGIN one END two END
```

Điều này hữu ích nếu muốn lấy vùng từ `BEGIN` đầu đến `END` cuối, nhưng thường không đúng nếu mỗi cặp `BEGIN ... END` là một bản ghi độc lập.

### 4.1. Greedy vẫn có thể quay lui

“Tham lam” không có nghĩa là lượng từ chiếm phần tử đã lấy và không nhường lại. Ví dụ:

```java
Matcher matcher = Pattern.compile("a*a").matcher("aaa");
System.out.println(matcher.find());  // true
System.out.println(matcher.group()); // aaa
```

`a*` ban đầu có thể lấy cả ba ký tự `a`. Nhưng mẫu còn một `a` ở cuối, nên engine lùi lại để nhường một ký tự cho phần còn lại. Kết quả cuối cùng vẫn là toàn bộ `aaa`.

Greedy mô tả thứ tự thử lựa chọn, không phải một cam kết rằng phần tử đã tiêu thụ không thể được trả lại.

## 5. Lượng từ lười: ưu tiên lấy ít nhất có thể

Thêm `?` sau một lượng từ greedy tạo lượng từ lười (*reluctant* hoặc *lazy*):

| Greedy | Reluctant |
|---|---|
| `X?` | `X??` |
| `X*` | `X*?` |
| `X+` | `X+?` |
| `X{m,n}` | `X{m,n}?` |

Lượng từ lười thử số lần lặp nhỏ nhất trước, rồi tăng dần nếu phần còn lại của mẫu chưa khớp.

Với chuỗi:

```text
BEGIN one END two END
```

mẫu:

```regex
BEGIN.*?END
```

sẽ dừng ở `END` đầu tiên có thể hoàn thành mẫu. Kết quả:

```text
BEGIN one END
```

Lazy hữu ích khi cần lấy đoạn ngắn nhất thỏa điều kiện kết thúc. Nhưng nó không tự hiểu cấu trúc lồng nhau. Ví dụ HTML/XML có thẻ lồng nhau không thể được phân tích đúng chỉ bằng cách thay `.*` thành `.*?`; cần parser hiểu cấu trúc hoặc mẫu được giới hạn theo một định dạng rất cụ thể.

### 5.1. Lazy không có nghĩa là nhanh hơn

Lượng từ lazy chỉ thay đổi thứ tự thử số lần lặp. Engine vẫn có thể phải thử nhiều lựa chọn và quay lui. Trong một số mẫu, lazy có thể tìm kết quả sớm hơn; trong mẫu khác, nó có thể phải mở rộng từng bước và tốn chi phí tương tự hoặc lớn hơn.

Hãy chọn greedy hay lazy theo ngữ nghĩa đoạn cần trích, sau đó đo hiệu năng trên dữ liệu thực tế.

## 6. Lượng từ chiếm hữu và nhóm nguyên tử

Java regex hỗ trợ lượng từ chiếm hữu (*possessive quantifiers*):

| Greedy | Possessive |
|---|---|
| `X?` | `X?+` |
| `X*` | `X*+` |
| `X+` | `X++` |
| `X{m,n}` | `X{m,n}+` |

Lượng từ chiếm hữu lấy nhiều nhất có thể nhưng không cho phép engine quay lui để trả lại phần đã tiêu thụ. Ví dụ:

```java
System.out.println(Pattern.matches("a*a", "aaa"));  // true
System.out.println(Pattern.matches("a*+a", "aaa")); // false
```

Với `a*a`, engine có thể trả lại một ký tự `a` để phần `a` cuối cùng khớp. Với `a*+a`, `a*+` chiếm cả ba ký tự và không nhường lại, nên phần `a` cuối không còn ký tự nào để khớp.

Java cũng hỗ trợ nhóm nguyên tử (*atomic group*) `(?>X)`. Khi engine đã thoát khỏi nhóm nguyên tử bằng một kết quả khớp, nó không quay lui vào bên trong nhóm đó:

```regex
(?>a*)a
```

Mẫu này có hành vi tương tự ví dụ chiếm hữu: nhóm nguyên tử lấy các ký tự `a` và không nhường lại cho ký tự `a` phía sau.

Possessive và atomic group có thể giảm không gian backtracking, nhưng cũng có thể làm mẫu không còn khớp với đầu vào trước đây. Chỉ dùng khi việc không quay lui phản ánh đúng ngữ nghĩa mong muốn.

## 7. Thứ tự nhánh và nhóm bắt ảnh hưởng dữ liệu trích xuất

Không chỉ đoạn khớp tổng thể thay đổi; các nhóm bắt (*capturing groups*) cũng có thể nhận giá trị khác nhau tùy nhánh được chọn.

Ví dụ:

```java
Matcher first = Pattern.compile("(a|ab)(b?)").matcher("ab");
if (first.matches()) {
    System.out.println(first.group(1)); // a
    System.out.println(first.group(2)); // b
}

Matcher second = Pattern.compile("(ab|a)(b?)").matcher("ab");
if (second.matches()) {
    System.out.println(second.group(1)); // ab
    System.out.println(second.group(2)); // chuỗi rỗng
}
```

Ở biểu thức đầu, nhánh `a` được thử trước; phần `(b?)` nhận `b`. Ở biểu thức thứ hai, nhánh `ab` được thử trước nên nhóm thứ nhất nhận cả `ab`, nhóm thứ hai khớp chuỗi rỗng. Cả hai biểu thức đều khớp toàn bộ chuỗi, nhưng dữ liệu trong các nhóm khác nhau.

Nếu ứng dụng dùng `group(1)`, `group(2)` để tạo đối tượng hoặc lưu dữ liệu, thứ tự nhánh là một phần của hợp đồng đầu ra. Khi sửa regex, cần kiểm thử cả `group()` lẫn các nhóm con, không chỉ kiểm tra `matches()` trả về true.

## 8. Thứ tự lựa chọn trong bộ tách token

Một lexer hoặc bộ tách token thường cần chọn token hợp lệ tại vị trí hiện tại. Nếu toán tử có tiền tố chung, thứ tự nhánh có thể quyết định token được nhận.

Giả sử ngôn ngữ có các toán tử `=`, `==`, `<`, `<=`:

```regex
==|=|<=|<
```

Đặt toán tử hai ký tự trước toán tử một ký tự để ưu tiên token dài hơn tại cùng vị trí. Nếu dùng:

```regex
=|==|<|<=
```

thì khi tìm trong chuỗi `==`, nhánh `=` có thể được chấp nhận trước, làm bộ tách token phát ra hai token `=` thay vì một token `==`.

Tuy nhiên, một lexer hoàn chỉnh còn cần:

- Neo so khớp tại vị trí đầu vào hiện tại, tránh bỏ qua ký tự không hợp lệ.
- Quy tắc ưu tiên giữa các loại token khi cùng khớp.
- Quy tắc bỏ qua khoảng trắng và comment.
- Xử lý lỗi khi không nhánh nào khớp.
- Cập nhật vị trí đầu vào sau mỗi token để bảo đảm tiến triển.

Không nên dùng `find()` một cách tùy tiện cho lexer nếu yêu cầu là mọi ký tự đều phải thuộc một token; `find()` có thể bỏ qua đoạn không khớp giữa hai kết quả.

## 9. Backtracking và nguy cơ bùng nổ thời gian

Engine backtracking có thể thử nhiều cách phân chia chuỗi cho các nhóm và lượng từ. Nếu mẫu có nhiều lựa chọn chồng lấn, số đường thử có thể tăng rất nhanh khi đầu vào dài và gần khớp nhưng cuối cùng thất bại.

Ví dụ mẫu:

```regex
(a+)+$
```

Với chuỗi gồm nhiều ký tự `a` rồi đến một ký tự khác, engine backtracking có thể thử nhiều cách chia chuỗi `a` thành các nhóm con trước khi kết luận không khớp. Đây là dạng nguy cơ **catastrophic backtracking** và có thể dẫn đến ReDoS (*Regular Expression Denial of Service*) nếu đầu vào không tin cậy.

### 9.1. Giảm sự mơ hồ trong mẫu

Một số nguyên tắc giảm nguy cơ:

- Tránh lặp nhóm có nhiều cách khớp chồng lấn như `(a+)+` nếu có thể viết tương đương đơn giản hơn.
- Dùng lớp ký tự giới hạn rõ dữ liệu, chẳng hạn `[^,]*` để đọc đến dấu phẩy thay vì `.*`.
- Neo mẫu khi cần xác thực toàn chuỗi, để engine không phải thử mọi vị trí bắt đầu.
- Hạn chế độ dài đầu vào và số lượng phép thử trên dữ liệu không tin cậy.
- Dùng possessive quantifier hoặc atomic group chỉ khi có thể chứng minh không cần backtracking bên trong phần đó.
- Kiểm thử với chuỗi dài gần khớp và chuỗi gây thất bại ở cuối mẫu.

### 9.2. Ví dụ giới hạn vùng khớp

Nếu định dạng bản ghi là `key=value` và giá trị không được chứa dấu `;`, mẫu:

```regex
([^=;]+)=([^;]*)
```

diễn đạt ranh giới rõ hơn:

- Nhóm đầu nhận khóa, không chứa `=` hoặc `;`.
- Dấu `=` phân cách khóa và giá trị.
- Nhóm sau nhận đến trước dấu `;` hoặc hết vùng đầu vào.

Mẫu này ít mơ hồ hơn việc dùng `.*=.*` cho mọi trường hợp. Nếu dữ liệu có escape, dấu phân cách lồng hoặc cú pháp phức tạp hơn, nên định nghĩa grammar và parser phù hợp thay vì tiếp tục mở rộng một regex lớn.

## 10. Thứ tự lựa chọn không thay thế việc xác định ranh giới

Một lỗi thường gặp là cố sửa mọi vấn đề bằng cách đổi thứ tự nhánh hoặc chuyển greedy sang lazy. Nhưng nếu mẫu không mô tả rõ ranh giới token, engine vẫn có nhiều cách khớp.

Ví dụ, nếu muốn lấy từng trường CSV đơn giản, `.*?` không giải quyết đầy đủ dấu phẩy nằm trong dấu nháy hoặc dấu nháy escape. CSV có quy tắc trích dẫn và escape; nên dùng parser CSV đã được kiểm chứng. Tương tự, regex đơn giản không phù hợp để phân tích cú pháp lồng nhau tùy ý như biểu thức ngoặc cân bằng hoặc cấu trúc XML/HTML tổng quát.

Thứ tự nhánh và lượng từ chỉ quyết định cách engine ưu tiên trong grammar đã viết. Chúng không bổ sung các quy tắc cấu trúc mà grammar chưa mô tả.

## 11. Kiểm thử hành vi lựa chọn

Khi viết hoặc thay đổi regex, nên kiểm tra các lớp trường hợp sau:

| Nhóm kiểm thử | Ví dụ | Điều cần xác minh |
|---|---|---|
| Nhánh có tiền tố chung | `cat`, `catalog` | Nhánh nào được ưu tiên và đoạn khớp nào được trả về |
| Nhánh đầu thất bại ở phần sau | `matches()` với `cat|catalog` trên `catalog` | Engine có thử nhánh tiếp theo khi cần không |
| Greedy | `BEGIN.*END` | Có lấy đến dấu kết thúc cuối cùng không |
| Lazy | `BEGIN.*?END` | Có dừng ở dấu kết thúc sớm nhất có thể không |
| Possessive | `a*+a` trên `aaa` | Engine có từ chối quay lui như dự kiến không |
| Nhóm bắt | `(a|ab)(b?)` | Các group có chứa đúng thành phần nghiệp vụ không |
| Không khớp | Chuỗi thiếu dấu kết thúc | Mẫu thất bại đúng cách và không trả kết quả một phần ngoài ý muốn |
| Đầu vào dài | Chuỗi dài gần khớp | Thời gian thực thi có tăng bất thường không |
| Unicode và ký tự đặc biệt | Dữ liệu nhiều ngôn ngữ, dấu câu | Lớp ký tự và flag có đáp ứng yêu cầu không |

Ví dụ kiểm thử trực tiếp bằng JUnit:

```java
@Test
void alternativesPreferTheLeftBranchForFind() {
    Matcher matcher = Pattern.compile("cat|catalog")
        .matcher("catalog");

    assertTrue(matcher.find());
    assertEquals("cat", matcher.group());
}

@Test
void greedyAndReluctantQuantifiersSelectDifferentRanges() {
    String input = "BEGIN one END two END";

    Matcher greedy = Pattern.compile("BEGIN.*END").matcher(input);
    Matcher reluctant = Pattern.compile("BEGIN.*?END").matcher(input);

    assertTrue(greedy.find());
    assertTrue(reluctant.find());
    assertEquals("BEGIN one END two END", greedy.group());
    assertEquals("BEGIN one END", reluctant.group());
}
```

Kiểm thử nên tập trung vào kết quả quan sát được: có khớp hay không, đoạn nào được chọn, các nhóm có giá trị gì và thời gian chạy trên đầu vào biên. Đừng chỉ kiểm tra một chuỗi ví dụ thành công.

## 12. Ghép dữ liệu người dùng vào regex an toàn

Nếu cần tìm một chuỗi literal do người dùng nhập, không nên nối chuỗi đó trực tiếp vào regex như một đoạn cú pháp. Ví dụ, dấu `.` trong regex có nghĩa là khớp một ký tự bất kỳ; nếu người dùng nhập `a.b`, mẫu được ghép có thể khớp `axb` ngoài ý muốn.

Trong Java, dùng `Pattern.quote` để biến dữ liệu thành đoạn literal:

```java
String userText = "price (net) + tax";
Pattern pattern = Pattern.compile(Pattern.quote(userText));

boolean found = pattern.matcher(document).find();
```

`Pattern.quote` giúp ký tự đặc biệt trong đầu vào được hiểu như ký tự thường. Nếu cần cho phép một phần cú pháp regex do người dùng lựa chọn, hãy thiết kế một grammar hoặc danh sách tính năng được phép thay vì ghép tùy ý mọi fragment.

## 13. Chọn chiến lược theo yêu cầu

| Yêu cầu | Cách tiếp cận |
|---|---|
| Muốn ưu tiên một token cụ thể trong nhiều nhánh | Đặt nhánh ưu tiên trước và kiểm thử bằng `find()`/`lookingAt()` |
| Muốn token dài nhất tại cùng vị trí trong Java | Đặt nhánh dài/cụ thể trước hoặc tự xây dựng chiến lược longest-match |
| Muốn lấy đến dấu phân cách đầu tiên | Dùng lượng từ lazy hoặc tốt hơn là lớp ký tự loại trừ dấu phân cách |
| Muốn lấy đến dấu phân cách cuối cùng | Greedy có thể phù hợp, nhưng cần xác định rõ vùng đầu vào |
| Muốn không cho engine trả lại phần đã khớp | Dùng possessive quantifier hoặc atomic group nếu đúng ngữ nghĩa |
| Muốn xác thực toàn bộ đầu vào | Dùng `matches()` hoặc neo toàn mẫu phù hợp |
| Muốn tìm đoạn con trong văn bản | Dùng `find()` và định nghĩa rõ ranh giới |
| Muốn trích cấu trúc lồng nhau hoặc định dạng phức tạp | Dùng parser chuyên dụng thay vì mở rộng regex thiếu kiểm soát |
| Muốn dùng đầu vào như văn bản literal | Dùng `Pattern.quote` |

## 14. Checklist thiết kế mẫu so khớp

1. Ứng dụng cần xác thực toàn chuỗi, khớp từ đầu hay tìm một đoạn con?
2. Nguồn dữ liệu có thể khớp nhiều nhánh tại cùng vị trí không?
3. Engine dùng leftmost-first hay leftmost-longest?
4. Thứ tự các nhánh có phản ánh đúng ưu tiên token không?
5. Lượng từ nên greedy, reluctant hay possessive theo ý nghĩa đoạn cần lấy?
6. Mẫu có cần backtracking để hoàn thành phần còn lại không?
7. Nhóm bắt có trả đúng các trường dữ liệu mà ứng dụng cần không?
8. Có thể giới hạn lớp ký tự và ranh giới thay cho `.*` không?
9. Đầu vào dài hoặc gần khớp có gây backtracking quá mức không?
10. Dữ liệu người dùng có được quote khi cần tìm literal không?
11. Đã kiểm thử nhánh trùng tiền tố, chuỗi không khớp, group, Unicode và hiệu năng chưa?

Thứ tự lựa chọn và tính tham lam không chỉ là chi tiết cú pháp. Chúng quyết định engine ưu tiên cách khớp nào, có quay lui hay không và dữ liệu nào được trả về cho ứng dụng. Khi hiểu rõ hợp đồng của engine, đặt thứ tự nhánh có chủ đích, chọn lượng từ đúng và kiểm thử các trường hợp mơ hồ, ta có thể xây dựng mẫu so khớp dễ dự đoán, an toàn và phù hợp với mục tiêu khai báo.
