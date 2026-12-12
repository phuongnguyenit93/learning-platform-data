# Decode cookie đúng một lần

## Mục tiêu

Cookie là dữ liệu do client gửi lại trong HTTP request. Ứng dụng có thể dùng cookie để mang session identifier, preference, CSRF token hoặc một giá trị nghiệp vụ có định dạng riêng. Cookie value mặc định là dữ liệu opaque theo hợp đồng cookie; bản thân HTTP không quy định rằng mọi cookie value đều phải percent-decode. Một số ứng dụng chọn percent-encode giá trị trước khi gửi, một số dùng Base64URL hoặc token đã ký, còn một số dùng chuỗi ngẫu nhiên không cần decode.

Lỗi xuất hiện khi nhiều lớp cùng giải mã một giá trị, hoặc khi ứng dụng giải mã toàn bộ Cookie header trước khi phân tách từng cặp name-value. Một lần decode có thể biến ký tự mã hóa thành dấu phân cách, dấu chấm, dấu gạch chéo hoặc ký tự điều khiển. Nếu lớp tiếp theo tiếp tục decode hoặc parse lại, dữ liệu có thể được hiểu khác với kiểm tra ban đầu. Điều này có thể gây bypass validation, nhầm lẫn session, sai quyền truy cập, path confusion hoặc parser differential.

Quy tắc cần áp dụng là xác định chính xác định dạng cookie, parse header theo ranh giới cookie trước, rồi chỉ decode giá trị được định nghĩa là encoded đúng một lần tại một boundary có chủ sở hữu. Sau đó, các lớp tiếp theo nhận giá trị đã chuẩn hóa và không decode lại. Nếu cookie là opaque token, Base64URL hoặc định dạng đã được thư viện xử lý, không tự áp dụng URL decoder.

Sau bài học, người học có thể:

1. Giải thích vì sao cookie value mặc định không phải URL string và không tự động cần decode.
2. Phân biệt Cookie request header với Set-Cookie response header.
3. Parse cookie trước khi decode giá trị và tránh thay đổi delimiter của header.
4. Xác định định dạng cookie và chọn đúng decoder, hoặc không decode nếu không cần.
5. Thực hiện strict percent-decoding đúng một lần và từ chối encoding lỗi.
6. Tránh double decode giữa proxy, framework, middleware và business code.
7. Xác định thứ tự decode, canonicalization, signature verification và validation theo hợp đồng.
8. Kiểm thử cookie có ký tự đặc biệt, encoding lồng nhau, duplicate name và các đường xử lý thực tế.

## 1. Cookie value là dữ liệu opaque theo hợp đồng

### 1.1. HTTP không yêu cầu mọi cookie value phải percent-decode

Cookie được trao đổi qua hai header có mục đích khác nhau:

~~~http
Set-Cookie: session_id=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cookie: session_id=opaque-value; theme=dark
~~~

Set-Cookie là response header do server gửi để tạo hoặc cập nhật cookie. Cookie là request header mà user agent gửi lại các cặp cookie name-value phù hợp. Các thuộc tính như Path, Domain, Secure, HttpOnly, SameSite, Expires và Max-Age thuộc Set-Cookie; chúng không được gửi lại như các thuộc tính của từng cặp cookie trong Cookie request header.

HTTP cookie format giới hạn tập ký tự hợp lệ trong cookie name và cookie value. Nhưng nó không nói rằng mọi value phải là URL-encoded. Ứng dụng và thư viện có thể chọn một encoding riêng, vì vậy phải biết hợp đồng của cookie trước khi decode.

Ví dụ các dạng value khác nhau:

| Dạng cookie value | Cách xử lý |
|---|---|
| Session identifier ngẫu nhiên chỉ gồm ký tự an toàn | Dùng như opaque identifier; không URL-decode |
| Base64URL token | Giải mã Base64URL chỉ khi cần đọc payload theo định dạng; không percent-decode tùy tiện |
| JWT hoặc token có cấu trúc | Dùng thư viện token; không tự URL-decode các segment |
| Giá trị do ứng dụng percent-encode | Percent-decode đúng một lần theo hợp đồng |
| Chuỗi preference đơn giản | Parse theo schema đã định nghĩa; không decode nếu không được encode |
| Cookie đã được framework parser decode | Không gọi decoder lần thứ hai |

Không suy luận định dạng từ việc value có dấu phần trăm hoặc trông giống URL. Hãy xác định rõ nơi tạo cookie, encoder được dùng và parser ở server.

### 1.2. Cookie không phải query string hoặc form field

Cookie request header thường có dạng các cặp name-value được phân tách bằng dấu chấm phẩy. Nó không có semantics của query string hoặc application/x-www-form-urlencoded.

Một điểm khác biệt quan trọng: trong form-urlencoded, dấu cộng có thể được hiểu là khoảng trắng. Với percent-decoding thông thường của cookie theo hợp đồng encodeURIComponent, dấu cộng không tự động biến thành khoảng trắng. Dùng nhầm form decoder có thể làm thay đổi dữ liệu.

