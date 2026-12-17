# Kiểm tra HTTPS, chứng chỉ và tính nhất quán giữa các hostname

Một website có thể mở được bằng trình duyệt nhưng vẫn gặp vấn đề HTTPS ở một hostname khác, một máy chủ phía sau CDN hoặc một phiên bản URL mà công cụ tìm kiếm đang thu thập. Các tình huống thường gặp gồm chứng chỉ hết hạn, chứng chỉ không bao phủ tên miền, thiếu intermediate certificate, cấu hình TLS khác nhau giữa các máy chủ, chuyển hướng giữa www và non-www không nhất quán, hoặc sitemap vẫn chứa URL HTTP.

Đối với SEO, HTTPS liên quan đến khả năng truy cập an toàn và cách công cụ tìm kiếm chọn URL chuẩn. Google ưu tiên phiên bản HTTPS khi nội dung HTTP và HTTPS tương đương, nhưng có thể chọn HTTP nếu HTTPS có chứng chỉ không hợp lệ, chứa tài nguyên không an toàn, chuyển hướng về HTTP hoặc khai báo canonical sai. Do đó, bật HTTPS ở một hostname chưa đủ; cần kiểm tra toàn bộ hostname, chứng chỉ, DNS, redirect và tín hiệu URL trên website.

Bài học này hướng dẫn cách kiểm tra HTTPS và chứng chỉ TLS, lập danh sách hostname cần phục vụ, chọn hostname chuẩn, đồng bộ các biến thể URL và xử lý lỗi thường gặp. Mục tiêu là bảo đảm người dùng và crawler truy cập được phiên bản HTTPS đúng, đồng thời các tín hiệu canonical, sitemap, hreflang và liên kết nội bộ cùng chỉ về một kiến trúc URL rõ ràng.

## 1. Phân biệt HTTP, HTTPS, SSL và TLS

HTTP là giao thức trao đổi dữ liệu giữa client và máy chủ. HTTPS là HTTP được truyền qua kết nối TLS để bảo vệ dữ liệu trong quá trình truyền.

TLS cung cấp ba thuộc tính chính:

- **Bảo mật nội dung (confidentiality):** dữ liệu trao đổi được mã hóa khi truyền qua mạng.
- **Tính toàn vẹn (integrity):** dữ liệu bị sửa đổi trên đường truyền có thể bị phát hiện.
- **Xác thực máy chủ (authentication):** trình duyệt kiểm tra máy chủ có chứng chỉ phù hợp với hostname mà người dùng đang truy cập hay không.

SSL là tên của giao thức tiền nhiệm. Các phiên bản SSL cũ đã lỗi thời; trong vận hành hiện đại, thuật ngữ “SSL certificate” thường được dùng theo thói quen để chỉ chứng chỉ TLS. Khi cấu hình, nên nói chính xác là chứng chỉ TLS.

### HTTPS có vai trò gì với SEO?

HTTPS giúp bảo vệ người dùng và là một tín hiệu trong quá trình Google chọn canonical. Nếu một trang có cả phiên bản HTTP và HTTPS tương đương, Google thường ưu tiên HTTPS khi không có tín hiệu mâu thuẫn.

HTTPS không bảo đảm trang được index, không tự tạo thứ hạng cao và không thay thế nội dung hữu ích, crawlability hoặc cấu trúc URL. Một trang HTTPS vẫn có thể không được index vì noindex, canonical, nội dung trùng lặp, lỗi máy chủ hoặc các nguyên nhân khác.

Google nêu một số vấn đề có thể khiến phiên bản HTTP được ưu tiên hơn HTTPS:

- Chứng chỉ TLS của HTTPS không hợp lệ.
- Trang HTTPS tải các tài nguyên không an toàn, ngoại trừ một số trường hợp hình ảnh.
- Trang HTTPS chuyển hướng người dùng về hoặc đi qua một URL HTTP.
- Canonical của trang HTTPS trỏ về phiên bản HTTP.

Vì vậy, cần xử lý cả bảo mật kết nối và tính nhất quán SEO. Không nên chỉ nhìn biểu tượng ổ khóa trên trang chủ rồi kết luận toàn website đã được cấu hình đúng.

## 2. Lập danh sách hostname và chọn phiên bản chuẩn

Một hostname là tên máy chủ trong URL, chẳng hạn example.com, www.example.com hoặc shop.example.com. Một website có thể được truy cập qua nhiều hostname và nhiều giao thức.

Với một website đơn giản, các biến thể phổ biến gồm:

| Biến thể | Ví dụ | Vai trò thường gặp |
|---|---|---|
| HTTP apex | http://example.com | Phiên bản không mã hóa của domain gốc |
| HTTPS apex | https://example.com | Phiên bản mã hóa của domain gốc |
| HTTP www | http://www.example.com | Phiên bản không mã hóa có www |
| HTTPS www | https://www.example.com | Phiên bản mã hóa có www |

Website có thể có thêm:

- blog.example.com
- shop.example.com
- support.example.com
- m.example.com
- Các hostname theo quốc gia hoặc thương hiệu.

### Chọn hostname chuẩn

Với những hostname phục vụ cùng một nội dung, hãy chọn một hostname làm phiên bản chuẩn. Ví dụ, website chọn https://www.example.com:

- HTTP apex chuyển đến HTTPS www.
- HTTPS apex chuyển đến HTTPS www.
- HTTP www chuyển đến HTTPS www.
- HTTPS www phục vụ nội dung chính.

Hostname chuẩn có thể là apex hoặc www; bản thân việc chọn www hay non-www không tạo lợi thế SEO. Điều quan trọng là lựa chọn nhất quán trong redirect, canonical, sitemap, internal links và hreflang.

### Không gộp các hostname có mục đích khác nhau

Không phải mọi subdomain đều là bản sao cần chuyển về hostname chính. Ví dụ:

- www.example.com phục vụ cửa hàng.
- blog.example.com phục vụ tạp chí nội dung.
- support.example.com phục vụ trung tâm hỗ trợ.

Nếu mỗi hostname có nội dung và mục đích riêng, hãy quản trị URL chuẩn cho từng khu vực. Chỉ chuyển hướng những hostname là alias hoặc phiên bản trùng của cùng nội dung. Không redirect toàn bộ subdomain về trang chủ nếu chúng có nội dung độc lập.

### Ma trận hostname cần kiểm tra

Tạo danh sách tất cả hostname công khai và đánh dấu:

| Hostname | Có DNS | Có HTTPS | Chứng chỉ đúng tên | Phục vụ nội dung hay redirect | Canonical đích |
|---|---|---|---|---|---|
| example.com | Có/Không | Có/Không | PASS/FAIL | Alias/Content | URL chuẩn |
| www.example.com | Có/Không | Có/Không | PASS/FAIL | Alias/Content | URL chuẩn |
| blog.example.com | Có/Không | Có/Không | PASS/FAIL | Content | Canonical riêng |
| shop.example.com | Có/Không | Có/Không | PASS/FAIL | Content | Canonical riêng |

