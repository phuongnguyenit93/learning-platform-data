# Thiết kế thông báo lỗi chỉ rõ vị trí và cách sửa

Một DSL (Domain-Specific Language) giúp người dùng mô tả quy tắc, truy vấn, pipeline hoặc trạng thái mong muốn bằng cú pháp phù hợp với miền nghiệp vụ. Khi đặc tả sai, người dùng cần biết chính xác **lỗi nằm ở đâu, điều gì không hợp lệ, vì sao nó không hợp lệ và có thể sửa thế nào**.

Thông báo như `Invalid configuration` hoặc `Syntax error` chỉ cho biết hệ thống đã từ chối đầu vào. Nó không giúp người dùng tìm vị trí gây lỗi hay hiểu hợp đồng mà DSL yêu cầu. Một chẩn đoán tốt gắn lỗi với vị trí nguồn, dùng thuật ngữ của DSL, nêu dữ kiện cần thiết và đề xuất bước sửa có căn cứ.

Thiết kế thông báo lỗi vì thế là một phần của thiết kế ngôn ngữ, không phải công việc trang trí ở cuối quá trình triển khai. Parser, bộ phân giải tên, type checker, validator và runtime cần cùng cung cấp dữ liệu chẩn đoán có cấu trúc để CLI, IDE hoặc API trình bày nhất quán.

## 1. Một thông báo lỗi tốt cần trả lời bốn câu hỏi

Người dùng gặp lỗi thường cần biết:

1. **Ở đâu?** File, dòng, cột hoặc đoạn biểu thức nào liên quan?
2. **Điều gì sai?** Token, tên trường, kiểu dữ liệu, giá trị hoặc quan hệ nào không hợp lệ?
3. **Vì sao sai?** Quy tắc nào của DSL không được đáp ứng; hệ thống mong đợi điều gì?
4. **Sửa thế nào?** Nên đổi token, thêm trường, sửa kiểu, cập nhật tham chiếu hay kiểm tra dữ liệu nguồn?

Ví dụ, thay vì chỉ báo:

```text
Invalid expression
```

có thể báo:

```text
orders.dsl:4:18: error[DSL-TYPE-004]: Không thể so sánh `amount` với chuỗi.
  4 | where amount > "free"
    |                  ^^^^^^
  `amount` có kiểu Decimal, còn `"free"` có kiểu String.
  help: Bỏ dấu ngoặc kép và cung cấp một giá trị số, ví dụ `amount > 100`.
```

Người dùng có vị trí, dữ kiện về hai kiểu và một hướng sửa cụ thể. Họ không cần đoán parser hoặc type checker đang kiểm tra điều gì.

## 2. Chẩn đoán nên là dữ liệu có cấu trúc

Không nên tạo toàn bộ thông báo ngay tại nơi phát hiện lỗi bằng cách ghép một chuỗi tùy ý. Hãy biểu diễn chẩn đoán thành một đối tượng dữ liệu rồi để từng giao diện định dạng nó.

Một mô hình khái niệm có thể gồm:

```json
{
  "code": "DSL-TYPE-004",
  "severity": "error",
  "messageKey": "type.compare.incompatible",
  "arguments": {
    "leftExpression": "amount",
    "leftType": "Decimal",
    "rightExpression": "\"free\"",
    "rightType": "String"
  },
  "primaryLocation": {
    "uri": "orders.dsl",
    "range": {
      "start": { "line": 4, "character": 18 },
      "end": { "line": 4, "character": 24 }
    }
  },
  "helpKey": "type.compare.use.numeric.literal",
  "relatedInformation": [],
  "fixes": []
}
```

Đây là schema minh họa, không phải chuẩn bắt buộc. Điểm quan trọng là tách các thành phần:

- **Code:** định danh ổn định để tài liệu, test, IDE và người dùng tham chiếu.
- **Severity:** mức độ như error, warning, information hoặc hint.
- **Message key và arguments:** nội dung có thể được dịch hoặc định dạng theo giao diện.
- **Primary location:** vị trí chính cần người dùng xem.
- **Related information:** vị trí liên quan, ví dụ nơi khai báo tên được tham chiếu.
- **Help hoặc notes:** giải thích và hướng sửa.
- **Fixes:** chỉnh sửa nguồn có thể áp dụng tự động nếu đủ an toàn.

### 2.1. Vì sao cần mã lỗi ổn định?

Mã như `DSL-NAME-002` hoặc `DSL-TYPE-004` giúp:

- Tài liệu hướng dẫn trỏ tới một loại lỗi cụ thể.
- Người dùng tìm kiếm giải pháp mà không phụ thuộc câu chữ đã dịch.
- IDE nhận biết lỗi và cung cấp quick fix tương ứng.
- Test xác nhận đúng loại lỗi mà không chỉ so sánh một câu văn.
- Hệ thống theo dõi thống kê nhóm lỗi qua nhiều phiên bản.

Không nên tái sử dụng cùng một code cho hai nguyên nhân khác nhau. Cũng không nên đổi code chỉ vì sửa câu chữ hoặc bản dịch. Nếu semantics của lỗi thay đổi đáng kể, hãy xem xét versioning hoặc ghi nhận thay đổi trong tài liệu.

### 2.2. Severity phải có ý nghĩa nhất quán

