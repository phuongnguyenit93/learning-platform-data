# Không cắt chuỗi giữa một code point

Giới hạn độ dài là một phần của kiểm soát input, nhưng thao tác cắt chuỗi có thể làm hỏng dữ liệu nếu ứng dụng hiểu sai cách Unicode được biểu diễn. Một ký tự người dùng nhìn thấy có thể gồm nhiều code point; một code point có thể chiếm nhiều code unit trong UTF-16 hoặc nhiều byte trong UTF-8. Nếu cắt theo chỉ số hoặc giới hạn byte mà không hiểu đơn vị đang đếm, ứng dụng có thể tạo chuỗi chứa surrogate không hợp lệ, byte UTF-8 không hoàn chỉnh hoặc tách một ký tự hiển thị thành nhiều mảnh.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học này giải thích cách giới hạn và cắt chuỗi tại ranh giới Unicode hợp lệ. Mục tiêu là giữ dữ liệu nhất quán khi nhận input, chuẩn hóa, lưu trữ và xuất ra HTML, API, log hoặc tệp; tránh lỗi xác thực, sai lệch định danh, hỏng nội dung và các tình huống bị lợi dụng do tầng ứng dụng và tầng lưu trữ diễn giải độ dài khác nhau.

## 1. Bốn đơn vị độ dài cần phân biệt

Khi nói một chuỗi có độ dài bao nhiêu, cần nói rõ đang đếm đơn vị nào:

| Đơn vị | Ý nghĩa | Ví dụ |
|---|---|---|
| Byte | Đơn vị lưu trữ hoặc truyền tải trong encoding cụ thể. | Một ký tự ASCII chiếm 1 byte UTF-8; một ký tự ngoài ASCII có thể chiếm nhiều byte. |
| Code unit | Đơn vị cơ bản của encoding nội bộ. JavaScript và Java dùng UTF-16 code unit. | Một ký tự ngoài BMP thường dùng một cặp surrogate gồm 2 code unit. |
| Unicode code point | Một giá trị mã Unicode; code point hợp lệ cho văn bản Unicode không bao gồm vùng surrogate. | Một emoji ngoài BMP là một code point nhưng 2 UTF-16 code unit. |
| Grapheme cluster | Một đơn vị gần với ký tự mà người dùng cảm nhận khi đọc. | Chữ có dấu kết hợp hoặc emoji gia đình có thể gồm nhiều code point. |

Các khái niệm này không thể thay thế nhau. Giới hạn database có thể được tính theo byte hoặc ký tự tùy engine và kiểu cột; API có thể quy định số code point; giao diện thường cần giới hạn grapheme cluster để không cắt đôi một ký tự hiển thị. Nếu tài liệu API chỉ nói “tối đa 100 ký tự” mà không định nghĩa ký tự là gì, client, backend và database có thể áp dụng các cách đếm khác nhau.

### 1.1. Code point và Unicode scalar value

Unicode gán mã cho các code point từ U+0000 đến U+10FFFF. Vùng U+D800 đến U+DFFF được dành cho surrogate trong UTF-16 và không phải Unicode scalar value độc lập. Một scalar value là code point ngoài vùng surrogate.

UTF-16 biểu diễn code point thuộc BMP bằng một code unit, ngoại trừ vùng surrogate không hợp lệ khi đứng riêng. Code point ngoài BMP được biểu diễn bằng một cặp: high surrogate và low surrogate. Nếu cắt giữa hai code unit của cặp này, chuỗi kết quả chứa một surrogate đơn lẻ và không còn biểu diễn một scalar value hợp lệ.

### 1.2. Grapheme cluster là gì?

Một grapheme cluster có thể chứa một code point hoặc nhiều code point. Ví dụ:

- Chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một chữ cái cộng dấu kết hợp.
- Emoji có thể ghép với modifier màu da.
- Cờ quốc gia thường gồm hai regional indicator code point.
- Emoji gia đình hoặc nghề nghiệp có thể gồm nhiều emoji nối bằng zero-width joiner (ZWJ).

