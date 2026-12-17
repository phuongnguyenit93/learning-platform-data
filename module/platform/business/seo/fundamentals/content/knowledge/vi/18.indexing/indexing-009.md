## Chọn giữa ẩn tạm thời, xóa tài nguyên, giới hạn truy cập và gỡ URL lâu dài khỏi tìm kiếm

Khi một trang hoặc tài nguyên không nên tiếp tục xuất hiện trong kết quả tìm kiếm, cần xác định rõ mục tiêu trước khi chọn biện pháp. Có trường hợp chỉ cần ẩn URL trong vài ngày để xử lý khẩn cấp; có trường hợp nội dung phải bị xóa khỏi website; có trường hợp tài liệu vẫn cần tồn tại nhưng chỉ dành cho người được cấp quyền; và có trường hợp trang vẫn hữu ích với người dùng nhưng không nên xuất hiện trong công cụ tìm kiếm.

Bốn mục tiêu này tương ứng với những cách xử lý khác nhau: dùng công cụ ẩn tạm thời của công cụ tìm kiếm, xóa tài nguyên và trả mã HTTP phù hợp, giới hạn truy cập bằng xác thực hoặc quyền truy cập, hoặc dùng chỉ thị noindex để yêu cầu gỡ URL khỏi chỉ mục. Chọn sai cách có thể khiến nội dung vẫn xuất hiện trong tìm kiếm, bị người dùng truy cập ngoài ý muốn hoặc biến mất khỏi kết quả rồi xuất hiện trở lại sau khi yêu cầu tạm thời hết hạn.

Bài học này giúp phân biệt các lựa chọn, hiểu thời hạn và giới hạn của công cụ, chọn phương thức theo trạng thái nội dung, xử lý URL và tài nguyên tĩnh, kiểm tra phản hồi máy chủ, phối hợp với robots.txt, sitemap và canonical, rồi xác minh kết quả sau khi công cụ tìm kiếm thu thập lại. Mục tiêu là xử lý đúng nguồn nội dung và duy trì trạng thái mong muốn một cách nhất quán.

## 1. Bốn mục tiêu cần phân biệt

Trước khi thao tác, hãy trả lời câu hỏi: điều gì cần xảy ra với tài nguyên sau khi xử lý?

| Mục tiêu | Tình trạng nội dung tại website | Kết quả mong muốn trên tìm kiếm | Phương thức chính |
|---|---|---|---|
| Ẩn tạm thời | Nội dung vẫn còn hoặc đang chờ xử lý. | Tạm thời không hiển thị URL hoặc snippet trong một công cụ tìm kiếm. | Công cụ Removals/Block URLs của công cụ tìm kiếm. |
| Xóa tài nguyên | Nội dung không còn được cung cấp. | URL bị gỡ sau khi crawler xác nhận tài nguyên đã biến mất. | Xóa nội dung/tệp và trả 404 hoặc 410. |
| Giới hạn truy cập | Nội dung vẫn tồn tại nhưng chỉ dành cho người được phép. | Crawler và người không có quyền không thể xem nội dung. | Đăng nhập, xác thực và phân quyền ở máy chủ. |
| Gỡ URL lâu dài khỏi chỉ mục | Nội dung vẫn có thể công khai cho người dùng. | Trang không còn xuất hiện trong chỉ mục tìm kiếm. | Meta robots noindex hoặc HTTP X-Robots-Tag: noindex. |

Các phương thức có thể được phối hợp. Ví dụ, khi cần ẩn ngay một trang trong lúc chuẩn bị xóa, có thể gửi yêu cầu ẩn tạm thời rồi xóa trang và trả 404/410. Khi một tài liệu cần giữ cho khách hàng đã đăng nhập, giới hạn truy cập mới là biện pháp phù hợp; công cụ ẩn tìm kiếm chỉ có thể hỗ trợ giảm hiển thị trong thời gian xử lý.

## 2. Cây quyết định chọn phương thức

Hãy xác định trạng thái thực tế của nội dung:

1. Nội dung cần biến mất ngay trong khi đội ngũ đang xử lý? Dùng công cụ ẩn tạm thời của công cụ tìm kiếm mục tiêu, sau đó hoàn tất biện pháp lâu dài.
2. Nội dung không còn cần tồn tại trên website? Xóa tài nguyên và trả 404 hoặc 410.
3. Nội dung vẫn cần cho nhân viên, khách hàng hoặc thành viên có quyền? Bảo vệ bằng xác thực và phân quyền.
4. Nội dung vẫn công khai cho người dùng nhưng không nên xuất hiện trên kết quả tìm kiếm? Cho phép crawler truy cập và dùng noindex.
5. Nội dung đã chuyển sang địa chỉ mới có nội dung tương đương? Dùng redirect vĩnh viễn đến URL thay thế phù hợp, cập nhật liên kết và sitemap.

Không nên bắt đầu bằng việc thêm Disallow vào robots.txt. Robots.txt kiểm soát crawl, không phải lệnh gỡ khỏi chỉ mục. Nếu crawler bị chặn trước khi đọc noindex hoặc nhận mã 404/410, nó không thể xác nhận thay đổi theo cách mong muốn.

## 3. Ẩn URL tạm thời bằng công cụ của công cụ tìm kiếm

### 3.1. Khi nào nên dùng?

Ẩn tạm thời phù hợp khi:

- Một trang vừa xuất bản nhầm và cần tạm thời biến mất khỏi kết quả tìm kiếm.
- Một trang đang hiển thị dữ liệu nhạy cảm và đội ngũ cần thời gian xử lý tại nguồn.
- Nội dung đã được sửa nhưng snippet cũ vẫn hiển thị.
- Một thư mục hoặc nhóm URL cần được ẩn nhanh trong khi đang triển khai thay đổi lâu dài.
- Đội ngũ cần giảm khả năng người tìm kiếm truy cập trang trong thời gian xử lý sự cố.

Đây là biện pháp kiểm soát hiển thị trên một công cụ tìm kiếm cụ thể. Nó không xóa trang khỏi máy chủ, không ngăn người dùng mở URL trực tiếp và không tự động áp dụng cho các công cụ tìm kiếm khác.

### 3.2. Google Search Console Removals

Với website đã xác minh quyền sở hữu trong Search Console, công cụ Removals cho phép gửi yêu cầu ẩn URL khỏi Google Search trong khoảng sáu tháng. Yêu cầu thành công thường được xử lý nhanh, nhưng không nên coi thời gian xử lý là bảo đảm tuyệt đối.

Có hai thao tác thường gặp:

- **Temporarily remove URL:** tạm ẩn URL khỏi kết quả Google Search và làm sạch snippet trong thời gian yêu cầu có hiệu lực.
- **Clear snippet in search:** yêu cầu xóa phần mô tả snippet hiện tại trong khi URL có thể vẫn xuất hiện. Khi trang được index lại, Google có thể tạo snippet mới từ nội dung hiện hành.

Yêu cầu ẩn tạm thời không ngăn Googlebot crawl trang. Nếu trang vẫn công khai và có thể truy cập, Google vẫn có thể thu thập nội dung trong thời gian ẩn. Khi thời hạn kết thúc, URL có thể xuất hiện lại nếu không có biện pháp lâu dài.

Khi gửi yêu cầu:

1. Chọn đúng property trong Search Console.
2. Sao chép URL chính xác đang xuất hiện trong kết quả tìm kiếm.
3. Xác định chỉ ẩn URL cụ thể hay toàn bộ URL bắt đầu bằng một prefix.
4. Chọn thao tác ẩn URL hoặc xóa snippet phù hợp.
5. Gửi yêu cầu và theo dõi trạng thái trong lịch sử Removals.
6. Đồng thời triển khai biện pháp tại website nếu mục tiêu là gỡ lâu dài.

Với yêu cầu theo prefix, cần kiểm tra kỹ phạm vi URL có thể khớp. Một prefix quá rộng có thể ẩn nhiều trang vẫn cần xuất hiện. Cũng cần kiểm tra các biến thể URL khác nhau nếu cùng nội dung có thể truy cập qua nhiều địa chỉ.

### 3.3. Bing Webmaster Tools Block URLs

Bing Webmaster Tools có công cụ Block URLs để tạm ẩn URL hoặc thư mục khỏi kết quả Bing và các trải nghiệm Copilot dựa trên chỉ mục Bing. Theo tài liệu công cụ hiện hành, yêu cầu chặn có thời hạn 90 ngày; có thể gia hạn hoặc hoàn tất biện pháp lâu dài trước khi hết hạn.

Chặn tạm thời không xóa nội dung và không tự ngăn Bingbot crawl trang. Nếu hết thời hạn mà website chưa xóa trang, chưa thêm noindex hoặc chưa áp dụng phương thức phù hợp, URL có thể xuất hiện trở lại.

Quy trình cơ bản:

1. Đăng nhập Bing Webmaster Tools bằng tài khoản có quyền quản lý website.
2. Mở khu vực Configuration và Block URLs.
3. Nhập URL hoặc thư mục cần ẩn.
4. Chọn phạm vi chặn và tùy chọn nội dung/cached page phù hợp.
5. Gửi yêu cầu và theo dõi thời hạn trong danh sách yêu cầu.
6. Triển khai biện pháp lâu dài tại website nếu URL không được phép xuất hiện trở lại.

### 3.4. Công cụ tạm thời không thay thế việc sửa nguồn

| Công cụ | Phạm vi | Thời hạn tham khảo | Có xóa nội dung trên website không? |
|---|---|---:|---|
| Google Search Console Removals | Google Search | Khoảng 6 tháng | Không. |
| Bing Webmaster Tools Block URLs | Bing Search và trải nghiệm Copilot dựa trên Bing | 90 ngày | Không. |

Thời hạn là thuộc tính của công cụ và có thể thay đổi theo chính sách sản phẩm. Cần kiểm tra giao diện và tài liệu chính thức tại thời điểm thao tác. Không dùng việc gia hạn liên tục làm chiến lược gỡ bỏ lâu dài.

## 4. Xóa tài nguyên khỏi website

### 4.1. Khi nào nên xóa?

Xóa tài nguyên khi website không còn lý do để cung cấp nội dung đó cho bất kỳ người dùng nào. Ví dụ:

- Bài viết sai hoặc không còn phù hợp và không có nội dung thay thế cần giữ.
- Tệp tải xuống đã hết hiệu lực.
- Trang thử nghiệm hoặc trang nháp đã bị xuất bản nhầm.
- Sản phẩm hoặc dịch vụ đã ngừng và không cần duy trì trang thông tin.
- Hình ảnh hoặc tài liệu được lưu công khai nhưng không còn được phép sử dụng.

Trước khi xóa, kiểm tra liên kết nội bộ, backlink, lưu lượng, chuyển đổi và nhu cầu hỗ trợ. Nếu trang vẫn có giá trị lịch sử hoặc giúp khách hàng hiện tại, có thể giữ lại với thông tin cập nhật thay vì xóa.

