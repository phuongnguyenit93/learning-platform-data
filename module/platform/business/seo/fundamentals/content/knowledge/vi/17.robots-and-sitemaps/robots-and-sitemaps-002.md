# Thiết kế quy tắc user-agent, Allow, Disallow, wildcard và khai báo sitemap trong robots.txt

`robots.txt` là tệp văn bản đặt ở thư mục gốc của một origin, dùng để thông báo cho crawler những đường dẫn nào website cho phép hoặc không cho phép truy cập. Tệp này thường chứa các nhóm quy tắc theo `User-agent`, chỉ thị `Allow` và `Disallow`, cùng một hoặc nhiều dòng `Sitemap` để khai báo vị trí sitemap XML.

Thiết kế `robots.txt` cần dựa trên cấu trúc URL, mục tiêu crawl và giá trị của từng nhóm trang. Một quy tắc quá rộng có thể chặn trang sản phẩm, bài viết hoặc tài nguyên cần thiết; quy tắc quá hẹp có thể không giải quyết được vấn đề URL trùng lặp và lãng phí crawl. `robots.txt` cũng không phải cơ chế bảo mật, không bảo đảm URL bị chặn sẽ biến mất khỏi chỉ mục và không thay thế `noindex`, canonical hay xác thực.

Trong SEO Fundamentals, `robots.txt` là một phần của quản lý crawling. Nó giúp crawler hiểu phạm vi truy cập mong muốn, trong khi sitemap hỗ trợ khám phá các URL chuẩn mà website muốn công cụ tìm kiếm biết đến. Hai cơ chế bổ trợ nhau nhưng không buộc công cụ tìm kiếm crawl hoặc lập chỉ mục mọi URL được khai báo.

## 1. Vai trò và phạm vi của robots.txt

Crawler thường kiểm tra `robots.txt` trước khi thu thập dữ liệu các đường dẫn trên một host. Tệp này tuân theo Robots Exclusion Protocol (REP), trong đó quy tắc được tổ chức thành các nhóm áp dụng cho một hoặc nhiều user-agent.

### 1.1. robots.txt dùng để làm gì?

- Thông báo những đường dẫn crawler được yêu cầu không truy cập.
- Cho phép ngoại lệ cụ thể bằng `Allow` khi cần.
- Áp dụng quy tắc khác nhau cho crawler khác nhau thông qua `User-agent`.
- Dùng wildcard để mô tả nhóm URL hoặc mẫu đường dẫn khi crawler hỗ trợ.
- Khai báo vị trí sitemap bằng dòng `Sitemap`.
- Giảm việc crawler truy cập các vùng URL không cần thiết, sau khi đã đánh giá tác động.

### 1.2. robots.txt không dùng để làm gì?

- Không bảo vệ dữ liệu riêng tư hoặc thay thế đăng nhập/phân quyền.
- Không phải lệnh chắc chắn loại URL khỏi kết quả tìm kiếm.
- Không thay thế `noindex` khi mục tiêu là không lập chỉ mục tài liệu.
- Không thay thế canonical khi mục tiêu là chỉ ra URL đại diện cho nội dung trùng lặp.
- Không thay thế redirect khi URL đã chuyển sang địa chỉ khác.
- Không bảo đảm crawler sẽ truy cập tất cả URL được cho phép.
- Không phải công cụ xóa URL đã được lập chỉ mục.

Nếu một URL bị `Disallow` nhưng được nhắc đến từ liên kết bên ngoài hoặc nguồn khác, công cụ tìm kiếm vẫn có thể biết URL và đôi khi hiển thị URL mà không có nội dung được crawl. Nếu cần loại trang khỏi chỉ mục, thường phải cho crawler truy cập để đọc `noindex` hoặc dùng cơ chế xóa/phân quyền phù hợp. Không chặn URL bằng robots.txt rồi kỳ vọng crawler đọc được meta robots.

### 1.3. Phạm vi áp dụng theo origin

Tệp phải nằm ở đường dẫn gốc:

```text
https://www.example.com/robots.txt
```

Một tệp chỉ áp dụng cho origin tương ứng. Ví dụ:

- `https://example.com/robots.txt` không tự động áp dụng cho `https://www.example.com/`.
- `http://example.com/robots.txt` không phải tệp của phiên bản HTTPS.
- `https://shop.example.com/robots.txt` có phạm vi riêng với `https://www.example.com/`.
- Khác cổng kết nối cũng tạo origin khác.

Vì vậy, khi website có nhiều subdomain hoặc cả HTTP/HTTPS, cần xác định origin chuẩn và cấu hình robots tương ứng trên từng host cần quản lý.

