# Đánh giá phân bố liên kết bằng dữ liệu crawl và sơ đồ website

Liên kết nội bộ giúp người dùng di chuyển giữa các trang và giúp công cụ tìm kiếm khám phá mối quan hệ giữa nội dung trên website. Tuy nhiên, chỉ nhìn menu hoặc đếm tổng số liên kết chưa đủ để biết kiến trúc liên kết có hợp lý hay không. Một trang quan trọng có thể nằm sâu trong website, nhận rất ít liên kết từ các trang liên quan hoặc không có đường dẫn nội bộ nào. Ngược lại, một trang ít giá trị có thể nhận hàng nghìn liên kết lặp từ footer, bộ lọc hoặc template.

Để đánh giá chính xác hơn, người làm SEO cần thu thập dữ liệu crawl, chuẩn hóa URL, phân tích liên kết vào và ra, độ sâu nhấp chuột, nhóm trang và cấu trúc đồ thị. Sơ đồ website giúp nhìn thấy cấu trúc tổng thể; dữ liệu crawl cho biết các đường dẫn thực tế mà crawler có thể phát hiện trong phạm vi đã cấu hình. Kết hợp hai nguồn này giúp phát hiện trang mồ côi, điểm nghẽn điều hướng, cụm nội dung bị cô lập và những nơi cần bổ sung hoặc điều chỉnh liên kết.

Không có một con số inlinks hoặc click depth lý tưởng cho mọi website. Một trang quan trọng cần dễ tìm thấy trong hành trình người dùng; một trang hỗ trợ chuyên biệt có thể nằm sâu hơn nhưng vẫn cần đường dẫn rõ ràng từ trang sản phẩm hoặc trung tâm hỗ trợ. Mục tiêu là phân bố liên kết phù hợp với nhiệm vụ, mức độ quan trọng và cấu trúc nội dung, không phải tối đa hóa số lượng liên kết.

Sau bài học này, người học có thể:

- Chuẩn bị một đợt crawl phù hợp với mục tiêu phân tích liên kết nội bộ.
- Đọc và chuẩn hóa dữ liệu URL, trạng thái HTTP, canonical và các cạnh liên kết.
- Phân tích inlinks, outlinks, unique linking pages và click depth.
- Phát hiện trang mồ côi, trang khó tiếp cận và cụm nội dung bị cô lập.
- Dùng sơ đồ phân cấp và đồ thị liên kết để giải thích cấu trúc website.
- Phân biệt liên kết điều hướng, liên kết theo ngữ cảnh và liên kết lặp từ template.
- Ưu tiên cải thiện dựa trên vai trò trang, dữ liệu crawl và mục tiêu kinh doanh.
- Kiểm tra lại sau thay đổi và theo dõi phân bố liên kết theo thời gian.

## 1. Vì sao cần đánh giá phân bố liên kết?

### Liên kết là đường đi của người dùng và crawler

Liên kết nội bộ có thể phục vụ nhiều nhiệm vụ:

- Đưa người dùng từ trang tổng quan đến nội dung chi tiết.
- Kết nối bài hướng dẫn với danh mục hoặc sản phẩm liên quan.
- Giúp người đọc tìm chính sách, hướng dẫn sử dụng và hỗ trợ sau mua.
- Thể hiện quan hệ giữa chủ đề cha, chủ đề con và nội dung chuyên sâu.
- Giúp crawler khám phá URL thông qua các đường dẫn có thể thu thập.
- Cung cấp ngữ cảnh qua anchor text và nội dung xung quanh liên kết.

Một URL có thể tồn tại trong CMS hoặc sitemap nhưng vẫn khó tìm thấy khi người dùng duyệt website nếu không có liên kết phù hợp. Sitemap hỗ trợ khám phá URL nhưng không thay thế hệ thống liên kết nội bộ có ích.

### Phân bố quan trọng hơn tổng số

Giả sử website có 10.000 liên kết nội bộ. Con số này không cho biết:

- Bao nhiêu URL quan trọng nhận được liên kết.
- Liên kết đến từ bao nhiêu trang nguồn khác nhau.
- Bao nhiêu liên kết chỉ là menu hoặc footer lặp trên toàn site.
- Trang quan trọng cách trang chủ bao nhiêu lần nhấp.
- Có trang nào không được liên kết đến không.
- Các cụm nội dung có kết nối với nhau hay bị cô lập.
- Liên kết có trỏ đến URL chuẩn hay URL chuyển hướng, lỗi hoặc canonical khác.

Phân tích phân bố tập trung vào vị trí, nguồn, đích, ngữ cảnh và cấu trúc của liên kết.

## 2. Các khái niệm và chỉ số cơ bản

### Inlinks và outlinks

- **Inlinks (liên kết nội bộ đi vào):** số liên kết từ các trang khác trong cùng phạm vi website trỏ đến một URL.
- **Outlinks (liên kết nội bộ đi ra):** số liên kết từ một URL trỏ đến các URL khác trong phạm vi website.
- **Unique linking pages:** số trang nguồn khác nhau liên kết đến URL đích.
- **Unique linked pages:** số URL đích khác nhau mà một trang nguồn liên kết đến.

Phải xác định rõ cách đếm. Một trang có thể đặt cùng một liên kết trong menu, nội dung và footer; công cụ có thể ghi nhận nhiều link instances nhưng chỉ có một cặp URL nguồn–đích duy nhất. Đối với đánh giá mức độ được hỗ trợ bởi các trang khác, số trang nguồn duy nhất thường hữu ích hơn tổng số lần xuất hiện của liên kết.

### Click depth

Click depth (độ sâu nhấp chuột) là số lần nhấp tối thiểu từ một URL gốc được chọn đến trang đích theo các liên kết mà crawler phát hiện. Nếu trang chủ là seed và một trang danh mục nằm sau hai lần nhấp, depth của nó có thể là 2 trong lần crawl đó.

Click depth phụ thuộc vào:

- URL nào được chọn làm điểm bắt đầu.
- Crawler có thể truy cập những liên kết nào.
- Có bật render JavaScript hay không.
- Phạm vi crawl, robots và cấu hình bỏ qua URL.
- Cách xử lý redirect, canonical và URL trùng.

