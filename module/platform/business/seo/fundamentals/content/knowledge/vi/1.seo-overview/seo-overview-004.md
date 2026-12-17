# Phân biệt khả năng được khám phá, được lập chỉ mục và được hiển thị

Một trang web có thể được công cụ tìm kiếm biết đến nhưng chưa được thu thập dữ liệu; đã được thu thập dữ liệu nhưng chưa được đưa vào chỉ mục; hoặc đã nằm trong chỉ mục nhưng hiếm khi xuất hiện trước người tìm kiếm. Đây là ba trạng thái khác nhau và cần được kiểm tra bằng những tín hiệu khác nhau.

Trong SEO, cần phân biệt ba câu hỏi:

1. **Được khám phá (discovered):** Công cụ tìm kiếm đã biết URL này tồn tại chưa?
2. **Được lập chỉ mục (indexed):** Công cụ tìm kiếm đã xử lý nội dung và chọn URL này để lưu trong chỉ mục chưa?
3. **Được hiển thị (served):** Khi có một truy vấn phù hợp, công cụ tìm kiếm có chọn trang này để đưa vào trang kết quả hay không?

Giữa khám phá và lập chỉ mục còn có bước **thu thập dữ liệu (crawling)**: trình thu thập truy cập URL để lấy nội dung. Vì vậy, một URL được khám phá chưa chắc đã được crawl, và một URL đã được crawl chưa chắc được lập chỉ mục.

~~~mermaid
flowchart TD
    A["URL được khám phá<br/>Search engine biết URL tồn tại"] --> B["Thu thập dữ liệu<br/>Crawler truy cập URL"]
    B --> C["Xử lý và đánh giá<br/>Nội dung, canonical, khả năng lập chỉ mục"]
    C --> D{"Được chọn vào chỉ mục?"}
    D -- "Chưa" --> E["Chưa được lập chỉ mục"]
    D -- "Rồi" --> F["URL/canonical nằm trong chỉ mục"]
    F --> G["Xử lý truy vấn và xếp hạng"]
    G --> H["Có thể được hiển thị trong kết quả"]
~~~

Sơ đồ mô tả quy trình khái quát. Công cụ tìm kiếm có thể xử lý lại URL theo thời gian; việc gửi URL hoặc sitemap không bảo đảm URL sẽ đi hết các bước.

## 1. Khả năng được khám phá: công cụ tìm kiếm có biết URL tồn tại?

Khám phá là bước công cụ tìm kiếm nhận biết một URL. Ở giai đoạn này, công cụ có thể chỉ biết địa chỉ trang; điều đó chưa chứng minh rằng crawler đã truy cập hoặc hiểu nội dung trang.

Các nguồn phổ biến giúp khám phá URL gồm:

- **Liên kết nội bộ:** liên kết từ trang chủ, danh mục, bài viết liên quan hoặc các trang khác trên cùng website. Liên kết HTML có thuộc tính **href** giúp crawler tìm đường đến URL.
- **Sitemap XML:** liệt kê những URL mà website muốn công cụ tìm kiếm biết đến. Sitemap đặc biệt hữu ích với website lớn, website mới hoặc những trang có ít liên kết nội bộ.
- **Liên kết từ website khác:** một trang bên ngoài trỏ đến URL có thể giúp công cụ tìm kiếm phát hiện trang.
- **Chuyển hướng và URL đã biết:** crawler có thể phát hiện URL đích thông qua các URL hoặc tín hiệu đã thu thập trước đó.

### Những điều cần kiểm tra

- Trang quan trọng có ít nhất một đường dẫn nội bộ hợp lý từ trang khác hay không.
- Liên kết có trỏ đến đúng URL chuẩn, tránh dẫn qua nhiều lớp chuyển hướng hoặc đến URL lỗi.
- URL cần được khám phá có nằm trong sitemap phù hợp hay không.
- Sitemap có trả về thành công, khai báo đúng định dạng và chỉ chứa URL mà website muốn công cụ tìm kiếm xử lý hay không.
- Trang có bị cô lập, không có liên kết nội bộ trỏ đến (orphan page) hay không.

Một URL có trong sitemap vẫn có thể ít được crawler ưu tiên nếu cấu trúc website khó truy cập hoặc URL không có giá trị rõ ràng. Sitemap là tín hiệu hỗ trợ khám phá, không phải lệnh bắt buộc lập chỉ mục.

