# URL normalization và percent encoding

URL là một cấu trúc gồm nhiều thành phần có quy tắc diễn giải riêng. Một chuỗi URL có thể có nhiều cách biểu diễn nhưng cùng trỏ đến một tài nguyên; ngược lại, một thay đổi nhỏ ở dấu phân cách hoặc cách giải mã có thể khiến parser hiểu thành tài nguyên khác. Vì vậy, ứng dụng cần parse URL thành cấu trúc, chuẩn hóa theo quy tắc rõ ràng và kiểm tra chính sách trên cùng cách diễn giải mà thành phần sử dụng cuối sẽ áp dụng.

URL normalization và percent encoding thuộc phạm vi canonicalization trong kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng. Chúng giúp thống nhất cách biểu diễn, tránh sai khác giữa proxy, router, cache và ứng dụng, đồng thời giảm lỗi như path traversal, open redirect hoặc SSRF. Tuy nhiên, chuẩn hóa cú pháp không tự chứng minh URL là an toàn: scheme, host, port, quyền truy cập và mục đích sử dụng vẫn phải được kiểm tra riêng.

## 1. Cấu trúc URL và ranh giới giữa các thành phần

Một URL tuyệt đối thường có dạng tổng quát:

~~~text
scheme://[userinfo@]host[:port]/path?query#fragment
~~~

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Scheme | Chỉ định giao thức hoặc cách truy cập | `https`, `http` |
| Userinfo | Thông tin xác thực gắn trong URL; thường nên tránh | `user:password@` |
| Host | Tên miền hoặc địa chỉ máy chủ | `api.example.com` |
| Port | Cổng dịch vụ | `:8443` |
| Path | Đường dẫn tài nguyên, gồm các segment | `/v1/users/42` |
| Query | Các tham số truy vấn | `?page=2&sort=name` |
| Fragment | Vị trí hoặc trạng thái phía client | `#section-2` |

Các ký tự như `:`, `/`, `?`, `#`, `[`, `]` và `@` có thể đóng vai trò dấu phân cách trong một số vị trí. Ký tự `&` và `=` thường phân tách cặp tham số trong query theo quy ước ứng dụng. Cùng một ký tự có thể là dữ liệu trong một component nhưng là delimiter trong component khác.

Do đó, không xử lý URL như một chuỗi văn bản chung. Hãy parse thành scheme, authority, path, query và fragment; sau đó áp dụng quy tắc riêng cho từng phần. Nếu chỉ cần thêm một query parameter, dùng API query parameter. Nếu cần tạo một path segment, encode segment đó. Tránh nối chuỗi thủ công.

## 2. Percent encoding hoạt động như thế nào?

Percent encoding biểu diễn một octet bằng ký tự `%` theo sau là hai chữ số hexadecimal. Ví dụ `%20` biểu diễn octet có giá trị hex `20`. Với văn bản Unicode trong URL, văn bản thường được mã hóa thành byte UTF-8 trước, rồi từng byte được biểu diễn bằng `%HH` khi cần.

Ví dụ, ký tự `ế` có biểu diễn UTF-8 gồm nhiều byte; URL có thể biểu diễn các byte đó bằng một chuỗi percent-encoded. Percent encoding là mã hóa biểu diễn theo octet, không phải mã hóa bảo mật, không phải encryption và không xác thực nguồn gốc dữ liệu.

### Reserved và unreserved characters

Theo cú pháp URI phổ biến của RFC 3986, nhóm unreserved gồm chữ cái ASCII, chữ số và các ký tự `-`, `.`, `_`, `~`. Nhóm reserved gồm các dấu phân cách chung và một số ký tự phân cách theo component.

| Nhóm | Ký tự tiêu biểu | Ý nghĩa khi chuẩn hóa |
|---|---|---|
| Unreserved | `A-Z`, `a-z`, `0-9`, `-`, `.`, `_`, `~` | Dạng percent-encoded có thể chuẩn hóa về ký tự nguyên bản mà không đổi ý nghĩa URI theo cú pháp chung |
| Gen-delimiters | `:`, `/`, `?`, `#`, `[`, `]`, `@` | Có thể phân định component; không tự ý decode trong mọi vị trí |
| Sub-delimiters | `!`, `$`, `&`, `'`, `(`, `)`, `*`, `+`, `,`, `;`, `=` | Có ý nghĩa phụ thuộc component và quy ước ứng dụng |

