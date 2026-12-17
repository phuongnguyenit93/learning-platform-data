# Thiết kế chính sách lập chỉ mục theo loại trang và giá trị sử dụng

Chính sách lập chỉ mục xác định những URL nào trên website nên được công cụ tìm kiếm xem xét đưa vào chỉ mục, URL nào cần được hợp nhất với một phiên bản chuẩn và URL nào nên được loại khỏi kết quả tìm kiếm. Một chính sách tốt giúp tập trung nội dung có giá trị, hạn chế các trang trùng lặp hoặc ít hữu ích và giữ cho tín hiệu kỹ thuật nhất quán giữa canonical, robots directives, sitemap và liên kết nội bộ.

Không nên quyết định index chỉ dựa trên loại URL, độ dài nội dung hoặc số lượt tìm kiếm ước tính. Hai trang cùng thuộc mẫu sản phẩm có thể có giá trị rất khác nhau: một trang sản phẩm có thông tin độc đáo và nhu cầu rõ ràng có thể phù hợp để index; một trang lọc chỉ thay đổi thứ tự sắp xếp có thể không tạo giá trị tìm kiếm riêng. Ngược lại, hai trang thuộc hai template khác nhau vẫn có thể trùng ý định và cần hợp nhất.

Bài học này hướng dẫn cách thiết kế chính sách lập chỉ mục dựa trên nhu cầu người dùng, giá trị độc lập của URL, ý định tìm kiếm, chất lượng nội dung và mục tiêu kinh doanh. Nội dung bao gồm khung quyết định, chính sách theo loại trang, cách phối hợp index/noindex/canonical/robots.txt, quản lý URL động, quy trình triển khai, kiểm tra bằng Search Console và các tình huống thực hành.

## 1. Lập chỉ mục là gì và vì sao cần chính sách?

Lập chỉ mục (indexing) là quá trình công cụ tìm kiếm xử lý nội dung đã thu thập, xác định thông tin và mối quan hệ liên quan, sau đó có thể lưu URL cùng nội dung trong chỉ mục để phục vụ truy vấn.

Một URL được phát hiện hoặc crawl không đồng nghĩa URL đó chắc chắn được index. Hệ thống có thể:
- Chưa crawl URL.
- Crawl nhưng chưa xử lý xong.
- Crawl và quyết định không index.
- Nhận diện URL là bản trùng lặp và chọn một canonical khác.
- Loại URL theo chỉ thị noindex.
- Không truy cập được do lỗi máy chủ hoặc robots policy.
- Giữ URL trong trạng thái chờ đánh giá thêm.

Chủ website không thể buộc công cụ tìm kiếm index mọi URL. Website có thể cung cấp tín hiệu rõ ràng, tạo nội dung hữu ích và tránh những cấu hình gây mâu thuẫn để tăng khả năng hệ thống hiểu đúng ý định của mình.

### 1.1. Vì sao không nên index mọi URL?

Một website có thể tạo nhiều URL từ:
- Trang danh mục và danh mục con.
- Bộ lọc theo màu, kích cỡ, thương hiệu hoặc giá.
- Thứ tự sắp xếp.
- Phân trang.
- Tìm kiếm nội bộ.
- Tham số tracking.
- Session hoặc mã chiến dịch.
- Phiên bản ngôn ngữ.
- Trang in, tải xuống hoặc bản xem trước.
- Trang tài khoản, giỏ hàng và checkout.

Không phải URL nào cũng là một tài nguyên độc lập đáng xuất hiện trong kết quả tìm kiếm. Nếu mọi biến thể đều được mở cho crawl và index, website có thể tạo ra nhiều trang gần giống nhau, làm khó quản trị, phân tán tín hiệu và khiến người dùng gặp nhiều kết quả ít khác biệt.

Chính sách lập chỉ mục giúp xác định:
- Trang nào có giá trị độc lập và nên được xem xét index.
- Trang nào là bản thay thế hoặc trùng lặp của URL khác.
- Trang nào chỉ phục vụ thao tác trong giao diện.
- Trang nào chứa dữ liệu riêng tư hoặc không dành cho tìm kiếm.
- Trang nào đã hết hạn hoặc không còn tài nguyên.
- Trang nào cần giữ để phục vụ người dùng nhưng không cần xuất hiện trên SERP.

### 1.2. Indexing policy không phải danh sách cấm cố định

Một chính sách tốt không chỉ ghi “noindex tất cả trang lọc” hoặc “index tất cả bài viết”. Nó định nghĩa tiêu chí và ngoại lệ.

Ví dụ, trang lọc theo thương hiệu có thể tạo một landing page có nhu cầu tìm kiếm, nội dung mô tả và tập sản phẩm ổn định. Trong khi đó, một tổ hợp lọc theo giá, màu, size và thứ tự sắp xếp có thể chỉ là trạng thái tương tác không cần index.

Vì vậy, chính sách cần phân biệt loại trang, giá trị sử dụng, ý định tìm kiếm, tính độc đáo và trạng thái kỹ thuật.

### 1.3. Mục tiêu của chính sách

Một chính sách lập chỉ mục có thể hướng đến:
- Đưa trang hữu ích và có nhu cầu vào tập URL được xem xét index.
- Hợp nhất các biến thể trùng lặp về URL chuẩn.
- Giữ trang quan trọng có thể crawl và có tín hiệu nhất quán.
- Hạn chế trang mỏng, rỗng, lỗi hoặc không có giá trị tìm kiếm.
- Bảo vệ khu vực riêng tư bằng cơ chế truy cập phù hợp.
- Giảm không gian URL không cần thiết.
- Duy trì trải nghiệm người dùng và khả năng điều hướng.
- Giúp SEO, nội dung, sản phẩm và kỹ thuật dùng cùng một quy tắc.

Không đặt mục tiêu đơn giản là tăng tỷ lệ index. Một website có thể cải thiện chất lượng chỉ mục bằng cách giảm số URL được index trong khi giữ lại các trang quan trọng.

## 2. Phân biệt crawl, indexability và indexing

Để thiết kế chính sách đúng, cần tách các khái niệm thường bị nhầm lẫn.

### 2.1. Discovery

Discovery là khi công cụ tìm kiếm biết URL tồn tại. URL có thể được phát hiện từ:
- Liên kết nội bộ.
- Sitemap XML.
- Liên kết từ website bên ngoài.
- Các URL đã biết có liên quan.
- Những nguồn khác mà công cụ tìm kiếm sử dụng.

Một URL nằm trong sitemap nhưng không có liên kết nội bộ vẫn có thể được phát hiện, nhưng người dùng có thể khó tìm thấy nó trong cấu trúc website.

### 2.2. Crawling

Crawling là khi bot truy cập URL để tải nội dung hoặc tài nguyên. Khả năng crawl phụ thuộc vào:
- robots.txt.
- Máy chủ và mã phản hồi.
- Liên kết có thể thu thập dữ liệu.
- Tài nguyên cần thiết để render.
- Năng lực crawl và nhu cầu crawl.
- Các giới hạn hoặc lỗi kỹ thuật khác.

Nếu URL bị robots.txt chặn, bot không thể tải trang để đọc nội dung hoặc meta robots trên trang đó.

### 2.3. Indexability

Indexability là trạng thái kỹ thuật và nội dung cho phép URL được xem xét đưa vào chỉ mục. Các yếu tố thường cần kiểm tra:
- URL trả về nội dung hợp lệ.
- Không có chỉ thị noindex có hiệu lực.
- Không bị chặn crawl ngoài ý muốn.
- Canonical không trỏ sang URL khác nếu muốn URL này là bản chuẩn.
- Nội dung có thể truy cập và xử lý.
- Không có vấn đề trùng lặp hoặc chất lượng nghiêm trọng.

Indexable chỉ có nghĩa URL đủ điều kiện về mặt tín hiệu để được xem xét; không bảo đảm công cụ tìm kiếm sẽ index.

### 2.4. Indexing

Indexing là quyết định xử lý nội dung và đưa URL hoặc phiên bản canonical vào chỉ mục. Công cụ tìm kiếm có thể chọn một URL khác làm canonical hoặc không index URL dù website đã khai báo indexable.

### 2.5. Ranking

Ranking là việc lựa chọn và sắp xếp kết quả cho một truy vấn. Index không đồng nghĩa có thứ hạng tốt. Trang cần đáp ứng ý định, có nội dung hữu ích, phù hợp thị trường và cạnh tranh được với các kết quả khác.

| Giai đoạn | Câu hỏi | Tín hiệu hoặc công cụ kiểm tra |
|---|---|---|
| Discovery | Bot có biết URL tồn tại không? | Internal links, sitemap, URL Inspection |
| Crawling | Bot có thể truy cập URL không? | robots.txt, server logs, Crawl Stats |
| Indexability | Có chỉ thị hoặc cấu hình ngăn index không? | Meta robots, X-Robots-Tag, canonical |
| Indexing | Google có chọn URL làm bản được index không? | Page Indexing report, URL Inspection |
| Ranking | URL có hiển thị cho truy vấn phù hợp không? | Search Console Performance |

