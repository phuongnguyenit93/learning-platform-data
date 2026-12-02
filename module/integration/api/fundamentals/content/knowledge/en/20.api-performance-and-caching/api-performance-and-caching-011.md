# Độ mới dữ liệu, thời gian sống và chiến lược vô hiệu hóa cache

## 1. Cache giúp API nhanh hơn, nhưng nhanh mà sai có thể đắt hơn chậm

Một ứng dụng thương mại điện tử dùng API để hiển thị giá bán, tồn kho và trạng thái đơn hàng. Để giảm độ trễ, hệ thống lưu phản hồi vào cache trong vài phút. Khi nhiều khách cùng xem một sản phẩm, API có thể trả dữ liệu trong bộ nhớ thay vì luôn truy vấn database hoặc dịch vụ đối tác.

Vấn đề bắt đầu khi người quản trị **đổi giá từ 120.000 VND thành 150.000 VND**, nhưng một client tiếp tục nhận giá cũ từ cache. Nếu giá chỉ phục vụ tham khảo trên một màn hình, đây có thể là độ trễ cập nhật tạm chấp nhận được theo hợp đồng. Nếu hệ thống dùng chính giá cũ để **chốt thanh toán**, nó có thể tạo giao dịch sai.

Tương tự:

- Cache danh mục sản phẩm trong 60 giây có thể giúp giảm tải, nhưng sản phẩm vừa bị gỡ vẫn xuất hiện.
- Cache tồn kho trong 30 giây giúp trang sản phẩm nhanh hơn, nhưng **không đủ để giữ hàng** khi số lượng biến động nhanh.
- Cache trạng thái giao vận giúp dashboard phản hồi nhanh, nhưng `DELIVERED` có thể chưa được cập nhật sau webhook.
- Cache quyền truy cập của người dùng có thể làm việc thu hồi quyền **có hiệu lực muộn**.
- Một CDN phục vụ dữ liệu từ cache cũ dù origin đã cập nhật, vì **cơ chế vô hiệu hóa chỉ xóa cache của service nội bộ**.

Trong chương **Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên** của mô-đun `INTEGRATION_API_FUNDAMENTALS`, bài học này tập trung vào ba câu hỏi:

1. **Độ mới dữ liệu:** Client cần dữ liệu mới tới mức nào để đưa ra quyết định đúng?
2. **Thời gian sống (TTL):** Một bản cache được dùng trong bao lâu và khi nào phải xác minh lại?
3. **Vô hiệu hóa cache:** Khi dữ liệu nguồn thay đổi, làm sao ngăn cache tiếp tục phục vụ bản không còn phù hợp?

Mô-đun xây dựng nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, nên chiến lược cache không chỉ là tối ưu nội bộ. Nó ảnh hưởng trực tiếp tới **HTTP headers, tính nhất quán, bảo mật, hiệu năng, độ tin cậy và kỳ vọng của consumer**.

> **Nguyên tắc:** Cache chỉ an toàn khi giá trị phục vụ còn đáp ứng **bảo đảm nghiệp vụ** của API. “TTL chưa hết” là điều kiện kỹ thuật, **không tự chứng minh dữ liệu đủ mới để chốt thanh toán, cấp quyền hay giữ tồn kho**.

## 2. Phân biệt độ mới, độ đúng, tính nhất quán và khả năng sử dụng

### 2.1. Freshness là một thuộc tính gắn với nhu cầu sử dụng

**Freshness** (độ mới) mô tả dữ liệu phản ánh trạng thái nguồn gần thời điểm cần dùng đến đâu. Nó phải được hiểu cùng **mục đích nghiệp vụ**, không chỉ với một con số TTL.

Ví dụ:

| Dữ liệu | Mục đích | Mức độ cũ có thể chấp nhận | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| Mô tả sản phẩm | Hiển thị danh mục | Có thể chấp nhận vài phút nếu contract nói rõ | Nội dung mô tả chưa được cập nhật |
| Giá đang hiển thị | Tham khảo trước khi checkout | Có thể có độ trễ giới hạn | Giá hiển thị khác giá được chốt |
| Giá chốt thanh toán | Tính tiền và tạo payment | Phải dựa trên giá/quy tắc còn hiệu lực tại điểm quyết định | Thu sai số tiền |
| Dự kiến giao hàng | Hiển thị tham khảo | Có thể dùng bản cũ có `asOf` và nhãn `STALE` theo contract | Hứa thời gian giao không chắc chắn |
| Tồn kho hiển thị | Gợi ý còn/hết hàng | Độ trễ nhỏ có thể chấp nhận | Người dùng nghĩ còn hàng |
| Quyết định giữ tồn kho | Giao dịch tạo reservation | Cần điều kiện nguyên tử trên nguồn có thẩm quyền | Bán vượt tồn |
| Danh sách quyền truy cập | Thực thi hành động nhạy cảm | Theo chính sách thu hồi quyền được công bố; có thể yêu cầu dữ liệu mới | Tiếp tục cho phép khi quyền đã bị thu hồi |
| Tin tức hoặc tài liệu tĩnh | Đọc thông tin ít đổi | Có thể dài hơn | Hiển thị phiên bản cũ |

**Không có một TTL chung cho mọi API.** Cùng trường `price` có thể chấp nhận cache khi hiển thị sản phẩm nhưng không được xem là bằng chứng xác nhận giá ở bước đặt mua.

### 2.2. Bốn khái niệm gần nhau nhưng không đồng nhất

| Khái niệm | Câu hỏi cần trả lời |
| --- | --- |
| **Freshness** | Dữ liệu này được biết là mới đến thời điểm nào, đủ mới cho use case chưa? |
| **Correctness** | Dữ liệu có đúng ngữ nghĩa, đúng đối tượng, đơn vị và trạng thái nghiệp vụ không? |
| **Consistency** | Các bản sao/cache hoặc nhiều trường có tuân cam kết nhìn thấy thay đổi và bất biến không? |
| **Availability** | Khi nguồn chính lỗi, API còn có thể cung cấp kết quả phù hợp hợp đồng không? |

Một bản cache mới lấy cách đây một giây vẫn có thể **sai tenant** hoặc dùng đơn vị giá không đúng. Nó mới nhưng không đúng. Ngược lại, một giá trị lịch sử đúng tại `asOf` đã ghi lại có thể không phù hợp để quyết định trạng thái hiện tại.

### 2.3. Khi thiếu dữ liệu mới, đừng thay bằng một kết luận nghiệp vụ

Giả sử Inventory API timeout và cache không còn hợp lệ. Những response sau không tương đương:

```json
{"stock": 0}
```

```json
{
  "stock": {
    "availability": "UNAVAILABLE",
    "value": null,
    "reasonCode": "INVENTORY_TEMPORARILY_UNAVAILABLE"
  }
}
```

Response đầu khẳng định tồn kho bằng **0**. Response thứ hai nói **không thể xác minh số lượng**. Nếu việc xác minh tồn kho là mục đích bắt buộc của endpoint, có thể cần **trả lỗi tạm thời** thay vì response thành công suy giảm. Những tên `UNAVAILABLE`/`reasonCode` là quy ước minh họa, không phải chuẩn HTTP.

## 3. Cache nằm ở nhiều lớp, nên cùng một tài nguyên có nhiều bản sao

### 3.1. Kiến trúc minh họa

```mermaid
flowchart LR
    C["Client/browser cache"] --> E["CDN/edge cache"]
    E --> G["API Gateway/reverse proxy"]
    G --> A["Products API"]
    A --> L["In-process cache"]
    A --> R[("Redis/distributed cache")]
    A --> D[("Authoritative database")]
    D --> W["Cập nhật dữ liệu từ admin/order"]
```

Trong sơ đồ, dữ liệu có thể được lưu ở:

- **Browser/app cache:** client giữ response hoặc đối tượng đã đọc.
- **CDN/edge cache:** các điểm phân phối cùng phục vụ một tài nguyên công khai cho nhiều client.
- **Gateway/reverse proxy:** trung gian lưu phản hồi HTTP theo cấu hình.
- **In-process memory cache:** bản sao trong một instance; mỗi instance có thể có dữ liệu khác nhau.
- **Distributed cache (ví dụ Redis):** nhiều instance chia sẻ cache key, nhưng vẫn khác database.
- **Database cache/buffer:** bộ nhớ tối ưu của engine, không nhất thiết có semantics TTL giống application cache.

**Không mặc định một lệnh `DELETE cache key` tại Redis sẽ làm mới cả browser, CDN và các instance memory.** Những tầng này có quy tắc sở hữu, TTL và invalidation riêng.

### 3.2. Cache key là một phần của mô hình dữ liệu

Ví dụ:

```text
products:list:category=shoes:sort=price:page=1:locale=vi-VN
products:detail:SKU-5831:currency=VND
tenant:TENANT-A:orders:ORD-5831:role=customer
```

Một cache key phải phản ánh **mọi chiều đầu vào làm thay đổi kết quả**: resource ID, filter, sort, pagination, locale, currency, API version, tenant và cả principal/field projection nếu response phụ thuộc quyền.

Nếu API trả giá VND nhưng cache key bỏ `currency`, client yêu cầu USD có thể nhận giá VND. Nếu cache key bỏ tenant, **dữ liệu riêng có thể bị trả sang người khác**. Dù TTL rất ngắn, lỗi key scope vẫn là lỗi hợp đồng và bảo mật.

### 3.3. HTTP cache và application cache có nhiệm vụ khác nhau

**HTTP caching** dùng các quy tắc chuẩn trong request/response headers như `Cache-Control`, `ETag`, `Age` và `Vary`. Nó cho browser, proxy và CDN biết khi nào có thể lưu/dùng/revalidate một **response**.

**Application caching** có thể lưu một DTO hoặc bản dữ liệu đã chuẩn hóa trong Redis theo quy ước riêng, chẳng hạn `products:SKU-5831`. TTL của Redis **không tự làm `Cache-Control` hợp lệ**, và HTTP ETag **không tự xóa Redis key**.

Vì vậy, cần lập một **bảng sở hữu cache theo tầng** để biết cache nào chịu trách nhiệm freshness và cache nào cần invalidation.

## 4. TTL: một ngưỡng sử dụng bản cache, không phải dấu xác nhận dữ liệu hiện hành

### 4.1. TTL là gì?

**Time To Live (TTL)** thường là khoảng thời gian một bản cache được phép tồn tại hoặc được coi là còn tươi theo chính sách lớp cache đó. Với Redis, TTL thường điều khiển **thời điểm key hết hạn/không còn khả dụng**. Với HTTP `max-age`, số giây mô tả **giới hạn tuổi mà response được xem là fresh**, chứ không yêu cầu một cache phải xóa vật lý object ngay khi vượt ngưỡng.

Hai khái niệm cần phân biệt:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **Storage TTL / expiration** | Khi nào một key/object cache bị hết hạn hoặc có thể bị loại bỏ? |
| **Freshness lifetime** | Trong bao lâu response có thể dùng mà không cần xác minh lại theo HTTP policy? |
| **Max staleness** | Nếu được cho phép, response quá tuổi tươi có thể tiếp tục được phục vụ trong điều kiện nào? |
| **Business freshness requirement** | Độ cũ tối đa cho quyết định nghiệp vụ cụ thể là bao nhiêu? |

Không đồng nhất **key còn tồn tại** với **bản dữ liệu còn đủ mới**.

### 4.2. Dòng thời gian của một bản cache

Giả sử Products API ghi bản giá của `SKU-5831` lúc 09:00 với TTL 60 giây:

```text
09:00:00  Cache ghi price=120000, TTL 60 giây
09:00:20  Database cập nhật price=150000
09:00:25  Cache chưa bị invalidated, vẫn trả 120000 nếu chính sách cho phép
09:01:00  Cache hết hạn; lần đọc tiếp theo phải lấy lại/đối chiếu nguồn
09:01:01  Cache có thể được nạp price=150000
```

Nếu không có invalidation, có một khoảng **40 giây** từ thay đổi database tới lúc cache hết hạn. Đây là **upper bound lý tưởng của độ trễ do riêng tầng cache này** trong tình huống đơn giản, không phải cam kết toàn hệ thống: CDN, replication lag, việc nạp từ replica cũ hoặc fallback stale có thể làm dữ liệu cũ tồn tại lâu hơn.

