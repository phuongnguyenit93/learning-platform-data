# Theo dõi vị trí nguồn xuyên các bước chuyển đổi

Một DSL thường đi qua nhiều bước trước khi được thực thi: văn bản nguồn được phân tích thành token, token tạo thành AST, AST được chuẩn hóa và kiểm tra kiểu, sau đó chuyển thành IR, query plan hoặc mã thực thi. Khi có lỗi ở bước cuối, người viết vẫn cần biết lỗi bắt nguồn từ dòng nào trong DSL ban đầu.

Nếu mỗi bước chỉ giữ cấu trúc dữ liệu mà bỏ vị trí nguồn, thông tin sẽ mất dần. Một lỗi type-check có thể chỉ hiện tên node nội bộ; một lỗi SQL do database trả về có thể chỉ có vị trí trong câu SQL được sinh; một lỗi ở biểu thức đã tối ưu có thể không còn tương ứng trực tiếp với một node ban đầu.

Theo dõi vị trí nguồn (source location tracking) là việc giữ quan hệ giữa cấu trúc ở mỗi giai đoạn và đoạn văn bản đã tạo ra nó. Source map mở rộng ý tưởng này để ánh xạ vị trí trong mã hoặc biểu diễn được sinh ra trở lại vị trí nguồn ban đầu. Đây là nền tảng cho diagnostics, editor integration, debug, explain và truy vết lỗi trong một pipeline khai báo.

## 1. Vì sao cần giữ vị trí nguồn?

Giả sử người dùng viết policy:

~~~text
rule free-shipping:
  when order.paymentStatus is PAID
   and order.total >= "five hundred"
  then mark order as eligible
~~~

DSL parser có thể đọc được cấu trúc. Nhưng type checker phát hiện order.total là Money còn chuỗi "five hundred" không phải một giá trị tiền hợp lệ. Thông báo hữu ích cần chỉ đúng literal và biểu thức liên quan trong file policy.

Nếu engine chuyển policy thành SQL rồi database báo lỗi tại vị trí ký tự 84, người dùng không nên phải mở câu SQL được sinh để tìm lỗi. Công cụ cần ánh xạ vị trí SQL đó về biểu thức DSL tương ứng.

Theo dõi vị trí nguồn phục vụ nhiều nhu cầu:

- Lexer/parser báo lỗi cú pháp tại token cụ thể.
- Name resolver báo field hoặc function không tồn tại.
- Type checker chỉ ra hai vế có kiểu không tương thích.
- Optimizer giữ được nguồn gốc của node sau khi gộp hoặc biến đổi.
- Code generator ánh xạ SQL/Java/IR được sinh về DSL.
- Runtime và adapter có thể giải thích lỗi bằng thuật ngữ của người viết đặc tả.
- Editor có thể tô sáng đoạn nguồn, hiển thị diagnostics và hỗ trợ điều hướng.
- Test có thể xác nhận lỗi trỏ đúng vị trí sau mỗi lần refactor pipeline.

Vị trí nguồn không chỉ là số dòng để in thông báo. Nó là metadata đi cùng cấu trúc trong suốt vòng đời chuyển đổi.

## 2. Nhìn toàn bộ pipeline chuyển đổi

Một pipeline DSL điển hình:

~~~text
Source files
    |
    v
Lexer / tokenizer
    |
    v
Tokens + source spans
    |
    v
Parser
    |
    v
AST + source origins
    |
    v
Name resolution / type checking
    |
    v
Typed AST
    |
    v
Normalization / desugaring
    |
    v
Intermediate representation (IR)
    |
    v
Optimization / planning
    |
    v
Code generation / query generation
    |
    v
Runtime execution
~~~

Ở mỗi bước, cấu trúc có thể được tạo mới, tách ra, gộp lại, sắp xếp lại hoặc loại bỏ. Vì vậy, chỉ giữ line/column trên AST ban đầu là chưa đủ. Mỗi transformation cần định nghĩa cách truyền hoặc kết hợp nguồn gốc.

### Ba câu hỏi cần trả lời ở mỗi bước

1. Node đầu ra được tạo từ node đầu vào nào?
2. Nếu node đầu ra không có một nguồn trực tiếp, nó được sinh ra vì quy tắc hoặc vị trí nào?
3. Khi lỗi xảy ra ở node đầu ra, nên chỉ cho người dùng vị trí chính nào và những vị trí liên quan nào?

Nếu một transformation không trả lời được ba câu hỏi này, nó có nguy cơ làm đứt chuỗi diagnostics.

## 3. Source file, source span và source position

Trước hết cần một mô hình thống nhất cho vị trí trong file.

- Source file: một tài liệu nguồn có định danh ổn định.
- Source position: một vị trí trong nội dung file.
- Source span: một đoạn liên tục trong file, có điểm bắt đầu và kết thúc.

Một source span thường dùng khoảng nửa mở: start được tính vào đoạn, end nằm ngay sau đoạn. Ví dụ chuỗi ký tự từ offset 10 đến offset 15 có độ dài 5.

Mô hình minh họa:

~~~java
record SourceId(String uri) {}

record SourceSpan(
    SourceId source,
    int startOffset,
    int endOffset
) {}

record SourcePosition(
    SourceId source,
    int line,
    int column
) {}
~~~

SourceSpan nên lưu offset thay vì chỉ lưu line và column. Offset dễ dùng để cắt chuỗi, so sánh, kiểm tra giao nhau và ánh xạ qua các bước chuyển đổi. Line/column có thể được tính khi cần hiển thị bằng bảng chỉ mục của file.

### Vì sao dùng khoảng nửa mở?

Với span [start, end):

- Độ dài là end - start.
- Hai span kề nhau có thể có end của span trước bằng start của span sau.
- Span rỗng có start bằng end.
- Có thể dùng trực tiếp với API substring phổ biến.

Nên quy định quy ước này một lần trong toàn bộ compiler/toolchain. Tránh để parser dùng end-inclusive trong khi formatter hoặc editor dùng end-exclusive.

### Source ID phải phân biệt các file

Khi DSL hỗ trợ import/include, chỉ có offset là không đủ. Offset 100 trong file A không liên quan offset 100 trong file B.

SourceId có thể là URI chuẩn hóa, resource ID hoặc cặp project/version và path. Tránh chỉ dùng tên file vì nhiều thư mục có thể có cùng tên.

Đối với file sinh từ template hoặc được tải từ database, source ID vẫn cần ổn định để diagnostics có thể mở đúng tài liệu.

## 4. Chọn đơn vị offset và quy ước dòng/cột

Đây là chi tiết dễ gây lỗi khi DSL hỗ trợ Unicode.

Một vị trí có thể được tính theo:

- Byte offset trong UTF-8.
- UTF-16 code unit offset.
- Unicode code point offset.
- Cột hiển thị theo grapheme cluster hoặc độ rộng ký tự trên màn hình.

Các đơn vị này không luôn bằng nhau. Ví dụ, một ký tự ngoài Basic Multilingual Plane có thể chiếm nhiều UTF-16 code unit; một ký tự nhìn thấy trên màn hình có thể gồm nhiều code point kết hợp.

Java String dùng chỉ số UTF-16 code unit. Parser đọc byte UTF-8 có thể tạo byte offset. Giao thức editor có thể sử dụng một loại position encoding được thương lượng. Nếu các thành phần không thống nhất, lỗi có thể bị lệch cột, đặc biệt khi trước vị trí lỗi có ký tự tiếng Việt có dấu hoặc emoji.

### Quy tắc nên áp dụng

1. Chọn một đơn vị offset nội bộ và ghi rõ trong API.
2. Lưu source text gốc, không âm thầm chuẩn hóa nội dung trước khi tạo span.
3. Nếu parser dùng byte offset còn AST dùng UTF-16, cung cấp bộ chuyển đổi có kiểm thử.
4. Xác định cách xử lý LF và CRLF.
5. Tính cột hiển thị riêng khi render caret; tab và grapheme có thể chiếm nhiều ô.
6. Khi giao tiếp với editor hoặc protocol bên ngoài, chuyển đúng position encoding mà hai bên đã thống nhất.

Ngoài đơn vị offset, cần quy định chỉ số dòng/cột. Nhiều API nội bộ có thể dùng 0-based, trong khi diagnostics hiển thị cho người dùng thường dùng dòng và cột bắt đầu từ 1. Một số editor protocol lại dùng vị trí 0-based. Hãy chuyển đổi ở ranh giới giao tiếp, không trộn hai quy ước trong cùng một SourcePosition.

### Line map

Có thể xây một mảng line-start offsets khi nạp file:

~~~text
lineStarts = [0, 18, 43, 67, ...]
~~~

Để đổi offset thành line, tìm phần tử lớn nhất không vượt quá offset bằng binary search. Column được tính từ line start đến offset theo quy ước encoding.

Không nên quét lại toàn bộ file từ đầu cho mỗi diagnostic; một policy lớn có thể tạo hàng nghìn lỗi cùng lúc.

### Giữ nguyên văn bản nguồn

Nếu parser chuẩn hóa CRLF thành LF, bỏ comment hoặc thay tab bằng spaces trước khi ghi nhận span, offset sẽ không còn trỏ vào file người dùng đang mở. Có hai lựa chọn:

- Phân tích trực tiếp nội dung gốc và xử lý newline trong line map.
- Nếu bắt buộc normalize, tạo một mapping giữa normalized text và original text rồi chuyển vị trí qua mapping đó.

Không được trộn offset của hai phiên bản văn bản mà không có ánh xạ.

## 5. Gắn vị trí vào token và AST

Lexer là nơi tự nhiên để ghi vị trí token. Mỗi token thường có:

- Loại token.
- Giá trị hoặc lexeme.
- Source span.
- Có thể có trivia liên quan như comment và whitespace.

Ví dụ:

~~~text
IDENTIFIER("order.total")  span [42, 53)
OPERATOR(">=")             span [54, 56)
STRING("five hundred")     span [57, 72)
~~~

