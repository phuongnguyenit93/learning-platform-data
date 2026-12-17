# Phân tích độ sâu nhấp chuột và khả năng tiếp cận trang quan trọng

Một trang có nội dung tốt vẫn có thể khó được người dùng tìm thấy nếu phải đi qua quá nhiều bước điều hướng hoặc không có liên kết nội bộ dẫn đến. Trang đó cũng có thể khó được công cụ tìm kiếm khám phá nếu cấu trúc liên kết không cung cấp đường đi rõ ràng. Vì vậy, khi kiểm tra kiến trúc website, cần đo độ sâu nhấp chuột và đánh giá khả năng tiếp cận của những trang có giá trị cao.

Độ sâu nhấp chuột (click depth) cho biết cần bao nhiêu lần nhấp theo liên kết để đi từ một điểm bắt đầu đến một trang. Khả năng tiếp cận phản ánh việc người dùng và crawler có thể tìm thấy, truy cập và tiếp tục đi đến trang đó hay không. Hai khái niệm có liên quan nhưng không đồng nhất: một URL có thể nằm trong sitemap và được crawler biết đến, nhưng người dùng không có đường dẫn nội bộ thuận tiện để tìm thấy; ngược lại, một trang có liên kết trên giao diện nhưng liên kết không thể được xử lý đúng có thể gây trở ngại cho crawler.

Bài học này thuộc chương **Kiến trúc website** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn cách xác định trang quan trọng, đo click depth, tìm trang sâu hoặc mồ côi, đánh giá đường đi của người dùng và crawler, rồi ưu tiên cải thiện cấu trúc liên kết dựa trên giá trị kinh doanh và bằng chứng.

## 1. Hiểu độ sâu nhấp chuột

Độ sâu nhấp chuột là số lần đi theo liên kết cần thiết để đến một URL từ một điểm bắt đầu đã xác định. Trong phân tích website, điểm bắt đầu thường là trang chủ hoặc một tập URL gốc được chọn trước.

Ví dụ:

~~~text
Trang chủ (depth 0)
   |
   | 1 lần nhấp
   v
Danh mục (depth 1)
   |
   | 1 lần nhấp
   v
Danh mục con (depth 2)
   |
   | 1 lần nhấp
   v
Trang sản phẩm (depth 3)
~~~

Trong ví dụ này, trang chủ có độ sâu 0 vì là điểm bắt đầu; danh mục có độ sâu 1; trang sản phẩm có độ sâu 3. Một số công cụ hiển thị trang bắt đầu là cấp 1 thay vì 0. Vì vậy, khi so sánh báo cáo, cần kiểm tra quy ước đếm của công cụ.

### Độ sâu ngắn nhất

Một trang có thể được truy cập qua nhiều đường dẫn. Click depth thường được tính theo đường đi ngắn nhất từ điểm bắt đầu trong mạng liên kết đã thu thập.

Ví dụ, một trang sản phẩm có thể được mở từ:

- Trang chủ → Danh mục → Sản phẩm: 2 lần nhấp.
- Trang chủ → Trang khuyến mại → Sản phẩm: 2 lần nhấp.
- Trang chủ → Bài hướng dẫn → Sản phẩm: 2 lần nhấp.
- Trang chủ → Danh mục → Danh mục con → Bộ sưu tập → Sản phẩm: 4 lần nhấp.

Nếu tất cả liên kết được phát hiện và có thể đi theo, độ sâu ngắn nhất là 2. Không nên chỉ nhìn đường dẫn URL để suy ra số lần nhấp; URL có nhiều thư mục không nhất thiết có độ sâu nhấp chuột tương ứng.

### Độ sâu khác với số cấp URL

Ba khái niệm thường bị nhầm lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Độ sâu nhấp chuột | Số liên kết cần đi theo từ điểm bắt đầu | Trang chủ → Danh mục → Sản phẩm = 2 lần nhấp |
| Độ sâu đường dẫn URL | Số đoạn thư mục thể hiện trong URL | `/san-pham/may-tinh/abc/` có nhiều đoạn đường dẫn |
| Cấp phân cấp nội dung | Vị trí logic của trang trong danh mục hoặc taxonomy | Sản phẩm thuộc danh mục máy tính |

Một URL ngắn có thể nằm sâu trong website nếu không có liên kết nội bộ dễ tìm. Một URL có nhiều đoạn thư mục vẫn có thể được truy cập chỉ bằng một lần nhấp từ trang danh mục hoặc menu.

### Độ sâu phụ thuộc vào điểm bắt đầu

Kết quả đo chỉ có ý nghĩa khi biết điểm bắt đầu. Nếu crawl từ trang chủ, độ sâu cho biết khả năng đi từ trang chủ đến các trang khác. Nếu crawl từ trang danh mục, độ sâu phản ánh khả năng tiếp cận trong riêng khu vực đó.

Với website có nhiều khu vực độc lập, có thể cần thêm các điểm bắt đầu như:

- Trang chủ.
- Trang danh mục chính.
- Trang sản phẩm hoặc giải pháp chủ lực.
- Trang chủ đề hoặc trung tâm tài nguyên.
- Trang phiên bản ngôn ngữ hoặc thị trường.

Khi báo cáo, hãy ghi rõ seed URL và cách tính để người khác có thể lặp lại phép đo.

## 2. Vì sao khả năng tiếp cận trang quan trọng cần được kiểm tra?

Khả năng tiếp cận có ảnh hưởng đến trải nghiệm điều hướng và khả năng khám phá nội dung. Nếu trang quan trọng khó tìm, người dùng có thể bỏ cuộc hoặc quay lại kết quả tìm kiếm. Nếu crawler không phát hiện được đường liên kết phù hợp, việc khám phá URL có thể chậm hoặc phụ thuộc vào nguồn phát hiện khác.

### Tác động đến người dùng

Độ sâu quá lớn hoặc đường đi thiếu rõ ràng có thể khiến người dùng:

