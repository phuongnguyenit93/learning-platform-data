# Theo dấu một lượt mở trang từ tên miền và DNS đến máy chủ và trình duyệt

Khi người dùng nhập một địa chỉ web, trình duyệt phải tìm ra máy chủ đang phục vụ tên miền, thiết lập kết nối, gửi yêu cầu HTTP, nhận nội dung rồi dựng trang để hiển thị. Một lượt truy cập tưởng như chỉ mất vài giây thực ra đi qua nhiều lớp: URL, DNS, mạng, TLS, CDN hoặc máy chủ gốc, ứng dụng web và bộ máy hiển thị của trình duyệt.

Hiểu chuỗi này giúp người làm SEO xác định trang đang gặp vấn đề ở đâu. Một URL không mở được có thể do DNS hoặc kết nối; một trang trả về lỗi có thể do máy chủ; một trang hiển thị bình thường với người dùng vẫn có thể khiến crawler không đọc được nội dung, bị chặn hoặc nhận chỉ thị không lập chỉ mục.

Sau bài học, bạn có thể:

- Mô tả đường đi cơ bản của một yêu cầu từ URL đến nội dung hiển thị.
- Giải thích vai trò của DNS, kết nối TCP hoặc QUIC, TLS, HTTP, CDN và máy chủ gốc.
- Đọc các mã trạng thái và header quan trọng đối với việc thu thập dữ liệu và lập chỉ mục.
- Phân biệt nội dung HTML máy chủ trả về với nội dung được JavaScript bổ sung khi trình duyệt render.
- Khoanh vùng một số lỗi kỹ thuật SEO bằng dấu hiệu quan sát được.

## Bức tranh tổng thể

Một lượt mở trang thông thường có thể được giản lược thành chuỗi sau. Trình duyệt có thể dùng cache hoặc service worker để rút ngắn một số bước; website có CDN, proxy hoặc nhiều máy chủ cũng có thể có thêm các chặng trung gian.

~~~mermaid
flowchart TD
    A[Người dùng nhập URL] --> B[Trình duyệt phân tích URL và kiểm tra cache]
    B --> C[DNS phân giải tên miền thành địa chỉ IP]
    C --> D[Thiết lập kết nối mạng và TLS]
    D --> E[Gửi yêu cầu HTTP]
    E --> F[CDN, WAF hoặc bộ cân bằng tải]
    F --> G[Máy chủ gốc và ứng dụng]
    G --> H[Trả phản hồi HTTP]
    H --> I[Trình duyệt phân tích HTML, CSS và JavaScript]
    I --> J[Tải tài nguyên và dựng trang]
~~~

Đây là mô hình để tư duy và chẩn đoán, không phải thứ tự bắt buộc giống hệt trên mọi trình duyệt hay mọi kiến trúc. Ví dụ, DNS có thể đã được cache; CDN có thể trả nội dung ngay mà không gọi máy chủ gốc; trình duyệt có thể tái sử dụng kết nối đã mở.

## 1. Trình duyệt phân tích URL

Xét URL ví dụ:

~~~text
https://www.example.com/huong-dan/seo?source=newsletter#phan-1
~~~

URL có các phần chính:

| Thành phần | Giá trị ví dụ | Vai trò |
|---|---|---|
| Giao thức | HTTPS | Xác định cách trao đổi dữ liệu có mã hóa TLS |
| Tên máy chủ | www.example.com | Tên miền cần được phân giải qua DNS |
| Cổng | Mặc định 443 với HTTPS | Cổng dịch vụ mà trình duyệt kết nối |
| Đường dẫn | /huong-dan/seo | Xác định tài nguyên hoặc tuyến nội dung |
| Query string | source=newsletter | Truyền tham số cho máy chủ hoặc ứng dụng |
| Fragment | phan-1 | Chỉ vị trí trong tài liệu ở phía trình duyệt; không được gửi trong yêu cầu HTTP thông thường |

Trước khi tạo một kết nối mới, trình duyệt có thể kiểm tra cache HTTP, service worker, chính sách HSTS và các kết nối sẵn có. Vì vậy, hai lần mở cùng một URL không nhất thiết tạo ra cùng một chuỗi truy vấn mạng.