Vì vậy, depth là chỉ số theo cấu hình crawl, không phải một thuộc tính cố định của URL. Một URL có thể có depth khác nhau khi bắt đầu từ trang chủ, trang danh mục hoặc một hub nội dung.

### Orphan page

Orphan page (trang mồ côi) là URL không nhận được liên kết nội bộ đi vào trong đồ thị liên kết được crawl. Trang vẫn có thể tồn tại trong sitemap, được truy cập trực tiếp, có backlink ngoài hoặc được tìm thấy qua nguồn khác. Vì thế, “không có inlinks trong crawl” là tín hiệu cần điều tra, không tự động chứng minh trang hoàn toàn không thể được khám phá.

### Link graph

Có thể mô hình hóa website thành đồ thị có hướng:

- Mỗi URL là một nút (node).
- Mỗi liên kết nội bộ từ trang A đến trang B là một cạnh có hướng (edge A → B).
- Các nhóm URL và cụm liên kết thể hiện cấu trúc, đường đi và mức kết nối.

Đồ thị cho phép phân tích mối quan hệ mà bảng URL đơn lẻ khó thể hiện. Tuy nhiên, đồ thị crawler nhìn thấy chỉ phản ánh phạm vi và cách crawl đã cấu hình.

## 3. Chuẩn bị mục tiêu và phạm vi crawl

Trước khi chạy crawler, hãy xác định câu hỏi cần trả lời. Mỗi mục tiêu có thể cần phạm vi và dữ liệu khác nhau.

Ví dụ:

- Trang sản phẩm chủ lực có nhận đủ liên kết từ danh mục và bài hướng dẫn không?
- Có trang quan trọng nào nằm sâu hơn mức mong muốn không?
- Có URL trong sitemap nhưng không có inlinks không?
- Các bài trong cùng một cụm chủ đề có liên kết qua lại hợp lý không?
- Menu hoặc footer đang tạo quá nhiều liên kết lặp đến trang ít quan trọng không?
- Liên kết nội bộ có trỏ đến redirect, 404 hoặc URL canonical không nhất quán không?

### Xác định domain và vùng cần crawl

Ghi rõ:

- Host chính và các host phụ có thuộc cùng phạm vi phân tích không.
- Có cần crawl subdomain như blog, help hoặc shop không.
- Có cần bao gồm HTTP/HTTPS, www/non-www và các biến thể host để phát hiện redirect không.
- Những thư mục hoặc loại URL nào nằm ngoài phạm vi.
- Website có môi trường staging hoặc khu vực đăng nhập cần loại trừ không.

Không mặc định mọi subdomain đều có cùng kiến trúc hoặc quyền quản trị. Xác nhận phạm vi trước khi đưa dữ liệu vào cùng một đồ thị.

### Chọn seed URLs

Seed là các URL crawler dùng làm điểm bắt đầu. Có thể kết hợp:

- Trang chủ.
- Trang danh mục cấp cao.
- Trang chủ đề hoặc trung tâm hỗ trợ.
- Sitemap XML.
- Danh sách URL quan trọng từ CMS.
- URL đang có traffic hoặc chuyển đổi từ dữ liệu phân tích.

Chỉ crawl từ trang chủ có thể bỏ sót các URL không được liên kết từ điểm bắt đầu. Đưa sitemap hoặc danh sách URL vào crawl giúp tìm thêm URL, nhưng cần giữ lại thông tin nguồn phát hiện để phân biệt URL được tìm qua liên kết với URL chỉ có trong sitemap/list.

### Cấu hình crawler

Trước khi chạy, kiểm tra:

- User-agent và chế độ crawl.
- Có tuân thủ robots.txt và chính sách truy cập của website không.
- Có bật render JavaScript khi website cần để tạo liên kết không.
- Có giới hạn tốc độ và số luồng để tránh gây tải không cần thiết cho máy chủ không.
- Có cấu hình canonical, redirect, tham số và URL cần bỏ qua không.
- Có giới hạn độ sâu, số URL hoặc thời gian phù hợp không.
- Có cần crawl riêng mobile hoặc template đặc biệt không.

Không vượt qua xác thực, giới hạn truy cập hoặc cơ chế bảo vệ mà không có quyền. Nếu crawl website đang hoạt động, chọn tốc độ hợp lý và phối hợp với đội kỹ thuật khi quy mô lớn.

### HTML crawl và JavaScript rendering

Một số website tạo menu, nội dung hoặc liên kết bằng JavaScript. Crawl HTML ban đầu có thể không thấy những liên kết chỉ xuất hiện sau khi render. Nếu phát hiện thiếu URL hoặc link so với trải nghiệm trình duyệt, hãy kiểm tra bằng chế độ render và so sánh kết quả.

Render JavaScript có thể tốn tài nguyên và làm crawl chậm hơn. Không cần bật cho mọi lần crawl nếu website cung cấp liên kết HTML có thể thu thập và câu hỏi phân tích không đòi hỏi render.

## 4. Thu thập dữ liệu cần thiết

Một bộ dữ liệu crawl phục vụ phân tích liên kết thường có hai bảng chính: dữ liệu URL (nodes) và dữ liệu liên kết (edges).

### Bảng URL

Các trường hữu ích:

| Trường | Ý nghĩa |
|---|---|
| URL | Địa chỉ được crawl hoặc phát hiện |
| Final URL | URL sau khi theo redirect |
| Status code | Mã phản hồi HTTP |
| Content type | HTML, PDF, hình ảnh hoặc loại tài nguyên khác |
| Indexability | Trạng thái có thể được lập chỉ mục theo quy tắc crawler nhận diện |
| Canonical | URL canonical được khai báo hoặc URL được crawler chọn theo cấu hình |
| Title / H1 | Thông tin nhận diện nội dung |
| Page type | Nhóm trang như danh mục, sản phẩm, bài viết, hỗ trợ |
| Crawl depth | Độ sâu từ seed trong lần crawl |
| Inlinks | Tổng số liên kết nội bộ đi vào theo cách đếm của công cụ |
| Unique inlinks | Số trang nguồn duy nhất |
| Outlinks | Tổng số liên kết nội bộ đi ra |
| Unique outlinks | Số URL đích duy nhất |
| Discovery source | Link, sitemap, list hoặc nguồn phát hiện khác |

