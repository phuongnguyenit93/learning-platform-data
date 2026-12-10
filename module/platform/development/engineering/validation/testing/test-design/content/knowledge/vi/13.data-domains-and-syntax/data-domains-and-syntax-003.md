# Unicode, ký tự kết hợp, encoding và chuẩn hóa

Trong **VALIDATION_TESTING_TEST_DESIGN**, dữ liệu văn bản cần được kiểm thử ở nhiều lớp: byte được truyền qua mạng, chuỗi mã Unicode mà chương trình xử lý, ký tự người dùng nhìn thấy và quy tắc so sánh của nghiệp vụ. Một từ có thể trông giống hệt trên màn hình nhưng được biểu diễn bằng các chuỗi mã khác nhau. Ngược lại, một chuỗi có thể chứa nhiều code point nhưng người dùng chỉ cảm nhận đó là một ký tự. Nếu test chỉ so sánh chuỗi theo cách đơn giản hoặc đếm ký tự bằng độ dài bộ nhớ, lỗi tìm kiếm, đăng nhập, kiểm tra độ dài, lưu trữ và hiển thị có thể bị bỏ sót.

Bài học này giải thích quan hệ giữa Unicode, encoding và normalization; phân biệt byte, code point, code unit và grapheme cluster; đồng thời hướng dẫn xây dựng test cho văn bản tiếng Việt có dấu, ký tự kết hợp, emoji, dữ liệu nhập từ nhiều nguồn và các rủi ro bảo mật liên quan.

## 1. Unicode và encoding giải quyết hai vấn đề khác nhau

**Unicode** là tiêu chuẩn gán mã cho các ký tự và xác định cách biểu diễn, thuộc tính và hành vi của chúng. Một code point được viết theo dạng U+ theo sau là các chữ số thập lục phân, ví dụ:

- Chữ A: U+0041.
- Chữ é dạng dựng sẵn: U+00E9.
- Dấu sắc kết hợp: U+0301.
- Chữ Việt ă: U+0103.
- Ký tự thay thế: U+FFFD.

**Encoding** (mã hóa ký tự) xác định cách chuyển các giá trị Unicode thành byte để lưu trữ hoặc truyền đi. UTF-8 là một encoding Unicode phổ biến, dùng từ 1 đến 4 byte cho một Unicode scalar value.

Vì vậy:

- Unicode trả lời: chuỗi đang biểu diễn những ký tự nào?
- Encoding trả lời: các ký tự đó được chuyển thành byte như thế nào?
- Normalization trả lời: các chuỗi code point tương đương được đưa về dạng biểu diễn chuẩn nào để so sánh hoặc xử lý?

Ba việc này có liên quan nhưng không thể thay thế nhau. Chuyển chuỗi sang UTF-8 không tự làm hai biểu diễn Unicode tương đương trở thành giống nhau. Chuẩn hóa Unicode cũng không sửa được byte đã bị giải mã bằng sai encoding.

## 2. Phân biệt byte, code unit, code point và grapheme cluster

Một lỗi thường gặp là dùng từ “ký tự” cho nhiều đơn vị khác nhau. Khi thiết kế test, cần xác định rõ đơn vị mà yêu cầu đang nói đến.

| Đơn vị | Ý nghĩa | Ví dụ điều cần kiểm tra |
|---|---|---|
| Byte | Đơn vị dữ liệu lưu hoặc truyền | Kích thước payload UTF-8 |
| Code unit | Đơn vị của encoding nội bộ của ngôn ngữ/runtime | JavaScript dùng UTF-16 code unit |
| Code point | Một giá trị mã Unicode | U+00E9 hoặc U+1F600 |
| Grapheme cluster | Đơn vị gần với một ký tự người dùng cảm nhận khi hiển thị | Chữ có dấu kết hợp hoặc emoji gia đình |

Một chữ có dấu có thể gồm một code point dựng sẵn hoặc một chữ cái cộng với dấu kết hợp. Một emoji có thể gồm nhiều code point nối bằng ký tự điều khiển zero-width joiner. Do đó, số byte, code unit, code point và grapheme cluster có thể khác nhau.

### Ví dụ chữ é

Chữ é có thể được biểu diễn theo hai cách:

| Cách biểu diễn | Chuỗi code point | UTF-8 |
|---|---|---|
| Dạng dựng sẵn | U+00E9 | C3 A9 |
| Dạng chữ e và dấu sắc kết hợp | U+0065 U+0301 | 65 CC 81 |

Hai chuỗi có thể hiển thị giống nhau, nhưng byte và chuỗi code point khác nhau. So sánh nhị phân trực tiếp có thể cho kết quả khác nhau nếu hệ thống chưa chuẩn hóa hoặc chưa áp dụng quy tắc so sánh phù hợp.