Với SEO, cần chú ý rằng các URL có giao thức, tên máy chủ, đường dẫn hoặc tham số khác nhau có thể được hệ thống xem như những địa chỉ riêng. Website nên thống nhất phiên bản URL chính, chẳng hạn HTTPS và một biến thể tên máy chủ, rồi chuyển hướng các phiên bản phụ về địa chỉ chuẩn. Tham số theo dõi cũng cần được kiểm soát để tránh tạo ra quá nhiều URL gần như trùng lặp.

## 2. DNS tìm địa chỉ IP của tên miền

Con người thường nhớ tên miền, còn thiết bị mạng cần địa chỉ IP để định tuyến kết nối. DNS (Domain Name System) ánh xạ tên miền sang các bản ghi chứa thông tin cần thiết, phổ biến nhất là địa chỉ IPv4 hoặc IPv6.

Một quá trình phân giải thường diễn ra như sau:

1. Trình duyệt hoặc hệ điều hành kiểm tra cache DNS cục bộ.
2. Nếu chưa có kết quả phù hợp, thiết bị hỏi trình phân giải đệ quy (recursive resolver), thường do nhà mạng, doanh nghiệp hoặc dịch vụ DNS công cộng vận hành.
3. Nếu resolver chưa cache câu trả lời, nó có thể lần lượt hỏi máy chủ DNS gốc, máy chủ của tên miền cấp cao nhất như .com, rồi máy chủ DNS có thẩm quyền (authoritative nameserver) của tên miền.
4. Máy chủ có thẩm quyền trả về bản ghi phù hợp. Resolver cache kết quả theo TTL rồi trả địa chỉ cho thiết bị.

Sơ đồ trên mô tả đường phân giải phổ biến. Một số resolver dùng cache ở nhiều tầng, DNS-over-HTTPS hoặc DNS-over-TLS; các cơ chế này thay đổi cách gửi truy vấn nhưng không làm thay đổi mục tiêu phân giải tên miền.

### Những bản ghi DNS thường gặp

| Loại bản ghi | Chức năng | Liên hệ với website |
|---|---|---|
| A | Ánh xạ tên máy chủ sang địa chỉ IPv4 | Trình duyệt có thể kết nối tới máy chủ hoặc điểm CDN |
| AAAA | Ánh xạ tên máy chủ sang địa chỉ IPv6 | Cho phép truy cập qua IPv6 khi mạng hỗ trợ |
| CNAME | Tạo bí danh trỏ tới một tên máy chủ khác | Thường dùng để trỏ tên miền phụ tới hạ tầng CDN hoặc dịch vụ lưu trữ |
| NS | Chỉ định máy chủ DNS có thẩm quyền cho vùng tên | Cho biết nơi quản lý câu trả lời DNS của tên miền |
| TXT | Lưu dữ liệu dạng văn bản | Có thể dùng để xác minh quyền sở hữu hoặc cấu hình một số dịch vụ |

TTL (Time To Live) cho biết resolver có thể cache một bản ghi trong bao lâu. Khi đổi địa chỉ máy chủ hoặc chuyển CDN, TTL ảnh hưởng thời gian các resolver tiếp tục dùng câu trả lời cũ. Vì cache phân tán, thay đổi DNS không phải lúc nào cũng có hiệu lực đồng thời trên mọi mạng.

DNS chỉ giúp tìm đích mạng. Nó không quyết định trang có nội dung tốt hay có được lập chỉ mục hay không. Tuy nhiên, nếu DNS sai, thiếu bản ghi cần thiết hoặc phân giải không ổn định, cả người dùng lẫn crawler có thể không truy cập được website.

## 3. Thiết lập kết nối và bảo mật TLS

Sau khi có địa chỉ IP, trình duyệt cần thiết lập đường truyền tới máy chủ hoặc điểm CDN.

- Với HTTP/1.1 và HTTP/2 qua HTTPS, kết nối thường dùng TCP. Hai đầu thực hiện bắt tay TCP để thiết lập kết nối.
- Với HTTP/3, dữ liệu HTTP chạy trên QUIC, một giao thức truyền tải dựa trên UDP; QUIC tích hợp các bước bảo mật TLS 1.3 vào quá trình thiết lập kết nối.
- Với HTTPS, TLS xác thực danh tính máy chủ bằng chứng chỉ số và mã hóa dữ liệu trao đổi. Trình duyệt kiểm tra chứng chỉ có hợp lệ, còn hạn và phù hợp với tên miền đang truy cập hay không.

