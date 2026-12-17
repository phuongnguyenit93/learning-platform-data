# Đối chiếu tần suất thu thập, mã phản hồi và tình trạng lập chỉ mục theo nhóm URL

Một website có thể có hàng nghìn URL nhưng không phải URL nào cũng được công cụ tìm kiếm thu thập dữ liệu với tần suất như nhau. Trang sản phẩm mới có thể được bot truy cập nhiều lần trong khi trang danh mục quan trọng lại ít được crawl; một nhóm URL trả về HTTP 200 nhưng vẫn không được lập chỉ mục; hoặc bot dành nhiều yêu cầu cho URL tham số, trang lọc và đường dẫn không còn giá trị. Nếu chỉ xem tổng số lượt crawl hoặc tổng số trang được lập chỉ mục, nhóm SEO khó xác định nhóm URL nào đang gặp vấn đề và nguyên nhân nằm ở đâu.

**Đối chiếu tần suất thu thập, mã phản hồi và tình trạng lập chỉ mục theo nhóm URL** là quá trình phân loại URL theo đặc điểm và vai trò, sau đó kết hợp dữ liệu crawl, log máy chủ, mã phản hồi HTTP và báo cáo lập chỉ mục để đánh giá khả năng khám phá, truy cập, xử lý và lưu trang trong chỉ mục. Phân tích theo nhóm giúp phát hiện mẫu hình mà số liệu toàn website có thể che khuất.

Quy trình này phục vụ ba câu hỏi:

1. Bot có truy cập đúng những URL cần thiết và với tần suất phù hợp không?
2. Máy chủ trả lời các yêu cầu đó như thế nào?
3. Những URL được crawl có được lập chỉ mục và đại diện đúng cho nội dung mong muốn không?

Ba câu hỏi có liên quan nhưng không thể thay thế cho nhau. Crawl thường xuyên không bảo đảm được index; HTTP 200 không bảo đảm nội dung đủ điều kiện lập chỉ mục; một URL đã được index cũng không có nghĩa bot cần crawl nó liên tục. Cần đọc dữ liệu trong bối cảnh loại trang, mức độ thay đổi, giá trị kinh doanh, chất lượng nội dung và kiến trúc website.

## 1. Phân biệt crawl, HTTP response và indexing

Trước khi đối chiếu số liệu, cần hiểu mỗi chỉ số phản ánh một giai đoạn.

| Khái niệm | Ý nghĩa | Câu hỏi được trả lời |
|---|---|---|
| Crawl frequency | Số lần bot truy cập hoặc gửi yêu cầu đến một URL hay nhóm URL trong một khoảng thời gian | Bot truy cập trang thường xuyên đến mức nào? |
| HTTP response code | Mã trạng thái máy chủ trả về cho một yêu cầu | Yêu cầu thành công, chuyển hướng, bị từ chối hay gặp lỗi? |
| Render | Quá trình xử lý HTML, CSS, JavaScript và tài nguyên để tạo nội dung trang | Nội dung và cấu trúc có được tạo ra đúng không? |
| Indexing status | Trạng thái công cụ tìm kiếm ghi nhận đối với URL trong hệ thống lập chỉ mục | Trang có được lập chỉ mục, bị loại trừ hay đang chờ xử lý? |
| Search performance | Lượt hiển thị, lượt nhấp, CTR và vị trí trong kết quả tìm kiếm | Trang có xuất hiện và thu hút lượt nhấp cho truy vấn không? |

Một URL có thể đi qua các trạng thái khái quát:

~~~text
Được khám phá
    ↓
Được crawl
    ↓
Nhận phản hồi HTTP
    ↓
Được render và phân tích khi cần
    ↓
Được đánh giá để lập chỉ mục
    ↓
Có thể xuất hiện trong kết quả tìm kiếm
~~~

Đây không phải quy trình tuyến tính bảo đảm cho mọi URL. Công cụ tìm kiếm có thể trì hoãn, crawl lại, chọn canonical khác hoặc không đưa trang vào chỉ mục.

### Crawl không đồng nghĩa với index

Bot có thể tải URL thành công nhưng trang vẫn không được lập chỉ mục vì nội dung trùng lặp, chất lượng chưa đủ, canonical trỏ đến URL khác, có chỉ thị noindex hoặc công cụ tìm kiếm quyết định không chọn trang. Không dùng số lượt crawl để suy ra số trang được index.

### HTTP 200 không đồng nghĩa với nội dung hữu ích

Máy chủ có thể trả về 200 cho trang lỗi, trang hết hàng, trang không tìm thấy nội dung hoặc trang gần như trống. Trường hợp nội dung không tồn tại nhưng vẫn trả 200 có thể trở thành soft 404. Cần kiểm tra nội dung thực tế và trạng thái trang, không chỉ nhìn mã phản hồi.

### Indexing không đồng nghĩa với traffic

Một trang đã được lập chỉ mục có thể không nhận lượt hiển thị nếu không có nhu cầu tìm kiếm, cạnh tranh cao, nội dung không phù hợp truy vấn hoặc trang không được chọn để hiển thị. Cần tách phân tích khả năng lập chỉ mục khỏi phân tích hiệu suất tìm kiếm.

## 2. Vì sao cần phân tích theo nhóm URL?

Tổng số lượt crawl toàn website có thể tăng dù bot đang dành phần lớn yêu cầu cho các URL ít giá trị. Tỷ lệ index toàn website cũng có thể ổn định trong khi một nhóm trang quan trọng mất khả năng hiển thị.

Phân tích theo nhóm giúp:

- Phát hiện nhóm URL bị crawl quá nhiều do tham số, bộ lọc, phân trang hoặc đường dẫn vô hạn.
- Xác định template có tỷ lệ lỗi 5xx, 4xx hoặc redirect bất thường.
- Tìm nhóm URL trả về 200 nhưng có tỷ lệ lập chỉ mục thấp.
- So sánh mức độ crawl của trang quan trọng với mức thay đổi nội dung.
- Phát hiện sitemap hoặc liên kết nội bộ đang dẫn bot đến URL không chuẩn.
- Đánh giá tác động của thay đổi kiến trúc, CMS hoặc template.
- Ưu tiên xử lý theo giá trị kinh doanh và mức độ ảnh hưởng.

Ví dụ, website thương mại điện tử có thể có trang danh mục, trang sản phẩm, trang thương hiệu, bài hướng dẫn, trang bộ lọc, trang tìm kiếm nội bộ, URL tham số và trang phân trang. Các nhóm này có đặc điểm cập nhật, nhu cầu tìm kiếm và chính sách lập chỉ mục khác nhau. Nếu gộp tất cả thành một nhóm, tỷ lệ lỗi hoặc index tổng thể không chỉ ra được nơi cần xử lý.

## 3. Xây dựng hệ thống phân nhóm URL

Phân nhóm là bước nền tảng. Nhóm cần dùng quy tắc có thể lặp lại và ổn định theo thời gian, tránh phân loại thủ công tùy ý sau khi đã nhìn thấy kết quả.

### Nhóm theo loại trang và template

Đây thường là cách phân nhóm hữu ích vì các URL cùng template có cấu trúc, dữ liệu và lỗi kỹ thuật tương tự.

