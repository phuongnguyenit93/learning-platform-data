# URL tương đối trong Location và cách xác định URL đích

Một client gọi:

~~~http
GET /docs/http/intro HTTP/1.1
Host: learn.example.com
Accept: text/html
~~~

Server trả:

~~~http
HTTP/1.1 302 Found
Location: ../advanced
Content-Length: 0
~~~

Địa chỉ sau chuyển hướng là gì? **Không phải** https://learn.example.com/advanced và cũng **không phải** https://learn.example.com/docs/http/intro/../advanced. Client phải dùng **target URI của request ban đầu** làm *base*, giải tham chiếu tương đối theo quy tắc URI và loại bỏ dot segments:

~~~text
Base URI:      https://learn.example.com/docs/http/intro
Location:      ../advanced
URL đích:      https://learn.example.com/docs/advanced
~~~

Một ký tự **/** cuối, một dấu **?** hoặc hai dấu **/** ở đầu Location có thể làm thay đổi hoàn toàn URL đích. Những thay đổi này ảnh hưởng đến path/router, hostname và origin, HTTP method, redirect chain, cache, xác thực và cả bảo mật.

Bài học thuộc chương **Chuyển hướng**, module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request-response qua URL, method, status, header, body, phiên bản giao thức và kết nối, **Location** là một điểm nối quan trọng: server trả một HTTP response, còn client quyết định có tạo request mới và phải xác định chính xác target URI mới.

**Mục tiêu sau bài học:**

- Hiểu trường **Location** có thể chứa một **URI reference tương đối**, chứ không bắt buộc là URL đầy đủ.
- Xác định đúng **base URI** và giải các dạng **/path**, **path**, **../path**, **?query**, **#fragment**, **//authority**.
- Giải thích ảnh hưởng của **dấu slash cuối**, dot segments, path rỗng, query và percent-encoding.
- Phân biệt **quy tắc URI resolution** với **quy tắc kế thừa fragment đặc thù của HTTP 3xx**.
- Theo dõi nhiều redirect liên tiếp mà không dùng sai URL ban đầu hoặc URL upstream làm base.
- Không nhầm **Location trong 201 Created** hay **Content-Location** với redirect.
- Vận dụng Java **URI**, **HttpClient**, JavaScript **URL**, Spring và curl để tạo/kiểm tra redirect.
- Tránh sai URL nội bộ, redirect loop, lộ credentials, open redirect và SSRF.

## 1. Location là URI reference: phải đọc cùng status HTTP

Trường phản hồi **Location** được HTTP Semantics định nghĩa là một **URI reference**: nó có thể chỉ định URI đích đầy đủ, hoặc chỉ đưa ra những thành phần cần kết hợp với base URI.

Ví dụ:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
Cache-Control: max-age=3600
Content-Length: 0
~~~

**Status 301** cho biết server đang chuyển tài nguyên sang địa chỉ lâu dài; **Location: /guides/http** là tham chiếu đến đích; **Cache-Control** có thể điều khiển cache response chuyển hướng. Đây vẫn là một **response HTTP hoàn chỉnh**.

Nếu client chọn theo chuyển hướng, nó tạo **request mới**. Không phải server đã âm thầm sửa URL ở trong request trước đó.

~~~text
Request A -> Server
               |
               v
         Response A (301 + Location)
               |
               v
      Client tính URL đích từ Location
               |
               v
         Request B -> Server đích
                         |
                         v
                   Response B (200, 3xx, 4xx...)
~~~

### Không phải mọi 3xx đều là redirect đến URI khác

| Status | Ý nghĩa chủ yếu | Khi xem Location |
|---|---|---|
| **301 Moved Permanently** | Chuyển hướng lâu dài | Đọc URI reference đích |
| **302 Found** | Chuyển hướng tạm thời | Đọc URI reference đích |
| **303 See Other** | Xem tài nguyên khác để lấy kết quả | Đọc URI reference đích, chú ý method mới |
| **307 Temporary Redirect** | Tạm thời, giữ method khi theo | Đọc URI reference đích |
| **308 Permanent Redirect** | Lâu dài, giữ method khi theo | Đọc URI reference đích |
| **300 Multiple Choices** | Có nhiều lựa chọn | Có thể có Location gợi ý một lựa chọn |
| **304 Not Modified** | Xác thực representation trong cache | **Không phải** một redirect sang URL mới |

**201 Created** cũng có thể có **Location**, nhưng dùng để chỉ tài nguyên chính vừa tạo, **không mặc nhiên tạo redirect**. Vì thế đừng viết logic “thấy Location thì luôn GET đến đó”, và cũng đừng xem tất cả status 3xx như một loại chuyển hướng giống nhau.

## 2. Base URI là gì và lấy từ đâu?

Để resolve một tham chiếu tương đối, cần hai dữ liệu:

1. **Base URI** — URI đầy đủ làm nền.
2. **Reference** — giá trị URI reference lấy từ Location.

Trong response chuyển hướng HTTP, base là **target URI của request đã dẫn tới response**. Client phải biết URL mà chính nó đã gửi, thay vì chỉ biết chuỗi request target cục bộ như **/docs/http/intro**.

Ví dụ:

~~~text
Client vừa yêu cầu:
https://learn.example.com/docs/http/intro?lang=vi

Server trả:
Location: ../advanced

Client resolve:
https://learn.example.com/docs/advanced
~~~

URI base bao gồm scheme, authority, path và query. **Không phải mọi thành phần đều được kế thừa**: cách Location bắt đầu quyết định thành phần nào bị thay, được giữ hoặc được loại bỏ.

### Phân biệt public URL và địa chỉ upstream

Một hệ thống có thể triển khai:

~~~text
Public URL:   https://api.example.com/v1/orders/42
Gateway ->:   http://orders-service:8080/orders/42
Response:     Location: /orders/43
~~~

Client ngoài Internet sẽ resolve:

~~~text
https://api.example.com/orders/43
~~~

**Không phải** http://orders-service:8080/orders/43. Dù URI upstream có path **/orders/42**, nó không phải base của client. Tuy nhiên, Location trên có thể **sai contract** nếu gateway chỉ phục vụ API bên dưới **/v1/**. Khi đó server/proxy cần trả **Location: /v1/orders/43** hoặc một tham chiếu thích hợp.

### Base thay đổi theo mỗi hop

~~~text
Request A: https://site.example.com/old
Response A: Location: /v2/page

Request B: https://site.example.com/v2/page
Response B: Location: next

Request C: https://site.example.com/v2/next
~~~

Ở **Response B**, base để resolve **next** là URI của **Request B**, không phải URI /old của Request A. Đây là một lỗi phổ biến khi tự cài đặt redirect client.

### Base không phải HTML base hay Content-Location

Một tài liệu HTML có thể chứa phần tử **base** dùng cho cách trình duyệt resolve liên kết trong HTML. Trường **Content-Location** có thể chỉ URI liên quan representation. **Không dùng hai giá trị đó để thay thế target URI của request** khi xử lý Location của response chuyển hướng HTTP.

## 3. Các loại Location: chỉ nhìn ký tự đầu đã có nhiều khác biệt

Giả sử request gốc:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

Những reference dưới đây tạo ra **URL khác nhau**:

| Location | Loại | URL đích sau resolve |
|---|---|---|
| **https://other.example.net/items/42** | Absolute URI | https://other.example.net/items/42 |
| **//cdn.example.net/files/42** | Network-path reference | https://cdn.example.net/files/42 |
| **/v2/orders/42** | Absolute-path reference | https://api.example.com/v2/orders/42 |
| **/orders/42** | Absolute-path reference | https://api.example.com/orders/42 |
| **43** | Relative-path reference | https://api.example.com/v1/orders/43 |
| **./43** | Relative-path reference | https://api.example.com/v1/orders/43 |
| **../43** | Relative-path reference | https://api.example.com/v1/43 |
| **?view=compact** | Query-only reference | https://api.example.com/v1/orders/42?view=compact |
| **#details** | Fragment-only reference | https://api.example.com/v1/orders/42?view=full#details |
| **/** | Root path | https://api.example.com/ |

Các kết quả là **URI được xác định bằng resolution theo cú pháp**. Việc client có thực sự gửi tiếp HTTP request hay không vẫn phụ thuộc status code, chính sách redirect, scheme được hỗ trợ và các ràng buộc khác.

### 3.1. Absolute URI

~~~http
HTTP/1.1 302 Found
Location: https://accounts.example.net/login
~~~

Reference đã cung cấp scheme **https**, authority **accounts.example.net** và path **/login**. Client không ghép vào hostname base. Nếu hostname/port thay đổi, đây có thể là redirect **khác origin** và cần áp chính sách credentials/TLS phù hợp.

### 3.2. Network-path reference: bắt đầu bằng //

~~~http
HTTP/1.1 302 Found
Location: //cdn.example.net/media/42
~~~

Hai dấu slash đầu đánh dấu reference **có authority nhưng không ghi scheme**. Với base dùng HTTPS, URL đích là:

~~~text
https://cdn.example.net/media/42
~~~

Nếu base dùng HTTP, URI đích sẽ dùng **http** theo quy tắc resolution. **//cdn.example.net** không phải path có hai slash ở cùng hostname.

### 3.3. Absolute-path reference: bắt đầu bằng một dấu /

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
~~~

Với base **https://learn.example.com/docs/old**, URL đích là **https://learn.example.com/guides/http**. Một dấu **/** đầu làm path bắt đầu từ **gốc authority**, không phải từ thư mục **/docs/**.

### 3.4. Relative-path reference: không có dấu slash đầu

~~~http
HTTP/1.1 302 Found
Location: advanced
~~~

