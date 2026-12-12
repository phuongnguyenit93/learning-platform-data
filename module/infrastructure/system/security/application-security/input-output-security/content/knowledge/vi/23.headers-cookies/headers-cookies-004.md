# Giới hạn kích thước và số lượng cookie

Cookie giúp trình duyệt gửi trạng thái hoặc định danh phiên tới máy chủ theo từng request phù hợp. Nhưng cookie không phải kho lưu trữ tùy ý: trình duyệt có giới hạn kích thước từng cookie, số cookie được lưu cho một domain và tổng số cookie trong cookie jar. Đồng thời, proxy, load balancer, web server và application server còn có giới hạn riêng đối với kích thước từng header hoặc tổng header của request/response.

Khi ứng dụng tạo quá nhiều cookie hoặc cookie quá lớn, trình duyệt có thể từ chối lưu, loại bỏ cookie cũ, hoặc gửi một `Cookie` header vượt giới hạn của hạ tầng. Kết quả có thể là người dùng bị đăng xuất, request bị từ chối, session không nhất quán giữa các node hoặc hệ thống gặp lỗi chỉ xuất hiện trên một số browser và đường đi mạng.

**Giới hạn kích thước và số lượng cookie** là việc thiết kế một ngân sách cookie rõ ràng cho ứng dụng, đo dữ liệu sau khi serialize theo byte, giữ request/response header dưới giới hạn nhỏ nhất của toàn bộ hạ tầng và tránh lưu trạng thái lớn trong cookie. Bài học này tập trung vào các giới hạn ở browser và server, cách quản lý cookie scope, session cookie tối thiểu và kiểm thử khi nhiều cookie cùng được gửi.

## 1. Có nhiều loại giới hạn khác nhau

Không có một con số duy nhất áp dụng cho mọi browser, server hoặc proxy. Cần phân biệt ít nhất bốn loại giới hạn:

| Loại giới hạn | Được đo ở đâu | Hậu quả khi vượt |
|---|---|---|
| Kích thước một cookie | Cookie được lưu, gồm tên, giá trị và thuộc tính theo cách tính của user agent | Browser có thể từ chối cookie hoặc không lưu đầy đủ |
| Số cookie trong một phạm vi | Cookie jar của browser theo domain/site và tổng cookie | Browser có thể từ chối cookie mới hoặc evict cookie đã lưu |
| Kích thước `Cookie` field | Các cookie-pair được gửi trong field `Cookie` | Field quá lớn có thể vượt giới hạn riêng của server hoặc proxy |
| Tổng request-header section | `Cookie` cùng `Host`, `Authorization`, tracing và các field request khác | Proxy/origin có thể trả lỗi như `400` hoặc `431 Request Header Fields Too Large` |
| Tổng response-header section | Các field `Set-Cookie` cùng `Content-Type`, cache và các field response khác | Proxy/server có thể từ chối response hoặc browser bỏ qua cookie |

Giới hạn cookie của browser và giới hạn HTTP header của hạ tầng là hai nhóm độc lập. Một cookie có thể được browser lưu thành công nhưng khi nhiều cookie cùng khớp một request, tổng `Cookie` header vẫn quá lớn. Ngược lại, response có thể vượt giới hạn header của proxy trước khi browser có cơ hội lưu cookie.

### 1.1. Mốc tham khảo trong RFC không phải cam kết cho mọi môi trường

RFC 6265 mô tả mức năng lực tối thiểu mà user agent được khuyến nghị hỗ trợ, gồm ít nhất 4096 octet cho một cookie, 50 cookie cho mỗi domain và 3000 cookie tổng cộng. Mốc kích thước cookie tính cả tên, giá trị và thuộc tính cookie theo quy tắc của RFC.

Đây là mốc tham khảo của đặc tả, không phải một cấu hình chung được bảo đảm ở mọi phiên bản browser hiện tại. Các trình duyệt có thể đặt giới hạn riêng, có cơ chế eviction, partitioned storage hoặc thay đổi chính sách theo phiên bản và nền tảng. Ứng dụng không nên thiết kế sát mức tối đa trong RFC. Hãy đặt ngân sách nội bộ thấp hơn, có headroom và kiểm thử trên các browser mà sản phẩm hỗ trợ.