Trong quá trình thương lượng, hai bên có thể chọn phiên bản HTTP phù hợp, chẳng hạn HTTP/2 hoặc HTTP/3. HTTP/2 hỗ trợ nhiều luồng yêu cầu trên một kết nối TCP; HTTP/3 dùng QUIC để xử lý luồng và mất gói theo cách khác.

Lỗi chứng chỉ, cấu hình TLS không tương thích, cổng bị chặn hoặc kết nối bị timeout có thể khiến trang không tải được dù DNS đã phân giải đúng. Với SEO, đây là lỗi ở tầng truy cập: crawler cũng cần truy cập được endpoint và thiết lập kết nối an toàn trước khi đọc nội dung.

HTTPS giúp bảo vệ và xác thực kết nối, nhưng không chứng minh nội dung trang hữu ích, chính xác hay đủ điều kiện được lập chỉ mục.

## 4. Trình duyệt gửi yêu cầu HTTP

Khi kết nối sẵn sàng, trình duyệt gửi yêu cầu HTTP tới máy chủ hoặc lớp hạ tầng đứng trước máy chủ. Yêu cầu thường chứa:

- Phương thức, thường là GET khi tải một trang.
- Đường dẫn và query string.
- Header Host hoặc thông tin tương đương trong phiên bản HTTP đang dùng, để máy chủ biết tên máy chủ được yêu cầu.
- User-Agent mô tả phần mềm gửi yêu cầu.
- Accept và Accept-Language thể hiện loại nội dung hoặc ngôn ngữ mà client có thể nhận.
- Cookie nếu có cookie phù hợp với tên miền và chính sách gửi cookie.
- Accept-Encoding để thương lượng kiểu nén phản hồi.

Fragment của URL, ví dụ #phan-1, không được gửi trong yêu cầu HTTP thông thường. Máy chủ nhận đường dẫn và query string, sau đó quyết định trả nội dung, chuyển hướng hay báo lỗi.

Crawler cũng gửi yêu cầu HTTP. Yêu cầu của crawler có thể mang User-Agent nhận diện bot và có thể khác trình duyệt người dùng về cookie, ngôn ngữ, trạng thái đăng nhập hoặc cách thực thi JavaScript. Vì vậy, việc một trang mở được trong phiên đăng nhập của nhân viên không chứng minh crawler công khai cũng nhận được cùng nội dung.

## 5. CDN, WAF và bộ cân bằng tải xử lý yêu cầu

Nhiều website đặt một hoặc nhiều lớp trung gian trước máy chủ gốc (origin server):

- CDN (Content Delivery Network) lưu bản sao tài nguyên tại các điểm hiện diện gần người dùng để giảm độ trễ và tải cho máy chủ gốc.
- WAF (Web Application Firewall) kiểm tra yêu cầu và có thể chặn lưu lượng bị xem là đáng ngờ.
- Load balancer phân phối yêu cầu tới một hoặc nhiều máy chủ.
- Reverse proxy nhận yêu cầu thay cho máy chủ ứng dụng, rồi chuyển tiếp tới dịch vụ phù hợp.

Nếu CDN đã có bản sao còn hiệu lực, nó có thể trả nội dung trực tiếp. Nếu cache miss hoặc nội dung cần cập nhật, CDN chuyển yêu cầu về máy chủ gốc. Các lớp này có thể kết thúc TLS, áp dụng quy tắc cache, nén nội dung, giới hạn tốc độ hoặc lọc bot.

Các lớp trung gian tạo ra một số tình huống SEO cần kiểm tra:

- WAF hoặc quy tắc chống bot chặn crawler hợp lệ, trả 403 hoặc 429.
- CDN trả bản HTML cũ sau khi nội dung đã được cập nhật ở origin.
- Quy tắc cache phân biệt sai theo cookie, ngôn ngữ hoặc thiết bị, khiến các nhóm client nhận nội dung khác nhau.
- Một điểm CDN hoặc một vùng địa lý gặp lỗi trong khi các vùng khác vẫn hoạt động.
- Cấu hình chuyển tiếp làm mất header, sai giao thức gốc hoặc tạo redirect không mong muốn.

