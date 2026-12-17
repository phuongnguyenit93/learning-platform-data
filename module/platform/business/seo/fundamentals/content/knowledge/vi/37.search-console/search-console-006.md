# Đọc báo cáo lập chỉ mục và phân tích nhóm URL bị ảnh hưởng

Page indexing report trong Google Search Console cho biết những URL mà Google đã biết, trạng thái lập chỉ mục của chúng và các lý do khiến một số URL chưa được đưa vào chỉ mục. Báo cáo giúp đội SEO phát hiện vấn đề theo nhóm: nhiều trang sản phẩm cùng bị noindex, một thư mục bị robots.txt chặn, hàng nghìn URL bộ lọc bị xem là trùng lặp hoặc một đợt triển khai mới làm máy chủ trả lỗi 5xx.

Mục tiêu không phải đưa mọi URL về trạng thái Indexed. Website có thể có URL trùng lặp, URL chuyển hướng, trang tìm kiếm nội bộ, bộ lọc, trang đã xóa hoặc trang được chủ động noindex. Những URL này không nhất thiết cần xuất hiện trong Google. Mục tiêu đúng là bảo đảm các URL canonical quan trọng có thể được khám phá, crawl và lập chỉ mục; đồng thời nhận diện những nhóm URL bị ảnh hưởng ngoài dự kiến.

Bài học này hướng dẫn đọc tổng quan Page indexing report, hiểu các cột Status/Reason/Source/Validation, phân loại lý do không được lập chỉ mục, kiểm tra URL mẫu bằng URL Inspection, gom URL theo cấu trúc và mẫu lỗi, tìm nguyên nhân gốc, ưu tiên xử lý, xác nhận kết quả và theo dõi sau sửa.

Sau bài học này, người học có thể:

- Phân biệt trạng thái Indexed và Not indexed với nguyên nhân cụ thể.
- Hiểu vì sao Not indexed không đồng nghĩa với lỗi SEO.
- Đọc biểu đồ tổng quan, bảng lý do và lịch sử số URL bị ảnh hưởng.
- Phân biệt vấn đề có nguồn từ Website với trạng thái do Google xác định.
- Hiểu giới hạn của danh sách URL ví dụ và dữ liệu trong Search Console.
- Nhận diện các nhóm lỗi server, redirect, robots.txt, noindex, soft 404, 404, duplicate và canonical.
- Phân biệt Discovered - currently not indexed với Crawled - currently not indexed.
- Dùng URL Inspection để kiểm tra dữ liệu đã lập chỉ mục và phiên bản live.
- Đọc Crawl allowed, Page fetch, Indexing allowed, User-declared canonical và Google-selected canonical.
- Phân tích nhóm URL theo thư mục, mẫu URL, tham số, template, sitemap và thời điểm phát sinh.
- Tìm nguyên nhân gốc thay vì sửa từng URL riêng lẻ.
- Ưu tiên xử lý dựa trên mức độ quan trọng và tác động.
- Dùng Validate fix đúng thời điểm và theo dõi trạng thái xác minh.

## 1. Page indexing report dùng để làm gì?

Page indexing report cho biết trạng thái lập chỉ mục của các URL mà Google biết trong property Search Console. Báo cáo gồm:

- Tổng số URL Indexed.
- Tổng số URL Not indexed.
- Biểu đồ thay đổi số lượng theo thời gian.
- Các nhóm lý do URL không được lập chỉ mục.
- Danh sách ví dụ URL thuộc từng nhóm.
- Nguồn phát sinh vấn đề và trạng thái xác minh sửa lỗi nếu có.

Báo cáo phù hợp để phát hiện vấn đề diện rộng và theo dõi thay đổi sau khi website triển khai template, thay đổi robots.txt, cập nhật canonical, chuyển URL hoặc xuất bản lượng lớn nội dung.

### Không dùng báo cáo này để tìm trạng thái một URL riêng lẻ

Muốn kiểm tra một URL cụ thể, dùng URL Inspection. Page indexing report được thiết kế để đọc xu hướng và nhóm vấn đề, không phải công cụ tìm kiếm từng URL trong toàn bộ property.

### Báo cáo phản ánh những URL Google đã biết

Báo cáo không phải danh sách đầy đủ URL trong CMS hoặc sitemap. Một URL chưa xuất hiện trong báo cáo có thể chưa được Google phát hiện, chưa được crawl, hoặc vừa được lập chỉ mục và chưa cập nhật vào báo cáo.

## 2. Kiểm tra đúng property trước khi phân tích

Trước khi đọc số liệu, xác nhận property đang mở bao phủ đúng website và URL cần điều tra.

### Domain property

Domain property tổng hợp các giao thức và subdomain thuộc domain đã xác minh, ví dụ HTTP, HTTPS, www và các subdomain. Phù hợp khi cần nhìn toàn bộ domain.

### URL-prefix property

URL-prefix property chỉ bao phủ URL khớp với prefix đã xác minh. Nếu property chỉ là HTTPS của www, các URL HTTP hoặc non-www có thể nằm ngoài phạm vi đó.

### Kiểm tra thêm

- Property có đúng domain production không?
- Có đang mở nhầm staging hoặc subdomain không?
- Website vừa đổi domain, giao thức hoặc cấu trúc chưa?
- Các property cũ và mới có cùng phạm vi dữ liệu không?
- Đội SEO đang so sánh cùng một property qua các khoảng thời gian không?

Nếu property không bao phủ toàn bộ website, số URL trong báo cáo có thể thấp hơn nhiều so với inventory nội bộ.

## 3. Hiểu biểu đồ tổng quan

Trang Summary hiển thị số URL được lập chỉ mục và chưa được lập chỉ mục mà Google đã biết. Bảng Why pages aren't indexed liệt kê các lý do khiến URL chưa được lập chỉ mục. Một số bảng cải thiện khác có thể hiển thị vấn đề không ngăn lập chỉ mục nhưng ảnh hưởng khả năng Google hiểu trang.

### Đọc xu hướng thay vì nhìn một con số

Hãy so sánh:

- Số URL Indexed tăng, giảm hay đi ngang?
- Số URL Not indexed tăng đột ngột hay tăng đều theo tốc độ website phát triển?
- Một lý do cụ thể có spike cùng thời điểm số Indexed giảm không?
- Có đợt deploy, migration, thay robots.txt hoặc cập nhật CMS trùng thời điểm không?
- Sự thay đổi tập trung ở một thư mục hay trải rộng toàn website?

Một đợt tăng URL Not indexed có thể chỉ là do Google phát hiện thêm URL bộ lọc hoặc URL trùng lặp. Điều quan trọng là xác định URL mới có cần được index hay không.

### Tổng số trong báo cáo không nhất thiết bằng số trang trong CMS

Google chỉ báo cáo URL mà hệ thống của họ biết. Inventory nội bộ có thể bao gồm draft, trang đăng nhập, URL tham số, trang không public, bản preview và URL chưa từng được Google phát hiện. Không dùng chênh lệch tổng số làm bằng chứng duy nhất rằng Google đã bỏ sót trang.

## 4. Phân biệt Indexed và Not indexed

### Indexed

URL đã được Google lập chỉ mục. Điều này có nghĩa URL đủ điều kiện có thể xuất hiện trong Search, nhưng không bảo đảm URL sẽ xuất hiện cho mọi truy vấn hoặc có thứ hạng cụ thể.

Một URL Indexed vẫn có thể có vấn đề khác, chẳng hạn structured data lỗi, nội dung không đầy đủ hoặc trải nghiệm kém. Những vấn đề này có thể được thể hiện trong báo cáo tương ứng.

### Not indexed

URL chưa được lập chỉ mục. Có thể do lỗi kỹ thuật, do Google chọn một canonical khác, hoặc do website chủ động không muốn URL đó được index.

Ví dụ các lý do hợp lệ:

- URL trùng lặp với một URL canonical khác.
- URL chuyển hướng sang URL mới.
- Trang đã xóa và trả 404/410.
- Trang có noindex theo chủ đích.
- URL bộ lọc không cần xuất hiện trong Search.

### Mục tiêu là canonical quan trọng được index

Không nên đặt KPI 100% URL Indexed. Hãy xác định tập URL canonical quan trọng cần xuất hiện trong Search, rồi đánh giá trạng thái của tập đó.

## 5. Đọc các cột Reason, Source và Validation

### Reason

Reason mô tả lý do URL không được lập chỉ mục hoặc vấn đề lập chỉ mục được phát hiện. Mỗi lý do có thể có nhiều URL và một URL có thể gặp nhiều vấn đề khác nhau ở các báo cáo hoặc lần kiểm tra khác nhau.

### Source

Source cho biết nguồn của vấn đề là Website hay Google. Theo hướng dẫn Search Console, thông thường những vấn đề có Source là Website là nhóm mà chủ website có thể kiểm tra và khắc phục trực tiếp. Với Source là Google, cần đọc lý do cụ thể và không giả định có thể sửa bằng cách thay template hoặc robots.txt.

Source không thay thế việc điều tra. Ví dụ, Google chọn một canonical khác có thể bắt nguồn từ tín hiệu URL trên website, nhưng quyết định canonical cuối cùng là của Google.

### Validation

Validation cho biết trạng thái yêu cầu Google xác nhận sửa lỗi. Nó không phải trạng thái index tổng thể của URL.

Các trạng thái thường gặp:

| Validation status | Ý nghĩa |
|---|---|
| Not started | Chưa bắt đầu xác minh hoặc còn URL chưa tham gia chu kỳ xác minh |
| Started | Đã bắt đầu kiểm tra và chưa phát hiện URL còn lỗi trong các mẫu đầu |
| Looking good | Các URL đã kiểm tra đến thời điểm hiện tại đều đã hết lỗi |
| Passed | Các trường hợp đã biết được xác nhận đã hết lỗi sau yêu cầu Validate fix |
| N/A | Google tự phát hiện các trường hợp đã hết lỗi mà không cần yêu cầu xác minh |
| Failed | Google vẫn phát hiện một ngưỡng URL còn lỗi trong chu kỳ xác minh |

Trong bảng chi tiết, trạng thái từng URL có thể là Pending, Passed, Failed hoặc Other tùy loại báo cáo. Một URL có thể Passed cho một lý do nhưng vẫn Pending hoặc Failed ở lý do khác.

## 6. Giới hạn của danh sách URL ví dụ

Danh sách ví dụ trong chi tiết một lý do không nhất thiết chứa toàn bộ URL bị ảnh hưởng. Google giới hạn danh sách ví dụ tối đa 1.000 URL cho một nhóm.

Điều này có nghĩa:

- Không thể cộng số dòng trong bảng ví dụ để suy ra tổng số URL lỗi.
- Một nhóm có hàng chục nghìn URL vẫn có thể chỉ hiển thị tối đa 1.000 ví dụ.
- Cần dùng biểu đồ, tổng số affected URLs, sitemap filter và inventory nội bộ để hiểu quy mô.
- Chọn URL mẫu đại diện cho từng pattern để kiểm tra sâu.

Khi xuất báo cáo, lưu ngày export, property, lý do và bộ lọc đã dùng. Nếu so sánh hai lần export, cần bảo đảm cùng phạm vi.

## 7. Phân loại các nhóm lý do không được lập chỉ mục

Trước khi sửa, hãy xác định lý do thuộc nhóm nào:

1. Khả năng truy cập máy chủ: 5xx, timeout, DNS hoặc firewall.
2. Điều hướng URL: redirect error, redirect loop hoặc URL đích không hợp lệ.
3. Quy tắc crawl: robots.txt hoặc yêu cầu xác thực.
4. Quy tắc index: noindex.
5. Chất lượng/trạng thái nội dung: soft 404, crawled currently not indexed.
6. Khả năng khám phá: discovered currently not indexed, URL chưa được biết.
7. Canonical và trùng lặp: alternate, duplicate, Google-selected canonical khác.
8. Trang đã chuyển hướng: Page with redirect.

Phân loại theo cơ chế giúp nhóm các URL có cùng nguyên nhân gốc, kể cả khi chúng nằm ở nhiều thư mục.

## 8. Server error (5xx)

Googlebot đã yêu cầu URL nhưng máy chủ trả mã lỗi 5xx, timeout hoặc không phản hồi đúng hạn. Đây có thể là vấn đề tạm thời hoặc sự cố diện rộng.