### 1.2. Đếm byte, không đếm ký tự

HTTP header được truyền dưới dạng byte. Một chuỗi Unicode có thể chiếm nhiều byte UTF-8 cho mỗi ký tự. Base64 cũng làm dữ liệu lớn hơn khoảng một phần ba so với dữ liệu nhị phân gốc; percent-encoding có thể làm một byte thành ba ký tự ASCII `%HH`.

Vì vậy, không dùng `string.length` hoặc số ký tự hiển thị để quyết định cookie có vừa giới hạn hay không. Hãy đo byte sau khi mã hóa và serialize thành giá trị cookie thực tế. Với `Set-Cookie`, cần tính cả tên, giá trị và các thuộc tính được phát ra. Với request, đo các cookie-pair thực sự có mặt trong `Cookie` header.

## 2. Cookie được gửi và lưu như thế nào?

Server gửi cookie bằng một hoặc nhiều response header `Set-Cookie`. Browser kiểm tra cú pháp, domain, path, expiry, secure context và các chính sách liên quan trước khi lưu. Ở request sau, browser gửi các cặp `name=value` phù hợp trong header `Cookie`.

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: ui-theme=dark; Path=/; Secure; SameSite=Lax; Max-Age=2592000
Content-Type: text/html; charset=utf-8
```

Request tiếp theo có thể chứa:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=opaque-id; ui-theme=dark
```

Các thuộc tính `Path`, `Domain`, `Secure`, `HttpOnly`, `SameSite`, `Expires` và `Max-Age` nằm trong `Set-Cookie`; chúng không được gửi lại trong `Cookie` request header. Do đó, kích thước response header và request header phải được đo theo hai representation khác nhau.

### 2.1. Nhiều `Set-Cookie` là nhiều header field

Mỗi cookie nên được gửi bằng một `Set-Cookie` field riêng. Không nối nhiều cookie thành một chuỗi phân tách bằng dấu phẩy theo cách áp dụng cho một số header khác. Thuộc tính `Expires` có thể chứa dấu phẩy trong ngày tháng; việc gộp tùy tiện có thể làm parser hiểu sai ranh giới cookie.

Framework và proxy cần giữ semantics của `Set-Cookie` khi chuyển tiếp response. Kiểm tra cách API của server thêm nhiều cookie để tránh ghi đè cookie trước đó hoặc gộp sai header.

### 2.2. Request `Cookie` không mang thuộc tính

Request `Cookie` chứa các cookie-pair, thường được phân tách bằng dấu chấm phẩy. Server không thể biết `HttpOnly`, `Secure`, `SameSite`, `Path` hoặc `Expires` chỉ từ header này. Những thuộc tính đó được áp dụng ở phía browser khi lưu và gửi cookie.

Không tự parse `Cookie` bằng cách split tùy tiện trên dấu phẩy hoặc giả định thứ tự cặp cookie luôn là một hợp đồng nghiệp vụ. Cùng một tên cookie có thể tồn tại ở các path hoặc domain khác nhau; request có thể chứa nhiều cặp cùng tên. Server không nên dựa vào thứ tự để chọn giá trị có thẩm quyền.

## 3. Kích thước một cookie và tổng header

### 3.1. Kích thước cookie lưu ở browser

Cookie lưu trữ gồm tên, giá trị và các thuộc tính mà user agent dùng để quản lý cookie. Những thuộc tính dài như `Domain`, `Path`, `Expires`, `SameSite`, `Priority` hoặc `Partitioned` cũng làm response `Set-Cookie` lớn hơn. Tên cookie dài và giá trị được mã hóa cũng tiêu tốn ngân sách.

Đừng cố nhét object JSON lớn, danh sách quyền, profile, dữ liệu giỏ hàng hoặc toàn bộ JWT có nhiều claim vào cookie. Các giá trị này vừa làm tăng kích thước, vừa có thể bị gửi lặp lại trên nhiều request phù hợp.