Parser dùng span của token để tạo span cho node AST. Với một binary expression, span của toàn node thường bao phủ toán hạng trái, toán tử và toán hạng phải.

~~~java
record BinaryExpression(
    Expression left,
    Operator operator,
    Expression right,
    SourceSpan span,
    SourceSpan operatorSpan
) implements Expression {}
~~~

Lưu operatorSpan riêng hữu ích khi lỗi nằm ở chính toán tử. Ví dụ, dùng toán tử greater-than cho hai kiểu không có thứ tự có thể chỉ vào dấu >= thay vì tô sáng toàn bộ biểu thức.

### Span của node cha và node con

Với biểu thức:

~~~text
order.total >= 500000
~~~

AST có thể giữ:

- Span của toàn biểu thức.
- Span của path order.total.
- Span của toán tử >=.
- Span của literal 500000.

Không nên chỉ giữ span của node cha. Diagnostics càng cụ thể càng giúp người dùng sửa đúng vị trí.

### Giữ comment và trivia khi cần round-trip

Nếu DSL hỗ trợ formatter hoặc editor sửa file mà phải giữ comment, whitespace và thứ tự trình bày, AST ngữ nghĩa đơn thuần có thể chưa đủ. Có thể giữ token stream/trivia song song hoặc dùng concrete syntax tree (CST).

- AST tập trung vào cấu trúc ngữ nghĩa.
- CST giữ cả dấu phân cách, comment và chi tiết cú pháp.

Không phải compiler nào cũng cần CST. Nhưng nếu sản phẩm cần format-preserving edits, refactoring hoặc code actions, cần quyết định từ sớm.

## 6. Phân biệt vị trí trực tiếp và nguồn gốc của node

Một node ban đầu có thể trỏ trực tiếp vào đoạn nguồn. Sau khi biến đổi, node mới có thể không tương ứng với một đoạn cú pháp độc lập.

Nên phân biệt:

- Direct span: đoạn văn bản trực tiếp tạo ra node.
- Origin: một hoặc nhiều đoạn nguồn giải thích node được tạo ra từ đâu.
- Synthetic node: node do compiler/engine tạo ra, không có cú pháp riêng trong file.
- Related span: vị trí khác có liên quan đến diagnostic.

Mô hình đơn giản:

~~~java
record SourceOrigin(
    SourceSpan primary,
    List<SourceSpan> related,
    boolean synthetic,
    String reason
) {}

record LocatedNode<T>(
    T value,
    SourceOrigin origin
) {}
~~~

Trong một hệ thống thực tế, SourceOrigin có thể chứa nhiều origin thay vì chỉ một primary. Quan trọng là API phải biểu đạt được node sinh từ nhiều vị trí và node được tổng hợp tự động.

### Primary và related location

Một diagnostic thường có:

- Primary location: nơi người dùng nên bắt đầu sửa.
- Related location: các vị trí giải thích xung đột hoặc nguồn gốc.

Ví dụ, một policy khai báo cùng field hai lần:

~~~text
rule order-policy:
  require customer.region is VN
  require customer.region is US
~~~

Diagnostic có thể tô sáng điều kiện thứ hai làm primary và chỉ điều kiện đầu tiên làm related location. Chỉ báo “conflict” mà không chỉ cả hai vị trí sẽ khó sửa.

## 7. Truyền source origin qua các loại transformation

Không phải transformation nào cũng có quan hệ một-một giữa node vào và node ra. Cần xử lý riêng các trường hợp.

### Một node đầu vào thành một node đầu ra

Ví dụ đổi tên hoặc chuyển kiểu biểu diễn:

~~~text
AST: Equals(status, PAID)
IR:  CompareEqual(statusField, PaidConstant)
~~~

Node IR có thể giữ nguyên origin của biểu thức AST. Đây là trường hợp đơn giản nhất.

### Một node đầu vào thành nhiều node đầu ra

Ví dụ desugaring:

~~~text
DSL: amount is not 0
~~~

Có thể được chuyển thành:

~~~text
NOT(EQUALS(amount, 0))
~~~

Node NOT và EQUALS đều được sinh từ cùng biểu thức nguồn. Mỗi node có thể giữ origin của biểu thức ban đầu; nếu cần chẩn đoán chính xác hơn, operator và literal có thể có origin riêng.

### Nhiều node đầu vào thành một node đầu ra

Ví dụ:

~~~text
paid AND customerActive AND addressValid
~~~

Optimizer có thể gộp thành một predicate hoặc một plan node. Node mới có nhiều nguồn gốc. Nếu chỉ chọn tùy tiện span đầu tiên, lỗi phát sinh ở phần customerActive có thể bị chỉ sai.

Nên lưu origin set hoặc provenance list, cùng chính sách chọn primary location theo loại diagnostic.

### Node bị loại bỏ

Constant folding có thể biến:

~~~text
2 + 3
~~~

thành:

~~~text
5
~~~