Với base **https://learn.example.com/docs/intro**, đích là **https://learn.example.com/docs/advanced**. Path segment cuối **intro** bị thay, trừ trường hợp base đã kết thúc bằng dấu slash.

### 3.5. Query-only reference: bắt đầu bằng ?

~~~http
HTTP/1.1 302 Found
Location: ?page=2
~~~

Với base **https://api.example.com/books?tag=java&page=1**, đích là:

~~~text
https://api.example.com/books?page=2
~~~

Path được giữ, **query mới thay query cũ**. Không tự merge **tag=java** chỉ vì server không nhắc đến nó.

### 3.6. Fragment-only reference: bắt đầu bằng #

~~~http
HTTP/1.1 302 Found
Location: #examples
~~~

Với base **https://learn.example.com/guide?lang=vi**, URI reference sau resolve là:

~~~text
https://learn.example.com/guide?lang=vi#examples
~~~

Fragment được xử lý ở client, **không tự nằm trong HTTP request target**. Một chuyển hướng chỉ thay fragment có thể được user agent xử lý như điều hướng fragment và không nhất thiết cần tải lại cùng tài nguyên; tránh tạo các vòng lặp tự tham chiếu không cần thiết.

## 4. Thuật toán resolution theo RFC 3986: hiểu trước khi dùng thư viện

RFC 3986 (mục 5) mô tả cách biến một **URI reference** thành **target URI** khi có base. Có thể hiểu theo thứ tự quyết định dưới đây:

~~~text
Location có scheme riêng?
  |
  +-- Có -> dùng scheme/authority/path/query từ Location,
  |         chuẩn hóa dot segments của path
  |
  +-- Không -> Location có authority riêng (bắt đầu //)?
              |
              +-- Có -> kế thừa scheme của base,
              |         dùng authority/path/query của Location
              |
              +-- Không -> Location có path rỗng?
                          |
                          +-- Có -> giữ path của base;
                          |         nếu Location có query thì thay query,
                          |         nếu không thì giữ query của base
                          |
                          +-- Không -> path bắt đầu bằng /?
                                      |
                                      +-- Có -> dùng path từ root rồi
                                      |         loại dot segments
                                      |
                                      +-- Không -> merge path tương đối với
                                                base path, rồi loại dot segments
~~~

Cuối cùng, **fragment được lấy từ reference nếu có** theo phép resolution URI. Riêng HTTP redirect 3xx còn có **quy tắc fragment inheritance** khi Location không chứa fragment; bài sẽ trình bày riêng ở phần sau.

### 4.1. Có scheme: không kế thừa host của base

~~~text
Base:     https://api.example.com/v1/items/42
Location: http://legacy.example.net/a
Resolved: http://legacy.example.net/a
~~~

Không tự đổi **http** thành **https** chỉ vì base là HTTPS. Nếu đích là downgrade không được cho phép, client có thể **từ chối redirect**; đó là một **quyết định chính sách**, không phải phép resolution URI.

### 4.2. Có authority, không có scheme: chỉ kế thừa scheme

~~~text
Base:     https://api.example.com/v1/items/42
Location: //media.example.net:8443/files/42
Resolved: https://media.example.net:8443/files/42
~~~

Hostname, port và path của URI đích đến từ Location, không phải base. Việc đổi effective port 443 thành 8443 làm thay đổi origin.

### 4.3. Path rỗng: lưu ý query có/không có

~~~text
Base:      https://example.com/docs/intro?lang=vi
Location:  ?lang=en
Resolved:  https://example.com/docs/intro?lang=en
~~~

Không có path mới, nên giữ path **/docs/intro**. Vì reference có query **lang=en**, nó thay query **lang=vi**.

Nếu Location chỉ là **#chapter**, query **lang=vi** vẫn giữ nguyên vì reference không cung cấp query mới.

### 4.4. Path bắt đầu bằng /: bỏ thư mục cũ

~~~text
Base:      https://example.com/docs/http/intro
Location:  /guides/new
Resolved:  https://example.com/guides/new
~~~

Path mới bắt đầu tại root của authority, không ghép **/docs/http/**.

### 4.5. Relative path: merge rồi xử lý dot segments

~~~text
Base:      https://example.com/docs/http/intro
Location:  ../advanced
Merged:    /docs/http/../advanced
Resolved:  https://example.com/docs/advanced
~~~

**Bước merge** và **bước loại dot segments** đều quan trọng. Không dùng phép nối chuỗi đơn giản giữa base URL và Location.

## 5. Dấu slash cuối: một ký tự có thể đổi toàn bộ URL đích

So sánh hai URI base:

~~~text
Base A: https://example.com/manual
Base B: https://example.com/manual/
~~~

Với cùng **Location: next.html**:

~~~text
Base A + next.html -> https://example.com/next.html
Base B + next.html -> https://example.com/manual/next.html
~~~

Ở Base A, **manual** là segment cuối bị thay. Ở Base B, **manual/** biểu thị cấu trúc path kết thúc bằng separator, nên relative path được ghép vào sau nó.

Đây là quy tắc **URI reference resolution**, **không phải** suy đoán URL nào ứng với thư mục thật trên ổ đĩa của server.

### 5.1. Bảng thực hành với các dạng path

| Base URI | Location | URL đích |
|---|---|---|
| https://x.example/a/b | **c** | https://x.example/a/c |
| https://x.example/a/b/ | **c** | https://x.example/a/b/c |
| https://x.example/a/b | **./c** | https://x.example/a/c |
| https://x.example/a/b/ | **./c** | https://x.example/a/b/c |
| https://x.example/a/b | **../c** | https://x.example/c |
| https://x.example/a/b/ | **../c** | https://x.example/a/c |
| https://x.example/a/b | **.** | https://x.example/a/ |
| https://x.example/a/b/ | **.** | https://x.example/a/b/ |
| https://x.example/a/b | **/c** | https://x.example/c |
| https://x.example/a/b/ | **/c** | https://x.example/c |

**Một dấu slash đầu trong Location loại bỏ phụ thuộc vào base path**; một dấu slash cuối trong base lại rất quan trọng với reference không bắt đầu bằng slash.

### 5.2. Trường hợp path base rỗng

~~~text
Base:      https://example.com
Location:  login
Resolved:  https://example.com/login
~~~

Nếu base có authority nhưng path rỗng, thuật toán merge của RFC 3986 sẽ tạo path bắt đầu bằng **/** cho relative reference thích hợp.

Đây **không** có nghĩa mọi path rỗng hoặc dấu slash cuối có thể tùy tiện xóa khi ký URI hay so sánh byte.

### 5.3. Đừng tự chuẩn hóa slash cuối trước khi resolve

Giả sử hệ thống có:

~~~text
https://example.com/api/v1
https://example.com/api/v1/
~~~

Client dùng **Location: orders/42**. Nếu một helper “chuẩn hóa URL” tự thêm slash trước khi resolve thì kết quả có thể đổi từ **/api/orders/42** sang **/api/v1/orders/42**.

Đó là lỗi đáng kể khi xây HTTP client có base URL cấu hình hoặc xử lý redirect sau gateway. Nếu ứng dụng muốn dùng URL như một thư mục base, phải **thiết kế và ghi rõ dấu slash cuối** thay vì sửa mọi URL bất kể ngữ cảnh.

## 6. Dot segments, path normalization và ranh giới segment

Hai path segment đặc biệt:

- **.** biểu thị vị trí hiện tại trong phép resolution.
- **..** biểu thị đi lên một cấp logic trong path structure.

Ví dụ:

~~~text
Base:      https://example.com/a/b/c
Location:  ../d
Merged:    /a/b/../d
Resolved:  https://example.com/a/d
~~~

### 6.1. Loại dot segments theo thuật toán, không bằng replace tùy ý

| Path sau merge hoặc path của reference | Path sau loại dot segments |
|---|---|
| **/a/./b** | **/a/b** |
| **/a/b/../c** | **/a/c** |
| **/a/b/..** | **/a/** |
| **/a/b/.** | **/a/b/** |
| **/a/b/../../c** | **/c** |

Không được viết thuật toán kiểu “xóa mọi dấu chấm và mọi chuỗi hai dấu chấm”, vì:

~~~text
/docs/v1.2/guide.md
~~~

không chứa dot segment **.** hay **..** riêng biệt. **v1.2** và **guide.md** là path segment bình thường.

### 6.2. Relative reference có dấu chấm cần chú ý slash cuối

~~~text
Base:      https://example.com/a/b/c
Location:  ..
Resolved:  https://example.com/a/

Base:      https://example.com/a/b/c/
Location:  ..
Resolved:  https://example.com/a/b/
~~~

Dấu slash cuối ở URL đích trong các trường hợp này là một phần kết quả resolution, không nên tự bỏ.

### 6.3. Encoded slash không giống slash cấu trúc

So sánh:

~~~text
Location: /files/a%2Fb
Location: /files/a/b
~~~

Chuỗi **%2F** biểu diễn byte của dấu **/** trong phần percent-encoded. Không thể mặc định thay nó bằng dấu slash thô mà vẫn giữ cùng cấu trúc path. Router, proxy hoặc framework có thể coi encoded slash là dữ liệu, giải mã ở một tầng khác hoặc từ chối nó.

### 6.4. Encoded dot segments và multiple decoding

~~~text
/public/../admin
/public/%2E%2E/admin
/public/%252E%252E/admin
~~~

Ba raw path trên có thể được các tầng khác nhau xử lý khác nhau tùy parser/normalizer và chính sách decode. Đây là một lý do không được viết bộ xác thực bằng kiểm tra tiền tố raw **/public/** rồi để lớp khác resolve/normalize một cách không nhất quán.

Với redirect tự động từ URL bên ngoài, phải kiểm tra **URI đích thực sự** sau các bước parse và normalization hợp lệ; không decode lặp vô hạn để “biến chuỗi thành đẹp”.

### 6.5. Nhiều dấu slash liên tiếp

~~~text
/a//b
/a/b
~~~

là các path raw khác nhau. Không tự gộp **//** trong path như thể đó là cùng tài nguyên. Đặc biệt **Location: //host.example/a** lại là **network-path reference có authority**, hoàn toàn khác **Location: /a//b**.

## 7. Query-only Location, dấu ? rỗng và dữ liệu đã encode

Phần query không bị “thừa kế từng tham số”. Resolution làm việc trên **toàn bộ query component**, chứ không có thuật toán merge mặc định cho key/value.

### 7.1. Query mới thay query cũ

~~~text
Base:      https://api.example.com/search?q=java&page=1
Location:  ?page=2
Resolved:  https://api.example.com/search?page=2
~~~

Không có **q=java** trong URL đích. Nếu ứng dụng muốn giữ bộ lọc, server cần trả một reference có đầy đủ query mong muốn:

~~~http
HTTP/1.1 302 Found
Location: ?q=java&page=2
~~~

### 7.2. Dấu ? cuối có thể biểu thị query rỗng

~~~text
Base:      https://example.com/search?q=java
Location:  ?
Resolved:  https://example.com/search?
~~~

Reference **?** có query **rỗng nhưng hiện diện**; query cũ không còn. Chuỗi URI **/search?** có thể khác **/search** ở mức biểu diễn, chữ ký hoặc chính sách của ứng dụng dù nhiều server xử lý chúng giống nhau.

### 7.3. Một dấu = hoặc & có thể là dữ liệu

~~~text
Location: ?q=C%23
Location: ?q=a%26b
Location: ?q=C%2B%2B
~~~

Trong các API dùng form-style query parsing, những value trên có thể lần lượt được hiểu là **C#**, **a&b**, **C++**. Nếu server tạo **?q=a&b** trong khi muốn một value **a&b**, parser có thể tách thành hai cặp vì dấu **&** thô.

**URI resolution không có trách nhiệm decode query hay hiểu key=value.** Nó giữ cấu trúc URI reference. Các bước percent-decoding/form-decoding và diễn giải tham số xảy ra theo hợp đồng của ứng dụng sau đó.

### 7.4. Dấu cộng và dấu cách

~~~text
?q=java%20http
?q=java+http
~~~

Hai raw query khác nhau. Trong **application/x-www-form-urlencoded**, **+** thường biểu diễn dấu cách; trong URI nói chung, dấu cộng là một ký tự có ngữ nghĩa phụ thuộc ngữ cảnh. Redirect client không nên tự đổi **%20** thành **+** trong Location đã được ký hoặc cần giữ raw URI.

### 7.5. Tham số lặp không tự được hợp nhất

~~~text
Base:      https://example.com/filter?tag=java&tag=http
Location:  ?tag=network
Resolved:  https://example.com/filter?tag=network
~~~

Hai **tag** cũ đã bị thay bởi **query mới**, không phải được cộng thêm thành ba tags. Nếu cần hợp nhất danh sách, đó là công việc của code nghiệp vụ ở server trước khi sinh Location.

### 7.6. Relative Location có thể giữ nguyên query cũ

~~~text
Base:      https://example.com/filter?tag=java
Location:  #results
Resolved:  https://example.com/filter?tag=java#results
~~~

Vì Location không cung cấp query mới và không cung cấp path mới, query cũ được giữ trong phép resolution. **Không được diễn giải rằng mọi Location luôn xóa query**; hành vi tùy vào loại reference.

## 8. Fragment của Location và quy tắc đặc biệt với HTTP redirect 3xx

Fragment là phần sau ký tự **#**, thường dùng để chỉ vị trí hoặc trạng thái điều hướng ở phía client:

~~~text
https://docs.example.com/old#install
                            ^^^^^^^ fragment
~~~

**Fragment không nằm trong HTTP request target.** Client gửi:

~~~http
GET /old HTTP/1.1
Host: docs.example.com
~~~

Server không biết người dùng đang ở **#install** chỉ nhờ request HTTP này.

### 8.1. Location không chứa fragment: kế thừa fragment cũ

Giả sử người dùng mở:

~~~text
https://docs.example.com/old#install
~~~

Server trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
Content-Length: 0
~~~

Theo quy tắc HTTP redirect, nếu Location **không có fragment component**, user agent xử lý chuyển hướng như thể Location **kế thừa fragment** của URI reference dùng để tạo request target, nếu có.

~~~text
URL đích tại client: https://docs.example.com/new#install
HTTP request tiếp:  GET /new
~~~

Kế thừa fragment là hành vi của client, không phải server đọc được **#install**.

### 8.2. Location có fragment mới: thay fragment cũ

~~~http
HTTP/1.1 302 Found
Location: /new#examples
~~~

Với URL gốc **/old#install**, URL đích là **/new#examples**. Fragment đã được chỉ định tường minh trong Location nên không kế thừa fragment cũ.

### 8.3. Location có dấu # cuối: fragment rỗng tường minh

~~~text
Location: /new            -> không có fragment; có thể kế thừa #install
Location: /new#           -> có fragment rỗng; không kế thừa #install
Location: /new#examples   -> có fragment "examples"
~~~

Phân biệt **fragment vắng mặt** và **fragment rỗng hiện diện** rất quan trọng khi server muốn đặt lại vị trí điều hướng.

### 8.4. Query-only Location và fragment cũ

Nếu URL được dùng để điều hướng là **https://example.com/search?q=java#result**, server trả **Location: ?q=http**, thì:

1. URI resolution thay query thành **q=http**, giữ path **/search**.
2. Vì Location không có fragment, quy tắc redirect kế thừa **#result**.

URL điều hướng cuối cùng ở client:

~~~text
https://example.com/search?q=http#result
~~~

Trong HTTP request tiếp theo, client chỉ gửi path/query, không gửi **#result**.

### 8.5. Kế thừa fragment có thể xảy ra cả khi đổi origin

Giả sử:

~~~text
URL ban đầu: https://docs.example.com/old#section
Location:   https://other.example.net/new
~~~

Location không có fragment, nên user agent có thể đi đến:

~~~text
https://other.example.net/new#section
~~~

Đây là lý do **fragment không nên chứa bí mật** chỉ với giả định server ban đầu không nhận được nó. JavaScript của trang đích có thể đọc fragment tại origin mới theo các quy tắc của trình duyệt.

### 8.6. Tránh nhầm fragment với path và response status

Nếu **/new#missing** không trỏ đến phần tử HTML nào, server vẫn có thể trả **200 OK** cho **/new**. Việc định vị fragment xảy ra phía client, không tạo ra một status **404** riêng cho phần tử HTML không tồn tại.

## 9. URL đích đúng chưa đủ: status redirect quyết định method mới

Một Location tương đối cần được resolve theo URI, nhưng **request mới còn phụ thuộc vào status**.

| Status | Ý nghĩa | Hành vi khi chuyển hướng từ POST |
|---|---|---|
| **301 Moved Permanently** | Chuyển hướng lâu dài | User agent có thể chuyển **POST → GET** theo tương thích lịch sử |
| **302 Found** | Chuyển hướng tạm thời | User agent có thể chuyển **POST → GET** theo tương thích lịch sử |
| **303 See Other** | Xem tài nguyên khác để nhận kết quả | Thường tạo **GET**, hoặc HEAD trong trường hợp phù hợp |
| **307 Temporary Redirect** | Chuyển hướng tạm thời, không đổi method | **Giữ POST** nếu client theo |
| **308 Permanent Redirect** | Chuyển hướng lâu dài, không đổi method | **Giữ POST** nếu client theo |

Các hành vi trên áp dụng khi client **chấp nhận theo redirect**; client có thể dừng do chính sách an toàn, giới hạn số hops, loại body hoặc vấn đề phát lại stream.

### 9.1. POST → 303 → GET với Location tương đối

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BK-42","quantity":1}
~~~

Server trả:

~~~http
HTTP/1.1 303 See Other
Location: orders/123/receipt
Content-Length: 0
~~~

Base target URI:

~~~text
https://shop.example.com/checkout
~~~

Client resolve Location:

~~~text
https://shop.example.com/orders/123/receipt
~~~

Khi theo 303, client có thể gửi:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

Đây là mô hình **Post/Redirect/Get**. Không có quy tắc rằng response sau GET chắc chắn là **200**: đích có thể trả 2xx, 3xx, 4xx hoặc 5xx tùy tài nguyên và trạng thái hệ thống.

### 9.2. PUT/POST qua 307 hoặc 308

~~~http
PUT /uploads/42 HTTP/1.1
Host: files.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

Response:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /storage/uploads/42
Content-Length: 0
~~~

Nếu theo redirect, client cần giữ **PUT** khi tạo request mới tới **/storage/uploads/42**. Nhưng nếu body là một stream không thể đọc lại, client có thể **không tự động phát lại**. Việc giữ method **không bảo đảm** một thao tác ghi dữ liệu là an toàn để gửi trùng.

Đối với thanh toán, tạo đơn hoặc các thao tác không idempotent, API có thể cần idempotency key hoặc cơ chế chống duplicate requests.

### 9.3. Không tự tạo GET khi đọc được Location

Nếu nhận **308 Location: /new-endpoint** sau một PUT, việc tự tạo **GET /new-endpoint** là sai với ý nghĩa giữ method của 308. Nếu nhận 201 Location thì đó **không phải redirect**. Luôn xem **status + Location + method gốc + chính sách client** cùng nhau.

## 10. Redirect chain: dùng URI của hop hiện tại, không dùng URL đầu tiên

Một chuỗi thực tế có thể:

~~~text
1. GET https://api.example.com/v1/legacy
    |
    | 301 Location: /v2/catalog/
    v
2. GET https://api.example.com/v2/catalog/
    |
    | 302 Location: item/42?view=summary
    v
3. GET https://api.example.com/v2/catalog/item/42?view=summary
    |
    | 307 Location: //cdn.example.net/items/42
    v
4. GET https://cdn.example.net/items/42
    |
    | 200 OK
    v
Response cuối
~~~

Phép giải ở từng bước:

| Hop | Base dùng để resolve | Location | URI tiếp theo |
|---|---|---|---|
| 1 | https://api.example.com/v1/legacy | **/v2/catalog/** | https://api.example.com/v2/catalog/ |
| 2 | https://api.example.com/v2/catalog/ | **item/42?view=summary** | https://api.example.com/v2/catalog/item/42?view=summary |
| 3 | https://api.example.com/v2/catalog/item/42?view=summary | **//cdn.example.net/items/42** | https://cdn.example.net/items/42 |

Nếu dùng URI của hop 1 để resolve **item/42**, bạn sẽ tính sai đường dẫn. Nếu dùng authority ở hop 2 để resolve reference của hop 3, bạn sẽ không nhận ra redirect đã **đổi hostname sang cdn.example.net**.

### Giới hạn redirect và vòng lặp

Ví dụ lỗi:

~~~text
/a  --302 Location: /b--> /b
/b  --302 Location: /a--> /a
~~~

Hoặc:

~~~text
/docs/ --301 Location: /docs--> /docs
/docs  --301 Location: /docs/--> /docs/
~~~

Mỗi reference riêng lẻ đều có thể resolve hợp lệ nhưng cả chain tạo **vòng lặp**. Client cần giới hạn số redirect, tổng thời gian, kiểm tra URL đã truy cập và tuân thủ chính sách phát lại request.

**Không phải mọi chuỗi quay lại cùng path là cùng một vòng lặp:** nếu method hoặc query thay đổi có chủ đích, cần đánh giá theo ngữ nghĩa của request. Nhưng một HTTP client an toàn phải ngăn việc theo vô hạn.

### Gặp Location không hợp lệ hoặc thiếu

Nếu response thuộc loại redirect mà **không có Location hợp lệ**, client không thể đoán đích từ status code. Một thư viện có thể trả response 3xx cho ứng dụng, báo lỗi hoặc không theo redirect; kiểm tra chính sách/phiên bản cụ thể thay vì giả định luôn có request mới.

## 11. Khác origin, scheme và port: Location có thể đổi kết nối

**Origin** của URL HTTP(S) xét theo bộ:

~~~text
(scheme, hostname, effective port)
~~~

Path và query không phải thành phần xác định origin. Các loại Location khác nhau có thể giữ hoặc thay bộ ba này:

| Base | Location | Origin đích |
|---|---|---|
| https://api.example.com/a | **/b** | (https, api.example.com, 443) |
| https://api.example.com/a | **../b** | (https, api.example.com, 443) |
| https://api.example.com/a | **//api.example.com:8443/b** | (https, api.example.com, 8443) |
| https://api.example.com/a | **//login.example.com/b** | (https, login.example.com, 443) |
| https://api.example.com/a | **http://api.example.com/b** | (http, api.example.com, 80) |

### 11.1. Network-path reference có thể đổi origin mà không ghi scheme

~~~http
Location: //login.example.com/session
~~~

Vì có **//** đầu, reference cung cấp authority mới. Với base HTTPS, đích là **https://login.example.com/session**, không phải path tương đối **/login.example.com/session** trên hostname cũ.

### 11.2. HTTP → HTTPS và HTTPS → HTTP

~~~text
Location: https://api.example.com/new   (từ request HTTP)
Location: http://api.example.com/new    (từ request HTTPS)
~~~

Phép URI resolution chấp nhận scheme tường minh của reference; **điều đó không có nghĩa client phải theo**. Redirect sang HTTP từ trang HTTPS là nguy cơ **downgrade**. Java/browser có những chính sách khác nhau về việc từ chối hoặc nâng cấp kết nối theo HSTS, Fetch và cấu hình client.

### 11.3. Authorization, Cookie và credentials

Nếu request đầu có:

~~~http
Authorization: Bearer <token>
Cookie: session=<value>
~~~

thì redirect sang hostname khác **không đồng nghĩa** các credentials ấy được phép gửi tiếp. Browser quyết định cookie theo Domain/Path/Secure/SameSite và chính sách tương ứng. HTTP client cần không sao chép Authorization hoặc API key sang origin không được phép.

Một cách tự cài đặt redirect không an toàn:

~~~text
for each Location:
    next = resolve(current, Location)
    send(next, allPreviousHeaders, allPreviousBody)
~~~

Thiết kế này bỏ qua thay đổi origin, trạng thái xác thực, method mới, replay body và khả năng SSRF. Hãy sử dụng HTTP client có chính sách thích hợp hoặc triển khai kiểm soát rõ ràng từng bước.

### 11.4. CORS trong trình duyệt

JavaScript gọi một API cross-origin còn chịu **Fetch redirect mode** và **CORS**. HTTP Location hợp lệ không đảm bảo trang JavaScript được phép đọc response sau redirect. Các lỗi CORS có thể xuất hiện ở hop mới hoặc preflight; cần đối chiếu origin public, response headers và chính sách browser.

## 12. Reverse proxy: vì sao Location tương đối vẫn có thể sai?

Giả sử API công khai:

~~~text
https://api.example.com/v1/orders/42
~~~

Gateway chuyển upstream:

~~~text
http://orders-service:8080/orders/42
~~~

Ứng dụng Java tạo:

~~~http
HTTP/1.1 302 Found
Location: /orders/43
~~~

Client public resolve thành:

~~~text
https://api.example.com/orders/43
~~~

Đây là URL trên **hostname public**, nhưng có thể **sai public path** vì thiếu **/v1/**. Một relative Location không tự khôi phục prefix đã bị gateway bỏ.

### 12.1. Cách sửa theo contract

Nếu gateway chỉ phục vụ route bên dưới **/v1**, Location phù hợp có thể là:

~~~http
Location: /v1/orders/43
~~~

Hoặc ứng dụng/proxy tái dựng URL đích chính xác bằng **public base URL** đã cấu hình và kiểm tra:

~~~text
https://api.example.com/v1/orders/43
~~~

Không nên trả:

~~~http
Location: http://orders-service:8080/orders/43
~~~

cho browser ngoài Internet. Host nội bộ có thể không được DNS ngoài phân giải, không truy cập được và làm lộ chi tiết triển khai.

### 12.2. Forwarded metadata và ranh giới tin cậy

Reverse proxy có thể truyền:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

Ứng dụng/framework có thể dùng metadata từ **proxy đáng tin cậy** để tái dựng scheme/authority/prefix public. Tuy nhiên **X-Forwarded-Prefix** không được mọi framework xử lý giống nhau, và forwarded headers từ client có thể bị giả mạo nếu proxy không lọc hoặc ghi đè.

**Không được coi Host, Forwarded hoặc X-Forwarded-Host bất kỳ là nguồn sự thật tuyệt đối** để xây link reset password/callback. Những link nhạy cảm thường cần public base URL cấu hình hoặc allowlist hostname.

### 12.3. Redirect loop vì scheme bên trong khác bên ngoài

~~~text
Browser: HTTPS /account
       |
       v
Gateway kết thúc TLS, gọi backend qua HTTP
       |
       v
Backend thấy HTTP -> Location: https://api.example.com/account
       |
       v
Browser gọi HTTPS lần nữa -> gateway lại dùng HTTP -> ...
~~~

Vòng lặp này xảy ra dù Location **đúng cú pháp**. Cần phân biệt **scheme public** và **scheme của chặng upstream**, quy định tầng chịu trách nhiệm nâng cấp HTTP→HTTPS và dùng forwarded metadata tin cậy.

## 13. Cache của response redirect và Location tương đối

HTTP cache có thể lưu lại **chính response chuyển hướng**, không chỉ representation cuối cùng.

~~~text
GET /old
   |
   | 301 Location: /new
   | Cache-Control: max-age=3600
   v
GET /new
   |
   | 200 OK + body
   v
Hiển thị nội dung
~~~

Response **301 của /old** và response **200 của /new** là **hai response khác nhau** với target URI, headers và chính sách cache riêng.

### 13.1. Redirect được cache vẫn cần base URI đúng

Giả sử cache lưu:

~~~http
HTTP/1.1 301 Moved Permanently
Location: ../guide
Cache-Control: max-age=300
~~~

cho target:

~~~text
https://example.com/docs/http/old
~~~

Khi response được tái sử dụng hợp lệ, client vẫn phải resolve **../guide** theo target URI được đáp ứng, dẫn tới:

~~~text
https://example.com/docs/guide
~~~

Cache không thể đơn giản lấy raw Location **../guide** làm URL tuyệt đối. **Response 3xx và target URI của nó** cùng tạo ra ngữ cảnh resolution.

### 13.2. 301/308 và 302/307 không đồng nhất về cache

Các mã 301/308 có thể được cache theo ngữ nghĩa HTTP, trong những điều kiện thích hợp kể cả với cách xác định freshness heuristic. 302/307 có thể được cache khi metadata freshness và các điều kiện áp dụng cho phép.

**Không phải mọi redirect lâu dài được cache mãi mãi**, cũng không phải mọi redirect tạm thời đều không cache được. Khi thấy Location cũ sau khi sửa server, hãy kiểm tra browser/proxy/CDN cache, **Cache-Control**, **Expires** và cách invalidation của hệ thống.

### 13.3. Query ảnh hưởng cache key

~~~text
https://example.com/docs?lang=vi
https://example.com/docs?lang=en
~~~

Đây là hai target URI khác nhau. Server có thể trả Location **/vi/docs** và **/en/docs** tương ứng. Cache không được bỏ query nếu điều đó khiến các response vốn khác nhau bị gộp.

Header **Vary** còn có thể tham gia lựa chọn response dựa trên request headers, ví dụ server chọn Location theo **Accept-Language**. Cần kiểm tra cả query, method, cache directives và Vary, không chỉ path.

### 13.4. Fragment không nằm trong HTTP cache key

Nếu hai điều hướng khác nhau chỉ ở **#intro** và **#advanced**, chúng có thể chia sẻ response HTTP cho cùng target URI vì fragment không được gửi. Khi Location không chỉ định fragment, user agent áp dụng **fragment inheritance riêng** trong từng điều hướng.

## 14. Location trong 201 Created và Content-Location không phải URI redirect

Trường Location cũng có thể có mặt ở response không thuộc nhóm 3xx.

### 14.1. 201 Created dùng Location để chỉ tài nguyên mới

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BK-42"}
~~~

Server có thể trả:

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123,"status":"created"}
~~~

