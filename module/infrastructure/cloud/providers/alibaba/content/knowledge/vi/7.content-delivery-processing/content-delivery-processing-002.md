# Thiết kế cache key, TTL và quy tắc bỏ qua cache

> **Chương:** Phân phối và xử lý nội dung  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Ứng dụng Java/Spring Boot chạy trên Alibaba Cloud, lưu nội dung bằng OSS hoặc phục vụ API qua ECS/SAE/ACK và load balancer. Hệ thống cần phân phối nội dung nhanh, chịu tải tăng đột biến, nhưng vẫn bảo vệ dữ liệu người dùng, cập nhật đúng phiên bản và kiểm soát chi phí.

## 1. Bài toán và kết quả học tập

Giả sử nền tảng thương mại điện tử có ba loại đường dẫn:

- `/assets/app.7f29c1.js`: tệp JavaScript đã gắn mã băm phiên bản, có thể dùng chung cho mọi người.
- `/images/products/sku-001.jpg?width=400&format=webp`: ảnh sản phẩm công khai, có nhiều biến thể.
- `/api/orders/123`: thông tin đơn hàng riêng của một khách, cần xác thực và thay đổi theo nghiệp vụ.

Nếu dùng cùng một chính sách cache cho cả ba, trang có thể tải nhanh ở lần đầu nhưng gây sự cố nghiêm trọng: tệp tĩnh không tận dụng được edge cache, ảnh biến thể bị trả nhầm kích thước, hoặc dữ liệu đơn hàng của khách này xuất hiện trong phản hồi của khách khác.

Ba quyết định thiết kế liên quan chặt chẽ:

1. **Cache key:** Hai request nào được xem là cùng một đối tượng cache?
2. **TTL (Time To Live):** Bản sao được xem là còn mới trong bao lâu?
3. **Bypass cache:** Request/response nào phải đi về origin và không được tái sử dụng qua shared cache?

Sau bài học, bạn có thể giải thích cache key gồm hostname, path và những tham số/biến thể cần thiết; chọn TTL theo khả năng thay đổi và yêu cầu nhất quán; xây dựng quy tắc bypass cho API có danh tính, giao dịch, cookie và dữ liệu nhạy cảm; vận dụng `Cache-Control`/`ETag`; kiểm thử cache hit/miss, lỗi dữ liệu cũ, rò rỉ dữ liệu và chi phí origin.

Đối tượng học là lập trình viên Java và người thiết kế hệ thống dùng Alibaba Cloud CDN hoặc một lớp phân phối nội dung/edge cache phù hợp. **Tên tính năng, hành vi mặc định, cú pháp rule, thứ tự ưu tiên, TTL tối thiểu/tối đa, giá và hỗ trợ theo Region thay đổi theo từng sản phẩm**, chẳng hạn CDN, DCDN hoặc giải pháp edge khác. Các bảng rule trong bài là **đặc tả thiết kế**, cần ánh xạ sang khả năng sản phẩm thực tế trước khi triển khai.

## 2. Cache ở đâu trong đường đi của request?

Các lớp cache có thể cùng tồn tại:

| Lớp | Nơi lưu | Dữ liệu thường gặp | Ai kiểm soát chính? |
| --- | --- | --- | --- |
| Browser cache | Trình duyệt của người dùng | CSS, JS, ảnh, tài liệu tải về | HTTP header + hành vi browser |
| Edge/CDN cache | Điểm hiện diện gần client | Nội dung công khai dùng lại cho nhiều client | Quy tắc CDN, cache key, TTL, chính sách origin |
| Reverse proxy/API gateway cache | Trước backend trong VPC | Một số API public hoặc response có điều kiện | Cấu hình gateway/proxy |
| Application cache | Trong process Java hoặc Redis/Tair | Danh mục, cấu hình, dữ liệu tính toán | Spring Cache và code nghiệp vụ |
| Database/query cache | Dịch vụ dữ liệu hoặc engine | Trang dữ liệu/index/buffer | Database và cấu hình truy cập |

```mermaid
flowchart LR
    Client["Browser / mobile"] --> B["Browser cache"]
    B --> EDGE["Alibaba Cloud CDN / edge cache"]
    EDGE --> ORIGIN["Origin: OSS / ALB"]
    ORIGIN --> APP["Spring Boot"]
    APP --> DB[("RDS / Tair")]
    EDGE -. "HIT: trả nội dung từ edge" .-> Client
    ORIGIN -. "MISS: tải từ origin" .-> EDGE
```

Sơ đồ mô tả hai kiểu origin phổ biến: một bucket OSS cho tệp tĩnh và một endpoint ALB cho nội dung từ Spring Boot. Đường `OSS / ALB` là lựa chọn kiến trúc, không có nghĩa tất cả request bắt buộc đi qua cùng hai origin. Nếu đường dẫn `/assets/*` đi tới OSS, còn `/api/*` đi tới ALB, cấu hình origin/routing tương ứng phải được sản phẩm hỗ trợ và kiểm thử.

**Cache CDN khác Spring Cache.** CDN chủ yếu tái sử dụng HTTP response ở edge. Spring Cache (ví dụ một phương thức `@Cacheable`) lưu dữ liệu trong ứng dụng hoặc Tair/Redis; nó không tự động thiết lập `Cache-Control` ở HTTP response. Một API dùng `@Cacheable` vẫn có thể cần `Cache-Control: private, no-store` tại client/edge.

## 3. Cache key xác định danh tính của một đối tượng cache

**Cache key** là khóa mà CDN dùng để tìm bản sao response đã lưu. Một mô hình khái niệm:

```text
cache_key =
    normalize(host)
  + normalize(path)
  + canonicalize(relevant_query_parameters)
  + selected_request_dimensions
```

Các chiều bổ sung có thể là một số header, cookie, định dạng ảnh, thiết bị hoặc chính sách biến thể mà sản phẩm edge hỗ trợ. **Đây là mô hình thiết kế, không phải công thức mặc định của mọi sản phẩm Alibaba Cloud.** Một số sản phẩm có quy tắc mặc định khác nhau cho query string, protocol/host, extension hoặc `Vary`. Cần kiểm tra trên chính dịch vụ đang dùng.

Mục tiêu là thỏa mãn hai tính chất:

- **Tính đúng:** Hai request có thể trả nội dung khác nhau thì không được vô tình cùng key trong shared cache.
- **Tính tận dụng:** Hai request tạo ra nội dung giống nhau nên dùng chung key khi việc chuẩn hóa an toàn, để giảm số bản sao và tăng tỷ lệ cache hit.

Ví dụ:

| Request | Nội dung dự kiến | Nên dùng cùng key? |
| --- | --- | --- |
| `/assets/app.7f29c1.js` từ hai user | Cùng byte của bản build | Có, nếu các yếu tố khác không đổi nội dung |
| `/images/p1.jpg?width=200` và `?width=800` | Hai cỡ ảnh khác nhau | Không |
| `/images/p1.jpg?width=200&utm_source=a` và `?width=200&utm_source=b` | Cùng ảnh khi `utm_source` không ảnh hưởng response | Có thể, sau khi xác minh |
| `/api/orders/123` với token user A và user B | Response riêng theo quyền | Không lưu trong shared cache; bypass |
| `/api/products?locale=vi` và `?locale=en` | Ngôn ngữ khác nhau | Không |
| `/api/products?page=1` và `?page=2` | Trang dữ liệu khác nhau | Không |

### 3.1. Hostname phải được xem xét

`static.example.com/logo.svg` và `staging-static.example.com/logo.svg` có thể trỏ về các nguồn nội dung khác nhau, dù path giống nhau. Nếu gộp key xuyên hostname mà nội dung khác, CDN có thể trả nhầm file giữa môi trường. Phần lớn hệ thống edge phân biệt domain/host theo cấu hình; nếu tự đặt normalization hoặc rewrite, phải giữ ranh giới môi trường.