- Khó tìm sản phẩm, dịch vụ hoặc thông tin họ cần.
- Phải quay lại menu hoặc trang kết quả nhiều lần.
- Không biết trang hiện tại thuộc danh mục nào.
- Bỏ lỡ nội dung hỗ trợ quyết định mua.
- Không tìm thấy trang giá, liên hệ, đặt lịch hoặc chính sách.
- Rời website trước khi hoàn thành hành động.

Độ sâu thấp không tự động tạo trải nghiệm tốt. Nếu menu quá nhiều mục, nhãn khó hiểu hoặc các liên kết dẫn đến trang không liên quan, người dùng vẫn có thể mất phương hướng.

### Tác động đến khả năng khám phá của crawler

Crawler thường phát hiện URL bằng cách đi theo các liên kết mà nó có thể xử lý, cùng với các nguồn phát hiện khác như sitemap và URL đã biết. Cấu trúc liên kết nội bộ rõ ràng có thể giúp crawler tìm được trang và hiểu quan hệ giữa các khu vực nội dung.

Cần phân biệt:

- **Khám phá URL:** crawler biết đến URL.
- **Thu thập dữ liệu:** crawler truy cập URL để lấy nội dung.
- **Lập chỉ mục:** công cụ tìm kiếm quyết định có đưa nội dung vào chỉ mục hay không.
- **Xếp hạng:** hệ thống đánh giá và chọn kết quả cho truy vấn.

Giảm click depth có thể hỗ trợ khả năng khám phá và điều hướng, nhưng không đảm bảo URL được thu thập dữ liệu ngay, được lập chỉ mục hoặc tăng thứ hạng. Chất lượng nội dung, trạng thái HTTP, robots, canonical, khả năng render, nhu cầu tìm kiếm và nhiều yếu tố khác vẫn có vai trò riêng.

### Trang quan trọng nhưng khó tiếp cận gây lãng phí cơ hội

Ví dụ, trang giá của một dịch vụ có thể là nơi người dùng sẵn sàng yêu cầu báo giá. Nếu trang chỉ có thể tìm thấy sau nhiều lớp menu hoặc không có liên kết từ trang giải pháp, người dùng đang cân nhắc có thể không tìm được thông tin cần thiết.

Tương tự, một trang sản phẩm bán chạy nằm sâu trong cấu trúc danh mục nhưng không có liên kết từ trang chủ đề hoặc sản phẩm liên quan có thể ít được khám phá hơn mức doanh nghiệp mong muốn.

## 3. Xác định trang nào thực sự quan trọng

Không nên cố gắng đưa tất cả URL về cùng một độ sâu. Trang quan trọng cần được xác định dựa trên mục tiêu kinh doanh, nhu cầu tìm kiếm, vai trò trong hành trình và giá trị với người dùng.

### Nhóm trang thường có mức quan trọng cao

| Nhóm trang | Vì sao có thể quan trọng | Ví dụ |
|---|---|---|
| Trang sản phẩm chủ lực | Trực tiếp hỗ trợ doanh thu | Sản phẩm bán chạy hoặc có biên lợi nhuận tốt |
| Trang dịch vụ/giải pháp | Giải thích năng lực doanh nghiệp và tạo lead | Giải pháp cho ngành hoặc phân khúc ưu tiên |
| Trang danh mục chính | Là điểm khám phá sản phẩm và nhóm nhu cầu | Danh mục thiết bị, dịch vụ hoặc phần mềm |
| Trang giá/báo giá | Hỗ trợ người dùng gần quyết định | Bảng giá, yêu cầu báo giá |
| Trang chuyển đổi | Cho phép hoàn thành hành động | Đặt lịch, đăng ký, liên hệ, thanh toán |
| Trang chủ đề trọng tâm | Tổ chức nội dung và dẫn đến các trang chuyên sâu | Trang hướng dẫn tổng quan |
| Trang địa phương | Thu hút nhu cầu tại khu vực doanh nghiệp phục vụ | Trang chi nhánh hoặc dịch vụ tại thành phố |
| Trang hỗ trợ quan trọng | Giảm rào cản và giúp khách hàng sử dụng | Chính sách giao hàng, bảo hành, hướng dẫn |

Một trang có nhiều lượt truy cập chưa chắc là trang quan trọng nhất. Trang ít traffic nhưng phục vụ nhu cầu chuyển đổi có giá trị cao vẫn có thể cần được ưu tiên.

### Xác định mức quan trọng theo bằng chứng

Với mỗi URL, hãy xem:

- Trang có liên quan trực tiếp đến sản phẩm hoặc dịch vụ ưu tiên không?
- Trang có tạo đơn hàng, lead, cuộc gọi hoặc hành động có giá trị không?
- Trang có nhận lượt hiển thị và lượt nhấp từ truy vấn quan trọng không?
- Trang có vai trò dẫn người dùng đến bước tiếp theo không?
- Trang có hỗ trợ một nhóm khách hàng hoặc thị trường chiến lược không?
- Trang có nội dung độc đáo, dữ liệu hoặc chuyên môn khó thay thế không?
- Trang có liên quan đến chiến dịch, mùa vụ hoặc thời hạn kinh doanh không?

Có thể chia trang thành ba nhóm quản lý:

- **Ưu tiên cao:** trang sản phẩm, giải pháp, danh mục hoặc chuyển đổi có giá trị trực tiếp; cần có đường đi nội bộ rõ.
- **Ưu tiên trung bình:** trang hỗ trợ hành trình, giải thích, so sánh hoặc cung cấp bằng chứng.
- **Ưu tiên theo ngữ cảnh:** trang lưu trữ, nội dung phụ, trang biến thể hoặc trang chỉ cần tiếp cận từ khu vực chuyên biệt.

Đây là phân loại nội bộ. Không có một nhãn quan trọng chung cho mọi website; doanh nghiệp cần xác định theo mô hình kinh doanh.

