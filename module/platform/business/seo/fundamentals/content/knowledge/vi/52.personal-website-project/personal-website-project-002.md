# Thiết lập Search Console và lưu số liệu nền của dự án website cá nhân

Google Search Console (GSC) là công cụ giúp chủ website theo dõi cách Google Search phát hiện, thu thập dữ liệu và hiển thị các trang. Với dự án website cá nhân, thiết lập Search Console sớm giúp xác nhận quyền sở hữu website, gửi sitemap, kiểm tra trạng thái lập chỉ mục và lưu dữ liệu nền trước khi thực hiện các thay đổi SEO lớn.

Số liệu nền là bản ghi về tình trạng website tại một thời điểm hoặc trong một khoảng thời gian xác định. Đây là mốc tham chiếu để so sánh khi website có thêm nội dung, thay đổi cấu trúc, tối ưu kỹ thuật hoặc bắt đầu nhận lượt truy cập tự nhiên. Nếu không ghi lại mốc ban đầu, người làm dự án sẽ khó phân biệt tác động của thay đổi với biến động nhu cầu tìm kiếm, mùa vụ hoặc những yếu tố khác.

Bài học này hướng dẫn thiết lập Google Search Console cho website cá nhân, kiểm tra các cấu hình quan trọng và xây dựng bộ số liệu nền có thể đối chiếu về sau. Nội dung thuộc dự án website cá nhân trong SEO Fundamentals, nên trọng tâm là một quy trình vừa đủ để người học tự vận hành, ghi nhận bằng chứng và giải thích kết quả.

## 1. Xác định mục tiêu trước khi cài đặt

Trước khi mở Search Console, hãy xác định website đang ở giai đoạn nào và bạn muốn theo dõi điều gì. Cùng một website có thể cần những việc khác nhau tùy tình trạng triển khai.

| Tình trạng website | Việc cần ưu tiên | Mốc dữ liệu có thể ghi |
|---|---|---|
| Chưa xuất bản công khai | Chuẩn bị tên miền, HTTPS, cấu trúc URL và quyền truy cập | Ngày dự kiến ra mắt, cấu hình ban đầu và danh sách URL dự kiến |
| Đã xuất bản nhưng chưa có dữ liệu tìm kiếm | Xác minh quyền sở hữu, gửi sitemap, kiểm tra URL quan trọng | Ngày xác minh, ngày gửi sitemap, trạng thái lập chỉ mục ban đầu |
| Đã được Google lập chỉ mục | Ghi nhận hiệu suất tìm kiếm và tình trạng index | Lượt hiển thị, lượt nhấp, CTR, vị trí trung bình và nhóm URL |
| Đã có traffic nhưng kết quả không ổn định | Phân nhóm trang, truy vấn và thiết bị; kiểm tra biến động | Khoảng thời gian đối chiếu, nhóm trang giảm hoặc tăng và các thay đổi liên quan |

Với một website cá nhân mới, mục tiêu ban đầu thường là:

1. Xác minh đúng phiên bản website mà bạn sở hữu.
2. Bảo đảm website có thể truy cập công khai qua HTTPS.
3. Gửi sitemap XML nếu website có sitemap.
4. Kiểm tra Google có thể truy cập và hiểu các URL quan trọng.
5. Ghi lại trạng thái lập chỉ mục ban đầu.
6. Lưu số liệu hiệu suất tìm kiếm khi dữ liệu bắt đầu xuất hiện.
7. Tạo nhật ký thay đổi để có thể giải thích các biến động sau này.

Không nên đặt mục tiêu phải có ngay một lượng click hoặc thứ hạng cụ thể trong ngày đầu tiên. Search Console cần dữ liệu thực tế từ hoạt động tìm kiếm; website mới có thể chưa có lượt hiển thị hoặc chưa được lập chỉ mục.

## 2. Chuẩn bị website và tài khoản

Trước khi xác minh, hãy chuẩn bị những thông tin sau:

- Tên miền chính, ví dụ `example.com`.
- Phiên bản URL website đang sử dụng, ví dụ `https://www.example.com/` hoặc `https://example.com/`.
- Tài khoản Google sẽ quản lý Search Console.
- Quyền truy cập quản lý DNS của tên miền nếu muốn xác minh bằng Domain property.
- URL sitemap XML, nếu website đã tạo sitemap.
- Quyền quản trị website hoặc quyền truy cập hosting/CMS nếu cần thêm thẻ xác minh hoặc tệp HTML.

### Chọn URL chuẩn của website

Một website có thể truy cập qua nhiều địa chỉ:

- `http://example.com/`
- `https://example.com/`
- `http://www.example.com/`
- `https://www.example.com/`

Thông thường, website nên chọn một phiên bản chính, sau đó chuyển hướng các phiên bản còn lại về địa chỉ đó bằng cấu hình nhất quán. Ví dụ, nếu phiên bản chính là `https://www.example.com/`, các phiên bản HTTP và không có www nên chuyển hướng phù hợp về phiên bản HTTPS có www.

Hãy kiểm tra:

- HTTPS hoạt động và chứng chỉ TLS hợp lệ.
- Phiên bản chính không chuyển hướng vòng lặp.
- Các URL thay thế chuyển về phiên bản chính theo quy tắc nhất quán.
- Liên kết nội bộ dùng URL chính.
- Thẻ canonical trên trang trỏ tới URL chuẩn phù hợp.
- Website không yêu cầu đăng nhập đối với nội dung dự kiến được tìm kiếm công khai.