Một quy ước thường dùng:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Error | Đặc tả không thể được chấp nhận hoặc thực thi đúng | Biểu thức sai cú pháp, kiểu không tương thích, tham chiếu bắt buộc không tồn tại. |
| Warning | Đặc tả vẫn chạy nhưng có khả năng sai ý định hoặc gây vấn đề | Trường sắp bị loại bỏ, phép chuyển đổi có thể mất dữ liệu. |
| Information | Thông tin hữu ích về cách diễn giải hoặc hành vi | Một cấu hình mặc định đã được áp dụng. |
| Hint | Gợi ý cải thiện hoặc thao tác nhỏ | Có thể rút gọn biểu thức hoặc dùng tên chuẩn hơn. |

Đừng dùng warning cho lỗi khiến kết quả không đáng tin cậy chỉ để giữ build chạy. Cũng đừng biến mọi phong cách viết thành error nếu DSL không yêu cầu điều đó.

## 3. Vị trí nguồn cần đủ chính xác để điều hướng và sửa

Vị trí nguồn (*source location*) giúp người dùng nhảy đến nơi có vấn đề. Tối thiểu, diagnostic nên có URI hoặc tên file và một vị trí bắt đầu. Tốt hơn là có cả đoạn nguồn (*range*) từ đầu đến cuối.

Ví dụ DSL:

```text
pipeline monthly_sales {
    source "orders.csv"
    where amount > "free"
    group by region
}
```

Nếu lỗi nằm ở literal `"free"`, range nên đánh dấu đúng literal đó, không tô sáng cả file hoặc toàn bộ pipeline.

### 3.1. Dùng source span thay vì chỉ lưu dòng

Một source span thường có:

- File hoặc URI.
- Vị trí bắt đầu.
- Vị trí kết thúc.
- Có thể có thông tin nguồn gốc nếu đoạn code được include, sinh hoặc mở rộng từ macro.

Range theo quy ước phổ biến dùng điểm kết thúc không bao gồm ký tự tại vị trí end (*half-open range*). Quy ước này thuận tiện cho thao tác cắt chuỗi và áp dụng text edit. Cần ghi rõ quy ước trong parser và API.

### 3.2. Phân biệt offset, line và column

Parser thường làm việc với offset ký tự hoặc byte; giao diện người dùng thường hiển thị dòng và cột. Hai cách đo có thể khác nhau:

- Byte offset trong UTF-8 không giống số ký tự.
- Java `String` dùng UTF-16 code unit; một số ký tự Unicode chiếm hai code unit.
- Tab có thể chiếm nhiều cột hiển thị.
- Ký tự kết hợp dấu có thể gồm nhiều code point nhưng hiển thị như một ký tự.

Nếu DSL hỗ trợ Unicode, cần xác định rõ column được tính theo byte, UTF-16 code unit, Unicode code point hay cột hiển thị. Nếu tích hợp Language Server Protocol, cần tuân theo encoding mà giao thức/client sử dụng. Tránh tự chuyển đổi nhiều lần mà không có quy ước thống nhất.

### 3.3. Dòng và cột hiển thị cho người dùng

CLI thường hiển thị dòng và cột bắt đầu từ 1 để người dùng dễ đọc:

```text
orders.dsl:3:18
```

Trong API hoặc giao thức máy, chỉ số có thể bắt đầu từ 0. Hãy tách representation nội bộ khỏi formatter và chuyển đổi ở một nơi duy nhất.

### 3.4. Lỗi ở cuối file

Khi parser cần thêm token nhưng gặp EOF, vị trí nên trỏ vào điểm kết thúc file hoặc vị trí ngay sau token cuối cùng. Ví dụ:

```text
pipeline monthly_sales {
    source "orders.csv"
```

Thông báo nên nói khối `pipeline` chưa được đóng và parser mong đợi `}`. Đánh dấu vị trí EOF thường dễ hiểu hơn việc tô sáng token hợp lệ cuối cùng như thể token đó sai.

## 4. Primary location và related location

Một lỗi có thể liên quan đến nhiều vị trí. Ví dụ DSL tham chiếu đến tên `customer_region`, nhưng tên đó chưa được khai báo trong scope hiện tại. Vị trí chính là nơi tham chiếu; vị trí liên quan có thể là khai báo gần giống hoặc khai báo cùng tên ở scope khác.

Ví dụ:

```text
pipeline report {
    source "orders.csv"
    group by customer_region
}
```

Nếu schema nguồn chỉ có `region`, diagnostic có thể là:

```text
orders.dsl:3:14: error[DSL-NAME-002]: Không tìm thấy trường `customer_region`.
  3 |     group by customer_region
    |              ^^^^^^^^^^^^^^^
  note: Nguồn `orders.csv` có trường `region`.
  help: Nếu bạn muốn nhóm theo vùng, hãy đổi thành `group by region`.
```

Vị trí chính giúp sửa biểu thức. Related information giúp giải thích nguồn gốc dữ kiện hoặc nơi khai báo liên quan.

### 4.1. Không đánh dấu nhầm nơi khai báo là nơi gây lỗi

Nếu một biểu thức sai vì tham chiếu tới biến có kiểu không phù hợp, vị trí chính nên ở phép sử dụng gây lỗi. Có thể đính kèm vị trí khai báo để người dùng xem kiểu hoặc giá trị gốc.