### 3.2. Kích thước `Cookie` request header

Browser chỉ gửi cookie khớp với domain, path, secure context và các quy tắc SameSite/partitioning liên quan. Một request tới `/` có thể mang nhiều cookie hơn một request tới một path hẹp, tùy cấu hình cookie. Cookie có `Domain` rộng có thể được gửi tới nhiều subdomain; cookie host-only chỉ áp dụng cho host đã đặt nó.

Request header size còn gồm `Host` hoặc pseudo-header tương ứng, `Accept`, `User-Agent`, `Authorization`, tracing headers và các header khác. Vì vậy, ngân sách cookie phải để chỗ cho các header vận hành. Không đặt ngân sách cookie bằng toàn bộ giới hạn header của proxy.

### 3.3. Giới hạn HTTP/2 và header compression

HTTP/2 dùng HPACK để nén header trên đường truyền, nhưng giới hạn header list ở server/proxy thường được tính trên representation đã giải nén hoặc theo một quy tắc nội bộ tương đương. Không giả định rằng header được nén tốt thì có thể vượt mọi giới hạn kích thước.

HTTP/2 gateway có thể áp dụng giới hạn header list khác với giới hạn request header của backend HTTP/1.1. Khi downgrade hoặc chuyển tiếp, cần kiểm tra cả giới hạn ở ingress, proxy và origin. Một request có thể qua được hop đầu nhưng thất bại ở hop sau.

## 4. Số lượng cookie và eviction

Browser giới hạn số cookie theo phạm vi domain/site và tổng cookie jar. Khi ứng dụng hoặc nhiều ứng dụng cùng domain tạo quá nhiều cookie, browser có thể từ chối cookie mới hoặc loại bỏ cookie cũ theo chính sách eviction riêng. Không nên dựa vào một thứ tự eviction cố định hoặc giả định cookie session luôn được giữ.

### 4.1. Cùng tên nhưng khác path/domain có thể cùng tồn tại

Cookie được phân biệt bởi tên và phạm vi lưu trữ, trong đó domain và path có vai trò quan trọng. Hai cookie cùng tên nhưng khác `Path` hoặc `Domain` có thể cùng được gửi tới một request. Ví dụ, ứng dụng có thể vô tình giữ cả `session` ở `/` và `session` ở `/admin` sau một lần thay đổi cấu hình.

Điều này tạo ra ambiguity nếu framework hoặc middleware chọn cookie đầu tiên, cuối cùng hoặc gộp theo cách riêng. Hãy dùng tên cookie rõ ràng, tránh tái sử dụng tên cũ ở path/domain khác nhau và xóa cookie legacy với đúng scope đã tạo ra nó.

### 4.2. Domain rộng làm tăng số nơi nhận cookie

Nếu đặt `Domain=example.test`, cookie có thể được gửi tới các subdomain phù hợp. Điều này làm cookie được gửi trong nhiều request hơn, có thể xung đột với ứng dụng khác và tăng phạm vi nhận dữ liệu. Nếu không cần chia sẻ subdomain, hãy bỏ thuộc tính `Domain` để tạo host-only cookie.

`Path` giúp giới hạn request nào nhận cookie theo quy tắc gửi, nhưng không phải ranh giới bảo mật để cách ly ứng dụng hoặc thay thế authorization. Các ứng dụng cùng host vẫn có thể có những tương tác ngoài mong muốn. Ưu tiên host riêng và cookie name riêng cho các ứng dụng có trust boundary khác nhau.

### 4.3. Dọn cookie cũ đúng scope

Để xóa cookie, server gửi một `Set-Cookie` cùng tên và cùng scope `Path`/`Domain` với cookie cũ, đặt `Max-Age=0` hoặc `Expires` trong quá khứ. Nếu cookie ban đầu được đặt ở `/admin` nhưng thao tác xóa chỉ gửi `Path=/`, cookie cũ có thể vẫn tồn tại.

