# Kiểm tra decode trước khi quyết định policy

URL có thể biểu diễn cùng một giá trị theo nhiều cách. Một dấu chấm, dấu gạch chéo, dấu hai chấm hoặc ký tự Unicode có thể xuất hiện trực tiếp hoặc dưới dạng percent-encoding. Nếu ứng dụng kiểm tra chuỗi thô rồi mới decode, giá trị sau decode có thể mang ý nghĩa khác với giá trị đã được policy chấp nhận. Ngược lại, nếu decode toàn bộ URL trước khi parse, các ký tự vốn là dữ liệu trong một thành phần có thể trở thành dấu phân cách cấu trúc.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **URL context** và giải thích cách parse, decode và kiểm tra URL theo đúng thứ tự. Nguyên tắc là tách URL thành các thành phần theo grammar của URL, decode đúng thành phần theo quy tắc giao thức, tạo biểu diễn canonical mà ứng dụng thực sự sử dụng, rồi áp dụng policy trên biểu diễn đó. Không decode lặp và không để proxy, router, application hoặc downstream service diễn giải cùng một giá trị theo những cách khác nhau.

## 1. Vì sao policy phải xét giá trị sau decode?

Percent-encoding biểu diễn một byte bằng ký hiệu phần trăm và hai chữ số hexadecimal. Ví dụ, dấu gạch chéo có thể được biểu diễn bằng %2F hoặc %2f; dấu chấm có thể được biểu diễn bằng %2E. Một bộ kiểm tra chỉ tìm ký tự ở dạng thô có thể bỏ sót giá trị sau khi thành phần URL được decode.

Ví dụ:

| Dạng đầu vào | Sau percent-decoding | Ý nghĩa có thể phát sinh |
|---|---|---|
| %2e%2e | .. | Segment cha trong path. |
| %2f | / | Dấu phân cách path. |
| %5c | \ | Dấu phân cách kiểu Windows trong một số tầng. |
| %3a | : | Có thể tạo dấu phân cách scheme hoặc port nếu decode sai thành phần. |
| %40 | @ | Có thể ảnh hưởng cách phân tích userinfo nếu decode trước khi parse authority. |
| %3f | ? | Có thể thay đổi ranh giới query nếu decode toàn bộ URL trước khi parse. |
| %23 | # | Có thể thay đổi ranh giới fragment nếu decode sai tầng. |

Giả sử policy chặn segment path có giá trị .. nhưng chỉ kiểm tra chuỗi thô. Một request có segment được percent-encode có thể vượt qua kiểm tra, rồi router hoặc filesystem decode thành segment cha. Policy đã được áp dụng trên một biểu diễn khác với biểu diễn được sử dụng.

Do đó, mọi policy phụ thuộc ý nghĩa của ký tự phải chạy sau khi thành phần liên quan đã được parse và decode theo đúng quy tắc. Việc này bao gồm allowlist scheme/host, kiểm tra path, kiểm tra tên tài nguyên, xác định redirect đích và quyết định URL có được phép truy cập hay không.

## 2. Phân biệt parse URL, decode component và canonicalization

Ba bước này liên quan nhưng không đồng nghĩa:

| Bước | Vai trò | Ví dụ |
|---|---|---|
| Parse URL | Tách cấu trúc thành scheme, authority, host, port, path, query và fragment theo một parser xác định. | Nhận biết host và path của một URL tuyệt đối. |
| Decode component | Giải mã percent-encoding trong thành phần theo quy tắc của giao thức. | Giải mã query parameter hoặc một path segment. |
| Canonicalization | Chuyển giá trị thành dạng chuẩn mà policy và thao tác downstream cùng sử dụng. | Chuẩn hóa host, xử lý dot segment và xác định path cuối. |

