# Đối chiếu bản trong chỉ mục và URL trực tiếp để phân biệt dữ liệu cũ với lỗi đang xảy ra

Khi một trang không xuất hiện trên Google hoặc Search Console báo lỗi lập chỉ mục, câu hỏi đầu tiên không nên chỉ là “URL có index được không?”. Cần xác định Google đang báo trạng thái của phiên bản nào: phiên bản đã được thu thập và lưu trong chỉ mục gần nhất, hay phiên bản đang được phục vụ trên website tại thời điểm kiểm tra.

URL Inspection trong Google Search Console cung cấp hai góc nhìn khác nhau. **Google Index** cho biết Google đã ghi nhận gì ở lần crawl/index gần nhất. **Live Test** truy cập URL hiện tại bằng công cụ kiểm tra của Google để xem trang có thể được crawl và xử lý hay không. Hai kết quả có thể khác nhau vì website đã thay đổi sau lần crawl, vì sự cố hiện tại, hoặc vì Live Test không kiểm tra được mọi điều kiện lập chỉ mục.

Bài học này hướng dẫn cách đối chiếu hai phiên bản, đọc các trường quan trọng, xác định dữ liệu cũ hay lỗi hiện tại, phân biệt lỗi crawl với lỗi index, kiểm tra canonical và redirect, xem nội dung render, sử dụng Page indexing report và quyết định khi nào nên yêu cầu Google crawl lại. Mục tiêu là tìm nguyên nhân có bằng chứng trước khi sửa website hoặc gửi yêu cầu lập chỉ mục.

## 1. Vì sao phải đối chiếu hai phiên bản?

Một trang có thể đã được sửa nhưng Google chưa crawl lại. Ví dụ, website từng đặt noindex khiến Google không lập chỉ mục; đội kỹ thuật đã gỡ noindex hôm qua, nhưng Search Console vẫn hiển thị trạng thái của lần crawl trước. Nếu chỉ nhìn Google Index, người kiểm tra có thể tưởng rằng lỗi vẫn còn.

Tình huống ngược lại cũng có thể xảy ra. Google Index cho biết trang đã được crawl thành công, nhưng hiện tại website trả lỗi 503, bị chặn bởi firewall hoặc thêm noindex ngoài ý muốn. Nếu chỉ nhìn trạng thái cũ, đội vận hành có thể bỏ qua một lỗi đang xảy ra.

Đối chiếu hai phiên bản giúp trả lời ba câu hỏi:

1. Google đã nhìn thấy gì ở lần crawl gần nhất?
2. Google-InspectionTool có truy cập và xử lý được URL hiện tại không?
3. Khác biệt giữa hai kết quả đến từ thay đổi website, độ trễ cập nhật, trạng thái canonical hay một giới hạn của công cụ?

Đây là bước chẩn đoán trước khi quyết định sửa robots.txt, meta robots, canonical, server, JavaScript, sitemap hoặc nội dung.

## 2. Hai nguồn dữ liệu trong URL Inspection

URL Inspection hiển thị dữ liệu từ hai nguồn.

| Góc nhìn | Nguồn dữ liệu | Trả lời câu hỏi |
|---|---|---|
| Google Index | Phiên bản Google đã crawl và xử lý gần nhất | Google đã lưu trạng thái gì của URL? |
| Live Test | Lần truy cập và kiểm tra trực tiếp tại thời điểm chạy test | URL hiện tại có thể được công cụ kiểm tra của Google truy cập và xử lý không? |

### Google Index

Đây là góc nhìn mặc định khi mở URL Inspection. Dữ liệu được cập nhật khi Google crawl và index lại trang. Nó phản ánh phiên bản mà Google dùng làm cơ sở tạo kết quả tìm kiếm.

Thông tin này có thể cũ hơn website hiện tại. Nếu trang vừa thay đổi, Google Index chưa chắc đã phản ánh nội dung, robots directive, canonical hoặc trạng thái HTTP mới.

### Live Test

Live Test gửi một yêu cầu kiểm tra trực tiếp đến URL. Công cụ xem xét khả năng truy cập, robots, fetch, khả năng cho phép lập chỉ mục và một số thông tin về render/structured data.

Kết quả Live Test chỉ phục vụ kiểm tra. Google không dùng chính kết quả Live Test này để cập nhật chỉ mục. Việc trang vượt qua Live Test không bảo đảm trang sẽ được index.

## 3. Những điều Live Test không thể xác nhận

Live Test không phải một bản sao đầy đủ của quá trình lập chỉ mục. Một số điều kiện chỉ có thể đánh giá trong dữ liệu chỉ mục hoặc qua báo cáo khác.

Live Test không xác nhận:

- URL có nằm trong sitemap đã gửi hay không.
- Google đã phát hiện URL từ trang giới thiệu nào.
- Google sẽ chọn URL này làm canonical hay chọn URL khác.
- Trang có phải bản trùng lặp hoặc alternate không.
- Trạng thái Crawled - currently not indexed hoặc Discovered - currently not indexed.
- Trang có bị manual action, legal removal hoặc temporary removal hay không.
- Trang và website có đáp ứng toàn bộ yêu cầu chất lượng và bảo mật hay không.
- Video trên trang đã được lập chỉ mục hay chưa.

Vì vậy, “URL is available to Google” trong Live Test chỉ cho biết công cụ có thể truy cập và xử lý URL theo những điều kiện mà bài test hỗ trợ. Nó không phải chứng nhận index.

## 4. Chuẩn bị trước khi kiểm tra

Trước khi chạy test, hãy xác nhận:

- Bạn đang mở đúng Search Console property.
- URL cần kiểm tra nằm trong property đó.
- URL là đầy đủ, gồm giao thức, hostname, path và các tham số cần thiết.
- Bạn đang kiểm tra đúng biến thể URL mà website muốn Google index.
- Bạn biết thay đổi gần nhất được triển khai khi nào.
- Bạn có quyền truy cập website, server log hoặc CMS nếu cần đối chiếu.

Ví dụ, các URL sau có thể là những địa chỉ khác nhau:

- https://www.example.com/guide/
- https://example.com/guide/
- http://www.example.com/guide/
- https://www.example.com/guide
- https://www.example.com/guide/?source=email

Không giả định các biến thể này có cùng trạng thái. Kiểm tra đúng URL được báo lỗi và sau đó kiểm tra canonical đích nếu cần.