Nếu khai báo sai ngay từ đầu, ví dụ trùng tên biến, primary location có thể là khai báo thứ hai và related location là khai báo đầu tiên.

## 5. Phân loại lỗi theo giai đoạn của DSL

Một DSL thường có nhiều giai đoạn xử lý. Phân loại lỗi theo giai đoạn giúp thông báo nói đúng vấn đề và tránh gọi mọi lỗi là lỗi cú pháp.

```mermaid
flowchart TD
    A[Source text] --> B[Lexing]
    B --> C[Parsing]
    C --> D[Name resolution]
    D --> E[Type checking]
    E --> F[Semantic validation]
    F --> G[Execution planning]
    G --> H[Runtime]
```

### 5.1. Lỗi từ vựng (lexical error)

Lexer không nhận diện được một ký tự hoặc chuỗi ký tự theo grammar token.

Ví dụ:

```text
where amount @ 10
```

Nếu `@` không phải toán tử hợp lệ tại vị trí đó, thông báo nên chỉ ra ký tự và những loại token có thể xuất hiện. Tránh chỉ nói `Unexpected character` mà không nêu vị trí hoặc cách xử lý.

### 5.2. Lỗi cú pháp (syntax error)

Parser nhận được token nhưng chuỗi token không khớp grammar.

Ví dụ:

```text
where amount >
```

Sau `>` parser mong đợi một biểu thức, nhưng gặp cuối dòng hoặc EOF. Diagnostic nên nêu token mong đợi và vị trí parser không thể tiếp tục.

### 5.3. Lỗi phân giải tên (name resolution)

Tên trường, biến, hàm, module hoặc policy không tồn tại trong scope hiện tại.

Ví dụ:

```text
group by custmer_region
```

Nếu schema có `customer_region`, hệ thống có thể gợi ý tên gần giống. Gợi ý phải dựa trên scope và loại symbol hợp lệ, không chỉ dựa trên khoảng cách chuỗi toàn cục.

### 5.4. Lỗi kiểu (type error)

Các biểu thức có kiểu không tương thích với toán tử hoặc tham số hàm.

Ví dụ:

```text
where amount > "100"
```

Nếu `amount` là `Decimal`, so sánh với `String` có thể bị từ chối. Thông báo nên nêu cả kiểu thực tế và kiểu cần thiết.

### 5.5. Lỗi ngữ nghĩa hoặc ràng buộc (semantic/constraint error)

Cú pháp và kiểu có thể hợp lệ nhưng đặc tả vẫn vi phạm quy tắc miền.

Ví dụ:

```text
retry max_attempts = 0
```

Nếu số lần thử phải lớn hơn 0, đây là lỗi giá trị hoặc semantic validation, không phải syntax error.

### 5.6. Lỗi môi trường và runtime

Đặc tả có thể hợp lệ nhưng lúc thực thi không tìm thấy file, không kết nối được dịch vụ hoặc không đủ quyền truy cập. Cần phân biệt lỗi do DSL với lỗi do môi trường.

Ví dụ:

```text
source "orders.csv"
```

Nếu file không tồn tại, diagnostic nên nói đường dẫn nào được giải quyết, thư mục gốc nào được dùng và bước kiểm tra phù hợp. Không nên báo `Unknown source syntax` vì cú pháp hoàn toàn hợp lệ.

## 6. Thiết kế nội dung thông báo: cụ thể, ngắn và hướng hành động

Một thông báo nên ưu tiên:

- Tên khái niệm theo ngôn ngữ DSL.
- Giá trị hoặc kiểu thực tế.
- Điều kiện hoặc giá trị mong đợi.
- Hành động sửa có thể thực hiện.

Ví dụ tốt:

```text
error[DSL-CONFIG-006]: `max_attempts` phải nằm trong khoảng 1 đến 10; nhận được 0.
help: Đặt `max_attempts` thành một số nguyên từ 1 đến 10.
```

Ví dụ kém:

```text
Bad value.
```

Thông báo không nên quá dài hoặc lặp lại toàn bộ tài liệu. Có thể dùng notes hoặc link tới tài liệu để giải thích thêm.

### 6.1. Nói điều gì sai trước, rồi mới giải thích

Thứ tự gợi ý:

1. Tên lỗi và vị trí.
2. Điều kiện không được đáp ứng.
3. Giá trị thực tế và kỳ vọng nếu hữu ích.
4. Một hướng sửa khả thi.
5. Ghi chú bổ sung nếu cần.

Không nên bắt đầu bằng stack trace, tên class nội bộ hoặc thuật ngữ parser mà người dùng DSL không biết.

### 6.2. Tránh thông báo mơ hồ hoặc đổ lỗi cho người dùng

Tránh các câu như `You did it wrong`, `Invalid thing` hoặc `Something failed`. Dùng mô tả trung tính:

- `Không tìm thấy trường...`
- `Biểu thức này cần kiểu Decimal...`
- `Thiếu dấu đóng...`
- `Giá trị nằm ngoài giới hạn...`
- `Không thể đọc file...`

Thông báo nên giải thích trạng thái của đặc tả, không phán xét người viết.

### 6.3. Dùng thuật ngữ nhất quán

Nếu DSL gọi một khái niệm là `pipeline`, không lúc dùng `workflow`, lúc dùng `job`, trừ khi đó là các khái niệm khác nhau. Thuật ngữ nhất quán giúp tài liệu, editor và lỗi tạo thành một hệ thống dễ học.

