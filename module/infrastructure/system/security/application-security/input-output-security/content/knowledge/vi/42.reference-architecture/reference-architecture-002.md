# Canonicalization một lần trước policy decision

Dữ liệu không tin cậy có thể có nhiều biểu diễn cho cùng một giá trị hoặc nhiều cách parser hiểu cùng một chuỗi. URL percent-encoding, Unicode normalization, dấu phân cách path, hostname quốc tế hóa, header trùng lặp và các dạng số đều có thể tạo ra khác biệt giữa các tầng. Nếu một tầng kiểm tra một biểu diễn nhưng tầng sau decode hoặc chuẩn hóa lại, quyết định bảo mật có thể bị bypass.

Canonicalization là quá trình chuyển dữ liệu về một biểu diễn chuẩn theo quy tắc của loại dữ liệu đó. Nguyên tắc quan trọng là thực hiện parse, decode và canonicalization tại một trust boundary được xác định rõ, sau đó đưa ra policy decision trên giá trị chuẩn và dùng chính giá trị đã kiểm tra cho thao tác tiếp theo. Không để proxy, framework, service hoặc thư viện tự decode thêm một lần theo quy tắc khác.

Canonicalization không phải là một hàm decode chung cho mọi input. URL, filesystem path, Unicode identifier, HTTP header, JSON và số có grammar khác nhau. Mỗi loại cần parser và quy tắc chuẩn hóa phù hợp. Một số dữ liệu phải được giữ nguyên byte-for-byte, ví dụ token hoặc nội dung được ký; không được normalize nếu giao thức yêu cầu xác minh trên bytes gốc.

Bài học này thuộc phạm vi kiến trúc tham chiếu cho kiểm soát dữ liệu không tin cậy. Trọng tâm là xác định boundary, chuẩn hóa một lần, quyết định policy trên cùng representation được sử dụng, ngăn double-decoding và parser differential, đồng thời kiểm thử các trường hợp encoding mơ hồ.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích vì sao cùng một dữ liệu có thể có nhiều representation.
- Phân biệt parsing, decoding, canonicalization, validation, sanitization và output encoding.
- Chọn trust boundary và owner chịu trách nhiệm canonicalize.
- Áp dụng quy tắc decode một lần theo protocol và field type.
- Thực hiện policy decision trên canonical value.
- Truyền giá trị đã parse/validate giữa các tầng mà không decode lại.
- Xử lý URL, path, Unicode, hostname, header, JSON và numeric input.
- Nhận diện double-encoding, parser differential và time-of-check/time-of-use.
- Biết khi nào phải giữ raw bytes để xác minh chữ ký hoặc audit.
- Thiết kế regression test cho các representation tương đương và mơ hồ.

## 1. Vì sao canonicalization phải đi trước policy decision?

Một policy chỉ có ý nghĩa nếu ứng dụng biết chính xác giá trị mà nó đang đánh giá. Nếu validator nhìn thấy chuỗi A nhưng resource access hoặc filesystem API sử dụng chuỗi B sau khi decode, policy có thể được áp dụng cho sai đối tượng.

Ví dụ, một URL path có thể chứa percent-encoded separator hoặc dot segment. Gateway có thể decode một lần, framework decode thêm lần nữa, rồi router chuẩn hóa path. Nếu allowlist kiểm tra trước khi các bước đó hoàn tất, một path tưởng như hợp lệ có thể trở thành path khác khi tới handler.

Tình huống tương tự xuất hiện với:

- Unicode identifier có dạng NFC và NFD.
- Hostname Unicode và punycode.
- Dấu slash, backslash và encoded separator.
- Query parameter trùng tên được parser chọn giá trị đầu hoặc cuối.
- HTTP header trùng lặp.
- Số có leading zero, dấu cộng hoặc exponent.
- JSON duplicate key.
- XML entity và namespace.
- File path có symlink hoặc segment tương đối.

### 1.1 Quy tắc cốt lõi

1. Xác định protocol và kiểu dữ liệu.
2. Parse theo grammar của protocol bằng parser đã chọn.
3. Decode đúng một lần tại boundary được quy định.
4. Từ chối encoding sai, mơ hồ hoặc không được hỗ trợ.
5. Canonicalize theo policy riêng của field.
6. Validate và ra quyết định policy trên canonical value.
7. Dùng chính canonical value đó cho truy cập tài nguyên hoặc thao tác.
8. Không decode hoặc normalize lại ở tầng sau.

