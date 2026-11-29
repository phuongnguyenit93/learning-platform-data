# Phân biệt cache HTTP với bộ nhớ đệm bên trong mã ứng dụng

Trong hành trình HTTP request–response, một phản hồi có thể được tái sử dụng **trước khi request chạm đến server**, hoặc server vẫn nhận request nhưng **không cần truy vấn lại cơ sở dữ liệu**. Hai hành vi này đều thường được gọi là “cache”, nhưng thuộc hai lớp khác nhau:

- **Cache HTTP:** cơ chế tái sử dụng thông điệp HTTP theo quy tắc của giao thức, thường ở trình duyệt, proxy hoặc CDN. Nó quan tâm đến request, response, URL, method, status code, header, tính mới (*freshness*) và điều kiện xác thực lại (*revalidation*).
- **Cache trong mã ứng dụng:** dữ liệu trung gian do ứng dụng chủ động lưu để tránh tính toán, gọi API hoặc truy vấn tốn kém. Nó thường nằm trong bộ nhớ tiến trình, Redis hoặc một kho lưu trữ nhanh khác; chính mã ứng dụng quyết định khóa, TTL, cách tải và cách xóa.

Ví dụ: người dùng mở `GET /products/42`; browser có thể lấy dữ liệu từ HTTP cache mà **không gọi mạng**. Nếu browser phải gọi mạng, CDN có thể trả dữ liệu mà **không gọi máy chủ ứng dụng**. Nếu request tới ứng dụng, ứng dụng vẫn có thể lấy đối tượng sản phẩm từ Redis mà **không hỏi database**.

Câu hỏi quan trọng không chỉ là “có bật cache không?”, mà là: **cache ở lớp nào, lưu đơn vị dữ liệu nào, ai kiểm soát thời hạn, và khi dữ liệu thay đổi phải làm mới những lớp nào?**

## 1. Vị trí của từng cache trên đường đi request–response

```mermaid
flowchart LR
    U["Người dùng / JavaScript"] --> B{"HTTP cache<br/>trình duyệt"}
    B -->|"Miss, stale hoặc cần xác thực lại"| C{"HTTP cache<br/>CDN / proxy"}
    C -->|"Miss, stale hoặc cần xác thực lại"| S["HTTP server / controller"]
    S --> A{"Cache<br/>ứng dụng"}
    A -->|"Miss / hết TTL"| D[("Database / dịch vụ khác")]
    D --> A
    A --> S
    S --> C
    C --> B
    B --> U
```

Sơ đồ thể hiện **đường đi logic**, không khẳng định ứng dụng nào cũng có đủ các lớp. Một số hệ thống không dùng CDN, một số response không được cache HTTP, và có endpoint bỏ qua app cache.

**HTTP cache** có thể xử lý toàn bộ một response hoặc một biến thể response theo request. **Cache ứng dụng** thường giữ một đối tượng, kết quả tính toán, danh sách, phân quyền hoặc dữ liệu đọc từ backend. CDN chứa HTTP response cũng là một dạng lưu trữ nhanh, nhưng khi vận hành theo ngữ nghĩa HTTP thì nó thuộc **HTTP cache**, không tự biến thành cache dữ liệu ứng dụng.

### So sánh trực tiếp

| Khía cạnh | Cache HTTP | Cache trong mã ứng dụng |
|---|---|---|
| Vị trí | Trình duyệt, proxy, CDN, HTTP gateway. | Tiến trình backend, thư viện cache, Redis/Memcached, kho dữ liệu nhanh. |
| Đơn vị lưu | Response HTTP cùng metadata cần thiết; có thể gồm status, header và body. | Object, bản ghi, danh sách, kết quả truy vấn, kết quả tính toán… |
| Khóa cache | Do quy tắc HTTP xác định: tối thiểu URL đích, method; thêm các biến thể theo `Vary` và quy tắc cache. | Do lập trình viên thiết kế, ví dụ `product:42:vi:VND`. |
| Quy tắc thời gian | `Cache-Control`, `Expires`, `Age`, heuristic freshness, validator… theo hành vi cache. | TTL, chính sách eviction, version, sự kiện invalidation do ứng dụng đặt. |
| Kiểm tra lại | Có thể dùng `ETag`/`If-None-Match`, `Last-Modified`/`If-Modified-Since` và response `304`. | Có thể tải lại database, kiểm tra version, dùng event hoặc tự định nghĩa API refresh. |
| Ai có quyền điều khiển? | Server gợi ý qua HTTP headers; mỗi cache thực thi theo chuẩn và cấu hình riêng. | Mã ứng dụng và cấu hình hạ tầng cache kiểm soát trực tiếp. |
| Dấu hiệu quan sát | `Age`, `Cache-Control`, `Vary`, `304`, Network panel, header cache do CDN thêm. | Log hit/miss, metrics, trace, Redis commands, số lần gọi database/dịch vụ. |
| Rủi ro nổi bật | Trả response cũ, cache nhầm nội dung riêng tư giữa người dùng, nhiều biến thể. | Dữ liệu stale, khóa thiếu ngữ cảnh, race condition, cache stampede, không đồng bộ nhiều instance. |