Việc chọn URL chuẩn cần được thống nhất trước khi đo lường. Nếu thay đổi phiên bản chính giữa quá trình dự án, dữ liệu theo URL có thể bị phân tán và cần ghi nhận rõ thời điểm thay đổi.

### Chọn tài khoản quản lý

Dùng tài khoản Google mà bạn có thể tiếp tục truy cập lâu dài. Nếu website phục vụ một dự án có nhiều người tham gia, nên xác định tài khoản chủ sở hữu và cách cấp quyền cho người cộng tác. Tránh phụ thuộc hoàn toàn vào tài khoản cá nhân của người có thể rời dự án.

Chỉ cấp quyền phù hợp với nhiệm vụ. Quyền sở hữu và quyền truy cập cần được quản lý có chủ đích, đặc biệt khi website có dữ liệu kinh doanh hoặc nhiều người tham gia.

## 3. Phân biệt Domain property và URL-prefix property

Khi thêm website vào Search Console, bạn thường được chọn một trong hai loại thuộc tính.

| Tiêu chí | Domain property | URL-prefix property |
|---|---|---|
| Phạm vi | Toàn bộ tên miền, gồm các giao thức và subdomain thuộc tên miền đó | Chỉ URL bắt đầu bằng tiền tố được khai báo |
| Ví dụ | `example.com` | `https://www.example.com/` |
| Bao gồm HTTP và HTTPS | Có | Chỉ phiên bản được khai báo |
| Bao gồm www và non-www | Có | Chỉ tiền tố đã khai báo |
| Bao gồm subdomain | Có, theo phạm vi tên miền | Chỉ khi tiền tố URL bao gồm subdomain đó |
| Xác minh DNS | Bắt buộc | Có thể dùng DNS hoặc phương thức được hỗ trợ khác |
| Phù hợp khi | Muốn theo dõi toàn bộ hệ sinh thái tên miền | Muốn theo dõi một phiên bản hoặc thư mục cụ thể |

**Domain property** thường phù hợp với dự án muốn theo dõi toàn bộ tên miền, bao gồm các subdomain và giao thức. Cách xác minh phổ biến là thêm bản ghi TXT vào DNS.

**URL-prefix property** phù hợp khi cần theo dõi một tiền tố cụ thể, ví dụ một phiên bản HTTPS hoặc một thư mục. Các phương thức xác minh có thể bao gồm tệp HTML, thẻ HTML, Google Analytics, Google Tag Manager hoặc DNS, tùy điều kiện và hướng dẫn hiện tại của Google.

Nếu chưa có lý do đặc biệt để giới hạn phạm vi, Domain property thường là lựa chọn thuận tiện cho việc theo dõi tổng thể tên miền. Có thể bổ sung URL-prefix property khi cần kiểm tra riêng một phiên bản hoặc thư mục. Việc tạo thêm thuộc tính không làm website được lập chỉ mục nhanh hơn.

## 4. Thêm và xác minh thuộc tính trong Search Console

### Bước 1 — Mở Search Console

Truy cập Google Search Console tại:

`https://search.google.com/search-console`

Đăng nhập bằng tài khoản Google đã chọn. Trong bộ chọn thuộc tính, chọn thao tác thêm thuộc tính mới.

### Bước 2 — Chọn loại thuộc tính

Nếu chọn Domain property, nhập tên miền gốc, chẳng hạn `example.com`, không thêm giao thức `https://` và không thêm đường dẫn trang.

Nếu chọn URL-prefix property, nhập đầy đủ tiền tố, chẳng hạn `https://www.example.com/`. Cần nhập đúng giao thức, subdomain và đường dẫn nếu có.

### Bước 3 — Xác minh Domain property bằng DNS

Search Console sẽ cung cấp một giá trị TXT để thêm vào cấu hình DNS của tên miền.

Quy trình tổng quát:

1. Mở trang quản lý DNS tại nhà cung cấp tên miền hoặc DNS hosting.
2. Chọn thêm bản ghi TXT.
3. Điền tên/host theo hướng dẫn của nhà cung cấp. Với tên miền gốc, trường này thường được biểu diễn bằng ký hiệu riêng như `@` hoặc để trống, tùy hệ thống.
4. Dán nguyên giá trị TXT do Search Console cung cấp.
5. Lưu bản ghi.
6. Chờ DNS cập nhật rồi quay lại Search Console và chọn xác minh.

Không tự sửa hoặc xóa các bản ghi DNS đang phục vụ website, email hay dịch vụ khác. Chỉ thêm đúng bản ghi xác minh được yêu cầu. Thời gian cập nhật DNS có thể khác nhau tùy nhà cung cấp và bộ nhớ đệm DNS.

Nếu xác minh chưa thành công:

- Kiểm tra có thêm TXT vào đúng tên miền không.
- Kiểm tra giá trị có bị thiếu ký tự, thêm dấu cách hoặc xuống dòng không.
- Kiểm tra tên/host của bản ghi theo quy tắc của nhà cung cấp.
- Dùng công cụ kiểm tra DNS để xác nhận bản ghi đã được công bố.
- Chờ thêm nếu DNS chưa cập nhật trên các máy chủ tra cứu.

Sau khi xác minh thành công, giữ bản ghi DNS xác minh trong cấu hình. Xóa bản ghi có thể làm mất khả năng xác minh quyền sở hữu về sau.

### Bước 4 — Xác minh URL-prefix property

Nếu dùng URL-prefix, chọn một phương thức phù hợp với quyền truy cập hiện có.

**Tệp HTML**

