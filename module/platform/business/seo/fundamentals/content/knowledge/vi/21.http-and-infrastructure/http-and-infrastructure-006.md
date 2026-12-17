# Đánh giá CDN, cache và khác biệt phản hồi theo vị trí hoặc user-agent

Trong chương **HTTP và hạ tầng**, bài học này hướng dẫn kiểm tra cách CDN và cache phân phối nội dung, đồng thời phát hiện trường hợp cùng một URL trả về phản hồi khác nhau theo vị trí truy cập, thiết bị hoặc user-agent. Những khác biệt này có thể là chủ đích hợp lệ, chẳng hạn chọn ngôn ngữ hoặc định dạng phù hợp, nhưng cũng có thể làm nội dung lỗi thời, sai vùng, sai thiết bị hoặc khiến crawler nhận phản hồi khác người dùng.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Vì vậy, khi đánh giá CDN và cache, cần xác định URL nào được phục vụ từ edge hay origin, cache key gồm những thành phần nào, response header cho biết điều gì và liệu người dùng ở các vùng hoặc crawler khác nhau có nhận nội dung nhất quán với mục tiêu hay không.

Sau bài học, bạn có thể:

- Giải thích vai trò của CDN, edge cache, origin và cache key.
- Đọc các header như `Cache-Control`, `Age`, `Vary`, `ETag`, `Last-Modified`, `Via` và header cache của nhà cung cấp.
- Phân biệt cache HIT, MISS, BYPASS, EXPIRED và STALE theo ngữ cảnh của nền tảng.
- Kiểm tra nội dung và status khác nhau theo vị trí địa lý, thiết bị hoặc user-agent.
- Đánh giá cách cache xử lý HTML, ảnh, CSS, JavaScript, redirect và API.
- Phát hiện cache key thiếu biến thể, cache poisoning và nội dung cá nhân hóa bị cache công khai.
- Phân biệt cá nhân hóa hợp lệ với cloaking hoặc phản hồi gây hiểu nhầm crawler.
- Xây dựng quy trình kiểm thử đa vùng, đa user-agent và xác minh bằng log/Search Console.
- Lập kế hoạch purge, kiểm tra sau deploy và đo tác động SEO.

## 1. CDN và cache hoạt động như thế nào?

CDN (Content Delivery Network) là mạng lưới máy chủ phân phối nội dung tại nhiều vị trí. Khi người dùng yêu cầu một tài nguyên, request thường được xử lý tại edge gần hoặc phù hợp với người dùng theo định tuyến của nhà cung cấp. Edge có thể trả nội dung từ cache hoặc chuyển request về origin.

### 1.1. Luồng request cơ bản

```mermaid
flowchart TD
    A[Trình duyệt hoặc crawler gửi request] --> B[DNS và định tuyến đến CDN]
    B --> C[Edge nhận request]
    C --> D{Cache key có bản còn hợp lệ?}
    D -->|Có| E[Trả nội dung từ edge cache]
    D -->|Không| F[Request đến origin]
    F --> G[Origin xử lý và trả response]
    G --> H[CDN áp dụng cache policy]
    H --> I[Edge trả response]
    E --> J[Client nhận response]
    I --> J
```

Luồng thực tế có thể có nhiều lớp như DNS proxy, load balancer, reverse proxy, shield cache và origin. Một request có thể đi qua nhiều edge hoặc proxy trước khi đến ứng dụng.

### 1.2. Edge cache và origin

- **Origin:** máy chủ hoặc dịch vụ nguồn tạo nội dung hoặc trả dữ liệu gốc.
- **Edge:** máy chủ CDN nhận request gần người dùng và có thể lưu bản sao.
- **Cache HIT:** edge có bản cache phù hợp và sử dụng bản đó để trả lời.
- **Cache MISS:** edge chưa có bản phù hợp nên cần lấy từ origin hoặc lớp cache khác.
- **BYPASS:** request/response không dùng cache theo chính sách.
- **EXPIRED:** bản cache đã hết thời gian hiệu lực; CDN cần xác thực hoặc lấy bản mới.
- **STALE:** CDN có bản cũ và có thể được phép phục vụ tạm trong khi cập nhật, tùy chính sách.

Tên trạng thái và ý nghĩa chi tiết khác nhau giữa nhà cung cấp. Hãy đọc tài liệu của CDN đang dùng trước khi diễn giải một header như `CF-Cache-Status`, `X-Cache` hoặc `X-Cache-Hits`.

### 1.3. Vì sao cache quan trọng với SEO?

Cache có thể giảm thời gian phản hồi và tải cho origin, giúp crawler và người dùng nhận nội dung nhanh hơn. Nhưng cache sai có thể:

- Phục vụ HTML cũ sau khi nội dung đã cập nhật.
- Trả nhầm ngôn ngữ hoặc giá theo vùng.
- Gửi nội dung desktop cho thiết bị di động hoặc ngược lại nếu hai phiên bản khác nhau.
- Phục vụ trang đăng nhập hoặc dữ liệu cá nhân của người khác.
- Giữ redirect cũ sau khi migration.
- Tạo khác biệt giữa response của crawler và người dùng.
- Gây lỗi lập chỉ mục nếu crawler liên tục nhận 403, 429, 5xx hoặc nội dung không đúng.

## 2. Cache key quyết định bản cache nào được dùng

Cache key là tập thành phần dùng để xác định request nào có thể dùng chung một bản cache. Cấu hình phổ biến có thể gồm scheme, hostname, path và query string. CDN có thể cho phép thêm hoặc bỏ một số thành phần như header, cookie, quốc gia hoặc nhóm thiết bị.

### 2.1. Ví dụ cache key cơ bản

Hai request:

```text
GET https://www.example.com/san-pham/a300/
GET https://www.example.com/san-pham/a300/?utm_source=email
```

Nếu query string được đưa toàn bộ vào cache key, hai request có thể tạo hai bản cache riêng dù nội dung giống nhau. Nếu query bị bỏ khỏi cache key, chúng có thể dùng chung bản cache. Lựa chọn phụ thuộc việc tham số có làm thay đổi nội dung hay không.

### 2.2. Những biến thể có thể ảnh hưởng response

