# Phương thức an toàn (safe): ý nghĩa đối với thay đổi trạng thái dự kiến

Trong HTTP, một phương thức được gọi là **an toàn (*safe*)** khi ngữ nghĩa của nó về cơ bản chỉ yêu cầu **đọc, quan sát hoặc truy xuất thông tin**, không yêu cầu origin server thực hiện **thay đổi trạng thái có ý nghĩa nghiệp vụ do client chủ đích đề nghị**. Từ khóa cần nhớ là **thay đổi được yêu cầu (*requested*)**, không phải “server tuyệt đối không ghi bất kỳ byte dữ liệu nào”.

Chẳng hạn, `GET /products/42` yêu cầu lấy biểu diễn hiện tại của một sản phẩm; server có thể ghi access log, tăng bộ đếm đo lường, điền dữ liệu vào cache hoặc tính toán tạm thời để phục vụ request. Các tác dụng phụ này **không tự làm GET mất ngữ nghĩa safe**, vì client không yêu cầu cập nhật thông tin sản phẩm. Ngược lại, nếu `GET /orders/42/cancel` thực sự hủy đơn, server đã đặt một **thao tác thay đổi nghiệp vụ** sau phương thức có ngữ nghĩa đọc: đó là **thiết kế vi phạm tính an toàn của GET**, dù request vẫn dùng tên method GET.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Để giao tiếp client–server đúng ngữ nghĩa, ta sẽ nối thuộc tính *safe* với URL, method, status code, request/response header, body, phiên bản giao thức và kết nối; đồng thời khảo sát cache, redirect, content negotiation và lỗi truyền tải. Những tình huống như trình duyệt tự mở link, bot thu thập trang hoặc client thử lại request khi mạng chập chờn làm cho thuộc tính này đặc biệt quan trọng.

Sau bài học, bạn có thể:

- Định nghĩa đúng **safe theo RFC 9110**, phân biệt tác động **được client yêu cầu** với tác dụng phụ của server.
- Nhận diện **GET, HEAD, OPTIONS, TRACE** là những phương thức được HTTP định nghĩa là safe.
- Giải thích sự khác biệt giữa **safe**, **idempotent** và **cacheable** mà không đánh đồng ba thuộc tính.
- Nhận ra API thiết kế sai khi để GET/HEAD/OPTIONS/TRACE kích hoạt hành động nghiệp vụ như xóa, xác nhận, thanh toán hoặc gửi email.
- Thiết kế hành trình đọc tài nguyên và hành động thay đổi trạng thái với method phù hợp, kể cả trong trình duyệt, ứng dụng Java và hệ thống có proxy/cache.
- Chẩn đoán kết quả từ status code, header, redirect và lỗi kết nối mà không suy diễn rằng “response thành công” tự chứng minh handler là safe.

## 1. Định nghĩa chuẩn: “client không yêu cầu thay đổi trạng thái”

Theo [RFC 9110, mục 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1), phương thức được coi là **safe** nếu ngữ nghĩa đã định nghĩa của nó về cơ bản là **read-only**: client **không yêu cầu** và **không kỳ vọng** server thay đổi trạng thái khi áp dụng phương thức ấy lên tài nguyên đích. Khái niệm này dùng để phân biệt hành động đọc có thể thực hiện tự động với hành động có thể gây hậu quả mà người dùng cần chủ ý lựa chọn.

Hai tình huống khác nhau:

```text
GET /products/42
  Client yêu cầu: "Hãy cho tôi xem sản phẩm 42"
  Server có thể: đọc DB, dựng JSON, ghi access log, cập nhật cache
  Client KHÔNG yêu cầu: thay đổi giá, tồn kho, trạng thái sản phẩm

POST /orders/42/cancellation
  Client yêu cầu: "Hãy xử lý yêu cầu hủy đơn 42"
  Server có thể: kiểm tra quyền, ràng buộc, cập nhật trạng thái và gửi kết quả
  Client CÓ yêu cầu: tác động nghiệp vụ lên đơn hàng
```

**Điểm quyết định là ngữ nghĩa của lời yêu cầu**, không phải một bảng liệt kê “có SQL INSERT/UPDATE hay không”. Server luôn có thể cần ghi thông tin phục vụ vận hành. Ngược lại, nếu API dùng GET để thực hiện lệnh “chuyển tiền”, việc không trả response body cũng **không làm hành động ấy trở thành safe**.

### 1.1. Safe không có nghĩa không có tác dụng phụ vật lý

Các hành vi có thể xuất hiện khi xử lý GET mà không bị coi là thay đổi do client yêu cầu:

| Hiện tượng trên server | Có tự làm GET trở thành unsafe không? | Lý do |
|---|---|---|
| Ghi access log | Không | Client yêu cầu đọc, không yêu cầu ghi log |
| Tăng bộ đếm lưu lượng/metrics | Không | Hệ thống đo đạc hoạt động phục vụ |
| Tạo cache tạm thời, làm nóng cache | Không | Tác vụ hạ tầng để trả kết quả |
| Cập nhật thống kê hiệu năng | Không | Phần quan sát vận hành |
| Tính toán báo cáo trong bộ nhớ | Không | Phục vụ xây representation |
| Tăng số lần tải xuống để phân tích | Không, nếu chỉ là thống kê ngoài ý định nghiệp vụ | Không phải thao tác được client yêu cầu |
| Xác nhận đơn hàng | **Có vấn đề** | Đây là thay đổi trạng thái nghiệp vụ có chủ đích |
| Xóa tài khoản hoặc bài viết | **Có vấn đề** | Client đã thực sự kích hoạt một thao tác ghi |
| Chuyển tiền hoặc gửi email giao dịch | **Có vấn đề** | Gây tác động nghiệp vụ do request đọc kích hoạt |

RFC 9110 thừa nhận có thể có tác dụng phụ như logging hoặc các cơ chế đo đạc mà client không yêu cầu. **Safe không hứa server tuyệt đối vô trạng thái**, nhưng server phải chịu trách nhiệm tách tác dụng phụ nội bộ khỏi chức năng mà người dùng vô tình có thể kích hoạt chỉ bằng một request đọc.

### 1.2. Đừng suy thuộc tính safe từ mã trạng thái

```http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"name":"Bàn phím","available":true}
```

`200 OK` báo request đã được xử lý thành công, **không xác nhận server không thay đổi trạng thái**. Thuộc tính safe được xác định bởi **ngữ nghĩa của method** và việc server tuân thủ ngữ nghĩa ấy, không phải bởi `200`, `204`, `304` hay một status riêng biệt.

Tương tự, lỗi `404` hoặc `500` không khiến một method safe trở thành unsafe. Nhưng nếu handler GET có tác động ghi nghiệp vụ rồi trả lỗi, việc trả lỗi **không xóa bỏ hành vi sai** đã xảy ra.

## 2. Những phương thức HTTP nào được định nghĩa là safe?