Một percent-encoded reserved character có thể mang ý nghĩa khác với ký tự delimiter nguyên bản. Ví dụ, `/` trong path có thể tách segment; `%2F` có thể được một parser giữ như dữ liệu trong segment, nhưng một tầng khác có thể decode thành dấu `/`. Nếu proxy giữ `%2F` còn router decode nó, hai tầng có thể nhìn thấy cấu trúc path khác nhau.

Quy tắc quan trọng là encode theo component và không decode reserved character một cách tổng quát. Việc có cho phép encoded slash, encoded backslash hoặc ký tự điều khiển hay không phải là chính sách rõ ràng, thống nhất với proxy, server và framework.

### Hexadecimal và UTF-8

Hai chữ số hex trong `%HH` có thể viết hoa hoặc viết thường mà vẫn biểu diễn cùng một octet. Một dạng chuẩn thường dùng là chữ số hex viết hoa, ví dụ `%2F`. Với ký tự Unicode, parser cần giải mã chuỗi byte theo UTF-8 hợp lệ. Chuỗi percent-encoding sai định dạng hoặc byte sequence UTF-8 không hợp lệ nên bị từ chối theo chính sách thay vì được sửa theo cách khác nhau ở từng tầng.

Không tự coi mọi chuỗi `%` là percent encoding hợp lệ. Ví dụ `%` không có hai chữ số hex tiếp theo là một chuỗi sai định dạng theo quy tắc percent triplet. Các parser có thể phản ứng khác nhau: báo lỗi, giữ nguyên hoặc thay thế. Sự khác biệt đó có thể tạo lỗ hổng nếu tầng kiểm tra và tầng sử dụng không thống nhất.

## 3. Percent encoding khác gì form encoding?

Một nhầm lẫn thường gặp là coi dấu `+` luôn tương đương dấu cách. Trong cú pháp URI chung, `+` là một ký tự hợp lệ và không mặc nhiên có nghĩa là space. Tuy nhiên, định dạng `application/x-www-form-urlencoded` thường dùng `+` để biểu diễn dấu cách trong dữ liệu form/query được parse theo quy ước đó.

| Dữ liệu | URI component encoding | Form URL-encoded |
|---|---|---|
| Dấu cách | Thường là `%20` | Thường là `+` |
| Dấu cộng thực sự | `%2B` | `%2B` |
| Dấu `&` trong value | `%26` | `%26` |
| Dấu `=` trong value | `%3D` | `%3D` |

Vì vậy, phải biết dữ liệu đang được xử lý như path segment, query component hay form body. Không dùng hàm decode form để giải mã path, và không tự thay mọi dấu `+` trong URL thành space. Việc đó có thể làm thay đổi giá trị hợp lệ hoặc tạo khác biệt giữa các tầng.

Ví dụ: nếu query parser hiểu `q=a+b` là `a b`, nhưng một thành phần khác coi dấu `+` là dấu cộng, hai thành phần sẽ xử lý cùng request theo hai cách khác nhau. Hãy dùng một parser thống nhất và định nghĩa rõ quy tắc cho query parameter.

## 4. URL normalization: tạo biểu diễn nhất quán

Normalization đưa URL về một dạng ổn định theo một tập quy tắc xác định. Với URL HTTP(S), các bước thường được cân nhắc gồm:

1. Parse URL bằng parser chuẩn của nền tảng và xác định rõ URL tuyệt đối hay tương đối. Nếu là tương đối, resolve bằng base URL đáng tin cậy.
2. Chuẩn hóa scheme về chữ thường, ví dụ `HTTPS` thành `https`.
3. Chuẩn hóa hostname theo quy tắc tên miền, bao gồm chữ thường và IDNA/Punycode khi có Unicode.
4. Xử lý port mặc định theo scheme, ví dụ port mặc định của HTTPS, theo quy tắc parser và giao thức.
5. Chuẩn hóa percent triplet, chẳng hạn viết hoa chữ số hex; có thể decode percent-encoded unreserved character theo chính sách URI.
6. Xử lý dot segment trong path theo cùng quy tắc mà router hoặc server dùng.
7. Giữ nguyên ý nghĩa query, bao gồm thứ tự và tham số lặp, trừ khi hợp đồng ứng dụng định nghĩa cách chuẩn hóa cụ thể.
8. Xác định fragment có cần cho chức năng hay không; fragment thường không được gửi trong HTTP request đến server.

Không phải ứng dụng nào cũng cần tự triển khai mọi bước. Dùng parser URL được nền tảng hỗ trợ, sau đó áp dụng chính sách rõ ràng cho component cần kiểm soát. Một số môi trường dùng WHATWG URL parser, trong khi thư viện khác theo cách diễn giải RFC 3986; đừng giả định chúng có hành vi giống hệt nhau đối với URL bất thường.

### Hostname, scheme và port

Scheme và hostname không phân biệt chữ hoa/thường trong cách nhận diện. Hostname có thể có dạng Unicode và được chuyển đổi qua IDNA để so sánh hoặc truyền tải. Nếu so sánh host bằng chuỗi thô, ứng dụng có thể bỏ sót các dạng biểu diễn tương đương hoặc chấp nhận nhầm một hostname có ký tự gây nhầm lẫn.

Port mặc định và port tường minh có thể được parser chuẩn hóa về cùng một dạng URL. Tuy nhiên, chính sách truy cập nên kiểm tra cả port được phép. Không cho rằng mọi URL HTTPS đều đáng tin cậy; host và port vẫn quyết định đích kết nối.

Tránh URL có userinfo trong những chức năng không cần thông tin xác thực nhúng. Chuỗi như `trusted.example@attacker.example` có thể khiến người đọc nhầm phần trước dấu `@` là hostname, trong khi parser xem đó là userinfo và host thực tế là phần sau.

### Path và dot segments

Path có thể chứa các segment `.` và `..`, vốn có ý nghĩa điều hướng trong nhiều parser. Một số tầng có thể chuẩn hóa chúng trước khi định tuyến; tầng khác có thể decode percent-encoded dot trước hoặc sau bước chuẩn hóa. Nếu các tầng không thống nhất, đường dẫn có thể thoát khỏi prefix hoặc thư mục mà ứng dụng định giới hạn.

Đừng chỉ tìm chuỗi literal `../`. Hãy xác định router thực sự diễn giải path ra sao, xử lý percent-encoded dot và separator theo cùng quy tắc, rồi xác minh tài nguyên cuối cùng nằm trong phạm vi cho phép. Với file system, URL path và filesystem path là hai không gian tên khác nhau: sau khi ánh xạ sang đường dẫn hệ điều hành, cần canonicalize bằng API filesystem và kiểm tra containment trên đường dẫn thực tế.

### Query và tham số lặp

Query thường có dạng các cặp key/value, nhưng URL syntax không bắt buộc mọi ứng dụng phải diễn giải query theo một quy tắc duy nhất. Framework có thể lấy giá trị đầu tiên, cuối cùng hoặc tạo mảng khi một key xuất hiện nhiều lần.

Ví dụ `role=user&role=admin` có thể được diễn giải khác nhau giữa gateway, cache và ứng dụng. Nếu một tầng kiểm tra giá trị đầu tiên còn tầng khác dùng giá trị cuối cùng, kiểm soát quyền có thể bị vượt qua. Hãy định nghĩa chính sách cho duplicate parameter: từ chối, chỉ nhận một giá trị hoặc xử lý thành mảng có schema rõ ràng.

Không sắp xếp lại query parameter hoặc loại bỏ tham số lặp chỉ để tạo URL “đẹp” nếu thứ tự hoặc số lần xuất hiện có ý nghĩa. Một số API ký request, hệ thống cache và endpoint nghiệp vụ phụ thuộc chính xác vào thứ tự hoặc chuỗi canonical riêng.