| Thành phần | Ví dụ | Câu hỏi cần đặt ra |
|---|---|---|
| Scheme | HTTP, HTTPS | Hai scheme có được redirect thống nhất không? |
| Hostname | www, non-www, subdomain | Hostname nào là chuẩn và có được tách cache không? |
| Path | `/vi/`, `/en/` | Mỗi path có nội dung riêng không? |
| Query string | `?page=2`, `?sort=price` | Tham số có thay đổi nội dung hay chỉ theo dõi? |
| Header | `Accept-Language`, `Accept-Encoding` | Response có thay đổi theo header không? |
| Cookie | session, cart, consent | Có dữ liệu cá nhân hoặc trạng thái người dùng không? |
| Địa lý | country/region | Nội dung có thay đổi theo quốc gia hoặc khu vực không? |
| Thiết bị | mobile/desktop class | HTML có thực sự khác nhau không? |
| User-agent | crawler, browser, app | Có logic phân phối khác theo loại client không? |

### 2.3. Cache key phải phản ánh mọi yếu tố làm thay đổi nội dung

Nếu response thay đổi theo `Accept-Language` nhưng cache key không phân biệt ngôn ngữ, người dùng có thể nhận bản ngôn ngữ của request trước đó. Nếu response thay đổi theo cookie đăng nhập nhưng cache key bỏ qua cookie và vẫn cache công khai, có nguy cơ lộ dữ liệu cá nhân.

Ngược lại, đưa mọi header hoặc toàn bộ user-agent vào cache key có thể tạo quá nhiều biến thể, làm giảm tỷ lệ HIT và tăng dung lượng cache. Hãy chỉ đưa vào cache key các chiều thực sự cần thiết.

### 2.4. `Vary` và cấu hình cache của CDN

Header `Vary` cho biết response có thể khác nhau theo một hoặc nhiều request header.

Ví dụ:

```http
Vary: Accept-Encoding
```

Response có thể được nén khác nhau tùy client hỗ trợ gzip hoặc Brotli. Cache cần phân biệt các biến thể phù hợp để không gửi định dạng không tương thích.

Nếu nội dung thực sự thay đổi theo ngôn ngữ:

```http
Vary: Accept-Language
```

Tuy nhiên, không phải mọi CDN đều áp dụng `Vary` giống nhau trong mọi chế độ cache tùy chỉnh. Cần xác nhận cấu hình cache key của nhà cung cấp có tôn trọng header này hay có quy tắc riêng. `Vary` không thể thay thế việc cấu hình cache key chính xác.

### 2.5. Tránh cache key quá rộng hoặc quá hẹp

- **Quá hẹp:** bỏ qua biến thể làm thay đổi nội dung, dẫn đến cache sai response.
- **Quá rộng:** đưa nhiều header/cookie/query không cần thiết vào key, tạo nhiều bản cache gần giống và giảm HIT ratio.

Mục tiêu là phân biệt đủ các response khác nhau, nhưng không tạo biến thể vô ích.

## 3. Đọc các HTTP header liên quan đến cache

Header response là bằng chứng quan trọng để biết trình duyệt và cache trung gian được phép lưu nội dung trong bao lâu, có cần xác thực lại hay không.

### 3.1. `Cache-Control`

Một số directive thường gặp:

| Directive | Ý nghĩa tổng quát |
|---|---|
| `public` | Response có thể được cache bởi cache công khai nếu các điều kiện khác cho phép |
| `private` | Response dành cho cache riêng của client, không dành cho shared cache |
| `no-store` | Không lưu response trong cache theo chỉ thị này |
| `no-cache` | Có thể lưu nhưng phải xác thực lại trước khi dùng bản đã lưu |
| `max-age=N` | Thời gian freshness tính bằng giây cho cache áp dụng |
| `s-maxage=N` | Thời gian freshness cho shared cache; có ưu tiên so với `max-age` ở shared cache |
| `must-revalidate` | Không dùng response stale nếu không xác thực lại được, theo điều kiện giao thức |
| `stale-while-revalidate=N` | Cho phép phục vụ bản stale trong khoảng quy định trong khi xác thực lại ở nền, nếu cache hỗ trợ |
| `immutable` | Gợi ý tài nguyên không thay đổi trong thời gian freshness; phù hợp với asset có version/hash |

Ví dụ HTML công khai có thể cache ở CDN trong thời gian ngắn:

```http
Cache-Control: public, max-age=0, s-maxage=300, stale-while-revalidate=60
```

Trong ví dụ, browser cần xác thực lại khi dùng bản đã hết freshness theo `max-age=0`, còn shared cache có thể cache trong 300 giây và có thể phục vụ bản stale trong cửa sổ revalidation nếu hỗ trợ. Đây chỉ là ví dụ; TTL cần phù hợp tần suất cập nhật và chính sách CDN.

### 3.2. `Age`

`Age` cho biết ước lượng số giây response đã ở trong cache shared kể từ khi được tạo hoặc xác thực lại tại origin.

```http
Age: 124
```

Giá trị này giúp nhận biết response có thể đã được cache một thời gian. Không nên dùng riêng `Age` để kết luận toàn bộ chuỗi cache hoặc thời điểm chính xác nội dung được cập nhật; cần xem thêm `Date`, `Cache-Control`, trạng thái cache và log.

### 3.3. `ETag` và `Last-Modified`

Các validator hỗ trợ cache xác thực lại nội dung:

```http
ETag: "product-a300-v18"
Last-Modified: Tue, 15 Dec 2026 02:00:00 GMT
```

Client hoặc cache có thể gửi `If-None-Match` hoặc `If-Modified-Since`. Nếu nội dung chưa thay đổi, origin có thể trả `304 Not Modified` để tránh gửi lại toàn bộ body.

`304` là một phản hồi hợp lệ trong quy trình cache, không phải lỗi nội dung. Tuy nhiên, validator phải được cập nhật đúng khi nội dung thay đổi; nếu ETag hoặc Last-Modified không chính xác, cache có thể giữ dữ liệu cũ.

### 3.4. `Vary`

