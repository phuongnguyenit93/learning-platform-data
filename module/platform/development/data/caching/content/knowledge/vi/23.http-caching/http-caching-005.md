# Vai trò max-age, s-maxage, Age và Expires

## 1. Bốn header quyết định một response HTTP còn đủ tươi hay không

Trong **DATA_CACHING**, ta học cách thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, trong khi vẫn kiểm soát tính đúng đắn, độ mới, dung lượng và hiệu quả vận hành. Với Caffeine hay Redis, TTL thường được cấu hình trực tiếp trên entry. Nhưng ở tầng **HTTP**, response có thể đi qua **trình duyệt → CDN → reverse proxy → ứng dụng Spring Boot**, và mỗi cache cần biết **response còn *fresh* hay đã *stale*** trước khi quyết định phục vụ lại.

Bốn thành phần trung tâm của bài **Cache HTTP** là:

- **`Cache-Control: max-age=N`**: thời gian tươi tối đa của response tính bằng **giây**; áp dụng cho private và shared caches trừ khi có quy tắc ưu tiên khác.
- **`Cache-Control: s-maxage=N`**: thời gian tươi dành **riêng cho shared caches**, ví dụ CDN và proxy; khi hiện diện, nó ưu tiên hơn `max-age` và `Expires` ở shared cache.
- **`Age: N`**: ước lượng **response đã được sinh ra hoặc được xác thực thành công tại origin bao lâu**, tính bằng giây theo HTTP caching semantics; không phải lệnh đặt TTL.
- **`Expires: <HTTP-date>`**: mốc thời gian **tuyệt đối** mà sau đó response được coi là stale, thường làm nguồn xác định freshness khi không có `max-age`/`s-maxage` áp dụng.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Expires: Tue, 01 Dec 2026 10:10:00 GMT
Age: 70
Content-Type: application/json

{"id":42,"name":"Bàn học","version":8}
~~~

Ở thời điểm quan sát, nếu `Age` xấp xỉ **70 giây**:

- **Browser/private cache:** `max-age=60`, nên bản này **stale** theo ngân sách 60 giây.
- **CDN/shared cache:** `s-maxage=300`, nên về mặt tuổi có thể còn khoảng **230 giây freshness**, nếu không có ràng buộc khác.
- **`Expires` lúc 10:10** không làm response tươi thêm ở các cache trên: chỉ dẫn freshness có độ ưu tiên cao hơn đã được cung cấp.
- **`Age` không tăng TTL**: nó cho biết lượng tuổi đã tiêu thụ trong ngân sách freshness.

Đây là ví dụ nhằm so sánh các lớp; một response có thể còn chịu `no-store`, `private`, authorization, `Vary`, status-code cacheability, lỗi vận hành và những điều kiện riêng của CDN.

## 2. Nhìn toàn bộ đường đi: freshness không giống nhau ở mỗi tầng

~~~mermaid
flowchart LR
    B["Browser: private cache"] --> C["CDN: shared cache"]
    C --> P["Reverse proxy: shared cache"]
    P --> S["Spring Boot origin"]
    S --> L["Caffeine / Redis server-side cache"]
    L --> D[("Nguồn dữ liệu chuẩn")]
    S -. "Cache-Control, Date, Expires, ETag" .-> P
    P -. "Age / response" .-> C
    C -. "Age / response" .-> B
~~~

Tầng HTTP và tầng cache trong ứng dụng có trách nhiệm khác nhau:

| Tầng | Đơn vị thường được cache | Chính sách độ mới | Khi HIT tiết kiệm gì? |
| --- | --- | --- | --- |
| Browser | HTTP response theo URL và `Vary` | `max-age`, `Expires`, các directive khác | Chuyến đi qua mạng tới CDN/origin |
| CDN | HTTP response dùng chung giữa người dùng phù hợp | `s-maxage`, hoặc `max-age`/`Expires` | Chuyến đi từ edge tới origin |
| Reverse proxy | Response HTTP tại hạ tầng trung gian | Directive shared-cache và cấu hình proxy | Tải ứng dụng |
| Spring Cache / Caffeine | Kết quả method/Java object trên từng JVM | `expireAfterWrite`, capacity/eviction | Tính toán/lookup và mạng nội bộ |
| Redis server-side | Key/value ứng dụng đặt vào Redis | Redis TTL/maxmemory/invalidation | Database/source QPS |

**HTTP `max-age` không tự chỉnh TTL của Caffeine hay Redis.** Một `@Cacheable` method có thể HIT Redis trong khi browser gửi request mới; ngược lại, browser có thể trả response cũ ngay tại thiết bị mà không hỏi Spring Boot lần nào.

Trong hệ thống nhiều JVM, đồng bộ HTTP CDN và invalidation Caffeine/Redis là những bài toán riêng. Header response chỉ áp dụng cho hành vi **HTTP cache** theo quy tắc, không tự phát `DEL` Redis hoặc `invalidate(key)` trong heap.

## 3. Fresh, stale, retained và revalidated là bốn khái niệm khác nhau

Một response được lưu trong cache có thể ở những trạng thái:

1. **Fresh:** vẫn nằm trong thời gian tươi được tính từ policy và tuổi hiện tại; có thể phục vụ lại nếu các điều kiện tái sử dụng khác thỏa.
2. **Stale:** đã vượt freshness lifetime; thông thường phải **revalidate** hoặc nhận phản hồi mới trước khi phục vụ, trừ những trường hợp protocol/directive cho phép dùng stale.
3. **Retained:** entry vẫn nằm trong bộ nhớ/ổ đĩa cache dù đã stale; **stale không đồng nghĩa bị xóa ngay**.
4. **Revalidated:** cache gửi điều kiện như `If-None-Match` đến origin, nhận `304 Not Modified` và cập nhật metadata để có thể tái sử dụng payload đã lưu.

~~~mermaid
flowchart TD
    Q["Request tới HTTP cache"] --> K{"Có stored response phù hợp?"}
    K -->|"Không"| O["Request tới origin"]
    K -->|"Có"| F{"Response còn fresh?"}
    F -->|"Có"| H["Phục vụ HIT nếu hợp đồng cho phép"]
    F -->|"Không"| R{"Có thể revalidate?"}
    R -->|"Có"| V["If-None-Match / If-Modified-Since"]
    V -->|"304"| M["Cập nhật metadata, tái dùng body cũ"]
    V -->|"200"| N["Thay response bằng body mới"]
    R -->|"Không"| O
    O --> N
~~~

**TTL không phải điều kiện loại entry tuyệt đối ngay khi vượt hạn.** Cache có thể giữ một bản stale để revalidate, dùng trong trường hợp stale được phép hoặc chờ eviction do dung lượng. Cần phân biệt **freshness decision** với **storage/reclamation decision**.

## 4. max-age: ngân sách thời gian tươi tương đối

Một origin phục vụ tài nguyên công khai:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=120
ETag: "product-42-v8"
Content-Type: application/json

{"id":42,"version":8}
~~~

`max-age=120` nghĩa là response có **freshness lifetime 120 giây**, đo bằng tuổi response theo HTTP. Nó **không** có nghĩa mỗi cache downstream được 120 giây mới từ lúc cache đó vừa nhận response, bất kể dữ liệu đã ở CDN bao lâu.

Nếu CDN đã giữ response 80 giây rồi browser lấy về và thấy `Age: 80`, browser không nên cho nó **120 giây thêm**. Về mặt đơn giản hóa, thời gian tươi còn lại khoảng:

\[
\text{freshness remaining}=\max(0,\ 120-\text{current age}).
\]

**`max-age` nhận một số giây không âm**, ví dụ `max-age=0`. Giá trị 0 làm response thông thường stale ngay khi tái sử dụng nếu không được revalidate; nó không tự mang nghĩa “không được lưu”.

### Những cách hiểu sai về max-age

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Mỗi lần HIT tự cộng lại 120 giây | HIT không tự làm mới freshness lifetime |
| max-age là Redis `EXPIRE` | Chúng là policy của hai tầng khác nhau |
| max-age=0 tương đương no-store | Response có thể vẫn được lưu để revalidate |
| Fresh nghĩa dữ liệu DB chắc chắn chưa đổi | Header chỉ là hợp đồng freshness, không là chứng minh bất biến nguồn |
| max-age dài luôn tiết kiệm tiền | Có thể tăng stale risk và chi phí purge khi nguồn đổi |

