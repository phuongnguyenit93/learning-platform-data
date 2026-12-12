# Không encode toàn bộ URL một cách mù quáng

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **URL context**. Nội dung giải thích cách xây dựng và xử lý URL an toàn bằng cách phân tích cấu trúc trước, mã hóa đúng từng thành phần và xác thực đích theo chính sách. URL là một cấu trúc có dấu phân cách mang ý nghĩa: scheme, authority, path, query và fragment. Mỗi phần có quy tắc riêng. Mã hóa toàn bộ chuỗi URL bằng một hàm dành cho component có thể phá vỡ cấu trúc; dùng hàm mã hóa URI tổng quát cho một giá trị do người dùng kiểm soát có thể để lọt dấu phân cách và thay đổi ý nghĩa URL.

Mục tiêu bảo mật là giữ ranh giới giữa dữ liệu và cú pháp URL. Hãy parse URL bằng parser phù hợp, đưa dữ liệu vào đúng component bằng API chuyên dụng, xác thực scheme/host/path theo nghiệp vụ, tránh encode/decode lặp và encode thêm theo ngữ cảnh output cuối cùng như HTML attribute hoặc JSON.

## 1. URL là cấu trúc, không phải một chuỗi văn bản bất kỳ

Một URL tuyệt đối thường có dạng:

~~~text
scheme://authority/path?query#fragment
~~~

Ví dụ:

~~~text
https://shop.example.test/products/blue-shirt?color=navy&size=m#details
~~~

Các thành phần có vai trò khác nhau:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Scheme | Giao thức hoặc cách xử lý tài nguyên. | `https` |
| Authority | Host, có thể kèm port và user information. | `shop.example.test` |
| Path | Đường dẫn tới tài nguyên hoặc route. | `/products/blue-shirt` |
| Query | Các tham số bổ sung sau dấu hỏi. | `color=navy&size=m` |
| Fragment | Vị trí hoặc trạng thái phía client sau dấu thăng. | `details` |

Dấu `:`, `/`, `?`, `#`, `&` và `=` có ý nghĩa cấu trúc trong những vị trí nhất định. Một ký tự như dấu cách, dấu tiếng Việt hoặc dấu nháy có thể cần percent-encoding khi xuất hiện trong một component. Tuy nhiên, không phải dấu phân cách nào cũng cần được mã hóa ở mọi vị trí.

Ví dụ, dấu `&` trong query thường phân tách các cặp key/value; nếu nó là dữ liệu bên trong giá trị của một tham số thì phải được mã hóa để không tạo thêm tham số. Dấu `/` phân tách các segment của path; nếu nó là một phần của một ID đơn lẻ thì cần xử lý như dữ liệu của segment. Mã hóa đúng phụ thuộc vào vị trí dữ liệu sẽ được đặt vào.

Vì vậy, trước khi encode, hãy trả lời hai câu hỏi:

1. Chuỗi này là một URL hoàn chỉnh do ứng dụng kiểm soát hay chỉ là một giá trị cần đưa vào URL?
2. Giá trị sẽ nằm trong path segment, query key, query value, fragment hay một component khác?

Nếu không xác định được component đích, chưa thể chọn đúng cách encode.

## 2. Percent-encoding và các nhóm ký tự

Percent-encoding biểu diễn một byte bằng dấu phần trăm theo sau là hai chữ số thập lục phân. Với URL hiện đại, văn bản Unicode thường được chuyển thành byte UTF-8 trước rồi từng byte cần mã hóa được biểu diễn bằng một escape phần trăm và cặp chữ số hex.

Ví dụ, ký tự tiếng Việt có thể chiếm nhiều byte UTF-8; vì vậy một ký tự không nhất thiết tương ứng với một escape đơn. Khi kiểm thử, hãy xem byte sequence hoặc giá trị sau khi parse, không chỉ nhìn chuỗi hiển thị.

Có thể phân biệt ba nhóm khái niệm:

- **Unreserved characters:** chữ ASCII, chữ số, dấu gạch ngang, dấu chấm, dấu gạch dưới và dấu ngã có thể xuất hiện trực tiếp trong nhiều component theo quy tắc URI.
- **Reserved characters:** các ký tự như `:`, `/`, `?`, `#`, `[`, `]`, `@`, `!`, `&`, `'`, `(`, `)`, `*`, `+`, `,`, `;`, `=` có ý nghĩa phân cách hoặc cú pháp trong một số component.
- **Các ký tự cần mã hóa theo component:** dấu cách, ký tự điều khiển, ký tự ngoài ASCII và ký tự reserved khi chúng được dùng như dữ liệu thay vì delimiter.