Không decode toàn bộ chuỗi URL trước khi parse. Ví dụ, dấu %3F nằm trong một path segment là dữ liệu được encode; nếu decode trước, nó có thể trở thành dấu hỏi và làm phần còn lại bị hiểu thành query. Tương tự, %23 có thể bị biến thành fragment delimiter, %2F có thể biến thành path separator và %40 có thể làm thay đổi cách phân tích authority.

Quy trình an toàn:

1. Giới hạn kích thước và kiểm tra encoding của request target.
2. Parse URL bằng parser chuẩn phù hợp với giao thức và môi trường sử dụng.
3. Lấy riêng thành phần cần kiểm tra.
4. Decode thành phần đó đúng số lần và đúng quy tắc.
5. Canonicalize theo semantics của thành phần.
6. Áp dụng policy trên giá trị canonical.
7. Dùng chính giá trị đã kiểm tra cho thao tác tiếp theo; không để tầng sau decode hoặc normalize lại theo cách khác.

Không phải mọi policy đều dùng cùng một dạng dữ liệu. Policy về scheme và host cần thành phần URL đã được parser canonicalize; policy về query parameter cần giá trị query sau decode theo form/query semantics; policy về đường dẫn cần path theo quy tắc router và filesystem thực tế.

## 3. Decode đúng thành phần, không decode toàn URL

URL có nhiều thành phần và mỗi thành phần có grammar riêng:

- Scheme xác định loại giao thức, ví dụ https.
- Authority chứa host, port và có thể có userinfo.
- Path gồm các segment phân cách bằng dấu slash.
- Query chứa các cặp key/value hoặc dữ liệu theo hợp đồng ứng dụng.
- Fragment là phần định danh phía client, thường không được gửi đến server trong HTTP request.

Percent-encoding có thể xuất hiện trong path, query và các thành phần khác theo quy tắc riêng. Hãy để URL parser tách thành phần trước khi decode. Sau đó dùng API phù hợp với thành phần đó.

### 3.1. Query parameter

Trong query theo quy tắc application/x-www-form-urlencoded, dấu cộng thường đại diện cho khoảng trắng. URLSearchParams thực hiện cách diễn giải này:

~~~js
const url = new URL(
  "https://app.example/search?q=red+shoes&tag=a%2Fb"
);

const query = url.searchParams.get("q");
const tag = url.searchParams.get("tag");

// query là "red shoes"
// tag là "a/b"
~~~

Giá trị do URLSearchParams trả về đã được decode theo semantics của query/form. Không gọi decodeURIComponent thêm lần nữa một cách tự động. Nếu giá trị ban đầu chứa chuỗi %2F dưới dạng dữ liệu literal, lần decode thứ hai có thể biến nó thành slash và thay đổi ý nghĩa.

Dấu cộng không có cùng ý nghĩa ở mọi thành phần URL. Trong path, dấu cộng thường là dấu cộng literal; trong query form encoding, nó thường được hiểu là khoảng trắng. Không thay dấu cộng thành khoảng trắng trên toàn bộ URL.

### 3.2. Path segment

Với path, hãy parse path trước, tách segment theo dấu phân cách mà router sử dụng, rồi áp dụng decode và policy nhất quán cho từng segment. Nếu decode một segment làm xuất hiện slash hoặc backslash, giá trị có thể trở thành một cấu trúc path khác với cấu trúc mà router đã phân tách ban đầu.

Ví dụ, nếu một segment chứa %2F, sau decode nó có thể chứa slash. Ứng dụng phải quyết định rõ: từ chối encoded separator, giữ nó như dữ liệu của segment theo một quy tắc đã công bố, hoặc để router xử lý theo semantics chuẩn. Không để proxy và backend chọn hai chính sách khác nhau.

### 3.3. Authority và host

Không decode toàn bộ authority trước khi parse host và port. Những ký tự như @, :, dấu ngoặc vuông và dấu chấm có ý nghĩa cấu trúc. Hãy dùng URL parser để đọc hostname, port và username/password. Policy host phải áp dụng trên hostname canonical mà runtime sẽ dùng để kết nối, bao gồm xử lý chữ hoa/thường và IDN theo chuẩn parser.