Điều này không có nghĩa mọi dữ liệu đều cần thay đổi. Nếu representation đã canonical hoặc protocol quy định giữ nguyên bytes, canonicalization có thể là bước xác nhận/parse mà không biến đổi nội dung.

### 1.2 Policy decision là gì?

Policy decision bao gồm các quyết định như:

- Caller có được truy cập path/resource này không?
- Hostname có thuộc allowlist không?
- Scheme có được phép không?
- Identifier có trùng với tài khoản hiện hữu không?
- File nằm trong vùng lưu trữ được phép không?
- Field có được phép xuất hiện trong response không?
- Message type có được consumer chấp nhận không?
- Request có nằm trong quota hoặc rate limit không?

Nếu policy dùng raw input nhưng thao tác sau đó dùng canonical value khác, kiểm tra và sử dụng không còn cùng đối tượng.

## 2. Phân biệt các bước xử lý

| Bước | Mục đích | Ví dụ |
|---|---|---|
| Parsing | Phân tích input theo grammar | Parse URL, JSON, HTTP request |
| Decoding | Chuyển encoding về representation của protocol | Percent-decode URL component |
| Canonicalization | Chọn representation chuẩn | Unicode NFC cho identifier theo policy |
| Validation | Kiểm tra contract và miền giá trị | Host nằm trong allowlist |
| Authorization/policy | Quyết định quyền trên tài nguyên | User được đọc resource thuộc tenant |
| Sanitization | Giữ cấu trúc được cho phép | HTML rich text allowlist |
| Output encoding | Giữ dữ liệu là data tại sink | HTML attribute encoding |

Không dùng output encoding để thay canonicalization. Không dùng canonicalization để thay authorization. Không dùng sanitizer để xác minh caller có quyền đọc object.

### 2.1 Canonicalization không phải decode vô hạn

Một số chuỗi có thể được decode nhiều lần. Ví dụ một dấu slash được percent-encode rồi lại encode phần trăm. Nếu tầng đầu decode một lần, kết quả vẫn có thể chứa một chuỗi encoded khác. Tầng sau decode tiếp sẽ thay đổi ý nghĩa.

Không lặp decode cho tới khi chuỗi “trông có vẻ đã sạch”. Quy định số lần decode theo protocol và từ chối input còn chứa encoding không hợp lệ hoặc encoding lồng không được phép.

### 2.2 Không normalize mọi field bằng cùng một quy tắc

- Password và cryptographic token thường cần giữ representation chính xác theo contract.
- Display name có thể cần Unicode preservation.
- Identifier đăng nhập có thể cần normalization/case policy đã công bố.
- URL phải parse theo URL standard.
- Filesystem path phải resolve theo semantics của OS và filesystem.
- Signed payload phải tuân theo quy tắc ký raw bytes hoặc canonical serialization của giao thức.

Một hàm normalize chung có thể làm mất dữ liệu, tạo collision hoặc phá chữ ký.

## 3. Xác định trust boundary và owner

Canonicalization nên diễn ra tại một boundary rõ ràng, nơi ứng dụng chuyển dữ liệu từ representation bên ngoài sang kiểu dữ liệu nội bộ.

Ví dụ boundary:

- Reverse proxy/API gateway nhận HTTP request.
- HTTP framework parse path, query, header và body.
- Message consumer nhận bytes từ broker.
- File service nhận tên file và metadata.
- Identity service nhận username/email.
- Webhook receiver nhận signed payload.
- Import pipeline nhận CSV/XML/JSON.

### 3.1 Một owner cho mỗi representation

Mỗi field hoặc protocol cần có owner chịu trách nhiệm parse/canonicalize. Các tầng sau nhận một kiểu dữ liệu đã parse, không tự diễn giải lại raw string.

Ví dụ:

~~~ts
type CanonicalAccountId = {
  readonly value: string;
  readonly kind: "CanonicalAccountId";
};

function parseAccountId(raw: unknown): CanonicalAccountId {
  if (typeof raw !== "string") {
    throw new ValidationError("Invalid account identifier");
  }

  const normalized = raw.normalize("NFC");

  if (!/^[a-z0-9][a-z0-9_-]{2,31}$/.test(normalized)) {
    throw new ValidationError("Invalid account identifier");
  }

  return {
    value: normalized,
    kind: "CanonicalAccountId"
  };
}
~~~