Không nên tự viết bảng mã hóa bằng cách thay một vài ký tự phổ biến. Bộ mã hóa cần xử lý byte UTF-8, ký tự không hợp lệ và quy tắc component chính xác. Cũng cần nhớ percent-encoding không phải mã hóa bí mật; URL vẫn có thể xuất hiện trong history, log, referrer, proxy hoặc hệ thống giám sát.

## 3. Vì sao không encode toàn bộ URL một cách mù quáng?

Có hai lỗi đối lập thường gặp.

### Dùng encodeURIComponent cho toàn bộ URL

`encodeURIComponent` dành cho một component, chẳng hạn query value hoặc path segment. Nó mã hóa cả những dấu phân cách cần thiết để URL hoạt động như một cấu trúc.

~~~js
const rawUrl = "https://shop.example.test/search?q=áo xanh&sort=price";
const wrong = encodeURIComponent(rawUrl);
~~~

Kết quả là dấu `:`, `/`, `?`, `=`, `&` và nhiều ký tự cấu trúc bị mã hóa. Chuỗi thu được không còn là URL có các thành phần ban đầu; nó là một giá trị đã encode. Nếu truyền giá trị này vào nơi mong đợi URL, trình duyệt có thể coi nó là relative URL hoặc một chuỗi không có scheme hợp lệ.

Cách sửa không phải là giải mã tùy tiện sau đó. Hãy parse URL hoặc xây dựng URL mới, rồi chỉ encode component chứa dữ liệu.

### Dùng encodeURI cho cả URL chứa dữ liệu không tin cậy

`encodeURI` giữ lại nhiều dấu phân cách URL như `?`, `&`, `=`, `#` và `/` vì nó giả định đầu vào đã là một URI có cấu trúc. Nếu dữ liệu không tin cậy được nối vào URL trước khi gọi hàm này, những dấu phân cách trong dữ liệu có thể vẫn giữ ý nghĩa cú pháp.

~~~js
const userSearch = "áo xanh&admin=true";
const rawUrl = "https://shop.example.test/search?q=" + userSearch;
const encoded = encodeURI(rawUrl);
~~~

Trong ví dụ, dấu `&` thuộc giá trị tìm kiếm nhưng vẫn có thể được hiểu là dấu phân cách query. Kết quả có thể chứa thêm tham số ngoài dự kiến. Đây là lỗi ranh giới giữa dữ liệu và cú pháp.

### Quy tắc lựa chọn

| API/cách làm | Phạm vi phù hợp | Không nên dùng khi |
|---|---|---|
| `encodeURI` | Encode một URI đã có cấu trúc, trong đó dấu phân cách cần được giữ. | Xây dựng URL từ các giá trị không tin cậy hoặc encode một query value/path segment riêng. |
| `encodeURIComponent` | Encode một component value, ví dụ một path segment hoặc giá trị query được ghép thủ công. | Encode toàn bộ URL hoặc một chuỗi đã chứa các delimiter cần giữ nguyên. |
| `URL` | Parse, chuẩn hóa cấu trúc và thao tác với URL tuyệt đối hoặc relative URL theo base rõ ràng. | Thay thế cho chính sách cho phép scheme/host; parser không tự quyết định URL nào được phép. |
| `URLSearchParams` | Tạo, đọc và cập nhật query parameters theo quy tắc form URL encoding. | Xử lý path, scheme, host hoặc fragment như thể chúng là query. |
| API URL của framework | Xây dựng route theo hợp đồng của framework. | Bỏ qua kiểm tra route, quyền truy cập hoặc quy tắc redirect. |

Không có một hàm encode duy nhất phù hợp cho mọi vị trí. Hãy chọn API dựa trên component và ngữ nghĩa của dữ liệu.

## 4. Dùng URL và URLSearchParams để xây dựng URL

Khi có URL base đáng tin và cần thêm query parameters, dùng `URL` và `URLSearchParams` thay vì nối chuỗi:

~~~js
const url = new URL("/search", "https://shop.example.test");

url.searchParams.set("q", userSearch);
url.searchParams.set("sort", "price");
url.searchParams.set("page", String(pageNumber));