## 5. Encode đúng component, không encode cả URL

Encoding phải diễn ra ở component mà dữ liệu sẽ chiếm giữ. Cách an toàn là tạo URL bằng API cấu trúc:

~~~js
const url = new URL('/search', 'https://app.example');
url.searchParams.set('q', userQuery);
url.searchParams.set('page', String(pageNumber));

const requestUrl = url.toString();
~~~

`URLSearchParams` xử lý query parameter theo quy tắc form URL-encoded, bao gồm cách biểu diễn dấu cách. Không tự nối `?q=` với dữ liệu người dùng vì `&`, `=`, `#` và các ký tự khác có thể làm thay đổi cấu trúc query.

Khi cần đặt một giá trị vào một path segment, encode riêng segment đó:

~~~js
const itemId = userSuppliedId;
if (itemId === '.' || itemId === '..' || itemId.length === 0) {
  throw new Error('Invalid path segment');
}
const encodedSegment = encodeURIComponent(itemId);
const url = new URL('/items/', 'https://api.example');
url.pathname = `/items/${encodedSegment}`;
~~~

Ví dụ dùng `encodeURIComponent` cho một segment. Nếu hợp đồng ID chỉ cho phép UUID hoặc một tập ký tự hẹp, vẫn nên validate ID theo hợp đồng đó. Encoding giúp dữ liệu không bị hiểu nhầm là delimiter; nó không chứng minh giá trị có quyền truy cập hoặc có tồn tại.

Trong JavaScript, `encodeURI` giữ lại nhiều ký tự có ý nghĩa cấu trúc URL và phù hợp hơn với một URI đã có cấu trúc; `encodeURIComponent` encode một component. Không dùng `encodeURI` cho một giá trị query/path segment đơn lẻ. Ngược lại, không gọi `encodeURIComponent` trên toàn bộ URL vì nó sẽ encode cả các dấu phân cách cần thiết.

Cũng cần nhớ `encodeURIComponent` không phải encoder HTML. Nếu URL được chèn vào HTML markup dạng chuỗi, còn phải bảo vệ context HTML attribute. Khi có thể, dùng DOM property như `link.href = url.href` để tránh dựng markup bằng chuỗi; nếu dùng template, bật auto-escaping đúng context.

## 6. Decode đúng một lần và tránh parser differential

Một quy trình an toàn xác định tầng nào chịu trách nhiệm parse và decode từng component. Sau đó các bước validation, phân quyền và sử dụng phải làm việc trên cùng cách diễn giải.

Lỗi phổ biến là decode lặp:

~~~text
Request chứa percent-encoded data
        |
        v
Proxy decode một lần
        |
        v
Ứng dụng decode lần nữa
        |
        v
Ký tự trước đó còn được encode trở thành delimiter
~~~

Nếu validation diễn ra sau lần decode đầu nhưng router hoặc thư viện khác decode lần hai, giá trị thực tế đến sink có thể khác giá trị đã kiểm tra. Không gọi `decodeURIComponent` lặp lại để “làm sạch” URL. Parser nên từ chối percent sequence sai định dạng, và ứng dụng cần thống nhất rõ decode diễn ra ở đâu.

Một số khác biệt parser cần kiểm tra:

- `%2F` và `%5C`: encoded slash hoặc backslash có được giữ trong segment hay biến thành separator?
- `%2E`: encoded dot có được chuẩn hóa trước khi kiểm tra dot segment không?
- `%00` và control byte: parser, filesystem hoặc thư viện C có xử lý ký tự null/điều khiển khác nhau không?
- Dấu `+`: query parser đang dùng quy tắc URI chung hay form URL-encoded?
- Unicode hostname: proxy, DNS resolver và ứng dụng có cùng quy tắc IDNA không?
- Duplicate query key: các tầng chọn giá trị đầu, cuối hay danh sách?
- Backslash và dấu phân cách lặp: router hoặc hệ điều hành có coi chúng như slash không?

