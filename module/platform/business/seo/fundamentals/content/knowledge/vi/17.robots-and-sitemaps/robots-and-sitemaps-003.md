# Đánh giá tác động khi chặn trang hoặc tài nguyên cần render

Robots.txt cho phép chủ website hướng dẫn crawler những đường dẫn nào được hoặc không được thu thập. Một quy tắc **Disallow** đặt đúng chỗ có thể hạn chế crawler truy cập khu vực không cần thiết. Nhưng nếu chặn nhầm trang HTML, CSS, JavaScript, hình ảnh hoặc tài nguyên mà trang phụ thuộc để hiển thị, công cụ tìm kiếm có thể không đọc được nội dung, không khám phá được liên kết hoặc không hiểu trang giống như người dùng.

Trước khi chặn, cần xác định mục tiêu thật sự: muốn giảm crawl ở một nhóm URL, muốn một trang không xuất hiện trong kết quả tìm kiếm, muốn hợp nhất URL trùng lặp hay muốn bảo vệ dữ liệu riêng tư. Các mục tiêu này cần cơ chế khác nhau. Robots.txt điều khiển việc crawler được yêu cầu truy cập URL; **noindex** hướng dẫn không đưa nội dung vào chỉ mục khi crawler có thể đọc chỉ thị; **canonical** gợi ý phiên bản URL đại diện; xác thực và phân quyền mới bảo vệ nội dung riêng tư.

Sau bài học, bạn có thể:

- Xác định phạm vi áp dụng của robots.txt và quy tắc Disallow/Allow.
- Phân biệt tác động khi chặn trang HTML với khi chặn tài nguyên cần render.
- Giải thích vì sao URL bị chặn vẫn có thể xuất hiện trong kết quả tìm kiếm.
- Chọn đúng giữa robots.txt, noindex, canonical, HTTP status và xác thực truy cập.
- Đánh giá rủi ro với CSS, JavaScript, hình ảnh, video và tài nguyên tải động.
- Kiểm tra tác động trước-sau bằng crawl, render, URL Inspection, báo cáo index và log.
- Triển khai có kiểm soát, phát hiện lỗi và khôi phục khi chặn nhầm.

## 1. Robots.txt kiểm soát điều gì?

Robots.txt là tệp văn bản đặt tại thư mục gốc của một origin, thường có dạng:

~~~text
https://example.com/robots.txt
~~~

Tệp này đưa ra quy tắc cho crawler tuân thủ Robots Exclusion Protocol. Quy tắc thường được nhóm theo User-agent và có thể chứa Disallow, Allow cùng chỉ dẫn Sitemap.

Robots.txt áp dụng trong phạm vi origin tương ứng. Ví dụ, tệp tại https://example.com/robots.txt không tự động áp dụng cho https://www.example.com/, http://example.com/ hoặc một subdomain khác. Nếu website dùng nhiều hostname, giao thức hoặc host tài nguyên riêng, cần kiểm tra robots.txt của từng origin liên quan.

### Robots.txt không phải cơ chế bảo mật

Robots.txt là hướng dẫn cho crawler, không phải tường lửa hay hệ thống phân quyền. Người dùng và bot không tuân thủ có thể vẫn truy cập URL bị liệt kê trong Disallow. Không đặt mật khẩu, dữ liệu cá nhân, tài liệu nội bộ hoặc endpoint nhạy cảm ở nơi công khai rồi dựa vào robots.txt để bảo vệ.

Nội dung cần bảo vệ phải được kiểm soát bằng xác thực, phân quyền và cơ chế bảo mật ở máy chủ. Nếu URL đã bị lộ hoặc được liên kết từ nơi khác, chỉ chặn crawl không làm nội dung trở nên riêng tư.

### Robots.txt không ra lệnh cho mọi crawler theo cùng cách

Các crawler có thể hỗ trợ những phần khác nhau của giao thức và có cách xử lý lỗi khác nhau. Khi cấu hình cho một công cụ tìm kiếm cụ thể, cần kiểm tra tài liệu hiện hành của crawler đó và thử nghiệm bằng công cụ tương ứng. Không mặc định mọi bot hiểu wildcard, quy tắc ưu tiên hoặc chỉ thị mở rộng giống nhau.

## 2. Hiểu User-agent, Disallow, Allow và Sitemap

Ví dụ cấu trúc đơn giản:

~~~text
User-agent: *
Disallow: /cart/
Disallow: /internal-search/

Sitemap: https://example.com/sitemap.xml
~~~

- **User-agent** xác định crawler hoặc nhóm crawler mà các quy tắc tiếp theo áp dụng.
- **Disallow** yêu cầu crawler không truy cập những đường dẫn khớp quy tắc.
- **Allow** cho phép một đường dẫn cụ thể trong phạm vi có quy tắc chặn rộng hơn, nếu crawler hỗ trợ cách xử lý đó.
- **Sitemap** thông báo vị trí sitemap XML; đây là chỉ dẫn khám phá, không phải quy tắc cho phép crawl.

### Quy tắc cụ thể hơn và wildcard