Không so sánh host bằng prefix hoặc substring. Ví dụ, kiểm tra chuỗi bắt đầu bằng trusted.example có thể chấp nhận nhầm trusted.example.attacker.invalid. Hãy so sánh origin hoặc hostname chính xác với allowlist đã định nghĩa, đồng thời kiểm tra port nếu policy yêu cầu.

## 4. Decode đúng một lần và ngăn double decoding

Một lỗi thường gặp là nhiều tầng cùng decode dữ liệu. Ví dụ một giá trị có thể được mã hóa hai lớp:

1. Dữ liệu thô chứa %252e%252e%252f.
2. Tầng đầu decode một lần thành %2e%2e%2f.
3. Tầng sau decode tiếp thành ../.
4. Tầng policy và tầng sử dụng đã nhìn thấy hai giá trị khác nhau.

Ứng dụng phải quy định rõ tầng nào chịu trách nhiệm decode mỗi thành phần. Sau khi parse/decode, chuyển giá trị đã xử lý qua các tầng dưới dạng một giá trị typed hoặc một đối tượng URL/path đã canonicalize. Không gọi decodeURIComponent, URL decode middleware hoặc decoder tùy ý thêm lần nữa.

Không giải mã lặp cho đến khi chuỗi không còn thay đổi. Cách làm này tạo ra số lớp decode không giới hạn và có thể biến dữ liệu hợp lệ thành dấu phân cách hoặc token cú pháp. Nếu giao thức cho phép nhiều lớp encoding, số lớp và vị trí của từng lớp phải được quy định cụ thể; nếu input có nhiều lớp hơn hợp đồng, từ chối.

Không nhất thiết phải từ chối mọi ký tự phần trăm còn lại sau một lần decode. Dấu % có thể là dữ liệu hợp lệ. Điều cần bảo đảm là không có tầng downstream âm thầm decode lại. Nếu một thư viện hoặc server bắt buộc decode lần nữa, hãy đưa hành vi đó vào canonicalization trước policy hoặc từ chối các biểu diễn nhập nhằng.

## 5. Xử lý percent-encoding không hợp lệ và UTF-8

Không phải chuỗi phần trăm nào cũng là percent-encoding hợp lệ. Các trường hợp lỗi gồm:

- Dấu % không có đủ hai chữ số hexadecimal theo sau.
- Hai ký tự sau % không phải hexadecimal.
- Byte sequence sau percent-decoding không phải UTF-8 hợp lệ khi giao thức yêu cầu UTF-8.
- Encoding overlong hoặc byte sequence không hợp lệ được một decoder permissive thay thế bằng ký tự U+FFFD.

Chính sách an toàn thường là từ chối biểu diễn sai định dạng thay vì cố sửa hoặc thay thế rồi tiếp tục. Nếu proxy, framework và ứng dụng xử lý malformed encoding khác nhau, một request có thể được kiểm tra trên một giá trị nhưng được route bằng giá trị khác.

Trong JavaScript, decodeURIComponent từ chối một số percent-encoding sai định dạng và UTF-8 không hợp lệ bằng URIError. Hãy bắt lỗi và chuyển thành phản hồi validation thống nhất; không fallback sang chuỗi thô:

~~~js
function decodeComponentStrict(rawComponent) {
  try {
    return decodeURIComponent(rawComponent);
  } catch {
    throw new TypeError("URL component có percent-encoding không hợp lệ");
  }
}
~~~

Hàm này minh họa decode một component đã được tách đúng. Không truyền toàn bộ URL vào hàm. Với query parameter đã được URLSearchParams parse, không gọi hàm này lần nữa.

## 6. Áp dụng policy sau decode và canonicalization

### 6.1. Scheme và origin

Khi chấp nhận URL để điều hướng hoặc fetch, parse URL rồi kiểm tra scheme, origin, host và port theo allowlist. Ví dụ:

~~~js
function validateDestination(rawValue) {
  const target = new URL(rawValue);
  const allowedOrigins = new Set([
    "https://docs.example.com",
    "https://support.example.com"
  ]);

  if (target.protocol !== "https:") {
    throw new Error("Chỉ cho phép HTTPS");
  }
  if (!allowedOrigins.has(target.origin)) {
    throw new Error("Origin không được phép");
  }
  if (target.username !== "" || target.password !== "") {
    throw new Error("Không cho phép userinfo trong URL");
  }

  return target;
}
~~~

Ví dụ chỉ chấp nhận URL tuyệt đối HTTPS có origin nằm trong allowlist. Nếu use case cho phép URL tương đối, cần chỉ định base URL tin cậy trước khi parse và kiểm tra origin kết quả. Không kiểm tra bằng prefix string như https://trusted.example vì hostname có thể chứa hậu tố do attacker kiểm soát.

### 6.2. Path traversal và dot segment

Path có thể chứa dot segment trực tiếp hoặc được percent-encode. Policy tìm chuỗi ../ trong raw input sẽ bỏ sót biến thể encoded. Cần dùng cùng quy tắc parse và normalization với router hoặc filesystem mà ứng dụng thực sự sử dụng, sau đó xác minh path canonical nằm trong phạm vi được phép.

Đối với route, hãy xác định rõ router có normalize dot segment, encoded slash và backslash hay không. Đối với filesystem, dùng API path của hệ điều hành, resolve đường dẫn dưới một root tin cậy rồi kiểm tra containment. Kiểm tra chuỗi bằng cách tìm substring ../ không đủ để chứng minh path nằm trong thư mục gốc.

Ví dụ minh họa kiểm tra containment sau khi resolve:

~~~js
import path from "node:path";

function resolveWithinRoot(rootDirectory, canonicalRelativePath) {
  const root = path.resolve(rootDirectory);
  const target = path.resolve(root, canonicalRelativePath);
  const relative = path.relative(root, target);

  if (
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative)
  ) {
    throw new Error("Path nằm ngoài thư mục được phép");
  }
  return target;
}
~~~

Hàm này giả định canonicalRelativePath đã được decode và kiểm tra theo chính sách path component trước khi gọi. Kiểm tra lexical path không giải quyết symlink hoặc TOCTOU; nếu người dùng có thể tạo symlink hoặc thay đổi filesystem, cần kiểm tra real path và thiết kế thao tác mở file để tránh race giữa check và use. Với upload, tên lưu trữ do server tạo thường an toàn và dễ kiểm soát hơn việc dùng tên client gửi làm path.

### 6.3. Redirect và open redirect

Nếu ứng dụng nhận URL redirect từ query parameter, phải lấy giá trị sau khi query parser decode, parse URL theo base tin cậy nếu cho phép URL tương đối, rồi kiểm tra origin/path. Không kiểm tra raw parameter trước decode. Không cho phép một tầng decode thêm sau khi policy đã chấp nhận.

Nếu sản phẩm chỉ cần chuyển hướng trong site, allowlist path hoặc origin nội bộ cụ thể. Nếu cho phép host ngoài, dùng allowlist origin chính xác và xem xét cả redirect tiếp theo từ đích được chọn. HTML-encoding hoặc URL-encoding không phải biện pháp thay thế policy redirect.

### 6.4. SSRF và URL fetch phía server

Khi server fetch URL do người dùng cung cấp, policy cần xét địa chỉ đích thực tế sau DNS resolution, không chỉ hostname trong chuỗi. Kiểm tra scheme, hostname, port, userinfo, IP literal và dải địa chỉ; từ chối loopback, link-local, private hoặc các dải nội bộ theo chính sách hạ tầng. Xử lý DNS rebinding bằng cách ràng buộc kiểm tra với địa chỉ thực sự được kết nối và kiểm soát redirect ở từng hop. Không cho client chỉ định proxy hoặc các thành phần kết nối ngoài hợp đồng.