| Nhóm URL | Ví dụ đường dẫn | Đặc điểm cần theo dõi |
|---|---|---|
| Trang chủ | / | URL trọng tâm, liên kết điều hướng và khả năng truy cập |
| Danh mục | /may-loc-nuoc/ | Nội dung danh mục, sản phẩm, phân trang và bộ lọc |
| Sản phẩm | /san-pham/model-a/ | Giá, tồn kho, biến thể, mô tả và dữ liệu sản phẩm |
| Bài viết | /huong-dan/chon-may/ | Nội dung biên tập, ngày cập nhật, liên kết và tác giả |
| Địa điểm | /cua-hang/ha-noi/ | Địa chỉ, phạm vi phục vụ và thông tin địa phương |
| Bộ lọc/tham số | /may-loc-nuoc/?cong-nghe=ro | Không gian URL phát sinh, nội dung trùng và canonical |
| Tìm kiếm nội bộ | /search?q=may-loc-nuoc | Trang kết quả tìm kiếm nội bộ và nguy cơ crawl vô hạn |
| Phân trang | /may-loc-nuoc/?page=2 | Khả năng khám phá sản phẩm và quan hệ giữa các trang |

### Nhóm theo thư mục hoặc quy tắc URL

Có thể dùng tiền tố đường dẫn, biểu thức chính quy hoặc trường loại trang từ CMS để phân nhóm. Ví dụ, /san-pham/ là trang sản phẩm, /blog/ hoặc /huong-dan/ là bài viết, /danh-muc/ là trang danh mục, còn URL có tham số sort hoặc filter có thể thuộc nhóm biến thể.

Không nên chỉ dựa vào chuỗi URL nếu cấu trúc không phản ánh đúng loại nội dung. Một URL nằm trong thư mục blog có thể thực tế là trang tag hoặc trang tìm kiếm. Hãy ưu tiên dữ liệu loại trang từ CMS nếu đáng tin cậy và kiểm tra mẫu.

### Nhóm theo trạng thái và mục tiêu lập chỉ mục

Ngoài loại trang, có thể phân nhóm theo mục tiêu:

- URL chuẩn cần được index.
- URL không nên index.
- URL chuyển hướng.
- URL đã xóa hoặc không còn tồn tại.
- URL có canonical sang trang khác.
- URL cần kiểm tra do phát sinh tự động.

Phân loại theo mục tiêu giúp tránh đánh giá sai tỷ lệ index. Một nhóm URL tham số được thiết kế để canonical về URL chính không nên có cùng mục tiêu index với trang sản phẩm chuẩn.

### Nhóm theo mức độ ưu tiên và tốc độ thay đổi

Có thể phân nhóm thêm theo giá trị kinh doanh, mức độ quan trọng SEO, tốc độ thay đổi, thời hạn dữ liệu và mức độ ổn định kỹ thuật. Không tạo quá nhiều phân đoạn nhỏ đến mức mỗi nhóm có quá ít dữ liệu. Bắt đầu bằng loại trang và trạng thái lập chỉ mục, sau đó bổ sung chiều phân tích khi có câu hỏi cụ thể.

## 4. Chuẩn hóa URL trước khi thống kê

Một URL có thể xuất hiện dưới nhiều cách biểu diễn: HTTP/HTTPS, www/non-www, chữ hoa/thường, dấu gạch chéo cuối, tham số theo dõi hoặc mã hóa ký tự. Nếu không chuẩn hóa, cùng một trang có thể bị đếm thành nhiều URL.

### Các yếu tố cần xử lý

- Giao thức HTTP và HTTPS.
- Host www và non-www.
- Chữ hoa/thường trong đường dẫn.
- Dấu gạch chéo cuối.
- Tham số theo dõi như utm_source.
- Tham số lọc, sắp xếp, phân trang và biến thể sản phẩm.
- Mã hóa ký tự và URL tương đối/tuyệt đối.
- Fragment sau dấu #, thường không được gửi như một phần của yêu cầu HTTP.

### Phân biệt chuẩn hóa phân tích với xử lý kỹ thuật

Khi phân tích log, có thể tạo một trường URL chuẩn hóa để gom các biến thể phục vụ thống kê. Điều đó không có nghĩa phải tự động redirect hoặc canonical tất cả biến thể về một URL. Quyết định kỹ thuật cần dựa trên nội dung, chức năng và chính sách URL thực tế.

Ví dụ, utm_source có thể được loại khỏi khóa nhóm phân tích nếu chỉ dùng theo dõi chiến dịch. Nhưng page=2 hoặc variant=blue có thể đại diện nội dung khác và không được xóa khỏi dữ liệu một cách máy móc.

### Lưu cả URL gốc và URL chuẩn hóa

Trong tập dữ liệu nên giữ requested_url, normalized_url, canonical_url, url_group và index_intent. Giữ URL gốc giúp điều tra chính xác redirect, tham số và lỗi. Chỉ lưu URL đã chuẩn hóa có thể làm mất bằng chứng cần thiết.

## 5. Các nguồn dữ liệu cần kết hợp

Không có một công cụ duy nhất cung cấp đầy đủ tần suất crawl, mã phản hồi và tình trạng lập chỉ mục. Cần kết hợp nguồn dữ liệu có vai trò khác nhau.

| Nguồn | Dữ liệu chính | Dùng để trả lời |
|---|---|---|
| Log máy chủ/CDN | Thời điểm request, URL, user-agent, IP, mã phản hồi, bytes, thời gian xử lý | Bot nào thực sự truy cập URL nào và máy chủ phản hồi ra sao? |
| Google Search Console – Crawl Stats | Hoạt động crawl của Googlebot, loại phản hồi, loại tệp, mục đích crawl và thông tin máy chủ | Hoạt động crawl của Google thay đổi thế nào ở cấp thuộc tính? |
| Search Console – Page indexing | URL được index, không được index và lý do được báo cáo | Google ghi nhận tình trạng lập chỉ mục của URL ra sao? |
| URL Inspection | Thông tin của một URL cụ thể, canonical, trạng thái và kiểm tra trực tiếp khi có | Vì sao một URL cụ thể chưa được index hoặc được chọn khác dự kiến? |
| Sitemap | Danh sách URL website đề xuất công cụ tìm kiếm khám phá | URL chuẩn và URL cần index có được khai báo đúng không? |
| Công cụ crawl website | URL, mã phản hồi, canonical, robots, liên kết và cấu trúc nội bộ | Website đang liên kết và tổ chức URL như thế nào? |
| CMS/PIM | Loại trang, trạng thái xuất bản, sản phẩm, tồn kho và ngày cập nhật | URL thuộc nhóm nào và dữ liệu nghiệp vụ có còn hợp lệ không? |
| Analytics | Landing page, hành vi và chuyển đổi | URL có mang lại lượt truy cập và kết quả kinh doanh không? |

### Log máy chủ là nguồn quan trọng để đo crawl thực tế

Log ghi nhận request mà máy chủ hoặc CDN nhận được. Đây là nguồn phù hợp để đếm số lần bot truy cập từng URL và đối chiếu mã phản hồi. Tuy nhiên, cần xác minh bot thật, hiểu cấu trúc log và xử lý các lớp cache/CDN để tránh đếm trùng hoặc bỏ sót.

### Crawl Stats không thay thế log URL chi tiết

Báo cáo Crawl Stats trong Search Console giúp xem xu hướng crawl của Google ở cấp thuộc tính, bao gồm phân loại theo phản hồi và loại tài nguyên. Nó không phải lúc nào cũng cung cấp dữ liệu chi tiết cho từng URL đủ để phân tích mọi nhóm. Dùng log khi cần thống kê URL cụ thể và điều tra request thực tế.

