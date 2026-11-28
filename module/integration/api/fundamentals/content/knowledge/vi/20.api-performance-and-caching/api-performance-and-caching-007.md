# Chính sách Cache-Control và sự khác nhau giữa no-cache với no-store

## 1. Một hiểu nhầm nhỏ có thể tạo lỗi lớn trong API

Một nền tảng tích hợp trả về hồ sơ đơn hàng cho ứng dụng đối tác:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response chứa trạng thái và địa chỉ giao hàng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-cache
ETag: "order-42-v7"

{
  "id": "ord_42",
  "status": "PAID",
  "shippingAddress": "12 Nguyen Van A"
}
~~~

Nhóm phát triển ghi **Cache-Control: no-cache** vì nghĩ rằng **“không có bộ nhớ đệm nào được lưu dữ liệu đơn hàng”**. Nhưng ý nghĩa chuẩn của **no-cache** trong response **không phải cấm lưu**: một cache được phép lưu response nếu những điều kiện khác cho phép, chỉ **không được dùng lại để trả request tiếp theo nếu chưa xác minh thành công với origin**.

Nếu mục tiêu thật sự là **không cho HTTP cache lưu response**, directive phù hợp là **no-store**:

~~~http
Cache-Control: no-store
~~~

Sự nhầm lẫn này có thể dẫn đến hai nhóm vấn đề trái ngược:

- **Bảo mật:** dữ liệu nhạy cảm có thể vẫn nằm trong HTTP cache dù team tưởng no-cache đã cấm lưu.
- **Hiệu năng:** tài nguyên công khai thay đổi hiếm có thể bị yêu cầu xác minh qua mạng liên tục khi team dùng no-cache không cần thiết, bỏ lỡ lợi ích của freshness caching.

Bài **“Chính sách Cache-Control và sự khác nhau giữa no-cache với no-store”**, thuộc chương **Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên** của module **INTEGRATION_API_FUNDAMENTALS**, giúp thiết kế caching như một phần **hợp đồng giao tiếp giữa các hệ thống**. Hợp đồng đó liên hệ request-response, HTTP, dữ liệu, bảo mật, độ tin cậy, hiệu năng, lỗi và khả năng tương thích — không chỉ là một header tăng tốc.

**Sau bài học, người học có thể:**

1. Phân biệt **lưu trữ response**, **dùng lại response**, **freshness** và **revalidation**.
2. Giải thích chính xác **Cache-Control: no-cache** khác **Cache-Control: no-store** ở response lẫn request.
3. Thiết kế chính sách cho **private/public**, **max-age**, **s-maxage**, **must-revalidate**, **stale-while-revalidate** và các tình huống nhạy cảm.
4. Hiểu luồng **ETag → If-None-Match → 304 Not Modified** và lựa chọn thời điểm cần gọi origin.
5. Tránh rò dữ liệu qua browser/shared cache, CDN, query string, **Authorization**, cookie, **Vary** và cache keys.
6. Phối hợp caching với cập nhật tài nguyên, invalidation, conditional requests và sự cố backend.
7. Kiểm thử chính sách bằng **curl**, OpenAPI, trace và một ma trận tình huống thực tế.

> **Ghi nhớ ngay:** Trong response, **no-cache = có thể lưu nhưng phải revalidate trước khi dùng lại**; **no-store = không được lưu response vào HTTP cache**.

## 2. Mô hình tư duy: lưu, tái sử dụng, xác minh và hết hạn

HTTP caching có thể diễn ra ở nhiều tầng:

~~~mermaid
flowchart LR
    C["Client / ứng dụng"] --> B["Browser/private cache"]
    B --> E["CDN / edge/shared cache"]
    E --> G["API gateway/reverse proxy"]
    G --> O["Origin / API service"]
    O --> D["Database/downstream"]
~~~

Không phải mọi tầng đều luôn tồn tại hoặc có caching được bật. Một API client chạy server-to-server có thể có HTTP cache trong SDK/proxy, trong khi một browser có cache riêng. Một CDN có thể lưu response của rất nhiều caller khác nhau.

### 2.1. Store: có được giữ bản response?

**Store** là quyết định lưu một response hoặc thành phần của nó trong HTTP cache để có thể dùng về sau. Khả năng lưu phụ thuộc response directives, request directives, phương thức, status code, authentication, cache implementation và các quy tắc của RFC 9111.

**Cache-Control: no-store** trong response nói cache không được lưu response đó; **Cache-Control: no-cache** không đặt ra cùng một lệnh cấm lưu.

### 2.2. Fresh: có thể dùng lại mà không liên hệ origin?

Một response có thể là **fresh** trong một thời gian xác định. Ví dụ:

~~~http
Cache-Control: public, max-age=300
~~~

Theo policy HTTP thông thường, cache có thể dùng response còn fresh cho request phù hợp **trong tối đa 300 giây freshness lifetime** mà không cần gọi origin cho từng request, trừ khi request directives hoặc điều kiện khác yêu cầu.

### 2.3. Stale: đã quá thời gian fresh

Khi tuổi của response vượt freshness lifetime, nó trở thành **stale**. Một số chính sách cho phép trả stale trong điều kiện giới hạn; những chính sách khác bắt buộc validate trước. **Stale** không đồng nghĩa body chắc chắn đã sai; chỉ nghĩa cache không còn đủ cơ sở dùng nó như fresh theo chính sách.

### 2.4. Revalidation: hỏi origin bản đã lưu còn dùng được không

Client/cache có thể gửi một conditional request, chẳng hạn:

~~~http
GET /v1/products/sku_42 HTTP/1.1
If-None-Match: "product-v7"
~~~

Nếu representation tương ứng vẫn khớp, origin có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-v7"
Cache-Control: public, max-age=300
~~~

Cache giữ body đã lưu và cập nhật metadata theo quy tắc HTTP. Nếu đã thay đổi, origin trả representation mới, thường là **200 OK** với ETag mới.

**Revalidation giúp tránh truyền lại body lớn**, nhưng vẫn thường cần một round trip tới origin hoặc tầng cache tiếp theo. Vì vậy **no-cache** và **max-age dài** có tác động hiệu năng rất khác nhau.

## 3. Cache-Control là header cho cả request và response

Cùng tên **Cache-Control** xuất hiện ở hai hướng nhưng không phải mọi directive có cùng ý nghĩa.

| Ngữ cảnh | Ví dụ | Ai phát hành? | Chủ ý chính |
| --- | --- | --- | --- |
| **Response** | Cache-Control: no-cache | Origin/API hoặc tầng tạo response | Cache phải xác minh trước khi dùng lại response đã lưu |
| **Response** | Cache-Control: no-store | Origin/API hoặc tầng tạo response | Cache không được lưu response này |
| **Response** | Cache-Control: private | Origin/API | Shared cache không được lưu response; private cache có thể |
| **Response** | Cache-Control: max-age=60 | Origin/API | Freshness lifetime tối đa 60 giây |
| **Request** | Cache-Control: no-cache | Client | Cache không được dùng stored response để trả nếu chưa validate thành công với origin |
| **Request** | Cache-Control: no-store | Client | Cache không được lưu request và response tương ứng |

Chính sách của một response phải tính **cả request lẫn response**, và đôi khi cả cấu hình cache trung gian. Header request từ client không thể buộc origin tự chọn một chính sách dữ liệu mới không phù hợp quyền truy cập.

### 3.1. Response directive là hợp đồng với caches

Một origin trả:

~~~http
Cache-Control: no-store
~~~

đang yêu cầu các HTTP caches tuân thủ **không lưu** response. Tất nhiên vẫn cần đánh giá cache/CDN có thực sự honor header, hoặc bị cấu hình bypass/override trái chính sách không.

### 3.2. Request directive diễn tả cách client muốn cache xử lý

Một client gửi:

~~~http
Cache-Control: no-cache
~~~

đang yêu cầu các cache có sẵn **không trả stored response mà chưa xác minh thành công**. Client không thể dùng directive này để biến một API không có quyền truy cập thành có quyền; authorization vẫn áp dụng.

### 3.3. Directives không phải tất cả hoặc không gì cả

Một response có thể kết hợp:

~~~http
Cache-Control: private, no-cache
~~~

Ý nghĩa: **shared cache không được lưu**, nhưng **private cache có thể lưu**, và trước khi dùng lại cần **revalidate**.

Hoặc:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

Ý nghĩa: response được thiết kế cho shared caching; private cache dùng freshness theo **max-age=60**, còn shared cache có **s-maxage=300** theo quy tắc tương ứng.

**Không ghép các directive mâu thuẫn mà không có lý do** như **no-store, public, max-age=3600**. Khi đã cấm lưu, việc quảng bá freshness để lưu cache gây nhầm lẫn, dù một số directives có precedence theo HTTP.

## 4. Response no-cache: được lưu nhưng phải xác minh trước khi dùng lại

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "catalog-v12"
Content-Type: application/json

{"items":[{"sku":"p01","price":100}]}
~~~

**No-cache trong response** yêu cầu một cache **không được dùng stored response để đáp ứng request tiếp theo nếu chưa được origin xác minh thành công**. Cache vẫn có thể **store** body và metadata, nếu những điều kiện caching khác cho phép.

### 4.1. Khi nào no-cache hữu ích?

- Dữ liệu có thể được lưu ở thiết bị của user nhưng cần **xác minh độ mới trước lần dùng tiếp**.
- Response có **ETag**/Last-Modified để revalidation hiệu quả.
- Không muốn một cached body trở thành nguồn dữ liệu được coi là fresh trong nhiều phút mà không kiểm tra.
- Cần tối ưu băng thông khi response lớn và thường không đổi, dù phải chịu thêm request revalidation.

### 4.2. Có ETag sẽ giúp revalidation tiết kiệm body

Lần đầu:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "catalog-v12"
Content-Type: application/json

{"items":[{"sku":"p01","price":100}]}
~~~

Lần kế, cache gửi:

~~~http
GET /v1/catalog HTTP/1.1
If-None-Match: "catalog-v12"
~~~

Nếu chưa thay đổi:

~~~http
HTTP/1.1 304 Not Modified
Cache-Control: no-cache
ETag: "catalog-v12"
~~~

Cache có thể phục vụ body trước đó cho request sau khi **revalidation thành công**. Nếu body đã đổi, origin thường trả 200 với dữ liệu và validator mới.

### 4.3. Nếu response không có ETag/Last-Modified thì sao?

No-cache **không bắt buộc server phải có validator**. Cache vẫn có thể lưu response, nhưng khi cần validate mà không có điều kiện phù hợp, có thể phải liên hệ origin và nhận lại **200 với toàn bộ body**. Như vậy tốn cả network round trip và payload.

### 4.4. “no-cache” không có nghĩa offline vẫn được dùng bản cũ

Nếu cache không thể xác minh thành công với origin, **response no-cache không được dùng lại tùy tiện như một bản offline**, trừ khi một cơ chế/cache policy khác cho phép trong giới hạn chuẩn và không xung đột. Không nên hứa “vẫn hiển thị cache lúc mất mạng” chỉ vì no-cache cho phép lưu.

### 4.5. no-cache cũng không tự bảo vệ dữ liệu nhạy cảm

