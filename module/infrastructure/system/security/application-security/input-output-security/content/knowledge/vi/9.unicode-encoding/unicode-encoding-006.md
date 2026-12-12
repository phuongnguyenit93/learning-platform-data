# Độ dài theo byte khác độ dài theo ký tự

Một chuỗi có thể chỉ gồm một ký tự người dùng nhìn thấy nhưng chiếm nhiều byte khi truyền qua mạng hoặc lưu trữ. Ngược lại, một API có thể giới hạn theo byte trong khi giao diện lại đếm ký tự, khiến dữ liệu hợp lệ ở client bị từ chối ở server hoặc bị cắt giữa một ký tự. Muốn xử lý dữ liệu Unicode an toàn, ứng dụng phải xác định rõ đang đếm byte, code unit, code point hay grapheme cluster.

Trong thiết kế kiểm soát dữ liệu không tin cậy, độ dài là một phần của hợp đồng đầu vào và giới hạn tài nguyên. Giới hạn theo ký tự phục vụ quy tắc nghiệp vụ và trải nghiệm người dùng; giới hạn theo byte bảo vệ request, bộ nhớ, database, message queue và các giao thức có giới hạn dung lượng. Hai loại giới hạn có liên quan nhưng không thể thay thế nhau.

## 1. Bốn cách hiểu về độ dài

Từ “ký tự” thường được dùng như thể có một đơn vị duy nhất. Trong thực tế, Unicode và các runtime biểu diễn văn bản ở nhiều cấp độ:

| Đơn vị | Ý nghĩa | Ví dụ với `😀` |
|---|---|---:|
| Byte | Octet trong một encoding cụ thể, ví dụ UTF-8 | 4 byte UTF-8 |
| UTF-16 code unit | Đơn vị 16 bit mà JavaScript và Java dùng cho chuỗi | 2 code unit |
| Unicode code point | Một giá trị mã Unicode | 1 code point |
| Grapheme cluster | Đơn vị gần với một ký tự người dùng cảm nhận | 1 grapheme cluster |

Các đơn vị này trả lời những câu hỏi khác nhau. Byte cho biết dung lượng biểu diễn trong một encoding. Code unit phản ánh cách một runtime lưu chuỗi. Code point biểu diễn một giá trị Unicode. Grapheme cluster gần với một ký tự hiển thị mà người dùng nhận biết, nhưng có thể gồm nhiều code point.

Ví dụ khác là chữ `é`. Nó có thể được biểu diễn bằng một code point dựng sẵn U+00E9 hoặc bằng `e` U+0065 kết hợp với dấu sắc U+0301. Hai chuỗi có thể hiển thị giống nhau nhưng số code point và số byte UTF-8 khác nhau. Nếu chuẩn hóa NFC, dạng kết hợp có thể được chuyển về dạng dựng sẵn khi có thể.

## 2. UTF-8 dùng số byte thay đổi theo code point

UTF-8 là encoding có độ dài biến đổi. Một Unicode scalar value (code point hợp lệ, không thuộc vùng surrogate) được biểu diễn bằng một đến bốn byte. Vì vậy, số byte UTF-8 của một chuỗi phụ thuộc vào các code point hợp lệ trong chuỗi, không thể suy ra bằng cách đếm ký tự rồi nhân với một hằng số.

| Văn bản | Code point | Byte UTF-8 | Ghi chú |
|---|---:|---:|---|
| `A` | 1 | 1 | ASCII nằm trong UTF-8 một byte |
| `é` (U+00E9) | 1 | 2 | Một code point, hai byte |
| `ế` (U+1EBF) | 1 | 3 | Một code point, ba byte |
| `e` + dấu sắc U+0301 | 2 | 3 | Hai code point, có thể hiển thị như một grapheme |
| `😀` (U+1F600) | 1 | 4 | Một code point ngoài BMP |

Do đó, giới hạn 100 ký tự không đồng nghĩa giới hạn 100 byte. Một tên có 100 chữ ASCII chiếm 100 byte UTF-8; một chuỗi 100 emoji có thể chiếm 400 byte UTF-8. Nếu hệ thống chỉ kiểm tra số ký tự, nó có thể cho phép dữ liệu vượt quá giới hạn byte của cột database, message broker hoặc header.

Ngược lại, nếu chỉ giới hạn 100 byte, người dùng có thể nhập ít hơn 100 ký tự khi dùng ngôn ngữ có nhiều ký tự đa byte. Giao diện nên giải thích giới hạn theo đơn vị phù hợp và server phải thực thi giới hạn byte cần thiết.

