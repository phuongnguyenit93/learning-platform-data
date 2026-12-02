# Quan sát HTTP bằng công cụ Network của trình duyệt

Một trang web hiển thị thông báo “Không tải được dữ liệu” không có nghĩa là server đã trả HTTP ~500~. Request có thể không được gửi, bị chặn bởi CORS, bị hủy giữa chừng, nhận trang đăng nhập ~200 text/html~ thay vì JSON, hoặc đã hoàn thành từ cache. **Network** trong công cụ dành cho nhà phát triển của trình duyệt giúp quan sát các request và response mà trình duyệt xử lý, từ đó phân biệt lỗi giao thức, truyền tải, cấu hình và logic ứng dụng.

Bài thuộc chương **Quan sát và chẩn đoán** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu là thực hành theo dõi hành trình HTTP request–response qua URL, method, status code, headers, body, phiên bản HTTP, kết nối; đồng thời đọc đúng cache, redirect, content negotiation và các sự cố truyền tải trên trình duyệt. Các địa chỉ ~example.test~ và dữ liệu log trong bài đều là ví dụ minh họa.

## 1. Chụp đúng phiên làm việc trước khi phân tích

Ở Chrome hoặc Microsoft Edge, mở Developer Tools bằng ~F12~ hoặc ~Ctrl+Shift+I~ (trên macOS thường dùng ~Cmd+Option+I~), chọn tab **Network**. Với Firefox, cũng có tab Network trong Developer Tools. Safari cần bật công cụ dành cho nhà phát triển trong phần cài đặt tương ứng trước khi mở Web Inspector. Tên nút, vị trí và số cột có thể khác theo trình duyệt và phiên bản, nhưng quy trình quan sát vẫn giống nhau.

1. **Mở Network trước khi tái hiện lỗi.** Kiểm tra nút ghi nhận (record) đang bật. Các request xảy ra trước khi Network bắt đầu thu thập có thể không có đủ thông tin.
2. **Dọn bản ghi cũ**, rồi thực hiện một thao tác cụ thể: tải trang, bấm nút “Lưu”, tìm kiếm hoặc đăng nhập. Ghi lại thời điểm và kết quả hiển thị.
3. **Bật Preserve log** khi thao tác dẫn đến điều hướng, đăng nhập, redirect hoặc trang mới. Nếu không, danh sách request có thể bị xóa khi chuyển trang.
4. **Để cache ở trạng thái bình thường trong lần đo đầu.** Sau đó, có thể thử thêm một lượt với **Disable cache** để so sánh. Tùy trình duyệt, tùy chọn này có hiệu lực khi DevTools đang mở; nó không loại trừ mọi cơ chế cache, chẳng hạn service worker.
5. **Kiểm soát điều kiện thử:** cùng tài khoản, URL, query, phương thức, kết nối, cache và thời gian chờ. Nếu bật Network throttling hoặc giả lập offline, hãy ghi rõ; nếu không thì trả về cấu hình bình thường trước khi kết luận.

Đừng bật hàng loạt chế độ mô phỏng rồi mặc định kết quả phản ánh người dùng thực. **Hard reload**, tab ẩn danh, tắt cache, chặn service worker hoặc sử dụng tài khoản khác đều có thể làm thay đổi hành trình request.

### Phân biệt ba thời gian

- **Thời gian tương tác người dùng:** từ khi bấm nút đến khi giao diện hiển thị kết quả; gồm cả JavaScript và render.
- **Thời gian request trong Network:** từ lúc trình duyệt bắt đầu xử lý request đến lúc request hoàn tất hoặc lỗi, theo phạm vi công cụ.
- **Thời gian xử lý phía server:** phần do server/gateway ghi nhận; không mặc định bằng TTFB hoặc tổng thời gian client thấy.

Để điều tra chậm, cần biết đang đo khoảng nào trước khi so sánh các con số.

## 2. Đọc bảng Network: mỗi dòng trả lời điều gì?

