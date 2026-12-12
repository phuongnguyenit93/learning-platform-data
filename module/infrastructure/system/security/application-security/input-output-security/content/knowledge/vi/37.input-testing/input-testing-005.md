# Test parser differential giữa proxy và application

Một request HTTP thường đi qua CDN, WAF, load balancer hoặc reverse proxy trước khi tới application server. Mỗi thành phần có thể parse request, chuẩn hóa header, giải mã request target, xác định ranh giới body hoặc chuyển đổi HTTP version. Nếu proxy và application hiểu cùng một luồng byte theo hai cách khác nhau, một thành phần có thể kiểm tra request A trong khi thành phần tiếp theo thực thi request B. Sự lệch nhau này có thể gây request desynchronization, request smuggling, cache poisoning, sai routing hoặc bypass chính sách bảo mật.

**Test parser differential giữa proxy và application** là kiểm thử có kiểm soát để xác định các thành phần trong đường đi có cùng cách hiểu cấu trúc và ý nghĩa của request hay không. Với request hợp lệ được chấp nhận, các thành phần phải thống nhất ranh giới request, method, authority, target, header và body sau những phép chuyển đổi đã được tài liệu hóa. Với request mơ hồ hoặc sai grammar, hệ thống phải từ chối nhất quán và không để phần byte còn lại bị hiểu thành một request khác.

Đây là kiểm thử phòng thủ ở môi trường cô lập. Không chạy corpus gây desynchronization trên production hoặc trên hệ thống bên thứ ba. Mục tiêu là chứng minh proxy, WAF, gateway và application cùng thực thi một contract, không tạo một đường thử nghiệm có thể làm nhiễu kết nối của người dùng khác.

## 1. Vì sao cần kiểm thử khác biệt parser?

Proxy và application thường không dùng cùng parser hoặc cùng phiên bản thư viện. Proxy có thể kết thúc kết nối client, parse request rồi tạo một request mới trên kết nối upstream. Application server lại parse representation upstream theo quy tắc riêng. Một số thành phần còn decode, normalize hoặc chuyển đổi body trước khi forward.

Các khác biệt có thể xuất hiện ở:

- Ranh giới request/body và cách tính độ dài.
- Header trùng lặp, casing, whitespace, thứ tự hoặc cách nối nhiều field line.
- Request target, percent-encoding, dot segment, slash và Unicode.
- Content-Type, charset, content coding và multipart boundary.
- HTTP/2 pseudo-header và chuyển đổi sang HTTP/1.1.
- Duplicate key trong JSON/XML/form và cách parser chọn giá trị.
- Trailer, hop-by-hop header và metadata do proxy thêm.

Nếu WAF kiểm tra một representation nhưng router hoặc business layer dùng representation khác, quy tắc bảo vệ có thể bị áp dụng sai. Ví dụ, WAF cho rằng path nằm dưới `/public`, trong khi router sau decode lại chọn resource thuộc `/admin`; hoặc proxy coi body đã kết thúc trong khi application tiếp tục đọc byte trên cùng connection.

### 1.1. Những hậu quả cần phòng ngừa

| Hậu quả | Cơ chế sai lệch có thể dẫn tới |
|---|---|
| HTTP request smuggling/desynchronization | Các hop không thống nhất request hiện tại kết thúc ở byte nào |
| WAF bypass | WAF kiểm tra method, path hoặc body khác với phần application thực thi |
| Cache poisoning | Cache key và origin route dùng path/query hoặc header khác nhau |
| Authorization mismatch | Middleware kiểm tra một canonical path/resource nhưng handler truy cập resource khác |
| Tenant/host confusion | Proxy và application chọn authority/Host khác nhau |
| Request mix-up | Byte còn dư hoặc request bị ghép nhầm trên kết nối keep-alive |
| Audit inconsistency | Log ở edge mô tả request khác với request application xử lý |

## 2. Xác định contract và điểm quan sát

Trước khi tạo test, vẽ đúng đường đi request trong môi trường cần kiểm thử: client test → CDN/WAF (nếu có) → ingress/reverse proxy → service mesh/sidecar → application server → router/middleware. Ghi lại protocol ở từng đoạn, phiên bản parser, cấu hình normalize, giới hạn header/body và nơi terminate TLS.