### 4.3. Công thức cơ bản: tuổi dữ liệu và độ trễ quan sát

Trong một ứng dụng cụ thể có mốc thời gian tin cậy:

\[
\text{Age of business observation} = t_{\text{now}} - t_{\text{observedAt}}
\]

Nếu dữ liệu được quan sát tại nguồn lúc 09:00 và phục vụ lúc 09:03, tuổi của lần quan sát khoảng **180 giây**, dù key cache mới được **copy** từ nơi khác lúc 09:02.

Đừng cập nhật `observedAt` lên thời gian hiện tại chỉ vì **sao chép một bản đã cũ sang cache mới**. Điều đó biến dữ liệu cũ thành dữ liệu “trông như mới” trên metadata.

### 4.4. Một bản đã hết TTL có thể vẫn được lưu về mặt vật lý

Ở một số hệ thống cache, key hết hạn có thể bị xóa lười hoặc qua vòng dọn dẹp. HTTP cache cũng có thể **giữ một response stale** để tái xác minh hoặc theo chính sách được phép. Vì vậy, “expired” thường nói về **quyền được dùng để trả response**, không luôn đồng nghĩa bộ nhớ của bản cache đã được giải phóng ngay.

### 4.5. TTL dài hay ngắn đều có đánh đổi

| TTL | Lợi ích tiềm năng | Chi phí/rủi ro |
| --- | --- | --- |
| **Ngắn** | Dữ liệu cũ có xu hướng tồn tại ít lâu hơn; điều kiện thay đổi được phát hiện sớm | Cache misses và tải origin tăng; nhiều request cùng hết hạn |
| **Dài** | Hit rate cao, giảm latency/tải origin | Thay đổi có thể hiển thị chậm; mất tính đúng đắn nếu thiếu invalidation |
| **Không TTL** | Hữu ích với dữ liệu bất biến hoặc có cơ chế version/invalidation chặt | Dễ giữ dữ liệu lỗi thời vô thời hạn nếu quy trình invalidate hỏng |
| **TTL khác theo loại dữ liệu** | Khớp nhu cầu nghiệp vụ từng endpoint | Cần tài liệu, cấu hình và kiểm thử rõ |

**TTL không phải đáp án duy nhất**. Với dữ liệu đổi nhanh nhưng nhiều người đọc, hệ thống có thể dùng TTL tương đối dài **kết hợp invalidation ngay khi write**, versioned keys hoặc conditional requests. Với thông tin an ninh/tiền/tồn kho ở điểm quyết định, có thể cần **bỏ qua cache hoặc xác thực có điều kiện ở nguồn có thẩm quyền**.

## 5. HTTP Cache-Control: công bố độ tươi của response

### 5.1. Những directive cần phân biệt

| Directive | Ý nghĩa cốt lõi | Lỗi hiểu thường gặp |
| --- | --- | --- |
| `max-age=60` | Response có freshness lifetime 60 giây tính theo quy tắc tuổi HTTP | “Đã có 60 giây nghĩa là dữ liệu nguồn không đổi” |
| `s-maxage=120` | Với **shared cache**, override freshness lifetime tương ứng; cũng có tác động đến quy tắc revalidation của shared cache | “Browser cũng phải luôn dùng 120 giây” |
| `private` | Response dành cho một user; shared cache không được lưu theo quy tắc chuẩn | “Response hoàn toàn không thể được browser cache” |
| `no-store` | Cache không được lưu request/response theo semantics áp dụng | “Dữ liệu đã lưu từ trước chắc chắn đã bị xóa sạch” |
| `no-cache` | Cache có thể lưu nhưng **không dùng response để đáp ứng request mà chưa xác minh lại thành công** với origin | “Không được lưu bất kỳ byte nào” |
| `must-revalidate` | Khi response stale, cache không được dùng lại nếu không revalidate theo quy tắc HTTP | “Cache bị xóa ngay khi hết hạn” |
| `public` | Cho phép shared cache lưu trong những trường hợp phù hợp, gồm việc nêu rõ tính công khai | “Mọi nội dung response tự nhiên an toàn để chia sẻ” |
| `immutable` | Khi response đang fresh, gợi ý tránh những revalidation không cần thiết | “Nội dung có thể thay đổi nhưng không cần invalidate” |
| `stale-while-revalidate=30` | Cho phép dùng bản stale thêm một khoảng trong lúc revalidate ở phía sau, khi cache hỗ trợ | “Dữ liệu cũ luôn có thể dùng cho mọi nghiệp vụ” |
| `stale-if-error=60` | Trong điều kiện lỗi phù hợp, cho phép cache phục vụ stale trong một khoảng giới hạn khi hỗ trợ | “Có lỗi thì mặc nhiên trả dữ liệu cũ mãi mãi” |

**Không phải mọi client, gateway hoặc CDN đều hỗ trợ mọi extension giống nhau**. Mức độ thực thi còn phụ thuộc quy tắc cacheability, quyền, các directive khác, cấu hình CDN và hành vi khi origin không phản hồi.

### 5.2. Cache công khai có thời gian sống

Ví dụ một `GET` trả nội dung danh mục công khai được phép lưu ở browser và edge:

```http
GET /v1/public/categories HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300
ETag: "categories-v17"
Vary: Accept

{
  "categories": [
    {"id": "shoes", "name": "Giày"},
    {"id": "bags", "name": "Túi"}
  ]
}
```

Trong ví dụ, freshness ở browser có thể là **60 giây**, trong shared cache có thể là **300 giây** do `s-maxage`. Không suy rằng dữ liệu luôn đạt mức mới ≤60 giây ở mọi nơi. Nếu yêu cầu thay đổi danh mục phải hiện ở mọi edge trong vòng 30 giây, cấu hình này **không đáp ứng** trừ khi có invalidation hoặc cơ chế kiểm tra khác đủ mạnh.

### 5.3. Response riêng của người dùng

Với tài nguyên chứa địa chỉ giao hàng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "orderId": "ORD-5831",
  "recipient": {
    "name": "Nguyễn An",
    "phone": "+84901111111"
  },
  "deliveryAddress": "12 Nguyễn Trãi"
}
```

Đây là một chính sách bảo thủ để **không lưu response nhạy cảm trong HTTP caches**. Không phải mọi API riêng tư đều bắt buộc dùng cùng header, nhưng nếu chủ động cache dữ liệu cá nhân, phải đánh giá quyền truy cập, thời hạn lưu, thu hồi và rủi ro shared caches.

**Header `private` không phải cơ chế xác thực.** API vẫn phải kiểm tra token, quyền trên order, field-level authorization và chống lộ dữ liệu chéo tenant.

### 5.4. `no-cache` không đồng nghĩa `no-store`

Ví dụ:

```http
Cache-Control: private, no-cache
ETag: "user-preferences-v9"
```

Một browser cache có thể lưu representation, nhưng phải **revalidate thành công** trước khi dùng để đáp ứng request. Khi origin cho `304 Not Modified` hợp lệ, nó có thể dùng body đã lưu. Nếu cần tránh lưu nội dung vì nhạy cảm, `no-store` phù hợp hơn.

Không gọi `no-cache` là “vô hiệu hóa hoàn toàn cache” trong tài liệu tích hợp; tên directive dễ gây hiểu lầm.

### 5.5. `Expires`, `Date`, `Age` và đồng hồ

HTTP có cơ chế tính **tuổi của response** dựa trên metadata như `Date` và `Age` và thời gian lưu trú. `Expires` có thể mô tả thời điểm hết tươi khi các chỉ thị `Cache-Control` thích hợp không chi phối. Cache trung gian có thể thêm/tăng `Age` để cho biết tuổi ước lượng của response theo HTTP.

Ví dụ:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120
Age: 80
Content-Type: application/json

{"id":"SKU-5831","title":"Giày chạy bộ"}
```

Theo cách hiểu đơn giản, response đã dùng khoảng **80 giây** trong ngân sách freshness 120 giây, còn khoảng 40 giây nếu không có thêm thời gian chờ hoặc quy tắc khác. **Đừng chỉ lấy `max-age - Age` làm bộ tính đầy đủ trong mọi trường hợp**: một HTTP cache thực tuân thuật toán tính age của giao thức, xử lý `Date`, resident time, network delay và điều kiện revalidation.

**`Age` nói về tuổi bản HTTP response**, không nhất thiết là tuổi của quan sát nghiệp vụ bên trong. Nếu origin tạo response mới từ dữ liệu database replica đã trễ 10 phút, `Age: 0` vẫn có thể đi kèm dữ liệu nghiệp vụ cũ.

## 6. Conditional requests: tái xác minh dữ liệu thay vì tải lại toàn bộ

### 6.1. ETag giúp kiểm tra representation đã đổi chưa

API có thể trả một entity-tag (**ETag**) do server phát hành cho **biểu diễn được chọn**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "product-SKU-5831-v12"

{
  "id": "SKU-5831",
  "name": "Giày chạy bộ",
  "displayPriceMinor": 120000,
  "currency": "VND"
}
```

Sau khi response hết tươi hoặc client muốn kiểm tra lại, nó có thể gửi:

```http
GET /v1/public/products/SKU-5831 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "product-SKU-5831-v12"
```

Nếu representation vẫn phù hợp với validator theo semantics HTTP, server có thể phản hồi:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 09:03:00 GMT
Cache-Control: public, max-age=30
ETag: "product-SKU-5831-v12"
```

Client/cache có thể tái sử dụng **body cũ được lưu hợp lệ** cùng metadata cập nhật. `304` không phải response chứa representation đầy đủ, và không có ý nghĩa “bỏ qua auth”. Server phải kiểm tra các điều kiện khác, như quyền và phiên bản được chọn.

Nếu giá đã đổi, server có thể trả `200` với body mới và ETag mới:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "product-SKU-5831-v13"

{
  "id": "SKU-5831",
  "name": "Giày chạy bộ",
  "displayPriceMinor": 150000,
  "currency": "VND"
}
```

### 6.2. Strong ETag và weak ETag

Ví dụ:

```http
ETag: "product-v13"
```

đại diện cho một **strong ETag** theo cú pháp. Trong khi:

```http
ETag: W/"product-v13"
```

là **weak ETag**. Với GET revalidation, `If-None-Match` dùng weak comparison theo HTTP và có thể phù hợp để xác định representation chưa thay đổi về mặt ngữ nghĩa cần thiết. Với **`If-Match` dùng để chống lost update khi sửa tài nguyên**, HTTP dùng strong comparison; weak ETag không thỏa điều kiện strong match.

**Không tự suy ETag chính là ID phiên bản database.** Đây là validator opaque cho client; server quyết định cách tạo và thay đổi theo selected representation.

### 6.3. Last-Modified và If-Modified-Since

Khi API có mốc chỉnh sửa đáng tin, có thể dùng:

```http
HTTP/1.1 200 OK
Last-Modified: Fri, 27 Nov 2026 08:00:00 GMT
Cache-Control: public, max-age=60
```

Client gửi:

```http
GET /v1/public/products/SKU-5831 HTTP/1.1
Host: api.example.test
If-Modified-Since: Fri, 27 Nov 2026 08:00:00 GMT
```

Timestamp thường có độ phân giải thấp hơn version validator và có thể bị ảnh hưởng bởi clock/ghi nhanh liên tiếp. Nếu có ETag đáng tin, `If-None-Match` thường cho điều kiện tái xác minh cụ thể hơn. Khi có cả `If-None-Match` và `If-Modified-Since`, phải tuân quy tắc ưu tiên điều kiện HTTP; **không tự kết hợp bằng phép OR tùy tiện**.

### 6.4. Không nhầm `If-None-Match` với `If-Match`

| Header | Mục đích phổ biến | Phản hồi liên quan |
| --- | --- | --- |
| `If-None-Match` với GET | Revalidate bản cache | `304` nếu không đổi theo điều kiện |
| `If-Match` với PUT/PATCH/DELETE | Chỉ ghi nếu validator hiện tại còn khớp mạnh | `412 Precondition Failed` khi stale |
| `If-None-Match: *` với thao tác tạo phù hợp | Yêu cầu chỉ thực hiện khi không có representation hiện tại | `412` khi điều kiện không thỏa |

**Conditional GET giúp freshness**, còn **conditional write giúp concurrency control**. Cùng sử dụng ETag nhưng không thể thay thế trực tiếp cho nhau.

### 6.5. Vary: nhiều biểu diễn phải có cache key phù hợp

Ví dụ API hỗ trợ tiếng Việt và tiếng Anh:

```http
Vary: Accept-Language
```

Shared HTTP cache cần phân biệt response theo `Accept-Language` phù hợp. Nhưng `Vary` **không tự bảo vệ dữ liệu theo tenant/role** trong mọi cấu hình; response cá nhân hóa cần thiết kế cacheability, key scope và authorization. Không nên chỉ thêm `Vary: Authorization` rồi mặc nhiên kết luận một CDN có thể cache an toàn mọi response chứa dữ liệu cá nhân.

## 7. Phục vụ dữ liệu stale có kiểm soát: stale-while-revalidate và stale-if-error

### 7.1. “Stale” không có nghĩa lúc nào cũng sai hoặc lúc nào cũng được dùng

Một response vượt freshness lifetime được xem là **stale theo quy tắc HTTP**. Stale không tự chứng minh nội dung đã thay đổi ở origin; nó nói rằng cache không còn **được mặc định tin là đủ mới** để sử dụng như response fresh.

Trong một số use case, trả bản đã stale trong khi tái xác minh có thể giúp giảm độ trễ. Trong use case khác — chẳng hạn quyết định số dư, phân quyền hoặc giá chốt checkout — việc sử dụng stale có thể phá vỡ hợp đồng nghiệp vụ.

### 7.2. stale-while-revalidate

Ví dụ với response công khai:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
ETag: "homepage-v21"
```