## 7. Đề xuất cách sửa và quick fix

Thông báo có thể đưa ra gợi ý sửa (*suggestion*) hoặc một chỉnh sửa tự động (*quick fix*). Hai thứ này cần được phân biệt.

- **Suggestion:** mô tả cách người dùng có thể sửa; người dùng tự quyết định và chỉnh sửa.
- **Quick fix:** chứa text edit cụ thể mà IDE hoặc công cụ có thể áp dụng.

Ví dụ suggestion:

```text
help: Có phải bạn muốn dùng `customer_region` thay cho `custmer_region`?
```

Ví dụ quick fix có cấu trúc:

```json
{
  "title": "Đổi thành `customer_region`",
  "applicability": "safe",
  "edits": [
    {
      "range": {
        "start": { "line": 2, "character": 13 },
        "end": { "line": 2, "character": 26 }
      },
      "newText": "customer_region"
    }
  ]
}
```

### 7.1. Chỉ tự động sửa khi có căn cứ đủ chắc

Có thể đánh dấu quick fix là safe khi:

- Chỉ có một cách sửa rõ ràng.
- Phạm vi sửa nhỏ và chính xác.
- Việc sửa không làm thay đổi ý nghĩa ngoài dự kiến.
- Text edit không ghi đè thay đổi mới của người dùng.

Nếu có nhiều tên gần giống, hãy đưa danh sách lựa chọn thay vì tự chọn một tên. Nếu sửa có thể đổi semantics, chỉ đưa suggestion hoặc yêu cầu người dùng xác nhận.

### 7.2. Không đề xuất một cách sửa làm che lỗi gốc

Ví dụ, khi kiểu `String` không thể so sánh với `Decimal`, ép kiểu tùy tiện có thể khiến dữ liệu sai hoặc làm lỗi chuyển sang runtime. Gợi ý nên dựa vào domain và hợp đồng DSL, không chỉ làm biểu thức biên dịch được.

### 7.3. Quick fix cần được kiểm tra như một tính năng

Với mỗi fix:

- Range có bao đúng đoạn nguồn không?
- Text mới có tạo cú pháp hợp lệ không?
- Fix có làm mất comment hoặc whitespace không?
- Áp dụng fix có loại bỏ diagnostic dự kiến không?
- Nếu file đã thay đổi, công cụ có từ chối edit lỗi thời không?

## 8. Phát hiện tên gần giống (did-you-mean)

Khi không tìm thấy symbol, DSL có thể đề xuất tên gần giống dựa trên khoảng cách edit hoặc thuật toán tương tự.

Ví dụ:

```text
group by custmer_region
```

Nếu scope chỉ có `customer_region` và `region`, có thể gợi ý `customer_region`.

Để gợi ý hữu ích:

- Chỉ so sánh với symbol có thể truy cập trong scope hiện tại.
- Ưu tiên cùng loại symbol, ví dụ field với field.
- Dùng ngưỡng tương đồng để tránh danh sách nhiễu.
- Tính đến tên viết hoa/thường theo quy tắc DSL.
- Không đưa symbol nhạy cảm hoặc không có quyền truy cập vào gợi ý.
- Không tự áp dụng nếu có nhiều ứng viên tương đương.

Gợi ý là hỗ trợ, không phải bằng chứng rằng người dùng chắc chắn muốn tên được đề xuất.

## 9. Parser recovery: tiếp tục phân tích mà không tạo hàng loạt lỗi giả

Khi gặp lỗi cú pháp, parser có thể dừng ngay hoặc cố gắng phục hồi để tìm thêm lỗi. Dừng ngay giúp tránh chẩn đoán sai dây chuyền nhưng chỉ hiển thị một lỗi mỗi lần. Recovery giúp người dùng sửa nhiều lỗi trong một lượt, nhưng nếu kém thiết kế có thể tạo hàng chục lỗi giả.

### 9.1. Synchronization point

Một cách phổ biến là bỏ qua token đến điểm đồng bộ như dấu `;`, dấu `}` hoặc đầu một khai báo mới. Parser tiếp tục từ điểm đó.

```text
rule first {
    when amount >
}

rule second {
    when region == "NORTH"
}
```

Nếu parser phục hồi tại `}`, nó vẫn có thể phân tích `rule second` và báo lỗi độc lập tiếp theo.

### 9.2. Error node trong AST

Parser có thể tạo node lỗi trong Abstract Syntax Tree (AST) thay vì trả về null hoặc làm hỏng toàn bộ cây.

Ví dụ khái niệm:

```text
BinaryExpression
  left: Identifier(amount)
  operator: GreaterThan
  right: ErrorExpression
```

Type checker nhận biết `ErrorExpression` và tránh phát thêm nhiều lỗi kiểu chỉ vì một biểu thức đã lỗi cú pháp.

### 9.3. Suppress cascading diagnostics

Nếu tên trường không được phân giải, các bước sau không nên báo đồng thời:

- Không biết kiểu trường.
- Không thể chọn overload.
- Không thể suy luận kiểu biểu thức.
- Không thể tạo execution plan.

Đó có thể đều là hậu quả của cùng một lỗi gốc. Hãy đánh dấu kiểu hoặc symbol là unknown/error type và ngăn lỗi phụ thuộc lan rộng.