URL parser canonicalize cú pháp, nhưng không chứng minh host an toàn để kết nối. DNS có thể trả nhiều địa chỉ hoặc thay đổi theo thời gian; nếu kiểm tra một IP rồi HTTP client resolve lại lần nữa, kết nối có thể đi đến địa chỉ khác. Dùng HTTP client và network egress policy có khả năng ràng buộc địa chỉ đích, giới hạn redirect và chặn truy cập mạng nội bộ.

## 7. Thứ tự xử lý trong một pipeline URL

Một pipeline nên có ranh giới rõ ràng:

~~~mermaid
flowchart TD
    A["Raw URL hoặc request target"] --> B["Giới hạn byte và kiểm tra encoding"]
    B --> C["Parse theo URL grammar"]
    C --> D["Tách scheme / host / path / query"]
    D --> E["Decode component đúng quy tắc"]
    E --> F["Canonicalize component và path"]
    F --> G{"Policy trên giá trị canonical"}
    G -- "Từ chối" --> R["Reject và log metadata an toàn"]
    G -- "Chấp nhận" --> H["Dùng đúng giá trị đã kiểm tra"]
    H --> I["Router / redirect / fetch / filesystem"]
~~~

Không phải mọi thành phần đều cần decode thủ công. URL parser hoặc query parser có thể đã decode một số phần theo hợp đồng. Trước khi gọi decoder, xác định parser đã làm gì. Tránh double decoding bằng cách ghi rõ kiểu/định danh trạng thái của dữ liệu: raw URL, parsed URL, decoded query value, canonical path segment. Không truyền tất cả dưới dạng chuỗi không phân biệt.

## 8. Khác biệt giữa proxy, router và ứng dụng

Một request có thể đi qua CDN, load balancer, reverse proxy, web server, framework router và business service. Mỗi tầng có thể:

- Decode percent-encoding một lần hoặc nhiều lần.
- Chuẩn hóa dấu slash, backslash và dot segment.
- Từ chối hoặc giữ nguyên malformed percent sequence.
- Giải mã UTF-8 permissive hoặc strict.
- Chuyển chữ hoa/thường trong host hoặc path.
- Diễn giải encoded slash như dữ liệu hoặc separator.

Nếu WAF kiểm tra trước khi decode nhưng backend route sau khi decode, policy có thể bị bypass. Nếu proxy và application decode với số lần khác nhau, cùng request có thể map đến hai resource khác nhau. Cần ghi nhận rõ tầng nào parse/decode, kiểm thử trên toàn tuyến và cấu hình các tầng dùng cùng semantics.

Không dùng header forwarded hoặc URL tái dựng từ header không tin cậy làm căn cứ policy nếu proxy chưa được xác thực. Chỉ tin forwarded host/proto từ proxy nằm trong trust boundary và cấu hình allowlist rõ. Với route bảo vệ tài nguyên, authorization phải chạy trên resource identifier/path canonical mà handler thực sự sử dụng.

## 9. Ví dụ query và path trong JavaScript

Ví dụ sau cho thấy query parser cung cấp giá trị đã decode, còn path cần được xử lý theo quy tắc segment:

~~~js
function readSearchRequest(rawUrl) {
  const parsed = new URL(rawUrl, "https://app.example");

  if (parsed.origin !== "https://app.example") {
    throw new Error("Origin không hợp lệ");
  }

  // URLSearchParams đã decode query theo form/query semantics.
  const searchTerm = parsed.searchParams.get("q") ?? "";

  // Pathname của URL giữ percent-encoding ở các component.
  // Tách segment trước, sau đó decode từng segment đúng một lần.
  const decodedSegments = parsed.pathname
    .split("/")
    .map((segment) => decodeComponentStrict(segment));

  for (const segment of decodedSegments) {
    if (
      segment === "." ||
      segment === ".." ||
      segment.includes("/") ||
      segment.includes("\\") ||
      segment.includes("\0")
    ) {
      throw new Error("Path segment không được phép");
    }
  }

  return { searchTerm, decodedSegments };
}
~~~