### Bảng liên kết

Mỗi dòng nên đại diện cho một liên kết hoặc một cặp URL nguồn–đích tùy mục tiêu:

| Trường | Ý nghĩa |
|---|---|
| Source URL | Trang đặt liên kết |
| Destination URL | URL đích trong thuộc tính href hoặc kết quả trích xuất |
| Final destination | URL cuối sau redirect nếu công cụ cung cấp |
| Anchor text | Văn bản neo |
| Link location | Vị trí như nội dung chính, breadcrumb, menu, footer hoặc sidebar |
| Link type | HTML link, image link hoặc loại khác |
| Follow attribute | rel như nofollow, sponsored hoặc ugc nếu có |
| Source page type | Loại trang nguồn |
| Destination page type | Loại trang đích |

Giữ lại dữ liệu link instance nếu cần kiểm tra vị trí hoặc anchor. Khi phân tích số trang nguồn duy nhất, hãy tạo thêm góc nhìn theo cặp source–destination đã chuẩn hóa.

### Các nguồn dữ liệu bổ sung

- Sitemap XML: danh sách URL website muốn công cụ tìm kiếm biết đến.
- Google Search Console: trang và truy vấn có hiển thị, dữ liệu lập chỉ mục và kiểm tra URL.
- Analytics: URL có người dùng truy cập và hành động.
- Log máy chủ: yêu cầu thực tế của bot và người dùng ở tầng máy chủ, tùy khả năng ghi log.
- CMS: loại trang, danh mục cha, trạng thái xuất bản và quan hệ nội dung.
- Danh sách landing page hoặc URL chuyển đổi: xác định trang có giá trị kinh doanh.

Mỗi nguồn có phạm vi khác nhau. Sitemap không chứng minh URL có inlinks; analytics không chứng minh crawler có thể đi đến URL; log chỉ cho biết yêu cầu đã xảy ra trong khoảng log có sẵn. Cần ghi rõ thời gian và giới hạn dữ liệu.

## 5. Chuẩn hóa URL trước khi phân tích

Nếu URL chưa được chuẩn hóa, một trang có thể bị đếm thành nhiều nút khác nhau. Điều này làm sai inlinks, depth và sơ đồ website.

### Các biến thể cần nhận diện

- HTTP và HTTPS.
- www và non-www.
- Chữ hoa và chữ thường trong path ở máy chủ phân biệt hoa thường.
- Slash cuối URL.
- Tham số theo dõi như utm.
- Tham số lọc, sắp xếp, phân trang và biến thể phiên.
- Fragment sau dấu #.
- URL mã hóa ký tự.
- Redirect chain.
- URL canonical khác với URL đang crawl.

Không xóa mọi query parameter một cách máy móc. Một số tham số tạo nội dung khác có ý nghĩa; số khác chỉ thay đổi cách hiển thị hoặc theo dõi. Cần quy tắc dựa trên cách website hoạt động.

### Phân biệt URL được crawl với URL chuẩn

Lưu ít nhất ba khái niệm khi có thể:

1. URL nguồn được phát hiện trong liên kết.
2. URL cuối sau khi theo redirect.
3. URL canonical được khai báo hoặc được công cụ tìm kiếm chọn.

Ví dụ, một liên kết có thể trỏ đến /san-pham/model-a?utm_source=menu, URL này trả redirect hoặc khai báo canonical về /san-pham/model-a/. Khi phân tích trang đích, cần biết liên kết đang dẫn đến URL nào và trang chuẩn thực sự là URL nào.

### Quy tắc chuẩn hóa phải nhất quán

Tạo một quy tắc chuẩn hóa và áp dụng cho cả bảng URL, bảng liên kết, sitemap, analytics và danh sách URL quan trọng. Giữ bản URL gốc để có thể truy vết. Không ghi đè dữ liệu gốc bằng giá trị đã chuẩn hóa.

## 6. Đánh giá inlinks và outlinks

### Phân tích inlinks

Với mỗi URL, xem xét:

- Tổng số link instances.
- Số trang nguồn duy nhất.
- Loại trang nguồn đang liên kết.
- Vị trí liên kết: nội dung chính, breadcrumb, menu, footer hoặc sidebar.
- Anchor text và ngữ cảnh xung quanh.
- Tình trạng URL nguồn và URL đích.
- Mức độ liên quan giữa trang nguồn và trang đích.

Trang sản phẩm có 300 link instances từ menu và footer toàn site nhưng chỉ có 2 trang nội dung liên quan liên kết đến có thể cần được đánh giá khác với trang nhận 30 liên kết ngữ cảnh từ các bài hướng dẫn và danh mục liên quan.

### Phân tích outlinks

Outlinks cho biết một trang đang dẫn người dùng đến những nơi nào. Kiểm tra:

- Trang có dẫn đến bước tiếp theo hợp lý không?
- Các liên kết có liên quan đến nội dung và nhiệm vụ không?
- Trang quan trọng có đường dẫn đến danh mục, sản phẩm hoặc hỗ trợ không?
- Có nhiều liên kết đến URL lỗi, redirect hoặc phiên bản không chuẩn không?
- Có quá nhiều liên kết lặp hoặc liên kết không cần thiết làm khó tìm nội dung chính không?

Số outlinks cao không tự động là vấn đề. Một trang danh mục lớn có thể cần nhiều liên kết sản phẩm; một hướng dẫn theo bước có thể chỉ cần một số ít liên kết liên quan.

### Unique inlinks quan trọng như thế nào?

Unique inlinks cho biết có bao nhiêu trang nguồn riêng biệt đang giới thiệu đến URL đích. Đây thường là góc nhìn tốt hơn để đánh giá độ bao phủ liên kết giữa các trang, nhưng vẫn cần xem chất lượng và ngữ cảnh.

Không nên coi tất cả nguồn là tương đương. Một liên kết trong nội dung chính từ trang có chủ đề liên quan có thể hữu ích hơn một liên kết lặp trong footer toàn site. Tuy vậy, cũng không nên bỏ qua điều hướng template vì menu và breadcrumb giúp người dùng đi lại trong kiến trúc website.