Node phép cộng không còn tồn tại trong IR, nhưng literal 5 được sinh ra vẫn cần origin bao phủ biểu thức 2 + 3. Nếu lỗi sau đó liên quan đến giá trị hằng này, engine vẫn có thể trỏ về biểu thức gốc.

### Node được sinh hoàn toàn tự động

Compiler có thể thêm một điều kiện mặc định hoặc một node kiểm tra null. Node này không có cú pháp riêng. Không nên gán một span giả tùy tiện.

Có thể đánh dấu synthetic và gắn nó với:

- Cấu hình hoặc rule đã kích hoạt việc sinh node.
- Biểu thức nguồn gần nhất có ý nghĩa.
- Vị trí khai báo mặc định.
- Related location giải thích vì sao node được tạo.

Diagnostics cho node synthetic nên nói rõ nó được sinh tự động và chỉ ra nguồn gây ra nó.

## 8. Biểu diễn source map giữa các giai đoạn

Source map là quan hệ giữa span ở biểu diễn đầu ra và một hoặc nhiều span nguồn.

Một entry khái niệm:

~~~java
record MappingEntry(
    SourceSpan generatedSpan,
    List<SourceSpan> sourceOrigins,
    MappingKind kind
) {}

enum MappingKind {
    DIRECT,
    DERIVED,
    COMPOSITE,
    SYNTHETIC
}
~~~

generatedSpan thuộc tài liệu hoặc IR đầu ra của một stage. sourceOrigins là các span ở stage trước hoặc ở source ban đầu. kind cho biết cách hiểu quan hệ.

### Vì sao cần phân biệt loại mapping?

- DIRECT: node hoặc đoạn đầu ra tương ứng trực tiếp với một đoạn đầu vào.
- DERIVED: đầu ra được tính hoặc biến đổi từ nguồn.
- COMPOSITE: đầu ra tổng hợp nhiều nguồn.
- SYNTHETIC: đầu ra được tạo bởi engine, không có cú pháp trực tiếp.

Loại mapping giúp diagnostics chọn cách hiển thị hợp lý. Ví dụ, lỗi trên node COMPOSITE có thể hiển thị một primary span và nhiều related spans.

### Mapping theo node và mapping theo đoạn văn bản

Có hai tình huống:

- AST/IR: ánh xạ node ID đầu ra về origin node hoặc source span.
- Generated code: ánh xạ khoảng offset trong SQL/Java được sinh về source span.

AST mapping thường dựa trên node identity hoặc metadata. Generated code mapping thường dựa trên các đoạn offset trong văn bản đầu ra.

Đừng dùng một cấu trúc quá đơn giản cho cả hai nếu nó làm mất thông tin. Một node IR có thể sinh ra nhiều đoạn SQL rời nhau; một đoạn SQL có thể được sinh từ nhiều node DSL.

## 9. Ghép source map qua nhiều bước

Giả sử pipeline có các mapping:

~~~text
DSL source -> AST
AST -> normalized AST
normalized AST -> IR
IR -> SQL
~~~

Khi database báo lỗi ở SQL span, cần lần ngược:

1. SQL span ánh xạ về IR node.
2. IR node ánh xạ về normalized AST node.
3. Node normalized ánh xạ về AST node.
4. AST node ánh xạ về DSL source span.

Đây là composition của source maps.

### Ví dụ quan hệ mapping

~~~text
SQL span [80, 91)
      |
      v
IR node #42
      |
      v
Normalized node #17
      |
      v
AST expression #8
      |
      v
DSL source span [57, 72)
~~~

Mỗi stage có thể giữ mapping riêng. Khi cần diagnostic, resolver đi ngược qua các mapping cho đến source file gốc.

### Resolver lần ngược mapping

Một resolver khái niệm có thể làm theo quy trình:

~~~text
resolveToSource(outputSpan, currentStage):
    entries = map[currentStage].findIntersecting(outputSpan)
    origins = []

    for entry in entries:
        if entry.kind == SYNTHETIC:
            origins.add(entry.sourceOrigins with synthetic reason)
            continue

        for inputSpan in entry.sourceOrigins:
            if inputSpan belongs to an original source:
                origins.add(inputSpan)
            else:
                origins.addAll(
                    resolveToSource(inputSpan, previousStage)
                )

    return deduplicateWithoutLosingRelatedLocations(origins)
~~~

Đây là pseudocode, không phải một thuật toán tối ưu hoàn chỉnh. Implementation cần xử lý span chỉ giao một phần với mapping entry, nhiều entry cùng phủ một output span, chu trình dữ liệu bất hợp lệ và giới hạn độ sâu. Không nên gộp hai span chỉ vì chúng nằm gần nhau; chúng có thể thuộc hai file hoặc hai nguyên nhân khác nhau.

### Giữ mapping từng stage hay compose sớm?

Giữ mapping từng stage:

- Dễ debug transformation.
- Có thể xem nguồn gốc ở từng bước.
- Tốn bộ nhớ và cần quản lý vòng đời nhiều bảng.

Compose mapping về source gốc sau mỗi stage:

- Tra cứu cuối nhanh hơn.
- Có thể giảm số bước resolver.
- Cần xử lý cẩn thận quan hệ nhiều-nhiều và nguồn gốc liên quan.

Một thiết kế thực tế có thể giữ metadata gọn trên node và tạo source map tổng hợp khi code generation hoàn tất. Với compiler phức tạp, giữ mapping trung gian giúp điều tra lỗi transformation.

### Không giả định mapping là một hàm một-một

Trong các phép tối ưu:

- Một source span có thể sinh nhiều output spans.
- Một output span có thể bắt nguồn từ nhiều source spans.
- Một node có thể không còn output tương ứng.
- Một output synthetic có thể chỉ có nguyên nhân chứ không có cú pháp trực tiếp.

Vì vậy, mô hình quan hệ nhiều-nhiều an toàn hơn một cặp start/end đơn giản.

## 10. Ví dụ từ DSL đến SQL và đưa lỗi trở lại nguồn

Giả sử DSL:

~~~text
rule free-shipping:
  when order.paymentStatus is PAID
   and order.total >= 500000 VND
  then mark order as eligible
~~~

Parser tạo AST:

~~~text
Rule
  name: free-shipping
  condition: And
    Equals(
      Path(order.paymentStatus),
      Enum(PAID)
    )
    GreaterThanOrEqual(
      Path(order.total),
      Money(500000, VND)
    )
  action: MarkEligible(order)
~~~

Type checker xác nhận:

- paymentStatus có kiểu PaymentStatus.
- PAID là giá trị hợp lệ của enum.
- order.total có kiểu Money.
- literal 500000 VND có cùng loại tiền hoặc có quy tắc chuyển đổi rõ.

Normalizer có thể chuyển biểu thức thành IR:

~~~text
AND(
  EQ(payment_status, PARAM_1),
  GTE(total_amount, PARAM_2)
)
~~~

SQL generator tạo:

~~~sql
SELECT o.id
FROM orders o
WHERE o.payment_status = ?
  AND o.total_amount >= ?;
~~~

Mỗi phần SQL có source map:

| SQL output | Nguồn DSL |
|---|---|
| o.payment_status = ? | order.paymentStatus is PAID |
| o.total_amount >= ? | order.total >= 500000 VND |
| WHERE và AND | Toàn bộ điều kiện when |

Nếu database báo kiểu dữ liệu không tương thích tại vị trí so sánh total_amount, adapter lấy SQL offset, tìm mapping entry tương ứng và trả diagnostic:

~~~text
Không thể so sánh tổng tiền của đơn hàng với giá trị này.
Nguồn: rule free-shipping, dòng 3
Gợi ý: dùng literal tiền có currency tương thích với order.total.
~~~

Người dùng không cần đọc câu SQL nội bộ để tìm lỗi.

### Parameter binding cũng cần provenance

Giá trị parameter thường không nằm trực tiếp trong SQL text. SQL chỉ có dấu ?. Nếu database báo lỗi ở parameter thứ hai, engine cần biết parameter đó được sinh từ literal DSL nào.

Có thể lưu mapping:

~~~text
PARAM_1 -> source span của PAID
PARAM_2 -> source span của 500000 VND
~~~

Nhờ vậy, lỗi bind hoặc conversion vẫn có thể trỏ về literal nguồn.

## 11. Theo dõi nguồn gốc khi import, include và macro expansion

Một DSL có thể cho phép tách rule thành file dùng chung:

~~~text
import "common/customer-rules.dsl"

rule free-shipping:
  when customerIsEligible(order.customer)
  then mark order as eligible
~~~

Nếu function hoặc macro được định nghĩa trong file import, một lỗi có thể liên quan đến cả:

- Vị trí gọi trong file hiện tại.
- Vị trí định nghĩa trong file được import.
- Vị trí tham số hoặc biểu thức truyền vào.

### Expansion stack

Khi macro mở rộng, nên giữ chuỗi nguồn gốc:

~~~text
Generated node
  <- macro expansion at checkout.dsl:12
  <- macro definition at common-rules.dsl:4
  <- argument expression at checkout.dsl:13
~~~

Diagnostic có thể dùng vị trí gọi làm primary location, còn định nghĩa macro và đối số là related locations. Quy tắc chọn primary phụ thuộc lỗi: lỗi do đối số sai thường trỏ về nơi gọi; lỗi do macro definition sai có thể trỏ về nơi định nghĩa.

### Không gộp mọi file thành một offset toàn cục

Mỗi source file nên có SourceId riêng. Khi import, node giữ origin file gốc. Nếu hệ thống tạo một tài liệu tổng hợp, cần mapping từ offset tài liệu tổng hợp về file và span ban đầu.

## 12. Diagnostic cần mang vị trí, không chỉ thông điệp

Một diagnostic có cấu trúc có thể gồm:

~~~java
record Diagnostic(
    String code,
    Severity severity,
    String message,
    SourceSpan primary,
    List<RelatedLocation> related,
    List<CodeAction> fixes
) {}
~~~

Các trường quan trọng:

- Code ổn định để công cụ có thể phân loại và test.
- Severity: error, warning, information hoặc hint.
- Message hướng tới người dùng DSL.
- Primary span để tô sáng.
- Related locations để chỉ các nguồn liên quan.
- Fix/action nếu có thể đề xuất sửa an toàn.

Không nên chỉ trả stack trace hoặc tên class nội bộ. Người dùng cần thấy thuật ngữ miền và vị trí nguồn.

### Diagnostic sau tối ưu hóa

Một optimizer có thể gộp nhiều điều kiện. Nếu lỗi xảy ra trên node gộp, diagnostic nên chọn nguồn theo ngữ cảnh:

- Lỗi do một field cụ thể: trỏ vào field đó.
- Hai policy mâu thuẫn: trỏ một vị trí primary và vị trí còn lại related.
- Lỗi do cấu trúc tổng thể: trỏ vào span của biểu thức cha.
- Lỗi do node synthetic: trỏ về rule/configuration đã sinh node và giải thích nguồn gốc.

Không nên luôn lấy span đầu tiên trong danh sách origins. Thứ tự danh sách có thể thay đổi sau optimization.

## 13. Lỗi runtime và stack trace của mã được sinh

Một số DSL được biên dịch thành Java, bytecode, SQL hoặc một ngôn ngữ thực thi khác. Lỗi chỉ xuất hiện khi chạy.

Ví dụ, DSL tạo ra một hàm Java:

~~~java
boolean evaluate(Order order) {
    return order.getCustomer().isActive()
        && order.getTotal().compareTo(minimum) >= 0;
}
~~~

Nếu customer null, runtime có thể ném NullPointerException tại dòng mã được sinh. Người dùng DSL cần được chỉ về path customer hoặc điều kiện liên quan, không phải file Java tạm.

Các cách triển khai:

- Gắn source file/line metadata vào generated class nếu nền tảng hỗ trợ.
- Sinh bảng mapping từ generated line/offset về DSL span.
- Bọc exception ở runtime boundary và bổ sung source origin.
- Với expression evaluator, giữ node origin trong execution frame để báo vị trí khi lỗi.

### Runtime mapping không thay thế xử lý lỗi miền

Một exception kỹ thuật như NullPointerException có thể nên được chuyển thành lỗi miền như “thiếu thông tin khách hàng”. Source map cho biết vị trí biểu thức; error adapter quyết định cách diễn giải lỗi cho người dùng.

Không hiển thị đường dẫn nội bộ, tên class hoặc dữ liệu nhạy cảm trong thông báo công khai.

### SQL error position phụ thuộc driver và database

Database có thể trả line, column, character position hoặc vendor-specific code. Adapter phải biết đơn vị và quy ước của từng driver trước khi tra source map. Không được giả định mọi database đều trả byte offset hoặc UTF-16 offset giống nhau.

## 14. Lưu metadata trong node hay dùng side table?

Có hai hướng phổ biến.

### Metadata nằm trực tiếp trong node

~~~java
record CompareNode(
    Expression left,
    Operator operator,
    Expression right,
    SourceOrigin origin
) {}
~~~

Ưu điểm:

- Dễ truy cập khi xử lý node.
- Khó quên truyền metadata nếu constructor yêu cầu.
- Hợp với AST immutable.

Nhược điểm:

- Tăng kích thước mọi node.
- Domain model bị gắn với source location.
- Một node được dùng lại trong nhiều context có thể cần nhiều origins.

### Side table

Node giữ ID ổn định, metadata nằm riêng:

~~~java
Map<NodeId, SourceOrigin> origins;
~~~

Ưu điểm:

- Tách cấu trúc ngữ nghĩa khỏi metadata.
- Có thể giữ nhiều bảng theo stage.
- Dễ loại bỏ metadata khi không cần.

Nhược điểm:

- Cần quản lý identity và vòng đời node.
- Clone node mà quên cấp/copy mapping sẽ làm mất nguồn.
- Node ID phải ổn định trong phạm vi pipeline.

### Chọn theo vòng đời và nhu cầu

AST nhỏ, immutable và luôn cần diagnostics có thể giữ origin trực tiếp. IR lớn hoặc nhiều pass tối ưu có thể dùng side table hoặc source map riêng để giảm overhead. Dù chọn cách nào, API transformation phải bắt buộc cung cấp mapping thay vì để mỗi pass tự quyết định tùy ý.

## 15. Source mapping trong pipeline tối ưu

Optimizer có thể:

- Constant folding.
- Dead code elimination.
- Common subexpression elimination.
- Predicate pushdown.
- Reordering điều kiện.
- Flatten hoặc combine node.
- Chuyển biểu thức thành join, projection hoặc aggregate.

Mỗi phép tối ưu cần quy tắc provenance.