Khi đổi tên hoặc thay đổi scope cookie, cần có kế hoạch migration: đọc cookie cũ trong thời gian giới hạn nếu cần, tạo cookie mới, hết hạn cookie cũ theo đúng scope và bỏ hẳn đường tương thích sau thời hạn đã định. Tránh để nhiều thế hệ session cookie tồn tại vô thời hạn.

## 5. Thiết kế ngân sách cookie cho ứng dụng

Ngân sách nên được xác định từ giới hạn nhỏ nhất của browser mục tiêu và toàn bộ hạ tầng. Không dùng mức tối đa tham khảo của RFC làm mục tiêu. Hãy để headroom cho cookie của SSO, gateway, monitoring hoặc ứng dụng khác cùng domain.

Một chính sách nội bộ có thể quy định:

- Số cookie tối đa do ứng dụng sở hữu trên mỗi host.
- Kích thước tối đa cho mỗi serialized `Set-Cookie`.
- Tổng byte tối đa của các `Set-Cookie` do một response phát ra.
- Tổng byte tối đa của cookie-pair trong request.
- Tổng request-header và response-header budget của ứng dụng.
- Số lượng cookie legacy được phép trong giai đoạn migration.

Các con số cụ thể phải dựa trên cấu hình thực tế của CDN/WAF/proxy/server và browser support matrix. Không sao chép một con số mặc định từ một sản phẩm khác mà chưa xác minh toàn bộ chuỗi.

### 5.1. Đo kích thước sau serialization

Ví dụ TypeScript/Node dưới đây kiểm tra ngân sách ứng dụng trước khi phát response. Các giá trị `maxSetCookieFieldsPerResponse`, `maxSingleSetCookieBytes` và `maxAggregateSetCookieBytes` là cấu hình nội bộ phải đặt thấp hơn giới hạn hạ tầng; chúng không phải giới hạn chuẩn của browser.

```ts
type CookieBudget = {
  maxSetCookieFieldsPerResponse: number;
  maxSingleSetCookieBytes: number;
  maxAggregateSetCookieBytes: number;
};

function utf8Bytes(value: string): number {
  return Buffer.byteLength(value, 'utf8');
}

function assertSetCookieBudget(
  serializedSetCookieFields: string[],
  budget: CookieBudget
): void {
  const totalBytes = serializedSetCookieFields.reduce(
    (total, field) => total + utf8Bytes(field),
    0
  );

  if (serializedSetCookieFields.length > budget.maxSetCookieFieldsPerResponse) {
    throw new Error('Set-Cookie field count budget exceeded');
  }
  if (serializedSetCookieFields.some(
    field => utf8Bytes(field) > budget.maxSingleSetCookieBytes
  )) {
    throw new Error('individual Set-Cookie budget exceeded');
  }
  if (totalBytes > budget.maxAggregateSetCookieBytes) {
    throw new Error('aggregate Set-Cookie budget exceeded');
  }
}
```

`maxSetCookieFieldsPerResponse` giới hạn số field mà một response phát ra; nó không phải giới hạn tổng cookie đang tồn tại trong browser cookie jar. Giới hạn số cookie do ứng dụng sở hữu cần được quản lý riêng trong thiết kế và kiểm thử cookie lifecycle. Đo đúng chuỗi header đã serialize, gồm tên, giá trị và thuộc tính. Ngân sách ứng dụng này không thay thế phép đo toàn bộ response-header section ở proxy/server, nơi còn có tên field và các header khác. Nếu framework tự serialize cookie, hãy kiểm tra output cuối hoặc dùng API cung cấp representation đã serialize.

### 5.2. Kiểm tra request Cookie header

Ở ingress, đo các `Cookie` field nhận được theo byte và kiểm tra tổng request-header size. Framework có thể đã gộp các field line, vì vậy cần hiểu cách server expose raw header và không đếm trùng hoặc bỏ sót. Khi vượt budget, từ chối request trước khi xử lý session hoặc business logic.

Ví dụ logic kiểm tra một giá trị header đã được parser cung cấp:

```ts
function assertCookieHeaderBudget(
  cookieHeaderValue: string,
  maxCookieHeaderBytes: number
): void {
  const bytes = Buffer.byteLength(cookieHeaderValue, 'utf8');
  if (bytes > maxCookieHeaderBytes) {
    throw new RequestHeaderTooLargeError();
  }
}
```

Đây chỉ là kiểm tra ngân sách cookie-pair. Server và proxy vẫn phải áp dụng giới hạn cho toàn bộ header section, số lượng header field và các quy tắc HTTP tương ứng. Không dùng middleware ứng dụng để thay thế giới hạn sớm tại reverse proxy vì request quá lớn có thể tiêu tốn tài nguyên trước khi tới ứng dụng.

### 5.3. Trả lỗi rõ ràng và không làm lộ cookie

Nếu request header vượt giới hạn, server có thể trả `431 Request Header Fields Too Large` nếu stack hỗ trợ và request đủ hợp lệ để phản hồi. Một số proxy có thể trả `400` hoặc đóng kết nối theo chính sách. Điều quan trọng là từ chối nhất quán, không parse một phần rồi tiếp tục xử lý session trong trạng thái không rõ ràng.

Không ghi giá trị `Cookie` hoặc `Set-Cookie` đầy đủ vào log khi báo lỗi. Cookie session là credential dạng bearer; người có được giá trị có thể sử dụng nó để chiếm phiên nếu các điều kiện khác cho phép. Log chỉ nên chứa số byte, số cookie, request ID và mã lỗi.

## 6. Giữ cookie nhỏ và ít

### 6.1. Dùng opaque session identifier

Với session web thông thường, cookie nên chứa một định danh phiên ngẫu nhiên, khó đoán và có entropy đủ lớn. Trạng thái phiên như profile, danh sách quyền, giỏ hàng, tùy chọn lớn và metadata nên được lưu phía server hoặc trong hệ thống lưu trữ chuyên dụng.

Ví dụ:

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Server dùng ID để tra cứu session trong store và vẫn kiểm tra trạng thái, expiry, thu hồi và quyền của principal. Không coi cookie tồn tại là bằng chứng duy nhất rằng người dùng vẫn được phép truy cập mọi tài nguyên.

### 6.2. Tránh lưu object lớn hoặc nhiều token

Không lưu toàn bộ user object, permission list, profile, lịch sử hoặc payload API trong cookie. Cookie được gửi lặp lại trên request phù hợp, nên mỗi byte có thể tạo thêm overhead nhiều lần. Một JWT lớn cũng có thể vượt ngân sách khi chứa nhiều claim hoặc chữ ký/metadata.

Nếu kiến trúc yêu cầu token trong cookie, giữ claim tối thiểu, tránh dữ liệu cá nhân không cần thiết và thiết kế cơ chế refresh/rotation. Không thêm một cookie mới cho mỗi feature nếu có thể lưu tùy chọn nhỏ trong một object server-side. Không chuyển cookie thành kho lưu trữ client-side chỉ vì browser có thể giữ chúng.

### 6.3. Cookie bảo mật và kích thước

Cookie session nên có các thuộc tính phù hợp:

- `Secure`: chỉ gửi qua kết nối bảo mật.
- `HttpOnly`: ngăn JavaScript đọc cookie qua API thông thường của browser.
- `SameSite`: giảm một số request cross-site tùy chính sách `Strict`, `Lax` hoặc `None`; `None` cần `Secure` theo yêu cầu browser hiện đại.
- Host-only scope: bỏ `Domain` nếu không cần chia sẻ subdomain.
- `Path=/` khi dùng prefix `__Host-`; prefix này yêu cầu `Secure`, `Path=/` và không có `Domain` ở browser hỗ trợ.
- `Max-Age`/`Expires`: thời hạn phù hợp với vòng đời phiên.

Các thuộc tính này không làm giảm đáng kể `Cookie` request header vì browser không gửi chúng trong request. Chúng bảo vệ cách cookie được lưu và gửi, còn ngân sách kích thước vẫn phải được quản lý riêng.