### Response max-age và request max-age không có cùng vai trò

Response header:

~~~http
Cache-Control: public, max-age=120
~~~

là policy freshness **origin đưa ra**. Request header như:

~~~http
GET /products/42 HTTP/1.1
Cache-Control: max-age=0
~~~

là yêu cầu của client về độ tuổi response mà nó chấp nhận; nó **không sửa TTL được origin khai báo trên server**. Nhiều client dùng `Cache-Control: no-cache` để yêu cầu cache revalidate trước khi tái sử dụng, nhưng cần xét chính sách của intermediaries.

## 5. s-maxage: freshness riêng cho cache dùng chung

`s-maxage` (*shared max age*) chỉ hướng tới **shared caches** như CDN/reverse proxy. Một browser private cache thông thường không dùng nó để thay `max-age`.

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=30, s-maxage=300
Content-Type: application/json
~~~

Diễn giải:

- **Browser:** freshness lifetime là **30 giây** theo `max-age=30`.
- **CDN/shared proxy:** freshness lifetime là **300 giây** theo `s-maxage=300`.
- Có thể phục vụ một tài nguyên công khai từ CDN lâu hơn so với browser mà vẫn giữ việc browser thường xuyên hỏi CDN.
- Khi CDN trả HIT, phải xem **Age hiện hành**. Nếu Age đã 280 giây, CDN chỉ còn khoảng 20 giây freshness chứ không phải 300 giây mới.

`s-maxage` **ưu tiên hơn cả `max-age` và `Expires` ở shared cache**. Theo semantics HTTP caching, `s-maxage` còn mang yêu cầu revalidation khi đã stale tương ứng `proxy-revalidate` đối với shared cache, trừ trường hợp có cơ chế được phép phục vụ stale theo protocol và policy phù hợp. Không nên biến nó thành lời hứa mọi CDN nhất định xóa entry ngay khi Age vượt ngưỡng.

### Khi nào dùng s-maxage khác max-age?

Ví dụ trang mô tả sản phẩm công khai có nhu cầu:

- Browser thường xuyên nhận trạng thái mới: `max-age=15`.
- CDN giảm tải origin: `s-maxage=180`.
- Khi tên/ảnh sản phẩm đổi, origin/CDN có cơ chế **purge hoặc versioned URL** để không chờ 180 giây nếu SLA yêu cầu hiển thị ngay.

**Nếu giá, tồn kho, quyền xem hoặc dữ liệu cá nhân thay đổi nhanh**, việc đặt `s-maxage` cao để tăng hit rate có thể sai hợp đồng. Tách resource cacheable (mô tả công khai, ảnh có URL version) khỏi dữ liệu chốt quyết định nghiệp vụ.

## 6. Age: tuổi response đã tiêu thụ, không phải TTL cấp thêm

Khi một HTTP cache gửi stored response, nó thường cung cấp `Age` để truyền **ước lượng tuổi response**. Đơn vị là giây không âm.

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=120, s-maxage=300
Age: 95
~~~

Age 95 nghĩa response đã tích lũy khoảng 95 giây kể từ khi được origin tạo hoặc xác thực thành công theo cách tính HTTP. Nó **không** có nghĩa còn 95 giây, và cũng không mang nghĩa “TTL cấu hình là 95 giây”.

Với header trên:

| Người đánh giá | Freshness lifetime | Age quan sát | Còn tươi theo phép trừ đơn giản |
| --- | ---: | ---: | ---: |
| Browser/private cache | 120 s | 95 s | ~25 s |
| CDN/shared cache | 300 s | 95 s | ~205 s |

Trên đường truyền từ cache đến client, độ trễ mạng và thời gian cư trú thêm làm **current age** tăng. Phép trừ trong bảng là trực giác hữu ích; đánh giá đúng theo HTTP có thể phải xét `Date`, Age từ upstream, response delay và resident time.

### Age giúp chẩn đoán nhưng không kết luận tuyệt đối

- Age tăng giữa các lần yêu cầu có thể là tín hiệu response đang được tái sử dụng tại cache trung gian.
- Age gần 0 không chứng minh origin vừa truy vấn database: origin cũng có thể HIT Caffeine/Redis.
- Một response không có `Age` không chứng minh toàn bộ đường đi không có cache; có thể là origin response, intermediary khác chuẩn, hoặc thông tin chưa được quan sát.
- Age có thể được cập nhật sau **revalidation** mà payload body không thay đổi.
- Age lớn hơn `max-age` cho thấy response stale theo policy đó, nhưng có thể vẫn xuất hiện khi cache được phép phục vụ stale trong điều kiện cụ thể hoặc có lỗi cấu hình.
- Không dùng Age để xác minh **sourceVersion** hay ràng buộc quyền truy cập.

## 7. Cách tính tuổi theo HTTP: Date, Age và thời gian cư trú

Một cách mô hình hóa theo HTTP caching semantics có các biến:

- `request_time`: lúc cache gửi request tới upstream.
- `response_time`: lúc cache nhận response từ upstream.
- `date_value`: thời điểm trong trường `Date` của response.
- `age_value`: giá trị trường `Age` nếu có, mặc định theo thuật toán khi không có.
- `now`: thời điểm cần đánh giá lại freshness.

Các bước tính **current_age** thường được tóm lược:

\[
\begin{aligned}
\mathrm{apparent\_age}
 &=\max(0,\mathrm{response\_time}-\mathrm{date\_value}),\\
\mathrm{response\_delay}
 &=\mathrm{response\_time}-\mathrm{request\_time},\\
\mathrm{corrected\_age\_value}
 &=\mathrm{age\_value}+\mathrm{response\_delay},\\
\mathrm{corrected\_initial\_age}
 &=\max(\mathrm{apparent\_age},\mathrm{corrected\_age\_value}),\\
\mathrm{resident\_time}
 &=\mathrm{now}-\mathrm{response\_time},\\
\mathrm{current\_age}
 &=\mathrm{corrected\_initial\_age}+\mathrm{resident\_time}.
\end{aligned}
\]

Đây là cách hiểu thuật toán tuổi theo chuẩn HTTP caching (RFC 9111). Một ứng dụng thông thường **không cần tự viết lại** thuật toán; browser/CDN/proxy có trách nhiệm triển khai nó. Đội vận hành cần hiểu để tránh kết luận sai từ một header Age đơn lẻ.

**Ví dụ định lượng:** cache nhận response lúc 10:02:00, upstream `Date` là 10:01:45, `Age: 10`; request trước đó bắt đầu lúc 10:01:59; đến 10:02:20 cache đánh giá lại.

- `apparent_age = 15` giây.
- `response_delay = 1` giây.
- `corrected_age_value = 10 + 1 = 11` giây.
- `corrected_initial_age = max(15,11) = 15` giây.
- `resident_time = 20` giây.
- **`current_age = 35` giây**.

Nếu response có `max-age=60`, về tính tuổi còn khoảng 25 giây freshness. Một cache downstream không được tự lấy `60-10=50` chỉ vì nó nhìn thấy Age từ upstream mà bỏ qua `Date` và thời gian cư trú.

## 8. Expires: hạn tuyệt đối được biểu diễn bằng HTTP-date

`Expires` khác `max-age` ở chỗ nó cho **một mốc thời gian**, không phải một thời lượng:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Expires: Tue, 01 Dec 2026 10:05:00 GMT
Content-Type: text/css
~~~

Nếu không có chỉ dẫn tương đối có ưu tiên cao hơn, chênh lệch `Expires - Date` cho biết **freshness lifetime lý tưởng khoảng 300 giây**. Khi một intermediary nhận response với Age đã 120 giây, nó không được tự bắt đầu thêm 300 giây.

Các lưu ý:

1. `Expires` dùng HTTP-date hợp lệ, thông thường GMT, không phải số nguyên giây.
2. Nếu `Expires` trước hoặc bằng `Date`, response thông thường stale ngay về mặt freshness.
3. Nếu `Expires` có giá trị không hợp lệ, cache xử lý theo quy tắc dành cho ngày không hợp lệ; **không mặc nhiên coi là hạn vô hạn**.
4. Đồng hồ origin và intermediary có thể lệch; `Date` và thuật toán tuổi giúp đánh giá tương đối theo HTTP thay vì suy máy móc từ đồng hồ client.
5. Nếu có `Cache-Control: max-age` áp dụng, **`Expires` bị bỏ qua cho xác định freshness**.
6. Với shared cache có `s-maxage`, **`s-maxage` được ưu tiên**.
7. Hết hạn `Expires` không có nghĩa payload đã bị xóa vật lý ngay hoặc nguồn dữ liệu đã đổi.

**Ứng dụng mới nên ưu tiên `Cache-Control` rõ ràng** để biểu diễn thời lượng và phạm vi. `Expires` vẫn cần hiểu khi làm việc với legacy systems, static assets hoặc intermediaries; khi gửi đồng thời, tránh tạo thông tin mâu thuẫn gây khó chẩn đoán.

## 9. Bảng thứ tự ưu tiên freshness: ai nghe header nào?

| Các header có trong response | Browser/private cache | CDN/shared cache | Lưu ý |
| --- | --- | --- | --- |
| `max-age=60` | 60 s | 60 s | Cùng ngân sách theo chuẩn nếu không có điều kiện khác |
| `s-maxage=300` và `max-age=60` | 60 s | 300 s | s-maxage chỉ ưu tiên trong shared cache |
| `max-age=60` và `Expires` sau 1 giờ | 60 s | 60 s | max-age thắng Expires |
| `s-maxage=300` + `Expires` sau 1 giờ, không có max-age | Theo Expires hoặc quy tắc freshness phù hợp | 300 s | Browser bỏ s-maxage |
| Chỉ có `Expires` còn 5 phút từ Date | 5 phút, sau khi trừ tuổi | 5 phút, sau khi trừ tuổi | Không cấp lại thời gian mới ở mỗi hop |
| Chỉ có `Age: 90` | Không tự tạo freshness lifetime | Không tự tạo freshness lifetime | Age là tuổi, không là policy TTL |
| `no-store, max-age=300` | Không được lưu theo no-store | Không được lưu theo no-store | no-store không bị max-age “ghi đè” |
| `private, max-age=300` | Có thể lưu private theo điều kiện | Không được dùng shared cache cho toàn response | Không để CDN chứa dữ liệu riêng |

**Quy tắc ngắn gọn:**

- Shared cache: **s-maxage → max-age → Expires**, khi các directive/header có mặt và hợp lệ theo chuẩn.
- Private cache: **max-age → Expires**, không dùng s-maxage làm override.
- **Age dùng ở mọi bước** để đánh giá còn bao nhiêu độ tươi; nó không đứng trong chuỗi quyết định *freshness lifetime*.
- `no-cache`, `no-store`, `private`, `must-revalidate` và các quy tắc về phép lưu/tái sử dụng có thể thay đổi kết luận; **fresh không có nghĩa chắc chắn được phép dùng chung**.

## 10. Bài toán tính thời gian còn lại của hai tầng HTTP

Cho origin phát response tại 10:00:00 GMT:

~~~http
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=45, s-maxage=240
Expires: Tue, 01 Dec 2026 10:20:00 GMT
ETag: "catalog-v8"
~~~

CDN nhận response và phục vụ ở lúc response đã có **Age xấp xỉ 100 giây**:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=45, s-maxage=240
Age: 100
ETag: "catalog-v8"
~~~

**Câu hỏi 1:** CDN có được coi response còn fresh theo tuổi không?

- Có, vì `s-maxage=240` cho shared cache; còn khoảng `240-100=140` giây.
- Không dựa `Expires` 10:20 để mở rộng; `s-maxage` ưu tiên.

**Câu hỏi 2:** Browser nhận response có được dùng nó offline mà không revalidate thêm 45 giây không?

- **Không.** Browser áp dụng `max-age=45`, mà tuổi đã xấp xỉ 100; bản nhận được là stale đối với browser.
- Browser có thể **lưu** response để revalidate về sau nếu các điều kiện khác cho phép. Không nhầm stale với phải xóa ngay.

**Câu hỏi 3:** Nếu đổi `s-maxage=80`, CDN sẽ xử lý thế nào tại Age 100?

- Response đã **stale đối với shared cache** nếu không có cơ chế cho phép stale; cần revalidate hoặc lấy response mới trước khi tái sử dụng trong hoàn cảnh thông thường.
- Một `ETag` hợp lệ có thể giúp conditional revalidation nhận `304` thay vì tải toàn body.

**Câu hỏi 4:** Nếu chỉ còn `Expires` và `Date`, thì sao?

- Freshness lifetime xấp xỉ 20 phút; sau 100 giây Age còn xấp xỉ 1.100 giây theo phép tính đơn giản, không phải 20 phút mới cho mỗi tầng.

## 11. Một response có cache được hay không: TTL chưa phải toàn bộ

Không nên xem `max-age=300` là giấy phép dùng chung mọi response. Khả năng lưu và tái sử dụng còn phụ thuộc nhiều yếu tố:

| Yếu tố | Câu hỏi cần xác minh |
| --- | --- |
| Method HTTP | GET/HEAD thường phổ biến; POST cacheable có điều kiện theo chuẩn và khả năng cache thực tế |
| Status code | Có thuộc những status có thể lưu/tái sử dụng theo quy tắc hoặc chỉ dẫn rõ không? |
| `Cache-Control` | Có `no-store`, `private`, `no-cache`, `must-revalidate` không? |
| `Authorization` request | Shared cache có được phép lưu/reuse theo quy tắc đặc biệt chưa? |
| `Vary` | Representation có phụ thuộc `Accept-Encoding`, `Accept-Language` hay request headers nào? |
| Cookies/session | Response có cá nhân hóa theo session nhưng lại bị đánh dấu public không? |
| Cache key | CDN có bao gồm path, query, host và những chiều cần thiết trong key không? |
| CDN policy | Có custom cache rule override header origin, bỏ query hoặc giới hạn TTL không? |
| Correctness contract | Một bản HTTP fresh tối đa 300 giây có phù hợp nghiệp vụ không? |

Đối với request có `Authorization`, shared HTTP cache theo mặc định bị hạn chế lưu/reuse response, **trừ các chỉ dẫn đáp ứng điều kiện theo chuẩn** như `public`, `s-maxage` hoặc `must-revalidate` trong những ngữ cảnh được phép. Không chỉ nhìn `s-maxage` rồi tự động gắn `public` cho dữ liệu có quyền truy cập.

**`Set-Cookie` tự nó không phải một chỉ dẫn cache-control cấm lưu theo mọi chuẩn**, nên tuyệt đối đừng dựa vào nó để bảo vệ dữ liệu cá nhân. Nếu response chứa hồ sơ riêng, token, dữ liệu định danh hoặc trạng thái tài khoản, phải đặt chính sách `private`/`no-store` phù hợp và kiểm thử cấu hình shared cache.

## 12. no-cache, no-store, private, public: dễ nhầm với max-age

~~~http
Cache-Control: no-cache
~~~

**`no-cache` không đồng nghĩa “không được lưu”**: cache có thể lưu nhưng không được tái sử dụng response để đáp ứng request tiếp theo nếu chưa revalidate thành công với origin theo điều kiện áp dụng.

~~~http
Cache-Control: no-store
~~~

**`no-store`** chỉ dẫn không được lưu response theo policy HTTP caching. Đây là lựa chọn thường phù hợp cho thông tin nhạy cảm không muốn giữ ở browser/CDN, dù vẫn cần bảo vệ ở các tầng khác như log và server-side cache.

~~~http
Cache-Control: private, max-age=60
~~~

**`private`** nói response dành cho private cache (ví dụ browser) mà **shared cache không được lưu toàn bộ** theo nghĩa directive không có field-list. Phù hợp cho dữ liệu người dùng có thể cache cục bộ trong giới hạn được phép, nhưng không cho CDN tái sử dụng giữa người dùng.

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

**`public`** cho phép shared cache lưu trong những điều kiện thích hợp, nhưng không thay thế các ràng buộc an toàn, authentication, variation, source freshness hoặc quy tắc cacheability khác.