Ví dụ này giả định account identifier được quy định là lowercase ASCII và normalization NFC được áp dụng trước validation. Không áp dụng cùng regex cho tên người hoặc nội dung Unicode tự do.

Kiểu dữ liệu riêng giúp code thể hiện rằng giá trị đã đi qua parser. Trong ngôn ngữ có type system mạnh, có thể dùng opaque/branded type; trong ngôn ngữ khác, dùng object wrapper hoặc API module giới hạn quyền tạo.

### 3.2 Không truyền raw và canonical value lẫn lộn

Đặt tên và kiểu rõ:

- rawRequestTarget: bytes/chuỗi request ban đầu theo framework cung cấp.
- parsedPathSegments: danh sách segment đã parse.
- canonicalResourceId: identifier chuẩn.
- validatedDestination: URL đã qua allowlist.
- displayText: text đã validate theo contract.

Không đặt tên chung như input hoặc safeValue cho nhiều representation. Không cho service tự quyết định có nên decode thêm.

### 3.3 Khi framework đã parse

Framework có thể đã decode path hoặc query trước khi route handler chạy. Đọc tài liệu và test hành vi phiên bản đang dùng. Không gọi decodeURIComponent lần nữa nếu framework đã cung cấp giá trị decoded.

Nếu cần raw request target để xác minh chữ ký hoặc audit, dùng API chính thức cung cấp raw bytes/target và giữ tách biệt với giá trị dùng cho policy. Không tự tái tạo raw representation từ parsed value.

## 4. URL percent-encoding và double-decoding

URL có nhiều thành phần với quy tắc khác nhau: scheme, authority, path, query và fragment. Percent-encoding có thể được dùng trong từng component nhưng không nên được decode bằng một hàm chung trên toàn URL.

Ví dụ, query parameter có thể chứa ký tự được encode. URL parser đã phân tách component; ứng dụng nên dùng API URLSearchParams hoặc API tương ứng thay vì decode cả chuỗi URL thủ công.

### 4.1 Quy trình an toàn

- Parse toàn bộ URL bằng URL parser chuẩn.
- Chỉ đọc component cần thiết.
- Để parser xử lý percent-encoding theo semantics của component.
- Từ chối malformed percent sequence hoặc input mà parser xử lý không nhất quán.
- Canonicalize hostname/scheme theo URL standard và policy ứng dụng.
- Kiểm tra scheme, host, port và path trên parsed value.
- Dùng parsed/canonical URL cho request hoặc navigation.
- Không decode lại ở router, proxy hoặc service sau.

### 4.2 Ví dụ kiểm tra destination

~~~ts
function parseApprovedDestination(raw: string): URL {
  let url: URL;

  try {
    url = new URL(raw);
  } catch {
    throw new ValidationError("Invalid URL");
  }

  if (url.protocol !== "https:") {
    throw new ValidationError("Unsupported scheme");
  }

  const allowedHosts = new Set([
    "docs.example.test",
    "support.example.test"
  ]);

  if (!allowedHosts.has(url.hostname)) {
    throw new ValidationError("Unsupported host");
  }

  if (url.username || url.password) {
    throw new ValidationError("URL userinfo is not allowed");
  }

  return url;
}
~~~

Không kiểm tra host bằng substring hoặc suffix lỏng. Dùng hostname đã parse và allowlist chính xác. Nếu có IDN, quyết định policy về Unicode display form và ASCII/punycode representation theo URL standard; không tự viết IDNA conversion.

### 4.3 Test double-encoding

Test corpus nên có:

- Dấu slash thường.
- Percent-encoded slash.
- Double-encoded slash.
- Dấu chấm và dot segment.
- Percent-encoded dot.
- Malformed percent sequence.
- Encoded backslash.
- Mixed case trong hex escape.
- Query value có dấu phần trăm literal.

Mục tiêu không phải decode mọi biến thể cho đến khi giống nhau. Mục tiêu là ứng dụng có một quy tắc rõ: chấp nhận representation hợp lệ và từ chối representation mơ hồ/không được hỗ trợ.

## 5. Filesystem path và resource containment

Path traversal thường khai thác sự khác biệt giữa path người dùng gửi, path đã decode và path filesystem thực sự mở. Policy phải được áp dụng trên path mà thao tác file sẽ dùng.

