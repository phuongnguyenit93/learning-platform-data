# Máy chủ gốc (origin server) và nơi xử lý yêu cầu cuối cùng

Trong mô hình HTTP request–response, **client** khởi tạo yêu cầu đến một tài nguyên, còn **origin server (máy chủ gốc)** là thành phần có thẩm quyền tạo ra phản hồi cho tài nguyên đích đó. Khi người dùng mở một trang web, dữ liệu trả về có thể đến từ một máy chủ ứng dụng; khi ứng dụng gọi API, origin server có thể chạy một dịch vụ xử lý nghiệp vụ.

Trong thực tế, giữa client và origin server thường có CDN, reverse proxy, API gateway hoặc load balancer. Vì vậy, để hiểu hành trình HTTP từ URL đến response, cần phân biệt **server có thẩm quyền đối với tài nguyên** với **server trực tiếp trả dữ liệu qua kết nối tới client**. Hai vai trò này có thể trùng nhau hoặc khác nhau.

## 1. Origin server là gì?

Một **origin server** là chương trình có khả năng tạo **phản hồi có thẩm quyền** cho một *target resource* (tài nguyên mà HTTP request hướng đến). Phản hồi đó có thể là nội dung thành công, thông báo tài nguyên không tồn tại, kết quả xác thực/ủy quyền, redirect, kết quả kiểm tra cache hoặc một lỗi trong quá trình xử lý.

Ví dụ, client gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Với URL đầy đủ `https://api.example.test/v1/products/42`, hệ thống phụ trách tài nguyên này có thể tạo phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

Ở góc nhìn này, origin server là bên **xác định ý nghĩa và biểu diễn của `/v1/products/42`**, áp dụng quy tắc nghiệp vụ và quyết định trả `200`, `404` hay một status phù hợp khác. Origin server không nhất thiết là máy đang lưu toàn bộ dữ liệu: nó có thể đọc database, dùng cache nội bộ hoặc gọi dịch vụ khác để hoàn thiện câu trả lời.

### “Origin” trong URL khác với “origin server”

Hai khái niệm có liên hệ nhưng không đồng nghĩa:

- **Web origin** là bộ ba **scheme + host + port** của URL. Chẳng hạn `https://api.example.test:443` và `https://app.example.test:443` là hai origin khác nhau. Trong ngữ cảnh trình duyệt, khái niệm này đặc biệt quan trọng với same-origin policy và CORS.
- **Origin server** là **vai trò của phần mềm HTTP** có thẩm quyền tạo phản hồi cho tài nguyên đích. Nhiều tiến trình hoặc máy chủ vật lý có thể cùng đảm nhiệm vai trò origin server cho cùng một dịch vụ.

Vì thế không nên suy ra rằng “một origin = một máy chủ vật lý”, “origin luôn là database”, hoặc “origin server luôn trực tiếp kết nối với trình duyệt”.

> **Cốt lõi:** Origin server là bên tạo phản hồi có thẩm quyền đối với tài nguyên đích. “Nơi xử lý yêu cầu cuối cùng” ở đây nói về **trách nhiệm xử lý ở tầng HTTP**; ứng dụng tại origin vẫn có thể ủy nhiệm công việc cho database hoặc các dịch vụ khác.

## 2. Vị trí của origin trong hành trình HTTP

Một hệ thống phổ biến có chuỗi thành phần như sau:

```mermaid
flowchart LR
    C["Client\nTrình duyệt / Mobile / Service"] --> E["CDN / Reverse proxy\nCó thể có cache"]
    E --> G["Load balancer / API gateway\nĐịnh tuyến, kiểm soát truy cập"]
    G --> O["Origin server\nHTTP handler + nghiệp vụ"]
    O --> D[("Database / Cache nội bộ")]
    O --> S["Dịch vụ downstream"]
    D --> O
    S --> O
    O --> G
    G --> E
    E --> C
```

Sơ đồ minh họa một kiến trúc có thể gặp; **không phải mọi hệ thống đều có tất cả thành phần**. Ngoài ra, mạng thực tế có thể có nhiều origin instance, nhiều tầng proxy hoặc một tiến trình đảm nhận nhiều vai trò.