Ở đây **/orders/123** là URI reference nhận diện **tài nguyên chính vừa tạo** theo ngữ nghĩa 201. Client có thể resolve nó bằng cách dùng target URI của request, nhưng **201 không yêu cầu client tự động GET sang URL mới**.

### 14.2. So sánh cùng Location nhưng khác status

| Response | Ý nghĩa |
|---|---|
| **201 Created + Location: /orders/123** | Một tài nguyên đã được tạo; Location chỉ tài nguyên chính vừa tạo |
| **303 See Other + Location: /orders/123** | Có thể thực hiện retrieval request tới URI khác để xem kết quả |
| **307 Temporary Redirect + Location: /orders/123** | Tạm thời chuyển request; giữ method khi theo |

Vì vậy, **không thể quyết định method mới chỉ từ chuỗi Location**.

### 14.3. Content-Location có mục đích khác

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /orders/123?view=summary

{"id":123,"status":"created"}
~~~

**Content-Location** liên hệ URI với **representation chứa trong response** theo quy tắc HTTP. Nó **không phải một lệnh chuyển hướng** và không nên được đưa qua redirect engine chỉ vì có hình thức URI reference.

### 14.4. 304 Not Modified không dùng Location để đi đến URL khác

~~~http
GET /docs/guide HTTP/1.1
Host: example.com
If-None-Match: "guide-v3"
~~~

