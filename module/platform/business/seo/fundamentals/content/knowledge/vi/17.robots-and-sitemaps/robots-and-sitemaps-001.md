## Đọc và kiểm tra cú pháp robots.txt theo công cụ tìm kiếm mục tiêu

Robots.txt là tệp văn bản đặt ở thư mục gốc của một website để hướng dẫn crawler những đường dẫn nào được phép hoặc không được phép thu thập dữ liệu. Trong SEO, tệp này thường được dùng để quản lý crawl trên các khu vực như trang quản trị, kết quả tìm kiếm nội bộ, bộ lọc có nhiều tham số hoặc môi trường thử nghiệm. Một cấu hình sai có thể khiến crawler không truy cập được trang quan trọng, không tải được tài nguyên cần để hiển thị trang hoặc tiếp tục thu thập những URL không có giá trị.

Robots.txt cần được đọc theo đúng cú pháp và theo hành vi của crawler mục tiêu. Các công cụ tìm kiếm có thể hỗ trợ một số quy tắc khác nhau; một directive được crawler này hiểu không có nghĩa crawler khác cũng hiểu. Vì vậy, không nên sao chép một tệp robots.txt mẫu mà chưa xác định phạm vi host, user-agent, đường dẫn và mục tiêu crawl.

Bài học này hướng dẫn cách xác định vị trí và phạm vi của robots.txt, đọc các nhóm User-agent, Allow và Disallow, hiểu quy tắc khớp đường dẫn, dùng wildcard và Sitemap, phân biệt robots.txt với noindex và bảo mật, đồng thời kiểm thử theo công cụ tìm kiếm mục tiêu. Trọng tâm là tạo cấu hình có thể giải thích, kiểm tra và duy trì an toàn khi website thay đổi.

## 1. Robots.txt làm gì và không làm gì?

Robots.txt là một phần của Robots Exclusion Protocol (REP). Tệp này đưa ra chỉ dẫn cho crawler về những URL hoặc mẫu đường dẫn mà crawler được yêu cầu không truy cập. Nó hỗ trợ quản lý hoạt động thu thập dữ liệu, nhưng không phải cơ chế phân quyền truy cập.

Robots.txt có thể giúp:

- Hạn chế crawler truy cập khu vực không cần thu thập như trang quản trị hoặc kết quả tìm kiếm nội bộ.
- Giảm crawl vào các biến thể URL do bộ lọc, sắp xếp hoặc tham số tạo ra khi những URL đó không cần được crawl.
- Tránh crawler tải những tài nguyên không cần thiết, nếu việc chặn không ảnh hưởng đến khả năng kết xuất trang.
- Công bố vị trí sitemap để crawler dễ khám phá danh sách URL chuẩn.
- Tạo quy tắc riêng cho từng crawler khi có nhu cầu và tài liệu hỗ trợ rõ ràng.

Robots.txt không:

- Bảo vệ dữ liệu riêng tư, tài khoản, tệp nội bộ hoặc khu vực cần xác thực.
- Bảo đảm URL bị chặn sẽ biến mất khỏi chỉ mục.
- Thay thế thẻ meta robots hoặc HTTP X-Robots-Tag.
- Thay thế canonical, chuyển hướng hoặc thiết kế URL.
- Bảo đảm mọi bot trên Internet đều tuân thủ quy tắc.
- Bảo đảm crawler sẽ thu thập hoặc lập chỉ mục URL được cho phép.

Điểm quan trọng nhất: **Disallow điều khiển crawl, không phải chỉ thị noindex**. Một URL bị chặn vẫn có thể được biết đến qua liên kết bên ngoài hoặc tín hiệu khác và có thể xuất hiện trong kết quả tìm kiếm mà không có nội dung được thu thập đầy đủ. Nếu cần yêu cầu công cụ tìm kiếm không lập chỉ mục một trang, crawler phải có khả năng truy cập trang để đọc chỉ thị noindex hoặc phản hồi HTTP phù hợp.

## 2. Xác định đúng vị trí và phạm vi của robots.txt

### 2.1. Tệp nằm ở thư mục gốc của origin

Robots.txt phải được đặt ở đường dẫn gốc của host, với tên tệp viết thường là robots.txt. Ví dụ:

    https://www.example.com/robots.txt

Đặt tệp tại /seo/robots.txt hoặc /assets/robots.txt không tạo ra tệp quy tắc chung cho toàn website. Crawler tìm robots.txt ở vị trí gốc tương ứng với origin mà nó truy cập.

### 2.2. Mỗi giao thức, host và cổng có phạm vi riêng

Các địa chỉ sau có thể cần tệp robots.txt riêng:

    https://www.example.com/robots.txt
    http://www.example.com/robots.txt
    https://example.com/robots.txt
    https://shop.example.com/robots.txt
    https://www.example.com:8443/robots.txt

Không nên giả định robots.txt trên www.example.com tự động áp dụng cho example.com hoặc shop.example.com. Khi website dùng nhiều subdomain, cần lập danh sách từng origin và xác định crawler có thể truy cập origin nào.

### 2.3. Kiểm tra chuyển hướng và phản hồi HTTP

Truy cập trực tiếp URL robots.txt của từng origin và kiểm tra:

- Tệp có trả về phản hồi thành công hay không.
- Có chuyển hướng không, và đích chuyển hướng có đúng origin hay không.
- Nội dung trả về có phải văn bản robots.txt thay vì trang HTML lỗi hoặc trang đăng nhập không.
- Content-Type và encoding có phù hợp không.
- Tệp có bị CDN, cache hoặc ứng dụng ghi đè theo môi trường không.

Không chỉ kiểm tra file trong repository hoặc cấu hình máy chủ. Điều crawler đọc là phản hồi thực tế trên Internet sau khi qua CDN, reverse proxy, cache và ứng dụng.

## 3. Cấu trúc cơ bản của một tệp robots.txt