Không nên kết luận website hoạt động tốt chỉ vì một lần mở trang từ máy tính cá nhân. Cần kiểm tra phản hồi từ các mạng, thiết bị và tác nhân truy cập liên quan, đồng thời đối chiếu log CDN và máy chủ khi có dấu hiệu bất thường.

## 6. Máy chủ gốc và ứng dụng tạo phản hồi

Khi yêu cầu đến origin, web server hoặc reverse proxy tiếp nhận rồi chuyển tới tài nguyên tĩnh hay ứng dụng phù hợp.

- Với tài nguyên tĩnh như ảnh, CSS hoặc JavaScript, máy chủ có thể đọc file và trả trực tiếp.
- Với trang động, ứng dụng có thể kiểm tra phiên, lấy dữ liệu từ cache hoặc cơ sở dữ liệu, áp dụng quy tắc nghiệp vụ rồi tạo HTML.
- Với kiến trúc server-side rendering (SSR), máy chủ tạo sẵn HTML có nội dung trước khi gửi về trình duyệt.
- Với kiến trúc client-side rendering (CSR), máy chủ có thể trả một HTML khung cùng JavaScript; trình duyệt chạy JavaScript để lấy dữ liệu và tạo phần lớn nội dung sau đó.

Một trang có thể phụ thuộc vào nhiều dịch vụ phía sau như API, cơ sở dữ liệu, hệ thống tìm kiếm nội bộ hoặc dịch vụ cá nhân hóa. Nếu một dịch vụ bị lỗi, ứng dụng có thể trả trang lỗi, nội dung thiếu hoặc phản hồi chậm.

Đối với SEO, cần kiểm tra HTML mà máy chủ trả về và nội dung sau khi render. Nếu nội dung chính, tiêu đề, liên kết nội bộ hoặc dữ liệu có cấu trúc chỉ xuất hiện sau khi JavaScript chạy, khả năng xử lý sẽ phụ thuộc vào việc crawler có thể và có thực sự render trang đó hay không. Với nội dung quan trọng, SSR hoặc cách render có HTML hữu ích ngay từ phản hồi ban đầu thường giúp việc thu thập và kiểm tra dễ dự đoán hơn.

## 7. Máy chủ trả phản hồi HTTP

Phản hồi HTTP có mã trạng thái, header và có thể có phần thân (body). Mã trạng thái cho biết kết quả xử lý yêu cầu; header cung cấp metadata về nội dung, cache, chuyển hướng và chỉ thị crawler.

### Các mã trạng thái cần nhận biết

| Mã hoặc nhóm mã | Ý nghĩa | Điều cần xem xét trong SEO |
|---|---|---|
| 200 OK | Yêu cầu thành công | Kiểm tra body có đúng nội dung mong đợi không; 200 không đồng nghĩa trang chắc chắn được index |
| 301 hoặc 308 | Chuyển hướng vĩnh viễn | Dùng khi URL đã chuyển hẳn; trỏ thẳng tới đích cuối và cập nhật liên kết nội bộ |
| 302 hoặc 307 | Chuyển hướng tạm thời | Dùng khi thay đổi chỉ tạm thời; kiểm tra xem có bị dùng nhầm cho thay đổi lâu dài không |
| 304 Not Modified | Tài nguyên không đổi so với bản cache được xác thực | Đây là phản hồi phục vụ cache, không phải trang lỗi |
| 403 Forbidden | Máy chủ từ chối yêu cầu | Kiểm tra quyền truy cập, WAF và quy tắc chặn bot |
| 404 Not Found | Không tìm thấy tài nguyên | Kiểm tra URL, liên kết nội bộ và trang đã bị xóa hay chưa |
| 410 Gone | Tài nguyên đã bị gỡ bỏ có chủ đích | Phù hợp khi nội dung thực sự không còn và không có trang thay thế tương đương |
| 429 Too Many Requests | Yêu cầu vượt giới hạn | Kiểm tra rate limit để tránh chặn crawler ngoài ý muốn |
| 5xx | Lỗi phía máy chủ | Kiểm tra log ứng dụng, máy chủ, CDN và các dịch vụ phụ thuộc |