## 3. Code unit, code point và grapheme cluster

### UTF-16 code unit

JavaScript và Java biểu diễn chuỗi theo UTF-16 code unit. Ký tự trong Basic Multilingual Plane thường dùng một code unit; code point ngoài vùng này dùng một cặp surrogate gồm hai code unit. Vì vậy, thuộc tính `length` của JavaScript không đếm code point và càng không đếm ký tự người dùng nhìn thấy.

~~~js
const value = '😀';

console.log(value.length);              // 2 UTF-16 code units
console.log(Array.from(value).length);  // 1 Unicode code point
console.log(Buffer.byteLength(value, 'utf8')); // 4 UTF-8 bytes (Node.js)
~~~

Không dùng `string.length` trong JavaScript như một giới hạn ký tự chung nếu hợp đồng API yêu cầu code point hoặc grapheme cluster. Cũng không giả định `String.length` trong mọi ngôn ngữ có cùng ý nghĩa; phải kiểm tra semantics của runtime và thư viện.

### Unicode code point

Code point là một giá trị trong không gian mã Unicode. Một số ngôn ngữ cung cấp API đếm code point trực tiếp. Trong JavaScript, `Array.from(text).length` hoặc vòng lặp `for...of` có thể đếm theo code point. Trong Java, có thể dùng `String.codePointCount`.

Đếm code point hữu ích khi quy tắc nghiệp vụ được định nghĩa theo số điểm mã. Tuy nhiên, một grapheme có thể chứa nhiều code point, ví dụ chữ cái cộng dấu kết hợp, emoji có modifier màu da hoặc chuỗi emoji ghép bằng zero-width joiner. Vì thế code point vẫn không luôn tương đương với số ký tự nhìn thấy.

### Grapheme cluster

Grapheme cluster là đơn vị phân đoạn văn bản gần với cách người dùng cảm nhận một ký tự. Một grapheme có thể gồm một code point hoặc nhiều code point. Với tên hiển thị, nhãn hoặc nội dung nhập liệu, giới hạn theo grapheme thường phù hợp hơn khi sản phẩm muốn nói “tối đa 40 ký tự” theo nghĩa trực quan.

Trong JavaScript, `Intl.Segmenter` có thể phân đoạn theo grapheme:

~~~js
const segmenter = new Intl.Segmenter(undefined, {
  granularity: 'grapheme'
});

function graphemeLength(value) {
  return Array.from(segmenter.segment(value)).length;
}
~~~

Phân đoạn grapheme phụ thuộc dữ liệu Unicode mà runtime hỗ trợ. Nếu hệ thống cần kết quả nhất quán giữa nhiều service, hãy thống nhất phiên bản thư viện hoặc chuẩn Unicode, và kiểm thử các trường hợp dấu kết hợp, emoji, cờ và chuỗi có zero-width joiner.

## 4. Chọn đơn vị giới hạn theo mục đích

Không có một đơn vị độ dài đúng cho mọi trường. Hãy viết rõ hợp đồng của từng field:

| Mục đích | Đơn vị nên cân nhắc | Vì sao |
|---|---|---|
| Dung lượng HTTP body | Byte | Giao thức truyền tải và giới hạn parser đo dữ liệu theo byte |
| Kích thước file hoặc object | Byte | Storage quota và I/O phụ thuộc dung lượng |
| Tên hiển thị | Grapheme cluster, kèm giới hạn byte | Gần với trải nghiệm người dùng nhưng vẫn kiểm soát dung lượng lưu |
| Mã định danh ASCII | Số ký tự theo allowlist, đồng thời giới hạn byte | Tập ký tự đơn giản, dễ chuẩn hóa và so sánh |
| Nội dung văn bản | Grapheme hoặc code point theo yêu cầu sản phẩm, kèm byte limit | Cân bằng quy tắc nghiệp vụ và tài nguyên |
| Cột database hoặc message | Theo semantics của hệ quản trị và giới hạn byte thực tế | Tránh lỗi ghi, index hoặc vượt giới hạn truyền |
| Header HTTP | Byte và giới hạn parser/server | Header là dữ liệu giao thức, cần giới hạn kích thước rõ ràng |

Một field có thể cần hai điều kiện đồng thời, ví dụ tên hiển thị từ 1 đến 40 grapheme và không quá 160 byte UTF-8. Điều kiện grapheme giới hạn trải nghiệm và độ dài nghiệp vụ; điều kiện byte giới hạn tài nguyên và bảo đảm phù hợp với nơi lưu trữ.