Không dùng query-string parser hoặc form parser cho Cookie header chỉ vì cả hai đều chứa name-value. Dùng cookie parser phù hợp với HTTP cookie syntax và xác minh behavior decode của thư viện đó.

### 1.3. Phân biệt tên cookie và giá trị cookie

Cookie name là token xác định cookie; cookie value là dữ liệu gắn với tên đó. Không tự percent-decode cookie name nếu hợp đồng không quy định. Không tự lowercase hoặc thay đổi tên cookie khi tra cứu nếu ứng dụng coi tên là định danh phân biệt chính xác.

Chính sách nên xác định:

- Tên cookie nào được ứng dụng sử dụng.
- Cookie nào là session, preference, CSRF hoặc chức năng khác.
- Dạng value được chấp nhận cho từng tên.
- Có cần percent-decoding, Base64URL decoding hay không.
- Decoder nào sở hữu thao tác đó.
- Giới hạn độ dài và quy tắc validation sau decode.

Không áp dụng cùng một decoder cho tất cả cookie chỉ vì chúng nằm trong cùng header.

## 2. Parse header trước, decode value sau

### 2.1. Không decode toàn bộ Cookie header

Cookie header chứa nhiều cặp name-value và dấu phân cách. Nếu decode toàn bộ header trước khi parse, một giá trị có chứa delimiter được percent-encode có thể trở thành delimiter thật.

Ví dụ, một ứng dụng lưu preference có giá trị được percent-encode:

~~~http
Cookie: prefs=theme%3Ddark%3Bmode%3Dcompact; session_id=abc123
~~~

Nếu decode toàn bộ header trước, chuỗi có thể trở thành:

~~~text
prefs=theme=dark;mode=compact; session_id=abc123
~~~

Dấu chấm phẩy vốn nằm bên trong value nay có thể bị parser hiểu là ranh giới cookie mới. Cấu trúc header đã bị thay đổi trước khi parser nhận diện các cặp cookie.

Quy trình đúng:

1. Nhận raw Cookie header từ HTTP server.
2. Parse header theo cookie grammar bằng thư viện phù hợp.
3. Lấy đúng cookie name và raw value tương ứng.
4. Xác định cookie đó có cần decode theo hợp đồng không.
5. Nếu có, decode value đúng một lần.
6. Validate kết quả và chuyển tiếp dưới dạng giá trị có kiểu.
7. Không ghép lại thành header rồi parse lần nữa.

### 2.2. Dùng cookie parser, không tự tách bằng chuỗi

Không tự viết parser bằng cách split toàn header rồi tự xử lý dấu bằng, dấu nháy và khoảng trắng. Hãy dùng parser cookie chuẩn của nền tảng hoặc thư viện được duy trì. Xác minh thư viện xử lý:

- Nhiều cookie trong cùng header.
- Cookie header được truyền thành nhiều field hoặc được server kết hợp.
- Khoảng trắng quanh delimiter.
- Giá trị không hợp lệ hoặc malformed.
- Cookie name trùng lặp.
- Có tự percent-decode value hay không.
- Cách báo lỗi khi decoding thất bại.

Không giả định mọi framework có behavior giống nhau. Có thư viện tự decode giá trị theo mặc định, có thư viện giữ nguyên raw value. Nếu không biết parser đã làm gì, không thể quyết định có nên decode thêm.

### 2.3. Duplicate cookie name cần chính sách rõ

Browser có thể gửi nhiều cookie cùng tên khi các cookie được tạo với Path hoặc Domain khác nhau. Request Cookie header không mang lại đầy đủ thông tin Path/Domain của từng cookie. Vì vậy, backend có thể nhận các cặp cùng tên nhưng không thể luôn xác định cookie nào là cookie dự định.

Với cookie nhạy cảm như session hoặc quyền truy cập:

- Tránh phát hành cùng tên cookie ở nhiều Path/Domain không cần thiết.
- Dùng cấu hình Path và Domain nhất quán.
- Xác định rõ parser chọn value đầu, value cuối hay trả nhiều value.
- Cân nhắc từ chối request nếu cookie nhạy cảm xuất hiện nhiều lần.
- Không ghép hoặc chọn ngẫu nhiên giữa các value.
- Kiểm thử hành vi thực tế của proxy và framework.

Không để một lớp chọn cookie đầu tiên trong khi lớp khác chọn cookie cuối cùng. Điều đó có thể khiến gateway và ứng dụng xác thực hai session khác nhau.

## 3. Xác định đúng định dạng trước khi decode

### 3.1. Percent-encoded cookie

Nếu ứng dụng tạo cookie bằng cách percent-encode một giá trị, hợp đồng phải ghi rõ:

- Encoder cụ thể được dùng.
- Charset, thường là UTF-8.
- Các ký tự được encode và cách xử lý dấu cộng.
- Decoder tương ứng.
- Cách xử lý malformed percent sequence.
- Giới hạn độ dài trước và sau decode.
- Cookie value có được ký hoặc mã hóa trước/sau bước encode không.