Không nhất thiết mọi hop phải giữ nguyên byte stream. Proxy có thể parse HTTP/2 rồi tạo HTTP/1.1 mới, giải mã chunked hoặc thêm forwarded header. Điều cần so sánh là **ngữ nghĩa request sau các chuyển đổi đã được định nghĩa**, không phải byte-for-byte giống nhau ở mọi hop.

### 2.1. Chọn các điểm đo

Ở mỗi điểm có thể quan sát, ghi một bản tóm tắt parse an toàn:

| Trường quan sát | Nội dung cần ghi |
|---|---|
| Test case/request ID | ID do harness tạo, không dùng input từ client làm ID tin cậy |
| Protocol | HTTP/1.1, HTTP/2 hoặc protocol upstream sau chuyển đổi |
| Method | Method parser đã chấp nhận |
| Authority | Host/`:authority` đã được chọn sau validation |
| Request target | Raw target nếu có thể lưu an toàn và canonical target được dùng để route |
| Header metadata | Tên header đã chuẩn hóa, số occurrence và các header được policy quan tâm; redact giá trị nhạy cảm |
| Framing | Content-Length, chunked hoặc body framing theo protocol |
| Body length | Số byte body parser đã chấp nhận sau chuyển đổi |
| Content metadata | Content-Type, charset, Content-Encoding và trạng thái decode |
| Routing result | Upstream/service/route được chọn theo ID không nhạy cảm |
| Outcome | Accepted/rejected, status, parser error category và connection disposition |

Không log Authorization, Cookie, token, password, raw body hoặc toàn bộ header values chỉ để so sánh parser. Với dữ liệu test, dùng marker tổng hợp và giá trị giả. Có thể lưu hash của body test nếu cần đối chiếu byte mà không ghi nội dung.

### 2.2. Định nghĩa invariant

Trước khi chạy corpus, viết rõ các invariant cần giữ:

1. Một request được chấp nhận ở edge tạo đúng một request logic ở application, trừ khi contract có chủ đích fan-out.
2. Ranh giới body và số byte body được hiểu giống nhau sau các phép chuyển đổi được khai báo.
3. Method, authority, canonical path và query dùng cho routing/authorization thống nhất.
4. Header có ý nghĩa bảo mật không bị thay đổi hoặc chọn giá trị khác giữa các hop.
5. Request bị từ chối do framing/grammar không được forward một phần hoặc để connection ở trạng thái không xác định.
6. Mọi khác biệt được phép, như HTTP/2 downgrade hoặc loại hop-by-hop header, phải được tài liệu hóa và kiểm thử.

## 3. Thiết lập môi trường kiểm thử an toàn

Kiểm thử parser differential cần quan sát được cả edge và application. Dùng staging hoặc lab có cùng phiên bản proxy, WAF, gateway, application server và cấu hình gần production.

### 3.1. Thành phần của test harness

- **Corpus generator:** tạo request hợp lệ, biên và malformed theo từng nhóm grammar.
- **Raw-capable client:** gửi byte/header có kiểm soát khi test cần giữ nguyên casing, duplicate field hoặc framing. HTTP client thông thường có thể tự chuẩn hóa request trước khi gửi.
- **Edge observer:** ghi nhận request được proxy parse và quyết định accept/reject.
- **Application echo/test endpoint:** chỉ trong lab, trả hoặc ghi nhận parse summary như method, path, header names, body length và case ID; không thực thi nghiệp vụ nhạy cảm.
- **Comparator:** so sánh parse summary giữa các hop với expected result.
- **Connection monitor:** xác định request bị từ chối có làm connection đóng hoặc bị tái sử dụng ngoài ý muốn hay không.

Test endpoint không nên echo toàn bộ request body hoặc secret ra response. Nó chỉ cần trả metadata tối thiểu và một marker do harness sinh để xác định request nào đã tới backend.

### 3.2. Cách ly connection và dữ liệu

Với ca malformed framing, dùng connection riêng cho từng test case. Không gửi nhiều test độc lập trên một keep-alive connection nếu chưa chứng minh parser và harness giữ được ranh giới. Sau lỗi framing hoặc parse, xác minh connection được đóng hoặc reset theo policy; không để byte còn dư ảnh hưởng ca tiếp theo.