RFC 9110 định nghĩa rõ **GET, HEAD, OPTIONS và TRACE** là safe. Các phương thức này không được dùng để yêu cầu thay đổi trạng thái nghiệp vụ của tài nguyên đích.

| Method | Safe? | Ý định mà client yêu cầu | Có thể có response body? |
|---|---|---|---|
| **GET** | **Có** | Lấy representation hiện tại của tài nguyên | Thường có, tùy status |
| **HEAD** | **Có** | Lấy metadata tương ứng GET, không nhận content | Không có |
| **OPTIONS** | **Có** | Hỏi về các lựa chọn giao tiếp với resource/server | Có thể có, nhưng thường chỉ metadata |
| **TRACE** | **Có** | Yêu cầu phản chiếu thông điệp HTTP đã nhận để chẩn đoán | Có thể có nếu server hỗ trợ |
| **POST** | Không | Yêu cầu resource đích xử lý nội dung theo ngữ nghĩa riêng | Có thể có |
| **PUT** | Không | Tạo/thay thế trạng thái tại URI đích | Có thể có |
| **PATCH** | Không | Áp dụng một tập thay đổi lên resource | Có thể có |
| **DELETE** | Không | Yêu cầu loại bỏ quan hệ của resource với chức năng hiện tại | Có thể có |
| **CONNECT** | Không | Yêu cầu proxy thiết lập tunnel | Response `2xx` chuyển sang tunnel |

Một API có thể triển khai `POST /search` chỉ để tìm kiếm và trả kết quả, không sửa database. Tuy nhiên **POST không được HTTP xếp vào nhóm safe**, nên client, cache hoặc crawler không thể suy luận tính an toàn của mọi POST như cách chúng có thể suy từ GET. Nếu tìm kiếm có thể biểu diễn rõ bằng URI và không làm thay đổi trạng thái, GET thường giúp khai thác đúng ngữ nghĩa đọc; POST có thể được chọn theo hợp đồng khi payload tìm kiếm phức tạp hoặc có lý do riêng.

### 2.1. GET: lấy representation, không kích hoạt lệnh

Ví dụ safe:

```http
GET /catalog/products?category=keyboard&sort=price HTTP/1.1
Host: shop.example.com
Accept: application/json

```

Client hỏi danh sách sản phẩm. Query parameter chỉ mô tả điều kiện đọc, không yêu cầu hành động ghi.

Ví dụ **không nên thiết kế**:

```http
GET /orders/42?do=cancel HTTP/1.1
Host: shop.example.com

```

Nếu server thực sự hủy đơn khi thấy `do=cancel`, **server vi phạm ngữ nghĩa safe của GET**. Tên `do` hay `action` trong query không thay đổi thuộc tính của method: hành động ghi phải được tách khỏi GET hoặc bị từ chối khi nhận method safe.

### 2.2. HEAD: cùng ngữ nghĩa đọc của GET, không nhận content

```http
HEAD /documents/manual.pdf HTTP/1.1
Host: files.example.com

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 5242880
ETag: "manual-v5"

```

`Content-Length`, nếu có, có thể mô tả kích thước body của GET tương ứng. **HEAD không gửi response content**, kể cả khi `Content-Length` lớn hơn 0. Vì HEAD cũng safe, việc hỏi metadata không được tự kích hoạt thay đổi nghiệp vụ như “đánh dấu tài liệu đã được duyệt”.

### 2.3. OPTIONS: hỏi khả năng giao tiếp

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH

```

OPTIONS có thể cho biết resource hỗ trợ những method nào. **`Allow: PATCH` không có nghĩa OPTIONS đã cập nhật hồ sơ**, cũng không có nghĩa client hiện tại có quyền PATCH. Quyền và body hợp lệ được kiểm tra khi request thực tế tới resource.

CORS preflight của trình duyệt cũng dùng OPTIONS để hỏi về khả năng cross-origin; nó **không** được dùng để tạo giao dịch trong backend.

### 2.4. TRACE: chẩn đoán thông điệp, không phải giao dịch

TRACE được định nghĩa safe vì chỉ yêu cầu loop-back thông điệp nhận được. Tuy nhiên nó có thể làm lộ header nếu server cấu hình sai, nên nhiều hệ thống **vô hiệu hóa hoặc giới hạn TRACE**. Client không được gửi request content hoặc header chứa dữ liệu nhạy cảm qua TRACE theo HTTP Semantics.

**Safe không đồng nghĩa bảo mật hoặc vô hại.** GET/HEAD có thể tiết lộ dữ liệu nếu phân quyền sai; OPTIONS có thể lộ metadata; TRACE có rủi ro phản chiếu header. “Safe” chỉ nói về **tác động trạng thái mà client yêu cầu**.

## 3. Safe, idempotent và cacheable: ba thuộc tính độc lập về ý nghĩa

Ba thuật ngữ thường được nhắc cùng nhau nhưng trả lời **ba câu hỏi khác nhau**:

- **Safe:** Client có **định yêu cầu thay đổi trạng thái nghiệp vụ** không?
- **Idempotent:** Lặp lại **cùng request** có tác động được yêu cầu như thực hiện một lần không?
- **Cacheable:** Response có thể được **lưu và tái sử dụng** theo quy tắc HTTP cache không?

### 3.1. Bảng phân biệt các method thường gặp

| Method | Safe | Idempotent | Response cacheable? |
|---|---|---|---|
| GET | Có | Có | **Có thể**, theo điều kiện cache |
| HEAD | Có | Có | **Có thể**, theo điều kiện cache |
| OPTIONS | Có | Có | Không theo HTTP Semantics |
| TRACE | Có | Có | Không theo HTTP Semantics |
| POST | Không | Không mặc định | Có thể trong điều kiện giới hạn |
| PUT | Không | Có | Không |
| PATCH | Không | Không mặc định | Có thể trong điều kiện RFC 5789 |
| DELETE | Không | Có | Không |
| CONNECT | Không | Không mặc định | Không |

**Mọi method safe chuẩn đều idempotent**, nhưng chiều ngược lại không đúng: **PUT và DELETE idempotent mà không safe**. Bởi chúng có thể yêu cầu thay đổi trạng thái, client không được tự kích hoạt chúng như một request đọc.

Ví dụ:

```text
GET /profiles/u42
  Lặp lại: đọc cùng URI; không yêu cầu thay đổi trạng thái → safe và idempotent

PUT /profiles/u42 với trạng thái đầy đủ S
  Lặp lại: yêu cầu thiết lập trạng thái S nhiều lần → idempotent, KHÔNG safe

DELETE /documents/guide-v2
  Lặp lại: yêu cầu gỡ liên kết ở URI đã gỡ → idempotent, KHÔNG safe

POST /orders
  Lặp lại: có thể tạo hai đơn hàng → không safe, không idempotent mặc định