Nếu cache private đã store body theo no-cache, body có thể vẫn nằm ở thiết bị, thư mục cache hoặc cơ chế ứng dụng. Với thông tin cực kỳ nhạy cảm cần chính sách **không lưu HTTP cache**, ưu tiên **no-store**, đồng thời quản lý các dạng lưu trữ khác.

## 5. Response no-store: không được giữ bản response trong HTTP cache

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "accountId": "acct_42",
  "availableBalance": 1500000
}
~~~

**No-store trong response** yêu cầu HTTP caches **không lưu bất kỳ phần nào của response này** và không cố tình dùng nó để trả request tiếp theo từ cache. Đây là lựa chọn phù hợp khi response nhạy cảm và không được phép được lưu trong HTTP cache.

### 5.1. Những tình huống nên cân nhắc

- Dữ liệu cá nhân/tài chính cần tránh HTTP cache lưu bản response.
- Kết quả xác thực chứa credential/token.
- Response trả dữ liệu bí mật theo từng user.
- Tài liệu nhạy cảm hoặc báo cáo chứa nội dung bí mật không được lưu tại shared hay private HTTP cache.
- Lỗi API chứa dữ liệu nhạy cảm mà không muốn lưu qua cache trung gian.

### 5.2. No-store không có nghĩa toàn bộ thông tin biến mất

**No-store chỉ điều chỉnh hành vi HTTP caching**. Nó **không bảo đảm**:

- Xóa dữ liệu khỏi bộ nhớ ứng dụng sau khi nhận.
- Không có screenshot, browser history hoặc OS swap.
- Không có request/response log ở server, CDN, proxy hay công cụ debug.
- Không có Service Worker/custom application cache lưu dữ liệu ngoài phạm vi tuân thủ HTTP caching.
- Xóa ngay các bản response **đã được lưu từ chính sách cũ** trước khi đổi header.
- Dữ liệu đã trả cho người dùng sẽ không bị chụp, xuất hoặc sao chép.

Vì vậy, no-store là **một lớp giảm rủi ro lưu trữ**, không phải cơ chế xóa dữ liệu, thay thế TLS, authorization hay chính sách retention.

### 5.3. No-store có thể làm tăng tải

Khi cache không được giữ response, các lần đọc tiếp theo thường phải lấy lại dữ liệu từ nguồn phù hợp thay vì tái sử dụng HTTP cached body. Với endpoint nhận rất nhiều traffic và dữ liệu không nhạy cảm, dùng no-store vô điều kiện có thể làm tăng latency, băng thông, CPU/DB và downstream load.

### 5.4. Không áp dụng một chính sách cho mọi endpoint

Một hệ thống có thể dùng **no-store** cho dữ liệu phiên giao dịch/secret và **public, max-age=3600** cho danh mục công khai. Mục tiêu là bảo vệ đúng loại dữ liệu, không biến no-store thành mặc định không qua phân tích cho mọi tài nguyên.

## 6. So sánh no-cache và no-store theo từng tiêu chí

| Tiêu chí | **Cache-Control: no-cache** | **Cache-Control: no-store** |
| --- | --- | --- |
| Cache có thể lưu response? | **Có**, nếu các điều kiện khác cho phép | **Không**, đối với response mang directive |
| Cache được dùng lại response mà không liên hệ origin? | **Không**, cần revalidation thành công | **Không**, vì response không được lưu |
| Tận dụng body đã lưu sau 304? | **Có thể**, khi validator và điều kiện hợp lệ | Không với response bị cấm lưu |
| Giảm payload qua revalidation? | Có thể dùng ETag/304 | Không tái dùng body bị cấm lưu |
| Round trip đến origin khi dùng lại? | Thường cần revalidation | Thường phải lấy lại response; có thể có các tầng không liên quan HTTP cache |
| Dữ liệu có thể tồn tại trong HTTP cache không? | **Có** | Không được lưu theo directive |
| Chặn logging, screenshot, application state? | **Không** | **Không** |
| Phù hợp cho dữ liệu rất nhạy cảm? | Thường **không đủ** nếu phải cấm lưu | Thường **phù hợp hơn**, nhưng cần bảo vệ bổ sung |
| Phù hợp cho dữ liệu đọc nhiều, ít đổi? | Có thể dùng nhưng tốn revalidation | Thường lãng phí lợi ích caching |
| Có phải cách “tắt cache hoàn toàn” giống nhau? | **Không** | Cấm HTTP cache lưu response hiện tại |

### 6.1. Quy tắc ra quyết định ngắn

Nếu câu hỏi là **“Cache có được giữ dữ liệu này hay không?”**, trả lời trước bằng **no-store/private/public** theo nhạy cảm và đối tượng chia sẻ.

Nếu câu hỏi là **“Cache có được dùng lại dữ liệu đã giữ mà không hỏi origin hay không?”**, trả lời bằng **no-cache**, **max-age**, **s-maxage**, **must-revalidate** và các quy tắc freshness tương ứng.

### 6.2. Một phản ví dụ phổ biến

Nhóm phát triển ghi:

~~~http
Cache-Control: no-cache
~~~

rồi tuyên bố với kiểm toán rằng “không có bản sao nào nằm trong cache browser”. Kết luận đó **sai**, vì no-cache không cấm store. Muốn ngăn HTTP cache lưu response hiện tại, cần no-store; đồng thời phải xem chính sách browser/app storage, log, download, export và quyền truy cập.

## 7. Request no-cache: yêu cầu xác minh trước khi dùng stored response

Client có thể gửi:

~~~http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Cache-Control: no-cache
~~~

Ý nghĩa: các cache trên đường đi **không được dùng stored response để thỏa request mà chưa xác minh thành công với origin**. Nếu stored response có ETag, cache có thể dùng conditional request. Nếu không có validator, có thể phải lấy lại full response.

### 7.1. Request no-cache không đổi response no-store

Nếu origin trả:

~~~http
Cache-Control: public, max-age=600
~~~

một response đó **vẫn có thể được lưu** theo policy của response, dù request cụ thể có no-cache buộc validate trước khi dùng bản cũ. Client no-cache **không tự ép origin trả no-store**.

### 7.2. Refresh trên browser và hard reload

Thao tác reload/hard reload có thể khiến browser gửi các request directives khác nhau tùy trình duyệt và chế độ; **không suy ra một hành vi cố định cho mọi browser**. Muốn kiểm chứng, xem **Network tab**, request headers thực tế và nguồn response (memory cache/disk cache/network/service worker/CDN).

### 7.3. Kết hợp với conditional GET

~~~http
GET /v1/catalog HTTP/1.1
Cache-Control: no-cache
If-None-Match: "catalog-v12"
~~~

Nếu origin có current validator khớp, có thể trả 304; còn dữ liệu mới thì trả 200. **No-cache** và **If-None-Match** giải quyết hai vấn đề liên quan nhưng khác nhau: directive điều khiển cache reuse, còn conditional header đưa validator cụ thể cho origin đánh giá.

## 8. Request no-store: không lưu request hoặc response tương ứng

Client có thể gửi:

~~~http
GET /v1/accounts/me HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Cache-Control: no-store
~~~

Với request no-store, HTTP cache **không được lưu bất kỳ phần nào của request và response tương ứng**. Đây là ràng buộc của request, không thay thế việc origin thiết lập response no-store đúng policy.

### 8.1. Request no-store không xóa cache cũ

Nếu một bản response cùng URI đã được lưu từ trước, request no-store không có nghĩa tự dọn mọi stored representations, cũng không tự có nghĩa những dữ liệu đã tồn tại ở browser bị xóa. Cần cơ chế invalidation/purge và data-retention riêng nếu mục tiêu là dọn bản cũ.

### 8.2. Request no-store không mặc nhiên buộc cache liên hệ origin

Theo semantics, request no-store tập trung vào **không lưu request/response**, không nên đồng nhất với request no-cache là **buộc revalidation trước reuse**. Nếu cần cả hai tính chất cho một request và hạ tầng hỗ trợ, có thể nêu hai directives với ý nghĩa riêng:

~~~http
Cache-Control: no-cache, no-store
~~~

Nhưng với một API kiểm soát được origin, **response policy mới là điều đặc biệt quan trọng** để bảo vệ dữ liệu từ phía server.

### 8.3. Không kỳ vọng client header bảo vệ được dữ liệu từ mọi người gọi

Một ứng dụng khác không gửi request no-store. Vì vậy không dựa vào client lựa chọn header để ngăn cache lưu dữ liệu nhạy cảm. Origin nên tự phát chính sách phù hợp như **Cache-Control: no-store** cho response chứa thông tin cần bảo vệ.

## 9. private và public: ai được phép lưu?

### 9.1. private không đồng nghĩa no-store

~~~http
Cache-Control: private, max-age=60
~~~

**Private** cho phép **private cache** (chẳng hạn cache browser thuộc user) lưu theo điều kiện khác, nhưng **shared cache** không được lưu. Trong 60 giây freshness, browser có thể reuse response mà không liên hệ origin.

Nếu cần browser lưu được nhưng lần nào cũng xác minh, có thể dùng:

~~~http
Cache-Control: private, no-cache
~~~

Nếu cần **không lưu cả private cache**, dùng:

~~~http
Cache-Control: no-store
~~~

### 9.2. public cho phép shared cache lưu

~~~http
Cache-Control: public, max-age=300
~~~

Đây là lựa chọn thường dùng cho nội dung **thực sự công khai, giống nhau với mọi caller**. Public cũng có tác dụng về khả năng cache shared đối với một số response vốn bị hạn chế lưu theo mặc định; vì thế **không gắn public tùy tiện cho dữ liệu phân quyền**.

### 9.3. Một response có Authorization cần thận trọng hơn

Ví dụ:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token-user-a>
~~~

Nếu response chứa dữ liệu của user/tenant, cách an toàn thường là:

~~~http
Cache-Control: private, no-cache
~~~

nếu **cho phép browser lưu** nhưng cần kiểm tra lại, hoặc:

~~~http
Cache-Control: no-store
~~~

nếu **không được lưu**.

Theo RFC 9111, **shared cache bị hạn chế dùng response cho request có Authorization** trừ khi có các response directives rõ ràng cho phép trong điều kiện chuẩn (như **public**, **s-maxage** hoặc **must-revalidate**). Không dùng những directives đó thiếu cân nhắc vì có thể vô tình cho phép shared caching dữ liệu riêng tư.

### 9.4. public không làm tài nguyên tự trở thành công khai

Một API vẫn phải xác thực/phân quyền khi cần, bất kể Cache-Control. Nếu response chứa **tenant A data** nhưng bị cache shared rồi phục vụ tenant B, đây là lỗi ranh giới dữ liệu nghiêm trọng; không biện minh bằng việc “đã có Authorization ở origin”. Shared cache có thể phục vụ trước khi origin được gọi.

## 10. max-age và freshness lifetime

Một response:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Date: Fri, 27 Nov 2026 10:00:00 GMT
ETag: "product-v7"

{"sku":"p01","price":100}
~~~

**max-age=120** cung cấp freshness lifetime tính bằng **giây**. Nếu cache thấy response còn fresh theo phép tính tuổi HTTP, có thể reuse mà không gọi origin, miễn request và các constraints khác cho phép.