## 3. Khung quyết định: URL có giá trị độc lập hay không?

Điểm bắt đầu của indexing policy là đánh giá giá trị của URL đối với người dùng. Một URL nên được xem xét index khi nó đáp ứng một nhu cầu rõ, cung cấp nội dung có ích và khác biệt đủ so với các URL khác.

### 3.1. Năm câu hỏi cốt lõi

Với mỗi loại URL, hãy trả lời:

1. **Nhu cầu:** Có nhóm người dùng thực sự tìm hoặc cần trang này không?
2. **Giá trị độc lập:** Trang có cung cấp thông tin, lựa chọn hoặc chức năng có ý nghĩa riêng không?
3. **Khác biệt:** Nội dung và ý định có khác đủ so với URL khác không?
4. **Khả năng duy trì:** Website có thể giữ thông tin chính xác, cập nhật và hoạt động không?
5. **Mục tiêu:** Trang có vai trò rõ trong hành trình khách hàng hoặc hệ thống thông tin không?

Nếu câu trả lời cho phần lớn câu hỏi là có, URL có thể phù hợp để index. Nếu trang chỉ là biến thể giao diện, gần như không có nội dung riêng hoặc không phục vụ nhu cầu tìm kiếm, cần cân nhắc canonical, noindex hoặc kiểm soát crawl.

### 3.2. Giá trị tìm kiếm và giá trị sử dụng

Hai loại giá trị có liên quan nhưng không giống nhau.

- **Giá trị tìm kiếm:** trang đáp ứng một truy vấn hoặc nhu cầu có khả năng xuất hiện trên công cụ tìm kiếm.
- **Giá trị sử dụng:** trang giúp người dùng hoàn thành một nhiệm vụ, ngay cả khi không cần xuất hiện trên SERP.

Ví dụ:
- Trang giỏ hàng có giá trị sử dụng cao nhưng không cần index.
- Trang hướng dẫn đổi trả có giá trị sử dụng và có thể có nhu cầu tìm kiếm; tùy nội dung và chiến lược, có thể index.
- Trang lọc sản phẩm có thể giúp người dùng chọn hàng nhưng không phải mọi tổ hợp lọc đều có giá trị tìm kiếm riêng.
- Trang đăng nhập cần hoạt động nhưng phải được bảo vệ bằng xác thực, không dùng index như cơ chế bảo mật.

Không nên loại trang khỏi chỉ mục chỉ vì nó không tạo doanh thu trực tiếp. Nội dung hỗ trợ, chính sách hoặc tài liệu có thể quan trọng với người dùng và thương hiệu.

### 3.3. Đánh giá ý định tìm kiếm

Hãy kiểm tra:
- Người tìm kiếm muốn biết, so sánh, mua, đăng nhập hay thực hiện tác vụ?
- SERP đang ưu tiên loại trang nào?
- Trang có cung cấp đúng định dạng câu trả lời không?
- Một URL khác đã đáp ứng cùng ý định tốt hơn chưa?
- Có cần tách trang cho thị trường, sản phẩm hoặc tình huống khác không?

Nếu nhiều URL cùng nhắm một ý định và không có khác biệt đáng kể, nên xem xét hợp nhất thay vì index tất cả.

### 3.4. Đánh giá tính độc đáo

Tính độc đáo không chỉ là câu chữ khác nhau. Một trang có thể khác vài câu nhưng vẫn phục vụ cùng nhu cầu và cùng tập kết quả. Ngược lại, hai trang có cấu trúc giống nhau vẫn có thể có giá trị riêng nếu chúng đại diện cho sản phẩm, địa điểm hoặc dịch vụ thực sự khác nhau.

Đánh giá:
- Nội dung chính có khác biệt không?
- Dữ liệu hoặc lựa chọn có khác biệt thực chất không?
- Người dùng có lý do để mở cả hai URL không?
- Trang có thể tự trả lời nhu cầu mà không cần ghép với trang khác không?
- Có thể hợp nhất nội dung để tạo tài nguyên tốt hơn không?

### 3.5. Không dùng word count làm ngưỡng index

Không có một số từ tối thiểu áp dụng cho mọi trang. Trang sản phẩm có thông số và lựa chọn rõ ràng có thể hữu ích dù ngắn; bài hướng dẫn phức tạp có thể cần giải thích sâu hơn. Hãy đánh giá mức độ hoàn thành nhiệm vụ, độ chính xác, tính khác biệt và bối cảnh SERP.

## 4. Ma trận quyết định index, noindex, canonical, redirect và 404/410

Các biện pháp này giải quyết vấn đề khác nhau. Chọn sai biện pháp có thể khiến Google không đọc được chỉ thị hoặc hiểu sai URL chuẩn.

| Tình trạng URL | Hướng xử lý thường phù hợp | Mục đích |
|---|---|---|
| Trang độc đáo, hữu ích, muốn xuất hiện trên Search | Cho phép crawl, indexable, canonical phù hợp, đưa vào sitemap | Đề xuất URL chuẩn để index |
| Bản trùng lặp hoặc biến thể tương đương | Canonical đến URL chuẩn; có thể redirect nếu không cần URL biến thể | Hợp nhất tín hiệu |
| Trang cần truy cập nhưng không cần xuất hiện trên Search | Meta robots noindex hoặc X-Robots-Tag | Loại khỏi chỉ mục |
| URL không cần bot truy cập và tạo không gian crawl không cần thiết | Robots.txt sau khi đánh giá | Hạn chế crawl |
| Tài nguyên đã bị xóa, không có bản thay thế phù hợp | HTTP 404 hoặc 410 | Thông báo tài nguyên không còn |
| URL cũ có bản thay thế tương đương | Redirect 301/308 khi thay đổi vĩnh viễn | Chuyển người dùng và tín hiệu đến URL mới |
| Trang riêng tư hoặc tài khoản | Xác thực và kiểm soát truy cập | Bảo vệ nội dung |
| Trang tạm thời chưa sẵn sàng | Đánh giá theo vòng đời; có thể giữ noindex hoặc trả trạng thái phù hợp | Tránh index nội dung chưa hoàn chỉnh |

Không có một quy tắc duy nhất cho mọi tình huống. Cần xem URL còn phục vụ người dùng không, có bản thay thế không và mục tiêu là ngăn crawl, ngăn index hay hợp nhất URL.

### 4.1. Indexable

Một URL indexable thường:
- Trả về nội dung thành công.
- Có thể crawl.
- Không có noindex.
- Có canonical tự tham chiếu hoặc canonical phù hợp với chính URL đó.
- Có nội dung có giá trị.
- Được liên kết và đưa vào sitemap nếu là URL chuẩn muốn index.

Indexable không phải chỉ thị yêu cầu Google index. Đây là trạng thái tín hiệu do website cung cấp.

### 4.2. Noindex

Noindex là chỉ thị yêu cầu công cụ tìm kiếm không đưa trang vào chỉ mục. Có thể khai báo bằng meta robots trong HTML hoặc X-Robots-Tag trong HTTP header.

Ví dụ:

~~~html
<meta name="robots" content="noindex,follow">
~~~

Hoặc trong HTTP header:

~~~http
X-Robots-Tag: noindex
~~~

Để Google đọc noindex, URL phải được crawl. Nếu robots.txt chặn URL, bot không thể truy cập trang để nhìn thấy chỉ thị này.

Noindex phù hợp với trang có thể cần truy cập qua website nhưng không có lý do xuất hiện trên kết quả tìm kiếm, ví dụ trang kết quả tìm kiếm nội bộ, một số trang lọc hoặc trang cảm ơn sau khi gửi biểu mẫu.

### 4.3. Canonical

Canonical là tín hiệu cho biết URL nào là phiên bản chuẩn trong một nhóm trang trùng lặp hoặc rất giống nhau.

Ví dụ:

~~~html
<link rel="canonical" href="https://www.example.com/giay-trail/">
~~~

Canonical không phải lệnh tuyệt đối. Google có thể chọn canonical khác dựa trên nhiều tín hiệu. Hãy kết hợp:
- Canonical.
- Internal links.
- Sitemap.
- Redirect khi cần.
- Nội dung và cấu trúc URL nhất quán.

Không dùng canonical để hợp nhất hai trang có ý định hoặc nội dung khác biệt đáng kể chỉ vì muốn đẩy tín hiệu về một URL.

### 4.4. Robots.txt

Robots.txt kiểm soát bot có được crawl một đường dẫn hay không. Nó không phải cơ chế bảo mật và không bảo đảm URL bị chặn sẽ biến mất khỏi kết quả tìm kiếm.