```

### 3.2. Idempotent không hứa status giống nhau

DELETE lần đầu có thể trả `204 No Content`, lần sau `404 Not Found` vì resource không còn. Dù status khác, **tác động được yêu cầu** lên tài nguyên vẫn phù hợp idempotency. GET hai lần có thể trả representation khác nhau nếu có một tác nhân khác đã thay đổi dữ liệu ở giữa; GET vẫn safe và idempotent.

Tương tự, retry của một GET không được hiểu là “kết quả luôn y hệt”. Client nên đọc ETag, `Last-Modified` và các điều kiện cache khi cần tính nhất quán về phiên bản.

### 3.3. Safe không hứa response được cache

OPTIONS và TRACE là safe nhưng **response không cacheable theo HTTP Semantics**. GET và HEAD có thể cache được, nhưng phải tuân thủ status, `Cache-Control`, `Vary`, thông tin xác thực và các quy tắc cache liên quan.

POST không safe vẫn có những trường hợp response cache được với điều kiện rõ ràng trong RFC 9110; vì thế **không có quy tắc “chỉ safe mới cache được”**. Nếu response có `Cache-Control: no-store`, không dùng lại như một representation được lưu chỉ vì method là GET.

### 3.4. Sơ đồ chọn phương thức ở mức ý định

```mermaid
flowchart TD
    A[Client muốn làm gì?] --> B{Có chủ ý thay đổi trạng thái nghiệp vụ?}
    B -->|Không| C{Chỉ muốn metadata hay representation?}
    C -->|Representation| D[GET]
    C -->|Metadata của GET| E[HEAD]
    C -->|Hỏi method/khả năng giao tiếp| F[OPTIONS]
    C -->|Chẩn đoán thông điệp được phép| G[TRACE trong môi trường kiểm soát]
    B -->|Có| H{Hợp đồng thao tác là gì?}
    H -->|Xử lý lệnh/nộp dữ liệu| I[POST]
    H -->|Thiết lập toàn bộ trạng thái URI| J[PUT]
    H -->|Áp dụng thay đổi từng phần| K[PATCH]
    H -->|Gỡ liên kết với resource| L[DELETE]
```

Đây là **hướng dẫn lựa chọn theo ngữ nghĩa**, không thay thế API contract. Có trường hợp POST xử lý truy vấn phức tạp nhưng không ghi trạng thái; phương thức vẫn là POST và không được HTTP tự đánh dấu safe.

## 4. Vì sao tính an toàn quan trọng với trình duyệt, crawler và tự động hóa?

HTTP được dùng bởi nhiều tác nhân ngoài người dùng đang chủ động nhấn nút. Trình duyệt có thể tải ảnh, preview, prefetch hoặc mở lại trang; bot có thể crawl link; proxy có thể kiểm tra metadata; client có thể thử lại sau lỗi mạng. **Nếu một URI GET thực hiện hành động ghi**, những hoạt động tưởng vô hại có thể gây hậu quả thật.

```mermaid
sequenceDiagram
    participant B as Browser hoặc link scanner
    participant S as Server
    Note over B: Quét link để preview trang
    B->>S: GET /orders/42?do=cancel
    Note over S: Thiết kế sai: dùng GET để hủy đơn
    S-->>B: 200 OK
    Note over S: Đơn đã bị hủy dù người dùng không hề xác nhận
```

Ví dụ `GET /orders/42?do=cancel` sai không vì dấu hỏi `?` mà vì **ngữ nghĩa của request đang yêu cầu thay đổi trạng thái**. Tính safe cho phép ứng dụng tin rằng request dạng đọc không phải một nút lệnh có thể gây hậu quả.

### 4.1. Những nguồn phát GET/HEAD ngoài ý định nghiệp vụ

- **Trình duyệt:** tải link, ảnh, tài nguyên CSS/JS, preview, refresh, prefetch hoặc phục hồi tab.
- **Bot tìm kiếm:** khám phá và lập chỉ mục các URL.
- **Link checker hoặc unfurling:** công cụ kiểm tra URL, trích tiêu đề khi người dùng dán link trong chat.
- **Monitoring/health check:** kiểm tra một endpoint đọc được và phản hồi đúng.
- **Proxy/CDN:** tái xác thực cache, thay đổi mô hình truy cập theo chính sách.
- **HTTP client:** retry phương thức idempotent sau một số lỗi kết nối, nếu chính sách cho phép.

Không phải thành phần nào cũng phát tất cả method, và hành vi thực tế khác nhau theo triển khai. Tuy vậy, **thiết kế API đúng không được phụ thuộc vào giả định rằng GET chỉ xảy ra khi người dùng vừa bấm một nút có chủ ý**.

### 4.2. “Hành động ẩn trong query” là trách nhiệm của server

Theo RFC 9110, khi tham số trong URI chọn một **hành động** có tác động trạng thái (ví dụ `?do=delete`), **resource owner phải bảo đảm hành động đó bị vô hiệu hóa hoặc không được phép khi truy cập bằng phương thức safe**.

Ví dụ thiết kế sai:

```http
GET /accounts/42?action=close HTTP/1.1
Host: api.example.com

```

Cách thiết kế lại hợp lý có thể là:

```http
POST /accounts/42/closure-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"reason":"requested-by-owner"}
```

hoặc một lệnh khác được hợp đồng API xác định. Khi đó, người dùng/ứng dụng phải **chủ động gửi request unsafe** và server kiểm tra quyền, validation, chống CSRF nếu cần.

Không chỉ đổi method trong client rồi giữ server chấp nhận hành động ghi bằng GET. Server phải **thực sự không thực thi hành động ghi** khi nhận request safe.

## 5. Safety là thuộc tính của ngữ nghĩa method, không phải kết luận từ implementation

Hai phát biểu sau có vẻ gần nhau nhưng khác nhau:

1. **“GET là safe theo HTTP.”** Đúng theo ngữ nghĩa chuẩn.
2. **“Mọi handler GET ngoài đời đều không gây tác động nghiệp vụ.”** Không có gì bảo đảm.

Một handler có thể được viết sai:

```java
// Minh họa phản ví dụ: không xây API như sau.
@GetMapping("/orders/{id}/approve")
public String approve(@PathVariable String id) {
    orderService.approveOrder(id); // Thao tác ghi nghiệp vụ sau GET!
    return "approved";
}
```

Đường dẫn có từ `approve` không làm method GET biến thành lệnh phê duyệt hợp lệ. Server đang vi phạm kỳ vọng của client và hệ sinh thái HTTP. Cách sửa là tạo **request unsafe có ý định rõ ràng**, ví dụ POST tới tài nguyên phê duyệt, kèm xác thực, phân quyền và kiểm soát gửi trùng.

### 5.1. Không dùng method safe để “giấu” thao tác thay đổi trạng thái

Các phản ví dụ:

| API sai | Tác động xảy ra khi GET | Vì sao nguy hiểm? |
|---|---|---|
| `GET /orders/42/cancel` | Hủy đơn | Bot hoặc preview có thể kích hoạt |
| `GET /users/42/delete` | Xóa tài khoản | Click vào link/scan link gây thay đổi |
| `GET /emails/send?to=...` | Gửi email | Retry/crawl có thể gửi nhiều email |
| `GET /payments/42/confirm` | Xác nhận thanh toán | Nhầm đọc với giao dịch tài chính |
| `HEAD /files/42/archive` | Đưa tệp vào lưu trữ | Health check HEAD có thể kích hoạt |
| `OPTIONS /jobs/42/restart` | Khởi động lại tác vụ | CORS preflight/khám phá method có thể gây hậu quả |

Ví dụ minh họa dùng tên endpoint giả định; tiêu chí đánh giá là **hành động được server thực thi**. Một URI chứa từ `delete` nhưng **chỉ trả tài liệu hướng dẫn xóa** thì vẫn có thể được đọc bằng GET mà không vi phạm safety.

### 5.2. Không giả định POST “đã safe” vì handler chỉ đọc

Ví dụ `POST /reports/search` nhận một bộ lọc phức tạp và chỉ trả kết quả. Hành vi hiện tại có thể **không làm thay đổi trạng thái**. Tuy vậy, method POST không nằm trong tập safe của HTTP; các hệ thống trung gian không thể tự dựa vào method này để cho phép prefetch tự động như với GET.

Khi thiết kế, cân nhắc: thông tin yêu cầu có thể biểu diễn bằng URI/query được không, độ dài có hợp lý không, có dữ liệu nhạy cảm không, hợp đồng có cần nội dung request phức tạp không? Nếu chọn POST, ghi rõ đó là API truy vấn và xử lý theo policy riêng; **không sửa định nghĩa chuẩn của safe**.

## 6. Request và response của GET: an toàn nằm ở ý định, không nằm trong body

Một ví dụ request đọc:

```http
GET /products/42?view=details HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
If-None-Match: "product-v8"