Chuyển hướng nhiều tầng làm tăng số lần yêu cầu và khiến việc theo dấu đích cuối khó hơn. Hãy ưu tiên một chuyển hướng trực tiếp tới URL chuẩn; tránh vòng lặp chuyển hướng.

### Header có ảnh hưởng tới trình duyệt và crawler

| Header hoặc chỉ thị | Tác dụng |
|---|---|
| Content-Type | Cho biết kiểu nội dung, ví dụ text/html hoặc application/pdf |
| Cache-Control | Hướng dẫn cache lưu và tái sử dụng phản hồi |
| Content-Encoding | Cho biết nội dung được nén theo cách nào |
| Location | Chỉ định URL đích trong phản hồi chuyển hướng |
| X-Robots-Tag | Truyền chỉ thị lập chỉ mục ở cấp HTTP; có thể áp dụng cả cho tài nguyên không phải HTML |
| Link với quan hệ canonical | Có thể khai báo URL chuẩn qua HTTP header, thường hữu ích với một số tài nguyên như PDF |

Với trang HTML, chỉ thị meta robots trong tài liệu cũng có thể yêu cầu crawler không lập chỉ mục. Thẻ canonical trong HTML hoặc header Link giúp đề xuất URL chuẩn khi có nhiều URL chứa nội dung giống hoặc gần giống nhau. Canonical là tín hiệu để công cụ tìm kiếm xem xét, không phải cam kết tuyệt đối rằng URL được chọn sẽ luôn là URL được khai báo.

Một quy tắc quan trọng: crawler phải truy cập được trang mới đọc được chỉ thị noindex trong phản hồi hoặc HTML. Nếu robots.txt chặn crawler tải URL, crawler không thể đọc meta robots trong trang đó. Vì vậy, không dùng robots.txt như một cách thay thế cho noindex khi mục tiêu là yêu cầu loại URL khỏi chỉ mục.

## 8. Trình duyệt phân tích và dựng trang

Sau khi nhận HTML, trình duyệt phân tích tài liệu để tạo DOM (Document Object Model). Khi phát hiện CSS, trình duyệt tải và phân tích stylesheet để tạo CSSOM (CSS Object Model). DOM và CSSOM được kết hợp để xác định kiểu hiển thị; trình duyệt tính toán bố cục, vẽ các phần tử và ghép các lớp thành hình ảnh cuối cùng trên màn hình.

JavaScript có thể thay đổi DOM, gọi API, tải thêm dữ liệu, thêm liên kết hoặc cập nhật nội dung. Ảnh, font, CSS, JavaScript và các tài nguyên nhúng thường tạo ra những yêu cầu HTTP riêng. Một trang có thể tải HTML thành công nhưng vẫn hiển thị thiếu nếu một tài nguyên quan trọng bị chặn, lỗi hoặc tải quá chậm.

Với SEO, cần phân biệt ba trạng thái:

1. **HTML phản hồi ban đầu:** nội dung máy chủ gửi về trước khi JavaScript phía client chạy.
2. **DOM sau khi render:** cấu trúc trình duyệt có được sau khi phân tích HTML và thực thi các script cần thiết.
3. **Nội dung người dùng nhìn thấy:** kết quả hiển thị sau CSS, bố cục, ảnh và các tương tác liên quan.

Ba trạng thái này có thể khác nhau. Ví dụ, HTML ban đầu chỉ có một vùng chứa rỗng; JavaScript gọi API rồi chèn mô tả sản phẩm và liên kết vào DOM. Người dùng có thể nhìn thấy nội dung sau vài giây, nhưng crawler hoặc công cụ kiểm tra chỉ đọc HTML ban đầu sẽ không thấy phần đó.

Các thực hành giúp nội dung dễ được xử lý:

- Đưa nội dung chính, tiêu đề và các liên kết quan trọng vào HTML ban đầu khi có thể.
- Dùng liên kết HTML có thuộc tính href tới URL đích; không chỉ dựa vào sự kiện JavaScript trên một phần tử không có đích liên kết rõ ràng.
- Đảm bảo tài nguyên JavaScript và CSS cần cho việc render không bị chặn ngoài ý muốn.
- Kiểm tra cả HTML phản hồi và DOM sau render, đặc biệt với website dùng CSR hoặc tải nội dung theo cuộn.
- Giữ nội dung mà người dùng và crawler nhận được nhất quán; tránh phân phối nội dung khác nhau chỉ nhằm thao túng kết quả tìm kiếm.