### Anchor text

Anchor text nên mô tả nội dung trang đích và phù hợp với câu xung quanh liên kết. Khi phân tích, tìm:

- Anchor trống hoặc không mô tả.
- Nhiều liên kết cùng dùng một anchor không tự nhiên.
- Anchor nói về một chủ đề nhưng trang đích không đáp ứng.
- Liên kết hình ảnh thiếu alt phù hợp khi ảnh là nội dung liên kết.
- Anchor chung chung như “xem thêm” mà không có ngữ cảnh đủ rõ.

Không cần buộc mọi liên kết đến một URL dùng một từ khóa chính xác. Anchor cần tự nhiên, hữu ích và mô tả đúng điểm đến.

## 7. Đánh giá click depth và khả năng tiếp cận

### Đọc phân bố độ sâu

Có thể nhóm URL theo các mức depth để hiểu trang đang tập trung ở đâu:

| Nhóm depth | Câu hỏi phân tích |
|---|---|
| 0 | Những URL seed nào được chọn làm điểm bắt đầu? |
| 1 | Các trang cấp cao có phản ánh đúng danh mục và chủ đề chính không? |
| 2–3 | Người dùng có thể đến các trang quan trọng qua một số bước hợp lý không? |
| 4 trở lên | Có trang quan trọng nào bị chôn sâu do thiếu liên kết hoặc cấu trúc phân cấp không? |
| Không xác định | URL chỉ được tìm qua sitemap/list, bị chặn, lỗi hoặc không có đường đi từ seed? |

Các ngưỡng chỉ là nhóm để xem xét, không phải quy tắc xếp hạng. Một trang tài liệu chuyên biệt có thể nằm sâu hơn nhưng vẫn có đường dẫn tốt từ trang liên quan. Một trang quan trọng về doanh thu thường cần dễ tìm hơn.

### Độ sâu thấp không luôn đồng nghĩa với kiến trúc tốt

Nếu mọi trang đều được liên kết trực tiếp từ trang chủ, depth có thể thấp nhưng điều hướng sẽ rối, menu quá lớn và quan hệ chủ đề không rõ. Mục tiêu là độ sâu hợp lý cùng với nhóm trang và đường dẫn có ý nghĩa.

### Nhiều đường đi đến một trang

Một URL có thể được tiếp cận từ danh mục, bài hướng dẫn, breadcrumb và trang hỗ trợ. Hãy xem cả số đường đi và chất lượng của chúng. Đường đi thay thế có thể giúp người dùng đến trang theo nhiều ngữ cảnh; nhưng quá nhiều liên kết trùng lặp không có giá trị có thể làm giao diện phức tạp.

### Trang không có đường đi từ seed

Nếu URL được cung cấp qua sitemap nhưng không có đường đi từ các seed, kiểm tra:

- URL có bị orphan do thiếu liên kết nội bộ không?
- Trang có bị chặn hoặc không thể render không?
- Trang có nằm ngoài phạm vi crawl không?
- Có redirect hoặc canonical khiến URL bị hợp nhất không?
- Trang có thực sự cần được xuất bản và có giá trị độc lập không?

## 8. Phát hiện trang mồ côi và cụm nội dung bị cô lập

### Kết hợp nhiều nguồn để tìm orphan

Một cách thực tế là đối chiếu:

1. URL trong crawl từ trang chủ và các seed điều hướng.
2. URL trong sitemap.
3. URL trong CMS hoặc danh sách nội dung đang xuất bản.
4. URL có traffic hoặc landing session trong analytics.
5. URL xuất hiện trong log máy chủ hoặc dữ liệu Search Console.

Các trường hợp:

| Tình trạng | Diễn giải cần kiểm tra |
|---|---|
| Có trong crawl và có inlinks | Có đường đi nội bộ trong phạm vi crawl |
| Có trong sitemap nhưng không có inlinks | Có thể là orphan hoặc chưa được liên kết từ seed |
| Có trong analytics nhưng không có inlinks | Người dùng có thể đến từ bookmark, external link, email hoặc chiến dịch |
| Có trong log bot nhưng không có inlinks | Bot có thể tìm thấy qua sitemap, backlink hoặc nguồn khác |
| Có trong CMS nhưng không crawl, không sitemap | Có thể là nội dung chưa xuất bản, bị chặn, lỗi hoặc không được liên kết |

Đừng tự động thêm liên kết đến mọi orphan. Một URL cũ, bản nháp, trang tìm kiếm nội bộ, trang lọc vô giá trị hoặc trang xác nhận giao dịch có thể không cần xuất hiện trong kiến trúc công khai.

### Cụm nội dung bị cô lập

Một cụm nội dung bị cô lập (isolated cluster) là nhóm trang có nhiều liên kết nội bộ bên trong nhưng ít hoặc không có đường kết nối đến các phần quan trọng khác của website. Ví dụ, một nhóm bài blog liên kết với nhau nhưng không có đường dẫn đến danh mục hoặc trang dịch vụ liên quan.

Hãy tìm:

- Nhóm URL có inlinks chủ yếu đến từ chính nhóm đó.
- Cụm không có liên kết từ trang chủ đề hoặc danh mục cấp cao.
- Trang hub không dẫn đến các bài chuyên sâu hoặc ngược lại.
- Nội dung hỗ trợ không kết nối đến sản phẩm hoặc quy trình cần thiết.

Một cụm nội dung riêng biệt có thể là chủ ý, ví dụ trung tâm tài liệu cho khách hàng đăng nhập. Cần xem mục tiêu và quyền truy cập trước khi kết luận cấu trúc bị lỗi.

## 9. Đọc sơ đồ phân cấp và đồ thị website

### Sơ đồ phân cấp (site hierarchy)

Sơ đồ phân cấp cho biết cách website tổ chức trang theo cấp hoặc nhóm. Ví dụ:

~~~text
Trang chủ
├── Danh mục: Máy lọc nước
│   ├── Danh mục con: Máy lọc RO
│   │   ├── Sản phẩm: Model A
│   │   └── Sản phẩm: Model B
│   └── Danh mục con: Máy lọc Nano
├── Chủ đề: Hướng dẫn chọn máy
│   ├── Công nghệ lọc
│   ├── Chọn công suất
│   └── Chi phí thay lõi
└── Hỗ trợ
    ├── Hướng dẫn thay lõi
    └── Chính sách bảo hành
~~~

Sơ đồ này thể hiện quan hệ nội dung và điều hướng dự kiến. Nó không bắt buộc phải trùng với thư mục URL. Một bài hướng dẫn có thể liên kết đến nhiều danh mục và sản phẩm dù URL nằm trong /kien-thuc/.

### Đồ thị liên kết (link graph)

Đồ thị liên kết thể hiện đường đi thực tế giữa các URL. Khác với sơ đồ cây, một trang có thể nhận cạnh từ nhiều nhóm và dẫn đến nhiều nhóm. Đồ thị hữu ích để nhận diện:

- Trang hub nhận liên kết từ nhiều cụm.
- Trang quan trọng có ít nguồn liên kết.
- Cụm URL kết nối yếu với phần còn lại.
- Trang có nhiều outlinks nhưng ít inlinks.
- Đường đi bất thường qua redirect hoặc URL không chuẩn.

### Chọn mức chi tiết phù hợp

Không nên vẽ toàn bộ hàng trăm nghìn URL trong một sơ đồ duy nhất. Có thể tạo các góc nhìn:

- Toàn website theo nhóm thư mục hoặc page type.
- Một cụm chủ đề.
- Một nhóm danh mục và sản phẩm.
- Các URL quan trọng có depth cao.
- Các trang orphan và nhóm liên quan.
- Các URL lỗi hoặc redirect được nhiều trang liên kết đến.

Sơ đồ cần có chú giải, ngày crawl, phạm vi và quy tắc nhóm để người xem hiểu ý nghĩa.

## 10. Các chỉ số nâng cao và cách diễn giải

Ngoài inlinks, outlinks và depth, có thể dùng một số chỉ số đồ thị để phát hiện cấu trúc.

### In-degree và out-degree

- **In-degree:** số cạnh đi vào một nút.
- **Out-degree:** số cạnh đi ra từ một nút.

Nếu đếm theo link instances, một cặp URL có thể tạo nhiều cạnh song song; nếu đếm theo cặp URL duy nhất, mỗi cặp chỉ tạo một cạnh. Cần ghi rõ phương pháp.

### Centrality

Các chỉ số centrality giúp nhận diện nút có vai trò đặc biệt trong đồ thị:

- Degree centrality: dựa trên số liên kết vào/ra.
- Betweenness centrality: đo mức một nút nằm trên nhiều đường đi ngắn nhất giữa các nút khác.
- Closeness centrality: ước lượng mức gần của một nút đến các nút khác theo đường đi.

Các chỉ số này cần được dùng cẩn thận. Một trang có centrality cao trong đồ thị crawl không tự động là trang quan trọng về kinh doanh hoặc SEO. Menu toàn site có thể làm một số URL trông rất nổi bật. Luôn kết hợp với page type, mục tiêu, vị trí liên kết và dữ liệu người dùng.

### Internal PageRank hoặc điểm phân phối liên kết mô phỏng

Một số công cụ tính điểm dựa trên mô hình dòng liên kết hoặc PageRank nội bộ để ước tính mức độ kết nối tương đối. Kết quả phụ thuộc thuật toán, seed, cách xử lý link lặp, nofollow, canonical và cấu hình crawl.

Không coi điểm do công cụ cung cấp là PageRank thật của Google hoặc số đo trực tiếp lượng ranking signal. Dùng nó như một tín hiệu so sánh tương đối trong cùng mô hình và kiểm tra lại bằng dữ liệu khác.

### Phân bố liên kết theo nhóm trang

Tổng hợp theo page type hoặc thư mục có thể trả lời:

- Trang sản phẩm nhận bao nhiêu unique inlinks từ danh mục?
- Bài viết chủ đề có liên kết đến các trang chuyển đổi phù hợp không?
- Trang hỗ trợ có nhận liên kết từ trang sản phẩm liên quan không?
- Nhóm URL quan trọng có nhiều trang nguồn bị giới hạn trong một cụm nhỏ không?
- Trang danh mục có dẫn đến sản phẩm còn hoạt động không?

Phân bố theo nhóm thường dễ chuyển thành hành động hơn một bảng xếp hạng hàng nghìn URL.

## 11. Phân biệt liên kết điều hướng và liên kết theo ngữ cảnh

### Liên kết điều hướng

Bao gồm menu chính, menu phụ, breadcrumb, sidebar và footer. Các liên kết này giúp người dùng hiểu vị trí và di chuyển giữa các khu vực.

Ưu điểm:

- Duy trì đường đi nhất quán.
- Hỗ trợ truy cập nhanh đến khu vực quan trọng.
- Có thể giúp crawler khám phá cấu trúc.

Điểm cần kiểm tra:

- Menu có quá dài hoặc chứa quá nhiều nhóm không?
- Tên mục có dễ hiểu không?
- Breadcrumb có phản ánh quan hệ hợp lý không?
- Liên kết footer có lặp quá nhiều trang ít quan trọng không?

### Liên kết theo ngữ cảnh

Liên kết theo ngữ cảnh xuất hiện trong phần nội dung và liên quan trực tiếp đến điều đang được giải thích. Ví dụ, bài “cách chọn công suất” dẫn đến danh mục máy phù hợp; trang model dẫn đến hướng dẫn thay lõi đúng model.

Loại liên kết này giúp người đọc chuyển sang bước tiếp theo trong đúng ngữ cảnh. Khi phân tích, nên tách nó khỏi link template để biết trang có được hỗ trợ bởi nội dung liên quan hay chỉ nhận liên kết lặp từ layout.

### Không tối ưu bằng cách nhồi liên kết

Không thêm liên kết chỉ để tăng số inlinks. Một liên kết tốt cần:

- Đưa người đọc đến thông tin thực sự liên quan.
- Có anchor text mô tả đúng điểm đến.
- Được đặt ở vị trí tự nhiên và hữu ích.
- Trỏ đến URL hoạt động, chuẩn và phù hợp.
- Không tạo trải nghiệm rối hoặc cạnh tranh với hành động chính.