### 9.4. Không che lỗi độc lập

Suppress cascade không có nghĩa bỏ qua mọi lỗi sau lỗi đầu tiên. Nếu một khối khác có lỗi độc lập, parser và validator vẫn nên báo. Cần phân biệt lỗi gốc, lỗi phụ thuộc và lỗi độc lập.

### 9.5. Giới hạn số diagnostic

Một file bị lỗi hàng loạt có thể tạo output quá lớn. Có thể giới hạn số lỗi hiển thị, ví dụ 50 lỗi đầu, rồi thông báo còn bao nhiêu lỗi chưa hiển thị nếu hệ thống biết con số đó. Không nên âm thầm cắt danh sách mà không nói cho người dùng.

## 10. Lỗi liên quan đến nhiều file, include hoặc macro

DSL có thể hỗ trợ import, include, template hoặc macro. Khi đó, vị trí gây lỗi có thể nằm trong file được tham chiếu hoặc trong phần code sau khi mở rộng.

Ví dụ:

```text
include "common-rules.dsl"
```

Nếu rule trong file include có lỗi, diagnostic nên trỏ tới file chứa rule đó. Có thể đính kèm related information chỉ ra nơi file được include.

### 10.1. Giữ source mapping khi mở rộng macro

Nếu macro sinh ra biểu thức sai, người dùng cần biết:

- Vị trí trong macro definition.
- Vị trí macro invocation đã tạo ra biểu thức.
- Có thể sửa tại invocation hay phải sửa định nghĩa macro.

Một diagnostic có thể có primary location ở invocation và related location ở macro definition, hoặc ngược lại tùy loại lỗi. Cần giữ mapping giữa generated node và nguồn gốc.

### 10.2. Không chỉ trỏ vào file sinh tự động

Nếu người dùng không chỉnh được file generated, thông báo chỉ tới file đó không giúp họ sửa. Hãy truy ngược source map tới file cấu hình hoặc DSL gốc và nói rõ nguồn nào đã sinh ra đoạn lỗi.

## 11. Thông báo lỗi ở CLI, IDE và API

Cùng một diagnostic có cấu trúc có thể được trình bày theo nhiều cách.

### 11.1. CLI

CLI nên hiển thị file, dòng, cột, severity, code, đoạn nguồn và help:

```text
orders.dsl:4:18: error[DSL-TYPE-004]: Không thể so sánh Decimal với String.
  4 | where amount > "free"
    |                  ^^^^^^
  note: `amount` có kiểu Decimal; literal có kiểu String.
  help: Dùng literal số, ví dụ `amount > 100`.
```

Nếu terminal hỗ trợ màu, có thể dùng màu để phân biệt severity nhưng không được phụ thuộc màu để truyền đạt ý nghĩa. Output vẫn phải đọc được khi redirect vào file hoặc chạy trong môi trường không hỗ trợ ANSI.

### 11.2. IDE và Language Server

IDE có thể dùng source range để gạch chân đoạn lỗi, hiển thị hover message, danh sách related information và quick fix. Language Server Protocol cung cấp cấu trúc diagnostic và code action để server trao đổi với editor.

Khi dùng LSP, cần giữ đúng quy ước range/position và đồng bộ phiên bản tài liệu. Diagnostic cũ không nên được áp dụng vào buffer đã thay đổi.

### 11.3. API hoặc giao diện web

API có thể trả lỗi cấu hình theo dạng máy đọc được:

```json
{
  "code": "DSL-CONFIG-006",
  "severity": "error",
  "path": "pipeline.retry.max_attempts",
  "message": "max_attempts phải nằm trong khoảng 1 đến 10.",
  "actual": 0,
  "expected": "integer between 1 and 10"
}
```

Đối với YAML/JSON, JSON Pointer hoặc path như `pipeline.retry.max_attempts` có thể hữu ích hơn dòng/cột đơn thuần. Nếu parser có source span, nên cung cấp cả hai.

## 12. Quốc tế hóa và ngôn ngữ thông báo

Một DSL có thể được dùng bởi nhiều nhóm với ngôn ngữ giao diện khác nhau. Đừng lưu câu thông báo đã dịch làm định danh lỗi.

Mô hình tốt tách:

- Code ổn định.
- Message template hoặc message key.
- Arguments có kiểu.
- Bản dịch theo locale.
- Help/documentation link có thể thay đổi theo phiên bản.

Ví dụ key `type.compare.incompatible` có thể được dịch sang tiếng Việt hoặc tiếng Anh mà không đổi `DSL-TYPE-004`.

### 12.1. Không dịch identifier và token của DSL tùy tiện

Tên trường, từ khóa và giá trị literal cần được hiển thị đúng như trong nguồn. Có thể giải thích bằng ngôn ngữ người dùng nhưng không dịch tên token khiến người dùng không tìm thấy trong file.

### 12.2. Câu thông báo cần có placeholder rõ

Tránh nối chuỗi bằng cách ghép các mảnh theo thứ tự cố định vì ngữ pháp giữa các ngôn ngữ khác nhau. Dùng message template có placeholder có tên và formatter theo locale.

### 12.3. Locale không được làm thay đổi semantics