### Page indexing không phải bảng thống kê mọi URL chính xác tuyệt đối

Báo cáo lập chỉ mục cung cấp các nhóm trạng thái và ví dụ URL. Có thể có độ trễ, giới hạn dữ liệu và URL mẫu. Không nên cộng số URL của mọi trạng thái hoặc xem báo cáo như bản sao hoàn chỉnh của toàn bộ chỉ mục Google.

## 6. Xác minh request thực sự đến từ Googlebot

Không nên tin user-agent đơn lẻ. Bất kỳ client nào cũng có thể gửi chuỗi Googlebot giả trong header. Nếu log bị tính cả bot giả, tần suất crawl và tỷ lệ phản hồi sẽ sai.

### Các bước xác minh

1. Lọc request có user-agent tự nhận là Googlebot hoặc crawler liên quan.
2. Lấy địa chỉ IP nguồn từ log.
3. Xác minh IP bằng phương pháp Google công bố, chẳng hạn kiểm tra reverse DNS rồi xác nhận tên miền ngược thuộc miền hợp lệ và forward DNS quay lại IP ban đầu; hoặc đối chiếu danh sách dải IP crawler được công bố khi phù hợp.
4. Phân biệt Googlebot Smartphone, Googlebot Desktop, Google-InspectionTool và các crawler khác nếu mục tiêu báo cáo yêu cầu.
5. Loại bot giả, monitor nội bộ, proxy hoặc request thử nghiệm khỏi số liệu crawl của công cụ tìm kiếm.

Google có nhiều loại crawler và user-agent khác nhau. Không gộp tất cả request có chữ Google thành Googlebot tìm kiếm. Ghi rõ quy tắc xác minh và nhóm crawler được tính trong báo cáo.

### Phân biệt bot tìm kiếm với công cụ kiểm tra

Request từ công cụ kiểm tra URL trực tiếp, công cụ kiểm tra rich result hoặc dịch vụ bên thứ ba có thể xuất hiện trong log. Chúng không nhất thiết phản ánh hoạt động crawl thông thường. Nếu cần đo Googlebot Search, tách chúng khỏi crawler hoặc công cụ kiểm tra khác.

## 7. Đo tần suất crawl theo nhóm URL

Tần suất crawl cần được đo theo khoảng thời gian và mẫu số rõ ràng. Tổng số request có thể tăng chỉ vì website tạo thêm nhiều URL; vì vậy nên xem cả số tuyệt đối lẫn tỷ lệ trên số URL đủ điều kiện.

### Các chỉ số cơ bản

| Chỉ số | Cách tính tham khảo | Ý nghĩa |
|---|---|---|
| Tổng crawl requests | Số request bot đã xác minh trong kỳ | Khối lượng crawl của nhóm |
| Crawled URLs | Số URL duy nhất được bot truy cập trong kỳ | Độ rộng URL được khám phá |
| Crawl requests per URL | Tổng request / số URL duy nhất được crawl | Mức độ lặp lại trung bình trong nhóm |
| Crawl frequency per eligible URL | Tổng request / số URL đủ điều kiện index trong kỳ | Mức hoạt động crawl so với quy mô nhóm mục tiêu |
| Share of crawl | Request của nhóm / tổng request bot đã xác minh | Nhóm chiếm bao nhiêu phần hoạt động crawl |
| Response code distribution | Số request theo mã hoặc nhóm mã / tổng request | Máy chủ phản hồi ra sao |
| Median/P95 response time | Trung vị và phân vị 95 thời gian phản hồi | Tốc độ phản hồi điển hình và các request chậm |

Các chỉ số trên là cách xây dựng báo cáo nội bộ, không phải thước đo xếp hạng chính thức của Google. Cần nêu rõ kỳ đo, loại bot, cách chuẩn hóa URL và cách tính mẫu số.

### Ví dụ công thức

Giả sử nhóm sản phẩm có 2.000 URL chuẩn đủ điều kiện index. Trong 7 ngày, Googlebot đã xác minh tạo 3.000 request đến 1.500 URL duy nhất thuộc nhóm.

\[
\text{Requests per crawled URL} = \frac{3.000}{1.500} = 2
\]

\[
\text{Crawl coverage trong kỳ} = \frac{1.500}{2.000} \times 100\% = 75\%
\]

Có thể nói mỗi URL đã được crawl nhận trung bình 2 request trong kỳ và 75% số URL mục tiêu được crawl ít nhất một lần. Không thể kết luận 25% còn lại bị bỏ quên vĩnh viễn; chúng có thể được crawl ở kỳ khác hoặc chưa được khám phá.

Khi tính crawl coverage, tử số phải là số URL duy nhất được crawl trong chính tập URL mục tiêu đó, sau khi áp dụng cùng quy tắc chuẩn hóa. Không cộng URL tham số ngoài nhóm vào tử số nếu chúng không thuộc mẫu số.

### Đo theo thời gian

So sánh theo ngày, tuần hoặc tháng tùy quy mô và mức biến động. Với website nhỏ, số liệu theo ngày có thể quá ít và dao động mạnh. Với website lớn hoặc có dữ liệu thường xuyên thay đổi, theo dõi theo ngày có thể giúp phát hiện sự cố sớm.

Khi so sánh hai giai đoạn, giữ cùng loại crawler, cách chuẩn hóa URL, quy tắc phân nhóm, khoảng thời gian, múi giờ và định nghĩa URL đủ điều kiện index.

Nếu website vừa mở rộng hàng chục nghìn URL, tổng crawl requests tăng không nhất thiết có nghĩa hiệu quả crawl tốt hơn. Cần xem crawl coverage và tỷ trọng request theo nhóm.

## 8. Đọc mã phản hồi HTTP theo nhóm URL

HTTP status code cho biết kết quả của một request. Cần phân tích theo URL, nhóm trang, thời gian và crawler. Một mã xuất hiện trong log không luôn có cùng ý nghĩa với trạng thái cuối của URL sau chuỗi redirect.

| Mã hoặc nhóm | Ý nghĩa phổ biến | Cách diễn giải trong SEO |
|---|---|---|
| 200 | Request thành công | Kiểm tra nội dung thực tế; trang có thể vẫn là soft 404 hoặc nội dung mỏng |
| 204 | Thành công nhưng không có nội dung phản hồi | Thường không phù hợp với URL trang nội dung cần lập chỉ mục |
| 301 | Chuyển hướng vĩnh viễn | URL cũ được thay thế; kiểm tra đích tương đương và chuỗi redirect |
| 302/307 | Chuyển hướng tạm thời | Kiểm tra tính chủ đích và thời gian tồn tại |
| 304 | Không thay đổi theo điều kiện cache | Bot có thể dùng bản đã lưu; không đồng nghĩa lỗi |
| 400 | Yêu cầu không hợp lệ | Kiểm tra URL, tham số và cách máy chủ xử lý |
| 401 | Cần xác thực | Trang công khai có thể đang bị bảo vệ ngoài ý muốn |
| 403 | Bị từ chối truy cập | Kiểm tra quyền, WAF, firewall và quy tắc bot |
| 404 | Không tìm thấy tài nguyên | Có thể đúng nếu URL không còn; kiểm tra liên kết và sitemap trỏ đến URL |
| 410 | Tài nguyên đã bị gỡ có chủ đích | Phù hợp khi nội dung đã bị loại bỏ và không có trang thay thế |
| 429 | Quá nhiều yêu cầu | Có thể máy chủ hoặc WAF đang giới hạn bot; kiểm tra rate limit |
| 5xx | Lỗi máy chủ | Lỗi tạm thời hoặc kéo dài có thể cản trở crawl và render |

