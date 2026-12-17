# Kiểm tra trạng thái URL bằng công cụ của máy tìm kiếm

Kiểm tra trạng thái URL bằng công cụ của máy tìm kiếm giúp xác định một trang đã được phát hiện, crawl và lập chỉ mục hay chưa; crawler có truy cập được trang không; công cụ tìm kiếm đang chọn URL chuẩn nào; và có chỉ thị hoặc lỗi nào ngăn trang xuất hiện trong chỉ mục. Đây là bước quan trọng khi xuất bản trang mới, cập nhật nội dung, di chuyển website hoặc điều tra tình trạng URL không xuất hiện trong kết quả tìm kiếm.

Cần phân biệt dữ liệu về phiên bản URL mà công cụ tìm kiếm đã xử lý trước đó với kết quả kiểm tra trực tiếp tại thời điểm hiện tại. Một URL có thể đang được lập chỉ mục nhưng bản HTML mới chưa được crawl; live test có thể tải thành công nhưng URL vẫn chưa được đưa vào chỉ mục; hoặc URL đã được lập chỉ mục nhưng không xếp hạng cho truy vấn mong muốn. Mỗi trạng thái đòi hỏi cách kiểm tra và xử lý khác nhau.

Bài học này hướng dẫn sử dụng Google Search Console URL Inspection và công cụ kiểm tra URL trong Bing Webmaster Tools, đọc các trạng thái thường gặp, kiểm tra canonical, robots, phản hồi máy chủ và nội dung sau render, gửi yêu cầu lập chỉ mục đúng lúc, đối chiếu báo cáo tổng hợp và xác minh sau khi sửa. Mục tiêu là dùng dữ liệu của từng công cụ để tìm đúng nguyên nhân, không xem một nút “Request indexing” như cách giải quyết mọi vấn đề.

## 1. Hiểu đúng trạng thái của một URL

Một URL đi qua nhiều giai đoạn trước khi có thể xuất hiện trong kết quả tìm kiếm. Công cụ của máy tìm kiếm cung cấp bằng chứng về một số giai đoạn đó, nhưng không phải công cụ nào cũng hiển thị toàn bộ quá trình.

### Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Câu hỏi tiếp theo |
|---|---|---|
| Chưa được phát hiện | Công cụ chưa biết URL qua nguồn khám phá mà nó đã xử lý | Có liên kết nội bộ, sitemap hoặc nguồn khám phá không? |
| Đã phát hiện, chưa crawl | Công cụ biết URL nhưng chưa tải trang trong lần xử lý được báo cáo | Có vấn đề crawl, cấu trúc URL hoặc mức ưu tiên không? |
| Đã crawl | Crawler đã truy cập và nhận phản hồi | Nội dung, mã HTTP, robots và canonical có đúng không? |
| Đã render | Nội dung phụ thuộc JavaScript đã được xử lý trong môi trường kiểm tra | Nội dung chính và liên kết có xuất hiện không? |
| Đã lập chỉ mục | URL hoặc phiên bản chuẩn được công cụ chọn đưa vào chỉ mục | Có đang được chọn cho truy vấn phù hợp không? |
| Đang hiển thị tìm kiếm | Trang được trả về cho một số truy vấn | Vị trí, CTR, intent và cạnh tranh ra sao? |

Các trạng thái không nhất thiết xảy ra ngay sau nhau hoặc cập nhật đồng thời. Báo cáo có thể phản ánh lần crawl trước, còn live test phản ánh khả năng truy cập tại thời điểm kiểm tra.

### Được lập chỉ mục không đồng nghĩa có thứ hạng

Trạng thái “đã lập chỉ mục” chỉ cho biết URL được ghi nhận trong chỉ mục của công cụ tại thời điểm dữ liệu tương ứng. Nó không bảo đảm:
- URL xuất hiện cho mọi truy vấn liên quan.
- URL giữ một vị trí cố định.
- Công cụ sẽ chọn URL đó thay cho mọi phiên bản tương tự trong mọi ngữ cảnh.
- Nội dung mới nhất đã được crawl và xử lý.
- Trang sẽ tạo traffic hoặc chuyển đổi.

Muốn đánh giá khả năng hiển thị, cần kết hợp dữ liệu hiệu suất tìm kiếm, truy vấn, quốc gia, thiết bị và mục tiêu kinh doanh.

### Mỗi công cụ chỉ phản ánh hệ thống của nó

Google Search Console cung cấp dữ liệu về cách Google ghi nhận URL. Bing Webmaster Tools cung cấp dữ liệu về Bing. Một URL được lập chỉ mục trên Google không có nghĩa Bing cũng đã lập chỉ mục, và ngược lại. Không dùng kết quả từ một công cụ để khẳng định trạng thái trên tất cả công cụ tìm kiếm.

## 2. Chuẩn bị trước khi kiểm tra URL

Trước khi mở công cụ, cần xác định đúng URL, đúng website và mục tiêu kiểm tra. Nhiều kết quả sai xuất phát từ việc kiểm tra nhầm phiên bản host hoặc URL có tham số.

### Xác minh quyền sở hữu website

Với Google Search Console, tài khoản cần có quyền phù hợp trên property muốn kiểm tra. Với Bing Webmaster Tools, website cũng cần được thêm và xác minh theo phương thức được hỗ trợ.

Nếu chưa có quyền, hãy nhờ quản trị viên cấp quyền truy cập phù hợp. Không dùng tài khoản hoặc property của website khác để suy luận dữ liệu.

### Dùng URL đầy đủ và chính xác

Kiểm tra URL ở dạng công khai mà người dùng truy cập, gồm:
- Giao thức HTTP hoặc HTTPS.
- Host www hoặc non-www.
- Đường dẫn và dấu gạch cuối.
- Chữ hoa/thường nếu máy chủ phân biệt.
- Tham số truy vấn nếu chúng có ý nghĩa.
- Phiên bản ngôn ngữ hoặc khu vực.

Ví dụ, những URL dưới đây có thể là các địa chỉ khác nhau trong hệ thống:

~~~text
https://www.example.com/seo/
https://example.com/seo/
http://www.example.com/seo/
https://www.example.com/seo/?source=email
https://www.example.com/vi/seo/
~~~