## 12. Ưu tiên vấn đề từ dữ liệu crawl

Sau khi có bảng URL, bảng liên kết và sơ đồ, hãy xếp vấn đề theo tác động và công sức.

### Nhóm vấn đề thường gặp

| Phát hiện | Rủi ro hoặc hệ quả có thể có | Hành động điều tra |
|---|---|---|
| Trang quan trọng có 0 unique inlinks | Khó tìm thấy qua điều hướng nội bộ | Xác nhận URL còn cần thiết, rồi tìm trang nguồn phù hợp để liên kết |
| Trang quan trọng có depth cao | Người dùng phải đi qua nhiều bước | Kiểm tra phân cấp, hub, breadcrumb và liên kết từ trang gần |
| Inlinks chủ yếu đến từ footer/menu | Thiếu đường dẫn theo ngữ cảnh | Bổ sung liên kết từ danh mục hoặc nội dung liên quan nếu hữu ích |
| Nhiều link trỏ đến redirect | Tạo bước trung gian và khó quản lý URL | Cập nhật href về URL đích chuẩn khi phù hợp |
| Nhiều link trỏ đến 404 | Đường đi bị gãy | Sửa hoặc xóa liên kết; chọn trang thay thế chỉ khi tương đương |
| Cụm nội dung ít kết nối ra ngoài | Người đọc khó đi đến sản phẩm hoặc nội dung liên quan | Thêm liên kết hub hoặc liên kết theo nhiệm vụ |
| Trang ít giá trị có inlinks rất lớn | Điều hướng có thể phân bổ sự chú ý không hợp lý | Kiểm tra link template, bộ lọc và vai trò URL |
| URL lọc tạo nhiều nút gần giống | Đồ thị phình to và phân tích khó | Chuẩn hóa, nhóm hoặc loại khỏi phân tích theo quy tắc đã định |

### Ma trận ưu tiên đơn giản

Có thể chấm từ 1 đến 5 cho:

- Tầm quan trọng của trang đích với người dùng và kinh doanh.
- Mức độ nghiêm trọng của vấn đề liên kết.
- Độ tin cậy của bằng chứng.
- Phạm vi URL hoặc người dùng bị ảnh hưởng.
- Công sức triển khai.

Một công thức tham khảo:

~~~text
Điểm ưu tiên =
  (Tầm quan trọng × Mức độ vấn đề × Độ tin cậy × Phạm vi)
  / Công sức
~~~

Điểm chỉ giúp sắp xếp backlog. Lỗi liên kết đến trang đăng nhập hoặc nội dung riêng tư có thể cần xử lý theo yêu cầu bảo mật; không nên chỉ dựa vào điểm SEO.

## 13. Quy trình phân tích crawl và sơ đồ website

Có thể thực hiện theo các bước:

1. **Xác định câu hỏi:** chọn mục tiêu như orphan, depth, inlinks hoặc liên kết đến URL lỗi.
2. **Chốt phạm vi:** domain, subdomain, thư mục, loại URL và môi trường.
3. **Chọn seed:** trang chủ, hub, sitemap và danh sách URL quan trọng.
4. **Cấu hình crawler:** user-agent, robots, JavaScript, tốc độ, tham số và giới hạn.
5. **Chạy crawl:** lưu ngày giờ, cấu hình và file xuất.
6. **Thu thập nguồn bổ sung:** sitemap, CMS, analytics, Search Console và log nếu có.
7. **Chuẩn hóa URL:** phân biệt URL gốc, URL cuối và canonical.
8. **Tạo bảng nodes và edges:** ghép dữ liệu trang với dữ liệu liên kết.
9. **Tính chỉ số:** inlinks, unique inlinks, outlinks, depth, orphan và nhóm trang.
10. **Vẽ sơ đồ:** chọn góc nhìn theo site, cụm chủ đề hoặc nhóm URL.
11. **Đối chiếu thủ công:** kiểm tra URL quan trọng và các bất thường trong trình duyệt/crawl.
12. **Đề xuất thay đổi:** ghi URL nguồn, URL đích, lý do và người phụ trách.
13. **Triển khai và crawl lại:** so sánh trước/sau bằng cùng phạm vi và cấu hình khi có thể.
14. **Theo dõi:** kiểm tra crawl, index, hành vi và hiệu suất theo thời gian.

## 14. Ví dụ: phân tích liên kết của website bán máy lọc nước

Giả sử website có các nhóm URL:

- Trang chủ.
- Danh mục máy lọc nước.
- Danh mục con RO và Nano.
- Trang chi tiết model A, B và C.
- Bài chủ đề về công nghệ lọc, chọn công suất và chi phí thay lõi.
- Trang hỗ trợ thay lõi và bảo hành.

Sau một đợt crawl từ trang chủ, nhóm phát hiện:

| URL / nhóm trang | Unique inlinks | Depth | Phát hiện |
|---|---:|---:|---|
| /may-loc-nuoc/ | 18 | 1 | Nhận liên kết từ menu và trang chủ |
| /may-loc-nuoc/ro/ | 7 | 2 | Có liên kết từ danh mục cha và bài hướng dẫn |
| /san-pham/model-a/ | 3 | 3 | Có từ danh mục và hai bài liên quan |
| /san-pham/model-b/ | 1 | 4 | Chỉ có một liên kết từ trang phân trang sâu |
| /kien-thuc/chi-phi-thay-loi/ | 0 | Không tìm thấy từ seed | Có trong sitemap nhưng không có inlinks trong crawl |
| /ho-tro/thay-loi-model-a/ | 2 | 4 | Có liên kết từ model A nhưng chưa có từ trung tâm hỗ trợ |

Các số liệu trên là dữ liệu giả định để minh họa, không phải kết quả crawl thực tế.

### Diễn giải