Response:

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v3"
Cache-Control: max-age=60
~~~

Client/cache dùng thông tin này để cập nhật hoặc tái sử dụng representation đã lưu theo điều kiện HTTP. Nó **không** có nghĩa “request tiếp theo là GET tới Location”, kể cả vì 304 thuộc nhóm mã 3xx.

## 15. Bảo mật khi một URI reference có thể thay đổi đích

### 15.1. Một Location trông tương đối vẫn có thể đổi hostname

~~~http
Location: //untrusted.example.net/login
~~~

Nếu chỉ kiểm tra rằng Location **không bắt đầu bằng https://**, hệ thống có thể bỏ qua dạng network-path reference. Sau resolution, đích vẫn có **hostname khác** và có thể là cross-origin.

**Luôn parse + resolve trước khi áp chính sách an toàn**, không dựa vào dấu slash đầu theo cảm giác.

### 15.2. Open redirect trong tham số next

Một ứng dụng có thể nhận:

~~~text
/login?next=/dashboard
~~~

rồi redirect sau đăng nhập. Nếu cho phép **next** từ dữ liệu người dùng mà không kiểm tra, một giá trị **//other.example.net/** có thể thoát ra khỏi origin.

Các bước phòng tránh:

1. Xác định app có chỉ cho phép **relative paths trên cùng origin** hay có cho phép host ngoài.
2. Parse và resolve next theo **base URI tin cậy**.
3. Kiểm tra scheme, hostname, effective port và path đã normalize theo chính sách.
4. Không dùng phép so chuỗi như **contains("trusted.example")** để quyết định hostname.
5. Chỉ tạo Location khi đích thực sự được phép; không chỉ encode tham số rồi coi nó là an toàn.

### 15.3. Userinfo có thể đánh lừa kiểm tra hostname

~~~text
https://trusted.example@other.example/path
~~~

Đây là URI có **userinfo** trước dấu @; host thực là **other.example**. Kiểm tra kiểu **startsWith("https://trusted.example")** có thể chấp nhận nhầm.

### 15.4. SSRF qua redirect chain

Backend tự tải một URL do người dùng gửi:

~~~text
GET https://public.example.net/feed
  |
  | 302 Location: http://internal-service.local/admin
  v
GET http://internal-service.local/admin
~~~

Nếu HTTP client tự theo Location mà không kiểm tra lại đích, có thể truy cập mạng nội bộ trái chính sách (**SSRF**). Cần validate **mỗi hop**, bao gồm scheme, host, port và **địa chỉ kết nối thực tế** theo chính sách mạng; hạn chế redirects, timeout và xử lý DNS thay đổi phù hợp.

### 15.5. Không chuyển credentials sang origin khác tùy tiện

Nếu request ban đầu có Authorization hoặc các API keys, client không được sao chép tất cả headers sang URI sau Location mà không xét origin. Các thư viện HTTP có chính sách khác nhau về việc giữ/bỏ credentials; khi viết code redirect thủ công, đây là bước bắt buộc kiểm tra.

### 15.6. Percent-encoding không tự tạo ranh giới tin cậy

~~~text
Location: /files/a%2Fb
Location: /files/a/b
Location: /files/a%252Fb
~~~

Những URI này có thể được backend/router phân tích khác nhau. Đừng decode toàn URL nhiều lần trước khi kiểm tra route hoặc quyền truy cập. Khi proxy, gateway và backend không đồng nhất về decoding/normalization, một đường dẫn trông an toàn ở một lớp có thể được lớp khác xử lý như tài nguyên khác.

### 15.7. URI nhạy cảm và dữ liệu trong fragment

Fragment có thể được kế thừa qua redirect tới origin khác nếu Location không chỉ định fragment. Mặc dù fragment không được gửi trong HTTP request target, JavaScript ở trang đích có thể đọc fragment. Không dùng fragment để chứa bí mật chỉ vì “server ban đầu không nhìn thấy”.

### 15.8. Chọn chính sách scheme an toàn

Không cho phép tự động theo bất kỳ scheme nào chỉ vì chuỗi là URI reference parse được:

~~~text
Location: file:///...
Location: data:...
Location: javascript:...
~~~

Một HTTP client tải tài nguyên thường chỉ nên cho phép scheme **http/https** trong phạm vi được phép. Browser và client libraries có thể từ chối một số scheme khác, nhưng thiết kế an toàn cần xác định chính sách rõ ràng.

## 16. Java: java.net.URI.resolve() và cách đọc Location

Java có hai API thường gặp:

- **java.net.URI** xử lý cú pháp URI/URI reference, bao gồm resolve và normalize.
- **java.net.http.HttpClient** gửi request và có thể theo redirect theo chính sách.

Đây là **hai trách nhiệm khác nhau**. Một URI reference có thể resolve hợp lệ nhưng client vẫn không được phép gửi HTTP request tới đích.

### 16.1. Resolve path-absolute và path-relative

~~~java
import java.net.URI;

public class ResolveLocationDemo {
    public static void main(String[] args) {
        URI requestUri = URI.create(
            "https://api.example.com/v1/orders/42?view=full"
        );

        System.out.println(requestUri.resolve("/v2/orders/42"));
        // https://api.example.com/v2/orders/42

        System.out.println(requestUri.resolve("43"));
        // https://api.example.com/v1/orders/43

        System.out.println(requestUri.resolve("./43"));
        // https://api.example.com/v1/orders/43

        System.out.println(requestUri.resolve("../43"));
        // https://api.example.com/v1/43

        System.out.println(
            requestUri.resolve("//cdn.example.net/items/42")
        );
        // https://cdn.example.net/items/42
    }
}
~~~

Các phép trên là **xử lý trong bộ nhớ**, không gọi mạng. Chúng minh họa vì sao không được nối **base.toString() + location**.

### 16.2. Tại sao cần phân biệt raw path, query và fragment?

~~~java
import java.net.URI;

public class UriComponentsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://example.com/docs/a%2Fb?q=C%23#section"
        );

        System.out.println(uri.getRawPath());
        // /docs/a%2Fb

        System.out.println(uri.getPath());
        // /docs/a/b

        System.out.println(uri.getRawQuery());
        // q=C%23

        System.out.println(uri.getRawFragment());
        // section
    }
}
~~~

**getRawPath()** giữ percent escapes, còn **getPath()** trả đường dẫn đã decode theo API Java. Không dùng path đã decode để tự xác định ranh giới raw segments khi proxy hoặc router cần phân biệt **%2F** và dấu slash thô.

### 16.3. Dấu slash cuối trong URI.resolve()

~~~java
import java.net.URI;

public class TrailingSlashDemo {
    public static void main(String[] args) {
        URI baseA = URI.create("https://example.com/manual");
        URI baseB = URI.create("https://example.com/manual/");

        System.out.println(baseA.resolve("next.html"));
        // https://example.com/next.html

        System.out.println(baseB.resolve("next.html"));
        // https://example.com/manual/next.html
    }
}
~~~