`Vary` chỉ rõ request header nào có thể làm thay đổi response. Ví dụ `Vary: Accept-Encoding` là phổ biến. Với ngôn ngữ hoặc định dạng, chỉ thêm `Vary` nếu response thực sự thay đổi theo header đó và cache được cấu hình tương ứng.

Không thêm `Vary: User-Agent` một cách tùy tiện. User-agent có rất nhiều giá trị khác nhau và có thể tạo lượng biến thể lớn. Nếu cần phân biệt thiết bị, cân nhắc nhóm thiết bị đã chuẩn hóa ở CDN hoặc thiết kế responsive để dùng cùng HTML.

### 3.5. Header đặc thù của CDN

Có thể gặp:

- `Via`: cho biết response đi qua proxy trung gian.
- `X-Cache`: trạng thái cache theo cách đặt tên của nhà cung cấp.
- `CF-Cache-Status`: trạng thái cache của Cloudflare.
- `X-Served-By`: có thể chỉ ra node phục vụ.
- `Server-Timing`: có thể cung cấp timing hoặc thông tin cache tùy cấu hình.

Các header này không phải chuẩn chung cho mọi CDN. Hãy dùng tài liệu chính thức của nhà cung cấp và log cấu hình tương ứng. Không giả định một giá trị `HIT` có nghĩa giống nhau ở mọi tầng cache.

## 4. Cache nội dung HTML và tài nguyên tĩnh

Không nên dùng cùng một chính sách cache cho mọi loại response.

### 4.1. HTML công khai

HTML có thể chứa giá, tồn kho, nội dung bài viết, menu, thông tin địa phương và liên kết nội bộ. Nếu các dữ liệu này thay đổi thường xuyên, TTL quá dài có thể khiến người dùng hoặc crawler nhận nội dung cũ.

Một chiến lược thường gặp:

- Cache HTML công khai với TTL vừa phải.
- Dùng purge hoặc revalidation sau khi cập nhật nội dung quan trọng.
- Không cache công khai HTML có dữ liệu cá nhân hoặc session.
- Kiểm tra cache key nếu HTML khác nhau theo ngôn ngữ, thị trường hoặc thiết bị.

### 4.2. CSS, JavaScript và ảnh có version

Tài nguyên có tên chứa hash hoặc version, ví dụ `app.8c12a4.js`, thường có thể cache lâu:

```http
Cache-Control: public, max-age=31536000, immutable
```

Chỉ dùng TTL dài khi URL thay đổi mỗi khi nội dung file thay đổi. Nếu file dùng URL cố định và được cập nhật tại chỗ, cần TTL ngắn hơn hoặc cơ chế purge/revalidation.

### 4.3. API và dữ liệu động

API có thể trả giá, tồn kho, đề xuất hoặc dữ liệu tài khoản. Cần phân biệt API công khai có thể cache với API cá nhân hóa.

- API công khai, dữ liệu ít đổi: có thể cache theo TTL và cache key rõ ràng.
- API theo quốc gia: cache key cần phân biệt đúng thị trường nếu response thay đổi.
- API theo tài khoản: dùng `private` hoặc `no-store` phù hợp; không đưa response riêng tư vào shared cache.
- API có dữ liệu realtime: TTL thấp hoặc không cache theo yêu cầu nghiệp vụ.

### 4.4. Redirect và response lỗi

CDN có thể cache redirect hoặc một số response lỗi tùy cấu hình. Nếu redirect cũ bị cache lâu, người dùng có thể tiếp tục bị chuyển đến URL sai sau khi origin đã sửa. Một trang lỗi 404 bị cache cũng có thể tiếp tục xuất hiện sau khi nội dung được khôi phục.

Khi sửa redirect hoặc lỗi, kiểm tra cả edge cache và origin; purge đúng URL và biến thể nếu cần.

## 5. Khác biệt phản hồi theo vị trí địa lý

CDN có thể định tuyến request đến edge khác nhau tùy vị trí, mạng hoặc tình trạng hệ thống. Ứng dụng cũng có thể thay đổi nội dung theo quốc gia, ngôn ngữ, tiền tệ, thuế hoặc khả năng cung cấp dịch vụ.

### 5.1. Phân biệt edge khác nhau với nội dung khác nhau

Người dùng ở Hà Nội và Singapore có thể được phục vụ từ hai edge khác nhau nhưng nhận cùng nội dung. Điều này bình thường nếu cache đồng bộ và response giống nhau.

Một tình huống khác là website chủ động hiển thị:

- Giá và tiền tệ theo quốc gia.
- Ngôn ngữ theo thị trường.
- Phương thức giao hàng theo vùng.
- Danh mục sản phẩm theo khả năng cung cấp.
- Thông báo pháp lý hoặc thuế theo khu vực.

Khác biệt nội dung có thể hợp lệ nếu phản ánh dịch vụ thực tế và được triển khai nhất quán. Rủi ro phát sinh khi cache phục vụ nhầm biến thể hoặc crawler chỉ nhìn thấy một phiên bản không đại diện cho mục tiêu tìm kiếm.

### 5.2. GeoIP và header vị trí

CDN có thể cung cấp mã quốc gia hoặc vùng dựa trên IP client, ví dụ một header do nhà cung cấp thêm. Tên header và cách cấu hình phụ thuộc nền tảng.

Chỉ tin header vị trí do proxy/CDN đáng tin cậy tạo hoặc ghi đè. Không cho phép client gửi một header tùy ý rồi ứng dụng coi đó là vị trí thật. Nếu origin có thể truy cập trực tiếp, cần chặn đường truy cập ngoài ý muốn hoặc xác minh nguồn header.

### 5.3. Địa lý phải được phản ánh trong cache key nếu làm thay đổi response

Nếu cùng URL trả HTML khác theo quốc gia nhưng cache key không phân biệt quốc gia, edge có thể trả nội dung của thị trường trước đó cho request tiếp theo.

Ví dụ:

1. Người dùng ở Việt Nam yêu cầu `/pricing/` và nhận giá VND.
2. Edge cache lưu response nhưng cache key chỉ gồm hostname và path.
3. Người dùng ở Singapore yêu cầu cùng URL.
4. Edge trả bản cache VND thay vì nội dung SGD.

Đây là lỗi cache variation. Cần lựa chọn một trong các hướng:

- Dùng URL riêng theo thị trường, ví dụ `/vi-vn/` và `/en-sg/`.
- Thêm chiều quốc gia đã chuẩn hóa vào cache key nếu thật sự cần một URL.
- Không cache HTML theo quốc gia nếu khó kiểm soát biến thể.
- Dùng trang trung lập và để người dùng chọn thị trường rõ ràng.

### 5.4. Ưu tiên URL riêng cho nội dung ngôn ngữ/thị trường quan trọng

Với trang có mục tiêu SEO riêng theo ngôn ngữ hoặc thị trường, URL riêng thường dễ khám phá, liên kết và đo lường hơn việc chỉ thay nội dung theo IP trên cùng URL.

Ví dụ:

```text
https://www.example.com/vi-vn/dich-vu/
https://www.example.com/en-sg/services/
```

Các phiên bản cần nội dung phù hợp, canonical đúng và `hreflang` tương ứng khi đáp ứng điều kiện. Không canonical mọi thị trường về một URL chỉ vì chúng cùng thuộc một dịch vụ.

### 5.5. Không ép chuyển vùng quá mức

Nếu người dùng hoặc crawler bị chuyển hướng tự động theo IP mà không thể chọn hoặc truy cập phiên bản khác, việc khám phá nội dung có thể khó khăn. Nên cung cấp lựa chọn ngôn ngữ/thị trường rõ ràng và giữ liên kết đến các phiên bản tương ứng.

IP không phải lúc nào cũng xác định chính xác ngôn ngữ hoặc nơi cư trú của người dùng. VPN, mạng di động, proxy và định tuyến có thể làm vị trí nhận diện khác thực tế.

## 6. Khác biệt phản hồi theo user-agent hoặc thiết bị

User-agent là chuỗi client gửi trong request để mô tả trình duyệt, hệ điều hành hoặc crawler. Website có thể dùng nó để chọn định dạng hoặc tối ưu trải nghiệm, nhưng cách làm cần tránh tạo nội dung không nhất quán cho công cụ tìm kiếm.

### 6.1. Responsive design thường giảm biến thể cache

Thiết kế responsive dùng cùng HTML và URL, thay đổi bố cục qua CSS theo kích thước viewport. Cách này thường tránh phải tạo hai bản HTML riêng cho mobile và desktop.

Nếu HTML thực sự giống nhau, không cần tạo cache variant chỉ vì user-agent khác. Hãy để CSS xử lý kích thước hiển thị.

### 6.2. Khi server trả HTML khác theo thiết bị

Một số hệ thống phục vụ HTML riêng cho mobile và desktop. Nếu response thay đổi theo user-agent, cần:

- Đảm bảo cả hai phiên bản chứa nội dung chính, title, meta robots, canonical và structured data phù hợp.
- Không bỏ nội dung hoặc liên kết quan trọng ở bản mobile.
- Dùng tín hiệu `Vary: User-Agent` khi phù hợp với HTTP caching.
- Cấu hình CDN cache key theo nhóm thiết bị hoặc quy tắc phân loại nhất quán.
- Tránh tạo biến thể cho mọi chuỗi user-agent riêng lẻ nếu không cần.

Google sử dụng mobile-first indexing, vì vậy nội dung và metadata trên phiên bản mobile là nền tảng quan trọng cho indexing. Không nên coi bản desktop đầy đủ và bản mobile rút gọn là hai nội dung tương đương nếu crawler chủ yếu xử lý bản mobile.

### 6.3. `Vary: User-Agent` có thể gây phân mảnh cache

User-agent có rất nhiều chuỗi khác nhau giữa phiên bản trình duyệt, hệ điều hành, thiết bị và bot. Nếu cache tạo một bản cho từng chuỗi, số lượng biến thể có thể tăng mạnh.

Nếu cần phục vụ khác biệt thiết bị, cân nhắc:

- Chuẩn hóa thành một số nhóm như mobile, tablet, desktop.
- Tạo cache key theo nhóm thiết bị đã xác định ở edge.
- Dùng responsive HTML nếu có thể.
- Chỉ thêm `Vary: User-Agent` khi response thực sự phụ thuộc header và cache được cấu hình tương ứng.

### 6.4. Phản hồi khác nhau cho crawler và người dùng

Một website có thể nhận diện bot để bảo vệ hạ tầng, giảm tải hoặc phục vụ nội dung tương đương ở dạng phù hợp. Tuy nhiên, việc cố ý hiển thị nội dung khác biệt đáng kể cho crawler nhằm thao túng kết quả tìm kiếm có thể bị xem là cloaking.

Ví dụ rủi ro:

- Người dùng nhận trang sản phẩm hết hàng nhưng crawler nhận trang còn hàng.
- Người dùng nhận nội dung mỏng hoặc quảng cáo, crawler nhận bài viết đầy đủ không hiển thị cho người dùng.
- Crawler nhận liên kết hoặc văn bản từ khóa mà người dùng không thể truy cập.
- WAF chỉ cho user-agent giả danh Googlebot vượt qua kiểm tra, trong khi bot hợp lệ bị chặn.

Mục tiêu nên là cung cấp nội dung chính tương đương và trải nghiệm phù hợp theo client, không đánh lừa công cụ tìm kiếm.

### 6.5. Không tin user-agent để xác thực Googlebot

User-agent có thể bị giả mạo. Nếu cần phân biệt Googlebot thật để điều tra hoặc tạo ngoại lệ bảo mật, xác minh IP bằng reverse/forward DNS hoặc danh sách IP chính thức theo tài liệu Google. Một request có chuỗi `Googlebot` không đủ để chứng minh đó là crawler thật.

## 7. Rủi ro cache sai nội dung

### 7.1. Cache key thiếu ngôn ngữ hoặc quốc gia

Nếu HTML khác theo `Accept-Language` hoặc GeoIP nhưng cache key không phân biệt, người dùng có thể nhận nội dung ngôn ngữ/thị trường khác.

**Cách phát hiện:** gửi request từ nhiều vị trí hoặc với các header ngôn ngữ khác nhau, so sánh body, canonical, hreflang, title và cache status.