Không tự xóa tham số hoặc đổi host trước khi kiểm tra. Nếu website có canonical hoặc redirect, hãy ghi nhận URL đầu vào và URL đích cuối.

### Ghi mục tiêu kiểm tra

Trước khi tra cứu, xác định câu hỏi:
- URL mới đã được Google biết tới chưa?
- URL đã được lập chỉ mục chưa?
- Google đang chọn canonical nào?
- Crawler có truy cập được URL hiện tại không?
- Trang mới cập nhật đã được crawl chưa?
- PDF hoặc ảnh có bị lập chỉ mục ngoài ý muốn không?
- URL có bị noindex, robots hoặc lỗi máy chủ không?

Một mục tiêu rõ giúp chọn đúng báo cáo và tránh gửi yêu cầu lập chỉ mục khi chưa tìm nguyên nhân.

### Ghi lại thông tin nền

Nên lưu:
- URL được kiểm tra.
- Loại trang hoặc tài nguyên.
- Ngày xuất bản/cập nhật gần nhất.
- Thời điểm kiểm tra.
- Công cụ và property.
- Trạng thái được báo cáo.
- Hành động đã thực hiện.

Dữ liệu này giúp so sánh trước và sau thay đổi, đặc biệt khi công cụ tìm kiếm chưa cập nhật ngay.

## 3. Sử dụng Google Search Console URL Inspection

URL Inspection là công cụ kiểm tra một URL cụ thể trong property Search Console. Nó giúp xem thông tin Google đã ghi nhận về URL và có thể chạy kiểm tra trực tiếp để xem Google có thể truy cập phiên bản hiện tại hay không.

### Mở công cụ và nhập URL

Quy trình cơ bản:
1. Đăng nhập Google Search Console bằng tài khoản có quyền trên website.
2. Chọn đúng property.
3. Dùng thanh kiểm tra URL ở phía trên giao diện.
4. Nhập URL đầy đủ cần kiểm tra.
5. Chờ công cụ trả dữ liệu đã ghi nhận.
6. Đọc trạng thái, chi tiết lập chỉ mục và thông tin liên quan.

URL phải thuộc property đang chọn. Nếu kiểm tra nhầm property, công cụ có thể báo URL không thuộc property hoặc không trả dữ liệu mong muốn.

### Dữ liệu đã ghi nhận và live test

URL Inspection có hai góc nhìn cần phân biệt:

- **Dữ liệu trong chỉ mục:** cho biết Google đã ghi nhận URL như thế nào ở lần xử lý trước, bao gồm trạng thái lập chỉ mục và một số thông tin về lần crawl.
- **Test Live URL:** kiểm tra phiên bản hiện tại mà Google có thể truy cập tại thời điểm kiểm tra.

Dữ liệu trong chỉ mục có thể cũ hơn nội dung vừa cập nhật. Live test thành công không có nghĩa URL đã được lập chỉ mục, và cũng không bảo đảm Google sẽ chọn lập chỉ mục sau đó.

### Các thông tin thường cần xem

Tùy trạng thái URL và loại tài nguyên, công cụ có thể hiển thị:
- Trạng thái URL trong chỉ mục.
- Thời điểm crawl gần nhất được ghi nhận.
- Crawler được dùng.
- Crawler có được phép truy cập không.
- Trang có được phép lập chỉ mục không.
- Tình trạng fetch hoặc phản hồi.
- URL canonical do website khai báo.
- Canonical mà Google chọn, khi có dữ liệu.
- Sitemap hoặc trang giới thiệu URL nếu được ghi nhận.
- Thông tin về dữ liệu có cấu trúc hoặc trải nghiệm liên quan trong những phần kiểm tra tương ứng.

Không phải mọi trường đều có mặt cho mọi URL. Nếu URL chưa được crawl hoặc chưa được lập chỉ mục, một số thông tin có thể không tồn tại.

## 4. Đọc kết quả lập chỉ mục trong URL Inspection

Khi mở URL Inspection, hãy đọc trạng thái tổng quan trước, sau đó mở chi tiết để tìm nguyên nhân. Không dừng lại ở dòng “URL is on Google” hoặc “URL is not on Google”.

### URL is on Google

Trạng thái này cho biết URL hoặc phiên bản được Google ghi nhận đã có trong chỉ mục. Tiếp theo cần kiểm tra:
- Google chọn URL canonical nào?
- Lần crawl gần nhất có trước hay sau lần cập nhật nội dung?
- Nội dung quan trọng có được xử lý đúng không?
- URL có hiển thị cho truy vấn mục tiêu trong báo cáo hiệu suất không?

Nếu URL đã được index nhưng không có impressions, vấn đề có thể liên quan tới nhu cầu tìm kiếm, intent, mức độ phù hợp, cạnh tranh hoặc hiệu suất; không nhất thiết là lỗi indexing.

### URL is not on Google

Đây là kết quả tổng quát cho biết URL không có trong chỉ mục của Google theo dữ liệu đang xem. Phải đọc lý do chi tiết, chẳng hạn:
- URL chưa được biết tới.
- Đã phát hiện nhưng chưa crawl.
- Đã crawl nhưng hiện chưa được lập chỉ mục.
- Bị chặn bởi robots.txt.
- Có chỉ thị noindex.
- Là URL chuyển hướng.
- Là trang trùng lặp hoặc Google chọn canonical khác.
- Trả về lỗi hoặc bị đánh giá là soft 404.

Không có một hành động sửa chung cho tất cả trường hợp này.

### Last crawl

Last crawl là thời điểm Google ghi nhận lần crawl gần nhất của URL. Nếu thời điểm đó trước ngày cập nhật, dữ liệu chỉ mục có thể chưa phản ánh nội dung mới.

Không nên kết luận crawler đã bỏ qua thay đổi chỉ từ một mốc thời gian. Hãy đối chiếu live test, log máy chủ và lần cập nhật thực tế.

### Crawled as