Theo quy tắc extension phù hợp và khi cache hỗ trợ, sau 60 giây fresh, cache **có thể** tiếp tục trả bản stale trong tối đa một khoảng 30 giây cho phép trong khi làm mới ở nền. Nó không bắt buộc cache phải dùng stale, không làm dữ liệu cũ trở thành dữ liệu hiện hành, và không tự bỏ qua các directive/quy tắc có ưu tiên khác.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge Cache
    participant O as Origin API
    C->>E: GET danh mục, còn fresh
    E-->>C: Trả bản đã lưu
    Note over E: Hết freshness max-age
    C->>E: GET trong cửa sổ stale-while-revalidate
    E-->>C: Có thể trả bản stale theo policy
    E->>O: Revalidate If-None-Match
    O-->>E: 200 bản mới hoặc 304
    Note over E: Cập nhật bản cache và metadata
```

Đừng giả rằng **mọi CDN thực hiện revalidation ở nền giống nhau**. Có cache chọn blocking revalidation khi không có nền xử lý; có cache có giới hạn kết nối hoặc chính sách riêng. Nếu business requirement bắt buộc phản ánh dữ liệu mới ngay sau cập nhật, extension này có thể **làm tăng khoảng nhìn thấy bản cũ**.

### 7.3. stale-if-error

Một response công khai có thể công bố:

```http
Cache-Control: public, max-age=120, stale-if-error=300
```

Khi origin gặp một lỗi phù hợp theo semantics/cache policy, cache hỗ trợ có thể phục vụ một bản stale **trong phạm vi cho phép**, thay vì biến mọi lỗi origin thành lỗi client. Điều này có thể hữu ích cho **bài viết công khai hoặc catalog tham khảo**.

Nhưng:

- Bản stale có thể chứa giá/số lượng không còn đúng.
- Một phản hồi đã được lưu **không hợp lệ về quyền hiện tại** vẫn không được dùng để vượt authorization.
- `stale-if-error` không có nghĩa “mọi lỗi đều được đổi thành `200`”; phải tuân HTTP caching semantics và chính sách sản phẩm.
- Nếu API yêu cầu dữ liệu có xác nhận mới, cần **từ chối** thay vì dùng stale ngoài contract.

### 7.4. Tầng HTTP cache khác biểu diễn nghiệp vụ `STALE`

Một API có thể trả:

```json
{
  "shippingEstimate": {
    "availability": "STALE",
    "estimatedDeliveryAt": "2026-11-29T09:00:00+07:00",
    "asOf": "2026-11-27T09:00:00Z"
  }
}
```

Trường `availability=STALE` nói về **độ mới của quan sát nghiệp vụ**. HTTP response chứa nó có thể vừa được tạo, có `Age: 0`, nhưng estimate bên trong vẫn cũ. Ngược lại, một HTTP response stale có thể chứa giá trị nghiệp vụ chưa đổi tại nguồn.

**Không lấy trạng thái freshness của HTTP response để thay thế độ tươi nghiệp vụ**, đặc biệt khi một JSON response tổng hợp dữ liệu từ nhiều nguồn với `asOf` khác nhau.

### 7.5. Khi nào cần revalidation đồng bộ?

Nếu client muốn chắc chắn API đã xác minh tính hiện hành của một representation tại lần đọc, có thể dùng chiến lược bắt cache revalidate theo HTTP (chẳng hạn request `Cache-Control: no-cache` khi phù hợp), hoặc dùng một endpoint/operation có freshness contract chặt hơn.

**Cẩn trọng:** việc revalidate với origin **không tự làm database replica thành primary**, cũng không buộc hệ thống nghiệp vụ đọc nguồn authoritative. Consumer phải biết “origin HTTP” trong luồng này thực sự có thể bảo đảm độ mới gì.

## 8. Các chiến lược vô hiệu hóa cache phổ biến

Vô hiệu hóa cache (*invalidation*) là quá trình đánh dấu, xóa hoặc thay thế bản cache khi nội dung nguồn thay đổi hoặc điều kiện phục vụ không còn hợp lệ. Đây là một quyết định **consistency**, không đơn thuần là thao tác xóa RAM.

### 8.1. Bảng so sánh

| Chiến lược | Cách hoạt động | Khi phù hợp | Điểm cần coi chừng |
| --- | --- | --- | --- |
| **TTL expiration** | Bản cache tự hết hạn theo thời gian | Dữ liệu ít đổi, chấp nhận độ cũ hữu hạn | Không phát hiện thay đổi tức thì |
| **Invalidate on write** | Sau khi nguồn thay đổi, xóa cache key liên quan | API kiểm soát được đường ghi | Write và delete cache không tự là một transaction |
| **Update cache on write** | Ghi bản mới vào cache khi ghi nguồn | Dữ liệu truy cập nhiều, có thể cập nhật nhất quán | Tranh chấp giữa write cũ/mới; nhiều cache layers |
| **Event-driven invalidation** | Publish event thay đổi và consumer xóa/đánh version | Nhiều service/instance cùng quan tâm | Event trễ, lặp, mất hoặc sai thứ tự |
| **Versioned/immutable keys** | Key/URL thay đổi khi nội dung thay đổi | Asset tĩnh, snapshot, nội dung có version | Cần cập nhật con trỏ/tham chiếu tới version mới |
| **Surrogate-key/tag purge** | CDN xóa nhóm response theo tag đã cấu hình | Nhiều page/list chứa cùng resource | Phụ thuộc khả năng provider; purge không luôn tức thì |
| **Revalidation** | Cache hỏi origin qua ETag/Last-Modified | GET có validator rõ, tránh tải lại body | Origin vẫn cần đủ khả dụng và đọc đúng nguồn |
| **Bypass/no-store** | Không cache response có rủi ro cao | Thanh toán/quyền nhạy cảm hoặc trạng thái không được lưu | Tải và latency origin cao hơn |

**Không nhất thiết chọn đúng một cách.** Một API thường kết hợp **event invalidation + TTL làm lưới an toàn + conditional GET**. Nhưng mỗi lớp tăng độ phức tạp; cần định nghĩa ranh giới và độ trễ cho phép.

### 8.2. TTL-only: đơn giản nhưng có cửa sổ stale

Với `GET /v1/public/products/{id}`, TTL 60 giây nghĩa là response có thể tiếp tục phản ánh giá cũ trong khoảng còn fresh sau khi nguồn đổi. Nếu hợp đồng cho phép **độ trễ cập nhật tới mức nào đó**, TTL-only có thể đủ.

Nếu công bố “giá niêm yết cập nhật ngay khi người bán sửa”, TTL-only **không đủ**. Ngay cả TTL 1 giây cũng có thể không phù hợp với quyết định giao dịch yêu cầu nhất quán tức thời.

### 8.3. Invalidate on write

Một quy trình đơn giản:

```text
PUT /v1/products/SKU-5831
  -> xác thực, phân quyền và validation
  -> ghi giá mới vào database
  -> commit
  -> invalidate các cache key liên quan
  -> trả response theo hợp đồng