### 5.1 Không nối base directory với raw input

Mẫu nguy hiểm:

~~~ts
const target = baseDirectory + "/" + request.query.file;
readFile(target);
~~~

Raw input có thể chứa separator, dot segment, encoding hoặc tên file đặc biệt. Kiểm tra chuỗi trước khi filesystem resolve có thể không phản ánh file cuối cùng được mở.

### 5.2 Dùng identifier logic thay path tùy ý

Thiết kế tốt hơn là nhận file ID hoặc logical key, kiểm tra quyền truy cập và tra cứu storage key nội bộ:

~~~ts
const fileRecord = await repository.findByPublicId(request.params.fileId);

if (!fileRecord || fileRecord.tenantId !== viewer.tenantId) {
  throw new NotFoundError();
}

const bytes = await storage.readByObjectKey(fileRecord.storageKey);
~~~

Client không được quyết định filesystem path. Storage service quản lý key và quyền truy cập.

### 5.3 Khi phải nhận path segment

Nếu use case buộc phải nhận path tương đối:

- Parse theo semantics của OS và filesystem mục tiêu.
- Từ chối absolute path nếu contract không cho phép.
- Từ chối dot segment hoặc separator không được hỗ trợ.
- Canonicalize path theo một lần xử lý rõ ràng.
- Xác minh path nằm trong root được phép.
- Dùng đúng canonical path/handle đã kiểm tra để mở file.
- Xử lý symlink và mount boundary theo threat model.

Không chỉ gọi realpath để kiểm tra rồi mở lại tên path bằng một thao tác khác sau đó. Symlink hoặc filesystem state có thể thay đổi giữa kiểm tra và sử dụng. Ưu tiên API thao tác tương đối trên directory handle, no-follow hoặc cơ chế an toàn tương đương của nền tảng khi có.

### 5.4 Test path canonicalization

- Path tương đối bình thường.
- Absolute path.
- Dot segment và parent segment.
- Encoded separator.
- Backslash và slash.
- Double-encoded segment.
- Unicode separator/lookalike.
- Symlink tới ngoài root.
- Case sensitivity của filesystem.
- Path quá dài.
- File bị thay thế giữa check và open nếu hệ thống có concurrency.

## 6. Unicode normalization và identifier

Unicode cho phép một số ký tự hiển thị giống nhau nhưng có representation khác. Một ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc chuỗi base character cộng combining mark.

NFC và NFD xử lý canonical equivalence; NFKC/NFKD còn có thể thay đổi compatibility characters. Chọn normalization theo loại field và hợp đồng, không áp dụng máy móc.

### 6.1 Identifier

Với username hoặc account identifier:

- Chọn normalization form và ghi trong contract.
- Quy định case sensitivity/case folding.
- Kiểm tra confusable/lookalike nếu có rủi ro impersonation.
- Áp dụng uniqueness constraint trên canonical value.
- Lưu hoặc index representation nhất quán.
- Dùng cùng canonical value cho lookup, authorization và audit.

Không chỉ canonicalize ở lúc đăng ký. Login, password reset, invite, lookup, update và migration phải dùng cùng quy tắc.

### 6.2 Display text và password

Display name thường cần giữ dữ liệu Unicode gốc hoặc chuẩn hóa theo policy hiển thị; không áp dụng NFKC tùy tiện vì có thể làm thay đổi nội dung.

Password phải theo chính sách xác thực đã công bố. Không tự trim, lowercase hoặc normalize password ở một tầng nếu tầng khác không làm giống hệt. Thay đổi normalization có thể làm người dùng không đăng nhập được hoặc tạo collision. Nếu cần thay đổi, phải có migration plan và test tương thích.

### 6.3 Unicode security tests

Test:

- NFC và NFD tương đương.
- Combining mark ở đầu/cuối.
- Ký tự compatibility.
- Full-width characters.
- Confusable giữa các script.
- Zero-width và bidi control.
- Whitespace Unicode.
- Surrogate/invalid sequence tại boundary byte.
- Length theo code point và byte.
- Case folding theo locale.

Không loại bỏ mọi ký tự Unicode vô hình bằng một regex chung. Một số ký tự có vai trò hợp lệ trong ngôn ngữ; policy phải gắn với field và risk.

## 7. Hostname, IDN và origin