Có hai khả năng quan trọng:

1. **Request đến origin:** proxy chuyển tiếp request, origin xử lý và tạo response, rồi response quay ngược qua các trung gian về client.
2. **Request không đến origin:** cache tại CDN/proxy đã có biểu diễn còn dùng được và trả response trực tiếp; hoặc gateway chặn request từ trước vì không hợp lệ/không được phép. Origin không nhất thiết biết request này tồn tại.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as CDN / Reverse proxy
    participant O as Origin server

    C->>P: GET /v1/products/42
    alt Cache HIT, response còn fresh
        P-->>C: 200 OK (bản sao đã cache)
        Note over O: Origin không nhận request lần này
    else Cache MISS hoặc cần kiểm tra lại
        P->>O: GET /v1/products/42
        O-->>P: 200 OK + dữ liệu hoặc 304
        P-->>C: Response phù hợp với cache / client
    end
```

**Response do client nhận** có thể được tạo nguyên thủy ở origin, lấy lại từ cache hoặc do proxy/gateway tạo. Nhìn vào status `200` một mình không đủ để khẳng định request vừa chạy tới ứng dụng origin.

## 3. Phân biệt origin server với các thành phần trung gian

| Thành phần | Vai trò chính | Có thể trả response mà không gọi origin? |
| --- | --- | --- |
| **Client** | Tạo HTTP request và tiêu thụ HTTP response | Không phải bên phục vụ tài nguyên trong lượt gọi đang xét |
| **Forward proxy** | Đại diện phía client, chuyển request đến server đích | Có thể, ví dụ từ cache hoặc khi từ chối yêu cầu |
| **Reverse proxy** | Đứng trước một hoặc nhiều backend; nhận request rồi định tuyến | Có thể, từ cache, redirect, lỗi định tuyến hoặc trang lỗi |
| **CDN edge** | Phục vụ nội dung gần client, thường có cache và quy tắc edge | Có thể, đặc biệt khi cache HIT |
| **Load balancer** | Phân phối lưu lượng tới các server đáp ứng yêu cầu | Có thể trả lỗi riêng khi không có backend khả dụng |
| **API gateway** | Định tuyến API; có thể xác thực, kiểm tra quota, chuyển đổi request | Có thể trả `401`, `403`, `429` và các lỗi khác trước origin |
| **Origin server** | Tạo phản hồi có thẩm quyền cho tài nguyên đích | Là nơi xử lý có thẩm quyền, có thể gọi thêm tài nguyên downstream |

Tên gọi mô tả **vai trò đối với một request cụ thể**. Ví dụ, `Order Service` là origin server của `GET /orders/123`; khi nó gửi `GET /stock/42` đến `Inventory Service`, nó trở thành **client** của request mới và `Inventory Service` là origin server đối với tài nguyên tồn kho.

Cũng cần phân biệt **ứng dụng có logic nghiệp vụ** với **vai trò origin server ở giao thức HTTP**. Một API gateway có thể thực sự tự xử lý và tạo dữ liệu cuối cùng cho một tài nguyên, thay vì chỉ chuyển tiếp; khi đó chính nó có thể thực hiện vai trò origin server cho tài nguyên ấy.

## 4. Origin server được chọn thế nào từ URL?

Client thường bắt đầu bằng URL:

```text
https://api.example.test:443/v1/products/42?locale=vi
└─scheme─┘└────host──────┘ port └────path─────┘└query┘
```

- **Scheme** `https` yêu cầu giao tiếp bảo mật qua TLS; `http` không bảo vệ nội dung bằng TLS theo mặc định.
- **Host** xác định tên đích. DNS có thể phân giải host thành địa chỉ của CDN, proxy, load balancer hoặc server trực tiếp, chứ không nhất thiết là IP của tiến trình origin.
- **Port** chỉ đầu mối kết nối; port mặc định là `443` cho HTTPS và `80` cho HTTP.
- **Path** `/v1/products/42` xác định tài nguyên trong phạm vi dịch vụ.
- **Query** `locale=vi` truyền tham số cho việc xử lý hoặc chọn biểu diễn. Phần fragment `#...` không được gửi trong HTTP request.