### Nguyên nhân thường gặp

- Máy chủ quá tải.
- Ứng dụng hoặc database lỗi.
- CDN hoặc reverse proxy không ổn định.
- Firewall/WAF chặn Googlebot.
- DNS hoặc cấu hình hạ tầng có vấn đề.
- Trang động tạo truy vấn quá nặng.
- Lỗi xuất hiện sau khi deploy.

### Cách điều tra

1. So sánh thời điểm spike với lịch deploy và log máy chủ.
2. Dùng URL Inspection để kiểm tra một số URL mẫu.
3. Kiểm tra Crawl Stats report về host availability và phản hồi máy chủ.
4. Đối chiếu mã HTTP trong access/error logs.
5. Nhóm URL theo host, path, template và thời điểm lỗi.
6. Kiểm tra firewall, CDN, DNS và giới hạn request.

### Cách xử lý

- Khôi phục khả năng phản hồi ổn định.
- Sửa truy vấn hoặc endpoint gây timeout.
- Điều chỉnh firewall để không chặn nhầm Googlebot đã xác minh.
- Kiểm tra tải hệ thống trong lúc Google crawl.
- Theo dõi lại tỷ lệ 5xx và số URL bị ảnh hưởng.

Không kết luận sự cố đã hết chỉ vì một lần URL Inspection live test thành công. Lỗi 5xx có thể xảy ra gián đoạn và không tái hiện đúng lúc kiểm tra.

## 9. Redirect error và Page with redirect

Hai trạng thái này cần phân biệt.

### Redirect error

Google không thể theo redirect do:

- Chuỗi redirect quá dài.
- Redirect loop.
- URL trong chuỗi sai hoặc rỗng.
- URL cuối vượt giới hạn độ dài.

Hãy ghi lại từng bước URL, mã HTTP và Location header để xác định điểm lỗi.

### Page with redirect

Đây thường là trạng thái bình thường. URL nguồn chuyển hướng sang URL đích và chính URL nguồn không được index. URL đích mới là URL cần kiểm tra.

### Cách xử lý

- URL đã chuyển vĩnh viễn: dùng redirect phù hợp đến URL cuối tương đương.
- URL chuyển tạm thời: chọn loại redirect phù hợp với thời gian thay đổi.
- Rút ngắn redirect chain để đi thẳng đến URL cuối.
- Sửa loop và URL đích lỗi.
- Cập nhật internal links và sitemap sang URL canonical hiện hành.
- Kiểm tra indexability của URL đích, không chỉ URL nguồn.

Không cố làm cho mọi URL redirect được index. Mục tiêu là URL cuối cùng phù hợp được lập chỉ mục.

## 10. URL blocked by robots.txt

URL bị robots.txt chặn nghĩa là Google không được phép crawl URL theo quy tắc hiện tại.

### Khi nào đây là trạng thái đúng?

- Trang quản trị.
- Kết quả tìm kiếm nội bộ.
- URL tham số hoặc bộ lọc không cần crawl.
- Tài nguyên hoặc khu vực website được chủ động hạn chế crawl.

### Khi nào đây là lỗi?

- Thư mục sản phẩm hoặc bài viết quan trọng bị chặn nhầm.
- Một rule mới vô tình áp dụng cho cả thư mục.
- Website chuyển môi trường và để lại rule staging.
- Quy tắc chặn quá rộng sau khi đổi CMS.

### Robots.txt không bảo đảm URL không được index

Nếu Google không crawl được URL, họ cũng không thể đọc noindex trên trang. URL vẫn có thể xuất hiện trong kết quả ở dạng hạn chế nếu Google tìm thấy URL từ nguồn khác.

Nếu mục tiêu là ngăn URL xuất hiện trong Search, cần cho phép Google crawl để đọc noindex, hoặc dùng biện pháp phù hợp khác như xác thực truy cập. Không dùng robots.txt như công cụ duy nhất để loại URL khỏi chỉ mục.

### Cách xử lý

- Xem rule cụ thể trong robots.txt.
- Kiểm tra URL Inspection field Crawl allowed.
- Xác định URL thuộc nhóm cần index hay cần chặn.
- Chỉ gỡ rule cho nhóm URL quan trọng.
- Kiểm tra lại các URL mẫu sau thay đổi.

## 11. URL marked noindex

Google đã crawl trang và phát hiện chỉ thị noindex trong HTML hoặc HTTP header.

### Noindex đúng chủ đích

- Trang cảm ơn sau chuyển đổi.
- Trang đăng nhập hoặc tài khoản.
- Trang tìm kiếm nội bộ.
- Trang preview hoặc trang tiện ích không có giá trị tìm kiếm.
- URL bộ lọc không cần index.

### Noindex ngoài dự kiến

- Template sản phẩm có noindex nhầm.
- Một nhóm bài viết bị kế thừa meta robots từ môi trường staging.
- Plugin SEO thay đổi cấu hình toàn thư mục.
- HTTP header X-Robots-Tag được thêm nhầm ở CDN hoặc server.

### Cách kiểm tra

1. Mở URL Inspection và xem Indexing allowed.
2. Kiểm tra bản HTML live.
3. Kiểm tra meta robots và X-Robots-Tag trong response header.
4. So sánh URL cùng template đang index được.
5. Kiểm tra cấu hình CMS, plugin và quy tắc theo thư mục.

Nếu URL cần index, gỡ noindex ở đúng tầng tạo ra chỉ thị. Nếu URL không cần index, giữ noindex và ghi nhận đây là trạng thái mong muốn.

### Quan hệ giữa robots.txt và noindex

Để Google đọc noindex, URL phải có thể crawl. Nếu URL đang bị robots.txt chặn, Google có thể không nhìn thấy chỉ thị noindex.

## 12. Soft 404

Soft 404 là trang trả HTTP 200 nhưng nội dung cho thấy tài nguyên không tồn tại hoặc không có nội dung hữu ích, ví dụ trang hiển thị “không tìm thấy sản phẩm” nhưng server vẫn trả 200.

### Nguyên nhân

- Trang sản phẩm đã xóa nhưng template trả 200.
- Trang danh mục rỗng.
- Trang lỗi nội bộ được render như trang bình thường.
- URL sai được chuyển đến trang chung.
- Nội dung quá ít hoặc không đáp ứng nội dung mà URL thể hiện.