### Ví dụ emoji và grapheme cluster

- Emoji có tông màu da có thể gồm emoji cơ sở và modifier.
- Cờ quốc gia thường được biểu diễn bằng hai Regional Indicator code point.
- Emoji gia đình có thể gồm nhiều emoji cơ sở, các ký tự ZWJ và các thành phần khác.
- Chữ cái có dấu kết hợp có thể gồm chữ cái và một hoặc nhiều combining mark.

Người dùng thường xem mỗi chuỗi này là một ký tự hiển thị, dù bên trong có nhiều code point và nhiều byte.

### Không dùng một loại độ dài cho mọi mục tiêu

Trong JavaScript, thuộc tính length của chuỗi đếm UTF-16 code unit. Array.from trên chuỗi thường tách theo code point, nhưng vẫn không đếm grapheme cluster. Muốn đếm đơn vị người dùng cảm nhận, cần một bộ phân đoạn grapheme phù hợp với Unicode, chẳng hạn Intl.Segmenter trong môi trường hỗ trợ.

Ví dụ:

~~~js
const text = "e\u0301";

console.log(text.length);                 // UTF-16 code units
console.log(Array.from(text).length);     // Unicode code points

const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

console.log([...segmenter.segment(text)].length); // Grapheme clusters
~~~

Không mặc định rằng ba kết quả trên giống nhau. Test phải xác định rõ yêu cầu “tối đa 20 ký tự” đang tính byte, code point hay grapheme cluster.

## 3. UTF-8 và quá trình encode/decode

UTF-8 mã hóa một Unicode scalar value thành từ 1 đến 4 byte. Các code point trong vùng surrogate U+D800 đến U+DFFF không phải Unicode scalar value và không được mã hóa trực tiếp thành chuỗi byte UTF-8 hợp lệ.

Một số ví dụ:

| Ký tự | Code point | Byte UTF-8 |
|---|---|---|
| A | U+0041 | 41 |
| é dựng sẵn | U+00E9 | C3 A9 |
| ă | U+0103 | C4 83 |
| 😀 | U+1F600 | F0 9F 98 80 |

Quá trình xử lý thường có dạng:

~~~text
Văn bản Unicode trong chương trình
          |
          v
       Encode
          |
          v
      Byte UTF-8
          |
       Truyền/lưu
          |
          v
       Byte UTF-8
          |
          v
       Decode
          |
          v
Văn bản Unicode trong chương trình
~~~

Nếu hai phía thống nhất UTF-8 và dữ liệu hợp lệ, quá trình encode rồi decode phải giữ nguyên chuỗi code point. Nếu dùng sai encoding, văn bản có thể bị mojibake, ví dụ tiếng Việt thành các chuỗi ký tự khó đọc.

### Kiểm thử round-trip

Với dữ liệu hợp lệ, kiểm tra:

1. Encode chuỗi Unicode thành byte UTF-8.
2. Decode byte bằng UTF-8.
3. So sánh kết quả với chuỗi đầu vào theo đúng chính sách normalization của hệ thống.
4. Kiểm tra byte lưu hoặc gửi thực tế khi hợp đồng yêu cầu xác minh encoding.

Round-trip không tự kiểm tra normalization. Nếu đầu vào ở dạng NFD, encode/decode UTF-8 đúng sẽ giữ dạng NFD; nó không tự chuyển thành NFC.

### Byte không hợp lệ và ký tự thay thế

Byte UTF-8 sai cấu trúc có thể bị decoder từ chối hoặc được thay bằng U+FFFD tùy chế độ xử lý. Hai hành vi này có hệ quả khác nhau:

- **Strict decoding:** từ chối dữ liệu không hợp lệ, phù hợp khi hợp đồng yêu cầu dữ liệu văn bản phải hợp lệ.
- **Replacement decoding:** thay chuỗi byte lỗi bằng U+FFFD, có thể phù hợp với một số quy trình hiển thị hoặc phục hồi dữ liệu.

Test cần kiểm tra đúng chính sách. Không nên âm thầm thay byte lỗi bằng ký tự thay thế nếu hệ thống cần bảo toàn dữ liệu hoặc từ chối đầu vào sai.

### BOM và ranh giới giao thức

UTF-8 có thể xuất hiện byte order mark (BOM) ở đầu luồng byte, biểu diễn bằng EF BB BF. Một số định dạng hoặc công cụ cho phép BOM, một số giao thức không mong đợi nó trong nội dung. Hãy xác định:

- Có chấp nhận BOM ở đầu file hay không.
- Có loại bỏ BOM khi đọc hay giữ lại như nội dung.
- BOM ở giữa văn bản được xử lý thế nào.
- Các thành phần đọc/ghi có nhất quán hay không.

Không tự loại bỏ mọi ký tự U+FEFF trong nội dung nếu yêu cầu không quy định, vì vị trí và vai trò của nó có thể khác nhau.

## 4. Ký tự kết hợp và dấu tiếng Việt

Combining mark là code point có thuộc tính kết hợp với ký tự đứng trước hoặc với một chuỗi cơ sở theo quy tắc Unicode. Trong tiếng Việt, dấu thanh và dấu phụ có thể được biểu diễn bằng ký tự dựng sẵn hoặc chuỗi ký tự cơ sở cộng với dấu kết hợp.

Ví dụ chữ ế có thể có dạng dựng sẵn hoặc được biểu diễn bằng chữ e cộng các dấu kết hợp thích hợp. Hai dạng có thể tương đương về mặt canonical nhưng không có cùng chuỗi code point.

Một số điểm cần lưu ý:

- Một grapheme có thể gồm ký tự cơ sở và nhiều combining mark.
- Thứ tự của các combining mark có quy tắc chuẩn tắc; một số chuỗi có thể được sắp xếp lại khi chuẩn hóa.
- Không phải mọi tổ hợp đều có một code point dựng sẵn.
- Font và bộ dựng chữ có thể ảnh hưởng cách nhìn thấy dấu, nhưng hiển thị giống nhau không chứng minh chuỗi dữ liệu giống nhau.
- Một dấu kết hợp đứng riêng có thể hiển thị bất thường hoặc không gắn với chữ dự kiến.

### Dữ liệu tiếng Việt cần đưa vào test

Không chỉ thử các chữ ASCII hoặc chữ Việt ở dạng dựng sẵn. Hãy bao gồm:

- Chữ có dấu dựng sẵn: ắ, ằ, ẵ, ặ, ế, ề, ễ, ệ.
- Chuỗi tương đương được tạo bằng ký tự cơ sở và combining mark.
- Chữ có nhiều dấu kết hợp.
- Combining mark đứng đầu hoặc đứng riêng.
- Chuỗi có dấu kết hợp lặp.
- Chuỗi có combining mark ở thứ tự khác nhau nhưng có thể tương đương theo canonical ordering.
- Chuỗi trộn tiếng Việt với chữ Latin, số, khoảng trắng và dấu câu.

Expected result phải dựa trên chính sách chuẩn hóa và xác thực đã thống nhất, không dựa riêng vào ảnh chụp màn hình.

## 5. Unicode normalization là gì?

Unicode normalization là quá trình biến đổi chuỗi về một dạng chuẩn được xác định bởi Unicode Standard Annex #15. Mục tiêu là giúp các chuỗi có biểu diễn tương đương được đưa về dạng nhất quán để so sánh, lưu trữ hoặc xử lý.

Có bốn dạng chuẩn hóa chính:

| Dạng | Tên | Đặc điểm |
|---|---|---|
| NFC | Normalization Form C | Phân rã canonical rồi kết hợp lại khi có thể |
| NFD | Normalization Form D | Phân rã canonical |
| NFKC | Normalization Form KC | Phân rã compatibility rồi kết hợp lại khi có thể |
| NFKD | Normalization Form KD | Phân rã compatibility |

### Canonical equivalence

Hai chuỗi canonical equivalent biểu diễn cùng nội dung trừu tượng theo quy tắc Unicode dù có chuỗi code point khác nhau. Ví dụ, chữ é dựng sẵn và chữ e cộng dấu sắc kết hợp là hai biểu diễn canonical tương đương.

NFC thường được dùng khi cần một dạng chuẩn kết hợp để lưu hoặc so sánh văn bản. NFD đưa ký tự về dạng phân rã. Lựa chọn dạng nào phụ thuộc hợp đồng, hệ thống lưu trữ, tìm kiếm và khả năng tương thích giữa các thành phần.

### Compatibility equivalence

Compatibility normalization xử lý thêm những khác biệt về hình thức được Unicode định nghĩa là tương thích. Ví dụ:

- Chữ cái fullwidth có thể được ánh xạ về chữ Latin thông thường.
- Một số ligature có thể được phân rã thành nhiều chữ cái.
- Một số ký tự số mũ có thể được ánh xạ về chữ số thông thường.

NFKC và NFKD có thể làm mất một số khác biệt định dạng hoặc ý nghĩa trình bày. Vì vậy, không nên áp dụng compatibility normalization một cách vô điều kiện cho mọi văn bản hiển thị, tài liệu pháp lý, mật khẩu hoặc nội dung mà hình thức ký tự có ý nghĩa.