```

Nếu representation không thay đổi theo điều kiện cache:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v8"
Cache-Control: private, max-age=120

```

Nếu representation đã thay đổi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
ETag: "product-v9"
Cache-Control: private, max-age=120
Vary: Accept-Language

{"id":42,"name":"Bàn phím","available":true}
```

Các trường có ý nghĩa:

1. **`GET`** nói client muốn đọc một representation, không yêu cầu cập nhật tài nguyên.
2. **URI** chọn sản phẩm `42` và biến thể/kiểu nhìn theo hợp đồng.
3. **`Accept`**, **`Accept-Language`** thể hiện khả năng hoặc ưu tiên của client đối với representation.
4. **`If-None-Match`** gửi validator của bản đã có để server quyết định trả `304` hay representation mới.
5. **`304 Not Modified`** không có response content; nó hỗ trợ tái sử dụng representation đã lưu theo quy tắc cache.
6. **`Cache-Control`** hướng dẫn cách cache lưu/tái sử dụng dữ liệu, không biến một GET trở thành lệnh ghi.
7. **`Vary`** chỉ ra request header ảnh hưởng đến lựa chọn representation; cache phải so khớp biến thể khi áp dụng.

**Một conditional GET vẫn safe.** Việc gửi `If-None-Match` không yêu cầu server cập nhật giá, số lượng hoặc trạng thái sản phẩm. Nó chỉ yêu cầu xử lý điều kiện để giảm truyền dữ liệu.

### 6.1. GET có request body không?

HTTP không định nghĩa ngữ nghĩa chung cho nội dung trong **GET request**. Không nên gửi body chỉ để gọi “hành động ẩn” dưới method GET; một số client, proxy hoặc server có thể từ chối hoặc diễn giải khác nhau. Với truy vấn đọc thông thường, dùng path/query và request header theo hợp đồng; với đầu vào phức tạp cần body, có thể định nghĩa API POST phù hợp.

**GET có response body không?** Thường có với `200 OK`, nhưng một số status như `204` và `304` vốn không có content. Không suy rằng “GET safe” nghĩa là response body luôn có, hoặc “không có body” nghĩa là request không được thực hiện.

### 6.2. Đọc query string mà không suy ra tác động

```text
GET /products?sort=price&page=2
→ Query mô tả cách lấy dữ liệu; thông thường safe.

GET /transactions?export=true
→ Có thể safe nếu chỉ trả representation được tạo tạm thời.
→ Có thể sai ngữ nghĩa nếu thật sự khởi tạo một job xuất dữ liệu
   rồi gửi email/ghi trạng thái nghiệp vụ.

GET /users/42?delete=true
→ Nếu server xóa user, vi phạm safety của GET.
```

Tên `export`, `delete`, `action` hay `confirm` **không tự quyết định**. Cần đọc hợp đồng endpoint và **tác động mà client yêu cầu**.

## 7. Chuyển hướng (redirect) không được âm thầm tạo tác dụng phụ

Một GET đọc tài nguyên có thể gặp redirect:

```http
GET /catalog/latest HTTP/1.1
Host: api.example.com

HTTP/1.1 302 Found
Location: /catalog/2026

```

Client thường có thể theo `Location` bằng GET để đọc URI mới. Việc chuyển hướng không trao cho server quyền dùng GET để kích hoạt thao tác xóa, thanh toán hoặc xác nhận.

### 7.1. Các mã redirect cần nhận diện

| Status | Ý nghĩa chính | Quan hệ với safety |
|---|---|---|
| `301 Moved Permanently` | URI mới có tính lâu dài | Theo redirect tới URI mới để đọc, không làm GET thành thao tác ghi |
| `302 Found` | Redirect tạm thời | Client vẫn cần đọc đúng resource và tuân thủ redirect policy |
| `303 See Other` | Hướng client dùng GET để truy xuất kết quả ở URI khác | Hay dùng sau POST để hiển thị kết quả an toàn |
| `307 Temporary Redirect` | Redirect tạm, giữ nguyên method | GET vẫn là GET; với method ghi, không tự đổi thành GET |
| `308 Permanent Redirect` | Redirect lâu dài, giữ nguyên method | Method giữ nguyên, đích mới phải đáng tin cậy |

### 7.2. Mẫu POST/Redirect/GET (PRG)

Sau thao tác ghi thực sự, server có thể trả `303 See Other` để trình duyệt đọc trang kết quả bằng GET:

```mermaid
sequenceDiagram
    participant C as Browser
    participant S as Server
    C->>S: POST /orders (tạo đơn)
    S-->>C: 303 See Other + Location: /orders/123
    C->>S: GET /orders/123
    S-->>C: 200 OK + trang xác nhận
    Note over C: Refresh trang xác nhận chỉ gửi GET
