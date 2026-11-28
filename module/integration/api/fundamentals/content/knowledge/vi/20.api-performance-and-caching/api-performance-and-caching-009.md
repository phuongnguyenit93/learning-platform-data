# Khóa cache, query parameter và vai trò của Vary

Một API trả danh sách sản phẩm theo bộ lọc, trang và ngôn ngữ có thể được gọi hàng nghìn lần mỗi phút. Nếu những yêu cầu thực sự tương đương được phục vụ từ cache, hệ thống giảm số lượt truy vấn database, tiết kiệm tài nguyên và cải thiện độ trễ. Nhưng nếu cache vô tình coi **hai request có ý nghĩa khác nhau** là cùng một request, nó có thể trả **sai trang, sai ngôn ngữ, giá cũ hoặc dữ liệu của tổ chức khác**.

Ví dụ, hai request sau đều gửi tới endpoint danh sách sản phẩm nhưng yêu cầu các kết quả khác nhau:

~~~http
GET /v1/products?category=books&page=1&sort=price HTTP/1.1
Host: api.example.test
Accept-Language: vi
~~~

~~~http
GET /v1/products?category=books&page=2&sort=price HTTP/1.1
Host: api.example.test
Accept-Language: en
~~~

Nếu một tầng cache chỉ sử dụng đường dẫn **/v1/products** để tạo khóa, hai request sẽ va vào cùng entry. Nếu tầng cache đã phân biệt query nhưng bỏ qua ngôn ngữ mà representation phụ thuộc vào, kết quả vẫn có thể sai. Ngược lại, thêm *mọi* header và parameter vào key khiến nhiều request tương đương trở thành các entry riêng, giảm tỷ lệ cache hit và tăng chi phí bộ nhớ.

Bài học thuộc chương **Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên** của module **INTEGRATION_API_FUNDAMENTALS**. Khi thiết kế API như một hợp đồng giao tiếp giữa các hệ thống, cần hiểu **khóa cache (cache key)**, ngữ nghĩa của **query parameter**, vai trò của response header **Vary**, cũng như ranh giới bảo mật, tính mới và khả năng tương thích. Mục tiêu không phải “cache càng nhiều càng tốt” mà là **chỉ dùng lại response khi việc dùng lại vẫn đúng**.

## 1. Khóa cache xác định hai request có thể dùng chung kết quả hay không

**Cache key** là định danh để tầng cache lưu và tìm một response. Một cache hit chỉ có giá trị khi representation được lấy lại **phù hợp với request hiện tại**, còn đủ mới theo chính sách và người gọi được phép nhận nó.

Với HTTP cache tuân thủ cơ chế chuẩn, khóa chính thường dựa vào **request method và target URI**; thông tin trong **Vary** bổ sung điều kiện khớp của các request header. Các CDN, reverse proxy và application cache còn có thể dùng **quy tắc khóa riêng** được cấu hình, ví dụ chuẩn hóa query hoặc phân vùng theo tenant. Vì vậy cần phân biệt **ngữ nghĩa HTTP chuẩn** với **cấu hình cụ thể của hạ tầng**.

Một mô hình tư duy:

~~~text
Đối với HTTP GET có thể cache:
primary key   = method + target URI
               (scheme + authority/host + path + query)
secondary key = các request header có tên trong Vary
reuse allowed = policy lưu trữ + độ mới + kiểm tra quyền/phạm vi
~~~

Đây là **mô hình khái niệm**, không phải công thức bắt buộc áp dụng nguyên xi trong mọi reverse proxy hoặc thư viện cache. Có hệ thống tạo key nội bộ bằng chuỗi khác, nhưng yêu cầu cơ bản vẫn là **không gộp các request có kết quả hoặc quyền truy cập khác nhau**.

### 1.1. Cache có nhiều tầng

~~~mermaid
flowchart LR
    U[Client / Browser] --> B[Browser HTTP Cache]
    B --> C[CDN / Shared Cache]
    C --> R[Reverse Proxy]
    R --> A[Application Service]
    A --> K[Application Cache]
    A --> D[(Database)]
~~~

| Tầng cache | Thường dựa trên gì? | Ai có thể nhận dữ liệu? |
| --- | --- | --- |
| **Browser HTTP cache** | URI, method, Cache-Control, Vary và metadata HTTP | Người sử dụng môi trường trình duyệt/cache đó, theo chính sách |
| **CDN / shared proxy cache** | HTTP key cùng chính sách CDN về query, headers, cookies, TTL | Nhiều client qua cùng cache; rủi ro rò dữ liệu cao hơn nếu cấu hình sai |
| **Reverse proxy nội bộ** | Cấu hình key và policy tại gateway/proxy | Nhiều caller/tenant nếu không phân vùng |
| **Application cache** | Key do code xây dựng, ví dụ product ID, locale, tenant | Tùy ứng dụng; không tự hiểu HTTP Vary trừ khi được triển khai |
| **Database/query cache** | Query, tham số hoặc cơ chế riêng của tầng dữ liệu | Phụ thuộc quyền dữ liệu và vòng đời kết nối |

**Vary là cơ chế của HTTP response**, không phải một lệnh tự động cấu hình Redis key. Nếu ứng dụng dùng cache riêng chỉ với key **product:123**, header Vary ở response **không tự sửa lỗi đó**; code tạo application cache key vẫn phải xét locale, tenant, currency và các yếu tố ảnh hưởng nội dung.

### 1.2. Ba điều kiện trước khi tái sử dụng response

1. **Khớp request:** method, URI/query và các request header liên quan được so khớp đúng.
2. **Được phép lưu và còn dùng được:** response không bị cấm lưu theo Cache-Control và các quy tắc áp dụng; nó còn fresh hoặc được phép dùng theo cơ chế stale/revalidation tương ứng.
3. **Không vi phạm bảo mật hoặc ngữ nghĩa:** dữ liệu không bị trả cho sai danh tính/tenant, không bỏ qua quyền truy cập hoặc các điều kiện nghiệp vụ đòi hỏi dữ liệu mới.

Một cache key “duy nhất” không giải quyết được việc response **không nên được chia sẻ**. Ngược lại, một response công khai và còn fresh vẫn có thể bị trả sai nếu key gộp hai query không tương đương.

## 2. Query parameter là một phần của URI, không phải thông tin phụ có thể bỏ qua

Với HTTP GET, **target URI bao gồm query string**. Do đó, các request sau thường có khóa chính khác nhau trong một HTTP cache tiêu chuẩn:

~~~http
GET /v1/orders?status=paid&page=1 HTTP/1.1
Host: api.example.test
~~~

~~~http
GET /v1/orders?status=paid&page=2 HTTP/1.1
Host: api.example.test
~~~

Nếu CDN được cấu hình **bỏ qua query string**, cả hai có thể dùng cùng cache entry mặc dù trang dữ liệu khác nhau. Đây là một lỗi cache key nghiêm trọng, không phải “tối ưu” hợp lệ.

### 2.1. Phân loại tham số theo ảnh hưởng tới response

| Query parameter | Ví dụ | Ảnh hưởng điển hình | Có được bỏ khỏi key? |
| --- | --- | --- | --- |
| **Bộ lọc** | status=paid, category=books | Tập bản ghi | **Không**, nếu làm thay đổi kết quả |
| **Phân trang** | page=2, limit=50, cursor=abc | Phần dữ liệu được trả | **Không** |
| **Sắp xếp** | sort=price, order=desc | Thứ tự bản ghi và trang | **Không** |
| **Tìm kiếm** | q=wireless | Tập và thứ tự kết quả | **Không** |
| **Mở rộng dữ liệu** | include=reviews, expand=details | Trường và quan hệ được trả | **Không** |
| **Chọn trường** | fields=id,name | Hình dạng representation | **Không** |
| **Ngôn ngữ được chọn bằng query** | lang=vi | Chuỗi được địa phương hóa | **Không** |
| **Tiền tệ được chọn bằng query** | currency=VND | Giá trị hoặc định dạng | **Không** |
| **Snapshot / thời điểm** | as_of=2026-11-27 | Trạng thái dữ liệu được yêu cầu | **Không** nếu kết quả phụ thuộc tham số |
| **Theo dõi chiến dịch** | utm_source=newsletter | Có thể chỉ dùng để đo nguồn truy cập | **Chỉ có thể** khi chắc chắn không đổi response, quyền hoặc side effect |
| **Tham số vô nghĩa/không hỗ trợ** | foo=bar | Phụ thuộc cách server xử lý | Phải có contract rõ: từ chối, bỏ qua hay sử dụng |

Đừng phân loại **utm_source** mặc nhiên là an toàn để xóa: nếu backend dùng nó để chọn banner, giá hoặc điều kiện khuyến mãi, nó **có ảnh hưởng nội dung** và phải nằm trong key. Quy tắc bỏ tham số phải dựa trên hợp đồng thực tế của endpoint, không chỉ dựa vào tên tham số.

### 2.2. Query order, encoding và giá trị trùng

Hai URI này có thể dẫn tới cùng tập dữ liệu trong một ứng dụng:

~~~text
/v1/products?category=books&sort=price
/v1/products?sort=price&category=books
~~~

Nhưng URI ở dạng chuỗi **khác nhau**, nên cache có thể lưu thành hai entry nếu không chuẩn hóa. Chuẩn hóa thành một dạng chính tắc (*canonical*) có thể giúp tăng cache hit, **nếu server thật sự coi hai dạng tương đương**.

Cần đặc biệt thận trọng với:

~~~text
?tag=a&tag=b
?tag=b&tag=a
?tag=a,b
?q=hello+world
?q=hello%20world
?name=Mai&name=Lan
?name=Lan
~~~