- Tải tệp xác minh do Search Console cung cấp.
- Đặt tệp tại đúng thư mục gốc mà Google yêu cầu.
- Kiểm tra URL tệp có thể truy cập công khai.
- Quay lại Search Console và xác minh.

Không đổi tên tệp, chỉnh sửa nội dung hoặc đặt tệp vào thư mục con khác với hướng dẫn.

**Thẻ HTML**

- Sao chép thẻ meta xác minh.
- Đặt thẻ vào phần `<head>` của trang chủ theo yêu cầu.
- Xuất bản thay đổi.
- Mở mã nguồn trang để xác nhận thẻ xuất hiện.
- Quay lại Search Console để xác minh.

**Google Analytics hoặc Google Tag Manager**

Có thể dùng phương thức này nếu website đã cài đặt đúng dịch vụ và tài khoản hiện tại có quyền cần thiết. Kiểm tra thẻ thực sự được tải trên website trước khi xác minh. Việc chỉ tạo tài khoản hoặc cấu hình container mà chưa triển khai thẻ không đủ để xác minh.

### Bước 5 — Kiểm tra quyền sở hữu

Sau khi xác minh, kiểm tra tên thuộc tính trong bộ chọn Search Console. Nếu có nhiều thuộc tính tương tự, ghi rõ loại thuộc tính và phạm vi để tránh xem nhầm dữ liệu.

Lưu lại:

- Tên thuộc tính.
- Loại thuộc tính.
- Tài khoản đã xác minh.
- Phương thức xác minh.
- Ngày xác minh.
- Người quản lý DNS hoặc website nếu có.
- Vị trí lưu thông tin bàn giao nội bộ, không lưu giá trị xác minh bí mật trong tài liệu công khai.

## 5. Kiểm tra khả năng truy cập và lập chỉ mục

Xác minh quyền sở hữu chỉ cho phép bạn xem dữ liệu và quản lý thuộc tính. Nó không tự động bảo đảm Google đã crawl hoặc lập chỉ mục tất cả trang.

### Kiểm tra trang chủ

Mở URL trang chủ trong trình duyệt và kiểm tra:

- Trang tải thành công qua HTTPS.
- Không có yêu cầu đăng nhập ngoài dự kiến.
- Nội dung chính hiển thị ổn định.
- Điều hướng tới các trang quan trọng hoạt động.
- Không có trang lỗi hoặc cảnh báo chứng chỉ.
- URL cuối cùng sau chuyển hướng là phiên bản chuẩn.

### Dùng URL Inspection

Công cụ URL Inspection cho phép kiểm tra trạng thái của một URL cụ thể trong Search Console.

Có thể kiểm tra lần lượt:

- Trang chủ.
- Trang giới thiệu cá nhân.
- Trang nội dung hoặc bài viết quan trọng.
- Trang danh mục hoặc trang dự án.
- Trang liên hệ nếu trang này cần được tìm thấy.

Khi kiểm tra, phân biệt hai thao tác:

**Thông tin về phiên bản đã lập chỉ mục:** cho biết Google đang ghi nhận URL ra sao trong chỉ mục, gồm trạng thái index và một số thông tin về crawl/canonical nếu có.

**Kiểm tra URL trực tiếp (Live Test):** kiểm tra khả năng truy cập hiện tại của URL. Kết quả live test không đồng nghĩa URL đã được lập chỉ mục.

Nếu URL đủ điều kiện và nội dung đã sẵn sàng, có thể yêu cầu lập chỉ mục. Đây là yêu cầu crawl, không phải lệnh bảo đảm URL được lập chỉ mục hoặc được xếp hạng. Không cần gửi yêu cầu lặp lại liên tục cho cùng một URL.

### Kiểm tra robots và noindex

Một trang có thể không được lập chỉ mục do nhiều nguyên nhân. Kiểm tra:

- Tệp `robots.txt` có chặn đường dẫn quan trọng không.
- Trang có thẻ meta robots `noindex` không.
- HTTP header có gửi chỉ thị `X-Robots-Tag: noindex` không.
- URL có trả về mã trạng thái thành công không.
- Canonical có trỏ tới URL dự kiến không.
- Nội dung có thể truy cập và đủ giá trị không.

Lưu ý: robots.txt điều khiển khả năng crawl, còn noindex là chỉ thị về lập chỉ mục. Nếu Google không thể crawl trang do robots.txt chặn, Google có thể không đọc được chỉ thị noindex trên trang. Do đó, không dùng robots.txt như cách thay thế chung cho noindex.

### Kiểm tra báo cáo Page indexing

Báo cáo Page indexing giúp theo dõi các URL được Google biết đến và trạng thái lập chỉ mục. Khi xem báo cáo, hãy phân biệt:

- URL đã được lập chỉ mục.
- URL được phát hiện nhưng chưa được crawl.
- URL đã crawl nhưng chưa được lập chỉ mục.
- URL bị loại do chỉ thị hoặc cấu hình.
- URL lỗi do máy chủ, truy cập hoặc chuyển hướng.

Không phải mọi URL chưa được lập chỉ mục đều là lỗi. Trang trùng lặp, trang có giá trị thấp, trang lọc hoặc trang không cần xuất hiện trong kết quả tìm kiếm có thể được loại khỏi chỉ mục theo chủ đích. Cần đối chiếu trạng thái với mục tiêu của từng loại trang.

## 6. Tạo và gửi sitemap XML