Không nên chọn con số chỉ vì một framework có mặc định như vậy. Hãy dựa trên dữ liệu hợp lệ dự kiến, encoding, giới hạn database, kích thước request, chi phí xử lý, nhu cầu đa ngôn ngữ và khả năng tương thích của client.

## 5. Chuẩn hóa Unicode trước khi đếm khi hợp đồng yêu cầu

Unicode cho phép một số ký tự hiển thị giống nhau có nhiều biểu diễn. Ví dụ chữ có dấu có thể là một code point dựng sẵn hoặc một chuỗi gồm chữ cái và dấu kết hợp. Nếu ứng dụng đếm, so sánh hoặc lưu các dạng này mà không có chính sách, cùng một nội dung có thể có độ dài byte khác nhau hoặc tạo ra các khóa tìm kiếm không nhất quán.

Unicode Normalization cung cấp các dạng chuẩn phổ biến:

- **NFC:** chuẩn hóa theo dạng composition, kết hợp các chuỗi có thể tổ hợp thành dạng dựng sẵn.
- **NFD:** chuẩn hóa theo dạng decomposition, tách một số ký tự thành thành phần cơ bản và dấu kết hợp.
- **NFKC/NFKD:** ngoài canonical equivalence còn áp dụng compatibility mapping, có thể làm thay đổi các khác biệt có ý nghĩa trong một số ngữ cảnh.

Với tên hiển thị và văn bản thông thường, NFC thường là lựa chọn thực tế nếu sản phẩm muốn thống nhất dạng lưu. Không áp dụng NFKC một cách máy móc cho mọi dữ liệu: compatibility normalization có thể gộp các ký tự vốn được phân biệt trong nghiệp vụ, định danh hoặc nội dung pháp lý. Với mật khẩu, token, chữ ký và dữ liệu mà byte chính xác là một phần của giao thức, không tự ý chuẩn hóa nếu đặc tả không yêu cầu.

Thứ tự xử lý nên được xác định rõ: giải mã byte bằng encoding được chỉ định, từ chối chuỗi không hợp lệ theo chính sách, chuẩn hóa nếu miền dữ liệu yêu cầu, rồi đếm theo đơn vị của hợp đồng và kiểm tra byte của biểu diễn sẽ lưu hoặc truyền.

## 6. Đếm byte và ký tự trong mã

### JavaScript / Node.js

~~~js
function measureText(value) {
  const normalized = value.normalize('NFC');
  const codePoints = Array.from(normalized).length;
  const bytes = Buffer.byteLength(normalized, 'utf8');
  const graphemes = Array.from(
    new Intl.Segmenter(undefined, { granularity: 'grapheme' })
      .segment(normalized)
  ).length;

  return { normalized, codePoints, graphemes, bytes };
}

function validateDisplayName(value) {
  if (typeof value !== 'string') {
    throw new Error('displayName must be a string');
  }

  const measured = measureText(value);
  if (measured.graphemes < 1 || measured.graphemes > 40) {
    throw new Error('displayName must contain 1 to 40 characters');
  }
  if (measured.bytes > 160) {
    throw new Error('displayName exceeds the UTF-8 byte limit');
  }

  return measured.normalized;
}
~~~

Ví dụ trên dùng `Buffer.byteLength` ở Node.js. Trong trình duyệt, có thể dùng `new TextEncoder().encode(value).length` để đo số byte UTF-8. Với dữ liệu nhận trực tiếp dưới dạng byte, hãy dùng decoder UTF-8 có chế độ báo lỗi thay vì âm thầm thay chuỗi byte sai bằng ký tự thay thế rồi mới validate.

### Java

~~~java
import java.nio.charset.StandardCharsets;

String normalized = java.text.Normalizer.normalize(
    input, java.text.Normalizer.Form.NFC);

int codePoints = normalized.codePointCount(0, normalized.length());
int utf8Bytes = normalized.getBytes(StandardCharsets.UTF_8).length;

if (codePoints < 1 || codePoints > 40 || utf8Bytes > 160) {
    throw new IllegalArgumentException("displayName is outside allowed limits");
}
~~~

`String.length()` trong Java trả số UTF-16 code unit. `codePointCount` đếm code point; `getBytes(UTF_8).length` đo số byte khi encode UTF-8. Nếu hợp đồng yêu cầu grapheme cluster, cần dùng thư viện phân đoạn grapheme phù hợp thay vì `codePointCount`.

### Python