| Transformation | Quan hệ nguồn gốc thường gặp | Cách giữ mapping |
|---|---|---|
| Constant folding | Nhiều node thành một literal | Origin của toàn biểu thức, kèm related spans |
| Desugaring | Một node thành nhiều node | Các node mới cùng trỏ về biểu thức nguồn |
| Predicate pushdown | Node được chuyển vị trí | Giữ origin của predicate, không dùng vị trí mới làm nguồn |
| Common subexpression elimination | Nhiều node thành một node dùng chung | Lưu nhiều origins |
| Dead code elimination | Node bị loại bỏ | Có thể bỏ khỏi runtime map nhưng giữ mapping trong diagnostics/debug artifact nếu cần |
| Synthetic guard insertion | Node mới không có cú pháp riêng | Đánh dấu synthetic và trỏ về nguyên nhân |

### Không để optimizer làm mất tính ổn định của diagnostics

Nếu optimizer sắp xếp lại predicate theo chi phí, thứ tự node trong IR có thể khác source. Diagnostic không được dựa vào index trong danh sách sau tối ưu để suy ra vị trí ban đầu.

Node ID và origin phải độc lập với thứ tự thực thi. Nếu một predicate được clone cho nhiều nhánh, mỗi clone có thể dùng cùng origin nhưng có ID riêng.

### Mapping và explain plan

Một query planner có thể giải thích:

- Predicate nào được push xuống database.
- Index hoặc scan nào được chọn.
- Projection nào được loại bỏ.
- Điều kiện nào được đánh giá ở runtime.

Nếu mỗi plan node giữ origin, công cụ có thể highlight phần DSL tạo ra bước plan đó. Đây là nền tảng để người dùng hiểu vì sao engine chọn một kế hoạch hoặc vì sao một điều kiện làm query chậm.

## 16. Kiểm thử source map và diagnostics

Source map là chức năng correctness của toolchain, không chỉ là tiện ích giao diện. Cần test nó như test parser và optimizer.

### Test span cơ bản

- Token bắt đầu và kết thúc đúng offset.
- Span không vượt quá source length.
- Span cha bao phủ đúng các node con.
- End-exclusive được dùng nhất quán.
- Line/column đúng với LF và CRLF.
- Unicode trước vị trí lỗi không làm lệch cột.

### Test qua transformation

- Node một-một giữ origin.
- Desugaring một-nhiều giữ origin cho mọi node mới.
- Gộp nhiều node giữ đầy đủ origins.
- Constant folding trỏ về biểu thức gốc.
- Synthetic node có nguyên nhân và không giả vờ có span trực tiếp.
- Reordering không làm thay đổi source location.

### Test source map composition

Tạo fixture có DSL, AST, IR và generated SQL. Đặt một lỗi có chủ ý ở từng giai đoạn, rồi xác nhận vị trí cuối cùng trỏ đúng file và span nguồn.

### Golden tests cho diagnostics

Ví dụ:

~~~text
policy.dsl:3:20: error TYPE_MISMATCH
  order.total >= "five hundred"
                   ^^^^^^^^^^^^^
Expected Money, found String.
~~~

Golden test so sánh code, message, file, line, column và related locations. Nếu thay đổi parser hoặc formatter, test sẽ phát hiện diagnostics bị lệch.

### Property-based tests

Với các span và phép biến đổi được sinh ngẫu nhiên, có thể kiểm tra invariant:

- Mọi source span đều nằm trong giới hạn file tương ứng.
- Mọi mapping entry đều tham chiếu source ID tồn tại.
- Resolver cuối cùng không trả offset ngoài file.
- Composition không làm mất origins đã có.
- Node synthetic luôn có trạng thái synthetic rõ ràng.

## 17. Hiệu năng, bộ nhớ và vòng đời metadata

Giữ source origin trên mọi node có thể làm tăng bộ nhớ đáng kể nếu IR rất lớn. Nhưng bỏ metadata quá sớm khiến việc giải thích lỗi gần như không thể.

Một số cách cân bằng:

- Dùng integer offset và SourceId thay vì copy chuỗi file name vào từng node.
- Lưu line-start table một lần cho mỗi source file.
- Dùng node ID và side table khi phù hợp.
- Gộp mapping liên tiếp sau mỗi stage nếu không cần debug stage trung gian.
- Chỉ giữ AST đầy đủ khi cần editor/debug; runtime artifact có thể giữ source map gọn.
- Giải phóng source text khi không còn cần, nhưng giữ URI, checksum và mapping cần cho diagnostics.
- Đặt giới hạn kích thước source map cho DSL không đáng tin cậy.

### Source version và checksum

Offset chỉ có ý nghĩa với đúng phiên bản văn bản đã được phân tích. Nếu file thay đổi sau khi compile, source map cũ có thể trỏ sai.

Nên gắn source map với:

- Source ID.
- Version hoặc content hash.
- Parser/DSL version.
- Generated artifact version.

Khi diagnostics đến muộn từ một job bất đồng bộ, editor có thể kiểm tra hash/version. Nếu tài liệu đã đổi, cần chuyển mapping qua edit history hoặc thông báo rằng vị trí thuộc phiên bản trước.

### Incremental parsing

Editor có thể chỉ sửa một đoạn nhỏ. Nếu parser hỗ trợ incremental update, cần cập nhật source spans và node identity cho phần không đổi, đồng thời tạo mapping mới cho vùng bị sửa. Không được giữ offset cũ sau khi có insertion/deletion phía trước mà không điều chỉnh.