### Cách xử lý

- Nếu trang đã bị xóa và không có thay thế: trả 404 hoặc 410 đúng cách.
- Nếu nội dung đã chuyển: redirect đến trang tương đương.
- Nếu trang vẫn cần tồn tại: bổ sung nội dung thực chất và bảo đảm người dùng nhận được giá trị.
- Kiểm tra screenshot/rendered page trong URL Inspection để hiểu Google nhìn thấy gì.

Không thêm vài dòng văn bản vào trang rỗng chỉ để làm mất cảnh báo. Trang cần có nội dung phù hợp với mục đích của URL.

## 13. 401, 403 và các lỗi 4xx khác

### 401 Unauthorized

Trang yêu cầu xác thực. Nếu đây là nội dung cần xuất hiện công khai, hãy bỏ yêu cầu đăng nhập đối với trang đó. Nếu nội dung riêng tư, giữ cơ chế xác thực và không cần cố index.

### 403 Forbidden

Máy chủ từ chối yêu cầu của Googlebot. Kiểm tra WAF, CDN, quyền truy cập và rule chặn user agent. Không mở toàn bộ website cho mọi bot; xác minh Googlebot thật trước khi thay đổi quy tắc bảo vệ.

### Other 4xx

Đây là nhóm lỗi 4xx không thuộc loại được báo cáo riêng. Kiểm tra HTTP response, routing, quyền truy cập và log server để tìm mã cụ thể.

### 404 Not Found

404 không phải lúc nào cũng là lỗi. Nếu trang đã bị xóa và không có nội dung thay thế, trạng thái 404 có thể đúng.

Chỉ ưu tiên sửa 404 khi:

- Website tự liên kết đến URL đó.
- URL vẫn nằm trong sitemap.
- URL có backlink hoặc traffic quan trọng và đã được chuyển sang trang tương đương.
- Trang bị xóa nhầm.

Nếu trang đã chuyển, dùng redirect phù hợp. Nếu không có thay thế, giữ 404/410 và xóa URL khỏi internal links và sitemap.

## 14. Discovered - currently not indexed

Google đã phát hiện URL nhưng chưa crawl URL đó. Báo cáo thường không có Last crawl vì Google chưa truy cập trang.

### Nguyên nhân có thể gặp

- Google phát hiện nhiều URL mới trong thời gian ngắn.
- Website có số lượng lớn URL tham số hoặc URL sinh tự động.
- Năng lực máy chủ hoặc crawl demand khiến Google trì hoãn việc crawl.
- URL ít liên kết nội bộ hoặc ít quan trọng trong cấu trúc website.
- Sitemap chứa quá nhiều URL không cần index.

### Cách phân tích

- Xem URL thuộc thư mục hoặc loại nội dung nào.
- Kiểm tra URL có trong sitemap không.
- Kiểm tra internal links trỏ đến URL.
- Đánh giá số lượng URL được sinh từ filter, sort, search hoặc pagination.
- Đối chiếu với Crawl Stats và tình trạng máy chủ.
- Xác định đây là URL quan trọng cần index hay URL có thể loại khỏi phạm vi crawl.

### Cách xử lý

- Bảo đảm URL quan trọng có internal links crawlable.
- Giữ sitemap chỉ chứa URL canonical quan trọng và có thể index.
- Hạn chế tạo vô hạn URL tham số hoặc trang mỏng.
- Cải thiện cấu trúc điều hướng để Google tìm thấy trang quan trọng.
- Bảo đảm máy chủ phản hồi ổn định.

Không gửi yêu cầu index cho hàng nghìn URL một cách máy móc. Request indexing có giới hạn và không bảo đảm URL sẽ được index.

## 15. Crawled - currently not indexed

Google đã crawl URL nhưng chưa đưa URL vào chỉ mục tại thời điểm báo cáo.

### Không mặc định đây là lỗi kỹ thuật

Google không index mọi URL đã crawl. Một số URL có thể không cần index hoặc chưa đủ khác biệt và hữu ích để được đưa vào chỉ mục.

### Những yếu tố cần kiểm tra

- Nội dung chính có đầy đủ và hữu ích không?
- Trang có khác biệt thực chất với URL khác không?
- Có nội dung trùng lặp hoặc gần trùng không?
- Trang có được liên kết từ các trang quan trọng không?
- Canonical có rõ ràng và nhất quán không?
- Nội dung có được render đầy đủ khi Google crawl không?
- Có bị soft 404 hoặc trả nội dung rỗng không?
- URL có thực sự nằm trong tập trang cần index không?

### Cách xử lý

- Cải thiện nội dung chính nếu trang quan trọng nhưng chưa có giá trị riêng.
- Hợp nhất nội dung trùng lặp khi phù hợp.
- Chọn canonical đúng cho nhóm URL tương tự.
- Cải thiện internal links và vị trí trang trong kiến trúc website.
- Kiểm tra HTML đã render, JavaScript và tài nguyên cần thiết.
- Không ép index các trang bộ lọc, tìm kiếm nội bộ hoặc URL không có giá trị riêng.

Không có một thay đổi đơn lẻ bảo đảm Google sẽ index trang. Nếu đã kiểm tra đầy đủ và nghi ngờ lỗi lập chỉ mục diện rộng của Google, dùng kênh báo cáo sự cố phù hợp thay vì gửi lại request liên tục.

## 16. Duplicate và canonical

Google có thể nhóm các URL có nội dung chính giống hoặc rất gần nhau và chọn một URL đại diện (canonical). Các URL còn lại không nhất thiết cần được index.

### Duplicate without user-selected canonical

Trang là bản trùng lặp nhưng website không chỉ rõ canonical ưu tiên. Google tự chọn một URL khác làm canonical.

Nếu lựa chọn của Google phù hợp, có thể không cần sửa. Nếu website muốn URL khác đại diện, hãy xác định canonical rõ ràng và đồng bộ các tín hiệu.

### Duplicate, Google chose different canonical than user

Website khai báo canonical nhưng Google chọn URL khác.

Kiểm tra:

- User-declared canonical.
- Google-selected canonical.
- Nội dung của hai URL có thực sự tương đương không?
- Redirect và internal links đang trỏ về đâu?
- Sitemap đang liệt kê URL nào?
- Có khác biệt về protocol, host, slash hoặc tham số không?