Do đó, cắt ở ranh giới code point vẫn có thể tách một grapheme cluster. Với tên hiển thị, tiêu đề hoặc văn bản trong giao diện, thường cần cắt theo grapheme cluster. Với một giao thức yêu cầu số Unicode scalar value, cắt theo code point là đúng hợp đồng. Với giới hạn truyền tải hoặc lưu trữ, cần tính byte của encoding thực tế.

## 2. Vì sao cắt giữa code point gây lỗi?

JavaScript và Java sử dụng UTF-16 code unit làm chỉ số chuỗi. Trong JavaScript, String.length trả về số code unit; slice, substring và charAt cũng thao tác theo chỉ số code unit. Một emoji ngoài BMP thường có length bằng 2. Cắt một code unit có thể tách cặp surrogate:

~~~js
const text = "A🚀B";

console.log(text.length);       // 4 UTF-16 code units
console.log(text.slice(0, 2));  // "A" và high surrogate của emoji
~~~

Kết quả của slice(0, 2) kết thúc ở giữa cặp surrogate của emoji. Một số API sau đó có thể thay surrogate đơn bằng U+FFFD, từ chối dữ liệu hoặc xử lý khác nhau. Khi dữ liệu đi qua JSON serializer, database driver, logger hoặc hệ thống khác, biểu diễn có thể thay đổi; việc so sánh, ký số hoặc đối chiếu dữ liệu có thể không còn khớp.

Trong các ngôn ngữ khác, rủi ro xuất hiện ở đơn vị khác:

- Java: String.length và substring dùng UTF-16 code unit, vì vậy có thể tách surrogate pair.
- Go: string là chuỗi byte UTF-8; cắt bằng byte index có thể chia giữa các byte của một rune. Dùng rune iteration nếu cần ranh giới code point, hoặc thư viện grapheme nếu cần ranh giới hiển thị.
- Rust: str là UTF-8 hợp lệ; cắt bằng byte index chỉ được phép tại ranh giới ký tự UTF-8, nếu không sẽ panic. char iteration đi theo Unicode scalar value, không phải grapheme cluster.
- Python 3: chỉ số str đi theo code point, nên không cắt giữa UTF-16 surrogate pair theo cách thông thường; nhưng vẫn có thể cắt giữa base character và combining mark hoặc các thành phần emoji của một grapheme cluster. Khi cắt bytes đã encode UTF-8, vẫn có thể tạo chuỗi byte không hợp lệ.

## 3. Chọn đơn vị cắt theo mục đích

| Mục đích | Đơn vị phù hợp | Lưu ý |
|---|---|---|
| Giới hạn số Unicode scalar value theo hợp đồng API | Code point | Không tách surrogate pair; có thể tách grapheme cluster. |
| Truncate tên hoặc nội dung hiển thị | Grapheme cluster | Giữ nguyên ký tự người dùng cảm nhận; vẫn cần giới hạn byte riêng nếu có. |
| Giới hạn kích thước payload hoặc cột lưu theo byte | Byte trong encoding được chỉ định | Chỉ cắt ở ranh giới code point của encoding, thường là UTF-8. |
| Giới hạn bộ nhớ nội bộ theo UTF-16 | Code unit/byte bộ nhớ theo runtime | Không dùng đơn vị này làm “số ký tự” hiển thị. |
| Giới hạn ID, token, chữ ký hoặc mật khẩu | Theo hợp đồng chính xác; thường reject thay vì truncate | Không cắt âm thầm vì có thể tạo va chạm hoặc thay đổi giá trị xác thực. |

Trước khi triển khai, hãy xác định:

1. Dữ liệu được decode thành encoding nào ở boundary?
2. Hệ thống cần giới hạn theo byte, code point hay grapheme cluster?
3. Việc vượt giới hạn sẽ bị từ chối hay được truncate?
4. Nếu truncate, dữ liệu có thể được dùng làm identifier, secret, path, token hoặc nội dung có ý nghĩa bảo mật không?
5. Database, API và client có cùng cách tính độ dài không?

## 4. Cắt theo code point trong JavaScript

String iterator của JavaScript đi theo code point, vì vậy có thể dùng spread hoặc Array.from để cắt mà không chia surrogate pair:

~~~js
function truncateCodePoints(value, maxCodePoints) {
  if (!Number.isInteger(maxCodePoints) || maxCodePoints < 0) {
    throw new RangeError("maxCodePoints phải là số nguyên không âm");
  }

  return Array.from(value).slice(0, maxCodePoints).join("");
}

const input = "A🚀B";
console.log(truncateCodePoints(input, 2)); // "A🚀"
~~~

Hàm này giới hạn theo code point, không theo grapheme cluster và không theo UTF-8 byte. Array.from tạo một mảng trung gian có kích thước tỷ lệ với chuỗi đầu vào; với input rất lớn, hãy giới hạn byte và độ dài trước khi tạo mảng hoặc dùng vòng lặp có giới hạn.

Có thể tránh tạo mảng toàn bộ bằng cách lặp qua code point và dừng khi đủ số lượng:

~~~js
function takeCodePoints(value, maxCodePoints) {
  if (!Number.isInteger(maxCodePoints) || maxCodePoints < 0) {
    throw new RangeError("maxCodePoints phải là số nguyên không âm");
  }

  let result = "";
  let count = 0;
  for (const codePoint of value) {
    if (count === maxCodePoints) break;
    result += codePoint;
    count += 1;
  }
  return result;
}
~~~

Vòng lặp for...of duyệt theo code point. Tuy nhiên, chuỗi JavaScript có thể chứa lone surrogate nếu được tạo từ nguồn không phải UTF-8 hợp lệ hoặc từ thao tác nội bộ. Code point iteration không tự biến lone surrogate thành scalar value hợp lệ. Nếu hợp đồng yêu cầu Unicode well-formed, hãy kiểm tra hoặc từ chối chuỗi có surrogate đơn lẻ trước khi dùng.

### 4.1. Kiểm tra chuỗi UTF-16 well-formed

Ở runtime hỗ trợ String.prototype.isWellFormed, có thể kiểm tra:

~~~js
function requireWellFormedUnicode(value) {
  if (typeof value !== "string" || !value.isWellFormed()) {
    throw new TypeError("Chuỗi không phải Unicode well-formed");
  }
  return value;
}
~~~

Nếu cần hỗ trợ runtime cũ, dùng thư viện hoặc hàm kiểm tra surrogate pair đã được kiểm chứng. Không tự xóa các code unit đáng ngờ mà không có chính sách, vì biến đổi có thể làm thay đổi định danh hoặc nội dung. Với dữ liệu nhận qua UTF-8, có thể decode ở chế độ fatal để từ chối byte sequence không hợp lệ thay vì âm thầm thay bằng ký tự thay thế.

~~~js
const decoder = new TextDecoder("utf-8", { fatal: true });
const decodedText = decoder.decode(requestBytes);
~~~

Ở chế độ `fatal: true`, decoder ném lỗi nếu byte sequence không phải UTF-8 hợp lệ. Ứng dụng cần bắt lỗi ở boundary và trả phản hồi validation phù hợp.

## 5. Cắt theo grapheme cluster cho nội dung hiển thị

Khi hiển thị tên, nhãn hoặc đoạn văn bản, cắt theo grapheme cluster thường đem lại kết quả phù hợp hơn cho người dùng. JavaScript cung cấp Intl.Segmenter:

~~~js
function truncateGraphemes(value, maxGraphemes, locale = "und") {
  if (!Number.isInteger(maxGraphemes) || maxGraphemes < 0) {
    throw new RangeError("maxGraphemes phải là số nguyên không âm");
  }

  const segmenter = new Intl.Segmenter(locale, {
    granularity: "grapheme"
  });

  let result = "";
  let count = 0;
  for (const item of segmenter.segment(value)) {
    if (count === maxGraphemes) break;
    result += item.segment;
    count += 1;
  }
  return result;
}

const label = "👩‍💻abc";
console.log(truncateGraphemes(label, 1)); // Giữ nguyên emoji ghép đầu tiên
~~~

Intl.Segmenter phân đoạn theo quy tắc grapheme của Unicode mà runtime hỗ trợ. Kết quả có thể phụ thuộc phiên bản Unicode trong runtime; nếu client và server cần kết quả giống hệt, hãy thống nhất thư viện/phiên bản hoặc để server là nguồn quyết định. Grapheme cluster là đơn vị gần với ký tự hiển thị, không phải đơn vị byte hay giới hạn lưu trữ.