**Khác nhau trọng tâm:** `max-age`/`s-maxage` quyết định *tươi bao lâu*, còn `no-store`/`private` và các quy tắc khác quyết định *có được lưu và tái sử dụng trong phạm vi nào*. `Age` nói *đã già bao lâu*, `Expires` mô tả *hạn tuyệt đối* khi cần.

## 13. Khi response stale: ETag và Last-Modified giúp tiết kiệm payload

Một response stale không nhất thiết phải tải lại body từ đầu. Origin có thể phát validator:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=30, s-maxage=180
ETag: "product-42-v8"
Last-Modified: Tue, 01 Dec 2026 09:50:00 GMT
Content-Type: application/json

{"id":42,"name":"Bàn học","version":8}
~~~

Khi CDN cho rằng response stale, có thể revalidate:

~~~http
GET /api/public/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v8"
~~~

Nếu representation chưa thay đổi, origin có thể trả:

~~~http
HTTP/1.1 304 Not Modified
Date: Tue, 01 Dec 2026 10:03:10 GMT
Cache-Control: public, max-age=30, s-maxage=180
ETag: "product-42-v8"
~~~

Sau khi xử lý `304` đúng theo HTTP semantics, cache **tái sử dụng body 200 đã lưu** và cập nhật metadata liên quan. `304` không tự chứa lại JSON body; nó cũng không đồng nghĩa “cache bị xóa” hoặc “mỗi lần 304 luôn reset Age về đúng 0 tại browser”.

Nếu representation đã thay đổi thành v9, origin trả **200 với body mới và validator mới**:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:03:10 GMT
Cache-Control: public, max-age=30, s-maxage=180
ETag: "product-42-v9"
Content-Type: application/json

{"id":42,"name":"Bàn làm việc","version":9}
~~~

**`ETag` phải đại diện cho đúng representation được trả**, không chỉ cho một database row. Nếu body thay đổi theo locale, quyền, schema, encoding hoặc projection, validator không được bỏ qua khác biệt đó.

### ETag khác Last-Modified thế nào?

| Validator | Cách thức | Cảnh báo |
| --- | --- | --- |
| `ETag` | Token so sánh representation/version theo semantics HTTP | Tạo đúng cho từng biến thể response; có strong/weak validator |
| `Last-Modified` | Mốc cập nhật dạng HTTP-date | Có độ phân giải thời gian và có thể không đủ phân biệt hai thay đổi sát nhau |
| `If-None-Match` | Request hỏi origin xem ETag có còn khớp không | Theo HTTP, có ưu tiên hơn `If-Modified-Since` khi đồng thời có |
| `If-Modified-Since` | Điều kiện dựa trên thời gian sửa đổi | Có thể yếu hơn version/ETag đối với nội dung thay đổi nhanh |

**Freshness** và **validation** khác nhau: `max-age` cho biết bao lâu cache được phục vụ mà không hỏi lại; ETag giúp hỏi lại tiết kiệm khi đã cần revalidate. Với API quan trọng, validator/revalidation vẫn phải được đối chiếu nguồn có thẩm quyền, không chỉ so một cache entry server-side đã stale.

## 14. stale-while-revalidate và stale-if-error: lúc Age lớn vẫn có HIT

Ngoài bốn trường chính, HTTP caching có các mở rộng phục vụ stale trong điều kiện được phép:

~~~http
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=20, stale-if-error=60
~~~

Khái niệm:

- `stale-while-revalidate=20`: khi response vừa trở thành stale, một cache hỗ trợ có thể trong **khoảng stale được phép** tiếp tục phục vụ bản trước trong khi thực hiện revalidation.
- `stale-if-error=60`: khi upstream gặp những lỗi được định nghĩa theo policy, cache có thể dùng bản stale thêm một khoảng để giảm tác động lỗi.
- Con số là **thời lượng mở rộng sau freshness lifetime**, không phải chỉ dẫn đổi `Age` hoặc reset freshness.
- Việc thực thi phụ thuộc cache implementation, HTTP semantics và các chỉ dẫn ràng buộc khác (ví dụ yêu cầu revalidation, an toàn dữ liệu); không được giả định mọi CDN/browser đều hỗ trợ/áp cùng cách.

Ví dụ CDN áp `s-maxage=120`: ở tuổi 125 giây, response đã stale về mặt freshness, nhưng có thể nằm trong cửa sổ `stale-while-revalidate` nếu chính sách cho phép. Nhìn `Age > s-maxage` rồi kết luận “CDN chắc chắn bug” là quá vội, nhưng cũng không được coi đó là bảo đảm dữ liệu còn mới.

### Không dùng stale-if-error cho mọi loại quyết định

Một bản mô tả ảnh sản phẩm stale 60 giây khi origin hỏng có thể chấp nhận được. Giá thanh toán, quyền vừa bị thu hồi hoặc trạng thái “còn hàng” để xác nhận giữ hàng thì **không thể được bảo vệ chỉ bằng stale response**. SLO freshness/correctness phải được quyết định theo từng endpoint.

## 15. Vary: cache key HTTP phải phản ánh phiên bản representation

Giả sử cùng URL trả nội dung khác theo ngôn ngữ:

~~~http
GET /api/public/products/42 HTTP/1.1
Accept-Language: vi-VN
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=180
Vary: Accept-Language
Content-Language: vi
~~~

Nếu một người khác gửi `Accept-Language: en-US`, shared cache không được tái sử dụng representation tiếng Việt như thể response không thay đổi. `Vary` mô tả những **request header fields** ảnh hưởng việc chọn response đã lưu.

Các chiều cần suy nghĩ:

| Điều làm representation thay đổi | Cách quản lý |
| --- | --- |
| `Accept-Encoding` | Header `Vary: Accept-Encoding` thường quan trọng với gzip/br |
| `Accept-Language` | `Vary: Accept-Language` nếu origin thực sự phân biệt ngôn ngữ |
| URL path / query | Cache key phải giữ các phần query ảnh hưởng dữ liệu; CDN có thể có chính sách khác mặc định |
| Host/domain | Không gộp nhầm response giữa host/tenant |
| Session/cookie | Tránh shared caching cho dữ liệu cá nhân; `Vary: Cookie` không phải cách chữa an toàn mặc định |
| Authorization/permission | Dùng private/no-store hoặc phân quyền có hợp đồng rõ; không dùng `Vary` như cơ chế authorization |

**`Vary` không tự sửa việc key CDN được cấu hình sai**, chẳng hạn CDN bỏ query parameter dùng lọc tenant hoặc bỏ các header quan trọng khi tạo cache key. Ngoài ra, việc dùng `Vary` trên cookie tùy ý có thể tạo quá nhiều biến thể, giảm hit rate và gây rủi ro bảo mật.

`Age` của một biến thể không chứng minh biến thể khác có cùng tuổi. Cần gỡ lỗi theo URL, phương thức, những `Vary` fields và request headers thực sự ảnh hưởng nội dung.

## 16. Cache HTTP cho nội dung cá nhân: tránh rò rỉ giữa người dùng

Đối với thông tin tài khoản:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"accountId":"...","balance":"..."}
~~~

Đặt `private, no-store` là lựa chọn bảo thủ cho response nhạy cảm. `no-store` đã thể hiện yêu cầu không lưu; `private` bổ sung ý định không sử dụng shared cache. Hệ thống vẫn phải bảo vệ TLS, session, authorization, logs, token và server-side cache.

Nguy hiểm nếu viết:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600, s-maxage=3600
Set-Cookie: session=...
Content-Type: application/json
~~~

mà body thực chất phụ thuộc user/cookie. **`public` có thể khiến shared cache xem response là cacheable trong những trường hợp được phép**, gây nguy cơ một người đọc body dành cho người khác nếu cache key/Vary/policy sai. Cookie không tự ngăn HTTP caching theo một quy tắc an toàn tuyệt đối.

Với các API công khai và cá nhân hóa trộn chung, nên **tách endpoint/payload**, ví dụ:

- `GET /public/products/42`: mô tả sản phẩm công khai, có thể cache HTTP tại CDN.
- `GET /me/cart`: dữ liệu giỏ riêng, không cho shared cache phục vụ.
- `POST /checkout/confirm`: transaction nguồn có thẩm quyền; không dựa vào browser/CDN response cũ.