Với HTTP/1.1, request thông thường đến origin thường thể hiện path/query tại *request target* cùng header `Host`:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json

```

Đối với HTTP/2 hoặc HTTP/3, thông tin tương đương được truyền qua các trường như `:method`, `:scheme`, `:authority` và `:path` trong cơ chế framing của giao thức. Ta không đọc một dòng mở đầu `GET ... HTTP/1.1` trên đường truyền HTTP/2/3 như trong ví dụ văn bản.

Trong HTTPS, **SNI** trong giai đoạn TLS thường hỗ trợ chọn chứng chỉ/đích TLS, còn **Host** hoặc **`:authority`** giúp HTTP server định tuyến theo authority của request. Chúng có chức năng khác nhau. Reverse proxy phải xác định cách tin cậy và kiểm tra các giá trị định tuyến, tránh mặc nhiên dùng mọi header do client gửi làm căn cứ cho URL nhạy cảm.

### Minh họa định tuyến tại gateway

Giả sử gateway tiếp nhận `api.example.test`:

| Điều kiện request | Backend được chọn | Thành phần có thẩm quyền với tài nguyên |
| --- | --- | --- |
| `GET /v1/products/42` | Product Service | Product Service |
| `POST /v1/orders` | Order Service | Order Service |
| `GET /v1/inventory/42` | Inventory Service | Inventory Service |
| `GET /unknown` | Gateway tự trả `404` nếu không có route | Không tới backend tương ứng |

Bảng chỉ là cấu hình giả định. Quy tắc định tuyến có thể dựa trên host, path, method, version, header và chính sách triển khai. Điều quan trọng là **client có thể thấy cùng một hostname** trong khi phía sau có nhiều origin service phục vụ các tài nguyên khác nhau.

## 5. Những bước xử lý thực tế tại origin

Xét một API `GET /v1/products/42`. Tại lớp origin (hoặc phần nào ở gateway, tùy kiến trúc), ứng dụng thường đi qua các bước:

1. **Nhận request:** HTTP server đọc method, target URI, header và body nếu có; kiểm tra thông điệp có hợp lệ ở mức giao thức hay không.
2. **Xác định route:** kết hợp host/path/method để chọn handler. Không tìm được tài nguyên có thể trả `404 Not Found`; route tồn tại nhưng method không được hỗ trợ có thể trả `405 Method Not Allowed` với header `Allow`.
3. **Xác thực và phân quyền:** kiểm tra session, bearer token hoặc phương án phù hợp. Thường dùng `401` cho yêu cầu cần thông tin xác thực hợp lệ; `403` khi hiểu yêu cầu nhưng từ chối thực hiện. Cần có chính sách tránh tiết lộ sự tồn tại của tài nguyên nhạy cảm.
4. **Kiểm tra định dạng và dữ liệu đầu vào:** đọc `Content-Type` của request body, parse JSON nếu có, kiểm tra schema và ràng buộc; có thể trả `400`, `413`, `415` hoặc `422` theo loại lỗi và hợp đồng API.
5. **Thực hiện nghiệp vụ:** đọc hoặc cập nhật dữ liệu, giao tiếp database hay các dịch vụ khác; các phụ thuộc này không làm thay đổi vai trò origin đối với request ban đầu.
6. **Chọn biểu diễn:** xem `Accept`, `Accept-Language`, `Accept-Encoding` và khả năng của server; quyết định định dạng và nội dung trả về.
7. **Tạo response:** đặt status code, các header phù hợp và body nếu status/method cho phép; ví dụ `200` + JSON, `201` + `Location`, hoặc `204` không có body.
8. **Gửi response:** dữ liệu đi về client, có thể qua các trung gian. Server/proxy quyết định cách quản lý kết nối, luồng và truyền dữ liệu theo phiên bản HTTP.

Không có thứ tự cứng áp dụng cho mọi framework; bước xác thực hoặc chọn route có thể chạy ở gateway, middleware hoặc origin. **Trách nhiệm cuối cùng về dữ liệu và quyền truy cập phải được xác định rõ**, tránh mặc nhiên cho rằng gateway đã kiểm tra tất cả.

### Kết quả “xử lý cuối cùng” không nhất thiết là JSON

Origin có thể trả HTML, ảnh, file tải về, byte stream, JSON, XML hoặc chỉ header. Nó cũng có thể tạo phản hồi *không có representation body*, ví dụ:

- `204 No Content` sau khi cập nhật thành công mà không cần trả body.
- `304 Not Modified` cho yêu cầu có điều kiện: client/cache có thể dùng lại biểu diễn đang lưu.
- Response đối với method `HEAD`: header tương ứng với `GET`, nhưng **không có body**.
- Một status lỗi, như `404 Not Found` hoặc `503 Service Unavailable`.

Vì vậy “origin xử lý xong” nghĩa là đã **quyết định response có ý nghĩa đối với tài nguyên**, không phải lúc nào cũng “truy vấn database rồi trả 200 JSON”.

## 6. Đọc request và response được tạo tại origin

### Trường hợp A: Lấy tài nguyên thành công

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Language: vi
Cache-Control: public, max-age=60
ETag: "p42-v7"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

Phân tích:

| Thành phần | Điều origin quyết định |
| --- | --- |
| Method `GET` | Lấy biểu diễn tài nguyên; về mặt ngữ nghĩa HTTP, GET là method **safe** và **idempotent** |
| `Accept: application/json` | Chọn biểu diễn JSON nếu hỗ trợ; không thể thỏa mãn có thể trả `406 Not Acceptable` |
| `Content-Type` | Thông báo kiểu dữ liệu của response body |
| `Content-Language` | Mô tả ngôn ngữ của biểu diễn đã chọn |
| `ETag` | Cung cấp validator để client/cache kiểm tra phiên bản biểu diễn |
| `Cache-Control` | Đưa ra quy tắc cache; `public, max-age=60` phù hợp dữ liệu công khai có thể chia sẻ trong ví dụ này |
| `Vary` | Báo cho cache rằng header `Accept-Language` ảnh hưởng đến biến thể phản hồi |
| Body | Biểu diễn tài nguyên, ở đây là JSON |

Trong trường hợp sản phẩm có giá riêng theo từng người dùng hoặc thông tin nhạy cảm, quy tắc `public` có thể **không phù hợp**; origin cần chọn chỉ thị cache đáp ứng đúng yêu cầu riêng tư, chẳng hạn `private` hoặc `no-store` tùy trường hợp.

### Trường hợp B: Tạo tài nguyên mới

Client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"productId":42,"quantity":1}
```