Không nên dùng code point count để giới hạn tên hiển thị rồi giả định giao diện sẽ không cắt giữa ký tự cảm nhận. Ví dụ một chữ cái cộng combining mark có thể là hai code point nhưng một grapheme; emoji có ZWJ có thể gồm nhiều code point. Cắt theo code point có thể để lại dấu kết hợp hoặc một phần chuỗi emoji.

## 6. Cắt theo giới hạn byte UTF-8

Khi giao thức hoặc storage đặt giới hạn byte, phải tính byte sau khi encode theo encoding đã thỏa thuận. Không dùng String.length để ước lượng số byte UTF-8. Một ký tự ASCII thường chiếm một byte, ký tự Latin có dấu thường chiếm nhiều byte hơn, còn nhiều code point ngoài BMP chiếm bốn byte.

Ví dụ JavaScript giới hạn UTF-8 byte nhưng chỉ thêm từng code point hoàn chỉnh:

~~~js
function truncateUtf8Bytes(value, maxBytes) {
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 0) {
    throw new RangeError("maxBytes phải là số nguyên không âm");
  }
  if (!value.isWellFormed()) {
    throw new TypeError("Chuỗi phải là Unicode well-formed");
  }

  const encoder = new TextEncoder();
  let result = "";
  let usedBytes = 0;

  for (const codePoint of value) {
    const codePointBytes = encoder.encode(codePoint).length;
    if (usedBytes + codePointBytes > maxBytes) break;
    result += codePoint;
    usedBytes += codePointBytes;
  }

  return result;
}
~~~

Ví dụ giả định runtime hỗ trợ isWellFormed và TextEncoder. Hàm chỉ cắt ở ranh giới code point, vì vậy không tạo UTF-8 sequence bị cắt giữa byte hoặc UTF-16 surrogate pair. Nó vẫn có thể cắt giữa một grapheme cluster. Nếu đây là nội dung hiển thị, cần kết hợp phân đoạn grapheme và tính byte cho từng cluster; chỉ thêm cả cluster khi toàn bộ cluster vừa giới hạn byte.

Nếu muốn từ chối thay vì truncate, tính byte của toàn giá trị và báo lỗi khi vượt giới hạn. Với identifier, token, mật khẩu, chữ ký, tên tệp hoặc dữ liệu dùng để đối chiếu, reject thường an toàn hơn truncate vì cắt có thể tạo hai input khác nhau thành cùng một giá trị.

### 6.1. Vì sao không cắt bytes rồi decode lại?

Giả sử một code point UTF-8 chiếm ba byte nhưng hệ thống chỉ còn ngân sách hai byte. Nếu lấy hai byte đầu rồi decode, decoder có thể từ chối hoặc chèn U+FFFD. Nếu tầng khác dùng chế độ thay thế, chuỗi đã lưu có thể khác chuỗi ban đầu. Điều này tạo sai lệch giữa validation, lưu trữ và so sánh.

Không nên:

~~~js
const bytes = new TextEncoder().encode(value);
const shortened = bytes.slice(0, maxBytes);
const result = new TextDecoder().decode(shortened);
~~~

Đoạn trên có thể cắt giữa một UTF-8 sequence. Hãy duyệt theo code point hoặc grapheme cluster, tính byte cho từng đơn vị và chỉ thêm toàn bộ đơn vị khi vừa giới hạn.

## 7. Chuẩn hóa Unicode và kiểm tra độ dài

Một chuỗi có thể có nhiều biểu diễn Unicode tương đương về mặt hiển thị. Ví dụ, một ký tự có dấu có thể được biểu diễn bằng code point dựng sẵn hoặc chữ cái cộng combining mark. Nếu nghiệp vụ muốn xem chúng là tương đương, có thể chuẩn hóa về NFC trước khi so sánh và kiểm tra các giới hạn có ý nghĩa.

~~~js
const canonicalName = requireWellFormedUnicode(suppliedName).normalize("NFC");
const codePointCount = Array.from(canonicalName).length;