**Nguyên tắc cốt lõi:** header `Cache-Control` điều khiển cách những **HTTP cache tuân thủ quy tắc** lưu và tái sử dụng response. Nó **không tự làm hết hạn** một giá trị đã lưu trong `Map`, Redis hay cache nội bộ của service.

## 2. HTTP cache hiểu request và response như thế nào?

Xét tài nguyên công khai `GET /products/42`:

```http
GET /products/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Server đáp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
ETag: "product-42-v7"

{"id":42,"name":"Bình giữ nhiệt","price":250000}
```

Trong một kịch bản HTTP cache phù hợp:

- `public` cho phép lưu ở shared cache nếu các điều kiện khác cũng hợp lệ.
- `max-age=30` đặt tuổi tối đa của response cho các cache áp dụng thời hạn chung, điển hình browser cache.
- `s-maxage=120` quy định thời hạn riêng **cho shared cache** (như CDN), ưu tiên hơn `max-age` tại shared cache.
- `ETag` mô tả phiên bản biểu diễn để cache có thể **xác thực lại** khi response đã cũ hoặc bị yêu cầu xác thực lại.

Như vậy browser có thể cần liên hệ mạng sau khoảng 30 giây, trong khi CDN vẫn còn một bản response đủ mới theo thời hạn shared cache. Nếu CDN trả bản đã lưu, ứng dụng backend không được gọi.

Một response có thể được coi là cacheable dựa vào nhiều yếu tố: request method, status code, header và các quy tắc HTTP. **GET và HEAD** là những trường hợp điển hình; không nên mặc định mọi POST hoặc mọi response đều được lưu. Một số status như `200`, `301`, `404` có thể được cache theo điều kiện của giao thức; phải cân nhắc cả response lỗi và redirect.

### Những chỉ dẫn dễ nhầm

| Header response | Tác dụng ở tầng HTTP |
|---|---|
| `Cache-Control: no-store` | Cache tuân thủ chuẩn không được lưu response đó để tái sử dụng; phù hợp thông tin nhạy cảm. |
| `Cache-Control: private` | Chỉ private cache, như cache trình duyệt, được phép lưu; **shared cache** không được lưu. |
| `Cache-Control: no-cache` | Có thể lưu nhưng **phải xác thực lại** trước khi sử dụng response đã lưu; không có nghĩa là “không được lưu”. |
| `Cache-Control: max-age=60` | Đặt thời gian freshness của response tính theo tuổi phản hồi. |
| `Cache-Control: s-maxage=300` | Đặt thời gian freshness áp dụng cho shared cache. |
| `Cache-Control: must-revalidate` | Khi response đã stale, cache không được tự dùng bản cũ nếu không xác thực lại thành công theo yêu cầu của chỉ dẫn. |
| `Vary: Accept-Language` | Cache cần phân biệt các response theo giá trị `Accept-Language` trong request. |

`Expires` có thể biểu thị thời điểm hết freshness, nhưng khi có `max-age` hợp lệ thì `max-age` được ưu tiên. Header `Age` trong response từ cache biểu thị số giây ước tính response đã tồn tại; vì thế không thể kết luận “vừa nhận `200`” là response vừa được tạo.

Lưu ý thêm: `Cache-Control: no-cache` ở **request** yêu cầu cache không sử dụng response đã lưu khi chưa xác thực lại thành công; nó không có nghĩa backend phải bỏ qua cache ứng dụng.