Các header freshness không được dùng để quyết định người dùng có quyền truy cập.

## 17. Ví dụ Spring Boot: công bố max-age và s-maxage tường minh

Trong Spring MVC, có thể tạo response headers trực tiếp bằng `ResponseEntity`. Ví dụ dành cho **representation công khai không phụ thuộc session**:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PublicProductController {
    private final ProductQueryService query;

    public PublicProductController(ProductQueryService query) {
        this.query = query;
    }

    @GetMapping("/api/public/products/{id}")
    public ResponseEntity<ProductView> find(@PathVariable long id) {
        ProductView view = query.publishedView(id);
        String etag = "\"product-" + view.id()
                + "-v" + view.representationVersion() + "\"";

        return ResponseEntity.ok()
                .header(HttpHeaders.CACHE_CONTROL,
                        "public, max-age=30, s-maxage=180")
                .header(HttpHeaders.VARY, "Accept-Language")
                .eTag(etag)
                .body(view);
    }
}
~~~

`ProductQueryService` và `ProductView` là kiểu ứng dụng minh họa. **Chỉ thêm `Vary: Accept-Language` nếu representation thật sự phụ thuộc request language**; mã mẫu cần truyền/giải quyết locale theo quy tắc rõ. Tên ETag ở đây cũng chỉ là ví dụ: **representationVersion** phải đổi khi bất kỳ byte/ngữ nghĩa thể hiện nào quan trọng của body đổi, bao gồm locale/schema; không dùng chỉ `productId` hoặc DB version khi response thay đổi vì yếu tố khác.

Trong ứng dụng thật cần xử lý 404/403, caching status, ETag validator matching và `304 Not Modified` qua Spring WebRequest/conditional request support hoặc cơ chế được kiểm chứng. **Đặt ETag vào 200 không có nghĩa controller trên đã tự tối ưu mọi conditional GET thành 304.**

### Với dữ liệu riêng tư

~~~java
@GetMapping("/api/me/preferences")
public ResponseEntity<UserPreferences> preferences() {
    UserPreferences value = preferencesService.forAuthenticatedUser();
    return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(value);
}
~~~

Ví dụ lược bỏ cách lấy user principal và authorization; trong hệ thống thật, việc xác định người dùng phải đến từ security context đáng tin cậy. Không thêm `public` hoặc `s-maxage` chỉ để tăng hit rate đối với nội dung riêng.

## 18. HTTP caching và @Cacheable của Spring Cache: hai hợp đồng riêng

Một service có thể được cache bên trong JVM/Redis:

~~~java
@Service
public class ProductQueryService {
    @Cacheable(
        cacheNames = "publishedProduct",
        key = "#p0"
    )
    public ProductView publishedView(long id) {
        return repository.readPublishedView(id);
    }
}
~~~

Và controller phát:

~~~http
Cache-Control: public, max-age=30, s-maxage=180
~~~

Ở đây:

- `@Cacheable` chỉ điều phối việc lấy result từ `CacheManager` theo key và provider.
- Cache HTTP chỉ điều phối **response** ở browser/CDN/reverse proxy.
- Redis có thể có TTL 300 giây, Caffeine có TTL 20 giây, HTTP CDN cho 180 giây. **Không có quy tắc tự động nào buộc ba TTL giống nhau.**
- HTTP response HIT ở CDN có thể **không gọi Spring Boot**, vì vậy `@CacheEvict` ở origin không biết đã có một bản response ngoài CDN.
- Một Redis HIT cũ có thể khiến origin trả 200 **với Date mới và `max-age` mới**, vô tình cho HTTP cache giữ bản business stale lâu hơn.
- `max-age` ngắn không sửa được stale source: browser hỏi lại và có thể nhận cùng dữ liệu lỗi thời từ Redis.

**Cần thiết kế TTL theo dòng dữ liệu end-to-end**, không chỉ tối ưu từng tầng độc lập. Khi nguồn thay đổi, có thể phải invalidation DB-derived cache trong Spring, Redis và CDN tương ứng, hoặc chấp nhận một ngân sách stale được tính toán/đo lường.

## 19. Khi TTL nhiều tầng cộng dồn tạo cửa sổ stale dài hơn dự kiến

Giả sử:

- Redis server-side cache giữ snapshot v7 trong **300 giây** tính từ một lần load cũ.
- CDN cho response `s-maxage=180`.
- Browser cho response `max-age=30`.

Ở gần giây **299**, origin nhận yêu cầu từ CDN và **HIT Redis v7**, dù DB có thể đã có v8. Origin tạo một response HTTP mới với `Date` hiện tại và `s-maxage=180`. CDN nhận response và có thể phục vụ v7 gần **180 giây tiếp theo**. Ở gần cuối cửa sổ CDN, browser nhận response v7 và có thể dùng thêm **30 giây** nếu response vẫn fresh theo browser policy (xét Age và s-maxage/max-age).

**Quan trọng:** trong ví dụ có `max-age=30` và `s-maxage=180`, browser nhận từ CDN vào giây ~179 sẽ thấy `Age≈179` nên response **đã stale theo max-age=30** và không được cộng thêm 30 giây một cách máy móc. Để minh họa cộng dồn TTL đầy đủ cho browser, cần trường hợp browser nhận response mới với Age nhỏ (ví dụ sau một CDN revalidation hợp lệ với origin) hoặc thiết kế khác. Điểm đúng cần nhớ là **một tầng có thể làm tươi lại *tuổi HTTP* khi lấy payload stale từ tầng sau**, vì `Date` của response mới không tự xác minh DB version.

Timeline đơn giản:

~~~text
T0     Redis L2 được nạp v7, TTL=300s.
T250   DB đã đổi thành v8 nhưng invalidation Redis bị trễ.
T299   Origin HIT Redis v7, trả HTTP 200 mới với Date=T299.
T299   CDN cache response v7, s-maxage=180s.
T479   CDN cần revalidate/lấy mới theo policy, nhưng đã
       có thể phục vụ v7 lâu sau khi Redis entry gốc hết hạn.
~~~

Ví dụ giả định không có purge/version check và `s-maxage` được áp dụng. Không được suy rằng stale window luôn bằng **tổng TTL** hay luôn bị chặn bởi TTL nhỏ nhất: nó phụ thuộc thứ tự fill/revalidation, invalidation và policy từng cache.

**Giải pháp theo yêu cầu đúng đắn:**

1. Khi nguồn commit v8, xóa hoặc version-gate Redis/Caffeine trước khi HTTP origin phát response mới.
2. Purge/invalidate CDN theo cache tag hoặc URL sau commit khi yêu cầu phản ánh thay đổi nhanh; xử lý eventual delivery.
3. Gắn source version vào representation/ETag và kiểm tra nó trên đường đọc cần độ mới cao.
4. Dùng immutable versioned URLs cho static assets thay đổi theo deploy, TTL dài an toàn hơn.
5. Với dữ liệu phải đọc mới ngay, không dùng HTTP shared cache làm nguồn quyết định.

## 20. CDN purge, URL versioning và Expires có vai trò khác nhau

**Purge** yêu cầu cache loại bỏ entry đang có; **freshness** xác định response có thể tái sử dụng mà không hỏi origin; **versioned URL** thay đổi danh tính tài nguyên khi nội dung thay đổi. Đây là ba cơ chế không thay thế nhau hoàn toàn.

| Cách làm | Hợp khi | Hạn chế |
| --- | --- | --- |
| `max-age=30` | Browser cần hỏi lại thường xuyên | Tăng request đến CDN, không đảm bảo nguồn mới |
| `s-maxage=180` | Shared cache giảm QPS origin cho nội dung công khai | CDN có thể giữ bản cũ trong thời gian cho phép |
| CDN purge theo URL/tag | Muốn giảm cửa sổ stale sau cập nhật | Phụ thuộc delivery, CDN provider và nhiều PoP |
| URL có hash/version `/assets/app.a1b2.js` | Asset bất biến theo nội dung | HTML tham chiếu URL mới vẫn cần được làm mới |
| `Expires` trong tương lai | Tương thích resource/legacy caching | Bị max-age/s-maxage ưu tiên; khó xử lý đổi sớm |
| `no-cache` + ETag | Cho phép lưu nhưng bắt buộc revalidate trước reuse | Vẫn cần origin/validator đúng |
| `no-store` | Response không nên lưu ở HTTP caches | Mất lợi ích HTTP reuse |