Nếu một thành phần không thể được cấu hình để dùng cùng quy tắc, hãy từ chối dạng biểu diễn mơ hồ hoặc chuyển qua một representation đã được parse và truyền có cấu trúc. Đừng để mỗi tầng tự đoán.

## 7. Kiểm tra chính sách URL sau khi parse

Canonicalization trả lời câu hỏi “các biểu diễn này được hiểu thành giá trị nào?”. Validation và authorization trả lời “giá trị đó có được phép trong chức năng này không?”. Hai bước này cần tách biệt.

Với URL đích do người dùng cung cấp, chính sách có thể bao gồm:

- Chỉ cho phép scheme cần thiết, thường là `https:` đối với liên kết ngoài.
- Allowlist hostname hoặc origin nếu chức năng chỉ truy cập một nhóm dịch vụ.
- Kiểm tra port, userinfo, hostname Unicode và dạng IP theo chính sách.
- Với redirect, chỉ chuyển đến URL đã được xác thực; cân nhắc chỉ cho phép đường dẫn tương đối cùng origin.
- Với server-side fetch, chống SSRF bằng kiểm tra host và địa chỉ IP sau DNS resolution, từ chối địa chỉ loopback, link-local hoặc mạng nội bộ không được phép, đồng thời kiểm tra lại redirect và DNS ở các bước kết nối.
- Không dựa vào kiểm tra chuỗi con của hostname hoặc prefix URL để xác định origin.

Ví dụ kiểm tra một URL ngoài chỉ cho phép HTTPS và hai hostname cố định:

~~~js
const allowedHosts = new Set([
  'docs.example.com',
  'support.example.com'
]);

function parseAllowedDestination(input) {
  const target = new URL(input);

  if (target.protocol !== 'https:') {
    throw new Error('Unsupported URL scheme');
  }

  if (!allowedHosts.has(target.hostname)) {
    throw new Error('Destination host is not allowed');
  }

  if (target.username || target.password) {
    throw new Error('URL userinfo is not allowed');
  }

  return target;
}
~~~

Ví dụ này là kiểm tra chính sách cho URL điều hướng phía client. Nó không phải bộ chống SSRF hoàn chỉnh cho server-side HTTP fetch. Với SSRF, cần kiểm tra IP thực tế mà kết nối sẽ dùng, xử lý DNS rebinding, kiểm tra mọi redirect và áp dụng network egress policy.

## 8. URL canonicalization trong cache, routing và chữ ký

Nhiều thành phần dùng URL làm khóa hoặc định danh: reverse proxy, CDN cache, router, hệ thống phân quyền, audit log và cơ chế ký request. Nếu các thành phần canonicalize khác nhau, cùng một request có thể được cache dưới một khóa nhưng được ứng dụng định tuyến hoặc phân quyền như một khóa khác.

Các rủi ro cần xem xét:

- **Cache key mismatch:** cache và origin chuẩn hóa slash, percent encoding hoặc query khác nhau, dẫn đến nội dung của một request được trả cho request khác.
- **Authorization mismatch:** middleware kiểm tra path ở dạng chưa decode, trong khi router dùng dạng đã decode.
- **Signature mismatch:** client và server tạo canonical request khác nhau do query ordering, duplicate key, header hoặc percent encoding.
- **Audit mismatch:** log lưu URL thô nhưng hệ thống thực thi dùng URL chuẩn hóa, khiến điều tra không tái dựng được tài nguyên thực tế.

Với request signing, phải tuân theo đúng thuật toán canonical request của giao thức hoặc nhà cung cấp. Không tự áp dụng quy tắc “sort mọi query parameter” hoặc decode mọi `%HH`; thứ tự, duplicate parameter, header được ký và cách encode có thể là một phần của chữ ký. Sau khi chữ ký được xác minh, không biến đổi request theo cách làm thay đổi tài nguyên đã ký.

Với cache và authorization, chọn một representation chuẩn, bảo đảm các tầng dùng cùng quy tắc parse/normalize, và kiểm thử các URL tương đương cùng URL có ý nghĩa khác nhau. Không chỉ dựa vào chuỗi URL thô để so sánh quyền.