## 6. Chọn NFC, NFD, NFKC hay NFKD

Không có một dạng chuẩn hóa phù hợp cho mọi trường hợp. Chọn dựa trên mục tiêu nghiệp vụ và hợp đồng của dữ liệu.

| Mục tiêu | Hướng cân nhắc | Điều cần xác nhận |
|---|---|---|
| So sánh văn bản tương đương canonical | NFC hoặc NFD | Các hệ thống tham gia có dùng cùng chính sách không? |
| Lưu văn bản theo dạng kết hợp phổ biến | NFC | Có cần bảo toàn chuỗi gốc để kiểm toán không? |
| Xử lý tìm kiếm hoặc đối chiếu tương thích | Có thể cân nhắc NFKC/NFKD | Những khác biệt hình thức nào được phép gộp? |
| Tên hiển thị hoặc nội dung người dùng tạo | Giữ nội dung gốc; có thể tạo bản chuẩn riêng | Có yêu cầu bảo toàn chính tả và cách trình bày không? |
| Định danh cần so sánh ổn định | Chính sách canonicalization được công bố | Cần thêm case folding, giới hạn script hoặc quy tắc bảo mật nào? |
| Mật khẩu | Theo chính sách xác thực đã công bố | Có chuẩn hóa trước khi băm/xác minh hay không? |

NFC không đồng nghĩa với lowercase. NFKC không đồng nghĩa với lọc ký tự nguy hiểm. Normalization cũng không thay thế validation, escaping hoặc kiểm tra quyền.

### Ví dụ với JavaScript

~~~js
const composed = "\u00E9";
const decomposed = "e\u0301";

console.log(composed === decomposed); // false
console.log(composed.normalize("NFC") === decomposed.normalize("NFC")); // true
console.log(composed.normalize("NFD") === decomposed.normalize("NFD")); // true
~~~

Đoạn mã minh họa so sánh hai chuỗi sau khi áp dụng cùng dạng chuẩn hóa. Trong hệ thống thực tế, phải thống nhất dạng chuẩn hóa tại các điểm nhập, lưu, tìm kiếm và so sánh.

## 7. Normalization không phải case folding

Normalization xử lý các dạng biểu diễn Unicode theo canonical hoặc compatibility equivalence. Case folding là phép biến đổi phục vụ so sánh không phân biệt hoa thường theo quy tắc Unicode.

Hai việc này khác nhau:

- NFC không tự biến chữ hoa thành chữ thường.
- Lowercase theo locale không luôn tương đương với Unicode case folding.
- Một số phép case folding có thể làm một ký tự thành nhiều ký tự.
- Quy tắc hoa/thường có thể phụ thuộc ngôn ngữ hoặc locale.

Ví dụ chữ I trong tiếng Thổ Nhĩ Kỳ có các dạng hoa/thường đặc thù. Nếu sản phẩm cần so sánh không phân biệt hoa thường cho định danh quốc tế, cần chọn quy tắc case folding phù hợp và kiểm tra rõ locale hoặc chính sách không phụ thuộc locale.

Nếu yêu cầu chỉ nói “không phân biệt hoa thường”, hãy làm rõ:

- Có dùng Unicode default case folding hay quy tắc locale-specific?
- Có chuẩn hóa trước khi case fold không?
- Giá trị lưu gốc hay giá trị canonical?
- Có áp dụng cho mọi trường hay chỉ một số định danh?

Không gộp bước lowercase, case folding và normalization thành một thao tác chung mà không hiểu hợp đồng.

## 8. Áp dụng normalization ở đâu trong luồng dữ liệu?

Một chính sách nhất quán cần xác định các ranh giới:

1. **Đầu vào:** dữ liệu được nhận từ UI, API, file import hoặc hệ thống ngoài.
2. **Decode:** byte được giải mã bằng encoding đúng và có chính sách lỗi rõ.
3. **Validation:** kiểm tra cú pháp, miền giá trị, độ dài và ký tự được phép.
4. **Canonicalization:** chuẩn hóa theo quy tắc dành cho trường dữ liệu.
5. **So sánh và tra cứu:** dùng cùng chính sách với dữ liệu đã lưu.
6. **Lưu trữ:** ghi bản gốc, bản canonical hoặc cả hai theo yêu cầu.
7. **Đầu ra:** serialize/encode đúng hợp đồng và tránh biến đổi ngoài ý muốn.

Sơ đồ tham khảo:

~~~mermaid
flowchart TD
    A[Byte từ UI, API hoặc file] --> B[Decode theo encoding đã khai báo]
    B --> C{Byte hợp lệ?}
    C -- Không --> D[Từ chối hoặc xử lý theo chính sách]
    C -- Có --> E[Validation cú pháp và miền dữ liệu]
    E --> F[Normalization theo chính sách trường]
    F --> G[Case folding nếu hợp đồng yêu cầu]
    G --> H[So sánh, tra cứu hoặc kiểm tra duy nhất]
    H --> I[Lưu bản gốc/canonical theo chính sách]
    I --> J[Encode đầu ra theo hợp đồng]
~~~

Thứ tự chính xác giữa validation và normalization phụ thuộc yêu cầu. Ví dụ, nếu quy tắc độ dài áp dụng trên grapheme cluster sau normalization, cần chuẩn hóa trước khi đếm. Nếu phải từ chối byte sai trước khi biến đổi, cần decode nghiêm ngặt trước validation. Ghi rõ thứ tự này trong test case.

### Chuẩn hóa ở một điểm hay nhiều điểm?

Không nhất thiết mọi thành phần đều phải tự chuẩn hóa. Có thể chọn một ranh giới canonicalization có thẩm quyền, sau đó các thành phần còn lại tuân theo hợp đồng đã chuẩn hóa. Nhưng phải bảo đảm:

- Không có đường ghi dữ liệu bỏ qua bước canonicalization.
- Tra cứu dùng cùng quy tắc với lúc ghi.
- Các dịch vụ ngoài hiểu rõ dữ liệu nhận được ở dạng nào.
- Dữ liệu cũ được xử lý khi chính sách thay đổi.
- Không chuẩn hóa lặp theo các chính sách khác nhau giữa các tầng.

## 9. Kiểm thử so sánh, tìm kiếm và tính duy nhất

Normalization thường ảnh hưởng đến ba hành vi quan trọng:

### So sánh bằng nhau

Nếu nghiệp vụ coi hai dạng canonical equivalent là cùng nội dung, test cần xác minh so sánh cho kết quả tương đương sau chuẩn hóa. Đồng thời, nếu nghiệp vụ cần phân biệt các dạng ký tự có ý nghĩa riêng, test phải xác minh hệ thống giữ được khác biệt đó.

### Tìm kiếm

Tìm kiếm có thể dùng normalization để người dùng tìm thấy nội dung nhập theo dạng dựng sẵn hoặc phân rã. Nhưng tìm kiếm không dấu, không phân biệt hoa thường và tương đương compatibility là các chính sách khác nhau. Không tự suy ra rằng NFC sẽ loại bỏ dấu hoặc làm tìm kiếm không dấu.

Test cần xác định:

- Tìm kiếm có phân biệt dấu không?
- Có phân biệt hoa thường không?
- Có chuẩn hóa canonical trước khi lập chỉ mục không?
- Có dùng compatibility mapping hay không?
- Kết quả xếp hạng có thay đổi khi đầu vào ở dạng NFD không?

### Tính duy nhất của định danh

Nếu hai chuỗi canonical equivalent được coi là cùng một tên người dùng hoặc mã định danh, kiểm tra duy nhất phải áp dụng cùng chính sách canonicalization. Nếu chỉ chuẩn hóa ở màn hình nhưng không chuẩn hóa ở API hoặc database, có thể tạo hai bản ghi được xem là trùng theo nghiệp vụ.

Kiểm tra cả tình huống cạnh tranh: hai yêu cầu tạo cùng định danh nhưng dùng hai biểu diễn canonical equivalent có thể đến đồng thời. Ràng buộc duy nhất phải được bảo đảm ở nơi có thẩm quyền lưu trữ, không chỉ bằng một lần kiểm tra trước khi ghi.

## 10. Độ dài và giới hạn dữ liệu Unicode

Yêu cầu giới hạn độ dài phải nêu rõ đơn vị:

- Byte UTF-8: phù hợp với giới hạn payload hoặc cột lưu trữ theo byte.
- Code point: phù hợp khi quy tắc nghiệp vụ đếm giá trị mã Unicode.
- Grapheme cluster: phù hợp hơn khi giới hạn theo số ký tự người dùng cảm nhận.
- UTF-16 code unit: có thể là giới hạn kỹ thuật của một API hoặc runtime, nhưng cần nói rõ.

Ví dụ, chuỗi emoji có thể chỉ hiển thị như một biểu tượng nhưng gồm nhiều code point và nhiều byte UTF-8. Nếu giao diện cho phép tối đa 20 ký tự theo cảm nhận người dùng, đếm byte hoặc code unit có thể từ chối sớm hơn mong đợi.