### 4.2. Trả mã HTTP phù hợp

Khi tài nguyên không còn tồn tại:

- **404 Not Found:** máy chủ không tìm thấy tài nguyên tại URL.
- **410 Gone:** tài nguyên đã bị gỡ và được xác định là không còn tồn tại.

Hai mã này giúp crawler hiểu trang không còn được cung cấp. Với Google Search, 404 và 410 được xử lý tương tự về việc loại URL khỏi chỉ mục; 410 diễn đạt rõ hơn rằng tài nguyên đã bị gỡ vĩnh viễn. Không cần dùng 410 cho mọi trường hợp nếu 404 phản ánh đúng trạng thái hệ thống.

Điều quan trọng là URL thực sự trả mã trạng thái tương ứng. Một trang hiển thị dòng “Không tìm thấy” nhưng máy chủ vẫn trả 200 có thể bị xem là soft 404 và không truyền đạt đúng trạng thái.

### 4.3. Xóa nội dung HTML

Khi xóa một trang:

1. Gỡ nội dung khỏi hệ thống xuất bản hoặc CMS.
2. Cấu hình URL trả 404 hoặc 410.
3. Xác nhận không có bản cache công khai vẫn trả nội dung cũ.
4. Xóa URL khỏi sitemap.
5. Gỡ hoặc cập nhật liên kết nội bộ đang trỏ đến URL.
6. Kiểm tra các URL biến thể và phiên bản có tham số.
7. Theo dõi crawler truy cập lại và trạng thái index.

Không chuyển mọi trang bị xóa về trang chủ. Redirect đến trang chủ hoặc trang không liên quan có thể gây nhầm lẫn và bị xem là soft 404. Chỉ chuyển hướng khi có trang thay thế thực sự tương đương.

### 4.4. Xóa tệp PDF, hình ảnh và tài nguyên không phải HTML

Với PDF, ảnh, video hoặc tệp tải xuống, cần xóa tệp khỏi vị trí công khai hoặc cấu hình máy chủ trả 404/410. Chỉ xóa liên kết khỏi trang không có nghĩa tệp đã biến mất; người dùng hoặc crawler vẫn có thể truy cập URL tệp trực tiếp.

Kiểm tra:

- URL trực tiếp của tệp.
- Các bản sao ở thư mục hoặc host khác.
- CDN và cache.
- Thumbnail, bản resize hoặc phiên bản nén.
- Các trang HTML nhúng hoặc liên kết đến tệp.

Nếu tệp vẫn phải tồn tại cho người có quyền, hãy giới hạn truy cập thay vì chỉ xóa đường dẫn hiển thị.

## 5. Chuyển hướng khi nội dung đã chuyển địa chỉ

Không phải mọi URL không còn dùng đều nên trả 404/410. Nếu nội dung đã chuyển sang URL mới và có trang thay thế phù hợp, redirect vĩnh viễn có thể là lựa chọn tốt hơn.

Ví dụ:

    /huong-dan-cu/bao-tri-may/
              |
              | 301 hoặc 308
              v
    /huong-dan/bao-tri-may-loc-khong-khi/

Redirect phù hợp khi:

- Nội dung được chuyển sang URL mới.
- Trang mới giải quyết cùng nhu cầu hoặc là tài nguyên thay thế trực tiếp.
- Người dùng cần được đưa đến thông tin tiếp nối.

Sau khi chuyển:

- Cập nhật liên kết nội bộ trỏ thẳng đến URL mới.
- Cập nhật sitemap để chỉ chứa URL chuẩn mới.
- Cập nhật canonical và hreflang nếu có.
- Tránh chuỗi redirect và vòng lặp.
- Kiểm tra URL cũ trả redirect đúng và URL mới trả 200.

Không redirect trang đã xóa sang trang chủ hoặc danh mục rộng chỉ để tránh 404. Nếu không có trang thay thế tương đương, trả 404/410 thường rõ ràng hơn.

## 6. Giới hạn truy cập bằng xác thực và phân quyền

### 6.1. Khi nào cần giới hạn truy cập?

Chọn giới hạn truy cập khi nội dung vẫn cần tồn tại nhưng không dành cho công chúng:

- Tài liệu nội bộ hoặc tài liệu dành cho nhân viên.
- Tài liệu dành cho khách hàng đã đăng nhập.
- Báo cáo, hợp đồng hoặc tài liệu có quyền truy cập theo vai trò.
- Nội dung thành viên hoặc khóa học trả phí.
- Trang quản trị, bản preview và môi trường thử nghiệm.

Đây là lựa chọn về quyền truy cập và bảo mật. Mục tiêu chính là bảo vệ nội dung khỏi người không có quyền, không chỉ làm URL biến mất khỏi kết quả tìm kiếm.

### 6.2. Dùng cơ chế xác thực ở máy chủ

Có thể yêu cầu:

- Đăng nhập bằng tài khoản hợp lệ.
- Xác thực HTTP hoặc session an toàn.
- Kiểm tra quyền theo vai trò hoặc tổ chức.
- Token truy cập có thời hạn khi thực sự cần chia sẻ có kiểm soát.
- Quyền truy cập riêng cho tệp tĩnh và API cung cấp dữ liệu.

Máy chủ phải kiểm tra quyền trên mọi request đến tài nguyên, kể cả khi người dùng biết URL trực tiếp. Không chỉ ẩn nút hoặc gỡ liên kết trên giao diện.