Nếu xử lý thành công, origin có thể trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/123
Content-Type: application/json

{"id":123,"status":"created"}
```

`Content-Type` trong **request** mô tả body client gửi; `Accept` thông báo dạng response muốn nhận. `201 Created` xác nhận một hoặc nhiều tài nguyên đã được tạo; `Location` thường chỉ định tài nguyên chính mới tạo. API thực tế còn cần xác thực, phân quyền, chống tạo trùng khi retry và kiểm tra tính hợp lệ của dữ liệu.

### Trường hợp C: Request hợp lệ về HTTP nhưng không được đáp ứng

Origin có thể phản hồi:

- `404 Not Found` nếu tài nguyên đích không có hoặc chính sách không muốn tiết lộ rằng nó tồn tại.
- `405 Method Not Allowed` khi method không được cho phép đối với tài nguyên đích, kèm `Allow`.
- `406 Not Acceptable` nếu không có biểu diễn phù hợp với các ưu tiên `Accept` mà origin có thể cung cấp.
- `415 Unsupported Media Type` nếu định dạng của request body không được hỗ trợ, chẳng hạn client gửi XML trong khi endpoint chỉ nhận JSON.
- `422 Unprocessable Content` khi cú pháp và media type được hiểu nhưng dữ liệu không thể xử lý theo quy tắc của endpoint.
- `500 Internal Server Error` khi xảy ra sự cố không mong đợi tại thành phần xử lý.

**Các mã này là HTTP response**, cho thấy request đã được một thành phần HTTP xử lý đủ để sinh ra thông điệp trả lời. Không nên nhầm với lỗi DNS, lỗi TLS hoặc mất kết nối khi **chưa có HTTP response**.

## 7. Ví dụ Java: viết một origin endpoint đơn giản

Trong ứng dụng sử dụng Spring Boot/Spring Web, lớp controller có thể là điểm xử lý cuối cùng ở tầng HTTP cho tài nguyên sản phẩm. Ví dụ sau là minh họa chạy trong một dự án **đã có dependency Spring Web**:

```java
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/products")
public class ProductController {
    private final Map<Long, Product> products = Map.of(
        42L, new Product(42L, "Bình giữ nhiệt", 250000L)
    );

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Product> getProduct(@PathVariable long id) {
        Product product = products.get(id);

        if (product == null) {
            return ResponseEntity.notFound().build();
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.maxAge(60, TimeUnit.SECONDS).cachePublic())
            .body(product);
    }