Chỉ khi hợp đồng này tồn tại mới áp dụng percent-decoder. Không đoán rằng mọi chuỗi chứa %xx đều được encode theo cùng quy tắc.

### 3.2. Opaque session identifier

Session cookie tốt thường mang một identifier ngẫu nhiên, khó đoán, không chứa thông tin nghiệp vụ và được server dùng để tra cứu session state. Nếu identifier được tạo từ tập ký tự an toàn như Base64URL, không cần percent-decode.

Không đưa dữ liệu người dùng tùy ý vào session ID. Không giải mã session ID để tìm user ID hoặc role nếu thiết kế yêu cầu server-side session. Xác thực session, expiry, rotation và authorization phải do server thực hiện.

### 3.3. Base64 và Base64URL

Base64URL là encoding nhị phân sang văn bản dùng bảng ký tự phù hợp với URL context. Nó không giống percent-encoding. Không gọi URL decoder để xử lý Base64URL, và không gọi Base64 decoder trước khi xác định đúng alphabet, padding và định dạng.

Nếu cookie chứa token Base64URL:

1. Parse cookie pair.
2. Giữ nguyên token theo serialization contract.
3. Kiểm tra độ dài và alphabet.
4. Xác minh chữ ký hoặc cấu trúc theo thư viện token nếu có.
5. Chỉ decode payload khi quy trình xác thực yêu cầu.
6. Validate claims và thời hạn.
7. Không dùng payload đã decode làm bằng chứng authorization nếu chưa xác minh token.

### 3.4. Cookie có chữ ký hoặc mã hóa

Cookie có chữ ký thường chứa dữ liệu và MAC/signature để phát hiện thay đổi. Cookie được mã hóa có thể bảo vệ confidentiality và integrity theo scheme cụ thể. Thứ tự xử lý phụ thuộc định dạng:

- Nếu chữ ký được tính trên đúng serialized bytes của cookie value, phải xác minh trên đúng biểu diễn đó trước khi thay đổi hoặc decode nó.
- Nếu hợp đồng quy định chữ ký trên giá trị đã canonicalize, dùng đúng canonicalization và decoder được chỉ định trước khi verify.
- Nếu thư viện cookie/token đã thực hiện parse, decode hoặc verify, không lặp lại bước đó trong business code.
- Sau khi verify, vẫn kiểm tra expiry, audience, issuer, purpose, session state và quyền truy cập.

Không tự đổi thứ tự verify/decode dựa trên phỏng đoán. Một byte khác nhau có thể tạo chữ ký khác nhau; nhiều biểu diễn có thể cùng được diễn giải thành một giá trị sau decode. Hợp đồng ký phải xác định rõ representation nào được bảo vệ.

## 4. Decode đúng một lần

### 4.1. Một boundary sở hữu decoding

Mỗi loại cookie cần có một điểm duy nhất chịu trách nhiệm chuyển từ raw transport value sang canonical application value. Boundary này có thể là cookie middleware hoặc một adapter riêng. Các thành phần phía sau chỉ nhận giá trị đã parse và chuẩn hóa.

Mô hình:

    Raw HTTP Cookie header
              |
              v
    Cookie parser theo HTTP cookie syntax
              |
              v
    Lấy đúng name-value pair
              |
              v
    Kiểm tra định dạng cookie theo contract
              |
              v
    Decode một lần nếu contract yêu cầu
              |
              v
    Validate / verify theo đúng representation
              |
              v
    Canonical typed value cho ứng dụng
              |
              v
    Business logic không decode lại

Không để controller, service, repository và helper cùng gọi decoder cho cùng một giá trị.

### 4.2. Ví dụ percent-decoding một lần

Giả sử ứng dụng tạo cookie value bằng một encoder percent-encoding tương ứng. Một value có thể chứa:

~~~text
%252Faccount
~~~

Sau lần decode đầu tiên:

~~~text
%2Faccount
~~~

Nếu một lớp khác decode thêm lần nữa, kết quả trở thành:

~~~text
/account
~~~

Giá trị sau hai lần decode có ý nghĩa khác giá trị sau một lần. Nếu validation được thực hiện trên biểu diễn đầu hoặc sau một lần decode nhưng consumer lại decode lần nữa, kiểm soát có thể bị bypass.

Không viết logic “decode cho tới khi không còn thay đổi”. Không lặp decoder để cố đưa mọi giá trị về dạng có vẻ dễ đọc. Số lần decode phải là một phần của hợp đồng, không phụ thuộc số lớp encoding xuất hiện trong input.

### 4.3. Từ chối encoding lỗi

Nếu cookie được yêu cầu phải percent-encoded, malformed sequence cần được xử lý theo chính sách rõ ràng. Ví dụ:

- Dấu % không có đủ hai ký tự hex tiếp theo.
- Hex sequence không hợp lệ.
- Byte sequence không tạo thành UTF-8 hợp lệ nếu hợp đồng yêu cầu UTF-8.
- Giá trị vượt giới hạn kích thước sau decode.
- Ký tự điều khiển hoặc delimiter không được phép theo schema.