Hostname quốc tế hóa có thể xuất hiện ở dạng Unicode hoặc ASCII-compatible encoding. Nếu allowlist kiểm tra một dạng nhưng HTTP client hoặc browser kết nối theo dạng khác, policy có thể sai.

Quy tắc:

- Parse URL trước khi kiểm tra host.
- Dùng URL/IDNA implementation chuẩn của platform.
- So sánh hostname canonical theo policy.
- Quy định trailing dot, port và subdomain.
- Không dùng substring matching.
- Không tự chuyển đổi Unicode/punycode bằng code tự viết.
- Giữ display form tách khỏi comparison form nếu cần hiển thị.
- Áp dụng cùng policy cho redirect và outbound request.

Test IDN, punycode, trailing dot, case variation, userinfo, IPv4/IPv6 và hostname giả có suffix tương tự domain hợp lệ.

## 8. HTTP header và duplicate parameter

HTTP header name không phân biệt hoa/thường theo quy tắc protocol, nhưng nhiều header có semantics khác nhau về việc lặp. Một số proxy/framework có thể gộp, giữ giá trị đầu hoặc cuối.

Nếu gateway và ứng dụng diễn giải header trùng lặp khác nhau, policy decision có thể bị bypass.

### 8.1 Quy tắc xử lý

- Dùng HTTP server/parser được duy trì.
- Biết header nào cho phép nhiều giá trị và cách kết hợp.
- Từ chối duplicate cho field nhạy cảm nếu semantics không rõ.
- Không tự parse raw header bằng split đơn giản.
- Chuẩn hóa header name theo parser.
- Giữ nguyên semantics của header value.
- Không decode header tùy tiện.
- Kiểm tra gateway và origin server diễn giải nhất quán.

Các header nhạy cảm cần xem xét gồm Host, Content-Length, Transfer-Encoding, Authorization, Cookie, Origin và các header do ứng dụng tự định nghĩa.

### 8.2 Query parameter trùng tên

Một URL có thể chứa cùng query key nhiều lần. API có thể chọn first value, last value, array hoặc reject. Gateway, framework và business layer phải thống nhất.

Với tham số ảnh hưởng quyền, redirect, sort, filter hoặc tenant, nên reject duplicate nếu hợp đồng chỉ cho phép một giá trị.

Test:
- Một giá trị.
- Hai giá trị giống nhau.
- Hai giá trị khác nhau.
- Giá trị rỗng đầu/cuối.
- Key có case variation nếu parser phân biệt.
- Encoded key và key thường có thể trở thành cùng tên sau decode.

Không để một tầng authorize bằng giá trị đầu còn tầng thực thi dùng giá trị cuối.

## 9. JSON, XML và parser differential

Canonicalization cũng liên quan parser behavior. Một payload có thể được diễn giải khác nhau nếu các tầng xử lý duplicate key, number, Unicode hoặc namespace khác nhau.

### 9.1 JSON

Quy định:

- Duplicate object key bị reject hay có semantics cụ thể.
- Unknown field được reject hay bỏ qua.
- Number range và precision.
- Null khác missing như thế nào.
- Unicode escape và invalid sequence.
- Content-Type và charset.
- JSON parser duy nhất hoặc parser tương thích qua các tầng.

Nếu gateway validate một JSON parser nhưng application parse bằng parser khác, test cùng corpus qua cả hai.

### 9.2 XML

Quy định:

- XML parser và encoding.
- Namespace URI và prefix handling.
- Duplicate element/attribute semantics.
- Entity expansion và DTD policy.
- External entity/resource loading.
- Whitespace và canonical XML nếu ký.
- XSD validation và version.

Không dùng regex để canonicalize XML. Nếu chữ ký XML được sử dụng, tuân theo đúng XML Signature và canonical XML specification; không tự serialize lại document rồi ký theo cách riêng.

### 9.3 Message format và schema

Với JSON, Avro, Protobuf hoặc message format khác, producer và consumer cần thống nhất schema/version và semantics. Không để consumer tự decode hoặc normalize field theo một quy tắc khác với producer hoặc policy service.

## 10. Numeric và date canonicalization

Số có nhiều representation: leading zero, dấu cộng, exponent, decimal separator theo locale, negative zero và overflow. Date/time có thể có timezone hoặc không.

### 10.1 Numeric value