## 4. Hiểu mạng liên kết dùng để tính click depth

Có thể mô hình hóa website như một đồ thị có hướng:

- Mỗi URL là một nút.
- Mỗi liên kết nội bộ có thể đi theo là một cạnh từ trang nguồn đến trang đích.
- Trang bắt đầu là nút gốc.
- Độ sâu của một trang là số cạnh ít nhất cần đi theo từ nút gốc.

Ví dụ:

~~~mermaid
flowchart TD
    H["Trang chủ<br/>depth 0"] --> C["Danh mục<br/>depth 1"]
    H --> B["Bài hướng dẫn<br/>depth 1"]
    C --> S["Sản phẩm A<br/>depth 2"]
    C --> D["Danh mục con<br/>depth 2"]
    D --> S2["Sản phẩm B<br/>depth 3"]
    B --> S["Sản phẩm A<br/>depth 2"]
    S --> P["Trang giá<br/>depth 3"]
~~~

Trong sơ đồ, trang sản phẩm A có hai đường đi từ trang chủ, mỗi đường đều có hai lần nhấp. Trang giá có độ sâu 3 theo đường được thể hiện. Trang sản phẩm B có độ sâu 3.

Nếu một URL không có đường đi từ tập seed trong đồ thị đã crawl, công cụ có thể đánh dấu URL đó là không thể tiếp cận từ điểm bắt đầu hoặc orphan trong phạm vi crawl. Điều này không chứng minh URL hoàn toàn không được biết đến: URL có thể xuất hiện trong sitemap, liên kết ngoài, dữ liệu lịch sử hoặc nguồn phát hiện khác.

### Đường đi ngắn nhất

Với một đồ thị liên kết không trọng số, độ sâu là số cạnh nhỏ nhất từ điểm bắt đầu đến trang. Có thể biểu diễn:

Độ sâu D(p) của trang p là số liên kết ít nhất trên mọi đường đi từ seed đến p trong đồ thị liên kết đã thu thập.

Nếu không có đường đi trong đồ thị thu thập được, độ sâu không xác định trong phạm vi crawl đó. Không nên tự gán depth 0 hoặc 1 cho trang không thể tiếp cận.

### Liên kết nào được tính?

Cần xác định quy tắc thu thập của công cụ. Thông thường, phép đo có thể dựa trên liên kết nội bộ được phát hiện trong HTML hoặc DOM sau render. Các trường hợp cần xem xét:

- Liên kết HTML có thuộc tính `href`.
- Liên kết được tạo hoặc hiển thị sau khi JavaScript chạy.
- Liên kết trong menu, breadcrumb, nội dung, footer và danh sách sản phẩm.
- Liên kết bị ẩn, nằm trong tab hoặc accordion.
- Nút dùng JavaScript nhưng không cung cấp URL liên kết thông thường.
- Liên kết đến URL chuyển hướng, lỗi hoặc URL canonical khác.
- Liên kết có thuộc tính `nofollow` hoặc các chỉ dẫn khác.

Một số crawler đếm mọi liên kết được phát hiện; số khác có thể xử lý hoặc lọc theo cấu hình. Khi so sánh giữa các lần crawl, hãy giữ cùng quy tắc và ghi chú cách xử lý JavaScript, redirects, canonical và nofollow.

## 5. Phân biệt click depth, crawl depth và khả năng lập chỉ mục

Các báo cáo SEO có thể dùng thuật ngữ gần nhau nhưng không cùng ý nghĩa.

| Khái niệm | Đo lường điều gì? | Ví dụ |
|---|---|---|
| Click depth | Số lần nhấp từ một điểm bắt đầu theo đường liên kết | Từ trang chủ đến trang giá cần 3 lần nhấp |
| Crawl depth | Độ sâu crawler đã đi trong lần crawl và cấu hình cụ thể | Công cụ crawl dừng sau 5 cấp hoặc không tiếp tục ở khu vực bị chặn |
| Khả năng khám phá | Có đường hoặc nguồn để biết đến URL hay không | URL có liên kết nội bộ hoặc xuất hiện trong sitemap |
| Khả năng thu thập dữ liệu | Crawler có thể truy cập URL và lấy nội dung không | URL trả về nội dung hợp lệ và không bị chặn |
| Khả năng lập chỉ mục | Nội dung có đủ điều kiện và được chọn đưa vào chỉ mục không | URL được lập chỉ mục hoặc bị loại theo trạng thái báo cáo |
| Khả năng tiếp cận của người dùng | Người dùng có thể tìm và mở trang qua giao diện hay không | Trang giá có đường dẫn từ menu và trang giải pháp |

Một công cụ crawl có thể báo depth 4 vì nó đã theo liên kết qua bốn cấp. Search Console có thể báo URL chưa được lập chỉ mục vì lý do khác. Không thể dùng click depth để thay thế việc kiểm tra trạng thái lập chỉ mục.

Tương tự, sitemap có thể giúp công cụ tìm kiếm phát hiện URL nhưng không cải thiện đường điều hướng của người dùng. Nếu một trang quan trọng chỉ có trong sitemap mà không có liên kết nội bộ phù hợp, cần xem lại kiến trúc website.

## 6. Thu thập và đo click depth bằng công cụ crawl

Cách phổ biến là crawl website từ một hoặc nhiều URL bắt đầu, thu thập các liên kết nội bộ và tính độ sâu đến từng URL.

### Chuẩn bị trước khi crawl

Xác định:

- Domain và phạm vi cần kiểm tra.
- Điểm bắt đầu (seed URL).
- Có crawl subdomain hoặc thư mục con hay không.
- Có theo robots.txt hay không.
- Có render JavaScript hay chỉ đọc HTML ban đầu.
- Có tính URL tham số, phân trang và bộ lọc không.
- Có giới hạn số URL, thời gian hoặc tốc độ truy cập không.
- Có bao gồm liên kết đến host khác hoặc phiên bản ngôn ngữ khác không.