## 2. Cấu trúc cơ bản của robots.txt

Một tệp robots.txt gồm các nhóm quy tắc. Mỗi nhóm bắt đầu bằng một hoặc nhiều dòng `User-agent`, tiếp theo là các chỉ thị áp dụng cho crawler tương ứng. Dòng trống phân tách nhóm. Dòng `Sitemap` có thể đặt ngoài nhóm vì nó khai báo vị trí sitemap của website.

Ví dụ cơ bản:

```text
User-agent: *
Disallow: /admin/
Disallow: /cart/
Allow: /cart/help/

Sitemap: https://www.example.com/sitemap_index.xml
```

Trong ví dụ:

- `User-agent: *` áp dụng cho crawler không có nhóm riêng phù hợp.
- `Disallow: /admin/` yêu cầu crawler không truy cập các URL có đường dẫn khớp tiền tố `/admin/`.
- `Disallow: /cart/` áp dụng cho vùng giỏ hàng.
- `Allow: /cart/help/` tạo ngoại lệ cụ thể cho đường dẫn trợ giúp trong vùng giỏ hàng.
- `Sitemap` chỉ ra URL đầy đủ của sitemap index.

Đây chỉ là ví dụ minh họa. Trước khi dùng các đường dẫn như `/admin/` hoặc `/cart/`, phải xác nhận cấu trúc website và mục tiêu thực tế. Nếu khu vực có dữ liệu riêng tư, cần bảo vệ bằng xác thực ở máy chủ.

### 2.1. Quy tắc định dạng

- Tệp văn bản nên được lưu bằng UTF-8.
- Mỗi chỉ thị nằm trên một dòng.
- Dùng dòng trống để phân tách các nhóm user-agent.
- Dùng `#` để ghi chú; phần sau dấu `#` trên dòng được xem là bình luận.
- Tên trường và chỉ thị thường được parser nhận diện không phân biệt chữ hoa/chữ thường; đường dẫn URL cần khớp đúng cách viết, bao gồm chữ hoa/chữ thường.
- Không viết cú pháp regex tùy ý; robots.txt không phải ngôn ngữ biểu thức chính quy đầy đủ.
- Chỉ dùng các chỉ thị mà crawler mục tiêu hỗ trợ.

Ví dụ có chú thích:

```text
# Quy tắc chung cho crawler
User-agent: *
Disallow: /internal-search/
Disallow: /preview/

# Khai báo sitemap
Sitemap: https://www.example.com/sitemap.xml
```

### 2.2. Nhóm user-agent và dòng trống

Các dòng `User-agent` liên tiếp trước chỉ thị được xem là cùng một nhóm. Ví dụ:

```text
User-agent: Googlebot
User-agent: Bingbot
Disallow: /preview/
```

Nhóm này áp dụng cùng quy tắc `Disallow` cho cả hai crawler. Nếu đặt một dòng trống rồi viết `User-agent` mới, nhóm tiếp theo bắt đầu.

Không đặt một chỉ thị `Disallow` giữa các dòng user-agent nếu muốn các dòng đó cùng nhóm; quy tắc phải đi sau các dòng khai báo user-agent liên tiếp.

## 3. Thiết kế quy tắc User-agent

`User-agent` xác định crawler mà nhóm quy tắc hướng đến. Giá trị thường là tên sản phẩm crawler, ví dụ `Googlebot`, `Googlebot-Image` hoặc `Bingbot`, thay vì toàn bộ chuỗi user-agent của trình duyệt.

### 3.1. User-agent cụ thể

Ví dụ:

```text
User-agent: Googlebot
Disallow: /preview/

User-agent: Bingbot
Disallow: /temporary/
```

Nhóm đầu dành cho Googlebot; nhóm thứ hai dành cho Bingbot. Cần xác minh tên token và hành vi parser theo tài liệu của crawler thực tế.

### 3.2. User-agent mặc định `*`

`*` đại diện cho mọi crawler không khớp một nhóm cụ thể phù hợp. Ví dụ:

```text
User-agent: *
Disallow: /internal-search/
```

Đây là cách đặt quy tắc chung khi website không cần phân biệt từng crawler.

### 3.3. Kết hợp nhóm cụ thể và nhóm chung

Khi có nhóm riêng cho một crawler, không nên mặc định rằng crawler đó sẽ tự động nhận tất cả quy tắc từ nhóm `*`. Cách chọn nhóm và kết hợp các nhóm trùng user-agent có thể phụ thuộc parser của crawler. Với Google, các nhóm khớp cùng một user-agent được kết hợp; nếu có nhóm cụ thể phù hợp thì không nên giả định nhóm `*` sẽ được kế thừa như một cấu hình mặc định bổ sung.