**Purge không tự xóa Caffeine/Redis của origin**, tương tự `@CacheEvict` server-side không tự purge CDN. Với nhiều PoP, điều phối purge có thể có độ trễ; phải kiểm thử và đo từ phía edge, không suy từ một API purge ACK rằng mọi người dùng lập tức thấy v8.

## 21. Expires và đồng hồ lệch: vì sao không tự lấy giờ máy khách trừ đi?

Giả sử HTTP response:

~~~http
Date: Tue, 01 Dec 2026 10:00:00 GMT
Expires: Tue, 01 Dec 2026 10:04:00 GMT
Age: 150
~~~

Nếu `Expires` là freshness policy được áp dụng, chênh lệch `Expires-Date` xấp xỉ **240 giây**. Tuổi đã tích lũy khoảng 150 giây, nên còn **khoảng 90 giây freshness** theo phép tính đơn giản, chưa tính thời gian khác.

Đừng làm:

~~~text
expiresLocal = parse(Expires)
remaining = expiresLocal - clientWallClockNow
~~~

rồi coi đó là kết luận chính xác trong mọi topology. Đồng hồ origin/CDN/browser có thể lệch, Date/Age có thể đã tích lũy trễ mạng, và HTTP có thuật toán current age. Công cụ caching tuân chuẩn xử lý theo semantics HTTP thay vì mỗi ứng dụng tự cài một phép trừ naive.

**Nếu `Expires` là ngày quá khứ**, response thường stale ngay trừ khi một freshness directive có ưu tiên cao hơn áp dụng. Không được dùng Expires quá khứ kết hợp `max-age=300` và kỳ vọng Expires sẽ ép refresh: trong trường hợp này **max-age được ưu tiên**.

## 22. Kiểm tra response trên command line mà không đoán cache HIT

Các lệnh HTTP quan sát trong môi trường test:

~~~bash
# Xem header và body của một GET.
curl -si 'https://api.example.test/api/public/products/42'

# Chỉ in response headers; vẫn gửi GET.
curl -sS -D - -o /dev/null \
  'https://api.example.test/api/public/products/42'

# Yêu cầu revalidation từ các cache trung gian theo semantics.
curl -sS -D - -o /dev/null \
  -H 'Cache-Control: no-cache' \
  'https://api.example.test/api/public/products/42'

# Thử conditional request với ETag từ phản hồi trước.
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "product-42-v8"' \
  'https://api.example.test/api/public/products/42'
~~~

Những URL là **ví dụ giả định**, không phải endpoint cần truy cập thực tế. Các lần gọi phải so header:

- `Date`, `Age`, `Cache-Control`, `Expires`.
- `ETag`, `Last-Modified`, `Vary`.
- HTTP status `200` hay `304`.
- `Cache-Status` (nếu có, theo chuẩn) và các header không chuẩn như `X-Cache`/`CF-Cache-Status` khi provider cung cấp.
- Quan sát tại **nhiều edge/region và nhiều thời điểm**, không chỉ một response.

`curl -I` gửi HEAD chứ không phải GET; một số hạ tầng có quy tắc khác cho HEAD, nên khi cần chẩn đoán GET response cụ thể, dùng `-D - -o /dev/null` với GET.

**Age lớn không tự chứng minh cache HIT đúng phiên bản**, và `X-Cache: HIT` thường là tín hiệu từ một lớp được đặt tên, không chứng minh browser/Redis/Caffeine đều HIT. Cần đối chiếu request ID, source version, metrics của origin và cache status ở đúng lớp.

## 23. Dấu hiệu lỗi thường gặp khi so header trong production

| Hiện tượng | Giả thuyết cần kiểm tra | Không nên kết luận ngay |
| --- | --- | --- |
| `Age` luôn 0 | Revalidation nhiều, bypass cache, response mới hoặc intermediary behavior | “CDN chắc chắn không chạy” |
| `Age` tăng dù origin vừa deploy | CDN chưa purge hoặc origin trả cùng representation được cache | “DB chưa cập nhật” |
| `Age > max-age` | CDN theo s-maxage; stale serving; policy override | “CDN đang phục vụ sai RFC” |
| `Expires` tương lai xa nhưng browser revalidate | max-age ngắn hơn; no-cache; request policy | “Browser bỏ qua mọi header” |
| CDN HIT nhưng origin QPS không giảm | Cache hit nằm ở resource khác hoặc nhiều Vary variants | “Redis bị lỗi” |
| Hai user nhận cùng profile | Shared cache key/Cache-Control/authorization sai | “Chỉ cần tăng TTL” |
| Response đổi ngôn ngữ sai | Vary/cache key thiếu chiều representation | “Thêm Age sẽ sửa” |
| Redis key TTL hết nhưng CDN vẫn trả dữ liệu | Response đã được CDN lưu riêng với policy riêng | “CDN đang đọc Redis” |
| `304` xuất hiện nhiều | Revalidation đang hoạt động, có thể do TTL quá ngắn | “Mọi response đều load full body” |
| CDN purge xong một vùng còn cũ | Purge propagation, local browser cache hoặc service-side stale | “Purge ACK = toàn cầu đã đúng” |

Chẩn đoán phải phân biệt **độ mới do HTTP policy** với **độ mới nghiệp vụ do source/invalidation**. Một hệ có cache HIT cao nhưng trả sai quyền hoặc sai giá là thất bại về thiết kế dù latency thấp.

## 24. Lựa chọn policy theo nhóm endpoint

| Endpoint | Ví dụ response header | Ý định |
| --- | --- | --- |
| Asset có content hash | `public, max-age=31536000, immutable` | Cache lâu vì URL đổi theo nội dung |
| Mô tả sản phẩm công khai | `public, max-age=30, s-maxage=180` | Browser hỏi lại sớm, CDN giảm tải |
| Trang tin công khai cập nhật theo phút | `public, max-age=15, s-maxage=60` | Đổi độ trễ lấy hiệu năng có kiểm soát |
| Tài nguyên cần revalidate mỗi lần | `no-cache` + ETag | Cho phép lưu, nhưng yêu cầu origin xác nhận |
| Profile/tài khoản cá nhân | `private, no-store` | Không cho HTTP caches lưu theo policy |
| Dữ liệu chốt giá/giữ hàng | `no-store` đối với response quyết định | Không quyết định dựa response cũ |
| Health/readiness endpoint | Chính sách riêng, thường tránh cache shared | Đo trạng thái hiện tại, không nhận bản cũ |

**Các con số trên là điểm xuất phát minh họa, không phải SLA chuẩn**. TTL phải được chọn theo tần suất cập nhật, khả năng purge, source version, mức stale được chấp nhận và chi phí origin. Không nên chọn `s-maxage=3600` cho giá bán chỉ vì tăng CDN hit rate, rồi dùng sai giá cho thanh toán.

Với asset `immutable`, đổi nội dung mà giữ nguyên URL có thể tạo lỗi rất dài; hash/version path phải thật sự thay đổi khi body thay đổi.

## 25. Khi không có max-age, s-maxage hoặc Expires

Không phải mọi HTTP response đều có chỉ dẫn freshness tường minh. Một số cache có thể sử dụng **heuristic freshness** cho những response **đủ điều kiện cacheable theo protocol**, chẳng hạn dựa vào `Last-Modified` và các quy tắc của HTTP caching; thời lượng do cache tính và có thể khác nhau giữa browser/CDN.

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Last-Modified: Tue, 01 Dec 2026 08:00:00 GMT
Content-Type: text/html
~~~

**Không được mặc định** “không có Cache-Control thì chắc chắn không cache” hoặc ngược lại “HTTP 200 mặc định cache vô thời hạn”. Cacheability phụ thuộc method, status, các response headers và quy tắc/cache policy phù hợp.

Đối với API có yêu cầu freshness cụ thể, **đừng dựa vào heuristic**. Phát rõ một trong các chính sách:

- `Cache-Control: public, max-age=...` cho nội dung công khai có thể cache theo thời gian.
- `Cache-Control: public, max-age=..., s-maxage=...` khi muốn phân biệt browser/CDN.
- `Cache-Control: no-cache` kèm ETag khi yêu cầu xác thực lại trước reuse.
- `Cache-Control: private, no-store` cho nội dung riêng không nên được giữ trong HTTP caches.

**Heuristic freshness không phải một cơ chế phát hiện database thay đổi.** Một response có thể hợp lệ theo HTTP freshness nhưng đã lỗi thời theo nghiệp vụ nếu origin vô tình phục vụ dữ liệu stale từ Redis/Caffeine.

## 26. Kiểm thử bốn header với các thời điểm có thể tái hiện

Để test không phụ thuộc vào sleep/network jitter, nên dùng **fake clock** cho lớp tính freshness của cache được mô phỏng hoặc một HTTP test proxy có điều khiển thời gian. Phân biệt **unit test của phép tính tuổi** với **integration test của hành vi browser/CDN thật**.

| Tình huống | Header và giả định | Kỳ vọng trọng tâm |
| --- | --- | --- |
| Browser trước hạn | `max-age=60`, current age 20 s | Fresh nếu các điều kiện reuse khác thỏa |
| Browser sau hạn | `max-age=60`, current age 65 s | Stale; thường cần revalidate/refetch |
| Shared có s-maxage | `max-age=60, s-maxage=300`, Age 90 s | CDN fresh, browser stale |
| Expires bị override | `max-age=20`, Expires sau 1 giờ | Freshness 20 s, không phải 1 giờ |
| Expires only | Date 10:00, Expires 10:05, Age 30 s | Khoảng 270 s còn lại (đơn giản hóa) |
| Age không có TTL | Chỉ `Age: 60`, không có freshness policy | Age không tự cấp lifetime |
| max-age=0 | `max-age=0`, Age 0 s | Không tự kết luận no-store; revalidation là đường phổ biến |
| no-cache | `no-cache, max-age=300` | Không tái sử dụng response nếu chưa validate theo policy |
| no-store | `no-store, s-maxage=600` | Không được lưu để reuse |
| private | `private, max-age=300` | Private cache có thể dùng; shared không lưu toàn response |
| Vary | `Vary: Accept-Language`, nhiều locale | Không trả nhầm representation |
| 304 | Validator trùng sau hết hạn | Tái sử dụng body nếu metadata/điều kiện hợp lệ |
| Conditional 200 | ETag thay đổi | Cache nhận body/version mới |
| SWR | Age vượt lifetime ít nhưng trong stale window | Chỉ phục vụ stale nếu implementation/policy cho phép |
| Client request no-cache | Request yêu cầu validation | Không tự sửa response policy ở origin |

### Kiểm tra response headers của Spring MVC

Ví dụ MockMvc minh họa trên controller `PublicProductController` ở phần 17:

~~~java
mockMvc.perform(get("/api/public/products/{id}", 42L))
        .andExpect(status().isOk())
        .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                "public, max-age=30, s-maxage=180"))
        .andExpect(header().exists(HttpHeaders.ETAG));
~~~

Đoạn trên giả định test đã cấu hình MockMvc, bean/service trả `ProductView` hợp lệ và các static imports của MockMvc. **Test này chỉ xác minh origin gửi header đúng**, không chứng minh CDN/browsers đã thực thi TTL hay cache key chính xác.

### Kiểm thử một proxy/cache HTTP thực

1. Gọi GET để warm CDN cache; ghi response status, `Date`, `Age`, `ETag`, `Vary`, `Cache-Status` nếu có.
2. Gọi lại trong khoảng còn fresh; kiểm tra CDN/origin metrics, không chỉ header.
3. Cho response vượt `s-maxage`, quan sát conditional request và `304` hoặc `200`.
4. Thử hai ngôn ngữ và hai URL query khác nhau; đảm bảo không lẫn body.
5. Thử request có cookie/authorization; response riêng không được dùng chung ngoài phạm vi cho phép.
6. Đổi dữ liệu nguồn và thực hiện purge; đo thời gian tới khi mọi edge kiểm tra đều thấy phiên bản mới.
7. Giả lập origin lỗi; xác minh stale-if-error chỉ áp dụng khi policy và tính chất endpoint cho phép.
8. Đo cả khi Redis/Caffeine bên trong Spring vẫn còn v7 để thấy **HTTP revalidation không tự sửa backend stale**.

## 27. Case study: API catalog với CDN, Redis và Spring Boot

Một nền tảng bán hàng có:

- **Browser** nhận thông tin sản phẩm công khai.
- **CDN** đặt trước nhiều Spring Boot replicas.
- **Redis L2** làm cache chia sẻ giữa replicas, Caffeine L1 cho một số dữ liệu ít nhạy.
- **Database** làm nguồn dữ liệu chuẩn.

Hiện trạng: trang sản phẩm chạy nhanh nhưng một số người dùng còn thấy tên cũ sau khi cập nhật. Team phát hiện header:

~~~http
Cache-Control: public, max-age=30, s-maxage=300
Age: 250
ETag: "product-42-v7"
Expires: Tue, 01 Dec 2026 12:00:00 GMT
~~~

**Phân tích theo từng tầng:**

1. CDN có thể coi response **fresh** vì `s-maxage=300`, Age 250, còn khoảng 50 giây; không dùng Expires tương lai để kéo dài.
2. Browser nhận Age 250 **không có thêm 30 giây** freshness từ `max-age=30`; browser cần đánh giá response stale.
3. Người dùng vẫn có thể nhận v7 vì **CDN còn được phép phục vụ v7 trong thời lượng đã công bố**, nếu chưa purge và hợp đồng freshness chấp nhận điều đó.
4. Sau khi CDN revalidate, origin có thể vẫn HIT Redis v7; khi đó `ETag` mới được sinh từ snapshot cũ cũng có thể khiến revalidation xác nhận v7 sai **so với source**.
5. Nếu một Spring Boot instance có Caffeine local v7, chỉ DEL Redis không tự xóa bản sao trên instance đó.
6. Một response khác có `Age=0` nhưng body v7 cũng không chứng minh ứng dụng đã đọc database; origin có thể mới sinh HTTP response từ Redis stale.

**Kế hoạch sửa có kiểm soát:**

1. Phân loại endpoint: mô tả công khai được cache, giá chốt/giữ hàng không được quyết định bằng HTTP response stale.
2. Khi source commit v8, phát sự kiện invalidation tới Redis/Caffeine và CDN purge hoặc version-gate trong phạm vi cần thiết.
3. Với endpoint GET public, đặt ETag theo **representationVersion đáng tin**, có kế hoạch cập nhật `Vary` cho locale/schema.
4. Chọn thử `max-age=20`, `s-maxage=120` cho nội dung cho phép stale trong hai phút; đây là giá trị minh họa cần được đo.
5. Đặt giới hạn freshness đầu-cuối và kiểm thử race loader cũ phát lại v7.
6. Quan sát Age, CDN HIT/MISS, revalidation 304, source QPS, Redis QPS, p95/p99 và stale-read/version mismatch.
7. Kiểm thử purge failure, CDN PoP chưa hội tụ, Redis failover và app restart; bảo đảm không lộ dữ liệu riêng.
8. Chỉ tăng TTL khi hiệu quả QPS/latency chứng minh được và ngân sách stale vẫn đạt.

**Không chọn một con số `max-age` duy nhất để “giải quyết consistency”**: đường invalidation/validation và source version quan trọng không kém.

## 28. Bảng theo dõi vận hành cho cache HTTP