const requestUrl = url.href;
~~~

`URLSearchParams` tự xử lý việc serialize key/value. Không gọi `encodeURIComponent` trước khi truyền giá trị vào `searchParams.set`; nếu encode trước, API sẽ encode dấu phần trăm lần nữa và tạo double-encoding.

Ví dụ sai:

~~~js
const params = new URLSearchParams();
params.set("q", encodeURIComponent(userSearch));
~~~

Ví dụ đúng:

~~~js
const params = new URLSearchParams();
params.set("q", userSearch);
~~~

`URLSearchParams` thường serialize khoảng trắng thành dấu `+`, theo quy tắc application/x-www-form-urlencoded. Khi parse query bằng cùng quy tắc, `+` được diễn giải là khoảng trắng. Nếu cần biểu diễn dấu cộng thực sự trong giá trị, serializer sẽ encode nó phù hợp. Không tự thay `+` và `%20` trên chuỗi đã serialize nếu chưa xác định hợp đồng của endpoint.

Khi có nhiều giá trị cùng tên, xác định rõ dùng `set` hay `append`:

- `set(name, value)` thay các giá trị hiện có của key bằng một giá trị.
- `append(name, value)` thêm một giá trị nữa cho cùng key.
- `get(name)` trả về giá trị đầu tiên.
- `getAll(name)` trả về tất cả giá trị.

Backend và frontend cần thống nhất cách xử lý query key lặp. Nếu một lớp dùng giá trị đầu tiên còn lớp khác dùng giá trị cuối cùng, request có thể bị diễn giải khác nhau giữa gateway, framework và ứng dụng. Với tham số nhạy cảm như redirect target, tenant, role hoặc format, nên từ chối key lặp nếu hợp đồng không cho phép.

## 5. Encode path segment, không encode cả path

Path được chia thành các segment bằng dấu `/`. Nếu một ID hoặc tên tài nguyên là dữ liệu đơn lẻ, hãy encode nó như một segment riêng. Không encode toàn bộ path vì sẽ mã hóa cả các dấu `/` phân cách cấu trúc; cũng không để dữ liệu có dấu `/` tự tạo segment mới.

Ví dụ:

~~~js
function buildProductUrl(productId) {
  const url = new URL("/products/", "https://shop.example.test");
  const segment = encodeURIComponent(productId);

  url.pathname = "/products/" + segment;
  return url;
}
~~~

Nếu `productId` chứa dấu `/`, `encodeURIComponent` mã hóa dấu đó trong component. Tuy nhiên, cần kiểm thử hành vi thực tế của URL parser, reverse proxy và framework route, bởi một số tầng có thể decode `%2F` trước khi định tuyến. Với identifier không được chứa slash, chính sách tốt hơn là từ chối slash và các separator không được phép ở tầng validation; percent-encoding không nên được dùng để lách hợp đồng identifier.

Nếu cần ghép nhiều segment, encode từng segment rồi ghép bằng dấu `/` cố định:

~~~js
const segments = ["users", userId, "documents", documentId];
const path = "/" + segments.map(encodeURIComponent).join("/");
~~~

Ở đây, dấu `/` được tạo bởi ứng dụng để phân tách segment. Mỗi giá trị riêng lẻ được encode trước khi đưa vào path. Không truyền nguyên một path do người dùng cung cấp vào phép ghép này.

Đối với route có cấu trúc phức tạp, ưu tiên router hoặc URL builder của framework. Path segment encoding không thay thế kiểm tra quyền truy cập tài nguyên, ngăn path traversal hoặc xác thực ID tồn tại.

## 6. Query key, query value và fragment

Query có thể chứa nhiều cặp key/value. Cần encode từng key và value theo quy tắc query, đồng thời xác định chính sách cho key lặp, thứ tự và tham số không được phép.

Ví dụ dùng `URLSearchParams`:

~~~js
const url = new URL("/reports", "https://portal.example.test");

url.searchParams.set("filter", userFilter);
url.searchParams.set("owner", selectedOwner);
url.searchParams.set("page", "2");
~~~

Không ghép query bằng cách nối chuỗi không encode:

~~~js
// Không an toàn: userFilter có thể thay đổi cấu trúc query.
const url = "/reports?filter=" + userFilter + "&page=2";
~~~