- Danh mục chính có đường dẫn cấp cao, phù hợp với vai trò khám phá.
- Model B có ít nguồn liên kết và depth lớn hơn Model A. Cần kiểm tra xem model B có quan trọng và đang bán không; nếu có, có thể bổ sung liên kết từ danh mục, bộ so sánh hoặc bài liên quan.
- Bài chi phí thay lõi có trong sitemap nhưng không có inlinks. Cần xác minh trang có giá trị độc lập, còn cập nhật và phù hợp không. Nếu có, thêm liên kết từ trang chủ đề hoặc các trang model; nếu không, cân nhắc hợp nhất hoặc xử lý phù hợp.
- Hướng dẫn thay lõi Model A đã có đường từ trang sản phẩm nhưng có thể dễ tìm hơn nếu được liên kết từ trung tâm hỗ trợ hoặc trang hướng dẫn sử dụng.

### Đề xuất thay đổi

1. Thêm liên kết từ bài “chi phí thay lõi” đến các trang model có thông tin chi phí tương ứng.
2. Bổ sung một mục “Hướng dẫn và hỗ trợ” trên trang model A để dẫn đến hướng dẫn thay lõi và bảo hành.
3. Liên kết model B từ danh mục và trang so sánh nếu sản phẩm vẫn còn bán và phù hợp.
4. Thêm bài chi phí thay lõi vào hub chủ đề nếu nội dung có giá trị và đã xác minh dữ liệu.
5. Kiểm tra lại anchor text, URL đích, canonical và trạng thái HTTP.

### Kiểm tra sau triển khai

Chạy lại crawl với cùng seed, phạm vi và cấu hình. So sánh:

- Unique inlinks của các trang mục tiêu.
- Depth từ seed.
- Link instances và vị trí liên kết.
- Số liên kết trỏ đến redirect hoặc lỗi.
- Sự kết nối giữa các nhóm trang.
- Trải nghiệm người dùng khi thực hiện hành trình từ hướng dẫn đến model và hỗ trợ.

Không kết luận thay đổi đã cải thiện thứ hạng chỉ vì số inlinks tăng. Cần theo dõi thêm crawl/index, lượt hiển thị, lượt nhấp và hành vi phù hợp với mục tiêu.

## 15. Mẫu bảng theo dõi và báo cáo

### Bảng URL (node inventory)

| URL chuẩn | Page type | Indexability | Status | Depth | Inlinks | Unique inlinks | Outlinks | Unique outlinks | Discovery |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| URL A | Category | Indexable | 200 | 1 | 24 | 12 | 80 | 55 | Crawl + sitemap |
| URL B | Product | Indexable | 200 | 3 | 8 | 5 | 16 | 12 | Crawl |
| URL C | Article | Indexable | 200 | — | 0 | 0 | 9 | 7 | Sitemap |

Các dòng và số liệu là ví dụ minh họa. Trường depth có thể không xác định nếu URL không được tìm thấy từ seed.

### Bảng liên kết (edge inventory)

| Source URL | Destination URL | Anchor | Vị trí | Destination status | Ghi chú |
|---|---|---|---|---:|---|
| Danh mục RO | Model A | Máy lọc nước Model A | Nội dung chính | 200 | Liên kết sản phẩm |
| Model A | Hướng dẫn thay lõi | Hướng dẫn thay lõi Model A | Hỗ trợ | 200 | Liên kết theo nhiệm vụ |
| Bài công nghệ | Danh mục RO | Xem máy lọc RO | Nội dung chính | 200 | Liên kết đến danh mục |

### Mẫu báo cáo phát hiện

| Trường | Nội dung |
|---|---|
| Finding ID | Mã phát hiện |
| Ngày crawl | Ngày và giờ thu thập |
| Crawl scope | Host, thư mục, seed và cấu hình |
| URL hoặc nhóm URL | Phạm vi bị ảnh hưởng |
| Bằng chứng | Inlinks, unique sources, depth, status, sơ đồ hoặc ví dụ edge |
| Diễn giải | Vì sao cấu trúc hiện tại có thể gây vấn đề |
| Mục tiêu | Trang hoặc hành trình cần hỗ trợ |
| Đề xuất | Thêm, sửa, bỏ hoặc chuyển liên kết |
| Người phụ trách | Người triển khai |
| Mức ưu tiên | Cao, trung bình hoặc thấp |
| Kết quả sau crawl lại | Thay đổi chỉ số và trạng thái |

## 16. Những giới hạn cần nhớ khi đọc dữ liệu crawl

- Crawler chỉ nhìn thấy những gì nó được phép và có thể truy cập trong cấu hình đã chọn.
- Crawl từ trang chủ không phát hiện mọi URL; seed và sitemap ảnh hưởng phạm vi.
- Render JavaScript có thể làm thay đổi tập URL và liên kết phát hiện.
- Robots, xác thực, giới hạn tốc độ và lỗi máy chủ có thể làm dữ liệu thiếu.
- Một URL có trong sitemap không đồng nghĩa nó có liên kết nội bộ hoặc chắc chắn được index.
- Inlinks cao có thể do menu/footer lặp; cần xem unique sources và vị trí.
- Click depth phụ thuộc seed và cách crawler xử lý redirect/canonical.
- Điểm internal PageRank của công cụ không phải số liệu PageRank thực của Google.
- Đồ thị không phản ánh đầy đủ chất lượng nội dung, nhu cầu người dùng hoặc mức quan trọng kinh doanh.
- Một liên kết có thể hữu ích cho người dùng dù không làm thay đổi đáng kể chỉ số đồ thị.