### 10.1. max-age không phải TTL đảm bảo body sẽ bị xóa

Hết freshness lifetime **không có nghĩa cache phải xóa body ngay**. Cache có thể giữ stored response ở trạng thái stale và revalidate, hoặc loại bỏ theo eviction policy. Vì vậy **max-age=0 không phải no-store**.

### 10.2. max-age=0 không hẳn bằng no-cache

~~~http
Cache-Control: max-age=0
~~~

Nó đặt freshness lifetime bằng 0: response thường stale gần như ngay sau khi nhận và cần revalidation hoặc xử lý stale theo quy định trước reuse. Nhưng **no-cache** là directive rõ ràng bắt buộc xác minh thành công trước khi dùng stored response, **không chỉ điều chỉnh tuổi fresh**.

Trong một số edge cases về tuổi phản hồi/cấu hình, hai directive có thể dẫn đến khác biệt. Nếu yêu cầu bắt buộc revalidate, hãy viết **no-cache**, đừng dựa vào suy diễn từ max-age=0.

### 10.3. Default freshness và heuristic caching

Khi response thiếu explicit max-age/expires, HTTP caches đôi khi có thể tính **heuristic freshness** cho status/phương thức đủ điều kiện theo chuẩn. Không thể mặc định rằng **“không có Cache-Control thì chắc chắn không được cache”**.

Một số response như **200**, **301**, **404** có thể cacheable trong điều kiện cho phép, và heuristic caching có thể được áp dụng khi có cơ sở thích hợp. Với API cần behavior chính xác, nên phát Cache-Control rõ ràng thay vì phụ thuộc heuristic của các cache khác nhau.

### 10.4. URL có query string vẫn có thể cache

~~~http
GET /v1/products?category=books&page=2 HTTP/1.1
~~~

Query parameter không tự làm response “không thể cache” theo HTTP hiện đại. Cần chọn policy theo dữ liệu, auth, pagination và cache key. Không nên dùng mẹo thêm **?timestamp=random** làm chiến lược invalidation thay thế versioning/validator cho một hệ thống lớn, vì tạo vô số cache keys và làm giảm hit ratio.

## 11. s-maxage: freshness dành cho shared cache

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

- **Private caches** thường dùng **max-age=60**.
- **Shared caches** dùng **s-maxage=300** làm freshness lifetime theo quy tắc của directive.

**s-maxage** có thể override max-age/expires cho shared caches và có thêm tác động lên yêu cầu revalidation trong môi trường shared caching. Phải hiểu khi nào nó được phép áp dụng và có xung đột với no-store/private không.

### 11.1. Vì sao chia TTL cho browser và CDN?

Giả sử catalog sản phẩm cập nhật mỗi vài phút:

- Browser muốn xem dữ liệu tương đối mới: **60 giây**.
- CDN có thể chấp nhận **300 giây** để giảm tải origin.
- API có ETag để CDN revalidate sau khi stale.

Thiết kế này ưu tiên hiệu năng và giảm origin traffic nhưng phải đánh giá **mức độ stale cho phép**. Với giá thanh toán, tồn kho hoặc quyền user, 5 phút stale có thể không phù hợp.

### 11.2. Chưa chắc header có s-maxage là đủ an toàn

Nếu response được cá nhân hóa theo user, việc cho shared cache lưu chỉ vì s-maxage là rủi ro. Một cache key sai hoặc Authorization bị bỏ qua có thể gây leak. **Không dùng shared caching cho dữ liệu riêng tư trừ khi thiết kế phân vùng, auth và bảo mật đã được chứng minh.**

## 12. must-revalidate, proxy-revalidate và immutable

### 12.1. must-revalidate giới hạn phục vụ stale

~~~http
Cache-Control: public, max-age=60, must-revalidate
~~~

Khi response stale, cache **không được dùng lại nếu không xác minh thành công với origin** theo HTTP semantics. Điều này quan trọng khi dữ liệu sau hạn cũ không được chấp nhận ngay cả lúc mạng hoặc origin lỗi.

### 12.2. proxy-revalidate áp cho shared caches

~~~http
Cache-Control: public, max-age=60, proxy-revalidate
~~~

Directive này tập trung nghĩa vụ revalidate đối với **shared caches** khi response stale. Tuy nhiên, dùng **s-maxage** và những quy tắc khác có thể đã tạo ràng buộc tương ứng; đừng thêm nhiều directive không có lý do rồi khó hiểu chính sách thực tế.

### 12.3. immutable tối ưu tài nguyên không đổi theo URL

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Có thể phù hợp với asset mang version trong URL, ví dụ **/assets/app.7e3c9.js**, mà nội dung của chính URL đó không được thay. **Immutable** là extension được mô tả bởi RFC 8246, hướng cache tránh revalidation không cần thiết trong freshness lifetime.

**Không dùng immutable** cho **/v1/orders/ord_42** hay **/v1/prices/current** nếu nội dung có thể thay đổi tại cùng URI.

### 12.4. max-age dài khác hợp đồng bất biến

Nếu đặt max-age 1 năm cho một URI mà nội dung vẫn thay đổi, client có thể tiếp tục nhận bản cũ rất lâu. Có thể dùng hashed URLs/versioned immutable assets và deploy mới bằng URI mới, thay vì kỳ vọng purge tất cả cache ở mọi thiết bị.

## 13. ETag, If-None-Match và 304 Not Modified

### 13.1. ETag là validator, không phải chính sách lưu

~~~http
ETag: "catalog-v12"
~~~

Một ETag tự nó **không buộc response được store**, cũng không tự xác định freshness lifetime. Nó cung cấp một validator để origin đánh giá conditional requests.

### 13.2. Revalidation theo ETag

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant H as HTTP Cache
    participant O as Origin API
    C->>H: GET /v1/catalog
    H->>O: GET (chưa có bản lưu)
    O-->>H: 200, ETag "v12", Cache-Control: no-cache
    H-->>C: 200 + body
    C->>H: GET /v1/catalog lần nữa
    H->>O: GET + If-None-Match "v12"
    O-->>H: 304 Not Modified + metadata
    H-->>C: Body đã lưu sau revalidation
~~~

Tầng cache có thể xử lý/rewrite conditional requests theo chuẩn; sơ đồ thể hiện một luồng điển hình.

### 13.3. If-None-Match và weak comparison khi GET

Một client/cache có thể gửi:

~~~http
GET /v1/catalog HTTP/1.1
If-None-Match: "catalog-v12"
~~~

Với GET/HEAD, **If-None-Match** dùng **weak comparison** để xác định representation có thể xem là chưa thay đổi cho việc đọc/revalidation. Khác với **If-Match**, vốn sử dụng **strong comparison** để bảo vệ conditional writes.

### 13.4. 304 không có representation body

~~~http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 10:00:30 GMT
ETag: "catalog-v12"
Cache-Control: no-cache
Vary: Accept-Encoding
~~~

304 thông báo điều kiện đọc phù hợp; **không mang body representation mới**. Cache phải kết hợp metadata response với bản đã lưu theo quy tắc HTTP. Không lấy status **304** rồi coi body trống là “catalog rỗng”.

### 13.5. Client không có bản body đã lưu phải xử lý khác

Nếu một client tự gửi If-None-Match nhưng đã xóa dữ liệu cached body, nhận 304 sẽ không có nội dung để dựng representation. Client có thể cần gửi lại GET **không có condition** để nhận 200 full body.

### 13.6. Nếu ETag thay đổi, origin trả 200 mới

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "catalog-v13"
Content-Type: application/json

{"items":[{"sku":"p01","price":110}]}
~~~

Cache có thể thay stored representation/metadata và trả bản mới nếu policy cho phép. Không nên tự tiếp tục trả body v12 khi origin đã xác nhận v13.

## 14. Last-Modified và If-Modified-Since

Một API cũng có thể dùng validator thời gian:

~~~http
HTTP/1.1 200 OK
Last-Modified: Fri, 27 Nov 2026 10:00:00 GMT
Cache-Control: no-cache
Content-Type: application/json

{"sku":"p01","price":100}
~~~

Client/cache có thể revalidate:

~~~http
GET /v1/products/p01 HTTP/1.1
If-Modified-Since: Fri, 27 Nov 2026 10:00:00 GMT
~~~

Nếu thỏa điều kiện cho GET/HEAD, origin có thể trả 304. Nhưng timestamp HTTP thường có độ phân giải **giây**, nên **hai thay đổi trong một giây** có thể khó phân biệt. Đối với một representation đổi nhanh, **ETag** thường là validator phù hợp hơn.

### 14.1. Khi có cả ETag và Last-Modified

Nếu client có cả hai, conditional requests có thể bao gồm If-None-Match và If-Modified-Since. Theo HTTP semantics, **If-None-Match có precedence phù hợp** và origin không nên tự đánh giá ngược thứ tự để trả 304 sai.

### 14.2. Không nhầm đọc có điều kiện và ghi có điều kiện

- **If-None-Match** trên GET/HEAD + **304**: tối ưu đọc/revalidation.
- **If-Match** trên PATCH/PUT + **412**: bảo vệ ghi dựa trên phiên bản đã đọc.
- **Cache-Control: no-cache**: quy tắc reuse cached response, không tự bảo vệ lost update.
- **Cache-Control: no-store**: cấm lưu response, không tự ngăn concurrent writes.

Các cơ chế này có thể phối hợp nhưng **không thay thế nhau**.


## 15. Date, Age, Expires và cách biết response còn fresh

Một response có:

~~~http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=300
ETag: "p01-v7"
~~~

Khi một cache lưu response, nó cần xác định **current age** của response, không chỉ lấy **bây giờ trừ Date** một cách máy móc. RFC 9111 quy định phép tính tuổi có tính đến **Date**, **Age**, độ trễ giữa request-response và thời gian response đã nằm trong cache.

### 15.1. Age trong response

Một CDN có thể trả:

~~~http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 10:00:00 GMT
Age: 120
Cache-Control: public, max-age=300
ETag: "p01-v7"
~~~

**Age: 120** biểu thị tuổi ước tính tính bằng **giây** theo HTTP age calculation. Một cache downstream cần tiếp tục tính tuổi thay vì coi response mới nhận từ CDN là “0 giây tuổi”.

Trong ví dụ đơn giản không có các yếu tố bổ sung, response có freshness lifetime 300 giây và age khoảng 120 giây nên còn khoảng 180 giây freshness. Nhưng đó là **ước lượng minh họa**, không thay thế thuật toán chuẩn trong cache implementation.

### 15.2. Expires là cách cũ hơn để công bố thời điểm

~~~http
Expires: Fri, 27 Nov 2026 10:05:00 GMT
~~~

**Expires** chỉ mốc thời gian hết freshness. Theo quy tắc HTTP, directive **max-age** thích hợp có precedence hơn Expires khi cùng xuất hiện. Một số hệ thống vẫn phát cả hai để tương thích clients cũ, nhưng không nên để các giá trị mâu thuẫn khó hiểu.

### 15.3. Không tự suy giờ theo timezone của user