Sau khi thực hiện thao tác, Network hiển thị danh sách resource: document HTML, stylesheet, script, image, font, API request, WebSocket và những loại khác. Có thể lọc theo **Fetch/XHR**, **Doc**, **JS**, **CSS**, **Img** hoặc nhập từ khóa URL; chọn **All** khi cần tìm request bị bỏ sót. Các bộ lọc này là cách trình bày của DevTools, không phải nhóm status HTTP chính thức.

| Cột thường gặp | Cách đọc | Sai lầm cần tránh |
|---|---|---|
| **Name / URL** | Tên resource, path hoặc toàn URL | Hai dòng cùng tên vẫn có thể khác query, method hoặc host |
| **Status** | Status HTTP (~200~, ~304~, ~404~, ~500~) hoặc trạng thái của browser (canceled, blocked...) | Dòng “failed” không nhất thiết đã nhận một HTTP status |
| **Type** | Document, fetch, xhr, script, image, websocket... | Type do công cụ suy ra, không thay thế ~Content-Type~ |
| **Initiator / Cause** | Điều gì kích hoạt request: parser HTML, script, redirect, stack call... | Initiator là nguồn kích hoạt ở client, không phải origin server xử lý |
| **Size / Transferred** | Dung lượng truyền hoặc nguồn cache theo công cụ | Kích thước nén trên đường truyền khác kích thước tài nguyên sau giải nén |
| **Time / Duration** | Thời gian thực hiện request | Không tự đồng nhất với thời gian server xử lý |
| **Waterfall** | Trục thời gian các request so với nhau | Các request chạy song song không thể cộng duration để ra tổng trang |

Một dòng có thể đại diện cho một request; tuy nhiên trình duyệt có thể hiển thị redirect chain theo nhiều dòng hoặc gộp thông tin redirect trong chi tiết request. Để biết đã có bao nhiêu chặng HTTP thực sự, kiểm tra URL, status, ~Location~, **Redirects/Timing** và danh sách request liên quan.

### Chọn đúng request trong hàng trăm dòng

Giả sử người dùng bấm “Xem đơn hàng”, ứng dụng gọi ~GET /api/orders?page=1~. Thử lọc bằng ~orders~, sau đó xác nhận **method**, **host**, **query**, **Initiator** và thời điểm bấm nút. Nếu bảng có nhiều request cùng path (polling, retry, prefetch), phải chọn đúng lượt gây ra vấn đề. Sự trùng tên file không bảo đảm đó là cùng một HTTP request.

## 3. Đọc chi tiết Headers, Payload, Preview, Response

Nhấp vào một request để xem các tab. Tên và cách bố trí có thể khác giữa Chrome, Edge, Firefox và Safari.

### General: URL, method, status và kết nối

Thông tin thường thấy gồm:

- **Request URL:** URL đích mà trình duyệt dùng cho request này. Đọc cả scheme (~http~ hay ~https~), host, port, path, query.
- **Request Method:** ~GET~, ~POST~, ~PUT~, ~PATCH~, ~DELETE~, ~OPTIONS~, ~HEAD~... Method quyết định ngữ nghĩa request và ảnh hưởng cache, preflight, redirect.
- **Status Code:** mã response của chặng đang được xem, nếu có response HTTP. Không dùng status của request cuối để suy ra status của các chặng redirect trước.
- **Remote Address:** địa chỉ peer mà kết nối quan sát được hướng tới, khi trình duyệt cung cấp. Có thể đó là IP CDN, proxy hoặc gateway, không phải IP máy ứng dụng origin.
- **Protocol:** có thể hiện ~http/1.1~, ~h2~ hoặc ~h3~. HTTP/2/3 truyền header bằng cơ chế nhị phân/stream và không sử dụng status line văn bản giống bản minh họa HTTP/1.1.

Ví dụ, request trên trình duyệt dùng HTTP/2 có thể được DevTools trình bày dưới dạng các trường ~:method~, ~:scheme~, ~:authority~, ~:path~ (pseudo-headers). Đây không phải các dòng header HTTP/1.1 thông thường; giao diện DevTools đã diễn giải từ giao thức thực.

### Request Headers: client đã gửi gì?