Hãy dùng ví dụ này để xác định ngay từ thiết kế liệu base URL cấu hình đóng vai trò một *thư mục URI* hay một tài nguyên cuối.

### 16.4. Query-only và fragment-only là trường hợp biên cần test

Theo RFC 3986:

~~~text
Base:      https://example.com/search?q=java
Location:  ?q=http
Expected:  https://example.com/search?q=http

Base:      https://example.com/search?q=java
Location:  #results
Expected:  https://example.com/search?q=java#results
~~~

Các thư viện URI/URL có thể có những khác biệt ở một số trường hợp biên của URI resolution. Khi xây một redirect engine phục vụ nhiều loại client, hãy kiểm thử **query-only, fragment-only, empty query, trailing slash và escaped characters** với phiên bản runtime cụ thể, đối chiếu quy tắc RFC và hành vi user agent mục tiêu.

Đặc biệt, quy tắc **fragment inheritance của HTTP 3xx** là bước riêng trên ngữ nghĩa redirect; không nên nhầm nó với phép gọi URI.resolve() đơn thuần.

### 16.5. HttpClient không tự theo redirect

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectRedirectDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        URI target = URI.create(
            "https://docs.example.com/old"
        );

        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());

        response.headers()
            .firstValue("Location")
            .ifPresent(value -> {
                URI next = response.uri().resolve(value);
                System.out.println("Location: " + value);
                System.out.println("Resolved: " + next);
            });
    }
}
~~~

Đoạn code **gửi request thật nếu được chạy**; hostname trong ví dụ là tên minh họa, không bảo đảm tồn tại hoặc trả redirect. Cấu hình **Redirect.NEVER** cho phép code quan sát status/Location của response đầu thay vì tự theo Location.

**Lưu ý:** Đoạn code in URI đã resolve **không tự xác minh URL đó an toàn**. Không gọi URI mới trước khi áp chính sách scheme/host/port/redirect phù hợp. Với Location thiếu, không có URI đích để tự suy đoán.

### 16.6. Cho HttpClient theo redirect có kiểm soát

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class FollowRedirectDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.com/old")
            )
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println(response.statusCode());
        System.out.println(response.uri());
        response.previousResponse().ifPresent(previous ->
            System.out.println(
                "Previous status: " + previous.statusCode()
            )
        );
    }
}
~~~

Chính sách của Java HttpClient:

| Chế độ | Ý nghĩa |
|---|---|
| **Redirect.NEVER** | Không tự động theo redirect |
| **Redirect.NORMAL** | Theo redirect được phép, nhưng không tự chuyển từ HTTPS sang HTTP |
| **Redirect.ALWAYS** | Cho phép chính sách rộng hơn, vẫn chịu các quy tắc của client/giao thức |

**response.uri()** cho biết URI liên quan response nhận được; khi client đã theo redirect, nó có thể là URL cuối. **previousResponse()** giúp truy vết response trước nếu có redirect đã được theo.

Không suy rằng **ALWAYS** là an toàn cho backend tải URL bất kỳ, và không suy rằng thư viện có thể phát lại mọi POST body stream. Với các request chứa credentials, upload hoặc thực hiện thao tác ghi, cần nghiên cứu cụ thể hành vi của phiên bản client và kiểm thử.

### 16.7. Java URI không thay thế redirect policy

~~~java
URI current = URI.create(
    "https://api.example.com/v1/orders/42"
);
URI reference = URI.create("//untrusted.example.net/admin");
URI next = current.resolve(reference);
~~~

**next** resolve thành **https://untrusted.example.net/admin**. Đây là kết quả cú pháp hợp lệ nhưng có thể **không được phép** theo chính sách bảo mật của ứng dụng. URI.resolve không tự kiểm tra open redirect, SSRF, certificate pinning, Authorization hay CORS.

## 17. JavaScript: new URL(location, base) trong môi trường web

Trình duyệt có **WHATWG URL API**, cho phép parse/resolve tương đối theo một base URL:

~~~javascript
const base = "https://api.example.com/v1/orders/42?view=full";

console.log(new URL("43", base).href);
// https://api.example.com/v1/orders/43

console.log(new URL("../43", base).href);
// https://api.example.com/v1/43

console.log(new URL("/v2/orders/42", base).href);
// https://api.example.com/v2/orders/42

console.log(new URL("?view=compact", base).href);
// https://api.example.com/v1/orders/42?view=compact

console.log(new URL("#details", base).href);
// https://api.example.com/v1/orders/42?view=full#details

console.log(new URL("//cdn.example.net/files", base).href);
// https://cdn.example.net/files
~~~

**new URL(relative, base)** xử lý cả dấu slash cuối, query-only và network-path reference theo quy tắc URL của môi trường web. Không thay bằng phép nối:

~~~javascript
// Sai tư duy:
const wrong = base + "../43";
~~~

### 17.1. Phân biệt resolution và redirect của fetch()

~~~javascript
const response = await fetch(
  "https://api.example.com/v1/orders/42",
  { redirect: "follow" }
);

console.log(response.url);
console.log(response.redirected);
~~~

**fetch()** có chính sách xử lý redirect riêng. **response.url** cho biết URL liên quan response cuối nếu request hoàn tất thành công theo policy; **response.redirected** cho biết response có đến qua redirect đã được theo hay không. Trong trình duyệt, Fetch và CORS có thể hạn chế request hoặc khả năng đọc response.

### 17.2. redirect: "manual" không bảo đảm đọc được Location

~~~javascript
const response = await fetch(
  "https://api.example.com/v1/orders/42",
  { redirect: "manual" }
);
~~~

Trong browser, một manual redirect có thể được biểu diễn dưới dạng **opaqueredirect**; code JavaScript **không thể mặc định đọc Location** để tự xử lý. Điều này khác với việc backend dùng Java HttpClient với Redirect.NEVER và trực tiếp đọc response header.

### 17.3. Không lấy response.redirected làm kiểm tra bảo mật ban đầu

Khi fetch đã tự theo redirect và **response.redirected** là true, request tới đích mới có thể **đã được gửi**. Nếu yêu cầu là ngăn credentials/dữ liệu gửi tới origin không được phép, phải dùng chính sách redirect và phương thức kiểm soát **trước khi request rời client**, không chỉ kiểm tra sau khi nhận response cuối.

## 18. Spring MVC: tạo Location tương đối đúng chủ đích

Ở phía server Java/Spring, **ResponseEntity** có thể đặt status và Location rõ ràng.

### 18.1. Trả Location là path tuyệt đối từ root

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GuideRedirectController {
    @GetMapping("/old-guide")
    public ResponseEntity<Void> oldGuide() {
        return ResponseEntity
            .status(HttpStatus.MOVED_PERMANENTLY)
            .location(URI.create("/guides/http"))
            .build();
    }
}
~~~

Khi client public gọi **https://docs.example.com/old-guide**, response 301 Location **/guides/http** sẽ được resolve thành **https://docs.example.com/guides/http**.

### 18.2. Trả Location là relative path

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RelativeGuideController {
    @GetMapping("/docs/http/intro")
    public ResponseEntity<Void> advanced() {
        return ResponseEntity
            .status(HttpStatus.FOUND)
            .location(URI.create("../advanced"))
            .build();
    }
}
~~~

Nếu client gọi **https://docs.example.com/docs/http/intro**, URL đích là **https://docs.example.com/docs/advanced**. Nếu đường dẫn public khác do proxy rewrite, kết quả cũng phải tính theo **public request target**, không theo route nội bộ của controller.

### 18.3. POST → 303 See Other

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutController {
    @PostMapping("/checkout")
    public ResponseEntity<Void> checkout() {
        // Minh họa: giả sử nghiệp vụ tạo thành công đơn số 123.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/orders/123/receipt"))
            .build();
    }
}
~~~

Đây chỉ là code minh họa **tạo redirect**, không bao gồm validation, authorization hoặc xử lý giao dịch thực tế. Client theo 303 có thể dùng GET để xem biên nhận; nó **không** giữ nguyên POST như 307/308.

### 18.4. Nếu cần URL tuyệt đối

Với một callback URL hoặc link email cần hostname công khai cố định:

~~~java
import java.net.URI;

URI publicBase = URI.create(
    "https://api.example.com/v1/"
);
URI publicOrder = publicBase.resolve("orders/123");

System.out.println(publicOrder);
// https://api.example.com/v1/orders/123
~~~

**Không tạo absolute Location bằng hostname/cổng nội bộ** hoặc bằng giá trị Host/X-Forwarded-Host chưa được xác minh. Khi app phục vụ nhiều public domains, cần chọn base URL theo contract/allowlist thay vì suy từ máy chủ backend.

### 18.5. Không tự encode lại URI đã có percent escapes

~~~text
Location: /docs/c%C3%A0-ph%C3%AA
~~~

Nếu code đã tạo raw URI đúng, nhưng tiếp tục đưa nó vào một encoder vốn mong dữ liệu path chưa encode, dấu **%** có thể bị biến thành **%25**. Redirect mới trỏ sang path khác. Hãy xác định rõ API builder đang nhận **raw value** hay **already encoded URI reference**.

## 19. Quan sát Location và URL đích bằng curl

### 19.1. Xem redirect đầu tiên, chưa theo redirect

~~~bash
curl -v 'https://example.com/old'
~~~

Khi server trả 3xx, output verbose có thể thể hiện status và Location. Đây là cách tốt để xem **giá trị Location nguyên gốc** trước khi client theo redirect. URL minh họa không được bảo đảm thực sự trả 3xx; hãy chạy trên API/test server bạn quản lý.

### 19.2. Theo redirect và quan sát từng hop