Một số crawler lớn hỗ trợ ký tự đại diện như dấu sao và ký hiệu kết thúc URL. Cách khớp đường dẫn và xử lý trường hợp hai quy tắc có độ cụ thể tương đương có thể phụ thuộc parser của crawler. Hãy kiểm tra bằng công cụ kiểm thử dành cho crawler mục tiêu, đặc biệt trước khi dùng quy tắc rộng.

Ví dụ minh họa:

~~~text
User-agent: *
Disallow: /filter/
Allow: /filter/brand/
~~~

Quy tắc này định hướng chặn phần lớn đường dẫn dưới /filter/ nhưng cho phép nhánh /filter/brand/ theo cách xử lý của crawler hỗ trợ Allow. Trước khi dùng, cần xác nhận URL thực tế, thứ tự và độ ưu tiên khớp của parser. Không sao chép ví dụ vào production nếu chưa kiểm tra các URL đại diện.

### Những điểm dễ cấu hình sai

- Đặt sai dấu gạch chéo hoặc sai tên thư mục.
- Chặn quá rộng như dấu gạch chéo gốc khi chỉ định chặn một khu vực nhỏ.
- Viết quy tắc cho hostname khác với hostname đang phục vụ trang.
- Quên các URL có chữ hoa/thường hoặc cấu trúc tham số khác.
- Giả định Disallow tự xóa URL khỏi chỉ mục.
- Đưa noindex vào robots.txt như thể đó là một chỉ thị được hỗ trợ phổ quát.
- Dùng Allow để cố mở một URL nhưng quy tắc tổng thể vẫn chặn tài nguyên khác cần thiết.

## 3. Phân biệt mục tiêu crawl, index và bảo mật

Trước khi thay đổi robots.txt, hãy viết rõ kết quả muốn đạt. Một lỗi phổ biến là dùng Disallow để giải quyết mọi vấn đề liên quan tới URL.

| Mục tiêu | Cơ chế thường phù hợp | Điều cần nhớ |
|---|---|---|
| Hạn chế crawler truy cập nhóm URL không cần crawl | Robots.txt, kết hợp kiểm soát cách website tạo liên kết/URL | URL vẫn có thể được biết tới từ liên kết bên ngoài |
| Không muốn trang được lập chỉ mục | Noindex trong meta robots hoặc X-Robots-Tag | Crawler phải truy cập được để đọc chỉ thị |
| Chọn URL đại diện cho nội dung trùng/gần giống | Canonical và liên kết nội bộ nhất quán | Canonical là tín hiệu, không bảo đảm tuyệt đối |
| Trang đã bị loại bỏ vĩnh viễn | HTTP 404 hoặc 410; redirect nếu có trang thay thế tương đương | Không dùng robots.txt để che một URL đã bỏ |
| Nội dung chỉ dành cho người có quyền | Xác thực, phân quyền và bảo vệ ở máy chủ | Robots.txt không bảo vệ dữ liệu |
| Hạn chế crawl tài nguyên không cần thiết | Robots.txt sau khi xác minh tài nguyên không ảnh hưởng render | Không chặn CSS/JS thiết yếu |

### Disallow khác noindex

Disallow yêu cầu crawler không tải URL. Khi crawler không tải trang, nó không thể đọc nội dung, meta robots hoặc các tín hiệu nằm trong phản hồi trang. URL vẫn có thể được hiển thị trong kết quả tìm kiếm nếu công cụ tìm kiếm biết URL từ liên kết hoặc nguồn khác; thông tin hiển thị có thể hạn chế vì nội dung không được crawl.

Noindex là chỉ thị cho công cụ tìm kiếm không đưa nội dung vào chỉ mục. Để crawler nhìn thấy chỉ thị này, URL phải được phép crawl và trả về nội dung hoặc header có chứa noindex.

Vì vậy, nếu mục tiêu là loại trang khỏi chỉ mục, chặn URL bằng robots.txt có thể phản tác dụng: crawler không thể đọc noindex.

### Canonical không thay thế robots.txt hoặc noindex

Canonical gợi ý URL đại diện cho nhóm nội dung trùng hoặc gần giống. Nó không phải lệnh chặn crawl, không phải cơ chế bảo mật và không đảm bảo URL được chỉ định luôn được chọn. Cần phối hợp canonical với redirect, internal links, sitemap và nội dung phù hợp.

### X-Robots-Tag cho tài nguyên không phải HTML

Với PDF hoặc một số loại tài nguyên khác, có thể dùng HTTP header X-Robots-Tag để truyền chỉ thị index khi crawler có thể truy cập phản hồi. Chặn URL ở robots.txt sẽ khiến crawler không đọc được header đó. Chọn cơ chế dựa trên mục tiêu với tài nguyên, không dùng một quy tắc chung cho mọi loại URL.

## 4. Tác động khi chặn trang HTML

Khi một URL HTML bị Disallow, crawler tuân thủ quy tắc sẽ không tải nội dung trang. Hệ quả có thể gồm:

- Không đọc được nội dung chính, title, heading và liên kết trên trang.
- Không đọc được meta robots hoặc canonical nằm trong HTML.
- Không khám phá các URL mới chỉ được liên kết từ trang bị chặn.
- Không xử lý được dữ liệu có trong nội dung trang.
- Không thể cập nhật hiểu biết về trang qua lần crawl bị chặn.
- URL vẫn có thể được biết tới và hiển thị trong chỉ mục từ nguồn khác.

### Trang có thể còn xuất hiện trong kết quả tìm kiếm

Nếu công cụ tìm kiếm đã biết URL qua liên kết bên ngoài, liên kết nội bộ hoặc nguồn khám phá khác, URL có thể tiếp tục xuất hiện dù nội dung không được crawl. Khi đó, kết quả có thể thiếu tiêu đề hoặc mô tả dựa trên nội dung trang, hoặc chỉ hiển thị URL và thông tin hạn chế.

Đây là lý do Disallow không tương đương với “xóa khỏi Google”. Nếu muốn loại URL khỏi chỉ mục, cần cho phép crawler truy cập để đọc noindex, hoặc xử lý URL bằng status code phù hợp khi nội dung không còn tồn tại.

### Trang bị chặn có thể làm đứt đường khám phá

Giả sử trang danh mục /products/ bị chặn và đây là nơi duy nhất có liên kết tới hàng trăm sản phẩm. Crawler có thể không đọc được các liên kết đó khi không tải trang danh mục. Những sản phẩm có thể vẫn được phát hiện qua sitemap hoặc nguồn khác, nhưng cấu trúc liên kết nội bộ đã mất một đường khám phá quan trọng.

Trước khi chặn trang cha, hãy lập danh sách URL con mà trang đó liên kết tới và xác minh chúng còn đường dẫn thay thế hợp lý.

## 5. Tác động khi chặn CSS cần cho render

CSS quyết định bố cục, trạng thái hiển thị, kích thước và cách trình bày các thành phần. Nếu crawler không tải được CSS quan trọng, trang có thể được render khác với trải nghiệm người dùng.

Tác động có thể gồm:

- Khó xác định thành phần nào đang hiển thị hoặc bị ẩn.
- Bố cục và nội dung nhìn thấy khác với dự kiến.
- Các thành phần điều hướng hoặc nội dung phụ thuộc trạng thái CSS có thể không được thể hiện đúng.
- Việc đánh giá trải nghiệm trang và khả năng sử dụng có thể bị ảnh hưởng.

Không phải mọi tệp CSS đều quan trọng như nhau. Hãy xác định stylesheet cần cho bố cục và nội dung chính, phân biệt với CSS của công cụ nội bộ hoặc giao diện không liên quan tới trang công khai.

### Kiểm tra CSS

1. Mở trang bằng trình duyệt như người dùng.
2. Xác định stylesheet nào được tải để hiển thị nội dung chính.
3. Kiểm tra robots.txt trên origin chứa stylesheet.
4. Kiểm tra phản hồi HTTP và lỗi tải tài nguyên.
5. Dùng công cụ render hoặc URL Inspection để xem cách crawler nhìn thấy trang.
6. So sánh ảnh chụp và DOM sau render với trình duyệt thông thường.

Không nên chặn cả thư mục /assets/ chỉ vì một số tệp trong đó không cần crawl. Thư mục này có thể chứa CSS, JavaScript, ảnh hoặc font cần cho nhiều mẫu trang.

## 6. Tác động khi chặn JavaScript cần cho render

JavaScript có thể điều khiển menu, tải nội dung, tạo liên kết, cập nhật trạng thái sản phẩm hoặc hiển thị dữ liệu từ API. Nếu crawler không truy cập được script hoặc endpoint thiết yếu, nội dung sau render có thể thiếu hoặc không đúng.

Các tình huống rủi ro:

- Nội dung chính chỉ được tải sau khi script gọi API.
- Menu hoặc liên kết tới trang con được tạo bằng JavaScript.
- Thông tin sản phẩm, giá hoặc trạng thái được tải động.
- Nội dung hiển thị phụ thuộc vào quyền truy cập hoặc trạng thái phiên.
- Lỗi script khiến trang chỉ còn một khung HTML rỗng.

### JavaScript không tự động là vấn đề

Công cụ tìm kiếm có thể xử lý JavaScript trong những điều kiện nhất định. Vấn đề là crawler phải truy cập được tài nguyên cần thiết và có thể render trong giới hạn của hệ thống. Không nên giả định mọi tương tác mà người dùng thực hiện được đều được crawler mô phỏng.

Các liên kết quan trọng nên được thể hiện theo cách crawler có thể phát hiện, chẳng hạn liên kết HTML với thuộc tính href hợp lệ. Không dựa hoàn toàn vào sự kiện click không tạo ra URL hoặc chỉ hoạt động sau thao tác phức tạp để khám phá trang.

### Kiểm tra script và endpoint

- Script có trả status code thành công không?
- Robots.txt của origin chứa script có chặn URL đó không?
- Script có gọi API để lấy nội dung chính không?
- Endpoint có yêu cầu cookie, token hoặc đăng nhập mà crawler không có không?
- Nội dung có xuất hiện trong DOM sau render không?
- Có lỗi JavaScript hoặc lỗi mạng trong quá trình render không?
- HTML ban đầu có đủ thông tin cơ bản nếu render thất bại không?