### Nhóm 2xx: thành công ở cấp giao thức

200 là phản hồi thường mong muốn cho trang hoạt động. Tuy nhiên, phải kiểm tra:

- Nội dung có đúng URL và đúng mục đích không?
- Trang có thực sự chứa nội dung chính hay chỉ có thông báo lỗi?
- Có bị redirect phía client hoặc hiển thị lỗi trong DOM không?
- Có noindex hoặc canonical sang URL khác không?
- Nội dung có đủ giá trị và khác biệt không?

Một trang “Không tìm thấy sản phẩm” trả 200 có thể là soft 404 nếu tài nguyên thực tế không tồn tại và trang không cung cấp giá trị thay thế.

### Nhóm 3xx: chuyển hướng

Chuyển hướng hợp lý khi URL được di chuyển hoặc chuẩn hóa. Cần kiểm tra URL đích có tương đương không, redirect có kết thúc tại URL trả 200 không, có chuỗi nhiều bước hoặc vòng lặp không, liên kết nội bộ và sitemap có còn trỏ URL cũ không, và URL chuyển hướng có tiếp tục được crawl do còn nhiều tham chiếu không.

Không phải mọi 3xx đều là lỗi. Nhưng tỷ lệ redirect cao trong một nhóm URL có thể cho thấy hệ thống liên kết hoặc sitemap chưa được cập nhật.

### Nhóm 4xx: lỗi phía yêu cầu hoặc quyền truy cập

404 và 410 có thể là phản hồi đúng cho trang đã xóa. Chúng trở thành vấn đề khi URL quan trọng, URL còn liên kết nội bộ hoặc URL trong sitemap trả về lỗi ngoài dự kiến.

401 và 403 cần được kiểm tra kỹ nếu trang vốn phải công khai. WAF hoặc quy tắc bảo vệ có thể chặn nhầm crawler. 429 cần xem tần suất, chính sách giới hạn và tác động lên nhóm URL.

### Nhóm 5xx: lỗi máy chủ

5xx lặp lại có thể làm bot giảm hoặc điều chỉnh hoạt động crawl để bảo vệ máy chủ. Cần đối chiếu thời điểm lỗi với log ứng dụng, deploy, tải hệ thống, CDN và database.

Nếu lỗi chỉ xảy ra ở một template hoặc một nhóm URL, hãy ưu tiên sửa ở lớp tạo trang hoặc API chung thay vì kiểm tra từng URL riêng lẻ.

## 9. Phân biệt mã phản hồi với trạng thái lập chỉ mục

HTTP status và trạng thái index là hai lớp dữ liệu khác nhau. Một URL có thể trả 200 nhưng không được index; URL trả 301 có thể dẫn đến URL đích được index; URL trả 404 hoặc 410 thường không nên được xem là trang nội dung hiện hành.

| HTTP response | Trạng thái index có thể gặp | Cách diễn giải |
|---|---|---|
| 200 | Đã lập chỉ mục | URL được chọn và lưu trong chỉ mục |
| 200 | Đã crawl nhưng hiện chưa được lập chỉ mục | Crawl thành công nhưng chưa được chọn; cần đánh giá nội dung, trùng lặp và giá trị |
| 200 | Đã phát hiện nhưng hiện chưa được lập chỉ mục | URL đã được biết nhưng chưa được crawl hoặc xử lý đầy đủ |
| 200 | Bị loại do noindex | Trang trả nội dung nhưng có chỉ thị không lập chỉ mục |
| 200 | URL trùng lặp hoặc Google chọn canonical khác | Trang có thể tương đương URL khác; kiểm tra canonical và tín hiệu |
| 200 | Soft 404 | Phản hồi thành công nhưng nội dung bị đánh giá như trang không tồn tại hoặc không có giá trị phù hợp |
| 3xx | Trang chuyển hướng | URL chuyển hướng thường không phải URL nội dung cuối; kiểm tra URL đích |
| 4xx | Không được lập chỉ mục hoặc bị loại | Thường phù hợp với URL không tồn tại hoặc không được truy cập |
| 5xx | Lỗi máy chủ | Công cụ tìm kiếm không thể xử lý ổn định; cần khắc phục |

Tên trạng thái cụ thể trong Search Console có thể thay đổi theo báo cáo và thời điểm. Hãy đọc giải thích của báo cáo hiện hành thay vì chỉ dựa vào nhãn được lưu từ một ảnh chụp cũ.

### Trường hợp 200 nhưng không index

Nguyên nhân có thể gồm:

- Nội dung quá mỏng hoặc ít giá trị độc lập.
- Nội dung trùng hoặc gần giống URL khác.
- Canonical trỏ đến URL khác.
- Nội dung chính không được render hoặc không truy cập được.
- Trang mới, chưa có đủ tín hiệu khám phá hoặc xử lý.
- Trang không có liên kết nội bộ phù hợp.
- Nội dung không đáp ứng nhu cầu tìm kiếm hoặc không có lý do rõ để tồn tại độc lập.

Không nên phản ứng bằng cách gửi yêu cầu lập chỉ mục lặp lại hoặc tạo thêm backlink một cách máy móc. Hãy kiểm tra nguyên nhân theo từng nhóm.

### Trường hợp bị chặn bởi robots và noindex

Robots.txt kiểm soát việc crawl, không phải chỉ thị lập chỉ mục. Nếu URL bị chặn crawl, bot có thể không đọc được meta robots hoặc nội dung trang để thấy noindex. Nếu muốn một URL bị loại khỏi chỉ mục bằng noindex, bot cần được phép crawl để đọc chỉ thị đó. Với dữ liệu nhạy cảm, phải dùng xác thực hoặc kiểm soát truy cập, không dùng robots.txt như biện pháp bảo mật.

## 10. Đối chiếu crawl frequency với index coverage

Sau khi phân nhóm và chuẩn hóa, đặt các chỉ số cạnh nhau để tìm nhóm có mẫu hình bất thường.

### Ma trận đọc nhanh

| Tần suất crawl | Tỷ lệ index của URL cần index | Cách diễn giải ban đầu |
|---|---|---|
| Cao | Cao | Có thể phù hợp nếu nhóm thường xuyên thay đổi và có giá trị |
| Cao | Thấp | Có thể bot đang lặp lại URL ít giá trị, nội dung trùng hoặc gặp vấn đề canonical/chất lượng |
| Thấp | Cao | Có thể bình thường với nội dung ổn định đã được index |
| Thấp | Thấp | Cần kiểm tra khám phá URL, internal links, sitemap, chất lượng và khả năng truy cập |

Ma trận này chỉ giúp tạo giả thuyết. Không có ngưỡng tần suất crawl hoặc tỷ lệ index chung cho mọi website. Một trang chính sách ổn định có thể ít được crawl nhưng vẫn index; một nhóm sản phẩm cập nhật hàng giờ có thể cần được crawl thường xuyên hơn.

### Dùng mẫu số đúng

Tỷ lệ index nên tính trên các URL mà website thực sự muốn được lập chỉ mục, không phải mọi URL từng được tạo ra.

\[
\text{Index coverage} =
\frac{\text{Số URL mục tiêu được xác nhận đã index}}
{\text{Tổng số URL mục tiêu đủ điều kiện index}} \times 100\%
\]