### Xác thực lại bằng ETag và status 304

Giả sử bản lưu đã stale. Client hoặc cache có thể gửi:

```http
GET /products/42 HTTP/1.1
Host: shop.example.com
If-None-Match: "product-42-v7"
```

Nếu biểu diễn hiện tại vẫn khớp validator và các điều kiện áp dụng được đáp ứng, server trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: public, max-age=30, s-maxage=120
```

`304 Not Modified` **không gửi lại body tài nguyên**; HTTP cache dùng body đã lưu và cập nhật metadata theo quy tắc HTTP. Nếu sản phẩm đã đổi thành phiên bản `v8`, server thường trả `200 OK` kèm body và validator mới.

`Last-Modified`/`If-Modified-Since` là cặp validator khác, thường dựa trên thời gian sửa. `ETag` thường tiện hơn nếu biểu diễn có version/hash rõ ràng; hai cơ chế không đảm bảo ứng dụng biết dữ liệu mới nhất nếu chính nguồn dữ liệu mà server đọc đã stale.

**Điểm quan trọng:** Một `304` có thể được tạo khi server so sánh validator với **dữ liệu cũ trong cache ứng dụng**. Khi đó request HTTP đã được xác thực lại, nhưng dữ liệu gốc ở database có thể đã thay đổi. Hai lớp cache vẫn cần chính sách cập nhật riêng.

### Phân biệt cache mới (fresh) và cache cũ (stale)

Response được xem là *fresh* khi thời gian freshness vẫn còn theo các quy tắc tuổi. Khi stale, cache có thể xác thực lại hoặc xử lý theo chỉ dẫn/ngoại lệ hợp lệ như `stale-while-revalidate` hay `stale-if-error` nếu được hỗ trợ và cấu hình. Không nên dùng “có dữ liệu trong cache” như một khẳng định rằng dữ liệu còn mới.

Khi URL thay đổi, cache HTTP thông thường xem đó là request khác. Vì thế tên asset chứa content hash, ví dụ `/assets/app.a91c.js`, thường kết hợp được với thời hạn cache dài; phiên bản mới có URL mới, tránh phải chờ hết TTL của phiên bản cũ.

## 3. Cache ứng dụng lưu thứ gì và được làm mới ra sao?

Giả sử endpoint `GET /products/42` gọi service Java, còn service phải đọc nhiều bảng hoặc gọi hệ thống kho hàng để tổng hợp thông tin. Ứng dụng có thể giữ kết quả đã tính vào cache:

```text
HTTP controller nhận GET /products/42
    -> ProductService.getProduct(42)
        -> Cache key: product:42
        -> Hit: trả Product đã lưu
        -> Miss: lấy database, tạo Product, lưu TTL, rồi trả về
    -> Controller chuyển Product thành JSON và đặt HTTP headers
```

Vòng đời này không đòi hỏi client biết server có Redis hay không; **ngữ nghĩa HTTP và cache ứng dụng là hai quyết định độc lập**.

### Minh họa cache-aside trong Java

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

class ProductService {
    private record Entry(Product product, Instant expiresAt) {}

    private final ConcurrentMap<Long, Entry> productCache =
            new ConcurrentHashMap<>();
    private final ProductRepository repository;

    ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    Product getProduct(long id) {
        Entry cached = productCache.get(id);

        if (cached != null && Instant.now().isBefore(cached.expiresAt())) {
            return cached.product();  // Cache hit: không đọc database
        }

        Product fresh = repository.findById(id).orElseThrow();
        productCache.put(
                id,
                new Entry(fresh, Instant.now().plus(Duration.ofMinutes(2)))
        );
        return fresh;                 // Cache miss: vừa đọc database
    }

    void invalidateProduct(long id) {
        productCache.remove(id);
    }
}
```

Đây là **ví dụ để thấy trách nhiệm của cache ứng dụng**, chưa phải triển khai production: nhiều request đồng thời có thể cùng miss và cùng truy vấn (*cache stampede*); chỉ một JVM nhìn thấy bản cache của chính nó; thao tác đọc/ghi cache có thể chạy đua với cập nhật dữ liệu. Hệ thống thật cần kiểm soát concurrency, invalidation sau giao dịch, metrics, giới hạn bộ nhớ và chính sách lỗi phù hợp.