Giới hạn tốc độ, kích thước corpus, timeout và số connection. Không tạo payload lớn hoặc lặp vô hạn để thử DoS. Kiểm thử giới hạn tài nguyên bằng các ngưỡng tổng hợp được cấu hình trong lab.

## 4. Ma trận kiểm thử HTTP/1.1 framing

HTTP/1.1 cần xác định rõ message body kết thúc ở đâu. Những ca sau nên có trong corpus; các ca mơ hồ hoặc sai grammar phải được từ chối an toàn.

| Nhóm | Test case | Kết quả mong đợi |
|---|---|---|
| Content-Length | Một `Content-Length` hợp lệ, body có đúng số byte | Proxy và application thống nhất số byte body |
| Chunked | Một body chunked hợp lệ, kết thúc đúng grammar | Cùng ranh giới body; nếu proxy dechunk thì upstream framing mới chính xác |
| Duplicate length | Nhiều `Content-Length` giống nhau | Hành vi strict được tài liệu hóa; ưu tiên từ chối duplicate ở edge |
| Conflicting length | Nhiều `Content-Length` khác nhau | Từ chối và không forward request mơ hồ |
| CL và TE | Cùng xuất hiện `Content-Length` và `Transfer-Encoding` | Từ chối theo policy nghiêm ngặt; không để các hop chọn framing khác nhau |
| Transfer coding | Coding không hỗ trợ hoặc cú pháp coding sai | Từ chối, không tự đoán độ dài body |
| Chunk syntax | Kích thước chunk, delimiter hoặc kết thúc chunk sai | Từ chối; connection không được tái sử dụng ở trạng thái mơ hồ |
| Truncated body | Connection kết thúc trước khi đủ body | Không tạo request application hoàn chỉnh |
| Extra bytes | Byte dư sau request trong tình huống không được framing cho phép | Không được hiểu âm thầm thành một request khác |
| Trailer | Trailer hợp lệ và trailer bị cấm/không hỗ trợ | Hai hop thống nhất field nào được chấp nhận và xử lý |
| Expect | `Expect: 100-continue` theo contract | Interim response và body handling nhất quán |

Với request có `Transfer-Encoding` và `Content-Length` cùng xuất hiện, nhiều hệ thống chọn từ chối ngay ở public edge để loại bỏ ambiguity. Nếu kiến trúc có quy tắc chuẩn hóa tương thích, phải parse hoàn chỉnh theo một quy tắc duy nhất, loại framing cũ và tạo request upstream mới. Không chuyển nguyên request mơ hồ cho application.

### 4.1. Kiểm tra duplicate header

Không áp dụng một quy tắc nối chuỗi chung cho mọi header. `Content-Length`, `Host`, `Cookie`, `Set-Cookie`, `Forwarded` và các header list có semantics khác nhau. Corpus nên kiểm tra:

- Header name khác casing.
- Một field xuất hiện nhiều lần.
- Giá trị lặp giống nhau và giá trị xung đột.
- Danh sách phân tách bằng dấu phẩy ở header có cho phép list.
- Header mà thứ tự occurrence có ý nghĩa.
- Header bị `Connection` chỉ định là hop-by-hop.

Kết quả phải khớp semantics của từng header và cấu hình proxy/application. Nếu một header quan trọng bị proxy gộp nhưng application chọn occurrence cuối, đó là khác biệt cần sửa hoặc từ chối ở edge.

### 4.2. Whitespace và cú pháp header

Kiểm tra whitespace trước/sau field value, khoảng trắng bất thường giữa tên và dấu phân cách, control character, CR/LF sai vị trí và obsolete line folding (obs-fold). Public edge nên từ chối cú pháp lỗi thay vì cố sửa bằng cách xóa ký tự, vì proxy và application có thể sửa khác nhau.

## 5. Ma trận request target và canonicalization

Proxy thường định tuyến dựa trên request target; application router có thể decode hoặc normalize thêm. Nếu hai bên dùng path khác nhau, WAF, cache và authorization có thể kiểm tra sai resource.