Với website sản xuất, hãy dùng tốc độ crawl hợp lý và tuân thủ quy tắc truy cập. Không cần tạo tải lớn lên máy chủ để kiểm tra click depth.

### Quy trình crawl cơ bản

1. Chọn trang chủ làm seed cho phép đo tổng thể.
2. Thiết lập phạm vi domain và quy tắc URL.
3. Crawl các liên kết nội bộ có thể truy cập.
4. Xuất danh sách URL cùng click depth, inlinks và mã trạng thái.
5. So sánh với sitemap và inventory URL quan trọng.
6. Tìm URL có độ sâu cao, ít liên kết đến hoặc không có đường đi.
7. Mở mẫu URL để xác minh đường điều hướng thực tế.
8. Ghi lại cấu hình và thời điểm crawl.

### Những trường dữ liệu nên xuất

| Trường | Ý nghĩa |
|---|---|
| URL | Địa chỉ trang được crawl |
| Status code | Mã phản hồi HTTP |
| Indexability | Trạng thái cho phép lập chỉ mục theo công cụ |
| Click depth | Số lần nhấp từ seed |
| Internal inlinks | Số liên kết nội bộ trỏ đến URL |
| Unique inlinking pages | Số trang nguồn khác nhau liên kết đến URL |
| Internal outlinks | Số liên kết nội bộ đi từ URL |
| Canonical URL | URL canonical được khai báo hoặc phát hiện |
| Title/H1 | Thông tin giúp nhận diện loại trang |
| Content type | HTML, PDF hoặc loại tài nguyên khác |
| Crawl source | Cách URL được phát hiện nếu công cụ cung cấp |
| Orphan status | URL không được tìm thấy qua liên kết trong phạm vi crawl |

Không phải công cụ nào cũng cung cấp mọi trường. Hãy dùng trường có sẵn và không tự suy diễn dữ liệu còn thiếu.

### Kiểm tra URL không được crawl

Đối chiếu danh sách URL từ nhiều nguồn:

- URL được phát hiện khi crawl từ trang chủ.
- URL trong sitemap XML.
- URL quan trọng trong inventory.
- URL có lượt hiển thị trong Search Console.
- URL được liên kết từ các trang nội bộ hoặc nguồn ngoài mà doanh nghiệp biết.

Nếu URL có trong sitemap nhưng không được crawl từ trang chủ, hãy kiểm tra xem nó có thiếu liên kết nội bộ hay không. Nếu URL xuất hiện trong Search Console nhưng không được crawl, cần xác định nguồn phát hiện và phạm vi crawl trước khi kết luận.

## 7. Đo lường phân bố độ sâu trên toàn website

Một giá trị trung bình duy nhất thường không đủ để hiểu kiến trúc. Hãy xem phân bố URL theo từng mức depth và tách theo loại trang.

### Bảng phân bố

Ví dụ một website có 1.000 URL được crawl:

| Độ sâu | Số URL | Tỷ lệ |
|---:|---:|---:|
| 0 | 1 | 0,1% |
| 1 | 39 | 3,9% |
| 2 | 210 | 21,0% |
| 3 | 430 | 43,0% |
| 4 | 240 | 24,0% |
| 5 trở lên | 80 | 8,0% |
| **Tổng** | **1.000** | **100%** |

Bảng này chỉ là ví dụ minh họa. Nó cho thấy phần lớn URL nằm ở độ sâu 3 hoặc 4, nhưng chưa thể kết luận cấu trúc tốt hay xấu. Cần biết trong 80 URL sâu từ 5 trở lên có bao nhiêu trang quan trọng, bao nhiêu trang lọc hoặc trang phân trang.

### Các chỉ số nên theo dõi

- Số URL theo từng mức depth.
- Tỷ lệ URL quan trọng ở độ sâu lớn hơn ngưỡng nội bộ.
- Độ sâu trung vị và phân vị cao (ví dụ P75 hoặc P90).
- Độ sâu trung bình theo loại trang.
- Số URL không có đường đi từ seed.
- Số liên kết nội bộ đến các trang quan trọng.
- Số trang quan trọng chỉ được liên kết từ một nguồn.
- Tỷ lệ URL quan trọng trả mã trạng thái không mong muốn.
- Phân bố độ sâu theo thư mục, danh mục, ngôn ngữ hoặc loại trang.

Trung vị giúp hiểu trang điển hình; P90 cho thấy nhóm trang sâu hơn. Trung bình có thể bị kéo lên bởi nhiều URL lọc hoặc phân trang, nên cần xem thêm phân bố và mức độ quan trọng.

### Độ sâu có trọng số theo mức quan trọng

Có thể tính một chỉ số nội bộ để tập trung vào các trang có giá trị. Ví dụ:

Độ sâu có trọng số = Tổng (độ sâu của trang × trọng số quan trọng) / Tổng trọng số quan trọng.

Trọng số có thể dựa trên vai trò kinh doanh, chuyển đổi, doanh thu hoặc mức ưu tiên của trang. Đây là chỉ số quản trị để so sánh theo thời gian, không phải chỉ số xếp hạng của công cụ tìm kiếm.

Nếu trang chủ có trọng số rất lớn, kết quả có thể bị lệch. Vì vậy, cần định nghĩa cách chấm trọng số, loại trừ seed nếu phù hợp và theo dõi cả phân bố thô.

## 8. Phân tích trang quan trọng có độ sâu cao

Khi tìm thấy trang quan trọng ở độ sâu lớn, không nên lập tức thêm liên kết từ trang chủ. Trước hết cần xác định vì sao trang nằm sâu và đường dẫn nào sẽ giúp người dùng.

### Các nguyên nhân thường gặp