Trong URL query, ý nghĩa của thứ tự, dấu cộng, mã percent-encoding và tham số trùng tên **phụ thuộc cách parse/hợp đồng của ứng dụng**. Chẳng hạn một framework lấy giá trị đầu tiên, framework khác lấy giá trị cuối, còn ứng dụng khác diễn giải thành danh sách. Nếu CDN chuẩn hóa hoặc loại trùng theo cách khác origin, **cache poisoning hoặc trả sai dữ liệu** có thể xuất hiện.

Một quy tắc an toàn là **chỉ chuẩn hóa khi có bằng chứng các request tương đương trong toàn bộ stack** — từ edge, gateway, router, validator đến application. Không tự sắp xếp lại một tham số nhiều giá trị nếu thứ tự của nó ảnh hưởng kết quả.

### 2.3. Giá trị mặc định và tham số bị bỏ qua

Giả sử contract định nghĩa:

~~~text
GET /v1/products                -> sort=name, limit=25
GET /v1/products?sort=name      -> sort=name, limit=25
GET /v1/products?limit=25       -> sort=name, limit=25
~~~

Nếu ba request thật sự tương đương, server có thể canonicalize ở một tầng hoặc tạo internal key chung. Tuy nhiên, cần cân nhắc **khả năng thay đổi giá trị mặc định theo phiên bản API**. Nếu mặc định limit đổi từ 25 lên 50, cache key/chính sách invalidation phải tránh dùng lại representation cũ dưới nghĩa mới.

Với tham số unknown, hãy chọn chính sách có chủ đích:

- **Từ chối** tham số không hỗ trợ, thường dễ phát hiện typo của client và đơn giản hóa cache key.
- **Bỏ qua** tham số không hỗ trợ theo hợp đồng rõ, sau đó canonicalize nếu tất cả tầng thống nhất.
- **Chấp nhận tham số mở rộng** chỉ khi có cách biểu diễn key và phân quyền tương ứng.

Không để CDN âm thầm bỏ qua tham số mà origin lại sử dụng để xác định dữ liệu.

## 3. Vary là gì? Header phản hồi nói cache phải xét thêm header yêu cầu nào

**Vary** là response header cho biết những **request header** nào có ảnh hưởng đến lựa chọn representation, ngoài method và target URI. Khi cache có một response lưu kèm Vary, nó chỉ được dùng để đáp ứng request sau nếu các điều kiện so khớp header tương ứng được đáp ứng theo HTTP caching semantics.

Ví dụ một endpoint trả tên sản phẩm bằng ngôn ngữ yêu cầu:

~~~http
GET /v1/products/sku_101 HTTP/1.1
Host: api.example.test
Accept-Language: vi
Accept-Encoding: gzip
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding

<gzip-compressed-json-bytes>
~~~

Response này là ví dụ **dữ liệu sản phẩm công khai**; body được ký hiệu là byte gzip để không nhầm với JSON văn bản chưa nén. **Vary** yêu cầu cache chú ý **Accept-Language** và **Accept-Encoding** từ request. Nếu client sau gửi Accept-Language: en, cache không được lấy ngay phiên bản tiếng Việt để đáp ứng chỉ vì cùng URI.

### 3.1. Vary được ghi ở response, tên trường là request header

~~~text
Request tới origin: Accept-Language: vi
Origin trả về:     Vary: Accept-Language

Cache lưu:         URI + thông tin request có Accept-Language: vi
Request kế tiếp:   Accept-Language: en
Kết quả:           Không khớp biến thể vi; cần chọn/lấy biến thể en
~~~

**Không phải client gửi header Vary để “yêu cầu cache phân tách”.** Chính server trả Vary để mô tả cách nó đã chọn representation. Cache xử lý Vary theo thông tin của response được lưu.

### 3.2. Các header thường cần xem xét

| Request header làm thay đổi representation | Khi nào có thể đưa vào Vary? | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| **Accept-Language** | Server chọn bản địa hóa theo ngôn ngữ | Dùng nhầm bản tiếng Việt/Anh |
| **Accept-Encoding** | Có phiên bản nén gzip/br và không nén | Gửi representation nén không phù hợp với client |
| **Accept** | API có nhiều content type cùng URI theo content negotiation | Gửi JSON cho client yêu cầu dạng khác |
| **Origin** | CORS response thay đổi Access-Control-Allow-Origin theo origin được phép | CORS metadata có thể áp dụng sai origin |
| **Một custom header đáng tin** | Representation thực sự thay đổi theo header đã được xác thực/chuẩn hóa | Dùng nhầm phiên bản dữ liệu giữa các ngữ cảnh |

Không cần Vary mọi header client gửi. **User-Agent**, **X-Request-Id**, trace ID hoặc timestamp riêng thường không nên đưa vào Vary nếu chúng không thực sự quyết định representation; làm vậy có thể khiến gần như mọi request thành một biến thể riêng và phá hiệu quả cache.

### 3.3. Vary không bao gồm query parameter

Điểm dễ nhầm:

~~~text
GET /v1/products?category=books&page=1
GET /v1/products?category=books&page=2
~~~

Hai request **đã khác target URI vì query**. **Vary không phải công cụ khai báo query key**, và một giá trị như **Vary: page** không yêu cầu HTTP cache tách theo tham số **page**. Nếu origin cần hai trang khác nhau, cấu hình CDN phải giữ/query đúng tham số khi tạo primary key.

Tương tự, **Vary: Accept-Language** không sửa được cấu hình CDN đã loại bỏ **page** khỏi URI key; cần giải quyết cả **primary key** và **secondary selection**.

### 3.4. Vary: * và giới hạn tái sử dụng

~~~http
Vary: *
~~~

Dấu sao nói cache không thể xác định tính tương đương bằng các trường header được liệt kê. Theo cơ chế HTTP caching, một stored response có **Vary: *** không được sử dụng để đáp ứng request kế tiếp dựa trên phép match thông thường. Đây không phải cách tối ưu hóa phân vùng theo tất cả header. Dùng **Vary: *** khi thực sự cần biểu diễn việc lựa chọn không thể tái dùng an toàn theo những tiêu chí thông thường; không xem nó là giải pháp thay thế cho **Cache-Control: no-store** đối với nội dung nhạy cảm.

### 3.5. Vary chỉ mô tả biến thể, không cấp quyền truy cập

Nếu cùng URI /v1/me trả thông tin của người dùng khác nhau, việc chỉ thêm:

~~~http
Vary: Authorization
~~~

**không phải chiến lược bảo mật đủ mạnh**. Một shared cache vẫn cần tuân thủ các quy định caching với request có Authorization, cấu hình chính xác, chính sách chia sẻ phù hợp và không để sai khác ở quyền. Nếu dữ liệu riêng tư **không được lưu**, nên trả **Cache-Control: no-store**. Nếu cho phép **browser lưu riêng nhưng không cho shared cache dùng lại**, có thể cân nhắc **private** với lifetime hợp lý khi đã đánh giá rủi ro. **Vary không biến dữ liệu cá nhân thành dữ liệu công khai**.

## 4. Ví dụ tổng hợp: query và Vary phối hợp chọn đúng representation

Một API danh mục công khai cho phép lọc và sắp xếp bằng query, đồng thời chọn ngôn ngữ và encoding bằng request header:

~~~http
GET /v1/catalog?category=books&sort=price&limit=2 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip
~~~

Origin có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding

<gzip-compressed-json-bytes>
~~~

Để diễn giải các biến thể, xét cùng một endpoint:

| Request | Query string | Accept-Language | Accept-Encoding | Có thể dùng nguyên entry tiếng Việt/gzip ở trên? |
| --- | --- | --- | --- | --- |
| A | category=books&sort=price&limit=2 | vi | gzip | **Có thể**, nếu fresh và thỏa các điều kiện cache khác |
| B | category=books&sort=price&limit=2 | en | gzip | **Không**, khác trường Vary ngôn ngữ |
| C | category=books&sort=price&limit=2 | vi | identity | **Không** đối với entry được nén gzip nếu không có biến thể/thao tác chuyển mã hợp lệ |
| D | category=music&sort=price&limit=2 | vi | gzip | **Không**, target URI/query khác |
| E | category=books&sort=name&limit=2 | vi | gzip | **Không**, cách sắp xếp khác |
| F | category=books&sort=price&limit=3 | vi | gzip | **Không**, số lượng phần tử khác |

Từ bảng này có thể thấy **query tách nội dung yêu cầu**, còn **Vary tách các phiên bản của cùng một URI theo request header**. Cache hit thực tế còn phụ thuộc phương thức, freshness, Cache-Control, quyền, chính sách CDN và các điều kiện khác.

### 4.1. Khi ngôn ngữ nằm trong query thì sao?

Nếu API chuyển sang:

~~~http
GET /v1/catalog?category=books&lang=vi HTTP/1.1
~~~

thì **lang=vi đã nằm trong URI** và phải được xem khi tạo key. Nếu origin **không dùng Accept-Language nữa**, Vary: Accept-Language thường không cần thiết cho nội dung đó. Đừng vừa đưa locale vào URI, vừa vary trên Accept-Language mà không có lý do; điều này dễ tạo quá nhiều biến thể dù response giống nhau.

Ngược lại, nếu **lang** chỉ là giá trị ưu tiên và server vẫn dùng Accept-Language khi lang không có, cần phân biệt hai trường hợp:

- **Có lang trong query:** representation được quyết định theo lang, không phụ thuộc Accept-Language nếu hợp đồng định nghĩa như vậy.
- **Không có lang:** representation có thể phụ thuộc Accept-Language, nên response tương ứng cần metadata Vary đúng.

Một quy tắc tương tự áp dụng khi endpoint hỗ trợ **currency** qua query và **Accept-Currency** hoặc custom request header: phải định nghĩa **thứ tự ưu tiên** giữa các nguồn lựa chọn và tránh key thiếu một yếu tố còn được origin sử dụng.

### 4.2. Chỉ khai báo Vary khi thật sự cần