### 6.3. Mã trạng thái và crawler

Trang yêu cầu xác thực có thể trả 401 hoặc chuyển đến trang đăng nhập; trang người dùng không đủ quyền có thể trả 403. Khi crawler không thể truy cập nội dung, nó không thể tiếp tục đọc nội dung như trước và URL có thể bị loại khỏi chỉ mục sau khi công cụ tìm kiếm xử lý lại.

Không nên trả nội dung công khai cho crawler nhưng chặn người dùng thông thường nhằm tạo khác biệt nội dung. Cơ chế bảo vệ phải áp dụng nhất quán theo quyền truy cập.

### 6.4. Kiểm tra các bản sao và cache

Nếu nội dung cần bảo vệ, hãy kiểm tra cả:

- URL trang HTML.
- URL PDF, ảnh và file đính kèm.
- API hoặc endpoint trả dữ liệu.
- CDN, cache reverse proxy và bản cache trình duyệt.
- Bản sao trên subdomain hoặc host khác.
- URL tải xuống được tạo từ hệ thống lưu trữ.

Chỉ đặt mật khẩu ở trang HTML nhưng để tệp đính kèm công khai là chưa đủ. Cần bảo vệ trực tiếp tài nguyên gốc.

## 7. Gỡ URL lâu dài khỏi chỉ mục bằng noindex

### 7.1. Khi nào nên dùng noindex?

Noindex phù hợp khi trang vẫn cần truy cập công khai nhưng không cần xuất hiện trong kết quả tìm kiếm. Ví dụ:

- Trang kết quả tìm kiếm nội bộ.
- Trang lọc hoặc trang tiện ích không có giá trị tìm kiếm độc lập.
- Trang cảm ơn sau khi gửi biểu mẫu.
- Trang nội dung dành cho một luồng sử dụng cụ thể nhưng không phải landing page tìm kiếm.
- Trang bản sao hoặc trang phụ cần duy trì cho người dùng nhưng không cần index.

Không dùng noindex chỉ vì một trang đang xếp hạng thấp. Nếu trang vẫn có giá trị tìm kiếm, hãy cải thiện nội dung, hợp nhất hoặc phân định vai trò trước khi quyết định loại khỏi chỉ mục.

### 7.2. Meta robots noindex cho trang HTML

Đặt chỉ thị trong phần head của trang:

    <meta name="robots" content="noindex">

Nếu chỉ muốn áp dụng cho một crawler cụ thể, có thể dùng token crawler tương ứng theo tài liệu chính thức, nhưng cần xác minh mục tiêu và tránh tạo chỉ thị mâu thuẫn giữa các bot.

Trang cần trả về nội dung và chỉ thị để crawler có thể đọc. Thông thường trang vẫn trả 200, nhưng crawler nhìn thấy noindex và sẽ không giữ trang trong chỉ mục sau khi xử lý lại.

### 7.3. X-Robots-Tag cho tài nguyên không phải HTML

Với PDF, hình ảnh hoặc tệp không có HTML head, có thể dùng HTTP header:

    X-Robots-Tag: noindex

Header cần được máy chủ hoặc CDN trả về trên request trực tiếp đến tài nguyên. Kiểm tra bằng HTTP client vì chỉ nhìn trang chứa liên kết đến tệp sẽ không xác nhận được header của chính tệp.

### 7.4. Crawler phải truy cập được để đọc noindex

Đây là điều kiện quan trọng:

- Không chặn URL bằng robots.txt khi đang chờ crawler đọc noindex.
- Không yêu cầu đăng nhập nếu mục tiêu chỉ là noindex nhưng vẫn muốn công khai nội dung.
- Kiểm tra meta tag trong HTML đã render hoặc header HTTP thực tế.
- Xác nhận không có rule khác ghi đè hoặc tạo tín hiệu trái ngược.

Nếu URL bị Disallow, crawler không thể đọc meta robots trên trang. URL vẫn có thể được biết đến qua liên kết và xuất hiện dưới dạng URL không có thông tin mô tả.

### 7.5. Duy trì noindex sau khi đã được gỡ

Nếu trang vẫn tồn tại và không được phép xuất hiện trong tìm kiếm, giữ noindex ở đó. Nếu bỏ chỉ thị sau khi URL đã biến mất khỏi chỉ mục, crawler có thể index lại trang khi truy cập lần sau.

Không nên xóa URL khỏi sitemap rồi bỏ noindex với hy vọng nó sẽ không được index. Sitemap chỉ là một tín hiệu khám phá; liên kết nội bộ hoặc nguồn bên ngoài vẫn có thể dẫn crawler đến URL.

## 8. Robots.txt không thay thế noindex

Robots.txt và noindex có mục đích khác nhau:

| Cơ chế | Điều khiển | Crawler có đọc nội dung trang không? | Có bảo đảm gỡ khỏi chỉ mục không? |
|---|---|---|---|
| Disallow trong robots.txt | Crawl | Không, nếu URL bị chặn. | Không. URL vẫn có thể xuất hiện nếu công cụ biết địa chỉ. |
| Meta robots noindex | Lập chỉ mục | Có, crawler cần truy cập trang. | Là chỉ thị không index khi crawler đọc và xử lý. |
| X-Robots-Tag: noindex | Lập chỉ mục | Có, crawler cần truy cập tài nguyên và header. | Là chỉ thị không index khi crawler đọc và xử lý. |
| 404/410 | Trạng thái tồn tại của tài nguyên | Crawler nhận phản hồi rằng tài nguyên không còn. | Giúp URL được loại sau khi crawler xác nhận. |
| Xác thực/403 | Quyền truy cập | Người không có quyền không đọc được nội dung. | Có thể khiến nội dung không còn được index sau khi công cụ xử lý lại. |