- Danh mục có quá nhiều tầng.
- Trang chỉ được liên kết từ trang phân trang sâu.
- Trang sản phẩm không có liên kết từ danh mục phù hợp.
- Bài viết không liên kết đến trang giải pháp liên quan.
- Menu không đưa đến nhóm sản phẩm quan trọng.
- Bộ lọc tạo ra URL mới nhưng không có đường dẫn điều hướng rõ.
- Trang chiến dịch hoặc trang mùa vụ không còn liên kết từ khu vực chính.
- Nội dung được xuất bản nhưng không được thêm vào taxonomy hoặc module liên quan.
- Liên kết chỉ xuất hiện sau tương tác JavaScript mà crawler không xử lý như dự kiến.
- Liên kết nội bộ trỏ đến URL cũ, redirect hoặc phiên bản canonical khác.

### Cách xác minh nguyên nhân

Với mỗi URL, hãy:

1. Mở trang và thử tìm nó từ trang chủ theo hành trình người dùng.
2. Kiểm tra danh mục cha, breadcrumb và menu.
3. Xem các trang nguồn có liên kết đến URL.
4. Kiểm tra anchor text và vị trí liên kết.
5. Xem liên kết có thể truy cập bằng bàn phím và trên di động không.
6. Kiểm tra mã trạng thái, redirect, canonical và indexability.
7. Đối chiếu với sitemap và dữ liệu hiệu suất tìm kiếm.
8. Ghi nguyên nhân đã xác nhận và giả thuyết còn cần kiểm tra.

Một URL có thể có depth cao nhưng vẫn dễ truy cập nếu có menu tìm kiếm, bộ lọc hoặc liên kết ngữ cảnh hữu ích. Ngược lại, depth thấp nhưng nhãn điều hướng khó hiểu vẫn gây trở ngại.

## 9. Phát hiện trang mồ côi và trang chỉ có một đường dẫn

Trang mồ côi (orphan page) là URL không có liên kết nội bộ trỏ đến trong phạm vi dữ liệu thu thập được. Trang có thể vẫn được biết đến qua sitemap, liên kết ngoài, chiến dịch hoặc lịch sử truy cập.

### Dấu hiệu cần kiểm tra

- URL có trong sitemap nhưng không được crawl từ seed.
- URL có trong Search Console nhưng không có internal inlinks trong crawl.
- Trang quan trọng chỉ được truy cập qua URL trực tiếp.
- Trang có rất ít liên kết đến và không nằm trong danh mục.
- Trang cũ còn tồn tại nhưng không còn đường dẫn từ nội dung mới.
- Trang chiến dịch vẫn nhận truy cập nhưng đã bị gỡ khỏi điều hướng.

Không phải mọi trang mồ côi đều cần được đưa vào điều hướng. Một trang cảm ơn sau chuyển đổi, trang chiến dịch kết thúc hoặc tài liệu chỉ truy cập bằng liên kết riêng có thể có lý do tồn tại riêng. Cần xác định mục đích và trạng thái của URL.

### Trang có một nguồn liên kết duy nhất

Một trang chỉ có một trang nội bộ liên kết đến có thể phụ thuộc vào nguồn đó. Nếu trang nguồn bị xóa hoặc thay đổi, trang đích có thể mất đường tiếp cận.

Hãy kiểm tra:

- Trang nguồn có ổn định và còn được duy trì không?
- Liên kết có ngữ cảnh phù hợp không?
- Trang đích có đủ quan trọng để cần thêm đường dẫn từ danh mục hoặc nội dung liên quan không?
- Có nguy cơ tạo nhiều liên kết lặp lại không cần thiết không?

Không cần đặt mục tiêu mọi trang có một số lượng liên kết tối thiểu giống nhau. Số lượng liên kết cần phù hợp với vai trò, mức quan trọng và nhu cầu khám phá.

## 10. Đánh giá khả năng tiếp cận theo cả người dùng và crawler

Một audit tốt cần xem cả trải nghiệm điều hướng lẫn khả năng xử lý liên kết.

### Khả năng tiếp cận của người dùng

Kiểm tra:

- Menu và danh mục có dễ hiểu không?
- Trang quan trọng có đường dẫn từ khu vực người dùng thường truy cập không?
- Breadcrumb có chỉ ra vị trí hiện tại không?
- Liên kết có nhãn rõ và mô tả đúng đích đến không?
- Trên di động, menu có mở và sử dụng thuận tiện không?
- Có thể dùng bàn phím để điều hướng không?
- Trang có bị che bởi popup hoặc thành phần giao diện không?
- Tìm kiếm nội bộ có giúp người dùng tìm trang khi điều hướng chưa đủ không?

Đừng chỉ đánh giá số lần nhấp. Hãy kiểm tra liệu mỗi bước có hợp lý, dễ hiểu và có giá trị với người dùng.

### Khả năng tiếp cận của crawler

Kiểm tra:

- Liên kết có URL đích hợp lệ trong thuộc tính `href` không?
- Trang nguồn có thể được crawl không?
- URL đích có trả mã trạng thái phù hợp không?
- Có bị chặn bởi robots.txt hoặc chỉ thị noindex ngoài ý muốn không?
- Nội dung chính có thể được render và đọc không?
- Canonical có trỏ đến URL mong muốn không?
- Có chuỗi redirect hoặc vòng lặp redirect không?
- Có nhiều URL biến thể làm phân tán crawl không?
- Các liên kết phân trang và danh mục có thể được khám phá không?

Một nút gọi JavaScript có thể hoạt động với người dùng nhưng không cung cấp liên kết HTML rõ ràng cho crawler. Nếu mục tiêu là điều hướng đến một URL, nên dùng cấu trúc liên kết phù hợp và kiểm tra kết quả render.

### Ma trận kiểm tra