Thông thường, cookie nhạy cảm có encoding lỗi nên bị từ chối hoặc coi là cookie không hợp lệ và yêu cầu xác thực lại. Không âm thầm bỏ qua ký tự lỗi, thay bằng dấu hỏi hoặc cố decode một phần vì các lớp khác có thể diễn giải khác.

### 4.4. Không dùng form-urlencoded decoder

Một số decoder chuyển dấu + thành khoảng trắng vì semantics của application/x-www-form-urlencoded. Cookie value không mặc định theo quy tắc đó.

Nếu cookie được encode bằng encodeURIComponent, dùng decoder tương ứng hoặc cookie library có contract tương thích. Với JavaScript, decodeURIComponent giữ dấu + là dấu cộng; URLSearchParams hoặc form decoder có thể xử lý khác. Không thay thế decoder chỉ vì tên hàm có chữ URL.

### 4.5. Reserved characters sau decode vẫn là dữ liệu

Một giá trị cookie có thể chứa delimiter được percent-encode như dấu chấm phẩy hoặc dấu bằng. Sau khi decode, các ký tự đó thuộc về giá trị cookie đã parse. Không ghép giá trị đó vào một Cookie header mới hoặc parse lại nó như một chuỗi header.

Nếu ứng dụng cần dùng value trong một định dạng khác, chuyển nó qua API có cấu trúc phù hợp. Ví dụ, nếu giá trị được dùng như query parameter, dùng URL builder và encode component tương ứng; nếu hiển thị, output-encode theo HTML context. Không tái sử dụng cookie decoding như một bước làm sạch chung.

## 5. Canonicalization và validation sau decode

### 5.1. Xác định representation chuẩn

Canonicalization đưa dữ liệu về một representation chuẩn theo hợp đồng. Với cookie percent-encoded, representation chuẩn thường là giá trị đã decode đúng một lần theo UTF-8. Với opaque token, representation chuẩn có thể chính là serialized token ban đầu. Với Base64URL, representation chuẩn có thể là chuỗi token theo alphabet và padding rule được quy định.

Không có một quy tắc canonicalization áp dụng cho mọi cookie. Hãy xác định theo từng cookie name và format.

### 5.2. Validate sau bước canonicalization được quy định

Nếu dữ liệu được encode để vận chuyển, validation nghiệp vụ thường cần áp dụng trên giá trị đã decode theo hợp đồng. Ví dụ, cookie preference có thể cho phép một enum như light, dark hoặc system. Sau decode một lần, kiểm tra chính xác enum; không chấp nhận giá trị gần giống hoặc có phần dư.

Với token có chữ ký, xác minh chữ ký theo representation được ký trước khi tin payload. Sau đó validate claims và trạng thái session. Không để một lớp verify trên raw value còn lớp khác dùng decoded value khác nhau.

### 5.3. Không chuẩn hóa quá mức

Tránh các thao tác tự động như:

- Decode nhiều lần.
- Trim hoặc xóa control character mà không có contract.
- Chuyển chữ hoa/thường tùy tiện.
- Unicode normalization ngoài quy tắc của định dạng.
- Thay dấu + thành khoảng trắng.
- Thay dấu chấm, dấu gạch chéo hoặc delimiter để “làm sạch”.
- Chuyển đổi giữa UTF-8 và charset khác không có đặc tả.

Những phép biến đổi này có thể khiến hai thành phần hiểu cùng cookie theo hai cách khác nhau. Nếu nghiệp vụ yêu cầu normalization, định nghĩa chính xác dạng chuẩn và thực hiện ở một boundary duy nhất.

### 5.4. Cookie không phải nguồn authorization độc lập

Decode đúng một lần không chứng minh cookie đáng tin. Client có thể sửa cookie value, gửi cookie hết hạn hoặc tạo cookie không tồn tại. Với session cookie, server phải tra cứu session hợp lệ hoặc xác minh token cryptographically theo scheme. Authorization phải kiểm tra caller, resource, action và tenant.

Không đưa role, quyền admin hoặc trạng thái phê duyệt vào cookie không ký rồi tin trực tiếp. Nếu dùng signed/encrypted cookie, vẫn phải xác minh integrity, expiry, audience và các điều kiện thu hồi cần thiết.

## 6. Đồng bộ decode giữa proxy, framework và business code

### 6.1. Kiểm tra parser có tự decode hay không

Nhiều framework cung cấp object cookie tiện dụng. Nhưng behavior của thư viện khác nhau: có thư viện chỉ parse name-value, có thư viện tự percent-decode value, có thư viện cung cấp cả raw và decoded accessor.

Trước khi thêm decoder:

1. Xác định thư viện parser và phiên bản đang chạy.
2. Đọc tài liệu về decoding mặc định và malformed input.
3. Viết integration test với value có percent sequence.
4. Xác nhận middleware nào chạy trước controller.
5. Xác nhận backend nhận raw header hay header đã được proxy biến đổi.
6. Ghi rõ boundary nào sở hữu decode.