Google có thể chọn canonical khác vì canonical là tín hiệu, không phải chỉ thị bắt buộc.

### Alternate page with proper canonical tag

Đây thường là trạng thái đúng: URL alternate trỏ đến canonical phù hợp và canonical được index. Không cần cố index mọi URL alternate.

Lưu ý: Google cho biết các phiên bản ngôn ngữ alternate không được Search Console nhận diện trong chính lý do này. Không dùng trạng thái Alternate page with proper canonical tag để đánh giá toàn bộ cấu hình hreflang; cần kiểm tra hreflang riêng theo từng cụm URL.

### Cách xử lý nhóm duplicate

- Xác định URL canonical mong muốn cho từng nhóm nội dung.
- Dùng canonical self-reference trên URL chuẩn khi phù hợp.
- Redirect các URL cũ hoặc trùng không cần duy trì nếu phù hợp với trải nghiệm.
- Cập nhật internal links và sitemap về URL chuẩn.
- Bảo đảm nội dung của các URL thực sự trùng nếu khai báo canonical.
- Nếu hai trang cần tồn tại độc lập, tạo khác biệt thực chất về nội dung và mục đích.

## 17. Phân tích nhóm URL theo pattern

Đây là bước quan trọng nhất khi có hàng trăm hoặc hàng nghìn URL bị ảnh hưởng. Đừng xử lý danh sách theo thứ tự dòng; hãy tìm quy luật chung.

### Nhóm theo thư mục

Ví dụ các nhóm path:

- /products/
- /blog/
- /category/
- /locations/
- /search/

Nếu phần lớn URL trong một thư mục cùng bị noindex, hãy kiểm tra template hoặc quy tắc theo thư mục trước khi sửa từng trang.

### Nhóm theo tham số

Ví dụ:

- /products/shirt?color=blue
- /products/shirt?color=red
- /products/shirt?sort=price
- /search?q=shirt

Các URL tham số có thể tạo nhiều phiên bản gần trùng lặp. Hãy phân biệt filter có giá trị tìm kiếm riêng với tổ hợp lọc chỉ phục vụ điều hướng nội bộ.

### Nhóm theo template hoặc loại nội dung

- Trang sản phẩm.
- Trang danh mục.
- Bài viết.
- Trang địa điểm.
- Trang tác giả.
- Trang phân trang.
- Trang tìm kiếm.

Nếu một template có lỗi, nhiều URL sẽ cùng chịu ảnh hưởng dù nằm ở các path khác nhau.

### Nhóm theo thời điểm

So sánh thời điểm First detected, biểu đồ affected URLs và lịch triển khai. Một spike ngay sau deploy thường là manh mối về thay đổi template, cấu hình hoặc hạ tầng.

### Nhóm theo sitemap

Dùng bộ lọc sitemap để so sánh:

- All known pages.
- All submitted pages.
- Unsubmitted pages only.
- Một sitemap cụ thể.

Nếu URL quan trọng nằm trong sitemap nhưng không được index, cần kiểm tra canonical, status, crawl và nội dung. Nếu nhiều URL không được submit, hãy xem Google phát hiện chúng từ đâu và liệu chúng có thực sự cần index không.

## 18. Quy trình tìm nguyên nhân gốc cho một nhóm URL

### Bước 1 — Xác định nhóm cần điều tra

Chọn một lý do có số URL tăng bất thường hoặc ảnh hưởng đến trang quan trọng. Ghi số lượng, thời điểm, Source và Validation.

### Bước 2 — Lấy mẫu URL đại diện

Chọn URL ở đầu, giữa và cuối nhóm; ưu tiên URL thuộc các thư mục hoặc template khác nhau nếu nhóm có nhiều pattern. Danh sách ví dụ không phải toàn bộ URL, vì vậy hãy đối chiếu với sitemap và inventory nội bộ.

### Bước 3 — Chuẩn hóa URL

Tách path, query parameters, host, protocol và loại nội dung. Nhóm các URL có cùng template hoặc quy tắc sinh URL.

### Bước 4 — Kiểm tra URL Inspection

Ghi nhận:

- Indexing status.
- Last crawl.
- Crawled as.
- Crawl allowed.
- Page fetch.
- Indexing allowed.
- User-declared canonical.
- Google-selected canonical.
- Sitemap và referring page nếu có.

### Bước 5 — Kiểm tra live page

Dùng Test live URL để xem trạng thái hiện tại, HTML đã trả về, response headers và screenshot render. So sánh với dữ liệu đã lập chỉ mục để biết website đã thay đổi sau lần Google crawl hay chưa.

### Bước 6 — Đối chiếu log và hệ thống

Với lỗi 5xx, 403, 404 hoặc redirect, đối chiếu access logs, error logs, CDN, firewall và lịch deploy. Với noindex hoặc canonical, kiểm tra CMS, template và plugin.

### Bước 7 — Xác định nguyên nhân chung

Ví dụ:

- Tất cả URL /blog/ bị noindex sau deploy.
- Tất cả URL có tham số sort bị duplicate.
- Các trang sản phẩm cũ redirect qua nhiều bước.
- Một template trả 200 nhưng hiển thị trang rỗng.
- Sitemap chứa URL đã xóa.

### Bước 8 — Sửa tại nguồn

Ưu tiên sửa template, cấu hình hoặc rule tạo ra lỗi. Chỉ sửa từng URL khi vấn đề thực sự riêng lẻ.

### Bước 9 — Kiểm tra lại mẫu

Kiểm tra một số URL đại diện trước khi xác minh toàn bộ nhóm. Không bắt đầu Validate fix nếu template vẫn còn lỗi.

## 19. Dùng URL Inspection đúng cách

URL Inspection có hai góc nhìn khác nhau:

### Indexed data

Đây là dữ liệu của phiên bản Google đã crawl và lập chỉ mục gần nhất. Dữ liệu có thể cũ hơn trạng thái website hiện tại.

Nếu URL đang kiểm tra chuyển hướng, indexed data mô tả URL được nhập chứ không tự động mô tả trạng thái index của URL đích. Hãy mở URL đích trong URL Inspection để kiểm tra canonical và trạng thái lập chỉ mục cuối cùng.