Nếu URL bị robots.txt chặn nhưng có liên kết từ nơi khác, Google vẫn có thể biết URL tồn tại và trong một số trường hợp hiển thị URL mà không có nội dung mô tả đầy đủ.

### 4.5. Redirect 301/308

Redirect vĩnh viễn phù hợp khi URL đã thay đổi và có một trang thay thế tương đương. Cần cập nhật liên kết nội bộ và sitemap sang URL đích để tránh phụ thuộc redirect.

Không chuyển mọi trang đã xóa về trang chủ hoặc một danh mục không liên quan. Redirect sai đích có thể gây trải nghiệm kém và bị xem như soft 404.

### 4.6. 404 và 410

Trả 404 hoặc 410 khi tài nguyên không còn và không có bản thay thế phù hợp. Không nên để URL đã xóa trả 200 với nội dung rỗng hoặc thông báo không tìm thấy, vì điều đó có thể tạo soft 404.

Không chặn URL bằng robots.txt nếu cần Google nhìn thấy mã 404/410 để xử lý URL đã xóa.

## 5. Chính sách theo loại trang

Chính sách cần được xác định theo template nhưng phải có điều kiện ngoại lệ. Một template có thể chứa cả URL nên index và URL không nên index.

### 5.1. Trang chủ

Trang chủ thường là điểm vào chính và có giá trị điều hướng, thương hiệu. Thông thường:
- Cho phép crawl.
- Indexable.
- Canonical tự tham chiếu.
- Có trong sitemap.
- Liên kết đến các khu vực chính.

Không nên tạo nhiều URL trang chủ chỉ khác tham số tracking hoặc hostname không chuẩn. Chuẩn hóa phiên bản HTTP/HTTPS, www/non-www và slash theo một quy ước nhất quán.

### 5.2. Trang danh mục và trang hub

Trang danh mục hoặc hub thường có thể index nếu:
- Đại diện cho một chủ đề, nhóm sản phẩm hoặc nhu cầu rõ.
- Có nội dung hoặc tập lựa chọn có giá trị.
- Khác biệt với danh mục khác.
- Có thể duy trì thông tin chính xác.
- Được kết nối từ kiến trúc website.

Không nên index hàng loạt danh mục rỗng, danh mục chỉ có một vài sản phẩm trùng lặp hoặc trang danh mục được tạo tự động không có nhu cầu và giá trị riêng.

Với danh mục tạm thời hết sản phẩm, cần xem xét vòng đời:
- Nếu sắp có hàng lại và trang vẫn có thông tin hữu ích, có thể giữ trang.
- Nếu danh mục vĩnh viễn ngừng hoạt động, xem xét redirect đến danh mục thay thế tương đương hoặc trả 404/410.
- Không để trang rỗng trả 200 kéo dài nếu không còn giá trị.

### 5.3. Trang sản phẩm

Trang sản phẩm thường phù hợp để index khi có:
- Sản phẩm thật đang hoặc từng được cung cấp.
- Tên, mô tả, thông số hoặc lựa chọn riêng.
- Giá và tình trạng có thể xác minh khi hiển thị.
- Nội dung giúp người mua ra quyết định.
- URL chuẩn ổn định.

Cần đánh giá riêng các tình huống:
- Sản phẩm tạm hết hàng.
- Sản phẩm đã ngừng bán vĩnh viễn.
- Biến thể có URL riêng.
- Sản phẩm gần giống nhưng có model hoặc thông số khác.
- Sản phẩm chỉ là bản sao từ nhà cung cấp không có thông tin bổ sung.

Không tự động noindex tất cả sản phẩm hết hàng. Nếu sản phẩm có nhu cầu, lịch sử, thông tin và khả năng quay lại, trang vẫn có thể hữu ích. Hãy nêu rõ tình trạng và gợi ý sản phẩm thay thế phù hợp.

### 5.4. Trang biến thể sản phẩm

Một sản phẩm có nhiều màu, size hoặc cấu hình. Cần quyết định:
- Các biến thể chỉ là lựa chọn trên cùng trang.
- Mỗi biến thể có URL riêng nhưng nội dung gần như giống nhau.
- Mỗi biến thể có nhu cầu tìm kiếm và dữ liệu riêng đủ rõ.

Nếu các biến thể không tạo giá trị tìm kiếm độc lập, có thể dùng một URL sản phẩm chuẩn và giữ lựa chọn biến thể qua tham số hoặc state phù hợp. Nếu biến thể có nhu cầu, tồn kho, thông số hoặc hình ảnh riêng đáng kể, cần đánh giá khả năng index riêng và canonical nhất quán.

Không dùng canonical về trang cha một cách máy móc nếu biến thể là tài nguyên độc lập mà người dùng thực sự tìm kiếm.

### 5.5. Bài viết, hướng dẫn và tài liệu

Bài viết phù hợp để index khi:
- Trả lời một câu hỏi hoặc nhu cầu rõ.
- Có nội dung đầy đủ và chính xác.
- Khác biệt với các bài khác.
- Có nguồn và bằng chứng phù hợp.
- Có giá trị lâu dài hoặc được cập nhật khi cần.

Bài viết ngắn không mặc nhiên phải noindex; bài dài cũng không mặc nhiên có giá trị. Nếu nhiều bài cùng trả lời một câu hỏi, cân nhắc hợp nhất hoặc xác định lại ý định.

Tài liệu tải xuống như PDF có thể được index nếu có giá trị độc lập và công khai. Có thể dùng X-Robots-Tag cho tài nguyên không phải HTML khi cần kiểm soát index.

### 5.6. Trang tác giả và hồ sơ chuyên gia

Trang tác giả có thể index nếu cung cấp thông tin thực chất về vai trò, chuyên môn, nội dung đã đóng góp và giúp người đọc xác minh nguồn. Không nên index hàng loạt hồ sơ chỉ có tên tự động hoặc dữ liệu trống.

Nếu website có nhiều tác giả nhưng hồ sơ không có giá trị độc lập, có thể để thông tin tác giả hiển thị trên bài và không tạo trang hồ sơ mỏng.

### 5.7. Trang địa phương

Trang địa phương có thể index khi:
- Có địa điểm hoặc khu vực phục vụ thật.
- Thông tin địa chỉ, giờ hoạt động và dịch vụ chính xác.
- Nội dung hữu ích riêng cho địa điểm đó.
- Có thể xác minh quan hệ với doanh nghiệp.
- Không chỉ thay tên thành phố trong cùng một mẫu nội dung.

Không tạo hàng loạt landing page địa phương với nội dung gần như giống nhau chỉ thay tên tỉnh hoặc quận. Nếu một doanh nghiệp không thực sự phục vụ hoặc có mặt tại khu vực, không tạo trang gây hiểu nhầm.

### 5.8. Trang chính sách và hỗ trợ

Trang chính sách đổi trả, bảo hành, quyền riêng tư hoặc hướng dẫn hỗ trợ có thể hữu ích cho khách hàng và có thể có nhu cầu tìm kiếm. Không nên noindex theo mặc định chỉ vì chúng không phải trang bán hàng.

Hãy đánh giá:
- Người dùng có cần truy cập trước hoặc sau mua không?
- Nội dung có công khai và ổn định không?
- Có thông tin riêng biệt, chính xác không?
- Có bị trùng với trang chính sách khác không?

Trang nội bộ chỉ dành cho nhân viên hoặc khách hàng đã đăng nhập cần cơ chế xác thực phù hợp, không dựa vào noindex để bảo vệ.

### 5.9. Trang đăng nhập, tài khoản, giỏ hàng và checkout

Các trang này thường phục vụ tác vụ cá nhân, không có giá trị tìm kiếm công khai. Có thể dùng noindex nếu cần, nhưng phải kiểm soát truy cập bằng xác thực và quyền phù hợp.

Ví dụ:
- /account/
- /cart/
- /checkout/
- /order-confirmation/

Không đưa các URL này vào sitemap. Không để thông tin đơn hàng hoặc dữ liệu cá nhân có thể truy cập công khai chỉ vì trang có noindex.

### 5.10. Trang tìm kiếm nội bộ

Trang kết quả tìm kiếm nội bộ thường tạo nhiều URL theo từ khóa người dùng nhập và có thể dẫn đến không gian URL vô hạn. Thông thường không cần index hàng loạt kết quả này.

Có thể:
- Đặt noindex cho trang kết quả tìm kiếm nội bộ.
- Hạn chế liên kết crawlable đến những URL truy vấn không cần thiết.
- Không đưa chúng vào sitemap.
- Dùng trang danh mục hoặc landing page biên tập cho chủ đề có nhu cầu tìm kiếm thực sự.

Không nên chặn robots.txt một cách máy móc nếu cần Google đọc noindex. Cần quản lý cả crawl demand và index policy.