Nếu endpoint **/v1/catalog** trả nội dung giống nhau bất kể Accept-Language, thêm **Vary: Accept-Language** là một gánh nặng không cần thiết. Ví dụ header của browser thường chứa nhiều biến thể:

~~~text
Accept-Language: vi-VN,vi;q=0.9,en;q=0.8
Accept-Language: vi,en;q=0.9
Accept-Language: vi
~~~

Server có thể chọn cùng bản tiếng Việt cho ba giá trị trên, nhưng cache không chắc tự biết ba request là tương đương. Nó có thể lưu nhiều entry. **Chuẩn hóa ngôn ngữ được chọn thành số phiên bản nhỏ và có contract rõ** giúp giảm phân mảnh; có thể dùng một URI theo ngôn ngữ, hoặc một lớp cache nội bộ key theo locale đã được xác định. Nếu dùng HTTP Vary trực tiếp, phải tôn trọng cách so khớp header theo chuẩn và khả năng của hạ tầng thực tế.

### 4.3. Tránh đưa nội dung không liên quan vào key

Những header như:

~~~http
X-Request-Id: 4c19b26d-9ad3-4e26-963d-77a3819758c7
Traceparent: 00-<trace-id>-<span-id>-01
~~~

thường là metadata quan sát, không phải tiêu chí chọn dữ liệu. Nếu dùng chúng trong key hoặc Vary, mỗi request tạo một biến thể mới, làm giảm cache hit gần về 0. **Không đưa request ID, trace ID, thời gian hiện tại hoặc nonce vào key** trừ khi có lý do ứng dụng thực sự buộc representation phải thay đổi theo chúng; khi đó cũng cần cân nhắc có nên cache response hay không.

## 5. Cache-Control quyết định có được lưu, dùng chung và dùng lại khi nào

**Khóa đúng là cần thiết nhưng chưa đủ.** Response còn cần chính sách caching phù hợp về tính công khai, thời gian fresh, revalidation và stale. Hai response giống key vẫn không được tự dùng lại nếu response không được phép lưu hoặc đã hết freshness mà chưa có điều kiện sử dụng.

### 5.1. Các chỉ thị HTTP cache thường gặp

| Chỉ thị | Ý nghĩa chính | Lưu ý |
| --- | --- | --- |
| **Cache-Control: public** | Response có thể được lưu bởi shared cache, nếu các điều kiện khác phù hợp | Không dùng tùy tiện với dữ liệu cá nhân hoặc response tùy quyền |
| **Cache-Control: private** | Response chỉ dành cho private cache, không để shared cache lưu theo HTTP semantics | Browser vẫn có thể lưu nếu không bị directive khác cấm |
| **Cache-Control: no-store** | Cache không được lưu request/response theo quy định HTTP tương ứng | Hữu ích với dữ liệu nhạy cảm; không đảm bảo xóa mọi bản sao ngoài cache |
| **Cache-Control: no-cache** | Cho phép lưu nhưng **phải xác minh lại** với origin trước khi dùng response lưu để đáp ứng yêu cầu | Không đồng nghĩa no-store |
| **max-age=N** | Freshness lifetime tối đa cho các cache áp dụng | Fresh trong N giây không có nghĩa dữ liệu nguồn không đổi |
| **s-maxage=N** | Freshness lifetime dành cho shared cache | Có các hệ quả HTTP riêng, cần cấu hình cẩn trọng với Authorization |
| **must-revalidate** | Khi response stale, không được dùng lại mà không revalidate thành công theo quy tắc áp dụng | Không ngăn lưu trữ |
| **stale-while-revalidate=N** | Có thể dùng response stale trong khoảng cho phép và xác minh lại ở nền | Có nguy cơ trả dữ liệu cũ; chỉ dùng khi nghiệp vụ chấp nhận |
| **stale-if-error=N** | Cho phép trả dữ liệu cũ trong một khoảng giới hạn khi gặp lỗi tương ứng | Không phù hợp nếu dữ liệu cũ gây sai quyết định quan trọng |

Ví dụ tài nguyên danh mục công khai thay đổi ít:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-while-revalidate=30
Vary: Accept-Language, Accept-Encoding
Content-Type: application/json
~~~

Response có thể được tái sử dụng khi fresh theo chính sách. Với chỉ thị **stale-while-revalidate**, cache hỗ trợ có thể phục vụ bản đã stale trong khoảng được phép, đồng thời revalidate. **Không phải mọi HTTP cache hoặc CDN đều hỗ trợ chỉ thị mở rộng giống nhau**; cần kiểm tra cấu hình và phiên bản hạ tầng.

### 5.2. Tài nguyên công khai và tài nguyên cá nhân

Ví dụ dữ liệu sản phẩm công khai có thể:

~~~http
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
~~~

Nhưng endpoint tài khoản:

~~~http
GET /v1/me HTTP/1.1
Authorization: Bearer <access-token>
~~~

có thể cần:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
~~~

Đây là lựa chọn bảo thủ khi dữ liệu cá nhân hoặc quyền đang thay đổi không nên nằm trong cache. Nếu sản phẩm có yêu cầu cache ở browser cho dữ liệu riêng, phải đánh giá riêng **private, TTL, đăng xuất, xóa cache, thay đổi quyền và môi trường thiết bị dùng chung**. Không coi việc thiếu **public** là đảm bảo tuyệt đối response không thể bị lưu tại mọi tầng.

**Lưu ý quan trọng về Authorization:** HTTP shared caching có các điều kiện riêng khi request mang Authorization; một số directive phản hồi có thể cho phép dùng shared cache trong những điều kiện cụ thể. Vì vậy không được đơn giản suy rằng “có Authorization thì CDN không bao giờ cache”, càng không nên thêm public/s-maxage để cải thiện hit ratio mà chưa chứng minh representation **giống nhau và được phép chia sẻ**.

### 5.3. Dữ liệu có thể stale: công bố ranh giới

| Dữ liệu | Có thể cân nhắc cache? | Điều cần công bố |
| --- | --- | --- |
| Danh mục công khai ít đổi | Có, TTL phù hợp | Độ trễ cập nhật và cơ chế invalidation |
| Ảnh/tài sản phiên bản hóa | Có, TTL dài nếu URL bất biến | Khi nào đổi URL, version hoặc fingerprint |
| Kết quả tìm kiếm công khai | Có điều kiện | Bộ lọc, ngôn ngữ, độ mới của index, thứ tự |
| Giá bán, tồn kho | Phụ thuộc nghiệp vụ | Giá trị snapshot hay giá giao dịch cuối? Khi nào phải xác nhận lại? |
| Tình trạng thanh toán | Thường cần dữ liệu có thẩm quyền | Không quyết định hoàn tất thanh toán chỉ từ cache cũ |
| Quyền truy cập hoặc vai trò | Cần đặc biệt thận trọng | Thu hồi quyền, TTL và cập nhật invalidation |
| Báo cáo theo tenant | Có thể cache nội bộ riêng | Tenant, role, as_of, thời hạn và mức chia sẻ |

Nếu giá được cache 60 giây nhưng client đặt hàng ở giây 59, **server vẫn phải kiểm tra giá giao dịch thực tế theo quy tắc nghiệp vụ**, không coi response danh mục đã cache là ủy quyền thu một số tiền bất kỳ.

## 6. Revalidation: ETag/304 vẫn phải dùng đúng key và Vary

Khi response đã stale, cache có thể xác minh lại bằng HTTP conditional request. Ví dụ:

~~~http
GET /v1/catalog?category=books HTTP/1.1
Accept-Language: vi
If-None-Match: W/"books-vi-v7"
~~~

Origin có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: W/"books-vi-v7"
Cache-Control: public, max-age=60
Vary: Accept-Language
~~~

**304 Not Modified** không chứa body representation mới; nó cho biết điều kiện yêu cầu kiểm chứng được đáp ứng theo ngữ nghĩa HTTP và cho phép cache cập nhật metadata của response lưu phù hợp. Đây **không phải** câu trả lời “tất cả phiên bản ngôn ngữ hoặc tất cả query đã được xác minh”.

### 6.1. Validator không thay cache key

**ETag** đại diện cho một phiên bản representation theo quy tắc của origin; **If-None-Match** là điều kiện mà client/cache gửi khi xác minh. ETag không phải trường thay thế **category**, **lang** hoặc **tenant** trong key.

Một sai lầm là tạo một ETag toàn cục “catalog-v7” rồi dùng chung cho tiếng Anh và tiếng Việt dù body khác nhau. Với HTTP conditional request, validator cần phản ánh đúng representation và cách origin lựa chọn nội dung. Nếu có content coding khác nhau, **strong ETag phải phân biệt các byte representation khác nhau**; weak ETag có thể dùng khi các bản thể hiện tương đương về mặt ngữ nghĩa theo quy tắc của HTTP validator.

Ví dụ:

~~~text
GET /catalog?category=books + Accept-Language: vi
  -> Vary: Accept-Language
  -> ETag: W/"books-vi-v7"

GET /catalog?category=books + Accept-Language: en
  -> Vary: Accept-Language
  -> ETag: W/"books-en-v7"
~~~

Hai ETag khác nhau giúp minh họa các phiên bản riêng. **Đây là giá trị minh họa**, không phải công thức ETag bắt buộc. ETag không nhất thiết chứa locale ở dạng đọc được; server có thể dùng hash hoặc version ID tùy hợp đồng.

### 6.2. Nếu request header thay đổi thì không dùng 304 để che sai biến thể

Giả sử client trước đó có bản tiếng Việt và gửi If-None-Match tương ứng, nhưng lần sau đổi Accept-Language: en. Origin cần xét representation **được chọn cho request hiện tại** khi xử lý điều kiện. Nó không nên trả 304 chỉ vì “bản tiếng Việt chưa đổi” nếu client đang yêu cầu bản tiếng Anh khác.