| Chỉ số | Quan sát ở lớp nào? | Câu hỏi |
| --- | --- | --- |
| Browser request/revalidation rate | Client/RUM hoặc test harness | Trình duyệt đang dùng private freshness hay gọi lại quá nhiều? |
| CDN HIT/MISS/bypass | CDN edge | `s-maxage` có giảm origin QPS không? |
| CDN `Age` histogram | Edge response samples | Response phục vụ thường có tuổi bao nhiêu? |
| Conditional GET và `304` | CDN → origin | ETag có tiết kiệm body khi stale không? |
| `Cache-Status`/provider header | Proxy/CDN | Response được xử lý HIT, miss, stale, revalidated ra sao? |
| Origin HTTP QPS | Spring Boot load balancer | CDN có giảm công việc ứng dụng không? |
| Redis GET/MISS/timeout | Redis/driver | Cache backend server-side có gây stale/tải nguồn? |
| Caffeine hit/eviction/GC | JVM | Local cache có gây áp lực heap không? |
| Source DB QPS | Database | Miss/304 có khiến query nguồn không cần thiết không? |
| Stale-read/source version mismatch | Endpoint + source sampling | Có trả v7 sau commit v8 vượt SLA không? |
| CDN purge success/lag | Control plane/edge probes | Bao lâu các PoP chuyển tới version mới? |
| API p95/p99 và 5xx | End-to-end | Lợi ích hiệu năng và lỗi khi cache outage? |

Một hệ thống có CDN HIT 98% nhưng stale-read vượt SLA hoặc rò rỉ dữ liệu người dùng **không phải là hệ thống cache tốt**. Cần đo cả **freshness, correctness, privacy và chi phí**.

Không dùng raw token, user ID, account ID hoặc query nhạy cảm làm label metric; tracing/sampling có kiểm soát thay cho metric cardinality cao.

## 29. Checklist thiết kế max-age, s-maxage, Age và Expires

~~~yaml
# Phiếu thiết kế minh họa, không phải cấu hình Spring/CDN chạy trực tiếp.
service: DATA_CACHING
chapter: Cache HTTP
endpoint: /api/public/products/{id}
classification: public-representation
freshness:
  browser: max-age=30
  shared: s-maxage=180
  expires: not-required-when-max-age-present
  age: propagated-and-observed
  staleReuse: only-when-explicitly-allowed
validators:
  etag: representation-version-aware
  conditionalGet: supported-and-tested
cacheKey:
  url: include-relevant-query-and-host
  vary: include-representation-dependent-request-fields
  tenantAuthorization: do-not-share-private-data
backend:
  caffeine: independent-ttl-and-invalidation
  redis: independent-ttl-and-invalidation
  source: authoritative-database
onSourceChange:
  sourceCommit: first
  publishInvalidation: reliable-when-required
  cdnPurge: when-freshness-contract-demands
  oldLoader: version-guard-when-required
measure:
  - current-age-and-freshness
  - cdn-hit-miss-and-304
  - origin-and-source-qps
  - api-p95-p99
  - stale-read-rate
  - purge-propagation-lag
  - privacy-isolation
~~~

Cần trả lời được các câu hỏi:

1. Đây là **response công khai hay cá nhân hóa**? CDN có được phép lưu không?
2. Browser cần freshness bao lâu? CDN cần bao lâu? Có chấp nhận khác nhau không?
3. `Age` có được kiểm tra theo **current age** và các header Date/upstream không?
4. `Expires` có thực sự tham gia tính freshness hay đang bị `max-age`/`s-maxage` ưu tiên?
5. Có `Vary`, query/host/tenant dimensions cần đưa vào cache key không?
6. ETag có đổi đúng khi representation, locale hoặc schema đổi không?
7. Sau khi source commit, đã xác định **những tầng nào phải invalidation** chưa?
8. CDN purge có thời gian hội tụ bao lâu? Event có thể mất hay đảo thứ tự không?
9. Redis/Caffeine có trả bản stale khiến origin sinh HTTP response mới không?
10. `max-age=0`, `no-cache` và `no-store` có được phân biệt trong code/test không?
11. Có cần revalidation `304` để giảm băng thông nhưng vẫn có freshness phù hợp không?
12. Khi origin lỗi, stale-while-revalidate hoặc stale-if-error có phù hợp loại endpoint không?
13. Đã đo Age/hit rate, p99, origin/source QPS, stale-read và các trường hợp rò rỉ dữ liệu chưa?

## 30. Câu hỏi tự kiểm tra

1. `max-age=120` có nghĩa browser được thêm 120 giây kể từ lúc vừa nhận response từ CDN không? Giải thích dựa trên Age.
2. `s-maxage` áp dụng với browser hay shared cache? Khi có cả `s-maxage` và `max-age`, lớp nào ưu tiên cái nào?
3. Response `max-age=60, s-maxage=300, Age=90` còn fresh ở CDN và browser không?
4. `Expires` khác `max-age` ở đơn vị và cách xác định freshness lifetime ra sao?
5. Có `max-age=30` và Expires sau một giờ thì directive nào được ưu tiên?
6. Vì sao `Age: 90` không thể tự trả lời “response còn tươi 90 giây”?
7. Date, apparent_age, response_delay và resident_time có vai trò gì trong current_age?
8. `max-age=0` khác `no-cache` và `no-store` ở đâu?
9. Một response stale có bị xóa khỏi ổ đĩa/CDN ngay lập tức không? Khi nào có thể revalidate?
10. ETag, If-None-Match và `304 Not Modified` phối hợp thế nào để tiết kiệm body?
11. Tại sao một `304` từ origin đang HIT Redis stale vẫn có thể gây lỗi nghiệp vụ?
12. `Vary: Accept-Language` ảnh hưởng việc tái sử dụng response thế nào?
13. Vì sao `Set-Cookie` không nên được xem là cơ chế bảo vệ tuyệt đối khỏi shared caching?
14. Nếu trang tài khoản bị đánh dấu `public, s-maxage=600`, rủi ro chính là gì?
15. Khi CDN Age=250, s-maxage=300 và max-age=30, browser có được cộng thêm 30 giây không?
16. Vì sao `@Cacheable` của Spring không tự áp `Cache-Control` cho HTTP response?
17. Tại sao Redis TTL 300 giây và CDN s-maxage 180 giây không cho phép suy rằng nguồn chỉ có thể stale 180 giây?
18. Khi CDN purge xong, điều gì có thể vẫn còn cache ở browser, Caffeine hoặc Redis?
19. Khi nào nên chọn URL hash và `immutable` thay vì cố purge các asset?
20. Dùng những metric nào để đánh giá một cấu hình HTTP caching thực sự tốt, ngoài HIT rate?
21. Hãy thiết kế phép thử xác minh response theo locale không bị trao nhầm và dữ liệu riêng không xuất hiện ở CDN.
22. Hãy giải thích một case response Age > max-age nhưng shared cache vẫn đang fresh theo s-maxage.

## 31. Kết luận: tách freshness lifetime, tuổi response và tính đúng đắn

**`max-age`** quy định **freshness lifetime tương đối** của response; **`s-maxage`** đặt lifetime riêng và được ưu tiên cho **shared caches**; **`Age`** cho biết tuổi response đã tích lũy, giúp xác định phần freshness còn lại; **`Expires`** cung cấp một **hạn tuyệt đối** khi không bị các chỉ dẫn tương đối ưu tiên. Cả bốn phục vụ quyết định tái sử dụng **HTTP representation**, không trực tiếp quyết định TTL của Caffeine/Redis hay tính đúng đắn của nguồn dữ liệu.

Hết freshness không đồng nghĩa entry phải bị xóa ngay: cache có thể revalidate bằng ETag/`304`, thay response hoặc dùng stale theo chính sách được phép. Ngược lại, một response vẫn fresh theo HTTP cũng có thể **sai về nghiệp vụ** nếu origin lấy dữ liệu cũ từ Redis/Caffeine hoặc nếu shared cache thiếu `Vary`, key/permission dimensions.

Trong **DATA_CACHING**, hãy gắn header HTTP với **phân loại endpoint**, triển khai cache key/TTL/eviction/invalidation chính xác ở mọi tầng, dùng source version và purge khi yêu cầu, đồng thời đo **Age, CDN HIT/MISS, conditional requests, source QPS, p95/p99 và stale-read**. Những quyết định nghiệp vụ cần tính đúng đắn mạnh phải được xác minh tại **nguồn có thẩm quyền**, không suy từ một cache HIT.

**Một chiến lược HTTP caching tốt không chỉ làm response nhanh hơn: nó giải thích được response đã sống bao lâu, vì sao được phép dùng lại và khi nào phải xác thực với nguồn để người dùng nhận đúng dữ liệu.**