~~~bash
curl -L -v --max-redirs 5 'https://example.com/old'
~~~

| Tùy chọn | Ý nghĩa |
|---|---|
| **-L**, **--location** | Theo Location khi curl cho phép |
| **-v**, **--verbose** | Hiển thị thông tin kết nối, request và response |
| **--max-redirs 5** | Giới hạn số redirect được theo |
| **-I** | Thường gửi HEAD để lấy headers, khác với GET |
| **-i** | Kèm response headers vào output |

**Không dùng -I như bằng chứng duy nhất** cho redirect của GET/POST. HEAD có thể được server xử lý khác. Với PowerShell, có thể gọi **curl.exe** để tránh nhầm với lệnh/alias khác tên.

### 19.3. Cẩn thận khi kiểm tra POST

~~~bash
curl -v -H 'Content-Type: application/json' \
  --data '{"sku":"BK-42"}' \
  'https://example.com/checkout'
~~~

Thêm **-L** có thể làm curl theo các redirect theo chính sách của công cụ. Hành vi chuyển method tùy status và tùy chọn curl. Không dùng **-X POST** một cách tùy tiện để “đảm bảo luôn là POST”: nó có thể tạo kết quả khó hiểu khi một redirect theo ngữ nghĩa cần chuyển sang GET.

Hãy xem **method thực của từng request** trong trace thay vì chỉ dựa vào lệnh ban đầu.

### 19.4. Giữ nguyên raw path khi điều tra normalization

Một số HTTP client/tool có thể tự chuẩn hóa dot segments trước khi gửi. Trong curl, tùy chọn **--path-as-is** có thể được dùng khi cần quan sát cách server/proxy xử lý path chứa **.** và **..** mà curl bình thường có thể rút gọn. Chỉ thử trên hệ thống có quyền kiểm tra; đây là công cụ chẩn đoán, không phải cách vượt qua chính sách server.

### 19.5. Log theo từng hop

Một bảng trace mẫu, đã loại dữ liệu nhạy cảm:

| Hop | Method | URL request | Status | Raw Location | URL sau resolve |
|---|---|---|---|---|---|
| 1 | GET | https://example.com/old | 301 | **/docs/** | https://example.com/docs/ |
| 2 | GET | https://example.com/docs/ | 302 | **next** | https://example.com/docs/next |
| 3 | GET | https://example.com/docs/next | 200 | — | — |

Nên log thời gian, request ID/correlation ID, upstream status và response headers được phép ghi. **Không ghi Authorization, Cookie, token hoặc full query bí mật** vào log không được kiểm soát.

## 20. Bảng chẩn đoán các lỗi Location tương đối

| Triệu chứng | Giả thuyết cần xem | Cách xác minh |
|---|---|---|
| Redirect đến sai thư mục | Dấu slash cuối của base khác dự kiến | So sánh **/docs** và **/docs/** trước khi resolve |
| Location **next** cho đích không đúng | Đã nhầm relative-path với root-path | Kiểm tra base directory và URI resolution |
| Location **/next** mất prefix **/v1** | Gateway rewrite path nhưng backend tạo root path nội bộ | Xem public path, upstream path và X-Forwarded-Prefix/config |
| Location **?page=2** mất bộ lọc cũ | Query mới thay toàn bộ query cũ | Kiểm tra Location có đủ các tham số cần giữ không |
| Location **//cdn...** đổi hostname | Nhầm network-path reference thành path thường | Resolve để xác định authority mới |
| URL sau redirect giữ **#fragment** | HTTP 3xx fragment inheritance | Kiểm tra Location có fragment hay không |
| Location **/new#** không giữ fragment | Fragment rỗng tường minh | Phân biệt thiếu dấu **#** với **#** cuối |
| 404 sau redirect dù 302 hợp lệ | URL đích hoặc route không tồn tại | Gọi trực tiếp URI sau resolve, xem status và path |
| Too many redirects | Loop do slash/scheme/prefix/proxy | Ghi status và Location từng hop |
| POST thành GET ngoài ý định | Dùng 301/302/303 hoặc chính sách client khác dự kiến | So status và method thật của request mới |
| POST body không phát lại được | Stream không replayable qua 307/308 | Kiểm tra body publisher/client behavior |
| Redirect bị cache quá lâu | 301/308 và cache policy | Kiểm tra browser/CDN/proxy cache, Cache-Control |
| Lỗi TLS sau redirect | Host/port/scheme đích khác | Kiểm tra chứng chỉ, DNS và kết nối của hop mới |
| Lỗi CORS sau redirect | Origin đích và Fetch policy | Kiểm tra preflight, Origin, response headers |
| Token bị lộ sang host khác | Copy Authorization/headers khi cross-origin | Kiểm tra logic follow redirect và credential policy |
| Backend URL nội bộ xuất hiện | App xây Location từ upstream host | Kiểm tra public base URL và forwarded metadata tin cậy |

### Quy trình kiểm tra 8 bước

1. **Đọc status đầu tiên:** 301, 302, 303, 307, 308 hay không phải redirect như 304/201?
2. **Lấy target URI public của chính request đó:** scheme, host, port, raw path/query, không lấy URI upstream làm base.
3. **Đọc Location nguyên văn:** absolute URI, **//authority**, **/path**, **path**, **?query**, **#fragment** hay một trường hợp biên khác?
4. **Resolve URI theo đúng thuật toán:** merge path, xử lý slash cuối/dot segments, giữ/thay query theo reference.
5. **Áp fragment inheritance của HTTP 3xx** nếu Location không có fragment và URI reference ban đầu có fragment.
6. **Kiểm tra chính sách:** scheme/host/port, credentials, CORS, body replay, SSRF, giới hạn redirect.
7. **Theo từng hop nếu được phép:** ghi method, status, raw Location và resolved URL cho từng response.
8. **Kiểm tra response cuối và cache:** không dừng ở việc URL trông đúng; kiểm tra headers/body, redirect loop và caching.

## 21. Bài tập thực hành có đáp án

Các bài sau chủ yếu yêu cầu **tính URL đích** trước khi nghĩ đến request mới. Với những bài có status 3xx, giả sử client theo redirect khi được phép. Những domain ví dụ đều là tên minh họa.

### Bài 1 — Location bắt đầu bằng /

Base URI là **https://docs.example.com/old/guide**. Server trả **Location: /new/guide**. URL đích là gì?

**Đáp án:** **https://docs.example.com/new/guide**. Dấu **/** đầu làm path bắt đầu từ root của cùng scheme/authority.

### Bài 2 — Location không có slash đầu

Base URI là **https://docs.example.com/old/guide**. Server trả **Location: new**. URL đích là gì?

**Đáp án:** **https://docs.example.com/old/new**. Reference **new** thay segment cuối **guide** trong path của base.

### Bài 3 — Dấu slash cuối của base

So sánh hai trường hợp cùng **Location: next**:

~~~text
A. https://example.com/docs
B. https://example.com/docs/
~~~

**Đáp án:** A → **https://example.com/next**. B → **https://example.com/docs/next**. Dấu slash cuối làm thay đổi thư mục base.

### Bài 4 — Một cấp ..

Base **https://example.com/a/b/c**, Location **../d**. URL đích?

**Đáp án:** **https://example.com/a/d**. Merge **/a/b/../d**, sau đó loại dot segments.

### Bài 5 — Hai cấp ..

Base **https://example.com/a/b/c**, Location **../../d**. URL đích?

**Đáp án:** **https://example.com/d**. Merge **/a/b/../../d**, rồi loại hai cấp logic **b** và **a**.

### Bài 6 — Dấu chấm đơn

Base **https://example.com/a/b/c**, Location **.**. URL đích sau URI resolution?

**Đáp án:** **https://example.com/a/b/**. Reference **.** chỉ thư mục logic của base, path kết thúc bằng slash.

### Bài 7 — Dot segment không phải mọi dấu chấm

Base **https://example.com/docs/v1.2/guide.md**, Location **../intro.md**. Có được xóa đoạn **v1.2** chỉ vì nó chứa dấu chấm không?

**Đáp án:** **Không.** **v1.2** là một path segment bình thường. URL đích sau merge/dot-segment removal là **https://example.com/docs/intro.md** vì reference **..** đi lên một cấp, không phải vì dấu chấm trong v1.2.

### Bài 8 — Tham chiếu network-path

Base **https://api.example.com/a**, Location **//cdn.example.net/files/42**. URL đích?

**Đáp án:** **https://cdn.example.net/files/42**. Scheme HTTPS được kế thừa, còn authority/host đổi sang **cdn.example.net**.

### Bài 9 — Network-path có port

Base **https://api.example.com/a**, Location **//api.example.com:8443/b**. URL đích có cùng origin không?

**Đáp án:** Đích là **https://api.example.com:8443/b**. **Không cùng origin** với base vì effective port đổi từ 443 sang 8443.

### Bài 10 — Query mới thay query cũ

Base **https://api.example.com/books?tag=java&page=1**, Location **?page=2**. URL đích?

**Đáp án:** **https://api.example.com/books?page=2**. Query mới thay toàn query cũ; **tag=java** không được tự giữ.

### Bài 11 — Query rỗng

Base **https://api.example.com/books?tag=java**, Location chỉ là **?**. Kết quả?

**Đáp án:** **https://api.example.com/books?**. Query rỗng nhưng có mặt đã thay query cũ; không được mặc định giữ **tag=java**.

### Bài 12 — Chỉ có fragment

Base **https://docs.example.com/guide?lang=vi**, Location **#examples**. URI sau resolution?

**Đáp án:** **https://docs.example.com/guide?lang=vi#examples**. Path/query giữ nguyên, fragment được đặt thành **examples**.