Thông tin này cho biết loại crawler Google sử dụng khi truy cập URL, thường liên quan tới smartphone hoặc desktop tùy hệ thống và trường hợp. Website cần bảo đảm nội dung chính, liên kết, metadata và trải nghiệm không bị thiếu trên phiên bản Google dùng để crawl.

### Crawl allowed? và Indexing allowed?

- **Crawl allowed?** cho biết Google có được phép truy cập URL theo quy tắc crawl đang áp dụng hay không.
- **Indexing allowed?** cho biết có chỉ thị ngăn lập chỉ mục mà Google nhận diện được hay không.

Nếu crawl bị chặn, Google có thể không tải được trang để đọc meta robots. Nếu indexing không được phép, hãy tìm meta robots hoặc X-Robots-Tag và kiểm tra cấu hình ở response thực tế.

### Page fetch

Thông tin fetch giúp biết việc lấy trang có thành công hay gặp lỗi. Nếu fetch thất bại, kiểm tra mã HTTP, máy chủ, DNS, TLS, CDN, WAF và các quy tắc bảo vệ bot.

### Referring page và referring sitemap

Nếu công cụ hiển thị trang giới thiệu hoặc sitemap liên quan, hãy dùng dữ liệu này để hiểu Google có thể đã phát hiện URL từ đâu. Không phải URL nào cũng có đầy đủ thông tin nguồn giới thiệu. Thiếu trường này không tự chứng minh website không có liên kết nội bộ.

## 5. Dùng Test Live URL để kiểm tra phiên bản hiện tại

Live test hữu ích sau khi sửa nội dung, robots, canonical, lỗi máy chủ hoặc rendering. Nó kiểm tra khả năng truy cập hiện tại của URL từ môi trường kiểm tra của Google.

### Chạy live test

1. Mở URL Inspection.
2. Chọn chức năng Test Live URL.
3. Chờ kiểm tra hoàn tất.
4. Đọc kết quả fetch và crawl.
5. Mở phần xem trang đã kiểm tra nếu giao diện cung cấp.
6. Kiểm tra ảnh chụp, HTML hoặc tài nguyên được tải khi có.

Live test có thể giúp phát hiện trang bị chặn, lỗi truy cập, chỉ thị noindex hoặc sự cố render. Kết quả phản ánh thời điểm kiểm tra; nó không phải kết luận cuối cùng về indexing.

### Kiểm tra nội dung được render

So sánh nội dung Google có thể xử lý với nội dung mà người dùng nhìn thấy:
- Tiêu đề chính.
- Nội dung cốt lõi.
- Liên kết nội bộ.
- Canonical và meta robots.
- Hình ảnh quan trọng.
- Nội dung tải từ API.
- Thông tin sản phẩm, giá hoặc tình trạng.
- Ngôn ngữ và phiên bản khu vực.

Nếu phần nội dung quan trọng vắng trong kết quả render, kiểm tra JavaScript, API, quyền truy cập tài nguyên và lỗi trình duyệt.

### Live test không thay thế dữ liệu chỉ mục

Một live test thành công có thể cho thấy URL hiện có thể crawl và không bị chặn bởi một số chỉ thị, nhưng không bảo đảm:
- URL sẽ được đưa vào chỉ mục.
- Google sẽ chọn canonical do website khai báo.
- Nội dung sẽ xếp hạng.
- Các thay đổi đã được xử lý trên toàn bộ hệ thống.
- Trang sẽ xuất hiện ngay khi người dùng tìm kiếm.

Sau khi live test, vẫn cần theo dõi dữ liệu chỉ mục sau lần crawl và xử lý tiếp theo.

## 6. Hiểu các trạng thái URL thường gặp trong Google Search Console

Các nhãn trong báo cáo lập chỉ mục và URL Inspection giúp phân nhóm nguyên nhân. Tên hiển thị có thể thay đổi theo giao diện và ngôn ngữ; cần đọc phần mô tả chi tiết tại thời điểm kiểm tra.

### Discovered – currently not indexed

Google đã biết URL nhưng chưa crawl trong dữ liệu được báo cáo.

Kiểm tra:
- Liên kết nội bộ có đủ rõ và dễ khám phá không?
- URL có nằm trong sitemap phù hợp không?
- Có quá nhiều URL tham số hoặc trang trùng lặp không?
- Máy chủ có lỗi hoặc phản hồi chậm không?
- URL có thực sự cần được lập chỉ mục không?

Không thể kết luận chính xác lý do chỉ từ trạng thái này. Hãy xem nhóm URL cùng loại, cấu trúc website và log.

### Crawled – currently not indexed

Google đã crawl URL nhưng hiện chưa đưa vào chỉ mục.

Kiểm tra:
- Nội dung có hữu ích và khác biệt không?
- Trang có phục vụ một nhu cầu rõ không?
- Có nội dung trùng lặp hoặc gần giống URL khác không?
- Canonical có nhất quán không?
- Trang có phải soft 404 hoặc trang trống không?
- Nội dung sau render có đầy đủ không?

Đừng chỉ thêm từ khóa hoặc yêu cầu index lặp lại. Cần cải thiện lý do khiến trang chưa đủ điều kiện hoặc chưa được chọn.

### Duplicate, Google chose different canonical than user

Website khai báo một canonical nhưng Google chọn URL khác.

Kiểm tra:
- Nội dung giữa hai URL có thực sự tương đương không?
- Internal links và sitemap có trỏ nhất quán không?
- Redirect có chỉ về phiên bản mong muốn không?
- Canonical có đúng URL tuyệt đối và trả mã thành công không?
- Có khác biệt về ngôn ngữ, thị trường hoặc nội dung làm hai trang không tương đương không?

Nếu hai trang thực sự khác mục tiêu, không nên ép canonical hợp nhất chỉ để giảm số URL. Nếu chúng trùng lặp, hãy củng cố tín hiệu chuẩn hóa.

### Alternate page with proper canonical tag

URL được xem là phiên bản thay thế và có canonical phù hợp tới URL đại diện. Đây có thể là trạng thái mong muốn nếu chiến lược canonical đúng.

Kiểm tra URL canonical có được lập chỉ mục và là phiên bản cần xuất hiện hay không. Không cần cố index mọi biến thể nếu chúng chỉ là phiên bản trùng lặp.