### Khám phá khác với khả năng thu thập dữ liệu

Sau khi biết URL, crawler cần truy cập được trang. Khả năng crawl có thể bị ảnh hưởng bởi:

- Quy tắc trong **robots.txt**.
- Trang yêu cầu đăng nhập hoặc xác thực mà crawler không có.
- Lỗi máy chủ, lỗi DNS, thời gian phản hồi quá lâu hoặc giới hạn truy cập.
- Chuỗi chuyển hướng dài, vòng lặp chuyển hướng hoặc URL đích không hoạt động.
- Nội dung quan trọng chỉ xuất hiện sau thao tác mà crawler không thực hiện được.
- Website tạo quá nhiều URL trùng lặp hoặc URL tham số khiến việc thu thập dữ liệu kém hiệu quả.

**Lưu ý về robots.txt:** quy tắc chặn crawl ngăn crawler lấy nội dung trang, nhưng không phải lúc nào cũng ngăn URL xuất hiện trong chỉ mục. Nếu URL được nhắc đến ở nơi khác, công cụ tìm kiếm vẫn có thể biết URL và đôi khi hiển thị một kết quả rất hạn chế. Vì crawler không truy cập được trang, nó cũng không thể đọc chỉ thị **noindex** đặt trong HTML của trang đó.

## 2. Được lập chỉ mục: nội dung có được đưa vào chỉ mục tìm kiếm?

Sau khi crawl, công cụ tìm kiếm xử lý nội dung, phân tích các tín hiệu kỹ thuật và nội dung, rồi quyết định có đưa URL vào chỉ mục hay không. Chỉ mục là tập dữ liệu mà công cụ tìm kiếm sử dụng để tìm ứng viên cho một truy vấn.

Được crawl không đồng nghĩa được lập chỉ mục. Một phản hồi HTTP thành công (chẳng hạn mã **200**) cũng không bảo đảm trang sẽ được lập chỉ mục.

### Những yếu tố ảnh hưởng đến lập chỉ mục

**Khả năng truy cập và phản hồi của trang**

- Trang phải trả về nội dung có thể xử lý được.
- Trang lỗi **404**, **410**, lỗi máy chủ **5xx** hoặc chuyển hướng không hợp lệ thường không thể được lập chỉ mục như một trang nội dung bình thường.
- Nội dung chính cần có thể được crawler truy cập và kết xuất. Nếu nội dung quan trọng phụ thuộc JavaScript, cần kiểm tra phiên bản HTML sau khi kết xuất.

**Chỉ thị lập chỉ mục**

- **noindex** trong thẻ meta robots hoặc trong HTTP header **X-Robots-Tag** yêu cầu công cụ tìm kiếm không lập chỉ mục trang.
- Crawler phải truy cập được trang để đọc chỉ thị **noindex**. Nếu **robots.txt** chặn trang, crawler có thể không nhìn thấy chỉ thị này.
- Chỉ thị **nofollow** liên quan đến việc xử lý liên kết, không thay thế cho **noindex**.

Ví dụ về chỉ thị không lập chỉ mục:

~~~html
<meta name="robots" content="noindex, follow">
~~~

Chỉ sử dụng **noindex** khi chủ đích là loại trang khỏi kết quả tìm kiếm. Đặt nhầm chỉ thị này trên trang danh mục, trang sản phẩm hoặc bài viết quan trọng có thể làm mất khả năng xuất hiện của những trang đó.

**Nội dung và giá trị riêng của trang**

- Nội dung có đáp ứng đúng nhu cầu tìm kiếm và mục đích của trang hay không.
- Trang có nội dung trùng lặp, quá ít thông tin, nội dung gần như giống trang khác hoặc chỉ tạo ra giá trị rất thấp hay không.
- Nội dung chính có rõ ràng, nhất quán và đủ thông tin để phân biệt trang này với những URL khác hay không.
- Các trang lọc, sắp xếp và URL có tham số có tạo ra nhiều biến thể không cần thiết hay không.

Công cụ tìm kiếm có thể chọn không lập chỉ mục một trang dù trang đó truy cập được. Việc thêm nhiều đoạn văn chỉ để tăng độ dài không giải quyết được vấn đề nếu nội dung vẫn không phục vụ ý định tìm kiếm.

**Canonical và nội dung trùng lặp**