## 18. Phân biệt source mapping và data lineage

Hai khái niệm thường bị nhầm:

- Source mapping trả lời: đoạn mã hoặc plan này được tạo từ vị trí nào trong source?
- Data lineage/provenance trả lời: giá trị hoặc bản ghi đầu ra phụ thuộc vào dữ liệu đầu vào nào?

Ví dụ, SQL expression được sinh từ dòng 4 của DSL là source mapping. Kết quả báo cáo tổng doanh thu phụ thuộc vào những hàng trong bảng orders nào là data lineage.

Một hệ thống có thể cần cả hai. Source mapping giúp sửa policy hoặc code; data lineage giúp giải thích nguồn dữ liệu và tác động của thay đổi schema.

Không dùng source span để thay thế lineage của dữ liệu runtime.

## 19. Các lỗi triển khai thường gặp

### Chỉ lưu line và column ở AST ban đầu

Khi node được clone, gộp hoặc sinh mới, line/column ban đầu không đủ để giải thích quan hệ. Cần source origins và mapping giữa stage.

### Giả định mọi transformation là một-một

Desugaring, folding và optimization thường tạo quan hệ một-nhiều hoặc nhiều-một. Mô hình mapping phải biểu đạt được điều đó.

### Dùng một span giả cho node synthetic

Gán node tự sinh vào dòng 1 hoặc ký tự đầu file làm diagnostics gây hiểu nhầm. Hãy đánh dấu synthetic và lưu nguyên nhân.

### Không thống nhất offset encoding

Byte offset, UTF-16 và code point có thể khác nhau. Ký tự Unicode trước lỗi làm caret lệch nếu không chuyển đổi đúng.

### Compose mapping bằng cách chỉ lấy origin đầu tiên

Node tổng hợp có thể bắt nguồn từ nhiều điều kiện. Bỏ các origin còn lại làm mất thông tin xung đột và explain.

### Dùng generated line number như vị trí DSL

SQL hoặc Java được sinh có dòng riêng. Không thể hiển thị số dòng đó như thể nó thuộc file DSL.

### Không gắn source map với phiên bản source

File thay đổi sau compile có thể khiến offset cũ trỏ nhầm nội dung mới.

### Không kiểm thử sau optimizer

Parser test có thể đúng nhưng optimizer làm rơi hoặc thay origin. Cần test mapping sau từng transformation quan trọng và ở artifact cuối.

## 20. Quy trình triển khai source tracking

Một quy trình có thể áp dụng:

1. Chọn SourceId và quy ước offset/span thống nhất.
2. Xây SourceManager giữ văn bản, encoding và line-start index.
3. Gắn span vào token ngay trong lexer.
4. Tạo AST với span của node và span của toán tử/literal quan trọng.
5. Định nghĩa SourceOrigin cho direct, related và synthetic nodes.
6. Yêu cầu mỗi transformation trả mapping từ output về input.
7. Xử lý rõ các quan hệ một-một, một-nhiều, nhiều-một và node bị loại.
8. Compose mapping qua IR và optimizer.
9. Khi code generation, ghi mapping từ output offset về source origins.
10. Chuẩn hóa lỗi của parser, type checker, database và runtime thành diagnostics chung.
11. Chuyển đổi offset theo encoding của editor/driver.
12. Gắn source map với source version và generated artifact.
13. Viết unit, golden, integration và property-based tests cho mapping.
14. Theo dõi chất lượng diagnostics trong các tình huống thực tế.

### Checklist review cho mỗi transformation

- Node đầu ra bắt nguồn từ node đầu vào nào?
- Có thể có nhiều source origins không?
- Node mới có synthetic không?
- Primary location được chọn theo quy tắc nào?
- Related locations nào cần giữ?
- Mapping có sống qua các pass tiếp theo không?
- Nếu node bị loại bỏ, có cần giữ provenance cho explain/debug không?
- Có test xác nhận vị trí cuối cùng trong file gốc không?

## Kết luận

Theo dõi vị trí nguồn xuyên các bước chuyển đổi là một phần của thiết kế compiler và DSL, không phải việc thêm line/column vào thông báo lỗi ở cuối pipeline. Hãy định danh source file, chuẩn hóa source span và offset encoding, ghi vị trí từ lexer, rồi truyền origin qua AST, typed AST, IR, optimizer và code generation. Vì transformation có thể là một-một, một-nhiều, nhiều-một hoặc tạo node synthetic, source map cần hỗ trợ nhiều nguồn gốc và quan hệ mapping qua nhiều stage. Khi generated SQL hoặc runtime code phát sinh lỗi, engine có thể lần ngược về DSL gốc, hiển thị primary/related locations và giải thích bằng ngôn ngữ miền. Kiểm thử mapping cùng với semantics và gắn source map với đúng phiên bản source giúp diagnostics vẫn chính xác sau tối ưu hóa, import và thay đổi tài liệu.