### Live test

Đây là kiểm tra trực tiếp URL tại thời điểm thực hiện. Live test giúp xác định Google-InspectionTool có thể truy cập và đọc trang hiện tại không.

Live test đi theo redirect để kiểm tra URL cuối, nhưng không nhất thiết hiển thị rõ URL cuối đã được kiểm tra. Live test cũng không kiểm tra URL có nằm trong sitemap hoặc trang giới thiệu nào đã dẫn đến URL đó.

### Các trường cần đọc

| Trường | Câu hỏi cần trả lời |
|---|---|
| Discovery | Google phát hiện URL qua sitemap hoặc trang giới thiệu nào? |
| Sitemaps | URL có nằm trong sitemap đã gửi hoặc được khai báo trong robots.txt không? |
| Referring page | Google có thông tin về trang liên kết đến URL không? |
| Last crawl | Google crawl URL lần cuối khi nào? |
| Crawled as | Google dùng crawler desktop hay mobile? |
| Crawl allowed? | robots.txt có cho phép crawl không? |
| Page fetch | Máy chủ có trả nội dung thành công không? |
| Indexing allowed? | noindex hoặc chỉ thị khác có ngăn index không? |
| User-declared canonical | Website muốn URL nào là canonical? |
| Google-selected canonical | Google chọn URL nào làm canonical? |

### Live test không kiểm tra mọi điều kiện index

Live test không thể dự đoán chắc chắn Google sẽ index URL. Đặc biệt, live test không xác định đầy đủ lựa chọn canonical, tình trạng duplicate hoặc một số trạng thái Discovered/Crawled currently not indexed. Live test thành công chỉ cho biết công cụ có thể truy cập và phân tích trang ở thời điểm đó.

### Request indexing

Chỉ dùng với URL quan trọng sau khi đã sửa và kiểm tra. Request indexing có giới hạn theo property, không bảo đảm được index và không phù hợp để gửi hàng loạt URL. Với số lượng lớn URL mới hoặc cập nhật, sitemap là cách thông báo phù hợp hơn.

## 20. Kiểm tra sitemap trong quá trình phân tích

Sitemap giúp Google phát hiện URL và hiểu một số thông tin như thời điểm cập nhật, nhưng không bảo đảm URL sẽ được crawl hoặc index.

### Sitemap nên chứa

- URL canonical cần xuất hiện trong Search.
- URL trả 200.
- URL có thể crawl và index.
- URL phản ánh nội dung hiện hành.
- lastmod chính xác khi nội dung thực sự được cập nhật.

### Không nên chứa

- URL redirect.
- URL 404/410.
- URL noindex.
- URL trùng lặp không phải canonical.
- URL tham số không có giá trị tìm kiếm riêng.
- URL staging hoặc preview.

### Dùng bộ lọc sitemap để tìm nhóm

Nếu một lý do có nhiều URL, lọc theo sitemap cụ thể để biết vấn đề tập trung ở sitemap sản phẩm, bài viết hay địa điểm. Sau khi sửa, có thể xác minh một tập URL ưu tiên qua sitemap riêng nếu điều đó phù hợp với phạm vi cần kiểm tra.

## 21. Ưu tiên nhóm URL cần xử lý

Không nên ưu tiên chỉ theo số lượng URL. Một lỗi ảnh hưởng 20 trang dịch vụ quan trọng có thể nghiêm trọng hơn 20.000 URL filter không cần index.

### Tiêu chí ưu tiên

1. Mức độ quan trọng của trang đối với kinh doanh.
2. Trang có phải canonical cần index không?
3. Có traffic, impressions, clicks hoặc chuyển đổi trước đây không?
4. Vấn đề có ảnh hưởng toàn template hoặc toàn thư mục không?
5. Lỗi có xuất hiện sau deploy hoặc migration không?
6. Có ảnh hưởng đến crawl của những nhóm URL khác không?
7. Có thể sửa tại một điểm chung hay cần xử lý riêng?

### Ma trận ưu tiên

| Mức | Ví dụ | Hành động |
|---|---|---|
| Khẩn cấp | Toàn bộ trang sản phẩm hoặc dịch vụ bị noindex | Kiểm tra và khắc phục template/cấu hình ngay |
| Cao | Nhiều URL quan trọng trả 5xx hoặc bị robots chặn nhầm | Phối hợp SEO, developer và hạ tầng |
| Trung bình | Duplicate do tham số hoặc canonical chưa nhất quán | Rà soát quy tắc URL và tín hiệu canonical |
| Thấp/đúng chủ đích | Trang tìm kiếm nội bộ, URL filter, trang đã xóa | Ghi nhận và giữ cấu hình phù hợp |

## 22. Hành động theo từng nhóm nguyên nhân

| Lý do | Câu hỏi xác minh | Hành động thường dùng |
|---|---|---|
| Server error 5xx | Máy chủ hoặc ứng dụng có lỗi diện rộng không? | Sửa hạ tầng, ứng dụng, timeout hoặc firewall |
| Redirect error | Có chain, loop hoặc URL đích lỗi không? | Rút ngắn và sửa redirect |
| URL blocked by robots.txt | URL có cần crawl/index không? | Sửa rule nếu chặn nhầm |
| URL marked noindex | Noindex có chủ đích không? | Giữ hoặc gỡ chỉ thị tại nguồn |
| Soft 404 | Trang có nội dung thật hay thông báo không tồn tại? | Trả 404/410 hoặc bổ sung nội dung phù hợp |
| 401/403 | Nội dung có cần public không? | Sửa xác thực/WAF hoặc giữ bảo vệ nếu đúng |
| 404 | Trang đã xóa hay chuyển đi? | Giữ 404/410 hoặc redirect đến trang tương đương |
| Discovered not indexed | Google đã biết nhưng chưa crawl; URL có quan trọng? | Cải thiện discovery, sitemap, internal links và crawlability |
| Crawled not indexed | Nội dung có giá trị riêng và đủ hữu ích không? | Kiểm tra nội dung, duplicate, render, canonical |
| Duplicate without canonical | Website đã chọn URL đại diện chưa? | Khai báo canonical và đồng bộ tín hiệu |
| Google chose different canonical | Vì sao Google chọn URL khác? | So sánh nội dung và các tín hiệu URL |
| Page with redirect | URL đích có hợp lệ và được index không? | Kiểm tra URL cuối; không cần index URL nguồn |
| Alternate with proper canonical | Canonical đích có đúng không? | Thường không cần hành động |