Không gọi decodeURIComponent chỉ vì biến có tên cookieValue. Biến đó có thể đã được framework decode.

### 6.2. Không decode ở nhiều tầng

Một anti-pattern:

~~~javascript
// Middleware
req.cookies.preference = decodeURIComponent(req.cookies.preference);

// Controller
const preference = decodeURIComponent(req.cookies.preference);

// Service
const normalized = decodeURIComponent(preference);
~~~

Ba tầng cùng decode khiến representation thay đổi theo số lần đi qua code. Một endpoint có thể đi qua một middleware khác hoặc gọi service trực tiếp và cho kết quả khác.

Thiết kế tốt hơn:

~~~javascript
// Cookie adapter là boundary duy nhất.
// Parser behavior phải được xác minh trước khi chọn decoder.
const cookieContext = readAndValidateCookies(request);

const preference = cookieContext.preference; // canonical value
profileService.updatePreference(preference);
~~~

Business service nhận giá trị đã parse và validate, không cần biết Cookie header có dấu phần trăm hoặc encoding transport ra sao.

### 6.3. Proxy không được tự ý decode cookie

Reverse proxy, WAF, gateway hoặc middleware có thể normalize header. Nếu một lớp decode Cookie header còn lớp sau parse lại, delimiter có thể thay đổi. Nếu proxy và backend decode số lần khác nhau, chúng có thể xác thực hoặc route theo giá trị khác nhau.

Cần:

- Giữ nguyên Cookie header theo chuẩn khi chuyển tiếp, trừ khi có contract rõ.
- Không dùng rewrite rule để URL-decode toàn header.
- Nếu proxy cần kiểm tra cookie, dùng parser tương thích và không làm thay đổi raw value ngoài policy.
- Tránh truyền một representation trong header và một representation khác trong metadata không được ràng buộc.
- Kiểm thử qua toàn bộ chain proxy → gateway → application.

### 6.4. Truyền giá trị đã parse dưới dạng có kiểu

Nếu ứng dụng có nhiều module, tạo một adapter hoặc type rõ nghĩa cho cookie đã được xử lý. Ví dụ, phân biệt:

- RawCookieValue: giá trị lấy từ parser, chưa decode theo ứng dụng.
- DecodedCookieValue: đã decode đúng một lần theo format cụ thể.
- VerifiedSessionToken: token đã xác minh integrity và claims cơ bản.
- SessionContext: session server-side đã được tra cứu và kiểm tra.

Không cho module tự cast raw string thành loại trusted. Constructor hoặc factory của kiểu verified chỉ được gọi sau khi các kiểm soát tương ứng thành công.

## 7. Tạo và phát hành cookie nhất quán

### 7.1. Encode đúng một lần ở phía tạo cookie

Nếu ứng dụng chọn percent-encode một value trước khi gửi, hãy thực hiện đúng một lần và dùng serializer Set-Cookie của framework. Tránh tự encode rồi để thư viện encode lần nữa.

Ví dụ khái niệm:

~~~javascript
const encodedValue = encodeURIComponent(preferenceValue);

// Cookie serializer phải được cấu hình để không encode lần nữa,
// hoặc truyền giá trị theo đúng contract của thư viện.
response.cookie("preference", encodedValue, {
  path: "/",
  secure: true,
  httpOnly: true,
  sameSite: "lax"
});
~~~

Ví dụ chỉ minh họa thứ tự. API cookie cụ thể có thể tự encode giá trị. Hãy xác minh output Set-Cookie thực tế và chọn một nơi duy nhất thực hiện encoding. Không giả định mọi framework dùng cùng behavior.

### 7.2. Ưu tiên giá trị có alphabet an toàn

Với session identifier hoặc token opaque, ưu tiên format có alphabet phù hợp cookie value, chẳng hạn Base64URL hoặc chuỗi ngẫu nhiên theo encoding được thư viện hỗ trợ. Khi đó không cần percent-decode ở request path.

Đừng tự tạo encoding mới nếu framework có serializer và parser cookie chuẩn. Một format đơn giản, được tài liệu hóa và có test sẽ giảm lỗi giữa client và server.

### 7.3. Cấu hình cookie flags

Các thuộc tính cookie giúp giảm rủi ro liên quan tới truyền tải và truy cập từ browser:

- Secure: chỉ gửi cookie qua kết nối an toàn theo quy tắc user agent.
- HttpOnly: không cho JavaScript truy cập cookie qua document.cookie.
- SameSite: kiểm soát một số tình huống gửi cookie cross-site.
- Path và Domain: giới hạn phạm vi gửi cookie; cấu hình hẹp và nhất quán.
- Max-Age hoặc Expires: giới hạn thời gian tồn tại.

Các flag này không thay thế decode đúng một lần, validation hoặc session verification. HttpOnly cũng không ngăn browser gửi cookie trong request; nó chỉ giới hạn khả năng truy cập qua JavaScript.