Đây là minh họa cho một route có policy cấm separator bên trong segment. WHATWG URL parser có thể chuẩn hóa dot segment trong lúc parse URL; vì vậy nếu cần từ chối cả nỗ lực traversal trước khi normalization, hãy kiểm tra request target thô tại boundary bằng parser phù hợp và vẫn xác minh path canonical cuối cùng. Không dùng ví dụ này như một router hoàn chỉnh; ứng dụng phải dùng cùng quy tắc path với server/router thực tế.

Ngoài ra, URLSearchParams xử lý dấu cộng theo form semantics, còn path segment không nên được xử lý bằng cùng quy tắc. Nếu rawUrl được lấy từ framework đã parse/decode sẵn, không lặp lại bước decode trên giá trị đó.

## 10. Encode khi xuất URL là một bước khác

Sau khi URL hoặc component đã được parse, canonicalize và policy chấp nhận, ứng dụng vẫn cần tạo output đúng context:

- Dùng URL API để xây dựng URL và encode từng query/path component.
- Dùng HTML attribute auto-escaping khi đặt URL vào href hoặc src.
- Dùng JSON serializer khi trả URL trong API.
- Không encode toàn bộ URL bằng URL component encoder.
- Không dùng HTML encoding để quyết định scheme hoặc host có được phép.

Ví dụ tạo query parameter:

~~~js
const target = new URL("/search", "https://app.example");
target.searchParams.set("q", userSearchTerm);
const outputUrl = target.href;
~~~

URLSearchParams encode giá trị query theo quy tắc phù hợp. Nếu outputUrl được đặt trong HTML href, vẫn dùng DOM API hoặc template auto-escaping. Nếu URL đích đến từ input bên ngoài, policy validation phải diễn ra trước khi sử dụng.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách sửa |
|---|---|---|
| Kiểm tra raw URL rồi mới decode | Policy không nhìn thấy separator hoặc dot segment đã encode. | Parse, decode component và canonicalize trước policy liên quan. |
| Decode toàn bộ URL trước khi parse | Ký tự dữ liệu có thể trở thành delimiter của URL. | Parse trước; chỉ decode đúng component. |
| Decode lặp qua nhiều tầng | Double encoding có thể biến thành traversal hoặc thay đổi route. | Quy định một chủ sở hữu decode và không decode lại. |
| Dùng một decoder cho path và query | Dấu cộng và reserved character có semantics khác nhau. | Dùng parser/API đúng cho từng component. |
| Chỉ tìm chuỗi ../ | Bỏ sót dot segment được encode hoặc dấu phân cách khác. | Dùng router/path canonicalization và kiểm tra containment. |
| So sánh hostname bằng prefix | Chấp nhận nhầm hostname có hậu tố do attacker kiểm soát. | Parse và so sánh hostname/origin chính xác. |
| Tin URL parser đồng nghĩa host an toàn | SSRF vẫn có thể đi đến IP nội bộ hoặc redirect không an toàn. | Kiểm tra DNS/IP, redirect và network egress. |
| Cho proxy và backend decode khác nhau | WAF, router và handler có thể bảo vệ/định tuyến khác resource. | Đồng nhất semantics và test end-to-end. |
| HTML-encode thay cho URL policy | Scheme hoặc đích redirect nguy hiểm vẫn được chấp nhận. | Validate URL semantics rồi encode theo sink cuối. |

## 12. Kiểm thử decode và policy

Kiểm thử phải đi qua đúng pipeline từ request target đến handler hoặc HTTP client. Test đơn vị cho decoder là cần thiết nhưng chưa đủ nếu reverse proxy hoặc framework có bước normalization riêng.