Các header có ích cho chẩn đoán:

| Header request | Câu hỏi gợi ra |
|---|---|
| ~Accept~ | Client ưu tiên kiểu nội dung nào, chẳng hạn ~application/json~? |
| ~Accept-Language~ | Server có chọn bản tiếng Việt hay tiếng Anh không? |
| ~Accept-Encoding~ | Client hỗ trợ nén ~gzip~, ~br~ hoặc định dạng khác không? |
| ~Content-Type~ | Nếu có body, body được khai báo là JSON, form hay multipart? |
| ~Authorization~ | Có cơ chế xác thực sử dụng header hay không? **Không sao chép giá trị token ra log công khai.** |
| ~Cookie~ | Browser có gửi cookie phù hợp domain/path/policy không? |
| ~If-None-Match~ / ~If-Modified-Since~ | Request có đang xác thực lại cache không? |
| ~Origin~ | Request có đưa thông tin origin để phục vụ CORS không? |
| ~Referer~ / ~Sec-Fetch-*~ | Gợi ý bối cảnh request; không phải bằng chứng xác thực định danh người dùng |

**Lưu ý:** một vài header do browser tự thêm; DevTools đôi khi hiển thị “Provisional headers are shown”, nghĩa là thông tin request hiện ra có thể chưa phản ánh hoàn toàn những gì đã được gửi lên mạng. Ví dụ request bị chặn trước khi truyền có thể không có bộ header wire đầy đủ. Ngoài ra, header hoặc cookie có thể bị ẩn/redact ở giao diện, do quyền truy cập và chính sách bảo mật.

### Payload: body và query khác nhau thế nào?

- **Query String Parameters:** đến từ phần ~?key=value~ trong URL; không phải request body.
- **Request Payload:** thường chứa JSON hoặc dữ liệu khác ở body (ví dụ ~POST~, ~PUT~, ~PATCH~).
- **Form Data:** có thể là ~application/x-www-form-urlencoded~ hoặc ~multipart/form-data~, tùy cách gửi.
- **Response/Preview:** hiển thị response body hoặc bản được render/parse để dễ xem. Preview là cách DevTools trình bày dữ liệu, không phải một response HTTP mới.

Ví dụ minh họa theo biểu diễn HTTP/1.1 để dễ đọc:

~~~http
POST /api/orders?source=web HTTP/1.1
Host: shop.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 39

{"sku":"BOOK-01","quantity":2,"gift":0}
~~~

Ở đây ~source=web~ là query parameter; JSON là **request body**. Khi xem Network, kiểm tra cả hai vùng. Đừng mặc định GET luôn có một body có ý nghĩa hoặc backend luôn xử lý body GET giống nhau: ngữ nghĩa body cho GET không được định nghĩa chung để ứng dụng dựa vào.

Response tương ứng có thể là:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/8472
Cache-Control: no-store

{"id":8472,"status":"created"}
~~~

~201 Created~ với ~Location~ trỏ đến tài nguyên mới **không phải** redirect. Kết quả HTTP ở đây là ~201~; browser sẽ không tự động chuyển sang URL trong ~Location~ như với một response ~303~ hợp lệ.

## 4. Đọc thời gian trong Waterfall và Timing

Waterfall thể hiện các request diễn ra tuần tự hay song song; tab **Timing** (hoặc phần tương đương) chia thời gian của từng request thành các pha. Một số tên pha và độ chính xác phụ thuộc trình duyệt, giao thức và cách đo.