| Nhóm | Test case | Kết quả mong đợi |
|---|---|---|
| Request-target form | origin-form, absolute-form, authority-form cho CONNECT và asterisk-form cho OPTIONS | Chỉ các form được endpoint/proxy hỗ trợ được chấp nhận |
| Percent encoding | Ký tự được encode và dạng hex khác casing | Một quy tắc decode thống nhất, không decode lặp ngoài contract |
| Separator | Encoded slash/backslash | Được từ chối hoặc canonicalize theo một quy tắc duy nhất |
| Dot segment | `.` và `..` trong path | Proxy và router cùng loại bỏ hoặc từ chối theo policy |
| Repeated slash | Nhiều slash liên tiếp và trailing slash | Routing/cache/authorization dùng cùng canonical path |
| Unicode | NFC/NFD hoặc ký tự tương tự nhìn bằng mắt | Quy tắc normalization được xác định trước và dùng nhất quán |
| Case sensitivity | Path khác casing | Hành vi đúng với router/filesystem thực tế |
| Query | Duplicate parameter, `+` và `%20`, thứ tự parameter | Parser và business layer có semantics được tài liệu hóa |
| Authority | Host và absolute-form authority không khớp | Từ chối trường hợp mơ hồ; không route theo giá trị khác nhau |

### 5.1. So sánh raw path và canonical path

Ở lab, ghi cả raw request target và canonical path mà router sử dụng. Không cần lưu query nhạy cảm; có thể log tên parameter, số lượng hoặc một bản test đã redact. Kiểm tra WAF, cache key, rate limit và authorization có dùng cùng canonical representation hay không.

Không decode percent-encoding ở nhiều middleware độc lập. Chọn một điểm canonicalization, xác định rõ decode bao nhiêu lần và cách xử lý encoded separator, dot segment, backslash cùng Unicode. Nếu không thể diễn giải duy nhất, từ chối request.

### 5.2. Kiểm thử routing và authorization cùng nhau

Một parser có thể thống nhất nhưng ứng dụng vẫn dùng hai path representation khác nhau ở middleware và handler. Vì vậy, thêm assertion rằng resource ID/route được authorize chính là resource được handler truy cập. Không chỉ so sánh status code; kiểm tra resource marker trong lab và xác minh không có side effect ngoài dự kiến.

## 6. Header semantics và proxy transformations

Một proxy có thể loại bỏ hop-by-hop headers, thêm `Forwarded` hoặc `X-Forwarded-*`, chuẩn hóa Host và thay đổi connection metadata. Những phép biến đổi phải có contract rõ.

### 6.1. `Host`, `:authority` và forwarded headers

Với HTTP/1.1, `Host` có vai trò xác định authority. Với HTTP/2, `:authority` mang thông tin authority. Nếu cả `Host` và `:authority` cùng xuất hiện theo tình huống không hợp lệ hoặc không khớp, gateway cần từ chối thay vì để mỗi hop chọn một giá trị.

Các header `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto` và `X-Forwarded-For` chỉ đáng tin khi được proxy tin cậy ghi đè hoặc thêm theo một quy tắc xác định. Client không được tự cung cấp giá trị mà application dùng làm nguồn sự thật. Kiểm thử đường gọi trực tiếp origin để xác minh không thể giả mạo header nội bộ.

### 6.2. Hop-by-hop headers

HTTP/1.1 `Connection` có thể chỉ định field chỉ có ý nghĩa trên một hop. Proxy phải loại bỏ các field được chỉ định cùng các connection-specific headers theo quy tắc protocol trước khi tạo upstream request. Không forward mù quáng `Connection`, `Keep-Alive`, `Proxy-Connection`, `Upgrade` hoặc `Transfer-Encoding` sang hop dùng protocol khác.

Kiểm thử xem header nào bị loại, giữ hay tạo lại. Application không nên dựa vào một hop-by-hop header đã bị proxy loại bỏ. Với header end-to-end, đảm bảo proxy không vô tình xóa hoặc sửa giá trị làm thay đổi authorization hoặc business semantics.

## 7. HTTP/2 và chuyển đổi sang HTTP/1.1

Nhiều hệ thống nhận HTTP/2 từ browser nhưng forward HTTP/1.1 tới backend. Proxy phải chuyển cấu trúc frame/pseudo-header thành request upstream mới. Đây là một ranh giới parser cần test riêng.