Tương tự, nếu query chuyển từ **page=1** sang **page=2**, cache không được tái sử dụng metadata hoặc body của page=1. Việc dùng ETag/304 để tiết kiệm băng thông **không sửa được lỗi định danh representation**.

### 6.3. Last-Modified/If-Modified-Since

Ngoài ETag, HTTP hỗ trợ validator dựa trên thời gian như **Last-Modified** và conditional request **If-Modified-Since**. Chúng có thể hữu ích với nội dung ít thay đổi nhưng có độ chính xác thời gian hạn chế hơn một số cơ chế version. Dù dùng cách nào, vẫn phải bảo đảm **cùng tài nguyên và cùng biến thể đã được chọn**; không lấy timestamp cập nhật toàn bộ database để giả định mọi query và mọi locale đều bất biến.

## 7. Ranh giới tenant, danh tính và dữ liệu nhạy cảm

Một kết quả cache hit sai giữa hai tenant là vấn đề **bảo mật và quyền riêng tư**, không chỉ là lỗi hiệu năng.

Ví dụ:

~~~http
GET /v1/orders?status=paid HTTP/1.1
Authorization: Bearer <token-of-org-sun>
~~~

~~~http
GET /v1/orders?status=paid HTTP/1.1
Authorization: Bearer <token-of-org-moon>
~~~

Hai request có cùng method và URI, nhưng cần trả **hai tập đơn hàng khác nhau**. Nếu dùng CDN/shared cache mặc nhiên cho response của request đầu rồi trả lại ở request sau, hệ thống có thể làm lộ toàn bộ danh sách tổ chức A cho tổ chức B.

### 7.1. Khả năng cache không thay thế kiểm tra quyền

Các phương án cần phân biệt:

| Chiến lược | Khi nào phù hợp? | Điều kiện bắt buộc |
| --- | --- | --- |
| **Không lưu response cá nhân** | Dữ liệu nhạy cảm, quyền thay đổi, rủi ro chia sẻ | Cache-Control no-store và không có cache nội bộ tự ý chia sẻ |
| **Private browser cache** | Dữ liệu riêng nhưng được phép lưu trên thiết bị theo chính sách | Directive private, TTL và khả năng xóa/invalidate; xét thiết bị dùng chung |
| **Application cache theo tenant** | Dữ liệu nhiều request trong một tenant có thể dùng lại | Key gắn tenant đã được xác thực; kiểm tra quyền trước khi trả |
| **Application cache theo tenant + quyền** | Các vai trò nhìn thấy tập/trường khác nhau | Key theo role/scope hoặc lọc lại quyền trên dữ liệu trung tính trước khi trả |
| **Shared public cache** | Representation giống nhau cho mọi caller được phép | Chứng minh không có thông tin cá nhân/tenant và cấu hình shared caching đúng |

Một key nội bộ như:

~~~text
orders:status=paid
~~~

không đủ cho tập dữ liệu đa tenant. Một dạng phân vùng có thể là:

~~~text
orders:tenant=org_sun:status=paid:page=1
orders:tenant=org_moon:status=paid:page=1
~~~

Tuy vậy, **tenant vẫn chưa đủ nếu user trong cùng tổ chức có quyền khác nhau**. Ví dụ người dùng thường chỉ được xem đơn của bộ phận mình, còn quản trị viên xem mọi đơn. Cache có thể lưu **dữ liệu trung tính** và áp dụng kiểm tra quyền sau khi lấy; hoặc key phản ánh quyền một cách đúng đắn. Nếu quyền vừa bị thu hồi, phải hiểu TTL/invalidation và tính kịp thời của quyết định authorization.

### 7.2. Tenant ID do client gửi không thể tự dùng làm ranh giới tin cậy

Nếu ứng dụng chấp nhận header:

~~~http
X-Organization-Id: org_sun
~~~

server phải kiểm tra caller **được phép hoạt động trong org_sun**. Không được cho phép client thay header thành org_moon rồi dựa vào giá trị đó để đọc cache của org_moon. **Thêm Vary: X-Organization-Id không tự xác thực quyền và không ngăn giả mạo header**.

Nếu gateway đáng tin gắn tenant context sau khi đã xác minh danh tính, cần loại bỏ header tùy ý từ client trước khi tin nó, và bảo vệ ranh giới tin cậy giữa gateway và backend. Đối với một response cá nhân, sử dụng Cache-Control không chia sẻ vẫn thường an toàn và đơn giản hơn tạo vô số variant theo header.

### 7.3. Cookie, Authorization và Vary: Cookie

**Cookie** có thể chứa session ID hoặc dữ liệu phiên. **Vary: Cookie** bảo cache phân biệt request theo header Cookie, nhưng:

- Header Cookie có thể chứa nhiều giá trị thay đổi thường xuyên, gây **phân mảnh cache cực lớn**.
- Không phải mọi cookie đều ảnh hưởng representation; một cookie analytics không nên trở thành yếu tố key nếu dữ liệu thực sự công khai.
- Nếu cookie chứa session ID, việc cache dữ liệu người dùng trong shared cache vẫn cần chính sách lưu trữ/chia sẻ đúng và ranh giới quyền vững chắc.
- Việc xóa cookie trên client hoặc đăng xuất không tự xóa mọi entry đã lưu trong hệ thống.

Do vậy, **không dùng Vary: Cookie như giải pháp duy nhất để bảo vệ dữ liệu session**. Với endpoint nhạy cảm hãy xem xét private/no-store, còn với nội dung công khai hãy loại tác động của cookie không liên quan khỏi lựa chọn representation ở origin, và bảo đảm CDN không cache nhầm phản hồi dành riêng cho user.

### 7.4. Token và dữ liệu cá nhân không nên nằm trong query string

Không truyền bearer token, session ID hay secret qua:

~~~text
GET /v1/reports?access_token=<secret>
~~~

trừ khi một giao thức được thiết kế chuyên biệt có cơ chế xử lý rủi ro tương ứng. Query xuất hiện trong URI và có thể lọt vào log, browser history, analytics, referrer hoặc hệ thống quan sát. Nếu secret tham gia cache key, nó còn làm phân mảnh cache và đưa dữ liệu bí mật vào hệ thống vận hành cache. Nên dùng cơ chế xác thực được thiết kế cho API và policy lưu response phù hợp.

**Kết luận bảo mật:** Chia sẻ cache chỉ được chấp nhận nếu **mọi caller nhận cùng representation đều được phép thấy nó**. Nếu điều kiện này khó chứng minh, ưu tiên không chia sẻ thay vì cố cải thiện cache hit bằng Vary phức tạp.

## 8. Cấu hình CDN: bao gồm, loại bỏ và chuẩn hóa query parameter

CDN và reverse proxy thường cho phép tùy chỉnh:

- Query string có nằm trong cache key hay không.
- Bao gồm **tất cả** hay chỉ **một danh sách cho phép** các query parameter.
- Sắp xếp query parameter theo thứ tự ổn định.
- Header nào được đưa vào key hoặc được forward đến origin.
- Cookie nào ảnh hưởng đến key.
- TTL tại edge, cách xử lý Cache-Control và chiến lược purge/invalidation.
- Response nào được lưu: method, status, kích thước, xác thực, các điều kiện bypass.

**Những cấu hình này không giống nhau ở mọi CDN**. Có sản phẩm tôn trọng Vary hoàn toàn theo HTTP caching, có sản phẩm yêu cầu cấu hình cache key/header riêng hoặc mặc định chỉ hỗ trợ một tập header. Vì vậy **không thể chỉ nhìn origin trả Vary đúng mà kết luận edge đã phân tách mọi biến thể đúng**. Phải đọc tài liệu và kiểm thử hành vi triển khai thực tế.

### 8.1. Ba chiến lược xử lý query

| Chiến lược CDN | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Giữ tất cả query parameter** | Ít nguy cơ bỏ nhầm tham số thực sự ảnh hưởng response | Phân mảnh cache bởi tham số theo dõi hoặc request noise |
| **Chỉ bao gồm allowlist đã kiểm chứng** | Tối ưu số biến thể nếu hợp đồng rõ | Bỏ sót tham số mới hoặc tham số ẩn làm gộp dữ liệu khác nhau |
| **Bỏ qua toàn bộ query** | Key đơn giản; phù hợp rất ít tài nguyên không dùng query | Nguy hiểm với API có filter, pagination, locale, signed query hoặc lựa chọn tài nguyên |

Ví dụ:

~~~text
Origin:
  GET /v1/catalog?category=books&sort=price&page=2
  GET /v1/catalog?category=books&sort=name&page=2

CDN key cấu hình SAI:
  /v1/catalog

CDN key cấu hình phù hợp hơn:
  /v1/catalog?category=books&page=2&sort=price
  /v1/catalog?category=books&page=2&sort=name
~~~

Nếu CDN key canonicalize query bằng cách sắp xếp thứ tự, cần bảo đảm origin đã định nghĩa các tham số liên quan là **không phụ thuộc thứ tự**. Quan trọng hơn, **các tham số origin dùng để trả dữ liệu phải tham gia cùng quyết định tạo key**, không chỉ có mặt khi được forward.

### 8.2. Forward tới origin và đưa vào cache key là hai quyết định khác nhau

Một CDN có thể:

1. **Forward một query/header** đến origin để origin đọc.
2. **Không đưa query/header đó vào cache key**.

Đây là kết hợp nguy hiểm nếu origin dùng giá trị để thay đổi body. Ví dụ CDN forward **currency=USD** và **currency=VND** nhưng bỏ currency khỏi key. Response giá USD đầu tiên được cache, sau đó người dùng hỏi VND có thể nhận giá USD.

Ngược lại, nếu CDN đưa một header vào key nhưng **không forward** cho origin, các entry sẽ bị chia nhỏ theo header mà response có thể vẫn giống nhau. Tối ưu đúng cần xem **cả policy tạo key, policy forward và logic origin**.