| Pha | Ý nghĩa khi quan sát | Nghi vấn nếu kéo dài |
|---|---|---|
| **Queueing / Stalled / Blocked** | Trình duyệt chờ được phép gửi hoặc chờ tài nguyên/kết nối | Ưu tiên request, giới hạn connection, main thread, proxy, scheduling |
| **DNS lookup** | Phân giải hostname | DNS resolver, mạng, cache DNS |
| **Initial connection** | Thiết lập kết nối vận chuyển, ví dụ TCP cho HTTP/1.1 hoặc HTTP/2 thông dụng | RTT cao, packet loss, nhiều kết nối mới |
| **SSL / TLS** | Handshake bảo mật, nếu có thể tách riêng | Chi phí thiết lập kết nối, mạng, vấn đề chứng chỉ |
| **Request sent** | Truyền request headers và body | Upload lớn, uplink chậm hoặc buffering |
| **Waiting / TTFB** | Từ sau khi gửi request đến lúc nhận byte đầu của response theo cách công cụ đo | Proxy queue, server xử lý, upstream, mạng, cache MISS |
| **Content Download** | Thời gian nhận response body | Body lớn, băng thông download, stream từ server chậm |

**TTFB (Time to First Byte)** là thời gian nhìn từ browser, không phải số đo riêng của ứng dụng. TTFB có thể gồm đường mạng, gateway, hàng đợi và logic server. Khi HTTP/2 ghép nhiều stream hoặc HTTP/3 chạy trên QUIC, các pha thiết lập kết nối không nhất thiết xuất hiện như trên HTTP/1.1; việc một pha bằng 0 có thể chỉ là do **tái sử dụng kết nối**, không phải lỗi.

Ví dụ giả định một request lạnh với các pha không chồng lấn:

~~~text
Queue / stalled        20 ms
DNS                    30 ms
Connect                60 ms
TLS                    90 ms
Request sent           10 ms
Waiting / TTFB        350 ms
Content download       80 ms
--------------------------------
Tổng                  640 ms
~~~

Nếu chỉ nhìn **350 ms waiting** rồi kết luận “server chạy 350 ms” là không chính xác. Muốn chia nhỏ, đối chiếu số đo gateway và application trace của **cùng request**. Tương tự, không cộng các duration của các request chạy song song để suy ra tổng thời gian trang tải.

### Xác nhận client chậm hay render chậm

Trường hợp Network cho thấy API hoàn tất trong 120 ms nhưng giao diện hiện dữ liệu sau hai giây, cần xem tab **Performance**/JavaScript profiling, công việc parse/transform JSON, state updates hoặc render. Network giải thích các request; nó không tự chứng minh phần nào trong UI code đã làm chậm tương tác sau khi response nhận xong.

## 5. Phân tích status, cache và redirect

Cần đọc **status + headers + body + đường đi** để biết điều gì thật sự xảy ra.

### Những status thường gây nhầm

| Dấu hiệu | Cách diễn giải |
|---|---|
| ~200 OK~ | Request thành công ở mức HTTP; không bảo đảm body đúng định dạng ứng dụng mong đợi |
| ~201 Created~ | Tài nguyên đã tạo; ~Location~ nếu có thường chỉ URI tài nguyên, không phải lệnh redirect |
| ~204 No Content~ | Thành công nhưng không có response body; JSON parser không nên ép parse một body rỗng |
| ~301/302~ | Có thể dẫn tới request mới; với POST, nhiều client/browser có thể đổi thành GET |
| ~303 See Other~ | Sau POST, client đi theo bằng GET tới URI được chỉ định (ngoại lệ chi tiết với HEAD) |
| ~307/308~ | Nếu đi theo redirect, client giữ method và body của request theo quy định |
| ~304 Not Modified~ | Cache revalidation: phản hồi 304 không chứa representation body mới; không phải redirect |
| ~401/403~ | Vấn đề xác thực hoặc quyền; cần xem nơi phát status và body giải thích |
| ~429~ | Có thể bị rate limit; kiểm tra ~Retry-After~ và policy |
| ~502/503/504~ | Thường liên quan proxy/gateway hoặc upstream; xác nhận bằng gateway/error log |

### Phân biệt nguồn cache

Ở cột Size/Transferred hoặc chi tiết request, DevTools có thể hiển thị **from memory cache**, **from disk cache**, **service worker** hoặc status cache khác. Cần xem thêm:

- ~Cache-Control~: ~max-age~, ~no-store~, ~no-cache~, ~private~ và các directive khác ảnh hưởng khả năng lưu, sử dụng hoặc xác thực lại cache.
- ~ETag~ / ~If-None-Match~ và ~Last-Modified~ / ~If-Modified-Since~: dùng để kiểm tra bản lưu còn hợp lệ; server có thể trả ~304~.
- ~Vary~: các request khác ~Accept-Encoding~ hoặc ~Accept-Language~ có thể được chọn representation/cache entry khác.
- ~Age~ và ~Cache-Status~ (nếu có): có thể gợi ý response được phục vụ từ cache tầng trung gian như CDN.

**Cache của browser, service worker và CDN là các lớp khác nhau.** Bật “Disable cache” trong DevTools có thể làm browser không dùng HTTP cache thông thường, nhưng không chứng minh mọi request đi thẳng đến origin: service worker hoặc CDN vẫn có thể can thiệp.

### Đọc chuỗi redirect thay vì chỉ đọc status cuối

Giả sử thao tác bắt đầu ở:

~~~text
GET http://shop.example.test/cart
  -> 301 Location: https://shop.example.test/cart
GET https://shop.example.test/cart
  -> 302 Location: https://login.example.test/signin
GET https://login.example.test/signin
  -> 200 Content-Type: text/html
~~~

Response cuối ~200~ là **trang đăng nhập**. Không được mô tả rằng ~GET /cart~ đã trả nội dung giỏ hàng thành công. Bật **Preserve log**, đọc ~Location~ và URL của từng request; có thể dùng HAR khi giao diện chỉ hiển thị một phần chuỗi.

Một trình duyệt Chromium đôi lúc hiển thị ~307 Internal Redirect~ vì HSTS/HTTPS upgrade. Đây có thể là chuyển hướng **nội bộ phía browser**, không phải response ~307~ thực được server gửi trên mạng. Để xác minh, xem chi tiết lý do trong DevTools và log ở proxy/edge.

## 6. Quan sát content negotiation và kích thước body

HTTP sử dụng request/response headers để thương lượng và mô tả representation. Khi thấy dữ liệu khác kỳ vọng, hãy kiểm tra **header cả hai phía**:

| Client gửi | Server trả | Điều cần xác minh |
|---|---|---|
| ~Accept: application/json~ | ~Content-Type: text/html~ | Server hoặc redirect có trả trang HTML đăng nhập/lỗi thay JSON không? |
| ~Accept-Language: vi~ | ~Content-Language: en~ (nếu có) | Server có lựa chọn ngôn ngữ theo yêu cầu, chính sách hoặc tài khoản không? |
| ~Accept-Encoding: gzip, br~ | ~Content-Encoding: br~ | Response đã được nén; byte transfer khác kích thước JSON giải nén |
| ~If-None-Match: "v7"~ | ~304 Not Modified~ | Browser có dùng representation trong cache để hoàn thành thao tác không? |
| ~Range: bytes=0-1023~ | ~206 Partial Content~ | Server có trả phần nội dung mong muốn kèm ~Content-Range~ không? |

~Content-Type~ mô tả media type của representation. ~Accept~ là sở thích hoặc ràng buộc do client đưa ra; server không phải lúc nào cũng trả đúng kiểu ưu tiên: có thể trả representation khác hoặc ~406 Not Acceptable~ trong những trường hợp không đáp ứng. ~Content-Encoding~ như ~gzip~ hoặc ~br~ mô tả cách mã hóa nội dung trên đường truyền; không được lấy kích thước response được giải nén làm số byte thực tải qua mạng.

Trong browser, phân biệt **Transferred size**, **Resource size/decoded size** và thời gian download khi công cụ cung cấp. ~Content-Length~ nếu có cũng có phạm vi riêng (độ dài body được truyền ở tầng HTTP tương ứng, có thể đã nén); một số response streaming hoặc HTTP/2/3 không cần cung cấp ~Content-Length~. Không suy luận băng thông chỉ bằng cách lấy “số ký tự JSON chia thời gian” khi không biết nén, framing và kích thước thực truyền.

## 7. Điều tra CORS, preflight và lỗi trình duyệt chặn