**Cách xử lý:** dùng URL riêng, cấu hình cache key theo biến thể cần thiết hoặc không cache response biến thiên phức tạp.

### 7.2. Cache key bỏ qua cookie đăng nhập

Nếu trang tài khoản hoặc giỏ hàng được cache công khai mà cache key bỏ qua session, một người dùng có thể nhận dữ liệu của người khác.

**Cách xử lý:** không cache công khai response cá nhân hóa; dùng `Cache-Control: private` hoặc `no-store` theo yêu cầu; cấu hình CDN bypass cache cho endpoint/session; kiểm tra cả cache ở edge và reverse proxy.

Ví dụ response riêng tư:

```http
Cache-Control: private, no-store
```

Không dựa vào việc CDN “thường bỏ qua cookie” nếu chưa xác minh cấu hình thực tế.

### 7.3. Cache poisoning

Cache poisoning xảy ra khi request chứa yếu tố không được đưa vào cache key nhưng lại làm thay đổi response, khiến response bị nhiễm được lưu và phục vụ cho các request khác.

Ví dụ rủi ro có thể đến từ:

- Header host hoặc forwarded host không được xác thực.
- Header ngôn ngữ/thiết bị làm thay đổi nội dung nhưng bị bỏ khỏi key.
- Query parameter ảnh hưởng response nhưng bị loại khỏi key sai cách.
- Header do client tự đặt được ứng dụng tin tưởng như dữ liệu từ CDN.

Hãy chỉ tin các header do proxy tin cậy ghi đè, cấu hình cache key khớp với logic tạo response và kiểm thử các request biến thể trước khi bật cache rộng.

### 7.4. Cache nội dung cũ sau khi cập nhật

Sau khi biên tập sửa title, canonical, nội dung hoặc liên kết, edge có thể tiếp tục phục vụ bản cũ cho đến khi TTL hết hoặc cache được purge.

Giải pháp:

- Chọn TTL phù hợp với tốc độ cập nhật.
- Dùng purge theo URL, cache tag hoặc cơ chế invalidation khi phát hành.
- Dùng filename có hash cho asset tĩnh.
- Xác thực response ở nhiều edge sau purge.
- Kiểm tra cả HTML và các API cung cấp nội dung.

### 7.5. Cache redirect hoặc lỗi sai thời điểm

Redirect cũ hoặc 404 có thể được cache và tiếp tục ảnh hưởng sau khi origin đã sửa. Khi thay đổi mapping URL, kiểm tra TTL của redirect/error và purge đúng biến thể ở CDN.

## 8. Phân biệt khác biệt hợp lệ với cloaking

Không phải mọi response khác nhau theo vị trí hoặc user-agent đều là cloaking. Cần đánh giá mục đích, nội dung chính và trải nghiệm người dùng.

| Trường hợp | Đánh giá ban đầu | Điều cần bảo đảm |
|---|---|---|
| Responsive CSS, cùng nội dung cho mobile/desktop | Thông thường hợp lệ | Nội dung và liên kết chính không bị thiếu trên mobile |
| Ngôn ngữ khác nhau theo URL thị trường | Thông thường hợp lệ | URL riêng, nội dung đúng ngôn ngữ, canonical/hreflang phù hợp |
| Giá khác nhau theo quốc gia do thuế/vận chuyển | Có thể hợp lệ | Giá phản ánh thực tế và crawler không nhận thông tin sai lệch |
| CDN phục vụ cùng HTML từ edge khác nhau | Bình thường | Cache nhất quán, không có stale hoặc biến thể sai |
| Crawler nhận nội dung SEO đầy đủ còn người dùng nhận nội dung khác nhằm thao túng | Rủi ro cloaking | Không cố ý trình bày nội dung khác biệt đáng kể cho crawler |
| Bot bị WAF challenge hoặc trả 403/503 | Vấn đề truy cập cần điều tra | Crawler hợp lệ được phép truy cập trang công khai |
| Bản mobile thiếu nội dung chính có ở desktop | Rủi ro indexing | Nội dung chính trên mobile cần tương đương |

Khi kiểm tra, so sánh nội dung chính, title, meta robots, canonical, structured data và liên kết. Không kết luận cloaking chỉ vì header, bố cục hoặc định dạng asset khác nhau.

## 9. Quy trình kiểm tra CDN và cache theo vị trí

### Bước 1: Chọn URL đại diện và kỳ vọng

Chọn các URL quan trọng như trang chủ, danh mục, sản phẩm, bài viết, trang đa ngôn ngữ và URL có tham số. Ghi rõ nội dung/status mong đợi ở từng thị trường.

### Bước 2: Xác định vị trí và đường đi request

Ghi nhận:

- Vị trí hoặc quốc gia kiểm thử.
- ISP/mạng nếu có thể.
- Edge/POP phục vụ nếu header/log cung cấp.
- Origin hoặc region backend.
- Thời điểm và giao thức.

Một request từ máy cá nhân không thể chứng minh response ở mọi quốc gia. Dùng probe hoặc máy kiểm thử thực sự đặt tại các vùng cần đánh giá.

### Bước 3: Gửi request giống nhau từ nhiều vị trí

Với mỗi URL, gửi GET từ các vị trí khác nhau và lưu:

- Status code.
- Redirect chain và URL cuối.
- Response headers.
- Body hoặc hash nội dung đã chuẩn hóa.
- Cache status, Age và edge identifier nếu có.
- Thời gian phản hồi.

Không chỉ dùng HEAD nếu cần kiểm tra nội dung thực tế; một số hệ thống xử lý HEAD khác GET hoặc không cung cấp đủ header/body để so sánh.

### Bước 4: So sánh response

Kiểm tra các thành phần:

- HTML chính và ngôn ngữ.
- Title, H1, meta description.
- Meta robots và canonical.
- Hreflang và structured data.
- Giá, tiền tệ, tồn kho và thông tin địa phương.
- Liên kết nội bộ và URL phân trang.
- Status, redirect, cache headers.

Nếu body khác nhau, xác định đó là khác biệt được thiết kế hay cache sai. Dùng hash hoặc diff sau khi loại bỏ timestamp, nonce và nội dung động không liên quan.