Nếu mục tiêu là loại URL khỏi tìm kiếm, đừng thêm Disallow trước khi crawler đọc được noindex hoặc trạng thái 404/410. Khi đã chặn crawl, crawler không thể xác nhận nội dung đã thay đổi.

## 9. Canonical không phải công cụ xóa URL

Canonical giúp chỉ ra URL đại diện trong nhóm nội dung trùng hoặc tương tự. Nó không phải lệnh xóa URL ngay lập tức và không bảo đảm công cụ tìm kiếm luôn chọn URL được khai báo.

Dùng canonical khi:

- Có nhiều URL phục vụ cùng nội dung.
- Website muốn hợp nhất tín hiệu về một URL chuẩn.
- Một biến thể cần tồn tại cho người dùng nhưng không nên là phiên bản ưu tiên trong tìm kiếm.

Không dùng canonical thay cho:

- 404/410 khi tài nguyên đã bị xóa.
- Xác thực khi nội dung cần được bảo vệ.
- Noindex khi trang cần ở lại công khai nhưng không xuất hiện trong chỉ mục.
- Redirect khi nội dung đã chuyển vĩnh viễn sang URL thay thế.

Nếu URL cần bị loại khỏi chỉ mục, hãy chọn phương thức phù hợp với mục tiêu thực tế và kiểm tra canonical có tạo tín hiệu trái ngược không.

## 10. Xử lý URL biến thể và bản sao

Một tài nguyên có thể xuất hiện ở nhiều địa chỉ:

- HTTP và HTTPS.
- www và non-www.
- Có hoặc không có dấu slash cuối.
- Chữ hoa và chữ thường.
- URL có tham số tracking hoặc session.
- URL in, AMP cũ, bản mobile hoặc bản tải xuống.
- URL chứa ID hoặc biến thể được tạo từ bộ lọc.

Trước khi gửi yêu cầu ẩn hoặc gỡ lâu dài:

1. Tìm các URL đang xuất hiện trong kết quả tìm kiếm.
2. Xác định các URL thực sự trả về cùng nội dung.
3. Kiểm tra URL canonical và redirect.
4. Chọn phương thức cho từng URL hoặc prefix phù hợp.
5. Xác minh không ẩn nhầm URL chuẩn cần giữ.

Một yêu cầu chỉ nhắm đến một URL cụ thể có thể không bao phủ các biến thể khác. Ngược lại, yêu cầu theo prefix quá rộng có thể ảnh hưởng đến nhiều trang không liên quan.

## 11. Xử lý theo loại tài nguyên

| Loại tài nguyên | Xóa khỏi website | Giữ nhưng không index | Giữ riêng tư |
|---|---|---|---|
| Trang HTML | Xóa và trả 404/410. | Meta robots noindex. | Xác thực, phân quyền. |
| PDF | Gỡ file và trả 404/410. | Header X-Robots-Tag: noindex. | Bảo vệ endpoint/file storage. |
| Hình ảnh | Xóa file và các bản sao công khai. | Header X-Robots-Tag: noindex nếu crawler mục tiêu hỗ trợ và mục tiêu là loại ảnh khỏi index. | Bảo vệ file gốc và CDN. |
| Video/tài liệu tải xuống | Gỡ tài nguyên và trả trạng thái phù hợp. | Header noindex hoặc cơ chế riêng được công cụ hỗ trợ. | Xác thực trên URL tài nguyên. |
| Trang ứng dụng/API | Gỡ endpoint hoặc trả trạng thái phù hợp. | Không công khai endpoint không cần tìm kiếm; kiểm soát index ở response nếu công cụ hỗ trợ. | Xác thực và phân quyền ở máy chủ. |

Với tài nguyên không phải HTML, không thể dựa vào meta tag trong trang HTML chứa liên kết. Chỉ thị cần được áp dụng trên phản hồi HTTP của chính tài nguyên.

## 12. Quy trình xử lý một URL cần ẩn hoặc gỡ

**Bước 1 — Xác định mục tiêu.** Ghi rõ cần ẩn tạm thời, xóa hẳn, bảo vệ quyền truy cập hay giữ công khai nhưng gỡ khỏi chỉ mục.

**Bước 2 — Xác định phạm vi URL.** Thu thập URL chính xác, các biến thể, tệp đính kèm và các trang có nội dung tương đương.

**Bước 3 — Kiểm tra hiện trạng.** Xem URL đang trả mã HTTP nào, có redirect, canonical, robots, noindex và cache hay không.

**Bước 4 — Chọn phương thức tại nguồn.** Xóa tài nguyên, thêm xác thực, thêm noindex hoặc redirect đến trang thay thế tương đương.

**Bước 5 — Dùng công cụ tạm thời nếu cần.** Gửi yêu cầu trên công cụ tìm kiếm mục tiêu khi cần giảm hiển thị nhanh. Ghi lại thời hạn và người chịu trách nhiệm hoàn tất biện pháp lâu dài.

**Bước 6 — Cập nhật cấu trúc website.** Xóa URL khỏi sitemap, cập nhật liên kết nội bộ và xử lý bản sao hoặc URL biến thể.

**Bước 7 — Xác minh phản hồi thực tế.** Dùng GET hoặc kiểm tra URL trực tiếp; xác nhận mã HTTP, meta tag, header, redirect và nội dung.