Một request từ JavaScript có thể **không truy cập được response**, dù server hoặc gateway đã trả một status hợp lệ. DevTools và browser console cần được xem cùng nhau.

### Preflight ~OPTIONS~ xuất hiện khi nào?

Với nhiều yêu cầu cross-origin không thuộc nhóm request CORS đơn giản, browser gửi **preflight** bằng ~OPTIONS~ trước request chính để kiểm tra method và headers được phép.

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Một response cho phép minh họa:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
~~~

Sau khi preflight hợp lệ theo chính sách của browser, request ~POST~ chính mới được gửi; nếu preflight thất bại, **POST có thể không được gửi**. Khi kiểm tra, hãy lọc cả ~OPTIONS~ và ~POST~; đừng ghi nhận một ~204~ của OPTIONS rồi tưởng API POST đã thành công.

Với request dùng credential như cookie, response thực còn cần cấu hình CORS phù hợp, ví dụ ~Access-Control-Allow-Credentials: true~ và ~Access-Control-Allow-Origin~ cụ thể thay vì ~*~ trong trường hợp dùng credential. CORS không thay thế xác thực hay kiểm tra quyền ở server.

### Khi Network thấy response nhưng JavaScript vẫn báo lỗi

- Một response ~200~ cross-origin có thể đến browser nhưng không được JavaScript đọc nếu response thiếu header CORS hợp lệ.
- Một cookie có thể không được gửi do ~SameSite~, ~Secure~, domain/path, chính sách third-party cookies hoặc cấu hình ~credentials~ của ~fetch~; xem bảng **Cookies** hoặc vấn đề bị chặn do browser giải thích.
- Request có thể bị chặn vì mixed content (HTTPS gọi tài nguyên HTTP không an toàn), Content Security Policy (CSP), chứng chỉ TLS, DNS hoặc extension.
- Nếu request bị hủy (~canceled~) vì điều hướng, ~AbortController~ hoặc người dùng rời trang, có thể **không có HTTP response cuối** để phân tích.
- Service worker có thể chặn request, trả response dựng sẵn, hoặc phục vụ offline. Kiểm tra nguồn response và phần Application/Service Workers khi nghi ngờ.

**Console** thường cho lý do chính sách trình duyệt, còn **Network** giúp xác định request nào đã thực sự được gửi/nhận và có status/body nào. Một HTTP status ~403~ do server trả khác về bản chất với việc browser chặn request trước khi có response.

## 8. Nối dữ liệu Network với gateway và log ứng dụng

Network rất hữu ích để biết **client đã nhìn thấy gì**, nhưng không tự cho biết chính xác function, service hay database nào tạo response cuối, đặc biệt khi request đi qua CDN hoặc gateway.

Thông tin nên thu thập cho một request đáng ngờ:

1. **Định danh request:** URL, method, timestamp, status, protocol, remote address (nếu có), request initiator và các request liên quan.
2. **Kết quả đã nhận:** final URL, ~Content-Type~, status, redirect chain, body/trích yếu lỗi, response headers; ghi rõ cache hay service worker khi thấy tín hiệu.
3. **Thời gian:** Queue, DNS, connect, TLS, request sent, TTFB, download và tổng request theo DevTools. Với nhiều chặng redirect, đo riêng từng chặng.
4. **Correlation:** ~X-Request-ID~ hoặc header ID do hệ thống cung cấp; có thể đối chiếu với gateway access log và application log. Không coi một ID do client tự gửi là bằng chứng tin cậy nếu gateway không chuẩn hóa.
5. **Server-Timing:** nếu server trả ~Server-Timing: app;dur=140, db;dur=90~, thông số giúp phân rã một số công việc. Hai duration có thể lồng nhau, nên không tự cộng thành 230 ms.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: req-7e21
Server-Timing: app;dur=140, db;dur=90
~~~

Giả sử DevTools báo TTFB ~420 ms~, còn ~app;dur=140~. **280 ms chênh lệch không đủ chứng minh đó là độ trễ mạng**: còn có proxy, queue, request upload, thời gian công bố server metric và khác biệt phạm vi đo. Cần log tại các hop và trace của ~req-7e21~ để xác định.