### 5.11. Trang phân trang

Trang phân trang có thể giúp người dùng và bot khám phá các mục nằm ở những trang sau. Không nên tự động canonical mọi trang phân trang về trang đầu nếu mỗi trang chứa các sản phẩm hoặc nội dung khác nhau.

Hãy:
- Dùng liên kết href crawlable cho các trang tiếp theo và trước đó.
- Giữ URL ổn định.
- Tránh tạo URL phân trang vô hạn hoặc không hợp lệ.
- Đánh giá giá trị nội dung của từng trang.
- Không dựa vào rel="next" và rel="prev" như tín hiệu lập chỉ mục của Google; Google đã ngừng sử dụng chúng cho mục đích này.
- Có thể để các trang phân trang được crawl để bot khám phá sản phẩm, dù không nhất thiết tất cả phải là landing page SEO ưu tiên.

### 5.12. Trang lọc và faceted navigation

Trang lọc có thể tạo giá trị nếu tổ hợp lọc đáp ứng nhu cầu tìm kiếm cụ thể, có tập kết quả ổn định và nội dung hữu ích. Nhưng số tổ hợp có thể tăng theo cấp số nhân.

Chính sách nên chia:
- **Landing page lọc được chọn:** có nhu cầu, nội dung khác biệt và URL ổn định; có thể index.
- **Tổ hợp lọc thông thường:** phục vụ thao tác nhưng không có giá trị tìm kiếm riêng; cân nhắc noindex hoặc kiểm soát crawl.
- **Thứ tự sắp xếp:** thường không tạo nội dung mới; tránh tạo URL indexable riêng.
- **Tổ hợp rỗng:** không có kết quả; không nên index.
- **Tổ hợp có một vài sản phẩm:** đánh giá tính ổn định và giá trị thực tế, không dựa riêng vào số lượng.

Không tạo danh sách hàng nghìn trang lọc được index chỉ vì có thể sinh URL.

### 5.13. Trang tag, archive và tác giả tự động

Các trang tag hoặc archive có thể hữu ích khi nhóm nội dung rõ và giúp người dùng khám phá. Tuy nhiên, tag tự động, ít bài hoặc trùng với danh mục có thể tạo nhiều trang mỏng.

Cần:
- Giữ tag có ý nghĩa và có nội dung/tập bài đủ giá trị.
- Hợp nhất tag trùng.
- Không index tag rỗng hoặc chỉ chứa một bài nếu không có giá trị riêng.
- Xác định quan hệ giữa archive, category và hub.
- Không tạo tag chỉ để phủ biến thể từ khóa.

### 5.14. Trang chiến dịch và landing page tạm thời

Trang chiến dịch có thể cần index nếu có nhu cầu tìm kiếm và nội dung đủ giá trị. Nếu chỉ phục vụ quảng cáo trả phí hoặc người nhận link trực tiếp, có thể không cần index.

Khi chiến dịch kết thúc:
- Giữ lại nếu nội dung còn hữu ích và có thể cập nhật.
- Redirect nếu có trang thay thế tương đương.
- Trả 404/410 nếu không còn tài nguyên phù hợp.
- Không để trang hết hạn trả 200 với thông tin sai hoặc biểu mẫu không hoạt động.

### 5.15. Trang đa ngôn ngữ và đa khu vực

Mỗi phiên bản ngôn ngữ hoặc khu vực có thể index nếu:
- Có nội dung thực sự dành cho thị trường đó.
- URL riêng, ổn định.
- Canonical phù hợp với chính phiên bản đó.
- Hreflang liên kết các phiên bản tương đương.
- Nội dung, giá, điều kiện và đơn vị phù hợp thị trường.

Không canonical tất cả phiên bản ngôn ngữ về một ngôn ngữ mặc định nếu các bản dịch là nội dung tương đương dành cho người dùng khác nhau. Hreflang và canonical có vai trò khác nhau.

### 5.16. Trang tài nguyên, file và endpoint

PDF, hình ảnh, video hoặc tài nguyên khác có thể được index tùy loại và mục đích. Endpoint API, file JSON nội bộ, bản preview hoặc tài nguyên kỹ thuật thường không cần xuất hiện trong Search.

Có thể dùng:
- X-Robots-Tag cho tài nguyên không phải HTML.
- Quyền truy cập hoặc xác thực cho tài nguyên riêng tư.
- Robots.txt khi thực sự muốn ngăn crawl.
- URL chuẩn và sitemap phù hợp với tài nguyên công khai có giá trị.

Không dựa vào robots.txt để bảo mật file hoặc dữ liệu nhạy cảm.

## 6. Thiết kế chính sách theo template và trạng thái nội dung

Một template có thể sinh nhiều trạng thái. Chính sách nên kết hợp loại trang với vòng đời nội dung.

### 6.1. Ma trận ví dụ

| Loại trang/trạng thái | Index policy đề xuất | Ghi chú |
|---|---|---|
| Trang chủ hoạt động | Indexable | Canonical tự tham chiếu |
| Danh mục có nội dung và sản phẩm | Indexable | URL chuẩn, có liên kết nội bộ |
| Danh mục rỗng tạm thời | Đánh giá theo vòng đời | Giữ nếu có thông tin hữu ích và sắp có hàng |
| Danh mục ngừng vĩnh viễn | Redirect hoặc 404/410 | Chỉ redirect đến trang tương đương |
| Sản phẩm đang bán | Indexable | Nội dung và dữ liệu chính xác |
| Sản phẩm tạm hết hàng | Thường vẫn có thể index | Nêu trạng thái và lựa chọn thay thế |
| Sản phẩm ngừng vĩnh viễn | Redirect hoặc 404/410 | Phụ thuộc có sản phẩm thay thế tương đương |
| URL sort | Thường không index | Chuẩn hóa hoặc kiểm soát URL |
| Landing page lọc có nhu cầu | Có thể index | Chỉ chọn tổ hợp có giá trị riêng |
| Tìm kiếm nội bộ | Thường noindex | Tránh không gian URL vô hạn |
| Giỏ hàng/checkout | Không index | Kiểm soát truy cập và noindex phù hợp |
| Trang cảm ơn | Không index | Không đưa vào sitemap |
| Trang tác giả có hồ sơ thật | Có thể index | Nội dung hồ sơ phải hữu ích |
| Tag rỗng hoặc mỏng | Không index hoặc hợp nhất | Kiểm tra trùng với category |
| Bài viết hữu ích | Indexable | Canonical phù hợp |
| Bản in trùng bài viết | Canonical hoặc noindex tùy cách triển khai | Tránh tạo bản cạnh tranh |
| Trang đăng nhập riêng tư | Bảo vệ bằng xác thực | Không dùng noindex làm bảo mật |

Đây là điểm xuất phát. Cần điều chỉnh theo dữ liệu và hành vi thực tế của website.

### 6.2. Ma trận trạng thái vòng đời

| Trạng thái nội dung | Hướng xử lý |
|---|---|
| Draft/chưa publish | Không công khai; cần xác thực nếu có URL preview |
| Published và hữu ích | Indexable nếu phù hợp mục tiêu tìm kiếm |
| Published nhưng cần rà soát | Đánh giá nội dung; không tự động noindex |
| Temporarily unavailable | Giữ URL nếu có giá trị và sẽ phục hồi; hiển thị trạng thái rõ |
| Permanently discontinued | Redirect tương đương hoặc 404/410 |
| Duplicate | Canonical hoặc redirect |
| Private/internal | Xác thực và kiểm soát quyền truy cập |
| Expired campaign | Giữ, redirect hoặc 404/410 theo giá trị còn lại |

### 6.3. Xác định ngoại lệ có kiểm soát

Mỗi quy tắc template cần mô tả:
- Điều kiện mặc định.
- Ngoại lệ được phép.
- Ai phê duyệt ngoại lệ.
- Trường dữ liệu nào kích hoạt ngoại lệ.
- Cách kiểm tra sau triển khai.
- Ngày rà soát lại.

Không nên để một trường CMS như indexable=true có thể bật index mà không kiểm tra nội dung, canonical, trạng thái URL và nhu cầu thực tế.

## 7. Phối hợp meta robots, X-Robots-Tag, canonical và robots.txt

Các chỉ thị cần được thiết kế như một hệ thống nhất quán.

### 7.1. Meta robots

Với trang HTML, có thể dùng meta robots:

~~~html
<meta name="robots" content="noindex,follow">
~~~

Nếu không có chỉ thị hạn chế, công cụ tìm kiếm thường mặc định có thể index và follow theo quy tắc của nó. Không cần thêm index,follow cho mọi trang chỉ để khẳng định mặc định.

Noindex nên được render trong HTML mà bot có thể truy cập. Với ứng dụng JavaScript, cần kiểm tra HTML được render và không để trạng thái noindex bị thêm hoặc gỡ ngoài ý muốn sau khi hydration.