Không đưa URL noindex, URL chuyển hướng, URL tham số không cần index hoặc trang đã xóa vào mẫu số nếu mục tiêu của nhóm là index. Nếu đưa chúng vào, tỷ lệ sẽ thấp giả tạo.

### Đo thời gian từ khám phá đến crawl và từ crawl đến index

Khi có dữ liệu sự kiện đủ tin cậy, có thể ước lượng:

- Thời gian từ lúc URL được xuất bản hoặc thêm vào sitemap đến lần crawl đầu.
- Thời gian từ lần crawl đầu đến khi URL được xác nhận index.
- Tỷ lệ URL được crawl nhưng chưa index sau một khoảng quan sát.

Đây là chỉ số vận hành nội bộ, không phải SLA do Google bảo đảm. Search Console có thể không cung cấp timestamp chính xác cho mọi URL; cần ghi nguồn và mức độ đầy đủ của dữ liệu.

## 11. Ví dụ đối chiếu dữ liệu theo nhóm URL

Giả sử website thương mại điện tử có ba nhóm URL mục tiêu trong một giai đoạn 14 ngày. Số liệu dưới đây là giả định để minh họa phương pháp.

| Nhóm URL | URL mục tiêu cần index | URL duy nhất được crawl | Crawl requests | 2xx | 3xx | 4xx | 5xx | URL mục tiêu được xác nhận index |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Danh mục | 200 | 180 | 360 | 340 | 10 | 5 | 5 | 170 |
| Sản phẩm | 2.000 | 1.200 | 3.600 | 3.300 | 100 | 150 | 50 | 900 |
| Bộ lọc/tham số | 5.000 biến thể phát sinh | 3.500 | 7.000 | 6.500 | 200 | 250 | 50 | Không đặt mục tiêu index |

### Tính tỷ lệ crawl coverage và index coverage

Với nhóm danh mục:

\[
\text{Crawl coverage} = \frac{180}{200} \times 100\% = 90\%
\]
\[
\text{Index coverage} = \frac{170}{200} \times 100\% = 85\%
\]

Với nhóm sản phẩm:

\[
\text{Crawl coverage} = \frac{1.200}{2.000} \times 100\% = 60\%
\]
\[
\text{Index coverage} = \frac{900}{2.000} \times 100\% = 45\%
\]

Nhóm sản phẩm có tỷ lệ crawl và index thấp hơn nhóm danh mục. Đây là dấu hiệu cần điều tra, chưa đủ để kết luận bot crawl thiếu hay nội dung sản phẩm kém.

### Tính phân bố phản hồi

Ở nhóm sản phẩm, tổng request là 3.600; trong đó:

- 2xx: 3.300 / 3.600, xấp xỉ 91,7%.
- 3xx: 100 / 3.600, xấp xỉ 2,8%.
- 4xx: 150 / 3.600, xấp xỉ 4,2%.
- 5xx: 50 / 3.600, xấp xỉ 1,4%.

Nhóm cần xem 150 request 4xx gồm URL sản phẩm đã xóa, liên kết sai hay URL còn nằm trong sitemap. 50 request 5xx cần đối chiếu thời điểm, template và log máy chủ. Tỷ lệ 2xx cao không giải thích vì sao index coverage chỉ 45%; cần tiếp tục kiểm tra chất lượng, canonical và trạng thái URL trong Search Console.

### Diễn giải nhóm tham số

Nhóm tham số nhận 7.000 request, nhiều hơn nhóm sản phẩm dù không đặt mục tiêu index. Điều này có thể cho thấy bot dành nhiều hoạt động cho các biến thể lọc. Cần kiểm tra xem các URL có tạo ra tổ hợp vô hạn, có liên kết nội bộ dẫn đến mọi biến thể hay không, và canonical/robots đang được cấu hình như thế nào.

Không nên chỉ nhìn số request lớn rồi chặn toàn bộ tham số. Một số trang lọc có nhu cầu tìm kiếm và giá trị riêng; cần phân biệt biến thể có ích với URL trùng lặp hoặc không cần index.

## 12. Chẩn đoán mẫu hình thường gặp

### Crawl thấp, index thấp

Các nguyên nhân có thể:

- URL chưa được liên kết từ trang quan trọng.
- Sitemap thiếu URL chuẩn hoặc chứa URL không hợp lệ.
- Trang mới chưa được khám phá.
- URL bị robots chặn hoặc yêu cầu xác thực.
- Máy chủ phản hồi chậm hoặc lỗi.
- Trang không có giá trị độc lập hoặc nội dung trùng.

Hướng kiểm tra:

1. Xác nhận URL thuộc nhóm cần index.
2. Kiểm tra sitemap và liên kết nội bộ.
3. Kiểm tra robots, canonical và trạng thái HTTP.
4. Dùng URL Inspection với một số URL đại diện.
5. Kiểm tra nội dung và khả năng render.
6. Đánh giá nhóm URL có nên tồn tại độc lập không.

### Crawl cao, index thấp

Các nguyên nhân có thể:

- Bot crawl nhiều biến thể tham số hoặc URL trùng.
- Trang trả 200 nhưng nội dung mỏng hoặc soft 404.
- Canonical không nhất quán.
- Nội dung thay đổi liên tục nhưng không có giá trị mới.
- Internal links và sitemap đưa bot đến nhiều URL không cần index.

Hướng xử lý:

- Phân tích URL được crawl nhiều lần nhất.
- Xác định tham số tạo ra không gian URL lớn.
- Kiểm tra trạng thái canonical và index theo nhóm.
- Hợp nhất nội dung trùng hoặc làm rõ trang có giá trị riêng.
- Điều chỉnh liên kết nội bộ, sitemap và quy tắc URL.

### Crawl cao, tỷ lệ 5xx tăng

Các nguyên nhân có thể:

- Máy chủ quá tải trong giờ bot crawl.
- API hoặc database chậm.
- Deploy hoặc thay đổi hạ tầng gây lỗi.
- WAF/CDN chặn nhầm crawler.
- Một template có truy vấn dữ liệu nặng.

Hướng xử lý:

- Đối chiếu timestamp log bot với log ứng dụng và hạ tầng.
- Phân nhóm lỗi theo endpoint, template và máy chủ.
- Xem thời gian phản hồi trung vị và P95.
- Kiểm tra 429, 503 và header Retry-After nếu có.
- Khắc phục nguyên nhân máy chủ trước khi tăng yêu cầu crawl.

### Crawl thấp, index cao

Không nhất thiết là vấn đề. URL có thể đã được index và nội dung ít thay đổi. Chỉ cần điều tra khi trang cần cập nhật nhanh nhưng bot không quay lại, hoặc hiệu suất tìm kiếm giảm do dữ liệu lỗi thời.

### Crawl nhiều URL 3xx

Có thể do liên kết nội bộ vẫn trỏ URL cũ, sitemap chứa URL chuyển hướng, redirect chain, nhiều biến thể giao thức hoặc host, hay redirect tạm thời kéo dài không cần thiết. Hãy cập nhật liên kết nội bộ và sitemap đến URL đích, rút ngắn chuỗi redirect và giữ chuyển hướng có chủ đích.

### Crawl nhiều URL 404/410

Phân biệt URL đã xóa hợp lệ với URL quan trọng bị lỗi. Kiểm tra liên kết nội bộ, sitemap, backlink còn trỏ đến URL và lịch sử sản phẩm. Nếu có trang thay thế tương đương, chuyển hướng phù hợp; nếu không, trả 404/410 đúng thực tế thay vì chuyển tất cả về trang chủ.