Điểm cần nhìn trong ví dụ:

1. **Cache key:** `id` sản phẩm. Nếu giá khác theo loại khách, cửa hàng hoặc tiền tệ, key chỉ gồm `id` sẽ sai; phải bổ sung các chiều quyết định kết quả.
2. **TTL:** 2 phút do ứng dụng chọn. `Cache-Control: max-age=30` ở response không sửa được TTL này.
3. **Cache hit:** service trả object, controller vẫn có thể tạo response `200`. Bên ngoài không nhìn thấy việc tránh truy vấn database.
4. **Cache miss:** service cần nguồn dữ liệu, sau đó cache lại.
5. **Invalidation:** khi sản phẩm đổi, ứng dụng phải xóa/cập nhật bản cache tương ứng; HTTP cache ngoài server chưa chắc được làm mới.

Các chiến lược cache trong ứng dụng thường gặp:

| Chiến lược | Ý tưởng | Đánh đổi |
|---|---|---|
| **Cache-aside (lazy loading)** | Đọc cache trước; miss mới lấy database và lưu lại. | Dễ triển khai, nhưng phải quản lý dữ liệu stale và stampede. |
| **Read-through** | Lớp cache/tầng dữ liệu chịu trách nhiệm tải dữ liệu khi miss. | Đơn giản hóa caller nhưng phụ thuộc API cache. |
| **Write-through** | Cập nhật cache cùng luồng ghi dữ liệu theo chính sách thiết kế. | Dễ kiểm soát dữ liệu ngay sau ghi, đổi lại thêm độ trễ/điểm lỗi. |
| **Write-behind / write-back** | Ghi vào cache/queue trước rồi cập nhật nơi lưu bền vững sau. | Cần xử lý độ bền, thứ tự, mất dữ liệu và consistency; không phù hợp tùy tiện. |

Cache ứng dụng thường dùng **TTL kết hợp invalidation theo sự kiện**. TTL là giới hạn tối đa cho một bản cache nếu không có refresh hoặc logic stale riêng; nó không bảo đảm mọi node đều thấy thay đổi lập tức. Với nhiều instance, xóa `Map` ở instance A không tự xóa ở B. Dùng cache chia sẻ như Redis cũng không tự giải quyết việc nào phải invalidated; ứng dụng vẫn phải thiết kế key và cập nhật đúng thời điểm.

## 4. Hai lớp cache tương tác nhưng không “điều khiển hộ” nhau

Hãy xét request `GET /products/42` đi từ trình duyệt qua CDN đến service:

| Tình huống | HTTP cache trình duyệt | HTTP cache CDN | Cache ứng dụng | Kết quả |
|---|---|---|---|---|
| A | **Hit** và fresh | Không được hỏi | Không được hỏi | Trình duyệt dùng bản response đã lưu. |
| B | Miss hoặc phải gọi mạng | **Hit** và fresh | Không được hỏi | CDN trả bản response, backend không chạy. |
| C | Miss | Miss/đòi xác thực lại từ origin | **Hit** | Backend chạy nhưng tránh đọc database. |
| D | Miss | Miss | Miss | Backend đọc database, sau đó có thể tạo bản cache mới ở các lớp. |

Để hiểu rõ, phân biệt bốn khái niệm:

- **HTTP cache hit:** HTTP response được dùng lại theo chính sách caching; request có thể không tới origin.
- **Application cache hit:** service trả dữ liệu đã lưu; request vẫn tới ứng dụng và vẫn có thể có response `200` mới ở tầng HTTP.
- **HTTP revalidation:** cache kiểm tra tính hợp lệ của response cũ bằng validator; có thể nhận `304`.
- **Application invalidation:** mã ứng dụng xóa hoặc thay đổi object đã lưu theo key; các bản response đang ở browser/CDN không tự biến mất.

### Vì sao đổi Cache-Control vẫn không thấy dữ liệu mới?

Ví dụ diễn biến:

```text
10:00:00  Database: Product v1
10:00:01  App cache lưu v1, TTL = 5 phút
10:00:02  Origin phát HTTP 200 với Cache-Control: max-age=30
10:00:10  Nhân viên cập nhật database thành Product v2
10:00:32  Browser hết HTTP TTL, gửi request mới
10:00:32  App cache chưa hết 5 phút -> service vẫn trả v1
10:00:32  Browser nhận response mới, nhưng body vẫn là v1
```