Ma trận này giúp phát hiện hostname còn tồn tại trong DNS, backlink, quảng cáo hoặc cấu hình cũ nhưng chưa được cấp chứng chỉ hoặc chưa có redirect.

## 3. Chứng chỉ TLS xác thực hostname như thế nào?

Chứng chỉ TLS là một chứng thư số được tổ chức phát hành chứng chỉ (Certificate Authority - CA) ký. Chứng chỉ chứa thông tin định danh máy chủ và khóa công khai tương ứng với khóa riêng được máy chủ quản lý.

Khi trình duyệt kết nối đến https://www.example.com, nó kiểm tra chứng chỉ mà máy chủ gửi để xác nhận:

- Chứng chỉ được ký bởi CA nằm trong chuỗi tin cậy.
- Chứng chỉ còn trong thời hạn hiệu lực.
- Chứng chỉ chưa bị thu hồi theo cơ chế kiểm tra mà client sử dụng.
- Tên www.example.com được bao phủ trong phần định danh của chứng chỉ.
- Máy chủ có khóa riêng tương ứng với khóa công khai trong chứng chỉ.

Nếu tên hostname không khớp, trình duyệt có thể báo lỗi chứng chỉ dù chứng chỉ vẫn còn hạn và được CA tin cậy.

### Subject Alternative Name (SAN)

SAN là trường trong chứng chỉ dùng để khai báo một hoặc nhiều tên DNS được chứng chỉ bảo vệ. Ví dụ:

~~~text
DNS:example.com
DNS:www.example.com
DNS:shop.example.com
~~~

Với chứng chỉ này, các hostname được liệt kê có thể dùng chung chứng chỉ nếu cấu hình máy chủ phù hợp. Việc một hostname phân giải DNS về cùng địa chỉ IP với hostname khác không làm chứng chỉ tự động bao phủ hostname đó. Chứng chỉ phải có tên phù hợp trong SAN.

Khi kiểm tra chứng chỉ hiện đại, hãy xem danh sách SAN thay vì chỉ nhìn trường Common Name (CN). Quy tắc xác thực hostname hiện đại dựa trên SAN DNS.

### Wildcard certificate

Wildcard certificate dùng dấu * để bao phủ một cấp hostname dưới domain. Ví dụ:

*.example.com

Chứng chỉ này có thể bao phủ:

- www.example.com
- shop.example.com
- blog.example.com

Nhưng không bao phủ:

- example.com
- a.b.example.com

Do đó, nếu cần cả domain gốc và các subdomain cấp một, chứng chỉ có thể cần SAN riêng cho example.com cùng wildcard *.example.com.

Không giả định wildcard bao phủ mọi cấp subdomain. Hãy đối chiếu hostname thực tế với tên được khai báo trong chứng chỉ.

### SAN certificate và wildcard certificate

| Loại | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| Chứng chỉ một hostname | Một host cố định | Không bao phủ www hoặc subdomain khác nếu không được khai báo |
| SAN nhiều hostname | Có danh sách host xác định | Cần cập nhật chứng chỉ khi thêm/bỏ host |
| Wildcard | Có nhiều subdomain cùng cấp hoặc phát sinh thường xuyên | Không bao phủ apex và subdomain nhiều cấp |

Chọn loại chứng chỉ theo kiến trúc hostname và cách vận hành. Một chứng chỉ chứa quá nhiều hostname có thể làm tăng phạm vi ảnh hưởng nếu khóa riêng bị lộ; chỉ đưa những tên thực sự cần thiết vào cùng chứng chỉ.

## 4. Chuỗi chứng chỉ, thời hạn và khóa riêng

Một kết nối TLS không chỉ phụ thuộc vào chứng chỉ máy chủ. Máy chủ thường phải gửi cả chứng chỉ máy chủ và các intermediate certificate cần thiết để trình duyệt xây dựng chuỗi tin cậy đến root CA đã biết.

### Certificate chain

Chuỗi thường gồm:

1. **Leaf/server certificate:** chứng chỉ cho hostname website.
2. **Intermediate certificate:** chứng chỉ trung gian do CA phát hành.
3. **Root certificate:** chứng chỉ gốc nằm trong kho tin cậy của hệ điều hành hoặc trình duyệt.

Máy chủ cần phục vụ đúng chứng chỉ máy chủ và các intermediate cần thiết. Nếu thiếu intermediate, một số client có thể báo lỗi dù máy chủ hoặc trình duyệt khác vẫn truy cập được nhờ đã cache chuỗi.

### Kiểm tra thời hạn

Chứng chỉ có thời điểm bắt đầu và kết thúc hiệu lực:

- Not Before: thời điểm chứng chỉ bắt đầu có hiệu lực.
- Not After: thời điểm chứng chỉ hết hiệu lực.

Kiểm tra cả múi giờ và thời gian hệ thống. Đồng hồ máy chủ sai có thể gây lỗi xác thực. Không chờ đến ngày hết hạn mới gia hạn.

### Khóa riêng

Khóa riêng phải khớp với chứng chỉ và được bảo vệ:

- Không đưa khóa riêng vào repository công khai.
- Hạn chế quyền đọc file khóa.
- Không gửi khóa riêng qua email hoặc kênh chat không an toàn.
- Không dùng chung một khóa không cần thiết giữa nhiều hệ thống.
- Có quy trình thay khóa khi nghi ngờ bị lộ.

CA không cần giữ khóa riêng của website. Khóa riêng được tạo và quản lý ở phía máy chủ hoặc hệ thống quản lý khóa của tổ chức.

### Chứng chỉ hết hạn hoặc không khớp hostname

Nếu chứng chỉ hết hạn hoặc không khớp hostname, TLS handshake có thể thất bại trước khi trình duyệt nhận được phản hồi HTTP. Điều này có nghĩa máy chủ không thể dùng một redirect HTTP thông thường để sửa lỗi chứng chỉ trên hostname HTTPS đó.

Ví dụ, https://example.com muốn chuyển hướng sang https://www.example.com thì example.com vẫn phải trình bày chứng chỉ hợp lệ trước khi gửi mã 301/308. Nếu chứng chỉ của apex sai, người dùng có thể gặp cảnh báo ngay khi kết nối và không nhận được redirect.

## 5. SNI và cấu hình nhiều hostname trên cùng máy chủ

Một máy chủ hoặc địa chỉ IP có thể phục vụ nhiều website. TLS Server Name Indication (SNI) cho phép client gửi hostname dự định truy cập trong quá trình TLS handshake, để máy chủ chọn chứng chỉ phù hợp.

Ví dụ cùng một IP phục vụ:

- www.example.com
- www.example.net
- shop.example.org