## 23. Validate fix và theo dõi sau sửa

Validate fix là yêu cầu Google xác minh các trường hợp của một lý do cụ thể sau khi website đã sửa.

### Trước khi bấm Validate fix

- Đã xác định nguyên nhân gốc.
- Đã sửa tất cả trường hợp thuộc nhóm.
- Đã kiểm tra một số URL mẫu.
- Đã xác nhận không còn URL quan trọng bị ảnh hưởng bởi cùng template hoặc rule.
- Đã cân nhắc bộ lọc sitemap và phạm vi xác minh.

Nếu đang lọc báo cáo theo một sitemap cụ thể, yêu cầu Validate fix có thể chỉ áp dụng cho URL thuộc sitemap đó tại thời điểm bắt đầu xác minh. Kiểm tra phạm vi trước khi gửi yêu cầu.

### Quy trình

1. Mở chi tiết lý do trong Page indexing report.
2. Xem các URL mẫu và xác nhận sửa ở website.
3. Chọn Validate fix.
4. Theo dõi trạng thái validation.
5. Nếu Failed, mở See details để tìm URL khiến xác minh thất bại.
6. Sửa các URL còn lỗi rồi bắt đầu chu kỳ mới sau khi chu kỳ hiện tại kết thúc.

Validation thường mất khoảng hai tuần nhưng có thể lâu hơn. Không bấm Validate fix lặp lại khi chu kỳ hiện tại chưa kết thúc.

### Passed không có nghĩa toàn bộ website hoàn hảo

Passed chỉ xác nhận các trường hợp đã biết của lý do đang kiểm tra đã hết lỗi hoặc URL không còn khả dụng theo điều kiện xác minh. Một URL vẫn có thể gặp một lý do khác. Tiếp tục theo dõi những nhóm lỗi khác và trạng thái index của canonical quan trọng.

### Google có thể tự cập nhật số lượng

Không bắt buộc phải Validate fix cho mọi thay đổi. Khi Google crawl lại và phát hiện lỗi đã hết, số lượng affected URLs có thể giảm ngay cả khi không gửi yêu cầu xác minh.

## 24. Ví dụ thực hành: nhóm URL sản phẩm bị giảm index

Một website thương mại điện tử triển khai template sản phẩm mới. Trong vài ngày sau deploy, Page indexing report cho thấy:

| Nhóm | Số URL bị ảnh hưởng | Lý do |
|---|---:|---|
| /products/ | 2.400 | URL marked noindex |
| /products/ có tham số sort | 8.000 | Duplicate without user-selected canonical |
| /blog/ | 120 | Server error 5xx |
| /search/ | 15.000 | Crawled - currently not indexed |

Đây là dữ liệu giả định để thực hành phân tích, không phải số liệu từ một website thật.

### Nhiệm vụ

1. Nhóm nào cần ưu tiên xử lý trước?
2. URL nào có thể không cần index theo chủ đích?
3. Cần chọn bao nhiêu URL mẫu và theo pattern nào?
4. Cần kiểm tra những trường nào trong URL Inspection?
5. Nên sửa tại template, sitemap, robots.txt hay canonical?
6. Khi nào mới bấm Validate fix?

### Gợi ý tự đối chiếu

- Ưu tiên nhóm /products/ nếu đây là trang sản phẩm canonical quan trọng và noindex xuất hiện ngoài dự kiến. Kiểm tra template, meta robots và HTTP header.
- Nhóm /products/ có sort cần phân biệt URL tham số có giá trị riêng với bản trùng lặp. Không cần index mọi tổ hợp sort; chuẩn hóa canonical và internal links về URL phù hợp.
- Nhóm /blog/ trả 5xx cần phối hợp developer/hạ tầng, xem log và Crawl Stats. Kiểm tra lỗi có xảy ra trên toàn template hay chỉ một cụm server.
- Nhóm /search/ thường không cần index nếu đây là kết quả tìm kiếm nội bộ. Kiểm tra chính sách noindex/robots và không cố index hàng loạt.
- Lấy mẫu URL từ từng thư mục, tham số và template. Kiểm tra Last crawl, Crawl allowed, Page fetch, Indexing allowed, canonical và sitemap.
- Sửa tại nguồn, kiểm tra lại mẫu live rồi mới yêu cầu validation cho đúng nhóm lỗi.

## 25. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Cố đưa 100% URL vào index | Tạo thêm URL trùng, filter và trang ít giá trị | Chỉ ưu tiên canonical quan trọng |
| Xem mọi Not indexed là lỗi | Sửa nhầm URL đã noindex hoặc duplicate đúng chủ đích | Đọc Reason và mục tiêu index |
| Cộng danh sách ví dụ thành tổng lỗi | Đánh giá thấp quy mô vì bảng chỉ có tối đa 1.000 ví dụ | Dùng số tổng, biểu đồ và sitemap filter |
| Request indexing cho hàng nghìn URL | Tốn quota, không giải quyết nguyên nhân gốc | Sửa nhóm và dùng sitemap khi phù hợp |
| Bấm Validate fix trước khi sửa hết | Validation thất bại và phải làm lại | Sửa template/rule toàn nhóm trước |
| Gỡ robots.txt nhưng giữ noindex | Google crawl được nhưng vẫn không index | Kiểm tra cả Crawl allowed và Indexing allowed |
| Chặn robots.txt để loại URL khỏi Search | Google không đọc được noindex | Cho phép crawl và dùng noindex nếu cần |
| Redirect mọi URL lỗi về trang chủ | Có thể tạo soft 404 và sai mục đích | Redirect đến trang tương đương hoặc trả 404/410 |
| Chỉ kiểm tra URL live | Bỏ qua dữ liệu Google đã lập chỉ mục và canonical đã chọn | So sánh Indexed data với Live test |
| Cho rằng Passed là toàn website đã tốt | Một URL có thể còn lỗi khác | Theo dõi từng lý do và canonical quan trọng |

## 26. Checklist đọc báo cáo lập chỉ mục

### Trước khi phân tích

