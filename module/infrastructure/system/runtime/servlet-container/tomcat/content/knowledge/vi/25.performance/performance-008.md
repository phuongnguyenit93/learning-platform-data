# Nén, tài nguyên tĩnh và chi phí CPU

Một trang web Java chạy trên Apache Tomcat có thể phản hồi rất nhanh khi thử trên localhost nhưng chậm đối với người dùng qua mạng di động, đồng thời CPU tăng đột biến khi lượng request lớn. Hai nhóm quyết định thường bị đánh giá tách rời là **nén nội dung HTTP** và **phục vụ tài nguyên tĩnh** như CSS, JavaScript, ảnh, font hoặc file tải xuống. Cả hai ảnh hưởng đồng thời tới băng thông, thời gian truyền, I/O, sử dụng CPU, bộ nhớ đệm và năng lực xử lý của Tomcat.

Ví dụ, bật gzip cho JSON lớn có thể giảm đáng kể byte truyền qua mạng, nhưng Tomcat phải dùng CPU để mã hóa nội dung. Bật gzip cho JPEG/ZIP vốn đã nén có thể chỉ tăng chi phí mà không giảm dung lượng. Một file CSS có tên bất biến và cache đúng có thể được phục vụ hoàn toàn từ cache của browser/CDN, giúp Tomcat **không cần xử lý request**, thường còn hiệu quả hơn tối ưu vài phần trăm CPU cho cùng nội dung. Ngược lại, cache HTML động chứa thông tin cá nhân như tài nguyên công khai có thể tạo sự cố bảo mật.

Bài thuộc chương **Hiệu năng** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, đặt trong bối cảnh vận hành Apache Tomcat như servlet container cho ứng dụng web Java, từ Connector và Servlet đến reverse proxy, TLS, logging và xử lý sự cố production. Trọng tâm là cách chọn đúng tầng nén, tổ chức static assets, hiểu **sendfile và cache** cùng đo hiệu quả trên workload thật. Các giá trị cấu hình là ví dụ; phải kiểm tra phiên bản Tomcat/JDK/proxy, loại dữ liệu và yêu cầu bảo mật trước khi áp dụng.

## 1. Bản đồ đường đi của tài nguyên HTTP

~~~mermaid
flowchart LR
    U["Browser / API client"] <--> E["CDN / edge cache"]
    E <--> P["Reverse proxy / TLS"]
    P <--> T["Tomcat HTTP Connector"]
    T --> D["DefaultServlet / static resources"]
    T --> A["Filter / Servlet / Framework"]
    D --> C["WebResource cache nội bộ"]
    C --> F["WAR / exploded directory / resource JAR"]
    A --> S["Service / database"]
    D --> R["HTTP response: headers + body"]
    A --> R
    R -->|"Nén tại Tomcat hoặc proxy, nếu có"| P
~~~

Có nhiều quyết định riêng:

1. **Tài nguyên nào được tạo?** File tĩnh từ WAR/web resources hay body do Servlet/framework dựng?
2. **Tầng nào chịu trách nhiệm mã hóa body?** Tomcat Connector, proxy/CDN hoặc cơ chế của ứng dụng?
3. **Tài nguyên có thể được cache ở đâu?** Cache tài nguyên nội bộ Tomcat, browser, proxy/CDN hay application cache?
4. **Có thể tránh copy dữ liệu qua user space không?** Sendfile cho nội dung tĩnh đáp ứng điều kiện.
5. **Có được phục vụ file này không?** Quyền truy cập, thông tin nhạy cảm, path, MIME, range requests và policy HTTP.

Đừng dùng từ **cache** như một thuộc tính duy nhất. Cache nội bộ của Tomcat giảm một số chi phí truy cập resource phía server; browser/CDN HTTP cache có thể giảm cả request đến Tomcat; Redis/application cache giảm công việc nghiệp vụ nhưng không tự thay HTTP cache. Chúng có vòng đời và ranh giới tin cậy khác nhau.

## 2. Mục tiêu hiệu năng: không tối ưu một metric đơn lẻ

| Chỉ số | Đo điều gì? | Ý nghĩa khi quyết định nén/cache |
|---|---|---|
| Bytes transmitted | Byte truyền từ server/edge tới client | Nén làm giảm lưu lượng khi phù hợp |
| Transfer duration | Thời gian truyền payload trên đường mạng | Quan trọng với file lớn và băng thông thấp |
| TTFB | Thời gian tới byte phản hồi đầu tiên | Có thể tăng nếu buffering/nén làm chậm phát byte |
| p50/p95/p99 latency | Độ trễ ứng dụng theo phân vị | Phản ánh cả CPU, mạng và tác động tail latency |
| Requests/s và concurrency | Lưu lượng và mức đồng thời | Nén tốn CPU hơn khi traffic tăng |
| Process CPU cores | CPU mà Tomcat JVM thực tiêu thụ | Để nhận biết compression overhead hoặc bottleneck khác |
| GC/allocation và heap/RSS | Áp lực bộ nhớ và dọn rác | Buffer/cache/compression có thể tăng footprint |
| Cache hit/miss/revalidation | Bao nhiêu request/byte tránh truy cập origin | Đo hiệu quả caching thay vì chỉ nhìn header |
| 2xx/304/4xx/5xx | Phản hồi và lỗi | Kiểm tra caching không làm hỏng logic hoặc phân quyền |
| Response correctness | Nội dung, content type, encoding, access control | Điều kiện tiên quyết trước khi tối ưu |

**Độ nén cao chưa chắc là tối ưu tốt.** Ví dụ A giảm payload 60% nhưng tăng CPU thêm 80% có thể gây p99 cao hoặc làm giảm throughput khi Tomcat đã CPU-bound. Ví dụ B giảm payload 45% với CPU tăng ít hơn có thể tốt hơn dưới tải thực. Cần chọn theo **ngân sách CPU, băng thông, latency và năng lực scale** của toàn hệ thống.

### Một ví dụ định lượng đơn giản

Giả sử response JSON chưa nén có kích thước 200 KiB, gzip cho còn 50 KiB:

~~~text
Byte tiết kiệm = 200 KiB - 50 KiB = 150 KiB
Tỷ lệ giảm    = 150 / 200 = 75%
Tỷ lệ còn lại = 50 / 200 = 25%
~~~

Nhưng đây mới là byte **payload** của một response. Tổng byte on-wire còn có headers, TLS/protocol overhead, và một request có thể nhận 304 hoặc cache hit mà không cần tải lại payload. CPU nén và giải nén cũng không được phản ánh qua phép tính trên. Đo bằng dữ liệu thực trước khi kết luận.

## 3. Content compression trong HTTP

Đối với HTTP response, client thông báo các content codings hỗ trợ qua **Accept-Encoding**; server có thể chọn một encoding phù hợp và khai báo bằng **Content-Encoding**.

Ví dụ client:

~~~http
GET /orders/api/catalog HTTP/1.1
Host: app.example.com
Accept-Encoding: gzip, br
~~~

Ví dụ server chọn gzip:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, no-store

[gzip-compressed response representation]
~~~

Header Accept-Encoding nêu khả năng; **server không bắt buộc chọn loại nén mạnh nhất**. Nếu proxy hoặc Connector chỉ hỗ trợ gzip, nó có thể trả gzip dù client cũng chấp nhận br. Nếu không đáp ứng điều kiện nén, response có thể dùng identity (không nén). Trong thực tế cần phân biệt **Content-Encoding** (mã hóa representation body) với **Transfer-Encoding** (framing theo HTTP/1.1); chúng không thay thế nhau.

### Một số HTTP header liên quan

| Header / trạng thái | Vai trò | Cạm bẫy |
|---|---|---|
| Accept-Encoding | Client khai báo content codings được chấp nhận | Không phải mệnh lệnh buộc server gzip |
| Content-Encoding | Coding đã áp dụng cho representation gửi đi | Không đồng nghĩa Content-Type |
| Vary: Accept-Encoding | Thông báo cache rằng response khác nhau theo request encoding | Cache key sai có thể phát gzip cho client không hỗ trợ |
| Content-Type | Kiểu media, ví dụ text/css hoặc application/json | Dùng để chọn loại có nên nén hay không |
| Content-Length | Độ dài payload body theo ngữ nghĩa/framing HTTP đang dùng | Sau nén có thể thay đổi hoặc không được gửi trước khi stream |
| ETag, Last-Modified | Validator để cache revalidate | ETag phải tương thích với từng representation được mã hóa |
| Cache-Control | Quy định khả năng lưu/đọc lại response của HTTP cache | Không đồng nghĩa với cache resource nội bộ Tomcat |
| 304 Not Modified | Cho phép cache tái sử dụng representation đã có | Không mang representation body như 200 |
| 206 Partial Content | Phản hồi một range theo quy tắc HTTP | Không tự giả định response range sẽ được gzip |