~~~python
import unicodedata

normalized = unicodedata.normalize("NFC", value)
code_points = len(normalized)
utf8_bytes = len(normalized.encode("utf-8"))

if not 1 <= code_points <= 40 or utf8_bytes > 160:
    raise ValueError("displayName is outside allowed limits")
~~~

Trong Python 3, `len(str)` đếm code point theo mô hình chuỗi của Python, không đếm grapheme cluster và không trả số byte UTF-8. Phải encode sang UTF-8 để đo dung lượng byte. Nếu dùng thư viện hoặc runtime khác, xác minh semantics trước khi áp dụng cùng một giới hạn.

## 7. Giới hạn byte ở giao thức và nơi lưu trữ

### HTTP và message body

`Content-Length` biểu thị số byte của message body theo giao thức, không phải số ký tự của JSON hoặc form. Khi nhận request streaming hoặc chunked, không phải lúc nào cũng có Content-Length để kiểm tra trước. Server phải đếm byte thực tế trong lúc đọc và dừng khi vượt giới hạn. Nếu có giải nén content encoding, cần giới hạn cả dữ liệu nhận vào và dữ liệu sau giải nén.

Đừng lấy số ký tự của chuỗi đã decode để thay thế body byte limit. Một JSON body chứa nhiều ký tự đa byte có thể chiếm nhiều byte hơn số code point; JSON escape như `\\uXXXX` lại có thể biểu diễn một code point bằng nhiều ký tự ASCII trên đường truyền. Đơn vị giới hạn phải gắn với đúng representation mà tầng đó nhận.

### Database và message broker

Semantics của kiểu chuỗi khác nhau giữa hệ quản trị cơ sở dữ liệu và cấu hình encoding/collation. Một giới hạn `VARCHAR(n)` có thể được định nghĩa theo ký tự trong một hệ thống, trong khi index, page hoặc giao thức truyền dữ liệu vẫn có giới hạn byte. Không giả định `n` luôn là số byte hoặc luôn là grapheme cluster.

Kiểm tra tài liệu của hệ quản trị, encoding cột, giới hạn index và driver. Nếu ứng dụng cần bảo đảm một field không quá 160 byte UTF-8, kiểm tra byte trước khi ghi và xử lý lỗi từ database như lớp bảo vệ cuối. Message broker cũng có giới hạn message size theo byte; serialize xong mới đo kích thước payload thực tế.

### Header, cookie và token

HTTP header và cookie có giới hạn kích thước theo server, proxy và client. Không đo bằng số ký tự hiển thị. Một giá trị Unicode có thể được chuyển thành percent encoding, Base64 hoặc encoding khác làm kích thước tăng thêm. Token và chữ ký thường có đặc tả byte chính xác; không chuẩn hóa hoặc chuyển encoding nếu giao thức không yêu cầu.

## 8. Tránh cắt chuỗi sai ranh giới

Cắt một chuỗi theo byte có thể tạo ra UTF-8 không hợp lệ nếu cắt giữa các byte của cùng một code point. Cắt theo UTF-16 code unit có thể tách cặp surrogate. Cắt theo code point vẫn có thể tách một grapheme gồm chữ và dấu kết hợp hoặc chuỗi emoji ghép.

Nếu cần rút ngắn nội dung hiển thị, nên cắt theo grapheme cluster và đồng thời bảo đảm kết quả không vượt byte limit:

~~~js
function truncateByGraphemeAndBytes(value, maxBytes) {
  const normalized = value.normalize('NFC');
  const segmenter = new Intl.Segmenter(undefined, {
    granularity: 'grapheme'
  });
  const encoder = new TextEncoder();

  let result = '';
  let usedBytes = 0;

  for (const { segment } of segmenter.segment(normalized)) {
    const segmentBytes = encoder.encode(segment).length;
    if (usedBytes + segmentBytes > maxBytes) break;
    result += segment;
    usedBytes += segmentBytes;
  }

  return result;
}
~~~

Đây là cách cắt cho nội dung hiển thị khi sản phẩm chấp nhận rút ngắn. Với mã định danh, token, chữ ký, dữ liệu tài chính hoặc nội dung cần toàn vẹn, thường nên từ chối giá trị vượt giới hạn thay vì tự cắt. Nếu cắt, phải xác định rõ việc cắt có làm thay đổi ý nghĩa hoặc tạo hai giá trị trùng nhau hay không.