```

PRG phân tách **hành động ghi bằng POST** khỏi **đọc kết quả bằng GET**. Nó không bảo đảm chống gửi trùng POST trong mọi điều kiện; các giao dịch quan trọng vẫn cần thiết kế idempotency/đối soát phù hợp. Nhưng PRG minh họa rõ nguyên tắc: **đọc trang xác nhận không phải là lệnh tạo thêm đơn hàng**.

### 7.3. Redirect đến nguồn ngoài cần kiểm tra

GET safe không đồng nghĩa tự động follow mọi redirect là vô hại về quyền riêng tư hoặc bảo mật. Chuyển hướng sang host khác có thể làm lộ URL trong log đích hoặc thay đổi nơi gửi request. HTTP client nên có chính sách giới hạn redirect, chuyển tiếp credentials an toàn và tránh vòng lặp; việc đọc dữ liệu nhạy cảm vẫn cần kiểm tra quyền.

## 8. Cache, validator và content negotiation không làm thay đổi thuộc tính safe

Một hệ thống thường có nhiều biểu diễn cho cùng URI: tiếng Việt/tiếng Anh, JSON/HTML, nội dung nén/không nén hoặc dữ liệu theo quyền người dùng. GET và HEAD vẫn safe khi chọn các biểu diễn khác nhau theo request header.

| Request/response header | Ví dụ | Vai trò |
|---|---|---|
| `Accept` | `application/json` | Client ưu tiên kiểu response |
| `Accept-Language` | `vi, en;q=0.8` | Client ưu tiên ngôn ngữ |
| `Accept-Encoding` | `gzip, br` | Client chấp nhận content coding |
| `Content-Type` | `application/json` | Kiểu response body server thực sự gửi |
| `Content-Language` | `vi` | Ngôn ngữ của representation |
| `Content-Encoding` | `gzip` | Cách representation được mã hóa/nén |
| `ETag` | `"product-vi-v9"` | Validator của representation được chọn |
| `Cache-Control` | `private, max-age=120` | Chính sách lưu/tái sử dụng response |
| `Vary` | `Accept-Language` | Header tham gia chọn biến thể |

Ví dụ, người dùng A có thể nhận dữ liệu cá nhân bằng GET và người dùng B không được nhận. **Method GET vẫn safe**, nhưng **cache và authorization phải được thiết kế đúng** để không rò rỉ representation của người khác. Safety không thay thế `private`/`no-store`, `Vary` hay xác thực quyền.

### 8.1. Cache hit có thể làm ít request hơn, không đổi ý định

```mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP Cache
    participant S as Origin
    C->>K: GET /catalog/items
    K->>S: GET /catalog/items
    S-->>K: 200 + ETag + Cache-Control
    K-->>C: 200 + representation
    C->>K: GET /catalog/items
    K-->>C: 200 + bản còn fresh
    Note over S: Origin có thể không nhận GET thứ hai
```

Dù origin không nhận lần GET thứ hai, **client vẫn đưa ra một yêu cầu đọc safe**. Điều này cũng giải thích vì sao không thiết kế tác dụng nghiệp vụ trên mỗi GET: cache, proxy hoặc browser có thể phục vụ lại response mà không đi qua handler.

### 8.2. HEAD hỗ trợ metadata nhưng không thực thi hành động

```http
HEAD /catalog/items HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
ETag: "catalog-v11"
Cache-Control: public, max-age=60

```

HEAD có thể được dùng để quan sát validator/metadata, hỗ trợ cache hoặc kiểm tra tài nguyên mà không nhận nội dung. Nếu server dùng HEAD để cập nhật một “đơn hàng đã xác nhận”, endpoint vi phạm kỳ vọng safety giống như GET.

## 9. Safe và retry khi có lỗi kết nối

Đặc tính safe/idempotent có ích khi client không biết một request đã đến server hay chưa. Giả sử client gửi GET, server hoàn tất xử lý nhưng response bị mất:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /products/42
    Note over S: Xử lý đọc và ghi access log
    S--xC: Response bị mất trên đường về
    Note over C: Không nhận HTTP status, có thể retry GET
    C->>S: GET /products/42 lần nữa
    S-->>C: 200 OK + representation
```

Vì GET safe và idempotent, **gửi lại request đọc** thường ít gây rủi ro nghiệp vụ hơn so với retry một POST tạo thanh toán. Nhưng không có nghĩa retry luôn cần thiết hoặc vô hạn:

- **Có thể tốn CPU, IO, tiền dịch vụ hoặc quota**, dù server không bị yêu cầu thay đổi trạng thái nghiệp vụ.
- **Rate limit** có thể trả `429 Too Many Requests`; cần giảm nhịp và tôn trọng `Retry-After` nếu có.
- **Response có thể thay đổi** giữa hai request vì một tác nhân khác cập nhật tài nguyên; safe không bảo đảm snapshot không đổi.
- **Server có thể triển khai sai GET** và ghi dữ liệu nghiệp vụ; retry sẽ làm lộ lỗi thiết kế đó, nhưng không khiến GET hợp chuẩn.
- Với dữ liệu riêng tư, **retry cùng URI** vẫn cần đúng xác thực và tránh chuyển credentials sang origin khác.
- Nếu ứng dụng cần phiên bản cụ thể, dùng ETag/conditional request hoặc cơ chế consistency được hợp đồng hỗ trợ.

**Nếu chưa có HTTP response** do DNS, TLS, timeout hoặc kết nối đứt, đừng tự gọi lỗi là `HTTP 500`. Một status `500` chỉ tồn tại khi client thực sự nhận được HTTP response chứa mã ấy.

### 9.1. Nhận diện loại lỗi

| Hiện tượng | Có HTTP status? | Diễn giải đúng |
|---|---|---|
| GET trả `404 Not Found` | Có | Không tìm thấy/không tiết lộ tài nguyên tại URI, request vẫn safe |
| HEAD trả `405 Method Not Allowed` | Có | Tài nguyên không hỗ trợ HEAD; không chứng minh request ghi |
| GET trả `429 Too Many Requests` | Có | Cần giảm tốc, không tự bỏ rate limit |
| GET trả `500 Internal Server Error` | Có | Lỗi server, chưa đủ kết luận handler đã ghi gì |
| Client bị timeout trước response | Không nhất thiết | Kết quả truyền tải chưa rõ, chưa nhận status hợp lệ |
| TLS certificate error | Không, nếu chưa thiết lập HTTP | Lỗi bảo mật kết nối, không phải status của GET |

## 10. Safety và bảo mật: hai bài toán khác nhau

Một request GET safe vẫn có thể đọc dữ liệu nhạy cảm. Nếu API trả hồ sơ riêng tư cho người không được phép, đó là **lỗi phân quyền**, dù method vẫn safe. Ngược lại, một POST xác nhận đơn hàng được xác thực đúng vẫn **không safe** vì chính client đã yêu cầu thay đổi trạng thái.

Những nguyên tắc cần đặt cạnh thuộc tính safe:

1. **Authentication:** xác định ai đang truy cập tài nguyên.
2. **Authorization:** kiểm tra người gọi có quyền đọc hoặc thay đổi đúng resource không.
3. **HTTPS/TLS:** bảo vệ đường truyền; GET không tự mã hóa dữ liệu.
4. **CORS:** kiểm soát cách JavaScript cross-origin truy cập response theo chính sách trình duyệt; CORS không thay thế phân quyền server.
5. **CSRF:** đặc biệt nguy hiểm nếu backend đặt thao tác ghi sau GET. Browser có thể gửi cross-site request dù script không đọc được response; server phải giữ safe method không gây thay đổi và bảo vệ các unsafe operations.
6. **Caching:** response cá nhân cần `Cache-Control` và cache key phù hợp; safe GET không đồng nghĩa dữ liệu được phép chia sẻ.
7. **URL privacy:** query của GET thường xuất hiện trong history, log, analytics và nơi chia sẻ link; tránh đưa password, token hoặc dữ liệu quá nhạy cảm vào URL.
8. **Observability:** có thể ghi metrics/log mà không biến GET thành unsafe, nhưng kiểm soát dữ liệu được ghi và quyền xem log.

### 10.1. GET không phải cách thay thế cơ chế chống CSRF

Nếu backend cho phép `GET /users/me/delete` xóa tài khoản, một thẻ HTML hoặc link do bên thứ ba tạo có thể làm trình duyệt gửi GET mà không có ý định xóa của người dùng. **Việc phương thức được chuẩn định nghĩa là safe không tự bảo vệ handler sai chuẩn khỏi CSRF**.

Cách xử lý đúng: server **không** thực hiện xóa qua GET; thao tác xóa được đưa sang method unsafe, kiểm tra xác thực/quyền và triển khai kiểm soát CSRF phù hợp với mô hình cookie/browser. CORS không phải biện pháp duy nhất chống CSRF.

### 10.2. Sự cố thông tin riêng tư với HEAD

HEAD không gửi response content nhưng có thể trả `Content-Length`, `Content-Type`, `ETag` hoặc `Last-Modified`. Những metadata này có thể tiết lộ sự tồn tại, kích thước hay phiên bản của tài nguyên. Server vẫn phải áp dụng authorization phù hợp. **Safe không có nghĩa “ai cũng được gọi”**.

### 10.3. TRACE safe về method nhưng có thể bị vô hiệu hóa

TRACE được coi safe theo ngữ nghĩa HTTP, song có nguy cơ phản chiếu thông tin header nhạy cảm; nhiều server chủ động từ chối method này. Không dùng TRACE để thử đưa token, cookie hoặc dữ liệu riêng tư vào echo response. Việc một method safe bị từ chối bằng `403`/`405` không có nghĩa chuẩn HTTP không coi method đó là safe.

## 11. Hành trình HTTP/1.1, HTTP/2, HTTP/3 không đổi ngữ nghĩa safe

Một phương thức HTTP có **ngữ nghĩa thống nhất giữa các phiên bản giao thức**, dù cách định dạng request khác nhau.

| Phiên bản | Cách biểu diễn method | Ví dụ |
|---|---|---|
| HTTP/1.1 | Request line bằng văn bản | `GET /products/42 HTTP/1.1` |
| HTTP/2 | Pseudo-header `:method` và các frame/stream trên TCP | `:method = GET` |
| HTTP/3 | Method/URI qua HTTP streams trên QUIC | `:method = GET` |

Ví dụ ý nghĩa metadata HTTP/2/HTTP/3:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /products/42
accept = application/json
```

Trong HTTP/1.1, một request GET có thể được gửi và response nhận về trên một TCP connection được tái sử dụng; HTTP/2 cho phép nhiều stream cùng kết nối TCP; HTTP/3 dùng QUIC. **Không giao thức nào biến GET thành lệnh ghi chỉ vì nó chạy trên TCP hay QUIC**.

Khi phân tích lỗi, phải tách tầng:

```text
DNS/Connection/TLS hoặc QUIC lỗi
  → có thể chưa có HTTP response nào

HTTP status 301/302/304/404/429/500
  → đã có response HTTP, đọc status và headers

Ứng dụng xử lý GET nhưng ghi nghiệp vụ
  → lỗi thiết kế/triển khai ngữ nghĩa method
```

**Chú ý:** Một lỗi kết nối không nói client đã/không đã làm thay đổi dữ liệu; với request safe được triển khai đúng, thay đổi trạng thái nghiệp vụ không phải tác động được yêu cầu ngay từ đầu. Nếu hệ thống vẫn thay đổi dữ liệu do GET, cần sửa thiết kế, không che lỗi bằng retry policy.

## 12. Ví dụ thực hành với cURL

Các host `example.com` và `api.example.com` trong ví dụ chỉ mang tính minh họa; không khẳng định endpoint đang tồn tại. Thực hành trên tài nguyên test hoặc API do nhóm kiểm soát.

### 12.1. GET đọc representation

```bash
# -i hiện status, headers và body
curl -i 'https://api.example.com/products/42'

# Chỉ yêu cầu JSON
curl -i -H 'Accept: application/json' \
  'https://api.example.com/products/42'
```

GET không cần `-X GET`. Khi đọc kết quả, kiểm tra `Content-Type`, status và `Cache-Control`; **không suy tính safe từ status**.

### 12.2. HEAD kiểm tra metadata mà không nhận body

```bash
# -I (hay --head) gửi HEAD thật
curl -I 'https://api.example.com/products/42'
```

`curl -I` khác `curl -i`: `-I` gửi HEAD, `-i` chỉ yêu cầu hiển thị response headers và mặc định vẫn gửi GET. Nếu HEAD trả `Content-Length` khác 0, client vẫn **không tải body theo ngữ nghĩa HEAD**.

### 12.3. OPTIONS hỏi khả năng giao tiếp

```bash
curl -i -X OPTIONS \
  'https://api.example.com/products/42'
```

Ví dụ response có thể công bố `Allow: GET, HEAD, OPTIONS`. Nhưng `Allow` không cấp quyền cho client thực hiện các method khác; chỉ cho biết tập method mà resource hỗ trợ.

### 12.4. Thử conditional GET và redirect

```bash
# Chỉ gửi ETag nếu đã lấy được từ response trước
curl -i -H 'If-None-Match: "product-v8"' \
  'https://api.example.com/products/42'

# Xem redirect nhưng không tự động thực hiện request tiếp theo
curl -i -v 'https://api.example.com/catalog/latest'
```

Với conditional GET, `304` có thể cho biết representation trong cache còn hợp lệ. Nó không phải một thao tác thay đổi trạng thái. Dùng `curl -L` khi đã xác định chính sách redirect và muốn theo đích; khi debug, quan sát từng status/`Location`.

### 12.5. Phản ví dụ thao tác không safe: không thực thi bằng GET

```http
GET /orders/42?do=cancel HTTP/1.1
Host: api.example.com