**Vary: Accept-Encoding** đặc biệt quan trọng khi server/proxy phục vụ cả bản gzip và bản không nén. Nó giúp shared cache lưu/định danh variant đúng. Nếu có nội dung khác theo Authorization/Cookie, phải áp dụng thêm chính sách cache phù hợp; Vary chỉ theo encoding **không tự bảo vệ thông tin cá nhân**.

### Nén byte hay nén header?

Trong HTTP/2, HPACK (và trong HTTP/3, QPACK) là cơ chế nén header riêng ở tầng protocol. Nó **không thay thế Content-Encoding gzip/br** cho body HTML/CSS/JSON. Việc bật HTTP/2 ở Connector hay proxy không tự chứng minh body đang được gzip. Kiểm tra response header và byte thực được gửi trên từng hop.

## 4. Các loại nội dung nên và không nên nén

| Nội dung | Tính nén thường gặp | Quyết định thực hành |
|---|---|---|
| HTML công khai | Text có cấu trúc, thường nén tốt | Cân nhắc nén qua proxy hoặc Connector |
| CSS/JavaScript | Text, thường nén tốt | Nén + cache theo phiên bản asset |
| JSON/XML | Text, thường nén tốt nếu đủ lớn | Nén theo ngưỡng, cân nhắc CPU và tính nhạy cảm |
| SVG không nhạy cảm | Text/XML, có thể nén tốt | Cân nhắc gzip/br với MIME đúng |
| Plain text | Thường nén tốt nếu đủ lớn | Nén khi lợi ích > overhead |
| JPEG/PNG/WebP/AVIF | Định dạng ảnh thường đã nén | Thường tránh nén HTTP thêm |
| MP4/MP3/ZIP/GZIP/PDF | Thường đã có cơ chế nén riêng hoặc khó nén thêm | Đo thực tế, không bật nén đại trà |
| Video streaming / large binary | Cần range/streaming ổn định | Ưu tiên delivery/CDN/byte ranges phù hợp |
| SSE / streaming real-time | Cần flush và truyền nhanh từng event | Cân nhắc tắt buffering/nén gây tăng độ trễ |
| HTML/JSON chứa bí mật phản chiếu | Có rủi ro side channel khi nén qua TLS | Đánh giá bảo mật, có thể tắt nén response nhạy cảm |

Không chọn chỉ dựa trên extension. Content-Type thực tế, mức lặp dữ liệu, thời lượng response, proxy behavior và yêu cầu client đều quan trọng. Một file JSON chỉ vài trăm byte có thể không đáng tiêu tốn CPU nén, dù JSON nói chung nén tốt.

## 5. Nén tại Tomcat Connector

Tomcat HTTP Connector hỗ trợ các cấu hình nén response, điển hình:

- **compression:** quyết định tắt/bật nén theo điều kiện; cần hiểu các mode của phiên bản đang chạy.
- **compressionMinSize:** ngưỡng tối thiểu của nội dung được cân nhắc nén khi compression bật theo chính sách.
- **compressibleMimeType:** danh sách media types được xem xét nén.
- **noCompressionUserAgents:** hỗ trợ ngoại lệ theo User-Agent trong một số trường hợp tương thích.
- **useSendfile:** cho phép tối ưu truyền file đủ điều kiện; có quan hệ quan trọng với compression.

Ví dụ **trích đoạn** server.xml cho Tomcat ở phía sau một reverse proxy nội bộ:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           address="127.0.0.1"
           compression="on"
           compressionMinSize="2048"
           compressibleMimeType="text/html,text/plain,text/css,text/xml,text/javascript,application/javascript,application/json,application/xml"
           useSendfile="true" />
~~~

Đây không phải cấu hình Connector production hoàn chỉnh; còn cần timeout, connection limits, TLS termination/trusted proxy, logging, thread pool và network policy. Địa chỉ 127.0.0.1 chỉ thích hợp khi proxy nằm cùng network namespace/host; trong môi trường khác cần interface mạng nội bộ phù hợp.

### Cách đọc cấu hình

1. **compression=on**: Tomcat cân nhắc nén response khi đáp ứng điều kiện của Connector, client và content type.
2. **compressionMinSize=2048**: ví dụ một ngưỡng 2.048 byte; không bảo đảm mọi response trên ngưỡng sẽ được gzip.
3. **compressibleMimeType=...**: whitelist những kiểu media có lợi ích nén; phải dùng MIME thực mà server gửi.
4. **useSendfile=true**: Tomcat có thể dùng sendfile cho file đủ điều kiện, và **một response phục vụ bằng sendfile thường không đi qua nén Connector theo đường thông thường**.

Không xem compressionMinSize như giới hạn request body, multipart upload hoặc maxPostSize. Nó là chính sách **response compression**, không liên quan trực tiếp đến kích thước request mà Tomcat được phép nhận.

### Những hiểu lầm thường gặp

- Bật compression trên Connector **không làm client chấp nhận gzip** nếu Accept-Encoding không hỗ trợ.
- Nếu ứng dụng/Filter hoặc proxy đã tạo body có Content-Encoding, không được để tầng khác nén chồng tùy ý.
- Nếu reverse proxy đang nén, việc bật thêm nén tại Tomcat có thể tạo CPU trùng lặp hoặc khiến cache variant khó kiểm soát.
- Header Content-Type không thuộc whitelist có thể làm response không được nén dù nội dung là JSON có thể nén tốt.
- Tomcat có thể không nén response nhỏ, streaming, đã nén, đặc biệt hoặc được phục vụ qua sendfile; cần xác minh bằng request thật.
- Thay server.xml thường đòi hỏi restart đúng Tomcat instance; không mặc định redeploy WAR sẽ cập nhật Connector.

Nếu cần nén một response nhất định, **ưu tiên hiểu behavior cuối-to-cuối** thay vì đặt mode ép nén trên toàn bộ traffic. Chế độ cưỡng ép nếu được một phiên bản hỗ trợ không phải cách khắc phục khi client không công bố khả năng giải mã.

## 6. Nén tại reverse proxy hay tại Tomcat?

Giả sử một request đi theo đường:

~~~text
Browser -- TLS --> CDN --> Nginx -- HTTP nội bộ --> Tomcat Connector --> Servlet
~~~

Có ít nhất ba nơi có thể áp dụng nén HTTP response:

| Nơi nén | Ưu điểm | Chi phí/rủi ro |
|---|---|---|
| **Tomcat Connector** | Có thể cấu hình đơn giản trong một instance; response từ Servlet và một số static resources cùng đi qua Connector | Dùng CPU JVM/origin, tương tác sendfile, phụ thuộc Connector và content type |
| **Nginx/Ingress** | Có thể tách CPU nén khỏi JVM, quản lý cache và media type tại edge | Proxy có thể thành bottleneck; cần hiểu upstream Content-Encoding, buffering và cache |
| **CDN/edge** | Nén gần user, hỗ trợ cache hit và phân phối băng thông toàn cầu | Cần chính sách cache key, purge, dữ liệu riêng tư và tính tương thích content coding |

Không có quy tắc “luôn nén tại Nginx” hoặc “luôn nén tại Tomcat”. Quyết định phụ thuộc:

1. Tỷ lệ cache hit ở CDN và proxy.
2. Hạ tầng nào đang dư hoặc thiếu CPU.
3. Nơi TLS termination và HTTP protocol thực sự diễn ra.
4. Loại nội dung, kích thước payload, độ trễ mạng và profile client.
5. Khả năng phục vụ các variant gzip/br và quản lý Vary/ETag.
6. Quy tắc bảo vệ response có chứa secret, cookie hoặc quyền truy cập.

### Ví dụ Nginx gzip ở proxy