### 8.3. Ví dụ thay đổi contract làm xuất hiện lỗi cache mới

Ban đầu endpoint chỉ dùng:

~~~text
GET /v1/catalog?category=books
~~~

CDN được cấu hình allowlist query chỉ gồm **category**. Phiên bản API mới thêm:

~~~text
GET /v1/catalog?category=books&price_tier=wholesale
~~~

Nếu đội phát triển chỉ cập nhật origin mà không cập nhật cache policy, người dùng bán lẻ có thể nhìn nhầm representation **wholesale** hoặc ngược lại. Nếu **price_tier** còn liên quan đến quyền giá, đây là vấn đề **phân quyền và kinh doanh** nghiêm trọng.

Vì vậy, khi thêm một query parameter có ảnh hưởng representation, checklist release phải bao gồm **CDN cache key, invalidation, TTL, OpenAPI và test chéo biến thể**. Nếu chưa thể bảo đảm, nên bypass shared caching cho endpoint cho tới khi các tầng được cập nhật.

### 8.4. Query không được làm số lượng entry tăng vô hạn

Một attacker hoặc client bị lỗi có thể gửi hàng nghìn biến thể:

~~~text
?category=books&random=1
?category=books&random=2
?category=books&random=3
...
~~~

Nếu origin bỏ qua **random** nhưng CDN vẫn dùng nó làm key, cùng một body bị lưu thành hàng nghìn entry, làm giảm hit ratio, tăng tải và đẩy entry hữu ích ra khỏi cache. Biện pháp:

- Từ chối tham số không hỗ trợ tại endpoint, nếu hợp đồng cho phép.
- Chuẩn hóa query đúng với semantics của origin.
- Chỉ bỏ tham số rõ ràng **không ảnh hưởng representation**, sau khi kiểm chứng.
- Giới hạn độ dài URI/query, số tham số và kích thước giá trị.
- Theo dõi số key khác nhau, biến thể theo endpoint và lưu lượng cache miss bất thường.

Không cố giảm key bằng cách bỏ **q**, **cursor** hoặc filter có nghĩa. Nếu các yêu cầu thật sự trả nội dung khác nhau, số lượng variant là hậu quả của API; khi đó cần giới hạn query hoặc chọn **không cache** các truy vấn ít lặp thay vì gộp sai.

## 9. Cache poisoning, cache deception và các đường lệch ngữ nghĩa

Một cấu hình cache key sai có thể tạo điều kiện để bên tấn công làm cache lưu một response không phù hợp rồi phục vụ nó cho người khác. Rủi ro này thường được bàn dưới các tên như **web cache poisoning** và **web cache deception**, tùy cơ chế.

### 9.1. Unkeyed input: origin dùng nhưng cache không xét

Giả sử origin chọn ngôn ngữ từ custom header:

~~~http
GET /v1/catalog HTTP/1.1
X-Display-Language: en
~~~

Nếu CDN không xét **X-Display-Language** và origin không trả/cấu hình Vary tương ứng, response tiếng Anh có thể bị dùng cho yêu cầu tiếng Việt. Nguy hiểm hơn, nếu header ảnh hưởng **giá, role hoặc tenant**, lỗi trở thành rò rỉ dữ liệu.

Quy tắc phát hiện:

> Với từng input mà origin sử dụng để chọn representation, xác định nó có được phản ánh vào key/match, có bị chuẩn hóa thành cùng nghĩa, hay response đó không nên được shared cache lưu hay không.

“Input” không chỉ là query: còn có host, path, headers, cookies, localization, tenant context và các cấu hình được proxy chuyển tiếp.

### 9.2. Cache key confusion do khác cách parse

Ví dụ:

~~~text
CDN key:  /v1/orders?status=paid
Origin:   xử lý request thật có status=cancelled vì tham số lặp
~~~

Nếu edge và origin **khác quy tắc xử lý duplicate query**, attacker có thể khiến response không tương ứng với key mà cache dùng. Cách giảm rủi ro:

- Dùng một **canonicalization contract** được cả edge và origin hiểu giống nhau.
- Từ chối query có duplicate key không được hỗ trợ.
- Không nối chuỗi thủ công để parse query hoặc xây cache key.
- Kiểm thử biến thể percent-encoding, tham số trùng, ký tự đặc biệt và cách normalize path.
- Không để header bị proxy ghi đè sau khi đã dùng nó cho cache key.

Đây là lý do các “tối ưu nhỏ” như tự động bỏ các ký tự hoặc sort query phải được kiểm thử với toàn bộ hệ thống.

### 9.3. Cache deception khi endpoint riêng tư trông giống tệp công khai

Nếu CDN cấu hình “mọi URL kết thúc bằng **.css** đều cache công khai” mà ứng dụng có một route động trả dữ liệu riêng tư dưới đường dẫn giả tệp, response cá nhân có thể bị chia sẻ. Khả năng khai thác phụ thuộc cách router, CDN và cache policy khớp path.

Không phân loại tính công khai **chỉ theo phần mở rộng URI**. Cần xét **endpoint thực sự, header xác thực, response Cache-Control, Content-Type và chính sách cache rõ ràng**. Route nhận diện sai path và khác biệt URL decoding giữa CDN/origin cũng cần test.

### 9.4. Phòng lỗi CORS khi cache nhiều origin

Một số API hỗ trợ CORS, trả:

~~~http
Access-Control-Allow-Origin: https://portal-a.example.test
Vary: Origin
~~~

nếu server chọn giá trị Access-Control-Allow-Origin theo **Origin** yêu cầu. Vary: Origin giúp cache phân biệt CORS metadata được chọn cho các origin khác nhau. Tuy nhiên:

- Origin yêu cầu phải được **kiểm tra theo allowlist hoặc chính sách đáng tin**, không phản chiếu vô điều kiện mọi chuỗi.
- Vary: Origin không tự xác thực người dùng và không thay thế kiểm tra quyền API.
- Khi dùng credential trong CORS, server phải tuân thủ các quy tắc CORS tương ứng; không dùng wildcard Access-Control-Allow-Origin với phản hồi credentialed theo cách bị cấm.
- Phải kiểm thử preflight và response thực tế qua CDN; một proxy bỏ Vary có thể làm response được dùng sai.

**Vary ở đây bảo vệ lựa chọn CORS representation**, không phải cơ chế “chặn truy cập dữ liệu” của API. Một client ngoài browser vẫn có thể gửi request HTTP trực tiếp; authorization luôn cần phía server.

### 9.5. Cache response lỗi cũng cần đúng phạm vi

Không chỉ **200 OK** mới có khả năng được lưu ở HTTP cache. Một số status như **404 Not Found** có thể được cache theo chính sách mặc định hoặc chỉ dẫn freshness thích hợp. Nếu một user chưa có quyền xem tài nguyên nhận 404 theo chính sách ẩn tài nguyên, mà CDN lưu 404 chung cho mọi caller, user hợp lệ sau đó có thể bị nhận **404 giả**.

Tương tự, một response **429 theo quota của client** không nên bị lưu và chia sẻ sang các client khác như thể mọi client đều hết ngân sách. Một lỗi **403** hoặc redirect phụ thuộc danh tính cũng cần thận trọng. Chính sách lỗi phải xét **cacheability, tenant, quyền và TTL**, không chỉ status code.

## 10. Invalidation và freshness: cache đúng key vẫn có thể sai thời điểm

Giả sử cache lưu danh sách:

~~~text
/v1/orders?status=paid&sort=created_at&page=1
~~~

Khi một đơn hàng mới chuyển từ pending sang paid, **thành phần của danh sách thay đổi**. Nếu cache chỉ xóa entry của **/v1/orders/{id}** mà không đụng tới các query danh sách liên quan, người dùng có thể tiếp tục thấy danh sách cũ.

### 10.1. Các cách làm mới dữ liệu

| Chiến lược | Mô tả | Điểm cần cân nhắc |
| --- | --- | --- |
| **TTL ngắn** | Entry tự hết freshness sau một khoảng | Đơn giản nhưng có cửa sổ stale và có thể tăng tải origin |
| **Revalidation** | Dùng ETag/Last-Modified và 304 khi không đổi | Cần validator đúng theo variant và freshness |
| **Purge theo URL/key** | Xóa một hoặc một tập entry đã biết | Danh sách/filter có nhiều key, dễ bỏ sót |
| **Purge theo tag/surrogate key** | Gắn nhóm tài nguyên vào entry và xóa theo nhóm, nếu CDN hỗ trợ | Cơ chế này thường vendor-specific, khác với HTTP Vary |
| **Versioned URL** | Đổi version/fingerprint trong URI khi nội dung đổi | Phù hợp tài sản bất biến; không tự thích hợp với mọi query động |
| **Stale-while-revalidate** | Trả stale trong khoảng cho phép rồi cập nhật | Chỉ phù hợp dữ liệu chấp nhận trễ |
| **Không cache** | Luôn lấy dữ liệu có thẩm quyền | Có thể cần cho trạng thái thanh toán hoặc quyết định quyền nhạy cảm |

**Cache invalidation theo tag** là công cụ quản trị nhóm entry; nó **không phải Vary**. Vary quyết định **request nào khớp một response lưu**, còn tag/purge quyết định **entry nào bị xóa hoặc làm hết hạn**. Có thể cần cả hai nếu một thay đổi tác động tới nhiều trang và nhiều ngôn ngữ.

### 10.2. Mọi biến thể cần chung chính sách cập nhật phù hợp

Một sản phẩm đổi tên có thể ảnh hưởng:

~~~text
/v1/products/sku_101 + language vi
/v1/products/sku_101 + language en
/v1/catalog?category=books&page=1
/v1/catalog?category=books&sort=name&page=2
~~~