HTTP-date dùng GMT theo format chuẩn. **Cache-Control: max-age=300** là 300 giây, không phụ thuộc múi giờ của user. Bất kỳ app client nào dùng local wall-clock time sai có thể tính expiry sai; nên để HTTP cache đúng chuẩn xử lý Age/Date, và đồng bộ giờ hệ thống.

### 15.4. Phân biệt TTL cache với TTL nghiệp vụ

- **HTTP freshness TTL:** trong khoảng nào stored response được coi là fresh.
- **Session/token TTL:** access token/phiên còn hợp lệ bao lâu.
- **Business data TTL:** một thông tin tạm hoặc resource có hiệu lực nghiệp vụ tới khi nào.
- **Application cache TTL:** cache tự xây ở database/service/SDK, có quy tắc riêng.

Đặt HTTP max-age lớn hơn thời điểm credential hết hạn có thể làm data riêng tư stale hoặc được dùng ngoài luồng kiểm tra quyền nếu hệ thống sai thiết kế. Không suy rằng **Cache-Control** tự thay thế kiểm soát authentication.

## 16. Cache key và Vary: cùng URL chưa chắc cùng response

Một HTTP cache thường chọn stored response dựa trên URI và các chiều lựa chọn representation, bao gồm những request headers được mô tả bởi **Vary** và các quy tắc áp dụng của cache.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600
Vary: Accept-Language
Content-Type: application/json

{"message":"Xin chào"}
~~~

Nếu request khác:

~~~http
GET /v1/help HTTP/1.1
Accept-Language: en-US
~~~

thì cache cần xét **Accept-Language** khi quyết định có thể dùng response tiếng Việt hay không. Nếu không, người dùng có thể nhận sai ngôn ngữ, dù URL giống nhau.

### 16.1. Các chiều Vary thường gặp

| Header/đặc điểm request | Ví dụ | Rủi ro nếu cache key bỏ qua |
| --- | --- | --- |
| **Accept-Encoding** | gzip vs identity | Trả body mã hóa không tương thích |
| **Accept-Language** | vi vs en | Trả ngôn ngữ sai |
| **Accept** | application/json vs application/xml | Trả media type sai |
| **Các filter trong URI** | status=PAID vs CANCELLED | Gộp kết quả các truy vấn khác nhau |
| **Authorization/cookie** | Caller thuộc các quyền khác nhau | **Rò dữ liệu cross-user/cross-tenant** nếu shared cache sai |

Cần phân biệt hai nhóm: các **query parameters** đã là một phần target URI/cache key thông thường; còn **Vary** dùng để mô tả request header fields ảnh hưởng lựa chọn representation. Không đưa **status** dạng query parameter vào Vary một cách vô nghĩa.

### 16.2. Vary: * làm response không dùng lại để đáp ứng request khác từ cache

~~~http
Vary: *
~~~

Theo HTTP semantics, wildcard này khiến cache không thể xác định một request tiếp theo có khớp với stored representation để reuse. Nó có công dụng đặc biệt, nhưng **không thay thế no-store** nếu mục tiêu là cấm lưu body. Đừng dùng Vary: * như một biện pháp xóa dữ liệu.

### 16.3. Vary: Authorization/Cookie không tự bảo đảm an toàn tuyệt đối

Một shared cache có thể được cấu hình bỏ qua headers, cache key sai, hoặc plugin CDN không honor mọi lựa chọn Vary. Với dữ liệu nhạy cảm theo user/tenant, chính sách tốt hơn là **private** hoặc **no-store**, trừ khi đã chứng minh phương án shared caching có phân vùng và authorization đủ mạnh.

### 16.4. Canonicalization của URL có thể làm trùng hoặc tách sai keys

Các URI:

~~~text
/v1/products?category=books&page=2
/v1/products?page=2&category=books
~~~

có thể có cùng ngữ nghĩa ứng dụng, nhưng cache/CDN có thể xử lý khác nhau theo policy canonicalization. Ngược lại, **customerId=A** và **customerId=B** tuyệt đối không được bị chuẩn hóa thành cùng cache key khi kết quả khác nhau.

Quy tắc normalize cần hiểu duplicate parameters, case-sensitive IDs, percent encoding và thứ tự của các tham số có ý nghĩa; không cứ sort/lowercase mọi chuỗi rồi cho rằng an toàn.

## 17. Authorization, cookies và dữ liệu đa tenant: ranh giới cần bảo vệ

### 17.1. Dữ liệu cá nhân hóa nên mặc định thận trọng

Một response như:

~~~http
GET /v1/accounts/me HTTP/1.1
Authorization: Bearer <token-user-a>
~~~

có thể chứa thông tin tài khoản theo caller. Nếu origin trả:

~~~http
Cache-Control: public, max-age=600
~~~

mà shared cache cache key không phân biệt user, một caller B có thể nhận response của A. Đây là lỗi rò dữ liệu nghiêm trọng ngay cả khi backend API tự kiểm tra quyền đúng với request **thực sự đến origin**.

### 17.2. Shared cache và Authorization theo RFC 9111

RFC 9111 có quy tắc hạn chế shared cache tái sử dụng response cho request có **Authorization**, trừ khi response directives cụ thể cho phép. Các directives như **public**, **s-maxage** hoặc **must-revalidate** có thể thay đổi khả năng sử dụng response được xác thực trong shared cache theo các điều kiện chuẩn.

Hệ quả thiết kế:

- **Đừng gắn public hoặc s-maxage** cho response theo user một cách mặc định.
- **Đừng coi Authorization tự động là tuyệt đối không cache**, rồi bỏ qua kiểm thử cấu hình CDN.
- Với response nhạy cảm, phát **private** hoặc **no-store** theo mức lưu trữ chấp nhận được.
- Dùng **cache key partitioning** chỉ khi thiết kế được chứng minh, và đừng lưu raw token làm tên key không có bảo vệ.

### 17.3. Cookie không phải một lệnh cấm lưu chuẩn

Có **Set-Cookie** trong response hoặc **Cookie** trong request **không tự đặt ra một lệnh cấm HTTP caching tuyệt đối** trong mọi điều kiện. Cache implementation có thể có heuristic/policy riêng, nhưng không dựa vào đó làm ranh giới bảo mật.

Nếu response cá nhân hóa, dùng Cache-Control thích hợp và kiểm tra mọi tầng thực tế.

### 17.4. Private cache vẫn là nơi có thể chứa dữ liệu

**Cache-Control: private** cấm shared cache lưu response đầy đủ nhưng không cấm browser/private cache giữ nó. Trên thiết bị dùng chung, hoặc dữ liệu rất nhạy cảm, private có thể chưa đủ. **No-store** phù hợp hơn nếu policy cấm HTTP caching cả tại thiết bị.

### 17.5. Quyền bị thu hồi giữa hai lần đọc

Nếu một user mất quyền đọc ord_42 nhưng browser đang giữ một response fresh với **private, max-age=600**, browser có thể dùng lại body đã lưu trong freshness period mà không gọi origin. API không thể “thu hồi ngay” một cached body đã đến thiết bị chỉ bằng việc đổi quyền phía server.

Nếu yêu cầu quyền phải được kiểm tra ở mỗi lượt đọc qua HTTP, cân nhắc **private, no-cache** hoặc **no-store**. Tuy vậy, **đã nhìn thấy dữ liệu trước đó** vẫn không thể xóa khỏi trí nhớ, screenshot, local export hoặc logs chỉ bằng HTTP headers.

## 18. CDN, reverse proxy và header override

Một CDN có thể tuân Cache-Control từ origin hoặc có **edge caching rules** riêng. Một số môi trường dùng **Surrogate-Control**, **CDN-Cache-Control** hoặc các cấu hình vendor-specific để quản lý edge TTL khác client TTL.

### 18.1. Phân biệt chính sách public HTTP và cấu hình hạ tầng

Ví dụ policy được thiết kế rõ ràng:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Vary: Accept-Encoding
~~~

Ở đây shared cache được cho freshness dài hơn private cache. Nếu dùng vendor-specific directives, cần bảo đảm chúng **không vô tình override no-store/private cho dữ liệu nhạy cảm**.

### 18.2. Một CDN có thể bỏ qua không?

Theo chuẩn, cache tuân HTTP cần honor các directives áp dụng. Nhưng một cấu hình “force cache everything” hoặc custom reverse proxy có thể phá ranh giới đó. Bài học thực tế là **test end-to-end** với stack triển khai, không chỉ nhìn header tại application service rồi kết luận dữ liệu đã được bảo vệ.

### 18.3. Cache-Control: no-store không tự purge bản cũ ở edge

Giả sử trước đây origin trả:

~~~http
Cache-Control: public, max-age=86400
~~~

và CDN đã lưu một bản dữ liệu lỗi. Deploy mới đổi sang:

~~~http
Cache-Control: no-store
~~~

**Chỉ đổi header tại origin có thể chưa làm cache đang giữ bản cũ lập tức tìm đến origin để nhận header mới**. Cần purge/invalidate các cache entries cũ, đổi URL có version nếu phù hợp, hoặc chờ hết freshness theo quy tắc hạ tầng.

### 18.4. Header debugging theo từng tầng

Nếu có quyền trong môi trường thử nghiệm, quan sát:

~~~http
Age: 42
Via: 1.1 proxy.example.test
Cache-Control: public, max-age=300
ETag: "catalog-v12"
~~~

**Age** và **Via** có thể cung cấp manh mối về cache/proxy, nhưng không đủ để chứng minh mọi cache đã tuân thủ. Những header như **X-Cache: HIT** hoặc **CF-Cache-Status** là vendor-specific; chỉ diễn giải dựa trên hệ thống đang dùng, không coi chúng là phần bắt buộc của HTTP.

### 18.5. Chẩn đoán hai lớp browser và CDN

Nếu browser dùng bản đã lưu, request có thể **không tới CDN**. Nếu browser revalidate, request có thể tới CDN nhưng CDN vẫn phải tuân request no-cache và policy. Nên đo riêng:

- Browser memory/disk cache.
- Service Worker/app cache nếu được sử dụng.
- CDN/edge cache.
- Reverse proxy/gateway.
- Application-level cache/DB cache.

Không quy một hiện tượng “không có request tới origin” cho duy nhất browser hoặc CDN khi chưa có traces.

## 19. Mẫu chính sách Cache-Control theo loại endpoint

Các gợi ý dưới đây là **ví dụ cần kiểm tra theo dữ liệu thực và risk policy**, không phải cấu hình duy nhất đúng.