URL phải thuộc property hiện tại. Với URL-prefix property, giao thức và hostname phải khớp phạm vi đã xác minh. Domain property bao phủ các subdomain và giao thức của domain đó, nhưng vẫn cần nhập URL đầy đủ cần kiểm tra.

## 5. Quy trình mở URL Inspection

1. Mở Google Search Console và chọn property đúng.
2. Dán URL đầy đủ vào thanh kiểm tra ở phía trên giao diện.
3. Chờ Google Index view tải xong.
4. Ghi nhận verdict tổng quan và trạng thái Page indexing.
5. Mở các trường Crawl, Indexing và Enhancements nếu có.
6. Ghi lại Last crawl, Crawl allowed, Page fetch, Indexing allowed, User-declared canonical và Google-selected canonical.
7. Chọn Test Live URL.
8. Chờ kết quả Live Test.
9. Đối chiếu từng trường có thể so sánh.
10. Nếu cần, mở View tested page để xem screenshot, HTML, HTTP headers, JavaScript console và tài nguyên được tải.

Nên lưu URL, thời điểm kiểm tra, verdict, Last crawl và bằng chứng trước khi sửa để có thể so sánh sau này.

## 6. Đọc verdict của Google Index

Verdict đầu trang tóm tắt khả năng URL xuất hiện trong Google Search.

| Verdict | Ý nghĩa | Hành động |
|---|---|---|
| URL is on Google | URL đã được index và đủ điều kiện có thể xuất hiện | Kiểm tra thêm nếu trang không hiển thị cho truy vấn mục tiêu |
| URL is on Google, but has issues | URL đã index nhưng có vấn đề ở một số enhancement hoặc trải nghiệm | Mở chi tiết lỗi; xác định lỗi có ảnh hưởng khả năng xuất hiện hay chỉ ảnh hưởng tính năng |
| URL is not on Google | URL không thể xuất hiện trong Search ở trạng thái được báo | Mở Page indexing để tìm lý do |
| URL is an alternate version | URL được nhận diện là phiên bản thay thế của canonical | Kiểm tra canonical đích nếu kết quả không đúng kỳ vọng |

“URL is on Google” không bảo đảm trang sẽ hiển thị cho mọi truy vấn hoặc ở một vị trí cụ thể. Trang có thể được index nhưng không xuất hiện với một từ khóa do ý định tìm kiếm, mức độ liên quan, cạnh tranh, vị trí hoặc các điều kiện xếp hạng khác.

## 7. Đọc các trường trong Google Index

### Last crawl

Thời điểm Google crawl trang lần gần nhất. Thông tin của Google Index view được tạo từ lần crawl đó.

Nếu bạn sửa website sau thời điểm này, thay đổi chưa chắc đã được phản ánh trong chỉ mục. Hãy so sánh ngày triển khai với Last crawl trước khi kết luận Google đang nhìn thấy phiên bản mới.

### Crawled as

Cho biết loại user agent Google dùng khi crawl, thường là crawler smartphone hoặc desktop. Điều này giúp kiểm tra phiên bản nội dung và trải nghiệm được phục vụ theo crawler tương ứng.

### Crawl allowed?

Cho biết robots.txt có cho phép Google crawl URL hay không.

### Page fetch

Cho biết Google có lấy được trang từ server trong lần crawl gần nhất không. Trạng thái có thể là Successful hoặc một lỗi cụ thể.

Fetch thành công không đồng nghĩa URL chắc chắn được index; trang còn phải vượt qua các điều kiện khác như canonical, noindex và chất lượng.

### Indexing allowed?

Cho biết website có chặn lập chỉ mục bằng meta robots hoặc HTTP header hay không. Nếu có noindex, URL sẽ không được index trong trạng thái đó.

Lưu ý: nếu robots.txt chặn crawl, Google không thể đọc nội dung trang để thấy noindex. Vì vậy, trường Indexing allowed có thể hiển thị Yes trong khi Crawl allowed là No. Không được diễn giải riêng trường Yes này thành “không có noindex”.

### User-declared canonical

URL canonical mà website khai báo bằng thẻ link hoặc phương thức tương đương.

### Google-selected canonical

URL Google chọn làm đại diện cho nhóm nội dung tương tự hoặc trùng lặp. Trường này chỉ có trong dữ liệu Google Index, không thể xác định bằng Live Test.

Nếu Google-selected canonical khác User-declared canonical, cần điều tra vì sao Google chọn URL khác.

## 8. Đọc các trường trong Live Test

Live Test tập trung vào khả năng truy cập và xử lý URL hiện tại.

| Trường | Câu hỏi |
|---|---|
| Test time | Bài test được chạy lúc nào? |
| Crawl allowed? | Robots.txt có chặn công cụ kiểm tra không? |
| Page fetch | Công cụ có lấy được trang từ server không? |
| Indexing allowed? | Trang hiện tại có chứa noindex hoặc chỉ thị chặn index không? |
| User-declared canonical | Trang hiện tại khai báo canonical nào? |
| Rendered page | Nội dung được render có đầy đủ và đúng kỳ vọng không? |
| Resources | CSS, JavaScript, hình ảnh và tài nguyên liên quan có tải được không? |

Live Test có thể theo redirect trước khi kiểm tra URL đích, nhưng báo cáo không nhất thiết hiển thị rõ URL cuối cùng đã được kiểm tra. Khi nghi ngờ redirect, cần kiểm tra chuỗi redirect bằng công cụ HTTP hoặc server log.

## 9. Ma trận đối chiếu hai kết quả

Bảng sau giúp xác định hướng điều tra ban đầu.

| Google Index | Live Test | Diễn giải ban đầu |
|---|---|---|
| Bị noindex hoặc robots block | Không còn bị chặn | Có khả năng website đã sửa sau lần crawl; dữ liệu chỉ mục còn cũ |
| Fetch thành công | Fetch lỗi | Có thể đang có sự cố hiện tại hoặc lỗi nhất thời |
| Fetch lỗi | Fetch thành công | Sự cố cũ có thể đã được khắc phục; cần recrawl để cập nhật chỉ mục |
| Bị noindex | Vẫn noindex | Lỗi vẫn tồn tại nếu mục tiêu là index |
| Crawl bị chặn | Vẫn bị chặn | Robots.txt hoặc lớp kiểm soát truy cập vẫn chặn |
| URL đã index | URL hiện tại không truy cập được | Có thể còn bản cũ trong chỉ mục; kiểm tra mức độ ảnh hưởng và HTTP status |
| Không index do duplicate/canonical | Live Test có vẻ indexable | Live Test không đánh giá được quyết định canonical; kiểm tra dữ liệu Google Index |
| Crawled - currently not indexed | Live Test có thể truy cập | Không đồng nghĩa lỗi kỹ thuật; cần xem giá trị, tính độc đáo và mục tiêu index |