Nếu API yêu cầu integer, parse toàn bộ input theo grammar integer đã công bố. Không dùng parseInt rồi bỏ qua suffix. Kiểm tra range trước khi chuyển sang kiểu có miền nhỏ hơn.

Ví dụ:

~~~ts
function parsePageSize(raw: unknown): number {
  if (typeof raw !== "string" || !/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new ValidationError("Invalid page size");
  }

  const value = Number(raw);

  if (!Number.isSafeInteger(value) || value < 1 || value > 100) {
    throw new ValidationError("Page size out of range");
  }

  return value;
}
~~~

Ở đây policy từ chối dấu cộng, leading zero ngoài dạng 0, whitespace và exponent. Nếu contract cho phép các dạng khác, hãy quy định rõ rồi canonicalize một lần.

### 10.2 Date/time

- Parse theo format được công bố.
- Yêu cầu timezone nếu nghiệp vụ cần một instant.
- Chuyển sang UTC hoặc representation chuẩn theo contract.
- Không dùng locale mặc định của server.
- Kiểm tra range và precision.
- Dùng canonical instant cho authorization, expiry và ordering.
- Giữ raw input riêng nếu cần audit.

Không parse một timestamp ở gateway theo local timezone rồi parse lại ở service theo UTC. Cùng một chuỗi có thể thành hai thời điểm khác nhau.

## 11. Cryptographic signature và canonicalization

Một số giao thức ký raw bytes; một số giao thức định nghĩa canonical representation trước khi ký. Không tự chọn thứ tự khác với đặc tả.

### 11.1 Ký raw bytes

Nếu chữ ký được tính trên chính bytes nhận được:

1. Giữ raw bytes.
2. Xác minh chữ ký trên raw bytes theo giao thức.
3. Chỉ sau khi verify thành công mới parse payload.
4. Validate schema và business rule.
5. Không reserialize rồi so sánh chữ ký như thể bytes tương đương.

Việc parse rồi serialize lại có thể thay whitespace, thứ tự key hoặc escaping và làm thay đổi bytes.

### 11.2 Ký canonical representation

Nếu giao thức định nghĩa canonicalization:

- Dùng đúng chuẩn và phiên bản.
- Dùng thư viện được duy trì.
- Kiểm tra parser/canonicalizer đồng nhất giữa producer và consumer.
- Từ chối cấu trúc mơ hồ hoặc duplicate key.
- Test Unicode, number, whitespace và field order theo specification.
- Không tự viết canonical JSON/XML bằng sort key đơn giản.

Canonicalization cho chữ ký là một phần của cryptographic protocol. Không thay bằng normalization ứng dụng tùy ý.

## 12. Canonicalization và authorization

Authorization phải dùng cùng resource identity mà thao tác sau đó sẽ sử dụng. Đây là điều đặc biệt quan trọng với path, URL, tenant key và account identifier.

Ví dụ sai:

~~~ts
if (isAllowedPath(rawPath)) {
  const decodedAgain = decodeURIComponent(rawPath);
  return readFile(decodedAgain);
}
~~~

Policy kiểm tra rawPath nhưng thao tác dùng decodedAgain. Hai giá trị không nhất thiết chỉ cùng tài nguyên.

Ví dụ đúng về mặt kiến trúc:

~~~ts
const resource = parseAndCanonicalizeResource(rawPath);
authorize(viewer, resource);
return resourceStore.read(resource);
~~~

parseAndCanonicalizeResource phải là parser duy nhất theo contract. Resource object được tạo không thể sửa tùy tiện và được truyền cho authorization lẫn storage operation.

### 12.1 Tenant và object identity

Nếu tenant ID hoặc resource ID có nhiều representation, canonicalize trước khi lookup và authorization. Không authorize tenant A bằng một representation rồi query tenant B sau khi normalize khác.

Dùng database constraint/index trên canonical key phù hợp. Nếu canonicalization policy thay đổi, cần migration và kiểm tra collision trước khi áp dụng.

### 12.2 Không suy ra quyền từ chuỗi đã chuẩn hóa

Canonicalization chỉ làm rõ identifier. Nó không xác nhận caller sở hữu identifier đó. Sau canonicalization vẫn cần authentication, authorization, tenant scope và business rule.

## 13. TOCTOU và sử dụng đúng giá trị đã kiểm tra