Nếu một quy tắc phải áp dụng cho mọi crawler, hãy thiết kế nhóm rõ ràng và kiểm tra theo crawler mục tiêu. Khi cần lặp lại quy tắc chung trong các nhóm cụ thể, ưu tiên tính rõ ràng hơn việc rút gọn vài dòng.

Ví dụ:

```text
User-agent: Googlebot
Disallow: /admin/
Disallow: /preview/

User-agent: Bingbot
Disallow: /admin/

User-agent: *
Disallow: /admin/
```

Ví dụ này lặp lại quy tắc `/admin/` để thể hiện rõ phạm vi. Nếu website cần cùng quy tắc cho nhiều crawler, có thể đặt nhiều dòng user-agent liên tiếp trong một nhóm.

### 3.4. Crawler hình ảnh hoặc tài nguyên chuyên biệt

Một số công cụ tìm kiếm có crawler riêng cho hình ảnh, video, tin tức hoặc tài nguyên. Chỉ tạo nhóm riêng khi có yêu cầu thực tế và đã hiểu tác động.

Ví dụ, chặn crawler hình ảnh có thể ảnh hưởng khả năng phát hiện hình ảnh trong tìm kiếm hình ảnh. Không nên chặn chỉ vì muốn giảm một ít request mà chưa đo mức độ sử dụng và lợi ích của tài nguyên.

### 3.5. Không tin rằng mọi bot đều tuân thủ

Robots Exclusion Protocol là cơ chế hướng dẫn crawler hợp tác. Bot độc hại hoặc scraper có thể bỏ qua quy tắc. Không đưa thông tin bí mật, đường dẫn nhạy cảm hoặc dữ liệu cá nhân vào robots.txt với suy nghĩ rằng chỉ thị sẽ bảo vệ chúng.

## 4. Dùng Disallow đúng mục tiêu

`Disallow` yêu cầu crawler không truy cập những URL có đường dẫn khớp quy tắc trong nhóm tương ứng.

### 4.1. Chặn một đường dẫn cụ thể hoặc một vùng

```text
User-agent: *
Disallow: /internal-search/
Disallow: /preview/
Disallow: /account/settings/
```

Các quy tắc trên khớp những URL bắt đầu bằng các đường dẫn tương ứng. Ví dụ `/preview/draft-1/` khớp `/preview/`; `/preview-old/` không nhất thiết khớp cùng tiền tố nếu quy tắc kết thúc bằng dấu `/` sau `preview`.

Nếu muốn chặn một đường dẫn cụ thể, có thể ghi đường dẫn đó mà không thêm phần mở rộng không cần thiết. Luôn kiểm tra URL thực tế và cách crawler chuẩn hóa đường dẫn.

### 4.2. Chặn toàn bộ website

```text
User-agent: *
Disallow: /
```

Quy tắc này yêu cầu crawler không truy cập bất kỳ đường dẫn nào trên origin. Nó có thể phù hợp trong môi trường thử nghiệm riêng tư khi website không được crawl, nhưng rất nguy hiểm nếu triển khai nhầm lên production.

Môi trường staging nên được bảo vệ bằng xác thực hoặc kiểm soát mạng. Không dựa riêng vào robots.txt để giữ nội dung thử nghiệm bí mật.

### 4.3. Chặn URL có tham số

Các URL lọc, sắp xếp, tìm kiếm hoặc session có thể tạo ra số lượng biến thể lớn. Có thể dùng mẫu đường dẫn để hạn chế một số nhóm URL khi crawler hỗ trợ:

```text
User-agent: *
Disallow: /*?sort=
Disallow: /*&sort=
Disallow: /*?session=
```

Đây chỉ là ví dụ cho các tham số cụ thể. Cần kiểm tra thứ tự tham số, cách mã hóa URL và trường hợp tham số xuất hiện đầu tiên hay ở vị trí sau. Nếu quy tắc không bao phủ hết biến thể, không nên giả định mọi URL lọc đã bị chặn.

Trước khi chặn URL tham số, xác định có tổ hợp bộ lọc nào thực sự đáp ứng nhu cầu tìm kiếm và cần được crawl/index không. Đừng chặn toàn bộ bộ lọc nếu một số landing page có giá trị.

### 4.4. Không chặn tài nguyên cần để render

Chặn CSS, JavaScript hoặc ảnh quan trọng có thể khiến crawler không nhìn thấy trang như người dùng. Không nên Disallow toàn bộ `/assets/`, `/static/` hoặc thư mục tương tự nếu chúng chứa tài nguyên cần thiết cho nội dung và giao diện.