HTTP cache đã hết hạn đúng thời điểm, nhưng backend lại đọc cache ứng dụng cũ. Tương tự, đổi sang `Cache-Control: no-store` chỉ yêu cầu HTTP cache không lưu response theo chỉ dẫn; nó **không bảo backend phải đọc lại database**.

Trường hợp ngược lại cũng xảy ra: ứng dụng đã invalidated Redis và trả v2, nhưng CDN còn một response v1 đang fresh nên các request từ người dùng chưa đến backend.

**Hệ quả:** thay đổi dữ liệu thường cần nhìn đồng thời invalidation ở **cache ứng dụng** và chiến lược freshness/purge/version URL ở **HTTP cache**. Các TTL nối tiếp nhau có thể khiến dữ liệu cũ tiếp tục được phục vụ ngay cả sau khi một tầng đã hết hạn. Không thể suy ra toàn hệ thống sẽ cập nhật chỉ từ một TTL riêng lẻ.

## 5. Thiết kế khóa cache, biến thể response và dữ liệu riêng tư

Cùng URL chưa chắc có cùng nội dung. Nội dung có thể thay đổi theo:

- `Accept-Language`: bản dịch tiếng Việt/tiếng Anh.
- `Accept-Encoding`: biểu diễn nén gzip/br (đối với response được nén).
- `Authorization` hoặc `Cookie`: dữ liệu thuộc người dùng/phiên.
- Tham số URL, tenant, locale, currency, permission hoặc phiên bản quy tắc nghiệp vụ.

### Ở HTTP cache: dùng Vary và quy tắc lưu đúng loại response

Nếu `GET /greeting` trả ngôn ngữ khác nhau dựa vào header:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: public, max-age=60
Vary: Accept-Language

Xin chào
```

`Vary: Accept-Language` giúp HTTP cache chọn đúng biến thể theo header của request. Đây là **mô tả biến thể của HTTP response**. Nếu CDN có cấu hình cache key tùy biến, cần kiểm tra cấu hình có tôn trọng các chiều biến thể cần thiết hay không.

Với dữ liệu cá nhân hóa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountId":"u123","balance":125000}
```

Không dùng `public` cho phản hồi chứa dữ liệu riêng tư chỉ vì endpoint là `GET`. `private` cho phép lưu ở private cache nhưng cấm shared cache; với dữ liệu nhạy cảm thường ưu tiên `no-store`. Header `Set-Cookie` hoặc request `Cookie` **không tự động** cấm mọi HTTP cache lưu response; cần đặt chính sách rõ ràng. Response của request mang `Authorization` có thêm các quy tắc riêng hạn chế shared cache theo HTTP, nhưng vẫn phải thiết kế cache cho nội dung bảo mật một cách chủ động.

### Ở cache ứng dụng: khóa phải bao gồm ngữ cảnh thực sự

Nếu service tạo giá dựa vào cửa hàng, tiền tệ và phân hạng khách:

```text
Sai:   product:42
Đúng:  product:42:store-7:VND:tier-gold
```

Nếu object còn chứa dữ liệu tùy người dùng hoặc tenant, key có thể cần `userId`, `tenantId`, quyền truy cập hoặc phiên bản permission thích hợp; có trường hợp **không cache** an toàn hơn. Đừng lưu toàn bộ header `Authorization` hoặc token bí mật thành cache key/log khi không cần; ưu tiên khóa định danh đã xác thực, có phạm vi truy cập rõ ràng.

`Vary: Accept-Language` **không tự đổi** khóa của cache Redis. Ngược lại, một khóa Redis có locale **không tự thêm** `Vary` vào HTTP response. Cả hai tầng phải xử lý đúng biến thể nếu đều lưu dữ liệu.

**Phân quyền phải được kiểm tra tại request phù hợp**, không được coi cache hit là bằng chứng người gọi còn quyền xem dữ liệu.

## 6. Làm mới, nhất quán và loại bỏ dữ liệu cũ

Một thiết kế cache có thể chọn mức nhất quán tùy chức năng:

| Loại dữ liệu | Chiến lược thường phù hợp | Vì sao |
|---|---|---|
| CSS/JS có tên file hash, icon công khai | HTTP cache thời hạn dài; app cache thường không cần. | Nội dung không đổi ở cùng URL phiên bản. |
| Danh mục sản phẩm công khai | HTTP cache ngắn/trung bình + app cache có TTL, có thể purge khi cập nhật. | Giảm tải đáng kể và chấp nhận stale ngắn. |
| Cấu hình hiển thị ít đổi | App cache có version/invalidation; HTTP cache nếu response dùng chung. | Cần chính sách cập nhật rõ ràng khi phát hành. |
| Hồ sơ người dùng, phiên đăng nhập | HTTP `private` hoặc `no-store` theo độ nhạy; app cache có key/TTL/phân quyền chặt. | Nguy cơ rò dữ liệu khi chia sẻ response hoặc key. |
| Số dư, hạn mức, tồn kho để chốt đơn | Tính nhất quán ưu tiên cao; không tin dữ liệu cache cũ khi quyết định giao dịch. | Quyết định nghiệp vụ phải dựa nguồn dữ liệu đủ mới/kiểm soát concurrency. |

Một lộ trình cập nhật dữ liệu điển hình:

1. Ghi vào nguồn dữ liệu chính và hoàn tất giao dịch theo quy tắc nghiệp vụ.
2. Xóa hoặc cập nhật key cache ứng dụng chịu ảnh hưởng; với nhiều instance cần cơ chế áp dụng nhất quán.
3. Nếu HTTP response đã được lưu ở CDN/browser, chọn chiến lược phù hợp: TTL ngắn, purge CDN, đổi URL khi biểu diễn đổi, hoặc revalidation đúng.
4. Kiểm tra người dùng ở các đường đi khác nhau có đọc dữ liệu mới không; ghi nhận độ trễ chấp nhận được.

Tùy yêu cầu, bước 2 có thể cần transactional event/outbox hoặc cơ chế đồng bộ khác để tránh “database đã ghi nhưng invalidation thất bại”. Cũng phải xử lý tình huống hai request song song: request cũ đang tải v1 rồi cache v1 lại sau khi request cập nhật đã xóa key. Versioned key, đồng bộ theo key hoặc logic freshness có thể cần thiết.

### Những tình huống vận hành đặc trưng

**Cache stampede:** Một key hết TTL, hàng trăm request cùng miss và đồng loạt đọc DB. Giải pháp có thể là single-flight/loading lock theo key, refresh sớm, TTL có jitter, hoặc phục vụ bản stale có kiểm soát theo yêu cầu nghiệp vụ.

**Cache penetration:** Nhiều request tìm ID không tồn tại khiến tất cả đi thẳng tới DB. Nếu cache kết quả “không có”, cần TTL ngắn và chú ý các trường hợp tài nguyên sẽ được tạo sau đó.

**Eviction khác expiration:** App cache có thể xóa key trước TTL vì hết bộ nhớ/LRU. HTTP cache cũng có thể bỏ bản lưu bất kỳ lúc nào do giới hạn tài nguyên. Vì thế cache hit không được bảo đảm chỉ dựa vào TTL.

**Hỏng cache backend:** Redis ngừng hoạt động không nhất thiết khiến HTTP response lỗi nếu ứng dụng có đường fallback được kiểm soát. Nhưng fallback đồng loạt có thể làm DB quá tải; cần timeout, giới hạn tải và metrics.

**Không có một “purge mọi nơi” mặc định:** Xóa Redis không xóa HTTP cache của người dùng; purge CDN không xóa chắc chắn bản đang fresh trong private browser cache; gửi `no-store` ở bản response mới không thu hồi ngay mọi bản cũ đã được cache trước đó.

## 7. Ví dụ hoàn chỉnh: chọn chiến lược cho một endpoint

Giả sử `GET /api/catalog/items/42` trả thông tin sản phẩm dùng chung, cập nhật vài lần mỗi giờ.

**Yêu cầu chức năng:** người dùng chấp nhận chậm thấy thay đổi khoảng một phút; backend có nhiều instance; trang sản phẩm được truy cập thường xuyên.

Một thiết kế minh họa:

- **Cache ứng dụng:** Redis với key `catalog:item:42:vi:VND`, TTL 2 phút, invalidation khi người quản trị cập nhật; nếu cần, tạo version key để tránh ghi đè cũ.
- **HTTP cache CDN:** `Cache-Control: public, max-age=20, s-maxage=60`; thời hạn shared cache 60 giây, browser 20 giây. Đặt `Vary` cho header thật sự làm đổi biểu diễn (nếu locale lấy từ URL thì không nhất thiết dùng `Vary: Accept-Language`).
- **HTTP validator:** `ETag` tương ứng version biểu diễn; nếu server kiểm tra version qua dữ liệu stale ở Redis thì cần sửa quy trình invalidation trước khi tin rằng `304` xác nhận dữ liệu đúng.
- **Khi cập nhật quan trọng:** invalidated Redis và purge CDN theo URL/cache key nếu cần thấy thay đổi nhanh hơn thời hạn caching. Browser vẫn có thể giữ bản fresh đến hết TTL, trừ khi URL/version thay đổi hoặc có cơ chế buộc xác thực lại phù hợp.

Không nên hiểu các TTL 2 phút/60 giây/20 giây như **cam kết** dữ liệu cuối cùng sẽ mới trong đúng 2 phút: có thể có chuỗi nạp lại response cũ ở các thời điểm khác nhau. Muốn có SLA độ mới, phải mô hình hóa toàn chuỗi và kiểm tra tình huống cập nhật đúng ranh giới TTL.

Với endpoint `GET /api/me` trả thông tin cá nhân, thiết kế sẽ khác:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-session=opaque
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"u123","displayName":"An"}
```

Server có thể dùng app cache có key ràng buộc **đúng người dùng/tenant** để giảm số lần đọc DB, nhưng không được lấy response này làm bản cache công khai theo URL. Quyết định dùng app cache vẫn phải tôn trọng logout, thay đổi quyền và yêu cầu tính mới.

## 8. Debug: xác định cache nào đang trả dữ liệu cũ

Khi ai đó nói “đã đổi database nhưng API vẫn trả cũ”, hãy kiểm tra từ **ngoài vào trong**, theo dấu request thực tế.

| Quan sát | Gợi ý tầng cache | Cách xác minh |
|---|---|---|
| Reload trang không tạo request mạng cho URL đó. | Browser HTTP cache hoặc cơ chế phía client như service worker. | DevTools → Network, cột Size/Transfer và source; kiểm tra service worker nếu có. |
| Có request mạng nhưng không có log request ở origin; `Age` tăng hoặc CDN báo HIT. | CDN/shared HTTP cache. | Đọc `Age`, `Cache-Status` nếu có, header CDN như `X-Cache` (không chuẩn hóa chung), log CDN/origin. |
| Origin nhận request nhưng log cho thấy không gọi repository/database. | Cache ứng dụng hit. | Log/trace `appCacheHit`, Redis hit/miss, số truy vấn DB. |
| Origin trả `304`, client tiếp tục hiển thị bản cũ. | HTTP revalidation; có thể origin đánh giá validator từ dữ liệu stale. | So sánh `If-None-Match`, `ETag` và version trong DB/app cache. |
| Bỏ cache browser mà vẫn cũ. | CDN hoặc cache ứng dụng vẫn có thể hit. | Kiểm tra lần lượt CDN và service; “Disable cache” trong DevTools chủ yếu tác động cache phía browser. |
| Request cùng URL nhưng người dùng/ngôn ngữ khác nhận dữ liệu sai. | Cache key hoặc `Vary` thiếu chiều biến thể; phân quyền cache sai. | So response headers, request headers, app cache key và cấu hình CDN. |

### Dùng curl đúng mục đích

```bash
# Xem response headers và status.
curl -i https://shop.example.com/api/catalog/items/42

# Yêu cầu HTTP caches xác thực lại trước khi dùng bản đã lưu.
curl -i -H 'Cache-Control: no-cache' \
  https://shop.example.com/api/catalog/items/42

# Gửi validator để kiểm tra cơ chế 304.
curl -i -H 'If-None-Match: "product-42-v7"' \
  https://shop.example.com/api/catalog/items/42