Với trang quan trọng, nên cung cấp nội dung và liên kết chính trong HTML ban đầu khi có thể, sau đó dùng JavaScript để tăng cường trải nghiệm. Đây là cách giảm phụ thuộc vào một chuỗi tải tài nguyên phức tạp.

## 7. Tác động khi chặn hình ảnh, video và font

### Hình ảnh

Chặn thư mục ảnh có thể khiến crawler không tải được ảnh sản phẩm, ảnh minh họa hoặc hình ảnh cần cho tìm kiếm hình ảnh. Nội dung HTML vẫn có thể được crawl, nhưng tài nguyên hình ảnh không còn được xử lý như trước.

Trước khi chặn, hãy kiểm tra:

- Ảnh có vai trò thông tin hay chỉ trang trí?
- Ảnh có xuất hiện trong kết quả tìm kiếm hình ảnh không?
- URL ảnh có được dùng trên nhiều trang quan trọng không?
- Ảnh có nằm trên CDN hoặc hostname khác với trang HTML không?
- Có ảnh thumbnail, ảnh chính và ảnh responsive được tải từ các URL khác nhau không?

### Video

Nếu video, thumbnail hoặc phụ đề là thành phần quan trọng của trang, chặn các tài nguyên này có thể ảnh hưởng tới khả năng hiểu và khám phá nội dung video. Cần phân biệt tệp video, thumbnail, trang xem video và dữ liệu mô tả video.

### Font

Font thường ảnh hưởng nhiều tới cách trình bày hơn là nội dung cốt lõi. Tuy vậy, nếu font tải chậm hoặc bị chặn, bố cục có thể thay đổi, chữ có thể bị thay thế và trải nghiệm đọc bị ảnh hưởng. Kiểm tra font có thực sự thiết yếu trước khi áp dụng quy tắc chặn diện rộng.

## 8. Tài nguyên nằm trên CDN hoặc origin khác

Một trang có thể tải tài nguyên từ nhiều hostname:

- www.example.com phục vụ HTML.
- static.example.com phục vụ CSS và JavaScript.
- images.example-cdn.com phục vụ hình ảnh.
- Một domain khác phục vụ video hoặc API.

Robots.txt trên từng origin có phạm vi riêng. Nếu trang HTML được phép crawl nhưng stylesheet trên CDN bị chặn ở robots.txt của CDN, crawler có thể tải trang mà không tải được CSS.

### Kiểm kê origin và tài nguyên

| Origin | Tài nguyên | Vai trò | Cần kiểm tra |
|---|---|---|---|
| Website chính | HTML | Nội dung và liên kết | Robots, status, canonical, index |
| Static host | CSS/JS | Render và tương tác | Robots, phản hồi, lỗi tải |
| Image CDN | Ảnh | Nội dung trực quan và tìm kiếm ảnh | Robots, URL ảnh, hotlink |
| Video host | Video/thumbnail | Nội dung đa phương tiện | Quyền truy cập, thumbnail, dữ liệu video |
| API host | Dữ liệu tải động | Nội dung sau render | Xác thực, CORS, robots và phản hồi |

Không giả định robots.txt của website chính điều khiển tất cả các tài nguyên bên ngoài. Hãy kiểm tra từng origin mà trang phụ thuộc.

## 9. Đánh giá rủi ro trước khi thêm quy tắc chặn

Trước khi viết Disallow, hãy lập danh sách URL và tài nguyên khớp quy tắc. Một mẫu đường dẫn ngắn có thể ảnh hưởng tới nhiều nhóm trang hơn dự kiến.

### Các câu hỏi preflight

1. Mục tiêu là giảm crawl, loại khỏi index hay bảo vệ dữ liệu?
2. Quy tắc áp dụng cho origin và user-agent nào?
3. Những URL thực tế nào khớp quy tắc?
4. Có trang HTML quan trọng nào nằm trong phạm vi không?
5. Có CSS, JavaScript, hình ảnh hoặc endpoint cần render bị khớp không?
6. Có trang con nào chỉ được khám phá qua các trang sắp bị chặn không?
7. URL đang có trong sitemap hoặc nhận traffic tìm kiếm không?
8. Có thể giải quyết bằng cách ngừng tạo liên kết tới URL biến thể hoặc chuẩn hóa URL không?
9. Có cách khác phù hợp hơn như noindex, canonical, redirect, 404/410 hoặc xác thực không?
10. Có phương án rollback và người chịu trách nhiệm không?

### Ma trận rủi ro