Định dạng số trong thông báo có thể dùng dấu phẩy hoặc dấu chấm theo locale, nhưng nội dung nguồn DSL phải tuân theo grammar của DSL. Không được vô tình dùng quy tắc định dạng giao diện để parse literal theo một locale khác.

## 13. Bảo mật và quyền riêng tư trong diagnostics

Thông báo lỗi có thể vô tình tiết lộ:

- Đường dẫn tuyệt đối của máy chủ.
- Tên bảng, schema hoặc tài nguyên nội bộ.
- Token, password, API key hoặc giá trị bí mật.
- Dữ liệu cá nhân nằm trong dòng nguồn hoặc payload.
- Chi tiết stack trace và cấu trúc triển khai.

Hãy phân biệt thông tin dành cho người viết DSL với thông tin dành cho log nội bộ. Người dùng cần đủ dữ kiện để sửa, nhưng không cần secret hoặc thông tin hạ tầng nhạy cảm.

Các nguyên tắc nên áp dụng:

- Redact secret trước khi tạo diagnostic hoặc trước khi render.
- Không echo toàn bộ input nếu có thể chứa dữ liệu nhạy cảm.
- Chuẩn hóa đường dẫn hiển thị, tránh lộ root của server.
- Escape nội dung khi render vào HTML hoặc terminal để tránh injection.
- Không đưa giá trị đầu vào trực tiếp vào câu lệnh shell trong help text.
- Giới hạn độ dài message, snippet và số diagnostic.
- Phân quyền khi cung cấp source context qua API hoặc IDE.

Stack trace đầy đủ có thể được ghi vào log được bảo vệ kèm correlation ID, còn giao diện người dùng hiển thị mã lỗi và thông tin đã lọc.

## 14. Ví dụ thiết kế một bộ diagnostic cho DSL pipeline

Giả sử DSL hỗ trợ:

```text
pipeline monthly_sales {
    source "orders.csv"
    where amount > 100
    group by region
    aggregate sum(amount) as revenue
}
```

Schema của nguồn có:

```text
amount: Decimal
region: String
status: String
```

Ta có thể định nghĩa một số diagnostic:

| Code | Giai đoạn | Khi nào phát sinh | Nội dung chính |
| --- | --- | --- | --- |
| `DSL-PARSE-001` | Parse | Thiếu `}` | Mong đợi dấu `}` để đóng pipeline. |
| `DSL-NAME-002` | Name resolution | Trường không tồn tại | Không tìm thấy field; có thể gợi ý field gần giống. |
| `DSL-TYPE-004` | Type checking | So sánh Decimal với String | Nêu kiểu thực tế và kiểu mong đợi. |
| `DSL-CONFIG-006` | Validation | `max_attempts` ngoài giới hạn | Nêu khoảng hợp lệ và giá trị thực tế. |
| `DSL-IO-003` | Runtime/environment | File nguồn không tồn tại | Nêu path đã resolve và vị trí kiểm tra. |

### 14.1. Ví dụ lỗi cú pháp

Nguồn:

```text
pipeline monthly_sales {
    source "orders.csv"
    where amount > 100
```

Diagnostic:

```text
orders.dsl:4:1: error[DSL-PARSE-001]: Pipeline `monthly_sales` chưa được đóng.
  4 | <end of file>
    | ^
  expected: `}`
  help: Thêm `}` ở cuối pipeline.
```

### 14.2. Ví dụ tên trường không tồn tại

Nguồn:

```text
group by regoin
```

Diagnostic:

```text
orders.dsl:1:10: error[DSL-NAME-002]: Không tìm thấy trường `regoin`.
  1 | group by regoin
    |          ^^^^^^
  note: Trường gần nhất trong nguồn là `region`.
  help: Đổi `regoin` thành `region` nếu đó là trường bạn muốn dùng.
```

### 14.3. Ví dụ kiểu không tương thích

Nguồn:

```text
where amount > "100"
```

Diagnostic:

```text
orders.dsl:1:16: error[DSL-TYPE-004]: Không thể so sánh Decimal với String.
  1 | where amount > "100"
    |                ^^^^^
  help: Dùng literal số `100` nếu bạn muốn so sánh theo giá trị số.
```

### 14.4. Ví dụ lỗi môi trường

Nguồn:

```text
source "orders.csv"
```

Diagnostic:

```text
orders.dsl:1:8: error[DSL-IO-003]: Không tìm thấy file nguồn `orders.csv`.
  1 | source "orders.csv"
    |        ^^^^^^^^^^^^
  note: Đường dẫn tương đối được tính từ thư mục dự án `/workspace/reports`.
  help: Kiểm tra tên file, thư mục làm việc hoặc cập nhật đường dẫn nguồn.
```

Trong môi trường thực tế, chỉ hiển thị đường dẫn gốc nếu người dùng được phép biết nó; nếu không, dùng đường dẫn tương đối hoặc thông tin đã lọc.

## 15. Chẩn đoán nhiều lỗi mà vẫn giữ trọng tâm

Một file có thể chứa nhiều lỗi độc lập. Thay vì dừng sau lỗi đầu tiên, DSL có thể thu thập một tập diagnostic. Tuy nhiên, người dùng cần thấy lỗi gốc trước.

Có thể sắp xếp theo:

1. Lỗi khiến parser không thể tiếp tục.
2. Lỗi phân giải tên và kiểu độc lập.
3. Lỗi validation trên các node hợp lệ.
4. Warning và hint.