Robots.txt là văn bản thuần. Mỗi dòng thường có dạng một trường, dấu hai chấm và giá trị. Dòng bắt đầu bằng dấu thăng (#) là chú thích. Ví dụ:

    User-agent: *
    Disallow: /admin/
    Disallow: /search/
    Allow: /search/help/
    Sitemap: https://www.example.com/sitemap.xml

Ý nghĩa:

- User-agent: xác định crawler hoặc nhóm crawler mà các quy tắc tiếp theo áp dụng.
- Disallow: chỉ ra đường dẫn hoặc mẫu đường dẫn crawler không nên truy cập.
- Allow: cho phép đường dẫn cụ thể hơn trong khu vực bị Disallow, nếu crawler mục tiêu hỗ trợ.
- Sitemap: khai báo vị trí sitemap; đây là chỉ thị mở rộng được các công cụ tìm kiếm lớn hỗ trợ.

Một tệp có thể có nhiều nhóm User-agent. Mỗi nhóm bắt đầu bằng một hoặc nhiều dòng User-agent, theo sau là các quy tắc dành cho nhóm đó. Các dòng trống giúp phân tách nhóm và chú thích có thể được đặt riêng hoặc cuối dòng.

Ví dụ tối giản:

    User-agent: *
    Disallow:

Disallow rỗng không chặn đường dẫn nào trong nhóm. Ngược lại:

    User-agent: *
    Disallow: /

đưa ra yêu cầu không thu thập toàn bộ đường dẫn thuộc phạm vi origin đó. Đây là cấu hình có rủi ro cao nếu vô tình được triển khai trên website production.

## 4. Đọc nhóm User-agent

### 4.1. User-agent là gì?

User-agent trong robots.txt là tên nhận diện crawler mà quy tắc hướng đến. Ví dụ:

    User-agent: Googlebot
    User-agent: Bingbot
    User-agent: *

Tên crawler phải khớp với token mà công cụ tìm kiếm công bố. Tên thương hiệu, tên trình duyệt hoặc chuỗi User-Agent đầy đủ trong log không nhất thiết là giá trị cần đặt trong robots.txt. Hãy tra tài liệu chính thức của crawler mục tiêu để xác định token phù hợp.

### 4.2. Nhóm dành cho mọi crawler

    User-agent: *
    Disallow: /private-preview/

Dấu sao ở User-agent đại diện cho các crawler không có nhóm cụ thể phù hợp hơn theo cách xử lý của crawler. Đây thường là nhóm mặc định khi website muốn áp dụng cùng quy tắc chung cho bot.

### 4.3. Nhóm dành cho crawler cụ thể

    User-agent: Googlebot
    Disallow: /internal-search/

    User-agent: Bingbot
    Disallow: /temporary-results/

Các nhóm cụ thể hữu ích khi chính sách crawl của website khác nhau theo công cụ tìm kiếm. Tuy nhiên, chỉ nên tạo khác biệt khi có lý do rõ ràng và đã kiểm thử. Nếu không cần phân biệt, một nhóm User-agent: * thường dễ đọc và ít sai sót hơn.

### 4.4. Nhiều User-agent trong cùng một nhóm

Có thể đặt nhiều dòng User-agent liên tiếp trước các quy tắc:

    User-agent: Googlebot
    User-agent: Bingbot
    Disallow: /internal-search/

Trong trường hợp này, nhóm quy tắc được gán cho cả hai crawler được liệt kê. Không chèn một directive giữa các dòng User-agent nếu ý định là để chúng cùng thuộc một nhóm.

### 4.5. Cách xử lý khi có nhiều nhóm khớp

Quy tắc chọn nhóm và kết hợp nhóm có thể được mô tả chi tiết trong tài liệu từng crawler. Theo cách triển khai phổ biến của Google, các nhóm cụ thể khớp với crawler có thể được kết hợp; nhóm wildcard được dùng khi không có nhóm cụ thể phù hợp. Không nên dựa vào phỏng đoán về việc một nhóm cụ thể luôn ghi đè hoặc luôn kế thừa nhóm wildcard cho mọi crawler.

Khi cần cấu hình khác biệt, hãy:

1. Đọc tài liệu robots.txt của crawler mục tiêu.
2. Xác định token user-agent chính xác.
3. Viết nhóm cụ thể và nhóm mặc định có chủ đích.
4. Kiểm thử URL đại diện cho từng nhóm.
5. Kiểm tra bằng crawler hoặc công cụ kiểm thử tương ứng, không chỉ đọc file bằng mắt.

## 5. Hiểu Disallow và Allow

### 5.1. Disallow chặn đường dẫn khớp quy tắc

Ví dụ:

    User-agent: *
    Disallow: /admin/

Quy tắc này yêu cầu crawler không truy cập các URL có đường dẫn bắt đầu bằng /admin/ trong phạm vi origin tương ứng. Nó không nhất thiết chặn /administrator/ vì chuỗi đường dẫn khác nhau.

### 5.2. Disallow không có dấu gạch chéo cuối

    User-agent: *
    Disallow: /search

Mẫu này có thể khớp với /search, /search/ và các đường dẫn bắt đầu bằng /search như /search-results, tùy quy tắc khớp của crawler. Nếu chỉ muốn chặn một thư mục, viết rõ dấu gạch chéo cuối:

    Disallow: /search/

Vẫn cần kiểm tra các URL thực tế để chắc rằng mẫu không chặn rộng hơn dự kiến.

### 5.3. Allow tạo ngoại lệ cho đường dẫn cụ thể

Một số khu vực có thể cần chặn phần lớn nội dung nhưng cho phép một nhánh hoặc tệp cụ thể:

    User-agent: *
    Disallow: /reports/
    Allow: /reports/public-summary/

Allow hữu ích khi một quy tắc Disallow rộng hơn bao phủ cả tài nguyên cần truy cập. Crawler phải hỗ trợ Allow để ngoại lệ này có hiệu lực.

### 5.4. Không có quy tắc khớp thường có nghĩa là được crawl

Nếu không có Disallow áp dụng cho URL, crawler thường được phép truy cập URL đó. Điều này không có nghĩa URL chắc chắn được index. Crawler vẫn có thể bỏ qua URL do chất lượng, trùng lặp, trạng thái máy chủ, hạn mức crawl hoặc các yếu tố khác.

## 6. Quy tắc khớp đường dẫn và độ cụ thể

### 6.1. Đường dẫn được so khớp từ đầu path

Giá trị trong Allow hoặc Disallow thường là mẫu bắt đầu từ đầu đường dẫn URL. Ví dụ:

    Disallow: /account/

Mẫu này nhắm đến các đường dẫn bắt đầu bằng /account/. Nó không phải lệnh chặn mọi URL có chữ account ở bất kỳ vị trí nào.

### 6.2. Chữ hoa và chữ thường

Đường dẫn URL có thể phân biệt chữ hoa và chữ thường. Vì vậy, /Private/ và /private/ không nên được mặc định coi là một mẫu giống nhau. Nếu website có nhiều biến thể path, cần kiểm tra cách máy chủ xử lý và kiểm thử cả hai phiên bản.

### 6.3. Quy tắc cụ thể hơn thường được ưu tiên

Khi nhiều quy tắc khớp với cùng một URL, các crawler triển khai REP thường chọn quy tắc khớp cụ thể hơn, tức mẫu khớp dài hơn. Nếu hai quy tắc có độ cụ thể tương đương nhưng một quy tắc Allow và một quy tắc Disallow, quy tắc Allow được ưu tiên theo cách xử lý của Google và khuyến nghị của REP.

Ví dụ:

    User-agent: *
    Disallow: /catalog/
    Allow: /catalog/help/

Trong cấu hình này, trang trong /catalog/help/ được mở ngoại lệ so với quy tắc chặn rộng /catalog/. Không nên viết các ngoại lệ chồng chéo phức tạp nếu có thể thiết kế mẫu rõ ràng hơn.

### 6.4. Không dựa vào thứ tự dòng để giải quyết xung đột

Không nên giả định quy tắc viết sau luôn thắng quy tắc viết trước. Hãy thiết kế mẫu sao cho độ cụ thể và kết quả mong muốn rõ ràng, sau đó kiểm tra bằng công cụ của crawler mục tiêu. Nếu một tệp có nhiều quy tắc chồng chéo khó giải thích, hãy đơn giản hóa trước khi triển khai.

## 7. Wildcard và ký hiệu kết thúc

### 7.1. Dấu sao

Dấu sao (*) trong giá trị Allow hoặc Disallow có thể đại diện cho chuỗi ký tự bất kỳ trong các crawler hỗ trợ cú pháp này.

Ví dụ:

    User-agent: *
    Disallow: /*?sort=

Mẫu này nhằm nhắm đến các URL có tham số sắp xếp theo cú pháp mà crawler hỗ trợ. Cần kiểm tra URL thực tế, vì thứ tự tham số, cách mã hóa và các biến thể URL có thể làm mẫu không khớp như mong đợi.

### 7.2. Dấu đô la

Dấu đô la ($) ở cuối mẫu biểu thị điểm kết thúc URL trong các crawler hỗ trợ. Ví dụ:

    User-agent: *
    Disallow: /*.pdf$

Mẫu này nhắm đến URL kết thúc bằng .pdf. Nếu URL có thêm thành phần phía sau, chẳng hạn query string, kết quả khớp có thể khác. Kiểm thử cả URL có và không có tham số.

### 7.3. Không lạm dụng mẫu quá rộng

Một wildcard đặt sai vị trí có thể chặn nhiều URL hơn dự kiến. Ví dụ:

    Disallow: /*filter

có thể khớp nhiều đường dẫn chứa chuỗi filter ở phần đầu path hoặc các phần tiếp theo theo quy tắc parser. Trước khi dùng, hãy viết ra một danh sách URL dự kiến bị chặn và URL phải được phép, rồi kiểm tra từng trường hợp.

### 7.4. Mã hóa URL

URL có thể chứa ký tự được mã hóa phần trăm, đặc biệt với tiếng Việt có dấu hoặc ký tự đặc biệt. Crawler có thể áp dụng quy tắc chuẩn hóa và so khớp theo cách được tài liệu hóa. Không tự giả định một chuỗi có dấu, chuỗi UTF-8 percent-encoded và dạng đã giải mã luôn được xử lý giống nhau.

Khi đường dẫn chứa Unicode hoặc ký tự đặc biệt:

- Dùng UTF-8 cho tệp robots.txt.
- Kiểm tra cách URL xuất hiện trong log và công cụ crawl.
- Thử cả dạng URL hiển thị và dạng percent-encoded khi phù hợp.
- Tránh tạo mẫu phức tạp nếu có thể giải quyết bằng cấu trúc URL đơn giản hơn.

## 8. Chỉ thị Sitemap trong robots.txt

Có thể khai báo sitemap trong robots.txt bằng một dòng Sitemap:

    Sitemap: https://www.example.com/sitemap.xml

Sitemap nên dùng URL tuyệt đối và trỏ đến sitemap hoặc sitemap index thực sự được phục vụ. Có thể khai báo nhiều sitemap nếu website có nhiều tệp:

    Sitemap: https://www.example.com/sitemap-products.xml
    Sitemap: https://www.example.com/sitemap-guides.xml
    Sitemap: https://www.example.com/sitemap-pages.xml

Sitemap giúp crawler khám phá URL mà website muốn giới thiệu. Nó không thay thế liên kết nội bộ, không ghi đè Disallow và không bảo đảm URL sẽ được crawl hoặc index. URL trong sitemap cần là URL chuẩn, trả về trạng thái phù hợp và đáp ứng chính sách lập chỉ mục của website.

Khi sitemap đặt ở origin khác, cần kiểm tra quy tắc và xác minh quyền sở hữu theo hướng dẫn của công cụ tìm kiếm mục tiêu. Không đưa URL staging, URL chuyển hướng, URL noindex hoặc URL lỗi vào sitemap như thể chúng là trang chuẩn cần index.

## 9. Các directive thường bị nhầm lẫn

Không phải mọi dòng trông giống một directive đều được mọi crawler hỗ trợ.

| Directive hoặc trường | Ý nghĩa | Lưu ý |
|---|---|---|
| User-agent | Chọn crawler hoặc nhóm crawler. | Dùng token đúng theo tài liệu của công cụ mục tiêu. |
| Disallow | Yêu cầu crawler không truy cập mẫu đường dẫn. | Không phải chỉ thị noindex. |
| Allow | Cho phép ngoại lệ trong khu vực bị chặn. | Kiểm tra crawler có hỗ trợ. |
| Sitemap | Khai báo vị trí sitemap. | Dùng URL tuyệt đối; có thể có nhiều dòng. |
| Crawl-delay | Đề xuất khoảng chờ giữa các yêu cầu. | Không thuộc phần lõi được mọi crawler hỗ trợ; Googlebot không hỗ trợ directive này. |
| Noindex | Yêu cầu không lập chỉ mục. | Không phải directive robots.txt được Google hỗ trợ; dùng meta robots hoặc X-Robots-Tag khi phù hợp. |
| Nofollow | Yêu cầu không theo liên kết. | Không dùng như directive robots.txt chuẩn; xử lý bằng thuộc tính liên kết hoặc cơ chế phù hợp. |
| Host | Khai báo host ưu tiên. | Không phải directive chuẩn được mọi công cụ tìm kiếm hỗ trợ; không dựa vào nếu tài liệu mục tiêu không xác nhận. |

Khi cần kiểm soát tốc độ crawl, hãy dùng cơ chế quản lý crawl được công cụ mục tiêu công bố, chẳng hạn thiết lập crawl rate trong công cụ quản trị nếu có. Không thêm Crawl-delay vào tệp rồi cho rằng mọi bot sẽ tuân thủ.

## 10. Khác biệt giữa các công cụ tìm kiếm

Robots Exclusion Protocol tạo nền tảng chung, nhưng crawler có thể có khác biệt trong token user-agent, quy tắc mở rộng, cách xử lý lỗi, cache và directive bổ sung. Hãy coi tài liệu chính thức của công cụ mục tiêu là nguồn quyết định khi triển khai.

| Cần xác minh | Google Search | Bing Search | Crawler khác |
|---|---|---|---|
| User-agent token | Dùng token Googlebot hoặc crawler Google tương ứng theo tài liệu. | Dùng token Bingbot hoặc crawler được tài liệu Bing nêu. | Tra token chính thức của từng bot. |
| Allow/Disallow | Hỗ trợ cú pháp REP và quy tắc khớp được Google mô tả. | Hỗ trợ các quy tắc robots cơ bản theo tài liệu Bing. | Mức hỗ trợ có thể khác. |
| Wildcard và ký hiệu kết thúc | Hỗ trợ * và $ theo tài liệu Google. | Kiểm tra cú pháp và ví dụ hiện hành của Bing. | Không giả định hỗ trợ. |
| Sitemap | Hỗ trợ dòng Sitemap. | Hỗ trợ khai báo sitemap theo tài liệu Bing. | Kiểm tra tài liệu crawler. |
| Crawl-delay | Googlebot không hỗ trợ directive này. | Chỉ dùng nếu tài liệu Bing hiện hành xác nhận cho crawler cụ thể. | Có crawler công bố hỗ trợ, có crawler bỏ qua. |
| Noindex trong robots.txt | Không hỗ trợ. | Không giả định; dùng cơ chế được Bing công bố. | Kiểm tra riêng. |
| Xử lý lỗi và cache | Theo tài liệu Google về robots.txt và trạng thái máy chủ. | Theo tài liệu Bing về robots.txt. | Phải xác minh riêng. |

Không nên viết một tệp dựa trên các giả định về “tất cả bot”. Nếu website chỉ tối ưu cho Google Search, hãy bắt đầu từ cú pháp và hành vi Google công bố. Nếu cần Bing hoặc crawler khác, kiểm tra riêng rồi mới thêm nhóm hoặc directive mở rộng.

### 10.1. Ưu tiên cú pháp tương thích rộng

Nếu không có yêu cầu riêng, cấu hình nên dùng các thành phần cơ bản:

- User-agent.
- Disallow.
- Allow khi cần ngoại lệ và crawler mục tiêu hỗ trợ.
- Sitemap.

Giữ tệp đơn giản giúp giảm nguy cơ một crawler hiểu khác crawler còn lại. Chỉ thêm directive đặc thù khi đã xác minh tài liệu và có nhu cầu thực tế.

### 10.2. Không suy luận từ một công cụ kiểm thử duy nhất

Một công cụ SEO crawler có thể mô phỏng Googlebot, Bingbot hoặc parser riêng. Kết quả của nó không nhất thiết đại diện cho mọi công cụ tìm kiếm. Ghi rõ user-agent và chế độ parser đã dùng khi lưu kết quả kiểm thử.

## 11. Robots.txt và noindex có vai trò khác nhau

Đây là một trong những nhầm lẫn dễ gây lỗi SEO nhất.

| Mục tiêu | Cơ chế thường phù hợp | Điều cần nhớ |
|---|---|---|
| Không muốn crawler truy cập một nhóm URL | Disallow trong robots.txt | Nội dung có thể không được crawl; URL vẫn có thể được biết đến hoặc xuất hiện trong chỉ mục. |
| Muốn trang được crawl nhưng không xuất hiện trong chỉ mục | Meta robots noindex hoặc X-Robots-Tag | Crawler cần truy cập để đọc chỉ thị. |
| Muốn hợp nhất tín hiệu giữa các URL tương tự | Canonical, khi phù hợp | Canonical là tín hiệu chọn URL đại diện, không phải lệnh chặn crawl. |
| Trang đã chuyển vĩnh viễn | Redirect phù hợp, thường là 301 hoặc 308 | Chuyển người dùng và crawler đến URL thay thế tương đương. |
| Trang không còn tồn tại | Trả 404 hoặc 410 khi phù hợp | Không chuyển hướng đại trà đến trang chủ. |
| Bảo vệ thông tin riêng tư | Xác thực, phân quyền và kiểm soát truy cập | Robots.txt công khai và không phải lớp bảo mật. |

Ví dụ, nếu muốn một trang tìm kiếm nội bộ không được index nhưng vẫn cần crawler đọc noindex, không nên chặn đường dẫn đó bằng robots.txt. Hãy để crawler truy cập và đặt chỉ thị noindex phù hợp, đồng thời kiểm soát việc tạo liên kết và URL tìm kiếm không cần thiết.

Nếu chặn trang trước khi crawler đọc noindex, crawler không thể thấy chỉ thị. Ngược lại, nếu trang bị chặn nhưng được liên kết từ website khác, công cụ tìm kiếm có thể vẫn biết URL mà không đọc được nội dung.

## 12. Không chặn tài nguyên cần để kết xuất trang

Trang web hiện đại có thể phụ thuộc vào JavaScript, CSS, hình ảnh và các tài nguyên khác để hiển thị nội dung. Nếu robots.txt chặn những tài nguyên cần thiết, crawler có thể không kết xuất hoặc hiểu trang như người dùng nhìn thấy.

Trước khi chặn một thư mục tài nguyên, kiểm tra:

- Tệp có ảnh hưởng đến bố cục hoặc nội dung hiển thị không?
- JavaScript có tải nội dung chính hoặc liên kết quan trọng không?
- CSS có làm thay đổi trạng thái hiển thị của nội dung không?
- Hình ảnh có phải nội dung chính hoặc bằng chứng sản phẩm không?
- Có thể loại bỏ request không cần thiết ở tầng ứng dụng thay vì chặn cả thư mục không?

Không nên chặn toàn bộ /assets/, /static/ hoặc /images/ chỉ vì các thư mục này chứa nhiều tệp. Hãy xác định từng loại tài nguyên và tác động đến render trước khi thay đổi.

## 13. Robots.txt không phải công cụ bảo mật

Robots.txt thường được công khai tại URL gốc và bất kỳ ai cũng có thể đọc. Đặt:

    Disallow: /private/

không làm cho /private/ trở nên riêng tư. Nó chỉ công bố rằng website không muốn crawler tuân thủ truy cập khu vực đó. Bot xấu hoặc người dùng vẫn có thể mở URL nếu máy chủ không yêu cầu xác thực.

Không liệt kê tên thư mục nhạy cảm trong robots.txt nếu việc công khai tên đó làm tăng khả năng bị dò tìm. Với dữ liệu riêng, hãy dùng:

- Xác thực người dùng.
- Phân quyền theo vai trò.
- Kiểm tra quyền ở phía máy chủ cho từng request.
- Không xuất bản tài liệu hoặc dữ liệu riêng vào thư mục công khai.
- Kiểm soát cache và quyền truy cập trên CDN.

Robots.txt không thay thế các biện pháp này.

## 14. Xử lý tham số, bộ lọc và kết quả tìm kiếm nội bộ

Website thương mại điện tử hoặc website có bộ lọc có thể tạo rất nhiều URL:

    /may-loc-khong-khi/?brand=a
    /may-loc-khong-khi/?brand=a&color=white
    /may-loc-khong-khi/?sort=price-asc
    /search/?q=may+loc

Không phải mọi URL tham số đều cần bị chặn. Một số trang lọc có nhu cầu tìm kiếm riêng và nội dung đủ hữu ích; một số chỉ là biến thể sắp xếp hoặc tổ hợp lọc vô hạn.

Trước khi viết Disallow:

1. Phân loại tham số: lọc, sắp xếp, phân trang, theo dõi, tìm kiếm nội bộ hoặc trạng thái ứng dụng.
2. Xác định tổ hợp nào cần crawl và có thể lập chỉ mục.
3. Kiểm tra URL chuẩn, nội dung trả về và liên kết nội bộ.
4. Xem xét canonical hoặc noindex khi phù hợp.
5. Chỉ chặn những mẫu không cần crawler truy cập sau khi hiểu tác động.

Ví dụ một quy tắc có thể chặn trang tìm kiếm nội bộ:

    User-agent: *
    Disallow: /search/

Nhưng trước khi áp dụng, kiểm tra liệu đường dẫn /search/ có được dùng cho trang tìm kiếm nội bộ duy nhất hay còn chứa một trang nội dung công khai quan trọng. Mẫu quá rộng có thể chặn nhầm.

Đối với tham số, cú pháp wildcard và cách crawler so khớp query có thể khác nhau. Không triển khai quy tắc phức tạp chỉ từ một ví dụ trên Internet; tạo bộ URL thử gồm trường hợp phải chặn và phải cho phép.

## 15. Đọc và kiểm tra một ví dụ robots.txt hoàn chỉnh

Xét cấu hình minh họa:

    User-agent: *
    Disallow: /admin/
    Disallow: /search/
    Disallow: /cart/
    Allow: /search/help/

    User-agent: Googlebot
    Disallow: /admin/
    Disallow: /search/
    Disallow: /cart/
    Allow: /search/help/
    Disallow: /preview/

    Sitemap: https://www.example.com/sitemap.xml

Cách đọc:

| Dòng hoặc nhóm | Ý nghĩa dự kiến | Cần kiểm tra |
|---|---|---|
| User-agent: * | Nhóm quy tắc mặc định. | Crawler nào áp dụng nhóm này theo cách chọn nhóm của nó? |
| Disallow: /admin/ | Không crawl khu vực admin. | Có trang công khai nào dùng chung prefix này không? |
| Disallow: /search/ | Không crawl kết quả tìm kiếm nội bộ. | Có trang tìm kiếm hoặc nội dung công khai nào bị chặn nhầm không? |
| Disallow: /cart/ | Không crawl giỏ hàng. | Có cần người dùng truy cập bình thường không? Robots không thay thế bảo vệ tài khoản. |
| Allow: /search/help/ | Mở ngoại lệ cho nhánh help. | Crawler mục tiêu có hỗ trợ Allow và quy tắc cụ thể hơn không? |
| User-agent: Googlebot | Nhóm riêng cho Googlebot. | Quy tắc chung được lặp lại trong nhóm này để áp dụng rõ ràng cho Googlebot theo cách chọn nhóm của Google. |
| Disallow: /preview/ | Chặn Googlebot khỏi khu vực preview. | Preview có cần xác thực thay vì chỉ robots không? |
| Sitemap: ... | Khai báo sitemap. | URL trả về sitemap hợp lệ, chứa URL chuẩn và không bị chặn? |

Lưu ý: ví dụ trên dùng để đọc cú pháp, không phải cấu hình có thể áp dụng nguyên trạng cho mọi website. Với cách chọn nhóm của Google, khi có nhóm cụ thể khớp Googlebot thì không nên mặc định nhóm wildcard sẽ được cộng thêm; các quy tắc chung cần được lặp lại trong nhóm cụ thể nếu muốn áp dụng cho crawler đó. Trước khi xuất bản, cần xác nhận các đường dẫn tồn tại và không có tài nguyên quan trọng dùng chung prefix.

## 16. Quy trình kiểm tra robots.txt theo công cụ tìm kiếm mục tiêu

### Bước 1 — Xác định mục tiêu crawl

Ghi rõ website muốn crawler làm gì:

- Cho phép crawl toàn bộ nội dung công khai?
- Hạn chế khu vực chức năng không có giá trị tìm kiếm?
- Kiểm soát biến thể tham số?
- Bảo đảm crawler có thể tải tài nguyên cần để render?
- Công bố sitemap?
- Có yêu cầu riêng cho Google, Bing hoặc crawler khác không?

Không bắt đầu bằng việc thêm Disallow ngẫu nhiên. Mỗi quy tắc phải gắn với mục tiêu và nhóm URL cụ thể.

### Bước 2 — Liệt kê origin và crawler

Tạo danh sách:

- Giao thức và host production.
- Các subdomain công khai.
- Crawler tìm kiếm cần hỗ trợ.
- Crawler khác có yêu cầu hợp lệ từ tổ chức.

Kiểm tra robots.txt riêng ở từng origin. Không dùng kết quả trên một host để kết luận cho tất cả subdomain.

### Bước 3 — Đọc tệp hiện tại

Kiểm tra từng nhóm User-agent, Disallow, Allow, Sitemap và directive mở rộng. Ghi lại:

- Nhóm nào áp dụng cho crawler nào.
- Những prefix bị chặn.
- Những ngoại lệ được mở.
- Các quy tắc chồng chéo.
- Directive không được crawler mục tiêu hỗ trợ.
- Đường dẫn có nguy cơ chặn nhầm.

### Bước 4 — Đối chiếu với danh sách URL thực tế

Chọn URL đại diện cho từng khu vực:

- Trang chủ và trang nội dung quan trọng.
- Trang trụ cột, bài hỗ trợ và trang chuyển đổi.
- Trang sản phẩm, danh mục và trang địa phương.
- Trang phân trang, lọc, sắp xếp và tìm kiếm.
- Tài nguyên CSS, JavaScript và hình ảnh.
- Trang quản trị, preview hoặc chức năng riêng.

Đánh dấu từng URL là cần crawl, không cần crawl hoặc cần xem xét thêm. Không suy luận chỉ từ tên thư mục.

### Bước 5 — Viết quy tắc tối thiểu và rõ ràng

Ưu tiên mẫu đơn giản, có phạm vi cụ thể. Dùng Allow để tạo ngoại lệ khi cần và crawler hỗ trợ. Tránh nhiều wildcard chồng chéo hoặc các quy tắc lặp lại mà không tăng độ rõ ràng.

### Bước 6 — Kiểm thử theo crawler mục tiêu

Dùng công cụ kiểm tra robots.txt hoặc URL inspection do công cụ tìm kiếm mục tiêu cung cấp nếu có. Kiểm tra thêm bằng crawler audit được cấu hình đúng user-agent. Ghi rõ:

- User-agent dùng để thử.
- URL được phép và URL bị chặn.
- Quy tắc nào tạo ra kết quả.
- Phiên bản tệp và thời điểm kiểm tra.

Một parser chỉ mô phỏng một crawler không thể xác nhận hành vi của tất cả crawler.

### Bước 7 — Kiểm tra phản hồi thực tế

Mở URL robots.txt trực tiếp hoặc dùng công cụ HTTP:

    curl -sS https://www.example.com/robots.txt

Kiểm tra nội dung trả về, mã HTTP, chuyển hướng, encoding và cache. Đối chiếu với file cấu hình đang triển khai để bảo đảm CDN hoặc ứng dụng không phục vụ một phiên bản khác.

### Bước 8 — Kiểm tra sau phát hành

Sau khi cập nhật:

- Xác nhận tệp được phục vụ ở đúng origin.
- Thử lại URL phải được crawl và URL phải bị chặn.
- Kiểm tra trang quan trọng không bị chặn ngoài ý muốn.
- Kiểm tra tài nguyên render.
- Kiểm tra sitemap và URL chuẩn.
- Theo dõi báo cáo crawl, index và lỗi trong công cụ quản trị.

## 17. Kiểm thử bằng bộ trường hợp cho phép và chặn

Trước khi phát hành, nên tạo bảng test case. Ví dụ:

| URL thử | Kết quả mong muốn | Lý do |
|---|---|---|
| / | Allow | Trang chủ công khai. |
| /huong-dan/ | Allow | Khu vực nội dung quan trọng. |
| /admin/ | Disallow | Khu vực quản trị không cần crawler. |
| /search/?q=may | Disallow hoặc xem xét theo chính sách | Kết quả tìm kiếm nội bộ. |
| /search/help/ | Allow | Trang trợ giúp công khai, nếu dùng ngoại lệ. |
| /san-pham/model-a/ | Allow | Trang sản phẩm cần được khám phá. |
| /assets/site.css | Allow | Tài nguyên có thể cần cho render. |
| /preview/draft-a/ | Disallow | Bản xem trước; vẫn cần xác thực nếu không công khai. |

Sau đó kiểm tra các trường hợp biên:

- Path có và không có dấu gạch chéo cuối.
- Path chữ hoa và chữ thường.
- URL có query string và không có query string.
- URL có ký tự Unicode hoặc percent-encoding.
- Tệp có phần mở rộng giống nhau nhưng nằm ở thư mục khác.
- URL thuộc subdomain hoặc giao thức khác.

Kết quả mong muốn phải được ghi trước khi chạy test. Nếu chỉ nhìn kết quả parser rồi mới quyết định nó có đúng không, nhóm có thể bỏ sót quy tắc chặn nhầm.

## 18. Xử lý lỗi robots.txt và cache

Crawler cần tải được robots.txt để biết quy tắc hiện hành. Các tình huống phản hồi có thể ảnh hưởng đến hành vi crawl:

| Tình huống | Rủi ro | Cách kiểm tra |
|---|---|---|
| Tệp trả về 200 với nội dung hợp lệ | Bình thường nếu đúng origin và nội dung đúng. | Đọc body và xác minh parser. |
| Tệp trả về 404 | Một số crawler coi như không có hạn chế; cần kiểm tra tài liệu mục tiêu. | Xác nhận tệp có bị thiếu hoặc sai đường dẫn không. |
| Tệp trả về 5xx hoặc lỗi mạng | Crawler có thể tạm dừng crawl hoặc xử lý thận trọng theo chính sách riêng. | Kiểm tra máy chủ, CDN, DNS, timeout và log. |
| Tệp trả về HTML lỗi hoặc trang đăng nhập | Crawler có thể không phân tích được quy tắc. | Kiểm tra body thực tế và middleware. |
| Cache phục vụ phiên bản cũ | Crawler có thể tiếp tục áp dụng quy tắc cũ trong một khoảng thời gian. | Kiểm tra header cache và purge theo quy trình. |
| Chuyển hướng sai origin | Quy tắc có thể không áp dụng như mong muốn. | Kiểm tra chuỗi redirect và đích cuối. |

Không giả định mọi công cụ tìm kiếm xử lý 4xx, 5xx, timeout và cache giống nhau. Khi có lỗi, hãy đối chiếu tài liệu chính thức của crawler mục tiêu. Trên thực tế, tệp robots.txt thường được cache; thay đổi có thể không có hiệu lực ngay với mọi crawler.

## 19. Những lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chặn toàn bộ site bằng Disallow: / | Crawler không thể truy cập nội dung công khai. | Kiểm tra môi trường và bỏ quy tắc chặn toàn site nếu không có chủ đích. |
| Chặn thư mục quá rộng | Trang sản phẩm, bài viết hoặc tài nguyên quan trọng bị chặn. | Dùng URL mẫu để xác định phạm vi chính xác. |
| Nhầm Disallow với noindex | URL có thể vẫn xuất hiện trong chỉ mục mà không có nội dung. | Cho phép crawl và dùng noindex khi mục tiêu là loại khỏi chỉ mục. |
| Chặn CSS hoặc JavaScript cần thiết | Crawler có thể không render trang đúng. | Kiểm tra tài nguyên trước khi chặn. |
| Dùng Crawl-delay cho Googlebot | Directive bị bỏ qua. | Dùng cơ chế crawl rate được Google hỗ trợ nếu cần. |
| Dùng Noindex trong robots.txt | Crawler mục tiêu có thể bỏ qua directive. | Dùng meta robots hoặc X-Robots-Tag. |
| Viết User-agent sai | Nhóm quy tắc không áp dụng cho crawler dự kiến. | Dùng token chính thức và kiểm thử. |
| Quên subdomain hoặc giao thức | Một số origin không có quy tắc như dự kiến. | Lập danh sách origin và kiểm tra từng robots.txt. |
| Dùng wildcard không kiểm thử | Chặn quá rộng hoặc không khớp URL cần chặn. | Tạo test case cho cả URL allow và disallow. |
| Đưa URL noindex hoặc redirect vào sitemap | Tín hiệu sitemap không nhất quán. | Chỉ liệt kê URL chuẩn cần được khám phá. |
| Coi robots.txt là bảo mật | Dữ liệu riêng vẫn có thể truy cập công khai. | Dùng xác thực và phân quyền phía máy chủ. |
| Không kiểm tra file sau triển khai | CDN hoặc máy chủ có thể phục vụ nội dung khác file dự kiến. | Kiểm tra phản hồi HTTP trực tiếp trên từng origin. |

## 20. Ví dụ triển khai cho các tình huống phổ biến

### 20.1. Website nội dung

Mục tiêu là cho phép crawl bài viết và trang chủ, hạn chế khu vực tìm kiếm nội bộ và quản trị:

    User-agent: *
    Disallow: /admin/
    Disallow: /search/
    Sitemap: https://www.example.com/sitemap.xml

Trước khi áp dụng, xác nhận /search/ không chứa nội dung công khai cần crawl và /admin/ không được dùng cho trang khác. Khu vực quản trị vẫn phải có xác thực.

### 20.2. Website thương mại điện tử

Website có thể muốn hạn chế một số biến thể lọc và sắp xếp, nhưng vẫn cho phép trang danh mục và sản phẩm chuẩn:

    User-agent: *
    Disallow: /cart/
    Disallow: /checkout/
    Disallow: /search/
    Sitemap: https://www.example.com/sitemap.xml

Ví dụ này chỉ chặn các khu vực chức năng có đường dẫn nêu trên. Nếu bộ lọc dùng query string trên cùng path danh mục, cần phân tích tham số riêng và kiểm thử theo crawler mục tiêu trước khi viết wildcard. Không chặn toàn bộ thư mục danh mục chỉ vì một số tổ hợp lọc không cần crawl.

### 20.3. Website đa ngôn ngữ

Nếu website dùng các thư mục ngôn ngữ như /vi/ và /en/, không nên chặn toàn bộ một ngôn ngữ chỉ vì chưa hoàn thiện bản dịch. Hãy xác định trang nào đã sẵn sàng, trang nào cần noindex hoặc cần xử lý ở tầng xuất bản. Robots.txt không phải cách tốt để quản lý trạng thái nội dung chưa hoàn thiện nếu crawler cần đọc noindex hoặc tín hiệu khác.

### 20.4. Môi trường staging

Staging thường không cần được lập chỉ mục, nhưng Disallow: / không phải biện pháp bảo vệ. Cách an toàn là yêu cầu xác thực hoặc giới hạn truy cập mạng. Có thể thêm robots.txt để giảm crawl ngoài ý muốn, nhưng không được dựa vào đó để bảo mật môi trường thử nghiệm.

## 21. Quản lý thay đổi robots.txt an toàn

Robots.txt là một tệp nhỏ nhưng tác động có thể ảnh hưởng đến hàng nghìn hoặc hàng triệu URL. Nên có quy trình quản lý:

1. Ghi lại mục tiêu của thay đổi và nhóm URL bị tác động.
2. Lưu bản hiện tại để có thể khôi phục.
3. Viết thay đổi tối thiểu và giải thích từng directive.
4. Chạy bộ test URL phải cho phép và phải chặn.
5. Kiểm tra bằng parser phù hợp với crawler mục tiêu.
6. Đánh giá tác động đến trang quan trọng, tài nguyên render và sitemap.
7. Phát hành đúng origin và xác minh phản hồi HTTP.
8. Theo dõi log crawl, báo cáo công cụ quản trị và lỗi index.
9. Ghi nhận người phê duyệt, thời điểm phát hành và kết quả.

Với thay đổi có nguy cơ chặn toàn bộ website hoặc thư mục quan trọng, nên có bước review độc lập. Cần kiểm tra cả bản production và các môi trường triển khai khác nhau để tránh staging hoặc CDN phục vụ cấu hình nhầm.

### 21.1. Khi nào cần rollback?

Cân nhắc khôi phục bản trước nếu:

- Trang chủ hoặc nhóm trang quan trọng bị chặn ngoài ý muốn.
- CSS/JavaScript cần thiết cho render bị chặn.
- Tệp robots.txt trả về lỗi hoặc nội dung không hợp lệ.
- Quy tắc wildcard chặn phạm vi lớn hơn dự kiến.
- Cấu hình khác nhau giữa origin production và origin cần hỗ trợ.

Sau rollback, xác minh lại phản hồi thực tế và tiếp tục theo dõi vì crawler có thể đang dùng bản cache trước đó.

## 22. Mẫu ghi nhận kết quả kiểm tra

Có thể dùng bảng sau cho mỗi lần audit:

| Trường | Nội dung cần ghi |
|---|---|
| Origin | Giao thức, host và cổng được kiểm tra. |
| URL robots.txt | Đường dẫn đầy đủ của tệp. |
| Thời điểm kiểm tra | Ngày giờ và múi giờ. |
| Công cụ tìm kiếm mục tiêu | Google, Bing hoặc crawler khác. |
| User-agent thử nghiệm | Token chính xác được dùng. |
| Mã HTTP và redirect | Phản hồi thực tế, đích cuối và cache. |
| Nhóm quy tắc | Các nhóm User-agent và directive liên quan. |
| URL test được phép | Các URL cần crawl và kết quả. |
| URL test bị chặn | Các URL cần chặn và kết quả. |
| Tài nguyên render | CSS, JavaScript, ảnh và tài nguyên cần thiết. |
| Sitemap | Vị trí, trạng thái và tính nhất quán URL. |
| Vấn đề phát hiện | Chặn nhầm, thiếu quy tắc, lỗi parser hoặc directive không hỗ trợ. |
| Hành động | Giữ, sửa, rollback hoặc kiểm tra thêm. |
| Người phụ trách | Người thực hiện và người duyệt. |

Ghi nhận kết quả giúp lần kiểm tra sau biết vì sao một quy tắc được thêm vào và tránh xóa một ngoại lệ quan trọng chỉ vì nó trông khác thường.

## 23. Danh sách kiểm tra trước khi xuất bản robots.txt

- [ ] Đã xác định đúng origin và URL robots.txt ở thư mục gốc.
- [ ] Đã kiểm tra riêng từng giao thức, host, subdomain và cổng cần quản lý.
- [ ] Tên tệp là robots.txt và nội dung là văn bản thuần UTF-8.
- [ ] Các nhóm User-agent dùng token đúng theo crawler mục tiêu.
- [ ] Mỗi nhóm có cấu trúc rõ ràng, không nhầm dòng User-agent và directive.
- [ ] Allow và Disallow có phạm vi đúng với URL dự kiến.
- [ ] Đã kiểm tra độ cụ thể, wildcard, ký hiệu kết thúc và trường hợp path chữ hoa/thường.
- [ ] Không có quy tắc vô tình chặn trang quan trọng hoặc toàn website.
- [ ] Không chặn CSS, JavaScript, hình ảnh hoặc tài nguyên cần để render.
- [ ] Không dùng robots.txt để thay thế noindex, canonical, redirect hoặc bảo mật.
- [ ] Directive mở rộng như Crawl-delay chỉ được dùng khi crawler mục tiêu xác nhận hỗ trợ.
- [ ] Sitemap dùng URL tuyệt đối, truy cập được và liệt kê URL chuẩn.
- [ ] Đã kiểm thử cả URL phải được phép và URL phải bị chặn.
- [ ] Đã kiểm tra mã HTTP, redirect, nội dung phản hồi và cache thực tế.
- [ ] Có bản lưu, người duyệt và kế hoạch rollback cho thay đổi rủi ro.

## Kết luận

Đọc và kiểm tra robots.txt cần bắt đầu từ mục tiêu crawl, origin và crawler cụ thể. Hãy hiểu cấu trúc User-agent, Disallow, Allow và Sitemap; kiểm tra quy tắc khớp, wildcard và độ cụ thể bằng các URL thử thực tế. Mỗi công cụ tìm kiếm có thể khác nhau về token, directive mở rộng, cache và xử lý lỗi, vì vậy cần đối chiếu tài liệu của crawler mục tiêu thay vì giả định mọi bot hoạt động giống nhau. Robots.txt chỉ hướng dẫn crawl: nó không bảo đảm noindex, không thay thế canonical hoặc chuyển hướng và không bảo vệ dữ liệu riêng. Một cấu hình an toàn phải giữ cho nội dung quan trọng và tài nguyên render có thể truy cập, được kiểm tra trên phản hồi production và có quy trình theo dõi, rollback khi cần.