Đây là ma trận định hướng, không phải kết luận tự động. Hãy xem mã HTTP, thời điểm crawl, canonical và nội dung thực tế trước khi sửa.

## 10. Trường hợp Google Index báo lỗi nhưng Live Test đã thành công

Đây là tình huống điển hình của dữ liệu cũ.

Ví dụ:

- Ngày 1: website phát hành trang với meta robots noindex.
- Ngày 3: Google crawl và ghi nhận noindex.
- Ngày 5: đội kỹ thuật gỡ noindex.
- Ngày 6: Live Test cho thấy Indexing allowed = Yes.
- Google Index vẫn hiển thị noindex từ lần crawl ngày 3.

Cách xử lý:

1. Kiểm tra Last crawl có trước ngày sửa không.
2. Mở HTML và response headers trong Live Test.
3. Xác nhận không còn noindex trong HTML hoặc X-Robots-Tag.
4. Xác nhận robots.txt cho phép crawl.
5. Kiểm tra canonical hiện tại.
6. Nếu trang đủ điều kiện, yêu cầu indexing.
7. Chờ Google crawl lại và kiểm tra Google Index lần sau.

Không sửa robots hoặc canonical lần nữa nếu bằng chứng cho thấy phiên bản hiện tại đã đúng. Lúc này vấn đề có thể chỉ là độ trễ cập nhật.

## 11. Trường hợp Google Index tốt nhưng Live Test thất bại

Tình huống này có thể cho thấy lỗi mới phát sinh sau lần crawl trước.

Nguyên nhân có thể gồm:

- Server đang trả 5xx.
- CDN hoặc firewall chặn yêu cầu kiểm tra.
- DNS không phân giải được.
- SSL certificate hết hạn hoặc không hợp lệ.
- robots.txt vừa được sửa và chặn nhầm.
- Trang yêu cầu đăng nhập.
- WAF chặn user agent hoặc request bất thường.
- Redirect loop hoặc redirect chain lỗi.
- Tài nguyên render không thể tải.

Cách xử lý:

1. Ghi lại lỗi chính xác trong Live Test.
2. Kiểm tra website bằng trình duyệt ở chế độ không đăng nhập.
3. Kiểm tra HTTP status và response headers.
4. Kiểm tra DNS, TLS, CDN và firewall.
5. Đối chiếu server logs với thời điểm Live Test.
6. Kiểm tra robots.txt và redirect chain.
7. Sửa nguyên nhân ở server hoặc ứng dụng.
8. Chạy lại Live Test sau khi xác nhận website hoạt động ổn định.

Không giả định Google Index sẽ giữ trạng thái tốt mãi. Nếu server tiếp tục lỗi khi Googlebot crawl lại, trạng thái trong chỉ mục có thể thay đổi.

## 12. Phân biệt robots.txt và noindex

Đây là một trong những nguyên nhân dễ chẩn đoán nhầm.

### robots.txt

Robots.txt điều khiển crawler có được phép truy cập URL hay không. Nếu một URL bị Disallow, Google không thể tải nội dung để đọc meta robots hoặc HTTP X-Robots-Tag.

### noindex

Noindex là chỉ thị yêu cầu Google không lập chỉ mục trang. Để Google đọc được chỉ thị này, crawler phải truy cập URL.

### Ma trận kiểm tra

| Crawl allowed? | Indexing allowed? | Diễn giải |
|---|---|---|
| Yes | Yes | Không phát hiện robots/noindex block trong các trường này |
| Yes | No | Trang được crawl nhưng có chỉ thị noindex |
| No | Yes | Robots chặn crawl; trạng thái Yes không chứng minh không có noindex |
| No | No | Kiểm tra cấu hình và dữ liệu cụ thể; cần bảo đảm Google có thể đọc chỉ thị nếu mục tiêu là gỡ index |

Nếu muốn trang được index, cho phép crawl và loại bỏ noindex. Nếu muốn trang không xuất hiện trong Search, dùng noindex hoặc yêu cầu xác thực phù hợp; không dựa vào robots.txt để thay thế noindex.

Nếu một URL đang bị robots block nhưng cần gỡ khỏi chỉ mục, phải cho phép Google crawl để đọc noindex, sau đó mới cân nhắc robots rule theo mục tiêu crawl.

## 13. Kiểm tra HTTP status và Page fetch

Page fetch phản ánh khả năng Google lấy trang ở một lần cụ thể. Khi có lỗi, hãy phân biệt mã HTTP và tính ổn định của server.

| HTTP status | Cách hiểu thường gặp | Hướng kiểm tra |
|---|---|---|
| 200 | Server trả nội dung thành công | Kiểm tra nội dung thực tế, soft 404, noindex và canonical |
| 301/308 | Redirect vĩnh viễn | Kiểm tra URL đích và tính tương đương |
| 302/307 | Redirect tạm thời | Kiểm tra mục đích và tính ổn định |
| 404 | Không tìm thấy | Giữ 404 nếu đã xóa không có thay thế; redirect nếu đã chuyển trang tương đương |
| 410 | Tài nguyên đã bị gỡ | Xác nhận đây là quyết định chủ đích |
| 401 | Yêu cầu xác thực | Kiểm tra login requirement và quyền truy cập công khai |
| 403 | Server từ chối truy cập | Kiểm tra firewall, WAF và quy tắc phân quyền |
| 429 | Quá nhiều yêu cầu | Kiểm tra rate limit và cách server phản hồi crawler |
| 5xx | Lỗi server | Kiểm tra ứng dụng, hạ tầng, database và tải hệ thống |

Mã 200 không bảo đảm nội dung hữu ích hoặc được index. Một trang có thể trả 200 nhưng hiển thị trang lỗi thân thiện, nội dung rỗng hoặc thông báo “không tìm thấy”; Google có thể xem đó là soft 404.

Nếu fetch gần nhất gặp lỗi 5xx, Google có thể tiếp tục hiển thị phiên bản cũ trong một thời gian. Với lỗi 4xx, Google thường không tiếp tục phục vụ trang như trước. Hãy xem loại lỗi và thời điểm cụ thể.

## 14. Đối chiếu redirect và URL đích