if (codePointCount > MAX_NAME_CODE_POINTS) {
  throw new RangeError("Tên vượt giới hạn");
}
~~~

Quy tắc phải nhất quán giữa các tầng. Nếu kiểm tra độ dài trước normalize nhưng lưu sau normalize, số code point có thể thay đổi. Nếu database hoặc một dịch vụ khác tự normalize theo quy tắc khác, giá trị có thể lệch. Hãy quy định normalization form cho từng trường và kiểm tra sau canonicalization.

Không chuẩn hóa mọi chuỗi một cách vô điều kiện. Với mật khẩu, token, chữ ký, checksum hoặc dữ liệu mà byte chính xác là một phần của giao thức, tự ý normalize có thể làm thay đổi bí mật hoặc làm chữ ký không còn hợp lệ. Tuân thủ hợp đồng của hệ thống xác thực và giao thức; nếu không có quy định cho phép normalization, không tự thêm.

Đối với input UTF-8, decoder nên có chính sách rõ ràng với chuỗi byte không hợp lệ. Ở boundary nhạy cảm, thường nên từ chối malformed UTF-8 thay vì thay byte sai bằng U+FFFD rồi tiếp tục validation. Nếu các tầng dùng decoder khác chế độ, cùng một payload có thể trở thành các chuỗi khác nhau.

## 8. Tránh truncate các giá trị định danh và bảo mật

Truncate là biến đổi mất dữ liệu. Nó phù hợp cho một số nội dung hiển thị, nhưng nguy hiểm nếu áp dụng âm thầm cho giá trị được dùng để nhận diện hoặc cấp quyền.

| Loại dữ liệu | Hành vi nên ưu tiên | Lý do |
|---|---|---|
| Tên hiển thị, mô tả, tiêu đề | Có thể truncate theo grapheme cluster nếu sản phẩm cho phép. | Tránh cắt giữa ký tự hiển thị. |
| Tên đăng nhập, email, tenant key | Thường từ chối nếu vượt giới hạn đã công bố. | Truncate có thể tạo va chạm hoặc đổi định danh. |
| Mật khẩu, token, API key, chữ ký | Không truncate; áp dụng hợp đồng độ dài và từ chối input vượt giới hạn. | Cắt có thể làm thay đổi bí mật hoặc khiến hai giá trị khác nhau được coi là một. |
| Tên tệp và đường dẫn | Canonicalize, validate và dùng tên lưu trữ do server tạo; không cắt tùy tiện. | Có thể thay đổi extension, đường dẫn hoặc tạo va chạm. |
| Nội dung log | Giới hạn có chủ đích theo byte/code point và đánh dấu phần bị lược bỏ. | Ngăn log flooding nhưng giữ khả năng điều tra. |
| Dữ liệu ký số hoặc checksum | Giữ nguyên byte theo giao thức; từ chối sai định dạng. | Normalization hoặc truncation làm chữ ký không khớp. |

Nếu truncate nội dung hiển thị, nên ghi rõ đây là bản trình bày rút gọn; giữ giá trị đầy đủ ở nơi lưu trữ có kiểm soát nếu nghiệp vụ cần. Không dùng chuỗi đã truncate làm khóa database hoặc căn cứ authorization.

## 9. Kiểm tra độ dài ở các tầng hệ thống

Một ứng dụng thường có nhiều nơi áp dụng giới hạn:

- Gateway giới hạn request body theo byte.
- Parser và validator giới hạn số byte, code point hoặc độ dài trường.
- Business layer áp dụng giới hạn theo nghiệp vụ.
- Database có giới hạn cột, collation và encoding.
- API serializer chuyển chuỗi thành JSON hoặc một định dạng khác.
- Giao diện truncate nội dung để hiển thị.

Các tầng cần thống nhất ý nghĩa giới hạn. Ví dụ, nếu API cho phép tối đa 100 code point nhưng database column chỉ chứa tối đa 100 byte UTF-8, tên có dấu hoặc emoji có thể bị lỗi khi lưu. Nếu validator đếm UTF-16 code unit trong khi database đếm code point, một input có thể qua validation nhưng thất bại hoặc bị cắt ở tầng lưu trữ.

