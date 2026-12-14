# Từ ký tự đến token và vai trò của lexer

Trong phân tích tĩnh Java, công cụ không thể suy luận trực tiếp từ một chuỗi ký tự hỗn hợp gồm chữ cái, dấu ngoặc, khoảng trắng và dấu câu. Với mã nguồn `.java`, bước đầu tiên thường là **phân tích từ vựng** (*lexical analysis*): một thành phần gọi là **lexer** (hay *scanner*) nhận các ký tự đầu vào và nhóm chúng thành các **token** có ý nghĩa đối với ngôn ngữ lập trình.

Bài học thuộc chương **Biểu diễn chương trình** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Nắm được lexer giúp hiểu nền tảng của các bước tiếp theo: parser dựng cấu trúc cú pháp, phân tích ngữ nghĩa xác định tên và kiểu, rồi các kỹ thuật luồng điều khiển, luồng dữ liệu và diễn giải trừu tượng hỗ trợ những luật phát hiện lỗi và rủi ro bảo mật. Token cũng giúp công cụ xác định vị trí của cảnh báo trong IDE, build và CI.

## 1. Lexer đứng ở đâu trong chuỗi phân tích?

~~~mermaid
flowchart TD
    A["Tệp mã nguồn Java: chuỗi ký tự"] --> B["Xử lý đầu vào và quy tắc ký tự của Java"]
    B --> C["Lexer: nhận diện token"]
    C --> D["Dãy token + vị trí nguồn"]
    D --> E["Parser: phân tích cú pháp"]
    E --> F["AST và cấu trúc chương trình"]
    F --> G["Phân giải tên, kiểu, luồng điều khiển/dữ liệu"]
    G --> H["Luật phân tích tĩnh"]
    H --> I["Finding / cảnh báo chẩn đoán"]
~~~

Ví dụ:

~~~java
int score = 75;
if (score >= 60) {
    System.out.println("PASS");
}
~~~

Con người đọc đoạn mã và hiểu rằng biến `score` được gán `75`, sau đó chương trình kiểm tra điểm. Lexer thực hiện nhiệm vụ hẹp hơn: xác định `int` là từ khóa, `score` là định danh, `=` là toán tử, `75` là literal số nguyên, `;` là dấu phân tách, v.v. Nó chưa quyết định điều kiện `score >= 60` đúng hay sai.

**Phân biệt bốn khái niệm:**

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Ký tự** (*character*) | Đơn vị đầu vào dùng để tạo văn bản mã nguồn | `i`, `n`, `t`, khoảng trắng, `>` |
| **Lexeme** | Đoạn ký tự cụ thể khớp với mẫu từ vựng | `score`, `>=`, `75` |
| **Token** | Đơn vị đã phân loại để parser xử lý; thường mang loại, lexeme và vị trí | `IDENTIFIER("score")` |
| **AST** (*abstract syntax tree*) | Cấu trúc biểu diễn cú pháp sau khi parser kết hợp token | Nút so sánh `>=` với hai toán hạng `score` và `60` |

Trong tài liệu và API của các compiler, đôi khi từ "token" được dùng để chỉ riêng loại token, còn đối tượng token bao gồm cả loại và thông tin bổ sung. Khi đọc tài liệu công cụ, cần phân biệt **loại** token (`IDENTIFIER`) với **văn bản cụ thể** của nó (`score`).

## 2. Đi từng ký tự để tạo dãy token

Dùng riêng dòng đầu tiên:

~~~java
int score = 75;
~~~

Các ký tự của dòng được chia thành các lexeme theo thứ tự:

~~~text
i n t _ s c o r e _ = _ 7 5 ;
|___|   |_______|   |   |___| |
 int      score     =     75  ;
~~~

Dấu `_` trong sơ đồ chỉ **một khoảng trắng** để dễ nhìn, không phải ký tự có trong mã Java.

Kết quả minh họa:

| Thứ tự | Lexeme | Loại token | Vị trí bắt đầu (dòng:cột) |
| ---: | --- | --- | --- |
| 1 | `int` | KEYWORD | 1:1 |
| 2 | `score` | IDENTIFIER | 1:5 |
| 3 | `=` | OPERATOR | 1:11 |
| 4 | `75` | INTEGER_LITERAL | 1:13 |
| 5 | `;` | SEPARATOR | 1:15 |

Các vị trí trên dùng cách đếm dòng và cột **bắt đầu từ 1**; quy ước của một API cụ thể có thể bắt đầu từ 0. Khoảng trắng giữa những lexeme không xuất hiện trong dãy token thông thường, nhưng vẫn ảnh hưởng đến vị trí.