| Trường hợp | Người dùng | Crawler | Hành động |
|---|---|---|---|
| Liên kết rõ, URL hợp lệ | Tiếp cận tốt | Có thể phát hiện qua liên kết | Duy trì |
| Có trong sitemap nhưng không có liên kết nội bộ | Khó tìm qua điều hướng | Có thể phát hiện từ sitemap | Bổ sung đường dẫn nội bộ nếu trang quan trọng |
| Nút JavaScript không có URL liên kết rõ | Có thể thao tác được | Có thể khó phát hiện đích | Dùng liên kết HTML phù hợp khi điều hướng |
| Liên kết trỏ đến redirect | Có thể mở nhưng thêm bước | Crawler phải xử lý chuyển hướng | Cập nhật đến URL đích cuối |
| Trang bị chặn hoặc noindex ngoài ý muốn | Người dùng có thể mở hoặc không tùy cấu hình | Không thể crawl hoặc không được lập chỉ mục theo chỉ thị | Xác minh mục tiêu và sửa cấu hình nếu sai |
| Trang mồ côi trong crawl | Không có đường dẫn nội bộ đã phát hiện | Có thể được biết qua nguồn khác | Kiểm tra mục đích, thêm liên kết nếu cần |

## 11. Cải thiện độ sâu mà không làm rối điều hướng

Mục tiêu không phải đưa mọi URL về depth 1. Mục tiêu là giúp người dùng và crawler tìm được trang quan trọng qua các đường dẫn có ý nghĩa.

### Bổ sung liên kết từ trang có liên quan

Có thể thêm liên kết từ:

- Trang danh mục đến sản phẩm hoặc danh mục con quan trọng.
- Trang trụ cột đến bài chuyên sâu.
- Bài hướng dẫn đến trang giải pháp liên quan.
- Trang sản phẩm đến phụ kiện, phiên bản hoặc chính sách.
- Trang giải pháp đến trang giá, demo hoặc case study.
- Trang địa phương đến dịch vụ thực tế tại khu vực đó.

Liên kết nên nằm trong ngữ cảnh tự nhiên. Tránh thêm liên kết không liên quan chỉ để giảm một cấp depth.

### Tổ chức lại danh mục và phân cấp

Nếu người dùng phải đi qua nhiều tầng không cần thiết, hãy xem xét:

- Gộp các cấp danh mục ít giá trị.
- Đưa danh mục quan trọng lên menu phù hợp.
- Bổ sung trang tổng hợp có nội dung và liên kết hữu ích.
- Cải thiện breadcrumb.
- Tạo đường dẫn từ trang chủ đề đến trang chuyển đổi.
- Làm rõ tên danh mục theo ngôn ngữ khách hàng.

Không nên làm phẳng toàn bộ cấu trúc nếu điều đó khiến danh mục quá rộng hoặc khó quản trị. Cấu trúc phải phản ánh mối quan hệ nội dung và sản phẩm.

### Tăng liên kết đến trang quan trọng

Một trang có thể được liên kết từ nhiều trang liên quan thay vì chỉ từ một nhánh sâu. Ví dụ, trang giải pháp cho chuỗi bán lẻ có thể được dẫn từ:

- Trang danh mục giải pháp.
- Trang tính năng quản lý nhiều kho.
- Bài hướng dẫn quản lý tồn kho cho chuỗi.
- Case study triển khai cho doanh nghiệp tương tự.

Cách này tạo nhiều đường tiếp cận tự nhiên. Không nên lặp cùng một liên kết trên mọi trang nếu không có ích cho người đọc.

### Tối ưu điều hướng trên di động

Menu di động có thể ẩn nhiều cấp danh mục sau các thao tác mở rộng. Hãy kiểm tra:

- Người dùng có hiểu cách mở menu con không?
- Các mục quan trọng có bị đẩy quá sâu không?
- Có thể quay lại cấp trước dễ dàng không?
- Menu có hoạt động với bàn phím và trình đọc màn hình không?
- Liên kết có đủ vùng tương tác và không bị che khuất không?

Độ sâu đo từ crawl desktop không phản ánh đầy đủ trải nghiệm trên thiết bị di động. Có thể cần kiểm tra riêng giao diện di động và đường đi thực tế.

## 12. Ưu tiên xử lý theo giá trị và mức độ ảnh hưởng

Không phải mọi URL sâu đều cần xử lý ngay. Hãy kết hợp độ sâu với mức quan trọng, số lượng liên kết đến, trạng thái kỹ thuật và kết quả kinh doanh.

### Ma trận ưu tiên

| Tình trạng | Mức ưu tiên gợi ý | Hướng xử lý |
|---|---|---|
| Trang chuyển đổi quan trọng, depth cao, ít inlinks | Cao | Bổ sung liên kết từ trang giải pháp/danh mục liên quan |
| Trang sản phẩm chủ lực không có đường đi nội bộ | Cao | Kiểm tra orphan, thêm vào danh mục hoặc liên kết sản phẩm liên quan |
| Trang hướng dẫn phụ, depth cao nhưng có giá trị hỗ trợ | Trung bình | Cải thiện liên kết từ cụm chủ đề khi phù hợp |
| Trang lọc hoặc URL tham số sâu, ít giá trị tìm kiếm | Thấp hoặc cần kiểm soát | Rà soát crawl, canonical và chiến lược index |
| Trang cũ không còn phục vụ nhu cầu | Cần đánh giá | Xem traffic, backlinks, chuyển đổi và phương án hợp nhất |
| Trang quan trọng depth thấp nhưng liên kết lỗi | Cao | Sửa URL đích và kiểm tra điều hướng |

### Khung điểm nội bộ

Có thể dùng điểm 1–5 cho các yếu tố:

- Mức quan trọng kinh doanh.
- Mức sâu so với nhóm trang cùng loại.
- Mức thiếu liên kết nội bộ.
- Mức ảnh hưởng đến người dùng hoặc crawler.
- Khả năng và chi phí xử lý.

Ví dụ, một trang giá có giá trị chuyển đổi cao, depth 5 và chỉ có một inlink từ bài cũ có thể được ưu tiên hơn một bài blog depth 6 nhưng ít liên quan đến mục tiêu hiện tại.