Khi client gửi SNI www.example.net, máy chủ cần trả chứng chỉ bao phủ www.example.net. Nếu virtual host hoặc cấu hình SNI sai, máy chủ có thể trả chứng chỉ mặc định của hostname khác.

### Dấu hiệu cấu hình SNI sai

- Một hostname trả chứng chỉ của website khác.
- Chỉ một số subdomain gặp lỗi certificate name mismatch.
- Truy cập trực tiếp bằng IP hoặc qua một tuyến mạng khác trả chứng chỉ khác.
- CDN hoặc load balancer trả đúng chứng chỉ, nhưng origin server trả chứng chỉ mặc định không phù hợp.

### Cách kiểm tra

- Gửi yêu cầu TLS với đúng hostname trong SNI.
- Kiểm tra chứng chỉ trả về trên từng hostname.
- Kiểm tra cấu hình virtual host/server name ở web server, reverse proxy hoặc load balancer.
- Kiểm tra cả các node nếu hệ thống có nhiều máy chủ.

Không chỉ kiểm tra một IP hoặc một node rồi kết luận toàn bộ hệ thống đúng. DNS có thể trả nhiều địa chỉ và mỗi điểm phục vụ cần được cấu hình nhất quán.

## 6. Cấu hình TLS và phiên bản giao thức

HTTPS phụ thuộc vào phiên bản TLS và bộ thuật toán mã hóa được hai phía thương lượng trong handshake.

Khuyến nghị cấu hình phổ biến:

- Ưu tiên TLS 1.3.
- Có thể hỗ trợ TLS 1.2 để tương thích với client còn sử dụng.
- Tắt SSLv2, SSLv3, TLS 1.0 và TLS 1.1.
- Dùng bộ cipher suite hiện đại, được hệ điều hành và máy chủ hỗ trợ.
- Cập nhật web server, thư viện TLS và hệ điều hành.

Không nên tự sao chép một cấu hình cipher từ website khác mà không biết phiên bản OpenSSL, Nginx, Apache, IIS hoặc load balancer đang chạy. Dùng cấu hình khuyến nghị cho đúng phần mềm và kiểm tra khả năng tương thích trước khi triển khai.

### TLS có phải yếu tố xếp hạng trực tiếp?

Mục tiêu chính của TLS là bảo mật kết nối và xác thực máy chủ. Với SEO, vấn đề quan trọng là website có thể truy cập qua HTTPS ổn định và Google có thể chọn đúng URL HTTPS làm canonical. Không nên xem việc tăng phiên bản TLS hoặc thay đổi cipher suite là cách trực tiếp cải thiện thứ hạng.

## 7. DNS, CDN, reverse proxy và máy chủ origin

Một website có thể kết thúc TLS ở nhiều lớp:

- Trình duyệt kết nối đến CDN.
- CDN kết nối đến load balancer.
- Load balancer kết nối đến reverse proxy.
- Reverse proxy kết nối đến origin server.

Mỗi chặng có thể dùng TLS riêng. Cần biết chứng chỉ nào được trình duyệt nhìn thấy và chứng chỉ nào được dùng giữa các lớp.

### Edge certificate và origin certificate

Nếu CDN kết thúc TLS ở edge, trình duyệt xác thực chứng chỉ của CDN. CDN có thể kết nối đến origin bằng một TLS session khác. Cần bảo đảm:

- Chứng chỉ edge bao phủ mọi hostname công khai.
- Origin certificate và chế độ xác thực origin phù hợp.
- CDN không chuyển request về origin bằng HTTP ngoài chủ đích.
- Host header và SNI gửi đến origin phù hợp với cấu hình origin.
- Không có một node CDN hoặc load balancer cũ trả chứng chỉ khác.

Một website có thể hiển thị ổ khóa trên trình duyệt nhưng vẫn dùng kết nối không mã hóa từ CDN đến origin. Đây là vấn đề hạ tầng và bảo mật cần được kiểm tra riêng.

### DNS record

Kiểm tra:

- A record và AAAA record có trỏ đến đúng hạ tầng không?
- CNAME có trỏ đến nhà cung cấp hiện tại không?
- Có địa chỉ IPv6 cũ vẫn phục vụ nội dung hoặc chứng chỉ sai không?
- DNS có nhiều endpoint với cấu hình khác nhau không?
- TTL có khiến một số người dùng còn truy cập máy chủ cũ không?
- DNS của hostname alias có còn tồn tại sau khi migration không?

Nếu A record đã được cập nhật nhưng AAAA record vẫn trỏ về máy chủ cũ, một số client có thể gặp lỗi không ổn định tùy mạng và cơ chế chọn IPv4/IPv6.

### Reverse proxy và redirect loop

Khi TLS kết thúc ở CDN hoặc load balancer, origin có thể nhận request nội bộ qua HTTP. Nếu ứng dụng chỉ nhìn thấy kết nối HTTP phía sau proxy và tự chuyển hướng sang HTTPS, nó có thể tạo vòng lặp:

1. Trình duyệt gọi HTTPS đến CDN.
2. CDN gọi HTTP đến origin.
3. Origin nghĩ request là HTTP và trả redirect sang HTTPS.
4. Trình duyệt gọi HTTPS đến CDN lần nữa.
5. CDN lại gọi HTTP đến origin.

Hãy cấu hình proxy tin cậy và truyền đúng thông tin scheme, chẳng hạn X-Forwarded-Proto: https, theo hướng dẫn của nền tảng. Chỉ tin header forwarded từ proxy được kiểm soát; không tin header do client bất kỳ tự gửi.

## 8. Kiểm tra HTTPS trên mọi hostname

Với mỗi hostname công khai, kiểm tra cả DNS, TLS và HTTP:

| Hạng mục | Câu hỏi |
|---|---|
| DNS | Hostname có phân giải đến hạ tầng dự kiến không? |
| TLS handshake | Kết nối HTTPS có thành công không? |
| SAN | Chứng chỉ có chứa hostname chính xác không? |
| Chain | Máy chủ có gửi đủ intermediate certificate không? |
| Thời hạn | Chứng chỉ còn hiệu lực đủ lâu không? |
| TLS version | Máy chủ có hỗ trợ TLS 1.2/1.3 theo yêu cầu không? |
| SNI | Máy chủ có trả đúng chứng chỉ theo hostname không? |
| HTTP response | Hostname phục vụ nội dung hay redirect? |
| Canonical | Trang có khai báo đúng URL chuẩn không? |

### HTTPS redirect cần chứng chỉ hợp lệ trên hostname nguồn

Ví dụ website chọn https://www.example.com làm hostname chuẩn:

| URL được yêu cầu | Điều kiện cần có | Kết quả mong muốn |
|---|---|---|
| http://example.com/path | HTTP listener hoạt động | 301/308 đến https://www.example.com/path |
| https://example.com/path | Chứng chỉ bao phủ example.com | 301/308 đến https://www.example.com/path |
| http://www.example.com/path | HTTP listener hoạt động | 301/308 đến https://www.example.com/path |
| https://www.example.com/path | Chứng chỉ bao phủ www.example.com | Trả nội dung chuẩn, thường là 200 |