| Loại tài nguyên bị chặn | Rủi ro tiềm ẩn | Kiểm tra trước khi chặn |
|---|---|---|
| Trang HTML quan trọng | Mất khả năng đọc nội dung, tín hiệu và liên kết | Truy vấn, traffic, index, liên kết con và mục tiêu trang |
| CSS toàn site | Render và đánh giá bố cục không đầy đủ | Stylesheet thiết yếu trên từng template |
| JavaScript toàn site | Thiếu nội dung động hoặc liên kết | Script tạo nội dung, menu, sản phẩm và API |
| Thư mục ảnh | Mất khả năng tải ảnh quan trọng | Ảnh sản phẩm, ảnh tìm kiếm và ảnh minh họa |
| Video/thumbnail | Giảm khả năng xử lý nội dung video | Trang video, thumbnail và metadata |
| API | Thiếu dữ liệu được tải sau render | Endpoint cung cấp nội dung chính và yêu cầu xác thực |
| URL bộ lọc | Hạn chế crawl lãng phí nhưng có thể chặn landing page hữu ích | Tổ hợp có nhu cầu tìm kiếm và trang đích riêng |
| Trang tìm kiếm nội bộ | Giảm URL phát sinh nhưng có thể chặn trang kết quả cần cho chức năng | Phạm vi URL, trải nghiệm và chính sách index |

## 10. Kiểm tra robots.txt trước khi triển khai

Không chỉnh trực tiếp một quy tắc rộng trên website đang hoạt động mà chưa biết nó khớp những URL nào.

### Quy trình kiểm tra

1. Xác định origin và robots.txt đang áp dụng.
2. Xác định crawler mục tiêu.
3. Lấy danh sách URL đại diện cho nhóm cần chặn.
4. Lấy danh sách URL quan trọng cần tiếp tục được truy cập.
5. Kiểm tra từng URL với parser hoặc công cụ kiểm thử phù hợp.
6. Đối chiếu quy tắc Allow và Disallow đang có.
7. Kiểm tra ảnh hưởng tới CSS, JavaScript, hình ảnh và endpoint.
8. Đọc toàn bộ tệp để phát hiện quy tắc rộng hoặc xung đột.
9. Lưu bản hiện tại để có thể khôi phục.

### Ví dụ chặn một nhóm URL chức năng

~~~text
User-agent: *
Disallow: /cart/
Disallow: /internal-search/

Sitemap: https://example.com/sitemap.xml
~~~

Đây chỉ là ví dụ. Cần xác nhận đường dẫn thực tế và yêu cầu của website. Không thêm quy tắc chỉ vì tên thư mục có vẻ là chức năng; có website dùng chung một đường dẫn cho trang chức năng và nội dung công khai.

### Tránh quy tắc chặn tài nguyên rộng

Ví dụ rủi ro:

~~~text
User-agent: *
Disallow: /assets/
~~~

Nếu /assets/ chứa CSS, JavaScript, ảnh hoặc font thiết yếu, quy tắc này có thể ảnh hưởng nhiều mẫu trang. Trước khi chặn, cần kiểm kê nội dung trong thư mục và tách nhóm không cần crawl khỏi tài nguyên cần render.

### Kiểm tra file sau khi phát hành

- Robots.txt trả về được qua HTTPS và đúng origin.
- Tệp có định dạng văn bản hợp lệ.
- Không vô tình chặn toàn bộ website.
- Quy tắc cho crawler mong muốn được đặt đúng nhóm.
- Sitemap được khai báo với URL chính xác nếu dùng chỉ dẫn này.
- URL đại diện được kiểm tra lại bằng công cụ dành cho crawler mục tiêu.

## 11. Kiểm tra tác động lên render và index

Sau khi triển khai, cần kiểm tra cả cách người dùng nhìn thấy trang và cách crawler có thể truy cập tài nguyên.

### So sánh trình duyệt với bản render của crawler

Với mỗi template quan trọng:

1. Mở trang trong trình duyệt và ghi nhận nội dung chính.
2. Dùng công cụ kiểm tra URL hoặc công cụ render phù hợp để xem HTML/screenshot mà crawler xử lý.
3. So sánh H1, nội dung chính, liên kết, hình ảnh và các thành phần cần thiết.
4. Kiểm tra console và network để tìm CSS/JS/API bị lỗi.
5. Kiểm tra robots.txt trên mọi origin của tài nguyên liên quan.
6. Xác minh sự khác biệt có thực sự do quy tắc chặn hay do lỗi tải, xác thực hoặc JavaScript.

### Google Search Console

URL Inspection có thể hỗ trợ kiểm tra trạng thái URL và thực hiện live test để xem Google có thể truy cập và render trang tại thời điểm kiểm tra hay không. Kết quả live test không đồng nghĩa URL chắc chắn được lập chỉ mục; cần xem báo cáo index và trạng thái thực tế riêng.

Kiểm tra:

- URL có bị chặn bởi robots.txt không?
- Trang có tải được không?
- Có lỗi tài nguyên hoặc render quan trọng không?
- Google nhìn thấy nội dung chính và liên kết như thế nào?
- Trạng thái lập chỉ mục có thay đổi sau đó không?

Không dựa vào một URL mẫu duy nhất nếu quy tắc áp dụng cho nhiều template hoặc origin.

### Kiểm tra qua crawl và log