**Bước 8 — Kiểm tra crawler.** Bảo đảm crawler mục tiêu có thể truy cập để đọc noindex hoặc nhận 404/410; không để robots.txt chặn sai.

**Bước 9 — Theo dõi công cụ tìm kiếm.** Kiểm tra Removals, Block URLs, URL Inspection và báo cáo index theo từng công cụ.

**Bước 10 — Đóng việc.** Ghi nhận trạng thái cuối, thời hạn yêu cầu tạm thời, phương thức lâu dài và bằng chứng kiểm tra.

## 13. Kiểm tra bằng HTTP và HTML

### 13.1. Kiểm tra mã trạng thái

Có thể dùng:

    curl -I https://www.example.com/old-page/

Đối với trang đã xóa, xác nhận phản hồi là 404 hoặc 410. Đối với trang đã chuyển, kiểm tra chuỗi redirect và URL cuối. Đối với tài nguyên cần noindex, xem header HTTP trực tiếp.

### 13.2. Kiểm tra meta robots

Lấy HTML của trang và xác nhận meta tag nằm trong phần head:

    <meta name="robots" content="noindex">

Nếu website dùng JavaScript để chèn meta tag sau khi tải, cần kiểm tra HTML được render và cách crawler mục tiêu xử lý. Cấu hình phía máy chủ hoặc HTML ban đầu thường dễ xác minh hơn.

### 13.3. Kiểm tra X-Robots-Tag

Với PDF hoặc tài nguyên tĩnh:

    curl -I https://www.example.com/files/guide.pdf

Tìm header:

    X-Robots-Tag: noindex

Header phải xuất hiện trên URL của tệp, không chỉ URL trang HTML có liên kết đến tệp.

### 13.4. Kiểm tra xác thực

Mở URL trong cửa sổ không đăng nhập hoặc phiên ẩn danh để xác minh người không có quyền không đọc được nội dung. Kiểm tra cả request trực tiếp đến file, API và các biến thể. Không dùng robots.txt để thay thế bước này.

## 14. Phối hợp sitemap và liên kết nội bộ

Khi một URL đã bị xóa, noindex hoặc chuyển hướng:

- Xóa URL khỏi sitemap nếu nó không còn là URL chuẩn cần index.
- Thêm URL thay thế vào sitemap nếu có trang mới cần được khám phá.
- Cập nhật liên kết nội bộ để trỏ đến trang mới hoặc bỏ liên kết không còn phù hợp.
- Kiểm tra sitemap index và các sitemap con.
- Giữ canonical nhất quán với URL đích.

Việc xóa URL khỏi sitemap không tự gỡ URL khỏi chỉ mục. Nó chỉ loại tín hiệu đề xuất URL đó. Crawler có thể vẫn phát hiện URL qua liên kết nội bộ, backlink hoặc nguồn khác.

Với Bing, IndexNow có thể giúp thông báo URL đã thay đổi hoặc bị xóa để Bing phát hiện sớm hơn. Sitemap được cập nhật cũng là tín hiệu khám phá. Các cơ chế này hỗ trợ phát hiện thay đổi, không thay thế 404/410, noindex hoặc biện pháp tại nguồn.

## 15. Xử lý nội dung nhạy cảm hoặc xuất bản nhầm

Khi nội dung không được phép tiếp tục công khai, ưu tiên xử lý nguồn truy cập trước:

1. Gỡ nội dung hoặc bảo vệ bằng xác thực phù hợp.
2. Kiểm tra các bản sao, tệp tải xuống, API, cache và CDN.
3. Xác minh URL trực tiếp không còn trả nội dung cho người không có quyền.
4. Dùng công cụ ẩn tạm thời của công cụ tìm kiếm liên quan nếu cần giảm hiển thị nhanh.
5. Hoàn tất biện pháp lâu dài và theo dõi crawler xử lý lại.

Ẩn URL trong kết quả tìm kiếm không xóa nội dung trên Internet. Nếu trang vẫn công khai, người biết URL hoặc có liên kết trực tiếp vẫn có thể truy cập. Nếu cần nội dung không còn được công khai, phải xóa hoặc giới hạn truy cập ở máy chủ.

## 16. Khi nào không nên dùng công cụ ẩn tạm thời?

Không cần gửi yêu cầu khẩn cấp cho mọi URL cũ:

- Trang đã trả 404/410 và không có rủi ro hiển thị cần xử lý ngay.
- URL chỉ bị thay đổi cấu trúc và đã có redirect tương đương.
- Trang đã bị noindex và crawler có thể truy cập để đọc chỉ thị.
- Mục tiêu chỉ là chọn phiên bản canonical trong nhóm URL trùng lặp.
- Muốn xóa URL khỏi báo cáo lỗi crawl trong Search Console.
- Muốn xóa nội dung khỏi website hoặc khỏi Internet; công cụ tìm kiếm không thực hiện việc đó.

Google nêu rõ Removals không phải công cụ xử lý crawl error, không thay thế canonicalization và không dùng để gỡ nội dung khỏi các công cụ tìm kiếm khác. Nếu trang đã trả 404, crawler sẽ xử lý khi thu thập lại; không cần yêu cầu ẩn khẩn cấp trừ khi có lý do cụ thể.