Kiểm tra HTML render, tài nguyên được tải và các URL thực tế trước khi chặn. Nếu mục tiêu chỉ là không lập chỉ mục một tài nguyên cụ thể, hãy cân nhắc chỉ thị phù hợp thay vì chặn crawl một cách rộng rãi.

## 5. Dùng Allow để tạo ngoại lệ

`Allow` cho phép crawler truy cập một đường dẫn cụ thể dù đường dẫn đó nằm trong vùng bị `Disallow` theo một quy tắc khác.

Ví dụ:

```text
User-agent: *
Disallow: /documents/
Allow: /documents/public-guide.html
```

Ở đây, nhóm yêu cầu chặn `/documents/`, nhưng cho phép đường dẫn cụ thể `/documents/public-guide.html`.

### 5.1. Quy tắc cụ thể hơn được ưu tiên

Crawler phổ biến như Google chọn quy tắc khớp cụ thể nhất (đường dẫn khớp dài hơn) khi có nhiều quy tắc phù hợp. Nếu quy tắc `Allow` và `Disallow` có độ cụ thể tương đương, Google ưu tiên `Allow`.

Ví dụ:

```text
User-agent: *
Disallow: /private/
Allow: /private/help/
```

`/private/` bị chặn, còn `/private/help/` là ngoại lệ cụ thể hơn. Hành vi chi tiết có thể khác giữa các crawler; hãy kiểm tra parser của crawler quan trọng với website.

### 5.2. Dùng Allow để mở tài nguyên cần thiết

Nếu có lý do chính đáng để chặn phần lớn một thư mục nhưng vẫn cần cho crawler truy cập một số tài nguyên, `Allow` có thể tạo ngoại lệ. Tuy nhiên, trước tiên hãy xem có thể thiết kế lại đường dẫn hoặc quy tắc đơn giản hơn không.

Ví dụ:

```text
User-agent: *
Disallow: /assets/private/
Allow: /assets/private/site.css
```

Chỉ dùng ví dụ này nếu `site.css` thực sự nằm trong thư mục đó và cần được crawler truy cập. Không tạo ngoại lệ giả định hoặc dựa trên tên thư mục mà chưa kiểm tra cấu trúc website.

### 5.3. Tránh quy tắc xung đột khó đọc

Nhiều dòng `Allow` và `Disallow` chồng lấn có thể khiến người quản trị khó dự đoán kết quả. Hãy:

- Giữ số lượng quy tắc ở mức cần thiết.
- Dùng đường dẫn cụ thể, dễ hiểu.
- Ghi chú lý do cho các ngoại lệ quan trọng.
- Kiểm tra URL đại diện cho cả trường hợp bị chặn và được phép.
- Tránh sửa một dòng rộng mà không đánh giá các ngoại lệ hiện có.

## 6. Wildcard và ký hiệu kết thúc

Wildcard giúp mô tả mẫu URL thay vì phải liệt kê từng biến thể. Tuy nhiên, robots.txt không hỗ trợ toàn bộ cú pháp regex.

### 6.1. Dấu `*`

`*` đại diện cho chuỗi ký tự bất kỳ trong phần URL được so khớp, theo cách parser hỗ trợ.

Ví dụ:

```text
User-agent: *
Disallow: /*?sort=
Disallow: /private/*/export/
```

- `/*?sort=` nhắm đến URL có chuỗi truy vấn bắt đầu bằng `sort` sau dấu `?`.
- `/private/*/export/` nhắm đến đường dẫn có một phần bất kỳ giữa `/private/` và `/export/`.

Các ví dụ cần được kiểm tra với thứ tự tham số và URL thực tế. Không giả định dấu `*` có ý nghĩa giống hệt trong mọi công cụ hoặc mọi ngữ cảnh.

### 6.2. Dấu `$`

`$` đánh dấu điểm kết thúc của mẫu URL. Ví dụ:

```text
User-agent: *
Disallow: /*.pdf$
```

Quy tắc này nhắm đến URL kết thúc bằng `.pdf`. URL có phần truy vấn phía sau phần mở rộng có thể không khớp theo cách người viết mong đợi; hãy kiểm tra các biến thể có query string.

### 6.3. Wildcard không phải regex

Không nên viết các mẫu như:

```text
# Không phải cú pháp regex chuẩn của robots.txt
Disallow: /product/[0-9]+/
Disallow: /category/(red|blue)/
```

Các dấu ngoặc, lớp ký tự và toán tử regex không tự động hoạt động như trong biểu thức chính quy. Nếu cần kiểm soát một nhóm URL, hãy dùng tiền tố đường dẫn, `*`, `$` trong phạm vi được hỗ trợ hoặc thiết kế lại URL.