## 13. Phân tích tần suất crawl theo mức độ thay đổi của nội dung

Không nên đặt mục tiêu mọi URL đều được crawl hàng ngày. Tần suất phù hợp phụ thuộc tốc độ thay đổi và mức quan trọng.

| Nhóm nội dung | Đặc điểm thay đổi | Cách diễn giải tần suất |
|---|---|---|
| Giá và tồn kho sản phẩm | Có thể thay đổi thường xuyên | Theo dõi thời gian cập nhật dữ liệu và độ trễ crawl; bảo đảm nội dung luôn chính xác |
| Tin tức/sự kiện | Có thời hạn và tính thời điểm | URL mới hoặc thay đổi quan trọng có thể cần được khám phá kịp thời |
| Danh mục ổn định | Thay đổi theo sản phẩm, bộ lọc hoặc mùa vụ | Tập trung vào URL chuẩn và các thay đổi thực chất |
| Bài evergreen | Ít thay đổi | Không cần crawl liên tục nếu nội dung ổn định |
| Chính sách | Thay đổi khi có quy định mới | Ưu tiên độ chính xác và cập nhật theo ngày hiệu lực |
| URL tham số | Có thể phát sinh rất nhiều biến thể | Kiểm soát không gian URL và chỉ cho phép crawl biến thể có giá trị |

Nếu URL cập nhật liên tục nhưng bot không crawl lại, nội dung trong chỉ mục có thể chậm phản ánh thay đổi. Tuy nhiên, không thể ép công cụ tìm kiếm crawl mọi URL ngay lập tức. Cần dùng sitemap đúng, liên kết nội bộ hợp lý, phản hồi máy chủ ổn định và cơ chế cập nhật phù hợp.

## 14. Crawl budget và cách sử dụng đúng khái niệm

Crawl budget thường được nhắc đến khi website có số lượng URL lớn, nội dung thay đổi thường xuyên hoặc hệ thống tạo ra nhiều URL trùng lặp. Có thể hiểu đây là giới hạn và mức độ quan tâm mà crawler phân bổ cho một website trong bối cảnh khả năng tải của máy chủ và nhu cầu crawl của công cụ tìm kiếm.

Không phải website nào cũng cần tối ưu crawl budget như một dự án riêng. Với website nhỏ, ít URL, ít thay đổi và máy chủ ổn định, việc cải thiện nội dung, liên kết nội bộ và khả năng index thường quan trọng hơn việc cố điều khiển tần suất bot.

### Dấu hiệu nên điều tra crawl budget

- Website có rất nhiều URL được tạo tự động.
- Log cho thấy bot dành phần lớn request cho URL tham số hoặc URL không cần index.
- URL quan trọng mới xuất bản chậm được crawl.
- Nhiều URL có nội dung gần giống nhau.
- Website có nhóm URL lỗi hoặc phản hồi chậm.
- Nội dung thay đổi thường xuyên nhưng bản cập nhật trong chỉ mục bị chậm.

### Hướng tối ưu

1. Giảm URL trùng lặp và không gian tham số không cần thiết.
2. Dùng canonical, redirect và quy tắc URL phù hợp với nội dung.
3. Cập nhật sitemap để chỉ chứa URL chuẩn cần được khám phá.
4. Tạo liên kết nội bộ đến trang quan trọng từ các trang có liên quan.
5. Loại bỏ liên kết đến URL 404, redirect hoặc trang không cần thiết.
6. Giữ máy chủ ổn định, xử lý 5xx và 429.
7. Tránh tạo lịch crawl hoặc phân trang vô hạn.
8. Theo dõi log để xác định request có giá trị và request lãng phí.

Robots.txt có thể ngăn crawl những khu vực không cần thiết, nhưng cần thận trọng: chặn crawl không đồng nghĩa xóa URL khỏi chỉ mục và bot có thể vẫn biết URL qua liên kết bên ngoài. Nếu cần loại một trang khỏi chỉ mục, dùng phương pháp phù hợp như noindex khi bot có thể crawl để đọc chỉ thị, hoặc xác thực nếu nội dung không được công khai.

## 15. Kiểm tra sitemap, canonical và internal links khi đối chiếu

Ba nguồn tín hiệu này giúp công cụ tìm kiếm hiểu URL nào nên được khám phá và URL nào là phiên bản chuẩn.

### Sitemap

Sitemap nên tập trung vào URL chuẩn, có thể truy cập và website muốn lập chỉ mục. Kiểm tra:

- URL trong sitemap có trả về 200 không?
- Có URL chuyển hướng, 404 hoặc noindex không?
- Có chứa URL canonical sang địa chỉ khác không?
- Ngày lastmod có phản ánh thay đổi đáng kể không?
- Sitemap có cập nhật khi thêm, xóa hoặc hợp nhất URL không?
- Các sitemap con có phân loại theo loại trang để tiện theo dõi không?

Không cần đưa mọi URL tham số vào sitemap. Sitemap là tín hiệu khám phá và tập hợp URL đề xuất, không phải cam kết Google sẽ crawl hoặc index toàn bộ.

### Canonical

Canonical là tín hiệu gợi ý URL chuẩn trong nhóm nội dung trùng lặp hoặc rất tương đương. Kiểm tra:

- URL chuẩn có tự tham chiếu khi phù hợp không?
- Canonical có trỏ đến URL trả về 200 không?
- Các biến thể có nội dung tương đương không?
- Internal links và sitemap có cùng ưu tiên URL không?
- Google có chọn canonical khác không và vì sao?

Canonical không thay thế redirect khi URL cũ được chuyển vĩnh viễn sang URL mới. Nó cũng không nên được dùng để gộp các trang có ý định khác nhau.

### Internal links

Liên kết nội bộ là một tín hiệu khám phá quan trọng. Với URL mục tiêu:

- Có được liên kết từ trang chủ, danh mục hoặc trang liên quan không?
- Có nằm quá sâu trong cấu trúc website không?
- Anchor text có mô tả đúng nội dung không?
- Liên kết có trỏ URL chuẩn hay URL chuyển hướng không?
- Có URL mồ côi (orphan URL) không có liên kết nội bộ không?

Một URL có trong sitemap nhưng không có liên kết nội bộ vẫn có thể được phát hiện, nhưng cấu trúc liên kết yếu có thể làm người dùng khó tìm và bot khó hiểu mức độ quan trọng tương đối của trang.

## 16. Thiết kế bảng dữ liệu để đối chiếu

Để phân tích có thể lặp lại, nên tạo tập dữ liệu kết hợp log, danh mục URL, sitemap và trạng thái Search Console.

### Bảng ở cấp request

Các trường có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| timestamp | Thời điểm request |
| verified_bot | Bot đã xác minh hay chưa |
| bot_type | Loại crawler |
| source_ip | IP nguồn sau khi xử lý theo chính sách lưu log |
| requested_url | URL được yêu cầu |
| normalized_url | URL chuẩn hóa cho phân tích |
| status_code | Mã phản hồi HTTP |
| response_bytes | Kích thước phản hồi |
| response_time_ms | Thời gian xử lý nếu log có ghi |
| referer | Referrer nếu được ghi nhận |
| host | Host nhận request |

Không phải log nào cũng có đầy đủ trường. Ghi rõ trường thiếu và không suy đoán giá trị không được ghi.