Purge một URL sản phẩm có thể chưa đủ nếu danh sách và biến thể khác vẫn lưu body cũ. Có thể sử dụng tag sản phẩm, category hoặc version key theo chính sách CDN, kết hợp TTL và revalidation. Tuy nhiên **purge event cũng có thể bị mất hoặc đến trễ**; khi đòi hỏi tính đúng đắn mạnh, server phải kiểm tra trạng thái nguồn trước khi thực hiện nghiệp vụ.

### 10.3. Thay đổi quyền cần xử lý dữ liệu đã lưu

Nếu quyền người dùng bị thu hồi mà một response riêng tư vẫn còn trong cache, nguy cơ phụ thuộc cách cache có được chia sẻ, truy cập và invalidation. Không dùng TTL dài để cache quyết định authorization mà không có cách thu hồi phù hợp. Với token, session hoặc vai trò thay đổi thường xuyên, có thể cần kiểm tra quyền **mỗi lần gọi** trước khi lấy từ application cache, rồi lọc representation theo chính sách.

Lưu ý: HTTP browser cache, CDN và application cache có ranh giới và cách xóa khác nhau. **Xóa một entry Redis không đồng nghĩa trình duyệt hoặc CDN cũng xóa bản sao**. Hợp đồng và kế hoạch vận hành cần nêu độ trễ cho phép và thao tác purge từng tầng.

## 11. Xây cache key ở tầng ứng dụng từ đầu vào đã chuẩn hóa

Ở application cache, cách tạo key thường do nhóm phát triển tự quyết định. Điều nên tránh là nối tùy ý **raw request query** và **raw header** rồi giả định không có khác biệt ngữ nghĩa. Thay vào đó, quy trình hợp lý:

1. Parse request bằng cơ chế được xác định.
2. Từ chối hoặc xử lý tham số không hỗ trợ theo contract.
3. Xác thực kiểu, enum, khoảng giá trị và điều kiện quyền.
4. Áp dụng giá trị mặc định được công bố.
5. Chuẩn hóa các trường thật sự tương đương theo nghiệp vụ.
6. Tạo key từ **tập trường có ảnh hưởng đến representation** và phiên bản policy/cache schema.
7. Chỉ lưu representation có quyền và lifetime phù hợp.

### 11.1. Ví dụ TypeScript cho danh mục công khai

Giả sử endpoint public catalog đã giải quyết xong các input thành:

~~~typescript
type CatalogQuery = {
  category: string;
  sort: "name" | "price";
  page: number;
  limit: number;
  locale: "vi" | "en";
};

function catalogCacheKey(q: CatalogQuery): string {
  if (!q.category || q.category.length > 100) {
    throw new Error("INVALID_CATEGORY");
  }
  if (!["name", "price"].includes(q.sort)) {
    throw new Error("INVALID_SORT");
  }
  if (!Number.isInteger(q.page) || q.page < 1) {
    throw new Error("INVALID_PAGE");
  }
  if (!Number.isInteger(q.limit) || q.limit < 1 || q.limit > 100) {
    throw new Error("INVALID_LIMIT");
  }
  if (q.locale !== "vi" && q.locale !== "en") {
    throw new Error("INVALID_LOCALE");
  }

  return JSON.stringify([
    "catalog",
    "key-schema-v3",
    q.category,
    q.sort,
    q.page,
    q.limit,
    q.locale
  ]);
}

const first = catalogCacheKey({
  category: "books", sort: "price", page: 1, limit: 25, locale: "vi"
});
const second = catalogCacheKey({
  category: "books", sort: "price", page: 2, limit: 25, locale: "vi"
});
// first !== second, vì page khác nhau.
~~~

Đoạn mã chỉ minh họa **xây key cho representation danh mục công khai đã được parse và chuẩn hóa ở tầng ứng dụng**. Các giá trị **category, sort, page, limit, locale** phải đến từ quy trình parse/validate đúng contract. Việc chuẩn hóa category (chữ hoa/chữ thường, khoảng trắng hoặc mã category) cần thống nhất với cách origin tìm dữ liệu, chứ không tự lower-case một giá trị nếu hệ thống phân biệt nó.

Phiên bản **key-schema-v3** giúp tách cache khi cấu trúc dữ liệu hoặc cách giải nghĩa key thay đổi. Đưa version vào key **không thay thế purge các entry cũ**, nhưng tránh việc một bản ghi theo hợp đồng cũ va vào key của hợp đồng mới.

Trong ví dụ này cache nội bộ lưu một representation JSON chưa nén, nên **Accept-Encoding không cần nằm trong key nội bộ**: compression có thể được áp dụng ở tầng HTTP sau đó. Nhưng response HTTP vẫn cần Vary: Accept-Encoding **nếu tầng HTTP có những biến thể lưu theo content coding**. Cách tạo key phụ thuộc **điều gì thật sự được lưu ở mỗi tầng**.

### 11.2. Không sao chép trực tiếp code công khai sang API riêng tư

Với danh sách đơn hàng có quyền truy cập, một key kiểu:

~~~text
JSON.stringify(["orders", status, page, limit])
~~~

là **thiếu ngữ cảnh tenant và quyền**. Kể cả thêm tenant ID, người dùng trong cùng tenant vẫn có thể nhìn thấy các tập dữ liệu khác nhau.

Một lựa chọn kiến trúc là:

~~~text
Trusted tenant/actor context -> authorize request
                           -> lấy dữ liệu cache trung tính có phân vùng tenant
                           -> lọc bản ghi/trường theo quyền hiện hành
                           -> trả response riêng với Cache-Control thích hợp
~~~

Một lựa chọn khác là cache representation đã được phân quyền theo **actor hoặc permission fingerprint** có tính đến version chính sách và thu hồi quyền, nhưng thiết kế này phức tạp hơn và có nguy cơ stale authorization. **Không dùng role string do client tự khai làm khóa quyền**. Đối với endpoint nhạy cảm, có thể quyết định **không cache dữ liệu** là phù hợp nhất.

### 11.3. Không đưa một giá trị có độ biến thiên quá lớn vào key trừ khi cần

Một bộ lọc **q** tự do, cursor ngẫu nhiên hoặc truy vấn theo thời gian đến từng mili giây có thể tạo rất nhiều cache entry ít khi được truy cập lại. Có thể giới hạn cache ở một số **truy vấn phổ biến** và để truy vấn hiếm đi trực tiếp tới dữ liệu nguồn. **Không gộp các query khác nhau chỉ để tăng hit ratio**; chọn cache hay bypass là một quyết định hiệu năng riêng.

## 12. Đo hiệu năng cache mà không đánh đổi độ chính xác

Hai chỉ số thường được theo dõi:

\[
\text{Hit ratio}=\frac{\text{Cache hits}}{\text{Cache hits}+\text{Cache misses}}
\]

\[
\text{Miss ratio}=1-\text{Hit ratio}
\]

Trong thực tế, cần định nghĩa hit/miss trên **tập request đủ điều kiện cache** và phân biệt lookup miss với **bypass, stale revalidation hoặc lỗi cache**. Một CDN có thể báo **edge hit**, còn application cache báo **Redis hit**; các số này không có cùng mẫu số.

### 12.1. Ví dụ tỷ lệ cache hit không nói được mọi chuyện

Giả sử có 1.000 request GET vào một endpoint và 700 request được phục vụ từ một cache hợp lệ, 300 request cần origin. Tỷ lệ hit của tập đó là **70%**. Nhưng nếu 10 trong 700 hit trả **nhầm ngôn ngữ hoặc dữ liệu tenant**, đó không phải “tối ưu thành công”; đó là lỗi đúng đắn và bảo mật cần ưu tiên sửa trước.

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| **Hit ratio** | Có bao nhiêu request đủ điều kiện được đáp ứng từ cache? |
| **Cache bypass rate** | Bao nhiêu request cố ý không cache vì bảo mật hoặc chính sách? |
| **Origin request rate** | Cache có thực sự giảm tải cho origin không? |
| **p50/p95/p99 latency** | Tốc độ đến client cải thiện thế nào, đặc biệt phần đuôi? |
| **Variant count/cardinality** | Một URI tạo bao nhiêu biến thể theo query, Vary và custom key? |
| **Cache storage/eviction** | Có entry bị đẩy ra quá thường xuyên do key phân mảnh không? |
| **Stale response rate** | Dữ liệu cũ được phục vụ bao nhiêu lần và trong giới hạn nào? |
| **Revalidation rate/304** | Bao nhiêu lần xác minh lại mà không cần tải lại body? |
| **Purge latency** | Sau cập nhật, mất bao lâu mọi tầng ngừng phục vụ entry cũ? |
| **Wrong-variant incidents** | Có sai locale, currency, tenant, permission hoặc pagination không? |

**Hit ratio càng cao không tự động càng tốt.** Với các endpoint cá nhân được cấu hình no-store, hit ratio gần 0 có thể là **đúng mục tiêu bảo mật**. Ngược lại, tỷ lệ hit quá thấp ở tài sản tĩnh versioned có thể là dấu hiệu cấu hình query/header gây phân mảnh.

### 12.2. Kiểm thử đúng thực tế nhiều tầng

Khi đo độ trễ, nên phân biệt:

~~~text
Client -> CDN HIT
Client -> CDN MISS -> Origin HTTP cache HIT
Client -> CDN MISS -> Origin app cache HIT
Client -> CDN MISS -> Origin app cache MISS -> Database
~~~

Một thay đổi ở CDN có thể tăng hit nhưng khiến cache nội bộ ít được dùng; một purge ở edge không có nghĩa app cache cũng bị xóa. Cần quan sát theo từng ranh giới. Một số CDN có **Age** hoặc metadata cache riêng, nhưng các header này phụ thuộc hạ tầng và chính sách công bố; không được lấy một header tùy biến làm bằng chứng duy nhất về tính đúng đắn.

### 12.3. Không để cache che lỗi authorization