## 9. Ví dụ các lỗi thường gặp

| Cách làm sai | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| Encode toàn bộ URL bằng `encodeURIComponent` | Làm mất delimiter cần thiết và biến URL thành một component | Parse URL rồi encode riêng path/query component |
| Dùng `encodeURI` cho query value | Một số ký tự phân cách query vẫn được giữ nguyên | Dùng `URLSearchParams.set` hoặc encoder component phù hợp |
| Decode toàn bộ path trước khi routing | Encoded slash hoặc backslash có thể trở thành separator | Dùng parser/router thống nhất; decode theo component và một lần |
| Thay mọi dấu `+` thành space | Có thể làm sai dữ liệu URI chứa dấu cộng thực sự | Chỉ dùng form decoding cho định dạng form tương ứng |
| Chỉ kiểm tra chuỗi `../` | Bỏ sót encoded dot, separator khác và sai khác parser | Canonicalize theo parser thực tế rồi kiểm tra containment |
| Chỉ lowercase toàn bộ URL | Path và query có thể phân biệt hoa/thường theo ứng dụng | Chỉ chuẩn hóa component mà cú pháp xác định không phân biệt hoa/thường |
| Sắp xếp mọi query parameter | Có thể thay đổi ý nghĩa duplicate key hoặc chữ ký | Giữ semantics; chỉ canonicalize theo hợp đồng cụ thể |
| Tin URL đã parse là URL an toàn | URL đúng cú pháp vẫn có thể dùng scheme/host/port không được phép | Validate scheme, origin, port và quyền theo mục đích |
| Dùng một parser ở kiểm tra, parser khác ở sử dụng | Hai thành phần có thể nhìn thấy hai resource khác nhau | Thống nhất parser/canonicalization và kiểm thử differential |

## 10. Checklist triển khai và kiểm thử

- [ ] Parse URL thành component bằng parser được hỗ trợ; xác định rõ xử lý URL tương đối và base URL.
- [ ] Định nghĩa chính sách scheme, hostname, port, userinfo và fragment theo chức năng.
- [ ] Percent-encode theo đúng component; không encode toàn bộ URL và không dùng form decoder cho path.
- [ ] Xử lý Unicode qua UTF-8 và IDNA theo quy tắc nhất quán; từ chối chuỗi percent/UTF-8 sai định dạng.
- [ ] Chuẩn hóa percent triplet và unreserved character theo một quy tắc rõ ràng; không tự decode reserved delimiter.
- [ ] Xác định cách xử lý dot segment, encoded slash/backslash và duplicate query key giống router/proxy.
- [ ] Decode đúng một lần ở tầng đã xác định; không có bước decode ẩn sau validation.
- [ ] Kiểm tra URL sau parse theo allowlist và kiểm tra quyền độc lập với canonicalization.
- [ ] Với SSRF, kiểm tra DNS/IP, redirect và network egress ở phía server.
- [ ] Với cache, authorization và chữ ký, bảo đảm canonical request/key được định nghĩa chính xác và thống nhất.
- [ ] Kiểm thử `%2F`, `%5C`, `%2E`, `%25`, `%00`, percent triplet lỗi, UTF-8 lỗi, `+`, `%20`, Unicode hostname, port mặc định và query key lặp.
- [ ] Kiểm thử URL tuyệt đối, tương đối, protocol-relative, URL có userinfo, redirect chain và các dạng host bất thường.
- [ ] Ghi log dạng đã parse/canonicalize cùng request ID khi cần điều tra, nhưng không ghi token hoặc credential trong URL.

URL normalization tạo ra cách biểu diễn nhất quán; percent encoding giữ dữ liệu tách khỏi delimiter của component; validation và authorization quyết định đích đến có được phép hay không. Khi cả ba trách nhiệm được đặt đúng thứ tự và dùng chung quy tắc giữa các tầng, ứng dụng tránh được nhiều lỗi do parser diễn giải khác nhau, đồng thời giữ nguyên ý nghĩa của URL hợp lệ.