Không cắt byte bằng cách lấy một prefix tùy ý rồi decode với chế độ thay ký tự lỗi. Cách đó có thể tạo dữ liệu khác với input, gây sai chữ ký, sai khóa tra cứu hoặc che giấu lỗi encoding.

## 9. Tác động bảo mật khi nhầm byte với ký tự

Nhầm đơn vị độ dài có thể tạo ra nhiều lỗi thực tế:

| Lỗi | Tác động | Biện pháp |
|---|---|---|
| Client đếm ký tự, server giới hạn byte | Dữ liệu hợp lệ với giao diện bị từ chối bất ngờ | Công bố rõ đơn vị; dùng cùng quy tắc đo ở client/server khi phù hợp |
| Server chỉ đếm code point, database giới hạn byte | Lỗi ghi, rollback hoặc dữ liệu bị cắt ở tầng lưu trữ | Kiểm tra cả code point/grapheme và byte UTF-8 trước khi ghi |
| Một service normalize, service khác không | Khóa, so sánh hoặc kiểm tra độ dài không nhất quán | Thống nhất normalization theo miền dữ liệu và phiên bản |
| Cắt chuỗi giữa code point hoặc grapheme | Văn bản lỗi, ký tự thay thế hoặc nội dung thay đổi | Từ chối hoặc cắt theo ranh giới Unicode đúng |
| Chỉ giới hạn ký tự, không giới hạn byte | Payload lớn có thể làm tăng RAM, I/O và dung lượng lưu | Đặt byte limit ở request, field và storage |
| Đếm byte trên encoding khác với encoding lưu | Dự đoán sai dung lượng thực tế | Đo sau khi encode bằng charset được quy định |
| Tự thay ký tự UTF-8 sai bằng U+FFFD | Giá trị sau decode khác dữ liệu gửi, có thể ảnh hưởng so sánh và chữ ký | Dùng decoder strict khi hợp đồng yêu cầu UTF-8 hợp lệ |

Một request có thể qua nhiều tầng với cách đo khác nhau. Ví dụ gateway đếm byte HTTP, ứng dụng đếm grapheme của tên, database áp giới hạn cột và message broker áp giới hạn message. Cần đặt từng giới hạn tại tầng tương ứng và kiểm tra sự nhất quán của biểu diễn đi qua các tầng.

## 10. Checklist thiết kế và kiểm thử

- [ ] Với mỗi field, ghi rõ giới hạn theo byte, code unit, code point hay grapheme cluster.
- [ ] Xác định encoding dùng trên đường truyền và nơi lưu, thường là UTF-8 cho nội dung web hiện đại.
- [ ] Đo byte sau khi chuyển sang encoding thực tế sẽ truyền hoặc lưu.
- [ ] Dùng đơn vị phù hợp cho trải nghiệm người dùng; không coi JavaScript `.length` là số ký tự hiển thị.
- [ ] Chuẩn hóa Unicode chỉ khi quy tắc miền dữ liệu yêu cầu; thống nhất giữa các service.
- [ ] Không áp dụng compatibility normalization cho password, token, chữ ký hoặc định danh nếu đặc tả không cho phép.
- [ ] Từ chối byte sequence sai encoding khi hợp đồng yêu cầu dữ liệu hợp lệ; không âm thầm thay thế rồi tiếp tục.
- [ ] Đặt giới hạn byte cho HTTP body, từng field, file, header, database và message.
- [ ] Kiểm tra cả giới hạn grapheme/code point và byte khi một field có cả yêu cầu UX lẫn storage.
- [ ] Tránh cắt chuỗi giữa UTF-8 sequence, surrogate pair hoặc grapheme cluster.
- [ ] Kiểm thử ASCII, tiếng Việt có dấu, dạng Unicode dựng sẵn/kết hợp, emoji, cờ, skin tone và chuỗi zero-width joiner.
- [ ] Kiểm thử đúng ngưỡng, vượt một byte, vượt một grapheme, chuỗi rỗng và chuỗi rất dài.
- [ ] Đồng bộ semantics giữa client, server, database, queue và dịch vụ downstream.

Khi một yêu cầu nói “tối đa 40 ký tự”, hãy xác định đó là 40 grapheme, 40 code point hay 40 code unit. Khi một yêu cầu nói “không quá 160 byte”, hãy đo byte sau khi encode bằng charset thực tế. Ghi rõ cả hai nếu field cần đáp ứng cả trải nghiệm người dùng và giới hạn tài nguyên; nhờ vậy ứng dụng tránh từ chối bất ngờ, lỗi lưu trữ và xử lý sai dữ liệu Unicode.