| Endpoint / loại nội dung | Header ví dụ | Lý do |
| --- | --- | --- |
| Asset có hash tên file | **public, max-age=31536000, immutable** | Nội dung của URI được đảm bảo không đổi |
| Danh mục sản phẩm công khai | **public, max-age=120, s-maxage=300** | Chấp nhận một khoảng stale có giới hạn để giảm origin load |
| Thông báo công khai cần kiểm tra thay đổi mỗi lần | **no-cache** + ETag | Có thể giữ body nhưng mỗi lượt reuse cần revalidate |
| Profile người dùng được phép lưu private | **private, no-cache** + ETag | Không shared cache; browser có thể lưu nhưng phải validate |
| Thông tin tài khoản cực kỳ nhạy cảm | **no-store** | Không cho HTTP cache lưu response |
| Response chứa access/refresh token | **no-store** | Hạn chế cache giữ credential |
| Kết quả tạo đơn có PII | **no-store** | Hạn chế lưu biểu diễn nhạy cảm |
| Trang danh sách riêng theo tenant | **private, no-cache** hoặc **no-store** | Tùy có cho cache private giữ body không |
| Endpoint trạng thái job cá nhân hóa | **private, no-cache** hoặc **no-store** | Tránh reuse sai quyền/state; phù hợp nhu cầu UI |
| Public documentation versioned | **public, max-age=600** hoặc lâu hơn | Giảm tải cho nội dung ít đổi |
| Error payload chứa chi tiết nhạy cảm | **no-store** | Không lưu lỗi có khả năng chứa thông tin đặc thù |

### 19.1. Ví dụ GET danh mục public

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=120, s-maxage=300
ETag: "catalog-v12"
Vary: Accept-Encoding

{"items":[{"sku":"p01","name":"Laptop Sleeve"}]}
~~~

Chỉ dùng public nếu response thật sự độc lập caller hoặc hạ tầng bảo đảm partitioning/chính sách phù hợp.

### 19.2. Ví dụ GET profile cho phép browser store nhưng buộc check lại

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "profile-42-v5"

{"displayName":"Minh","locale":"vi-VN"}
~~~

**Private cache có thể giữ** response; không phù hợp nếu policy nói “không được lưu profile trên thiết bị”.

### 19.3. Ví dụ GET giao dịch nhạy cảm

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"transactionId":"tx_42","amount":1500000,"currency":"VND"}
~~~

Lúc này tránh dùng ETag làm lý do để bảo toàn body trong HTTP cache. Tuy nhiên, server vẫn có thể cung cấp ETag cho **conditional write/OCC** nếu nghiệp vụ cần và đúng semantics; no-store không cấm việc cung cấp validator.

### 19.4. Ví dụ response chứa token

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 900
}
~~~

Với response thực sự chứa credential, **no-store** là biện pháp phù hợp nhưng vẫn cần TLS, bảo vệ secret tại client, kiểm soát logging và session lifecycle.

### 19.5. Lỗi API cũng cần chính sách

~~~http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Không đủ quyền truy cập",
  "status": 403
}
~~~

Không cache shared một lỗi authorization của user A để trả cho user B. Ngoài 403, một số status như **404** có thể cacheable theo điều kiện RFC; cần chọn chính sách có chủ đích nếu response tùy quyền.

## 20. POST, PUT, PATCH, DELETE và invalidation

### 20.1. Cache thường tối ưu GET/HEAD, không tự đồng bộ mọi nghiệp vụ

HTTP caching chủ yếu hỗ trợ reuse các response an toàn như GET/HEAD. Một số POST responses có thể cacheable trong điều kiện chuẩn và metadata phù hợp, nhưng **không nên mặc định mọi POST được hoặc không được cache** mà không xét semantics và policy.

Điều quan trọng hơn với API mutable là: khi có mutation, các cached representations liên quan phải được invalidated/revalidated đúng.

### 20.2. Khi update một item, list cache có thể vẫn stale

Giả sử:

~~~http
GET /v1/products?category=books HTTP/1.1
Cache-Control: public, max-age=300
~~~

Sau đó có:

~~~http
PATCH /v1/products/p01 HTTP/1.1
Content-Type: application/merge-patch+json

{"price":110}
~~~

Dù update trả 200, cache của URI **/v1/products?category=books** không nhất thiết biết danh sách đó bị ảnh hưởng. Cần:

- **Purge/invalidate** các keys liên quan trong CDN/app cache.
- TTL ngắn phù hợp nếu không thể invalidation chính xác.
- Versioned collection keys hoặc dữ liệu có watermark.
- Revalidation bằng ETag khi stale.
- Thiết kế publish event/update để xóa cache và xử lý race.

### 20.3. Invalidation HTTP cho unsafe methods có giới hạn

RFC 9111 quy định cache xử lý invalidation khi nhận response không lỗi cho các request unsafe methods theo các điều kiện nhất định, đặc biệt target URI. Nhưng **không có bảo đảm toàn bộ các query variants, danh sách, search indexes và caches ứng dụng liên quan đều bị xóa**. Các cache có thể nằm ở nhiều dịch vụ/hạ tầng, cần cơ chế domain invalidation riêng.

### 20.4. TTL ngắn không giải quyết mọi yêu cầu nhất quán

Nếu API thanh toán yêu cầu số dư ngay sau khi chuyển tiền phải phản ánh chính xác, việc cho stale 30 giây có thể không đáp ứng. Có thể cần đọc authoritative source, transaction/ledger consistency và response no-store, thay vì kỳ vọng cache refresh trong một TTL ngắn tự bảo đảm correctness.

### 20.5. Tương thích cache khi đổi schema

Khi API bổ sung field hoặc thay representation, một cached 200 cũ có thể còn tồn tại cho tới hết freshness lifetime. Cần version API, content negotiation, Vary, validator và TTL tương thích. Nếu thay đổi gây breaking semantics, không nên trông chờ deploy backend mới lập tức đổi mọi cached response ngoài Internet.

## 21. Phục vụ stale có kiểm soát: stale-while-revalidate và stale-if-error

Ngoài các directives cốt lõi của RFC 9111, **RFC 5861** định nghĩa hai response directives:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30
~~~

và:

~~~http
Cache-Control: public, max-age=60, stale-if-error=120
~~~

Chúng giúp tăng availability/latency trong những tình huống cụ thể, nếu cache hỗ trợ và policy không xung đột.

### 21.1. stale-while-revalidate

Sau khi hết 60 giây fresh, cache có thể **phục vụ stale trong thêm 30 giây** theo extension while revalidation diễn ra. Điều này làm giảm độ trễ cho người dùng nhưng có nghĩa dữ liệu có thể cũ hơn max-age một khoảng được công bố.

### 21.2. stale-if-error

Nếu origin gặp lỗi phù hợp, cache có thể phục vụ bản stale trong khoảng stale-if-error cho phép thay vì trả lỗi ngay. Điều này có thể tốt cho catalog công khai, nhưng nguy hiểm cho quyền truy cập, số dư, tồn kho không cho stale hoặc các response chứa secret.

### 21.3. Không dùng để “vượt” no-store hoặc bảo đảm strong consistency

**No-store** cấm lưu HTTP response; các stale extensions không làm bản response nhạy cảm tự nhiên được phép cache. **No-cache/must-revalidate** có quy tắc bắt buộc xác minh/không phục vụ stale nên không nên kết hợp stale directives theo cách tạo chính sách mâu thuẫn hoặc kỳ vọng không phù hợp RFC.

### 21.4. Lỗi của origin không phải lý do luôn phục vụ stale

Nếu origin trả **401/403** vì quyền đã thay đổi, không tự thay bằng body stale như thể caller vẫn còn quyền. Với shared caches, phải bảo đảm việc phục vụ stale không vượt authorization boundary. Cần phân biệt **5xx/transient failure** với thay đổi quyền hoặc resource deletion, cũng như policy không tiết lộ dữ liệu.

### 21.5. Stale và khả năng kiểm chứng

Test cần phân biệt:

- Response còn fresh.
- Vừa stale nhưng origin khỏe.
- Vừa stale nhưng origin lỗi.
- Quá stale window.
- Response có no-cache/must-revalidate/no-store.
- Request có Cache-Control: no-cache.
- Client/tenant khác nhau.

Không chỉ đo “có trả 200 không”: còn phải biết **body là phiên bản nào, Age bao nhiêu và có được phép trả trong trạng thái đó không**.

## 22. Cache khi dependency lỗi: độ tin cậy khác tính đúng đắn

Một hệ thống đọc danh mục public có thể ưu tiên availability bằng stale-if-error. Một hệ thống đọc quyền truy cập hoặc số dư có thể ưu tiên correctness và từ chối khi không xác minh được.

### 22.1. Ba mức nhu cầu thường gặp

| Loại dữ liệu | Tính đúng đắn cần ưu tiên | Lựa chọn thường phù hợp |
| --- | --- | --- |
| Asset versioned bất biến | Không đổi tại URI | TTL dài và immutable |
| Catalog public | Chấp nhận stale ngắn | max-age, s-maxage, có thể stale-if-error |
| Auth/account-sensitive | Đúng quyền và không lưu | private/no-cache hoặc no-store tùy policy |
| Quota/balance tức thời | Không dùng stale để quyết định nghiệp vụ | Đọc authoritative/validation, thường no-store |
| Dashboard analytics gần real-time | Có thể chấp nhận độ trễ được công bố | max-age ngắn/ETag và timestamp nguồn |
| Export tài chính | Yêu cầu snapshot có thẩm quyền | Async export/ledger consistency, cache policy riêng |

### 22.2. Không nhầm lỗi cache với lỗi ứng dụng

Client có thể thấy 200 do cache HIT dù origin đang 503. Điều này có thể là behavior mong muốn với catalog public; nhưng với API cần hiển thị trạng thái xử lý theo thời gian thực, cần chính sách riêng và telemetry để biết origin có khỏe không.

### 22.3. Thông báo “dữ liệu cập nhật lúc nào” cho client

Nếu sản phẩm cho phép stale, có thể cung cấp trường nghiệp vụ như **dataAsOf** hoặc **lastUpdatedAt** bên cạnh headers để client hiển thị thông tin. Nhưng giá trị này phải có nghĩa rõ ràng: thời điểm dữ liệu được tính, không phải mặc định bằng Date của HTTP response hoặc thời điểm client nhận.

Ví dụ:

~~~json
{
  "dataAsOf": "2026-11-27T09:55:00Z",
  "items": [
    {"sku":"p01","available":true}
  ]
}
~~~

### 22.4. Không dùng stale để lách bảo mật

Một bản response chứa entitlement/user profile không được xem như một “quyền truy cập còn hiệu lực” chỉ vì cache vẫn còn body. Authorization cần được quyết định ở lớp có thẩm quyền, phù hợp token lifecycle và policy.

## 23. Bảo mật caching: no-store quan trọng nhưng chưa đủ

### 23.1. HTTP caching không thay TLS và quyền truy cập

Bất kể Cache-Control, cần TLS để bảo vệ dữ liệu truyền, xác thực caller, kiểm tra tenant/resource ownership và giới hạn thông tin trả về. **no-store không thể sửa lỗi BOLA/IDOR** nếu API tự trả dữ liệu của tenant khác.

### 23.2. Cấm cache lưu không đồng nghĩa cấm log

Một reverse proxy có thể được cấu hình log **full response body** hoặc **full request URL**. Cache-Control không tự quản lý access logs, APM traces, screenshots, crash dumps hoặc database backups.

Nếu response chứa credential/PII, cần:

- Redact Authorization/Cookie/Set-Cookie và body nhạy cảm.
- Giảm quyền truy cập log/trace.
- Đặt retention và audit.
- Không dùng token raw làm cache key/metric label.
- Rà soát response của gateway và lỗi fallback, không chỉ success 200.

### 23.3. Cache poisoning và query normalization