| Nhóm | Test case | Kết quả mong đợi |
|---|---|---|
| Pseudo-header | Thiếu, trùng hoặc sai thứ tự `:method`, `:scheme`, `:authority`, `:path` | Gateway từ chối request không hợp lệ |
| Authority | `:authority` xung đột với `Host` | Từ chối; không có hai giá trị route khác nhau |
| Body length | `Content-Length` không khớp tổng DATA frame | Từ chối stream/request theo protocol |
| Forbidden fields | Connection-specific headers không hợp lệ trong HTTP/2 | Từ chối hoặc xử lý đúng protocol; không forward sai semantics |
| Downgrade | HTTP/2 request được chuyển thành HTTP/1.1 | Method, authority, target, body và header end-to-end giữ đúng nghĩa |
| Stream lifecycle | Stream reset hoặc body chưa kết thúc | Không tạo upstream request hoàn chỉnh ngoài ý muốn |

HTTP/2 không dùng framing `Transfer-Encoding: chunked` như HTTP/1.1. Body được phân chia bằng DATA frames và stream end. Nếu gateway tạo HTTP/1.1 upstream, nó phải sinh framing hợp lệ mới, tính độ dài theo byte representation thực tế và loại header không còn phù hợp.

## 8. Body parser: Content-Type, charset và nested formats

Ngay cả khi ranh giới body đã đúng, proxy/WAF và application vẫn có thể parse nội dung khác nhau. Kiểm thử từng format mà API thực sự hỗ trợ.

### 8.1. JSON

Các ca cần có:

- JSON hợp lệ và malformed.
- Duplicate object key.
- Number lớn vượt safe integer hoặc decimal precision.
- String chứa Unicode, escape sequence và ký tự control được phép trong JSON.
- Nested object/array quá sâu hoặc quá nhiều phần tử.
- Content-Type đúng/sai và charset không hỗ trợ.

Một số parser giữ key cuối khi JSON object có duplicate key, một số tool có thể báo lỗi hoặc giữ nhiều occurrence. Nếu WAF kiểm tra occurrence đầu nhưng application dùng occurrence cuối, policy có thể bị bypass. Với endpoint nhạy cảm, từ chối duplicate key hoặc bảo đảm mọi parser dùng cùng semantics.

### 8.2. Form URL-encoded

Kiểm tra duplicate parameter, `+` so với `%20`, percent-encoding không hợp lệ, charset và thứ tự parameter. Ví dụ `role=user&role=admin` có thể được parser hiểu thành giá trị đầu, cuối, array hoặc lỗi. Contract phải xác định rõ; không để proxy và application chọn khác nhau.

### 8.3. Multipart/form-data

Kiểm tra boundary hợp lệ, part header, duplicate field name, filename, charset, file size, số part và part lồng nếu được hỗ trợ. WAF và application cần thống nhất field nào là file, field nào là text và cách xử lý tên file. Không tin extension hoặc Content-Type do client gửi để quyết định file an toàn.

### 8.4. XML

Nếu endpoint nhận XML, kiểm tra namespace, duplicate element theo schema, encoding declaration và cấu trúc malformed. Tắt DTD/external entity và XInclude nếu không cần; không để proxy và application dùng hai resolver khác nhau. Giới hạn entity expansion, độ sâu và kích thước tài liệu để tránh resource exhaustion.

### 8.5. Content-Encoding và giải nén

Nếu proxy giải nén gzip hoặc content coding khác, kiểm tra body byte length trước/sau giải nén, header `Content-Encoding` và `Content-Length` được cập nhật đúng. Giới hạn cả kích thước nén, kích thước sau giải nén, tỷ lệ nén và thời gian xử lý. Không để proxy kiểm tra một representation còn application xử lý representation khác mà không có contract.

## 9. So sánh kết quả và phân loại sai lệch

Một test case không chỉ pass/fail theo HTTP status. Comparator cần xác định điểm nào trong chuỗi khác nhau và liệu khác biệt đó có được thiết kế cho phép hay không.