- Crawl lại nhóm URL để xác định status và khả năng truy cập.
- Kiểm tra crawler có còn yêu cầu tài nguyên bị chặn không.
- Xem phản hồi 403, 404, 5xx hoặc timeout của tài nguyên.
- Phân tích log để xác định nhóm URL nào bị ảnh hưởng.
- Đối chiếu với crawl snapshot trước thay đổi.

Log có thể cho thấy crawler không còn yêu cầu một tài nguyên, nhưng không tự chứng minh trang được render đúng. Kết hợp log với công cụ render và báo cáo index.

## 12. Theo dõi chỉ số trước và sau khi chặn

Ghi baseline trước thay đổi để biết nhóm trang và tài nguyên đang hoạt động ra sao.

| Nhóm đo lường | Chỉ số | Điều cần đánh giá |
|---|---|---|
| Crawl | Số URL được crawl, tần suất, status code, nhóm URL theo pattern | Crawler có giảm truy cập đúng nhóm mục tiêu không? |
| Render | Tài nguyên tải thành công, lỗi CSS/JS/API, nội dung sau render | Trang có còn hiển thị đủ nội dung và liên kết không? |
| Index | URL được index, URL bị loại, trạng thái URL Inspection | Trang quan trọng có mất khả năng được lập chỉ mục không? |
| Search | Impressions, clicks, CTR, truy vấn và landing page | Hiệu suất tìm kiếm có biến động ở nhóm chịu tác động không? |
| Hình ảnh/video | Hiển thị và click từ tìm kiếm đa phương tiện | Tài nguyên có bị ảnh hưởng bởi quy tắc chặn không? |
| Kinh doanh | Lead, đơn hàng, cuộc gọi và chuyển đổi | Thay đổi có ảnh hưởng kết quả mục tiêu không? |
| Hạ tầng | Số yêu cầu, thời gian phản hồi, lỗi máy chủ | Máy chủ có giảm tải hoặc phát sinh lỗi không? |

So sánh cùng phạm vi URL, thị trường, thiết bị và khoảng thời gian phù hợp. Ghi lại những thay đổi khác như nội dung, template, migration, chiến dịch hoặc cập nhật thuật toán.

### Diễn giải theo mục tiêu

- Nếu mục tiêu là giảm crawl URL bộ lọc vô ích, kiểm tra yêu cầu tới đúng pattern có giảm không và trang đích quan trọng có còn được khám phá không.
- Nếu mục tiêu là loại trang khỏi index, kiểm tra crawler có đọc được noindex và trạng thái index có thay đổi không.
- Nếu mục tiêu là bảo đảm render, kiểm tra tài nguyên thiết yếu có tải và nội dung chính có hiển thị không.
- Nếu mục tiêu là bảo vệ dữ liệu, kiểm tra xác thực ở máy chủ; không dùng số lượt crawl làm bằng chứng bảo mật.

## 13. Chẩn đoán các tình huống sau khi chặn

### URL vẫn xuất hiện trong kết quả tìm kiếm

Nguyên nhân có thể:

- Crawler biết URL qua liên kết bên ngoài hoặc nguồn khác.
- URL đã được lập chỉ mục trước khi quy tắc chặn có hiệu lực.
- Robots.txt chỉ ngăn crawl chứ không phải lệnh xóa index.

Hướng xử lý:

- Nếu muốn loại khỏi index, cho phép crawler truy cập và đọc noindex, hoặc trả 404/410 nếu trang đã bị loại bỏ.
- Nếu nội dung cần bảo vệ, đặt xác thực/phân quyền.
- Dùng công cụ xóa URL tạm thời chỉ khi cần ẩn khẩn cấp trong thời gian xử lý đúng nguyên nhân; công cụ này không thay thế biện pháp lâu dài.

### Trang bị mất nội dung hoặc hiển thị khác sau render

Kiểm tra:

- CSS/JS có bị robots chặn không?
- API hoặc endpoint nội dung có trả lỗi không?
- Tài nguyên có nằm trên origin khác không?
- Script có lỗi hoặc phụ thuộc trạng thái phiên không?
- Có thay đổi template cùng lúc không?

Nếu tài nguyên bị chặn nhầm, sửa quy tắc và kiểm tra lại bằng live test/render.

### Trang quan trọng không còn được khám phá

Kiểm tra:

- Trang nguồn chứa liên kết có bị chặn không?
- Sitemap có còn liệt kê URL chuẩn không?
- Trang có bị orphan sau thay đổi không?
- Liên kết có được tạo bằng HTML hoặc được crawler phát hiện sau render không?
- URL đích có bị chặn hoặc redirect sai không?

Khôi phục đường dẫn nội bộ phù hợp và xác minh lại crawler có thể truy cập.

### Crawl giảm nhưng hiệu suất tìm kiếm cũng giảm

Đừng giả định giảm crawl là nguyên nhân duy nhất. Kiểm tra trang HTML quan trọng, tài nguyên render, indexability, nội dung, SERP, nhu cầu thị trường và các thay đổi đồng thời. Nếu quy tắc chặn bao phủ nhầm trang hoặc tài nguyên thiết yếu, ưu tiên sửa ngay.

### Crawl không giảm dù đã thêm Disallow

Kiểm tra:

- Quy tắc có áp dụng đúng origin và user-agent không?
- URL có khớp pattern như dự kiến không?
- Có redirect hoặc URL biến thể khác nằm ngoài quy tắc không?
- Crawler có tuân thủ Robots Exclusion Protocol không?
- Dữ liệu log có phân biệt crawler thật với bot giả không?
- Dữ liệu đang xem có độ trễ hoặc phạm vi khác nhau không?

Robots.txt không thể buộc bot không tuân thủ dừng truy cập. Với bot không mong muốn, cần biện pháp ở hạ tầng như rate limiting, firewall hoặc xác thực theo chính sách bảo mật.

## 14. Quy trình triển khai an toàn và rollback

Thay đổi robots.txt có thể ảnh hưởng đồng thời tới hàng trăm hoặc hàng nghìn URL. Nên triển khai theo phạm vi nhỏ, có người kiểm tra và có bản khôi phục.

### Trước triển khai

1. Viết mục tiêu và lý do cần chặn.
2. Xác định origin, user-agent và URL pattern.
3. Xuất danh sách URL mẫu sẽ bị chặn.
4. Lập danh sách trang và tài nguyên cần tiếp tục được crawl.
5. Kiểm tra tác động tới CSS, JavaScript, hình ảnh, video và API.
6. Chụp baseline crawl, render, index và hiệu suất.
7. Lưu bản robots.txt hiện tại và chuẩn bị rollback.
8. Nhờ kỹ thuật và SEO cùng rà soát quy tắc.

### Khi triển khai

- Ưu tiên quy tắc hẹp, có phạm vi rõ.
- Tránh thay đổi nhiều nhóm không liên quan trong cùng lần phát hành.
- Kiểm tra phản hồi của robots.txt trên origin chính xác.
- Test các URL cần chặn và URL cần cho phép.
- Ghi thời gian, người phát hành và thay đổi cụ thể.

### Sau triển khai

- Kiểm tra ngay các trang quan trọng và tài nguyên render.
- Dùng live test/render với URL đại diện.
- Crawl lại các nhóm URL bị ảnh hưởng.
- Theo dõi log và báo cáo index.
- Theo dõi hiệu suất tìm kiếm trong khoảng thời gian phù hợp.
- Ghi nhận lỗi và quyết định sửa, giữ hoặc rollback.

### Khi cần rollback

Rollback hoặc sửa ngay nếu:

- Trang quan trọng bị chặn ngoài dự kiến.
- CSS/JS/API thiết yếu không còn tải được.
- Nội dung chính hoặc liên kết không hiển thị sau render.
- Một nhóm URL quan trọng mất khả năng được crawl do quy tắc sai.
- Robots.txt trả lỗi hoặc nội dung bị ghi đè không đúng.

Sau rollback, kiểm tra lại tệp robots.txt, live test, render và crawl. Việc bỏ quy tắc chặn không bảo đảm crawler sẽ tải lại mọi URL ngay lập tức; cần theo dõi quá trình truy cập lại.

## 15. Ví dụ thực hành: chặn nhầm thư mục tài nguyên

Một website bán lẻ muốn giảm crawl ở các URL tìm kiếm nội bộ. Trong lúc cập nhật robots.txt, nhóm triển khai thêm:

~~~text
User-agent: *
Disallow: /search/
Disallow: /assets/
~~~

Website sử dụng /assets/ cho cả CSS, JavaScript và một số ảnh sản phẩm. Sau phát hành, một số trang được render thiếu kiểu dáng, menu và nội dung động không hoạt động như dự kiến.

### Chẩn đoán

1. Xác minh URL HTML chính vẫn được phép crawl.
2. Kiểm tra robots.txt trên origin chứa /assets/.
3. Xem network và công cụ render để xác định CSS/JS bị chặn.
4. Xác định những tệp trong /assets/ thiết yếu cho các template quan trọng.
5. Kiểm tra liệu quy tắc /search/ có vô tình khớp trang công khai nào không.

### Hướng xử lý

- Loại bỏ hoặc thu hẹp quy tắc chặn /assets/ để crawler truy cập được tài nguyên cần thiết.
- Giữ chính sách cho URL tìm kiếm nội bộ sau khi kiểm tra đúng phạm vi.
- Nếu cần kiểm soát URL tìm kiếm phát sinh, xem xét cách website tạo liên kết và tham số thay vì chặn rộng cả thư mục chứa tài nguyên.
- Chạy lại render/live test trên trang chủ, danh mục, sản phẩm và bài viết.
- Crawl lại các template quan trọng, theo dõi log và báo cáo index.

### Bài học

Tên thư mục không đủ để quyết định chặn. Một thư mục có thể chứa nhiều loại tài nguyên với vai trò khác nhau. Cần kiểm kê URL thực tế và kiểm tra từng template trước khi áp dụng quy tắc diện rộng.

## 16. Ví dụ thực hành: muốn loại một trang khỏi kết quả tìm kiếm

Một website có trang /campaign/old-offer/ đã hết chương trình. Nhóm muốn trang không còn xuất hiện trong kết quả tìm kiếm.