Một caller có thể khai thác cache key không bao gồm header hoặc parameter ảnh hưởng response để **đầu độc cached representation**. Ví dụ host header, origin header, locale, content negotiation hoặc tenant routing nếu cache key/vary bị cấu hình sai.

Không cache shared response phụ thuộc một header không tin cậy mà cache không phân biệt; kiểm soát host/header canonicalization, chỉ trust forwarding headers từ proxy đáng tin, và phân vùng cache theo chính sách.

### 23.4. Cache deception qua đường dẫn

Một cấu hình CDN “mọi URL kết thúc bằng .css thì cache public” có thể bị khai thác nếu app trả dữ liệu user-specific cho URI được rewrite thành đường dẫn có hậu tố giả. Cần phân biệt caching bằng **metadata response thực sự**, route/resource policy và cấu hình CDN an toàn, không chỉ regex đường dẫn.

### 23.5. Cache side channels

Một hệ thống có thể làm lộ thông tin qua cache hit/miss timing, sự khác nhau giữa 200/304/404, hoặc ETag chứa metadata dễ đoán. Cân nhắc dữ liệu nhạy cảm và threat model; không đưa sequence toàn cục/user ID nội bộ vào validator theo cách tạo kênh dò tìm không cần thiết.

### 23.6. Xử lý thay đổi chính sách từ public sang private

Nếu endpoint trước đây public nhưng nay trở thành private, việc deploy header mới chưa đủ để **xóa bản cũ ở CDN**. Phải có kế hoạch purge/invalidation, đổi URL/resource version nếu hợp lý, kiểm tra propagation và xem xét rủi ro dữ liệu đã từng được công bố.

## 24. Đo hiệu năng caching thay vì chọn TTL theo cảm tính

### 24.1. Những số đo thiết yếu

| Metric | Ý nghĩa |
| --- | --- |
| **Cache hit ratio** | Tỷ lệ requests được phục vụ từ cache |
| **Byte hit ratio** | Tỷ lệ dữ liệu truyền được phục vụ từ cache |
| **Revalidation rate** | Tỷ lệ conditional requests đến tầng tiếp theo/origin |
| **304/200 conditional outcomes** | Tỷ lệ validator còn hợp lệ vs representation thay đổi |
| **Origin RPS** | Số request thực chạm origin |
| **Origin egress bytes** | Băng thông từ origin |
| **p50/p95/p99 latency** | Phân bố độ trễ người gọi |
| **Cache storage footprint** | Dung lượng/bộ nhớ cache |
| **Eviction rate** | Mức độ cache bị đẩy khỏi storage |
| **Stale served count** | Số lần dùng stale theo policy |
| **Auth/cache segmentation failures** | Rủi ro dữ liệu của caller khác bị dùng nhầm |
| **Invalidation lag** | Thời gian từ mutation tới cache không còn bản cũ |
| **CDN/backend error rate** | Mức phụ thuộc và khả năng chịu lỗi |

### 24.2. Tác động điển hình của ba chính sách

- **no-store:** cache hit cho response đó bị loại khỏi HTTP caching; tăng origin traffic nếu trước đây response được dùng lại.
- **no-cache + ETag:** giảm body bytes với nhiều 304, nhưng vẫn có network revalidation requests.
- **max-age=300:** giảm cả request chạm origin và body bytes khi cache HIT còn fresh, nhưng có cửa sổ dữ liệu stale được chấp nhận.

Cần đo số lượng caller, độ lớn response và tần suất dữ liệu đổi. Một body 1 MB hầu như không đổi có thể hưởng lợi lớn từ 304; một body 200 byte cũng không đổi có thể hưởng lợi chủ yếu từ max-age vì tránh round trips.

### 24.3. Tỷ lệ hit cao không tự nghĩa hệ thống đúng

Cache hit ratio 99% có thể rất tốt cho catalog tĩnh nhưng cực kỳ nguy hiểm nếu là dữ liệu số dư theo user và cache key sai. **Correctness, privacy và authorization là điều kiện tiền đề**, hiệu năng là mục tiêu tiếp theo.

### 24.4. Chọn TTL dựa trên yêu cầu staleness

Nếu giá sản phẩm được phép trễ tối đa 60 giây, không đặt shared max-age=1800 mà không có cơ chế invalidation đủ mạnh. Nếu URL hashed immutable, TTL một năm có thể hợp lý. Các ngưỡng phải có nguồn từ SLO và hành vi nghiệp vụ, không sao chép nguyên cấu hình của dịch vụ khác.

## 25. Chính sách đa tầng: chọn đúng cache tại đúng vị trí

### 25.1. Một URI có thể đi qua nhiều cache với TTL khác nhau

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant CDN as Shared CDN
    participant API as Origin API
    U->>CDN: GET /v1/catalog
    CDN->>API: Cache MISS, GET
    API-->>CDN: 200 + public, max-age=60, s-maxage=300
    CDN-->>U: 200 + body
    Note over U: Browser có thể dùng fresh trong 60s
    Note over CDN: CDN có thể dùng fresh trong 300s
    U->>CDN: GET sau khi browser stale
    CDN-->>U: CDN HIT khi còn fresh theo shared policy
    Note over CDN: Không nhất thiết gọi origin mỗi lần browser hỏi
~~~

Phải nêu rõ **freshness tại mỗi tầng** và phép tính **Age**. Response của CDN đã có tuổi, browser không được xem mỗi lần nhận từ CDN là một bản từ origin mới hoàn toàn.

### 25.2. Cache ở ứng dụng khác HTTP caching

Ngoài HTTP caches, một service có thể dùng:

~~~text
GET /v1/catalog
  -> Redis application cache
  -> database
~~~

Redis này **không tự tuân Cache-Control từ HTTP** nếu app không triển khai chính sách tương ứng. Một response **Cache-Control: no-store** gửi cho client có thể vẫn được tính từ dữ liệu đã lưu trong **application cache**, vì đó là hai tầng cache khác nhau. Nếu app cache chứa PII hoặc quyền truy cập, cần chính sách lưu trữ và invalidation riêng.

### 25.3. Chọn một nguồn cấu hình có thẩm quyền

Nếu service trả no-store nhưng CDN rule lại ép cache public 10 phút, hệ thống có **xung đột nghiêm trọng**. Nên có một catalog policy per route/representation, ánh xạ nhất quán tới gateway/CDN và application, với tests để phát hiện override.

### 25.4. Phân loại theo đối tượng sử dụng

| Loại caller | Cache phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Browser đọc public catalog | Browser + CDN | TTL, ETag, Vary, freshness |
| Mobile app đọc public content | SDK/local cache + CDN | App cache behavior không hoàn toàn do HTTP quyết định |
| Backend-to-backend đọc public metadata | Shared/internal HTTP cache | Trust boundary và invalidation |
| Browser đọc profile | Private browser cache hoặc không lưu | Policy có cho thiết bị lưu PII không? |
| Service đọc account balance | Thường bỏ HTTP caching hoặc kiểm tra fresh nghiêm ngặt | Consistency và thông tin nhạy cảm |
| Anonymous API traffic | CDN/edge khi response public | Không dùng nhầm URL auth-specific |

## 26. OpenAPI 3.1 mô tả hợp đồng cache ở các endpoint

Một đoạn mô tả rút gọn:

~~~yaml
openapi: 3.1.0
info:
  title: Integration API Cache Policy
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Catalog:
      type: object
      required: [items]
      properties:
        items:
          type: array
          items:
            type: object
            properties:
              sku:
                type: string
              name:
                type: string
    Account:
      type: object
      required: [accountId, availableBalance]
      properties:
        accountId:
          type: string
        availableBalance:
          type: integer
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
paths:
  /v1/catalog:
    get:
      summary: Danh mục công khai, cho phép shared caching
      x-example-cache-policy: public, max-age=60, s-maxage=300
      parameters:
        - in: header
          name: If-None-Match
          description: ETag đã nhận khi cần revalidation
          schema:
            type: string
      responses:
        '200':
          description: Danh mục hiện tại
          headers:
            Cache-Control:
              description: >
                Ví dụ public, max-age=60, s-maxage=300.
                Thời hạn cụ thể là chính sách của dịch vụ.
              schema:
                type: string
            ETag:
              description: Validator của selected representation
              schema:
                type: string
            Vary:
              description: Các request headers ảnh hưởng representation
              schema:
                type: string
            Age:
              description: Tuổi response do cache trung gian cung cấp khi có
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Catalog'
        '304':
          description: Validator khớp, không có representation body
          headers:
            ETag:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
        '503':
          description: Origin không sẵn sàng và không có fallback phù hợp
  /v1/accounts/me:
    get:
      summary: Dữ liệu tài khoản được bảo vệ
      security:
        - bearerAuth: []
      x-example-cache-policy: no-store
      responses:
        '200':
          description: Dữ liệu tài khoản của caller hợp lệ
          headers:
            Cache-Control:
              description: Cache-Control phải gồm no-store
              schema:
                type: string
              example: no-store
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Account'
        '401':
          description: Cần xác thực
        '403':
          description: Không đủ quyền
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
~~~

### 26.1. OpenAPI có thể công bố điều gì?

- Endpoint nào là **public cacheable**, endpoint nào **private/no-store**.
- **Cache-Control**, **ETag**, **Vary**, **Age** và status **304** nếu API hỗ trợ.
- Tham số conditional GET như **If-None-Match**.
- Quy tắc data freshness theo gói, route hoặc representation trong phần description.
- Security requirements để client biết endpoint có xác thực.

### 26.2. Những gì OpenAPI không tự bảo đảm

- CDN honor no-store/private.
- Shared cache không lẫn body giữa tenants.
- ETag khớp với selected representation thật.
- Origin không gửi 304 sai khi body đã đổi.
- Cache keys phân biệt Vary/Accept-Encoding/Authorization phù hợp.
- Cập nhật database invalidates mọi collection cache có liên quan.
- Application cache không lưu dữ liệu nhạy cảm trái policy.
- Client hiểu RateLimit/Retry-After và stale response đúng cách trong outages.

**x-example-cache-policy** là một OpenAPI extension minh họa, không phải field chuẩn bắt buộc của OAS. Muốn triển khai thực tế có thể dùng contract tests và cấu hình gateway/CDN đồng bộ, không chỉ một đoạn tài liệu.

## 27. Thực hành với curl: kiểm tra header và revalidation

Địa chỉ **api.example.test** là ví dụ. Thực hành trên staging/lab được phép, không dùng credential thật trong tài liệu hoặc logs.

### 27.1. Lấy response headers bằng GET

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/catalog'
~~~

Dùng **-D -** để in headers và **-o /dev/null** để bỏ body. Đây vẫn là **GET** chứ không phải HEAD, giúp kiểm tra chính sách đúng với GET route.

### 27.2. Gửi conditional GET thủ công

Giả sử đã nhận:

~~~http
ETag: "catalog-v12"
Cache-Control: no-cache
~~~

Gửi:

~~~bash
curl -i \
  -H 'If-None-Match: "catalog-v12"' \
  'https://api.example.test/v1/catalog'
~~~

Nếu current selected representation khớp, response có thể là **304 Not Modified**. Nếu đã thay đổi, response có thể là **200 OK** với body mới.