### Bài 13 — Kế thừa fragment khi Location không có #

Người dùng mở **https://docs.example.com/old#install**, server trả **301 Location: /new**. URL điều hướng ở user agent?

**Đáp án:** **https://docs.example.com/new#install** theo fragment inheritance của HTTP 3xx. HTTP request mới không gửi **#install**.

### Bài 14 — Fragment mới ghi đè

Cùng URL gốc của Bài 13, nhưng server trả **Location: /new#overview**. URL điều hướng?

**Đáp án:** **https://docs.example.com/new#overview**. Location có fragment tường minh, không kế thừa **#install**.

### Bài 15 — Fragment rỗng

Cùng URL gốc **/old#install**, server trả **Location: /new#**. Có kế thừa **install** không?

**Đáp án:** **Không.** Location có fragment rỗng tường minh; khác với Location **/new** không có fragment.

### Bài 16 — Query và fragment cùng lúc

Người dùng mở **https://example.com/search?q=java#results**. Server trả **302 Location: ?q=http**. URL điều hướng?

**Đáp án:** **https://example.com/search?q=http#results**. Query mới thay query cũ; vì Location không chứa fragment, 3xx kế thừa **#results**.

### Bài 17 — Fragment qua origin khác

Người dùng mở **https://a.example/old#section**, server trả **Location: https://b.example/new**. Có thể mất fragment không?

**Đáp án:** Theo HTTP 3xx fragment inheritance, vì Location thiếu fragment, user agent xử lý như **https://b.example/new#section**. Cần chú ý fragment có thể được trang ở origin mới đọc bằng JavaScript.

### Bài 18 — Location có ký tự percent-encoded

So sánh **Location: /files/a%2Fb** với **Location: /files/a/b**. Có thể tự coi chúng giống nhau không?

**Đáp án:** **Không.** Dấu **%2F** có thể biểu diễn slash như dữ liệu, còn slash thô phân tách segments. Router và proxy có thể xử lý chúng khác nhau.

### Bài 19 — Dấu & là dữ liệu query

Server muốn Location chỉ một tham số **q** có giá trị **a&b** theo form-style query. Nên dùng **?q=a&b** hay **?q=a%26b**?

**Đáp án:** **?q=a%26b**. **%26** giữ dấu ampersand như dữ liệu thay vì dấu phân cách cặp ở parser dùng **&**.

### Bài 20 — Method của 303

Client gửi POST tới **/checkout**, nhận **303 Location: /orders/123**. Request theo redirect thường dùng method nào?

**Đáp án:** Thông thường **GET** để xem kết quả ở URI mới (hoặc HEAD trong tình huống phù hợp), thay vì phát lại POST. Đây là một phần của mô hình Post/Redirect/Get.

### Bài 21 — Method của 307

Client gửi PUT có body rồi nhận **307 Location: ../new-target**. Có được tự đổi PUT thành GET không?

**Đáp án:** **Không.** 307 yêu cầu giữ method khi theo. Tuy nhiên client có thể không tự theo nếu không phát lại được body hoặc chính sách không cho phép.

### Bài 22 — 301 so với 308

API muốn redirect lâu dài một POST và bảo đảm không đổi method. Status nào phù hợp hơn?

**Đáp án:** **308 Permanent Redirect**; 301 có thể dẫn tới chuyển POST thành GET ở một số user agent vì hành vi tương thích lịch sử. Vẫn cần xử lý replay body và idempotency.

### Bài 23 — 201 Location khác redirect

Server trả **201 Created** cùng **Location: /orders/123**. Client có phải coi đó là lệnh GET tới **/orders/123**?

**Đáp án:** **Không.** 201 cho biết tài nguyên đã được tạo, Location chỉ tài nguyên chính vừa tạo; client có thể quyết định GET riêng, không phải một redirect 3xx.

### Bài 24 — 304 Not Modified

Response có status **304 Not Modified**. Vì sao không thể cứ lấy Location rồi chuyển hướng?

**Đáp án:** 304 thuộc cơ chế conditional request/cache validation, không phải redirect sang URI khác. Cần đọc status cụ thể thay vì gộp mọi 3xx.

### Bài 25 — Hop mới phải dùng base nào?

Request đầu **https://example.com/old** nhận **Location: /docs/**. Request thứ hai **https://example.com/docs/** nhận **Location: next**. URI thứ ba là gì?

**Đáp án:** **https://example.com/docs/next**. Location **next** được resolve theo URI của **request thứ hai**, không phải URL **/old** của request đầu.

### Bài 26 — Public prefix và upstream

Client gọi **https://api.example.com/v1/orders/42**, gateway gửi upstream **http://orders-service:8080/orders/42**. Backend trả **Location: /orders/43**. Client tính URI nào?

**Đáp án:** **https://api.example.com/orders/43**. URI đó có thể thiếu public prefix **/v1**, nhưng client không tự dùng tên service nội bộ để resolve. Cần sửa Location ở server/proxy.

### Bài 27 — Open redirect qua //

Ứng dụng chỉ cấm Location bắt đầu bằng **http://** hoặc **https://** nhưng cho phép **//untrusted.example.net/**. Vì sao chưa an toàn?

**Đáp án:** **//untrusted.example.net/** là network-path reference; nó đổi hostname sau URI resolution dù không ghi scheme. Phải parse/resolve rồi kiểm tra origin/host thực.

### Bài 28 — Không copy credentials qua origin mới

Request đầu có **Authorization: Bearer ...**. Server trả **302 Location: //other.example.net/next**. Có nên copy nguyên Authorization sang request mới không?

**Đáp án:** **Không.** Redirect sang origin khác phải tuân chính sách credentials của client. Tự copy header nhạy cảm có thể làm lộ token.

### Bài 29 — Browser manual redirect

Code JavaScript dùng **fetch(..., {redirect:"manual"})**. Có được mặc định **response.headers.get("Location")** luôn trả giá trị không?

**Đáp án:** **Không.** Trong browser, manual redirect có thể tạo **opaqueredirect**, khiến code không đọc được Location. Đây không phải hành vi giống hệt backend Java HttpClient với Redirect.NEVER.

### Bài 30 — Trường hợp cache và vòng lặp

Browser vẫn chuyển **/old → /new** dù server đã sửa, sau đó **/new → /old** và gặp vòng lặp. Cần kiểm tra gì?

**Đáp án:** Truy vết cả chain và các response 301/308 có thể đã được cache ở browser/CDN/proxy; kiểm tra Location/status/cache headers của từng hop, URL sau resolution và cơ chế invalidation. Không chỉ xem response hiện tại của một endpoint.

## 22. Tổng kết

~~~text
HTTP request tới TARGET URI A
            |
            v
Response 301/302/303/307/308 + Location
            |
            v
Phân loại Location:
  - Absolute URI          https://other.example/path
  - Network-path          //cdn.example/path
  - Root path             /new
  - Relative path         ../new
  - Query-only            ?page=2
  - Fragment-only         #details
            |
            v
Resolve theo URI của request ở HOP HIỆN TẠI:
  scheme / authority / path merge / dot segments / query
            |
            v
Nếu Location thiếu fragment:
  áp fragment inheritance của HTTP 3xx khi thích hợp
            |
            v
Kiểm tra method/body, origin, scheme, port,
credentials, cookies, cache, CORS và redirect policy
            |
            v
HTTP request kế tiếp (nếu client chấp nhận theo)
            |
            v
Response mới -> tiếp tục redirect hoặc kết thúc
~~~

**Năm nguyên tắc quan trọng nhất:**

1. **Location là URI reference**, không phải luôn là URL đầy đủ. Một ký tự **/**, **?** hay **#** đầu chuỗi có thể thay đổi cách giải ra URL đích.
2. **Base URI là target URI của request vừa nhận response**, không phải URI của hop đầu tiên trong cả chain, và cũng không phải địa chỉ upstream nội bộ của reverse proxy.
3. **Path resolution không phải phép nối chuỗi:** dấu slash cuối, **.**, **..**, authority, query rỗng và percent-encoding đều có quy tắc cụ thể.
4. **URI resolution và HTTP redirect là hai bước liên quan nhưng không giống nhau:** status quyết định method mới, và 3xx còn có **fragment inheritance** khi Location không chứa fragment. 201 Location và 304 không phải lệnh redirect.
5. **Chỉ theo URL đích nếu chính sách cho phép:** kiểm tra scheme, origin, port, credentials, body replay, cache, mạng nội bộ và giới hạn redirect. Một Location đúng cú pháp vẫn có thể nguy hiểm hoặc dẫn đến sai route.

Hiểu chính xác hai dữ liệu **base URI + Location**, rồi đặt chúng trong đúng **status/method và bối cảnh HTTP**, là chìa khóa để phân tích redirect chain, giữ đúng resource target, tránh redirect loop và bảo vệ giao tiếp client-server.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): trường **Location**, ý nghĩa response 3xx, method changes, fragment inheritance và **201 Created**.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): mục 4 (URI reference) và mục 5 (reference resolution/dot segments).
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching của redirect response, cache key và freshness.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target và Host trong HTTP/1.1.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-header và target URI trong HTTP/2.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): scheme/host qua reverse proxy.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): parsing và resolution URL trong môi trường web.
- [Fetch Standard](https://fetch.spec.whatwg.org/): chế độ và chính sách chuyển hướng trong browser fetch.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): **resolve()**, **normalize()**, raw components.
- [Java SE API — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): **Redirect.NEVER/NORMAL/ALWAYS**.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): tạo response với status và Location.
- [curl manual](https://curl.se/docs/manpage.html): **--location**, **--max-redirs**, **--path-as-is** và **--verbose**.