Không nên chỉ cộng điểm mà không xem điều kiện bắt buộc. Một trang bị noindex ngoài ý muốn hoặc trả lỗi trên trang chuyển đổi có thể cần xử lý ngay dù click depth thấp.

### Phân biệt độ sâu cao với vấn đề thực sự

Độ sâu cao là tín hiệu cần điều tra, không phải bằng chứng tự động về lỗi. Hãy hỏi:

- Người dùng có thực sự khó tìm trang không?
- Trang có vai trò cần được tiếp cận thường xuyên không?
- Có đường dẫn khác ngoài menu không?
- Crawler có thể phát hiện qua sitemap hoặc nguồn khác không?
- Trang có được crawl và lập chỉ mục không?
- Có dữ liệu hiệu suất cho thấy trang đang bị ảnh hưởng không?

Chỉ sau khi hiểu bối cảnh mới chọn cách sửa.

## 13. Ví dụ audit website thương mại điện tử

Giả sử một website bán thiết bị điện tử có cấu trúc:

~~~text
Trang chủ
├── Laptop
│   ├── Laptop văn phòng
│   │   ├── Sản phẩm A
│   │   └── Sản phẩm B
│   └── Laptop gaming
│       └── Sản phẩm C
├── Điện thoại
└── Blog
    └── Hướng dẫn chọn laptop
~~~

Trong lần crawl, nhóm phát hiện:

| Trang | Click depth | Internal inlinks | Mức quan trọng | Nhận xét |
|---|---:|---:|---|---|
| Trang chủ | 0 | — | Cao | Seed |
| Laptop | 1 | 1 | Cao | Danh mục chính |
| Laptop văn phòng | 2 | 1 | Cao | Danh mục con |
| Sản phẩm A | 3 | 1 | Cao | Trang sản phẩm chủ lực |
| Sản phẩm B | 3 | 1 | Trung bình | Sản phẩm khác trong danh mục |
| Sản phẩm C | 3 | 1 | Cao | Trang gaming |
| Hướng dẫn chọn laptop | 2 | 1 | Trung bình | Bài hỗ trợ lựa chọn |

Bảng là ví dụ giả định, không phải dữ liệu từ một website thực tế.

### Phát hiện

- Trang sản phẩm A có depth 3 và chỉ được liên kết từ danh mục con.
- Bài hướng dẫn chọn laptop có thể liên kết đến các danh mục hoặc sản phẩm phù hợp nhưng hiện chưa có đường dẫn đó.
- Trang sản phẩm C có depth 3 nhưng vẫn hợp lý vì thuộc nhánh laptop gaming; cần xem mức quan trọng và nhu cầu thực tế trước khi thay đổi.
- Số inlinks bằng 1 không tự chứng minh trang khó tiếp cận; cần xem chất lượng và vị trí liên kết.

### Đề xuất

1. Từ bài hướng dẫn chọn laptop, thêm liên kết đến danh mục văn phòng và gaming theo ngữ cảnh.
2. Từ trang danh mục laptop, làm rõ liên kết đến các danh mục con và sản phẩm nổi bật.
3. Kiểm tra sản phẩm A có nên xuất hiện trong module sản phẩm nổi bật hoặc bộ lọc phổ biến không.
4. Kiểm tra đường dẫn di động để bảo đảm menu và danh mục hoạt động tốt.
5. Crawl lại sau thay đổi, so sánh depth, inlinks và hành vi người dùng.

Không cần đưa mọi sản phẩm lên trang chủ. Việc thêm liên kết cần phù hợp với danh mục và giúp người dùng lựa chọn.

## 14. Ví dụ audit website SaaS B2B

Một website SaaS có thể có trang chủ, giải pháp theo ngành, tính năng, tài nguyên, giá và đăng ký demo.

Giả sử trang giải pháp cho chuỗi bán lẻ là trang có giá trị lead cao, nhưng crawl cho thấy trang ở depth 5 vì chỉ được liên kết từ một bài hướng dẫn nằm sâu trong thư viện nội dung.

### Phân tích đường đi

~~~mermaid
flowchart TD
    H["Trang chủ<br/>0"] --> R["Tài nguyên<br/>1"]
    R --> B["Bài hướng dẫn<br/>2"]
    B --> B2["Bài chuyên sâu<br/>3"]
    B2 --> C["Bài về chuỗi bán lẻ<br/>4"]
    C --> S["Giải pháp cho chuỗi<br/>5"]
    S --> D["Đăng ký demo<br/>6"]
~~~

Đường đi này có thể khiến người dùng phải qua nhiều trang trước khi đến giải pháp. Nếu menu chính có mục “Giải pháp” nhưng chưa có trang con theo ngành, đó có thể là cơ hội cải thiện.

### Hành động đề xuất

- Thêm trang giải pháp cho chuỗi vào khu vực điều hướng giải pháp nếu đó là phân khúc chiến lược.
- Liên kết từ trang tính năng quản lý nhiều kho đến trang giải pháp.
- Liên kết từ case study phù hợp đến trang giải pháp.
- Đưa CTA demo vào trang giải pháp và kiểm tra biểu mẫu.
- Kiểm tra URL, canonical, indexability và trạng thái phản hồi.
- Đo lại đường đi từ trang chủ và từ các seed liên quan.

Kết quả kỳ vọng là người dùng có thêm đường tiếp cận phù hợp và crawler có thể khám phá trang qua liên kết nội bộ rõ ràng. Không thể kết luận chỉ riêng việc giảm depth sẽ làm thứ hạng tăng.

## 15. Theo dõi sau khi cải thiện

Sau khi sửa liên kết hoặc cấu trúc, cần crawl lại với cùng cấu hình và so sánh trước/sau.

### Chỉ số cần so sánh