- [ ] Mở đúng Search Console property.
- [ ] Xác định tập URL canonical quan trọng cần index.
- [ ] Ghi ngày và phạm vi dữ liệu.
- [ ] So sánh biểu đồ với các lần deploy hoặc migration.
- [ ] Kiểm tra thay đổi bất thường của Indexed và Not indexed.

### Phân tích từng nhóm

- [ ] Ghi Reason, Source, Validation và số URL bị ảnh hưởng.
- [ ] Phân biệt lỗi kỹ thuật với trạng thái không index hợp lệ.
- [ ] Lọc theo sitemap khi cần.
- [ ] Chọn URL mẫu theo thư mục, template và tham số.
- [ ] Không coi danh sách ví dụ là toàn bộ URL bị ảnh hưởng.
- [ ] Dùng URL Inspection để xem dữ liệu indexed và live.
- [ ] Kiểm tra canonical, robots, noindex, HTTP và khả năng render.
- [ ] Đối chiếu log hoặc lịch deploy khi có lỗi diện rộng.

### Sau khi sửa

- [ ] Sửa nguyên nhân chung tại template hoặc cấu hình.
- [ ] Kiểm tra lại URL mẫu.
- [ ] Cập nhật internal links và sitemap.
- [ ] Chỉ Validate fix khi đã sửa toàn bộ nhóm.
- [ ] Theo dõi trạng thái validation và URL còn lỗi.
- [ ] Đánh giá lại số canonical quan trọng đã được index.

## 27. Bài tập tự kiểm tra

Một website nội dung có các nhóm URL sau trong Search Console:

| Nhóm | Trạng thái | Bối cảnh |
|---|---|---|
| A | URL blocked by robots.txt | Thư mục /admin/ |
| B | URL marked noindex | Một số bài viết quan trọng trong /blog/ |
| C | Discovered - currently not indexed | Trang địa điểm mới xuất bản |
| D | Crawled - currently not indexed | Trang tag có nội dung gần giống danh mục |
| E | Duplicate, Google chose different canonical than user | Trang HTTP và HTTPS cùng tồn tại |
| F | Server error 5xx | Một nhóm URL sản phẩm trong giờ cao điểm |

Hãy tự trả lời:

1. Nhóm nào có thể đúng chủ đích?
2. Nhóm nào có nguy cơ làm mất khả năng index của trang quan trọng?
3. Cần kiểm tra URL mẫu và dữ liệu nào cho từng nhóm?
4. Vì sao không thể chỉ dùng Live test để kết luận canonical đã đúng?
5. Nhóm nào nên phối hợp với developer hoặc đội hạ tầng?
6. Sau khi sửa, điều kiện nào cần đạt trước khi Validate fix?

### Gợi ý tự đối chiếu

- A: có thể đúng chủ đích nếu /admin/ là khu vực riêng tư. Không cần mở crawl.
- B: cần ưu tiên vì bài viết quan trọng bị noindex. Kiểm tra meta robots, X-Robots-Tag, template và CMS.
- C: kiểm tra internal links, sitemap, khả năng crawl và thời gian xuất bản. URL mới có thể chưa được crawl ngay.
- D: đánh giá trang tag có cần tồn tại trong Search không. Nếu nội dung gần trùng danh mục, có thể không cần index hoặc cần tạo giá trị riêng.
- E: kiểm tra redirect, canonical, sitemap và internal links để xác định HTTPS là URL chuẩn. Live test không dự đoán được Google-selected canonical.
- F: đối chiếu server logs, Crawl Stats, CDN, firewall và thời điểm tải cao.
- Chỉ Validate sau khi đã sửa toàn bộ các trường hợp thuộc cùng nguyên nhân và kiểm tra URL mẫu thành công.

## 28. Ghi nhớ

- Page indexing report phản ánh URL Google đã biết, không phải inventory đầy đủ của CMS.
- Not indexed không luôn là lỗi; cần đọc Reason và mục tiêu index của URL.
- Mục tiêu là canonical quan trọng được index, không phải mọi URL.
- Bảng URL ví dụ giới hạn tối đa 1.000 dòng, không đại diện toàn bộ nhóm.
- Source giúp phân biệt vấn đề từ Website và Google; vẫn cần điều tra nguyên nhân.
- URL Inspection dùng cho từng URL; Page indexing report dùng để phân tích nhóm và xu hướng.
- Indexed data phản ánh lần crawl gần nhất; Live test phản ánh trạng thái tại thời điểm kiểm tra.
- Live test không bảo đảm URL sẽ được index và không dự đoán được lựa chọn canonical.
- Robots.txt chặn crawl; noindex chặn index. Nếu robots chặn, Google có thể không đọc được noindex.
- Discovered - currently not indexed là URL đã biết nhưng chưa crawl; Crawled - currently not indexed là URL đã crawl nhưng chưa index.
- Duplicate, alternate và Page with redirect có thể là trạng thái đúng.
- Phân tích nhóm URL theo thư mục, tham số, template, sitemap và thời điểm để tìm nguyên nhân chung.
- Sửa nguyên nhân tại template hoặc cấu hình trước khi xử lý từng URL.
- Chỉ Validate fix sau khi đã sửa toàn bộ trường hợp thuộc nhóm.

## Tài liệu tham khảo

Đối chiếu hướng dẫn Google Search Central và Search Console Help khi giao diện hoặc tên trạng thái thay đổi:

1. [Google Search Console Help: Page indexing report](https://support.google.com/webmasters/answer/7440203) — biểu đồ, trạng thái, Source, Validation, sitemap filter, danh sách URL ví dụ và mô tả từng lý do.
2. [Google Search Console Help: URL Inspection tool](https://support.google.com/webmasters/answer/9012289) — dữ liệu indexed, live test, crawl, page fetch, indexing allowed và canonical.
3. [Google Search Central: Learn about sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview) — vai trò sitemap trong discovery và giới hạn của sitemap.
4. [Google Search Central: What is canonicalization](https://developers.google.com/search/docs/crawling-indexing/canonicalization) — duplicate clustering, canonical signals và lựa chọn canonical của Google.
5. [Google Search Central: Why is my page missing from Google Search?](https://support.google.com/webmasters/answer/7474347) — quy trình kiểm tra trang không xuất hiện trong Search.