Các công cụ tìm kiếm có thể có bước render JavaScript sau khi thu thập HTML, nhưng thời điểm và khả năng xử lý phụ thuộc từng crawler và từng loại tài nguyên. Không nên giả định mọi bot đều chạy JavaScript giống trình duyệt đầy đủ.

## 9. Liên hệ toàn bộ chuỗi với hoạt động crawl và index

Crawler phải đi qua các lớp truy cập tương tự để lấy trang: phân giải tên miền, kết nối tới máy chủ, gửi yêu cầu, nhận phản hồi và xử lý nội dung. Sau đó, hệ thống tìm kiếm mới có thể đánh giá các tín hiệu như nội dung, liên kết, canonical và chỉ thị lập chỉ mục.

Có thể chia kiểm tra SEO kỹ thuật thành hai câu hỏi:

- **Crawlability – khả năng thu thập dữ liệu:** crawler có tìm thấy URL và tải được phản hồi hay không? DNS, TLS, máy chủ, robots.txt, WAF, mã trạng thái và liên kết nội bộ đều có thể ảnh hưởng.
- **Indexability – khả năng được lập chỉ mục:** sau khi tải và xử lý, URL có đủ điều kiện để được xem xét đưa vào chỉ mục hay không? Nội dung, chất lượng, canonical, meta robots, X-Robots-Tag và các tín hiệu trùng lặp có liên quan.

Một trang trả về 200 vẫn có thể không được index vì có noindex, canonical trỏ sang URL khác, nội dung không đủ giá trị hoặc công cụ tìm kiếm chọn URL khác. Ngược lại, một URL bị chặn crawl không nhất thiết biến mất ngay khỏi chỉ mục nếu công cụ tìm kiếm vẫn biết URL đó từ nguồn khác; khi bị chặn, crawler có thể không đọc được nội dung để xác định chính xác trang.

Sitemap XML giúp công cụ tìm kiếm phát hiện URL, nhưng không đảm bảo URL sẽ được crawl hoặc index. Liên kết nội bộ rõ ràng, URL chuẩn nhất quán, phản hồi máy chủ ổn định và nội dung hữu ích vẫn rất quan trọng.

## 10. Ví dụ lần theo một URL khi chẩn đoán

Giả sử trang hướng dẫn tại:

~~~text
https://www.example.com/huong-dan/seo
~~~

Người dùng báo rằng trang mở chậm, còn báo cáo tìm kiếm cho thấy URL ít được thu thập. Có thể lần theo các lớp theo thứ tự:

1. **URL và chuyển hướng:** kiểm tra HTTP hay HTTPS, tên máy chủ có thống nhất không, URL có bị chuyển qua nhiều đích không.
2. **DNS:** xác minh tên miền có bản ghi A hoặc AAAA phù hợp; kiểm tra CNAME nếu tên miền dùng CDN; xem có mạng nào phân giải thất bại không.
3. **Kết nối và TLS:** kiểm tra chứng chỉ, thời gian thiết lập kết nối, lỗi timeout và khả năng truy cập từ mạng bên ngoài.
4. **CDN và WAF:** xem log có chặn User-Agent của crawler, trả 403/429 hoặc trả cache cũ không.
5. **Phản hồi origin:** kiểm tra mã trạng thái, thời gian phản hồi, log ứng dụng và các lỗi 5xx.
6. **Nội dung phản hồi:** kiểm tra HTML có nội dung chính, title, canonical và chỉ thị robots đúng không.
7. **Render:** so sánh HTML ban đầu với DOM sau render; kiểm tra lỗi JavaScript và API có làm mất nội dung hoặc liên kết không.
8. **Tín hiệu index:** kiểm tra robots.txt, meta robots, X-Robots-Tag, canonical, sitemap và liên kết nội bộ.

Không nên thay đổi DNS chỉ vì trang tải chậm, cũng không nên sửa nội dung khi nguyên nhân thực tế là WAF đang chặn crawler. Xác định lớp lỗi trước giúp tránh thay đổi sai khu vực.