### Excluded by noindex

Google đã nhận diện chỉ thị noindex.

Kiểm tra:
- Đây có phải URL cần index không?
- Meta robots có được thêm bởi CMS hoặc template không?
- X-Robots-Tag có được thêm từ server hoặc CDN không?
- Có nhiều chỉ thị xung đột không?
- Noindex có được áp dụng nhầm trên một nhóm trang không?

Nếu trang cần index, sửa nguồn phát chỉ thị rồi kiểm tra lại HTML và header. Nếu noindex là chủ đích, xác nhận các tín hiệu khác nhất quán.

### Blocked by robots.txt

Google bị ngăn truy cập URL theo quy tắc robots.txt.

Kiểm tra:
- Rule nào đang chặn?
- Rule áp dụng cho user-agent nào?
- URL có thực sự cần crawl không?
- Có đang kỳ vọng Google đọc noindex nhưng lại chặn URL không?
- Có tài nguyên cần render bị chặn không?

Nếu cần Google đọc noindex hoặc nội dung trang, phải cho phép crawler truy cập phù hợp.

### Page with redirect

URL chuyển hướng sang một địa chỉ khác. Kiểm tra URL đích, mã redirect, chuỗi chuyển hướng và việc internal links/sitemap có còn trỏ tới URL cũ không.

Nếu redirect là chủ đích, thường cần cập nhật các nguồn nội bộ tới URL cuối. Không cố lập chỉ mục URL chuyển hướng.

### Not found (404), soft 404 và server error

- **404/410:** URL không có tài nguyên theo phản hồi máy chủ.
- **Soft 404:** phản hồi có thể là 200 nhưng nội dung cho thấy trang không tồn tại hoặc không có giá trị.
- **Server error (5xx):** máy chủ không xử lý request thành công.

Kiểm tra nội dung thực, mã trạng thái, log và template. Đừng redirect mọi trang lỗi về trang chủ; chỉ chuyển hướng khi có trang thay thế phù hợp.

## 7. Kiểm tra canonical và phiên bản URL được chọn

Canonical là một trong những thông tin quan trọng khi đọc URL Inspection. Website có thể khai báo một URL chuẩn, nhưng công cụ tìm kiếm có thể chọn một URL khác dựa trên nhiều tín hiệu.

### User-declared canonical

Đây là URL canonical do website khai báo, thường qua thẻ:

~~~html
<link rel="canonical" href="https://www.example.com/huong-dan/">
~~~

Kiểm tra:
- Canonical có phải URL tuyệt đối hợp lệ không?
- Có trỏ về URL trả 200 không?
- Có trỏ tới trang cùng nội dung hoặc phiên bản tương đương không?
- Có bị template thêm sai theo tham số không?
- Có nhất quán giữa HTML và các hệ thống tạo trang không?

### Google-selected canonical

Đây là URL Google chọn làm đại diện trong chỉ mục theo dữ liệu được báo cáo. Nếu khác với user-declared canonical, cần tìm tín hiệu không nhất quán.

### Những tín hiệu cần đối chiếu

| Thành phần | Câu hỏi |
|---|---|
| Canonical | Website khai báo URL nào? |
| Redirect | URL cũ có chuyển tới URL chuẩn không? |
| Internal links | Các trang nội bộ đang liên kết phiên bản nào? |
| Sitemap | Sitemap chứa URL chuẩn hay biến thể? |
| Nội dung | Các URL có thực sự trùng lặp hoặc gần giống? |
| Hreflang | Phiên bản ngôn ngữ/khu vực có được nối đúng? |
| HTTP/HTTPS và host | Có nhiều phiên bản truy cập được không? |

Không nên thay canonical chỉ vì muốn một URL cụ thể xuất hiện. Trước hết cần xác định trang nào là phiên bản đại diện phù hợp cho người dùng và công cụ tìm kiếm.

## 8. Kiểm tra robots, HTTP và khả năng crawl từ công cụ tìm kiếm

Khi trạng thái cho thấy URL không được crawl hoặc không được index, kiểm tra các tín hiệu kỹ thuật trên URL công khai.

### Kiểm tra robots.txt

- Mở robots.txt của đúng host.
- Xác định user-agent và rule áp dụng.
- Kiểm tra wildcard, Allow và Disallow.
- Đối chiếu URL và tài nguyên cần thiết cho render.
- Không dùng robots.txt để bảo vệ nội dung riêng tư.

Robots.txt có phạm vi theo host, nên phiên bản www và non-www hoặc các subdomain có thể có chính sách khác nhau.

### Kiểm tra meta robots

Trong HTML ban đầu, tìm:
- meta name="robots"
- meta name theo crawler cụ thể
- các giá trị noindex, nofollow và directive khác
- thẻ meta trùng lặp hoặc bị JavaScript thay đổi

Meta robots cần nằm trong head và crawler phải truy cập được trang để đọc.

### Kiểm tra X-Robots-Tag

Với PDF, ảnh hoặc tài nguyên khác, kiểm tra HTTP response header của chính URL tài nguyên. Có thể dùng:

~~~bash
curl -sS -D - -o /dev/null https://www.example.com/tai-lieu/huong-dan.pdf
~~~

Đọc status, Content-Type, X-Robots-Tag và Location nếu có redirect. Nếu nghi ngờ HEAD trả khác GET, xác minh bằng request GET.

### Kiểm tra mã HTTP

| Mã | Cách hiểu ban đầu | Hành động |
|---|---|---|
| 200 | Request thành công | Kiểm tra nội dung, robots và canonical |
| 301/308 | Chuyển hướng vĩnh viễn | Kiểm tra URL đích cuối |
| 302/307 | Chuyển hướng tạm thời | Xác nhận tính tạm thời |
| 404/410 | Không tìm thấy/đã gỡ | Kiểm tra link và quyết định xử lý |
| 403 | Bị từ chối | Kiểm tra WAF, quyền và bot |
| 429 | Bị giới hạn request | Kiểm tra rate limit |
| 5xx | Lỗi máy chủ | Kiểm tra ứng dụng và hạ tầng |