Thẻ **rel="canonical"** gợi ý URL đại diện cho một nhóm trang trùng lặp hoặc tương tự. Ví dụ, nhiều URL lọc sản phẩm có thể cùng chỉ về URL danh mục chuẩn.

~~~html
<link rel="canonical" href="https://example.com/giay-chay-bo">
~~~

Canonical là tín hiệu để công cụ tìm kiếm cân nhắc, không phải mệnh lệnh tuyệt đối. Công cụ tìm kiếm có thể chọn canonical khác nếu các tín hiệu khác cho thấy URL khác phù hợp hơn. Vì vậy, cần bảo đảm:

- Canonical trỏ đến URL đúng và có thể truy cập.
- Liên kết nội bộ, sitemap và chuyển hướng nhất quán với URL chuẩn.
- Trang không tự khai báo canonical mâu thuẫn với cấu trúc website.
- Những phiên bản theo ngôn ngữ hoặc thị trường được tổ chức rõ ràng, tránh khai báo nhầm canonical giữa các trang có nội dung và đối tượng khác nhau.

### Các trạng thái thường gặp trong Google Search Console

Trong báo cáo lập chỉ mục trang hoặc công cụ Kiểm tra URL, một số trạng thái giúp xác định URL đang ở bước nào:

| Trạng thái | Ý nghĩa thực tế | Hướng kiểm tra |
|---|---|---|
| URL chưa được Google biết đến | Chưa có đủ tín hiệu cho thấy Google đã phát hiện URL | Liên kết nội bộ, sitemap, liên kết bên ngoài và URL được khai báo |
| Discovered – currently not indexed | Google đã phát hiện URL nhưng chưa crawl tại thời điểm báo cáo | Cấu trúc liên kết, số lượng URL, khả năng phản hồi của máy chủ và mức ưu tiên của trang |
| Crawled – currently not indexed | Google đã crawl nhưng hiện chưa chọn URL vào chỉ mục | Nội dung trùng lặp, giá trị riêng, canonical, chỉ thị robots và khả năng kết xuất |
| URL is on Google | URL được kiểm tra đang có trong chỉ mục của Google | Kiểm tra canonical được chọn và hiệu suất theo truy vấn |
| Alternate page with proper canonical tag | URL được xem là phiên bản thay thế và canonical được khai báo phù hợp | Xác nhận URL canonical mong muốn mới là trang cần xuất hiện |

Tên trạng thái trong giao diện có thể thay đổi theo ngôn ngữ hoặc phiên bản báo cáo. Hãy đọc chi tiết trạng thái và URL canonical được Google chọn trước khi kết luận.

## 3. Được hiển thị: trang có xuất hiện cho một truy vấn cụ thể?

Khi người dùng tìm kiếm, công cụ tìm kiếm xử lý truy vấn và chọn những kết quả phù hợp từ chỉ mục. Một trang đã được lập chỉ mục có thể được hiển thị nếu công cụ tìm kiếm đánh giá trang phù hợp với truy vấn và có khả năng cạnh tranh trong bối cảnh tìm kiếm đó.

Việc hiển thị phụ thuộc vào nhiều yếu tố, chẳng hạn:

- **Ý định và mức độ liên quan:** nội dung có trả lời đúng điều người tìm kiếm muốn biết, so sánh hoặc mua hay không.
- **Chất lượng và mức độ hữu ích:** thông tin có chính xác, rõ ràng, đầy đủ và đáng tin cậy hay không.
- **Mức độ cạnh tranh:** những trang khác có nội dung và tín hiệu phù hợp hơn hay không.
- **Liên kết và uy tín:** cấu trúc liên kết nội bộ và các liên kết bên ngoài có hỗ trợ việc khám phá, hiểu chủ đề và đánh giá trang hay không.
- **Thị trường và ngữ cảnh:** ngôn ngữ, quốc gia, vị trí, thiết bị, thời điểm và loại truy vấn có thể làm thay đổi tập kết quả.
- **Hình thức kết quả:** trang có thể cạnh tranh trong kết quả web, hình ảnh, video, tin tức, kết quả địa phương hoặc các dạng hiển thị khác.

Do đó, một URL có thể được lập chỉ mục nhưng không xuất hiện cho truy vấn mục tiêu. Trang có thể xếp hạng rất thấp, nội dung chưa khớp ý định, truy vấn có ít nhu cầu hoặc kết quả tìm kiếm đang ưu tiên một loại nội dung khác.