### 7.2. X-Robots-Tag

HTTP header có thể kiểm soát indexing cho HTML hoặc tài nguyên không phải HTML.

Ví dụ:

~~~http
X-Robots-Tag: noindex
~~~

Phù hợp khi cần áp dụng cho PDF hoặc file tài nguyên. Cần kiểm tra header thực tế qua request, CDN và cache; không chỉ nhìn cấu hình trong ứng dụng.

### 7.3. Robots.txt

Robots.txt điều khiển crawl, không phải chỉ thị index. Khi URL bị chặn:
- Google không thể đọc meta robots trên trang.
- Google không thể đọc canonical trong HTML.
- Nội dung không thể được tải để đánh giá.
- URL vẫn có thể được biết qua liên kết ngoài hoặc nguồn khác.

Vì vậy, nếu cần Google xử lý noindex hoặc canonical, URL phải crawl được.

### 7.4. Canonical và noindex không nên đưa tín hiệu mâu thuẫn

Nếu một URL là bản trùng lặp và muốn hợp nhất về URL chuẩn, canonical thường là tín hiệu phù hợp. Nếu URL cần loại khỏi chỉ mục vì bản thân nó không có giá trị, noindex có thể phù hợp.

Không nên kết hợp canonical trỏ sang URL khác với noindex một cách máy móc mà không xác định mục tiêu. Hai chỉ thị có thể khiến hệ thống khó hiểu URL cần được xử lý như bản trùng hay trang cần loại khỏi chỉ mục.

### 7.5. Xây dựng bảng quy tắc chỉ thị

| Mục tiêu | Robots.txt | Meta/X-Robots | Canonical |
|---|---|---|---|
| Trang chuẩn muốn index | Allow | Không noindex | Self canonical hoặc phù hợp |
| Bản trùng lặp muốn hợp nhất | Allow để bot đọc tín hiệu | Không noindex nếu dùng canonical | Trỏ URL chuẩn |
| Trang cần loại khỏi index nhưng vẫn crawl | Allow | noindex | Thường không cần canonical sang trang khác |
| URL không muốn crawl | Disallow nếu phù hợp | Bot có thể không đọc được | Không dựa vào canonical để xử lý |
| Tài nguyên riêng tư | Xác thực trước | Có thể noindex như tín hiệu phụ | Không phải cơ chế bảo mật |
| Trang đã xóa | Không chặn nếu cần bot thấy 404/410 | Không cần noindex để thay mã lỗi | Không cần canonical |

## 8. Sitemap và internal links phải khớp chính sách index

Sitemap và liên kết nội bộ là hai nguồn tín hiệu quan trọng về cấu trúc URL. Chúng nên nhất quán với chính sách index.

### 8.1. URL nào nên có trong sitemap?

Thông thường chỉ đưa URL:
- Chuẩn và có thể truy cập.
- Trả về trạng thái thành công.
- Không bị noindex.
- Không canonical sang URL khác.
- Có nội dung muốn được xem xét index.
- Thuộc phạm vi hostname của sitemap.

Không đưa URL redirect, 404/410, noindex, bản trùng hoặc tham số không có giá trị riêng.

Sitemap là gợi ý về URL mà website muốn công cụ tìm kiếm khám phá, không phải lệnh bắt buộc index.

### 8.2. Internal links nên trỏ đến URL chuẩn

Liên kết nội bộ nên trỏ trực tiếp đến URL canonical, tránh:
- Liên kết đến URL redirect.
- Liên kết đến phiên bản HTTP khi website chuẩn là HTTPS.
- Liên kết đến hostname không chuẩn.
- Liên kết đến URL có tham số tracking.
- Liên kết đến trang noindex nếu không có lý do điều hướng.

Không nhất thiết loại mọi liên kết đến trang noindex khỏi website nếu trang đó cần cho người dùng. Nhưng cần hiểu mục đích và tránh dùng các trang này như landing page SEO.

### 8.3. Không gửi tín hiệu mâu thuẫn

Ví dụ một URL có:
- Meta noindex.
- Canonical tự tham chiếu.
- Có trong sitemap.
- Được liên kết từ menu như trang SEO quan trọng.

Đây là cấu hình thiếu nhất quán. Cần xác định mục tiêu thực sự:
- Nếu muốn index, bỏ noindex và giữ các tín hiệu URL chuẩn.
- Nếu muốn noindex, loại khỏi sitemap và rà soát liên kết.
- Nếu là duplicate, canonical đến URL chuẩn và điều chỉnh sitemap/internal links.

## 9. Chính sách cho URL động và faceted navigation

URL động là một trong những nguồn phổ biến tạo nhiều biến thể. Cần thiết kế từ tầng ứng dụng, không chỉ xử lý sau khi Google đã phát hiện hàng loạt URL.

### 9.1. Lập danh sách pattern URL

Ví dụ:
- ?sort=price
- ?sort=latest
- ?color=black
- ?size=42
- ?brand=brand-a
- ?brand=brand-a&color=black
- ?q=running-shoes
- ?session_id=...
- ?utm_source=...

Phân loại mỗi pattern:
- Thay đổi thứ tự nhưng không thay nội dung cốt lõi.
- Thay đổi tập sản phẩm.
- Tạo landing page có thể có nhu cầu.
- Chỉ lưu trạng thái tương tác.
- Chứa mã theo dõi hoặc session.
- Không có kết quả hoặc tạo vô hạn.

### 9.2. Chọn tổ hợp lọc có giá trị

Một trang lọc có thể được xem xét index khi:
- Có nhu cầu tìm kiếm riêng.
- Tập sản phẩm đủ rõ và ổn định.
- Có nội dung mô tả hoặc tiêu chí hữu ích.
- URL ổn định và dễ chia sẻ.
- Không trùng với danh mục hoặc landing page hiện có.
- Có người chịu trách nhiệm duy trì.

Ví dụ, “giày chạy trail cho nữ” có thể là landing page hữu ích nếu có danh mục và nhu cầu riêng. “Giày trail màu đen size 42 giá tăng dần” có thể chỉ là trạng thái lọc nhất thời.

### 9.3. Quản lý tham số tracking

Tham số UTM hoặc tracking thường không làm thay đổi nội dung. Có thể chuẩn hóa về URL không tham số bằng canonical hoặc cơ chế chuyển hướng phù hợp. Cần bảo đảm analytics vẫn ghi nhận nguồn truy cập trước khi loại bỏ tham số nếu hệ thống cần chúng.

### 9.4. Tìm kiếm nội bộ

Kết quả tìm kiếm nội bộ thường có vô số truy vấn và biến thể. Không nên đưa mọi kết quả vào sitemap hoặc tạo liên kết crawlable hàng loạt. Hãy dùng noindex cho trang kết quả công khai khi phù hợp và tạo landing page biên tập riêng cho các chủ đề có giá trị tìm kiếm.

### 9.5. URL không có kết quả

Nếu một bộ lọc tạo trang không có sản phẩm:
- Không đưa vào sitemap.
- Không tạo nội dung giả để tránh trang rỗng.
- Cung cấp thông báo rõ cho người dùng.
- Cân nhắc mã phản hồi và chỉ thị phù hợp theo bản chất URL.
- Tránh liên kết đến hàng loạt tổ hợp rỗng.

## 10. Xử lý nội dung trùng lặp và gần giống

Duplicate content không phải lúc nào cũng là vi phạm, nhưng nhiều URL có nội dung gần giống có thể làm công cụ tìm kiếm khó chọn phiên bản phù hợp.

### 10.1. Phân loại trùng lặp

- Trùng do tham số tracking.
- Trùng do hostname hoặc protocol.
- Trùng do slash hoặc chữ hoa/chữ thường.
- Trùng do phiên bản in.
- Trùng do biến thể sản phẩm.
- Trùng do nội dung được sao chép.
- Trùng do danh mục và tag cùng nhóm bài.
- Trùng do nhiều bài viết cùng ý định.

Mỗi loại cần giải pháp khác nhau. URL kỹ thuật trùng có thể chuẩn hóa; bài viết trùng ý định có thể cần hợp nhất hoặc viết lại vai trò.

### 10.2. Canonical cho bản tương đương

Nếu nhiều URL có nội dung giống hoặc rất gần nhau và cần giữ chúng cho người dùng, có thể khai báo canonical đến URL đại diện. Cần kiểm tra:
- Nội dung thực sự tương đương.
- URL chuẩn trả 200.
- URL chuẩn indexable.
- Canonical không tạo chuỗi hoặc vòng lặp.
- Internal links và sitemap ưu tiên URL chuẩn.

### 10.3. Hợp nhất nội dung thay vì chỉ canonical