Một phản hồi 200 chưa chắc có nội dung hữu ích; cần đọc cả body và render.

## 9. Kiểm tra JavaScript và nội dung được render

Một trang có thể hoạt động bình thường trên trình duyệt nhưng công cụ tìm kiếm nhận được nội dung khác nếu dữ liệu phụ thuộc JavaScript.

### So sánh HTML và trang đã render

Kiểm tra:
- Nội dung HTML ban đầu.
- DOM sau khi JavaScript chạy.
- Kết quả render trong live test.
- Ảnh chụp màn hình nếu công cụ cung cấp.
- Request tới API và tài nguyên liên quan.

Đặc biệt chú ý:
- H1 và nội dung chính.
- Danh sách sản phẩm.
- Giá và tình trạng.
- Canonical và robots.
- Liên kết nội bộ.
- Nội dung đa ngôn ngữ.

### Các nguyên nhân thường gặp

- API yêu cầu cookie hoặc token không có trong môi trường crawler.
- JavaScript lỗi hoặc phụ thuộc script bên thứ ba.
- Nội dung chỉ tải sau click hoặc thao tác đặc biệt.
- CSS/JS bị chặn hoặc trả lỗi.
- Server trả HTML khác theo user-agent.
- CDN cache HTML cũ.
- Nội dung tải quá muộn hoặc không ổn định.

### Cách xử lý

Cung cấp nội dung và liên kết quan trọng theo cách có thể truy cập ổn định. Cân nhắc server-side rendering hoặc prerendering khi phù hợp kiến trúc. Không cần chuyển toàn bộ website sang một mô hình render chỉ vì một URL live test gặp vấn đề; hãy tìm nguyên nhân cụ thể.

## 10. Kiểm tra trạng thái URL trong Bing Webmaster Tools

Bing Webmaster Tools cung cấp dữ liệu về website trong hệ thống Bing. Giao diện và tên tính năng có thể thay đổi, nhưng quy trình chung là chọn website đã xác minh, mở công cụ kiểm tra URL và xem dữ liệu được Bing ghi nhận.

### Quy trình kiểm tra cơ bản

1. Đăng nhập Bing Webmaster Tools.
2. Chọn đúng website đã xác minh.
3. Mở URL Inspection hoặc công cụ kiểm tra URL tương ứng.
4. Nhập URL đầy đủ.
5. Xem trạng thái index và thông tin crawl được cung cấp.
6. Nếu công cụ hỗ trợ kiểm tra trực tiếp, chạy live URL test.
7. Đọc các vấn đề về crawl, SEO hoặc dữ liệu có cấu trúc nếu được hiển thị.

### Đọc dữ liệu trong ngữ cảnh Bing

Có thể dùng công cụ để xác định:
- Bing có ghi nhận URL trong chỉ mục không.
- Thông tin crawl gần nhất nếu được cung cấp.
- URL có gặp vấn đề truy cập hoặc nội dung không.
- Các lỗi SEO hoặc markup được công cụ phát hiện.
- Trạng thái kiểm tra trực tiếp nếu có.

Không giả định mọi trường dữ liệu trong Bing giống hệt Google Search Console. Ghi lại đúng nhãn và nội dung mà công cụ hiển thị.

### URL Submission và IndexNow

Bing hỗ trợ các cơ chế thông báo URL mới hoặc URL đã cập nhật, trong đó có URL Submission và IndexNow theo điều kiện triển khai. Những cơ chế này giúp thông báo thay đổi tới công cụ tham gia, nhưng không bảo đảm URL được lập chỉ mục hoặc xếp hạng.

Trước khi gửi:
- Xác nhận URL công khai và hoạt động.
- Sửa robots, canonical và nội dung.
- Gửi đúng URL chuẩn.
- Tránh gửi lặp hàng loạt URL không thay đổi.
- Theo dõi phản hồi và trạng thái sau đó.

### Không dùng dữ liệu Bing để kết luận về Google

Bing và Google có crawler, hệ thống lập chỉ mục, chính sách và thời điểm xử lý riêng. Nếu Bing index nhưng Google chưa index, hãy kiểm tra từng hệ thống và so sánh tín hiệu kỹ thuật; không suy luận rằng công cụ còn lại phải có cùng kết quả.

## 11. Sử dụng các báo cáo tổng hợp để tìm vấn đề theo nhóm URL

URL Inspection phù hợp cho một URL cụ thể. Khi nhiều trang gặp cùng vấn đề, cần xem báo cáo tổng hợp để xác định phạm vi.

### Page indexing report trong Search Console

Báo cáo lập chỉ mục trang nhóm URL theo trạng thái hoặc lý do được ghi nhận. Có thể dùng để:
- Xem số URL được lập chỉ mục và chưa được lập chỉ mục.
- Xác định nhóm URL có lỗi crawl hoặc noindex.
- Phát hiện trang trùng lặp và canonical.
- Theo dõi xu hướng sau khi triển khai thay đổi.
- Mở ví dụ URL trong từng nhóm để kiểm tra.

Số liệu báo cáo có thể khác với danh sách URL từ crawler nội bộ do thời điểm, phạm vi và cách phân loại.

### Sitemaps report

Báo cáo sitemap giúp xem sitemap đã gửi, thời điểm đọc gần nhất và các thông tin xử lý mà Search Console cung cấp. Dùng nó để kiểm tra:
- Đã gửi đúng sitemap chưa?
- Sitemap có thể được đọc không?
- Có lỗi định dạng hoặc URL không hợp lệ không?
- URL trong sitemap có nhất quán với canonical không?

Sitemap được đọc thành công không có nghĩa mọi URL trong đó được index.

### Crawl Stats

Crawl Stats giúp xem hoạt động crawl của Google trên host ở mức tổng quan, chẳng hạn request, phản hồi, kích thước tải và thời gian phản hồi. Dùng dữ liệu này để tìm biến động hoặc vấn đề máy chủ theo thời gian.

Không dùng một lần tăng hoặc giảm request làm bằng chứng duy nhất về vấn đề SEO. Hãy so sánh theo khoảng thời gian và đối chiếu log.

### Manual Actions và Security Issues