Điểm quan trọng là HTTPS apex cần chứng chỉ riêng phù hợp dù nó chỉ dùng để redirect. TLS handshake xảy ra trước khi server có thể gửi mã HTTP 301/308.

### Kiểm tra tất cả endpoint

Nếu hostname có nhiều IP, CDN PoP, load balancer hoặc origin:

- Kiểm tra từ nhiều mạng hoặc vị trí nếu có thể.
- Kiểm tra IPv4 và IPv6.
- Kiểm tra sau khi DNS thay đổi và sau khi cache DNS hết hạn.
- Kiểm tra certificate chain ở từng endpoint.
- Kiểm tra sau khi deploy hoặc renew certificate.

## 9. Chọn một hostname chuẩn và cấu hình redirect

Khi nhiều URL phục vụ cùng một nội dung, hãy chọn một URL chuẩn và đưa các biến thể về đó.

### Ví dụ chọn www

Hostname chuẩn:

https://www.example.com

Các biến thể:

~~~text
http://example.com/page
 -> 301
https://www.example.com/page

https://example.com/page
 -> 301
https://www.example.com/page

http://www.example.com/page
 -> 301
https://www.example.com/page

https://www.example.com/page
 -> 200
~~~

Đây là sơ đồ minh họa. Cấu hình thực tế phải bảo toàn path và query string cần thiết, đồng thời không tạo vòng lặp.

### Dùng redirect vĩnh viễn

Nếu hostname hoặc giao thức được thay đổi vĩnh viễn, dùng server-side redirect 301 hoặc 308. Google xem redirect vĩnh viễn là tín hiệu mạnh cho thấy URL đích nên trở thành canonical. Với thay đổi tạm thời, dùng 302 hoặc 307 phù hợp.

Ưu tiên redirect trực tiếp đến URL cuối cùng. Tránh chuỗi:

~~~text
http://example.com/page
 -> https://example.com/page
 -> https://www.example.com/page
 -> https://www.example.com/page/
~~~

Thay vào đó, chuyển trực tiếp:

~~~text
http://example.com/page
 -> https://www.example.com/page/
~~~

### Không redirect mọi đường dẫn về trang chủ

Khi chuyển hostname, hãy giữ mapping 1:1 cho các trang tương đương:

- /products/a chuyển đến /products/a.
- /blog/guide chuyển đến /blog/guide.
- /contact chuyển đến /contact.

Nếu URL cũ không có nội dung thay thế phù hợp, xử lý 404/410 hoặc trang thay thế đúng mục đích. Không chuyển hàng loạt URL không liên quan về trang chủ chỉ để tránh lỗi 404.

### Không redirect hostname độc lập

Nếu blog.example.com là website nội dung riêng, không chuyển toàn bộ sang www.example.com chỉ vì hostname chính của cửa hàng là www. Mỗi khu vực có thể có canonical riêng và vẫn dùng HTTPS.

## 10. Đồng bộ canonical, sitemap, hreflang và internal links

Redirect không phải tín hiệu duy nhất. Các thành phần SEO cần cùng thể hiện URL chuẩn:

| Thành phần | Quy tắc |
|---|---|
| HTTP redirect | Chuyển URL alias đến hostname chuẩn bằng redirect vĩnh viễn |
| Canonical | Trỏ đến URL HTTPS chuẩn |
| XML sitemap | Chỉ liệt kê URL HTTPS chuẩn |
| Internal links | Dùng URL HTTPS chuẩn, tránh link qua redirect |
| Hreflang | Dùng URL HTTPS của từng phiên bản ngôn ngữ/khu vực |
| Structured data | Các URL trong dữ liệu có cấu trúc dùng hostname chuẩn |
| Open Graph | og:url thống nhất với URL chuẩn |
| RSS/feed | Dùng URL HTTPS phù hợp |
| Robots.txt | Khai báo sitemap HTTPS và cho phép crawl URL cần index |

### Canonical tự tham chiếu

Nếu https://www.example.com/page là URL chuẩn, canonical nên trỏ đến chính URL đó:

~~~html
<link rel="canonical" href="https://www.example.com/page">
~~~

Không để trang HTTPS khai báo canonical HTTP. Không để internal links trỏ đến HTTPS apex trong khi sitemap và canonical chọn www. Tín hiệu không nhất quán có thể khiến công cụ tìm kiếm chọn một phiên bản khác với mong muốn.

### Sitemap

Sitemap nên chứa URL HTTPS chuẩn, trả về 200, có nội dung thực và được phép index. Loại URL HTTP, URL redirect, URL lỗi và bản trùng không cần thiết.

### Hreflang

Với website đa ngôn ngữ, mỗi URL trong hreflang cluster nên dùng hostname và giao thức chuẩn của phiên bản đó. Không trộn HTTP và HTTPS trong cùng nhóm alternate nếu website đã chuyển hoàn toàn sang HTTPS.

### Liên kết nội bộ

Sửa nguồn tạo liên kết để trỏ trực tiếp đến URL chuẩn. Không dựa vào redirect ở mọi click vì điều đó tạo thêm bước điều hướng và làm dữ liệu crawl khó kiểm tra hơn.

## 11. Mixed content và tài nguyên không an toàn

Mixed content xảy ra khi trang chính được tải qua HTTPS nhưng một số tài nguyên con vẫn được yêu cầu qua HTTP.

Ví dụ:

~~~html
<script src="http://cdn.example.com/app.js"></script>
<link rel="stylesheet" href="http://cdn.example.com/site.css">
<img src="http://cdn.example.com/banner.jpg" alt="Banner">
~~~

Các tài nguyên có thể gây mixed content gồm:

- JavaScript.
- CSS.
- Font.
- iframe.
- XHR/fetch/API.
- Ảnh, video và audio.

Trình duyệt có thể tự nâng cấp một số loại tài nguyên hoặc chặn các loại khác. Tài nguyên script và style không an toàn có thể ảnh hưởng trực tiếp đến khả năng render và tính toàn vẹn trang.

### Cách kiểm tra