URL Inspection có cách thể hiện redirect khác nhau giữa hai góc nhìn.

- Google Index phản ánh trạng thái của URL được kiểm tra trong chỉ mục, không tự động thay bằng trạng thái của redirect target.
- Live Test theo redirect và kiểm tra đích, nhưng có thể không hiển thị URL cuối cùng đã được test.

Vì vậy, nếu URL A redirect sang URL B:

1. Kiểm tra URL A trong Google Index.
2. Xem trạng thái redirect.
3. Kiểm tra URL B bằng một lần URL Inspection riêng.
4. Xác nhận B trả nội dung mong muốn.
5. Xác nhận canonical của B phù hợp.
6. Kiểm tra không có redirect chain hoặc loop.
7. Cập nhật internal links và sitemap trỏ đến URL chuẩn.

Không redirect mọi URL cũ về trang chủ nếu nội dung không tương đương. Redirect nên dẫn đến trang thay thế phù hợp với ý định và nội dung cũ.

## 15. Đối chiếu User-declared canonical và Google-selected canonical

Canonical là quyết định ở cấp chỉ mục. Live Test có thể cho biết canonical website khai báo trên trang hiện tại, nhưng không thể dự đoán chắc chắn Google sẽ chọn URL nào.

Ví dụ:

- Trang A khai báo canonical về A.
- Trang B có nội dung gần giống A.
- Google xem B là đại diện tốt hơn và chọn B làm canonical.

Trong trường hợp này, A có thể được báo Duplicate, Google chose different canonical than user.

Cách điều tra:

1. Mở Google Index view của A.
2. Ghi User-declared canonical.
3. Ghi Google-selected canonical.
4. Inspect URL được Google chọn.
5. So sánh nội dung A và URL canonical.
6. Kiểm tra redirect, internal links, sitemap và canonical tags.
7. Xác định URL nào thực sự nên là bản chính.
8. Đồng bộ các tín hiệu để thể hiện cùng một lựa chọn.

Không tạo canonical đến một trang không tương đương. Canonical là tín hiệu ưu tiên, không phải cách ép Google chọn URL bất kể nội dung.

## 16. Vì sao Live Test có thể thành công nhưng URL vẫn không index?

Một Live Test hợp lệ không kiểm tra mọi điều kiện lập chỉ mục.

Các lý do có thể gồm:

- Google chọn URL khác làm canonical.
- Trang là duplicate hoặc alternate.
- Trang thuộc trạng thái Crawled - currently not indexed.
- Trang thuộc trạng thái Discovered - currently not indexed.
- URL bị chặn bởi Temporary Removals.
- Website có manual action hoặc vấn đề pháp lý.
- Nội dung không đủ giá trị hoặc không phù hợp để index.
- Google chưa crawl lại phiên bản mới.

Khi Live Test thành công nhưng Google Index vẫn không index, hãy tìm nguyên nhân ở phần Page indexing và các báo cáo liên quan. Đừng tiếp tục chạy Live Test nhiều lần với kỳ vọng nó tự đưa URL vào chỉ mục.

## 17. Hiểu Discovered - currently not indexed

Trạng thái này nghĩa là Google đã phát hiện URL nhưng chưa crawl trang. Báo cáo thường không có Last crawl date vì chưa có lần crawl nội dung tương ứng.

Nguyên nhân có thể liên quan đến việc Google ưu tiên crawl các URL khác hoặc điều chỉnh lịch crawl theo khả năng tải của website.

Cách điều tra:

- Kiểm tra URL có trong sitemap phù hợp không.
- Kiểm tra có internal links từ trang đã biết đến URL không.
- Kiểm tra điều hướng và cấu trúc website.
- Kiểm tra server có ổn định và đáp ứng nhanh không.
- Xem có quá nhiều URL trùng, URL lọc hoặc URL tham số không cần thiết không.
- Ưu tiên các trang có giá trị và nhu cầu rõ ràng.
- Theo dõi trạng thái sau khi Google crawl.

Live Test không thể chứng minh URL đã được phát hiện hoặc đã nằm trong hàng đợi crawl. Nó chỉ kiểm tra khả năng truy cập hiện tại.

## 18. Hiểu Crawled - currently not indexed

Trạng thái này nghĩa là Google đã crawl URL nhưng chưa đưa trang vào chỉ mục. Google không index mọi URL đã crawl; đây không phải lúc nào cũng là lỗi kỹ thuật.

Với trang quan trọng, hãy kiểm tra:

- Nội dung có khác biệt và hữu ích không?
- Trang có lặp lại phần lớn nội dung từ trang khác không?
- Có thông tin riêng, dữ liệu, hướng dẫn hoặc trải nghiệm bổ sung không?
- Trang có phục vụ một nhu cầu tìm kiếm rõ ràng không?
- Google-selected canonical có trỏ đến URL khác không?
- Trang có trả nội dung đầy đủ cho crawler không?
- Internal links có giúp Google hiểu vị trí và tầm quan trọng của trang không?

Không giải quyết trạng thái này bằng cách chỉ đổi title hoặc gửi request indexing lặp đi lặp lại. Hãy xác định lý do trang đáng được index và cải thiện nội dung hoặc cấu trúc nếu cần.

## 19. Kiểm tra trang render và JavaScript

Khi HTML ban đầu khác với nội dung người dùng nhìn thấy, cần xem Google-InspectionTool đã render được gì.

Trong Live Test thành công, mở View tested page để kiểm tra:

- Screenshot.
- HTML được trả về.
- HTTP response headers.
- JavaScript console.
- Danh sách tài nguyên được tải.
- Nội dung sau render.

### Dấu hiệu có vấn đề

- Nội dung chính không xuất hiện trong screenshot.
- Trang chỉ hiện spinner hoặc loading placeholder.
- API trả lỗi hoặc yêu cầu token đăng nhập.
- JavaScript ném lỗi trước khi render nội dung.
- CSS/JS quan trọng bị robots chặn.
- Nội dung phụ thuộc vào thao tác click hoặc cuộn không được thực hiện.
- Server trả trang khác theo user agent hoặc request header.

### Cách xử lý

1. Kiểm tra HTML ban đầu và nội dung sau render.
2. Kiểm tra console và network/resource errors.
3. Xác nhận API có thể truy cập mà không cần đăng nhập.
4. Đưa nội dung chính vào HTML có thể được xử lý ổn định.
5. Tránh phụ thuộc vào thao tác người dùng để hiển thị nội dung quan trọng.
6. Kiểm tra lại bằng Live Test.