Nếu website có vấn đề về hành động thủ công hoặc bảo mật, cần xem các báo cáo tương ứng trong Search Console. Những báo cáo này có phạm vi khác với trạng thái index của một URL. Đọc nguyên nhân và hướng dẫn khắc phục cụ thể, sau đó kiểm tra lại.

### Kết hợp dữ liệu với crawl audit

Một crawler SEO có thể giúp rà soát nhiều URL cùng lúc; Search Console cho biết Google ghi nhận gì; server log cho biết request thực tế. Hãy kết hợp để phân biệt:
- URL chưa được khám phá.
- URL đã được biết nhưng chưa crawl.
- URL đã crawl nhưng chưa index.
- URL index dưới canonical khác.
- URL bị lỗi ở máy chủ hoặc render.

## 12. Chẩn đoán theo tình huống thực tế

Không có một cách sửa áp dụng cho mọi trạng thái. Dưới đây là các tình huống phổ biến và cách điều tra.

### Trang mới xuất bản chưa xuất hiện trong Google

Kiểm tra:
1. URL trả về 200 và nội dung hoàn chỉnh.
2. Không có noindex hoặc robots chặn.
3. Canonical trỏ tới đúng URL.
4. Có liên kết nội bộ từ trang đã được crawl.
5. Sitemap chứa URL chuẩn nếu phù hợp.
6. Live test truy cập và render được.
7. Báo cáo index cho biết URL chưa phát hiện, chưa crawl hay đã crawl nhưng chưa index.

Nếu URL chưa được phát hiện, cải thiện đường khám phá. Nếu đã crawl nhưng chưa index, xem nội dung, tính độc lập và chất lượng. Chỉ gửi yêu cầu index sau khi đã xác minh điều kiện cơ bản.

### Nội dung đã cập nhật nhưng Google hiển thị bản cũ

Kiểm tra:
- Last crawl có trước ngày cập nhật không?
- Live test có hiển thị nội dung mới không?
- CDN hoặc cache có trả HTML cũ không?
- Nội dung có được cập nhật ở đúng URL canonical không?
- Có nhiều URL phiên bản khác nhau không?

Sau khi xác nhận phiên bản hiện tại hoạt động đúng, có thể yêu cầu Google crawl lại nếu thay đổi đáng kể. Sau đó theo dõi thời điểm crawl mới và dữ liệu chỉ mục.

### URL đã crawl nhưng chưa index

Kiểm tra:
- Trang có giá trị độc lập và đáp ứng nhu cầu rõ không?
- Nội dung có trùng lặp với trang khác không?
- Có canonical hoặc redirect không?
- Trang có soft 404, nội dung mỏng hoặc thiếu dữ liệu chính không?
- Nội dung render có đầy đủ không?

Sửa chất lượng hoặc tín hiệu kỹ thuật theo nguyên nhân. Gửi yêu cầu index lặp lại mà không thay đổi vấn đề thường không giúp giải quyết.

### Google chọn canonical khác

Đối chiếu canonical, redirect, internal links, sitemap và nội dung. Nếu URL khác là phiên bản đại diện đúng, cập nhật liên kết và sitemap theo URL đó. Nếu Google chọn nhầm, làm rõ tín hiệu chuẩn hóa và kiểm tra xem các trang có thật sự tương đương không.

### Live test báo không thể crawl

Kiểm tra robots.txt, mã HTTP, DNS, TLS, WAF, firewall, xác thực, CDN và tài nguyên cần thiết. Dùng log để xác định request có tới máy chủ hay không và phản hồi nào được trả về.

### URL đã index nhưng không có traffic

Mở báo cáo hiệu suất để xem impressions, clicks và truy vấn. Kiểm tra:
- Có nhu cầu tìm kiếm không?
- Nội dung có khớp intent không?
- Title và snippet có mô tả đúng không?
- Trang có bị cạnh tranh bởi URL khác không?
- Quốc gia và thiết bị có phù hợp không?
- Trang có bị mất vị trí hoặc thay đổi SERP không?

Đây có thể là vấn đề hiển thị hoặc mức độ phù hợp, không phải lỗi lập chỉ mục.

## 13. Gửi yêu cầu lập chỉ mục đúng lúc

Trong Google Search Console, sau khi sửa URL, có thể dùng Request indexing để yêu cầu Google xem xét crawl lại. Công cụ tương tự của Bing hoặc cơ chế IndexNow có thể thông báo URL mới/cập nhật theo phạm vi hỗ trợ.

### Khi nào nên yêu cầu?

Có thể cân nhắc khi:
- Trang mới quan trọng vừa xuất bản.
- Nội dung chính được cập nhật đáng kể.
- Đã sửa lỗi kỹ thuật khiến crawler không truy cập được.
- Đã sửa canonical hoặc noindex sai.
- Đã khắc phục lỗi render hoặc máy chủ.

Không cần yêu cầu cho mọi URL sau mỗi chỉnh sửa nhỏ như sửa dấu câu hoặc thay đổi định dạng không ảnh hưởng nội dung.

### Trước khi gửi yêu cầu

Kiểm tra:
- URL đúng và là phiên bản chuẩn.
- Phản hồi HTTP thành công.
- Không bị robots chặn.
- Không có noindex ngoài ý muốn.
- Canonical phù hợp.
- Nội dung đã được xuất bản công khai.
- Live test không phát hiện vấn đề truy cập nghiêm trọng.

### Gửi yêu cầu không bảo đảm index

Yêu cầu lập chỉ mục chỉ là yêu cầu xem xét crawl hoặc xử lý URL. Nó:
- Không bảo đảm crawler truy cập ngay.
- Không bảo đảm URL được lập chỉ mục.
- Không bảo đảm canonical website khai báo sẽ được chọn.
- Không bảo đảm thứ hạng hoặc traffic.
- Có thể chịu giới hạn về tần suất hoặc quota.

Nếu công cụ báo đã nhận yêu cầu, điều đó không có nghĩa quá trình indexing đã hoàn tất.

### Không lặp yêu cầu liên tục