Nếu bắt buộc xử lý query string thô do một giao thức đặc biệt cung cấp, hãy dùng parser đúng định dạng. Không dùng split thủ công trên `&` và `=` nếu parser phải xử lý percent-encoding, dấu bằng trong value, key lặp hoặc ký tự Unicode.

Fragment bắt đầu bằng `#` và thường được browser xử lý phía client; nó không được gửi tới server trong HTTP request thông thường. Khi đặt dữ liệu vào fragment, encode component phù hợp và không dùng fragment như nơi lưu secret vì URL có thể bị ghi vào history, log phía client, screenshot hoặc chia sẻ. Nếu fragment điều khiển route client-side, parse và validate route/state theo allowlist.

## 7. Parse và xác thực URL hoàn chỉnh do người dùng cung cấp

Đôi khi sản phẩm cho phép người dùng nhập URL hoàn chỉnh, ví dụ liên kết hồ sơ, webhook callback hoặc redirect. Trường hợp này khác với việc thêm một giá trị vào query. Không encode toàn bộ input để biến nó thành URL; hãy parse nó thành các thành phần rồi kiểm tra theo chính sách.

Ví dụ chỉ chấp nhận liên kết HTTPS đến các host được phê duyệt:

~~~js
const allowedHosts = new Set([
  "docs.example.test",
  "support.example.test"
]);

function validateExternalUrl(rawValue) {
  let parsed;

  try {
    parsed = new URL(rawValue);
  } catch {
    return null;
  }

  if (parsed.protocol !== "https:") return null;
  if (!allowedHosts.has(parsed.hostname)) return null;
  if (parsed.username || parsed.password) return null;

  return parsed;
}
~~~

Kiểm tra sau khi parse, bởi URL parser xử lý các chi tiết như host, port, IDN và dạng biểu diễn URL. So sánh hostname theo ranh giới chính xác. Nếu cần cho phép subdomain, dùng quy tắc có ranh giới dấu chấm; kiểm tra chuỗi chỉ bằng `endsWith("example.test")` có thể chấp nhận một hostname khác chỉ tình cờ kết thúc bằng cùng chuỗi.

Nếu chức năng chỉ cho phép URL nội bộ, parse với base origin đáng tin và kiểm tra `origin` của kết quả:

~~~js
function validateInternalUrl(rawValue) {
  let parsed;

  try {
    parsed = new URL(rawValue, window.location.origin);
  } catch {
    return null;
  }

  if (parsed.origin !== window.location.origin) return null;
  if (parsed.username || parsed.password) return null;

  return parsed;
}
~~~

URL dạng `//other-host/...` có thể được giải quyết thành URL tuyệt đối ngoài origin khi có base. Vì vậy, kiểm tra chuỗi thô có bắt đầu bằng `/` là chưa đủ. Hãy kiểm tra URL đã parse và chỉ cho phép các route cần thiết.

Parser không tự quyết định URL an toàn. Một URL parse thành công vẫn có thể dùng scheme, host hoặc route không được phép. Cần xác định rõ redirect policy, danh sách host, port, path, credential và cách xử lý fragment.

## 8. Open redirect và URL điều hướng

Một endpoint redirect thường nhận tham số như `next`, `returnTo` hoặc `redirect`. Nếu ứng dụng nhận một URL tuyệt đối bất kỳ rồi điều hướng tới đó, kẻ tấn công có thể lợi dụng domain tin cậy để đưa người dùng tới trang giả mạo.

Các biện pháp:

- Ưu tiên nhận một route ID hoặc đường dẫn nội bộ đã được allowlist thay vì URL hoàn chỉnh.
- Nếu nhận URL, parse bằng URL API và kiểm tra origin/host theo chính sách.
- Từ chối scheme không được hỗ trợ, credential trong URL và host ngoài danh sách.
- Không dùng encode toàn bộ URL để che đi đích thực; encoding không thay thế xác thực.
- Xử lý rõ URL relative, absolute và protocol-relative.
- Kiểm thử redirect sau nhiều bước, bao gồm endpoint đích cũng có redirect parameter.

Ví dụ route allowlist:

~~~js
const redirectRoutes = {
  dashboard: "/dashboard",
  settings: "/account/settings",
  help: "/help"
};

function chooseRedirect(routeKey) {
  return redirectRoutes[routeKey] || "/dashboard";
}
~~~