Dữ liệu có cấu trúc cũng cần được hiểu đúng: khai báo hợp lệ có thể giúp trang đủ điều kiện cho một dạng kết quả nâng cao, nhưng không bảo đảm công cụ tìm kiếm sẽ hiển thị dạng đó.

### Lập chỉ mục không đồng nghĩa có lượt hiển thị

Hãy phân biệt các trường hợp sau:

- **Đã lập chỉ mục, có impressions:** trang đã xuất hiện trong kết quả được ghi nhận, nhưng chưa chắc người dùng nhấp vào.
- **Đã lập chỉ mục, không có impressions:** có thể chưa có nhu cầu tìm kiếm, trang xếp hạng quá thấp, truy vấn mục tiêu không phù hợp hoặc dữ liệu đang được xem sai phạm vi.
- **Có impressions, ít clicks:** cần xem tỷ lệ nhấp (CTR), vị trí trung bình, tiêu đề, mô tả và bố cục trang kết quả.
- **Có clicks:** người dùng đã nhấp từ kết quả được ghi nhận; điều này vẫn chưa chứng minh trang đáp ứng tốt nhu cầu sau khi truy cập.

Một trang cũng có thể hiển thị cho truy vấn dài hoặc truy vấn ít cạnh tranh, nhưng không xuất hiện nổi bật cho từ khóa chính. Vì vậy, không nên đánh giá khả năng hiển thị chỉ bằng cách tìm một từ khóa trên trình duyệt cá nhân.

## 4. Ví dụ: theo dõi một trang danh mục từ lúc được tìm thấy đến lúc có lượt truy cập

Giả sử website bán giày có trang:

**https://example.com/giay-chay-trail**

Trang được tạo để phục vụ nhu cầu tìm giày chạy địa hình. Có thể đánh giá theo từng bước:

| Bước | Tình huống | Kết luận |
|---|---|---|
| Khám phá | Trang được thêm vào sitemap và có liên kết từ danh mục giày | Công cụ tìm kiếm có đường dẫn để phát hiện URL |
| Crawl | Crawler truy cập URL và nhận phản hồi **200** | Trang đã được thu thập dữ liệu |
| Lập chỉ mục | Nội dung riêng, có thể truy cập; canonical hợp lý; không có **noindex**; công cụ tìm kiếm chọn URL làm canonical | Trang được đưa vào chỉ mục |
| Hiển thị | Trang xuất hiện cho truy vấn phù hợp như “giày chạy trail cho người mới” | Trang có khả năng tiếp cận người tìm kiếm |
| Truy cập | Người tìm kiếm thấy kết quả phù hợp và nhấp vào | Phát sinh lượt nhấp từ tìm kiếm tự nhiên |

Nếu trang dừng ở bước khám phá, hãy kiểm tra khả năng crawl. Nếu đã crawl nhưng chưa lập chỉ mục, hãy kiểm tra nội dung, canonical và chỉ thị kỹ thuật. Nếu đã lập chỉ mục nhưng không có impressions, hãy kiểm tra nhu cầu tìm kiếm, mức độ liên quan, thị trường và khả năng cạnh tranh.

Giả sử trang đã được lập chỉ mục nhưng nội dung chỉ liệt kê sản phẩm, trong khi người tìm kiếm muốn biết cách chọn giày trail cho người mới. Trang có thể khó cạnh tranh cho truy vấn mang tính tư vấn. Khi đó, cần bổ sung nội dung giải quyết đúng ý định như địa hình sử dụng, độ bám, độ vừa chân, cách chọn kích cỡ và cách phân biệt các dòng sản phẩm. Việc cải thiện nội dung có thể tăng mức độ liên quan, nhưng kết quả hiển thị vẫn phụ thuộc vào đánh giá của công cụ tìm kiếm và đối thủ trong thị trường đó.

## 5. Cách chẩn đoán khi trang không có lượt hiển thị hoặc lưu lượng giảm

Bắt đầu bằng cách xác định vấn đề nằm ở lớp khám phá, crawl, lập chỉ mục hay hiển thị. Không nên thay đổi tiêu đề hoặc viết lại nội dung trước khi biết trang có thực sự nằm trong chỉ mục hay không.