## 17. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ gửi yêu cầu ẩn tạm thời | URL có thể xuất hiện lại khi hết hạn. | Hoàn tất biện pháp lâu dài tại website. |
| Chặn URL bằng robots.txt rồi thêm noindex | Crawler không đọc được noindex. | Cho phép crawl để crawler nhận chỉ thị. |
| Xóa liên kết nhưng để trang trả 200 | URL vẫn tồn tại và có thể được index. | Xóa tài nguyên hoặc dùng noindex phù hợp. |
| Hiển thị trang “đã xóa” nhưng trả 200 | Có thể tạo soft 404. | Trả 404/410 nếu tài nguyên không còn. |
| Redirect mọi URL cũ về trang chủ | Người dùng và crawler nhận đích không tương đương. | Chỉ redirect đến trang thay thế thực sự phù hợp. |
| Dùng noindex cho tài liệu cần bảo mật | Nội dung vẫn có thể được truy cập trực tiếp hoặc bởi bot khác. | Dùng xác thực và phân quyền. |
| Chỉ bảo vệ trang HTML, bỏ quên PDF | Tệp vẫn có thể tải trực tiếp. | Bảo vệ URL tệp và CDN. |
| Đưa URL noindex vào sitemap | Tín hiệu website không nhất quán. | Loại URL khỏi sitemap. |
| Chỉ kiểm tra trang trong phiên đã đăng nhập | Không phát hiện người ngoài vẫn truy cập được. | Kiểm tra bằng phiên không có quyền. |
| Không kiểm tra URL biến thể | Một bản sao vẫn xuất hiện trong tìm kiếm. | Kiểm kê và xử lý tất cả URL cùng tài nguyên. |
| Nghĩ rằng noindex có hiệu lực ngay | Trang có thể còn trong kết quả cho đến khi crawler đọc lại. | Theo dõi crawl và trạng thái index. |

## 18. Ví dụ thực hành: trang đã xuất bản nhầm và cần ẩn ngay

Một website vô tình xuất bản trang thông báo nội bộ. Trang đã được Google lập chỉ mục và cần biến mất khỏi kết quả trong lúc đội ngũ xử lý.

### 18.1. Xử lý khẩn cấp

1. Đánh giá nội dung có cần gỡ khỏi truy cập công khai hay không.
2. Nếu nội dung không được phép công khai, gỡ trang hoặc bảo vệ bằng xác thực ngay tại máy chủ.
3. Gửi yêu cầu ẩn URL trong Google Search Console Removals để giảm hiển thị trong thời gian xử lý.
4. Kiểm tra các URL biến thể, bản PDF hoặc bản cache có cùng nội dung.

### 18.2. Hoàn tất lâu dài

Nếu trang không còn cần tồn tại, xóa nội dung và trả 404/410. Nếu tài liệu vẫn cần cho nhân viên, chuyển sang kho tài liệu có xác thực và phân quyền. Xóa URL công khai khỏi sitemap và liên kết nội bộ.

### 18.3. Xác minh

- URL công khai không còn trả nội dung cho người không có quyền.
- Yêu cầu Removals có trạng thái được chấp nhận.
- Crawler có thể xác nhận trạng thái 404/410 hoặc không truy cập được do xác thực.
- Các bản sao và tệp đính kèm cũng được xử lý.
- Báo cáo tìm kiếm được theo dõi cho đến khi URL không còn xuất hiện.

## 19. Ví dụ thực hành: trang vẫn hữu ích nhưng không cần xuất hiện trên tìm kiếm

Một website có trang cảm ơn sau khi người dùng gửi biểu mẫu. Trang này cần hiển thị để xác nhận thao tác, nhưng không có giá trị khi người dùng tìm kiếm trên Google.

Phương án:

1. Giữ trang hoạt động để người dùng hoàn tất luồng biểu mẫu.
2. Thêm meta robots noindex.
3. Cho phép Googlebot truy cập trang để đọc chỉ thị.
4. Không đưa trang vào sitemap.
5. Kiểm tra không có canonical trỏ sang URL khác một cách không chủ đích.
6. Theo dõi URL Inspection và báo cáo lập chỉ mục sau khi Google thu thập lại.

Không cần xóa trang hoặc yêu cầu đăng nhập vì trang vẫn phải công khai cho người vừa gửi biểu mẫu.

## 20. Ví dụ thực hành: tài liệu chỉ dành cho khách hàng

Một doanh nghiệp cung cấp PDF hướng dẫn triển khai cho khách hàng đã mua dịch vụ. Tài liệu cần tồn tại lâu dài nhưng không được tải công khai.

Phương án:

1. Lưu tài liệu trong vùng lưu trữ không công khai.
2. Cấp quyền truy cập thông qua tài khoản khách hàng.
3. Kiểm tra request trực tiếp đến URL PDF khi chưa đăng nhập phải bị từ chối.
4. Kiểm tra URL cũ và bản cache CDN không còn phục vụ file.
5. Nếu PDF từng được index, theo dõi việc loại khỏi kết quả sau khi crawler xác nhận không thể truy cập.
6. Không chỉ thêm noindex hoặc Disallow trong robots.txt để thay thế xác thực.

Nếu tài liệu cần công khai nhưng không cần tìm kiếm, có thể giữ file truy cập công khai và trả X-Robots-Tag: noindex. Hai mục tiêu này khác nhau và cần chọn đúng.

## 21. Đưa URL trở lại tìm kiếm khi quyết định thay đổi

Có trường hợp trang từng bị noindex, xóa hoặc ẩn tạm thời nhưng sau đó cần xuất hiện lại. Trước khi mở:

- Xác nhận nội dung đã sẵn sàng và có giá trị cho người tìm kiếm.
- Gỡ meta robots hoặc X-Robots-Tag noindex nếu không còn cần.
- Đảm bảo crawler không bị chặn bởi robots.txt.
- Kiểm tra trang trả 200 và canonical trỏ đúng URL.
- Thêm URL vào sitemap nếu đó là trang chuẩn cần index.
- Tạo liên kết nội bộ phù hợp.
- Hủy yêu cầu ẩn tạm thời nếu công cụ cho phép và không còn cần.
- Theo dõi crawl và trạng thái index sau khi công cụ xử lý lại.

Nếu URL đã bị xóa và trả 404/410, cần xuất bản lại tài nguyên hoặc dùng URL mới phù hợp. Chỉ bỏ một yêu cầu Removals không tự khôi phục trang nếu nội dung tại nguồn vẫn đang bị xóa hoặc noindex.

## 22. Mẫu ghi nhận quyết định gỡ URL

| Trường | Nội dung cần ghi |
|---|---|
| URL chính | URL đang cần xử lý. |
| URL biến thể | Các phiên bản host, giao thức, tham số hoặc tệp liên quan. |
| Chủ sở hữu nội dung | Người chịu trách nhiệm quyết định. |
| Mục tiêu | Ẩn tạm thời, xóa, giới hạn truy cập, noindex hoặc chuyển hướng. |
| Lý do | Vì sao URL cần thay đổi trạng thái. |
| Công cụ tìm kiếm | Google, Bing hoặc công cụ khác cần xử lý. |
| Yêu cầu tạm thời | ID/trạng thái và thời hạn nếu có. |
| Phản hồi HTTP | Mã trạng thái, redirect và header. |
| Chỉ thị index | Meta robots, X-Robots-Tag và canonical. |
| Quyền truy cập | Công khai, đăng nhập hoặc phân quyền. |
| Sitemap/liên kết | Đã cập nhật sitemap và liên kết nội bộ chưa. |
| Bằng chứng xác minh | URL Inspection, báo cáo công cụ, request HTTP và cache. |
| Người thực hiện | Chủ sở hữu kỹ thuật hoặc nội dung. |
| Ngày kiểm tra lại | Mốc theo dõi kết quả. |

Ghi rõ phương thức lâu dài và thời hạn của yêu cầu tạm thời để tránh trường hợp yêu cầu hết hạn mà không ai chịu trách nhiệm.

## 23. Danh sách kiểm tra trước khi đóng yêu cầu

- [ ] Đã xác định rõ mục tiêu: ẩn tạm thời, xóa, giới hạn truy cập hay noindex.
- [ ] Đã kiểm kê URL chính và các biến thể.
- [ ] Đã chọn đúng công cụ tìm kiếm cần xử lý.
- [ ] Nếu ẩn tạm thời, đã ghi thời hạn và người phụ trách biện pháp lâu dài.
- [ ] Nếu xóa, URL trả 404/410 đúng và nội dung không còn được phục vụ.
- [ ] Nếu nội dung chuyển địa chỉ, redirect đến trang thay thế tương đương.
- [ ] Nếu giới hạn truy cập, xác thực được thực hiện ở máy chủ cho cả HTML và tệp tĩnh.
- [ ] Nếu noindex, crawler có thể truy cập để đọc meta tag hoặc HTTP header.
- [ ] Robots.txt không chặn crawler trước khi đọc noindex hoặc trạng thái xóa.
- [ ] Sitemap và liên kết nội bộ đã được cập nhật.
- [ ] Canonical và redirect không tạo tín hiệu mâu thuẫn.
- [ ] Đã kiểm tra cache, CDN và các bản sao.
- [ ] Đã xác minh bằng HTTP, HTML hoặc URL Inspection.
- [ ] Đã theo dõi trạng thái công cụ tìm kiếm sau khi recrawl.
- [ ] Có ghi nhận kết quả, người phụ trách và thời điểm kiểm tra lại.

## 24. Tài liệu tham khảo chính thức

- Google Search Central — Remove a page hosted on your site from Google: https://developers.google.com/search/docs/crawling-indexing/remove-information
- Google Search Console Help — Removals and SafeSearch reports tool: https://support.google.com/webmasters/answer/9689846
- Google Search Central — Troubleshoot Google Search crawling errors: https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors
- Bing Webmaster Tools — How to Permanently Remove a URL or Page from Bing or Copilot: https://www.bing.com/webmasters/help?topicid=37c07477
- Bing Webmaster Tools — How to Temporarily Block URLs from Bing and Copilot Search Results: https://www4.bing.com/webmasters/help/block-urls-264e560b

## Kết luận

Chọn phương thức xử lý theo trạng thái thực tế của tài nguyên. Dùng công cụ tìm kiếm để ẩn tạm thời khi cần giảm hiển thị nhanh; xóa nội dung và trả 404/410 khi tài nguyên không còn tồn tại; dùng xác thực và phân quyền khi nội dung vẫn cần cho người có quyền; dùng noindex khi trang vẫn công khai nhưng không nên nằm trong chỉ mục. Nếu nội dung đã chuyển, redirect đến trang thay thế tương đương. Luôn kiểm tra URL biến thể, phản hồi HTTP, robots.txt, canonical, sitemap, cache và trạng thái sau khi crawler truy cập lại. Công cụ ẩn tạm thời chỉ hỗ trợ xử lý hiển thị; biện pháp tại nguồn mới quyết định nội dung có tiếp tục được cung cấp và có thể xuất hiện trở lại hay không.