Một đối tượng token giả định có thể được biểu diễn như sau:

~~~json
{
  "kind": "IDENTIFIER",
  "lexeme": "score",
  "line": 1,
  "column": 5,
  "startOffset": 4
}
~~~

Đây là **định dạng minh họa**, không phải cấu trúc chuẩn của Java. `startOffset` ở đây bắt đầu từ `0`. Công cụ thực tế có thể thêm vị trí kết thúc, tên tệp, giá trị literal đã giải mã hoặc chỉ số trong bộ đệm nguồn.

### Bước quét trên dòng có điều kiện

Với:

~~~java
if (score >= 60) {
~~~

Một lexer điển hình lần lượt nhận:

~~~text
KEYWORD(if)
SEPARATOR(()
IDENTIFIER(score)
OPERATOR(>=)
INTEGER_LITERAL(60)
SEPARATOR())
SEPARATOR({)
~~~

Điểm cần quan sát là hai ký tự `>` và `=` trở thành **một token toán tử** `>=`. Nếu lexer tách chúng thành hai token `>` và `=` trong ngữ cảnh này, parser sẽ thấy một cấu trúc khác và có thể báo sai cú pháp.

Đến dòng:

~~~java
System.out.println("PASS");
~~~

Dãy token là:

~~~text
IDENTIFIER(System), SEPARATOR(.), IDENTIFIER(out),
SEPARATOR(.), IDENTIFIER(println), SEPARATOR((),
STRING_LITERAL("PASS"), SEPARATOR()), SEPARATOR(;)
~~~

Lexer chưa biết `System` có phải tên lớp, `out` có phải trường hay `println` có phải phương thức. Đó là công việc của parser và phân giải tên/kiểu. Nó chỉ cung cấp đủ thông tin để những bước sau xây dựng biểu thức truy cập thành phần và lời gọi.

## 3. Các nhóm token thường gặp trong Java

| Nhóm | Ví dụ | Lưu ý |
| --- | --- | --- |
| **Từ khóa** (*keywords*) | `class`, `if`, `else`, `return`, `int`, `new` | Mang vai trò cú pháp do ngôn ngữ quy định. |
| **Định danh** (*identifiers*) | `score`, `count`, `calculateTotal` | Tên lập trình viên đặt cho biến, kiểu, phương thức, gói, v.v. |
| **Literal số** | `75`, `0xFF`, `3.14`, `2.5e-3` | Quy tắc định dạng, dấu phân cách và hậu tố phụ thuộc loại số. |
| **Literal ký tự/chuỗi** | `'A'`, `"PASS"`, `"hello\nworld"` | Cả literal thường được nhận diện như một đơn vị. |
| **Literal khác** | `true`, `false`, `null` | Trong phân loại từ vựng của Java, đây là literal, không phải từ khóa thường. |
| **Toán tử** | `+`, `-`, `=`, `==`, `>=`, `&&`, `->` | Nhiều toán tử gồm nhiều ký tự. |
| **Dấu phân tách** | `(`, `)`, `{`, `}`, `;`, `,`, `.`, `[`, `]` | Giúp xác định ranh giới danh sách, khối và biểu thức. |

**Khoảng trắng và comment** thường không được chuyển thành token cú pháp cho parser. Tuy vậy, lexer hoặc lớp công cụ hỗ trợ IDE có thể **giữ lại** chúng dưới dạng *trivia*, token ẩn hoặc phần dữ liệu kèm theo để phục vụ định dạng mã, kiểm tra comment, refactor và bảo toàn văn bản nguồn.

Lưu ý về phiên bản Java: một số từ như `var` và `record` có vai trò hạn chế hoặc phụ thuộc ngữ cảnh và phiên bản ngôn ngữ. Vì thế, bộ phân tích không thể luôn gán ý nghĩa cú pháp hoàn chỉnh chỉ bằng một quy tắc "chuỗi này là từ khóa"; parser và chế độ ngôn ngữ còn phải tham gia quyết định.

## 4. Lexer nhận diện ranh giới token như thế nào?

Một lexer thực tế thường dùng các quy tắc tương đương **mẫu từ vựng**, máy trạng thái hoặc bảng chuyển trạng thái. Khi quét từ trái sang phải, nó xem ký tự hiện tại có thể bắt đầu loại token nào, tiếp tục đọc cho đến ranh giới phù hợp, rồi chuyển sang token tiếp theo.

Một thuật toán khái niệm:

~~~text
Trong khi chưa hết nguồn:
    nếu là khoảng trắng:
        bỏ qua hoặc lưu như trivia, cập nhật vị trí
    ngược lại nếu bắt đầu comment:
        đọc trọn comment theo quy tắc của ngôn ngữ
    ngược lại nếu bắt đầu literal chuỗi/ký tự:
        đọc đến dấu kết thúc hợp lệ, xử lý escape
    ngược lại nếu bắt đầu định danh:
        đọc hết các ký tự định danh hợp lệ
        phân loại thành keyword / identifier / dạng hạn chế
    ngược lại nếu bắt đầu literal số:
        đọc literal số theo ngữ pháp từ vựng
    ngược lại nếu bắt đầu toán tử hoặc dấu phân tách:
        nhận diện token phù hợp, ưu tiên chuỗi hợp lệ dài nhất
    ngược lại:
        báo lỗi từ vựng hoặc tạo token lỗi để phục hồi
~~~

Đoạn trên là **pseudocode để học**, không phải lexer Java đầy đủ. Chẳng hạn, quy tắc literal số trong Java có nhiều trường hợp: thập phân, thập lục phân, nhị phân, dấu gạch dưới, phần mũ và hậu tố kiểu; việc phân loại `.` còn phụ thuộc ký tự tiếp theo.

### Nguyên tắc khớp dài nhất (*maximal munch*)

Nhiều lexer ưu tiên **token hợp lệ dài nhất** bắt đầu từ vị trí đang quét. Ví dụ:

~~~java
boolean ok = total >= 10 && enabled;
~~~

Các đoạn `>=` và `&&` được nhận diện tương ứng là một toán tử mỗi đoạn, thay vì `>` rồi `=`, hoặc `&` rồi `&`.

Không được hiểu "dài nhất" là gộp mọi ký tự kề nhau thành một token. Với `total >= 10`, khoảng trắng và tính hợp lệ của từng mẫu phân ranh giới các lexeme. Nếu hai kiểu token khớp cùng độ dài, lexer cần quy tắc ưu tiên hoặc cách xử lý theo ngữ cảnh.

Trong ngữ pháp Java hiện đại, các chuỗi như `>>` có thể xuất hiện trong cú pháp tham số kiểu lồng nhau, còn toán tử dịch bit cũng sử dụng `>>`. Trình phân tích phải xử lý sự tương tác giữa cách quét và ngữ cảnh cú pháp; đừng suy từ việc nhìn thấy hai dấu `>` trong văn bản rằng chắc chắn đang có phép dịch bit.

### Phải nhận diện chuỗi trước khi nhầm nội dung với comment

Ví dụ:

~~~java
String url = "https://example.com/a//b";
String marker = "/* not a comment */";
// Dòng này mới thực sự là comment.
int count = 1; /* Đây cũng là comment. */
~~~

Hai chuỗi `"https://example.com/a//b"` và `"/* not a comment */"` đều là **literal chuỗi hoàn chỉnh**. Các dấu `//` hay `/*` bên trong chuỗi không mở comment. Ngược lại, phần sau `//` ở dòng comment và phần nằm giữa `/* ... */` thực sự là nội dung comment nên không trở thành câu lệnh, toán tử hoặc định danh cho parser.

Đây là lý do việc đơn giản dùng biểu thức chính quy để xóa tất cả đoạn bắt đầu bằng `//` thường làm hỏng nguồn: chương trình có thể chứa dấu ấy trong literal. Lexer phải theo dõi trạng thái: đang ở code, chuỗi, ký tự hay comment.

### Dấu nháy và escape

Trong Java:

~~~java
String text = "He said: \"Hello\"";
char newline = '\n';
~~~

Lexer cần biết `\"` là dấu nháy **được escape**, không kết thúc chuỗi, và `'\n'` là một literal ký tự. Tùy triển khai, token có thể lưu lexeme nguyên gốc (`"He said: \"Hello\""`) và/hoặc giá trị đã giải mã. Parser không nên nhầm một dấu `;` bên trong literal với dấu kết thúc câu lệnh.

Các tính năng như *text block* (chuỗi nhiều dòng) cần quy tắc từ vựng tương ứng với phiên bản Java đang cấu hình.

### Unicode và ký tự hợp lệ

Java cho phép nhiều ký tự Unicode trong định danh, ví dụ:

~~~java
int sốLượng = 3;
~~~

Vì vậy lexer Java không thể chỉ coi `a-z` và `A-Z` là tập chữ hợp lệ. Ngoài ra, Java có bước xử lý **Unicode escape** ở giai đoạn đọc đầu vào trước khi nhận diện token. Chẳng hạn, ký tự `i` có thể được viết bằng escape `\u0069` trong tệp nguồn và được xử lý theo quy tắc ngôn ngữ. Điều này khác với escape `\n` bên trong literal chuỗi. Muốn xây dựng bộ phân tích Java đúng chuẩn cần tuân theo thứ tự xử lý ký tự và phiên bản đặc tả, không xử lý Unicode như thao tác thay thế văn bản tùy ý.

## 5. Lexer làm gì với lỗi?

Một lỗi từ vựng xảy ra khi không thể tạo token hợp lệ theo các quy tắc đầu vào đang sử dụng. Ví dụ, dòng sau có literal chuỗi chưa đóng:

~~~java
String message = "Hello;
~~~

Một lexer có thể phát hiện không tìm thấy dấu nháy kết thúc hợp lệ và báo lỗi ở vị trí bắt đầu literal hoặc nơi phát hiện vấn đề. Trình biên dịch hay IDE có thể cố gắng **phục hồi lỗi** để vẫn phân tích phần mã tiếp theo; cách báo và vị trí đánh dấu là tùy triển khai.

Không phải cứ Java không biên dịch được là lỗi của lexer. So sánh:

| Đoạn mã | Lexer có thể tạo dãy token? | Nơi phát hiện lỗi chính |
| --- | --- | --- |
| `int count = 1;` | Có | Không có lỗi trong ví dụ. |
| `int count = ;` | Có: `int`, `count`, `=`, `;` | **Parser**: thiếu biểu thức sau `=`. |
| `int count = "one";` | Có | **Phân tích kiểu**: gán chuỗi vào biến `int`. |
| `String s = "hello;` | Không nhận được literal chuỗi hợp lệ | **Lexer**: literal chưa đóng (có thể kéo theo lỗi parser). |
| `String name = null; name.length();` | Có | Có thể là **luật phân tích luồng dữ liệu**: gọi phương thức trên tham chiếu `null`. |

Ranh giới này rất quan trọng khi đọc kết quả công cụ: từ một dòng cảnh báo không thể mặc nhiên kết luận lỗi nằm ở giai đoạn quét token. Cảnh báo `null`, nguy cơ bảo mật hay đường dữ liệu thường cần mô hình sâu hơn rất nhiều.

## 6. Token giúp gì cho phân tích tĩnh và công cụ Java?

Dãy token cung cấp **đầu vào có cấu trúc và vị trí chính xác** cho các thành phần sau:

1. **Parser dựng AST:** kết hợp token `if`, `(`, biểu thức điều kiện, `)` và khối lệnh để tạo nút câu điều kiện; sau đó AST là cơ sở cho luật cú pháp và các mô hình tiếp theo.
2. **Luật hình thức và quy ước mã:** một số kiểm tra liên quan đến dấu ngoặc, cách dùng toán tử, cách viết literal hoặc comment có thể sử dụng trực tiếp token và trivia.
3. **IDE và công cụ phát triển:** syntax highlighting phân biệt nhóm token; điều hướng, đổi tên, sửa nhanh thường cần thêm AST và bảng ký hiệu để tránh đổi nhầm các chuỗi trùng tên.
4. **Cảnh báo có tọa độ nguồn:** vị trí dòng, cột và offset được truyền qua các bước để hiển thị đúng điểm lỗi; nếu công cụ phát hiện lỗi ở mô hình sâu hơn, nó vẫn cần ánh xạ về nguồn.
5. **Phân tích an ninh:** lexer giúp phân biệt mã và literal; sau đó các luật phân tích dữ liệu mới có thể theo dõi đầu vào chưa tin cậy tới sink như câu SQL hoặc lệnh hệ thống.

Ví dụ, với:

~~~java
String sql = "SELECT * FROM users WHERE id = " + requestId;
~~~

Lexer biết các lexeme `String`, `sql`, `=`, literal chuỗi SQL, `+`, `requestId` và `;`. **Chỉ từ token**, nó chưa biết `requestId` có đến từ HTTP hay không và chuỗi kết quả có thực sự truyền vào một API thực thi SQL hay không. Để xác định nguy cơ SQL injection, công cụ cần thêm phân giải tên/kiểu, theo dõi luồng dữ liệu và luật source–sink phù hợp.

Tương tự, phân tích trên **bytecode** Java không thực hiện lexer văn bản nguồn theo cách này. Công cụ đọc cấu trúc nhị phân của `.class` (như constant pool, định nghĩa phương thức và lệnh bytecode) rồi xây dựng các biểu diễn phù hợp. Hai hướng phân tích có thể hội tụ ở việc tạo mô hình luồng điều khiển, luồng dữ liệu và finding, nhưng **đường tiếp nhận đầu vào khác nhau**.

## 7. Những ngộ nhận dễ gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "Token là từng từ được tách bằng khoảng trắng." | Token được nhận diện theo quy tắc ngôn ngữ: `>=` là một token, dấu ngoặc và `;` là token riêng, khoảng trắng có thể chỉ là trivia. |
| "Lexer hiểu logic của điều kiện `if`." | Lexer nhận diện token; parser dựng cấu trúc; các phân tích sau mới có cơ sở suy luận về giá trị và đường thực thi. |
| "Mọi dấu `//` đều bắt đầu comment." | Dấu `//` trong literal chuỗi vẫn là nội dung chuỗi. |
| "Mã có đủ token thì chắc chắn đúng." | Cú pháp, kiểu và ngữ nghĩa còn có thể sai sau khi quét token thành công. |
| "Chỉ cần lexer để phát hiện SQL injection." | Cần chứng cứ về nguồn dữ liệu, lan truyền và điểm dùng nhạy cảm; nhiều vấn đề trải qua nhiều phương thức. |
| "Công cụ phân tích bytecode phải chạy lexer Java trước." | Bộ đọc `.class` xử lý định dạng nhị phân; lexer văn bản dành cho đầu vào mã nguồn. |

## 8. Thực hành đọc token và tự kiểm tra

### Bài tập 1: xác định ranh giới

Cho mã nguồn:

~~~java
int total = price + tax;
boolean eligible = total >= 100;
~~~

**Yêu cầu:** liệt kê token ở dòng thứ hai.

**Đáp án:**

~~~text
KEYWORD(boolean)
IDENTIFIER(eligible)
OPERATOR(=)
IDENTIFIER(total)
OPERATOR(>=)
INTEGER_LITERAL(100)
SEPARATOR(;)
~~~

Giải thích: `>=` là một toán tử dài hai ký tự; `100` là literal số nguyên; các khoảng trắng không đi vào danh sách token cú pháp thông thường.

### Bài tập 2: phân biệt comment và chuỗi

Cho mã nguồn:

~~~java
String raw = "a/*b*/c"; // Giữ nguyên chuỗi đầu vào
~~~

**Hỏi:** `/*b*/` có bị lexer bỏ qua như comment không?

**Đáp án:** Không. Nó nằm bên trong literal `"a/*b*/c"`; chỉ phần sau `//` nằm ngoài chuỗi là comment của dòng.

### Bài tập 3: phân loại lỗi

Cho ba đoạn:

~~~java
int x = ;
int y = "42";
String z = null;
System.out.println(z.length());
~~~

**Hỏi:** các vấn đề lần lượt thuộc lớp nào?

**Đáp án:** (1) `int x = ;` gồm những token hợp lệ nhưng sai cú pháp khi parser chờ biểu thức. (2) `int y = "42";` đúng dạng cú pháp, nhưng sai kiểu. (3) `z.length()` có thể gây `NullPointerException`; đây là vấn đề được công cụ phân tích giá trị/luồng dữ liệu phát hiện, còn lexer chỉ tạo token bình thường.

### Bài tập 4: biết giới hạn của lexer

**Hỏi:** lexer nhận thấy `input` là một `IDENTIFIER` được nối vào chuỗi SQL. Nó đã đủ cơ sở để báo chắc chắn SQL injection chưa?

**Đáp án:** Chưa. Lexer chưa xác định biến `input` trỏ tới khai báo nào, nguồn của giá trị và vị trí chuỗi được thực thi. Đó là thông tin thuộc các bước phân tích sau; một finding chất lượng phải liên kết được bằng chứng tương ứng.

## 9. Ghi nhớ để bước sang mô hình cú pháp

Lexer là lớp chuyển đổi **ký tự → lexeme → token**, quyết định ranh giới và loại từ vựng, đồng thời cung cấp vị trí nguồn phục vụ parser và chẩn đoán. Nó xử lý các chi tiết dễ nhầm như comment, literal, escape, Unicode và toán tử nhiều ký tự. **Parser** sử dụng token để nhận diện cấu trúc; **phân tích ngữ nghĩa và phân tích tĩnh** tiếp tục làm rõ ý nghĩa, trạng thái dữ liệu và nguy cơ.

Khi gặp một cảnh báo Java, hãy tự hỏi: *Công cụ mới chỉ nhận diện mẫu token, đã hiểu cấu trúc AST hay đã chứng minh được một đường luồng dữ liệu?* Câu trả lời giúp đánh giá độ mạnh của bằng chứng, nguy cơ false positive và hành động sửa lỗi phù hợp.