## 7. Cookie count và giới hạn khi nhiều ứng dụng dùng chung domain

Trong hệ thống có nhiều subdomain hoặc ứng dụng, cookie có thể được chia sẻ ngoài ý muốn qua thuộc tính `Domain` rộng. Ví dụ `app.example.test`, `admin.example.test` và `legacy.example.test` có thể cùng nhận cookie được đặt cho `example.test`. Điều này làm tăng số cookie trên request và tạo nguy cơ trùng tên hoặc khác kỳ vọng giữa các ứng dụng.

Các biện pháp nên áp dụng:

- Dùng host-only cookie khi không cần chia sẻ.
- Dùng tên có namespace riêng theo ứng dụng, ví dụ `__Host-app-session`.
- Tránh nhiều cookie cùng tên ở các path/domain khác nhau.
- Định kỳ rà soát và xóa cookie legacy theo đúng scope.
- Không dùng cookie domain rộng để chia sẻ session giữa ứng dụng có trust boundary khác nhau; ưu tiên SSO qua giao thức và token exchange có kiểm soát.
- Theo dõi tổng cookie header tại các path quan trọng, không chỉ trang chủ.

`Path` không phải biện pháp cô lập bảo mật giữa các ứng dụng cùng host. Nếu hai ứng dụng có mức tin cậy khác nhau, hãy dùng host/origin riêng và kiểm soát cookie scope phù hợp.

## 8. Kiểm thử kích thước và số lượng cookie

Kiểm thử phải bao phủ cả browser cookie jar và các giới hạn HTTP header ở proxy/origin.

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Per-cookie size | Tên/giá trị/attribute tăng dần, gồm UTF-8 và percent-encoding | Cookie nằm trong ngân sách nội bộ; cookie vượt giới hạn được phát hiện trước response |
| Cookie count | Tạo tới và vượt số cookie tối đa của ứng dụng | Ứng dụng từ chối việc tạo thêm hoặc dùng thiết kế thay thế; không phụ thuộc browser eviction |
| Aggregate response | Nhiều `Set-Cookie` cùng response | Tổng header dưới response-header budget của mọi hop |
| Aggregate request | Nhiều cookie cùng khớp một path | `Cookie` header dưới request-header budget; request quá lớn bị từ chối sớm |
| Scope | Host-only, Domain rộng, nhiều Path và subdomain | Chỉ cookie dự kiến được gửi; không có trùng tên ngoài ý muốn |
| Duplicate name | Cùng tên ở path/domain khác nhau | Server không dựa vào thứ tự; migration xóa đúng cookie cũ |
| Expiry/cleanup | Cookie cũ hết hạn hoặc bị xóa | Đúng name/domain/path được xóa; cookie legacy không còn được gửi |
| Browser matrix | Browser desktop/mobile và phiên bản hỗ trợ | Hành vi lưu, gửi và eviction không làm hỏng session ngoài dự kiến |
| Proxy chain | CDN/WAF/load balancer/proxy/origin | Mọi hop áp dụng giới hạn header tương thích và phản hồi nhất quán |
| HTTP/2 | Header compression và header-list size | Không giả định compression cho phép vượt giới hạn sau giải nén |
| Logging | Request có cookie lớn hoặc lỗi header | Log chỉ ghi metadata; không lộ giá trị cookie/session |

### 8.1. Kiểm thử browser thực tế

Dùng browser automation để tạo nhiều cookie với các scope khác nhau, truy cập các path/subdomain và quan sát request headers. Bổ sung kiểm thử trên browser/device thực tế trong ma trận hỗ trợ vì giới hạn và eviction có thể khác nhau giữa engine, nền tảng và phiên bản.

Không chỉ kiểm tra API `document.cookie`: cookie `HttpOnly` không xuất hiện trong API này, và browser automation có thể cung cấp cookie jar riêng với hành vi khác một số chính sách hệ điều hành. Hãy quan sát request/response tại browser network layer và ở proxy/origin trong môi trường test.

### 8.2. Kiểm thử lỗi ở proxy và origin