### 6.4. Ký tự đặc biệt, query string và chữ hoa/chữ thường

Khi viết quy tắc cho URL có tham số:

- Phân biệt tham số xuất hiện đầu tiên sau `?` và tham số nối tiếp bằng `&`.
- Xem xét thứ tự tham số có thể thay đổi.
- Kiểm tra URL đã mã hóa (percent-encoding) và biến thể chữ hoa/chữ thường.
- Đừng giả định đường dẫn `/Category/` và `/category/` là một.
- Kiểm tra dấu `/` cuối đường dẫn và các biến thể không có dấu này.

Path matching thường phân biệt chữ hoa/chữ thường. Hãy thử các URL mẫu thay vì chỉ đọc quy tắc bằng mắt.

## 7. Khai báo sitemap trong robots.txt

Dòng `Sitemap` thông báo vị trí sitemap XML để crawler có thể khám phá danh sách URL. Có thể khai báo sitemap index hoặc sitemap đơn.

Ví dụ:

```text
User-agent: *
Disallow: /internal-search/

Sitemap: https://www.example.com/sitemap_index.xml
```

### 7.1. Dùng URL đầy đủ

Khai báo sitemap bằng URL tuyệt đối, bao gồm giao thức và host:

```text
Sitemap: https://www.example.com/sitemap.xml
```

Không chỉ ghi `/sitemap.xml` nếu crawler cần một URL đầy đủ theo cú pháp khai báo. Đảm bảo sitemap có thể truy cập, trả phản hồi thành công và không bị chặn ngoài ý muốn.

### 7.2. Khai báo sitemap index

Website lớn thường chia sitemap theo loại nội dung hoặc nhóm URL và dùng một sitemap index để trỏ đến các sitemap con.

```text
Sitemap: https://www.example.com/sitemap_index.xml
```

Crawler có thể đọc sitemap index rồi phát hiện các sitemap con. Nếu có nhiều sitemap độc lập, có thể khai báo nhiều dòng `Sitemap`:

```text
Sitemap: https://www.example.com/sitemap-products.xml
Sitemap: https://www.example.com/sitemap-articles.xml
Sitemap: https://www.example.com/sitemap-images.xml
```

### 7.3. Sitemap không thay thế liên kết nội bộ

Sitemap hỗ trợ khám phá URL nhưng không cho biết đầy đủ mối quan hệ ngữ cảnh và mức độ hữu ích giữa các trang như liên kết nội bộ. Trang quan trọng vẫn cần đường dẫn từ điều hướng, hub hoặc nội dung liên quan.

Đừng dựa vào sitemap để bù cho cấu trúc website không có liên kết đến trang đích. Crawler có thể phát hiện URL từ sitemap nhưng người dùng vẫn cần đường đi rõ ràng.

### 7.4. Chọn URL đưa vào sitemap

Sitemap nên tập trung vào URL chuẩn mà website muốn công cụ tìm kiếm xem xét lập chỉ mục. Trước khi thêm URL, kiểm tra:

- URL trả trạng thái thành công và không chuyển hướng không cần thiết.
- Nội dung có giá trị và được phép lập chỉ mục.
- Canonical trỏ đến URL chuẩn dự kiến.
- URL không bị `noindex`.
- URL không bị chặn crawl trong robots.txt nếu crawler cần đọc nội dung/chỉ thị.
- URL không phải biến thể tham số hoặc phiên bản trùng lặp không có giá trị.
- `lastmod` phản ánh thay đổi nội dung đáng kể nếu trường này được sử dụng.

Sitemap không bảo đảm URL sẽ được crawl hoặc index. Nó là tín hiệu khám phá và cung cấp thông tin cấu trúc cho crawler.

## 8. Thiết kế robots.txt theo nhóm URL thực tế

Không nên bắt đầu bằng cách chặn hàng loạt thư mục theo tên. Hãy lập danh sách nhóm URL, mục tiêu tìm kiếm, khả năng truy cập và trạng thái index mong muốn.

### 8.1. Trang quản trị và tài khoản

Các vùng quản trị hoặc tài khoản thường không phải landing page SEO. Có thể cân nhắc hạn chế crawl, nhưng dữ liệu riêng tư phải được bảo vệ bằng xác thực và phân quyền. Robots.txt là tệp công khai, nên các đường dẫn được liệt kê thậm chí có thể tiết lộ cấu trúc nội bộ.

### 8.2. Tìm kiếm nội bộ và URL lọc

Trang kết quả tìm kiếm nội bộ và tổ hợp bộ lọc có thể tạo ra vô số URL. Cần phân biệt:

- URL lọc có nhu cầu tìm kiếm và nội dung hữu ích.
- URL lọc chỉ thay đổi cách sắp xếp hoặc hiển thị.
- URL chứa session, tracking hoặc tham số kỹ thuật.
- URL tìm kiếm tự do do người dùng nhập.

Chỉ hạn chế nhóm URL thực sự không cần crawl. Nếu chặn toàn bộ thư mục hoặc tham số quá rộng, có thể chặn luôn landing page có giá trị. Với trang cần `noindex`, crawler phải truy cập được để đọc chỉ thị.

### 8.3. Giỏ hàng và checkout

Các URL theo phiên hoặc trạng thái giao dịch thường không cần lập chỉ mục. Không đưa chúng vào sitemap. Bảo vệ thông tin đơn hàng và thanh toán bằng cơ chế bảo mật của ứng dụng. Quy tắc robots có thể hỗ trợ quản lý crawl nhưng không được coi là biện pháp bảo vệ dữ liệu.

### 8.4. Tài nguyên CSS, JavaScript và hình ảnh

Không chặn các tài nguyên cần thiết để hiển thị nội dung hoặc hiểu bố cục trang. Nếu website sử dụng thư mục tài nguyên chung cho cả nội dung công khai và riêng tư, nên tách đường dẫn hoặc thiết kế quy tắc cụ thể hơn.

### 8.5. File tải xuống

Nếu tài liệu PDF hoặc file khác có giá trị tìm kiếm, đừng chặn chỉ vì đó không phải HTML. Nếu mục tiêu là không lập chỉ mục tài liệu, cân nhắc `X-Robots-Tag: noindex` trên phản hồi phù hợp và bảo đảm crawler có thể truy cập để đọc header.

## 9. Ví dụ cấu hình tổng hợp

Ví dụ dưới đây minh họa cách tổ chức một tệp cho website nội dung và thương mại điện tử. Các đường dẫn cần được thay bằng cấu trúc thật và kiểm thử trước khi triển khai.

```text
# Quy tắc chung cho crawler
User-agent: *
Disallow: /internal-search/
Disallow: /preview/
Disallow: /cart/
Disallow: /checkout/
Disallow: /*?session=

# Ngoại lệ công khai trong vùng cart
Allow: /cart/help/

# Quy tắc riêng cho crawler hình ảnh
User-agent: Googlebot-Image
Disallow: /images/
Allow: /images/public/

# Khai báo sitemap index
Sitemap: https://www.example.com/sitemap_index.xml
```

Lưu ý khi đọc ví dụ:

- Nhóm `*` áp dụng cho crawler không khớp nhóm cụ thể.
- Nhóm `Googlebot-Image` là nhóm riêng; không giả định mọi quy tắc từ `*` sẽ tự động được kết hợp với nhóm cụ thể này. Trong ví dụ, crawler hình ảnh bị chặn ở `/images/` nhưng được phép truy cập `/images/public/`. Nếu cần áp dụng các giới hạn chung như `/preview/` hoặc `/internal-search/` cho crawler này, hãy khai báo rõ trong nhóm tương ứng.
- `Allow: /cart/help/` là ngoại lệ trong vùng `/cart/` theo cách xử lý của crawler hỗ trợ `Allow`.
- Quy tắc tham số `session` cần được kiểm tra theo cách website tạo URL thực tế.
- Việc chặn `/cart/` không bảo vệ dữ liệu giỏ hàng; ứng dụng vẫn phải kiểm tra quyền và phiên người dùng.
- Nếu crawler cần truy cập ảnh công khai, không được có quy tắc khác vô tình chặn các đường dẫn ảnh đó.

Với một cấu hình production, nên tránh trộn quá nhiều quy tắc không liên quan. Chia nhóm theo mục đích, ghi chú ngắn và giữ cấu hình có thể kiểm tra.

## 10. Kiểm tra robots.txt trước khi triển khai

Một lỗi robots.txt có thể ảnh hưởng hàng loạt URL. Cần kiểm tra cả cú pháp lẫn kết quả khớp của các URL mẫu.

### 10.1. Kiểm tra URL tệp

Mở URL robots trên đúng origin:

```text
https://www.example.com/robots.txt
```

Kiểm tra:

- Tệp tồn tại và có thể truy cập công khai.
- Máy chủ trả trạng thái HTTP phù hợp.
- Nội dung là văn bản thuần, không phải trang HTML lỗi hoặc trang đăng nhập.
- Không có redirect vòng lặp hoặc chuyển hướng đến host không mong muốn.
- Nội dung mới đã được triển khai trên tất cả origin cần quản lý.

### 10.2. Kiểm tra quy tắc bằng URL mẫu