Với cookie session quan trọng, cân nhắc prefix __Host-: yêu cầu Secure, Path=/ và không có Domain attribute theo quy tắc hỗ trợ của user agent. Prefix __Secure- yêu cầu Secure. Kiểm tra browser compatibility và cấu hình phát hành thực tế.

### 7.4. Không nhầm Set-Cookie attributes với cookie value

Không decode hoặc parse Path, Domain, SameSite, Secure hay HttpOnly như một phần của cookie value. Các thuộc tính này thuộc Set-Cookie response header. Khi browser gửi Cookie request header, nó chỉ gửi các cặp name-value phù hợp.

Khi tạo nhiều cookie, phát hành từng Set-Cookie header theo API của server. Không nối các Set-Cookie thành một chuỗi phân tách bằng dấu phẩy tùy tiện; Expires có thể chứa dấu phẩy và việc gộp sai có thể làm parser hiểu sai.

## 8. Các tình huống lỗi và cách xử lý

### 8.1. Malformed percent encoding

Nếu cookie theo hợp đồng percent-encoded nhưng chứa sequence không hợp lệ, không cố decode một phần. Với cookie preference, có thể bỏ cookie và dùng mặc định an toàn. Với session hoặc token xác thực, từ chối credential và yêu cầu luồng xác thực hợp lệ. Tránh trả lỗi chi tiết tiết lộ parser hoặc token.

### 8.2. Giá trị sau decode vượt giới hạn

Một giá trị ngắn trước decode có thể tạo ra dữ liệu lớn hơn hoặc phức tạp hơn sau khi xử lý, đặc biệt khi format có compression hoặc nested encoding. Giới hạn kích thước header và raw value trước decode, rồi giới hạn decoded length và cấu trúc sau decode.

Không giải nén hoặc deserialize nội dung cookie phức tạp nếu chức năng không cần. Nếu token chứa payload có cấu trúc, dùng parser an toàn và giới hạn độ sâu, số field và thời gian xử lý.

### 8.3. Ký tự delimiter sau decode

Một value có thể chứa dấu chấm phẩy, dấu bằng hoặc ký tự khác sau decode. Điều đó không cho phép parser cookie chạy lại trên value. Giữ nó trong một trường dữ liệu độc lập. Nếu schema của cookie không cho phép delimiter đó, từ chối theo validation; không xóa ký tự âm thầm.

### 8.4. Unicode và UTF-8

Nếu encoder sử dụng UTF-8, decoder phải xác minh byte sequence là UTF-8 hợp lệ. Không giải mã bằng charset mặc định của máy hoặc locale. Không chuẩn hóa Unicode tùy tiện nếu giá trị là token, chữ ký hoặc định danh có contract byte-level.

Với session token hoặc chữ ký, giữ nguyên byte representation được ký. Unicode normalization chỉ áp dụng khi schema nghiệp vụ định nghĩa rõ và không làm thay đổi representation dùng cho signature verification.

### 8.5. Cookie thiếu, hết hạn hoặc chữ ký không hợp lệ

Thiếu cookie có thể là trạng thái bình thường của người chưa đăng nhập hoặc cookie đã hết hạn. Cookie sai chữ ký hoặc sai format không được fallback sang một giá trị quyền mặc định. Xử lý theo contract xác thực: coi là unauthenticated, xoay session hoặc yêu cầu đăng nhập lại.

Không log raw token để điều tra. Dùng request ID, cookie name, loại lỗi, parser version và metadata không nhạy cảm.

## 9. Ví dụ triển khai an toàn

### 9.1. Adapter cho cookie percent-encoded

Ví dụ JavaScript mang tính minh họa. Hàm parseCookieHeader phải là parser cookie phù hợp và phải được xác minh rằng nó giữ raw value, không tự decode:

~~~javascript
function readPreferenceCookie(request) {
  const parsed = parseCookieHeader(request.headers.cookie || "");
  const rawValue = parsed.getSingle("preference");

  if (rawValue === undefined) {
    return "system";
  }

  if (rawValue.length > 512) {
    throw new InvalidCookieError();
  }

  let decoded;
  try {
    // Chỉ dùng khi contract phát hành cookie quy định
    // value đã được percent-encode đúng một lần.
    decoded = decodeURIComponent(rawValue);
  } catch {
    throw new InvalidCookieError();
  }

  if (decoded.length > 128) {
    throw new InvalidCookieError();
  }

  const allowed = new Set(["light", "dark", "system"]);
  if (!allowed.has(decoded)) {
    throw new InvalidCookieError();
  }

  return decoded;
}
~~~

Các điểm cần giữ:

- Parser tách cookie pair trước khi decode.
- getSingle thể hiện chính sách duplicate name; nếu thư viện không có API tương tự, phải tự xác định cách phát hiện duplicate.
- Decoder chỉ được gọi tại một boundary.
- decodeURIComponent không chuyển dấu cộng thành khoảng trắng.
- Malformed percent hoặc UTF-8 sequence gây lỗi thay vì decode một phần.
- Giá trị được kiểm tra theo enum sau decode.
- Service nhận preference đã chuẩn hóa và không decode lần nữa.