~~~nginx
http {
    gzip on;
    gzip_min_length 2048;
    gzip_types text/plain text/css application/json
               application/javascript application/xml image/svg+xml;
    gzip_vary on;

    upstream tomcat_orders {
        server 127.0.0.1:8080;
    }

    server {
        listen 443 ssl;
        server_name app.example.com;

        # Cần cấu hình TLS/certificate, security và các location khác.
        location /orders/ {
            proxy_pass http://tomcat_orders;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

Đây là đoạn minh họa, không phải Nginx production config hoàn chỉnh. Nginx có logic riêng đối với version HTTP, kích thước body, cache, proxied responses và Content-Encoding. **gzip_types không nhất thiết quyết định mọi loại response được nén**; text/html có cách xử lý riêng. Kiểm tra tài liệu đúng phiên bản và thử bằng request thực.

Khi muốn **proxy chịu trách nhiệm nén**, có thể chủ động tắt compression trên Tomcat Connector cho đường backend, đồng thời kiểm tra proxy nhận response chưa nén để có thể chọn coding phù hợp. Không mặc định proxy luôn giải nén response đã được Tomcat gzip rồi nén sang br. Nếu CDN đã nén/cache ở ngoài cùng, hãy xác định liệu nén tại proxy có còn đáng giá.

### Không nén hai lần

Một response body đã gzip không nên lại bị gzip như nội dung thô lần hai rồi gửi với header chỉ khai báo một lớp encoding. Nếu hợp đồng yêu cầu nhiều lớp content coding, header phải phản ánh thứ tự, nhưng mô hình đó hiếm khi cần thiết cho web thông thường và rất dễ sai.

Quy tắc vận hành là: **một tầng chịu trách nhiệm áp content coding cuối cùng**, các tầng sau tôn trọng Content-Encoding, Accept-Encoding, Vary và policy riêng. Quan sát request cả ở đường trực tiếp backend và đường public trước khi chỉnh.

## 7. Tài nguyên tĩnh của Tomcat: DefaultServlet và WebResourceRoot

Tomcat thường dùng **DefaultServlet** cho nội dung tĩnh trong web application: HTML tĩnh, CSS, JavaScript, ảnh, font và file được phép phục vụ. Nó không phải lớp xử lý mọi response của Spring MVC/Jakarta Servlet; các URL được framework/controller map riêng có thể đi theo code path khác.

Ví dụ WAR:

~~~text
orders.war
  index.html
  assets/
    app.8c2d7f.js
    styles.71aa02.css
    icon.4d5a1e.svg
  WEB-INF/
    web.xml
    classes/
    lib/
~~~

Các URL tài nguyên công khai có thể là:

~~~text
/orders/index.html
/orders/assets/app.8c2d7f.js
/orders/assets/styles.71aa02.css
~~~

**WEB-INF và META-INF của web application không được phục vụ như file tĩnh công khai** theo quy tắc Servlet container. Mặt khác, file nằm trong thư mục assets công khai phải được coi là có thể tải từ HTTP; không để secret, file cấu hình nội bộ, source map nhạy cảm hoặc key ở đó.

### WebResourceRoot và việc tìm resource

Tomcat có hệ thống **Web Resources** để trừu tượng hóa tài nguyên nằm trong exploded WAR, WAR/JAR hoặc các nguồn bổ sung được cấu hình. DefaultServlet truy cập resource qua hệ thống này; container có thể cache một số metadata/nội dung ở lớp resource, giúp giảm chi phí đọc và kiểm tra filesystem nhiều lần.

Đây là **cache nội bộ Tomcat**, khác với trình duyệt/CDN:

- Cache resource trong Tomcat vẫn yêu cầu request đến JVM.
- Browser/CDN cache hit có thể không gửi request đến Tomcat.
- Servlet vẫn có thể áp dụng HTTP headers, conditional GET, quyền và logic khác.
- Nếu ứng dụng deploy lại, nội dung/cấu trúc resource thay đổi; invalidation phải theo lifecycle/context và cấu hình.

Đừng nhầm một file “có trong cache Tomcat” với “client sẽ không tải lại file”. Hai quyết định thuộc các lớp khác nhau.

### Ví dụ khai báo cache tài nguyên ở Context

~~~xml
<Context>
    <Resources className="org.apache.catalina.webresources.StandardRoot"
               cachingAllowed="true"
               cacheMaxSize="10240"
               cacheObjectMaxSize="512"
               cacheTtl="5000" />
</Context>
~~~

Đây là ví dụ khai báo Resources của Context, không phải cấu hình đủ cho mọi WAR. Các giá trị minh họa thường được hiểu theo quy ước tài liệu WebResourceRoot/Tomcat (ví dụ KiB cho các giới hạn dung lượng và milliseconds cho TTL); **phải xác minh đơn vị, giá trị hợp lệ và hỗ trợ của đúng phiên bản**. Không đặt nó vào Connector hay coi đây là Cache-Control của HTTP response.

Cache quá nhỏ có thể có hit rate thấp; cache quá lớn có thể chiếm RAM và gây cạnh tranh với Java heap/native buffers hoặc workload khác. Nếu static assets lớn, cân nhắc đưa chúng lên CDN/object storage thay vì cố giữ mọi file trong cache resource của Tomcat.

## 8. Tối ưu truyền file bằng sendfile

**Sendfile** là cơ chế của hệ điều hành/Connector cho phép chuyển nội dung file tới socket hiệu quả hơn trong những trường hợp phù hợp, có thể giảm số lần copy qua Java user space và tiết kiệm CPU. Nó đặc biệt đáng cân nhắc cho **file tĩnh đủ lớn** được phục vụ trực tiếp.

~~~mermaid
flowchart TD
    REQ["GET static asset"] --> S{"Có đủ điều kiện sendfile?"}
    S -->|Có| K["Connector / OS file-to-socket path"]
    S -->|Không| J["Đọc tài nguyên qua Java/Servlet path"]
    K --> O["HTTP response"]
    J --> G{"Có chính sách gzip phù hợp?"}
    G -->|Có| Z["Content-Encoding: gzip"]
    G -->|Không| I["Uncompressed body"]
    Z --> O
    I --> O
~~~

Trong một số cấu hình, Tomcat DefaultServlet và Connector có thể phối hợp sử dụng sendfile cho file đủ điều kiện. Nhưng **sendfile và compression thường không đồng thời áp dụng trên cùng đường phục vụ một file**: nếu dùng sendfile, Connector có thể không chạy nén body theo cách thông thường.

### Khi sendfile hợp lý

- Phục vụ ảnh/file binary hoặc asset tĩnh lớn mà không có lợi ích gzip đáng kể.
- Muốn giảm CPU copy dữ liệu từ file qua JVM.
- File đủ điều kiện trên filesystem và Connector/protocol đang dùng hỗ trợ.
- Có công suất network/OS ổn định và cần tăng throughput của static downloads.

### Khi sendfile không phù hợp hoặc không được chọn

- File đã được ứng dụng tạo động thay vì là resource đủ điều kiện.
- Response yêu cầu transform/compression trong Java path.
- Tính năng đang dùng một Connector/TLS implementation hoặc môi trường filesystem không hỗ trợ kiểu tối ưu đó.
- File nhỏ hơn ngưỡng mà DefaultServlet/Connector quyết định dùng sendfile.
- Một số loại range/response đặc biệt không đi theo đường sendfile đã tối ưu.

Không suy ra rằng **bật useSendfile=true = mọi file đều dùng zero-copy**. Cách thực thi còn phụ thuộc protocol handler, TLS termination, hệ điều hành, đường đọc file và phiên bản Tomcat.

### Kiểm thử tradeoff sendfile và gzip

Giả sử phục vụ một tập tin JavaScript 200 KiB:

1. Với sendfile, file có thể được gửi **không nén tại Tomcat**, tiêu thụ ít CPU chuyển dữ liệu nhưng dùng nhiều băng thông hơn.
2. Với đường compression, có thể chuyển còn 60 KiB, giảm thời gian tải ở mạng chậm nhưng tăng CPU và buffering tại origin.
3. Nếu file được CDN cache và nén sẵn gần user, chi phí CPU tại Tomcat có thể gần như không còn ở các cache hits.

Cách tốt nhất là đo file size/CPU/latency/throughput ở từng chế độ và xác minh response header. Không đổi useSendfile đồng loạt trên mọi service chỉ để sửa một file CSS không được gzip.

## 9. Precompressed assets và các phiên bản representation

Nếu static content được tạo ở thời điểm build, có thể tạo **file đã được nén trước** (ví dụ .gz hoặc .br) để tránh chi phí nén lặp lại ở mỗi request. Một số phiên bản Tomcat DefaultServlet hỗ trợ phục vụ precompressed resources theo cấu hình phù hợp; reverse proxy/CDN cũng thường hỗ trợ cơ chế tương đương.

Ví dụ artifact build:

~~~text
assets/app.8c2d7f.js       # Identity representation
assets/app.8c2d7f.js.gz    # Gzip-compressed representation
assets/app.8c2d7f.js.br    # Brotli-compressed representation
~~~

Khi client chấp nhận gzip và server chọn file .gz, URL client vẫn nên là /assets/app.8c2d7f.js, còn response có:

~~~http
Content-Type: application/javascript
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

Các nguyên tắc:

- File identity và file compressed **phải tương ứng cùng nội dung/version**.
- Phục vụ đúng Content-Encoding và MIME của tài nguyên gốc, không coi .gz là media type của JavaScript.
- Tôn trọng Accept-Encoding, Vary, cache key và validators của từng variant.
- Khi deploy asset mới, tạo lại mọi biến thể; không giữ .gz/.br cũ cạnh file identity mới.
- Phải kiểm tra việc hỗ trợ precompressed của **Tomcat DefaultServlet đúng phiên bản**, cách khai báo và lựa chọn br/gzip/identity trước khi cấu hình.

Precompression không đồng nghĩa Tomcat Connector tự có Brotli encoder cho mọi dynamic response. Có thể **serving Brotli file đã nén sẵn** trong một hệ thống trong khi dynamic response của Connector chỉ dùng gzip. Đây là hai khả năng khác nhau.

### Ví dụ cấu hình DefaultServlet ở web.xml

Trong môi trường Tomcat hỗ trợ init-param này, có thể cấu hình DefaultServlet phục vụ precompressed static assets:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>precompressed</param-name>
        <param-value>true</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>
~~~

Đây là một **đoạn cấu hình minh họa**, không phải web.xml hoàn chỉnh: cấu hình DefaultServlet/mapping còn phụ thuộc Context và web.xml toàn cục của Tomcat. Không thêm duplicate servlet declaration tùy tiện nếu ứng dụng đang kế thừa cấu hình default hoặc framework đã map đường tĩnh. Hãy đối chiếu init-param precompressed và định dạng file được hỗ trợ trên bản Tomcat cụ thể, kiểm thử cả request hỗ trợ và không hỗ trợ gzip/br.

## 10. HTTP caching cho tài nguyên tĩnh

HTTP caching dùng các header trong response để client, browser hoặc CDN quyết định **lưu nội dung, dùng lại hay gửi yêu cầu kiểm tra phiên bản**. Hiệu năng tốt nhất đối với một asset phổ biến thường là **cache hit tại client/edge**, bởi request đó không phải đi qua toàn bộ Proxy → Tomcat → DefaultServlet.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN / reverse proxy
    participant T as Tomcat
    B->>E: GET /assets/app.8c2d7f.js
    E->>T: Cache miss -> GET asset
    T-->>E: 200 + Cache-Control + body
    E-->>B: 200 + body, cache response
    Note over B,E: Lần tiếp theo trong freshness window
    B->>E: GET asset (nếu browser chưa có fresh local copy)
    E-->>B: Cache hit 200, không gọi Tomcat
~~~

Nếu browser còn **fresh local copy**, nó thậm chí có thể không gửi network request. Nếu cache đã stale nhưng có validator, nó có thể gửi conditional request và nhận **304 Not Modified**. Các trường hợp này khác nhau về mức tiết kiệm CPU/băng thông.

### Những chỉ thị Cache-Control quan trọng

| Chỉ thị | Ý nghĩa thực hành | Lưu ý |
|---|---|---|
| public | Response có thể được lưu trong shared caches theo điều kiện HTTP | Không dùng cho dữ liệu riêng tư nhạy cảm |
| private | Cache chỉ cho private cache như browser lưu, shared cache không được lưu theo chỉ thị này | Chưa có nghĩa không lưu trên thiết bị |
| no-cache | Cache có thể lưu nhưng phải revalidate trước khi dùng lại | **Không đồng nghĩa không lưu** |
| no-store | Cache không được lưu response theo chính sách HTTP | Dùng cho dữ liệu nhạy cảm khi phù hợp |
| max-age=3600 | Freshness lifetime 3.600 giây | Không có nghĩa file chắc chắn được giữ một giờ |
| s-maxage=3600 | Freshness cho shared caches theo semantics HTTP | Không thay yêu cầu phân quyền |
| immutable | Gợi ý representation không thay đổi trong freshness lifetime | Phù hợp asset có fingerprint nội dung |
| must-revalidate | Khi stale phải xác minh, trừ các quy tắc/ngoại lệ được chuẩn cho phép | Không giống no-store |

Một URL tĩnh versioned, immutable có thể được phục vụ với:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
ETag: "styles-71aa02"
Vary: Accept-Encoding
~~~

Nếu file **không có fingerprint/version trong URL** nhưng nội dung có thể đổi sau deploy, đặt cache lâu + immutable có thể khiến người dùng tiếp tục chạy bản cũ. Vì thế cache policy phải đi đôi với **chiến lược tên file**, không chỉ với phần mở rộng .css hoặc .js.

### HTML entrypoint nên khác static assets

Một SPA có thể có index.html tham chiếu app.8c2d7f.js. Nếu index.html bị cache quá lâu mà không revalidate, browser có thể không biết bundle mới; ngược lại, nếu HTML được cập nhật ngay nhưng asset cũ bị xóa quá sớm, các tab còn mở có thể nhận 404 khi tải lazy chunks.

Một thiết kế tham khảo:

~~~text
/orders/index.html
  Cache-Control: no-cache

/orders/assets/app.8c2d7f.js
  Cache-Control: public, max-age=31536000, immutable

/orders/api/account
  Cache-Control: private, no-store
~~~

- **index.html:** có thể được lưu nhưng browser/cache phải revalidate để biết bản mới.
- **Hashed assets:** có URL mới mỗi khi nội dung đổi, nên có thể cache lâu và giữ asset cũ trong một thời gian đủ cho client hiện hữu.
- **API có dữ liệu tài khoản:** không nên đưa vào shared cache; ví dụ chọn no-store khi thông tin nhạy cảm.

Các header trên thể hiện **chính sách**, không phải cấu hình mặc định bảo đảm Tomcat sẽ tự sinh. Cần thực thi bằng Servlet/Filter, ExpiresFilter, reverse proxy/CDN hoặc cơ chế framework phù hợp.

## 11. ETag, Last-Modified và HTTP 304

Hai header validator phổ biến:

- **ETag**: định danh phiên bản representation theo một cơ chế server xác định. Có **strong** và **weak** validators.
- **Last-Modified**: thời điểm tài nguyên được sửa đổi, có độ phân giải giới hạn và không hoàn toàn tương đương hash nội dung.

Ví dụ lần đầu:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css
ETag: "css-71aa02"
Last-Modified: Sat, 28 Nov 2026 08:00:00 GMT
Cache-Control: no-cache

body { font-family: sans-serif; }
~~~

Lần sau client revalidate:

~~~http
GET /orders/assets/styles.css HTTP/1.1
Host: app.example.com
If-None-Match: "css-71aa02"
~~~

Nếu representation vẫn khớp validator, server có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "css-71aa02"
Cache-Control: no-cache
~~~

**304 không phải cache hit không tốn CPU**: request vẫn có thể đi tới Tomcat để kiểm tra metadata/ETag, nhưng body representation lớn không cần gửi lại. Một browser fresh-cache hit không cần network thường tiết kiệm hơn nữa. CDN có thể thực hiện revalidation với origin theo chính sách riêng.

### ETag và content-encoded variants

gzip representation và identity representation có **byte khác nhau**. Validator, Content-Encoding và Vary phải được quản lý nhất quán theo semantics HTTP. Đặc biệt, một **strong ETag** không nên được dùng như thể hai representation có byte khác nhau là byte-for-byte identical. Tomcat/proxy hoặc framework có thể sinh ETag khác nhau hoặc xử lý yếu/strong validators theo cách được chuẩn cho phép.

Nếu cache có dấu hiệu gửi sai variant (ví dụ client không hỗ trợ gzip nhưng nhận body gzip), kiểm tra **Content-Encoding, Vary, ETag, cache key và tầng sinh response**, không chỉ mở Java code.

### Conditional request và tài nguyên đã thay đổi

Khi ứng dụng deploy bản mới hoặc asset đổi, server có thể trả 200 cùng body và validator mới thay vì 304. Nếu tiếp tục nhận 304 cho nội dung đã đổi, có khả năng validator không được cập nhật, cache metadata sai hoặc route đang tới instance khác phiên bản. Kiểm tra build hash/ETag theo từng node.

## 12. Sử dụng ExpiresFilter cho cache headers của static content

Tomcat cung cấp **ExpiresFilter** để áp dụng expiration/cache headers theo loại content và điều kiện cấu hình phù hợp. Cách tiếp cận này hữu ích khi muốn quản lý cache behavior trên web application mà chưa muốn đẩy toàn bộ ra proxy/CDN.

Ví dụ fragment trong web.xml của một ứng dụng:

~~~xml
<filter>
    <filter-name>ExpiresFilter</filter-name>
    <filter-class>org.apache.catalina.filters.ExpiresFilter</filter-class>
    <init-param>
        <param-name>ExpiresByType text/css</param-name>
        <param-value>access plus 1 month</param-value>
    </init-param>
    <init-param>
        <param-name>ExpiresByType application/javascript</param-name>
        <param-value>access plus 1 month</param-value>
    </init-param>
</filter>

<filter-mapping>
    <filter-name>ExpiresFilter</filter-name>
    <url-pattern>/assets/*</url-pattern>
</filter-mapping>
~~~

Đây là cấu hình minh họa cho một route public assets. **ExpiresFilter không tự tạo filename fingerprint** và không nhất thiết đặt chỉ thị immutable, nên không lấy ví dụ này làm một hệ thống cache-busting hoàn chỉnh. Một tháng cũng chỉ là ví dụ để thấy syntax; với assets versioned có thể cần thời hạn khác, còn tài nguyên không versioned cần revalidation chặt hơn.

### Các điểm cần kiểm tra

1. MIME thực mà DefaultServlet hoặc framework trả có khớp ExpiresByType không?
2. Đường /assets/* có đúng mapping và Context path (pattern tương đối với context) không?
3. Có filter/framework/proxy khác ghi đè Cache-Control/Expires không?
4. File chứa dữ liệu riêng tư có vô tình được đặt dưới /assets/* và nhận cache public không?
5. Có Content-Encoding và Vary phù hợp khi nén variant không?
6. Khi deploy mới, URL file được đổi tên theo fingerprint hay vẫn dùng URL cũ?

Trên một số hệ thống, quy tắc ở Nginx/CDN hoặc app framework là lựa chọn đơn giản hơn; nên chọn **một nơi có ownership rõ** để kiểm soát HTTP cache policy.

## 13. Tách cache của Tomcat khỏi cache của proxy/CDN

| Cache | Đơn vị cache | Lợi ích | Khi nào sai lệch xuất hiện? |
|---|---|---|---|
| Tomcat WebResource cache | Resource metadata/content bên trong một Context | Giảm tra cứu và I/O resource | Deploy/thay file, TTL, cache memory pressure |
| Application data cache | Object hoặc kết quả nghiệp vụ | Giảm database/downstream work | Invalidation, data freshness, tenant isolation |
| Reverse proxy cache | HTTP response representation theo cache key | Giảm request vào Tomcat | Cookie/Authorization, Vary, route và key |
| CDN/edge cache | HTTP response ở vùng gần client | Giảm origin load và RTT | Purge, stale, variant, vùng địa lý |
| Browser HTTP cache | Representation lưu tại client | Tránh network roundtrip | Cache policy và URL không versioned |

Ví dụ một file CSS được browser cache suốt một năm: không cần request tới Tomcat trong freshness window, dù Tomcat đã cấu hình WebResource cache 5 giây hay 5 phút. Ngược lại, mỗi lần browser gửi lại một request conditional, Tomcat có thể dùng cache nội bộ để kiểm tra tài nguyên nhanh hơn nhưng vẫn phải xử lý HTTP.

Không tạo cùng một tên metric “cache_hit” cho mọi lớp mà thiếu nhãn. Cache hit tại CDN có ý nghĩa về origin request rate khác cache hit nội bộ của Tomcat.

### Shared cache và dữ liệu cá nhân

Nội dung HTML/JSON gắn với một user, session, role hoặc tenant cần policy phù hợp. **Không** chỉ dựa vào việc file được phục vụ bởi DefaultServlet để kết luận có thể cache public: một tài nguyên tĩnh có thể là file được tạo riêng cho một user hoặc chứa secret.

Nếu response có Authorization hoặc Set-Cookie, shared caches cần xử lý đúng HTTP caching rules và chính sách riêng của tổ chức. Đừng tùy tiện đặt public để “tăng cache hit” cho tài nguyên có quyền. Hãy kiểm thử hai user/tenant khác nhau, chứng minh không có trường hợp trả dữ liệu chéo người dùng.

## 14. Chiến lược đặt tên và triển khai static assets

Một mẫu phổ biến cho ứng dụng web hiện đại là **content-hashed filenames**:

~~~text
Build v1:
  index.html -> /assets/app.8c2d7f.js
  app.8c2d7f.js

Build v2:
  index.html -> /assets/app.a91c33.js
  app.a91c33.js
~~~

Khi asset bytes thay đổi, tên file cũng đổi. Browser có thể giữ cache cũ mà không gây nhầm với bản mới. Điều này đem lại:

- Cache-Control max-age dài hơn mà vẫn có khả năng cập nhật frontend.
- Ít request hoặc 304 tới origin hơn.
- Phân biệt rõ deployment nào tạo ra file nào khi điều tra lỗi.
- Có thể đưa assets lên CDN hoặc object storage mà không cần Tomcat tạo lại.

### Quy trình rollout an toàn

1. Build HTML và static asset bundle cùng version.
2. Upload/deploy **assets mới trước**, giữ assets cũ còn truy cập được một thời gian.
3. Đảm bảo mỗi node/CDN route tới assets của phiên bản cần thiết.
4. Sau đó xuất bản HTML mới tham chiếu tên hash mới.
5. Kiểm tra browser reload, tab mở lâu, lazy-loaded chunks và rollback.
6. Chỉ xóa assets cũ theo chính sách retention/cache TTL và nhu cầu client thực tế.

**Không dùng một URL bất biến cho nội dung đã thay đổi nhưng gắn immutable một năm.** Và không thực hiện “purge toàn CDN” như phương án thường xuyên cho mọi release nếu có thể xây dựng URL versioned.

### Source map và file nội bộ

Các file .map giúp debug frontend nhưng có thể tiết lộ code, cấu trúc đường dẫn hoặc chuỗi nội bộ. Không mặc định đưa production source maps vào webroot công khai nếu chính sách bảo mật không cho phép; có thể gửi source maps riêng vào hệ thống error tracking được bảo vệ. Cũng tránh phục vụ .env, backup WAR, credential file hoặc metadata nhạy cảm như một static asset.

## 15. HTTP Range, download lớn và media streaming

Tải xuống một file binary lớn hoặc video thường cần **Range requests**, giúp client tải một phần file và tiếp tục khi đứt mạng. HTTP server có thể trả **206 Partial Content** với Content-Range và những headers liên quan khi chấp nhận range.

Ví dụ minh họa:

~~~http
GET /orders/files/manual.pdf HTTP/1.1
Host: app.example.com
Range: bytes=0-1023
~~~

Một response partial có thể có:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1023/8192
Content-Length: 1024
Accept-Ranges: bytes
Content-Type: application/pdf

[1024 bytes of the selected representation]
~~~

**Range và nén cùng lúc cần đặc biệt cẩn trọng**: các byte ranges áp dụng theo semantics của representation được chọn; nén làm thay đổi byte layout và length. Vì vậy không tự gắn gzip vào mọi 206 rồi giả định client resume đúng. Tomcat/DefaultServlet và proxy có thể có cách xử lý riêng; luôn kiểm thử resume/download và Content-Range.

Đối với file lớn đã nén hoặc media, ưu tiên một lớp delivery có hỗ trợ range, caching và streaming tốt hơn là ép gzip tại Tomcat chỉ để giảm header Content-Length. Nếu file yêu cầu authentication/authorization, phải kiểm tra **quyền trên mỗi request download**, kể cả range requests.

## 16. Bảo mật khi nén và cache

Tối ưu HTTP không được làm giảm kiểm soát dữ liệu, nhất là với ứng dụng Tomcat dùng HttpSession, cookie hoặc trả JSON theo tài khoản.

### Compression side channel

Nén có thể làm độ dài ciphertext thay đổi tùy mức lặp giữa dữ liệu do attacker điều khiển và dữ liệu bí mật nằm trong cùng response. Trong một số điều kiện, việc đo độ dài nhiều response HTTPS đã nén có thể tạo **compression side channel** (ví dụ nhóm kỹ thuật thường được nhắc đến cùng BREACH).

Điều này không có nghĩa “HTTPS + gzip luôn không an toàn” hoặc “mọi response phải tắt nén”. Cần đánh giá:

1. Response có chứa secret/token/CSRF value phản chiếu cùng nội dung attacker kiểm soát không?
2. Attacker có thể tạo nhiều response tương tự và quan sát độ dài ciphertext không?
3. Secret có thay đổi đủ thường xuyên và có bị đưa vào representation không?
4. Có biện pháp giảm rủi ro như tách secret khỏi nội dung có input attacker, không phản chiếu token, randomization phù hợp và kiểm soát tần suất không?

Nếu điều kiện rủi ro tồn tại, cân nhắc **tắt HTTP compression cho response nhạy cảm có đặc tính đó** hoặc thiết kế response để không trộn bí mật với dữ liệu do attacker kiểm soát. Chỉ tắt nén trên cả ứng dụng mà không phân tích có thể gây tăng băng thông không cần thiết và không loại bỏ mọi loại side channel khác.

### Cache poisoning và lộ dữ liệu chéo user

Một proxy/CDN có thể vô tình cache một response có dữ liệu user A rồi phục vụ cho user B nếu cache key và caching policy sai. Những yếu tố cần kiểm tra:

- Response phụ thuộc Cookie, Authorization, role, language, tenant hoặc Host.
- Cache key có bao gồm những yếu tố **thực sự làm thay đổi representation** không?
- Có được phép shared-cache response theo HTTP caching semantics và policy tổ chức không?
- Có cache rule ép public cho toàn bộ /orders/ mà vô tình bao gồm /orders/api/account không?
- Có dùng Vary đúng cho Accept-Encoding và những header liên quan không?
- Có khả năng attacker điều khiển header/URL để tạo một cached response độc hại không?

Không dựa vào việc response “không có Set-Cookie” để kết luận nó public. Một JSON response có thể chứa dữ liệu user dù không tự thiết lập cookie mới.

### Static resource path và quyền truy cập

DefaultServlet chỉ nên phục vụ những tài nguyên công khai được triển khai đúng cấu trúc. Hãy bảo đảm:

- Không xuất bản các file bí mật trong static folder hoặc source maps theo chính sách cấm.
- Không vô tình bật directory listing trong production nếu không có nhu cầu.
- Không ánh xạ storage upload của user thành webroot public khi thiếu kiểm tra quyền.
- Không coi extension file là đủ để kiểm tra nội dung và Content-Type.
- Có Content-Disposition và MIME policy phù hợp cho download nếu rủi ro nội dung thực thi trong browser.
- Cấu hình rewrite ở proxy không mở quyền truy cập tới path khác với route được thiết kế.

Caching và sendfile là **tối ưu sau bước kiểm tra quyền**, không phải một lối đi tắt bỏ qua authorization.

## 17. Mô hình chi phí: tiết kiệm băng thông đổi lấy CPU

Một bài toán hiệu năng nên tính theo **tải và phân phối kích thước response**, không chỉ theo một file.

Giả sử endpoint JSON trung bình:

~~~text
Response identity:       180 KiB
Response gzip:            45 KiB
Tiết kiệm:               135 KiB / response
Tải tại origin:          300 response/giây
CPU nén bổ sung:           0,6 ms CPU / response
~~~

Về dung lượng mạng trước khi tính overhead:

~~~text
135 KiB x 300/s = 40.500 KiB/s
               ~= 39,55 MiB/s
~~~

Về công suất CPU:

~~~text
0,6 ms CPU x 300/s = 180 ms CPU / s
                   = 0,18 CPU core trung bình
~~~

Kết quả nghe có lợi: tiết kiệm khoảng 39,6 MiB/s với 0,18 core. Nhưng đó chỉ là ví dụ số học. **CPU mỗi response không phải hằng số**: phụ thuộc nội dung, library, JDK, tốc độ nén, kích thước buffer, concurrency, tải GC và đường phục vụ file.

Đặc biệt, nếu CDN cache hit 95%, chỉ còn 5% request phải tới origin, phép tính CPU/băng thông tại Tomcat sẽ khác hoàn toàn. Cần đo **origin request rate thực**, không lấy số page views hoặc request client trước CDN thay thế.

### Thông số cần đo khi bật gzip

- Phân phối **Content-Type và response size** theo route.
- Phân phối ratio gzip/identity theo kích thước, không chỉ một mẫu.
- Process CPU time/second, throttling, GC và heap/allocations.
- TTFB, p95/p99 response latency và throughput ở cùng mức request/s.
- Egress bytes tại Tomcat, proxy và CDN; chúng có thể khác nhau do cache hit.
- Cache hit ratio, 304 ratio và thời gian revalidation.
- Tỷ lệ client không hỗ trợ gzip/br hoặc request range/streaming.

Nếu CPU đã bão hòa, compression có thể làm giảm request/s bền vững; lúc đó nén tại proxy/CDN hoặc precompressed asset có thể tốt hơn. Nếu băng thông là nút thắt và CPU còn dư, gzip ở origin có thể là lựa chọn hợp lý.

## 18. Phương pháp benchmark công bằng

Để so sánh hai cấu hình, giữ các yếu tố khác ổn định:

| Yếu tố | Vì sao cần giữ ổn định? |
|---|---|
| Số request/s hoặc concurrency | Không so CPU ở 100 rps với CPU ở 1.000 rps rồi quy kết cho gzip |
| Payload và media type | Response dễ nén và khó nén tạo kết quả rất khác |
| Cache state | Browser/CDN hit có thể bỏ qua Tomcat hoàn toàn |
| JDK/Tomcat/proxy version | Thay implementation làm thay nhiều yếu tố ngoài nén |
| TLS/HTTP version | HTTP/1.1 vs HTTP/2 và TLS termination có chi phí khác |
| CPU quota, memory limit, node placement | Cgroup throttling hoặc noisy neighbors làm sai so sánh |
| Keep-alive và connection pool | Nhiều TCP/TLS handshake làm tăng CPU không do gzip |
| OS page cache và disk I/O | File lạnh vs file nóng tạo chênh lệch sendfile/static |
| Logging/debug verbosity | DEBUG log có thể tiêu tốn CPU/disk rất lớn |
| Warm-up/JIT/GC | Java throughput thay đổi sau khi ứng dụng warm-up |

Một quy trình thực hành:

1. Chọn các route đại diện: HTML, CSS/JS hashed, JSON lớn/nhỏ, ảnh, download và API nhạy cảm.
2. Đo baseline ở mức tải ổn định với nén hiện tại; ghi process CPU, egress bytes, p95/p99 và cache hit.
3. Chỉ thay **một biến**: bật gzip ở Connector hoặc chuyển gzip sang proxy, hoặc thay sendfile/caching policy.
4. Warm up ứng dụng và cache theo kịch bản đã thiết kế.
5. Chạy tải lặp lại nhiều lượt, thu metrics trong cùng cửa sổ và chú ý phương sai.
6. Tách phép thử **cache miss** và **cache hit**; đừng gộp chúng thành một điểm số không rõ.
7. So sánh correctness: body sau giải mã, headers, MIME, Vary, ETag, auth, range, cache invalidation.
8. Nếu có lợi thật và không gây hại, rollout canary rồi kiểm tra production telemetry.

Không dùng một benchmark request tuần tự qua localhost để chứng minh cách cấu hình chịu được peak concurrency hoặc mạng thực tế. Benchmark ở môi trường được phép, có quota, có kế hoạch ngừng và không gửi dữ liệu thật nhạy cảm.

### Khi nào đo CPU?

Ví dụ nguồn metrics có thể gồm:

~~~text
OS:       process CPU time, cgroup throttling, RSS, network bytes
JVM:      GC pause, heap/allocations, threads
Tomcat:   request count, processing time, busy/current threads, connections
Proxy:    upstream response time, bytes sent, gzip/caching status nếu có
CDN:      cache hit/miss, egress, origin fetches
Client:   TTFB, transfer size, complete response time
~~~

Không suy từ %CPU hiển thị trong một công cụ ra số CPU cores nếu không biết mẫu số; process CPU trên hệ nhiều core có thể vượt 100% theo quy ước 100% = một core.

## 19. Kiểm tra HTTP headers và payload bằng curl

Để xác minh gzip có thật sự xảy ra, so sánh **hai GET thật** thay vì chỉ dùng HEAD: một endpoint có thể xử lý HEAD khác với GET hoặc có status/headers khác vì middleware.

### Request identity (không nén)

~~~bash
curl --silent --show-error \
  -H 'Accept-Encoding: identity' \
  -D headers-identity.txt \
  -o response-identity.bin \
  https://staging.example.com/orders/assets/app.8c2d7f.js
~~~

### Request gzip (lưu wire representation)

~~~bash
curl --silent --show-error \
  -H 'Accept-Encoding: gzip' \
  -D headers-gzip.txt \
  -o response-gzip.bin \
  https://staging.example.com/orders/assets/app.8c2d7f.js
~~~

Ở lệnh thứ hai, khi chỉ gửi Accept-Encoding header **mà không bật --compressed**, curl thông thường lưu body đã mã hóa gzip như được nhận, giúp so sánh kích thước hai representation:

~~~bash
wc -c response-identity.bin response-gzip.bin
~~~

Đọc headers-identity.txt và headers-gzip.txt để kiểm tra **HTTP status, Content-Encoding, Vary, Cache-Control, ETag, Content-Type** và các redirect nếu có. Một request gzip có thể nhận identity nếu server quyết định không nén; đừng gán nhãn response-gzip.bin là đã gzip chỉ vì tên file.

### Xem gzip từ góc nhìn client giải mã

~~~bash
curl --silent --show-error --compressed \
  --dump-header - \
  --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}s ttfb=%{time_starttransfer}s\n' \
  https://staging.example.com/orders/assets/app.8c2d7f.js
~~~

Flag --compressed thông báo các coding do bản curl hỗ trợ và **tự giải mã** response nếu nhận content coding phù hợp. Vì vậy nếu cần đo kích thước encoded body, đừng lấy file output từ --compressed rồi gọi đó là byte trên mạng. Muốn so file nội dung sau giải mã, dùng checksum logic riêng trên fixture đã biết.

### Kiểm tra conditional GET

Nếu response đã có ETag được ghi nhận trước đó:

~~~bash
curl --silent --show-error \
  -H 'If-None-Match: "etag-value-from-response"' \
  -D - -o /dev/null \
  https://staging.example.com/orders/assets/app.8c2d7f.js
~~~

Ví dụ này yêu cầu thay placeholder bằng **ETag thực** có cả ký tự/quoting phù hợp, và gửi cùng representation variant/headers nếu cache validator phụ thuộc encoding. 304 chỉ hợp lý nếu validator khớp và server quyết định nội dung chưa đổi. Với hashed assets có max-age dài, browser thường không cần gửi conditional request cho đến khi representation stale.

### Đối chiếu đường public và backend

Nếu công cụ/hạ tầng cho phép, gửi cùng một request tới backend nội bộ và tới URL public. Khác biệt ở Content-Encoding hoặc Cache-Control có thể do proxy/CDN thêm hoặc xóa header. Nhưng test backend trực tiếp có thể thay Host, scheme, client IP và request route; cần giữ điều kiện tương đương và **chỉ thử trong mạng được phép**, không biến backend thành một endpoint public bỏ qua WAF/auth.

## 20. Những lỗi cấu hình thường gặp và cách khoanh vùng

| Triệu chứng | Giả thuyết | Bằng chứng cần thu thập |
|---|---|---|
| gzip bật nhưng response không có Content-Encoding | Client không chấp nhận gzip, MIME/size không phù hợp, sendfile, proxy hoặc đã nén ở tầng khác | Accept-Encoding, Content-Type, status/size, Connector config, headers ở từng hop |
| File JS lớn không gzip, JSON lại gzip | JS được phục vụ qua sendfile; MIME JS không thuộc whitelist; proxy rule khác | URL route, static servlet, sendfile eligibility và compressibleMimeType |
| Gzip giúp giảm byte nhưng p99 tăng | CPU/GC/buffering/compression overhead hoặc cache hit giảm | Process CPU cores, GC, TTFB, cache hit, rps không đổi |
| Browser nhận dữ liệu rác hoặc lỗi decode | Content-Encoding khai báo sai, cache phát variant không đúng, double compression | Vary, raw bytes, Content-Encoding, proxy/CDN cache key |
| CSS/JS vẫn tải lại mỗi lần | Header cache quá ngắn, URL luôn đổi, Cache-Control no-store, cache bị bypass | Browser Network/size, Cache-Control, ETag, CDN hit |
| 304 nhiều nhưng origin CPU vẫn cao | Browser revalidate mọi request, cache miss hoặc validator check tại origin | Conditional GET rate, origin request count, revalidation time |
| Sau release user vẫn thấy UI cũ | HTML/JS không versioned nhưng cache TTL dài, CDN purge/rollout chưa đồng bộ | Cache-Control, asset hash, CDN age, ETag và HTML build ID |
| Một số client nhận 404 ở lazy JS chunk | Asset cũ bị xóa trước khi các tab cũ ngừng dùng | HTML version, chunk URL, retention của assets cũ |
| Download lớn bị lỗi resume | Range/If-Range/Content-Encoding không phù hợp hoặc proxy không hỗ trợ | 206, Content-Range, ETag, encoded/identity variant |
| File bị phục vụ public dù cần login | Static path hoặc CDN cache bypass authorization | Route mapping, ACL, cache policy, test hai user |
| File lớn tải nhanh nhưng CPU không giảm như dự tính | sendfile không thực sự được sử dụng hoặc bottleneck ở TLS/proxy/disk | Connector/protocol handler, OS/filesystem, profile CPU |
| Tắt gzip ở Tomcat nhưng client vẫn nhận gzip | Nén ở Nginx/CDN hoặc precompressed asset | Backend/public headers, proxy config, cache status |

**Không đánh giá nguyên nhân chỉ từ browser DevTools.** Một DevTools entry hiển thị kích thước “transferred” nhỏ có thể do browser cache, HTTP compression, HTTP/2 header compression hoặc cách trình duyệt biểu diễn số liệu. Cần kiểm tra network status, cache source và response headers thật.

## 21. Tình huống A: bật gzip toàn cục khiến CPU tăng cao

**Bối cảnh:** Một hệ thống orders chạy Tomcat với JSON APIs và static assets. Sau khi bật compression trên Connector, egress giảm 30% nhưng p99 latency tăng từ 250 ms lên 620 ms ở giờ cao điểm.

Quan sát giả định:

~~~text
Origin requests/s:        900 -> 900 (không đổi)
Origin egress:             giảm 30%
Tomcat process CPU:       2,8 -> 3,8 cores
CPU limit của Pod:        4 cores
CPU throttling:           tăng đáng kể
GC pause:                 tăng nhẹ
p99 latency:              250 -> 620 ms
~~~

**Nhận định:** Gzip có thể đang dùng phần lớn CPU headroom, làm tiến trình gần quota và gây queueing/throttling. Nhưng phải loại trừ thay đổi workload, downstream latency, deployment và cache behavior đồng thời.

**Hướng xử lý:**

1. So sánh đúng routes/response sizes và cache-hit ratio trước/sau thay đổi.
2. Đo CPU theo thread/profile trong môi trường có quyền để biết compression có thực sự chiếm phần lớn CPU không.
3. Thử tăng compressionMinSize, chỉ nén MIME có lợi, hoặc tắt nén cho response nhạy cảm/đã nén.
4. Nếu proxy/CDN còn CPU, thử chuyển trách nhiệm gzip đến proxy hoặc dùng precompressed static assets.
5. Kiểm thử lại ở peak rps, theo dõi p99 và cả chi phí egress/CPU.
6. Canary trước khi rollout toàn bộ, có rollback nhanh của cấu hình Connector/proxy.

**Không tăng maxThreads vô hạn** để giải quyết CPU quota: nhiều worker hơn có thể làm tăng cạnh tranh CPU/heap. Nếu code khác đã CPU-bound, cần tối ưu code và capacity trước khi quyết định nén ở đâu.

## 22. Tình huống B: JS không nén dù response đủ lớn

**Bối cảnh:** /orders/assets/app.js có Content-Type application/javascript và kích thước 300 KiB, client gửi Accept-Encoding: gzip, Connector đã bật compression=on. JSON APIs có gzip, JS lại trả identity.

Những giả thuyết quan trọng:

- DefaultServlet/Connector đang dùng **sendfile** cho JS lớn, bỏ qua compression path.
- MIME thực là text/javascript nhưng compressibleMimeType chỉ chứa application/javascript, hoặc ngược lại.
- File JS đã được phục vụ từ proxy/CDN khác rule.
- File có Content-Encoding/representation do upstream/app cấp sẵn.
- Response thuộc trường hợp mà phiên bản Tomcat không áp dụng compression theo điều kiện khác.

Quy trình:

1. Đọc full response headers cho **GET** với Accept-Encoding gzip và identity.
2. Xem content type thực, response size, status và backend origin.
3. Xác nhận file đi qua DefaultServlet hay một controller/resource handler.
4. Kiểm tra sendfile path và cấu hình useSendfile ở Connector/DefaultServlet đúng phiên bản.
5. Thử hai cấu hình có kiểm soát: nén tại proxy hoặc precompressed asset; nếu cần, so sánh với thay đổi sendfile threshold ở staging.
6. Đo CPU, egress và throughput ở cùng tải.

Không tắt sendfile toàn Tomcat trong production chỉ vì một request JS không gzip. Có thể tối ưu HTML/CSS/JS qua CDN và giữ sendfile cho các download lớn.

## 23. Tình huống C: CSS cache một năm khiến release không cập nhật

**Bối cảnh:** Đội vận hành đặt Cache-Control: public, max-age=31536000, immutable cho mọi file .css/.js, trong khi frontend vẫn sử dụng /assets/app.js và /assets/styles.css không có hash. Sau deploy, người dùng tiếp tục nhận bundle cũ.

**Nguyên nhân:** Browser/CDN có quyền tái sử dụng bản cũ trong freshness window vì server đã tuyên bố nội dung không đổi. Deploy file mới dưới cùng URL không bảo đảm cache client sẽ tự tải lại.

**Giải pháp bền vững:**

1. Build assets với **content hash trong filename** và cập nhật tham chiếu ở HTML.
2. Cache assets versioned lâu; HTML entrypoint revalidate thường xuyên hoặc theo chính sách.
3. Giữ assets cũ qua thời gian chuyển tiếp để tab cũ vẫn tải lazy chunks được.
4. Xác minh CDN cache policy, Vary và release ordering.
5. Thử deploy và rollback bằng hai phiên bản trong staging, không chỉ hard refresh trình duyệt.

Có thể purge URL cũ như biện pháp tạm thời nếu được phép, nhưng purge không thay thiết kế versioned URL và có thể gây tăng đột biến request đến origin.

## 24. Tình huống D: cache public làm lộ response cá nhân

**Bối cảnh:** Một rule CDN được áp dụng cho /orders/* nhằm tăng cache hit. Rule vô tình bao gồm /orders/api/me, vốn trả JSON có tên và lịch sử giao dịch theo cookie/session. User B có thể nhận representation của user A.

Đây là **sự cố bảo mật nghiêm trọng**, không chỉ vấn đề hiệu năng. Cần:

1. Khoanh vùng và ngừng shared caching cho các route chứa dữ liệu theo user/tenant.
2. Vô hiệu hóa hoặc purge các cached representations bị ảnh hưởng theo quy trình incident.
3. Kiểm tra logs/cache keys để xác định phạm vi phát dữ liệu sai người nhận, theo policy riêng tư.
4. Áp dụng Cache-Control phù hợp, ví dụ private/no-store cho các response nhạy cảm; bảo đảm origin và edge tôn trọng.
5. Tạo regression tests với hai tài khoản/tenant khác nhau và session riêng biệt.
6. Đánh giá rule cache mới theo danh sách route allowlist, không áp dụng wildcard tùy ý cho cả API.

Không coi Vary: Accept-Encoding là cách sửa lỗi: nó chỉ phân biệt coding, **không phân biệt danh tính**. Giải pháp phải xử lý authorization và shared-cache policy đúng.

## 25. Tình huống E: file download lớn và Range request trả lỗi

**Bối cảnh:** Người dùng tải một file PDF 500 MiB; khi mất mạng, browser/client cố resume nhưng nhận 200 từ đầu hoặc 206 với representation không tương thích. Sau khi bật nén ở proxy, một số client không thể ghép lại dữ liệu.

Các câu hỏi điều tra:

- Client gửi Range và If-Range chính xác chưa?
- Server/proxy trả 206, Content-Range và Content-Length tương ứng với representation nào?
- Content-Encoding gzip/br có được áp dụng cho response partial không?
- File bytes, ETag và Last-Modified có thay đổi giữa các lần resume không?
- Có redirect sang object storage/CDN hoặc nhiều node dùng file phiên bản khác nhau không?

Đối với file binary lớn, cần hỗ trợ Range rõ ràng, bảo đảm validator ổn định cho từng version và ưu tiên truyền file đã nén sẵn/identity representation phù hợp. Không dùng gzip động như một biện pháp mặc định cho file PDF/ZIP/video. Nếu phải tải file riêng tư, kiểm tra auth ở cả yêu cầu đầu và các range requests tiếp theo.

## 26. Runbook sản xuất: tối ưu và khắc phục lỗi nén/cache

### Bước 1: xác định triệu chứng và tầng phát response

Ghi request ID, Host, path, method, content type, status, Content-Encoding, Vary, Cache-Control, ETag và kích thước body. Xác định response tới từ **browser cache, CDN, proxy hay Tomcat**. Nếu có nhiều tầng, kiểm tra upstream/cache status tương ứng.

### Bước 2: đối chiếu với hiệu năng

Lấy cùng cửa sổ thời gian:

- HTTP request rate tại client/CDN và origin.
- p95/p99 latency, TTFB và lỗi 5xx.
- Tomcat process CPU cores, cgroup CPU throttling, GC/heap.
- Egress bytes tại origin/proxy/CDN và cache hit/miss/304 rate.
- Content-Type, response size distribution và bản build/asset hash.

### Bước 3: chọn một giả thuyết

| Dấu hiệu | Giả thuyết đầu tiên |
|---|---|
| gzip biến mất chỉ ở file tĩnh lớn | Sendfile hoặc precompressed/MIME configuration |
| gzip có nhưng origin CPU tăng theo rps | Chi phí compression tại Tomcat |
| Client vẫn tải lại file hash bất biến | Header cache chưa áp dụng, request no-cache hoặc CDN/browser bypass |
| Browser nhận bản JS cũ sau deploy | URL không versioned và TTL quá dài |
| 304 rất nhiều | Cache revalidation thường xuyên; có thể tăng origin requests |
| Download Range không nhất quán | Content-Encoding/ETag/206 và multi-node asset versions |
| Cache trả sai user | Shared-cache policy và authorization boundary |

### Bước 4: kiểm thử thay đổi an toàn

1. Đưa thay đổi vào staging hoặc một canary instance.
2. So sánh cùng tải với payload, cache state, TLS và HTTP protocol tương đương.
3. Dùng GET thật để xác minh Content-Encoding/Vary/Cache-Control/ETag.
4. Kiểm thử response sau giải nén có đúng nội dung và MIME.
5. Kiểm thử file identity/gzip/br theo Accept-Encoding mà client thực hỗ trợ.
6. Kiểm thử auth, logout, user/tenant isolation, browser reload và rollback frontend.
7. Kiểm thử Range/resume cho những endpoint download cần hỗ trợ.
8. Theo dõi CPU, p99, băng thông, cache hit và error rate sau triển khai.

### Bước 5: tránh chữa cháy sai hướng

Không bật/tắt compression, useSendfile, proxy buffering, cache TTL, CPU quota và maxThreads **cùng một lúc** rồi tuyên bố đã xác định nguyên nhân. Hãy ưu tiên một thay đổi có thể đo, ghi rõ rollback và kiểm tra cả hiệu năng lẫn correctness/security.

## 27. Checklist tối ưu nén, static assets và CPU cho Tomcat

1. Xác định đâu là response từ DefaultServlet, đâu là response từ framework/Servlet động.
2. Kiểm kê Content-Type, kích thước response và tỷ lệ request theo route.
3. Chọn nơi ownership nén: Tomcat Connector, proxy hoặc CDN; tránh double compression.
4. Kiểm tra Accept-Encoding/Content-Encoding/Vary với GET thực, không chỉ HEAD.
5. Đặt compressionMinSize và compressibleMimeType dựa trên payload thực.
6. Không nén JPEG/PNG/ZIP/video một cách mù quáng.
7. Cân nhắc rủi ro compression side channel cho response nhạy cảm.
8. Kiểm tra useSendfile cho static downloads; hiểu sự đánh đổi với gzip.
9. Khi cần, tạo precompressed assets tại build và kiểm thử các coding variants.
10. Phân biệt Tomcat WebResource cache với browser/CDN HTTP cache.
11. Đặt policy ngắn/revalidate cho HTML entrypoint có thể đổi.
12. Dùng content-hashed filenames và cache lâu cho static assets thật sự immutable.
13. Giữ assets phiên bản cũ đủ lâu cho tabs/lazy-loaded chunks sau deploy.
14. Không đặt public cho API chứa dữ liệu theo user/tenant; kiểm tra hai tài khoản khác nhau.
15. Kiểm tra ETag/Last-Modified/304 và tính đúng của encoded variants.
16. Kiểm tra Content-Type chính xác cho JS, CSS, SVG, fonts và các tài nguyên khác.
17. Kiểm thử Range, 206 và resume cho file download lớn.
18. Không đưa secret/source map nhạy cảm/backup files vào webroot public.
19. Đo process CPU cores, throttling, GC, egress bytes và p95/p99 ở cùng rps.
20. Phân tách benchmark cache miss, CDN hit, browser cache hit và revalidation.
21. Theo dõi static 404, content decoding errors và cache hit after deploy.
22. Có lịch purge/rollback/CDN invalidation phù hợp cùng quy trình release.
23. Kiểm tra các chính sách còn hiệu lực khi nâng cấp Tomcat/JDK/proxy.
24. Chỉ công bố tối ưu đã thành công khi cả latency/CPU/băng thông **và bảo mật/tính đúng đắn** cùng đạt.

## 28. Tài liệu tham khảo và phạm vi phiên bản

- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Default Servlet: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 — Resources Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 — Expires Filter: https://tomcat.apache.org/tomcat-10.1-doc/config/filter.html
- Apache Tomcat 10.1 — Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Nginx — ngx_http_gzip_module: https://nginx.org/en/docs/http/ngx_http_gzip_module.html
- Nginx — ngx_http_proxy_module: https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- HTTP Semantics — RFC 9110: https://www.rfc-editor.org/rfc/rfc9110
- HTTP Caching — RFC 9111: https://www.rfc-editor.org/rfc/rfc9111
- HTTP Immutable Responses — RFC 8246: https://www.rfc-editor.org/rfc/rfc8246
- MDN — HTTP caching: https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching
- MDN — Content-Encoding: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding

Các URL là **tài liệu để đối chiếu**, không phải xác nhận về cấu hình của một server cụ thể. Tên property, giá trị mặc định, hỗ trợ sendfile/precompressed, các MIME types và khả năng nén có thể thay đổi giữa Tomcat 9, 10.1, 11, protocol handler, hệ điều hành, JDK và reverse proxy. Trước khi triển khai, kiểm tra tài liệu và startup logs **đúng phiên bản đang chạy**, cùng response thực tế qua từng hop.

## Kết luận

**Nén HTTP, phục vụ tài nguyên tĩnh và CPU là một bài toán trao đổi chi phí giữa các tầng.** Gzip có thể giảm băng thông cho HTML/CSS/JS/JSON nhưng tiêu tốn CPU; sendfile có thể giảm chi phí copy của file đủ điều kiện nhưng làm đường gzip ở Connector không được áp dụng; cache nội bộ của Tomcat giảm chi phí lấy resource, còn browser/CDN cache hit có thể tránh toàn bộ request tới origin. Chính sách tốt cần kết hợp **phân loại MIME, ngưỡng nén, nơi nén rõ ràng, static assets có hash, Cache-Control/ETag/Vary đúng và cấu hình download/range phù hợp**.

Không thể gọi là tối ưu nếu byte giảm nhưng CPU quota bị throttled và p99 xấu đi, hoặc cache hit tăng nhưng dữ liệu tài khoản bị phục vụ sai người dùng. Hãy benchmark theo đúng workload, tách các tầng host/proxy/Connector/client, kiểm thử các biến thể content encoding và giữ quyền truy cập/correctness làm điều kiện bắt buộc. Khi đó Tomcat có thể phục vụ ứng dụng Java ổn định hơn với **ít chi phí mạng và CPU hơn tại đúng nơi cần giảm**, thay vì chỉ bật gzip rồi coi hiệu năng đã được giải quyết.