Nếu trạng thái không thay đổi, hãy xem lại nguyên nhân và dữ liệu mới. Gửi đi gửi lại cùng một URL mà không thay đổi nội dung hoặc kỹ thuật không thay thế được quá trình chẩn đoán.

## 14. Theo dõi và xác minh sau khi sửa

Sau thay đổi, cần lưu mốc thời gian và xác định bằng chứng nào sẽ chứng minh vấn đề đã được giải quyết.

### Lưu trạng thái trước khi sửa

Ghi:
- URL.
- Trạng thái index hiện tại.
- Last crawl.
- User-declared canonical.
- Search engine-selected canonical nếu có.
- Crawl allowed và indexing allowed.
- Kết quả live test.
- Mã HTTP và header.
- Nội dung hoặc template liên quan.

### Xác minh theo loại thay đổi

| Thay đổi | Bằng chứng cần kiểm tra |
|---|---|
| Bỏ noindex sai | HTML/header không còn noindex; crawler được phép index |
| Sửa robots.txt | Live test hoặc kiểm tra crawl cho thấy URL được truy cập |
| Sửa canonical | HTML canonical đúng; tín hiệu nội bộ và sitemap nhất quán |
| Sửa redirect | URL đích cuối trả thành công; link nội bộ cập nhật |
| Sửa JavaScript | Nội dung và liên kết xuất hiện trong render |
| Sửa lỗi 5xx | Log và live test cho thấy phản hồi ổn định |
| Thêm liên kết nội bộ | Crawl audit phát hiện đường dẫn tới URL |
| Cập nhật nội dung | Live test và lần crawl sau phản ánh nội dung mới |

### Phân biệt xác minh kỹ thuật với xác minh index

Có thể xác minh cấu hình đã sửa ngay bằng HTML, header, log và live test. Nhưng trạng thái index chỉ thay đổi sau khi công cụ tìm kiếm crawl và xử lý lại. Hai mốc này cần được ghi riêng.

### Theo dõi hiệu suất sau indexing

Khi URL được index, theo dõi:
- Impressions và clicks.
- Truy vấn thực tế.
- CTR và vị trí trung bình.
- Quốc gia và thiết bị.
- Hành vi trên trang.
- Chuyển đổi.

Đừng kết luận thay đổi ranking chỉ từ trạng thái index. Cần xem dữ liệu hiệu suất trong một khoảng thời gian phù hợp và xét các biến động khác.

## 15. Những lỗi khi dùng công cụ kiểm tra URL

| Lỗi | Vì sao không chính xác | Cách làm đúng |
|---|---|---|
| Chỉ xem dòng trạng thái tổng quan | Bỏ qua lý do cụ thể | Mở phần chi tiết và xem trạng thái crawl/index |
| Nhầm live test với dữ liệu chỉ mục | Live test không chứng minh URL đã index | Xem hai phần riêng biệt |
| Kiểm tra nhầm property hoặc host | Dữ liệu không thuộc URL cần kiểm tra | Chọn property và URL đầy đủ |
| Nghĩ URL on Google sẽ có traffic | Index không bảo đảm ranking | Xem Performance và truy vấn |
| Gửi yêu cầu index trước khi sửa lỗi | Công cụ vẫn có thể gặp nguyên nhân cũ | Kiểm tra robots, canonical, HTTP và render |
| Nghĩ sitemap bảo đảm index | Sitemap chỉ hỗ trợ discovery | Kiểm tra trạng thái URL riêng |
| Chỉ dùng Google để đánh giá Bing | Mỗi hệ thống có dữ liệu riêng | Kiểm tra trong công cụ tương ứng |
| Coi last crawl là dữ liệu thời gian thực | Last crawl phản ánh lần xử lý được ghi nhận | Chạy live test và đối chiếu log |
| Thấy canonical khác là lập tức đổi canonical | Có thể hai URL thực sự tương đương | Kiểm tra nội dung và tín hiệu toàn site |
| Dùng công cụ index để kiểm tra bảo mật | Noindex không bảo vệ dữ liệu | Kiểm tra xác thực và quyền truy cập |
| Không lưu thời điểm kiểm tra | Khó so sánh trước và sau | Lưu trạng thái và mốc thời gian |
| Chỉ kiểm tra một URL trong lỗi diện rộng | Bỏ sót vấn đề template | Lấy mẫu theo loại trang và nhóm URL |

## 16. Quy trình kiểm tra URL chuẩn hóa cho đội SEO

Quy trình sau có thể dùng cho URL mới, URL cập nhật hoặc URL đang có vấn đề.

**Bước 1: Xác định mục tiêu và URL**

Ghi URL đầy đủ, property, loại trang, mục tiêu index và thời điểm xuất bản/cập nhật.

**Bước 2: Kiểm tra dữ liệu đã ghi nhận**

Mở URL Inspection hoặc công cụ tương ứng. Lưu trạng thái, last crawl, canonical, crawl allowed và indexing allowed nếu có.

**Bước 3: Phân loại nguyên nhân**

Xác định vấn đề thuộc discovery, crawl, rendering, canonical, noindex, HTTP hay chất lượng nội dung.

**Bước 4: Chạy live test**

Kiểm tra khả năng truy cập phiên bản hiện tại, phản hồi, tài nguyên và nội dung được render.

**Bước 5: Đối chiếu cấu hình website**

Kiểm tra robots.txt, meta robots, X-Robots-Tag, canonical, redirect, sitemap và internal links.

**Bước 6: Kiểm tra dữ liệu kỹ thuật bổ sung**

Dùng crawl audit, server log và trình duyệt để xác minh request và nội dung thực tế.

**Bước 7: Sửa nguyên nhân gốc**

Sửa template, CMS, URL, máy chủ hoặc nội dung tùy vấn đề. Với lỗi diện rộng, ưu tiên sửa ở nguồn tạo ra lỗi.

**Bước 8: Xác minh phiên bản mới**

Chạy lại live test, kiểm tra HTML/header và URL đích. Lưu kết quả.

**Bước 9: Gửi yêu cầu xử lý khi phù hợp**

Dùng Request indexing, URL Submission hoặc IndexNow theo công cụ và điều kiện hỗ trợ. Không gửi hàng loạt không có chọn lọc.