Đừng sử dụng HTTP `Host` giả mạo hoặc cấu hình origin host rewrite mà không kiểm chứng vì nó có thể ảnh hưởng định tuyến và cache isolation.

### 3.2. Path, dấu gạch chéo và phân biệt hoa/thường

Các URL sau không nhất thiết đồng nghĩa:

```text
/img/logo.png
/img/Logo.png
/img/logo.png/
/img//logo.png
```

Object key trong OSS thường phân biệt chính xác tên object, bao gồm hoa/thường và dấu gạch chéo; ứng dụng/backend cũng có thể phân biệt path. Chỉ chuẩn hóa case, dấu gạch chéo hoặc mã hóa URL khi đã xác nhận origin trả cùng một nội dung. Nếu edge chuẩn hóa khác với origin, kẻ tấn công có thể lợi dụng **cache key confusion** để lấy nhầm nội dung hoặc gây cache poisoning.

### 3.3. URL encode, thứ tự tham số và giá trị trùng

Ba URL:

```text
/images/p1.jpg?width=400&format=webp
/images/p1.jpg?format=webp&width=400
/images/p1.jpg?width=400&width=800
```

Hai URL đầu có thể tạo cùng hình nếu hai tham số độc lập và origin xử lý giống nhau. URL cuối có tham số `width` trùng: framework/backend có thể lấy giá trị đầu, cuối hoặc danh sách, tùy code. **Không tự hợp nhất hoặc bỏ tham số trùng** ở edge nếu origin xử lý khác nhau.

Một canonicalization đúng cần được định nghĩa bằng hợp đồng giữa edge và origin: thứ tự tham số, cách decode, chữ hoa/thường, giá trị mặc định, giới hạn chiều rộng và cách xử lý tham số lặp. Khi chưa chắc, giữ nguyên hoặc bypass trường hợp bất thường để tránh trả sai.

## 4. Query string: include, ignore hay whitelist?

Query string là nguồn gây phân mảnh cache phổ biến. Một ảnh được gắn `?utm_campaign=...`, `?fbclid=...` hay một tham số theo dõi thay đổi có thể tạo hàng nghìn key khác nhau dù byte ảnh giống hệt.

Ba cách tư duy:

| Chính sách | Ví dụ | Khi nào phù hợp | Rủi ro |
| --- | --- | --- | --- |
| Giữ mọi tham số query trong key | `?width=400&utm=x` | Origin thực sự phụ thuộc toàn bộ query | Nhiều key dư thừa, giảm hit ratio |
| Bỏ toàn bộ query khỏi key | `?width=400` và `?width=800` gộp lại | Chỉ khi query không bao giờ thay đổi nội dung/ủy quyền | Sai biến thể, cache poisoning |
| Chỉ giữ allowlist tham số | `width`, `format`, `locale` | Có hợp đồng rõ về tham số ảnh hưởng nội dung | Bỏ sót tham số có nghĩa thì trả sai |

**Ví dụ thiết kế ảnh sản phẩm:**

```text
URL nguồn: /images/p1.jpg?format=webp&width=400&utm_source=ads
Ý nghĩa:
  format      -> quyết định định dạng ảnh
  width       -> quyết định chiều rộng
  utm_source  -> chỉ phục vụ analytics

Cache key đề xuất:
  host + path + normalized(format, width)

Điều kiện:
  width thuộc tập kích thước được hỗ trợ
  format thuộc định dạng cho phép
  origin không thay nội dung theo utm_source
  request không có dữ liệu riêng hoặc auth
```

Nếu edge có tính năng *ignore query parameters* hoặc *query parameter whitelist*, cần hiểu rõ nó ảnh hưởng **chỉ cache key** hay đồng thời **URL gửi tới origin**. Bỏ tham số khỏi key nhưng vẫn chuyển nó tới origin sẽ chỉ an toàn nếu tham số đó không thay response.

**Cẩn thận với tham số ký URL:** `signature`, `expires`, token tạm thời và ID người dùng có thể tham gia xác thực. Không bỏ chúng khỏi key rồi cache response dùng chung, trừ khi cơ chế xác thực được thực hiện **trước cache hit** bằng tính năng/logic được hỗ trợ và đã được kiểm chứng. Cách mặc định an toàn là bypass nội dung riêng và dùng chính sách edge authentication chuyên dụng theo thiết kế.

## 5. Header và cookie có thể làm thay đổi response

Không phải mọi biến thể nằm trong query. Origin có thể trả:

- Nội dung tiếng Việt hoặc tiếng Anh theo `Accept-Language`.
- HTML khác theo cookie thử nghiệm A/B.
- Ảnh WebP/AVIF theo khả năng client được suy ra từ header.
- Response riêng theo `Authorization` hoặc cookie phiên.
- CORS header khác theo `Origin` của request.

Nếu shared cache không phân biệt biến thể cần thiết, dữ liệu hoặc header trả về có thể sai.

### 5.1. Vai trò của Vary