    public record Product(long id, String name, long priceVnd) {}
}
```

Khi HTTP request `GET /v1/products/42` được định tuyến tới controller, handler đọc dữ liệu và trả `200` cùng JSON (Spring chuyển đối tượng `Product` thành JSON khi bộ chuyển đổi JSON phù hợp được cấu hình). Với ID không có trong `products`, handler trả `404`. `Cache-Control` cho phép cache công khai trong 60 giây đối với dữ liệu minh họa không chứa thông tin cá nhân.

Ở sản phẩm thực tế, dữ liệu thường đến từ repository/service thay cho `Map` trong bộ nhớ. Auth, validation, exception handling, metrics và cấu hình cache có thể nằm ở middleware hoặc tầng khác. Controller không tự điều khiển việc thiết lập TCP/TLS hoặc lựa chọn HTTP/1.1–HTTP/2–HTTP/3; web server/framework và hạ tầng đảm nhiệm những phần đó.

### Quan sát request bằng curl

Sử dụng địa chỉ minh họa; thay bằng host API thực tế khi thực hành:

```bash
# Hiện response status, header và body
curl --include https://api.example.test/v1/products/42

# Gửi yêu cầu thương lượng nội dung
curl --include \
  --header 'Accept: application/json' \
  --header 'Accept-Language: vi' \
  https://api.example.test/v1/products/42

# Xem thêm trao đổi ở mức client và kết nối (không ghi log token)
curl --verbose https://api.example.test/v1/products/42

# Kiểm tra redirect: chỉ tự theo redirect khi chủ động thêm --location
curl --include --location https://api.example.test/old-path
```

`curl --include` giúp quan sát status/header; `curl --verbose` cung cấp thông tin về kết nối và giao thức được dùng. Tránh chia sẻ đầu ra có `Authorization`, cookie hoặc thông tin nhạy cảm.

## 8. Vai trò origin trong cache và xác thực lại (revalidation)

Khi origin trả response cacheable với `ETag`, client hoặc shared cache có thể giữ representation đó và sử dụng lại trong giới hạn chính sách. Hết thời gian fresh không nhất thiết đòi tải lại toàn bộ body: cache có thể gửi *conditional request*.

Ví dụ:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"

```

Nếu biểu diễn hiện tại vẫn khớp với điều kiện đối với `GET`, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: public, max-age=60

```

`304 Not Modified` **không có response body**. Cache có thể cập nhật metadata và tái sử dụng body đã lưu trước đó. Nếu nội dung đã thay đổi, origin thường trả `200 OK` cùng representation mới và validator phù hợp.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache trung gian
    participant O as Origin
    C->>K: GET /v1/products/42
    Note over K: Có body đã lưu nhưng cần revalidate
    K->>O: GET + If-None-Match: "p42-v7"
    O-->>K: 304 Not Modified
    Note over K: Giữ body cũ, cập nhật metadata
    K-->>C: 200 OK + body từ cache
```