Sitemap XML liệt kê những URL quan trọng mà website muốn công cụ tìm kiếm khám phá. Với website cá nhân, sitemap thường do CMS, framework hoặc plugin SEO tạo tự động.

Một URL sitemap thường gặp là:

`https://www.example.com/sitemap.xml`

Đây chỉ là ví dụ; hãy dùng URL thực tế của website.

### Kiểm tra sitemap trước khi gửi

Mở sitemap trong trình duyệt và xác nhận:

- URL trả về thành công.
- Nội dung là XML hợp lệ.
- Các URL thuộc đúng tên miền và phiên bản chuẩn.
- URL không trỏ tới trang lỗi hoặc chuyển hướng không cần thiết.
- Không liệt kê URL bị chặn lập chỉ mục hoặc trang không có giá trị tìm kiếm.
- Sitemap được cập nhật khi có URL quan trọng mới hoặc thay đổi đáng kể.

Ví dụ cấu trúc sitemap đơn giản:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://www.example.com/</loc>
  </url>
  <url>
    <loc>https://www.example.com/about/</loc>
  </url>
  <url>
    <loc>https://www.example.com/articles/seo-basics/</loc>
  </url>
</urlset>
```

Ví dụ trên chỉ minh họa cấu trúc cơ bản. Sitemap thực tế cần phản ánh URL thật của website. Không sao chép các URL ví dụ nếu chúng không tồn tại.

### Gửi sitemap

1. Mở đúng thuộc tính trong Search Console.
2. Vào mục Sitemaps.
3. Nhập đường dẫn sitemap.
4. Gửi và chờ hệ thống xử lý.
5. Kiểm tra trạng thái, thời điểm đọc gần nhất và số URL được phát hiện nếu báo cáo cung cấp.

Nếu sitemap báo lỗi, kiểm tra URL, quyền truy cập, XML, chuyển hướng và nội dung tệp. Sửa nguyên nhân rồi gửi lại hoặc chờ Google đọc lại theo trạng thái của báo cáo.

Sitemap hỗ trợ khám phá URL, nhưng không bảo đảm mọi URL được lập chỉ mục. Liên kết nội bộ rõ ràng vẫn cần thiết để Google và người dùng khám phá cấu trúc website.

## 7. Xây dựng bộ số liệu nền trong Search Console

Sau khi thuộc tính đã được xác minh và website bắt đầu có dữ liệu, hãy ghi lại số liệu nền. Nên lưu cả dữ liệu tổng quan và dữ liệu theo nhóm trang hoặc truy vấn.

### Bốn chỉ số hiệu suất chính

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Clicks (lượt nhấp) | Số lần người dùng nhấp từ kết quả Google Search tới website | Phản ánh lượt truy cập phát sinh trực tiếp từ kết quả tìm kiếm |
| Impressions (lượt hiển thị) | Số lần URL được tính là đã hiển thị trong kết quả tìm kiếm theo quy tắc của Google | Cho biết mức độ xuất hiện trước người tìm kiếm |
| CTR | Tỷ lệ lượt nhấp trên lượt hiển thị | Cho biết mức độ thu hút lượt nhấp tương đối với số lần hiển thị |
| Average position (vị trí trung bình) | Vị trí trung bình của kết quả website theo cách tính của Search Console | Là chỉ số tổng hợp, không phải thứ hạng cố định của một từ khóa |

Công thức CTR:

`CTR = Clicks / Impressions × 100%`

Ví dụ, nếu một trang có 120 lượt nhấp và 4.000 lượt hiển thị trong khoảng thời gian được chọn:

`CTR = 120 / 4.000 × 100% = 3%`

Vị trí trung bình cần được diễn giải thận trọng. Chỉ số này tổng hợp nhiều truy vấn, URL, thiết bị và lần hiển thị; không thể xem nó là vị trí chính xác mà một người dùng cụ thể luôn nhìn thấy. Khi đánh giá một truy vấn quan trọng, hãy lọc riêng truy vấn đó và xem thêm quốc gia, thiết bị, trang cùng khoảng thời gian.

### Chọn khoảng thời gian nền

Với website đã hoạt động, có thể lưu:

- 28 ngày gần nhất để có mốc ngắn hạn.
- 3 tháng gần nhất để quan sát xu hướng dài hơn.
- Cùng kỳ năm trước nếu website đã có dữ liệu đủ dài và chủ đề có tính mùa vụ.

Với website mới, dữ liệu có thể rất ít hoặc chưa có. Hãy ghi ngày xác minh, ngày gửi sitemap, ngày URL đầu tiên được lập chỉ mục và ngày bắt đầu có lượt hiển thị. Sau đó chọn khoảng thời gian đầu tiên có dữ liệu đủ dùng làm baseline.

Khi so sánh, ưu tiên các khoảng thời gian có cùng số ngày và xem xét ngày trong tuần, mùa vụ, kỳ nghỉ hoặc sự kiện đặc biệt. Không so sánh một tuần ngắn với một tháng đầy đủ rồi kết luận hiệu suất giảm.

### Ghi số liệu tổng quan

Trong báo cáo Performance, chọn loại tìm kiếm phù hợp, thường là Web cho website nội dung thông thường. Chọn khoảng thời gian và ghi lại:

- Tổng clicks.
- Tổng impressions.
- CTR trung bình.
- Average position.
- Số URL có dữ liệu.
- Các truy vấn nổi bật.
- Các trang nhận nhiều lượt hiển thị hoặc nhấp.
- Phân bố theo thiết bị và quốc gia khi có ý nghĩa.

Không phải mọi báo cáo hoặc bộ lọc đều có dữ liệu ngay từ đầu. Ghi “chưa có dữ liệu” thay vì điền số 0 nếu không chắc báo cáo đã có dữ liệu đầy đủ và bộ lọc đang áp dụng đúng.

## 8. Phân nhóm dữ liệu để hiểu website

Số liệu tổng quan cho biết bức tranh chung, nhưng thường chưa đủ để xác định cần cải thiện trang nào. Hãy phân nhóm dữ liệu theo cấu trúc website và mục tiêu dự án.

### Theo truy vấn

Trong tab Queries, xem:

- Truy vấn tên cá nhân hoặc tên thương hiệu.
- Truy vấn về chủ đề chuyên môn.
- Truy vấn dạng câu hỏi.
- Truy vấn hướng dẫn hoặc cách thực hiện.
- Truy vấn so sánh hoặc lựa chọn.
- Truy vấn có tên địa điểm hoặc thị trường nếu website phục vụ địa phương.

Ghi các truy vấn đại diện cùng clicks, impressions, CTR và position. Không giả định danh sách hiển thị chứa toàn bộ truy vấn; một số truy vấn có thể bị ẩn vì giới hạn quyền riêng tư hoặc cách Google tổng hợp dữ liệu.

### Theo trang

Trong tab Pages, nhóm URL theo loại:

- Trang chủ.
- Trang giới thiệu.
- Trang danh mục hoặc trang chủ đề.
- Bài viết hoặc hướng dẫn.
- Trang dự án, hồ sơ hoặc portfolio.
- Trang liên hệ.

Nhóm trang giúp xác định loại nội dung nào đang được tìm thấy. Ví dụ, nếu bài viết có impressions nhưng trang giới thiệu không có, có thể người dùng đang tìm câu trả lời chuyên môn trước khi tìm hiểu tác giả.

### Theo thiết bị và quốc gia

Phân tích thiết bị để biết dữ liệu đến từ mobile, desktop hoặc tablet. Nếu phần lớn người dùng đến từ mobile, cần kiểm tra nội dung, điều hướng và trải nghiệm trên màn hình nhỏ.

Phân tích quốc gia khi website hướng tới một hoặc nhiều thị trường. Không nên kết luận website có hiệu quả quốc tế chỉ từ một vài lượt hiển thị ngoài thị trường mục tiêu. Cần xem quy mô dữ liệu, ngôn ngữ, loại truy vấn và khả năng phục vụ thực tế.

### Theo Search appearance

Nếu báo cáo có các loại hiển thị đặc biệt phù hợp, hãy ghi nhận chúng riêng. Không phải mọi website đều có dữ liệu trong mọi loại Search appearance. Việc một loại báo cáo không xuất hiện không tự chứng minh website bị lỗi.

## 9. Ghi nhận tình trạng lập chỉ mục làm baseline kỹ thuật

Hiệu suất tìm kiếm cần được đọc cùng tình trạng crawl và index. Một website có thể có nội dung tốt nhưng URL chưa được phát hiện; hoặc có nhiều URL được lập chỉ mục nhưng chỉ một phần nhỏ đáp ứng nhu cầu.

Tạo một bảng kiểm tra URL đại diện:

| URL hoặc loại trang | Trạng thái mong muốn | Kết quả cần ghi |
|---|---|---|
| Trang chủ | Có thể crawl và được lập chỉ mục | Trạng thái URL Inspection, canonical và ngày kiểm tra |
| Trang giới thiệu | Có thể crawl và được lập chỉ mục nếu nội dung công khai | Trạng thái index và URL chuẩn |
| Bài viết chính | Có thể crawl và đủ điều kiện lập chỉ mục | Trạng thái index, canonical và sitemap |
| Trang liên hệ | Tùy mục tiêu website | Trạng thái và quyết định index |
| Trang quản trị hoặc nội bộ | Không dành cho tìm kiếm công khai | Cơ chế bảo vệ phù hợp, không chỉ dựa vào robots.txt |
| URL tham số hoặc trang lọc | Theo chiến lược URL | Canonical, crawl và chính sách index |

Số URL được lập chỉ mục không nhất thiết phải bằng số URL trong sitemap. Website có thể có trang chuyển hướng, trang trùng lặp, trang bị loại theo chủ đích hoặc URL chưa đủ giá trị để lập chỉ mục.

Hãy ghi lại các nhóm trạng thái chính trong Page indexing report và kiểm tra những URL quan trọng bằng URL Inspection. Với một website cá nhân nhỏ, không cần cố gắng xử lý từng URL không quan trọng. Ưu tiên trang chủ, trang giới thiệu và các nội dung cốt lõi.

## 10. Kết hợp Search Console với Google Analytics

Search Console và Google Analytics (GA4) trả lời những câu hỏi khác nhau.

| Công cụ | Dữ liệu chính | Câu hỏi có thể trả lời |
|---|---|---|
| Search Console | Hiển thị, lượt nhấp, truy vấn, CTR, vị trí và tình trạng lập chỉ mục trong Google Search | Website xuất hiện như thế nào trong kết quả tìm kiếm? |
| Google Analytics | Phiên, người dùng, sự kiện, tương tác và chuyển đổi trên website | Người dùng làm gì sau khi truy cập website? |

Clicks trong Search Console không nhất thiết bằng organic sessions trong GA4. Hai công cụ có cách định nghĩa, ghi nhận, lọc và xử lý thời gian khác nhau. Người dùng có thể nhấp nhưng không tạo phiên được ghi nhận; một phiên cũng có thể phát sinh từ nhiều hành vi khác nhau.

Nếu dự án đã dùng GA4:

- Kiểm tra thẻ đo lường được cài đúng và chỉ gửi sự kiện theo cấu hình phù hợp.
- Kiểm tra dữ liệu realtime hoặc DebugView khi triển khai.
- Xác định landing page và nhóm kênh organic search.
- Định nghĩa sự kiện quan trọng như gửi biểu mẫu, nhấp email hoặc đăng ký.
- Thống nhất cách xử lý consent, traffic nội bộ và referral.
- Ghi ngày thay đổi cấu hình tracking.

Có thể liên kết Search Console với GA4 nếu đáp ứng điều kiện và muốn xem dữ liệu tìm kiếm trong cùng quy trình báo cáo. Việc liên kết không biến hai bộ số liệu thành một và không thay thế việc hiểu định nghĩa riêng của từng công cụ.

## 11. Mẫu bảng ghi số liệu nền

Nên lưu baseline trong một bảng tính hoặc tài liệu theo dõi riêng của dự án. Mỗi lần chụp số liệu cần ghi ngày lấy dữ liệu, khoảng thời gian và bộ lọc.

### Bảng tổng quan

| Trường | Giá trị cần ghi |
|---|---|
| Tên dự án | Tên website cá nhân |
| Domain chính | Tên miền được chọn |
| Thuộc tính GSC | Domain property hoặc URL-prefix property |
| Ngày xác minh | Ngày Search Console xác nhận quyền sở hữu |
| Ngày gửi sitemap | Ngày gửi sitemap XML |
| URL sitemap | Đường dẫn sitemap thực tế |
| Ngày ghi baseline | Ngày xuất hoặc ghi nhận số liệu |
| Khoảng thời gian | Ví dụ 28 ngày hoặc 3 tháng |
| Search type | Web, Image, Video hoặc loại phù hợp |
| Bộ lọc | Quốc gia, thiết bị, trang hoặc truy vấn nếu có |
| Clicks | Giá trị trong báo cáo |
| Impressions | Giá trị trong báo cáo |
| CTR | Giá trị trong báo cáo |
| Average position | Giá trị trong báo cáo |
| URL đã lập chỉ mục | Số lượng theo báo cáo tại thời điểm ghi |
| URL quan trọng đã kiểm tra | Danh sách URL đại diện và trạng thái |
| Ghi chú | Thay đổi website, mùa vụ, lỗi hoặc giới hạn dữ liệu |

### Bảng theo dõi truy vấn

| Truy vấn | Ý định | Clicks | Impressions | CTR | Position | Ghi chú |
|---|---|---:|---:|---:|---:|---|
| Tên cá nhân hoặc thương hiệu | Điều hướng | Theo dữ liệu | Theo dữ liệu | Theo dữ liệu | Theo dữ liệu | Kiểm tra khả năng nhận diện |
| Chủ đề chuyên môn chính | Thông tin | Theo dữ liệu | Theo dữ liệu | Theo dữ liệu | Theo dữ liệu | Đánh giá mức độ phù hợp nội dung |
| Câu hỏi hướng dẫn | Thông tin | Theo dữ liệu | Theo dữ liệu | Theo dữ liệu | Theo dữ liệu | Xem cơ hội bổ sung hướng dẫn |
| Truy vấn dự án hoặc portfolio | Điều hướng/thông tin | Theo dữ liệu | Theo dữ liệu | Theo dữ liệu | Theo dữ liệu | Kiểm tra trang đích |

Đây là cấu trúc mẫu, không phải số liệu mẫu. Hãy thay bằng dữ liệu thực tế được xuất từ thuộc tính của bạn. Nếu chưa có truy vấn, ghi “chưa có dữ liệu” và ngày kiểm tra.

### Bảng theo dõi trang

| Nhóm trang | Số URL quan trọng | Index status | Clicks | Impressions | Ghi chú |
|---|---:|---|---:|---:|---|
| Trang chủ | Ghi thực tế | Ghi thực tế | Ghi thực tế | Ghi thực tế | Kiểm tra nhận diện website |
| Giới thiệu | Ghi thực tế | Ghi thực tế | Ghi thực tế | Ghi thực tế | Kiểm tra truy vấn tên tác giả |
| Bài viết | Ghi thực tế | Ghi thực tế | Ghi thực tế | Ghi thực tế | Kiểm tra nhóm chủ đề |
| Portfolio/dự án | Ghi thực tế | Ghi thực tế | Ghi thực tế | Ghi thực tế | Kiểm tra nhu cầu xem công việc |
| Liên hệ | Ghi thực tế | Ghi thực tế | Ghi thực tế | Ghi thực tế | Theo mục tiêu chuyển đổi |

### Lưu bản xuất dữ liệu

Trong báo cáo Performance, dùng chức năng Export để lưu dữ liệu cần phân tích. Có thể lưu CSV, Google Sheets hoặc định dạng được giao diện hỗ trợ.

Đặt tên tệp có cấu trúc nhất quán, ví dụ:

`gsc-baseline-2026-12-15-last-28-days-web.csv`

Tên trên chỉ là ví dụ minh họa. Hãy dùng ngày và khoảng thời gian thực tế khi xuất.

Nếu lưu nhiều lần, nên có thư mục hoặc bảng theo dõi gồm:

- Ngày xuất.
- Khoảng thời gian dữ liệu.
- Thuộc tính.
- Search type.
- Bộ lọc.
- Tên tệp.
- Người thực hiện.
- Ghi chú về thay đổi website.

Không ghi mật khẩu, mã xác minh hoặc thông tin truy cập nhạy cảm vào bảng baseline.

## 12. Ví dụ đọc số liệu nền cho website cá nhân

Giả sử website cá nhân đã có 5 bài viết và một trang giới thiệu. Sau khi xác minh Search Console, gửi sitemap và chờ dữ liệu, người quản lý ghi được kết quả minh họa sau trong một khoảng thời gian 28 ngày:

| Chỉ số | Giá trị giả định |
|---|---:|
| Clicks | 24 |
| Impressions | 1.200 |
| CTR | 2% |
| Average position | 18,5 |
| URL quan trọng đã lập chỉ mục | 4/6 |

Đây là dữ liệu giả định để minh họa cách đọc, không phải kết quả đo từ website của bạn.

Có thể diễn giải như sau:

- Website đã có một số lượt hiển thị và lượt nhấp từ Google Search.
- CTR 2% là tỷ lệ tổng hợp của tập truy vấn và URL trong khoảng thời gian đã chọn; chưa đủ để kết luận tiêu đề nào tốt hay kém.
- Vị trí trung bình 18,5 không có nghĩa mọi truy vấn đều đứng ở vị trí 18 hoặc 19.
- Bốn trong sáu URL quan trọng được lập chỉ mục theo cách đếm của bảng theo dõi; cần kiểm tra hai URL còn lại để biết chúng chưa được crawl, bị loại do canonical, noindex hay nguyên nhân khác.
- Cần xem trang và truy vấn nào đóng góp nhiều impressions nhất để xác định nội dung có đang tiếp cận đúng nhu cầu hay không.

Một bước phân tích tiếp theo có thể là lọc truy vấn để tìm nhóm chủ đề có nhiều impressions nhưng ít clicks, sau đó xem lại ý định, tiêu đề, snippet và trang kết quả. Đồng thời kiểm tra hai URL chưa được lập chỉ mục. Không nên viết thêm nhiều bài mới trước khi hiểu liệu website đang thiếu nội dung, thiếu liên kết nội bộ hay có vấn đề kỹ thuật.

## 13. Lịch ghi nhận và so sánh baseline

Số liệu nền chỉ hữu ích nếu được lưu theo lịch nhất quán. Một lịch đơn giản cho dự án website cá nhân có thể như sau:

| Thời điểm | Công việc | Đầu ra |
|---|---|---|
| Trước khi ra mắt | Kiểm tra HTTPS, URL chuẩn, robots, sitemap và tracking | Checklist cấu hình ban đầu |
| Ngày xác minh | Xác minh thuộc tính và ghi phương thức | Thông tin thuộc tính GSC |
| Sau khi gửi sitemap | Kiểm tra trạng thái đọc sitemap | Bản ghi sitemap và số URL được phát hiện |
| Khi Google bắt đầu lập chỉ mục | Kiểm tra URL quan trọng | Bảng trạng thái index ban đầu |
| Sau 28 ngày có dữ liệu | Xuất Performance và ghi baseline đầu tiên | Bảng clicks, impressions, CTR, position và truy vấn |
| Hằng tháng | Xuất cùng bộ lọc và so sánh kỳ trước | Báo cáo biến động và ghi chú |
| Sau thay đổi lớn | Kiểm tra URL, crawl/index và dữ liệu hiệu suất | Nhật ký trước/sau triển khai |

Với website mới, không cần chờ đủ 28 ngày mới kiểm tra lỗi kỹ thuật. Có thể kiểm tra URL Inspection, sitemap và trạng thái crawl ngay khi cần. Khoảng 28 ngày chỉ là mốc thuận tiện để tạo một tập dữ liệu ban đầu có số ngày tương đối ổn định.

Khi so sánh các kỳ, hãy ghi lại:

- Thay đổi nội dung hoặc URL.
- Ngày phát hành mẫu trang.
- Thay đổi robots, canonical hoặc sitemap.
- Sự kiện truyền thông hoặc chiến dịch.
- Thời điểm website gặp lỗi hoặc gián đoạn.
- Những thay đổi trong cách đo lường.

Nhật ký này giúp giải thích các biến động thay vì chỉ nhìn thấy một đường biểu đồ tăng hoặc giảm.

## 14. Chẩn đoán vấn đề thường gặp

### Không xác minh được quyền sở hữu

Kiểm tra loại thuộc tính, phương thức xác minh, quyền DNS hoặc vị trí tệp/thẻ HTML. Với DNS, kiểm tra tên host và giá trị TXT. Với HTML, kiểm tra tệp hoặc thẻ có thể truy cập từ bên ngoài và chưa bị hệ thống tối ưu hóa loại bỏ.

### Sitemap không đọc được

Kiểm tra mã trạng thái, URL chính xác, định dạng XML, quyền truy cập, chuyển hướng và lỗi cú pháp. Nếu sitemap do plugin hoặc CMS tạo, kiểm tra cấu hình tạo sitemap và các URL được đưa vào.

### URL chưa được lập chỉ mục

Dùng URL Inspection để xác định Google đã biết URL chưa, đã crawl chưa, canonical được chọn là gì và có chỉ thị index nào không. Kiểm tra liên kết nội bộ, nội dung trùng lặp, chất lượng trang và khả năng truy cập. Chỉ yêu cầu lập chỉ mục sau khi URL đã sẵn sàng.

### Search Console chưa có clicks hoặc impressions

Với website mới, có thể chưa có người tìm kiếm nhìn thấy hoặc nhấp vào kết quả. Kiểm tra URL đã được lập chỉ mục chưa, website có truy vấn phù hợp không và khoảng thời gian báo cáo có dữ liệu chưa. Đừng nhầm trạng thái “chưa có dữ liệu” với lỗi tracking GA4; hai công cụ đo những hoạt động khác nhau.

### Số liệu Search Console khác GA4

Đối chiếu đúng khoảng thời gian, múi giờ, bộ lọc và kênh. Clicks từ Search Console không phải sessions trong GA4. Kiểm tra consent, thẻ đo lường, chuyển hướng, landing page và việc phân loại nguồn truy cập.

### Lượt hiển thị có nhưng lượt nhấp thấp

Phân tích theo truy vấn và trang. Xem tiêu đề, mô tả, mức độ phù hợp với ý định, vị trí, loại kết quả và đối thủ. CTR thấp không tự động chứng minh tiêu đề sai; vị trí thấp hoặc loại truy vấn có thể giải thích một phần khác biệt.

### Lượt nhấp giảm sau khi thay đổi website

Xác định ngày bắt đầu giảm và nhóm URL bị ảnh hưởng. Kiểm tra trạng thái HTTP, canonical, robots, noindex, chuyển hướng, sitemap, liên kết nội bộ, nội dung và dữ liệu analytics. So sánh với nhu cầu tìm kiếm và mùa vụ trước khi kết luận nguyên nhân.

## 15. Nguyên tắc bảo quản và sử dụng dữ liệu nền

Search Console là nguồn dữ liệu quan trọng nhưng không phải bản ghi đầy đủ mọi hành vi tìm kiếm. Một số truy vấn có thể không hiển thị do giới hạn quyền riêng tư; dữ liệu có thể có độ trễ; các báo cáo có cách tổng hợp riêng. Vì vậy:

- Ghi nguồn và thời điểm lấy dữ liệu.
- Giữ nguyên khoảng thời gian, Search type và bộ lọc khi so sánh.
- Không tự cộng các số liệu đã được tổng hợp theo những chiều có thể chồng lặp.
- Không diễn giải average position như thứ hạng cố định.
- Không xem URL chưa index là lỗi nếu URL không cần lập chỉ mục.
- Không thay đổi nhiều yếu tố cùng lúc nếu muốn đánh giá tác động của từng thay đổi.
- Lưu bản xuất gốc và ghi chú mọi xử lý trên dữ liệu.
- Bảo vệ quyền truy cập và chỉ chia sẻ báo cáo với người cần sử dụng.

Nếu website có nhiều ngôn ngữ hoặc thị trường, hãy ghi riêng các phân đoạn quan trọng. Không so sánh một nhóm truy vấn tiếng Việt với toàn bộ dữ liệu đa ngôn ngữ mà không nêu rõ bộ lọc.

## 16. Checklist hoàn thành thiết lập cho dự án website cá nhân

**Thiết lập quyền sở hữu**

- [ ] Đã xác định URL chuẩn của website.
- [ ] Đã chọn Domain property hoặc URL-prefix property phù hợp.
- [ ] Đã xác minh quyền sở hữu thành công.
- [ ] Đã ghi ngày xác minh và phương thức xác minh.
- [ ] Đã kiểm tra quyền truy cập của người quản lý.

**Kiểm tra kỹ thuật**

- [ ] Website truy cập được qua HTTPS.
- [ ] Phiên bản URL chính và chuyển hướng nhất quán.
- [ ] Trang quan trọng không bị chặn crawl ngoài ý muốn.
- [ ] Canonical và chỉ thị index phù hợp.
- [ ] URL Inspection đã được kiểm tra cho các trang đại diện.
- [ ] Sitemap XML hợp lệ và được gửi trong Search Console.

**Ghi số liệu nền**

- [ ] Đã ghi ngày lấy dữ liệu và khoảng thời gian.
- [ ] Đã ghi clicks, impressions, CTR và average position.
- [ ] Đã lưu truy vấn đại diện và trang có dữ liệu.
- [ ] Đã phân nhóm theo trang, thiết bị hoặc quốc gia khi cần.
- [ ] Đã ghi trạng thái lập chỉ mục của URL quan trọng.
- [ ] Đã xuất dữ liệu và lưu tên tệp nhất quán.
- [ ] Đã ghi các thay đổi website có thể ảnh hưởng dữ liệu.

**Theo dõi định kỳ**

- [ ] Có lịch kiểm tra hằng tháng.
- [ ] Có nhật ký thay đổi và người chịu trách nhiệm.
- [ ] Có quy trình kiểm tra khi traffic hoặc index biến động.
- [ ] Đã phân biệt dữ liệu Search Console với GA4.
- [ ] Báo cáo nêu rõ giới hạn và giả thuyết, không biến giả thuyết thành kết luận.

Thiết lập Search Console và lưu số liệu nền là bước tạo khả năng quan sát cho dự án website cá nhân. Khi quyền sở hữu được xác minh, URL chuẩn và sitemap được kiểm tra, trạng thái lập chỉ mục được ghi nhận và dữ liệu hiệu suất được lưu theo một khoảng thời gian rõ ràng, người làm SEO có cơ sở để đánh giá các thay đổi về sau. Baseline không phải mục tiêu thứ hạng; đó là mốc tham chiếu có nguồn gốc và điều kiện đo cụ thể, giúp dự án học từ dữ liệu và cải thiện theo từng bước.