Đánh giá cache cần cả chỉ số hiệu năng và test phân quyền. Ví dụ một response có thời gian tải cực nhanh nhưng chứa **trường không được phép** là lỗi bảo mật, bất kể p99 đẹp đến đâu. Các phép đo hiếm khi phát hiện sai quyền nếu không có test chuyên biệt với **hai tenant, hai role và hai phiên bản quyền**.

## 13. Ma trận kiểm thử key, query, Vary và quyền truy cập

Hãy chuẩn bị ít nhất hai biến thể thực sự khác nhau cho mỗi yếu tố có thể đổi representation; kiểm tra **response body, response headers, cache hit/miss và tính đúng đắn sau thay đổi dữ liệu**.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Cùng URI, cùng Accept-Language, cùng encoding và fresh | Có thể cache hit, body đúng |
| Cùng URI, đổi **Accept-Language: vi** sang **en** | Không dùng sai body tiếng Việt cho yêu cầu tiếng Anh |
| Cùng URI, đổi **Accept-Encoding** | Không đưa bytes nén tới client không hỗ trợ |
| Cùng URI, đổi **Accept** chọn loại representation khác | Không trả Content-Type/body không phù hợp |
| Cùng path, đổi **page=1** sang **page=2** | Trang khác đúng dù CDN đã warm cache |
| Cùng path, đổi **sort=name** sang **sort=price** | Không dùng chung entry có thứ tự khác |
| Đổi **limit=25** sang **limit=50** | Số phần tử/metadata tương ứng |
| Thêm filter hoặc fields/expand được hỗ trợ | Không trả tập/trường từ key cũ |
| Đổi tham số không ảnh hưởng representation đã được contract hóa | Có thể tối ưu reuse nếu toàn bộ stack đồng nhất |
| Thay thứ tự hai query parameter thực sự tương đương | Nếu canonicalize, body vẫn đúng và tăng reuse; không gây collision |
| Query có duplicate key khác thứ tự | Server/CDN từ chối hoặc diễn giải giống nhau theo contract |
| Query chứa percent-encoding hoặc dấu cộng | Key và origin hiểu cùng một request |
| Một query parameter mới được thêm ở origin | CDN key cũng phản ánh đúng trước khi bật shared caching |
| Header ảnh hưởng nội dung nhưng thiếu Vary | Test phải phát hiện variant sai và buộc sửa |
| Header không ảnh hưởng nội dung bị đưa vào Vary | Phát hiện giảm hit ratio/variant explosion |
| **Vary: *** | Không reuse response qua phép match thông thường |
| Client có Authorization nhận dữ liệu riêng | Shared cache không trả dữ liệu cho client khác |
| Hai tenant cùng URI và query | Không rò đơn hàng, report hoặc metadata giữa tenant |
| Hai role trong cùng tenant | Không trả field hoặc bản ghi ngoài quyền |
| Thu hồi quyền khi entry còn fresh | Quy tắc cập nhật/ủy quyền tiếp tục bảo vệ dữ liệu |
| CORS với hai Origin được phép khác nhau | CORS metadata được lựa chọn đúng; Vary: Origin hoạt động như mong đợi |
| Cookie analytics thay đổi nhưng body công khai không đổi | Tránh phân mảnh không cần thiết khi chính sách cho phép |
| Body nhạy cảm có Cache-Control no-store | Shared/private HTTP cache tuân thủ chỉ thị không lưu |
| 404 theo quyền bị cache nhầm | Không gây false 404 cho user hợp lệ hoặc lộ quyền |
| 429 theo quota của một client | Không chia sẻ trạng thái bị throttled sang client khác |
| ETag/304 sau khi đổi locale hoặc query | Không lấy 304 của sai representation |
| Entry hết freshness, revalidation thành công | Dùng body/metadata đúng variant và cập nhật lifetime |
| Cập nhật sản phẩm ảnh hưởng nhiều trang/filter | Purge/TTL phù hợp; không thấy bản cũ ngoài cam kết |
| CDN và origin có parsing khác nhau | Không có cache poisoning qua duplicate, path hoặc encoding |
| Reverse proxy forward header nhưng không đưa vào key | Không có collision khi origin dùng header đó |
| Hàng nghìn query random không liên quan | Không làm cache bị bão hòa hoặc origin quá tải ngoài chính sách |

### 13.1. Kiểm thử với hai request và thứ tự đảo chiều

Một kiểm thử sai variant nên thực hiện **hai hướng**:

~~~text
1. Request A -> làm ấm cache -> Request B -> kiểm tra body B
2. Xóa/purge cache
3. Request B -> làm ấm cache -> Request A -> kiểm tra body A
~~~

Nếu chỉ kiểm tra A trước B, có thể bỏ lỡ lỗi chỉ xảy ra khi phiên bản B bị cache trước. Nên lặp lại trên **nhiều edge region hoặc replica** khi hạ tầng có sự phân tán; tránh cho kết quả test bị che bởi một cache ấm ngoài dự kiến.

### 13.2. Cách đối chiếu qua origin và cache

Đối với một request, thực hiện:

1. Gọi trực tiếp origin trong môi trường thử nghiệm được phép và lưu response đúng theo hợp đồng.
2. Gọi qua CDN với cùng method, URI, header và danh tính.
3. So sánh **trường dữ liệu quan trọng**, không chỉ HTTP status.
4. Thay lần lượt **một yếu tố**: query, locale, encoding, tenant, role, thời điểm cập nhật.
5. Dùng thông tin hit/miss nếu có để xác định cache thực sự đã phục vụ; không dựa vào phỏng đoán.
6. Thử khi entry fresh, stale và sau purge.

Không đưa bearer token hoặc dữ liệu khách hàng thật vào log test chia sẻ. Các bài test bảo mật cần dùng dữ liệu thử rõ ràng và ranh giới tenant độc lập.

### 13.3. Kiểm thử hiệu năng không nên bỏ qua độ chính xác

Test tải cần có cả **workload lặp lại** (có khả năng cache hit) và **workload nhiều query khác nhau** (cache miss), đồng thời đo dữ liệu trả đúng từng trường. Nếu tăng tốc bằng cách bỏ mọi query khỏi key, benchmark có thể đẹp giả nhưng sản phẩm không còn đúng.

Khi client dùng nhiều bộ lọc tự do không lặp lại, có thể giảm lợi ích caching ở endpoint đó; đây là kết quả thiết kế cần cân nhắc, **không phải lý do để hy sinh tính đúng đắn của query**.

## 14. Quy trình thiết kế hợp đồng cache cho một endpoint mới

Trước khi bật cache tại CDN hoặc ở ứng dụng, hãy lập bản đồ **mọi yếu tố có khả năng ảnh hưởng representation**. Sau đó quyết định tầng nào lưu dữ liệu, key được tạo ở đâu, thời gian lưu bao lâu và ai được nhận bản lưu.

### 14.1. Bảng quyết định đầu vào và cache key

Ví dụ đối với **GET /v1/products** công khai:

| Đầu vào | Có ảnh hưởng representation? | Cách xử lý dự kiến |
| --- | --- | --- |
| HTTP method | Có | Phân biệt theo HTTP caching semantics; chỉ bật cache với method hỗ trợ |
| Scheme/host/path | Có | Thuộc target URI; không gộp tài nguyên khác host/path |
| **category** query | Có | Bắt buộc nằm trong key |
| **sort** query | Có | Bắt buộc nằm trong key |
| **page, limit, cursor** query | Có | Bắt buộc nằm trong key, kể cả cursor |
| **q, filters** query | Có | Bắt buộc nằm trong key, hoặc không cache truy vấn |
| **utm_source** query | Không theo hợp đồng ví dụ | Chỉ có thể bỏ nếu origin không dùng nó và kiểm thử xác nhận |
| **Accept-Language** | Có, khi không chọn ngôn ngữ bằng URI | Origin trả Vary tương ứng; cấu hình CDN phải hỗ trợ |
| **Accept-Encoding** | Có ở tầng HTTP nếu chọn coding | Origin/cache xử lý coding đúng, Vary khi áp dụng |
| **Trace ID** | Không | Không đưa vào key |
| **Authorization** | Endpoint này không cá nhân hóa | Không tự dùng public cache cho representation thay đổi theo quyền |
| **Cookie analytics** | Không theo hợp đồng ví dụ | Không phân mảnh key nếu origin không dựa vào cookie |

Đối với **GET /v1/orders** theo user/tenant, bảng phải khác: **tenant context, phạm vi quyền và dữ liệu nhạy cảm** có ảnh hưởng lớn; có thể quyết định **không shared-cache** response, dù URI giống nhau.

### 14.2. Trình tự đưa cache vào production

1. **Liệt kê dữ liệu và quyền:** response công khai, nội bộ theo tenant hay cá nhân? Có chứa bí mật hoặc thông tin riêng tư không?
2. **Liệt kê đầu vào chọn representation:** method, URI/query, request headers, locale, currency, actor/role, chính sách hiện hành.
3. **Chọn tầng cache:** browser, CDN, reverse proxy hay application cache. Mỗi tầng có key và policy riêng.
4. **Định nghĩa query contract:** tên tham số, giá trị mặc định, duplicate parameter, thứ tự, encoding, giới hạn và quy tắc canonicalization.
5. **Định nghĩa Vary:** chỉ liệt kê những request header thực sự ảnh hưởng phiên bản HTTP được cache.
6. **Định nghĩa Cache-Control:** có lưu được không; private/shared; TTL; revalidation và stale policy.
7. **Cấu hình CDN rõ ràng:** những query/header nào được forward, đưa vào key hoặc bỏ qua; không dựa vào mặc định chưa kiểm chứng.
8. **Thiết kế invalidation:** entry theo URL/tag, tuổi dữ liệu chấp nhận được và quan hệ với thay đổi quyền.
9. **Kiểm thử chéo biến thể:** query, Vary, ngôn ngữ, encoding, hai tenant, hai role, 304, 404, stale và cache warm order.
10. **Giám sát và rollout:** đo hit ratio, cardinality, origin load, latency và wrong-variant; có khả năng bypass/purge khi phát hiện sự cố.