Nếu dùng JavaScript Resource Timing API, lưu ý các trường timing chi tiết của **cross-origin resources** thường bị hạn chế nếu server không cho phép qua ~Timing-Allow-Origin~. Ngược lại, DevTools có thể hiển thị nhiều chi tiết phục vụ gỡ lỗi hơn những gì script JavaScript trên trang được phép đọc. Không suy ra khả năng truy cập của ứng dụng chỉ từ những gì DevTools cho thấy.

## 9. Ba bài thực hành có hướng điều tra

### Thực hành A — API ~200~ nhưng giao diện lỗi khi parse JSON

**Quan sát giả định:**

~~~text
Request URL: https://shop.example.test/api/profile
Request Method: GET
Status: 200
Final URL: https://login.example.test/signin
Content-Type: text/html
Response: <html>...Sign in...</html>
~~~

**Cách đọc:** Status ~200~ mô tả trang đăng nhập ở URL cuối, còn thao tác ban đầu đang mong hồ sơ JSON. Bật Preserve log để tìm ~302~ chuyển hướng từ ~api/profile~ và xem các cookie được gửi. Nếu là ~fetch~ cross-origin, kiểm tra thêm CORS vì script có thể không đọc được HTML dù Network thấy request. **Kết luận kiểm chứng được:** HTTP trả response trang đăng nhập; phần cần điều tra tiếp là auth/redirect flow, không phải mặc định JSON parser bị hỏng.

### Thực hành B — Request chậm, server log báo nhanh

**Quan sát giả định:**

~~~text
Network:
  Queueing         100 ms
  DNS/connect/TLS  170 ms
  Request sent      20 ms
  Waiting (TTFB)   700 ms
  Download          30 ms
  Total           1020 ms

Application log:
  handler_ms=110
~~~

**Cách đọc:** Handler ~110 ms~ không phủ toàn bộ thời gian client chờ. Xem từng hop gateway, upstream retry, network round-trip, upload, log thời gian queue và cách metric được đo. Có thể thử lại trên kết nối tái sử dụng, cùng vùng mạng và cùng trạng thái cache để phân biệt ảnh hưởng thiết lập kết nối. Tránh tuyên bố ~700 - 110 = 590 ms~ đều là network latency.

### Thực hành C — Browser gửi ~OPTIONS~ nhưng không có ~POST~

**Quan sát giả định:**

~~~text
OPTIONS https://api.example.test/orders 403
POST    https://api.example.test/orders (không xuất hiện)
Console: CORS preflight failure
~~~

**Cách đọc:** Preflight bị từ chối nên browser không gửi POST chính. So sánh ~Origin~, ~Access-Control-Request-Method~, ~Access-Control-Request-Headers~ và response OPTIONS; kiểm tra rule ở gateway/CORS middleware. Không tạo kết luận “POST /orders trả 403”, vì request POST chưa diễn ra.

## 10. Dùng Network hiệu quả mà không lộ dữ liệu

DevTools có thể hỗ trợ **Copy as cURL**, **Copy request headers**, **Copy response** và **Save all as HAR with content**. Các chức năng hữu ích khi tái hiện vấn đề hoặc gửi bằng chứng, nhưng cần cân nhắc an toàn:

- HAR có thể chứa URL/query, nội dung body, header ~Authorization~, ~Cookie~, ~Set-Cookie~, session ID và dữ liệu cá nhân. **Ẩn/xóa dữ liệu nhạy cảm trước khi gửi**, kể cả trong ảnh chụp.
- “Copy as cURL” thường sao chép cả headers/cookie; không chạy trên hệ thống không tin cậy hoặc đăng công khai.
- Thử request thay đổi trạng thái như ~POST~, ~PATCH~, ~DELETE~ chỉ trên môi trường và dữ liệu được phép. “Replay” có thể tạo đơn hàng/giao dịch lặp nếu API thiếu idempotency.
- Thao tác “Disable cache”, xóa storage, tắt service worker hoặc chỉnh header thay đổi điều kiện gốc; ghi lại mọi thay đổi để biết kết quả nào đại diện cho người dùng thực.
- Log network và header có thể phản ánh dữ liệu do client tự cung cấp; không tin ~X-Forwarded-For~, ~User-Agent~ hay request ID như danh tính đã xác thực.