### Bước 5: Kiểm tra cache HIT/MISS và TTL

Gửi cùng request nhiều lần để quan sát trạng thái cache. Ghi Age, cache status và response time. Thử sau khi purge hoặc cập nhật origin để xem cache có làm mới đúng không.

Không mặc định request đầu tiên luôn là MISS hoặc request thứ hai luôn là HIT; có thể có shield cache, bypass rule, cache lock, stale serving hoặc cơ chế nhà cung cấp khác.

### Bước 6: Kiểm tra biến thể theo header và user-agent

Gửi các request với:

- User-agent trình duyệt desktop.
- User-agent trình duyệt mobile.
- User-agent Googlebot Smartphone để kiểm tra nhánh logic ở mức sơ bộ.
- `Accept-Language` khác nhau.
- `Accept-Encoding` khác nhau.
- Cookie/không cookie trong môi trường an toàn.

Việc giả lập user-agent chỉ kiểm tra cách ứng dụng phản ứng với chuỗi header đó; nó không chứng minh request là Googlebot thật. Để xác minh bot thật, dùng DNS/IP chính thức và log.

### Bước 7: Kiểm tra origin và edge riêng

Nếu được phép truy cập trực tiếp origin trong môi trường kiểm thử, so sánh response origin với edge. Lưu ý request trực tiếp origin có thể bỏ qua header hoặc logic mà CDN thêm vào, nên cần ghi rõ điều kiện.

Không mở origin công khai chỉ để phục vụ kiểm tra. Dùng quyền truy cập nội bộ hoặc phương thức do đội hạ tầng phê duyệt.

### Bước 8: Xác minh crawler và Search Console

- Đối chiếu access log của bot đã xác minh.
- Kiểm tra status, URL và response theo thời điểm.
- Dùng URL Inspection để xem HTML đã render, canonical và trạng thái crawl khi có dữ liệu.
- So sánh kết quả với request thử nghiệm từ các vùng.

### Bước 9: Sửa, purge và kiểm tra lại

Sửa cache key, TTL, header, origin logic hoặc WAF theo nguyên nhân. Purge các biến thể liên quan, sau đó kiểm tra từ nhiều vùng và user-agent trước khi kết luận.

## 10. Lệnh kiểm tra HTTP bằng curl

`curl` giúp kiểm tra response header, redirect và body. Lệnh chạy từ một máy chỉ phản ánh đường đi mạng từ máy đó; muốn kiểm tra vùng khác cần chạy từ probe hoặc máy ở vùng tương ứng.

### 10.1. Xem header và redirect

```bash
curl -sS -D - -o /dev/null -L https://www.example.com/vi-vn/dich-vu/
```

- `-D -` in response header.
- `-o /dev/null` bỏ body.
- `-L` theo redirect.

Để xem từng response trong chuỗi, giữ header output và kiểm tra từng status/Location. Không chỉ nhìn status cuối.

### 10.2. Kiểm tra user-agent khác nhau

```bash
curl -sS -D desktop.headers -o desktop.html \
  -A "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36" \
  https://www.example.com/product/a300/

curl -sS -D mobile.headers -o mobile.html \
  -A "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36" \
  https://www.example.com/product/a300/
```

So sánh status, header và nội dung chính. Các chuỗi user-agent trên chỉ minh họa browser; chúng không chứng minh crawler thật.

### 10.3. Kiểm tra ngôn ngữ

```bash
curl -sS -D vi.headers -o vi.html \
  -H "Accept-Language: vi-VN,vi;q=0.9" \
  https://www.example.com/

curl -sS -D en.headers -o en.html \
  -H "Accept-Language: en-US,en;q=0.9" \
  https://www.example.com/
```

Nếu body khác nhau, kiểm tra cache key, `Vary`, canonical, hreflang và chính sách chọn ngôn ngữ. Không giả định CDN thực sự định vị client theo `Accept-Language`; đây là header ngôn ngữ do client gửi.

### 10.4. Kiểm tra nén

```bash
curl -sS -D - -o /dev/null \
  -H "Accept-Encoding: gzip, br" \
  https://www.example.com/assets/app.js
```

Kiểm tra `Content-Encoding` và `Vary: Accept-Encoding` nếu response thay đổi theo encoding. Không so sánh hash body nén với body chưa nén như thể chúng phải giống byte-for-byte.

### 10.5. So sánh body đã tải

Có thể lưu body và dùng công cụ diff/hash trong môi trường kiểm thử. Trước khi so sánh, loại các phần biến động như nonce, timestamp, CSRF token hoặc giá realtime nếu chúng không thuộc mục tiêu.

Không gửi cookie phiên thật hoặc token nhạy cảm vào file log/chia sẻ công khai. Dùng tài khoản kiểm thử và dữ liệu giả khi cần kiểm tra response cá nhân hóa.

## 11. Ví dụ thực tế: cache trả sai giá theo quốc gia

Một website thương mại điện tử dùng cùng URL `/pricing/` cho tất cả thị trường. Origin đọc mã quốc gia do CDN cung cấp và hiển thị giá theo tiền tệ địa phương.

### 11.1. Dấu hiệu

- Người dùng ở Việt Nam nhận giá VND.
- Người dùng ở Singapore đôi khi nhận giá VND thay vì SGD.
- Response từ edge báo `HIT` và `Age` tăng.
- Khi request về origin trong môi trường nội bộ, giá được xác định đúng theo quốc gia.

### 11.2. Nguyên nhân giả định

HTML thay đổi theo mã quốc gia nhưng cache key chỉ gồm hostname và path. Bản cache của request trước được dùng cho quốc gia khác.

### 11.3. Các bước xác minh

1. Gửi request từ probe ở Việt Nam và Singapore.
2. Ghi header vị trí do CDN cung cấp, edge POP, cache status và Age.
3. So sánh body, tiền tệ và giá.
4. Kiểm tra cache key có chứa country dimension hay không.
5. Kiểm tra header vị trí có bị client giả mạo hoặc origin truy cập trực tiếp không.
6. Thử bypass cache trong môi trường kiểm soát để xác nhận origin trả đúng.

### 11.4. Hướng xử lý