```

Đây là **ví dụ về điều KHÔNG nên triển khai**. Không gửi request này vào hệ thống thật để “kiểm tra có safe không”. Nếu API lỡ có handler hủy đơn bằng GET, cần sửa server để từ chối/không thực thi hành động qua method safe và chuyển sang hợp đồng unsafe có xác thực, phân quyền và biện pháp chống gửi trùng.

Trong Windows PowerShell 5.1, dùng `curl.exe` nếu cần gọi cURL thật thay vì alias `curl`. Ký tự `\` để nối dòng trong ví dụ phù hợp shell Unix; trên PowerShell có thể viết lệnh trên một dòng.

## 13. Ví dụ Java HttpClient (Java 11+) cho các method safe

Java `java.net.http.HttpClient` có API hỗ trợ GET trực tiếp, HEAD/OPTIONS qua phương thức tùy chỉnh không có request body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SafeMethodExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI uri = URI.create("https://api.example.com/products/42");

        HttpRequest getRequest = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> getResponse = client.send(
                getRequest, HttpResponse.BodyHandlers.ofString());

        System.out.println("GET status: " + getResponse.statusCode());
        System.out.println("GET body: " + getResponse.body());

        HttpRequest headRequest = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> headResponse = client.send(
                headRequest, HttpResponse.BodyHandlers.discarding());

        System.out.println("HEAD status: " + headResponse.statusCode());
        System.out.println("HEAD ETag: " + headResponse.headers()
                .firstValue("ETag").orElse("(absent)"));

        HttpRequest optionsRequest = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> optionsResponse = client.send(
                optionsRequest, HttpResponse.BodyHandlers.discarding());

        System.out.println("OPTIONS status: " + optionsResponse.statusCode());
        System.out.println("Allow: " + optionsResponse.headers()
                .firstValue("Allow").orElse("(absent)"));
    }
}
```

**Những điểm cần phân tích:**

1. `GET()` đặt method GET; theo chuẩn, client không yêu cầu thay đổi trạng thái tài nguyên.
2. `method("HEAD", noBody())` tạo HEAD không có request body và không mong response content.
3. `method("OPTIONS", noBody())` hỏi metadata giao tiếp; response không bắt buộc có `Allow` trừ các trường hợp đặc thù như `405`.
4. `BodyHandlers.discarding()` giúp xử lý response HEAD/OPTIONS khi chương trình chỉ quan tâm status và headers. Nếu OPTIONS trả một representation cần đọc, có thể dùng `BodyHandlers.ofString()` theo `Content-Type`.
5. `Redirect.NEVER` hữu ích khi cần quan sát `3xx` trước khi client quyết định theo `Location`.
6. `send(...)` có thể ném `IOException` hoặc `InterruptedException` trước khi có HTTP response. Khi đó **không có status code hợp lệ** để đọc từ `HttpResponse`.

**Lưu ý:** Ví dụ chỉ minh họa cách gửi method safe; URI giả định không bảo đảm kết nối thật. “Ứng dụng chỉ gửi GET/HEAD/OPTIONS” **không chứng minh server đã thiết kế đúng**, vì handler vẫn có thể thực hiện một hành động ghi trái ngữ nghĩa chuẩn.

## 14. Bảng chẩn đoán các hiểu lầm về safety

| Hiện tượng hoặc phát biểu | Vấn đề chính | Cách xử lý đúng |
|---|---|---|
| “GET có ghi access log, vậy GET không safe.” | Nhầm tác dụng phụ vận hành với thay đổi do client yêu cầu | GET vẫn safe nếu chỉ yêu cầu đọc |
| “API xóa đơn bằng GET nhưng trả 200 nên hợp lệ.” | Nhầm status thành công với thuộc tính method | Chuyển hành động xóa/hủy sang method unsafe |
| “HEAD không trả body nên có thể dùng để xác nhận giao dịch.” | Nhầm không có body với không có tác động | HEAD phải giữ ngữ nghĩa đọc tương ứng GET |
| “OPTIONS có Allow: DELETE nên tôi được phép xóa.” | Nhầm capability với authorization | Server kiểm tra quyền cho DELETE thực tế |
| “TRACE là safe nên không cần kiểm soát bảo mật.” | Safe không đồng nghĩa bí mật/an toàn dữ liệu | Hạn chế TRACE và không echo header nhạy cảm |
| “POST /search chỉ đọc nên HTTP coi POST là safe.” | Nhầm implementation với thuộc tính chuẩn của method | POST không được phân loại safe |
| “PUT idempotent nghĩa là safe.” | Idempotency khác safety | PUT có thể thay đổi tài nguyên; không tự phát |
| “GET safe nên response luôn cacheable.” | Nhầm safety với cacheability | Xem `Cache-Control`, `Vary`, xác thực và status |
| “GET sau redirect có thể thực hiện thanh toán vì đã đến URI mới.” | Redirect không thay đổi ngữ nghĩa GET | Không cho safe method thực hiện giao dịch |
| “Retry GET không bao giờ tốn tài nguyên.” | Safe không có nghĩa miễn phí | Đặt timeout, backoff, rate limit |
| “GET có `304` tức server đã sửa tài nguyên.” | Nhầm xác thực cache với cập nhật trạng thái | `304` báo điều kiện cache, không có response content |
| “GET lỗi TLS là HTTP 500.” | Nhầm tầng transport với HTTP | Phân biệt lỗi kết nối và response status |
| “GET có `?action=delete` thì action nằm trong URL nên hợp lệ.” | Query không thay đổi method semantics | Server phải chặn hành động unsafe dưới GET |
| “CORS ngăn JavaScript đọc response, vậy GET không chạy.” | CORS và hành động server là hai cơ chế khác nhau | Không đặt thao tác ghi sau GET; kiểm tra server logs |

### 14.1. Quy trình review một API có vẻ “không safe”

1. **Đọc method và URI:** endpoint có dùng GET/HEAD/OPTIONS/TRACE không?
2. **Đọc hợp đồng:** client đang yêu cầu xem, tra cứu, lấy metadata hay đang chủ ý hủy, ghi, gửi, xác nhận?
3. **Xem tác động nghiệp vụ:** có thay đổi tài nguyên, phát giao dịch hoặc gửi tác động sang hệ thống khác không?
4. **Tách tác dụng phụ vận hành:** access log, cache warming và metrics không tự biến một GET thành phương thức unsafe.
5. **Kiểm tra môi trường tự động:** nếu bot/link checker/prefetch vô tình gọi URL thì có thay đổi dữ liệu không?
6. **Kiểm tra response/status:** `200`, `304` hoặc `500` không đủ kết luận thuộc tính safe.
7. **Kiểm tra cache/redirect:** endpoint có hành vi lạ khi request được phục vụ từ cache hoặc tự động follow redirect không?
8. **Kiểm tra quyền và CSRF:** unsafe operation có được bảo vệ bằng method, authentication, authorization và chống CSRF phù hợp không?
9. **Sửa hợp đồng server:** không chỉ đổi method ở frontend; handler GET/HEAD phải **không thực hiện thao tác ghi được yêu cầu**.
10. **Kiểm tra lại trong test:** dùng tài nguyên thử nghiệm, test idempotence/safety theo tác động nghiệp vụ, không chạy thao tác phá hủy trên production.

## 15. Tình huống tự kiểm tra