Header `Vary` cho biết những trường request ảnh hưởng đến đại diện response, ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language
```

Một cache tuân thủ `Vary` cần dùng đúng biến thể khi tái sử dụng response. **Không giả định một CDN cụ thể tự động hỗ trợ mọi giá trị Vary hoặc tạo key theo header như mong muốn.** Hãy kiểm tra hành vi thực tế của sản phẩm, tính năng cache key theo header và thứ tự rule. Header `Vary: *` mang ngữ nghĩa không cho shared cache tái sử dụng response theo cách thông thường.

Ví dụ sản phẩm quốc tế hóa:

| Request | Response | Yêu cầu cache |
| --- | --- | --- |
| `Accept-Language: vi` | Nội dung tiếng Việt | Tách biến thể `vi` |
| `Accept-Language: en` | Nội dung tiếng Anh | Tách biến thể `en` |
| `Accept-Language: vi-VN,vi;q=0.9,en;q=0.5` | Có thể vẫn là tiếng Việt | Chuẩn hóa thành locale ứng dụng hỗ trợ nếu logic origin tương ứng |

Đưa nguyên toàn bộ `Accept-Language` vào key có thể gây vô số biến thể vì header dài và thứ tự khác nhau. Thường tốt hơn nếu ứng dụng sử dụng **locale rõ ràng trong path hoặc query**, chẳng hạn `/vi/products` và `/en/products`, và CDN key theo locale đó.

### 5.2. Cookie: không phải cookie nào cũng tương đương

Cookie analytics không nhất thiết thay đổi nội dung, trong khi cookie phiên có thể quyết định danh tính. Bỏ **mọi** cookie khỏi cache key rồi cache response riêng là rủi ro rò rỉ dữ liệu; đưa toàn bộ cookie vào cache key cũng làm phân mảnh cache và giảm hit ratio.

Đối với **HTML/JSON cá nhân hóa**, chọn mặc định: **bypass shared cache**. Chỉ cache nhiều biến thể theo cookie khi đã có kiến trúc kiểm soát rõ ràng về privacy, invalidation và các tính năng edge hỗ trợ. Với nội dung công khai có cookie analytics, có thể chuẩn hóa hoặc loại cookie không ảnh hưởng response sau khi đã xác minh code origin.

### 5.3. Authorization và Set-Cookie

Theo cách tiếp cận an toàn:

- Request mang `Authorization` thường phải đi qua origin/authorization layer trừ khi có cấu hình edge-auth và cache được thiết kế, kiểm chứng chặt chẽ.
- Response có `Set-Cookie` thường không nên được lưu trong shared cache, vì có thể phát cookie phiên của người này cho người khác.
- `Cache-Control: private` giới hạn việc tái sử dụng trong **private cache**, không cho shared cache lưu theo ngữ nghĩa HTTP; `no-store` yêu cầu cache không lưu response.
- Nếu response là dữ liệu đặc biệt nhạy cảm, gửi `Cache-Control: no-store` và cấu hình CDN bypass/no-cache tương ứng để tránh phụ thuộc một lớp.

Chú ý: không phải mọi header Cookie hay Authorization đều luôn có cùng ý nghĩa; quy tắc triển khai cần dựa vào tính năng và chính sách sản phẩm. Với ứng dụng kinh doanh, ưu tiên quyết định bảo thủ khi chưa chứng minh được dữ liệu an toàn để chia sẻ.

## 6. TTL: bao lâu thì bản sao trở nên cũ?

TTL trong CDN là khoảng thời gian đối tượng cache còn **fresh** trước khi cần làm mới/xác thực theo chính sách. TTL không phải thời gian đối tượng chắc chắn bị xóa khỏi bộ nhớ; bản sao stale có thể được giữ hoặc phục vụ theo cơ chế và điều kiện dịch vụ.

Các yếu tố cần cân nhắc:

1. **Tần suất thay đổi:** ảnh đã version hóa hiếm thay; giá sản phẩm có thể thay theo giờ.
2. **Mức chấp nhận dữ liệu cũ:** avatar public chậm vài phút có thể chấp nhận; tồn kho/giao dịch thường yêu cầu tươi hơn.
3. **Chi phí origin:** TTL ngắn làm nhiều MISS, tăng request tới OSS/ALB/Java/RDS.
4. **Độ phổ biến:** nội dung ít truy cập có thể không tái dùng được dù TTL dài.
5. **Cơ chế purge và versioning:** có thể giữ TTL dài cho tệp immutable vì đổi URL khi nội dung đổi.
6. **Khả năng invalidation:** nếu phải xóa cache ngay, thiết kế quy trình purge và kiểm chứng độ trễ.
7. **Mức hỗ trợ của CDN:** thứ tự ưu tiên giữa rule CDN, response header origin, TTL mặc định và negative cache phải kiểm tra.

### 6.1. Các HTTP cache directive thường gặp

| Header/directive | Ý nghĩa tổng quát | Lưu ý |
| --- | --- | --- |
| `Cache-Control: public` | Response có thể được lưu trong shared cache nếu các điều kiện khác phù hợp | Không dùng mặc định với dữ liệu theo user |
| `max-age=60` | Response còn fresh trong khoảng 60 giây theo HTTP caching | Áp dụng với cache không có directive cụ thể hơn |
| `s-maxage=300` | Freshness cho shared cache theo HTTP caching | Có thể khác browser `max-age` |
| `private` | Chỉ private cache được lưu theo ngữ nghĩa HTTP | Dữ liệu nhạy cảm thường cần thêm `no-store` |
| `no-store` | Không lưu request/response theo ngữ nghĩa cache | Ưu tiên cho thông tin cá nhân, token, đơn hàng |
| `no-cache` | Có thể lưu nhưng phải revalidate trước khi dùng lại | **Không đồng nghĩa** “không lưu” |
| `must-revalidate` | Khi stale, cần xác thực lại trước khi dùng theo ngữ nghĩa directive | Không tự bảo đảm failover khi origin lỗi |
| `immutable` | Gợi ý tài nguyên không đổi trong thời gian fresh | Dùng cho file có URL fingerprint |
| `ETag` / `Last-Modified` | Validator phục vụ conditional request | Giúp nhận `304 Not Modified` khi nội dung chưa đổi |

Ví dụ một response static asset đã đặt fingerprint:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Cache-Control: public, max-age=31536000, immutable
ETag: "build-7f29c1"
```

TTL một năm chỉ phù hợp khi URL đổi theo byte nội dung: `app.7f29c1.js` phải khác URL `app.81d3f9.js` nếu file đổi. Nếu dùng đường dẫn cố định `/assets/app.js` rồi thay file tại origin, TTL dài có thể khiến client tiếp tục tải bản cũ.

### 6.2. TTL ở browser và edge có thể khác nhau

Ví dụ response danh mục public:

```http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v18"
```

Theo ngữ nghĩa HTTP tiêu chuẩn, browser có thể xem response fresh 60 giây, còn shared cache có thể xem fresh 300 giây. Thực tế CDN có thể có **cache TTL override** hoặc các ràng buộc riêng. Kiểm tra xem edge tôn trọng origin header hay rule ưu tiên do bạn cấu hình; đo cả header trả về cho client.

### 6.3. TTL gợi ý theo loại nội dung

| Nội dung | TTL khởi điểm để cân nhắc | Có thể cache shared? | Cách cập nhật |
| --- | --- | --- | --- |
| JS/CSS có hash tên file | Dài, ví dụ 1 năm | Có | Thay URL theo bản build |
| Ảnh sản phẩm public có object key/version | Dài, ví dụ 1 ngày đến nhiều tháng | Có | Version key hoặc purge |
| Ảnh sản phẩm chưa version | Trung bình, ví dụ vài giờ | Có nếu không có dữ liệu riêng | Purge sau cập nhật |
| Danh mục public ít đổi | Ngắn/trung bình, ví dụ 60–300 giây | Có nếu mọi người nhận cùng kết quả | Revalidation/purge |
| Giá hoặc tồn kho public thay liên tục | Rất ngắn hoặc bypass theo SLA | Chỉ nếu chấp nhận stale rõ ràng | TTL ngắn + kiểm chứng |
| Trang đăng nhập, giỏ hàng, đơn hàng | Không cache shared | Không | `private, no-store` và bypass |
| API thanh toán, token, OTP | Không lưu | Không | `no-store` và bypass |
| SSE/WebSocket/giao dịch thời gian thực | Bypass | Không theo mô hình cache HTTP response thông thường | Forward trực tiếp tới runtime |

Các TTL trong bảng **không phải giá trị khuyến nghị chính thức của Alibaba Cloud**. Chúng là giả định khởi đầu để người học đo thử. Quyết định production cần dựa trên SLA, tính chất dữ liệu, budget và khả năng purge/refresh thực tế.

### 6.4. Validator và 304

Khi cached response hết fresh, cache hoặc client có thể dùng:

```http
GET /api/public/catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v18"
```