Thứ tự này là một lựa chọn UX, không phải yêu cầu mọi compiler phải dùng giống nhau. Điều quan trọng là không để lỗi thứ cấp che lỗi gốc.

### 15.1. Gộp lỗi trùng lặp

Một symbol chưa phân giải có thể được tham chiếu nhiều lần. Có thể báo một lỗi tại mỗi tham chiếu, nhưng cần tránh lặp lại cùng một thông báo tổng quát ở mọi bước sau. Một diagnostic có thể liên kết các vị trí liên quan nếu điều đó giúp người dùng hiểu phạm vi ảnh hưởng.

### 15.2. Không gộp lỗi khác nguyên nhân chỉ vì cùng dòng

Nếu một dòng có hai lỗi độc lập, ví dụ thiếu trường và một literal sai định dạng, hãy giữ hai diagnostic nếu mỗi lỗi có thể sửa riêng. Gộp thành `Invalid line` làm mất thông tin hữu ích.

### 15.3. Sắp xếp ổn định

Khi cùng một file được phân tích nhiều lần, thứ tự diagnostic nên ổn định theo vị trí và mức độ hoặc một quy tắc được công bố. Output ổn định giúp IDE không nhấp nháy, test ít mong manh và người dùng dễ so sánh.

## 16. Thiết kế lỗi cho validation và runtime

Không phải lỗi nào cũng gắn với một token sai. Một rule có thể hợp lệ về cú pháp và kiểu nhưng không thực thi được do dữ liệu runtime.

Ví dụ:

```text
pipeline daily_report {
    source "orders.csv"
    where amount > 100
}
```

Nếu file đọc được nhưng thiếu cột `amount`, đây có thể là schema mismatch. Nếu file có cột nhưng mọi giá trị đều lỗi parse, đó là data validation failure. Nếu storage không truy cập được, đó là lỗi môi trường.

Diagnostic nên phân biệt:

| Nhóm | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Source/parse | Token không hợp lệ | Sửa DSL source. |
| Schema/type | Cột không tồn tại hoặc kiểu khác mong đợi | Sửa schema, mapping hoặc biểu thức. |
| Data validation | Một số dòng có giá trị sai | Sửa dữ liệu, quarantine hoặc khai báo policy xử lý lỗi. |
| Environment | File, database hoặc dịch vụ không khả dụng | Kiểm tra quyền, kết nối và cấu hình triển khai. |
| Runtime limit | Vượt timeout hoặc giới hạn tài nguyên | Tối ưu đặc tả hoặc điều chỉnh giới hạn theo policy. |

### 16.1. Gắn vị trí DSL với dữ liệu runtime

Nếu lỗi xuất hiện khi xử lý một dòng dữ liệu, diagnostic có thể chứa hai vị trí:

- Vị trí biểu thức DSL đã yêu cầu phép chuyển đổi.
- Vị trí record hoặc field dữ liệu gây lỗi, nếu nguồn có line/record identity.

Ví dụ:

```text
orders.dsl:3:11: error[DSL-DATA-005]: Không thể chuyển giá trị `unknown` của cột `amount` sang Decimal.
  note: Nguồn orders.csv, record 128, cột amount.
  help: Sửa dữ liệu tại record này hoặc khai báo policy xử lý giá trị không hợp lệ.
```

Không nên đưa toàn bộ record vào thông báo nếu có dữ liệu nhạy cảm. Chỉ hiển thị field, vị trí và giá trị đã lọc hoặc đã rút gọn.

## 17. Kiểm thử chất lượng diagnostic

Kiểm thử lỗi không chỉ xác nhận chương trình trả về một exception. Cần kiểm tra code, range, severity, related locations, help và tính ổn định.

### 17.1. Golden tests hoặc snapshot tests

Với một file DSL đầu vào đã biết, lưu kết quả diagnostic mong đợi. Test có thể so sánh:

- Diagnostic code.
- Severity.
- Source range.
- Message arguments.
- Related information.
- Help hoặc quick fix.
- Thứ tự hiển thị.

Snapshot text formatter hữu ích để kiểm tra trải nghiệm CLI, nhưng nên có test cấu trúc riêng để tránh phụ thuộc quá nhiều vào câu chữ đã dịch.

### 17.2. Test vị trí nguồn

Bao gồm:

- Một dòng và nhiều dòng.
- Tab và khoảng trắng.
- Ký tự Unicode và dấu tiếng Việt.
- CRLF và LF.
- File include.
- Macro hoặc code sinh tự động.
- Lỗi tại EOF.
- Range có ký tự cuối không bao gồm.

### 17.3. Test parser recovery và cascade

- Hai lỗi cú pháp độc lập trong cùng file.
- Một lỗi cú pháp kéo theo lỗi kiểu giả.
- Lỗi name resolution có nhiều tham chiếu.
- Parser phục hồi tại dấu đóng khối và tiếp tục phân tích khai báo tiếp theo.
- Giới hạn diagnostic được báo rõ.

### 17.4. Test quick fix

- Fix áp dụng tạo ra nguồn hợp lệ.
- Diagnostic mục tiêu biến mất sau khi sửa.
- Không làm thay đổi vùng không liên quan.
- Không ghi đè buffer đã thay đổi.
- Fix không tự chọn giữa nhiều phương án mơ hồ.