Nếu parser framework đã tự decode, bỏ bước decode trong adapter và kiểm thử điều đó. Không sao chép ví dụ rồi giả định parser của dự án có cùng behavior.

### 9.2. Session cookie opaque

Với session cookie, thường không cần URL decode:

~~~javascript
function readSessionCookie(request) {
  const parsed = parseCookieHeader(request.headers.cookie || "");
  const token = parsed.getSingle("__Host-session");

  if (token === undefined || token.length > 256) {
    return null;
  }

  if (!isValidSessionTokenAlphabet(token)) {
    return null;
  }

  return sessionStore.lookup(token);
}
~~~

Session store cần xác minh session tồn tại, chưa hết hạn, chưa bị thu hồi và gắn với identity phù hợp. Không decode token nếu token được tạo dưới dạng opaque identifier. Cookie flags phải được cấu hình khi phát hành.

### 9.3. Cookie token có chữ ký

Với token có chữ ký, dùng thư viện xác minh token theo đúng serialization contract:

~~~javascript
function readSignedSessionCookie(request) {
  const parsed = parseCookieHeader(request.headers.cookie || "");
  const serializedToken = parsed.getSingle("session");

  if (serializedToken === undefined) {
    return null;
  }

  // Thư viện chịu trách nhiệm xử lý encoding và verify
  // theo định dạng token đã được cấu hình.
  const claims = verifyAndParseSessionToken(serializedToken);

  validateExpiryAudienceAndPurpose(claims);
  return loadAuthorizedSession(claims.sessionId);
}
~~~

Không tự percent-decode trước khi verify trừ khi tài liệu của token scheme quy định chữ ký được tính trên decoded canonical value. Nếu thư viện đã decode, không lặp lại ở tầng sau. Chữ ký hợp lệ chỉ chứng minh integrity theo key và scheme; vẫn cần kiểm tra expiry, audience, purpose, session state và quyền truy cập.

## 10. Kiểm thử và tiêu chí chấp nhận

Kiểm thử phải chứng minh cookie được parse và decode đúng số lần qua toàn bộ pipeline, không chỉ kiểm tra một hàm decoder riêng lẻ.

### 10.1. Bộ dữ liệu kiểm thử

| Trường hợp | Điều cần xác nhận |
|---|---|
| Value không cần encoding | Không bị decode hoặc thay đổi |
| Percent-encoded value hợp lệ | Được decode đúng một lần |
| Value có %25 | Không bị decode lặp ở tầng sau |
| Value có %3B hoặc %3D | Header được parse trước; delimiter không tạo cookie pair mới |
| Dấu cộng | Không bị đổi thành khoảng trắng nếu contract không yêu cầu |
| Malformed percent sequence | Bị từ chối theo policy, không decode một phần |
| UTF-8 sequence không hợp lệ | Bị từ chối nếu contract yêu cầu UTF-8 |
| Base64URL/JWT | Không bị percent-decode tùy tiện |
| Cookie đã được framework decode | Business code không decode lần nữa |
| Duplicate cookie name | Có hành vi xác định hoặc bị từ chối |
| Value quá dài | Bị giới hạn trước và sau decode |
| Chữ ký không hợp lệ | Không được sử dụng làm session hoặc quyền |
| Cookie hết hạn | Bị từ chối theo session/token policy |
| Proxy và backend | Nhận cùng representation theo hợp đồng |

### 10.2. Kiểm thử decode count và parser chain

- Đặt test tại cookie parser, middleware và controller.
- Ghi nhận representation ở từng boundary bằng test fixture không nhạy cảm.
- Xác nhận một value percent-encoded không bị decode ở hai tầng.
- Kiểm tra gateway/WAF không decode toàn Cookie header.
- Kiểm tra parser không tự decode nếu adapter còn decode.
- Kiểm tra cùng cookie đi qua các route khác nhau cho cùng canonical result.
- Kiểm tra service được gọi trực tiếp không tự decode lại giá trị typed.
- Kiểm tra request có nhiều cookie cùng tên không tạo lựa chọn khác nhau giữa các lớp.

Không log cookie thật trong test hoặc production. Dùng fixture giả lập và token vô hại.

### 10.3. Kiểm thử bảo mật và hồi quy

- Kiểm tra delimiter injection sau decode.
- Kiểm tra double-encoded value và canonicalization mismatch.
- Kiểm tra chữ ký được xác minh trên đúng representation.
- Kiểm tra cookie session không bị chấp nhận khi malformed hoặc duplicate.
- Kiểm tra cookie flags trên Set-Cookie response.
- Kiểm tra Path/Domain scope và prefix nếu dùng.
- Kiểm tra proxy, load balancer và framework upgrade không đổi decode behavior.
- Thêm regression test cho mọi lỗi double decode hoặc parser disagreement.