### Một số lệnh kiểm tra cơ bản

Có thể dùng các lệnh sau trong môi trường có công cụ tương ứng:

~~~bash
# Xem địa chỉ IPv4 và IPv6 được phân giải
dig +short www.example.com A
dig +short www.example.com AAAA

# Xem header và chuỗi chuyển hướng của URL
curl -I -L https://www.example.com/huong-dan/seo
~~~

Trên Windows, nslookup là lựa chọn sẵn có phổ biến để kiểm tra DNS:

~~~powershell
nslookup www.example.com
~~~

Kết quả từ một máy hoặc một mạng chỉ phản ánh lần kiểm tra đó. Khi điều tra sự cố diện rộng, hãy đối chiếu nhiều mạng, log CDN/origin, báo cáo thu thập dữ liệu trong công cụ quản trị tìm kiếm và thời điểm xảy ra lỗi.

## Bảng chẩn đoán nhanh

| Dấu hiệu | Lớp nên kiểm tra trước | Bằng chứng cần tìm |
|---|---|---|
| Không phân giải được tên miền | DNS | Bản ghi A/AAAA/CNAME, NS, TTL và kết quả từ resolver khác |
| DNS đúng nhưng không kết nối được | Mạng hoặc TLS | Timeout, cổng, chứng chỉ và log kết nối |
| Người dùng mở được nhưng crawler nhận 403/429 | WAF hoặc rate limit | Log theo User-Agent, IP, quy tắc bảo mật và giới hạn tốc độ |
| Trang trả 5xx hoặc tải chập chờn | CDN, origin hoặc ứng dụng | Mã lỗi theo thời điểm, log máy chủ và dịch vụ phụ thuộc |
| URL trả 200 nhưng không có nội dung chính trong HTML | Render hoặc ứng dụng | HTML phản hồi, DOM sau render, lỗi JavaScript và API |
| Trang hiển thị đúng nhưng không được index | Tín hiệu index và chất lượng | robots.txt, noindex, canonical, trùng lặp, liên kết và nội dung |
| URL cũ vẫn xuất hiện sau khi đổi địa chỉ | Chuyển hướng và canonical | Redirect, canonical, sitemap và liên kết nội bộ |

## Checklist khi kiểm tra một trang quan trọng

- [ ] Tên miền phân giải ổn định qua DNS và hỗ trợ đúng các địa chỉ IPv4/IPv6 đang công bố.
- [ ] HTTPS có chứng chỉ hợp lệ và kết nối không gặp lỗi.
- [ ] Các biến thể URL được chuyển hướng nhất quán về phiên bản chuẩn.
- [ ] URL trả mã trạng thái phù hợp; trang còn tồn tại không trả 404 hoặc 5xx ngoài ý muốn.
- [ ] CDN và WAF không chặn crawler hợp lệ hoặc phân phối phiên bản nội dung sai.
- [ ] HTML ban đầu có nội dung chính và các tín hiệu SEO cần thiết.
- [ ] Meta robots, X-Robots-Tag và canonical không mâu thuẫn với mục tiêu lập chỉ mục.
- [ ] Liên kết nội bộ dùng URL đích rõ ràng và sitemap chỉ chứa URL chuẩn có thể truy cập.
- [ ] Nội dung sau render vẫn đầy đủ; CSS, JavaScript và API thiết yếu tải thành công.
- [ ] Khi có sự cố, đã đối chiếu thời điểm, log máy chủ/CDN và dữ liệu crawl thay vì chỉ dựa vào một lần mở trang.

## Ghi nhớ

Một lượt mở trang là chuỗi phối hợp giữa trình duyệt, DNS, hạ tầng mạng, TLS, HTTP, CDN, máy chủ và ứng dụng. Mỗi lớp có thể tạo ra lỗi riêng và để lại dấu hiệu khác nhau. Đối với SEO, cần lần theo toàn bộ đường đi của crawler: tìm được URL, truy cập được máy chủ, nhận đúng phản hồi, đọc được nội dung và không gặp chỉ thị kỹ thuật ngăn lập chỉ mục. Khi chẩn đoán theo từng lớp, bạn sẽ xác định được nguyên nhân cụ thể trước khi quyết định sửa DNS, hạ tầng, phản hồi HTTP hay nội dung trang.