Client-side kiểm tra không thay thế kiểm tra phía server. Nếu server thực hiện HTTP redirect, chính server phải áp dụng chính sách đích; không tin một giá trị đã được frontend kiểm tra.

## 9. URL encoding không phải HTML attribute encoding

Một URL hợp lệ vẫn có thể cần được encode thêm khi đặt vào HTML. Percent-encoding xử lý dữ liệu bên trong component URL. HTML attribute encoding giữ giá trị URL ở trong ranh giới của thuộc tính HTML.

Ví dụ template server:

~~~html
<a href="{{ url }}">Mở liên kết</a>
~~~

Template engine cần auto-escape theo ngữ cảnh HTML attribute. Giá trị `url` phải được xây dựng và kiểm tra theo chính sách URL trước đó. Hai bước bảo vệ hai ranh giới khác nhau:

1. Parse/build URL và encode từng component URL.
2. Khi render vào HTML, dùng HTML attribute encoding hoặc cơ chế auto-escaping phù hợp.

Không dùng HTML entity như `&amp;` để thay cho query encoding khi tạo URL. Khi render HTML, dấu `&` trong attribute có thể được serialize thành `&amp;`; browser giải mã HTML entity khi đọc thuộc tính, rồi URL parser xử lý query. Không tự encode HTML trước khi đưa vào `URLSearchParams`, nếu không giá trị URL sẽ chứa entity literal.

Tương tự, khi trả URL trong JSON, dùng JSON serializer. URL percent-encoding không thay thế JSON serialization. Nếu gán URL bằng DOM API, vẫn phải validate URL trước khi đặt vào `href` hoặc `src`.

## 10. Double-encoding và double-decoding

Một lỗi phổ biến là encode một giá trị nhiều lần ở các tầng khác nhau. Ví dụ, một dấu `%` đã được encode thành `%25`; nếu lại encode lần nữa, dấu `%` của escape trước có thể thành `%25` và chuỗi không còn được diễn giải như dự định. Khi decode nhiều lần, dữ liệu có thể biến đổi sau khi validation đã chạy.

Quy tắc vận hành:

- Xác định tầng chịu trách nhiệm encode mỗi component.
- Chỉ encode giá trị thô một lần tại ranh giới đưa nó vào component URL.
- Không encode lại giá trị đã được serializer URL xử lý.
- Parse URL trước khi đọc component; không decode toàn bộ URL rồi parse lại.
- Decode theo quy tắc giao thức đúng một lần ở ranh giới thích hợp.
- Nếu dữ liệu không hợp lệ hoặc có escape sai định dạng, từ chối thay vì thử decode theo nhiều cách.
- Không kiểm tra một dạng rồi sử dụng một dạng khác sau decode/normalize.

`decodeURIComponent` có thể ném `URIError` nếu chuỗi chứa percent escape không hợp lệ hoặc byte sequence UTF-8 không hợp lệ. Cần xử lý lỗi rõ ràng và không tiếp tục với một giá trị thay thế ngoài dự kiến.

Ví dụ wrapper có xử lý lỗi:

~~~js
function decodeComponentOnce(rawValue) {
  try {
    return decodeURIComponent(rawValue);
  } catch {
    throw new Error("INVALID_URL_ENCODING");
  }
}
~~~

Hàm này chỉ minh họa decode một component theo hợp đồng cụ thể. Không áp dụng nó lên toàn bộ URL. Khi dùng `URLSearchParams`, parser đã xử lý query encoding; thường không cần gọi decode thủ công thêm lần nữa.

## 11. Canonicalization và path traversal

URL có thể có nhiều dạng biểu diễn cho một đường dẫn hoặc component. Parser có thể chuẩn hóa dot segment, host hoặc encoding theo quy tắc URL. Proxy, web server, framework và ứng dụng có thể khác nhau về thời điểm decode. Nếu các tầng diễn giải khác nhau, kiểm tra bảo mật có thể áp dụng lên một giá trị nhưng router hoặc file handler sử dụng giá trị khác.

Với đường dẫn có tác động bảo mật:

- Parse bằng cùng thư viện hoặc quy tắc với thành phần định tuyến khi có thể.
- Canonicalize trước khi kiểm tra allowlist/path policy, theo đúng thứ tự của framework.
- Không decode một lần ở gateway rồi decode lần nữa trong ứng dụng nếu hợp đồng không quy định rõ.
- Xác định cách xử lý encoded slash, backslash, dot segment, dấu chấm cuối và separator của hệ điều hành.
- Dùng API filesystem an toàn, resolve path dưới thư mục gốc cố định và kiểm tra kết quả; không dựa vào nối chuỗi path.
- Kiểm tra symlink và quyền truy cập filesystem nếu ứng dụng mở file.
- Ưu tiên identifier nội bộ thay vì cho client gửi đường dẫn filesystem.

Percent-encoding không phải cơ chế chống path traversal. Một path segment được encode vẫn có thể được decode ở tầng sau. Nếu nghiệp vụ yêu cầu một ID không chứa dấu phân cách hoặc dot segment, validate và từ chối các giá trị đó theo chính sách; không cố làm chúng hợp lệ bằng cách encode.

Cũng không nên tự giải mã mọi chuỗi `%xx` để "xem URL thật". Hãy để URL parser và framework thực hiện đúng một lần theo giao thức, rồi áp dụng policy trên giá trị canonical mà route handler thực sự dùng.

## 12. URL trong các chức năng server-side fetch

Nếu backend nhận URL để tải ảnh, preview, webhook hoặc import nội dung, đây là một ranh giới khác với URL dùng để điều hướng browser. Rủi ro bao gồm server-side request forgery (SSRF), truy cập địa chỉ nội bộ, redirect tới host không được phép và DNS rebinding.

Chỉ encode URL không giải quyết các rủi ro này. Một quy trình fetch cần:

1. Parse URL và chỉ cho phép scheme cần thiết, thường là HTTPS.
2. Kiểm tra hostname theo allowlist hoặc chính sách nghiệp vụ rõ ràng.
3. Resolve DNS và kiểm tra địa chỉ IP đích theo chính sách mạng; từ chối loopback, private, link-local và các vùng nhạy cảm nếu chức năng không cần.
4. Kiểm tra lại sau mỗi redirect hoặc tắt redirect tự động.
5. Giới hạn port, thời gian, số redirect, kích thước response và loại nội dung.
6. Không để URL do người dùng gửi truy cập metadata service hoặc endpoint quản trị nội bộ.
7. Áp dụng network egress policy ở hạ tầng như một lớp bảo vệ bổ sung.

Allowlist hostname đơn thuần có thể chưa đủ nếu hostname resolve sang địa chỉ không được phép hoặc thay đổi giữa các lần kiểm tra và kết nối. Việc xác thực đích phải gắn với địa chỉ thực sự được kết nối và cách client HTTP xử lý DNS/redirect.

## 13. Kiểm thử URL encoding theo component

Một bộ test cần bao phủ từng component và kiểm tra cả giá trị sau khi parse, không chỉ so sánh chuỗi serialize.

| Component | Dữ liệu kiểm thử | Điều cần xác minh |
|---|---|---|
| Path segment | Dấu cách, tiếng Việt, dấu `/`, `%`, `?`, `#`, `.` và `..`. | Một giá trị không tạo thêm segment hoặc delimiter ngoài ý muốn; route nhận đúng ID. |
| Query value | `&`, `=`, `+`, dấu cách, `%`, `#`, Unicode và chuỗi rỗng. | Giá trị được giữ nguyên sau serialize/parse; không phát sinh tham số mới. |
| Query key | Ký tự Unicode, dấu phân cách, key lặp. | Key được parse nhất quán; chính sách key trùng được áp dụng. |
| Fragment | Dấu `#`, dấu cách, Unicode và route state. | Fragment không làm thay đổi query/path; client parse theo allowlist. |
| Full URL | Scheme lạ, host lạ, port, credential, protocol-relative và relative URL. | URL parse thành công chưa đủ; policy scheme/origin/host/route được áp dụng. |
| HTML output | URL chứa `&`, dấu nháy và ký tự đặc biệt. | URL encoding và HTML attribute encoding được thực hiện ở đúng lớp. |
| Encoding edge | Percent escape sai, UTF-8 lỗi, encode/decode hai lần. | Parser từ chối input malformed; không có double-decode hoặc khác biệt giữa tầng. |

Các test cụ thể nên bao gồm:

- Đưa một query value chứa `&` và `=`; xác minh sau khi parse chỉ có một giá trị cho key dự kiến.
- Đưa một path ID chứa slash; xác minh ứng dụng từ chối hoặc xử lý như một segment theo chính sách.
- Đưa một chuỗi có `%` literal; xác minh không bị encode/decode nhiều lần ngoài ý muốn.
- Gửi key lặp cho tham số nhạy cảm; xác minh API từ chối hoặc áp dụng một quy tắc thống nhất.
- So sánh URL trước và sau khi đi qua proxy, framework router và application handler.
- Thử redirect tới host ngoài allowlist; xác minh server từ chối.
- Thử URL có host được cho phép nhưng redirect sang địa chỉ không được phép trong luồng server-side fetch.
- Xác minh URL hiển thị trong HTML không làm thay đổi cấu trúc attribute và vẫn điều hướng tới đích đã được kiểm tra.

## 14. Ví dụ tổng hợp: tạo URL tìm kiếm

Giả sử một trang tìm kiếm nhận từ người dùng cụm từ, bộ lọc và trang hiện tại. URL cần được xây dựng với path cố định và query values được thêm qua API:

~~~js
function buildSearchUrl(queryText, category, page) {
  const url = new URL("/search", "https://shop.example.test");

  url.searchParams.set("q", queryText);
  url.searchParams.set("category", category);
  url.searchParams.set("page", String(page));

  return url;
}

const searchUrl = buildSearchUrl(
  "áo xanh&sort=admin",
  "clothing",
  2
);
~~~

Dấu `&sort=admin` là dữ liệu trong giá trị `q`. `URLSearchParams` mã hóa nó bên trong giá trị thay vì tạo một tham số `sort` mới. Ứng dụng vẫn cần validate category và page theo schema, giới hạn độ dài query, rate limit tìm kiếm và kiểm tra quyền nếu kết quả chứa dữ liệu riêng tư.

Nếu URL được hiển thị thành liên kết HTML, template phải auto-escape attribute. Nếu URL được trả trong JSON, dùng JSON serializer. Nếu URL được gửi tới backend fetch, áp dụng chính sách SSRF riêng. Một URL được dựng đúng component mới chỉ giải quyết cấu trúc; nó không tự chứng minh đích hoặc hành động được phép.

## 15. Checklist triển khai

- [ ] Đã xác định dữ liệu cần đưa vào URL component nào: path segment, query key/value hay fragment.
- [ ] Không dùng `encodeURIComponent` cho toàn bộ URL.
- [ ] Không dựa vào `encodeURI` để bảo vệ dữ liệu không tin cậy được nối vào URL.
- [ ] Dùng `URL` để parse/build cấu trúc và `URLSearchParams` cho query.
- [ ] Encode từng path segment độc lập; dấu `/` phân cách do ứng dụng tạo.
- [ ] Không encode trước giá trị đưa vào `URLSearchParams`; tránh double-encoding.
- [ ] Query key lặp được xử lý theo một chính sách thống nhất giữa gateway, framework và backend.
- [ ] URL hoàn chỉnh do người dùng cung cấp được parse rồi kiểm tra scheme, origin, host, port, credential và route.
- [ ] Redirect chỉ tới route/host được phép; kiểm tra ở server.
- [ ] Path được canonicalize theo đúng quy tắc router; không decode nhiều lần và có kiểm soát path traversal.
- [ ] URL percent-encoding được tách biệt với HTML attribute encoding và JSON serialization.
- [ ] Server-side fetch có kiểm soát SSRF, DNS, IP đích, redirect, port, timeout và response size.
- [ ] Có test cho Unicode, delimiter, `%`, `+`, dấu cách, key lặp, malformed escape và các tầng proxy/router.
- [ ] Không ghi URL chứa token hoặc dữ liệu nhạy cảm vào log nếu không cần; redaction query secrets.

## 16. Kết luận

Không encode toàn bộ URL một cách mù quáng vì URL gồm nhiều component với delimiter và quy tắc riêng. `encodeURIComponent` phù hợp cho một giá trị component; `encodeURI` giữ lại dấu phân cách của URI và không bảo vệ dữ liệu không tin cậy được nối vào URL. Hãy dùng URL parser và URLSearchParams để xây dựng cấu trúc, encode từng path segment hoặc query value đúng vị trí, xác thực URL hoàn chỉnh theo chính sách và tránh decode lặp. Cuối cùng, xử lý riêng HTML attribute, JSON và server-side fetch: URL encoding giữ cấu trúc URL, còn các lớp khác có ranh giới bảo mật riêng.