- Click depth của từng URL quan trọng.
- Phân bố depth theo nhóm trang.
- Số inlinks và số trang nguồn liên kết.
- Số URL orphan trong phạm vi crawl.
- Số liên kết lỗi hoặc redirect.
- Mã trạng thái và indexability của URL quan trọng.
- Lượt truy cập và hành động tiếp theo của người dùng.
- Dữ liệu crawl từ log hoặc báo cáo công cụ tìm kiếm nếu có.

### Đánh giá tác động theo nhiều lớp

**Cấu trúc:** trang quan trọng có đường đi ngắn hơn hoặc có thêm đường liên kết phù hợp không?

**Người dùng:** người dùng có tìm trang dễ hơn, nhấp đến trang giải pháp hoặc hoàn tất hành động nhiều hơn không?

**Crawler:** URL có được phát hiện và truy cập thường xuyên hơn theo dữ liệu có sẵn không?

**Kết quả tìm kiếm:** lượt hiển thị, lượt nhấp hoặc trạng thái lập chỉ mục có thay đổi không?

Nếu click depth giảm nhưng hành vi người dùng không cải thiện, hãy kiểm tra nhãn menu, vị trí liên kết và mức phù hợp của đường đi. Nếu crawler vẫn không truy cập trang, kiểm tra robots, phản hồi máy chủ, render và các yếu tố kỹ thuật khác.

### Duy trì chu kỳ kiểm tra

Nên kiểm tra lại khi:

- Thêm danh mục, sản phẩm hoặc cụm nội dung mới.
- Thay đổi menu hoặc cấu trúc URL.
- Di chuyển website hoặc hợp nhất nội dung.
- Thêm bộ lọc, phân trang hoặc chức năng tìm kiếm nội bộ.
- Trang quan trọng giảm hiển thị hoặc traffic.
- Có URL mới không được phát hiện như dự kiến.

Giữ lại cấu hình crawl, danh sách seed và mốc dữ liệu để so sánh nhất quán theo thời gian.

## 16. Mẫu checklist audit click depth

Có thể dùng checklist sau cho từng đợt kiểm tra:

| Hạng mục | Câu hỏi kiểm tra | Kết quả cần ghi |
|---|---|---|
| Phạm vi crawl | Domain, thư mục, subdomain và URL nào được bao gồm? | Phạm vi và cấu hình |
| Seed URL | Bắt đầu từ trang nào? Có nhiều seed không? | Danh sách URL gốc |
| Quy tắc liên kết | Có render JavaScript, theo redirect và xử lý nofollow không? | Cấu hình crawler |
| Danh sách URL quan trọng | Trang nào gắn với doanh thu, lead hoặc hành trình? | Inventory URL |
| Click depth | Trang quan trọng nằm ở độ sâu nào? | Depth từng URL |
| Internal inlinks | Có bao nhiêu trang nội bộ liên kết đến? | Số lượng và nguồn liên kết |
| Orphan | URL quan trọng nào không có đường đi từ seed? | Danh sách cần xác minh |
| Trạng thái kỹ thuật | URL trả mã gì, canonical và indexability ra sao? | Trạng thái từng trang |
| Trải nghiệm người dùng | Menu, breadcrumb, anchor và mobile có dễ dùng không? | Vấn đề và bằng chứng |
| Hành động | Cần thêm liên kết, đổi danh mục hay xử lý kỹ thuật? | Task, người phụ trách |
| Đo lại | Khi nào crawl và so sánh lại? | Ngày đánh giá và KPI |

## 17. Những sai lầm thường gặp

- **Đồng nhất depth URL với click depth:** số thư mục trong URL không cho biết số lần nhấp.
- **Không ghi điểm bắt đầu:** số liệu giữa các lần crawl không thể so sánh nếu seed khác nhau.
- **Dùng một ngưỡng depth cho mọi trang:** trang sản phẩm, bài viết và tài liệu hỗ trợ có vai trò khác nhau.
- **Coi depth thấp là bảo đảm thứ hạng cao:** click depth không phải công thức xếp hạng độc lập.
- **Chỉ nhìn số lần nhấp mà bỏ qua ngữ cảnh:** một đường đi ngắn nhưng khó hiểu vẫn gây trở ngại.
- **Đưa mọi URL lên menu chính:** làm menu rối và giảm khả năng định hướng.
- **Coi sitemap là thay thế cho liên kết nội bộ:** sitemap hỗ trợ phát hiện URL nhưng không tạo đường điều hướng cho người dùng.
- **Kết luận orphan từ một lần crawl thiếu phạm vi:** có thể bỏ sót liên kết do JavaScript, phân trang hoặc giới hạn crawler.
- **Chỉ đếm tổng inlinks:** không đánh giá vị trí, anchor text và mức liên quan của liên kết.
- **Thêm liên kết không liên quan để giảm depth:** làm nội dung mất tự nhiên và người dùng khó chọn.
- **Không kiểm tra mobile:** đường đi trên desktop có thể khác trải nghiệm menu di động.
- **Không đối chiếu trạng thái lập chỉ mục:** depth tốt không bảo đảm trang được lập chỉ mục.
- **Không đo sau thay đổi:** không biết cấu trúc mới có cải thiện khả năng tiếp cận hay không.

## Kết luận

Phân tích độ sâu nhấp chuột giúp xác định số bước cần thiết để đến một trang từ điểm bắt đầu và làm rõ cách các URL được kết nối trong website. Khi kết hợp click depth với mức quan trọng, số liên kết nội bộ, trạng thái kỹ thuật và hành vi người dùng, đội ngũ có thể phát hiện trang quan trọng nằm quá sâu, trang mồ côi hoặc đường điều hướng chưa hợp lý.

Hãy đo bằng cấu hình nhất quán, phân biệt khả năng khám phá với thu thập dữ liệu và lập chỉ mục, rồi ưu tiên cải thiện những đường liên kết thực sự có ích. Mục tiêu là giúp người dùng và crawler tìm được các trang có giá trị qua một cấu trúc rõ ràng, dễ duy trì và phù hợp với hành trình tìm kiếm.