Origin nếu xác định nội dung chưa đổi có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v18"
Cache-Control: public, max-age=60, s-maxage=300
```

`304` giúp giảm truyền body, nhưng request tới origin vẫn có chi phí/latency. Muốn giảm cả số lần hỏi origin, cần chọn TTL hợp lý, dùng file immutable khi phù hợp và quan sát hit ratio. `ETag` chỉ hữu ích nếu validator phản ánh đúng phiên bản representation; với ảnh biến thể hoặc dữ liệu thay đổi theo locale, phải bảo đảm mỗi biến thể được xác thực đúng.

## 7. Thiết kế quy tắc bypass cache

**Bypass** là quyết định không dùng bản sao shared cache cho một luồng request hoặc response. Định nghĩa chính xác có thể gồm hai phần: **không đọc từ edge cache** và **không ghi phản hồi vào edge cache**. Một số sản phẩm phân biệt bypass lookup, không cache theo status/header, hoặc pass through; cần xác nhận cả hai chiều.

### 7.1. Những đường dẫn thường phải bypass

| Nhóm request/response | Ví dụ | Vì sao |
| --- | --- | --- |
| Đăng nhập, đăng xuất, refresh token | `/auth/login`, `/auth/refresh` | Response gắn với phiên/credential |
| Thông tin cá nhân | `/api/me`, `/api/orders/*` | Dữ liệu riêng, phụ thuộc Authorization |
| Giỏ hàng, thanh toán | `/api/cart`, `/api/payments` | Tính đúng giao dịch và dữ liệu nhạy cảm |
| API thay đổi dữ liệu | `POST/PUT/PATCH/DELETE` | HTTP mutation không nên được phục vụ từ GET cache |
| Admin và cấu hình | `/admin/*`, `/internal/*` | Có thể lộ dữ liệu, sai phiên |
| Callback/webhook | `/webhooks/*` | Chữ ký/request body và side effect phải tới origin |
| Streaming/real-time | `/events`, `/ws/*` | Luồng dài hoặc protocol khác cache thông thường |
| Dữ liệu có `Set-Cookie` | Response thiết lập phiên | Nguy cơ lưu/phát cookie sai |
| Nội dung mang token/OTP | URL hoặc body chứa thông tin xác thực | Không phù hợp shared cache |

Dùng **quy tắc chặn lưu ở edge** lẫn **HTTP headers ở origin**. Đừng đặt hết trách nhiệm lên một regex path: API mới có thể được thêm sau này, hoặc một endpoint public bắt đầu trả dữ liệu cá nhân hóa theo cookie.

### 7.2. Phương thức HTTP không phải yếu tố duy nhất

CDN thường tập trung vào việc cache `GET`/`HEAD` theo tính năng. Không vì vậy mà mọi `GET` đều an toàn: `GET /api/me` vẫn riêng theo người dùng. Ngược lại, có các ứng dụng dùng POST để lấy dữ liệu nhưng quy tắc caching khác; bài học này chọn **mặc định bypass tất cả request không phải GET/HEAD**, trừ khi có thiết kế cụ thể và dịch vụ edge hỗ trợ một cách được kiểm thử.

### 7.3. Quy tắc ưu tiên

Một ma trận thứ tự **logic đề xuất** cho policy:

1. Nếu request hoặc response chứa dữ liệu cá nhân/nhạy cảm → bypass/no-store.
2. Nếu URL/method thuộc nhóm mutation hoặc private API → bypass.
3. Nếu object có URL đã version hóa và công khai → cache dài.
4. Nếu response public thay đổi theo query/header → cache theo key có biến thể phù hợp.
5. Nếu response public thay đổi liên tục → TTL ngắn hoặc bypass.
6. Với URL chưa phân loại rõ → mặc định bypass hoặc áp TTL ngắn, đo và phê duyệt trước khi tăng.

**Đây là thứ tự quyết định thiết kế**, không khẳng định Alibaba Cloud áp dụng các rule theo số thứ tự nêu trên. Trong console, thứ tự match, độ ưu tiên, rule inheritance và policy conflict phụ thuộc sản phẩm. Phải kiểm tra bằng một request khớp nhiều rule.

```mermaid
flowchart TD
    R["HTTP request"] --> S{"Dữ liệu riêng / auth / cookie phiên?"}
    S -->|Có| B["BYPASS: không đọc/ghi shared cache"]
    S -->|Không| M{"GET/HEAD và tài nguyên public?"}
    M -->|Không| B
    M -->|Có| V{"URL version hóa, immutable?"}
    V -->|Có| LONG["Cache lâu + key theo version"]
    V -->|Không| K{"Các biến thể được định nghĩa đúng?"}
    K -->|Không| B
    K -->|Có| T["Cache TTL theo freshness SLA"]
    LONG --> OBS["Kiểm thử correctness, HIT, chi phí"]
    T --> OBS
    B --> OBS
```

## 8. Ví dụ policy cho Spring Boot + OSS trên Alibaba Cloud

Giả sử `shop.example.com` đi qua lớp phân phối nội dung. Các origin của giải pháp:

- OSS bucket riêng lưu `/assets/*`, `/images/products/*` (thông qua origin access thích hợp; không cần mở bucket công cộng chỉ để CDN đọc).
- ALB forward tới Spring Boot `order-service` với `/api/*`, `/auth/*` và `/admin/*`.
- Spring Boot đọc RDS cho đơn hàng; truy cập OSS bằng RAM role đúng quyền.

Bảng đặc tả cache:

| Pattern | Loại nội dung | Cache key | TTL / directive | Bypass |
| --- | --- | --- | --- | --- |
| `/assets/*.{hash}.js`, `*.css` | Immutable public | Host + path | Dài, ví dụ 1 năm | Không |
| `/images/products/*` | Public, có biến thể | Host + path + `width` + `format` | Theo object lifecycle | Không, khi không có auth |
| `/api/public/catalog` | API public | Host + path + `locale` + `page` | Ví dụ 300 giây shared | Không nếu response chung |
| `/api/public/prices` | Giá public | Host + path + tham số nghiệp vụ | Rất ngắn hoặc bypass | Theo yêu cầu nghiệp vụ |
| `/api/me` | Dữ liệu cá nhân | Không dùng shared cache | `private, no-store` | Có |
| `/api/orders/*` | Đơn hàng | Không dùng shared cache | `private, no-store` | Có |
| `/auth/*`, `/admin/*` | Xác thực/quản trị | Không dùng shared cache | `no-store` | Có |
| `/webhooks/*` | Callback | Không dùng shared cache | `no-store` | Có |
| `/events`, `/ws/*` | Streaming | Không áp mô hình response cache thường | Không cache | Có |

**Hai cảnh báo:** (a) biểu thức `*.{hash}.js` chỉ là ký hiệu mẫu, không phải cú pháp glob chính thức trên Alibaba Cloud; (b) nếu một tài nguyên `/images/products/*` được trả về khác nhau theo token/user/cookie thì phải thiết kế lại thành private hoặc dùng cơ chế kiểm soát quyền trước edge, không áp policy public này.

### 8.1. Sơ đồ request nội dung công khai và riêng tư

```mermaid
sequenceDiagram
    actor Client
    participant Edge as CDN/Edge
    participant OSS as OSS Origin
    participant APP as Spring Boot qua ALB
    Client->>Edge: GET /assets/app.7f29c1.js
    alt Edge có bản sao fresh
        Edge-->>Client: 200 từ cache (HIT)
    else Chưa có/đã hết fresh
        Edge->>OSS: GET object
        OSS-->>Edge: Body + HTTP cache headers
        Edge-->>Client: 200 và lưu nếu policy cho phép
    end
    Client->>Edge: GET /api/orders/123 + Authorization
    Edge->>APP: Bypass cache, forward request
    APP->>APP: Xác thực và kiểm tra quyền theo order
    APP-->>Edge: 200 private/no-store hoặc 403
    Edge-->>Client: Response không được lưu vào shared cache
```

Tách public và private theo chính sách route/origin của edge giúp dễ kiểm tra. Với OSS, cần bảo vệ origin, kiểm tra quyền đọc của CDN bằng cơ chế hỗ trợ và tránh cho client đi vòng qua origin làm mất kiểm soát truy cập nếu nội dung cần giới hạn.

## 9. Thực thi HTTP cache headers trong Spring Boot

Backend phải mô tả rõ semantics của dữ liệu, dù CDN có rule riêng. Dùng `Cache-Control` ở origin giúp browser, proxy và hệ thống phân phối hiểu ý định của ứng dụng.

### 9.1. Public catalog có TTL phân biệt browser và shared cache

Ví dụ Spring Web với Spring Boot (được cung cấp các import Java tương ứng):

```java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/public")
class PublicCatalogController {

    private final CatalogService catalogService;

    PublicCatalogController(CatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @GetMapping("/catalog")
    ResponseEntity<CatalogResponse> catalog(
            @RequestParam(defaultValue = "vi") String locale,
            @RequestParam(defaultValue = "1") int page) {

        CatalogResponse result = catalogService.findPage(locale, page);

        return ResponseEntity.ok()
                .header(HttpHeaders.CACHE_CONTROL,
                        "public, max-age=60, s-maxage=300")
                .contentType(MediaType.APPLICATION_JSON)
                .body(result);
    }
}
```

`CatalogService` và `CatalogResponse` là thành phần nghiệp vụ cần định nghĩa trong dự án; ví dụ thể hiện **cách xuất HTTP header**. Trước khi dùng policy cache cho controller này, cần bảo đảm response thực sự **không thay đổi theo user**, locale và page được kiểm soát đầu vào, và CDN cache key bao gồm các tham số ảnh hưởng nội dung.

Nếu danh mục cần phản ánh khuyến mại hoặc tồn kho tức thời, TTL 300 giây có thể không phù hợp; hãy đo chậm dữ liệu tối đa cho phép, điều chỉnh TTL hoặc bypass theo từng endpoint.

### 9.2. Đơn hàng riêng phải no-store

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderResponse> get(@PathVariable String id) {
        OrderResponse order = orderService.readForCurrentUser(id);
        return ResponseEntity.ok()
                .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
                .body(order);
    }
}
```

`OrderService#readForCurrentUser` phải xác thực danh tính và kiểm tra quyền sở hữu đơn hàng; các kiểu `OrderService` và `OrderResponse` là giả định. `private, no-store` chỉ xử lý policy cache, **không phải cơ chế authorization**. Tại edge, cấu hình bypass cho `/api/orders/*` và xác minh response không bị lưu dù có request GET lặp lại.

### 9.3. Tệp immutable và ETag

Nếu Spring Boot phục vụ static asset có version trong tên, có thể xuất:

```http
Cache-Control: public, max-age=31536000, immutable
ETag: "asset-hash"
```

Với object từ OSS, cấu hình metadata HTTP tương ứng khi upload hoặc tại origin/CDN theo cơ chế hỗ trợ. Không gắn `immutable` cho đường dẫn có thể bị ghi đè mà không đổi URL. Cần bảo đảm `Content-Type`, `Content-Encoding` và `Vary` nếu có biến thể nén/định dạng; tránh đưa secret/token vào object metadata.

## 10. CDN configuration và HTTP origin headers: ai quyết định TTL?

Có nhiều nguồn cấu hình tác động cùng một response:

- Rule theo domain, directory/file extension, path hoặc loại request tại CDN.
- `Cache-Control`, `Expires`, `ETag`, `Last-Modified` trả bởi OSS/ALB/Spring Boot.
- CDN cache override, quy tắc bỏ qua cache, cache key/parameter normalization, status code TTL.
- HTTP request headers như `Cache-Control: no-cache` từ client (xử lý tùy CDN và chính sách).
- Browser cache control sau khi edge trả response.

**Quy tắc ưu tiên cuối cùng phụ thuộc sản phẩm và cấu hình của Alibaba Cloud.** Có thể CDN tôn trọng origin header ở chế độ này nhưng override ở chế độ khác. Không suy rằng việc sửa `Cache-Control` trong Spring Boot sẽ có hiệu lực tại edge nếu rule CDN đang ép TTL khác.

Một mẫu quy trình cấu hình:

1. Phân loại URL thành public immutable/public variable/private.
2. Quyết định response header xuất ở origin.
3. Cấu hình cache key cho **đúng biến thể**.
4. Định nghĩa bypass có ưu tiên tương ứng với API riêng tư.
5. Định nghĩa TTL cho các nhóm public còn lại.
6. Kiểm tra cách dịch vụ xử lý header `Vary`, `Set-Cookie`, `Authorization`, query và các status code.
7. Thử trực tiếp request ở edge và origin; đối chiếu bằng chứng để phát hiện conflict.
8. Lưu phiên bản rule và rollback nếu dữ liệu bị sai.

## 11. Cache poisoning, cache deception và rò rỉ dữ liệu

### 11.1. Cache poisoning do key không đầy đủ

Ví dụ origin sử dụng header `X-Theme: dark` để trả CSS khác, nhưng CDN cache key chỉ gồm host và path. Nếu client A có thể làm origin trả phiên bản `dark` và CDN lưu dưới key chung, client B có thể nhận nhầm CSS đó.

Nghiêm trọng hơn, nếu một query/header không được key xét tới lại được origin đưa vào response HTML không escape, kẻ tấn công có thể đầu độc bản sao để người khác nhận nội dung độc hại.

**Biện pháp:** cache key chứa mọi chiều thay đổi representation, hạn chế biến thể, validate input, escape output, không tin header do client tự gửi và kiểm tra cache behavior với hai request có input khác nhau.

### 11.2. Web cache deception

Một ứng dụng có thể trả dữ liệu cá nhân tại một URL trông giống tệp tĩnh, ví dụ:

```text
/api/me/avatar.css
/account/statement.pdf
```

Nếu CDN có rule “mọi `*.css` hoặc `*.pdf` đều cache public”, dữ liệu riêng có thể bị lưu nhầm. **Không dựa độc lập vào phần mở rộng file** để kết luận public; cần kiểm tra cả route, authentication, response header và loại nội dung.

### 11.3. Signed URL và cache key

OSS hoặc hệ thống upload/download có thể dùng URL ký giới hạn thời gian. Hai yêu cầu có chữ ký khác nhau nhưng trỏ cùng object có thể tạo nhiều cache key, giảm hit ratio. Tuy nhiên, **bỏ chữ ký khỏi cache key** mà không kiểm soát quyền đúng trước cache hit có thể biến tài liệu riêng thành tài nguyên công khai.

Mẫu mặc định an toàn:

- Download riêng: bypass shared cache, xác minh quyền tại API hoặc cơ chế edge auth được hỗ trợ.
- Tài nguyên công khai có URL version/hash: dùng cache key ổn định, không đưa credential vào URL.
- Nếu cần caching nội dung được ký, kiến trúc phải chứng minh rằng mỗi request đều được xác thực ở một lớp **không bị cache bypass vượt qua**, và nội dung trả ra phù hợp với từng principal.

### 11.4. Cross-origin và CORS

Nếu edge cache cả `Access-Control-Allow-Origin` được origin sinh theo header `Origin`, cần đảm bảo cache tách biến thể hoặc sử dụng response CORS không phụ thuộc origin theo thiết kế cho phép. Một response CORS sai có thể làm browser từ chối request hoặc phản ánh sai policy. CORS không bảo vệ resource trước request không qua browser và không thay cho authorization.

### 11.5. Checklist bảo mật của shared cache

- [ ] Chỉ đưa dữ liệu công khai vào nhóm có thể shared cache.
- [ ] Tất cả API theo người dùng, thanh toán, token và admin đã bypass.
- [ ] Có policy với `Authorization`, `Cookie`, `Set-Cookie` và `Cache-Control: private/no-store`.
- [ ] Cache key không bỏ tham số/header thay đổi nội dung hoặc quyền.
- [ ] Không dùng `*` theo extension để cache một private API.
- [ ] Input ảnh/query được giới hạn để chống bùng nổ số biến thể.
- [ ] URL ký không bị vô hiệu hóa kiểm tra quyền chỉ vì muốn tăng hit ratio.
- [ ] Rule và origin headers đã được kiểm thử bằng nhiều principal khác nhau.
- [ ] Bật HTTPS, bảo vệ origin, phân quyền RAM tối thiểu và quan sát thay đổi cấu hình.

## 12. Cache hit, miss, stale và invalidation

Một request đi qua edge có thể rơi vào các tình huống:

| Trạng thái logic | Điều xảy ra | Cần quan sát |
| --- | --- | --- |
| **MISS** | Chưa có bản sao phù hợp; cần lấy origin | Latency origin, request count |
| **HIT** | Bản sao fresh, key khớp, edge đáp ứng | Tốc độ, hit ratio |
| **STALE/EXPIRED** | Bản sao không còn fresh; cần xử lý theo chính sách revalidation/refresh | Hành vi và khả năng phục vụ stale |
| **BYPASS** | Request/response không được cache theo rule | Đường tới origin, tính đúng |
| **PURGE/INVALIDATION** | Đối tượng cache được xóa/đánh dấu cần làm mới theo khả năng dịch vụ | Thời gian lan truyền, request MISS sau đó |
| **PREFETCH/PREHEAT** | Chủ động làm nóng một số object nếu dịch vụ hỗ trợ | Tải origin, băng thông và giới hạn |

Không phải mọi sản phẩm đều dùng đúng các chuỗi `HIT`/`MISS` trong header HTTP; trạng thái có thể nằm trong response headers, console metrics, real-time logs hoặc analytics. `Age` trong HTTP có thể giúp nhận biết tuổi của bản sao khi được cung cấp, nhưng không dựa vào một header chưa xác minh là luôn tồn tại.

### 12.1. Purge không thay thế versioning

Nếu thay nội dung `/assets/app.js` và purge cache, vẫn có browser hoặc proxy giữ bản cũ tùy `Cache-Control` và thời điểm thực hiện. Với JS/CSS, đặt **hash trong URL** là chiến lược mạnh hơn:

```text
/assets/app.7f29c1.js    -> phiên bản cũ
/assets/app.81d3f9.js    -> phiên bản mới
```

HTML entrypoint thường có TTL ngắn hoặc revalidate để dẫn client tới file phiên bản mới; còn asset có hash có thể được cache lâu. Giữ file cũ đủ thời gian để các trang HTML đang cache vẫn tải được dependency tương ứng.

### 12.2. Invalidation cho danh mục public

Khi cập nhật giá/mô tả sản phẩm:

1. Ghi transaction tại database.
2. Xác định những URL/query variants bị ảnh hưởng.
3. Phát hành purge/invalidation theo API hoặc Console nếu sản phẩm hỗ trợ.
4. Theo dõi thời gian hiệu lực và cache MISS sau đó.
5. Đảm bảo thời gian hiển thị stale còn chấp nhận được ngay cả khi purge chậm.
6. Nếu hệ thống cần nhất quán mạnh tại request, bypass hoặc đọc dữ liệu trực tiếp từ origin theo thiết kế.

Không mặc định purge một URL gốc sẽ xóa tất cả biến thể theo query, header hoặc cache key custom; kiểm tra cơ chế invalidation của dịch vụ.

## 13. Negative caching và tình huống lỗi

CDN có thể được cấu hình cache status code như `404`, redirect hoặc một số response khác tùy tính năng. Điều này có lợi khi giảm tải cho origin đối với đường dẫn không tồn tại, nhưng cũng có thể khiến kết quả lỗi kéo dài sau khi tài nguyên được tạo.

Ví dụ:

- Client request `/images/products/new-sku.jpg` trước khi upload xong → nhận 404.
- Nếu cache 404 trong 10 phút, upload thành công sau đó chưa chắc khiến client thấy ảnh ngay.
- Nếu cache 500/503 quá lâu, lỗi tạm thời của Java có thể bị nhân rộng thành outage kéo dài.

**Định hướng:** đặt TTL lỗi riêng theo loại response và khả năng chấp nhận. Tránh cache các 401/403 gắn với danh tính theo cơ chế shared cache, đặc biệt khi user/role có thể thay đổi. Kiểm tra rule trạng thái HTTP, response header từ origin và thứ tự áp dụng trên Alibaba Cloud CDN cụ thể.

`stale-while-revalidate` hoặc `stale-if-error` trong HTTP là những cơ chế liên quan đến phục vụ dữ liệu cũ; mức hỗ trợ và hành vi của CDN phải được kiểm chứng, không mặc định có thể bật cho mọi URL. Với giá/tồn kho/giao dịch, phục vụ stale khi origin lỗi có thể là quyết định nghiệp vụ không chấp nhận được.

## 14. Đo lường hiệu quả cache và chi phí

Đừng tối ưu hit ratio bằng cách cache dữ liệu riêng hoặc làm sai nội dung. Cần đo cả **hiệu suất và tính đúng**.

### 14.1. Các chỉ số cơ bản

- **Request hit ratio** = số request được phục vụ từ cache / tổng request đủ điều kiện trong tập đo. Cần xác định rõ denominator và cách sản phẩm phân loại request.
- **Byte hit ratio** = số byte được phục vụ từ cache / tổng byte phục vụ trong tập đo.
- **Origin request rate** = số request đến OSS/ALB/Java, dùng để đo tải thật ở backend.
- **Origin bandwidth / egress** = số byte truyền từ origin tới edge, có tác động chi phí.
- **Latency p50/p95/p99** = độ trễ người dùng khi HIT, MISS, bypass.
- **4xx/5xx rate** = lỗi theo nhóm endpoint và trạng thái cache.
- **Cache key cardinality** = số lượng biến thể/key tạo ra từ một nội dung logic; tăng bất thường có thể gây cache fragmentation.

**Ví dụ số học:** Trong 10.000 request ảnh public, 8.000 request HIT, 2.000 MISS: request hit ratio = 80% nếu tất cả được tính vào tập đo. Điều đó không có nghĩa tiết kiệm chính xác 80% chi phí, vì phí CDN, byte transfer, request lớn/nhỏ và origin pricing có mô hình khác nhau.

### 14.2. Chi phí cần tính

| Nguồn chi phí | Quan hệ với cache |
| --- | --- |
| CDN outbound traffic | HIT vẫn dùng băng thông từ edge tới client và có thể bị tính phí |
| CDN request/features | Số request và tính năng chuyên biệt có thể tạo chi phí |
| OSS origin traffic/request | MISS và revalidation làm tăng request/traffic tới OSS |
| ALB/ECS/SAE/ACK | MISS và bypass làm tăng tải backend |
| RDS/Tair | API public không cache có thể tăng query/downstream |
| Log/analytics | Ghi log chi tiết, thời gian lưu dữ liệu và volume có chi phí |
| Purge/prefetch | Có thể có quota hoặc mô hình phí riêng; tạo tải tới origin |

Kiểm tra bảng giá và mô hình tính phí **đúng sản phẩm/Region/gói** tại thời điểm triển khai. Một CDN có hit ratio cao vẫn có thể tốn tiền hơn dự tính nếu traffic ra Internet và log retention lớn.

### 14.3. Ma trận mục tiêu tối ưu

| Mục tiêu | Điều cần làm | Cảnh báo |
| --- | --- | --- |
| Giảm origin load | Cache public immutable và public API an toàn | Không cache response riêng tư |
| Giảm stale | TTL ngắn, versioning, invalidation đúng | MISS tăng; cần cân đối tải |
| Giảm số key | Whitelist query có ý nghĩa, chuẩn hóa biến thể | Không bỏ tham số làm thay response |
| Giảm latency | Edge HIT, nén, tối ưu kích thước ảnh | Cache không sửa được bottleneck authentication |
| Giảm chi phí | Đo byte hit ratio và origin egress, tránh variants thừa | CDN vẫn có chi phí riêng |
| Tăng an toàn | Bypass auth, Set-Cookie, admin; test nhiều principal | Đừng tối ưu HIT bằng cách mở quyền |

## 15. Lab: thiết kế và kiểm tra cache policy

### 15.1. Môi trường thử nghiệm

Chuẩn bị **một môi trường lab riêng** với tên miền được phép sử dụng, lớp phân phối nội dung trên Alibaba Cloud phù hợp, hai loại origin (OSS cho tệp public và Spring Boot sau ALB cho API) hoặc mô hình đơn giản tương đương. Bật ngân sách/cảnh báo chi phí, logging tối thiểu cần thiết và danh tính RAM có quyền cấu hình đúng phạm vi.

Dữ liệu mẫu:

```text
/assets/app.a1b2c3.js
/images/products/p1.jpg
/api/public/catalog?locale=vi&page=1
/api/public/catalog?locale=en&page=1
/api/orders/1001
/auth/login
```

Dùng tài khoản thử nghiệm A và B có đơn hàng giả khác nhau. Không dùng dữ liệu khách hàng thật để kiểm thử rò rỉ cache.

### 15.2. Cài đặt policy thử nghiệm

| Quy tắc mong muốn | Chi tiết thiết kế |
| --- | --- |
| `/assets/*` | Cache public dài, URL đã hash, không phụ thuộc cookie |
| `/images/products/*` | Cache theo `width` và `format`; loại `utm_*` khỏi key nếu origin không dùng |
| `/api/public/catalog` | Cache public theo `locale` và `page`, TTL khoảng 60–300 giây để thử |
| `/api/orders/*` | Bypass shared cache, origin trả `private, no-store` |
| `/auth/*` | Bypass, origin trả `no-store` |
| Các đường dẫn chưa phân loại | Bypass trong giai đoạn đầu để kiểm chứng |

Khi Console có nhiều rule có khả năng giao nhau, xác minh rõ rule nào thắng. **Mục tiêu kiểm thử quan trọng hơn tên của rule**: không cần ép khớp một menu hoặc cấu hình từ CDN phiên bản khác.

### 15.3. Lệnh kiểm tra từ client

```bash
# Xem headers cho asset public. Thay hostname bằng domain lab thật.
curl -sSI https://cdn.example.com/assets/app.a1b2c3.js

# Gọi hai lần để đối chiếu HIT/MISS/tuổi cache theo header/log có sẵn.
curl -sS -D - -o /dev/null https://cdn.example.com/images/products/p1.jpg?width=400

# Đối chiếu biến thể được sử dụng trong cache key.
curl -sS -D - -o /dev/null 'https://cdn.example.com/images/products/p1.jpg?width=800'
curl -sS -D - -o /dev/null 'https://cdn.example.com/images/products/p1.jpg?width=400&utm_source=test'

# Public catalog theo locale
curl -sS -D - 'https://cdn.example.com/api/public/catalog?locale=vi&page=1'
curl -sS -D - 'https://cdn.example.com/api/public/catalog?locale=en&page=1'
```

Lệnh `curl -I` tạo request HEAD; một số edge/origin xử lý HEAD khác GET. Dùng `-D - -o /dev/null` với GET để xem headers mà không hiển thị body, sau đó so sánh **body hash/Content-Type/Content-Length** khi kiểm tra biến thể để biết có trả sai nội dung không. Không mặc định một header `X-Cache` nào đó chắc chắn tồn tại; dùng log/analytics chính thức của sản phẩm nếu header không được phát ra.

### 15.4. Test riêng tư với hai principal

Sử dụng token **giả lập có hiệu lực trong lab**, không in token vào log/screenshot:

1. Principal A gọi `GET /api/orders/1001`, nhận thông tin đơn của A.
2. Principal B gọi cùng URL với credential của B, phải bị từ chối hoặc nhận response chỉ đúng quyền của B.
3. Gọi lặp lại qua cùng CDN POP nếu có thể, không thấy phản hồi của A bị dùng lại cho B.
4. Xem response `Cache-Control: private, no-store` và trạng thái bypass/log edge.
5. Xóa một token/quyền lab và thử lại để chứng minh không có bản sao cached vô hiệu hóa authorization.
6. Thử `GET /api/me` hoặc trang admin và xác nhận quy tắc private/no-store.

**Kết quả bắt buộc:** không có response riêng tư nào trở thành đối tượng shared cache. Nếu chỉ nhìn thấy status 200/403 mà chưa xem nội dung và trạng thái cache thì chưa đủ bằng chứng.

### 15.5. Test TTL và invalidation

1. Tạo một file public version hóa, gọi vài lần, quan sát hit/miss.
2. Tạo một public catalog giả có version trong body như `catalogVersion: 1`.
3. Cập nhật origin thành version 2, ghi lại thời điểm.
4. Quan sát response trong thời gian TTL còn fresh và sau khi hết fresh.
5. Thực hiện purge/invalidation được hỗ trợ, đo khi nào edge trả version 2.
6. Kiểm tra cache ở ít nhất hai vị trí/mạng nếu có thể; ghi chú rằng POP và resolver khác nhau có thể khác thời điểm.
7. Với tệp có hash, tạo URL mới thay vì ghi đè, chứng minh bản mới được tải mà không cần purge URL cũ.

### 15.6. Ma trận nghiệm thu

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Asset cùng URL, không thay byte | Có cache hit sau warm-up khi policy cho phép |
| Hai ảnh `width=400` và `width=800` | Response khác nhau, không dùng nhầm key |
| Tham số tracking không làm đổi ảnh | Có thể gom key nếu origin xác nhận không phụ thuộc |
| `locale=vi` và `locale=en` | Không trả sai ngôn ngữ |
| Token A và B cho private order | Không chia sẻ response |
| POST/PUT/DELETE | Forward origin theo thiết kế, không phục vụ từ GET cache |
| Response `Set-Cookie`/`no-store` | Không lưu dùng chung |
| TTL hết | Revalidation hoặc fetch mới theo policy |
| Purge | Dữ liệu mới xuất hiện sau quá trình invalidation được kiểm chứng |
| Status 404 và 5xx | Không bị giữ bất ngờ lâu hơn yêu cầu |
| Origin tăng tải dưới traffic mô phỏng | Log/metric giải thích rõ HIT/MISS và request rate |
| Thay policy rồi rollback | Có bản cấu hình trước/sau và kiểm tra chức năng |

## 16. Chẩn đoán lỗi cache trong thực tế

| Triệu chứng | Nguyên nhân thường gặp | Hướng điều tra |
| --- | --- | --- |
| Mọi request đều MISS | TTL bằng 0, rule bypass, query/cookie nhiều biến thể, origin header no-store | Xem policy hiệu lực, key, HTTP headers và edge logs |
| Ảnh trả sai kích thước | Key bỏ `width`/`format` hoặc origin normalization lệch | So sánh key logic, response bytes và query |
| API public trả sai ngôn ngữ | Bỏ `locale` hoặc không xét biến thể `Vary` | Kiểm tra cả cache key và origin behavior |
| Người dùng B thấy dữ liệu A | Private endpoint bị cache hoặc key không xét danh tính | Ngăn phục vụ, bypass/purge, điều tra bảo mật ngay |
| Cập nhật object nhưng client vẫn thấy cũ | TTL dài, browser cache, edge cache, version URL không đổi | Đối chiếu origin, edge, browser và Age/header |
| Purge không làm mới tất cả | Các biến thể query/host hoặc POP chưa invalidated | Xem scope purge và log từng URL biến thể |
| Bị cache 404 sau khi upload | Negative caching / error TTL | Xem status-code rule, purge đúng object |
| Có `Cache-Control: no-store` ở origin nhưng edge vẫn HIT | Rule CDN override, cache cũ hoặc header bị biến đổi | Kiểm tra hiệu lực rule, purge, response header tại edge |
| Hit ratio giảm khi marketing campaign bật | Tracking query được đưa vào key | Whitelist tham số có nghĩa sau kiểm tra origin |
| CDN nhanh nhưng RDS vẫn quá tải | Public API bypass hoặc request không được cache do thiết kế | Phân tích route/endpoint, query và origin metrics |
| Giá sản phẩm hiển thị trễ | TTL dài hơn SLA dữ liệu | Giảm TTL, version/invalidation hoặc bypass |
| HTTP 403 từ OSS origin | RAM/bucket policy, origin auth, signed URL hoặc endpoint | Kiểm tra request ID và quyền đọc origin, không mở bucket tùy tiện |
| CORS lỗi chỉ ở một domain | Header `Origin`/`Vary` bị cache dùng sai biến thể | Kiểm tra rule CORS và cache key |

### 16.1. Truy vết theo từng tầng

Khi nội dung trả sai, kiểm tra tuần tự:

1. Request thật: **URL, method, Host, query, request headers**, trạng thái đăng nhập.
2. Rule cache được áp dụng: domain/path, priority, bypass, TTL, cache key.
3. Edge response: HTTP status, headers, tuổi cache/hit metadata theo tính năng hỗ trợ.
4. Origin response: cùng URL/headers khi gọi trực tiếp bằng kênh được phép, body hash/ETag/Cache-Control.
5. Backend Java: request logs và trace ID cho biết origin có nhận request không.
6. OSS/RDS: object version, dữ liệu mới, quyền, region/endpoint.
7. Browser/client: DNS, local cache, HTTP keep-alive và cách xử lý header.
8. Sau sửa lỗi: purge các object chịu ảnh hưởng, thử lại hai principal/biến thể, kiểm tra metric và ghi bằng chứng.

**Bảo mật:** khi nghi ngờ leak dữ liệu do cache, ưu tiên dừng phục vụ cache của nhóm URL bị ảnh hưởng và xử lý theo quy trình sự cố của tổ chức trước khi tối ưu tỷ lệ HIT.

## 17. Quản trị thay đổi, IaC và vận hành

Một hệ thống có nhiều nhóm phát triển cần biến cache policy thành cấu hình có thể review. Những điều cần quản lý:

- **Owner của rule** và nhóm backend sở hữu đường dẫn.
- **Danh mục dữ liệu:** public, public có biến thể, private, sensitive, streaming.
- **Hợp đồng cache key:** hostname, path, query allowlist, header/cookie và normalize rule.
- **TTL có lý do:** SLA freshness, tần suất cập nhật, kế hoạch purge/rollout.
- **Bypass có kiểm thử:** authorization, Set-Cookie, private/no-store, new endpoints.
- **Tính nhất quán môi trường:** staging và production có rule được kiểm chứng, rollback version.
- **Tính quan sát:** hit ratio, origin requests, latency, 4xx/5xx, chi phí và cảnh báo.
- **Phân quyền:** RAM role/user tối thiểu cho người sửa CDN/OSS/origin và pipeline, không dùng credential chủ tài khoản trong CI.
- **Bảo vệ origin:** không để một origin riêng tư bị truy cập trực tiếp ngoài chính sách; SSL/TLS và ACL phù hợp.
- **Dọn tài nguyên thử nghiệm:** endpoint/CDN domain thử, log volume, băng thông và rule không còn dùng.

Khi dùng Terraform hoặc API cấu hình Alibaba Cloud CDN, tra cứu schema/tính năng hiện tại của đúng sản phẩm trước khi viết IaC; tránh sao chép tên attribute từ tài liệu của nhà cung cấp khác. Với thay đổi production, test trên staging, đánh giá scope của rule (một hostname hay nhiều domain), triển khai theo kế hoạch, theo dõi và có cách khôi phục cấu hình.

### 17.1. Playbook khi chuẩn bị release

1. Phân loại URL mới: có cá nhân hóa? có mutation? có public shareability?
2. Review query/header nào làm thay representation.
3. Thêm/chỉnh route rule và origin header tương ứng.
4. Chạy test cache correctness, đặc biệt **hai user khác nhau** và **hai biến thể ảnh/locale**.
5. Test TTL, purge, error status và rollback.
6. Đo origin request, latency, chi phí sau release.
7. Ghi owner và lịch rà soát cache policy.

## 18. Đồ án nhỏ và câu hỏi ôn tập

**Đề bài:** Một nhóm triển khai `order-service` Spring Boot trên Alibaba Cloud. Frontend lấy JS/CSS từ OSS; ảnh sản phẩm được resize qua lớp xử lý ảnh; catalogue public được đọc từ RDS; đơn hàng và giỏ hàng theo từng tài khoản. Thiết kế edge cache cho các đường dẫn đã nêu, chọn cache key, TTL và bypass sao cho vừa giảm tải vừa không rò rỉ dữ liệu.

**Bài nộp nên bao gồm:**

1. Bảng phân loại URL với owner, public/private, query/header ảnh hưởng response.
2. Công thức cache key khái niệm cho từng nhóm, giải thích tham số được giữ hoặc loại bỏ.
3. TTL và HTTP Cache-Control cho asset immutable, ảnh, catalog public và private API.
4. Rule bypass theo path/method/auth/cookie/response header phù hợp dịch vụ.
5. Sơ đồ luồng HIT, MISS, bypass với origin OSS và ALB/Spring Boot.
6. Test matrix với hai principal, hai locale, hai kích thước ảnh, query tracking, TTL và purge.
7. Kế hoạch giám sát hit ratio, origin requests, latency, lỗi và chi phí.
8. Quy trình rollback và xử lý khi phát hiện dữ liệu cached sai.

**Câu hỏi tự kiểm tra:**

1. Cache key khác TTL thế nào? Vì sao TTL đúng nhưng cache key sai vẫn gây lỗi?
2. Nếu query `width` quyết định ảnh, điều gì xảy ra khi bỏ nó khỏi key?
3. Vì sao có thể bỏ `utm_source` khỏi key trong một trường hợp nhưng không nên bỏ `signature`?
4. `Cache-Control: no-cache` khác `no-store` như thế nào?
5. Vì sao `private` không có nghĩa “không lưu ở browser”?
6. Khi nào nên dùng asset URL có hash thay vì liên tục purge cùng URL?
7. Vì sao `Vary: Accept-Language` có thể làm giảm hit ratio, và cách thay bằng locale rõ ràng?
8. Vì sao caching response có `Set-Cookie` trên edge là rủi ro?
9. Bản ghi `404` có thể gây lỗi gì sau khi object được upload?
10. Tại sao cache ratio cao không chứng minh hệ thống an toàn hoặc rẻ hơn?
11. Vì sao CDN rule bypass cho `/api/orders/*` vẫn nên đi cùng `no-store` ở Spring Boot?
12. Khi một URL bị trả nhầm dữ liệu, cách xác định lỗi nằm ở browser, edge, origin hay cache ứng dụng?

**Tiêu chí đạt:** Người học có thể chứng minh **tính đúng trước hiệu suất**: không chia sẻ private response, không trả nhầm image/locale, chọn TTL theo SLA, hiểu invalidation, đọc log HIT/MISS, xác định được nơi phát sinh chi phí và vận hành chính sách có rollback.

## 19. Tài liệu chính thức cần đối chiếu

Để cấu hình trên Alibaba Cloud thật, tra cứu **đúng sản phẩm bạn đang sử dụng** và phiên bản tài liệu tương ứng:

- **Alibaba Cloud CDN / Dynamic Content Delivery Network hoặc dịch vụ edge được chọn:** cache rules, cache key, URL parameter handling, cache TTL, bypass/no-cache và cache status code.
- **Cache configuration priority:** quan hệ giữa các rule, response HTTP headers, behavior khi origin trả `Cache-Control`, `Expires`, `Vary`, `Set-Cookie` hoặc `Authorization`.
- **Refresh/Purge/Preheat:** phạm vi xóa, quota, thời gian có hiệu lực, cách invalidation theo host/path/query.
- **OSS origin configuration:** object metadata, private bucket access, signed URL, CORS, ETag, content types và bảo vệ nguồn.
- **ALB / ECS / SAE / ACK / Function Compute:** cách phân phối request tới backend và health check, timeout/streaming.
- **RAM policies và audit:** quyền chỉnh sửa domain/caching configuration, bảo vệ origin, theo dõi thay đổi.
- **Monitoring, logs, pricing:** cache hit ratio, origin traffic, HTTP status, CDN bandwidth và chi phí theo gói/Region.
- **Spring Framework / Spring Boot HTTP caching:** `Cache-Control`, conditional GET/ETag và cache semantics của Java HTTP clients.

Một thiết kế cache đáng tin cậy bắt đầu từ câu hỏi **“hai request có được phép nhận cùng một response hay không?”**. Nếu có, định nghĩa cache key chính xác, chọn TTL theo mức chấp nhận stale và xây dựng khả năng invalidation. Nếu không, cho request đi tới origin với policy bypass và HTTP headers tương ứng. Sau đó mới tối ưu hit ratio và chi phí.