- Ưu tiên URL riêng theo thị trường nếu mỗi thị trường có nội dung SEO và giá khác nhau.
- Nếu vẫn dùng một URL, thêm mã quốc gia đã chuẩn hóa vào cache key hoặc không cache HTML theo quốc gia.
- Chỉ tin header địa lý do CDN đáng tin cậy ghi đè.
- Purge các biến thể cũ.
- Cung cấp lựa chọn thị trường rõ ràng cho người dùng.
- Kiểm tra canonical, hreflang và sitemap nếu chuyển sang URL riêng.

### 11.5. Tiêu chí hoàn tất

- Mỗi request nhận đúng giá theo thị trường.
- Cache HIT không làm thay đổi thị trường của response.
- Request không có vị trí xác định có fallback rõ ràng.
- Người dùng có thể chọn thị trường và truy cập URL tương ứng.
- Crawler nhận nội dung công khai nhất quán, không bị chuyển hướng bất ngờ.
- Không lộ thông tin tài khoản hoặc dữ liệu cá nhân qua cache.

## 12. Ví dụ thực tế: crawler nhận response khác người dùng

Một website có WAF và quy tắc CDN nhận diện user-agent. Khi truy cập bằng trình duyệt, trang sản phẩm trả `200`. Khi user-agent chứa `Googlebot`, một số request trả `403` hoặc challenge page.

### 12.1. Nguyên nhân có thể

- WAF dùng danh sách user-agent thay vì xác minh bot.
- Rate limit áp dụng nhầm cho crawler hợp lệ.
- CDN cache challenge response và phục vụ cho các request sau.
- Origin nhận sai IP client do proxy header không được cấu hình.
- Một rule bảo mật chặn nhầm endpoint hoặc tài nguyên cần render.

### 12.2. Cách điều tra

1. Xác minh Googlebot thật bằng DNS/IP chính thức.
2. Đối chiếu timestamp, IP client, user-agent, status và edge request ID.
3. Kiểm tra WAF event log và rule đã kích hoạt.
4. So sánh response ở edge và origin.
5. Kiểm tra challenge/403 có bị cache không.
6. Kiểm tra cả HTML và tài nguyên JavaScript/CSS/ảnh cần thiết.

### 12.3. Cách xử lý

- Sửa rule false positive theo cơ chế xác minh crawler đáng tin cậy.
- Không cho phép bot chỉ dựa trên user-agent tự khai báo.
- Tránh cache challenge hoặc response lỗi dùng chung cho mọi client.
- Đảm bảo crawler hợp lệ truy cập được nội dung công khai.
- Theo dõi log sau thay đổi và dùng URL Inspection để xác minh.

Không tạo nội dung SEO riêng chỉ để crawler nhìn thấy. Mục tiêu là khôi phục khả năng truy cập vào nội dung công khai thực tế.

## 13. Checklist đánh giá CDN và cache

### Kiến trúc và cache key

- [ ] Đã xác định edge, origin, reverse proxy và các lớp cache trung gian.
- [ ] Đã biết cache key gồm scheme, host, path, query và các chiều tùy chỉnh nào.
- [ ] Mọi header/cookie/geo/device làm thay đổi nội dung đều được xử lý trong cache policy.
- [ ] Không đưa biến thể không cần thiết vào cache key gây phân mảnh.
- [ ] Header vị trí và proxy chỉ được tin từ nguồn đáng tin cậy.

### HTTP headers và TTL

- [ ] Đã kiểm tra `Cache-Control`, `Age`, `Vary`, `ETag` và `Last-Modified`.
- [ ] TTL phù hợp với tốc độ cập nhật từng loại nội dung.
- [ ] HTML cá nhân hóa không bị cache công khai.
- [ ] Asset có version/hash được cache dài theo chính sách phù hợp.
- [ ] Redirect và response lỗi có TTL/purge phù hợp.
- [ ] Hiểu trạng thái HIT/MISS/BYPASS/STALE theo tài liệu CDN.

### Khác biệt theo vị trí và user-agent

- [ ] Đã kiểm tra từ các vị trí thực sự khác nhau.
- [ ] Đã so sánh status, redirect, header và nội dung chính.
- [ ] Nội dung theo quốc gia/ngôn ngữ phản ánh đúng thị trường.
- [ ] Cache key phân biệt biến thể địa lý khi response thay đổi.
- [ ] Phiên bản mobile có nội dung chính tương đương desktop.
- [ ] Không có phản hồi crawler khác biệt nhằm thao túng tìm kiếm.
- [ ] Googlebot được xác minh bằng IP/DNS, không chỉ user-agent.

### Bảo mật và vận hành

- [ ] Response theo tài khoản dùng cache policy riêng tư phù hợp.
- [ ] Không có cache poisoning do header/query bị bỏ khỏi cache key.
- [ ] Không tin header client có thể tự giả mạo.
- [ ] Có quy trình purge/invalidation sau deploy.
- [ ] Đã kiểm tra edge và origin sau purge.
- [ ] Có log, request ID và khả năng truy vết sự cố.

### SEO và xác minh

- [ ] Canonical, hreflang, robots và nội dung được phục vụ nhất quán.
- [ ] Sitemap và internal link dùng URL chuẩn.
- [ ] Đã kiểm tra URL Inspection khi có nghi ngờ crawler nhận response sai.
- [ ] Đã đối chiếu access log bot đã xác minh.
- [ ] Đã lưu baseline và theo dõi sau thay đổi.

## 14. Bài tập tự kiểm tra

Một website dịch vụ dùng CDN để phục vụ trang `/services/` trên nhiều thị trường. Kết quả kiểm tra trong cùng một giờ:

| Vị trí kiểm tra | User-agent | Cache status | Response | Nội dung chính |
|---|---|---|---|---|
| Việt Nam | Browser desktop | `MISS` | `200` | Tiếng Việt, giá VND |
| Việt Nam | Browser mobile | `HIT` | `200` | Tiếng Việt, giá VND |
| Singapore | Browser desktop | `HIT` | `200` | Tiếng Việt, giá VND |
| Singapore | Browser mobile | `HIT` | `200` | Tiếng Việt, giá VND |
| Singapore | User-agent Googlebot giả lập | `HIT` | `200` | Tiếng Việt, giá VND |