### 10.4. Tiêu chí chấp nhận

Có thể coi kiểm soát hoàn chỉnh khi:

- Mỗi cookie có format contract rõ ràng.
- Cookie parser tách name-value trước mọi application-level decode.
- Cookie opaque không bị decode tùy tiện.
- Cookie percent-encoded chỉ được decode một lần ở một boundary.
- Malformed encoding và decoded value ngoài schema bị từ chối.
- Không có lớp nào decode lại canonical value.
- Signature verification dùng đúng representation theo scheme.
- Duplicate name có policy nhất quán.
- Proxy, framework và backend dùng cùng contract.
- Session và authorization vẫn được xác minh phía server.
- Có integration test qua toàn bộ request path.

## 11. Sai lầm thường gặp

- **Decode toàn bộ Cookie header trước khi parse:** ký tự được encode có thể trở thành delimiter.
- **Giả định mọi cookie value đều URL-encoded:** nhiều cookie là opaque token hoặc Base64URL.
- **Dùng query/form parser cho Cookie header:** có thể đổi dấu cộng và delimiter theo semantics khác.
- **Decode hai lần:** có thể biến chuỗi còn encoded thành ký tự cấu trúc ở tầng sau.
- **Decode cho tới khi không đổi:** số lần decode không còn xác định và có thể mở đường bypass.
- **Tin parser đã giữ raw value mà không kiểm tra:** framework có thể tự decode mặc định.
- **Gọi decoder trong controller và service:** mỗi tầng tạo một representation khác nhau.
- **Dùng URL decoder cho Base64URL hoặc JWT:** nhầm encoding và format.
- **Verify chữ ký sau khi tự thay đổi bytes:** chữ ký có thể không còn bảo vệ representation thực tế.
- **Verify trên raw nhưng sử dụng decoded value khác:** kiểm tra và consumer không dùng cùng dữ liệu.
- **Parse lại decoded value như Cookie header:** delimiter trong value có thể tạo cặp cookie mới.
- **Chọn cookie duplicate theo thứ tự ngẫu nhiên:** proxy và backend có thể chọn session khác nhau.
- **Xóa ký tự lỗi thay vì từ chối:** dữ liệu có thể được hiểu khác giữa các lớp.
- **Dùng cookie để quyết định quyền mà không verify:** cookie do client gửi vẫn là input không tin cậy.
- **Tin HttpOnly thay thế mọi bảo vệ:** HttpOnly không ngăn cookie được gửi trong request hoặc bị server xử lý sai.
- **Không kiểm thử qua proxy và framework:** unit test decoder không phát hiện double decode ở pipeline.

## 12. Checklist review

Trước khi đọc hoặc phát hành cookie, hãy xác nhận:

- [ ] Đã định nghĩa cookie name, purpose và value format cho từng cookie.
- [ ] Đã xác minh Cookie header và Set-Cookie header được xử lý riêng.
- [ ] Raw Cookie header được parse bằng cookie parser phù hợp trước khi decode.
- [ ] Không decode toàn bộ header hoặc parse lại decoded value như header.
- [ ] Opaque session ID, Base64URL và JWT không bị percent-decode tùy tiện.
- [ ] Nếu percent-decoding được yêu cầu, chỉ một boundary sở hữu thao tác đó.
- [ ] Framework parser không tự decode thêm ngoài contract.
- [ ] Decoder khớp encoder và charset đã định nghĩa.
- [ ] Dấu cộng không bị chuyển thành khoảng trắng ngoài ý muốn.
- [ ] Malformed percent và UTF-8 sequence bị xử lý theo policy rõ.
- [ ] Giới hạn độ dài được áp dụng trước và sau decode.
- [ ] Giá trị sau decode được validate theo schema hoặc allowlist.
- [ ] Không có bước decode lặp trong controller, service, proxy hoặc repository.
- [ ] Signature/MAC verification dùng đúng serialized hoặc canonical representation.
- [ ] Duplicate cookie name được xử lý nhất quán, đặc biệt với session cookie.
- [ ] Cookie flags Secure, HttpOnly, SameSite, Path, Domain và expiry được cấu hình theo threat model.
- [ ] Session và authorization được xác minh phía server.
- [ ] Log không ghi raw cookie, session ID, token hoặc bí mật.
- [ ] Integration test xác nhận decode count và representation qua toàn bộ proxy/framework chain.

Cookie value phải được xử lý theo định dạng đã định nghĩa, không theo suy đoán từ hình dạng chuỗi. Hãy parse Cookie header trước, xác định cookie nào thực sự cần percent-decoding, decode đúng một lần tại boundary duy nhất và chuyển giá trị đã chuẩn hóa cho các lớp sau. Với opaque token hoặc cookie đã được thư viện xử lý, không decode thêm. Kết hợp quy tắc này với validation, signature/session verification, duplicate-cookie policy và kiểm thử end-to-end giúp các thành phần hiểu cùng một giá trị và tránh bypass do canonicalization không nhất quán.