**Câu 1.** Server ghi access log và metrics mỗi lần nhận `GET /catalog`. Phương thức GET có mất thuộc tính safe không?

*Đáp án:* Không. Client chỉ yêu cầu đọc. Ghi log/metrics là tác dụng phụ nội bộ mà client không yêu cầu.

**Câu 2.** `GET /orders/42?do=cancel` hủy đơn khi được gọi. Đây có phải một GET safe vì method ghi trên wire là GET không?

*Đáp án:* GET được **định nghĩa** là safe, nhưng handler đã **vi phạm** ngữ nghĩa ấy. Server phải vô hiệu hóa hành động ghi khi method safe được dùng.

**Câu 3.** Vì PUT là idempotent, có thể coi PUT safe và để crawler tự động gọi không?

*Đáp án:* Không. PUT có thể thay đổi trạng thái tài nguyên dù lặp lại có tác động được yêu cầu như một lần.

**Câu 4.** `POST /search` chỉ đọc database và trả kết quả. HTTP có xếp POST vào nhóm safe không?

*Đáp án:* Không. POST không thuộc những method được chuẩn định nghĩa là safe, dù một endpoint cụ thể có thể chỉ đọc.

**Câu 5.** Client gửi HEAD và thấy `Content-Length: 5242880` nhưng không nhận 5 MiB body. Có phải server xử lý sai hoặc method đã gây cập nhật?

*Đáp án:* Không. HEAD trả metadata của GET tương ứng, nhưng không gửi response content. `Content-Length` có thể mô tả độ dài body GET tương ứng.

**Câu 6.** OPTIONS trả `Allow: GET, PATCH, DELETE`. Caller không có quyền xóa vẫn bị `403` khi DELETE. Có mâu thuẫn không?

*Đáp án:* Không. Allow công bố method resource hỗ trợ, không cấp quyền nghiệp vụ cho caller.

**Câu 7.** GET safe có phải luôn trả cùng dữ liệu sau hai lần gọi không?

*Đáp án:* Không. Tài nguyên có thể được cập nhật bởi request khác giữa hai lượt. Safety không hứa snapshot bất biến.

**Câu 8.** GET dùng `If-None-Match` và nhận `304 Not Modified`. Đây có phải “ghi lại cache” như hành động nghiệp vụ mà client yêu cầu không?

*Đáp án:* Không. Conditional GET phục vụ kiểm tra phiên bản và tái sử dụng representation theo cơ chế cache; method vẫn mang ngữ nghĩa đọc.

**Câu 9.** Một trình preview link gọi GET để lấy tiêu đề. Server tự động gửi email xác nhận đăng ký từ GET đó. Ai chịu trách nhiệm sửa?

*Đáp án:* Chủ sở hữu resource/server phải bảo đảm request safe không kích hoạt hành động gửi email được client chủ ý yêu cầu. Không thể đổ trách nhiệm cho công cụ preview chỉ vì nó gửi GET.

**Câu 10.** TRACE safe nhưng server trả `405`. Có phải chuẩn yêu cầu mọi API phải bật TRACE?

*Đáp án:* Không. Safe không đồng nghĩa method bắt buộc được hỗ trợ. TRACE thường bị hạn chế do rủi ro phản chiếu header nhạy cảm.

**Câu 11.** GET safe nên client có thể retry hàng nghìn lần không giới hạn khi timeout?

*Đáp án:* Không. Retry vẫn có chi phí và giới hạn tài nguyên/quota; cần timeout, backoff và tôn trọng rate limit. Safe không bảo đảm response bất biến.

**Câu 12.** GET có cookie xác thực và đọc dữ liệu bí mật. Nó vẫn safe nhưng có thể bị rò rỉ không?

*Đáp án:* Có. Safety chỉ nói về tác động client yêu cầu, không thay thế TLS, authentication, authorization, CORS hay chính sách cache.

**Câu 13.** Sau POST tạo đơn hàng, server `303 See Other` đến `GET /orders/123`. Refresh trang GET có nên tạo thêm đơn hàng không?

*Đáp án:* Không. GET chỉ đọc đơn hàng đã tạo. Đây là tinh thần của mẫu POST/Redirect/GET.

**Câu 14.** Một GET thất bại vì DNS. Có thể báo người dùng “server trả 500” không?

*Đáp án:* Không. Nếu chưa có HTTP response thì không có status code HTTP. DNS failure là lỗi tầng kết nối.

**Câu 15.** GET trả `200` nhưng âm thầm tăng số dư tài khoản mỗi lần gọi. Có thể coi đó là “tác dụng phụ vận hành” không?

*Đáp án:* Không nếu đây là biến đổi trạng thái tài khoản/tiền mang ý nghĩa nghiệp vụ mà request GET kích hoạt. Server đang vi phạm ngữ nghĩa safe của GET.

## 16. Ghi nhớ để áp dụng

**Safe = ngữ nghĩa method không yêu cầu thay đổi trạng thái nghiệp vụ trên server.** Nó không có nghĩa không có access log, metric, cache warming hay tính toán nội bộ. Theo RFC 9110, **GET, HEAD, OPTIONS và TRACE** được định nghĩa safe. **PUT/DELETE idempotent nhưng không safe**; **POST/PATCH không mặc định idempotent**. **Safe và cacheable cũng không đồng nghĩa.**

Thuộc tính này bảo vệ tính dự đoán được của toàn bộ hệ sinh thái HTTP: trình duyệt, crawler, link preview, proxy, cache, monitoring và client retry có thể thực hiện các hành động đọc mà không vô tình kích hoạt thao tác nghiệp vụ. **Nếu một URI dùng query như `?do=delete`, server chịu trách nhiệm chặn thao tác ghi khi method safe được sử dụng**, không thể chỉ dựa vào quy ước rằng “người dùng sẽ không nhấn nhầm”.

Khi xây và kiểm tra API, hãy bắt đầu từ **mục đích request và tài nguyên đích**, rồi xem method, status, headers, body, cache/redirect và lỗi mạng. Kết quả `200` không chứng minh một handler thực thi đúng safety; HTTP client và các thành phần trung gian chỉ có thể khai thác ngữ nghĩa safe đáng tin cậy khi server tuân thủ hợp đồng chuẩn.

### Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics, mục 9.2.1 Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): định nghĩa safe, tác dụng phụ và trách nhiệm không đặt hành động unsafe sau method safe.
- [RFC 9110 — mục 9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): so sánh safety và idempotence.
- [RFC 9110 — mục 9.2.3 Methods and Caching](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.3): khả năng cache của các phương thức.
- [RFC 9110 — mục 9.3 Method Definitions](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3): GET, HEAD, POST, PUT, DELETE, CONNECT, OPTIONS và TRACE.
- [RFC 9110 — mục 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): cách đọc status code trong hành trình request-response.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, validation, `Cache-Control`, `Vary` và quy tắc caching.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): cùng ngữ nghĩa HTTP trên các phiên bản giao thức.