Ở ví dụ này, **origin trả `304` nhưng client có thể nhìn thấy `200` với body hoàn chỉnh** do cache tái sử dụng biểu diễn cũ. Cách trao đổi chính xác còn tùy vào việc client có gửi conditional request hay không và các quy tắc cache áp dụng.

Các header cần nắm:

| Header | Tác động đối với origin/cache |
| --- | --- |
| `Cache-Control: public, max-age=60` | Cho phép dùng lại bản sao công khai trong điều kiện phù hợp trong 60 giây |
| `Cache-Control: private` | Shared cache không được lưu response; private cache có thể lưu theo các điều kiện áp dụng |
| `Cache-Control: no-store` | Yêu cầu cache không lưu request/response theo chỉ thị này |
| `ETag` và `If-None-Match` | Xác định/kiểm tra phiên bản biểu diễn |
| `Last-Modified` và `If-Modified-Since` | Cơ chế kiểm tra thay đổi dựa trên mốc thời gian, với các giới hạn độ chính xác |
| `Vary` | Tách biệt các biến thể dựa trên header request được chỉ định |
| `Age` | Thông tin tuổi của response theo mô hình cache, hữu ích khi quan sát bản sao qua trung gian |

**Điểm quan trọng:** client không thể suy ra rằng origin đã chạy nghiệp vụ chỉ vì nhận được response. Cache HIT có thể kết thúc request tại CDN. Ngược lại, nhận `304` từ origin cho thấy origin đã được hỏi để xác thực lại, nhưng không cần gửi body mới.

## 9. Redirect, content negotiation và response “do ai quyết định?”

### Redirect

Origin có thể chủ động trả:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42

```

Client có thể phát sinh request mới tới URL trong `Location`. Với `307 Temporary Redirect` và `308 Permanent Redirect`, client tự chuyển hướng phải **giữ nguyên method và body**; `303 See Other` thường đưa client tới URI khác bằng `GET` (ngoại trừ trường hợp `HEAD`). `301` và `302` có hành vi tương thích lịch sử cho một số client, đặc biệt khi đổi `POST` thành `GET`; không giả định mọi redirect đều giữ nguyên method.

Redirect có thể được quyết định **ở origin hoặc tại reverse proxy/CDN** (chẳng hạn quy tắc chuyển HTTP sang HTTPS hoặc đổi tên miền). Khi phân tích lỗi redirect vòng lặp, cần kiểm tra cả cấu hình proxy và ứng dụng; không suy từ `3xx` rằng origin chắc chắn đã xử lý.

### Content negotiation

Client có thể gửi:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi

```

Origin (hoặc thành phần phụ trách tài nguyên) quyết định có thể tạo PDF tiếng Việt hay không. Nếu hỗ trợ, nó trả `Content-Type: application/pdf`, có thể kèm `Content-Language: vi`. Nếu không có biểu diễn phù hợp với `Accept`, origin có thể trả `406`; tùy chiến lược, server cũng có thể chọn một phản hồi mặc định được phép theo HTTP.

Đừng nhầm `Accept` của request với `Content-Type` của **request body**: `Accept` đề xuất media type mong muốn cho response; `Content-Type` nói loại nội dung client đang gửi. Nếu `POST` gửi body có media type mà endpoint không nhận, `415` thường phù hợp hơn `406`.

## 10. Các loại lỗi ở origin và ở đường đi

Một request có thể thất bại ở nhiều tầng:

| Tình huống | Nơi xảy ra / xử lý | Điều client thường quan sát |
| --- | --- | --- |
| DNS không phân giải được host | Trước khi kết nối HTTP | Lỗi DNS, **không có HTTP status** |
| TLS handshake thất bại | Khi thiết lập kết nối bảo mật | Lỗi TLS, có thể **không có HTTP response** |
| CDN/cache trả trang lỗi hoặc chặn request | Trung gian | Một HTTP status như `403`, `429` hoặc `503` |
| Gateway không kết nối được upstream, hoặc nhận response upstream không hợp lệ | Gateway/proxy | Có thể là `502 Bad Gateway` |
| Gateway chờ upstream quá lâu | Gateway/proxy | Có thể là `504 Gateway Timeout` |
| Origin đang quá tải/đang bảo trì | Origin hoặc tầng điều phối | Có thể là `503 Service Unavailable`; `Retry-After` nếu được cung cấp |
| Endpoint không tồn tại | Origin hoặc gateway không có route | Có thể là `404 Not Found` |
| Handler lỗi không mong muốn | Origin | Có thể là `500 Internal Server Error` |
| Mạng đứt sau khi origin xử lý nhưng trước khi client nhận đủ response | Đường truyền | Client có thể thấy lỗi truyền tải; kết quả nghiệp vụ tại server có thể **đã xảy ra** |