Nếu hai bài cùng trả lời một câu hỏi, có thể hợp nhất thành một tài nguyên đầy đủ hơn. Khi URL cũ không còn cần thiết, dùng redirect đến URL hợp nhất phù hợp và cập nhật liên kết nội bộ.

Canonical không thay thế quyết định biên tập khi hai trang đang cạnh tranh cùng một nhu cầu nhưng cần tái cấu trúc nội dung.

### 10.4. Không canonical các trang khác ý định

Hai trang có thể dùng chung một số đoạn mô tả nhưng phục vụ nhu cầu khác nhau. Ví dụ:
- Trang sản phẩm máy lọc không khí.
- Trang phụ kiện lõi lọc thay thế.

Nếu người dùng có thể tìm kiếm và mua hai sản phẩm riêng, canonical tất cả về trang máy lọc có thể làm mất khả năng xuất hiện của trang phụ kiện. Hãy dựa trên tính tương đương thực tế, không chỉ độ giống văn bản.

## 11. Vòng đời sản phẩm và nội dung

Chính sách index cần xử lý thay đổi theo thời gian. Một URL có thể có giá trị khi mới xuất bản, thay đổi khi hết hàng và cần xử lý khác khi sản phẩm bị ngừng vĩnh viễn.

### 11.1. Sản phẩm tạm hết hàng

Có thể giữ index nếu:
- Sản phẩm dự kiến quay lại.
- Trang có lịch sử, thông tin và nhu cầu.
- Người dùng vẫn cần thông số hoặc hướng dẫn.
- Có thể hiển thị trạng thái hết hàng và lựa chọn thay thế.

Không nên xóa hoặc noindex tự động mỗi khi tồn kho bằng 0 nếu trạng thái có thể thay đổi thường xuyên.

### 11.2. Sản phẩm ngừng kinh doanh

Đánh giá:
- Có phiên bản thay thế trực tiếp không?
- Có model mới đáp ứng cùng nhu cầu không?
- Trang cũ có backlink hoặc traffic đáng kể không?
- Người dùng vẫn cần tài liệu hoặc phụ kiện của model cũ không?
- Có nghĩa vụ lưu thông tin bảo hành hoặc hỗ trợ không?

Nếu có sản phẩm thay thế tương đương, redirect có thể phù hợp. Nếu không có tài nguyên thay thế, trả 404/410 có thể đúng hơn. Có thể giữ trang cũ nếu nó vẫn có giá trị thông tin và cần duy trì cho khách hàng, tùy chiến lược.

### 11.3. Bài viết lỗi thời

Không noindex mọi bài cũ chỉ vì ngày xuất bản lâu. Hãy:
- Cập nhật nếu thông tin vẫn hữu ích.
- Hợp nhất nếu trùng với bài khác.
- Giữ nếu có giá trị lịch sử hoặc tham khảo.
- Gỡ bỏ nếu không còn chính xác và không có cách sửa hợp lý.
- Redirect khi có nội dung thay thế tương đương.

### 11.4. Trang chiến dịch hết hạn

Sau khi chiến dịch kết thúc:
- Giữ trang nếu có nội dung hữu ích, kết quả hoặc tài liệu có giá trị.
- Cập nhật thành trang thông tin thường trực nếu phù hợp.
- Redirect đến chiến dịch tiếp theo chỉ khi tương đương.
- Trả 404/410 nếu không còn nội dung thay thế.
- Không để biểu mẫu hết hạn hoặc thông tin khuyến mại sai tiếp tục được index.

## 12. Thiết kế chính sách theo thị trường và ngôn ngữ

Với website đa thị trường, indexing policy phải bảo đảm mỗi URL phục vụ đúng đối tượng và có quan hệ ngôn ngữ rõ ràng.

### 12.1. Canonical theo từng phiên bản

Nếu có phiên bản tiếng Việt và tiếng Anh tương đương:
- URL tiếng Việt có canonical tự tham chiếu đến bản tiếng Việt.
- URL tiếng Anh có canonical tự tham chiếu đến bản tiếng Anh.
- Hreflang kết nối hai phiên bản tương đương.
- Không canonical bản tiếng Anh về bản tiếng Việt chỉ vì chúng cùng chủ đề.

### 12.2. Nội dung theo khu vực

Giá, tiền tệ, vận chuyển, điều kiện bảo hành và pháp lý có thể khác theo thị trường. Nếu trang địa phương có thông tin thực sự riêng, có thể cần URL độc lập. Nếu chỉ thay tên thị trường mà mọi nội dung giống nhau và doanh nghiệp không phục vụ riêng khu vực đó, không nên tạo landing page hàng loạt.

### 12.3. Hreflang không phải chỉ thị index

Hreflang giúp chỉ ra các phiên bản ngôn ngữ hoặc khu vực tương đương. Nó không thay thế canonical, không yêu cầu index và không làm trang tự động được lập chỉ mục.

Mỗi phiên bản cần indexable nếu muốn xuất hiện trong Search. Hãy kiểm tra quan hệ hai chiều và URL đích hợp lệ.

## 13. Kiểm tra và xác minh chính sách trong Google Search Console

Sau khi triển khai, cần kiểm tra kết quả thực tế. Cấu hình trong CMS không đủ để chứng minh Google đã nhận đúng tín hiệu.

### 13.1. Page Indexing report

Báo cáo Page Indexing có thể giúp phân nhóm URL theo trạng thái, ví dụ:
- Indexed.
- Crawled – currently not indexed.
- Discovered – currently not indexed.
- Excluded by noindex.
- Blocked by robots.txt.
- Duplicate, Google chose different canonical than user.
- Alternate page with proper canonical tag.
- Page with redirect.
- Not found (404).
- Soft 404.
- Server error (5xx).

Tên và cách phân loại có thể thay đổi theo giao diện Search Console. Hãy đọc mẫu URL và lý do cụ thể thay vì chỉ nhìn tổng số.

### 13.2. URL Inspection

Dùng URL Inspection cho những trang đại diện và trang quan trọng:
- URL có nằm trong Google index không?
- Lần crawl gần nhất là khi nào nếu có dữ liệu?
- Crawling có được phép không?
- Indexing có được phép không?
- User-declared canonical là gì?
- Google-selected canonical là gì?
- Trang có lỗi fetch hoặc render không?

Live Test giúp kiểm tra trạng thái hiện tại nhưng không đồng nghĩa URL sẽ được index ngay sau đó.

### 13.3. So sánh user-declared và Google-selected canonical

Nếu hai giá trị khác nhau, hãy kiểm tra:
- Nội dung URL có thực sự tương đương không?
- Internal links đang trỏ đến URL nào?
- Sitemap chứa URL nào?
- Redirect và protocol có nhất quán không?
- Canonical có hợp lệ và truy cập được không?
- Có khác biệt nội dung hoặc ngôn ngữ không?

Không phải mọi trường hợp Google chọn canonical khác đều là lỗi. Cần xác định URL nào thực sự nên là bản chuẩn.

### 13.4. Kết hợp sitemap và crawler

Dùng crawler để kiểm tra:
- URL có trong sitemap nhưng noindex.
- URL có canonical sang trang khác.
- URL không có liên kết nội bộ.
- Trang trả mã lỗi.
- Trang redirect.
- Canonical chain hoặc vòng lặp.
- URL bị chặn robots.
- Biến thể tham số.

Đối chiếu với sitemap và CMS để phát hiện chính sách bị triển khai không đồng nhất giữa các template.

### 13.5. Đánh giá theo nhóm URL

Không nên chỉ kiểm tra vài URL ngẫu nhiên. Chọn mẫu theo:
- Template.
- Trạng thái nội dung.
- Thị trường.
- Ngôn ngữ.
- Có/không có tham số.
- Trang mới và trang cũ.
- Trang quan trọng và trang ít giá trị.

Với website lớn, dùng phân nhóm và lấy mẫu có chủ đích để tìm vấn đề ở cấp template.

## 14. Các tình huống chẩn đoán phổ biến