Với mỗi nhóm quy tắc, chuẩn bị ít nhất:

- Một URL dự kiến bị chặn.
- Một URL dự kiến được phép.
- Một URL nằm gần ranh giới của mẫu.
- Một URL có query string hoặc ký tự đặc biệt nếu có.
- Một URL quan trọng không được phép chặn nhầm.

Ví dụ cho cấu hình:

```text
User-agent: *
Disallow: /preview/
Allow: /preview/public-guide.html
```

| URL thử | Kết quả mong đợi với parser hỗ trợ Allow/Disallow |
| --- | --- |
| `/preview/draft.html` | Bị chặn. |
| `/preview/public-guide.html` | Được phép theo quy tắc cụ thể hơn. |
| `/guides/preview.html` | Không khớp tiền tố `/preview/`. |

Không chỉ kiểm tra trang chủ. Hãy thử URL sâu, URL có tham số và tài nguyên quan trọng.

### 10.3. Kiểm tra theo user-agent

Một URL có thể được phép với crawler này nhưng bị chặn với crawler khác. Cần kiểm tra đúng token user-agent và cách parser áp dụng nhóm cụ thể, nhóm chung và nhiều nhóm khớp.

Gửi request với chuỗi user-agent giả lập chỉ kiểm tra cách website phản hồi theo chuỗi đó; nó không chứng minh crawler thật sẽ truy cập được. WAF, DNS, TLS, rate limit và xác minh bot có thể tạo kết quả khác.

### 10.4. Kiểm tra sau triển khai

- Mở lại tệp trên production sau khi deploy.
- So sánh với phiên bản đã duyệt.
- Crawl lại các URL đại diện.
- Kiểm tra Search Console hoặc công cụ tương ứng để phát hiện URL bị chặn ngoài ý muốn.
- Theo dõi log crawler và yêu cầu robots.txt.
- Kiểm tra sitemap được khai báo và có thể tải.

Robots.txt có thể được crawler cache trong một khoảng thời gian. Vì vậy, thay đổi không nhất thiết được áp dụng tức thì ở mọi crawler; hãy theo dõi trạng thái sau khi triển khai.

## 11. Các lỗi thường gặp khi thiết kế robots.txt

- **Disallow toàn bộ website trên production:** làm crawler không thể truy cập nội dung quan trọng.
- **Chặn nhầm thư mục CSS/JS/ảnh:** làm crawler thiếu tài nguyên cần để render.
- **Dùng robots.txt để bảo mật:** để lộ URL và không ngăn bot không tuân thủ.
- **Dùng Disallow để loại URL khỏi index:** URL vẫn có thể được biết đến qua nguồn khác.
- **Chặn URL rồi đặt noindex bên trong:** crawler không đọc được chỉ thị noindex.
- **Không hiểu phạm vi origin:** sửa robots của `www` nhưng quên subdomain hoặc giao thức khác.
- **Giả định nhóm `*` luôn kết hợp với nhóm cụ thể:** quy tắc không áp dụng như dự kiến cho crawler riêng.
- **Dùng wildcard như regex:** tạo mẫu không có ý nghĩa với parser.
- **Bỏ qua thứ tự query parameter:** một số biến thể lọt qua hoặc URL có giá trị bị chặn.
- **Không dùng Allow cho ngoại lệ cần thiết:** đường dẫn công khai nằm trong vùng bị Disallow.
- **Chặn trang phân trang hoặc trang lọc có giá trị:** làm crawler khó khám phá nội dung sâu.
- **Đưa URL không chuẩn vào sitemap:** tạo tín hiệu mâu thuẫn với canonical và liên kết nội bộ.
- **Khai báo sitemap tương đối hoặc sai host:** crawler không lấy được tệp mong muốn.
- **Cho rằng sitemap bảo đảm index:** nhầm lẫn giữa khám phá URL và quyết định lập chỉ mục.
- **Không kiểm tra sau deploy:** một lỗi nhỏ có thể tác động hàng loạt URL.

## 12. Quy trình thiết kế và quản lý robots.txt

### Bước 1: Lập bản đồ URL

Nhóm URL theo chức năng: nội dung, sản phẩm, danh mục, tài khoản, tìm kiếm, lọc, thanh toán, API và tài nguyên tĩnh. Ghi nhận URL nào có nhu cầu tìm kiếm và URL nào chỉ phục vụ thao tác.

### Bước 2: Xác định mục tiêu cho từng nhóm

Phân biệt cần crawl, cần index, không cần index, cần bảo mật hay chỉ cần hợp nhất URL. Không dùng một quy tắc robots cho các mục tiêu khác nhau.

### Bước 3: Chọn user-agent