Screenshot chỉ có khi Live Test thành công. Nếu fetch thất bại, có thể không có ảnh chụp để xem.

## 20. Kiểm tra tài nguyên bị chặn

Một trang có thể tải HTML nhưng không tải được tài nguyên cần thiết để render.

Ví dụ:

- CSS bị robots.txt chặn.
- JavaScript bundle trả 404 hoặc 403.
- API dữ liệu trả 401.
- Ảnh sản phẩm bị firewall chặn.
- Font hoặc tài nguyên bên thứ ba không thể truy cập.

Hãy phân biệt tài nguyên cần thiết cho nội dung chính với tài nguyên trang trí. Không phải mọi lỗi ảnh hoặc font đều ngăn index, nhưng nếu JavaScript/CSS làm mất nội dung hoặc thay đổi bố cục nghiêm trọng, cần xử lý.

Không mở quyền toàn bộ tài nguyên không cần thiết chỉ để làm hết cảnh báo. Chỉ cho phép những tài nguyên mà Google cần để hiểu nội dung và trải nghiệm trang.

## 21. Sitemap và referring page trong Google Index

Google Index view có thể cho biết sitemap nào được báo cáo là chứa URL và trang nào có thể đã dẫn Google đến URL đó.

Các trường này hỗ trợ chẩn đoán discovery:

- Sitemap có URL giúp Google biết những trang muốn được xem xét.
- Referring page cho biết trang mà Google có thể dùng để phát hiện URL.
- Nếu không có dữ liệu referring page, không có nghĩa chắc chắn không tồn tại liên kết giới thiệu.
- Sitemap được phát hiện qua các phương thức khác có thể không được liệt kê trong trường này.

Live Test không kiểm tra URL có nằm trong sitemap hoặc referring pages hay không.

Nếu URL quan trọng chưa được phát hiện, hãy bảo đảm:

- URL xuất hiện trong sitemap đúng.
- Sitemap trả 200 và có thể truy cập.
- URL canonical được khai báo đúng.
- Trang được liên kết từ trang có liên quan.
- Không đưa URL redirect, noindex hoặc URL không canonical vào sitemap như trang chính.

Sitemap giúp phát hiện URL nhưng không bảo đảm Google sẽ crawl hoặc index.

## 22. Phân biệt URL chưa được index với URL không xuất hiện trong kết quả tìm kiếm

Một URL có thể đã index nhưng không hiển thị khi tìm một từ khóa cụ thể. Điều đó có thể do:

- Trang xếp hạng thấp.
- Truy vấn không phù hợp.
- Ý định tìm kiếm khác.
- Kết quả thay đổi theo vị trí và thiết bị.
- Người dùng đang xem một biến thể truy vấn khác.
- SERP có nhiều tính năng và đối thủ mạnh.

Để xác minh một URL có xuất hiện trong Search hay không, có thể tìm chính URL đó trên Google. Khi thực hiện theo hướng dẫn Google, bỏ phần giao thức và query/hash ở cuối URL rồi tìm chuỗi URL trong ô tìm kiếm của Google.

Không dùng một lần tìm kiếm thủ công để kết luận vị trí xếp hạng cố định. Search Console Performance report phù hợp hơn để đo clicks, impressions, CTR và average position theo truy vấn, trang, quốc gia và thiết bị.

## 23. Phân biệt URL Inspection với Page indexing report

Hai công cụ bổ trợ nhau nhưng có mục đích khác nhau.

| Công cụ | Phạm vi | Dùng khi |
|---|---|---|
| URL Inspection | Một URL cụ thể | Cần biết lý do một trang không index hoặc kiểm tra thay đổi hiện tại |
| Page indexing report | Nhóm URL Google biết trong property | Cần phát hiện mẫu lỗi, xu hướng và khu vực bị ảnh hưởng |

Page indexing report cho biết số lượng URL được index và không được index, cùng lý do phổ biến. Bảng ví dụ URL có giới hạn và không nhất thiết liệt kê mọi URL trong cùng trạng thái.

Không dùng Page indexing report để kiểm tra chi tiết một URL cụ thể. Chọn Inspect URL từ danh sách ví dụ hoặc nhập URL vào URL Inspection.

### Khi nào dùng Page indexing report trước?

Nếu hàng trăm hoặc hàng nghìn URL cùng gặp một trạng thái, hãy xem báo cáo tổng quan để xác định nhóm lỗi và lịch sử. Sau đó chọn một số URL đại diện để kiểm tra bằng URL Inspection.

Nếu chỉ có một URL quan trọng bị lỗi, bắt đầu bằng URL Inspection rồi mới mở báo cáo nhóm nếu phát hiện mẫu lặp lại.

## 24. Quy trình chẩn đoán từ đầu đến cuối

Có thể dùng quy trình sau cho một URL không index hoặc có dữ liệu bất thường.

### Bước 1 – Xác định mục tiêu index

- URL có thực sự cần xuất hiện trong Google không?
- Đây có phải trang canonical không?
- Có phải trang lọc, tham số, trang nội bộ hoặc bản trùng không?
- Trang đã được publish công khai chưa?

### Bước 2 – Đọc Google Index

- Verdict tổng quan.
- Page indexing status.
- Last crawl.
- Crawl allowed.
- Page fetch.
- Indexing allowed.
- User-declared canonical.
- Google-selected canonical.

### Bước 3 – Chạy Live Test

- Crawl allowed.
- Page fetch.
- Indexing allowed.
- User-declared canonical.
- Screenshot/render.
- HTTP headers và tài nguyên.

### Bước 4 – So sánh thời điểm

- Last crawl có trước thay đổi không?
- Live Test có khác dữ liệu chỉ mục không?
- Có sự cố server trùng thời điểm crawl không?
- Thay đổi đã được triển khai trên production chưa?

### Bước 5 – Phân loại nguyên nhân

- Dữ liệu cũ.
- Lỗi crawl hiện tại.
- Lỗi index hiện tại.
- Duplicate/canonical.
- Redirect.
- Nội dung chưa đủ giá trị.
- URL chưa được phát hiện.
- Manual action, security issue hoặc removal.

### Bước 6 – Khắc phục nguyên nhân gốc

Chỉ sửa đúng lớp gây lỗi. Ví dụ:

- robots.txt nếu crawl bị chặn ngoài ý muốn.
- meta robots/X-Robots-Tag nếu có noindex không chủ đích.
- server/CDN nếu fetch lỗi.
- canonical/internal links nếu Google chọn sai URL.
- nội dung và cấu trúc nếu trang chưa đủ giá trị.
- sitemap/internal links nếu discovery chưa tốt.

### Bước 7 – Kiểm tra lại

Chạy Live Test sau khi sửa. Nếu lỗi đã hết và trang đáng index, yêu cầu indexing hoặc chờ crawl tự nhiên.

### Bước 8 – Theo dõi Google Index

Sau khi Google crawl lại, kiểm tra Last crawl, Page indexing và canonical. Chỉ khi dữ liệu index cập nhật mới có thể xác nhận Google đã nhìn thấy phiên bản sửa.

## 25. Tình huống thực hành: noindex đã được gỡ nhưng Search Console vẫn báo lỗi

Tình huống:

Một trang danh mục sản phẩm có noindex do cấu hình template. Đội kỹ thuật đã sửa template và deploy. Google Index vẫn báo URL không được index vì noindex.

Kết quả kiểm tra:

| Trường | Google Index | Live Test |
|---|---|---|
| Last crawl | Trước ngày deploy | Không áp dụng |
| Crawl allowed | Yes | Yes |
| Page fetch | Successful | Successful |
| Indexing allowed | No | Yes |
| Canonical | Tự tham chiếu | Tự tham chiếu |

### Phân tích

Google đã nhìn thấy noindex ở lần crawl trước. Phiên bản hiện tại không còn noindex và có thể được crawl. Đây là trường hợp dữ liệu cũ, chưa có bằng chứng về lỗi hiện tại.

### Hành động

1. Kiểm tra HTML và response headers trên production.
2. Xác nhận không còn noindex ở các template liên quan.
3. Xác nhận robots.txt không chặn crawl.
4. Yêu cầu indexing cho URL quan trọng.
5. Chờ Google crawl lại.
6. Kiểm tra Google Index sau khi Last crawl cập nhật.

Không sửa canonical hoặc thay đổi URL nếu hai trường canonical đã đúng.

## 26. Tình huống thực hành: trang đã index nhưng hiện trả lỗi 503

Tình huống:

Một trang hướng dẫn đã được index. Sau khi triển khai hệ thống cache mới, Live Test báo Page fetch failed với lỗi server. Google Index vẫn cho thấy Page fetch Successful ở lần crawl trước.

### Phân tích

Trạng thái trong chỉ mục phản ánh lần crawl cũ. Live Test cho thấy có thể đang tồn tại lỗi mới ở lớp server/cache.

### Hành động

1. Kiểm tra log server và CDN tại thời điểm test.
2. Xác minh lỗi 503 có lặp lại không.
3. Kiểm tra cache, origin, database và timeout.
4. Kiểm tra website từ mạng công cộng.
5. Sửa lỗi và chạy lại Live Test.
6. Theo dõi server logs khi Googlebot truy cập.
7. Khi ổn định, để Google crawl lại hoặc yêu cầu recrawl nếu thay đổi quan trọng.

Không vội yêu cầu indexing khi server vẫn trả 503. Request indexing không sửa được lỗi hạ tầng.

## 27. Tình huống thực hành: Live Test thành công nhưng Google chọn canonical khác

Tình huống:

Trang A có self-canonical và Live Test cho thấy URL có thể index. Google Index báo Duplicate, Google chose different canonical than user và chọn trang B.

### Phân tích

Live Test không dự đoán được canonical mà Google chọn. Google đã nhóm A với các URL tương tự và quyết định B là đại diện.

### Hành động

1. Inspect B và so sánh nội dung với A.
2. Kiểm tra A và B có khác nhau thực sự không.
3. Kiểm tra canonical, internal links, sitemap và redirect.
4. Nếu A là trang chính, bảo đảm nội dung A đủ khác biệt và các tín hiệu trỏ nhất quán.
5. Nếu B mới là trang chính, giữ canonical và internal links phù hợp.
6. Theo dõi lần crawl/index tiếp theo.

Không tạo thêm nhiều bản URL để cố ép Google index cả A và B nếu chúng thực sự là nội dung trùng.

## 28. Tình huống thực hành: Google Index báo Crawled - currently not indexed

Tình huống:

Một trang hướng dẫn đã được crawl, Live Test thành công, không có noindex, robots cho phép và canonical tự tham chiếu. Tuy nhiên, Google Index vẫn báo Crawled - currently not indexed.

### Phân tích

Không có lỗi truy cập rõ ràng trong hai góc nhìn. Google đã crawl nhưng chưa chọn index trang. Cần đánh giá nội dung và tính cần thiết của URL.

### Hành động

1. So sánh nội dung với các trang khác trên website.
2. Xác định thông tin riêng mà trang cung cấp.
3. Kiểm tra trang có thực sự trả lời một nhu cầu riêng không.
4. Kiểm tra trang có bị mỏng, lặp hoặc chỉ thay một vài từ không.
5. Cải thiện nội dung nếu có giá trị mới cần bổ sung.
6. Cải thiện internal links từ các trang liên quan.
7. Theo dõi lại trạng thái sau khi có thay đổi thực chất.

Không gửi request indexing lặp đi lặp lại khi không có thay đổi.

## 29. Tình huống thực hành: Live Test thấy nội dung rỗng do JavaScript

Tình huống:

Trang sản phẩm trả HTTP 200. Google Index từng ghi nhận nội dung sản phẩm, nhưng sau khi đội phát triển thay framework, Live Test screenshot chỉ hiển thị khung trang và spinner.

### Phân tích

Có thể JavaScript hoặc API không hoàn tất quá trình render. Dữ liệu cũ không phản ánh phiên bản hiện tại.

### Hành động

1. Mở View tested page.
2. Kiểm tra screenshot và HTML.
3. Xem JavaScript console và tài nguyên tải lỗi.
4. Kiểm tra API có trả dữ liệu cho request của Google-InspectionTool không.
5. Kiểm tra cookie, authentication và WAF.
6. Bảo đảm nội dung chính có thể render mà không cần thao tác người dùng.
7. Deploy bản sửa và chạy lại Live Test.

Nếu trang không render nội dung cốt lõi, chưa nên yêu cầu index lại.

## 30. Tình huống thực hành: URL redirect nhưng kiểm tra nhầm trạng thái

Tình huống:

URL A được chuyển sang URL B. Người kiểm tra thấy Google Index báo A không index và nghĩ rằng trang bị lỗi. Live Test lại truy cập được và hiển thị nội dung B.