**Bước 10: Theo dõi kết quả**

Kiểm tra lại trạng thái index sau khi crawler xử lý; theo dõi Performance để đánh giá khả năng hiển thị.

~~~mermaid
flowchart TD
    A["Chọn property và URL chính xác"] --> B["Đọc trạng thái trong chỉ mục"]
    B --> C["Xác định lý do và canonical"]
    C --> D["Chạy live URL test"]
    D --> E["Đối chiếu robots, HTTP, render và sitemap"]
    E --> F["Phân loại nguyên nhân"]
    F --> G["Sửa lỗi gốc"]
    G --> H["Kiểm tra lại HTML, header và live test"]
    H --> I{"Đã đáp ứng điều kiện?"}
    I -- "Chưa" --> F
    I -- "Rồi" --> J["Gửi yêu cầu crawl/index khi phù hợp"]
    J --> K["Theo dõi trạng thái index và hiệu suất"]
~~~

## 17. Mẫu ghi nhận kết quả kiểm tra URL

Đội SEO có thể dùng bảng sau trong ticket hoặc tài liệu audit để giữ lại bằng chứng.

| Trường | Giá trị cần ghi |
|---|---|
| URL được kiểm tra | URL đầy đủ |
| Search engine | Google, Bing hoặc công cụ khác |
| Property | Website/property được chọn |
| Loại trang | Bài viết, danh mục, sản phẩm, PDF, ảnh... |
| Thời điểm kiểm tra | Ngày, giờ và múi giờ |
| Trạng thái trong chỉ mục | Nhãn công cụ hiển thị |
| Last crawl | Thời điểm nếu có |
| Crawl allowed | Có/Không/Không rõ |
| Indexing allowed | Có/Không/Không rõ |
| User-declared canonical | URL khai báo |
| Selected canonical | URL công cụ chọn nếu có |
| Live test | Thành công/thất bại và chi tiết |
| HTTP status | Mã phản hồi cuối |
| Robots/header | Meta robots, X-Robots-Tag, robots.txt |
| Rendering | Nội dung chính và liên kết có xuất hiện không |
| Nguyên nhân | Vấn đề đã xác minh hoặc giả thuyết cần kiểm tra |
| Hành động | Việc đã sửa hoặc cần thực hiện |
| Người phụ trách | Vai trò hoặc người xử lý |
| Ngày kiểm tra lại | Mốc theo dõi |

### Ví dụ ghi nhận giả định

| Trường | Ví dụ |
|---|---|
| URL | https://www.example.com/huong-dan/ve-sinh/ |
| Search engine | Google |
| Trạng thái | Crawled – currently not indexed |
| Last crawl | Trước lần cập nhật nội dung |
| Crawl allowed | Yes |
| Indexing allowed | Yes |
| Canonical | URL tự tham chiếu |
| Live test | Fetch thành công |
| Rendering | Nội dung chính hiển thị |
| Nguyên nhân cần điều tra | Nội dung có thể gần trùng với bài hướng dẫn khác |
| Hành động | So sánh mục đích, hợp nhất nếu trùng hoặc bổ sung giá trị độc lập |
| Kiểm tra lại | Sau khi cập nhật và crawler xử lý lại |

Ví dụ chỉ minh họa cách ghi nhận; không đại diện dữ liệu của một website thực tế.

## 18. Checklist trước khi kết luận trạng thái URL

- [ ] Đã chọn đúng property và đúng search engine.
- [ ] Đã nhập URL đầy đủ, đúng host, giao thức và tham số.
- [ ] Đã ghi thời điểm kiểm tra.
- [ ] Đã đọc trạng thái trong chỉ mục và phần giải thích chi tiết.
- [ ] Đã phân biệt dữ liệu đã ghi nhận với live test.
- [ ] Đã xem Last crawl và crawler khi thông tin có sẵn.
- [ ] Đã kiểm tra Crawl allowed và Indexing allowed.
- [ ] Đã đối chiếu user-declared canonical với selected canonical.
- [ ] Đã kiểm tra robots.txt, meta robots và X-Robots-Tag.
- [ ] Đã kiểm tra HTTP status và redirect cuối.
- [ ] Đã kiểm tra nội dung và liên kết sau render.
- [ ] Đã kiểm tra sitemap và referring page nếu có.
- [ ] Đã phân biệt discovered, crawled, indexed và ranking.
- [ ] Đã xem báo cáo tổng hợp khi nhiều URL gặp vấn đề.
- [ ] Đã đối chiếu server log hoặc crawl audit khi cần.
- [ ] Đã sửa nguyên nhân trước khi gửi yêu cầu lập chỉ mục.
- [ ] Không xem yêu cầu index là bảo đảm được lập chỉ mục.
- [ ] Đã kiểm tra riêng Bing nếu mục tiêu bao gồm Bing.
- [ ] Đã lưu bằng chứng, hành động và mốc kiểm tra lại.
- [ ] Đã dùng Performance để đánh giá hiển thị sau indexing.

## Kết luận

Công cụ kiểm tra URL của máy tìm kiếm giúp đội SEO nhìn thấy cách từng hệ thống ghi nhận URL, thời điểm crawl, khả năng truy cập, chỉ thị lập chỉ mục và canonical được chọn. Google Search Console URL Inspection cung cấp dữ liệu về URL trong chỉ mục của Google và live test cho phiên bản hiện tại; Bing Webmaster Tools cung cấp góc nhìn tương ứng trong hệ thống Bing. Dữ liệu của các công cụ này không thể thay thế lẫn nhau.

Hãy đọc trạng thái chi tiết, phân biệt dữ liệu đã ghi nhận với kiểm tra trực tiếp, sau đó đối chiếu robots, HTTP, canonical, sitemap, liên kết nội bộ và nội dung sau render. Chỉ gửi yêu cầu lập chỉ mục sau khi URL đã hoạt động đúng và nguyên nhân kỹ thuật hoặc nội dung đã được xử lý. Cuối cùng, theo dõi trạng thái index riêng với impressions, clicks và thứ hạng: được lập chỉ mục là điều kiện để có cơ hội xuất hiện, không phải cam kết có traffic.