| Dấu hiệu | Lớp cần kiểm tra trước | Việc nên làm |
|---|---|---|
| URL không được tìm thấy trong công cụ kiểm tra URL | Khám phá | Kiểm tra liên kết nội bộ, sitemap, URL chính xác và các nguồn liên kết |
| URL đã được phát hiện nhưng chưa crawl | Crawl | Kiểm tra robots.txt, phản hồi máy chủ, khả năng truy cập và cấu trúc URL |
| URL đã crawl nhưng chưa lập chỉ mục | Lập chỉ mục | Kiểm tra **noindex**, canonical, nội dung trùng lặp, chất lượng và khả năng kết xuất |
| URL đã lập chỉ mục nhưng không có impressions | Hiển thị | Kiểm tra truy vấn, nhu cầu tìm kiếm, quốc gia, thiết bị, ý định và vị trí |
| Impressions ổn định nhưng clicks giảm | Hiệu quả hiển thị | Phân tích CTR, tiêu đề, mô tả, vị trí và thay đổi bố cục trang kết quả |
| Impressions và clicks cùng giảm | Có thể ở nhiều lớp | Kiểm tra lập chỉ mục, thứ hạng, nhu cầu theo mùa, đối thủ, thay đổi kỹ thuật và thị trường |

### Quy trình kiểm tra thực tế

**Bước 1: Chọn đúng phạm vi**

Xác định URL, nhóm trang, truy vấn, quốc gia, ngôn ngữ và khoảng thời gian cần phân tích. So sánh các giai đoạn tương đương, chẳng hạn cùng số ngày trong tuần hoặc cùng mùa của năm trước nếu ngành có tính mùa vụ.

**Bước 2: Kiểm tra URL và khả năng crawl**

- Mở URL và kiểm tra mã phản hồi HTTP, chuỗi chuyển hướng và URL đích cuối cùng.
- Kiểm tra **robots.txt**, meta robots và HTTP header **X-Robots-Tag**.
- Kiểm tra canonical trong HTML và canonical mà công cụ tìm kiếm lựa chọn.
- Kiểm tra nội dung chính có xuất hiện trong HTML hoặc sau khi kết xuất JavaScript hay không.
- Kiểm tra trang có cần đăng nhập, cookie hoặc thao tác đặc biệt để xem nội dung hay không.

**Bước 3: Kiểm tra trạng thái lập chỉ mục**

Trong Google Search Console, dùng Kiểm tra URL để xem trạng thái hiện tại, lần crawl gần nhất nếu có, khả năng lập chỉ mục và canonical do Google chọn. Đối chiếu với báo cáo lập chỉ mục trang để tìm mẫu lỗi chung của cả nhóm URL.

Nếu một nhóm trang cùng gặp lỗi, hãy tìm nguyên nhân ở mẫu trang, hệ thống tạo URL, cấu hình robots hoặc máy chủ. Nếu chỉ một URL gặp vấn đề, kiểm tra nội dung và tín hiệu riêng của URL đó.

**Bước 4: Kiểm tra hiệu suất hiển thị**

Trong báo cáo Hiệu suất của Google Search Console, phân đoạn theo:

- Trang và truy vấn.
- Quốc gia hoặc thị trường.
- Thiết bị.
- Loại tìm kiếm và dạng hiển thị nếu có dữ liệu.

Theo dõi impressions, clicks, CTR và vị trí trung bình cùng nhau. Một chỉ số tổng hợp có thể che khuất vấn đề ở một nhóm truy vấn hoặc thị trường cụ thể.

**Bước 5: Xác định nguyên nhân giảm lưu lượng**

- Nếu impressions giảm và vị trí xấu đi, kiểm tra thay đổi thứ hạng, nội dung đối thủ, liên kết, tính phù hợp với ý định và các vấn đề kỹ thuật.
- Nếu impressions giảm nhưng vị trí tương đối ổn định, kiểm tra nhu cầu tìm kiếm, mùa vụ, xu hướng thị trường và thay đổi cách người dùng diễn đạt truy vấn.
- Nếu impressions ổn định nhưng CTR giảm, kiểm tra tiêu đề, mô tả, mức độ phù hợp của đoạn trích và những thành phần mới trên trang kết quả.
- Nếu chỉ một quốc gia hoặc thiết bị giảm, kiểm tra phiên bản ngôn ngữ, cấu hình thị trường, trải nghiệm trên thiết bị và mức độ cạnh tranh tại phân khúc đó.
- Nếu nhiều URL cùng giảm đột ngột, kiểm tra triển khai website gần đây, thay đổi mẫu trang, robots, canonical, chuyển hướng, máy chủ và các báo cáo sự cố trong Search Console.