### Bộ test độ dài

Với giới hạn L theo đơn vị đã xác định, kiểm tra:

| Trường hợp | Mục tiêu |
|---|---|
| L - 1 đơn vị | Giá trị ngay dưới giới hạn |
| L đơn vị | Đúng giới hạn |
| L + 1 đơn vị | Vượt giới hạn |
| Chuỗi ASCII | Baseline đơn giản |
| Chuỗi tiếng Việt dựng sẵn | Kiểm tra chữ có dấu |
| Chuỗi tiếng Việt NFD | Kiểm tra combining mark |
| Emoji đơn | Kiểm tra code point ngoài BMP |
| Emoji có modifier hoặc ZWJ | Kiểm tra grapheme gồm nhiều code point |
| Chuỗi trộn nhiều loại | Kiểm tra tính nhất quán |

Expected result phải ghi cả đơn vị đo và thời điểm đo, ví dụ sau normalization hay trước normalization. Không chỉ ghi “tối đa 20 ký tự”.

## 11. Rủi ro bảo mật và những gì normalization không giải quyết

Normalization giúp thống nhất một số dạng biểu diễn tương đương, nhưng không bảo đảm hai chuỗi nhìn giống nhau là cùng một định danh.

### Ký tự đồng hình (confusables)

Một số ký tự từ các script khác nhau có thể trông gần giống nhau, ví dụ chữ Latin và chữ Cyrillic. Normalization không tự biến tất cả ký tự đồng hình thành một ký tự. Nếu định danh cần chống giả mạo, phải có chính sách script, confusable detection hoặc quy tắc hiển thị riêng.

### Ký tự vô hình và điều khiển

Một chuỗi có thể chứa zero-width characters, bidi controls, variation selectors hoặc ký tự định dạng. Một số ký tự có vai trò chính đáng trong ngôn ngữ hoặc emoji; một số khác có thể bị lợi dụng để làm tên hiển thị gây nhầm lẫn.

Không xóa tất cả ký tự vô hình một cách máy móc. Hãy xác định:

- Trường nào cho phép ký tự định dạng.
- Trường nào chỉ cho phép một tập script/ký tự hạn chế.
- Ký tự nào phải bị từ chối, giữ lại hoặc hiển thị cảnh báo.
- Cách log và kiểm toán giá trị gốc mà không làm lộ dữ liệu nhạy cảm.

### Không thay thế escaping và validation

Normalization không ngăn SQL injection, XSS, command injection hoặc lỗi phân tích cú pháp. Dữ liệu vẫn cần được validate theo miền và encode/escape theo ngữ cảnh đầu ra.

Không dùng normalization để “làm sạch” dữ liệu rồi mặc định an toàn. Các bước xác thực, phân quyền, escaping và xử lý đầu ra vẫn cần thực hiện đúng.

## 12. Những lỗi thường gặp khi xử lý Unicode

1. **Nhầm encoding với normalization.** UTF-8 đúng không đồng nghĩa chuỗi đã ở NFC.
2. **So sánh byte trực tiếp mà không xét canonical equivalence.** Hai chuỗi nhìn giống nhau có thể có byte khác.
3. **Đếm length như số ký tự hiển thị.** Code unit, code point và grapheme cluster có thể khác nhau.
4. **Chỉ test chữ dựng sẵn.** Bỏ sót chuỗi có combining mark và dữ liệu nhập từ hệ thống khác.
5. **Dùng NFKC cho mọi văn bản.** Compatibility normalization có thể làm mất khác biệt có ý nghĩa.
6. **Coi lowercase là normalization.** Case folding và normalization là hai phép biến đổi khác nhau.
7. **Chuẩn hóa không nhất quán giữa các tầng.** UI, API, import và database có thể tạo hoặc tìm dữ liệu khác nhau.
8. **Không xác định chính sách byte lỗi.** Decoder có thể từ chối hoặc thay bằng U+FFFD, làm mất dữ liệu.
9. **Cho rằng normalization ngăn giả mạo đồng hình.** Ký tự nhìn giống từ script khác vẫn có thể khác code point.
10. **Chuẩn hóa mật khẩu mà không có chính sách.** Thay đổi cách xử lý có thể làm người dùng không đăng nhập được hoặc làm thay đổi ý nghĩa bí mật.
11. **Không kiểm tra tính duy nhất khi ghi đồng thời.** Kiểm tra trước khi ghi không thay thế ràng buộc nguyên tử.
12. **Không ghi phiên bản Unicode hoặc thư viện.** Hành vi phân đoạn, thuộc tính và mapping có thể thay đổi theo phiên bản dữ liệu Unicode.