### 17.5. Test bảo mật và localization

- Secret không xuất hiện trong message hoặc snippet.
- Nội dung có ký tự điều khiển được escape.
- Đường dẫn hiển thị tuân thủ chính sách.
- Message template được dịch nhưng code không đổi.
- Identifier và token nguồn được giữ nguyên.

## 18. Các anti-pattern thường gặp

| Anti-pattern | Vấn đề | Hướng thiết kế tốt hơn |
| --- | --- | --- |
| Chỉ trả `Invalid input` | Không có vị trí hoặc cách sửa | Dùng code, range, message và help cụ thể. |
| Chỉ báo dòng, không có cột/range | Khó xác định biểu thức gây lỗi | Giữ source span từ lexer/parser tới diagnostic. |
| Gọi mọi lỗi là syntax error | Người dùng sửa nhầm tầng | Phân loại lexical, parse, name, type, semantic, runtime. |
| Đưa stack trace cho người viết DSL | Rò rỉ chi tiết nội bộ và khó hiểu | Hiển thị lỗi miền; giữ stack trace trong log bảo vệ. |
| Đưa toàn bộ file vào message | Nhiễu và có thể lộ dữ liệu | Dùng snippet ngắn và range chính xác. |
| Gợi ý tên từ toàn bộ symbol hệ thống | Có thể lộ symbol không được phép | Chỉ gợi ý trong scope người dùng truy cập. |
| Tự áp dụng fuzzy fix | Có thể đổi sai ý nghĩa | Chỉ quick fix khi duy nhất và an toàn. |
| Báo lỗi dây chuyền sau một lỗi gốc | Người dùng bị ngập trong lỗi giả | Dùng error node và suppress cascade. |
| Message code thay đổi theo ngôn ngữ | Khó tra cứu và automation | Giữ code ổn định, dịch message riêng. |
| Hiển thị đường dẫn tuyệt đối hoặc secret | Rủi ro bảo mật | Redact và áp dụng formatter theo quyền. |
| Dùng text snapshot làm test duy nhất | Không phân biệt range/code với wording | Test cấu trúc và formatter riêng. |

## 19. Quy trình thiết kế diagnostics cho một DSL

Khi xây parser, validator hoặc runtime, có thể đi theo các bước:

1. **Xác định nhóm lỗi:** lexical, syntax, name, type, semantic, environment hay runtime.
2. **Định nghĩa diagnostic code:** ổn định và có tài liệu.
3. **Thiết kế source span:** giữ vị trí từ token/AST tới mọi giai đoạn.
4. **Xác định primary và related locations:** chỉ rõ nơi sửa và nguồn liên quan.
5. **Tạo structured diagnostic:** severity, code, arguments, help, notes và fixes.
6. **Viết message theo ngôn ngữ DSL:** cụ thể, trung tính và có hướng hành động.
7. **Thiết kế recovery:** synchronization point, error node và cascade suppression.
8. **Đưa ra suggestion có căn cứ:** chỉ tự động sửa khi an toàn.
9. **Tách formatter:** CLI, IDE, API và localization dùng chung diagnostic model.
10. **Bảo vệ thông tin:** redact secret, escape nội dung và giới hạn output.
11. **Kiểm thử:** code, range, Unicode, nhiều lỗi, quick fix, recovery và bảo mật.
12. **Theo dõi chất lượng:** thống kê code lỗi, tần suất quick fix và phản hồi người dùng.

## 20. Liên hệ với đặc tả khai báo

DSL cho phép người dùng mô tả kết quả hoặc quy tắc mong muốn, còn engine chịu trách nhiệm phân tích và thực thi. Vì người dùng không viết một chuỗi lệnh thủ tục chi tiết, họ phụ thuộc nhiều vào khả năng giải thích của engine khi đặc tả không hợp lệ.

Diagnostic tốt là một phần của hợp đồng giữa DSL và người dùng:

- Grammar xác định cấu trúc hợp lệ.
- Type system xác định cách các giá trị có thể kết hợp.
- Semantic validation xác định các ràng buộc miền.
- Runtime xác định lỗi do dữ liệu và môi trường.
- Diagnostic model diễn giải vi phạm ở đúng lớp và gắn nó với nguồn.

Khi các lớp cùng phát ra diagnostic có cấu trúc, CLI, IDE và API có thể trình bày lỗi thống nhất. Người dùng hiểu được điều gì cần sửa, còn hệ thống có thể hỗ trợ quick fix, tài liệu và theo dõi chất lượng mà không phụ thuộc vào việc phân tích câu thông báo tự do.

## Kết luận

Thông báo lỗi của DSL cần chỉ rõ vị trí, nguyên nhân và cách sửa. Để làm được điều đó, hãy giữ source span xuyên suốt các giai đoạn, phân loại lỗi đúng tầng, dùng diagnostic có cấu trúc với code ổn định, severity, message arguments, related locations và quick fix có kiểm soát.

Parser recovery cần tìm cách tiếp tục mà không tạo lỗi dây chuyền; formatter cần hỗ trợ CLI, IDE và API; localization không được làm thay đổi semantics; nội dung nhạy cảm phải được lọc trước khi hiển thị. Khi diagnostic được thiết kế như một phần của contract ngôn ngữ, DSL trở nên dễ học, dễ sửa và đáng tin cậy hơn.