### Phân tích

A là URL redirect nên bản thân A không nhất thiết phải index. URL cần kiểm tra trạng thái nội dung là B.

### Hành động

1. Xác minh redirect A → B.
2. Kiểm tra B trả mã 200.
3. Inspect B trong Google Index.
4. Kiểm tra canonical của B.
5. Cập nhật internal links và sitemap trỏ trực tiếp B.
6. Kiểm tra không còn redirect chain.

Không cố đưa A vào chỉ mục nếu A đã được thay thế hợp lệ bằng B.

## 31. Khi nào nên dùng Request indexing?

Request indexing phù hợp khi:

- Trang mới được publish và có lý do cần Google crawl.
- Trang quan trọng vừa được sửa đáng kể.
- Một lỗi kỹ thuật đã được khắc phục và Live Test xác nhận.
- URL đã có thể truy cập, cho phép index và có canonical đúng.

Trước khi yêu cầu, xác nhận:

- HTTP status đúng.
- Không có login requirement.
- Robots cho phép crawl.
- Không có noindex ngoài ý muốn.
- Canonical phù hợp.
- Nội dung đã sẵn sàng và có giá trị.
- URL không redirect đến một trang khác ngoài dự kiến.

Không dùng Request indexing như nút ép Google index. Google vẫn tự quyết định crawl và index dựa trên nhiều điều kiện.

## 32. Giới hạn và kỳ vọng sau khi yêu cầu indexing

Một yêu cầu indexing:

- Được đưa vào hàng đợi kiểm tra sau khi vượt qua kiểm tra nhanh.
- Có giới hạn số lần yêu cầu theo property mỗi ngày.
- Không bảo đảm trang sẽ được index.
- Có thể được xử lý trong khoảng một ngày, nhưng đôi khi mất một đến hai tuần hoặc lâu hơn.

Nếu có nhiều URL mới hoặc cập nhật, hãy dùng sitemap phù hợp thay vì gửi request thủ công cho từng URL. Cập nhật lastmod trung thực theo thời điểm nội dung thay đổi đáng kể.

Không gửi đi gửi lại cùng một URL mỗi ngày nếu không có thay đổi quan trọng. Điều đó không giải quyết vấn đề canonical, chất lượng hoặc lỗi server.

## 33. Dùng sitemap và internal links để hỗ trợ discovery

Khi Google chưa phát hiện URL hoặc chưa crawl URL:

- Đưa URL canonical vào sitemap.
- Đảm bảo sitemap có thể truy cập và trả 200.
- Dùng lastmod chính xác khi nội dung thực sự thay đổi.
- Liên kết đến trang từ các trang có liên quan.
- Giữ cấu trúc điều hướng dễ crawl.
- Hạn chế URL trùng sinh từ filter, sort và tham số.
- Không đưa URL noindex hoặc redirect vào sitemap như trang chuẩn.

Sitemap và internal links hỗ trợ Google tìm URL. Chúng không thay thế yêu cầu về chất lượng và khả năng index.

## 34. Validate fix trong Page indexing report

Khi một nhóm URL bị ảnh hưởng bởi cùng một issue, có thể dùng Validate fix trong Page indexing report sau khi đã sửa tất cả trường hợp.

Quy trình:

1. Mở issue trong Page indexing report.
2. Xem URL ví dụ và phạm vi bị ảnh hưởng.
3. Sửa tất cả instance có cùng nguyên nhân.
4. Mở chi tiết issue.
5. Chọn Validate fix.
6. Theo dõi trạng thái validation.
7. Kiểm tra các URL khiến validation thất bại nếu có.

Validation có thể mất khoảng hai tuần hoặc lâu hơn. Không nhấn Validate fix lặp lại khi lần xác thực trước chưa kết thúc.

Validate fix cho biết Google đang kiểm tra việc sửa một nhóm issue. Nó không thay thế việc inspect URL quan trọng riêng lẻ.

## 35. URL Inspection API có thể làm gì?

Search Console URL Inspection API cho phép lấy trạng thái của phiên bản URL trong Google Index thông qua API.

API phù hợp khi cần:

- Tự động thu thập trạng thái index cho URL quan trọng.
- Lưu Last crawl và canonical.
- Theo dõi thay đổi trạng thái theo thời gian.
- Tích hợp báo cáo với hệ thống SEO nội bộ.

API hiện trả dữ liệu phiên bản trong chỉ mục; không cung cấp Live Test cho URL trực tiếp. Vì vậy, API không thay thế thao tác Test Live URL khi cần xác nhận một thay đổi hiện tại.

Khi xây dựng tích hợp, cần dùng đúng property, URL đầy đủ và quyền OAuth phù hợp. Không nhầm URL Inspection API với Indexing API dành cho một số loại nội dung đủ điều kiện riêng.

## 36. Ghi nhận kết quả kiểm tra để nhóm có thể đối chiếu

Nên lưu kết quả theo từng lần kiểm tra thay vì chỉ chụp màn hình rời rạc.

| Trường | Mục đích |
|---|---|
| URL inspected | URL đầy đủ được kiểm tra |
| Property | Search Console property |
| Check time | Thời điểm kiểm tra |
| Last crawl | Lần Google crawl gần nhất |
| Indexed verdict | Verdict trong Google Index |
| Live verdict | Verdict Live Test |
| Crawl allowed | Trạng thái robots |
| Page fetch | Kết quả fetch |
| Indexing allowed | Trạng thái noindex |
| User canonical | Canonical website khai báo |
| Google canonical | Canonical Google chọn |
| HTTP status | Mã phản hồi hiện tại |
| Change deployed at | Thời điểm sửa website |
| Evidence | Screenshot, HTML, headers, log |
| Root cause | Nguyên nhân được xác nhận |
| Action | Việc đã thực hiện |
| Next check | Thời điểm kiểm tra tiếp theo |

Ghi rõ nguyên nhân đã xác nhận và giả thuyết chưa xác nhận. Không đánh dấu issue là fixed chỉ vì Live Test trả về khả dụng.