| Kết quả quan sát | Diễn giải | Hành động |
|---|---|---|
| Edge và application có cùng semantic summary | Request được parse nhất quán cho ca đó | Lưu regression case |
| Edge reject nhưng application nhận nếu gọi trực tiếp | Có đường bypass edge policy | Chặn direct origin access hoặc áp dụng policy tại origin |
| Edge accept nhưng application parse khác | Parser differential | Sửa parser/config hoặc normalize thành request upstream mới |
| Edge accept nhưng application không nhận | Có thể là protocol/limit mismatch | Xác định hop và contract; tránh retry mù |
| Một request tạo nhiều request ở application | Có thể có desynchronization hoặc retry/fan-out không dự kiến | Dừng test, cô lập connection và điều tra framing |
| Request bị reject nhưng byte dư được xử lý tiếp | Connection state không an toàn | Đóng/reset connection và bổ sung regression |
| Canonical path khác nhau | Routing/cache/auth có thể lệch | Thống nhất canonicalization hoặc reject ambiguity |
| Header nhạy cảm bị đổi/mất | Policy có thể dựa vào giá trị khác | Sửa forwarding/normalization và kiểm tra trust boundary |

### 9.1. Đếm request ở từng hop

Mỗi test case nên có case ID do harness tạo. Đếm số lần case ID xuất hiện ở edge và application. Với request được chấp nhận, kỳ vọng một lần xử lý logic ở application trừ khi contract cho phép retry/fan-out. Với request bị từ chối ở edge, application không được nhận request đó.

Nếu một connection chứa nhiều request hợp lệ, xác minh thứ tự và ranh giới vẫn giữ nguyên. Với malformed framing, dùng connection riêng và không tiếp tục gửi case khác trên connection đó.

### 9.2. So sánh side effect

Test endpoint nên chỉ ghi marker vào test store hoặc trả parse summary. Không gọi payment, email, provisioning hoặc hành động có tác động thật. Nếu cần kiểm tra authorization, dùng resource giả và xác minh không có thay đổi ngoài dự kiến.

## 10. Differential fuzzing và regression

Sau khi có corpus thủ công, có thể dùng property-based testing hoặc differential fuzzing để tạo biến thể quanh grammar. Fuzzer nên thay đổi một thuộc tính mỗi lần hoặc ghi lại seed để tái tạo kết quả.

Các chiều mutation hữu ích:

- Header casing, thứ tự, whitespace và occurrence count.
- Content-Length, chunk boundary và kết thúc message trong các trường hợp hợp lệ/không hợp lệ.
- Percent-encoding, encoded separator, dot segment và Unicode normalization.
- Content-Type, charset, compression và body nesting.
- HTTP/2 pseudo-header, stream end và downgrade mapping.
- Duplicate key/parameter trong JSON, form hoặc multipart.

Quy trình an toàn:

1. Chỉ chạy trên lab/staging đã được phê duyệt.
2. Dùng payload tổng hợp, không dùng credential hoặc dữ liệu người dùng.
3. Giới hạn tốc độ, kích thước, thời gian và số connection.
4. Dùng connection riêng cho test framing malformed.
5. Ghi seed, phiên bản parser/proxy và cấu hình để tái tạo.
6. Khi phát hiện khác biệt, rút gọn case tới biến thể nhỏ nhất.
7. Chuyển case thành regression test và chạy lại sau khi nâng cấp.

Không coi fuzzer không tìm thấy khác biệt là bằng chứng tuyệt đối an toàn. Corpus chỉ bao phủ một phần grammar, cấu hình và đường đi. Kết hợp test theo RFC, test case thực tế, review cấu hình và kiểm thử end-to-end.

## 11. Ví dụ cấu trúc comparator

Pseudocode sau minh họa so sánh semantic summary, không gửi payload khai thác và không phụ thuộc một proxy cụ thể:

```ts
type ParseSummary = {
  caseId: string;
  accepted: boolean;
  method?: string;
  authority?: string;
  canonicalPath?: string;
  framing?: 'content-length' | 'chunked' | 'protocol-stream';
  bodyBytes?: number;
  routeId?: string;
  errorCategory?: string;
};

function compareSummaries(
  edge: ParseSummary,
  application: ParseSummary
): string[] {
  const differences: string[] = [];

  if (edge.caseId !== application.caseId) {
    differences.push('case identity mismatch');
  }
  if (edge.accepted && !application.accepted) {
    differences.push('edge accepted but application rejected');
  }
  if (!edge.accepted && application.accepted) {
    differences.push('application accepted a request rejected by edge');
  }

  if (edge.accepted && application.accepted) {
    if (edge.method !== application.method) differences.push('method mismatch');
    if (edge.authority !== application.authority) differences.push('authority mismatch');
    if (edge.canonicalPath !== application.canonicalPath) differences.push('path mismatch');
    if (edge.bodyBytes !== application.bodyBytes) differences.push('body length mismatch');
    if (edge.routeId !== application.routeId) differences.push('route mismatch');
  }

  return differences;
}
```