Gửi request có header tăng dần trong staging để xác định giới hạn thực tế của từng hop. Kiểm tra request bị từ chối ở đâu, mã trạng thái trả về và liệu backend có nhận request hay không. Thực hiện trong môi trường kiểm thử được kiểm soát; không tạo header cực lớn trên production vì có thể ảnh hưởng tài nguyên hoặc người dùng khác.

Ghi nhận cấu hình giới hạn và parser version trong tài liệu vận hành. Khi thay đổi CDN, WAF, ingress controller, HTTP server hoặc bật HTTP/2, chạy lại test header budget.

## 9. Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Lưu toàn bộ JWT/profile trong cookie | Cookie lớn, request header phình to, dữ liệu nhạy cảm được gửi lặp lại | Dùng opaque session ID hoặc claim tối thiểu |
| Đếm ký tự thay vì byte | Bỏ sót kích thước UTF-8/base64/percent-encoding | Đo byte của representation đã serialize |
| Dựa vào mức tối đa browser | Cookie bị từ chối/evict hoặc vượt giới hạn proxy | Đặt budget thấp hơn và có headroom |
| Tạo cookie cho mỗi feature | Tăng cookie count và request header | Gộp trạng thái không nhạy cảm ở server-side store |
| Dùng Domain rộng không cần thiết | Cookie gửi tới nhiều subdomain, xung đột và tăng header | Host-only cookie và tên riêng |
| Không xóa cookie cũ đúng Path/Domain | Cookie trùng tên tiếp tục tồn tại | Xóa với đúng scope ban đầu |
| Gộp nhiều `Set-Cookie` bằng dấu phẩy | Parser có thể hiểu sai ranh giới, nhất là `Expires` | Gửi từng `Set-Cookie` field riêng |
| Chỉ giới hạn ở application server | Proxy có thể từ chối trước khi request tới app | Đồng bộ header limits ở mọi hop |
| Log nguyên Cookie header | Rò rỉ session credential | Log kích thước, số lượng và request ID, không log giá trị |

## 10. Checklist triển khai

- [ ] Đã xác định giới hạn cookie của browser mục tiêu và request/response header của mọi proxy/origin.
- [ ] Ngân sách nội bộ thấp hơn giới hạn nhỏ nhất và có headroom cho SSO/infra headers.
- [ ] Đo byte sau serialization, không đếm ký tự.
- [ ] Giới hạn số cookie do ứng dụng sở hữu và tổng `Set-Cookie` response bytes.
- [ ] Giới hạn `Cookie` request bytes và toàn bộ request-header size tại ingress.
- [ ] Gửi mỗi cookie bằng một `Set-Cookie` field riêng.
- [ ] Không lưu object lớn, profile, permission list hoặc JWT dư thừa trong cookie.
- [ ] Dùng opaque session identifier và lưu trạng thái phiên phía server khi phù hợp.
- [ ] Dùng `Secure`, `HttpOnly`, `SameSite`, host-only scope và prefix `__Host-` khi phù hợp.
- [ ] Tránh cookie trùng tên ở path/domain khác nhau; xóa cookie cũ đúng scope.
- [ ] Không dựa vào thứ tự cookie hoặc chính sách eviction của browser.
- [ ] Xử lý request header quá lớn một cách nhất quán, ví dụ `431` khi stack hỗ trợ.
- [ ] Không ghi giá trị cookie/session vào log.
- [ ] Kiểm thử browser matrix, proxy chain, HTTP/2 và migration cookie.

Cookie nên được xem là một phần của ngân sách HTTP header, không phải kho lưu trữ trạng thái không giới hạn. Giữ cookie nhỏ, ít, có scope hẹp và đo đúng byte sau serialization giúp tránh bị browser từ chối hoặc eviction, giảm request overhead và ngăn request header vượt giới hạn ở proxy/origin. Với session, một opaque identifier cùng trạng thái phía server thường dễ quản lý, thu hồi và kiểm soát kích thước hơn nhiều cookie chứa dữ liệu nghiệp vụ.