### Checklist chẩn đoán ngắn

| Cần xác minh | Câu hỏi |
|---|---|
| **Đúng request?** | Host, path, query, method và thời điểm có trùng thao tác lỗi không? |
| **Đã gửi trên mạng?** | Có status HTTP, bị cache/service worker trả về, hay bị browser chặn/hủy? |
| **Có redirect?** | Mỗi ~3xx~ dẫn tới URL/method nào và response cuối là gì? |
| **Status và body có khớp?** | ~200~ có phải JSON mong đợi hay HTML đăng nhập? ~204~ có body để parse không? |
| **Headers phù hợp?** | ~Content-Type~, ~Accept~, ~Content-Encoding~, CORS, cookie, conditional cache? |
| **Chậm ở pha nào?** | Queue, DNS/connect, upload, TTFB hay download? |
| **Đúng nguồn response?** | Browser cache, service worker, CDN, gateway hay upstream? Có log/trace xác nhận không? |
| **Có thể tái hiện?** | Cùng tài khoản, trạng thái cache, kết nối, URL, điều kiện mạng và hành động? |

## 11. Tự kiểm tra

**Câu 1.** Network cho thấy request ~GET /api/me~ có status cuối ~200~, ~Content-Type: text/html~ và final URL ~https://login.example.test/signin~. Có được kết luận API trả JSON thành công không?

**Đáp án:** Không. Status ~200~ thuộc response cuối của trang đăng nhập. Cần đọc redirect chain và lý do auth, không đánh đồng status thành công của trang login với kết quả nghiệp vụ ~GET /api/me~.

**Câu 2.** Browser hiển thị request ~OPTIONS /api/orders~ trả ~403~ và không có POST sau đó. Có thể nói server ứng dụng đã xử lý POST thất bại không?

**Đáp án:** Chưa. Preflight bị từ chối nên POST có thể chưa được gửi. Kiểm tra CORS/gateway trên request OPTIONS và log tương ứng.

**Câu 3.** Cột Size ghi ~(from disk cache)~; có bắt buộc origin vừa xử lý request đó không?

**Đáp án:** Không. Browser có thể dùng bản lưu, không cần gửi request mới tới origin ở lượt này. Để khẳng định đường đi, xem timing, headers, trạng thái cache và request thực.

**Câu 4.** Timing có ~Waiting (TTFB) = 800 ms~ và backend metric ~handler = 120 ms~. Có thể xác nhận ngay mạng mất 680 ms không?

**Đáp án:** Không. Còn có đường đi qua proxy/gateway, queue, upload, phụ thuộc và ranh giới đo khác nhau. Cần đối chiếu log/trace của cùng request.

**Câu 5.** Network thấy ~200 OK~ từ API khác origin nhưng ~fetch~ vẫn báo CORS error. Mâu thuẫn không?

**Đáp án:** Không. HTTP response có thể đã tới browser, nhưng JavaScript không được đọc response vì chính sách CORS. Đọc console, response headers CORS và thiết lập credentials.

**Câu 6.** Vì sao ~Content-Length~ hoặc kích thước JSON trong Preview không phải lúc nào cũng bằng số byte được tải từ mạng?

**Đáp án:** Compression, encoding, cache, transfer framing và cách DevTools đo khiến transferred size khác decoded resource size. Cần đọc ~Content-Encoding~ và chọn đúng chỉ số.

**Ghi nhớ:** Network giúp ta khôi phục những gì **trình duyệt thực sự yêu cầu, nhận, chặn hoặc phục vụ từ cache**. Hãy luôn nối **URL + method + status + headers + body + timing + redirect/cache state** của đúng request; khi cần xác định backend nào xử lý và vì sao chậm, sử dụng thêm gateway log, application log và distributed tracing.