| Nhóm | Dữ liệu kiểm thử | Kết quả mong đợi |
|---|---|---|
| Percent hex case | %2f và %2F; %2e và %2E. | Cùng được hiểu theo quy tắc component, policy không phân biệt sai do hex case. |
| Encoded dot | Segment ., .. và dạng percent-encoded. | Path canonical không thoát khỏi vùng cho phép; chính sách reject/normalize nhất quán. |
| Encoded separators | %2F, %5C và biến thể chữ hoa/thường. | Không thay đổi ranh giới segment ngoài policy; proxy/router/backend thống nhất. |
| Double encoding | %252e%252e%252f và %252F. | Không có tầng decode lần hai ngoài hợp đồng. |
| Query plus | Dấu +, %2B và %20 trong query. | Query parser phân biệt dấu cộng literal và khoảng trắng đúng semantics. |
| Reserved characters | %3F, %23, %40, %3A, %26 và %3D. | Không decode trước parse làm thay đổi cấu trúc URL. |
| Malformed encoding | %, %G0, byte UTF-8 thiếu hoặc overlong. | Từ chối rõ ràng; không fallback sang raw hoặc thay thế âm thầm. |
| Host canonicalization | Host chữ hoa, IDN, trailing dot, userinfo, port và hostname gần giống. | So sánh origin/hostname theo parser và allowlist chính xác. |
| Redirect | URL tuyệt đối, tương đối, scheme lạ và chuỗi redirect nhiều bước. | Chỉ đích được policy cho phép mới được sử dụng. |
| SSRF | Loopback, private IP, link-local, IPv6, DNS nhiều địa chỉ và redirect. | Không kết nối mạng nội bộ hoặc địa chỉ ngoài policy. |
| Pipeline differential | Cùng request qua CDN/proxy/router/backend. | Mọi tầng dùng cùng canonical target và cùng quyết định policy. |
| Output context | URL được render vào href và JSON. | URL policy và output encoding được áp dụng độc lập. |

Với path traversal, kiểm tra cả path mà router nhìn thấy và filesystem path cuối cùng. Với SSRF, kiểm tra địa chỉ thực sự được kết nối, không chỉ URL string. Với redirect, kiểm tra từng hop nếu client tự động follow redirect. Ghi nhận phiên bản parser, proxy và runtime trong test để dễ phát hiện thay đổi hành vi sau nâng cấp.

## 13. Checklist thiết kế và review

1. URL thô được giới hạn kích thước và parse bằng parser chuẩn nào?
2. Policy đang áp dụng trên raw string, parsed component, decoded value hay canonical value?
3. Mỗi thành phần URL được decode theo đúng grammar và đúng số lần chưa?
4. Query parser đã decode chưa; có vô tình decode query value lần hai không?
5. Path có xử lý encoded slash, backslash, dot segment và NUL theo một chính sách thống nhất không?
6. Malformed percent-encoding và UTF-8 có bị từ chối rõ ràng không?
7. Proxy, WAF, router và application có cùng cách parse/decode/normalize không?
8. Scheme, hostname, port, origin, userinfo và redirect có được allowlist trên giá trị canonical không?
9. Nếu server fetch URL, DNS/IP, redirect và network egress có được kiểm soát không?
10. Giá trị đã được policy chấp nhận có bị một tầng sau decode hoặc normalize thêm không?
11. Khi xuất, URL có được encode theo context cuối như HTML attribute hoặc JSON không?
12. Test có bao gồm encoded, double-encoded, malformed, mixed-case và pipeline end-to-end không?

Policy URL chỉ đáng tin khi được áp dụng trên chính giá trị mà router, redirect handler, filesystem hoặc HTTP client sẽ sử dụng. Hãy parse trước, decode đúng thành phần, canonicalize theo một quy tắc thống nhất rồi mới quyết định cho phép hay từ chối. Giữ một chủ sở hữu decode trong pipeline và kiểm thử mọi tầng giúp ngăn encoded input vượt policy hoặc biến thành một đích tài nguyên khác ở bước xử lý tiếp theo.