Hãy phân biệt giới hạn đầu vào và giới hạn trình bày. Validator nên quyết định dữ liệu có được phép lưu hay không; UI có thể rút gọn bản hiển thị nhưng không được âm thầm thay đổi giá trị gốc. Database truncation tự động cần được tắt hoặc xử lý rõ theo khả năng của engine; không dựa vào hành vi cắt ngầm.

## 10. Kiểm thử chuỗi Unicode ở ranh giới

Kiểm thử phải có dữ liệu ASCII, ký tự BMP, ký tự ngoài BMP, combining mark, emoji ghép và dữ liệu malformed. Với mỗi trường, kiểm tra đơn vị độ dài đúng theo hợp đồng.

| Nhóm | Ví dụ cần thử | Kết quả mong đợi |
|---|---|---|
| ASCII | Chuỗi chỉ gồm ký tự ASCII tại max - 1, max và max + 1. | Độ dài và byte count đúng. |
| UTF-16 surrogate pair | Emoji ngoài BMP ở ngay vị trí cắt. | Không có high/low surrogate đơn lẻ trong kết quả. |
| Combining mark | Chữ cái cộng dấu kết hợp. | Grapheme truncation giữ trọn cụm; code point count được hiểu riêng. |
| ZWJ emoji | Emoji nghề nghiệp hoặc gia đình. | Không cắt giữa các thành phần của grapheme khi dùng cho UI. |
| Regional indicators | Emoji cờ gồm cặp regional indicator. | Cắt theo grapheme không để lại nửa cờ. |
| UTF-8 byte limit | Ký tự 1, 2, 3 và 4 byte ở sát giới hạn. | Không tạo byte sequence thiếu; kết quả nằm trong ngân sách byte. |
| Malformed UTF-8 / lone surrogate | Byte sequence sai hoặc surrogate đơn lẻ. | Từ chối hoặc xử lý theo chính sách rõ ràng; không biến đổi âm thầm. |
| Unicode normalization | NFC và NFD của cùng nội dung. | So sánh và giới hạn nhất quán theo quy tắc trường. |
| Identifier / secret | Hai giá trị khác nhau có cùng prefix trong giới hạn. | Không truncate để biến thành cùng identifier hoặc secret. |
| Round trip | Nhận, normalize, lưu, đọc và serialize. | Không mất code point hoặc thay đổi ngoài hợp đồng. |

Nên kiểm thử trên đúng runtime, database, driver và thư viện segmentation được triển khai. Nếu nhiều client gửi dữ liệu, cần test round-trip từ từng client vì cách đếm length của ngôn ngữ có thể khác nhau.

## 11. Checklist review

1. Giới hạn đang được tính theo byte, UTF-16 code unit, code point hay grapheme cluster?
2. Đơn vị đó có phù hợp mục đích nghiệp vụ và hợp đồng API không?
3. Thao tác cắt có thể chia surrogate pair hoặc UTF-8 sequence không?
4. Nội dung hiển thị có cần truncate theo grapheme cluster thay vì code point không?
5. Có kiểm tra malformed UTF-8 hoặc lone surrogate theo chính sách không?
6. Unicode normalization có được quy định cho trường này và validation có chạy sau canonicalization không?
7. Có đang truncate âm thầm identifier, password, token, filename hoặc dữ liệu ký số không?
8. Gateway, backend, database, serializer và client có thống nhất giới hạn không?
9. Byte limit có được tính sau encoding thực tế và trước khi ghi hoặc truyền không?
10. Kiểm thử có bao gồm surrogate pair, combining mark, ZWJ, regional indicator và các biên độ dài không?

Khi cắt chuỗi Unicode well-formed, hãy xác định đúng đơn vị cần giới hạn rồi chỉ cắt tại ranh giới hợp lệ của đơn vị đó. Code point boundary bảo vệ cấu trúc Unicode scalar; grapheme boundary giữ nguyên ký tự người dùng cảm nhận; UTF-8 byte boundary bảo vệ giới hạn truyền tải và lưu trữ. Với dữ liệu định danh hoặc bảo mật, từ chối giá trị vượt giới hạn thường an toàn hơn việc cắt âm thầm.