```

Sau khi commit, server cần xét không chỉ `products:detail:SKU-5831` mà cả:

- Danh sách sản phẩm theo category.
- Kết quả tìm kiếm, lọc/sắp xếp theo giá.
- Trang tổng hợp quảng cáo có chèn giá.
- CDN và browser cache của những URL đã công bố.
- Cache của một downstream service tự sao chép catalog.

**Chỉ xóa detail key rồi bỏ quên danh sách** có thể khiến `GET /products/{id}` đúng còn `GET /products?sort=price` sai.

### 8.4. Event-driven invalidation khi nhiều service ghi/đọc

Ví dụ catalog service phát `product.updated` sau khi giá thay đổi:

```json
{
  "eventId": "evt-product-220",
  "type": "product.updated",
  "productId": "SKU-5831",
  "version": 13,
  "changedFields": ["displayPriceMinor"],
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

Các service nhận event có thể vô hiệu hóa cache riêng. Cần:

- Event ID và cơ chế **dedup** vì broker có thể giao lại.
- Version/source rõ để không áp dụng event cũ sau event mới.
- Bảo đảm publish sau hoặc cùng với commit dữ liệu; **transactional outbox** có thể giúp không mất ý định phát event.
- Con đường reconciliation nếu event bị mất, consumer down hoặc cache không thể xóa.
- TTL/validator làm giới hạn phụ cho trường hợp invalidation không đến.

Một event `product.updated` không tự định nghĩa **những cache key nào** cần xóa; đó là phần của mô hình dependency giữa tài nguyên nguồn và các derived views.

### 8.5. Versioned keys và content-addressed URLs

Với asset tĩnh, một cách đặc biệt hữu ích là đưa version/hash vào URL:

```text
/assets/catalog/banners/banner.v17.4ca8ef.png
/assets/catalog/banners/banner.v18.9a71b2.png
```

Content khi đã được xuất bản có thể xem là **bất biến theo URL**, cho phép cache lâu:

```http
Cache-Control: public, max-age=31536000, immutable
```

Khi đổi nội dung, phát hành **URL mới**; các tài liệu/trang tham chiếu mới phải được cập nhật và được phục vụ với freshness policy phù hợp. Nếu đổi byte tại URL cũ đã công bố là immutable, client có thể tiếp tục thấy bản cũ trong thời gian rất dài.

**Vấn đề “con trỏ” vẫn tồn tại:** trang HTML/API trả tên asset hiện tại phải có cách được làm mới. Versioned asset key không tự làm mọi client nhận bản tham chiếu mới ngay.

### 8.6. Purge theo URL và theo tag

Một CDN có thể hỗ trợ xóa theo URL hoặc theo **surrogate key/cache tag**. Ví dụ nhiều response gắn tag `product-SKU-5831`, khi sản phẩm đổi thì purge tất cả những response liên quan.

Các đặc điểm cụ thể như header tag, API purge, phạm vi edge, latency và khả năng invalidation có tính toàn cục **phụ thuộc CDN/provider**. Đừng coi một lệnh purge trả `2xx` là bằng chứng tất cả edge, browser và cache ứng dụng đã lập tức làm mới; cần đo hiệu lực và có fallback TTL/validator tương ứng.

## 9. Cache-aside, write-through, write-around và write-behind

### 9.1. Cache-aside (lazy loading)

Đây là mô hình phổ biến ở application layer:

```mermaid
flowchart TD
    A["GET product"] --> B{"Cache hit?"}
    B -->|"Có, hợp lệ"| C["Trả dữ liệu cache"]
    B -->|"Không / expired"| D["Đọc nguồn authoritative"]
    D --> E{"Đọc thành công và cacheable?"}
    E -->|"Có"| F["Lưu cache với TTL/metadata"]
    F --> G["Trả dữ liệu mới"]
    E -->|"Không"| H["Trả lỗi/trạng thái theo contract"]
```

Pseudocode cơ bản:

```text
function getProduct(productId, principal):
    authorizeRead(principal, productId)
    key = scopedKey(productId, requestVariant)

    cached = cache.get(key)
    if cached exists and cached.meetsFreshnessPolicy:
        return cached.value

    fresh = database.readAuthorizedProduct(productId, principal)
    if fresh is not found:
        return notFoundAccordingToContract()

    if fresh is cacheable:
        cache.put(key, fresh, ttl = configuredTTL)

    return fresh
```

Ví dụ này cố ý **đơn giản**. Trong hệ thống thực, một cache hit có thể có thông tin đã cũ về **quyền hiện tại**; thứ tự kiểm tra authorization và chiến lược lưu cache phải đảm bảo không bypass quyền. Concurrency giữa cache miss, write và set cache cũng cần bảo vệ.

### 9.2. Write-through

Một lớp ghi nhận update và đồng bộ nội dung cache ngay trên đường ghi, theo chính sách đã thiết kế. Nếu nguồn dữ liệu authoritative là database, chỉ ghi cache rồi báo thành công khi DB chưa commit có thể khiến client nhìn thấy dữ liệu không bền vững. Thứ tự ghi và phương án recovery khi một bước thất bại phải được định nghĩa.

**“Ghi cùng lúc DB và Redis” không tự có atomic transaction xuyên cả hai.** Phải xác định nguồn sự thật và điều kiện nào cho phép trả response thành công.

### 9.3. Write-around

Lệnh ghi cập nhật nguồn dữ liệu, không nhất thiết đưa ngay đối tượng vào cache; lần đọc sau nạp lại. Mô hình này có thể tránh làm đầy cache với dữ liệu ít được đọc, nhưng phải **invalidate entry cũ** hoặc bảo vệ khỏi stale; nếu bỏ bước này, client có thể thấy dữ liệu trước lần ghi trong suốt TTL.

### 9.4. Write-behind/write-back

Đường ghi cập nhật cache/buffer trước, ghi xuống nguồn authoritative **sau**. Nó có thể cải thiện latency và gom nhiều ghi, nhưng mở ra rủi ro:

- Dữ liệu bị mất khi cache/worker crash trước khi persist.
- Những client khác đọc database thấy trạng thái cũ.
- Xung đột version hoặc thứ tự ghi khi flush.
- Thao tác tiền/tồn kho có thể được báo thành công khi hiệu ứng bền vững chưa xảy ra.

Với API có contract ghi dữ liệu quan trọng, **không tự sử dụng write-behind** chỉ vì “nhanh hơn”. Nếu chọn, phải công bố rõ mức durability, failure semantics, operation status và quy trình replay/recovery.

### 9.5. Bảng lựa chọn

| Mô hình | Read | Write | Vấn đề chính cần kiểm soát |
| --- | --- | --- | --- |
| Cache-aside | Miss → origin → fill | DB ghi; invalidate cache | Race fill stale, stampede và key dependency |
| Write-through | Đọc cache hoặc origin | Cập nhật nguồn/cache theo quy tắc ghi | Thứ tự/atomicity và sự cố giữa hai hệ |
| Write-around | Miss có thể tải nguồn | Ghi nguồn, không nạp cache mới | Entry cũ phải hết hiệu lực |
| Write-behind | Đọc cache trước | Cache nhận write, flush origin sau | Durability, ordering và consistency |

**Cache được đặt ở đâu không tự quyết định consistency.** Một mô hình có thể đúng hoặc sai tùy bất biến, transaction, điểm ghi, consumer và biện pháp chống race thực tế.

## 10. Race condition khi vừa ghi database vừa cập nhật cache

### 10.1. Xóa cache trước khi commit: một thứ tự nguy hiểm

Giả sử service đang sửa giá sản phẩm:

```text
Writer: DELETE cache key product:SKU-5831
Reader: cache MISS, đọc giá cũ 120000 từ DB
Reader: SET cache giá cũ 120000, TTL 60 giây
Writer: COMMIT giá mới 150000 vào DB
```

Cache đã được **nạp lại bằng dữ liệu cũ trước commit**. Writer không xóa lần nữa, nên một key stale có thể tiếp tục tồn tại. Vì thế, “xóa cache ở bất kỳ lúc nào quanh thao tác ghi” không phải một bảo đảm consistency.

**Thông lệ hữu ích:** Với mô hình DB là nguồn có thẩm quyền, thường đặt invalidation **sau commit** thay vì trước commit. Nhưng như phần dưới sẽ thấy, điều đó **vẫn chưa loại bỏ toàn bộ race**.

### 10.2. Commit rồi xóa: vẫn có thể gặp stale fill

Một lịch thực thi:

```mermaid
sequenceDiagram
    autonumber
    participant R as Reader A
    participant C as Cache
    participant D as Database
    participant W as Writer B
    R->>C: GET product key
    C-->>R: MISS
    R->>D: SELECT price,version
    D-->>R: price=120000, v12
    W->>D: UPDATE price=150000, version=v13
    D-->>W: COMMIT v13
    W->>C: DELETE product key
    C-->>W: Deleted
    R->>C: SET price=120000, v12
    Note over C: Giá cũ được nạp sau lệnh invalidation
```

Reader A bắt đầu miss trước update, nhận snapshot cũ và **đặt lại key sau khi writer đã xóa**. Nếu cache chỉ kiểm soát bằng TTL, giá cũ có thể còn tới khi hết hạn tiếp theo. Đây là một ví dụ **stale cache resurrection**.

Một cách khắc phục không thể chỉ viết “commit rồi delete là xong”. Phải quyết định **mức bảo đảm cần đạt** và chọn cơ chế tương ứng.

### 10.3. Các biện pháp bảo vệ race

| Cơ chế | Ý tưởng | Giới hạn |
| --- | --- | --- |
| **TTL hữu hạn** | Entry sai tự hết hạn sau một khoảng | Không loại bỏ cửa sổ stale; có thể kéo dài nếu entry được nạp lại từ nguồn cũ |
| **Version-aware cache write** | Chỉ ghi cache nếu version không cũ hơn version đã biết/đang lưu | Cần quản lý version và thao tác CAS đúng; một key bị xóa có thể mất thông tin version |
| **Generation/fencing token** | Mỗi lần invalidate tăng generation, cache fill chỉ chấp nhận generation còn hiện hành | Cần lưu generation bền vững đủ lâu và triển khai so sánh nguyên tử |
| **Invalidate sau commit + outbox** | Giảm nguy cơ mất thông báo thay đổi khi process crash | Event delivery có độ trễ; vẫn phải xử lý stale fill và thứ tự |
| **Read authoritative khi bắt buộc** | Bỏ qua cache hoặc so version ở nguồn khi ra quyết định quan trọng | Chi phí latency/tải nguồn cao hơn |
| **Versioned namespace/key** | Bản mới vào key khác, old key không đè key mới | Phải giải quyết cách lấy current version/reference nhất quán |
| **Delayed second invalidation** | Xóa lại sau một khoảng đoán trước để giảm khả năng stale | Chỉ là biện pháp giảm thiểu, **không tạo bảo đảm tuyệt đối** |

Một thuật toán version-aware phải tính tới trường hợp **cache entry cũ đã bị xóa**: nếu chỉ so với entry hiện tại, reader cũ có thể ghi lại khi key vắng mặt. Thường cần một **generation/watermark** còn được lưu hoặc một nguồn version có thẩm quyền, không chỉ lệnh `SET if key missing`.

### 10.4. Mã giả có generation token

Mô hình định hướng:

```text
function readProductWithGeneration(productId):
    generationBefore = cache.readGeneration(productId)
    hit = cache.get(productKey(productId, generationBefore))
    if hit valid:
        return hit

    record = database.readAuthoritative(productId)
    generationAfter = cache.readGeneration(productId)

    if generationAfter == generationBefore:
        cache.setIfGenerationStillEquals(
            productId, generationBefore, record, ttl
        )

    return record

function updateProduct(productId, change):
    database.transaction:
        applyChangeAndIncrementSourceVersion(productId, change)
        recordOutboxInvalidation(productId, newSourceVersion)
    commit

    publishAndApplyInvalidationWithRetry(productId)
```

Đây là **mô hình khái niệm**, không thể copy-paste mà xem là linearizable. `setIfGenerationStillEquals` phải là **một phép kiểm tra–ghi nguyên tử**; generation update cần được điều phối với commit/version và chống event cũ gây hồi quy. Nếu invalidation đến chậm sau commit, một bản cũ vẫn có thể được đọc trong khoảng đó. Nếu yêu cầu **read-your-writes hoặc strong consistency**, phải thiết kế thêm cơ chế version/session barrier hoặc đọc authoritative thay vì trông chờ hoàn toàn vào event.

### 10.5. Tranh chấp khi nhiều writer

Writer A cập nhật `v13`, writer B cập nhật `v14`. Event invalidate có thể đến theo thứ tự:

```text
DB commit v13 -> event E13
DB commit v14 -> event E14
Consumer nhận E14 trước E13
```

Nếu consumer chỉ **DELETE** cùng key thì E13 đến muộn có thể gây thêm miss nhưng không trực tiếp đặt lại giá cũ. Nếu consumer **SET cache bằng snapshot có trong event** và áp dụng E13 sau E14, cache có thể trở lại `v13`. Cần version monotonic/CAS và policy xử lý event sai thứ tự.

**Thời gian event đến không chứng minh độ mới của giá trị.** Ưu tiên source version/sequence được phát hành đúng phạm vi; không dùng đồng hồ của hai service khác nhau làm thứ tự chắc chắn khi có clock skew.

## 11. Invalidation là vấn đề của quan hệ giữa resource và derived view

### 11.1. Một thay đổi nguồn có thể ảnh hưởng nhiều query

Ví dụ người bán sửa:

```json
{
  "productId": "SKU-5831",
  "category": "shoes",
  "displayPriceMinor": 150000,
  "currency": "VND",
  "inStock": false
}
```

Những response phụ thuộc có thể gồm:

- `GET /v1/public/products/SKU-5831`.
- `GET /v1/public/products?category=shoes`.
- `GET /v1/public/products?sort=price&direction=asc`.
- `GET /v1/public/products?inStock=true`.
- `GET /v1/public/products?search=running`.
- Dashboard thống kê tổng số sản phẩm đang bán.
- CDN phục vụ trang chủ có danh sách “Sản phẩm nổi bật”.

Nếu chỉ xóa cache detail, một list có thể **vẫn chứa sản phẩm đã hết hàng**, hoặc thứ tự giá vẫn sai. Cần mô hình **đồ thị phụ thuộc** từ thay đổi nguồn tới các response được materialize.

### 11.2. Lựa chọn theo phạm vi invalidation

| Cách | Khi hữu ích | Chi phí/rủi ro |
| --- | --- | --- |
| Xóa key cụ thể theo resource | Detail response, key biết rõ | Bỏ sót các list/query khác |
| Xóa nhóm bằng tag | CDN/query có tag liên quan resource | Cần quản lý tag, khả năng purge provider |
| Tăng namespace version của collection | Nhiều query cùng phụ thuộc collection | Nhiều cache miss sau đổi version; cần quản lý key cũ |
| TTL ngắn cho query động | Không thể biết hết mọi biến thể filter/sort | Tải origin tăng, thời gian stale vẫn còn |
| Duy trì dependency index | Nhiều derived view quan trọng cần invalidation chính xác | Chi phí index và transaction cao |
| Không cache với truy vấn quan trọng | Tránh stale cho hoạt động nhạy cảm | Latency/chi phí nguồn cao |

Một API có phân trang cần xét **collection membership và thứ tự**. Nếu thêm/xóa sản phẩm, trang 1 và trang 2 có thể thay đổi dù một ID cụ thể trên trang 2 không bị sửa. Cursor phân trang có thể dựa trên snapshot/version; một cursor cũ có thể cần invalidation hoặc semantics riêng khi dữ liệu đổi.

### 11.3. Xóa cache list có thể gây nhiều miss đồng thời

Nếu một thay đổi giá làm invalidate **toàn bộ danh mục** ở mọi edge, hàng trăm nghìn client có thể cùng truy cập origin. Cần phối hợp:

- Phạm vi purge vừa đủ.
- `stale-while-revalidate` khi use case cho phép.
- Request coalescing/singleflight theo key.
- Giới hạn concurrency và queue.
- Prewarming những key rất nóng nếu cần.

**Cache invalidation đúng logic nhưng làm sập origin** vẫn là thiết kế chưa đủ độ tin cậy.

## 12. Độ nhất quán ở nhiều tầng và kỳ vọng của client

### 12.1. Eventual consistency: thay đổi có thể hiện muộn

Với TTL và invalidation bất đồng bộ, consumer có thể tiếp tục nhìn thấy dữ liệu cũ trong một khoảng. Nếu hệ thống **chỉ cam kết eventual consistency**, phải giải thích độ trễ dự kiến, cách quan sát freshness và endpoint nào cần đọc trực tiếp nguồn.

“Eventually” không phải lời hứa **dữ liệu sẽ cập nhật trong N giây** nếu chưa có cơ chế và SLA chứng minh N. Có thể cung cấp mục tiêu đo được — ví dụ 99% các thay đổi danh mục phản ánh tại edge trong 10 giây — nhưng phải có telemetry và quy trình khi vượt ngưỡng.

### 12.2. Read-your-writes: vừa sửa xong cần nhìn thấy thay đổi của mình

Người dùng:

```text
PUT /v1/profile -> 200 OK, name = "Nguyễn An"
GET /v1/profile -> response cache vẫn name = "An"
```

Nếu hợp đồng hứa **read-your-writes**, response cũ ngay sau update là vi phạm. Có thể bảo vệ bằng:

- Invalidate/bypass cache cho principal sau một write thành công.
- Dùng **source version** trả từ write, khi GET yêu cầu phiên bản không thấp hơn version đó.
- Session stickiness hay đọc primary trong một khoảng, nếu kiến trúc bảo đảm phù hợp.
- Đồng bộ hóa cache trước khi xác nhận write, với mô hình failure rõ.

Mỗi lựa chọn có đánh đổi và không tự chuyển thành cam kết toàn cục. `200 OK` của PUT không tự xóa HTTP cache đã có trong browser của một thiết bị khác nếu chưa có quy tắc invalidation/revalidation tương ứng.

### 12.3. Monotonic reads: không nhìn thấy phiên bản đi lùi

Một user đọc `product v14` từ một instance, sau đó đọc `v13` từ replica khác do replication lag. Nếu ứng dụng cần **monotonic reads**, cần cơ chế session/version barrier, chọn nguồn hoặc chính sách không hạ version. Cache hit ratio không nói cho biết dữ liệu có lùi phiên bản hay không.

### 12.4. Strong consistency cho quyết định có tác dụng phụ

Với:

```http
POST /v1/reservations HTTP/1.1
Content-Type: application/json

{"productId":"SKU-5831","quantity":1}
```

**Không dùng số tồn kho trong cache như chứng cứ đủ để giữ hàng** nếu API bảo đảm không bán quá số lượng. Server phải thực hiện điều kiện tạo reservation trên nguồn dữ liệu có thẩm quyền trong transaction hoặc cơ chế nhất quán tương đương.

Một phép kiểm tra tại điểm ghi có thể là:

```sql
UPDATE inventory
SET available_units = available_units - :quantity
WHERE product_id = :product_id
  AND available_units >= :quantity;
```

Hệ thống phải kiểm tra kết quả (ví dụ đúng một hàng cập nhật) và quản lý transaction/outbox cho reservation. **Atomic update** giúp giữ bất biến tồn kho trong phạm vi DB, nhưng nếu client retry sau timeout, còn cần **idempotency** để ngăn trừ thêm một lần. Cache có thể hỗ trợ hiển thị, không thay thế điểm quyết định nghiệp vụ.

### 12.5. Vì sao tăng TTL không giải quyết tính nhất quán?

TTL dài làm giảm số lần truy vấn origin, nhưng **tăng khoảng có thể phục vụ dữ liệu stale** nếu không có invalidation. TTL ngắn giúp giảm cửa sổ trung bình trong nhiều trường hợp, nhưng không tự bảo đảm read-your-writes, monotonic reads hay atomic reservation.

**Muốn cam kết consistency mạnh, phải xác định nguồn có thẩm quyền và cách kiểm tra/ghi tại điểm quyết định**, không chỉ chọn một con số TTL.

## 13. Bảo mật dữ liệu cá nhân, tenant và cache poisoning

### 13.1. Cached response vẫn phải có quyền truy cập

Giả sử:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

Response có tên khách, số điện thoại và địa chỉ. Nếu shared cache chỉ dùng key theo URI `/v1/orders/ORD-5831`, một request khác có thể nhận bản của người dùng trước.

**Các yêu cầu tối thiểu:**

- Xác thực và phân quyền tài nguyên trước khi trả dữ liệu theo chính sách API.
- Không đưa response riêng tư vào shared cache trừ khi thiết kế đã chứng minh cacheability và isolation phù hợp.
- Nếu application cache lưu dữ liệu riêng, key cần đúng phạm vi **tenant, resource, principal/role/field projection và API version** khi những yếu tố đó đổi representation.
- Cache hit không được làm bỏ qua object-level authorization; nên xác định trách nhiệm kiểm tra quyền trên mỗi request.
- Quy trình thu hồi quyền phải được thiết kế với TTL/invalidation của dữ liệu và **quyết định quyền** riêng.

Theo HTTP caching, shared cache có những quy tắc hạn chế lưu response cho request có `Authorization`; một số directive cho phép dùng shared cache trong trường hợp cụ thể. Nhưng **được phép cache theo HTTP** không đồng nghĩa **đã được phép chia sẻ theo nghiệp vụ**, và cấu hình CDN sai vẫn có thể gây rò rỉ. Đối với nội dung nhạy cảm, lựa chọn bảo thủ thường là `Cache-Control: private, no-store` cùng policy ứng dụng đúng.

### 13.2. Cache key đủ chiều để tránh nhầm representation

Những chiều có thể ảnh hưởng nội dung:

| Chiều | Ví dụ | Rủi ro nếu bỏ khỏi key trong khi có ảnh hưởng |
| --- | --- | --- |
| Tenant/account | `TENANT-A` vs `TENANT-B` | Rò dữ liệu chéo tenant |
| Principal/role | User vs admin | Trả trường quản trị cho user |
| Locale | `vi-VN` vs `en-US` | Nội dung hoặc định dạng sai ngôn ngữ |
| Currency | `VND` vs `USD` | Sai giá/đơn vị |
| Query/filter/sort | `category=shoes&sort=price` | Danh sách sai điều kiện |
| API version | `v1` vs `v2` | Sai schema và ý nghĩa field |
| Representation | `application/json` vs định dạng khác | Trả nội dung sai type |
| Region | Kho miền Bắc vs kho miền Nam | Sai tồn kho/khả năng giao |
| Authorization scope | Khả năng xem một field riêng | Rò dữ liệu hoặc dùng sai policy |

**Đừng tùy tiện đưa toàn bộ bearer token vào key hoặc log.** Thay vào đó, cache policy cần một cách định danh scope an toàn, tối giản và có khả năng thu hồi theo kiến trúc. Một dữ liệu thay đổi theo quyền có thể cần **không cache chung** dù key được tạo rất chi tiết.

### 13.3. Cache poisoning có thể xuất hiện từ cách tạo key và header

Nếu origin trả nội dung khác theo header/query nhưng cache không tính chiều đó vào key, một requester có thể khiến bản dành cho request riêng được dùng cho request khác. Những nguồn gây nhầm:

- Header `Host` và forwarding headers do client/proxy xử lý không nhất quán.
- Query parameter bị bỏ qua hoặc được chuẩn hóa khác giữa gateway/origin.
- `Accept-Language`, `Accept`, feature flag hoặc cookie có ảnh hưởng response nhưng không được xét trong cache policy.
- Một route có body/side effect nhưng bị cấu hình cache như GET công khai.
- Response `Set-Cookie` hoặc dữ liệu cá nhân bị shared cache lưu không đúng.

Điểm bảo vệ là **cache key đúng, Vary đúng ở HTTP, cấu hình CDN/origin đồng thuận, validation và quyền**; không phải chỉ tăng entropy của key.

### 13.4. Signed URL, logout và thu hồi quyền

Một đường dẫn tài liệu có chữ ký/hạn sử dụng có thể được CDN cache. Nhưng việc URL hết hạn hoặc token bị thu hồi có thể **không tự xóa bản dữ liệu đã cache** nếu content được phục vụ trực tiếp mà không còn kiểm tra quyền như đã hứa. Phải đánh giá:

- URL có thể được chia sẻ lại không?
- Chữ ký được kiểm tra tại edge trên **mỗi request** hay chỉ khi origin được gọi?
- TTL cache có vượt quyền truy cập còn hiệu lực không?
- Sau logout/thu hồi quyền, shared/private cache có thể còn trả nội dung không?
- Nếu tài liệu cực kỳ nhạy cảm, có cần `no-store` hoặc kiểm tra quyền lại không?

**Một cache hit không được biến cơ chế cấp quyền có thời hạn thành quyền vĩnh viễn.**

### 13.5. Xóa dữ liệu và yêu cầu riêng tư

Khi có yêu cầu xóa dữ liệu cá nhân hoặc một chính sách retention, cần nghĩ tới:

- Dữ liệu nguồn và backup.
- Redis/in-process caches.
- CDN và browser/device caches.
- Search index, derived views.
- Log và hệ thống giám sát.

TTL ở một cache không tự thực thi mọi nghĩa vụ lưu trữ/xóa dữ liệu của tổ chức. Với dữ liệu nhạy cảm hoặc yêu cầu xóa khẩn cấp, phải thiết kế **quy trình purge và chứng cứ thực thi theo từng lớp** phù hợp với chính sách, không hứa “xóa ngay mọi nơi” khi không có khả năng thực hiện.

## 14. Cache stampede, hot keys và tải đột biến khi hết hạn

### 14.1. Thundering herd khi hàng nghìn request cùng miss

Một sản phẩm bán chạy có 20.000 client cùng truy cập mỗi giây. Nếu cache key hết TTL đúng lúc và 1.000 request cùng thấy miss, cả 1.000 có thể đồng loạt truy vấn database, gây tải đột biến.

```mermaid
flowchart TD
    A["1.000 request cùng key"] --> B["Cache entry vừa hết hạn"]
    B --> C["1.000 cache misses"]
    C --> D["1.000 truy vấn origin"]
    D --> E["Connection pool/DB quá tải"]
```

Đây là **cache stampede** (còn gọi thundering herd). TTL ngắn có thể làm stampede xảy ra thường xuyên hơn khi nhiều key nóng cùng hết hạn.

### 14.2. Request coalescing/singleflight

Một cơ chế có thể cho **một tác vụ nạp cache cho mỗi key**:

```text
if cache miss:
    if another loader for key already running:
        waitWithinDeadlineForItsResult()
    else:
        becomeLoaderForKey()
        loadFromAuthoritativeSource()
        storeIfStillValid()
        releaseWaiters()
```

Một singleflight trong **một process** không tự điều phối các process khác. Nếu mỗi instance cùng có một loader, toàn cluster vẫn có nhiều truy vấn. Có thể cân nhắc distributed locking/coalescing với lease và fencing khi thật sự cần; thiết kế lỗi khóa, timeout và crash phải được xác minh.

### 14.3. TTL jitter

Nếu 10.000 key được nạp cùng một đợt, đặt tất cả TTL đúng 300 giây có thể làm chúng hết hạn cùng lúc. Một chiến lược là thêm **jitter có giới hạn**:

```text
baseTTL = 300 seconds
jitter = random value in [-30, +30] seconds
effectiveTTL = baseTTL + jitter
```

Đây là **ví dụ mô hình** để dàn trải misses; không phải giá trị mặc định. Nếu business freshness yêu cầu **không được cũ quá 300 giây**, jitter **dương** lên 330 giây sẽ vi phạm, trừ khi cơ chế invalidation/revalidation khác bảo đảm. Khi đó có thể chọn khoảng `[270, 300]` hoặc tách storage TTL khỏi business freshness.

### 14.4. Refresh ahead

Với những key rất nóng, hệ thống có thể nạp mới **trước khi hết hạn** để giảm miss. Nhưng:

- Nạp trước cũng phải kiểm tra quyền và nguồn.
- Refresh không được đặt lại `asOf` giả nếu origin vẫn trả snapshot cũ.
- Nếu đã có write/invalidation trong khi refresh, cần version/generation để tránh nạp bản stale.
- Refresh chạy nền có thể tiêu thụ tải đáng kể; phải có concurrency budget.

### 14.5. Circuit breaker không tự làm dữ liệu stale đủ an toàn

Khi origin bị sự cố, hệ thống có thể cân nhắc `stale-if-error` cho nội dung **được phép**. Tuy nhiên, circuit breaker chỉ làm giảm lời gọi origin; nó **không xác nhận** dữ liệu cache còn đúng quyền, đúng giá hay đủ mới cho quyết định.

Nếu request yêu cầu dữ liệu bắt buộc mới, trả `503` có thể đúng hơn việc phục vụ stale. Hành vi cache trong chế độ sự cố phải được thể hiện trong **hợp đồng API** và kiểm tra mức stale thực tế.

## 15. Negative caching: lưu “không tồn tại” cũng cần chính sách

### 15.1. Vì sao có cache cho kết quả âm?

Một API có thể nhận nhiều lần:

```http
GET /v1/public/products/SKU-NOT-FOUND HTTP/1.1
Host: api.example.test
```

Nếu sản phẩm thật sự không tồn tại, mỗi lần truy vấn database để trả `404` có thể tốn công. **Negative caching** là lưu kết quả “không tìm thấy” trong phạm vi/phương thức được phép.

Nhưng có hai tình huống khác nhau:

1. Nguồn được truy vấn thành công và xác nhận **không có sản phẩm**.
2. Database không truy cập được nên **không xác định được sản phẩm có tồn tại không**.

Trường hợp 2 **không được** ghi cache thành “not found”. Nếu API trả `404` giả trong thời gian sự cố, client có thể tin sản phẩm đã bị xóa.

### 15.2. Negative TTL nên được đánh giá riêng

Giả sử product mới có thể được tạo ngay sau một `404` cũ. Cache `404` quá lâu có thể khiến product mới **vẫn như chưa tồn tại**. Có thể đặt negative TTL ngắn hơn positive TTL hoặc invalidation khi product được tạo. Quy tắc cụ thể dựa vào cách tạo tài nguyên và kỳ vọng của client.

HTTP caching còn có khả năng **heuristic caching** cho một số status, trong đó `404` có thể được cache theo quy tắc phù hợp. Nếu muốn kiểm soát chặt, API nên công bố `Cache-Control` rõ cho response quan trọng, không giả định mọi 404 tự động không cache.

### 15.3. `403`, `404` che giấu tài nguyên và cache scope

Một API có thể dùng `404` để tránh tiết lộ sự tồn tại của tài nguyên mà caller không có quyền đọc. Nếu cache dùng chung kết quả “not found” này theo URI, một user có quyền có thể nhận sai `404` của người không có quyền. Ngược lại, một cached `200` từ user có quyền có thể bị trả cho người khác nếu key/authorization sai.

Vì vậy, **negative caching cũng cần tenant/principal/authorization scope** nếu kết quả phụ thuộc quyền. Nếu không bảo đảm được, chọn `no-store` hoặc không dùng shared negative cache.

### 15.4. Có nên cache lỗi 500/503?

Thông thường không nên “bộ nhớ đệm hóa” một lỗi tạm thời thành kết quả nghiệp vụ âm hoặc trả cùng lỗi vô hạn. Một số tầng có thể chủ ý cache một số error response theo policy, nhưng điều đó phải có **giới hạn ngắn, trạng thái rõ và bảo đảm không che phục hồi**.

Nếu origin vừa hồi phục mà một CDN tiếp tục trả 503 đã cache quá lâu, người dùng vẫn thấy lỗi. Chính sách lỗi và freshness phải là một phần của thiết kế; không dùng một rule “cache mọi response 5 phút” cho cả dữ liệu thành công và lỗi bất kỳ.

## 16. Đo hiệu năng và độ mới: hit ratio cao chưa chắc API tốt

### 16.1. Các chỉ số cốt lõi

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| Cache hit/miss ratio theo route/key class | Có giảm tải nguồn thật không? |
| Cache fill latency | Một lần miss tốn bao lâu, có spike không? |
| p50/p95/p99 response latency | Người dùng chờ bao lâu, đặc biệt ở đuôi phân phối? |
| Origin QPS và CPU/connection usage | Cache có giúp bảo vệ backend hay chỉ dồn tải theo đợt? |
| HTTP `Age` và business `now - asOf` | Response có mới đúng cam kết không? |
| Cache invalidation lag | Từ DB commit tới khi các tầng ngừng phục vụ bản cũ mất bao lâu? |
| Stale response rate | Bao nhiêu request dùng stale theo chính sách? |
| Read-your-writes violation rate | Có thấy giá trị cũ ngay sau ghi thành công không? |
| Stale fill/version regression count | Có cache entry bị nạp lại từ phiên bản cũ không? |
| Invalidation errors/retries | Xóa/purge thất bại hoặc event bị trễ bao nhiêu? |
| Request coalescing / stampede rate | Bao nhiêu origin load trùng được ngăn? |
| Business correction rate | Có giao dịch cần điều chỉnh vì giá/tồn kho sai không? |
| Cache eviction/memory pressure | Hiệu ứng của bộ nhớ và chiến lược eviction |
| Unauthorized cache exposure tests | Có thể lấy dữ liệu sai tenant/principal qua cache không? |

**Tỷ lệ cache hit 99%** nghe có vẻ tốt, nhưng nếu 1% quan trọng là các quyết định thanh toán nhận giá sai, hệ thống vẫn có vấn đề nghiêm trọng. Ngược lại, một API tài chính đọc authoritative nhiều hơn có thể có hit ratio thấp nhưng đúng hợp đồng.

### 16.2. Một số phép tính hữu ích

Với \(H\) là cache hit ratio, \(L_{\text{hit}}\) là latency cache hit và \(L_{\text{miss}}\) là latency khi miss (gồm truy vấn và các bước khác), độ trễ trung bình có thể được ước lượng đơn giản:

\[
E[L] = H L_{\text{hit}} + (1-H)L_{\text{miss}}
\]

Ví dụ `H = 0,9`, `L_hit = 5 ms`, `L_miss = 100 ms`:

\[
E[L] = 0.9\times5 + 0.1\times100 = 14.5\ \mathrm{ms}
\]

Đây là mô hình trung bình đơn giản, **không đủ để dự đoán p95/p99**. Nó cũng không đưa chi phí consistency, invalidation, đọc stale hoặc tải miss đồng thời vào công thức.

### 16.3. Đừng tạo high-cardinality metrics

Không gắn toàn bộ `productId`, URL chứa token, idempotency key, email, số điện thoại hoặc cache key chứa principal làm label metric tùy ý. Dùng những nhóm có tập giá trị hữu hạn như:

```text
route = "/v1/public/products/{id}"
cache_layer = "edge" | "redis" | "inprocess"
result = "hit" | "miss" | "stale" | "revalidated"
invalidation_reason = "product_updated" | "ttl" | "manual_purge"
```

Nếu cần điều tra một resource cụ thể, dùng logs/traces với quyền truy cập và retention phù hợp, không tạo một time series riêng cho mọi ID.

## 17. Hợp đồng API phải công bố điều gì về cache?

### 17.1. Những lựa chọn consumer cần biết

| Thành phần contract | Câu hỏi của consumer | Một lựa chọn minh họa |
| --- | --- | --- |
| Cacheability | Response có thể được cache công khai hay riêng tư? | `public` cho catalog; `private, no-store` cho order |
| Freshness | Dữ liệu được phép cũ bao lâu? | Trang catalog có thể trễ cập nhật tới một giới hạn công bố |
| Revalidation | Làm sao kiểm tra bản còn mới mà không tải lại toàn bộ? | `ETag`, `If-None-Match`, `304` |
| Business `asOf` | Giá trị từ hệ nguồn được quan sát vào thời điểm nào? | `asOf` riêng cho shipping estimate |
| Stale on failure | API có trả bản stale khi origin lỗi không? | Chỉ ở endpoint tham khảo có cho phép |
| Invalidation | Khi product được sửa, key/list nào được làm mới? | Event + cache tag purge + TTL backup |
| Read-your-writes | Sau khi PUT thành công, GET có thấy phiên bản mới không? | Đọc authoritative hoặc version barrier |
| Negative results | `404` có được cache không? | Theo header riêng, TTL ngắn và scope đúng |
| Authorization | Cache có phụ thuộc principal/tenant/role không? | Dữ liệu cá nhân không shared cache |
| Error semantics | Cache miss hay origin down khác “không tìm thấy” thế nào? | `503` vs `404` hoặc trạng thái `UNAVAILABLE` |
| Retry/fallback | Lúc lỗi có được dùng stale đến đâu? | `stale-if-error` chỉ với dữ liệu đủ điều kiện |
| Thay đổi policy | Tăng TTL/thay invalidation có là thay đổi hành vi không? | Đánh giá compatibility trước khi rollout |

### 17.2. HTTP status và cache semantics cần tách biệt

| Tình huống | Response ví dụ | Điều người gọi hiểu |
| --- | --- | --- |
| GET nguồn thành công với dữ liệu mới | `200` + body, ETag | Có representation để lưu theo policy |
| GET có điều kiện, representation chưa đổi | `304` + metadata liên quan | Có thể tái sử dụng body cache hợp lệ |
| Tài nguyên thật sự không tồn tại | `404` theo contract | Không tự suy rằng server lỗi |
| Origin không khả dụng, không có fallback hợp lệ | `503` | Không thể xác nhận dữ liệu lúc này |
| Quyền không hợp lệ | `401`/`403`/`404` theo policy | Không lấy cache làm đường vượt quyền |
| PUT với `If-Match` cũ | `412` | Không ghi lên snapshot đã đổi |
| GET stale được phép phục vụ ở lớp HTTP | `200` từ cache (khi được cho phép) | Có thể nhận bản cũ trong phạm vi đã công bố |

**`304 Not Modified` không phải lời khẳng định “chưa có ai sửa database” cho mọi dữ liệu hệ thống**; nó liên quan tới selected representation và điều kiện của request. **`412` cho cập nhật cũ** không phải lỗi cache miss.

### 17.3. Thay đổi TTL cũng là thay đổi hành vi

Giả sử client đang quen phản ánh catalog mới trong khoảng 30 giây. Provider đổi `max-age` từ 30 giây lên 15 phút mà không thông báo. Mặc dù **schema JSON không đổi**, sự thay đổi **độ mới có thể nhìn thấy** có thể phá quy trình nghiệp vụ của đối tác.

Tương tự, đổi từ “không trả stale khi lỗi” sang “stale-if-error 1 giờ” làm khác ý nghĩa response. Với dữ liệu quan trọng, cần xem đó là **thay đổi hợp đồng về độ tin cậy/consistency**, có tài liệu, thử nghiệm client và lộ trình rollout khi cần.

## 18. Ví dụ thiết kế xuyên suốt: sửa giá một sản phẩm đang được nhiều người xem

### 18.1. Yêu cầu nghiệp vụ

Giả sử nền tảng có:

- `GET /v1/public/products/SKU-5831`: hiển thị catalog công khai, được phép có độ trễ cập nhật nhất định.
- `GET /v1/public/products?category=shoes`: kết quả collection có lọc/sắp xếp.
- `PUT /v1/admin/products/SKU-5831`: quản trị viên thay đổi giá sau khi xác thực/phân quyền.
- `POST /v1/orders`: đặt mua; giá phải được **tính và xác nhận trên nguồn nghiệp vụ đáng tin tại điểm tạo đơn**.

Đội sản phẩm chọn chính sách minh họa:

| Đối tượng | Policy đề xuất để thảo luận |
| --- | --- |
| Detail catalog công khai | Freshness HTTP ngắn, ETag, invalidation khi update |
| Category list | TTL vừa phải, tag purge/collection version, ETag nếu có |
| Order riêng của khách | Không shared-cache; bảo vệ quyền và field-level projection |
| Checkout / giá chốt | Đọc nguồn có thẩm quyền và kiểm tra version/giá trong transaction |
| Dự kiến giao hàng | Nếu được phép cache, trả `asOf` và availability theo contract |

Các giá trị TTL dưới đây chỉ là **ví dụ thiết kế**, không phải cấu hình khuyến nghị mặc định.

### 18.2. Dòng thời gian một thay đổi giá

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin
    participant P as Products API
    participant D as Database
    participant O as Outbox/Event bus
    participant R as Redis/App Cache
    participant E as CDN
    participant C as Customer
    A->>P: PUT product price=150000, If-Match v12
    P->>D: Transaction: update price, v13 + outbox event
    D-->>P: COMMIT thành công
    P-->>A: 200 OK, ETag v13
    O->>O: Giao event product.updated v13
    O->>R: Invalidate/version cache liên quan
    O->>E: Purge tag product-SKU-5831 (nếu hỗ trợ)
    C->>E: GET detail catalog
    alt Edge đã có bản v13
        E-->>C: 200 body v13 theo cache policy
    else Edge chưa invalidate hoặc hết fresh
        E->>P: Revalidate/fetch theo contract
        P-->>E: v13 nếu nguồn được đọc đúng
        E-->>C: 200 body v13
    end
```

**Một điều cần ghi rõ:** event/purge là bất đồng bộ, nên có thể tồn tại khoảng client vẫn nhận `v12`. Nếu hệ thống **không có cơ chế đồng bộ mạnh**, không được hứa ngay khi admin nhận `200` thì mọi CDN edge/thiết bị đã nhận `v13`.

### 18.3. Đường checkout phải có bảo đảm khác đường catalog

Client có thể xem giá cũ `120000` rồi nhấn mua. Server không được dùng **giá từ body client** làm giá chốt mà không xác minh. Một API có thể:

1. Nhận `productId` và số lượng, không tin giá client gửi.
2. Trong transaction hoặc cơ chế nhất quán phù hợp, xác minh giá/quy tắc phiên bản còn hiệu lực và quyền mua.
3. Nếu giá đã thay đổi so với quote/phiên bản đã xác nhận cho khách, trả lỗi xung đột hoặc luồng yêu cầu xác nhận lại theo contract.
4. Chỉ tạo order/payment sau khi các điều kiện về giá, tồn kho và idempotency được bảo vệ tại điểm ghi.

Ví dụ response từ chối chốt theo giá cũ:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/price-changed",
  "title": "Product price changed",
  "status": 409,
  "code": "PRICE_CHANGED",
  "detail": "Giá hiện tại khác giá mà bạn đang xác nhận.",
  "productId": "SKU-5831"
}
```

Đây là **hợp đồng minh họa**; API khác có thể trả mã nghiệp vụ hoặc bắt đầu một luồng báo giá đã ký/giữ giá theo điều kiện. Điểm cốt lõi là **cache hiển thị không thay quyền quyết định của nguồn giá chốt**.

### 18.4. Vì sao cần kiểm tra tất cả cache layer?

Khi admin báo “đã sửa rồi nhưng khách vẫn thấy giá cũ”, hệ thống cần một phương pháp điều tra:

1. Kiểm tra database/nguồn authoritative đang là `v13`.
2. Kiểm tra outbox event `v13` đã được phát hay chưa.
3. Kiểm tra consumer invalidation đã xử lý, bao gồm retry và thứ tự.
4. Kiểm tra Redis/in-process caches: còn bản `v12` không, key/generation nào?
5. Kiểm tra CDN: edge nào còn response `v12`, `Age`/ETag/TTL có phù hợp?
6. Kiểm tra browser: response được dùng từ HTTP cache hay state local UI?
7. Kiểm tra API checkout: **giá chốt** thực hiện bằng giá nguồn hiện hành không?

Không nên xóa toàn bộ cache tùy tiện trước khi biết nguyên nhân: một purge toàn diện có thể làm tăng đột biến origin QPS và che đi race vốn sẽ tái xuất hiện.

## 19. Ma trận kiểm thử TTL, invalidation và consistency

Để kiểm tra thật, có thể dùng **test clock có thể điều khiển**, môi trường với nhiều backend instance, Redis/CDN test gateway, database replica giả lập chậm và công cụ fault injection. Test phải xác minh **body, version, quyền và tác dụng nghiệp vụ**, không chỉ status `200`.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | GET catalog khi cache chưa có key | Nạp từ nguồn đúng, tạo entry với TTL hợp lệ |
| T02 | GET lại khi còn fresh | Trả bản hợp lệ theo cache policy, không truy vấn nguồn không cần thiết |
| T03 | Hết TTL, nguồn đã đổi | Đọc/revalidate và trả version mới theo contract |
| T04 | Cache key tồn tại nhưng vượt business freshness limit | Không dùng làm giá trị hiện hành |
| T05 | Copy entry cũ sang cache mới | `asOf` không bị làm mới giả |
| T06 | HTTP `Age` tăng khi qua shared cache | Tuổi HTTP được tính/hiển thị đúng theo tầng hỗ trợ |
| T07 | `max-age=60`, `s-maxage=300` | Browser/shared cache dùng freshness khác theo semantics |
| T08 | `Cache-Control: private` trên response user | Shared cache không lưu theo chính sách |
| T09 | `Cache-Control: no-store` | Cache tuân yêu cầu không lưu request/response |
| T10 | `Cache-Control: no-cache` | Cache có thể lưu nhưng revalidate trước reuse |
| T11 | `If-None-Match` với ETag vẫn khớp | `304`, cache dùng lại body hợp lệ |
| T12 | `If-None-Match` với ETag đã cũ | `200` body/ETag mới |
| T13 | Weak ETag dùng trong GET revalidation | Áp dụng weak comparison đúng ngữ nghĩa |
| T14 | Weak ETag dùng với `If-Match` để cập nhật | Không coi như strong match |
| T15 | `Last-Modified` độ phân giải giây, hai ghi nhanh | Không nhận nhầm validator yếu thành bảo đảm chống lost update |
| T16 | Body theo `Accept-Language` khác nhau | HTTP cache tách variant theo `Vary` phù hợp |
| T17 | Product cập nhật, detail Redis còn cache | Key/namespace được vô hiệu hóa theo policy |
| T18 | Product đổi category hoặc giá | Cache danh sách/filter/sort liên quan được invalidated |
| T19 | Product được tạo ngay sau negative cache `404` | Negative entry được invalidated/hết TTL đúng hạn |
| T20 | DB lỗi sau khi cache miss | Không ghi cache `404` giả |
| T21 | 503 tạm thời từ origin | Không dùng lỗi như “không có dữ liệu” hoặc cache vô hạn |
| T22 | Writer xóa key **trước commit** và reader nạp giá cũ | Test phát hiện race hoặc cơ chế bảo vệ hoạt động |
| T23 | Writer commit rồi delete, reader cũ set sau delete | Version/generation chống stale resurrection hoặc contract ghi nhận cửa sổ |
| T24 | Event v14 tới trước event v13 | Cache không bị rollback giá trị v13 bởi event cũ |
| T25 | Outbox event thất bại rồi retry | Invalidation cuối cùng được thực hiện, không mất sự kiện |
| T26 | Purge CDN thành công nhưng browser vẫn có bản cũ | Hợp đồng freshness theo từng tầng được kiểm chứng |
| T27 | Admin PUT xong, GET ngay | Đạt read-your-writes nếu đã cam kết |
| T28 | Client đọc replica v13 sau khi đã thấy v14 | Không vi phạm monotonic reads nếu contract cam kết |
| T29 | Checkout sau khi giá đổi nhưng catalog stale | Giá chốt/quyết định theo nguồn có thẩm quyền |
| T30 | Hai reservation đồng thời đọc cùng stock cache | Không bán vượt tồn, điều kiện tại điểm ghi atomic |
| T31 | Retry reservation sau timeout | Idempotency bảo vệ không giữ/trừ hai lần |
| T32 | Client tenant B GET URL của tenant A | Không nhận dữ liệu A từ cache/shared edge |
| T33 | Caller mất quyền trong lúc dữ liệu vẫn fresh ở cache | Cache không bypass quyền bị thu hồi theo policy |
| T34 | Cache key bỏ `currency` | Contract test phát hiện trả nhầm đơn vị tiền |
| T35 | CDN bỏ query parameter ảnh hưởng body | Test phát hiện cache key poisoning/collision |
| T36 | 1.000 request cùng miss một hot key | Coalescing/limits ngăn origin stampede vượt ngưỡng |
| T37 | Refresh-ahead chậm, writer cập nhật trong khi refresh | Không nạp snapshot cũ đè snapshot mới |
| T38 | TTL jitter có phần dương | Không vượt freshness bound nghiệp vụ nếu đã cam kết |
| T39 | Origin lỗi và stale-if-error được phép | Cache chỉ dùng stale trong window/route hợp lệ |
| T40 | Origin lỗi với dữ liệu auth/payment bắt buộc | Không fallback stale trái quyền và nghiệp vụ |
| T41 | Một CDN edge chưa nhận purge | Độ trễ invalidation được đo, không hứa tức thì sai |
| T42 | Cache hit cao nhưng response stale lâu | Cảnh báo freshness hoạt động độc lập hit ratio |
| T43 | API nâng TTL từ 30s lên 15 phút | Kiểm thử tương thích/contract freshness với consumer |
| T44 | URL asset version mới được phát hành | Bản immutable cũ không thay byte; trang tham chiếu mới được làm mới |

### 19.1. Kịch bản Gherkin

```gherkin
Feature: Độ mới dữ liệu và vô hiệu hóa cache của Products API

  Scenario: Product đổi giá trước khi TTL hết
    Given sản phẩm SKU-5831 có giá 120000 và version v12 trong cache
    And quản trị viên được phép cập nhật sản phẩm
    When quản trị viên ghi giá 150000 thành công, thành version v13
    And cơ chế invalidation theo hợp đồng xử lý thay đổi
    Then GET mới không tiếp tục dùng cache v12 ngoài cửa sổ cho phép
    And giá chốt thanh toán không được suy từ bản catalog v12

  Scenario: Reader cũ ghi cache sau lệnh invalidation
    Given reader A miss cache rồi đọc snapshot v12
    And writer B commit snapshot v13 và invalidate cache
    When reader A cố ghi snapshot v12 vào cache sau đó
    Then cơ chế version hoặc generation không cho v12 trở thành giá trị mới
    And cache không quảng bá snapshot v12 là phiên bản mới nhất sau khi đã biết v13

  Scenario: Negative cache không biến sự cố thành không tồn tại
    Given cache không có entry cho SKU-5831
    And database tạm thời không khả dụng
    When client GET sản phẩm SKU-5831
    Then API không ghi một kết quả 404 như thể sản phẩm không tồn tại
    And response diễn đạt đúng lỗi nguồn theo hợp đồng

  Scenario: Dữ liệu riêng không bị trộn qua shared cache
    Given TENANT-A có đơn ORD-5831 chứa thông tin người nhận
    And TENANT-B không có quyền đọc đơn đó
    When tenant B gọi cùng một URI qua edge cache
    Then cache không trả representation riêng của TENANT-A
    And authorization không bị bỏ qua chỉ vì cache hit

  Scenario: 1000 client cùng truy vấn hot key khi hết hạn
    Given product hot key vừa hết TTL
    When nhiều client đồng thời truy vấn key đó
    Then số truy vấn backend được giới hạn theo coalescing và capacity policy
    And request không xếp hàng vô hạn khi origin chậm
```

### 19.2. Những hậu điều kiện cần đo

Sau mỗi test, không chỉ hỏi “API trả đúng HTTP status chưa?”, mà còn:

1. **Giá trị/phiên bản hiện tại** tại nguồn có thẩm quyền là gì?
2. Cache mỗi tầng đang giữ **bản nào**, age và key scope ra sao?
3. Đã có **event invalidate nào** phát và tiêu thụ, có lần nào thất bại/retry?
4. Client vừa ghi có thấy lại **chính phiên bản đã ghi** theo cam kết không?
5. Có rò rỉ field/đối tượng giữa **tenant hoặc principal** không?
6. Có giao dịch/giữ hàng nào thực hiện dựa trên **quyết định từ dữ liệu cache cũ** không?
7. Khi lỗi origin, cache có phục vụ stale **đúng cửa sổ và đúng use case** không?
8. Độ trễ, hit ratio, DB load và số lời gọi đồng thời có nằm trong ngân sách không?

## 20. Bài tập thực hành: chọn TTL và invalidation cho ba loại API

Một đội xây nền tảng tích hợp giao vận với ba endpoint:

```http
GET /v1/public/shipping-services HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

```http
POST /v1/shipment-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"shipmentId":"SHP-9027","slotId":"SLOT-17"}
```

Giả định nhu cầu nghiệp vụ:

- Danh sách **dịch vụ giao hàng công khai** chỉ đổi vài lần mỗi ngày. Có thể phục vụ cache trong một khoảng đã công bố.
- **Trạng thái shipment** được cập nhật bằng webhook và đôi khi từ worker đối soát. Một số client chỉ hiển thị, một số dùng trạng thái để quyết định bước tiếp theo.
- **Giữ slot giao hàng** phải tránh đặt trùng hoặc vượt số chỗ; dữ liệu slot trong cache có thể phục vụ UI nhưng không đủ để chốt reservation.

**Câu hỏi:**

1. Endpoint nào phù hợp với `Cache-Control: public`, endpoint nào cần `private/no-store` hoặc scope nghiêm ngặt? Vì sao?
2. Nếu danh sách dịch vụ được cache 10 phút, khi admin gỡ dịch vụ `EXPRESS` phải invalidation những tầng nào?
3. Nếu CDN purge trả thành công nhưng browser vẫn giữ bản cũ, contract cần giải thích điều gì?
4. Khi shipment chuyển từ `IN_TRANSIT` sang `DELIVERED`, làm sao cập nhật cache detail và collection “đơn đang giao”?
5. Nếu worker nhận event version v17 sau v18, vì sao “event đến sau là mới hơn” không đúng?
6. Nếu status query đọc từ replica trễ, ETag có tự bảo đảm nhìn thấy trạng thái mới nhất từ primary không?
7. Trong bước giữ slot, vì sao một cached `availableSlots=1` không đủ để xác nhận reservation?
8. Nếu một request reservation timeout rồi client thử lại, cần cơ chế nào ngoài cache và atomic decrement?
9. Khi một cache entry được tạo lúc 09:02 từ dữ liệu quan sát lúc 09:00, `asOf` nên ghi mốc nào?
10. Với request `GET /shipments/{id}` của tenant B nhưng cùng URI với tenant A, nguy cơ gì khi key chỉ có shipment ID?
11. Khi Shipping API lỗi, lúc nào có thể phục vụ status `STALE`, lúc nào phải trả lỗi thay vì làm giả trạng thái?
12. Nếu 500 key cùng hết hạn lúc một giờ cố định, làm sao tránh dồn 500 lần load vào database?
13. Nếu một response `404` được cache 5 phút nhưng shipment được tạo sau 30 giây, cần policy gì?
14. Thay `max-age` từ 30 giây sang 30 phút có thể là breaking behavioral change đối với consumer nào?
15. Khi muốn tăng cache hit ratio, vì sao vẫn phải đo tỷ lệ **freshness violations và quyết định nghiệp vụ sai**?

### 20.1. Gợi ý trả lời

**Câu 1–3:** Danh sách dịch vụ công khai phù hợp shared caching nếu không chứa dữ liệu riêng. Shipment riêng phải kiểm tra tenant/role/field và chính sách cache thích hợp. Cần phân biệt invalidation ở Redis/in-process, CDN và browser; purge ở CDN không tự xóa mọi thiết bị.

**Câu 4–6:** Event + outbox/consumers có version hỗ trợ vô hiệu hóa detail và derived collections, xử lý trễ/trùng/sai thứ tự. ETag là validator của representation được chọn; nếu origin đọc replica cũ, revalidation cũng có thể xác nhận **bản cũ của replica**, không thay cam kết đọc authoritative.

**Câu 7–9:** Reservation cần kiểm tra điều kiện tại nguồn có thẩm quyền với transaction/atomic update và idempotency cho retry. `asOf` phản ánh lúc dữ liệu được **quan sát/xác minh**, không phải lúc key cache được nạp.

**Câu 10–12:** Cache phải đúng phạm vi quyền và dữ liệu; fallback stale chỉ hợp lệ theo use case/freshness contract. Coalescing, giới hạn concurrency, refresh ahead và TTL jitter phù hợp giúp giảm stampede.

**Câu 13–15:** Negative cache cần TTL/invalidation khi tạo tài nguyên. Tăng TTL có thể ảnh hưởng mức độ mới consumer đang dựa vào. Cần đo correctness và freshness bên cạnh hit ratio/latency.

## 21. Những ngộ nhận dễ dẫn tới lỗi

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Cache còn TTL thì chắc chắn là dữ liệu hiện tại.” | TTL là policy, nguồn có thể đổi sớm hơn |
| “Hết TTL thì dữ liệu chắc chắn bị xóa vật lý ngay.” | Hết freshness/expiration và xóa vật lý không luôn cùng thời điểm |
| “CDN purge thành công nghĩa mọi browser hết bản cũ.” | Mỗi tầng cache có chính sách và ranh giới riêng |
| “Xóa key Redis sau commit luôn loại bỏ mọi race.” | Reader cũ có thể set lại snapshot stale sau delete |
| “Chỉ cần một key detail; list tự cập nhật theo.” | Derived views/filter/sort cần invalidation riêng |
| “ETag cho GET chứng minh database không đổi mọi trường.” | ETag là validator của selected representation |
| “Weak ETag đủ cho If-Match chống lost update.” | If-Match dùng strong comparison |
| “`304` là một bản dữ liệu JSON mới.” | 304 dùng để revalidate, body cached phù hợp được tái sử dụng |
| “`no-cache` đồng nghĩa cấm lưu response.” | Có thể lưu nhưng phải revalidate trước reuse |
| “`private` nghĩa là không cần auth.” | Vẫn phải xác thực/phân quyền trước khi phục vụ |
| “Cache hit ratio cao chứng minh dữ liệu đúng.” | Phải đo freshness, quyền và consistency |
| “Cache tồn kho mới lấy cách đây 1 giây đủ để trừ hàng.” | Quyết định giao dịch cần ràng buộc tại điểm ghi |
| “HTTP Age bằng tuổi quan sát nghiệp vụ.” | Age là metadata tuổi response; nguồn nội dung có thể cũ từ trước |
| “Stale-if-error cho phép dùng dữ liệu cũ vô hạn.” | Có giới hạn theo policy và loại use case |
| “Một 404 chắc chắn có nghĩa tài nguyên không tồn tại.” | Có thể bị tạo giả do sự cố hoặc policy che quyền; negative cache phải đúng phạm vi |
| “Tăng s-maxage không ảnh hưởng consumer.” | Tăng thời gian một shared cache có thể trả bản cũ |
| “Chỉ refresh key khi có miss, không thể gặp race.” | Refresh/write/invalidation có thể chồng lấn |
| “Cache public nội dung theo token Authorization là an toàn.” | Cần xét HTTP caching rules, dữ liệu cá nhân và tenant isolation |

## 22. Checklist thiết kế freshness, TTL và invalidation

1. **Phân loại dữ liệu:** mô tả tĩnh, danh mục, giá hiển thị, giá chốt, trạng thái đơn, tồn kho và quyền có mức freshness khác nhau.
2. **Nêu nguồn có thẩm quyền:** khi hai bản sao khác nhau, nơi nào được quyền quyết định?
3. **Xác định tiêu chí độ mới theo use case:** không chọn một TTL chung chỉ vì dễ cấu hình.
4. **Tách storage TTL, HTTP freshness và business freshness:** chúng không có nghĩa giống nhau.
5. **Vẽ các tầng cache:** browser, CDN, gateway, in-process, distributed cache và replica.
6. **Thiết kế cache key đủ chiều:** resource, filter, sort, currency, locale, version, tenant, principal/field scope nếu cần.
7. **Chọn `Cache-Control` chính xác:** `max-age`, `s-maxage`, `private`, `no-cache`, `no-store`, `must-revalidate` và stale extensions khi phù hợp.
8. **Cung cấp validator đúng:** ETag/`If-None-Match`/`304` cho revalidation; không nhầm `If-Match` cho conditional write.
9. **Công bố `asOf` khi cần:** client biết thời điểm quan sát nghiệp vụ, không lấy thời gian copy cache làm freshness giả.
10. **Chọn invalidation khi ghi:** xóa key, event, tag purge, versioned key hay cập nhật cache; có đường xử lý khi lỗi.
11. **Liệt kê derived views:** detail, list, search, sort, pagination và bản tổng hợp có thể phụ thuộc cùng nguồn.
12. **Kiểm tra race:** delete trước commit, set stale sau delete, out-of-order event và refresh cạnh tranh.
13. **Bảo vệ điểm quyết định:** payment, reservation, quyền nhạy cảm không tự dựa vào dữ liệu cache tham khảo.
14. **Thiết kế consistency contract:** eventual, read-your-writes, monotonic hoặc mạnh hơn theo nhu cầu.
15. **Kiểm soát stale fallback:** `stale-while-revalidate`/`stale-if-error` chỉ ở route và cửa sổ hợp lệ.
16. **Bảo vệ privacy:** không trộn tenant/role; thu hồi quyền và data deletion phải xét caches.
17. **Có negative caching policy:** phân biệt thật sự không có với lỗi nguồn; TTL và invalidation khi tạo mới.
18. **Giảm stampede:** request coalescing, TTL jitter, bounded concurrency, refresh ahead và admission control.
19. **Đo cả chất lượng và chi phí:** hit ratio, p95/p99, invalidation lag, stale age, security violation và business correctness.
20. **Kiểm thử failure injection:** outage origin, purge chậm, cache set race, nhiều instance, replica lag và hot key.
21. **Quản lý thay đổi contract:** tăng TTL, thêm stale fallback hoặc đổi policy cache phải được đánh giá tương thích.
22. **Có quy trình vận hành:** dashboards, alert khi lag, manual purge có giới hạn và reconciliation cho trường hợp invalidation thất bại.

## 23. Tổng kết

**Độ mới dữ liệu** không chỉ là tuổi của một object trong Redis hay CDN; nó là câu hỏi **giá trị có đủ mới, đúng nguồn, đúng quyền và đủ nhất quán cho quyết định của consumer hay không**. **TTL** giúp giảm tải và xác định khi nào bản cache cần hết hạn hoặc revalidate, nhưng không tự bảo đảm dữ liệu chưa thay đổi. **Vô hiệu hóa cache** giúp phản ánh thay đổi nguồn nhanh hơn, song cần tính đến nhiều tầng cache, các derived views và những race condition quanh transaction, event hoặc thao tác nạp lại.

Một API đáng tin cậy cần kết hợp **Cache-Control và conditional requests theo HTTP**, **version/invalidation đúng theo nguồn**, **phân quyền/cache key đúng phạm vi**, và **chiến lược consistency phù hợp use case**. Với dữ liệu tham khảo, có thể chấp nhận stale trong giới hạn được công bố; với thanh toán, giữ hàng hoặc quyết định quyền, phải kiểm tra điều kiện trên dữ liệu có thẩm quyền tại điểm thực thi.

Khi freshness, TTL và invalidation được thiết kế như **một phần của hợp đồng API**, hệ thống tích hợp có thể đạt độ trễ thấp và giảm chi phí tài nguyên **mà không đánh đổi sự thật dữ liệu, quyền riêng tư hay khả năng đưa ra quyết định đúng của các bên**.