## 13. Bộ test gợi ý cho Unicode và normalization

Một bộ test nền có thể được tổ chức theo nhóm:

| Nhóm | Dữ liệu hoặc thao tác | Kết quả cần xác minh |
|---|---|---|
| UTF-8 cơ bản | ASCII, tiếng Việt, emoji | Encode/decode đúng và giữ dữ liệu |
| Byte lỗi | Sequence UTF-8 không hợp lệ | Từ chối hoặc thay thế đúng chính sách |
| Canonical equivalence | NFC và NFD của cùng văn bản | So sánh/lưu/tra cứu đúng chính sách |
| Compatibility | Fullwidth, ligature, superscript | Chỉ gộp khi chính sách cho phép |
| Combining mark | Dấu đứng riêng, nhiều dấu, thứ tự khác nhau | Validation, normalization và hiển thị đúng |
| Grapheme | Emoji ZWJ, cờ, modifier | Đếm và cắt chuỗi đúng đơn vị |
| Case folding | Hoa/thường và locale đặc thù | So sánh đúng quy tắc |
| Tính duy nhất | Hai biểu diễn tương đương được gửi đồng thời | Không tạo định danh trùng nếu chính sách coi là một |
| Search | Truy vấn NFC/NFD | Kết quả nhất quán theo chính sách tìm kiếm |
| Security | Confusables, bidi, zero-width | Áp dụng chính sách định danh và hiển thị |
| Interoperability | UI, API, import, database, export | Không biến đổi hoặc mất dữ liệu ngoài hợp đồng |

### Ví dụ test case: so sánh canonical

~~~text
ID: TC-UNI-001
Mục tiêu: Hai biểu diễn canonical equivalent được so sánh nhất quán
Tiền điều kiện:
  - Trường tên được quy định chuẩn hóa NFC trước khi so sánh.
Đầu vào:
  - Chuỗi A: U+00E9.
  - Chuỗi B: U+0065 U+0301.
Hành động:
  - Gửi A và B qua cùng API so sánh hoặc tạo định danh.
Kết quả mong đợi:
  - Hai giá trị có cùng khóa canonical theo chính sách NFC.
  - Nếu kiểm tra tính duy nhất, yêu cầu thứ hai bị xử lý như định danh trùng.
  - Dữ liệu gốc được giữ hoặc không giữ theo chính sách lưu trữ đã công bố.
Bằng chứng:
  - Giá trị nhận được ở ranh giới API.
  - Khóa canonical hoặc kết quả tra cứu qua kênh được hỗ trợ.
  - Kết quả ràng buộc duy nhất.
~~~

### Ví dụ test case: giới hạn grapheme

~~~text
ID: TC-UNI-002
Mục tiêu: Giới hạn độ dài theo grapheme cluster
Tiền điều kiện:
  - Trường mô tả cho phép tối đa 5 grapheme cluster.
  - Chính sách xác định đếm sau NFC.
Đầu vào:
  - Chuỗi gồm 5 grapheme, trong đó có chữ tiếng Việt dùng combining mark.
Hành động:
  - Gửi chuỗi vào trường mô tả.
Kết quả mong đợi:
  - Dữ liệu được chấp nhận nếu các điều kiện khác đạt.
  - Chuỗi được xử lý theo chính sách NFC.
  - Khi thêm grapheme thứ sáu, hệ thống từ chối hoặc xử lý theo quy tắc cắt đã công bố.
Bằng chứng:
  - Giá trị đã lưu/đọc lại.
  - Kết quả đếm grapheme từ bộ phân đoạn tương thích.
  - Phản hồi validation.
~~~

### Ví dụ test case: byte UTF-8 không hợp lệ

~~~text
ID: TC-UNI-003
Mục tiêu: Xử lý sequence UTF-8 không hợp lệ theo chính sách strict
Tiền điều kiện:
  - API nhận body dạng byte và hợp đồng yêu cầu UTF-8 hợp lệ.
Đầu vào:
  - Payload có sequence UTF-8 sai cấu trúc.
Hành động:
  - Gửi payload trực tiếp ở dạng byte.
Kết quả mong đợi:
  - Yêu cầu bị từ chối theo hợp đồng.
  - Không âm thầm lưu nội dung đã bị thay bằng U+FFFD.
  - Không tạo tác dụng phụ nghiệp vụ.
Bằng chứng:
  - Phản hồi API.
  - Trạng thái đối tượng sau yêu cầu.
  - Log an toàn hoặc mã lỗi parsing theo hợp đồng.
~~~