### 14.3. Mẫu hợp đồng cache cho hai endpoint

| Thuộc tính | Danh mục sản phẩm công khai | Danh sách đơn hàng theo tenant |
| --- | --- | --- |
| URI | **GET /v1/products** | **GET /v1/orders** |
| Query | category, sort, page, limit | status, page, limit, sort |
| Representation phụ thuộc vào | Query và ngôn ngữ được chọn | Query, tenant, actor và quyền |
| HTTP cache policy ví dụ | public, max-age=60 | no-store cho response riêng |
| Vary ví dụ | Accept-Language, Accept-Encoding | Không dùng Vary để thay thế no-store |
| CDN | Có thể cache sau khi key được kiểm chứng | Bypass shared cache cho dữ liệu riêng |
| App cache | Có thể dùng key theo query + locale | Nếu có, kiểm soát tenant/quyền hoặc cache dữ liệu trung tính |
| Invalidation | Theo product/category và TTL | Theo tenant và thay đổi dữ liệu/quyền, nếu có cache nội bộ |
| Nguy cơ chính | Sai trang, giá, locale hoặc bản cũ | Rò dữ liệu, sai quyền, dữ liệu cũ |

Đây là **mẫu minh họa**. Không copy trực tiếp TTL, Vary hoặc policy vào hệ thống thật khi chưa đánh giá đặc tính dữ liệu và hạ tầng.

## 15. Tình huống vận dụng: tối ưu cache làm sai dữ liệu đơn hàng

Một nền tảng bán hàng có hai endpoint:

**Endpoint A — danh mục công khai**

~~~http
GET /v1/catalog?category=books&page=1&sort=price HTTP/1.1
Accept-Language: vi
~~~

Origin trả:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language
Content-Type: application/json
Content-Language: vi

{
  "data": [
    {"id": "sku_101", "name": "Sách A", "price": 100000}
  ],
  "meta": {"page": 1}
}
~~~

**Endpoint B — danh sách đơn hàng riêng**

~~~http
GET /v1/orders?status=paid&page=1 HTTP/1.1
Authorization: Bearer <access-token-of-org-sun>
~~~

Đội vận hành thay đổi CDN để tăng cache hit:

- Chỉ dùng **path** làm key, bỏ qua **toàn bộ query parameter**.
- Không chuyển **Accept-Language** vào cache key, dù origin trả Vary.
- Cache mọi response GET thành công trong hai phút, kể cả response cần token.
- Loại bỏ **utm_source** để hạn chế nhiều biến thể, nhưng chưa xác minh origin có dùng tham số đó không.

Trong giờ cao điểm, xuất hiện các triệu chứng:

1. Người dùng chọn **page=2** nhưng vẫn nhìn thấy các sản phẩm của **page=1**.
2. Client yêu cầu tiếng Anh đôi khi nhận tên sản phẩm tiếng Việt.
3. Nhân viên tenant **org_moon** nhìn thấy số đơn hàng của **org_sun**.
4. Khi sản phẩm đổi giá, một số client vẫn thấy giá cũ dù endpoint chi tiết đã được purge.
5. Dashboard hit ratio tăng đáng kể, nhưng số yêu cầu hỗ trợ khách hàng cũng tăng.

### 15.1. Bài tập

Hãy phân tích:

1. Trong mỗi triệu chứng, **thành phần nào của cache key hoặc policy bị sai**?
2. Tham số **page, category, sort** có nên được đưa vào key không? **utm_source** chỉ được bỏ trong điều kiện nào?
3. **Vary: Accept-Language** giúp gì? Vì sao chỉ thêm Vary tại origin vẫn chưa đủ nếu CDN đang bỏ qua nó?
4. Vì sao **Vary: Authorization** không phải cách chữa đơn giản cho lỗi rò dữ liệu của endpoint đơn hàng?
5. Khi cập nhật sản phẩm, cần xét invalidation cho những **danh sách, trang, thứ tự và ngôn ngữ** nào?
6. Nếu thay đổi giá có thể ảnh hưởng quyết định mua hàng, server phải kiểm tra lại điều gì ở thời điểm checkout?
7. Hãy thiết kế tối thiểu **tám ca kiểm thử**, gồm query khác nhau, ngôn ngữ khác nhau, hai tenant, quyền thay đổi, 304 và cache sau purge.
8. Vì sao tỷ lệ cache hit tăng không chứng minh thiết kế mới tốt hơn?

### 15.2. Hướng giải tham khảo

**Triệu chứng 1:** CDN đã bỏ các tham số phân trang khỏi key nên page=1 và page=2 va vào cùng entry. Cần bao gồm **page** và các query ảnh hưởng tập/thứ tự dữ liệu, hoặc tắt caching cho endpoint khi chưa cấu hình đúng.

**Triệu chứng 2:** Response được chọn theo **Accept-Language**, nên phải có Vary phù hợp và CDN thực thi phân biệt biến thể. Nếu CDN chỉ hỗ trợ một số request header có cấu hình, cần thêm Accept-Language vào policy tương ứng và kiểm thử ngôn ngữ ở cả hai thứ tự warm cache.

**Triệu chứng 3:** Shared cache đã dùng lại dữ liệu riêng tư cho tenant khác. Trước mắt cần **ngừng shared caching, purge các entry bị ảnh hưởng, rà soát log/phạm vi lộ dữ liệu và khôi phục chính sách bảo vệ**. Endpoint riêng thường cần no-store hoặc chính sách private có đánh giá riêng; không dựa vào việc đổi key theo token như biện pháp bảo mật duy nhất. Kiểm tra quyền tại server vẫn bắt buộc.

**Triệu chứng 4:** Purge riêng endpoint chi tiết chưa chắc xóa các entry danh sách chứa sản phẩm đó. Cần TTL/invalidation cho **catalog listing, filter, page, sort và các phiên bản ngôn ngữ** liên quan; công nghệ purge theo tag có thể giúp nếu hạ tầng hỗ trợ. Giá giao dịch vẫn cần kiểm tra theo nguồn có thẩm quyền lúc checkout.

**Triệu chứng 5:** Hit ratio tăng giả khi nhiều request khác nhau bị gộp vào cùng một response. Chỉ số đúng đắn và an toàn phải được ưu tiên; nên đo lại sau khi sửa key, có thể giảm tỷ lệ hit nhưng trả dữ liệu đúng.

**Với utm_source:** chỉ loại khỏi key khi xác định origin, quyền, giá và representation không phụ thuộc vào nó. Nếu là parameter chỉ để ghi analytics nhưng endpoint thực hiện side effect khác theo giá trị, cần đánh giá toàn bộ contract; không chỉ dựa trên body trông giống nhau.

### 15.3. Checklist nhanh trước khi bật cache

| Câu hỏi | Nếu trả lời “không chắc” |
| --- | --- |
| Request khác query có thể trả body khác không? | Không bỏ query khỏi key |
| Origin có chọn representation theo request header không? | Xem Vary và khả năng của CDN |
| CDN có thực sự tôn trọng Vary ở endpoint này không? | Kiểm thử hoặc cấu hình explicit/bypass |
| Dữ liệu có khác theo user, tenant hoặc role không? | Không shared-cache nếu chưa chứng minh an toàn |
| Cache-Control có đúng phạm vi private/public/no-store không? | Chưa bật lưu trữ chia sẻ |
| Query normalization có đồng nhất với origin không? | Không canonicalize tùy tiện |
| Có cách invalidate các trang/filter/locale liên quan không? | Chọn TTL an toàn hoặc không cache |
| ETag/304 có áp dụng đúng variant không? | Không dùng validator toàn cục sai |
| Có test cache warm theo thứ tự đảo chiều không? | Bổ sung test trước release |
| Có đo sai dữ liệu/độ mới bên cạnh hit ratio không? | Không kết luận tối ưu thành công |

## 16. Tổng kết: đúng key trước, nhanh sau

- **Cache key** trả lời: “Những request nào được phép chia sẻ cùng representation?” Với HTTP cache, **method và target URI** là nền tảng; query là một phần của URI.
- **Query parameter** như filter, sort, page, limit, cursor, fields và locale có thể thay đổi dữ liệu. Chỉ bỏ hoặc chuẩn hóa khi **toàn bộ stack thực sự coi chúng là tương đương**.
- **Vary** là **response header liệt kê request header** cần xét khi lựa chọn representation đã cache. Nó **không khai báo query parameter** và **không tự cấu hình mọi CDN hoặc application cache**.
- **Cache-Control** quyết định phạm vi và điều kiện lưu/dùng lại. **Vary không thay thế private/no-store hoặc authorization**.
- **ETag/304** giúp revalidate một representation phù hợp; không sửa được key thiếu query, thiếu locale hoặc lẫn tenant.
- **CDN query policy, header forwarding, cache key và origin parsing** phải thống nhất; khác biệt có thể gây cache poisoning, sai trang hoặc rò dữ liệu.
- **TTL, purge và versioning** quyết định độ mới. Cần invalidation cho cả danh sách, ngôn ngữ và biến thể liên quan, không chỉ endpoint chi tiết.
- **Đánh giá hiệu năng đi cùng tính đúng đắn:** hit ratio cao mà trả dữ liệu sai là thất bại, không phải cải thiện.

**Nguyên tắc thiết kế:** Trước khi đưa một response vào cache, hãy trả lời ba câu hỏi: **(1) Ai được phép nhận nó? (2) Những phần nào của request làm nó thay đổi? (3) Đến lúc nào nó còn đủ mới để sử dụng?** Khi cả ba câu hỏi có lời giải được kiểm chứng, caching mới thật sự giúp API **nhanh hơn mà không làm sai hợp đồng tích hợp**.