Hãy dùng dữ liệu crawl để tìm câu hỏi và bằng chứng, sau đó kiểm tra hành trình thực tế trong website. Không sửa cấu trúc chỉ để làm đẹp một chỉ số.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ crawl từ trang chủ | Bỏ sót URL không có đường dẫn từ seed | Kết hợp sitemap, hub và danh sách URL quan trọng |
| Coi sitemap là bằng chứng về liên kết nội bộ | Nhầm URL được khai báo với URL có đường đi | Phân biệt nguồn phát hiện và inlinks |
| Đếm link instances như số trang nguồn | Đánh giá quá cao liên kết từ menu/footer | Báo cáo cả tổng liên kết và unique linking pages |
| Xem mọi trang depth cao là lỗi | Xóa bỏ phân cấp hợp lý hoặc nội dung chuyên biệt | Đánh giá vai trò trang và đường đi theo nhiệm vụ |
| Tự động thêm link cho mọi orphan | Tạo liên kết đến trang lỗi thời hoặc ít giá trị | Xác minh mục đích, trạng thái và nhu cầu trước |
| Không chuẩn hóa URL | Một trang bị đếm thành nhiều node | Xây dựng quy tắc chuẩn hóa và giữ URL gốc |
| Bỏ qua JavaScript | Không thấy menu hoặc liên kết được render | So sánh HTML crawl và rendered crawl khi cần |
| Dùng điểm internal PageRank như số liệu Google | Diễn giải quá mức chỉ số của công cụ | Xem đó là mô hình tương đối và đối chiếu nguồn khác |
| Vẽ sơ đồ toàn site quá chi tiết | Khó đọc và không tạo ra quyết định | Tạo sơ đồ theo page type, cụm chủ đề hoặc câu hỏi |
| Chỉ đo lại inlinks sau triển khai | Không biết trải nghiệm hoặc index có cải thiện không | Kết hợp crawl, hành vi, Search Console và KPI kinh doanh |

## 18. Bài tập tự kiểm tra

Một website thương mại điện tử có 5 nhóm trang: trang chủ, danh mục, sản phẩm, bài hướng dẫn và hỗ trợ. Sau crawl, nhóm SEO phát hiện:

- Một bài hướng dẫn có trong sitemap nhưng không có inlinks.
- Một sản phẩm chủ lực có 250 link instances nhưng chỉ có 3 trang nguồn duy nhất.
- Một trang hỗ trợ nằm ở depth 5, chỉ được liên kết từ một bài blog cũ.
- Một nhóm 12 bài viết liên kết qua lại nhưng không có đường đến danh mục hoặc trang sản phẩm liên quan.
- Nhiều liên kết trong menu trỏ đến URL redirect.

Hãy tự trả lời:

1. Cần bổ sung nguồn dữ liệu nào để xác minh orphan và phạm vi ảnh hưởng?
2. Vì sao 250 link instances không đồng nghĩa sản phẩm có 250 nguồn liên kết độc lập?
3. Cần kiểm tra gì trước khi đưa trang hỗ trợ lên vị trí dễ tìm hơn?
4. Nhóm 12 bài viết có nhất thiết là một cấu trúc lỗi không? Cần biết thêm điều gì?
5. Nên sửa các liên kết menu redirect như thế nào?
6. Những chỉ số nào cần so sánh sau khi triển khai?

**Gợi ý đối chiếu:** Đối chiếu crawl với sitemap, CMS, analytics và log để biết URL được phát hiện từ đâu và có người dùng truy cập không. 250 link instances có thể chủ yếu đến từ một vài template hoặc link lặp; cần unique source URLs và vị trí liên kết. Trang hỗ trợ cần được xác minh còn đúng, áp dụng cho model hiện tại và có nhu cầu; sau đó liên kết từ trang sản phẩm, trung tâm hỗ trợ hoặc hub liên quan. Cụm 12 bài chỉ là vấn đề nếu người đọc cần tiếp tục đến danh mục/sản phẩm mà không có đường đi phù hợp; cần hiểu mục tiêu của cụm. Cập nhật href của menu đến URL chuẩn cuối cùng nếu đó là đích đúng, kiểm tra redirect và canonical. Sau triển khai, so sánh unique inlinks, depth, link đến redirect/lỗi, khả năng đi theo hành trình, crawl/index, truy vấn và hành động kinh doanh.

## 19. Ghi nhớ

- Phân tích liên kết cần xem phân bố, nguồn, đích, ngữ cảnh và vai trò trang; tổng số link không đủ.
- Crawl tạo ra ảnh chụp cấu trúc theo seed, phạm vi và cấu hình tại thời điểm thu thập.
- Phân biệt inlinks, outlinks, unique linking pages, click depth và orphan pages.
- Chuẩn hóa URL nhưng luôn giữ dữ liệu gốc để truy vết.
- Kết hợp crawl với sitemap, CMS, analytics, Search Console và log khi phù hợp.
- Dùng sơ đồ phân cấp để hiểu vai trò nội dung và đồ thị để nhìn đường đi thực tế.
- Tách link template khỏi link theo ngữ cảnh khi đánh giá nguồn liên kết.
- Ưu tiên trang quan trọng, đường đi bị gãy và cụm nội dung cô lập dựa trên bằng chứng.
- Crawl lại với cấu hình nhất quán và đo cả kỹ thuật, hành vi lẫn kết quả.

## Tài liệu tham khảo

Các tài liệu dưới đây là hướng dẫn chính thức của Google Search Central và Search Console, hữu ích khi kiểm tra khả năng thu thập dữ liệu, liên kết và URL. Cấu hình crawl cụ thể vẫn phụ thuộc website và công cụ sử dụng:

1. [Google Search Central: Links Best Practices](https://developers.google.com/search/docs/crawling-indexing/links-crawlable) — liên kết có thể thu thập, anchor text và cách tạo đường dẫn hữu ích.
2. [Google Search Central: SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide) — cấu trúc website, điều hướng và liên kết nội bộ.
3. [Google Search Central: Build and Submit a Sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) — vai trò của sitemap trong khám phá URL và giới hạn của sitemap.
4. [Google Search Central: Robots.txt Introduction](https://developers.google.com/search/docs/crawling-indexing/robots/intro) — cách robots.txt kiểm soát việc crawler truy cập URL.
5. [Google Search Central: Consolidate Duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) — canonical và cách hợp nhất tín hiệu URL trùng hoặc tương tự.
6. [Google Search Central: URL Structure Best Practices](https://developers.google.com/search/docs/crawling-indexing/url-structure) — cấu trúc URL và cách quản lý tham số.
7. [Google Search Console Help: Links Report](https://support.google.com/webmasters/answer/9049606) — báo cáo liên kết được Search Console ghi nhận và giới hạn diễn giải.
8. [Google Search Console Help: URL Inspection Tool](https://support.google.com/webmasters/answer/9012289) — kiểm tra trạng thái thu thập dữ liệu và lập chỉ mục của URL.