### Bảng ở cấp URL

| Trường | Ý nghĩa |
|---|---|
| canonical_url | URL chuẩn dự kiến hoặc URL chuẩn được khai báo |
| url_group | Nhóm loại trang |
| index_intent | Có/không đặt mục tiêu index |
| sitemap_member | Có nằm trong sitemap không |
| internal_link_count | Số liên kết nội bộ phát hiện được |
| first_seen | Thời điểm URL được phát hiện hoặc xuất bản nếu có |
| last_crawl | Lần crawl gần nhất theo log hoặc dữ liệu được cung cấp |
| crawl_count_period | Số request trong kỳ |
| latest_status | Mã phản hồi gần nhất trong phạm vi đo |
| index_status | Trạng thái báo cáo lập chỉ mục |
| google_canonical | Canonical Google chọn nếu có dữ liệu |
| content_updated_at | Thời điểm nội dung cập nhật thực tế |

### Tránh trộn hai cấp dữ liệu

Bảng request có nhiều dòng cho một URL; bảng URL thường có một dòng cho mỗi URL chuẩn hoặc URL được phân tích. Khi tổng hợp, cần xác định rõ phép nối và cách xử lý nhiều trạng thái trong một kỳ. Ví dụ, một URL có thể trả 200 ở hầu hết request nhưng có vài lần 5xx; chỉ lưu latest_status=200 sẽ che mất lỗi tạm thời.

Nên lưu phân bố mã phản hồi và thời điểm lỗi ở cấp request, sau đó tổng hợp thành chỉ số cấp URL hoặc nhóm URL.

## 17. Cách xây dựng dashboard đối chiếu

Dashboard nên trả lời câu hỏi vận hành, không chỉ hiển thị thật nhiều biểu đồ.

### Các thành phần gợi ý

1. **Tổng quan crawl:** tổng request, URL duy nhất, crawl coverage và thay đổi so với kỳ trước.
2. **Phân bố mã phản hồi:** 2xx, 3xx, 4xx, 5xx theo nhóm URL.
3. **Index coverage:** tỷ lệ URL mục tiêu đã index, chưa index và nhóm lý do.
4. **Crawl so với index:** ma trận tần suất crawl và tỷ lệ index theo nhóm.
5. **URL bất thường:** URL có nhiều request, nhiều lỗi, redirect chain hoặc crawl nhưng chưa index kéo dài.
6. **Xu hướng theo thời gian:** request, lỗi máy chủ và index coverage theo ngày/tuần.
7. **Mức ưu tiên:** nhóm URL có giá trị cao và vấn đề nghiêm trọng.

### Bộ lọc nên có

- Loại trang.
- Thư mục URL.
- Trạng thái index mục tiêu.
- Mã phản hồi.
- Loại bot.
- Thiết bị hoặc thị trường nếu dữ liệu có.
- Khoảng thời gian.
- URL chuẩn và URL biến thể.

### Cách tránh dashboard gây hiểu nhầm

- Hiển thị rõ kỳ đo và múi giờ.
- Phân biệt số request với số URL duy nhất.
- Hiển thị mẫu số của tỷ lệ.
- Đánh dấu URL không đặt mục tiêu index.
- Không gộp bot đã xác minh với bot tự nhận user-agent.
- Hiển thị dữ liệu thiếu hoặc trễ.
- Cho phép xem URL mẫu và log gốc khi điều tra.

## 18. Ưu tiên xử lý vấn đề theo mức độ ảnh hưởng

Không phải mọi bất thường đều có cùng mức khẩn cấp. Có thể xếp ưu tiên dựa trên giá trị URL, mức ảnh hưởng, phạm vi và độ tin cậy của bằng chứng.

### Nhóm ưu tiên cao

- Trang danh mục hoặc sản phẩm quan trọng trả 5xx/403/401 ngoài dự kiến.
- URL chuẩn trong sitemap trả 404 hoặc redirect sai.
- Nhóm trang quan trọng bị noindex hoặc canonical nhầm.
- Nội dung chính không được render trên mobile hoặc phiên công khai.
- WAF chặn nhầm crawler đã xác minh ở quy mô lớn.
- Một template mới làm nhiều URL trả lỗi hoặc mất nội dung.

### Nhóm ưu tiên trung bình

- Crawl requests tập trung vào URL tham số không cần thiết.
- Internal links vẫn trỏ đến redirect hoặc URL không chuẩn.
- Một số trang nội dung bị crawl ít và chưa có liên kết phù hợp.
- Một nhóm URL trả 200 nhưng index coverage thấp cần điều tra chất lượng.
- Sitemap có URL cũ hoặc dữ liệu lastmod không chính xác.

### Nhóm theo dõi

- Tần suất crawl của nội dung evergreen ổn định thấp.
- Biến động nhỏ trong nhóm URL ít quan trọng.
- Một vài URL chưa index nhưng mới xuất bản và chưa có đủ dữ liệu.
- Sai khác nhỏ trong log chưa ảnh hưởng nội dung hoặc khả năng truy cập.

### Ma trận quyết định

| Mức ảnh hưởng | Độ tin cậy bằng chứng | Hành động |
|---|---|---|
| Cao | Cao | Sửa ngay, xác minh lại trên nhóm URL bị ảnh hưởng |
| Cao | Thấp | Điều tra khẩn cấp và thu thập thêm bằng chứng trước thay đổi lớn |
| Thấp | Cao | Đưa vào backlog theo lịch |
| Thấp | Thấp | Theo dõi, không thay đổi vội |

Nếu lỗi có thể gây hại cho người dùng hoặc làm mất khả năng truy cập trang quan trọng, mức độ khẩn cấp có thể cao ngay cả khi số lượng URL bị ảnh hưởng nhỏ.

## 19. Quy trình chẩn đoán theo nhóm URL

1. **Xác định mục tiêu:** chọn nhóm URL và xác định nhóm đó có cần được lập chỉ mục hay không.
2. **Chuẩn hóa dữ liệu:** thống nhất URL, múi giờ, loại bot và khoảng thời gian.
3. **Đo crawl frequency:** tổng request, URL duy nhất, coverage và phân bố theo URL.
4. **Phân tích HTTP status:** tách 2xx, 3xx, 4xx, 5xx và kiểm tra từng URL bất thường.
5. **Đối chiếu index status:** dùng Page indexing và URL Inspection cho URL đại diện.
6. **Kiểm tra sitemap/canonical/internal links:** xác định tín hiệu khám phá và URL chuẩn có nhất quán không.
7. **Kiểm tra nội dung/render:** xem nội dung chính, trùng lặp, soft 404, noindex và khả năng truy cập.
8. **Tìm nguyên nhân chung:** template, API, CDN, WAF, tham số hoặc quy tắc CMS.
9. **Ưu tiên xử lý:** căn cứ giá trị trang, phạm vi ảnh hưởng và độ tin cậy của bằng chứng.
10. **Triển khai và kiểm tra lại:** đo lại cùng định nghĩa, ghi thay đổi và theo dõi index sau khi công cụ tìm kiếm xử lý.