Time-of-check/time-of-use xảy ra khi ứng dụng kiểm tra một đối tượng rồi thao tác trên đối tượng khác hoặc trạng thái đã thay đổi.

Ví dụ với filesystem:
- Canonicalize path và kiểm tra nằm trong root.
- Một symlink hoặc file mapping thay đổi.
- Ứng dụng mở path bằng tên ban đầu sau khi kiểm tra.
- File thực tế được mở có thể khác file đã kiểm tra.

Giảm rủi ro bằng cách dùng handle/descriptor được mở an toàn, thao tác tương đối trên trusted directory handle và kiểm tra identity của object theo khả năng platform. Tránh check bằng path rồi open lại raw path.

Với database, dùng transaction và điều kiện authorization trong query khi phù hợp. Với object storage, dùng object key bất biến và kiểm tra tenant/owner tại service boundary.

## 14. Quy trình canonicalization tham chiếu

Một pipeline tổng quát:

~~~text
External bytes/request
        |
        v
Protocol parser
        |
        v
Single decode / parse boundary
        |
        v
Reject malformed or ambiguous representation
        |
        v
Type-specific canonicalization
        |
        v
Validation and allowlist
        |
        v
Authentication / authorization / policy decision
        |
        v
Use the same canonical value
        |
        v
Context-specific output encoding at the final sink
~~~

Các bước có thể khác thứ tự ở một giao thức đặc biệt, nhất là chữ ký hoặc message authentication. Khi đó tuân thủ đặc tả: ví dụ verify raw bytes trước parse. Điều quan trọng là thứ tự được xác định, không có decode/normalize ngầm ở tầng sau.

### 14.1 Contract cho mỗi field

Mỗi field quan trọng nên có mô tả:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Source | Request, message, database, file hay service |
| Protocol/type | URL path, query, Unicode ID, number, timestamp |
| Parser owner | Gateway, framework hay domain service |
| Decode rule | Có decode không, một lần ở đâu |
| Canonical form | NFC, lowercase, parsed URL, numeric type |
| Invalid handling | Reject, quarantine hoặc error |
| Policy | Allowlist, authorization, resource scope |
| Downstream use | API/DB/filesystem/network sink |
| Re-decode | Cấm hoặc có quy tắc giao thức riêng |
| Tests | Normal, encoded, malformed, duplicate, boundary |

Không nhất thiết mọi field phải có tài liệu riêng biệt dài; nhưng security-sensitive field cần contract có thể review.

## 15. Test canonicalization một lần

Test phải chứng minh cả giá trị được chấp nhận lẫn đường đi của nó qua các tầng.

### 15.1 Test decode count

Dùng input có encoding một lớp và nhiều lớp:

- Plain character.
- Percent-encoded character.
- Double-encoded character.
- Malformed percent sequence.
- Mixed-case hex digits.
- Encoded separator.
- Literal percent sign.

Assertions:

- Decode xảy ra đúng số lần theo protocol.
- Input mơ hồ bị reject nếu contract không cho phép.
- Không có middleware/service decode thêm.
- Canonical value dùng cho policy và operation giống nhau.

### 15.2 Test parser consistency

Gửi cùng corpus qua:

- Reverse proxy.
- API gateway.
- Framework parser.
- Router.
- Service parser.
- Database/storage adapter nếu liên quan.

Xác nhận các tầng đồng ý về path, query, header, body và resource identity. Tập trung duplicate header/key, encoded separator, Unicode và malformed input.

### 15.3 Test policy trên canonical value

Ví dụ:
- URL host được chuẩn hóa rồi mới allowlist.
- Account ID canonicalize trước uniqueness check và authorization.
- Path được resolve trước containment policy và dùng đúng handle.
- Timestamp parse theo timezone contract trước expiry check.
- Numeric value parse chính xác trước quota/range decision.

Không assert chỉ rằng helper canonicalize trả về chuỗi mong đợi; cần xác nhận service thực sự dùng giá trị đó.

### 15.4 Regression test cho bypass

Mỗi bug double-decoding hoặc parser differential đã sửa cần giữ input tái hiện làm regression test. Kiểm tra cả request bị reject và không có side effect: không đọc file, không ghi database, không publish message hoặc không tạo outbound request ngoài ý muốn.

## 16. Logging và audit

Để điều tra, có thể cần raw input và canonical value, nhưng lưu cả hai có thể tạo rủi ro dữ liệu và log injection.