Trong hệ thống thực tế, summary của edge và application có thể không cùng field hoặc framing do proxy chủ động chuyển đổi protocol. Hãy so sánh theo contract sau chuyển đổi; ví dụ edge nhận chunked nhưng upstream dùng Content-Length thì framing label khác nhau là hợp lệ nếu body byte count và request semantics giống nhau. Comparator cần mô tả các phép chuyển đổi hợp lệ thay vì yêu cầu mọi field phải bằng nhau tuyệt đối.

## 12. Khi phát hiện parser differential

Ưu tiên xử lý theo thứ tự:

1. Dừng corpus trên connection liên quan nếu có dấu hiệu desynchronization; không tiếp tục tái sử dụng connection.
2. Lưu case ID, seed, phiên bản và parse summary đã redact; không lưu secret hoặc raw payload production.
3. Xác định hop đầu tiên có parse result khác với contract.
4. Kiểm tra parser version, cấu hình framing, header normalization, request target và protocol downgrade.
5. Ưu tiên từ chối request mơ hồ tại edge và origin; không tự sửa theo nhiều quy tắc khác nhau.
6. Nếu proxy chuẩn hóa, tạo upstream request mới với framing/header nhất quán.
7. Đảm bảo origin không thể bị gọi trực tiếp để bỏ qua policy edge, hoặc origin tự thực thi các kiểm soát thiết yếu.
8. Thêm regression test cho toàn bộ chuỗi và triển khai theo rollout có giám sát.

Không khắc phục bằng cách chỉ thêm một chuỗi signature vào WAF nếu nguyên nhân là parser khác nhau. WAF rule có thể bị né bằng biến thể cú pháp khác; cần sửa ranh giới parse/normalize và kiểm soát request thực sự được application xử lý.

## 13. Checklist kiểm thử

- [ ] Đã vẽ toàn bộ proxy/WAF/gateway/service-mesh/application path và protocol ở từng hop.
- [ ] Đã xác định parser version, cấu hình và các phép normalize/transform hợp lệ.
- [ ] Có case ID tổng hợp và parse summary tại edge lẫn application.
- [ ] Có invariant cho request count, body boundary, method, authority, canonical path, header và route.
- [ ] HTTP/1.1 framing bao phủ Content-Length, chunked, duplicate/conflict, truncated body và trailer.
- [ ] Header test bao phủ duplicate, casing, whitespace, obs-fold và hop-by-hop semantics.
- [ ] Request-target test bao phủ percent-encoding, separator, dot segment, Unicode và query duplicates.
- [ ] HTTP/2 test bao phủ pseudo-header, authority, DATA length và downgrade sang HTTP/1.1.
- [ ] Body parser test bao phủ JSON duplicate key, form duplicates, multipart, XML và content encoding nếu được hỗ trợ.
- [ ] Parser/resource limits có body size, depth, count, timeout và decompression bounds.
- [ ] Request malformed bị từ chối nhất quán; connection không được tái sử dụng ở trạng thái mơ hồ.
- [ ] Direct-origin path được kiểm soát để không bỏ qua edge policy.
- [ ] Log/telemetry redact token, cookie, body và dữ liệu cá nhân.
- [ ] Differential fuzzing chỉ chạy trong lab/staging với rate/size/time limits.
- [ ] Mọi sai lệch được biến thành regression test và chạy lại khi nâng cấp proxy/parser.

Test parser differential giúp phát hiện nơi proxy, WAF và application không thống nhất cách hiểu cùng một request. Hãy so sánh semantic parse summary qua toàn bộ đường đi, kiểm tra framing/header/target/body và protocol downgrade, rồi từ chối request mơ hồ hoặc chuẩn hóa tại một điểm duy nhất. Kết hợp corpus có kiểm soát, differential fuzzing, quan sát request count và regression sau nâng cấp để bảo đảm request được kiểm tra chính là request mà application thực thi.