Các ví dụ trên cần được điều chỉnh theo chính sách của sản phẩm. Đặc biệt, không mặc định mọi trường tên, mật khẩu hoặc nội dung tự do đều dùng cùng normalization form hay cách đếm độ dài.

## 14. Truy vết và quản lý thay đổi

Khi thay đổi chính sách Unicode, cần biết những thành phần và test nào bị ảnh hưởng. Truy vết theo chuỗi:

**Yêu cầu dữ liệu → Chính sách encoding/normalization → Trường dữ liệu → Test case → Điểm quan sát → Bằng chứng**

Ghi lại:

- Trường dữ liệu và mục đích sử dụng.
- Encoding được chấp nhận ở ranh giới.
- Chính sách xử lý byte lỗi và BOM.
- Normalization form, thời điểm áp dụng và phiên bản thư viện/Unicode nếu có yêu cầu.
- Quy tắc case folding, locale và script.
- Đơn vị đo độ dài.
- Chính sách lưu giá trị gốc và canonical.
- Quy tắc tìm kiếm và tính duy nhất.
- Test case và các trường hợp dữ liệu cũ cần migration.

Khi nâng cấp runtime, thư viện Unicode, database hoặc collation, hãy đánh giá lại các test liên quan. Thay đổi phiên bản có thể ảnh hưởng thuộc tính ký tự, phân đoạn grapheme, so sánh hoặc kết quả chuẩn hóa trong một số tình huống.

## 15. Checklist trước khi chốt thiết kế test

- [ ] Đã phân biệt byte, code unit, code point và grapheme cluster.
- [ ] Encoding đầu vào và đầu ra được xác định rõ.
- [ ] Có test round-trip UTF-8 và byte không hợp lệ.
- [ ] Chính sách BOM và ký tự thay thế U+FFFD đã được làm rõ.
- [ ] Dữ liệu tiếng Việt có combining mark được đưa vào bộ test.
- [ ] Normalization form được chọn theo mục tiêu trường dữ liệu.
- [ ] Canonical equivalence và compatibility equivalence không bị nhầm lẫn.
- [ ] Case folding được xác định riêng với normalization.
- [ ] Quy tắc độ dài nêu rõ đơn vị và thời điểm đo.
- [ ] So sánh, tìm kiếm và tính duy nhất dùng chính sách nhất quán.
- [ ] Confusables, bidi controls và ký tự vô hình được xử lý theo chính sách.
- [ ] Normalization không bị xem là thay thế validation hoặc escaping.
- [ ] Các tầng UI, API, import, lưu trữ và export đã được xem xét.
- [ ] Phiên bản Unicode hoặc thư viện liên quan được ghi nhận khi cần.

## 16. Bài tập áp dụng

Một ứng dụng cho phép người dùng tạo tên hiển thị tiếng Việt dài tối đa 30 ký tự và tên tài khoản duy nhất. Người dùng có thể nhập từ trình duyệt, ứng dụng di động hoặc file import.

Hãy thực hiện:

1. Xác định giới hạn 30 ký tự nên đếm theo byte, code point hay grapheme cluster và nêu căn cứ.
2. Tạo cặp dữ liệu NFC/NFD cho một tên tiếng Việt có dấu.
3. Xác định normalization form phù hợp cho tên hiển thị và khóa tên tài khoản.
4. Làm rõ có dùng case folding hay không và quy tắc locale áp dụng.
5. Viết test cho byte UTF-8 lỗi, combining mark, emoji, ký tự fullwidth và chuỗi có ký tự vô hình.
6. Thiết kế test gửi đồng thời hai tên tài khoản canonical equivalent để kiểm tra tính duy nhất.
7. Xác định dữ liệu gốc có cần được giữ để hiển thị hoặc kiểm toán không.
8. Lập ma trận kiểm tra giữa UI, API, import, database và export để bảo đảm cùng chính sách.

**Tiêu chí tự đánh giá:** Test phân biệt được encoding với normalization; dùng đúng đơn vị đếm; không gộp compatibility khi chưa được phép; so sánh và tính duy nhất nhất quán; dữ liệu lỗi được xử lý theo hợp đồng; các rủi ro confusable và ký tự điều khiển được xem xét riêng.

Unicode, encoding và normalization ảnh hưởng trực tiếp đến cách văn bản được nhập, truyền, lưu, so sánh và hiển thị. Khi test phân biệt đúng đơn vị dữ liệu, xác định rõ chính sách chuẩn hóa và kiểm tra các biểu diễn tiếng Việt, combining mark cùng chuỗi nhiều code point, nhóm có thể phát hiện lỗi dữ liệu khó nhìn thấy và giữ hành vi nhất quán giữa các hệ thống.