Sau khi sửa nguyên nhân, kiểm tra lại URL và theo dõi dữ liệu trong khoảng thời gian đủ dài. Có thể yêu cầu lập chỉ mục lại cho một số URL quan trọng đã sửa, nhưng thao tác này không bảo đảm lập chỉ mục hoặc thứ hạng và không thay thế việc xử lý nguyên nhân gốc.

## 6. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Có URL trong sitemap nghĩa là URL đã được lập chỉ mục | Sitemap hỗ trợ khám phá; công cụ tìm kiếm vẫn quyết định crawl và lập chỉ mục |
| Googlebot đã crawl nghĩa là trang đã được lập chỉ mục | Crawl chỉ xác nhận crawler đã truy cập; URL vẫn có thể bị loại khỏi chỉ mục |
| Trang trả về **200** chắc chắn xuất hiện trên Google | **200** là phản hồi thành công, không phải bảo đảm về lập chỉ mục hoặc hiển thị |
| Chặn URL trong robots.txt tương đương **noindex** | robots.txt kiểm soát crawl; **noindex** là chỉ thị lập chỉ mục mà crawler cần đọc được |
| Khai báo canonical buộc Google chọn URL đó | Canonical là tín hiệu; công cụ tìm kiếm có thể chọn URL khác |
| URL đã lập chỉ mục sẽ xếp hạng cho từ khóa mong muốn | Hiển thị còn phụ thuộc truy vấn, ý định, chất lượng, cạnh tranh và ngữ cảnh |
| Không tìm thấy trang khi tự tìm kiếm nghĩa là trang chưa được lập chỉ mục | Kết quả có thể khác theo truy vấn, vị trí, ngôn ngữ và thời điểm; cần kiểm tra bằng công cụ chuyên dụng |

## 7. Checklist trước khi kết luận một trang có vấn đề SEO

- [ ] URL có thể được phát hiện qua liên kết nội bộ hoặc sitemap phù hợp.
- [ ] URL trả về phản hồi mong muốn và không có chuỗi chuyển hướng bất thường.
- [ ] Crawler được phép truy cập trang.
- [ ] Trang không vô tình có **noindex** trong HTML hoặc HTTP header.
- [ ] Nội dung chính có thể được đọc và kết xuất.
- [ ] Canonical trỏ đến URL phù hợp và nhất quán với liên kết nội bộ, sitemap.
- [ ] Nội dung có giá trị riêng và đáp ứng ý định tìm kiếm của nhóm truy vấn mục tiêu.
- [ ] Trạng thái lập chỉ mục đã được xác minh trong Search Console.
- [ ] Hiệu suất đã được phân tích theo trang, truy vấn, thị trường và thiết bị.
- [ ] Khi lưu lượng giảm, đã đối chiếu impressions, clicks, CTR, vị trí và nhu cầu tìm kiếm.

## Kết luận

Khám phá, lập chỉ mục và hiển thị là ba lớp liên tiếp nhưng độc lập trong quá trình một trang tiếp cận người tìm kiếm. Khám phá trả lời câu hỏi công cụ tìm kiếm có biết URL; lập chỉ mục cho biết URL có được chọn để lưu trữ và truy xuất; hiển thị phản ánh việc trang có được chọn cho một truy vấn cụ thể hay không.

Khi chẩn đoán SEO, hãy xác định đúng lớp đang gặp vấn đề rồi mới chọn cách xử lý. Tăng liên kết nội bộ và cải thiện sitemap có thể hỗ trợ khám phá; sửa khả năng crawl, canonical, chỉ thị robots và chất lượng nội dung có thể hỗ trợ lập chỉ mục; nghiên cứu ý định tìm kiếm, nâng chất lượng nội dung, xây dựng liên kết phù hợp và tối ưu theo thị trường có thể cải thiện khả năng hiển thị. Đo lường bằng dữ liệu Search Console giúp xác định thay đổi nào đang tác động đến impressions, clicks và lưu lượng tìm kiếm tự nhiên.