```

`curl` thông thường **không có browser HTTP cache tự động** giữa các lệnh trên. Nếu cùng response xuất hiện nhiều lần, hãy điều tra CDN và ứng dụng thay vì kết luận đó là browser cache. Header `Cache-Control: no-cache` trong request có thể buộc HTTP cache xác thực lại, **không** bắt Java service xóa Redis. `304` chỉ cho biết biểu diễn được xem là chưa đổi theo validator được kiểm tra; chưa chứng minh database không đổi.

Khi gỡ lỗi trên hệ thống thật, nên thêm trace ID và đo ít nhất:

- Tỷ lệ hit/miss và số lần revalidation ở CDN (nếu có), cùng `Age`/cache status.
- Tỷ lệ hit/miss ở Redis hoặc local cache, độ trễ truy vấn DB và tần suất invalidation.
- Version/timestamp dữ liệu nguồn so với version trong app cache và HTTP validator.
- Sự khác nhau giữa request có/cùng `Cookie`, `Authorization`, `Accept-Language` hoặc URL query, khi những chiều này ảnh hưởng response.

## 9. Cách chọn lớp cache phù hợp

Không phải mọi dữ liệu đều nên đặt ở tất cả các tầng. Chọn dựa trên **chi phí tính toán**, **tần suất thay đổi**, **mức độ dùng chung**, **yêu cầu riêng tư** và **độ trễ dữ liệu cũ chấp nhận được**.

- Dùng **HTTP cache** khi nhiều request có thể nhận lại cùng một response và việc giảm lưu lượng mạng/tải origin có giá trị: asset tĩnh, nội dung công khai, tài nguyên có URL/version ổn định.
- Dùng **cache ứng dụng** khi request vẫn cần được xử lý nhưng một thao tác backend đắt đỏ có thể tái sử dụng: query tổng hợp, dữ liệu tham chiếu, kết quả tính toán, gọi dịch vụ phụ thuộc.
- Dùng **cả hai** cho tài nguyên công khai, truy cập dày đặc và có chính sách invalidation rõ ràng; xác định đúng dữ liệu biến thể và đo stale ở toàn chuỗi.
- Cân nhắc **không cache** hoặc TTL rất ngắn với giao dịch cần dữ liệu tức thời, dữ liệu cực kỳ nhạy cảm hoặc kết quả phụ thuộc phức tạp vào quyền truy cập.

### Bài tự kiểm tra

**Tình huống 1.** `GET /me` có `Cache-Control: no-store` nhưng sau khi đổi tên, response vẫn hiện tên cũ. Server log xác nhận request mới đã vào controller, Redis đang giữ đối tượng user từ 10 phút trước. **Vì sao?** Vì `no-store` tác động HTTP cache, còn service vẫn hit Redis; cần cập nhật hoặc invalidated cache người dùng và kiểm tra đường đọc.

**Tình huống 2.** Redis đã xóa `product:42`, nhưng thay đổi giá chưa hiện trên trang. Network cho thấy `Age: 40` và CDN còn `s-maxage=120`. **Vì sao?** Response có thể đang được CDN trả trong thời gian freshness; request chưa tới service nên việc xóa Redis chưa có tác dụng ở đường đi hiện tại.

**Tình huống 3.** API trả tên sản phẩm theo `Accept-Language`. HTTP response có `Vary: Accept-Language` nhưng app cache chỉ dùng key `product:42`. Người dùng đổi từ tiếng Việt sang tiếng Anh và vẫn nhận tiếng Việt. **Sửa ở đâu?** Bổ sung locale vào app cache key và bảo đảm server thực sự tạo nội dung phù hợp. `Vary` chỉ giúp HTTP cache lựa chọn response, không sửa object đã cache bên trong ứng dụng.

**Tình huống 4.** Một CDN trả response riêng của tài khoản A cho B vì cache theo URL `/account`. **Sửa ở đâu?** Không chỉ thay Redis key; phải cấm shared HTTP cache lưu response cá nhân hóa (thường `private` hoặc `no-store`), rà soát cấu hình CDN và loại bỏ những bản response đã lưu không đúng.

Khi phân tích bất kỳ lỗi cache nào trên hành trình HTTP request–response, hãy xác định **request dừng ở đâu**, **thứ gì được cache**, **khóa nào phân biệt dữ liệu**, **ai quyết định freshness**, và **sự kiện nào làm nội dung cũ hết hiệu lực**. Chỉ khi trả lời riêng cho HTTP cache và app cache mới có thể thiết kế tăng tốc đúng mà không đánh đổi sai tính chính xác hoặc quyền riêng tư.