## 20. Những sai lầm thường gặp khi đối chiếu crawl và indexing

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng tổng crawl requests làm thước đo thành công | Bot có thể đang crawl nhiều URL không cần thiết | Xem URL duy nhất, nhóm URL và index coverage |
| Cho rằng crawl nhiều sẽ được index | Bỏ qua chất lượng, canonical và chính sách lập chỉ mục | Phân tích trạng thái index riêng |
| Cho rằng HTTP 200 là đủ | Không phát hiện soft 404, nội dung trống hoặc noindex | Kiểm tra nội dung và chỉ thị index |
| Gộp mọi URL vào một nhóm | Che khuất lỗi theo template và loại trang | Phân nhóm theo loại trang, tham số và mục tiêu index |
| Đếm bot chỉ bằng user-agent | Bot giả làm sai số liệu | Xác minh IP và loại crawler |
| Coi mọi 404 là lỗi cần sửa | Có thể giữ URL đã xóa không cần thiết | Phân biệt URL xóa hợp lệ và URL quan trọng bị lỗi |
| Chặn robots để xóa URL khỏi chỉ mục | URL có thể vẫn được biết qua liên kết khác | Dùng phương pháp loại khỏi index phù hợp |
| Canonical tất cả tham số về trang chủ | Gửi tín hiệu không tương đương | Chọn canonical phù hợp với nội dung tương đương |
| Đưa URL noindex và redirect vào mẫu số index | Làm tỷ lệ index thấp giả tạo | Chỉ tính URL có mục tiêu index trong mẫu số |
| Chỉ xem Search Console mà không xem log | Thiếu tần suất crawl URL chi tiết và phản hồi máy chủ thực tế | Kết hợp log, Crawl Stats và Page indexing |
| Chỉ xem log mà không xem index status | Không biết URL được chọn vào chỉ mục hay chưa | Đối chiếu báo cáo lập chỉ mục và URL Inspection |
| So sánh hai kỳ với cách phân nhóm khác nhau | Xu hướng không còn tương đương | Giữ quy tắc URL, bot, kỳ đo và mẫu số nhất quán |
| Sửa nhiều yếu tố cùng lúc | Khó xác định thay đổi nào giải quyết vấn đề | Ghi giả thuyết, phạm vi và thứ tự triển khai |
| Kết luận từ một URL mẫu | Bỏ sót lỗi lan rộng hoặc ngoại lệ | Kiểm tra mẫu đại diện và thống kê toàn nhóm |

## 21. Ví dụ kế hoạch xử lý theo nhóm URL

Giả sử dashboard cho thấy:

- Nhóm danh mục có crawl coverage và index coverage tương đối ổn định.
- Nhóm sản phẩm có tỷ lệ 5xx tăng trong hai ngày sau một lần triển khai.
- Nhóm bộ lọc tạo ra nhiều request nhưng không có mục tiêu index.
- Một số bài hướng dẫn mới được crawl nhưng chưa được lập chỉ mục.

Kế hoạch xử lý có thể là:

| Nhóm | Vấn đề | Việc cần làm | Cách xác nhận |
|---|---|---|---|
| Danh mục | Chưa có bất thường rõ | Tiếp tục theo dõi, kiểm tra mẫu URL quan trọng | So sánh coverage và status ở kỳ sau |
| Sản phẩm | 5xx tăng sau deploy | Kiểm tra log ứng dụng, API, database và CDN; sửa template hoặc dịch vụ lỗi | Crawl lại mẫu URL, kiểm tra log và phản hồi 2xx ổn định |
| Bộ lọc | Crawl nhiều biến thể không cần index | Phân loại bộ lọc có giá trị; điều chỉnh liên kết, canonical hoặc crawl rules theo trường hợp | So sánh tỷ trọng crawl và kiểm tra URL chuẩn |
| Bài hướng dẫn | Đã crawl nhưng chưa index | Kiểm tra chất lượng, trùng lặp, internal links, canonical và ý định | Theo dõi trạng thái index và truy vấn sau khi xử lý |

Không nên áp dụng một quy tắc duy nhất cho tất cả nhóm. Ví dụ, giảm crawl bộ lọc có thể hợp lý với biến thể trùng lặp, nhưng không nên chặn trang lọc có nhu cầu tìm kiếm riêng và nội dung hữu ích mà chưa đánh giá.

## 22. Checklist đối chiếu tần suất crawl, HTTP và indexing

### Phân nhóm và chuẩn hóa

- [ ] URL được phân nhóm theo loại trang hoặc template.
- [ ] Đã xác định URL nào có mục tiêu index và URL nào không.
- [ ] URL gốc, URL chuẩn hóa và canonical được phân biệt.
- [ ] Tham số có ý nghĩa như phân trang hoặc biến thể không bị loại bỏ máy móc.
- [ ] Quy tắc phân nhóm được giữ nhất quán giữa các kỳ.

### Crawl và log

- [ ] Log bao phủ đủ máy chủ/CDN cần phân tích.
- [ ] Googlebot và crawler liên quan đã được xác minh.
- [ ] Bot kiểm tra, bot giả và request nội bộ được phân biệt.
- [ ] Đã đo tổng request và số URL duy nhất.
- [ ] Đã đo crawl coverage và crawl share theo nhóm.
- [ ] Có dữ liệu thời gian phản hồi và phân bố theo kỳ nếu cần.

### HTTP status

- [ ] Đã phân tích tỷ lệ 2xx, 3xx, 4xx và 5xx.
- [ ] URL 200 đã được kiểm tra nội dung và khả năng tạo soft 404.
- [ ] Redirect có đích phù hợp và không tạo chuỗi.
- [ ] 404/410 được phân biệt giữa xóa hợp lệ và lỗi ngoài ý muốn.
- [ ] 401/403/429/5xx đã được kiểm tra theo nguyên nhân.

### Indexing và tín hiệu URL

- [ ] Index coverage được tính trên URL thực sự cần index.
- [ ] Đã đối chiếu Page indexing và URL Inspection cho URL đại diện.
- [ ] Canonical và noindex được kiểm tra.
- [ ] Sitemap chỉ đề xuất URL chuẩn cần lập chỉ mục.
- [ ] Internal links hỗ trợ khám phá URL quan trọng.
- [ ] Nội dung, render và giá trị độc lập được xem xét khi crawl thành công nhưng chưa index.

### Hành động và theo dõi

- [ ] Nguyên nhân được ghi rõ là đã xác minh hay giả thuyết.
- [ ] Mức ưu tiên dựa trên giá trị URL và phạm vi ảnh hưởng.
- [ ] Có người phụ trách và tiêu chí hoàn tất.
- [ ] Dữ liệu trước/sau dùng cùng định nghĩa và kỳ đo phù hợp.
- [ ] Đã kiểm tra lại sau sửa và lưu kết quả.

## Kết luận

Đối chiếu tần suất crawl, mã phản hồi và tình trạng lập chỉ mục theo nhóm URL giúp xác định bot đang dành hoạt động cho những trang nào, máy chủ phản hồi ra sao và URL mục tiêu có được đưa vào chỉ mục hay không. Muốn kết luận chính xác, cần phân nhóm URL theo loại trang và mục tiêu index, chuẩn hóa dữ liệu nhưng vẫn giữ URL gốc, xác minh bot trong log, kết hợp Crawl Stats với Page indexing và URL Inspection, rồi phân tích mã HTTP cùng nội dung thực tế. Tần suất crawl cao không tự động là tốt, HTTP 200 không bảo đảm index và crawl thấp không luôn là lỗi. Hãy ưu tiên những nhóm URL có giá trị cao, lỗi kỹ thuật rõ hoặc tín hiệu bất thường kéo dài; sau khi xử lý, đo lại bằng cùng phương pháp để xác nhận kết quả.