## 37. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ nhìn Google Index | Bỏ qua lỗi mới phát sinh sau lần crawl | Chạy Live Test sau khi sửa |
| Chỉ nhìn Live Test | Tưởng trang chắc chắn đã index | Kiểm tra Google Index và canonical |
| Coi URL is on Google là chắc chắn hiển thị | Nhầm index với ranking/visibility | Đo thêm Search Console Performance |
| Coi Live Test là bản crawl chính thức mới | Nhầm kết quả kiểm tra với dữ liệu index | Nhớ rằng Google không dùng kết quả Live Test để index |
| Coi Indexing allowed = Yes là đủ | Có thể bỏ sót robots block | Kiểm tra cả Crawl allowed |
| Dùng robots.txt để gỡ index | Google không đọc được noindex | Cho phép crawl để Google đọc noindex |
| Chỉ sửa noindex nhưng không kiểm tra header | X-Robots-Tag vẫn chặn index | Kiểm tra HTML và HTTP response headers |
| Bỏ qua Google-selected canonical | Sửa nhầm URL không phải bản chính | So sánh user-declared và Google-selected canonical |
| Nghĩ Live Test kiểm tra duplicate | Không phát hiện URL khác được chọn canonical | Xem Google Index |
| Yêu cầu indexing nhiều lần | Tốn quota, không giải quyết nguyên nhân | Chỉ yêu cầu sau thay đổi quan trọng |
| Nghĩ sitemap bảo đảm index | Kỳ vọng sai | Xem sitemap là nguồn discovery |
| Coi mọi URL không index là lỗi | Tạo index bloat | Chỉ ưu tiên canonical quan trọng |
| Thấy HTTP 200 là đủ | Bỏ qua soft 404 hoặc nội dung rỗng | Kiểm tra render và nội dung thực tế |
| Không kiểm tra redirect target | Chẩn đoán nhầm URL nguồn | Inspect URL đích riêng |
| Không ghi thời điểm deploy | Không phân biệt dữ liệu cũ với lỗi mới | Ghi Last crawl và change timestamp |
| Chỉ kiểm tra một URL trong sự cố hàng loạt | Bỏ qua lỗi chung ở template/server | Dùng Page indexing report để chọn mẫu đại diện |

## 38. Checklist đối chiếu Google Index và Live Test

### Trước khi kiểm tra

- [ ] Chọn đúng property.
- [ ] Nhập URL đầy đủ và đúng biến thể.
- [ ] Ghi thời điểm deploy thay đổi gần nhất.
- [ ] Xác định trang có cần được index hay không.
- [ ] Ghi nhận URL canonical dự kiến.

### Google Index

- [ ] Ghi verdict tổng quan.
- [ ] Kiểm tra Page indexing status.
- [ ] Ghi Last crawl và Crawled as.
- [ ] Kiểm tra Crawl allowed.
- [ ] Kiểm tra Page fetch.
- [ ] Kiểm tra Indexing allowed.
- [ ] Ghi User-declared canonical.
- [ ] Ghi Google-selected canonical.
- [ ] Xem sitemap/referring page nếu có.

### Live Test

- [ ] Chạy Test Live URL.
- [ ] Kiểm tra Crawl allowed.
- [ ] Kiểm tra Page fetch.
- [ ] Kiểm tra Indexing allowed.
- [ ] Kiểm tra User-declared canonical.
- [ ] Mở screenshot nếu test thành công.
- [ ] Xem HTML, headers, console và resources khi cần.
- [ ] Ghi nhận redirect nếu có.

### Sau khi đối chiếu

- [ ] Phân loại dữ liệu cũ hay lỗi hiện tại.
- [ ] Kiểm tra canonical và duplicate.
- [ ] Kiểm tra server, robots và noindex.
- [ ] Kiểm tra nội dung render.
- [ ] Sửa nguyên nhân gốc.
- [ ] Chạy lại Live Test.
- [ ] Request indexing khi phù hợp.
- [ ] Theo dõi Google Index sau lần crawl tiếp theo.
- [ ] Lưu bằng chứng và trạng thái xử lý.

## 39. Kết luận

Đối chiếu Google Index và Live Test là cách phân biệt trạng thái Google đã ghi nhận ở lần crawl gần nhất với tình trạng URL đang được phục vụ. Google Index cho biết Last crawl, khả năng crawl/fetch, chỉ thị index và canonical mà Google đã chọn. Live Test giúp kiểm tra robots, fetch, noindex, render và tài nguyên ở thời điểm hiện tại, nhưng không xác nhận discovery, sitemap, canonical selection, duplicate status, quality, manual action hoặc legal removal. Khi hai kết quả khác nhau, hãy so sánh thời điểm crawl với thời điểm deploy, kiểm tra HTTP status, robots, noindex, redirect, canonical và nội dung render. Nếu lỗi đã được sửa và Live Test xác nhận, có thể yêu cầu indexing cho URL quan trọng; nếu có nhiều URL, dùng sitemap và cấu trúc internal links phù hợp. Request indexing không bảo đảm index, và trạng thái cuối cùng chỉ được xác nhận khi Google crawl/index lại. Dùng Page indexing report để phát hiện mẫu lỗi trên nhiều URL, URL Inspection để chẩn đoán từng trang và lưu lại bằng chứng để nhóm kỹ thuật có thể theo dõi đến khi vấn đề thực sự được giải quyết.

## Tài liệu tham khảo chính thức

- [Google Search Console Help – URL Inspection tool](https://support.google.com/webmasters/answer/9012289/): khác biệt giữa indexed URL và live test, các trường dữ liệu, giới hạn bài test, screenshot và Request indexing.
- [Google Search Console Help – Inspect and troubleshoot a single page](https://support.google.com/webmasters/answer/12482179): quy trình kiểm tra URL, Last crawl, crawl allowed, page fetch, indexing allowed, canonical và xác minh URL trên Google.
- [Google Search Console Help – Page indexing report](https://support.google.com/webmasters/answer/7440203): trạng thái index, lý do không index, duplicate/canonical, Discovered/Crawled currently not indexed và Validate fix.
- [Google Search Console API – URL Inspection: index.inspect](https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect): dữ liệu chỉ mục của URL qua API và giới hạn không hỗ trợ kiểm tra URL live.
- [Google Search Central – Ask Google to recrawl your URLs](https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl): yêu cầu crawl lại, giới hạn và kỳ vọng thời gian.
- [Google Search Central – Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview): sử dụng sitemap để hỗ trợ Google phát hiện URL và cập nhật nội dung.

*Các hướng dẫn được đối chiếu với tài liệu Google Search Console và Search Central hiện hành ngày 15/12/2026. Tên trường và cách bố trí giao diện có thể thay đổi theo phiên bản sản phẩm; hãy dựa vào ý nghĩa của dữ liệu và thời điểm crawl khi chẩn đoán.*