Origin log cho biết request đầu tiên từ Việt Nam tạo response tiếng Việt. Cache key hiện chỉ gồm hostname và path. Ứng dụng có logic chọn ngôn ngữ/giá theo mã quốc gia do CDN thêm vào request. Website dự định có phiên bản tiếng Việt cho Việt Nam và tiếng Anh cho Singapore.

**Yêu cầu:**

1. Xác định nguyên nhân có khả năng nhất khiến Singapore nhận nội dung Việt Nam.
2. Nêu cách kiểm tra cache key, header vị trí và response origin.
3. Đề xuất kiến trúc URL và cache phù hợp cho hai thị trường.
4. Nêu cách kiểm tra phản hồi cho Googlebot thật và phân biệt với user-agent giả lập.
5. Đề xuất tiêu chí xác minh sau khi sửa.

**Gợi ý tự đối chiếu:**

- Cache key thiếu chiều quốc gia/ngôn ngữ trong khi response thay đổi theo mã quốc gia, nên edge có thể dùng chung bản cache giữa hai thị trường.
- Kiểm tra header do CDN tạo, cấu hình cache key, response khi bypass cache và log edge/origin. Không tin header vị trí do client tự gửi.
- Có thể dùng URL riêng như `/vi-vn/services/` và `/en-sg/services/`, nội dung bản địa hóa, canonical phù hợp và hreflang khi đủ điều kiện. Nếu giữ một URL, phải phân biệt biến thể cache đúng hoặc không cache HTML theo thị trường.
- User-agent giả lập chỉ kiểm tra nhánh xử lý chuỗi UA. Xác minh Googlebot thật bằng reverse/forward DNS hoặc danh sách IP chính thức, rồi đối chiếu access log và URL Inspection.
- Sau sửa, kiểm tra từ probe ở hai thị trường, cache HIT/MISS, nội dung, ngôn ngữ, giá, canonical, hreflang, redirect, sitemap và log.

### Câu hỏi củng cố

**Câu 1.** Vì sao cache key thiếu quốc gia có thể làm người dùng nhận sai nội dung?

**Gợi ý trả lời:** Nếu origin tạo response khác theo quốc gia nhưng cache key không phân biệt, edge có thể trả bản cache của request trước cho request ở thị trường khác.

**Câu 2.** `Vary: Accept-Language` có luôn bảo đảm CDN tạo cache variant đúng không?

**Gợi ý trả lời:** Không. Cần xác minh CDN có tôn trọng `Vary` trong chế độ cache đang dùng hay cần cấu hình cache key riêng.

**Câu 3.** Vì sao không nên đưa toàn bộ user-agent vào cache key?

**Gợi ý trả lời:** User-agent có rất nhiều giá trị, gây phân mảnh cache. Nếu cần khác biệt thiết bị, nên chuẩn hóa thành nhóm nhỏ hoặc dùng responsive design.

**Câu 4.** Có thể xác nhận Googlebot thật bằng cách gửi `curl -A Googlebot` không?

**Gợi ý trả lời:** Không. Lệnh chỉ thay chuỗi user-agent. Cần xác minh IP bằng DNS hoặc danh sách IP chính thức và đối chiếu log.

**Câu 5.** Khi nào response nên dùng `Cache-Control: private, no-store`?

**Gợi ý trả lời:** Với response chứa dữ liệu cá nhân hoặc thông tin không nên được lưu trong cache dùng chung hay cache client theo chính sách bảo mật, tùy yêu cầu ứng dụng.

## 15. Nguồn tham khảo

- **Google Search Central – Google crawlers and fetchers:** https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers — nhận diện các crawler và fetcher của Google.
- **Google Search Central – Verify Googlebot and other Google crawlers:** https://developers.google.com/search/docs/crawling-indexing/verifying-googlebot — xác minh crawler bằng DNS hoặc dải IP.
- **Google Search Central – Mobile-first indexing best practices:** https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing — bảo đảm nội dung chính và metadata trên mobile phù hợp.
- **Google Search Central – JavaScript SEO basics:** https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics — cách Google xử lý JavaScript và nội dung render.
- **RFC 9111 – HTTP Caching:** https://www.rfc-editor.org/rfc/rfc9111 — ngữ nghĩa cache HTTP, freshness, validation và cache key.
- **MDN – HTTP Caching:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching — tổng quan Cache-Control, validators và cache behavior.
- **Cloudflare – Cache responses:** https://developers.cloudflare.com/cache/concepts/cache-responses/ — các trạng thái cache và cách đọc response của Cloudflare.
- **Cloudflare – Cache keys:** https://developers.cloudflare.com/cache/how-to/cache-keys/ — cấu hình cache key và biến thể request.
- **Amazon CloudFront – Cache key and origin requests:** https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-the-cache-key.html — thành phần cache key và cách chuyển header/cookie/query đến origin.

Tài liệu Google giải thích crawler và mobile-first indexing; RFC/MDN mô tả ngữ nghĩa HTTP cache; tài liệu Cloudflare và CloudFront minh họa cấu hình theo nhà cung cấp. Tên header, cache status và cách áp dụng `Vary` có thể khác nhau giữa CDN, vì vậy cần đối chiếu tài liệu của nền tảng thực tế.

## Kết luận

CDN và cache có thể cải thiện tốc độ và khả năng phục vụ nội dung, nhưng chỉ hoạt động đúng khi cache key phản ánh các yếu tố thực sự làm thay đổi response. Nếu nội dung thay đổi theo vị trí, ngôn ngữ, thiết bị hoặc user-agent mà cache không phân biệt đúng, edge có thể phục vụ nhầm bản. Hãy kiểm tra `Cache-Control`, `Age`, `Vary`, validator và header CDN; so sánh response từ nhiều vùng và user-agent; xác minh bot thật bằng IP/DNS; bảo vệ response cá nhân hóa; và đồng bộ cache, canonical, hreflang, sitemap cùng nội dung mobile. Sau mỗi thay đổi, purge các biến thể liên quan và kiểm tra lại cả edge lẫn origin để bảo đảm crawler và người dùng nhận nội dung phù hợp.