Quyết định dùng nhóm chung `*` hay nhóm riêng cho crawler cụ thể. Chỉ tách nhóm khi có yêu cầu rõ ràng và đã hiểu cách kết hợp quy tắc.

### Bước 4: Viết Disallow/Allow đơn giản

Ưu tiên tiền tố đường dẫn dễ hiểu. Chỉ dùng wildcard và `$` khi cần, có URL thử và đã xác nhận parser hỗ trợ.

### Bước 5: Khai báo sitemap

Thêm URL tuyệt đối của sitemap hoặc sitemap index. Kiểm tra các URL trong sitemap là URL chuẩn, truy cập được và không có chỉ thị mâu thuẫn.

### Bước 6: Kiểm thử trước phát hành

Kiểm tra cú pháp, URL bị chặn/được phép, ngoại lệ, query string, tài nguyên render và phạm vi origin. Có người khác rà soát quy tắc có nguy cơ chặn diện rộng.

### Bước 7: Triển khai có kiểm soát

Lưu bản cũ, triển khai thay đổi, mở lại tệp trên production và crawl lại các URL mẫu. Với thay đổi lớn, chia nhỏ theo nhóm để dễ xác định tác động.

### Bước 8: Theo dõi và cập nhật

Theo dõi crawl, index, log, sitemap và lỗi phát hiện sau triển khai. Cập nhật quy tắc khi cấu trúc URL, sản phẩm hoặc chiến lược nội dung thay đổi.

## 13. Checklist nghiệm thu robots.txt và sitemap

### Phạm vi và user-agent

- [ ] Xác định đúng origin, giao thức, host và cổng.
- [ ] Tệp nằm tại `/robots.txt` của origin tương ứng.
- [ ] User-agent là token crawler phù hợp, không phải chuỗi trình duyệt tùy tiện.
- [ ] Các nhóm và dòng trống được tổ chức đúng.
- [ ] Không giả định nhóm `*` tự động kết hợp với nhóm riêng.
- [ ] Chỉ thị chung và ngoại lệ được ghi rõ mục tiêu.

### Allow, Disallow và wildcard

- [ ] Mỗi Disallow gắn với nhóm URL thực sự cần hạn chế.
- [ ] Không chặn URL quan trọng, tài nguyên render hoặc landing page có giá trị.
- [ ] Allow mở đúng ngoại lệ và được kiểm tra với quy tắc cụ thể hơn.
- [ ] Wildcard `*` và `$` được dùng đúng cú pháp parser hỗ trợ.
- [ ] Đã thử URL có query string, thứ tự tham số và chữ hoa/chữ thường.
- [ ] Không dùng robots.txt như cơ chế bảo mật hoặc lệnh noindex.

### Sitemap

- [ ] Sitemap được khai báo bằng URL tuyệt đối.
- [ ] Sitemap hoặc sitemap index tải được và trả nội dung XML hợp lệ.
- [ ] URL trong sitemap là URL chuẩn, có giá trị và được phép index.
- [ ] Không có URL redirect, noindex hoặc bị chặn crawl ngoài ý muốn.
- [ ] `lastmod` phản ánh cập nhật thực tế nếu được sử dụng.
- [ ] Liên kết nội bộ vẫn giúp người dùng và crawler khám phá nội dung.

### Triển khai và giám sát

- [ ] Đã kiểm tra robots trên staging và production.
- [ ] Đã thử URL dự kiến bị chặn, được phép và ngoại lệ.
- [ ] Đã kiểm tra bằng user-agent/công cụ phù hợp.
- [ ] Có bản sao cấu hình trước thay đổi và người chịu trách nhiệm.
- [ ] Đã kiểm tra log, crawl và trạng thái index sau triển khai.
- [ ] Có quy trình hoàn tác nếu quy tắc chặn nhầm URL quan trọng.

## Kết luận

`robots.txt` cần được thiết kế từ bản đồ URL và mục tiêu crawl thực tế. `User-agent` xác định crawler nhận quy tắc; `Disallow` hạn chế đường dẫn; `Allow` tạo ngoại lệ; wildcard `*` và ký hiệu `$` giúp mô tả mẫu URL trong phạm vi parser hỗ trợ; `Sitemap` khai báo vị trí sitemap XML. Các chỉ thị phải được kiểm tra theo đúng origin, user-agent, query string và URL đại diện. Sitemap hỗ trợ khám phá URL chuẩn nhưng không bảo đảm index, còn robots.txt không bảo mật dữ liệu và không thay thế `noindex`, canonical hay xác thực. Quản lý tốt các quy tắc này giúp crawler tiếp cận nội dung quan trọng và giảm rủi ro chặn nhầm website.