| Dấu hiệu | Nguyên nhân có thể | Hành động kiểm tra |
|---|---|---|
| Nhiều URL Discovered – currently not indexed | Chưa crawl, discovery yếu, kho URL lớn hoặc ưu tiên thấp | Sitemap, internal links, Crawl Stats, URL inventory |
| Nhiều URL Crawled – currently not indexed | Chất lượng thấp, trùng lặp, canonical hoặc nội dung không đủ khác biệt | Nội dung, intent, canonical, template |
| URL quan trọng bị Excluded by noindex | Noindex bị bật nhầm trong CMS hoặc header | HTML render, HTTP header, cấu hình template |
| URL quan trọng bị Blocked by robots.txt | Quy tắc robots chặn nhầm | robots.txt và URL Inspection, kiểm tra pattern |
| Google chọn canonical khác | Tín hiệu URL chuẩn mâu thuẫn hoặc nội dung trùng | Canonical, internal links, sitemap, redirect |
| URL có trong sitemap nhưng không index | Sitemap chỉ là gợi ý; có thể nội dung hoặc tín hiệu chưa đủ | Page Indexing, URL Inspection, chất lượng |
| URL lọc tăng nhanh trong báo cáo | Faceted navigation tạo nhiều biến thể | Pattern URL, crawl logs, chính sách filter |
| Trang 404 vẫn được liên kết | Liên kết cũ hoặc URL bị xóa chưa đồng bộ | Crawl site và cập nhật liên kết |
| Trang hết hàng bị loại khỏi index hàng loạt | Rule tự động noindex theo tồn kho | Kiểm tra logic vòng đời sản phẩm |
| Phiên bản ngôn ngữ không xuất hiện | Canonical/hreflang hoặc nội dung chưa phù hợp | URL từng phiên bản, hreflang, canonical |
| Trang địa phương bị xem là trùng lặp | Chỉ thay tên khu vực, thiếu nội dung riêng | Nội dung, bằng chứng địa điểm và nhu cầu |
| Trang có noindex nhưng vẫn thấy URL trong Search | Chưa crawl lại hoặc URL được biết qua nguồn khác | Đảm bảo crawl được, kiểm tra trạng thái và thời gian |

Không áp dụng hành động chỉ dựa trên một trạng thái. Cần xác minh nguyên nhân trên URL mẫu và xem xét quy mô ảnh hưởng.

## 15. Quy trình xây dựng và triển khai indexing policy

Một quy trình rõ giúp đội SEO, nội dung và kỹ thuật triển khai thống nhất.

### Bước 1: Kiểm kê URL và template

Thu thập URL từ:
- CMS.
- Sitemap.
- Crawler.
- Search Console.
- Server logs.
- Hệ thống sản phẩm hoặc danh mục.

Chuẩn hóa hostname, protocol, tham số và slash để tránh đếm trùng.

### Bước 2: Phân loại theo loại trang và vòng đời

Gắn nhãn:
- Trang chủ.
- Danh mục.
- Sản phẩm.
- Bài viết.
- Trang hỗ trợ.
- Trang địa phương.
- Trang lọc.
- Tìm kiếm nội bộ.
- Trang tài khoản.
- Landing page chiến dịch.
- Tài nguyên file.
- Phiên bản ngôn ngữ.

Đồng thời ghi trạng thái: draft, published, temporarily unavailable, discontinued, duplicate, private hoặc expired.

### Bước 3: Đánh giá giá trị độc lập

Với mỗi nhóm:
- Nhu cầu người dùng.
- Ý định tìm kiếm.
- Nội dung độc đáo.
- Giá trị sử dụng.
- Mức độ cập nhật.
- Khả năng duy trì.
- URL thay thế hoặc trùng lặp.

### Bước 4: Chọn hành động URL

Chọn một trong các hướng:
- Indexable.
- Noindex.
- Canonical.
- Redirect.
- 404/410.
- Robots disallow.
- Xác thực hoặc giới hạn truy cập.
- Giữ URL nhưng không đưa vào sitemap.

Ghi rõ mục tiêu để tránh dùng sai công cụ.

### Bước 5: Xác định tín hiệu đồng bộ

Với mỗi template, quy định:
- Meta robots hoặc X-Robots-Tag.
- Canonical.
- robots.txt.
- Sitemap inclusion.
- Internal links.
- HTTP status.
- Hreflang nếu có.
- Điều kiện ngoại lệ.

### Bước 6: Kiểm thử trước khi phát hành

Kiểm tra trên staging hoặc URL mẫu:
- HTML render.
- HTTP headers.
- Canonical.
- Meta robots.
- robots.txt.
- Sitemap.
- Internal links.
- Redirect.
- Trạng thái đăng nhập.
- Mobile rendering.

Không chỉ kiểm tra source code; hãy kiểm tra phản hồi thực tế sau khi CMS và CDN xử lý.

### Bước 7: Triển khai theo nhóm nhỏ

Nếu website lớn, triển khai theo template hoặc nhóm URL để kiểm soát tác động. Ghi lại baseline và thời điểm thay đổi.

### Bước 8: Xác minh sau triển khai

Dùng crawler, Search Console, URL Inspection và log để xác nhận:
- URL muốn index vẫn crawlable và indexable.
- URL noindex có thể được crawl để đọc chỉ thị.
- URL canonical trỏ đúng.
- URL bị xóa trả trạng thái phù hợp.
- Sitemap chỉ chứa URL chuẩn muốn index.
- Internal links không trỏ đến URL lỗi hoặc redirect không cần thiết.

### Bước 9: Theo dõi và điều chỉnh

Theo dõi theo template và thị trường. Nếu có thay đổi bất thường, xác định phạm vi, rollback hoặc sửa rule. Chính sách cần được cập nhật khi CMS, taxonomy, sản phẩm hoặc hành vi người dùng thay đổi.

## 16. Mẫu bảng quản trị indexing policy

Nên duy trì một bảng dùng chung để SEO, content, product và engineering hiểu cùng quy tắc.

| Trường | Ý nghĩa |
|---|---|
| Template | Loại trang hoặc mẫu CMS |
| URL pattern | Quy tắc nhận diện URL |
| User purpose | Nhiệm vụ người dùng |
| Search intent | Ý định tìm kiếm chính |
| Independent value | Giá trị độc lập của trang |
| Index decision | Indexable, noindex, canonical, redirect, 404/410 |
| Crawl policy | Allow hoặc disallow theo mục tiêu |
| Canonical rule | Self, parent/target hoặc quy tắc khác |
| Sitemap rule | Include hoặc exclude |
| Internal link rule | Nguồn liên kết và đường điều hướng |
| Exceptions | Ngoại lệ có kiểm soát |
| Owner | Người chịu trách nhiệm |
| QA sample | URL mẫu để kiểm tra |
| Review date | Ngày rà soát |

### 16.1. Ví dụ policy table

| Template | Pattern | Quyết định | Canonical | Sitemap |
|---|---|---|---|---|
| Product | /product/{slug}/ | Indexable nếu sản phẩm có giá trị | Self | Include |
| Product sort | /category/?sort={value} | Không index theo mặc định | URL danh mục nếu tương đương | Exclude |
| Category | /category/{slug}/ | Indexable nếu có nhu cầu và nội dung | Self | Include |
| Internal search | /search?q={term} | Noindex | Thường không canonical sang trang khác | Exclude |
| Cart | /cart/ | Noindex và kiểm soát truy cập | Self hoặc không cần tùy triển khai | Exclude |
| Filter landing page được chọn | /category/{slug}/{filter}/ | Có thể index nếu giá trị độc lập | Self | Include |
| Campaign expired | /campaign/{slug}/ | Giữ, redirect hoặc 404/410 | Theo quyết định vòng đời | Theo trạng thái |

Đây là ví dụ giả định. URL pattern, quyết định và canonical phải được xác minh với kiến trúc thực tế.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Index tất cả URL do CMS tạo | Nhiều trang trùng, mỏng hoặc không có nhu cầu | Đánh giá giá trị độc lập |
| Noindex toàn bộ trang danh mục con | Có thể loại bỏ landing page có nhu cầu thật | Kiểm tra intent và nội dung từng nhóm |
| Noindex mọi sản phẩm hết hàng | Mất trang vẫn có giá trị và có thể quay lại | Phân biệt hết hàng tạm thời và ngừng vĩnh viễn |
| Canonical mọi trang lọc về danh mục cha | Có thể hợp nhất cả trang có nhu cầu riêng | Chỉ canonical trang thực sự tương đương |
| Chặn robots.txt để Google đọc noindex | Bot không thể truy cập để đọc chỉ thị | Cho phép crawl khi cần xử lý noindex |
| Dùng noindex để bảo mật trang tài khoản | Dữ liệu vẫn có thể truy cập trực tiếp | Dùng xác thực và phân quyền |
| Đưa URL noindex vào sitemap | Tín hiệu không nhất quán | Loại URL khỏi sitemap |
| Liên kết nội bộ đến URL redirect | Tăng bước truy cập và khó bảo trì | Trỏ thẳng đến URL chuẩn |
| Canonical các phiên bản ngôn ngữ về một bản | Có thể làm mất phiên bản thị trường | Canonical riêng và hreflang tương ứng |
| Tạo hàng loạt trang địa phương gần giống | Nội dung mỏng và gây hiểu nhầm | Chỉ tạo trang có giá trị địa phương thật |
| Chỉ nhìn tỷ lệ index tổng thể | Không thấy trang quan trọng bị loại hoặc URL rác được index | Phân tích theo template và giá trị |
| Xem indexable là bảo đảm được index | Kỳ vọng sai về hệ thống tìm kiếm | Theo dõi trạng thái và chất lượng thực tế |
| Dùng 301 cho mọi trang đã xóa | Chuyển người dùng đến trang không liên quan | Redirect khi có thay thế tương đương |
| Đổi chính sách mà không kiểm tra template | Có thể chặn nhầm hàng loạt URL | Test, rollout và audit sau triển khai |