`502` hoặc `504` thường gợi ý lỗi ở đường kết nối tới upstream, nhưng **status code không chứng minh duy nhất vị trí phát sinh lỗi**. Proxy cũng có thể chuyển tiếp chính status do origin tạo, tùy cấu hình.

### Vì sao timeout đặc biệt quan trọng với thao tác ghi?

Giả sử client gửi `POST /v1/payments` rồi mất kết nối trong khi chờ response. Origin **có thể đã ghi nhận thanh toán thành công**, hoặc chưa. Việc client không nhận được `201` không chứng minh thao tác chưa xảy ra.

Với thao tác có tác dụng phụ, API thường cần cơ chế **idempotency key** hoặc đối soát trạng thái. Client nên retry có giới hạn theo hợp đồng của endpoint thay vì gửi lại `POST` tùy tiện. Ở chiều server–server, origin của một request có thể đồng thời đóng vai client của request downstream; timeout downstream có thể tiếp tục ảnh hưởng lên response upstream.

## 11. HTTP version, kết nối và thông tin proxy

Khi có nhiều chặng, **mỗi chặng có thể dùng phiên bản HTTP và kết nối khác nhau**:

```text
Client            CDN / Gateway           Origin
  |-- HTTP/3 QUIC -->|                      |
  |                  |-- HTTP/2 + TLS ----->|
  |                  |<-- HTTP/2 response --|
  |<-- HTTP/3 resp --|                      |
```

Ví dụ này minh họa rằng client nói HTTP/3 với CDN còn CDN nói HTTP/2 với origin. Trong kiến trúc khác, chặng giữa proxy và origin có thể dùng HTTP/1.1. Việc phía client dùng HTTP/3 **không đồng nghĩa origin cũng dùng HTTP/3**.

HTTPS có thể được kết thúc tại edge/proxy, rồi mở kết nối TLS mới tới origin; điều này tạo hai phiên bảo mật riêng biệt. Nếu kiến trúc sử dụng HTTP không mã hóa trên chặng nội bộ, phải đánh giá và bảo vệ chặng đó phù hợp với môi trường và dữ liệu truyền tải.

Các header liên quan đến **một kết nối cụ thể** (hop-by-hop) cần được xử lý theo quy tắc của phiên bản HTTP khi proxy chuyển tiếp; không thể giả định mọi header đều đi nguyên vẹn từ client tới origin. HTTP/2 và HTTP/3 có quy tắc riêng về các field liên quan kết nối. Mặt khác, header ứng dụng như `Accept` hay `Content-Type` thường vẫn mang ngữ nghĩa đầu cuối qua các trung gian, trừ khi một intermediary được cấu hình biến đổi chúng.

Để origin biết thông tin ở client gốc, proxy có thể dùng header tiêu chuẩn `Forwarded` hoặc các header phổ biến `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`. **Không tin các giá trị đó một cách mặc định**: client có thể giả mạo header; chỉ chấp nhận/chuẩn hóa chúng từ proxy đã tin cậy. Sai cấu hình có thể gây ghi sai địa chỉ client, xác định sai HTTPS, tạo URL độc hại hoặc làm yếu kiểm soát truy cập.

## 12. Kịch bản tổng hợp: từ client đến origin rồi quay về