**Lưu ý quan trọng:** Curl thông thường **không tự có một HTTP response cache persistent như browser** để lưu body và phục vụ lại. Gửi If-None-Match thủ công chỉ kiểm chứng behavior của origin/intermediary khi nhận conditional GET; nhận 304 không làm curl tự tái tạo body trước đó.

### 27.3. Ép revalidation từ request

~~~bash
curl -i \
  -H 'Cache-Control: no-cache' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/catalog'
~~~

Điều này yêu cầu cache trên đường đi không dùng stored response nếu chưa validate thành công. Nó không buộc origin thay response policy thành no-store.

### 27.4. Kiểm tra request no-store riêng

~~~bash
curl -i \
  -H 'Cache-Control: no-store' \
  'https://api.example.test/v1/catalog'
~~~

Theo HTTP caching semantics, cache không được lưu request/response tương ứng. Nhưng đừng suy ra từ một request curl rằng mọi cache đã xóa các entries cũ.

### 27.5. Quan sát Age qua hai lượt đọc

~~~bash
curl -sS -D - -o /dev/null 'https://api.example.test/v1/catalog'
curl -sS -D - -o /dev/null 'https://api.example.test/v1/catalog'
~~~

Nếu có CDN, so sánh **Date**, **Age**, **Cache-Control**, **ETag** và các header HIT/MISS vendor-specific. **Age** có thể bằng nhau khi hai request cách nhau rất ngắn hoặc một số tầng không công bố; không khẳng định cache không tồn tại chỉ vì không thấy Age.

### 27.6. Kiểm tra dữ liệu riêng tư

Với endpoint cần Authorization, dùng tài khoản thử nghiệm và cơ chế cung cấp token an toàn. Test chính sách nên bao gồm hai callers/tenants được phép thử, xác minh:

- Response cá nhân hóa không bị shared cache reuse sang caller khác.
- Response có **private** hoặc **no-store** theo hợp đồng.
- Khi no-cache, private browser/client cache không dùng lại mà không revalidate.
- Chữ ký/ETag/authorization của user A không làm B nhận dữ liệu của A.

**Không đưa raw bearer token vào command history, logs hoặc báo cáo kiểm thử.**

### 27.7. Không đánh đồng DevTools “from memory cache” với policy từ origin

Một trình duyệt có thể lưu response trong cache; một Service Worker cũng có thể intercept; CDN có thể HIT. Quan sát **Network details**, **request headers**, **response headers**, nguồn cache và origin traces để phân loại. Tránh dựa vào một dòng “200 OK” duy nhất.

## 28. Ma trận 60 tình huống kiểm thử caching

Bộ test nên thực hiện ở **nhiều tầng**: origin, gateway/CDN, browser (hoặc client cache chuẩn), và nghiệp vụ có authentication. Không chỉ nhìn một header đã xuất hiện trong unit test.

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Response no-cache lần đầu | Có thể store nếu những điều kiện khác cho phép |
| 2 | Response no-cache lần hai khi ETag chưa đổi | Cache revalidate trước reuse, có thể nhận 304 |
| 3 | Response no-cache khi ETag đã đổi | Origin trả dữ liệu mới, cache không dùng body cũ |
| 4 | Response no-cache nhưng không có validator | Cache liên hệ origin và có thể nhận 200 full body |
| 5 | Response no-cache, origin unreachable | Không tùy tiện phục vụ stored response chưa validate |
| 6 | Response no-store lần đầu | HTTP cache không lưu response |
| 7 | Response no-store lần sau | Không reuse body bị cấm lưu |
| 8 | Response no-store với ETag | Validator không tự cho phép HTTP cache lưu |
| 9 | Response no-store có token trong body | Không stored body; logging vẫn được rà soát |
| 10 | Origin đổi từ public sang no-store | Có purge/invalidate bản cache cũ |
| 11 | Request no-cache khi stored response còn fresh | Vẫn phải revalidate trước reuse |
| 12 | Request no-cache với stored response stale | Revalidation/response theo policy |
| 13 | Request no-store với response public | Không store request/response cụ thể |
| 14 | Request no-store khi cache đã giữ bản cũ | Không coi directive là purge bản cũ |
| 15 | Request vừa no-cache vừa no-store | Bảo đảm đúng hai nghĩa khác nhau |
| 16 | Response private, max-age=60 tại browser | Private cache có thể lưu và reuse khi fresh |
| 17 | Response private qua shared CDN | Shared cache không lưu |
| 18 | Response private, no-cache | Private cache có thể lưu nhưng phải validate |
| 19 | Response public không phụ thuộc caller | Shared cache phục vụ đúng giữa nhiều requests |
| 20 | Response public chứa dữ liệu user theo auth | Security test phát hiện policy rò dữ liệu |
| 21 | Request có Authorization nhưng origin thiếu directives | Shared cache tuân hạn chế RFC 9111 |
| 22 | Request Authorization, origin trả public | Chỉ cache nếu dữ liệu thực sự an toàn công khai |
| 23 | Request có Cookie + body user-specific | Cache policy không dựa vào giả định cookie tự chặn lưu |
| 24 | User A và B cùng URI private | B không nhận body của A |
| 25 | Hai tenants cùng URI với query khác | Cache key không bị gộp |
| 26 | Vary: Accept-Language, vi và en | Hai representation không bị lẫn |
| 27 | Vary: Accept-Encoding, gzip và identity | Content coding đúng |
| 28 | Vary: Accept, JSON và XML | Media type đúng |
| 29 | Vary: * | Không reuse từ stored response cho subsequent request |
| 30 | Query parameters đảo thứ tự | Canonicalization theo policy, không gộp sai nghĩa |
| 31 | Duplicate query params có semantics đặc biệt | Cache key phản ánh ý nghĩa query |
| 32 | Response public, max-age=300 | Reuse khi fresh nếu điều kiện khác cho phép |
| 33 | Response max-age=0 | Không tự coi là no-store |
| 34 | Response no-cache vs max-age=0 | Test khác biệt semantics và revalidation |
| 35 | Shared response với s-maxage khác max-age | TTL áp cho đúng loại cache |
| 36 | must-revalidate khi stale, origin lỗi | Không phục vụ stale trái policy |
| 37 | proxy-revalidate tại shared cache | Revalidation khi stale theo directive |
| 38 | URL content-hashed với immutable | TTL dài phù hợp; đổi nội dung dùng URL mới |
| 39 | URL mutable nhưng đặt immutable | Regression test phát hiện stale lâu |
| 40 | Age tăng khi đi qua shared cache | Freshness calculation tính tuổi đúng |
| 41 | Date/Expires và max-age cùng hiện diện | Precedence và time calculation đúng |
| 42 | ETag revalidation If-None-Match khớp | 304 không có body |
| 43 | ETag thay đổi | 200 body mới, validator mới |
| 44 | Weak ETag trong If-None-Match GET | So sánh yếu đúng semantics |
| 45 | 304 có Cache-Control/ETag/Vary phù hợp | Cache cập nhật metadata đúng |
| 46 | Client có 304 nhưng không lưu cached body | Client fallback GET full body |
| 47 | Last-Modified cùng giây khi nội dung đổi | Không dùng timestamp sai làm fresh evidence |
| 48 | PATCH item sau đó GET list | Invalidation/TTL không để stale quá SLO |
| 49 | PUT/POST/DELETE sau mutation | HTTP invalidation và app cache invalidation đúng |
| 50 | CDN rule ép public trên response no-store | Test cấu hình phát hiện và chặn |
| 51 | stale-while-revalidate trong window | Chỉ phục vụ stale nếu policy cho phép |
| 52 | stale-if-error khi origin 503 | Dữ liệu public có thể fallback theo policy |
| 53 | Origin trả 401/403 sau thu hồi quyền | Không phát lại body private stale cho caller |
| 54 | Response 404 theo quyền user A | Không cache shared để ảnh hưởng user B |
| 55 | Logging/tracing khi nhận no-store | Không có token/PII rò qua logs |
| 56 | Browser DevTools và CDN headers | Phân biệt browser HIT/CDN HIT/origin |
| 57 | High traffic trên catalog public | Đo cache hit ratio/origin egress/p95 |
| 58 | Shared cache key có path giả dạng asset | Chống cache deception/poisoning |
| 59 | Cache storage đầy/eviction | Cache miss fallback đúng, không tự trả dữ liệu sai |
| 60 | Thay Cache-Control policy qua deploy | Purge/versioning/migration có kế hoạch |

**Lưu ý:** Bảng có **60 tình huống** để phủ các góc cạnh của caching. Dữ liệu thử nghiệm nên ở staging, có ít nhất hai principals/tenants được cấp phép thử; không dùng dữ liệu nhạy cảm production để chứng minh leak.

### 28.1. Test đối chiếu origin và CDN

Một kiểm thử có thể:

~~~text
Given:
  origin trả catalog version v7
  shared cache được cấu hình public max-age=60

When:
  client GET lần 1
  client GET lần 2 trong freshness window

Expect:
  response body v7 ở cả hai lần
  request lần 2 có thể là CDN HIT
  origin RPS giảm so với mọi request đều MISS

When:
  origin đổi sang v8 và TTL hết hoặc cache bị invalidate

Expect:
  client không nhận v7 vượt giới hạn staleness đã công bố
  ETag/response headers tương ứng v8
~~~

**Không test chỉ “body đúng lúc bắt đầu”**. Hãy kiểm tra sau mutation, sau TTL, lúc origin lỗi, và với nhiều callers.

### 28.2. Test dữ liệu riêng tư

~~~text
Given:
  tenant A và tenant B cùng dùng GET /v1/accounts/me
  response phải no-store

When:
  A đọc account A
  B đọc account B qua cùng CDN/proxy

Expect:
  B không thấy account A
  shared cache không lưu body của A hoặc B
  browser cache theo policy không giữ response
  error/response/log không chứa token raw
~~~

Nếu chính sách chỉ là **private, no-cache**, điều kiện “browser không giữ response” **không còn đúng**; phải kiểm tra **được phép store private nhưng reuse cần validate**. Đây chính là khác biệt cốt lõi giữa no-cache và no-store.

### 28.3. Test fault injection

- Origin latency cao hoặc trả 503.
- CDN cache storage evicted hoặc mất kết nối origin.
- Request no-cache khi cache có bản fresh.
- Quyền bị thu hồi giữa hai lượt đọc.
- Service Worker trả dữ liệu từ app-controlled storage.
- Cache-Control bị gateway rewrite hoặc mất header ở 304.
- ETag thay đổi nhưng Last-Modified vẫn cùng một giây.
- Schema phiên bản mới nhưng bản cũ còn cache.
- Nhiều POP/regions có invalidation propagation delay.

Test cần quan sát **body, headers, cache state khi có thể, origin tracing, data correctness và privacy**, không chỉ HTTP status.

## 29. Bài tập tình huống: chính sách no-cache bị hiểu nhầm thành cấm lưu

**Bối cảnh:** Một API doanh nghiệp có ba endpoint:

1. **GET /v1/catalog**: danh mục hàng hóa công khai, thay đổi mỗi 30 phút.
2. **GET /v1/accounts/me**: tài khoản cá nhân, gồm số dư và địa chỉ liên lạc.
3. **GET /v1/orders**: danh sách đơn theo tenant đã xác thực.

Team dùng chung:

~~~http
Cache-Control: no-cache
~~~

cho cả ba vì quan niệm no-cache “tắt caching”. Sau đó xảy ra ba hiện tượng:

- Catalog tạo rất nhiều conditional GET, CDN không giảm origin requests như kỳ vọng.
- Một lần kiểm tra phát hiện browser vẫn có thể giữ response account trong HTTP cache.
- Cấu hình CDN “cache mọi GET trong 5 phút” làm dữ liệu orders của tenant A có nguy cơ bị tái sử dụng sai nếu cache key không phản ánh authorization.

### 29.1. Phân tích nguyên nhân

| Hiện tượng | Nguyên nhân | Quy tắc đúng |
| --- | --- | --- |
| Catalog revalidate nhiều | no-cache buộc xác minh trước reuse | Dùng explicit freshness như public, max-age và s-maxage |
| Account vẫn có thể nằm trong private cache | no-cache không cấm store | Nếu chính sách không cho lưu: **no-store** |
| Orders có rủi ro cross-tenant | Shared caching/data partitioning/CDN override sai | **private/no-store**, không dùng shared cache thiếu bảo đảm |
| Team tưởng 304 = dữ liệu rỗng | Client nhầm conditional response | 304 không body; cache dùng stored representation sau validate |
| Thay header origin mà CDN vẫn phục vụ body cũ | Old cache entry vẫn còn fresh | Purge/invalidate/URL versioning |

### 29.2. Thiết kế lại chính sách theo rủi ro

**Catalog công khai:**

~~~http
Cache-Control: public, max-age=120, s-maxage=300
ETag: "catalog-v12"
Vary: Accept-Encoding
~~~

Đánh đổi: cho browser fresh 2 phút, shared cache fresh 5 phút. Nếu catalog thật sự chỉ đổi mỗi 30 phút và hệ thống có invalidation đáng tin, có thể đặt TTL dài hơn; đây là con số thiết kế, không phải chuẩn bắt buộc.

**Account chứa dữ liệu nhạy cảm:**

~~~http
Cache-Control: no-store
Content-Type: application/json
~~~

Không cho HTTP cache lưu; đồng thời bảo vệ TLS, auth, secret, logs, app state, exports.

**Orders theo tenant:**

~~~http
Cache-Control: private, no-cache
ETag: "orders-tenant-a-page-v7"
~~~

Chỉ dùng ví dụ này **nếu private cache được phép lưu body của trang orders**, và origin đảm bảo validator/cache partitioning đúng. Nếu quy định cấm lưu danh sách đơn ở thiết bị, thay bằng **no-store**. Không dùng ETag nội dung chứa tenant nhạy cảm nếu policy không cho lộ; chuỗi ETag chỉ minh họa.

### 29.3. Cần làm gì với bản đã cached trước đó?

Thay đổi header tại origin **không tự thu hồi mọi bản sao đã lưu**. Kế hoạch có thể gồm:

1. Tắt rule force-cache sai tại CDN/gateway.
2. Purge các cache keys/paths liên quan.
3. Deploy policy mới ở origin và edge, kiểm tra nhiều POP/regions.
4. Kiểm tra hai tenants với cùng URI/headers theo test được phép.
5. Đánh giá dữ liệu nào đã có thể bị lộ, thực hiện incident response/audit theo chính sách tổ chức.
6. Điều chỉnh logging, monitoring và regression tests để ngăn tái diễn.

Không tuyên bố **“đã xong”** chỉ từ việc thấy response mới có **no-store**; cần kiểm tra bản cached cũ và hạ tầng thực tế.

### 29.4. Câu hỏi tự đánh giá

1. **no-cache** có cấm lưu response không?
2. **no-store** có xóa screenshot/log đã tồn tại không?
3. **private** khác **no-store** ở điểm nào?
4. Khi response **no-cache** có ETag và chưa đổi, origin có thể trả status gì?
5. Một response 304 có chứa body mới không?
6. **max-age=0** có bằng no-store không?
7. **s-maxage=300** tác động loại cache nào?
8. Một request **Cache-Control: no-cache** có tự đổi policy response thành no-store không?
9. Vì sao Authorization hoặc Cookie không đủ để mặc định bỏ qua kiểm thử CDN?
10. Khi cache key quên **Vary: Accept-Language**, rủi ro là gì?
11. Vì sao shared cache của tenant A không được trả body cho tenant B?
12. Khi origin deploy no-store, cached response cũ có biến mất ngay không?
13. **Age** nói về thời gian nào, có phải local storage TTL không?
14. Khi nào **immutable** có thể phù hợp?
15. Nếu user mất quyền nhưng browser có private response còn fresh, điều gì cần xem lại?
16. **stale-if-error** có được dùng để tiếp tục trả balance sau khi quyền bị thu hồi không?
17. Vì sao curl gửi If-None-Match rồi nhận 304 nhưng không tự có cached body?
18. Vì sao hit ratio cao chưa chắc caching policy là đúng?

**Gợi ý:** (1) Không. (2) Không. (3) Private cho phép private cache lưu; no-store cấm HTTP cache lưu. (4) 304. (5) Không. (6) Không. (7) Shared. (8) Không. (9) Cấu hình/semantics shared cache có thể cho reuse trong điều kiện khác. (10) Trộn ngôn ngữ. (11) Vượt authorization boundary. (12) Không, cần purge/invalidation. (13) Tuổi HTTP response. (14) URL content-hashed thực sự bất biến. (15) Fresh private response có thể được dùng lại mà không check origin. (16) Không được vượt quyền. (17) Curl không tự quản lý cache persistent. (18) Có thể đang cache sai dữ liệu nhạy cảm.

## 30. Checklist thiết kế/cache review trước khi triển khai

1. **Dữ liệu:** Public, theo tenant, theo user hay chứa secret/PII?
2. **Store permission:** Có cho HTTP caches giữ body không, kể cả private cache?
3. **No-cache:** Đã hiểu đúng “có thể store nhưng phải revalidate” chưa?
4. **No-store:** Có cần cấm cache lưu response hiện tại?
5. **Private/public:** Shared caching có được phép và có risk assessment không?
6. **Auth:** Response có Authorization/Cookie ảnh hưởng quyền không?
7. **Shared cache rules:** CDN/gateway có force-cache/override trái policy không?
8. **Cache key:** Target URI, query, Accept, language, encoding và phân vùng caller được xử lý đúng?
9. **Vary:** Có phản ánh request headers ảnh hưởng representation?
10. **TTL:** max-age, s-maxage, Expires, heuristic freshness có quy tắc rõ?
11. **Age:** Các cache tính current age và freshness đúng không?
12. **Validation:** ETag/Last-Modified/If-None-Match/304 đúng selected representation?
13. **No-cache request:** Cache có thực sự validate trước reuse, kể cả khi stored response còn fresh?
14. **No-store request:** Không lưu request/response tương ứng, không coi là purge?
15. **304:** Cache nhận metadata đúng và có stored body mới dùng được?
16. **Stale:** Có dùng stale-while-revalidate/stale-if-error không, ngưỡng và security ra sao?
17. **Outage:** Origin lỗi có được phục vụ stale, hay phải fail theo correctness policy?
18. **Mutation:** PUT/PATCH/DELETE có invalidation collection/pages/search liên quan?
19. **Versioning:** Thay schema/representation có tác động cached responses cũ không?
20. **Privacy:** No-store có đi kèm TLS, log redaction, secret management và data retention?
21. **Authorization:** Caching không thể vượt ranh giới tenant/user/resource?
22. **CDN purge:** Khi đổi public sang private/no-store, có dọn bản cũ?
23. **Mobile/app cache:** Service Worker/SDK/Redis có policy riêng cần đồng bộ?
24. **Performance:** Hit ratio, byte hit, 304 rate, origin RPS, egress và latency đã đo?
25. **SLO:** Giới hạn staleness được công bố, có đáp ứng yêu cầu nghiệp vụ?
26. **Testing:** Có thử nhiều cache layers, hai tenants, mutation, outage và TTL boundaries?
27. **Observability:** Có phân biệt browser HIT, CDN HIT, origin HIT/MISS và stale served?
28. **OpenAPI:** Header/304/conditional requests và policy được tài liệu hóa?
29. **Rollout:** Đổi cache policy có kế hoạch purge/rollback, đo hiệu ứng sau deploy?
30. **Security review:** Có thử cache poisoning, deception, key normalization và thông tin nhạy cảm trong logs?

## 31. Ghi nhớ

- **no-cache và no-store không đồng nghĩa**. No-cache cho phép lưu response nếu đủ điều kiện nhưng buộc revalidation thành công trước khi dùng lại; no-store cấm lưu response vào HTTP cache.
- **Response Cache-Control và request Cache-Control là hai chiều khác nhau**. Client no-cache không tự khiến origin no-store; request no-store không phải lệnh xóa cache cũ.
- **private không phải no-store**. Private cấm shared cache lưu nhưng có thể cho browser lưu; public mở khả năng shared caching, vì vậy không gắn cho dữ liệu theo user/tenant tùy tiện.
- **max-age/s-maxage quản lý freshness**, không định nghĩa quyền giữ dữ liệu bí mật. **max-age=0 không phải no-store**.
- **ETag + If-None-Match + 304** giúp revalidate và tiết kiệm payload; 304 không mang body mới và không thay thế authorization.
- **Vary/cache keys phải đúng** để không trộn ngôn ngữ, content coding, query hoặc dữ liệu caller.
- **No-store không xóa logs, screenshot, app state hay bản cache cũ**. Với dữ liệu nhạy cảm phải kết hợp purge khi đổi policy, TLS, auth, logging và retention.
- **Stale caching là đánh đổi giữa availability và correctness**. Chỉ dùng stale-while-revalidate/stale-if-error khi sản phẩm cho phép và không vượt ranh giới quyền.
- **Mutation cần invalidation** ở collection/list và nhiều tầng; đổi header ở origin không bảo đảm CDN/browser lập tức bỏ stored response cũ.
- **Đo hiệu năng đúng và thử đa tầng**: cache hit ratio cao không có giá trị nếu trả sai dữ liệu hoặc làm rò dữ liệu.
- Cache-Control là **một phần hợp đồng API** với user, SDK, proxy, CDN và backend; chọn directive theo dữ liệu và hành vi client thực tế.

**Tài liệu chuẩn tham khảo:** [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861), [RFC 8246 — HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457) và [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0).

Một chính sách cache đúng không bắt đầu bằng câu hỏi **“làm sao tắt cache?”** mà bắt đầu bằng **“dữ liệu nào được phép lưu, ai được phép giữ, được tái sử dụng bao lâu, khi nào phải xác minh lại và điều gì xảy ra lúc dữ liệu/quyền thay đổi?”**. Hiểu chính xác **no-cache**, **no-store** và các directives liên quan giúp API vừa giữ được bảo mật, vừa tận dụng HTTP caching để giảm độ trễ và sử dụng tài nguyên hợp lý.