## 18. Ví dụ thực hành: xây dựng chính sách cho website bán lẻ

Giả sử một website bán thiết bị thể thao có các nhóm URL:
- Trang chủ.
- Danh mục Giày chạy bộ.
- Danh mục Giày trail.
- Trang sản phẩm theo model và biến thể.
- Bài hướng dẫn chọn giày.
- Trang lọc theo thương hiệu, size, màu và giá.
- Trang tìm kiếm nội bộ.
- Trang giỏ hàng, checkout và tài khoản.
- Trang chính sách đổi trả.
- Trang địa phương cho các cửa hàng thật.

Mục tiêu là giúp người dùng tìm danh mục, sản phẩm và hướng dẫn phù hợp; đồng thời tránh index các tổ hợp lọc, trạng thái giao dịch và URL nội bộ không có giá trị tìm kiếm.

### 18.1. Phân nhóm URL

| Nhóm | Giá trị người dùng | Giá trị tìm kiếm | Quyết định ban đầu |
|---|---|---|---|
| Trang chủ | Rất cao | Cao | Indexable |
| Danh mục Giày chạy bộ | Cao | Cao | Indexable |
| Danh mục Giày trail | Cao | Có nhu cầu riêng | Indexable |
| Sản phẩm đang bán | Cao | Theo model và nhu cầu | Indexable |
| Sản phẩm tạm hết hàng | Vẫn có thông tin và khả năng quay lại | Có thể còn nhu cầu | Đánh giá và thường giữ |
| Trang lọc thương hiệu được chọn | Có thể cao | Có thể có nhu cầu | Đánh giá riêng |
| Tổ hợp lọc nhiều thuộc tính | Có ích cho thao tác | Thường thấp | Noindex/kiểm soát crawl theo policy |
| URL sort | Hỗ trợ sắp xếp | Không tạo nhu cầu riêng | Chuẩn hóa hoặc không index |
| Tìm kiếm nội bộ | Hỗ trợ tìm hàng | Không index hàng loạt | Noindex |
| Giỏ hàng/checkout | Cần cho giao dịch | Không cần | Noindex và kiểm soát truy cập |
| Bài hướng dẫn chọn giày | Cao | Có nhu cầu | Indexable |
| Chính sách đổi trả | Cao với khách hàng | Có thể có nhu cầu | Đánh giá và thường index |
| Trang cửa hàng địa phương thật | Cao | Nhu cầu địa phương | Indexable nếu nội dung riêng |
| Trang địa phương tự sinh không có cửa hàng | Thấp hoặc gây hiểu nhầm | Không có giá trị | Không tạo hoặc gỡ |

### 18.2. Quy tắc kỹ thuật

- Trang danh mục và sản phẩm chuẩn: trả 200, không noindex, canonical phù hợp, có trong sitemap.
- URL sort: không tạo landing page indexable riêng; canonical hoặc kiểm soát theo cấu trúc URL đã chọn.
- Trang kết quả tìm kiếm: noindex nếu vẫn cần phục vụ người dùng và cho phép bot đọc chỉ thị.
- Giỏ hàng và checkout: noindex khi phù hợp, đồng thời yêu cầu đăng nhập/session và bảo vệ dữ liệu.
- Sản phẩm đã ngừng: redirect đến sản phẩm thay thế tương đương hoặc trả 404/410 nếu không có thay thế.
- Landing page lọc được chọn: có nội dung, URL ổn định, canonical phù hợp và được đưa vào sitemap.
- Trang địa phương: chỉ index khi cửa hàng hoặc dịch vụ thực sự tồn tại và có thông tin chính xác.

### 18.3. Kiểm tra sau triển khai

1. Crawl danh sách URL đại diện cho từng template.
2. Kiểm tra mã trạng thái, canonical, meta robots và X-Robots-Tag.
3. Kiểm tra robots.txt để bảo đảm không chặn URL cần đọc noindex.
4. So sánh URL trong sitemap với URL indexable.
5. Kiểm tra liên kết nội bộ đến URL chuẩn.
6. Dùng URL Inspection cho trang chủ, danh mục, sản phẩm và landing page lọc quan trọng.
7. Theo dõi Page Indexing theo nhóm URL.
8. Kiểm tra tỷ lệ URL tham số được crawl và index.
9. Ghi nhận ngoại lệ và người phê duyệt.

### 18.4. Tự đánh giá kết quả

Một chính sách tốt không nhất thiết làm tổng số URL index tăng. Kết quả có thể là:
- Trang danh mục và sản phẩm quan trọng được giữ lại.
- URL sort và tracking giảm.
- Trang tìm kiếm nội bộ không xuất hiện trên SERP.
- Trang tài khoản được bảo vệ đúng cách.
- Trang lọc có nhu cầu được duy trì.
- Các URL cũ được hợp nhất hoặc gỡ đúng vòng đời.
- Tín hiệu canonical, sitemap và internal links nhất quán hơn.

## 19. Checklist trước khi áp dụng indexing policy

### Chiến lược và giá trị
- [ ] Đã xác định nhiệm vụ người dùng cho từng loại trang.
- [ ] Đã đánh giá giá trị tìm kiếm và giá trị sử dụng riêng biệt.
- [ ] Đã kiểm tra Search Intent và SERP.
- [ ] Đã đánh giá tính độc đáo và nội dung trùng lặp.
- [ ] Không dùng word count làm ngưỡng index duy nhất.
- [ ] Có tiêu chí cho trang tạm hết hàng, hết hạn và ngừng hoạt động.

### Kỹ thuật
- [ ] URL muốn index có thể crawl và indexable.
- [ ] Meta robots và X-Robots-Tag đúng mục tiêu.
- [ ] Canonical trỏ đến URL phù hợp.
- [ ] Robots.txt không chặn nhầm URL cần đọc chỉ thị.
- [ ] Trang riêng tư được bảo vệ bằng xác thực.
- [ ] Redirect chỉ dùng khi có điểm đến tương đương.
- [ ] 404/410 được dùng cho tài nguyên không còn phù hợp.

### Sitemap và liên kết
- [ ] Sitemap chỉ chứa URL chuẩn muốn được xem xét index.
- [ ] URL noindex, redirect và lỗi được loại khỏi sitemap.
- [ ] Internal links ưu tiên URL chuẩn.
- [ ] Hreflang và canonical nhất quán.
- [ ] URL lọc và tham số có policy rõ.

### Kiểm tra và quản trị
- [ ] Có bảng policy theo template và URL pattern.
- [ ] Có ngoại lệ, người phê duyệt và ngày rà soát.
- [ ] Đã kiểm tra HTML render và HTTP headers.
- [ ] Đã crawl mẫu sau triển khai.
- [ ] Đã dùng Search Console và URL Inspection cho URL quan trọng.
- [ ] Có baseline và theo dõi theo nhóm trang.
- [ ] Có quy trình rollback nếu rule gây ảnh hưởng ngoài dự kiến.

## 20. Tài liệu tham khảo chính thức

- [Google Search Central – How Search works](https://developers.google.com/search/docs/fundamentals/how-search-works): tổng quan về crawling, indexing và serving.
- [Google Search Central – Block Search indexing with noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing): cách sử dụng meta robots và X-Robots-Tag, cùng yêu cầu để Google crawl và đọc chỉ thị.
- [Google Search Central – Consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): cách chọn URL canonical và phối hợp tín hiệu.
- [Google Search Central – Introduction to robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro): phạm vi của robots.txt và những điều robots.txt không làm được.
- [Google Search Central – Managing crawling of faceted navigation URLs](https://developers.google.com/search/docs/crawling-indexing/crawling-managing-faceted-navigation): quản lý URL bộ lọc và không gian URL phát sinh.
- [Google Search Central – Ecommerce URL structure](https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites): cấu trúc URL cho website thương mại điện tử.

Chính sách lập chỉ mục hiệu quả bắt đầu từ việc hiểu mỗi URL giúp người dùng hoàn thành nhiệm vụ gì và có giá trị độc lập hay không. Khi quyết định index, noindex, canonical, robots, redirect hoặc 404/410 dựa trên đúng mục tiêu; đồng thời đồng bộ sitemap, liên kết nội bộ và vòng đời nội dung, website có thể tập trung sự chú ý vào những trang hữu ích. Việc theo dõi theo template và thị trường giúp phát hiện sớm cấu hình sai, giữ cho chỉ mục phù hợp với chất lượng nội dung và mục tiêu kinh doanh.