Giả sử người dùng xem một sản phẩm và tạo đơn hàng:

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser / Mobile client
    participant E as CDN / API gateway
    participant P as Product origin
    participant O as Order origin
    participant D as Database

    C->>E: GET /v1/products/42
    E->>P: GET /v1/products/42 (cache MISS)
    P->>D: Đọc sản phẩm
    D-->>P: Thông tin sản phẩm
    P-->>E: 200 OK + JSON + Cache-Control
    E-->>C: 200 OK + JSON

    C->>E: POST /v1/orders (JSON)
    E->>O: Chuyển request đã xác thực
    O->>D: Ghi đơn hàng theo nghiệp vụ
    D-->>O: Đơn hàng #123
    O-->>E: 201 Created + Location
    E-->>C: 201 Created + Location
```

Những điểm cần đọc đúng trong sơ đồ:

1. Cùng hostname public có thể được định tuyến đến **hai origin service khác nhau** theo path.
2. Response `GET` có thể được cache theo chính sách; request `POST` tạo đơn hàng không thể tùy tiện dùng lại response cũ như GET.
3. Origin **quyết định kết quả tài nguyên/ nghiệp vụ** nhưng có thể gọi database và phụ thuộc khác.
4. Response phải quay lại qua proxy, vì vậy mỗi chặng có thể phát sinh lỗi kết nối, timeout hoặc chuyển đổi giao thức.
5. Chặng `GET` lần sau có thể là cache HIT, khi đó `Product origin` hoàn toàn không tham gia request mới.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Một client gửi `GET /images/logo.png` và CDN trả `200 OK` từ cache mà không gọi backend. Origin server có nhận request này không? Tài nguyên có nhất thiết được tạo mới ở origin lần này không?

**Câu 2.** Gateway nhận `POST /v1/orders` rồi chuyển tới Order Service; Order Service gọi Inventory Service để kiểm tra tồn kho. Thành phần nào là origin server đối với `/v1/orders`, và ai là HTTP client của Inventory Service?

**Câu 3.** Client nhìn thấy `504 Gateway Timeout`. Có thể khẳng định ngay Order Service bị lỗi code không? Cần tìm hiểu những chặng nào?

**Câu 4.** Cùng một request `GET`, lần đầu client nhận `200` từ origin và lần sau cache nhận `304` khi revalidate. Vì sao client vẫn có thể nhận `200` cùng body ở lần thứ hai?

**Câu 5.** Trình duyệt giao tiếp HTTP/3 với CDN. Có thể kết luận máy chủ origin sử dụng HTTP/3 không? Vì sao?

### Gợi ý đáp án

1. Không. Với cache HIT còn hợp lệ, CDN có thể trả bản sao đã lưu mà không gọi origin; lần đó origin không bắt buộc tạo lại tài nguyên hay response.
2. Order Service là origin server cho tài nguyên đơn hàng trong kiến trúc này; khi gọi Inventory Service, Order Service là **HTTP client** của request mới.
3. Chưa thể khẳng định. Cần xem thời gian chờ và log ở gateway, kết nối tới upstream, trạng thái origin và các dịch vụ phụ thuộc; `504` biểu thị gateway/proxy không nhận được phản hồi upstream kịp thời.
4. Origin xác nhận biểu diễn chưa đổi bằng `304` không có body; cache tái sử dụng body của bản `200` đã lưu và trả representation hoàn chỉnh cho client.
5. Không. Phiên bản HTTP được thương lượng theo từng chặng; CDN có thể nói HTTP/3 với browser và HTTP/2 hoặc HTTP/1.1 với origin.

---

**Ghi nhớ:** Trong HTTP request–response, origin server là **bên có thẩm quyền tạo phản hồi cho tài nguyên đích**, không nhất thiết là máy chủ vật lý duy nhất hay điểm mạng trực tiếp nối với client. CDN, reverse proxy và gateway có thể đáp ứng request trước origin; khi request đến origin, server xác định ngữ nghĩa method, tài nguyên, biểu diễn, status code, header và body, đồng thời có thể gọi các hệ thống downstream. Hiểu ranh giới trách nhiệm của mỗi chặng giúp chẩn đoán chính xác cache, redirect, content negotiation, lỗi HTTP và lỗi truyền tải.