Quy tắc:

- Không log token, password, session hoặc secret.
- Không log raw body đầy đủ theo mặc định.
- Nếu cần audit, lưu field đã chọn, giới hạn độ dài và redaction.
- Escape control characters trong log.
- Có thể log parser result code và canonical identifier đã được mask.
- Gắn request/correlation ID.
- Giới hạn access và retention.
- Không dùng raw input từ client làm log key hoặc metric label không giới hạn.

Không ghi raw path hoặc URL có query token vào telemetry bên ngoài. Nếu cần điều tra canonicalization issue, dùng fixture giả hoặc secure diagnostic record theo quy trình.

## 17. Các lỗi triển khai thường gặp

- **Validate raw rồi decode sau:** policy kiểm tra một giá trị nhưng thao tác dùng giá trị khác.
- **Decode lặp cho tới khi ổn định:** có thể biến encoded separator thành cú pháp.
- **Mỗi tầng tự decode:** gateway, framework và service diễn giải khác nhau.
- **Dùng một hàm normalize cho mọi field:** phá password, token hoặc Unicode text.
- **Dùng regex thay URL/path parser:** bỏ sót grammar và platform behavior.
- **So sánh hostname bằng substring:** chấp nhận domain giả.
- **Chỉ kiểm tra realpath rồi open lại raw path:** tạo TOCTOU hoặc symlink race.
- **Authorize trước canonicalization:** resource identity có thể thay đổi sau policy decision.
- **Canonicalize sau chữ ký không theo protocol:** chữ ký không còn xác minh đúng bytes.
- **Bỏ qua duplicate query/header/JSON key:** parser có thể chọn giá trị khác nhau.
- **Lưu canonical value nhưng lookup bằng raw value:** uniqueness và authorization không nhất quán.
- **Normalize password tùy tiện:** thay đổi credential semantics.
- **Tin dữ liệu trong database là canonical:** dữ liệu cũ/import có thể dùng representation khác.
- **Không test proxy và application cùng corpus:** parser differential vẫn tồn tại.
- **Log raw input không giới hạn:** gây log forging hoặc lộ secret.

## 18. Checklist trước khi phát hành

- [ ] Mỗi security-sensitive field có protocol/type và parser owner rõ.
- [ ] Decode/canonicalization boundary được xác định.
- [ ] Không có decode ngầm ở nhiều tầng.
- [ ] Malformed và ambiguous encoding bị reject theo contract.
- [ ] Canonicalization phù hợp loại dữ liệu, không dùng helper chung.
- [ ] Validation/allowlist chạy trên canonical value.
- [ ] Authorization/policy decision dùng cùng resource identity.
- [ ] Operation downstream dùng chính canonical value đã kiểm tra.
- [ ] URL được parse theo standard và host/scheme được allowlist.
- [ ] Filesystem access có containment và xử lý symlink/TOCTOU phù hợp.
- [ ] Unicode normalization/case policy được công bố cho identifier.
- [ ] Password, token và signed bytes không bị normalize trái contract.
- [ ] Duplicate header/query/JSON key có policy rõ.
- [ ] Gateway, framework và service parser được test nhất quán.
- [ ] Signature verification tuân thủ raw-byte hoặc canonical-form specification.
- [ ] Database uniqueness/index dùng canonical identity phù hợp.
- [ ] Không log raw secret hoặc dữ liệu không giới hạn.
- [ ] Có test plain, encoded, double-encoded, malformed và boundary.
- [ ] Regression test xác nhận không có side effect khi input bị reject.
- [ ] Có review khi thay parser, framework, proxy hoặc normalization policy.

## Kết luận

Canonicalization một lần trước policy decision bảo đảm ứng dụng đánh giá và sử dụng cùng một representation của dữ liệu. Hãy xác định trust boundary, parse theo grammar đúng, decode đúng quy tắc một lần, từ chối input mơ hồ, canonicalize theo loại field rồi validate và authorize trên giá trị chuẩn. Truyền chính giá trị đã kiểm tra tới thao tác tiếp theo, không để tầng sau decode lại. URL, path, Unicode, header, JSON, XML, số và chữ ký cần quy tắc riêng; không có một hàm normalize chung. Kiểm thử parser consistency, double-encoding, TOCTOU và side effect để chứng minh policy được áp dụng cho đúng tài nguyên.