- Mở Developer Tools và xem Console.
- Lọc Network theo scheme HTTP.
- Crawl website để tìm URL tài nguyên HTTP.
- Kiểm tra CSS có url(http://...) không.
- Kiểm tra nội dung CMS cũ, template, plugin và script bên thứ ba.
- Kiểm tra iframe, font và API bên ngoài.

### Cách khắc phục

- Thay URL tài nguyên bằng HTTPS.
- Dùng URL tương đối hoặc URL HTTPS chuẩn khi phù hợp.
- Cập nhật nội dung cũ trong CMS và database.
- Kiểm tra nhà cung cấp CDN có hỗ trợ HTTPS không.
- Loại bỏ tài nguyên bên thứ ba không còn được duy trì.
- Có thể dùng Content Security Policy upgrade-insecure-requests như một biện pháp hỗ trợ chuyển đổi, nhưng vẫn nên sửa URL nguồn.

Không nên cho rằng trang an toàn chỉ vì trình duyệt vẫn hiển thị hình ảnh. Một số tài nguyên có thể bị tự nâng cấp trong khi tài nguyên khác bị chặn.

## 12. HSTS và chuyển hướng HTTPS

HTTP Strict Transport Security (HSTS) là response header yêu cầu trình duyệt ghi nhớ rằng hostname chỉ nên được truy cập qua HTTPS trong một khoảng thời gian.

Ví dụ:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

Trình duyệt nhận header qua HTTPS và dùng chính sách này cho các lần truy cập sau. Khi người dùng nhập URL HTTP, trình duyệt có thể tự nâng cấp sang HTTPS mà không cần gửi request HTTP trước.

### Các chỉ thị thường gặp

| Chỉ thị | Ý nghĩa |
|---|---|
| max-age | Thời gian trình duyệt ghi nhớ chính sách, tính bằng giây |
| includeSubDomains | Áp dụng chính sách cho các subdomain |
| preload | Đề xuất đưa hostname vào danh sách preload theo điều kiện của chương trình |

Ví dụ:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

### Triển khai HSTS theo giai đoạn

1. Bảo đảm hostname chính hoạt động HTTPS ổn định.
2. Kiểm tra chứng chỉ và redirect trên mọi URL quan trọng.
3. Bắt đầu với max-age ngắn trong giai đoạn thử nghiệm.
4. Tăng max-age sau khi xác nhận không còn endpoint HTTP cần thiết.
5. Chỉ bật includeSubDomains khi tất cả subdomain cần dùng đều hỗ trợ HTTPS.
6. Chỉ xem xét preload sau khi hiểu điều kiện và tác động dài hạn.

### Cẩn trọng với includeSubDomains và preload

includeSubDomains áp dụng HSTS cho mọi subdomain thuộc hostname đó. Nếu còn một subdomain legacy chỉ hỗ trợ HTTP hoặc chứng chỉ không hợp lệ, người dùng có thể không truy cập được.

Preload yêu cầu max-age tối thiểu một năm và includeSubDomains theo điều kiện chương trình. Việc gỡ hostname khỏi preload không có hiệu lực tức thì trên mọi trình duyệt đã cập nhật danh sách. Vì vậy, không bật preload chỉ để hoàn thành checklist SEO.

HSTS là cơ chế bảo vệ trình duyệt; nó không thay thế redirect server-side cho crawler và không sửa được chứng chỉ sai hoặc hết hạn. Header HSTS chỉ có hiệu lực khi được gửi qua HTTPS.

## 13. Vòng đời chứng chỉ và tự động gia hạn

Chứng chỉ có thời hạn. Nếu không có quy trình gia hạn tự động, website có thể gặp lỗi trên diện rộng khi chứng chỉ hết hạn.

### Quy trình quản lý

1. Lập danh sách hostname và chứng chỉ đang sử dụng.
2. Ghi nhận CA, SAN, ngày hết hạn và hệ thống chịu trách nhiệm.
3. Tạo lịch gia hạn tự động qua ACME client hoặc nền tảng hosting.
4. Kiểm tra quyền truy cập DNS/HTTP challenge.
5. Cài chứng chỉ mới lên đúng CDN, load balancer và origin.
6. Reload hoặc deploy cấu hình cần thiết.
7. Kiểm tra lại chain, SAN và thời hạn trên từng hostname.
8. Ghi log kết quả và cảnh báo khi gia hạn thất bại.

### Ví dụ với Let's Encrypt

Chứng chỉ mặc định của Let's Encrypt có thời hạn 90 ngày. Tổ chức khuyến nghị gia hạn chứng chỉ 90 ngày mỗi 60 ngày. Hãy dùng ACME client để tự động hóa và kiểm tra tác vụ renew thực sự chạy, thay vì chỉ cài client rồi giả định mọi thứ đã tự động.

### HTTP-01 và DNS-01 challenge

| Challenge | Cách xác minh | Phù hợp khi |
|---|---|---|
| HTTP-01 | CA truy cập tệp challenge trên HTTP port 80 | Website có thể phục vụ challenge qua port 80 |
| DNS-01 | Tạo TXT record dưới _acme-challenge | Cần wildcard hoặc không thể dùng HTTP-01 |

HTTP-01 chỉ dùng port 80 và không cấp wildcard certificate. DNS-01 có thể cấp wildcard nhưng cần quản lý DNS TXT record; tự động hóa tốt nhất khi nhà cung cấp DNS có API.

Nếu website có nhiều máy chủ, challenge file phải truy cập được theo yêu cầu xác minh. Với CDN hoặc reverse proxy, cần bảo đảm đường dẫn /.well-known/acme-challenge/ không bị chặn hoặc chuyển đến sai nơi.

### CAA record

CAA record cho phép chủ domain quy định CA nào được phép cấp chứng chỉ. Nếu CAA chỉ cho phép một CA nhưng hệ thống ACME đang yêu cầu CA khác, việc cấp hoặc gia hạn có thể thất bại.

Khi gia hạn lỗi, kiểm tra CAA cùng với DNS, challenge và quyền API của nhà cung cấp DNS.

### Cảnh báo hết hạn

Thiết lập cảnh báo trước ngày hết hạn ở nhiều mốc, chẳng hạn 30, 14 và 7 ngày. Với chứng chỉ ngắn hạn, điều chỉnh mốc phù hợp. Cảnh báo cần bao gồm:

- Hostname bị ảnh hưởng.
- Ngày hết hạn.
- CA và chứng chỉ hiện tại.
- Tác vụ gia hạn gần nhất.
- Kết quả triển khai chứng chỉ mới.
- Người hoặc nhóm chịu trách nhiệm.

Không chỉ giám sát ngày hết hạn trong file cấu hình. Cần kiểm tra chứng chỉ đang được endpoint công khai phục vụ, vì file mới có thể đã được tạo nhưng CDN hoặc web server chưa reload.

## 14. Quy trình chuyển website từ HTTP sang HTTPS

Chuyển HTTPS là thay đổi ảnh hưởng đến nhiều URL và lớp hạ tầng. Nên thực hiện theo từng giai đoạn và có danh sách kiểm tra trước khi phát hành.

### Bước 1: Kiểm kê URL và hostname

- Thu thập hostname từ DNS, sitemap, Search Console, backlink, analytics và cấu hình ứng dụng.
- Xác định hostname nào là alias và hostname nào có nội dung riêng.
- Chọn hostname chuẩn cho từng khu vực.
- Lập mapping HTTP cũ sang HTTPS mới.

### Bước 2: Cấp chứng chỉ

- Cấp chứng chỉ cho tất cả hostname HTTPS cần phục vụ, kể cả alias chỉ dùng để redirect.
- Kiểm tra SAN, wildcard, chain, thời hạn và private key.
- Cài trên CDN, load balancer và origin theo kiến trúc.
- Kiểm tra SNI và mọi node.

### Bước 3: Kiểm tra HTTPS trước khi bật redirect diện rộng

- Mở trực tiếp URL HTTPS.
- Kiểm tra trang trả nội dung đúng và status phù hợp.
- Kiểm tra CSS, JS, ảnh, font và API không có mixed content.
- Kiểm tra canonical, robots, hreflang và structured data.
- Kiểm tra cả hostname apex, www và subdomain công khai.

### Bước 4: Bật redirect vĩnh viễn

- Redirect HTTP sang HTTPS.
- Redirect hostname alias sang hostname chuẩn.
- Giữ nguyên path và query string cần thiết.
- Dùng 301 hoặc 308 cho thay đổi vĩnh viễn.
- Tránh redirect chain và loop.
- Không redirect HTTPS ngược về HTTP.

### Bước 5: Cập nhật tín hiệu SEO

- Canonical trỏ đến HTTPS chuẩn.
- Sitemap chỉ chứa HTTPS chuẩn.
- Internal links dùng HTTPS chuẩn.
- Hreflang dùng HTTPS cho từng phiên bản.
- Structured data, Open Graph và feed dùng URL chuẩn.
- Cập nhật URL trong các hệ thống quản trị nội dung và chiến dịch.

### Bước 6: Kiểm tra robots và sitemap

Đảm bảo robots.txt không chặn phiên bản HTTPS cần crawl. Cập nhật sitemap và gửi lại trong Google Search Console. Không đưa URL redirect hoặc URL HTTP cũ vào sitemap như URL chuẩn.

### Bước 7: Theo dõi

Theo dõi:

- HTTPS report trong Search Console.
- Page Indexing report.
- URL Inspection cho các URL quan trọng.
- Crawl Stats và lỗi máy chủ.
- Chứng chỉ, thời hạn và lỗi handshake.
- Redirect, mixed content và canonical được chọn.
- Organic impressions, clicks và landing pages trong giai đoạn chuyển đổi.

Thay đổi canonical và trạng thái index có thể cần thời gian để được crawl lại. Không kết luận migration thất bại chỉ vì báo cáo chưa cập nhật ngay, nhưng phải sửa lỗi kỹ thuật đã xác minh.

## 15. Quy trình kiểm tra và công cụ chẩn đoán

### Kiểm tra bằng trình duyệt

Truy cập từng hostname qua HTTPS và mở thông tin chứng chỉ. Kiểm tra:

- Tên hostname được bảo vệ.
- CA phát hành.
- Thời hạn.
- Chuỗi chứng chỉ.
- Cảnh báo bảo mật.

Mở Developer Tools để kiểm tra mixed content và tài nguyên bị chặn.

### Kiểm tra bằng curl

Kiểm tra redirect:

~~~bash
curl -I -L http://example.com/page
curl -I -L https://example.com/page
curl -I -L https://www.example.com/page
~~~

Quan sát status code, Location, số lần redirect và URL cuối. Nếu curl báo lỗi certificate, không dùng tùy chọn bỏ qua xác thực để kết luận website hoạt động bình thường. Tùy chọn bỏ qua chứng chỉ chỉ có thể dùng trong môi trường kiểm tra có kiểm soát để chẩn đoán, không phải cách khắc phục.

### Kiểm tra bằng OpenSSL

Kết nối đến hostname cụ thể và gửi đúng SNI:

~~~bash
openssl s_client -connect www.example.com:443 -servername www.example.com -showcerts
~~~

Nếu đã lưu leaf certificate vào file, có thể đọc thông tin:

~~~bash
openssl x509 -in server.crt -noout -subject -issuer -dates -ext subjectAltName
~~~

Lệnh này giúp kiểm tra subject, issuer, thời hạn và SAN. Cần kiểm tra thêm chuỗi intermediate và xác thực trust chain.

### Công cụ kiểm tra trực tuyến

Có thể dùng:

- SSL Labs Server Test để đánh giá cấu hình TLS công khai.
- Mozilla HTTP Observatory để kiểm tra các header và cấu hình web.
- Công cụ DNS lookup để kiểm tra A, AAAA, CNAME và CAA.
- Google Search Console HTTPS report để xem URL HTTP/HTTPS và các lỗi Google phát hiện.

Không coi một công cụ là nguồn chân lý duy nhất. Kết quả có thể khác theo thời điểm, vị trí mạng, cache DNS và endpoint được kiểm tra.

## 16. HTTPS report trong Google Search Console

HTTPS report hiển thị số lượng URL HTTP và HTTPS được index cùng một số mẫu lỗi mà Google phát hiện. Báo cáo không phải danh sách đầy đủ mọi URL trên website; nó giúp đánh giá chất lượng triển khai HTTPS ở cấp website.

Báo cáo này hiện khả dụng cho Domain property và HTTPS URL-prefix property trong Search Console. Nếu property đang dùng không thuộc hai loại này, hãy kiểm tra URL qua URL Inspection và các báo cáo lập chỉ mục phù hợp.

### Những lỗi thường gặp

| Trạng thái | Ý nghĩa | Hướng kiểm tra |
|---|---|---|
| HTTP marked with canonical | Trang HTTP tự khai báo canonical về HTTP | Sửa canonical sang HTTPS nếu HTTPS là phiên bản chuẩn |
| HTTPS has invalid certificate | Chứng chỉ HTTPS không hợp lệ | Kiểm tra hostname, thời hạn, chain và endpoint |
| Sitemap points to HTTP | Sitemap chứa URL HTTP được Google ghi nhận là canonical | Cập nhật sitemap sang HTTPS |
| HTTPS has redirect | URL HTTPS chuyển hướng về HTTP | Sửa đích redirect sang HTTPS |
| HTTPS URL is roboted | URL HTTPS bị robots.txt chặn | Kiểm tra quy tắc robots |
| HTTPS not evaluated | Google chưa đánh giá được HTTPS hoặc có lỗi khác | Kiểm tra lỗi 4xx/5xx, chứng chỉ, crawl và canonical |

### Quy trình đọc báo cáo

1. Mở HTTPS report của property phù hợp.
2. Xem số lượng URL HTTP và HTTPS.
3. Mở từng nhóm lỗi và lấy mẫu URL bị ảnh hưởng.
4. Kiểm tra URL HTTP và URL HTTPS tương ứng.
5. Dùng URL Inspection để xem canonical, robots và HTML thực tế.
6. Sửa nguồn tạo lỗi, chẳng hạn template canonical, sitemap generator, redirect rule hoặc chứng chỉ.
7. Theo dõi báo cáo sau khi Google crawl lại.

Một số lỗi có thể chỉ là trạng thái tạm thời khi Google đã crawl HTTP nhưng chưa đến lượt crawl HTTPS. Tuy nhiên, nếu lỗi lặp lại hoặc ảnh hưởng nhiều URL, cần kiểm tra hạ tầng và tín hiệu SEO thay vì chỉ chờ.

## 17. Ma trận chẩn đoán HTTPS và hostname

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|---|
| Browser báo tên chứng chỉ không khớp | SAN thiếu hostname hoặc SNI trả nhầm cert | SAN và SNI theo từng host | Cấp/cài cert đúng, sửa virtual host |
| Chứng chỉ hết hạn | Gia hạn hoặc deploy thất bại | Not After trên endpoint công khai | Gia hạn, cài đặt và reload |
| Một số người dùng gặp lỗi, số khác không | DNS nhiều endpoint, IPv6 cũ hoặc CDN node sai | A/AAAA và cert từng endpoint | Đồng bộ DNS, cert và cấu hình node |
| HTTPS apex không chuyển sang www | Apex thiếu cert hoặc redirect rule sai | TLS handshake apex trước khi xem HTTP | Cấp cert apex rồi cấu hình redirect |
| Redirect loop giữa CDN và origin | Origin nhận HTTP và hiểu sai scheme | X-Forwarded-Proto và proxy trust | Cấu hình scheme/proxy chính xác |
| Google chọn HTTP canonical | Canonical, sitemap hoặc redirect còn HTTP; cert lỗi | HTTPS report, canonical và sitemap | Đồng bộ tín hiệu HTTPS |
| HTTPS trang tải thiếu CSS/JS | Mixed content hoặc tài nguyên bị chặn | Console và Network | Cập nhật URL tài nguyên HTTPS |
| Sitemap báo URL HTTP | CMS hoặc sitemap generator dùng base URL cũ | Nguồn sinh sitemap | Cập nhật base URL và regenerate |
| Hreflang trỏ đến HTTP | Cấu hình locale chưa cập nhật | HTML và sitemap alternate | Dùng URL HTTPS chuẩn |
| Một subdomain bị cảnh báo khi bật HSTS | Subdomain chưa có HTTPS hoặc cert không hợp lệ | Danh sách subdomain và HSTS policy | Triển khai HTTPS trước hoặc điều chỉnh phạm vi |
| Gia hạn ACME thất bại | CAA, DNS challenge, HTTP challenge hoặc port 80 | Log ACME và DNS | Sửa challenge/CAA và thử renew |
| Một số request dùng cert mặc định | SNI hoặc cấu hình load balancer sai | Kết nối với từng SNI | Sửa mapping hostname-certificate |

## 18. Ví dụ thực hành: chuẩn hóa www và non-www

### Hiện trạng

Một website có thể truy cập qua:

- http://example.com
- https://example.com
- http://www.example.com
- https://www.example.com

Website muốn chọn https://www.example.com làm hostname chuẩn, nhưng hiện tại:

- HTTP apex redirect đến HTTPS apex.
- HTTPS apex mới redirect tiếp sang HTTPS www.
- Sitemap còn URL HTTP.
- Canonical trên một số template vẫn dùng apex.
- Chứng chỉ chỉ bao phủ www.example.com, không có example.com.

### Vấn đề

Khi người dùng mở https://example.com, TLS handshake cần chứng chỉ hợp lệ cho example.com. Vì chứng chỉ chỉ có www.example.com, trình duyệt có thể báo lỗi trước khi nhận redirect. Chuỗi redirect trên HTTP cũng tạo thêm một bước không cần thiết.

### Cách xử lý

1. Cấp chứng chỉ có SAN example.com và www.example.com, hoặc cấu hình hai chứng chỉ đúng theo từng host.
2. Cài chứng chỉ trên tất cả endpoint phục vụ apex và www.
3. Cấu hình cả HTTP apex, HTTPS apex và HTTP www chuyển trực tiếp đến https://www.example.com với cùng path.
4. Giữ https://www.example.com trả nội dung 200.
5. Cập nhật canonical, sitemap, internal links và hreflang.
6. Kiểm tra certificate, redirect và Search Console sau khi deploy.

Kết quả mong muốn là mỗi biến thể alias có thể được truy cập an toàn và chuyển trực tiếp đến URL chuẩn.

## 19. Ví dụ thực hành: website có nhiều subdomain

Một doanh nghiệp có:

- www.example.com: website chính.
- blog.example.com: nội dung biên tập.
- shop.example.com: cửa hàng.
- support.example.com: tài liệu hỗ trợ.

Không nên redirect tất cả subdomain về www. Mỗi subdomain có mục đích và nội dung riêng.

### Cách quản trị

| Hostname | Vai trò | HTTPS/certificate | Canonical |
|---|---|---|---|
| www.example.com | Website chính | Cert bao phủ www | Canonical trong khu vực www |
| blog.example.com | Blog | Cert bao phủ blog | Canonical trong khu vực blog |
| shop.example.com | Cửa hàng | Cert bao phủ shop | Canonical trong khu vực shop |
| support.example.com | Hỗ trợ | Cert bao phủ support | Canonical trong khu vực support |

Các hostname alias cũ của từng khu vực mới được redirect về hostname chuẩn tương ứng. Hãy kiểm tra từng subdomain có DNS, chứng chỉ, redirect, sitemap và Search Console property phù hợp.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ cấp chứng chỉ cho www | HTTPS apex không thể handshake để redirect | Bao phủ cả hostname alias cần nhận HTTPS |
| Nghĩ wildcard bao phủ apex | *.example.com không bao phủ example.com | Thêm SAN cho apex |
| Nghĩ wildcard bao phủ mọi cấp subdomain | *.example.com không bao phủ a.b.example.com | Kiểm tra từng hostname |
| DNS alias về đúng IP là đủ | Chứng chỉ vẫn có thể không khớp URL host | Kiểm tra SAN và SNI |
| Không cài intermediate certificate | Một số client không xây được chain | Cài full chain đúng cách |
| Không tự động gia hạn | Chứng chỉ hết hạn và HTTPS ngừng hoạt động | Tự động hóa renew và cảnh báo |
| Bật HSTS includeSubDomains quá sớm | Subdomain legacy có thể không truy cập được | Kiểm kê và chuyển HTTPS trước |
| Dùng preload khi chưa sẵn sàng | Khó khôi phục truy cập HTTP trong trình duyệt đã preload | Chỉ bật sau khi kiểm thử toàn bộ domain |
| HTTPS redirect về HTTP | Google có thể chọn HTTP làm canonical | Chuyển hướng đến HTTPS cuối |
| Sitemap vẫn dùng HTTP | Tín hiệu canonical không nhất quán | Cập nhật sitemap generator |
| Canonical vẫn trỏ HTTP | Google nhận tín hiệu URL chuẩn sai | Sửa template và dữ liệu CMS |
| Chỉ sửa redirect mà bỏ internal links | Crawler vẫn phải đi qua redirect | Cập nhật link đến URL chuẩn |
| CDN dùng HTTPS nhưng origin qua HTTP không kiểm soát | Dữ liệu giữa edge và origin không được bảo vệ như kỳ vọng | Cấu hình TLS đến origin |
| Chỉ kiểm tra IPv4 | IPv6 có thể trỏ đến máy chủ cũ | Kiểm tra cả A và AAAA |
| Redirect mọi subdomain về trang chủ | Mất nội dung và ngữ cảnh của các khu vực riêng | Quản trị canonical theo từng dịch vụ |
| Coi HTTPS là bảo đảm xếp hạng | Kỳ vọng SEO sai | Xem HTTPS là nền tảng bảo mật và canonicalization |

## 21. Checklist kiểm tra HTTPS và hostname

### Hostname và DNS

- [ ] Đã lập danh sách hostname công khai và hostname alias.
- [ ] Đã xác định hostname chuẩn cho từng khu vực nội dung.
- [ ] A, AAAA và CNAME trỏ đến đúng hạ tầng.
- [ ] Không còn DNS record cũ dẫn đến endpoint sai.
- [ ] Đã kiểm tra DNS từ nhiều vị trí hoặc endpoint khi cần.

### Chứng chỉ TLS

- [ ] Mỗi hostname HTTPS có chứng chỉ hợp lệ.
- [ ] SAN bao phủ chính xác hostname được yêu cầu.
- [ ] Wildcard được hiểu đúng phạm vi một cấp.
- [ ] Certificate chain đầy đủ.
- [ ] Chứng chỉ chưa hết hạn và đã có lịch gia hạn.
- [ ] Private key được bảo vệ và khớp chứng chỉ.
- [ ] SNI trả đúng chứng chỉ cho từng hostname.
- [ ] CDN, load balancer, reverse proxy và origin được cấu hình đúng.

### TLS và HTTPS

- [ ] TLS 1.3 được ưu tiên.
- [ ] TLS 1.2 được hỗ trợ nếu cần tương thích.
- [ ] SSL, TLS 1.0 và TLS 1.1 đã bị tắt.
- [ ] HTTPS hoạt động trên mọi hostname cần phục vụ.
- [ ] Không có mixed content quan trọng.
- [ ] Không có lỗi certificate hoặc handshake theo endpoint.

### Redirect và canonical

- [ ] Đã chọn hostname chuẩn cho từng khu vực.
- [ ] HTTP redirect đến HTTPS bằng 301/308 phù hợp.
- [ ] Hostname alias HTTPS có cert hợp lệ trước khi redirect.
- [ ] Redirect giữ path và query cần thiết.
- [ ] Không có redirect loop hoặc chain không cần thiết.
- [ ] Không có HTTPS redirect về HTTP.
- [ ] Canonical trỏ đến HTTPS chuẩn.
- [ ] Internal links dùng URL chuẩn.
- [ ] Sitemap và hreflang dùng HTTPS.
- [ ] Structured data và Open Graph dùng URL chuẩn.

### HSTS và vòng đời

- [ ] HSTS chỉ được gửi qua HTTPS.
- [ ] max-age được triển khai theo giai đoạn.
- [ ] includeSubDomains chỉ bật khi tất cả subdomain phù hợp.
- [ ] Preload chỉ được cân nhắc sau khi hiểu điều kiện và tác động.
- [ ] Tự động gia hạn chứng chỉ đã được kiểm thử.
- [ ] Có cảnh báo trước hạn và kiểm tra chứng chỉ đang phục vụ.

### Theo dõi SEO

- [ ] HTTPS report không còn lỗi quan trọng.
- [ ] Page Indexing report không có nhóm lỗi HTTPS diện rộng.
- [ ] URL Inspection xác nhận URL HTTPS chuẩn có thể truy cập.
- [ ] Sitemap chỉ chứa URL HTTPS chuẩn.
- [ ] Đã theo dõi crawl, canonical và hiệu suất sau migration.

## 22. Tài liệu tham khảo và nguyên tắc cập nhật

Khi kiểm tra chứng chỉ và cấu hình HTTPS, cần đối chiếu tài liệu chính thức và cấu hình của nhà cung cấp hạ tầng:

- Google Search Central, How to specify a canonical URL: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
- Google Search Central, Redirects and Google Search: https://developers.google.com/search/docs/crawling-indexing/301-redirects
- Google Search Console Help, HTTPS report: https://support.google.com/webmasters/answer/11396518
- MDN, Transport Layer Security: https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Transport_Layer_Security
- MDN, Strict-Transport-Security header: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security
- OWASP, Transport Layer Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html
- Let's Encrypt, FAQ: https://letsencrypt.org/docs/faq/
- Let's Encrypt, Challenge Types: https://letsencrypt.org/docs/challenge-types/
- IETF RFC 9525, Service Identity in TLS: https://www.rfc-editor.org/rfc/rfc9525.html

Các nguyên tắc cần nhớ:

- HTTPS phải hoạt động ổn định trên mọi hostname có thể nhận yêu cầu HTTPS.
- Chứng chỉ phải bao phủ hostname thực tế, không chỉ IP hoặc hostname đích sau redirect.
- Wildcard chỉ bao phủ một cấp subdomain và không tự bao phủ domain gốc.
- TLS 1.3 nên được ưu tiên; TLS 1.2 có thể giữ để tương thích.
- Redirect, canonical, sitemap, hreflang và internal links phải thống nhất.
- Mixed content cần được xử lý ở cả HTML, CSS, JavaScript và tài nguyên bên ngoài.
- HSTS hỗ trợ trình duyệt dùng HTTPS, nhưng không thay thế chứng chỉ hợp lệ hoặc redirect server-side.
- Gia hạn tự động và giám sát endpoint công khai là một phần của vận hành HTTPS.

## Kết luận

Kiểm tra HTTPS cho SEO cần bắt đầu từ danh sách hostname, sau đó xác minh DNS, chứng chỉ TLS, SAN, certificate chain, thời hạn, SNI và các endpoint thực tế. Mọi hostname nhận yêu cầu HTTPS, kể cả hostname chỉ dùng để redirect, cần trình bày chứng chỉ hợp lệ trước khi có thể gửi phản hồi HTTP.

Sau khi bảo đảm kết nối hoạt động, hãy chọn hostname chuẩn cho từng khu vực, cấu hình redirect vĩnh viễn trực tiếp, đồng bộ canonical, sitemap, hreflang và internal links, rồi xử lý mixed content. HSTS, tự động gia hạn và cảnh báo chứng chỉ giúp duy trì cấu hình ổn định. Khi các lớp này nhất quán, người dùng truy cập an toàn hơn và công cụ tìm kiếm có tín hiệu rõ ràng để nhận diện phiên bản HTTPS chuẩn của website.