Trước hết cần xác định:

- Trang còn cần cho khách hàng xem thông tin cũ không?
- Có trang mới thay thế với nội dung tương đương không?
- Trang có traffic, liên kết ngoài hoặc giá trị hỗ trợ không?
- Nội dung có cần được giữ công khai không?

Các hướng xử lý:

| Tình trạng | Hướng xử lý |
|---|---|
| Trang không còn tồn tại và không có nội dung thay thế phù hợp | Trả 404 hoặc 410; cập nhật liên kết nội bộ và sitemap |
| Có trang mới thay thế trực tiếp | Redirect tới URL thay thế tương đương và cập nhật liên kết |
| Trang cần giữ cho người dùng nhưng không muốn index | Cho phép crawl và dùng noindex phù hợp |
| Nội dung cần giới hạn quyền truy cập | Dùng xác thực/phân quyền ở máy chủ |

Nếu thêm Disallow: /campaign/old-offer/ trước khi crawler đọc được noindex, trang có thể vẫn được biết tới qua nguồn khác và tiếp tục xuất hiện với thông tin hạn chế. Chọn phương án theo trạng thái thật của nội dung, không dùng robots.txt như nút xóa index.

## 17. Các sai lầm thường gặp

- **Chặn cả thư mục tài nguyên:** vô tình chặn CSS, JavaScript hoặc ảnh dùng chung.
- **Dùng Disallow để xóa URL khỏi index:** crawler không đọc được nội dung hoặc noindex.
- **Dùng robots.txt để bảo mật:** dữ liệu vẫn có thể truy cập trực tiếp.
- **Chặn mọi URL tham số:** có thể chặn cả landing page bộ lọc có giá trị.
- **Chặn trang cha:** làm crawler mất đường khám phá trang con.
- **Không kiểm tra origin của CDN:** robots.txt trên domain chính không kiểm soát domain tài nguyên khác.
- **Dùng wildcard chưa kiểm thử:** quy tắc khớp nhiều URL ngoài dự kiến.
- **Đưa URL bị chặn vào sitemap mà không có lý do:** tín hiệu khám phá và chính sách crawl không nhất quán.
- **Không lưu bản cũ:** khó khôi phục khi có sự cố.
- **Chỉ kiểm tra bằng trình duyệt:** người dùng có thể thấy trang bình thường trong khi crawler không tải được tài nguyên.
- **Chỉ xem báo cáo index:** không phát hiện nguyên nhân render hoặc lỗi crawl ở từng tài nguyên.
- **Kết luận từ một URL mẫu:** bỏ sót khác biệt giữa các template.
- **Không theo dõi sau triển khai:** lỗi chỉ được phát hiện khi traffic đã giảm.
- **Coi mọi crawler đều tuân thủ:** bot không tuân thủ cần biện pháp bảo vệ ở máy chủ.

## Checklist đánh giá trước khi chặn trang hoặc tài nguyên

- [ ] Đã xác định mục tiêu: giảm crawl, loại index, chuẩn hóa URL hay bảo vệ dữ liệu.
- [ ] Đã xác định đúng origin và user-agent áp dụng.
- [ ] Đã kiểm kê URL thực tế khớp quy tắc.
- [ ] Đã phân biệt trang HTML với CSS, JavaScript, hình ảnh, video và API.
- [ ] Đã xác định trang quan trọng và các liên kết con phụ thuộc.
- [ ] Đã kiểm tra tài nguyên thiết yếu cho render trên từng template.
- [ ] Đã phân biệt Disallow, noindex, canonical, HTTP status và xác thực.
- [ ] Đã kiểm tra URL mẫu bằng parser/công cụ phù hợp.
- [ ] Đã lưu robots.txt hiện tại và baseline trước thay đổi.
- [ ] Đã có kế hoạch triển khai và rollback.
- [ ] Sau triển khai, URL và tài nguyên cần thiết vẫn truy cập được.
- [ ] Đã so sánh render/screenshot với trải nghiệm trình duyệt.
- [ ] Đã kiểm tra URL Inspection, báo cáo index và log khi phù hợp.
- [ ] Đã theo dõi crawl, tìm kiếm và chuyển đổi theo nhóm URL.
- [ ] Đã ghi nhận kết quả, giới hạn và quyết định tiếp theo.

## Ghi nhớ

Robots.txt điều khiển việc crawler được yêu cầu truy cập đường dẫn, nhưng không phải công cụ xóa URL khỏi chỉ mục hay bảo vệ dữ liệu. Chặn trang HTML có thể khiến crawler không đọc được nội dung và liên kết; chặn CSS, JavaScript, ảnh hoặc API thiết yếu có thể làm trang được render thiếu hoặc sai. Trước khi thêm Disallow, hãy xác định mục tiêu, origin, URL khớp quy tắc và tài nguyên phụ thuộc; phân biệt robots với noindex, canonical, status code và xác thực. Kiểm tra bằng crawl, render, URL Inspection và log, triển khai trong phạm vi hẹp, lưu bản cũ và sẵn sàng rollback khi trang quan trọng bị ảnh hưởng.
