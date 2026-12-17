# Khảo sát anchor text, trang đích và phân bố nguồn liên kết

Phân tích backlink không dừng ở việc đếm có bao nhiêu liên kết trỏ đến website. Một hồ sơ liên kết cần được đọc qua ba lớp có liên quan với nhau: **anchor text** cho biết liên kết được mô tả bằng từ ngữ nào; **trang đích** cho biết liên kết đang đưa người dùng đến phần nào của website; và **nguồn liên kết** cho biết những website, trang và cộng đồng nào đang nhắc đến doanh nghiệp.

Ba lớp dữ liệu này giúp trả lời những câu hỏi quan trọng: người khác đang mô tả thương hiệu và nội dung của website ra sao; trang chủ, trang danh mục, trang sản phẩm hay tài nguyên chuyên sâu đang nhận được sự chú ý; liên kết đến từ nguồn độc lập, có liên quan và có ngữ cảnh hay tập trung vào một số website hoặc mẫu liên kết bất thường. Khi kết hợp với thời điểm phát hiện, thuộc tính liên kết, nội dung trang nguồn và dữ liệu kinh doanh, việc khảo sát có thể giúp tìm cơ hội phát triển nội dung, phát hiện lỗi kỹ thuật và nhận diện những hoạt động xây dựng liên kết có nguy cơ vi phạm chính sách.

Không có một tỷ lệ anchor text lý tưởng áp dụng cho mọi website. Một thương hiệu lâu năm có thể nhận nhiều liên kết mang tên thương hiệu; một tài nguyên nghiên cứu có thể nhận nhiều liên kết dùng tiêu đề hoặc chủ đề của tài liệu; một website mới có thể có nhiều liên kết URL trần từ các lần được nhắc đến. Điều cần quan tâm là sự phù hợp giữa anchor, trang đích, ngữ cảnh, nguồn và cách liên kết được tạo. Không nên kết luận một backlink xấu chỉ vì công cụ bên thứ ba gắn nhãn “toxic”, một tên miền có chỉ số thấp hoặc anchor chứa từ khóa.

Google Search Console cung cấp báo cáo Links để xem các trang được liên kết nhiều, website liên kết, trang nguồn và văn bản liên kết phổ biến. Tuy nhiên, Google nói rõ báo cáo này chỉ là một mẫu dữ liệu, không phải danh sách đầy đủ mọi liên kết; dữ liệu có thể được nhóm theo canonical URL, gộp liên kết trùng và không cho biết rõ thuộc tính `nofollow` của từng liên kết. Vì vậy, cần hiểu giới hạn của từng nguồn dữ liệu và đối chiếu khi cần.

Sau bài học, người học có thể:

- Phân biệt backlink, referring page, referring domain và link target.
- Phân loại anchor text theo thương hiệu, URL, generic, exact match, partial match, hình ảnh và anchor rỗng.
- Đọc anchor trong ngữ cảnh trang nguồn và nội dung xung quanh liên kết.
- Đánh giá phân bố anchor mà không áp đặt một tỷ lệ chuẩn giả định.
- Phân tích trang đích theo loại trang, canonical, trạng thái HTTP và giá trị đối với người dùng.
- Phân biệt số lượng backlink với số referring domains và mức độ tập trung nguồn.
- Phân nhóm nguồn theo chủ đề, ngành, địa lý, ngôn ngữ, loại website và vị trí liên kết.
- Đánh giá tính liên quan, tính biên tập, khả năng tiếp cận người dùng và rủi ro của nguồn.
- Đọc báo cáo Links của Search Console và hiểu các giới hạn của dữ liệu.
- Kết hợp dữ liệu Search Console với công cụ backlink bên thứ ba và dữ liệu referral.
- Tính các chỉ số phân bố, tập trung, anchor và trang đích một cách nhất quán.
- Nhận diện dấu hiệu link spam mà không kết luận chỉ từ một tín hiệu đơn lẻ.
- Ưu tiên xử lý liên kết dựa trên bằng chứng và tác động thực tế.
- Hiểu khi nào cần liên hệ gỡ liên kết, khi nào cần rà soát manual action và vì sao disavow phải được sử dụng thận trọng.
- Lập báo cáo backlink audit có phương pháp, giới hạn và kế hoạch hành động rõ ràng.

## 1. Backlink và các thành phần cần khảo sát

Backlink là liên kết từ một trang thuộc website khác trỏ đến một URL trên website đang được phân tích. Một liên kết có ít nhất hai đầu mối: trang nguồn (referring page) và URL đích (target URL). Phần văn bản hoặc hình ảnh người dùng nhấp vào tạo thành nội dung neo (anchor).

### Các thuật ngữ cơ bản

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Backlink | Một liên kết từ bên ngoài trỏ đến website | Một bài báo liên kết đến trang sản phẩm. |
| Referring page / Linking page | Trang đặt liên kết | `news.example.org/review/`. |
| Referring domain / Linking site | Tên miền nguồn có ít nhất một liên kết đến website | `news.example.org`. |
| Target URL / Linked page | URL nhận liên kết | `shop.example.com/products/a/`. |
| Anchor text | Văn bản hiển thị của liên kết | “máy lọc không khí model A”. |
| Link attribute | Thuộc tính mô tả quan hệ của liên kết | `nofollow`, `sponsored`, `ugc`. |
| Link placement | Vị trí của liên kết trên trang nguồn | Nội dung biên tập, điều hướng, footer hoặc bình luận. |

### Một domain có thể tạo nhiều backlink

Một website tin tức có thể liên kết đến website của doanh nghiệp trong nhiều bài viết. Khi đó có nhiều backlink và nhiều referring pages, nhưng chỉ một referring domain nếu các trang đều thuộc cùng tên miền gốc theo cách nhóm dữ liệu đang dùng.

### Một trang có thể có nhiều liên kết đến cùng website

Một trang nguồn có thể chứa nhiều link đến nhiều URL khác nhau trên website đích. Cần phân biệt số link, số trang nguồn và số domain nguồn để tránh diễn giải nhầm.

### Vì sao cần ba lớp phân tích?

- Anchor text giúp hiểu cách website được mô tả và chủ đề mà nguồn liên kết đang gắn với URL đích.
- Trang đích giúp hiểu nội dung nào đang được tham chiếu, có còn tồn tại và có đáp ứng đúng nhu cầu không.
- Nguồn liên kết giúp hiểu sự đa dạng, mức độ liên quan và tính độc lập của các website đang nhắc đến thương hiệu.

Chỉ đếm backlink có thể bỏ qua việc hàng nghìn link đến từ một footer duy nhất hoặc tất cả link đều trỏ đến URL đã redirect.

## 2. Xác định mục tiêu của một đợt backlink audit

Trước khi tải dữ liệu, hãy xác định câu hỏi cần trả lời. Một cuộc audit có thể phục vụ nhiều mục tiêu, nhưng nên ghi rõ mục tiêu chính để chọn dữ liệu và mức độ kiểm tra phù hợp.

### Đánh giá hồ sơ liên kết hiện tại

- Website nhận liên kết từ những loại nguồn nào?
- Nguồn có phù hợp với ngành, sản phẩm và đối tượng không?
- Liên kết phân bố trên những trang đích nào?
- Anchor text có mô tả đúng nội dung và thương hiệu không?
- Có sự phụ thuộc quá lớn vào một vài nguồn hoặc một loại link không?

### Tìm cơ hội phát triển nội dung và PR

- Nội dung nào đang được báo chí, chuyên gia hoặc cộng đồng tham chiếu?
- Đối thủ có liên kết từ nguồn ngành nào mà website chưa có?
- Có nghiên cứu, hướng dẫn, công cụ hoặc dữ liệu nào đáng được trích dẫn hơn?
- Có đối tác, hiệp hội hoặc nhà cung cấp nào có thể nhắc đến tài nguyên hữu ích một cách tự nhiên?

### Điều tra thay đổi bất thường

- Referring domains mới tăng hoặc giảm đột ngột?
- Một trang đích nhận nhiều liên kết trong thời gian ngắn?
- Anchor exact match hoặc anchor không liên quan xuất hiện hàng loạt?
- Nhiều liên kết đến từ cùng mẫu trang, widget hoặc footer?
- Website có manual action liên quan đến liên kết không?

### Kiểm tra lỗi kỹ thuật

- Liên kết đang trỏ đến URL 404 hoặc redirect?
- Trang đích có canonical sang URL khác không?
- URL nhận link có bị noindex hoặc chặn crawl ngoài ý muốn?
- Liên kết quan trọng trỏ đến trang đã chuyển địa chỉ nhưng chưa được cập nhật?
- Có sự khác nhau giữa URL nguồn ghi nhận và URL đích cuối cùng không?

### Xác định phạm vi

Ghi rõ:

- Domain hoặc property được audit.
- Subdomain có bao gồm hay không.
- Giao thức HTTP/HTTPS.
- Thời gian dữ liệu.
- Công cụ và ngày xuất dữ liệu.
- Có phân tích đối thủ hay không.
- Có kiểm tra thủ công từng trang nguồn hay chỉ lấy mẫu.

Không so sánh hai báo cáo khác phạm vi rồi kết luận website tăng hoặc giảm backlink nếu chưa chuẩn hóa dữ liệu.

## 3. Phân loại anchor text

Anchor text là phần nội dung có thể nhấp của một liên kết. Google khuyến nghị anchor nên mô tả, tương đối ngắn gọn, phù hợp với trang nguồn và trang đích, đồng thời tạo kỳ vọng rõ ràng cho người đọc.

### Branded anchor

Anchor có tên thương hiệu hoặc tên tổ chức:

- `An Phát`.
- `Công ty An Phát`.
- `An Phát Việt Nam`.

Loại anchor này thường xuất hiện khi báo chí, đối tác, khách hàng hoặc cộng đồng nhắc đến thương hiệu.

### Naked URL

Anchor hiển thị URL hoặc hostname:

- `https://example.com`.
- `example.com`.
- `example.com/blog/huong-dan/`.

Đây có thể là cách người viết trích dẫn nguồn hoặc chia sẻ địa chỉ trực tiếp.

### Generic anchor

Anchor chung, không mô tả cụ thể trang đích:

- “xem thêm”.
- “tại đây”.
- “đọc bài viết”.
- “website chính thức”.

Generic anchor không mặc nhiên là xấu, nhưng nếu người đọc không hiểu liên kết dẫn đến đâu thì trải nghiệm điều hướng kém hơn.

### Exact-match anchor

Anchor trùng chính xác cụm từ khóa mục tiêu của trang đích, ví dụ trang đích nhắm đến “máy lọc không khí phòng ngủ” và anchor cũng chỉ là “máy lọc không khí phòng ngủ”.

Một exact-match anchor đơn lẻ trong bài viết có ngữ cảnh phù hợp có thể hoàn toàn tự nhiên. Rủi ro cần xem xét khi nhiều liên kết được tạo có chủ đích, lặp anchor thương mại giống nhau trên các nguồn không liên quan hoặc nội dung được tạo chủ yếu để thao túng xếp hạng.

### Partial-match anchor

Anchor chứa một phần cụm từ khóa hoặc diễn đạt biến thể:

- “cách chọn máy lọc không khí cho phòng ngủ”.
- “tham khảo các mẫu máy lọc không khí”.
- “hướng dẫn chọn máy phù hợp diện tích phòng”.

Partial-match có thể giúp mô tả nội dung tự nhiên hơn khi liên kết nằm trong một câu có ngữ cảnh.

### Image anchor

Khi hình ảnh nằm trong một liên kết, văn bản thay thế (`alt`) của ảnh có thể đóng vai trò anchor text. Nếu ảnh liên kết không có alt phù hợp, công cụ có thể ghi nhận anchor rỗng.

### Empty anchor

Liên kết không có văn bản hiển thị hoặc ảnh không có alt hữu ích. Người dùng có thể khó hiểu liên kết dẫn đến đâu và báo cáo anchor có thể hiển thị `(empty)`.

### Anchor hỗn hợp

Một số anchor kết hợp thương hiệu và từ khóa, ví dụ “An Phát – máy lọc không khí”. Khi phân loại, cần quy định cách xử lý nhất quán, chẳng hạn ưu tiên branded nếu tên thương hiệu xuất hiện rõ, đồng thời lưu cột phụ để ghi nhận yếu tố keyword.

### Bảng ví dụ

| Anchor | Loại chính | Ghi chú |
|---|---|---|
| `An Phát` | Branded | Tên thương hiệu. |
| `https://anphat.example/` | Naked URL | Địa chỉ website. |
| `xem tại đây` | Generic | Không mô tả cụ thể. |
| `máy lọc không khí phòng ngủ` | Exact match | Trùng cụm từ mục tiêu giả định. |
| `cách chọn máy lọc cho phòng ngủ` | Partial match | Có biến thể ngữ nghĩa. |
| Logo An Phát có alt `An Phát` | Image anchor / branded | Anchor lấy từ alt của ảnh liên kết. |
| Ảnh liên kết không có alt | Empty | Thiếu mô tả văn bản. |

## 4. Đọc anchor text trong ngữ cảnh

Một anchor không thể được đánh giá chính xác chỉ bằng cách đọc chuỗi từ. Cần xem câu chứa link, đoạn văn, chủ đề của trang nguồn và nội dung trang đích.

### Ngữ cảnh trước và sau liên kết

Ví dụ:

> Báo cáo thử nghiệm của nhóm kỹ thuật so sánh mức tiêu thụ điện của ba model. Xem **kết quả thử nghiệm máy lọc không khí** để biết phương pháp và số liệu chi tiết.

Anchor mô tả nội dung đích và nằm trong câu có ý nghĩa. Đây là ngữ cảnh tốt hơn một anchor từ khóa được đặt riêng lẻ ở cuối trang.

### Mức độ liên quan giữa ba thành phần

Kiểm tra:

1. Chủ đề trang nguồn có liên quan đến trang đích không?
2. Anchor có mô tả đúng trang đích không?
3. Câu xung quanh có giải thích vì sao người đọc nên mở liên kết không?

Một nguồn không cùng ngành vẫn có thể phù hợp nếu đang trích dẫn một nghiên cứu hoặc dữ liệu liên quan. Ngược lại, một website cùng ngành nhưng chèn link vô nghĩa trong footer có thể ít giá trị về ngữ cảnh.

### Anchor quá chung

“Bấm vào đây” có thể dùng trong một nút có nhãn rõ ở giao diện, nhưng trong nội dung biên tập, anchor mô tả thường giúp người đọc hiểu liên kết tốt hơn. Không cần ép mọi anchor thành từ khóa; hãy ưu tiên mô tả đúng tài nguyên.

### Anchor quá dài

Một câu dài chứa toàn bộ từ khóa, lời quảng cáo và nhiều địa danh khiến liên kết khó đọc. Rút gọn phần được nhấp vào, giữ phần giải thích cần thiết ở câu xung quanh.

### Anchor không khớp nội dung đích

Ví dụ anchor ghi “hướng dẫn bảo hành” nhưng URL dẫn đến trang chủ hoặc trang bán hàng. Đây là vấn đề về tính minh bạch và trải nghiệm, cần sửa nếu website kiểm soát được nguồn liên kết.

### Link hình ảnh

Nếu logo hoặc ảnh sản phẩm là liên kết, kiểm tra alt để hiểu văn bản neo mà công cụ có thể dùng. Alt cần mô tả chức năng hoặc nội dung ảnh, không nhồi nhiều cụm từ khóa.

## 5. Phân tích phân bố anchor text

Phân bố anchor giúp nhìn toàn cảnh cách website được nhắc đến. Tuy nhiên, tỷ lệ cần được giải thích theo ngành, tuổi thương hiệu, chiến dịch PR, loại nội dung và nguồn liên kết.

### Không tồn tại tỷ lệ chuẩn cho mọi website

Không có quy tắc phổ quát như “branded phải chiếm 60%” hoặc “exact match không được vượt 5%”. Những con số như vậy không phải ngưỡng chính thức của Google. Một website thương hiệu lớn có thể nhận nhiều branded anchor; một công cụ miễn phí được trích dẫn có thể nhận nhiều anchor là tên công cụ; một website học thuật có thể nhận nhiều anchor là tiêu đề nghiên cứu.

### Đếm theo link và theo domain

Nên xem ít nhất hai cách:

- Tỷ lệ anchor theo số backlink: phản ánh số lượng liên kết.
- Tỷ lệ anchor theo số referring domains: phản ánh số domain có dùng loại anchor đó.

Nếu một website đặt cùng anchor ở hàng nghìn trang template, tỷ lệ theo backlink có thể rất lớn trong khi số domain nguồn chỉ là một. Hai góc nhìn cho biết hai điều khác nhau.

### Chọn mẫu số rõ ràng

Khi tính tỷ lệ, ghi rõ mẫu số là:

- Tất cả backlink đã thu thập.
- Chỉ backlink có anchor đọc được.
- Số referring domains.
- Số referring pages.

Không trộn các mẫu số trong cùng biểu đồ hoặc so sánh hai báo cáo dùng định nghĩa khác nhau.

### Phân bố theo loại anchor

Một bảng phân tích có thể gồm:

| Nhóm anchor | Số link | Số domain | Tỷ lệ link | Nhận xét |
|---|---:|---:|---:|---|
| Branded |  |  |  | Mức độ nhắc thương hiệu. |
| Naked URL |  |  |  | Trích dẫn trực tiếp URL. |
| Generic |  |  |  | Anchor chung. |
| Exact match |  |  |  | Kiểm tra ngữ cảnh và cách tạo link. |
| Partial match |  |  |  | Biến thể mô tả nội dung. |
| Image/empty |  |  |  | Kiểm tra alt và khả năng hiểu liên kết. |
| Mixed/other |  |  |  | Ghi rõ quy tắc phân loại. |

### Tìm mẫu bất thường

Các mẫu nên được kiểm tra sâu:

- Nhiều domain không liên quan cùng dùng một anchor thương mại rất cụ thể.
- Anchor exact match xuất hiện lặp lại trong bài viết có cấu trúc giống nhau.
- Nhiều anchor chứa tên thành phố, dịch vụ và cụm từ bán hàng theo cùng mẫu.
- Anchor không liên quan đến trang đích.
- Một nhóm trang nguồn có anchor giống nhau và cùng trỏ đến một URL.
- Anchor thay đổi đột ngột sau chiến dịch mua link hoặc phát tán bài viết.

Đây là tín hiệu điều tra, không phải bằng chứng kết luận. Cần mở trang nguồn, kiểm tra vị trí, nội dung, chủ sở hữu và cách liên kết được tạo.

## 6. Đánh giá anchor theo mục tiêu và loại trang đích

Anchor phù hợp phụ thuộc trang mà nó mô tả. Một trang chủ, bài nghiên cứu, trang sản phẩm và trang hỗ trợ có mục tiêu khác nhau.

### Trang chủ

Anchor thường có thể là:

- Tên thương hiệu.
- Tên miền.
- Tên tổ chức hoặc cửa hàng.
- Mô tả ngắn về doanh nghiệp.

Nếu nhiều nguồn tự nhiên trỏ về trang chủ bằng tên thương hiệu, đó là mẫu dễ hiểu. Tuy nhiên, anchor thương mại lặp lại từ các nguồn có dấu hiệu mua bán cần được kiểm tra.

### Trang danh mục

Anchor có thể mô tả nhóm sản phẩm hoặc chủ đề danh mục. Cần xem nguồn có thực sự nói về danh mục đó không và liên kết có giúp người đọc khám phá lựa chọn phù hợp không.

### Trang sản phẩm

Anchor có thể dùng tên model, tên sản phẩm hoặc cụm mô tả. Nếu anchor lặp từ khóa mua hàng trên nhiều website không liên quan, hãy kiểm tra cách thu thập link.

### Bài hướng dẫn và tài nguyên nghiên cứu

Anchor có thể là tiêu đề bài viết, tên nghiên cứu, chủ đề hoặc cụm mô tả lợi ích. Đây thường là loại trang có thể nhận trích dẫn tự nhiên khi nội dung có dữ liệu hoặc hướng dẫn đáng tham khảo.

### Trang địa phương

Anchor có thể chứa tên doanh nghiệp và địa danh khi nguồn địa phương nhắc đến một cơ sở hoặc hoạt động thực tế. Không nên tạo hàng loạt anchor nhồi địa danh để thao túng kết quả địa phương.

### Trang hỗ trợ và tài liệu

Anchor nên giúp người dùng biết liên kết dẫn đến hướng dẫn, chính sách, biểu mẫu hoặc tài liệu tải xuống nào. Nếu URL đích là PDF, cần mô tả rõ loại tài liệu khi cần.

## 7. Khảo sát trang đích nhận backlink

Trang đích cho biết website đang nhận được sự chú ý ở đâu. Phân tích cần xem cả URL mà backlink trỏ đến và URL cuối cùng sau redirect/canonical.

### Các nhóm trang đích phổ biến

- Trang chủ.
- Trang danh mục hoặc trang dịch vụ.
- Trang sản phẩm.
- Bài viết, hướng dẫn và nghiên cứu.
- Công cụ, calculator hoặc tài nguyên miễn phí.
- Trang địa điểm.
- Trang tài liệu PDF.
- Trang chiến dịch hoặc landing page.

### Phân bố link theo nhóm trang

Đếm backlink và referring domains cho từng nhóm. Điều này cho biết nội dung nào được bên ngoài tham chiếu và liệu website có phụ thuộc quá nhiều vào trang chủ hay một vài tài nguyên.

Không có một phân bố đúng cho mọi website. Một công ty dịch vụ có thể nhận nhiều link về trang chủ và trang địa điểm; một website xuất bản nghiên cứu có thể nhận nhiều link về báo cáo; ecommerce có thể nhận link về category, product và bài hướng dẫn.

### Đánh giá URL đích cuối cùng

Với từng link quan trọng, kiểm tra:

- URL nguồn ghi nhận.
- URL được đặt trong thuộc tính `href`.
- Redirect chain nếu có.
- HTTP status của URL cuối.
- Canonical được khai báo.
- Khả năng crawl và index.
- Nội dung hiện tại có còn tương ứng với anchor không.

### Liên kết đến trang 404

Nếu URL đích trả 404 nhưng có trang thay thế tương đương, có thể cân nhắc redirect 301 đến trang phù hợp và cập nhật liên kết từ nguồn nếu có thể. Không redirect mọi URL lỗi về trang chủ chỉ để giữ link; redirect không liên quan gây trải nghiệm kém và không giải quyết đúng nhu cầu.

### Liên kết đến URL redirect

Nếu backlink trỏ đến URL cũ đã redirect, kiểm tra đích cuối và tính đúng đắn của redirect. Với liên kết quan trọng, có thể liên hệ nguồn để cập nhật URL trực tiếp. Không phải mọi redirect đều cần sửa nếu đang hoạt động đúng và không tạo chuỗi dài.

### Canonical và trang đích

Nếu URL nhận link canonical sang một URL khác, Search Console có thể nhóm dữ liệu theo canonical URL. Kiểm tra xem canonical có chủ đích không. Một URL đích có backlink nhưng canonical sai có thể khiến tín hiệu được hợp nhất vào trang không mong muốn.

### Trang đích noindex hoặc bị chặn

Nếu một tài nguyên nhận backlink nhưng đang `noindex` hoặc bị chặn crawl, hãy xác định đó có phải lựa chọn có chủ đích không. Không gỡ `noindex` chỉ để tận dụng backlink nếu trang không nên xuất hiện trong Search.

## 8. Đánh giá mức độ tập trung của backlink vào trang đích

Phân bố target pages giúp tìm nội dung được tham chiếu và phát hiện trang quan trọng chưa nhận được sự chú ý bên ngoài.

### Tỷ lệ link theo trang

Tính số backlink trỏ đến từng URL hoặc nhóm URL canonical rồi chia cho tổng số backlink trong mẫu. Báo cáo theo cả link count và referring domains để tránh ảnh hưởng từ sitewide links.

### Mức độ tập trung

Nếu phần lớn backlink tập trung vào trang chủ, hãy xem đó là đặc điểm tự nhiên của thương hiệu hay do website thiếu tài nguyên khác đáng tham chiếu. Không mặc định trang chủ nhận nhiều link là xấu.

Nếu gần như mọi link đều trỏ đến một landing page chiến dịch đã kết thúc, cần kiểm tra liệu URL đó còn phù hợp, có redirect và có nội dung thay thế không.

### Trang có giá trị nhưng chưa có backlink

Một trang sản phẩm chủ lực hoặc hướng dẫn quan trọng có thể chưa được nguồn bên ngoài tham chiếu. Đây có thể là cơ hội cải thiện tài nguyên, nghiên cứu PR hoặc giới thiệu nội dung đến cộng đồng phù hợp. Không tạo link hàng loạt chỉ để làm tăng con số.

### Trang nhận nhiều link nhưng ít giá trị cho người dùng

Một trang nhận nhiều backlink vẫn có thể không tạo chuyển đổi nếu nội dung lỗi thời, thiếu thông tin hoặc không có đường đi tiếp theo. Đánh giá chất lượng trang đích cùng mục tiêu kinh doanh.

### Kiểm tra link đến phiên bản ngôn ngữ/khu vực

Với website đa ngôn ngữ, xem nguồn đang trỏ đến locale nào. Một bài báo Đức trỏ đến trang tiếng Anh có thể là cơ hội cập nhật liên kết đến bản tiếng Đức nếu trang đó tồn tại và phù hợp. Không tự động thay URL chỉ dựa trên ngôn ngữ nguồn; cần xác nhận nhu cầu và nội dung đích.

## 9. Phân biệt backlink, referring pages và referring domains

Ba số liệu này thường bị dùng thay thế nhau, nhưng mô tả các khía cạnh khác nhau của hồ sơ liên kết.

### Backlinks

Đếm số liên kết được công cụ phát hiện. Một trang nguồn có thể tạo nhiều link đến website đích, kể cả link trong nội dung và template.

### Referring pages

Đếm số trang nguồn có chứa ít nhất một liên kết. Một domain có thể có nhiều referring pages.

### Referring domains

Đếm số tên miền nguồn duy nhất theo quy tắc chuẩn hóa của công cụ. Một domain có thể có hàng nghìn backlink nhưng vẫn chỉ là một referring domain.

### Ví dụ

| Nguồn | Số referring pages | Số backlinks | Referring domains |
|---|---:|---:|---:|
| Blog A | 1 | 1 | 1 |
| Báo B | 12 | 18 | 1 |
| Mạng site C | 80 | 900 | 1 hoặc nhiều tùy domain thực tế |
| 20 website độc lập | 20 | 20 | 20 |

Ví dụ cho thấy số backlink cao có thể đến từ một nguồn lặp lại. Cần đọc cùng lúc số lượng link, pages và domains.

### Chuẩn hóa domain

Các công cụ có thể xử lý `www`, subdomain, giao thức và thư mục theo cách khác nhau. Search Console nhóm theo root domain trong báo cáo Links, nhưng công cụ bên thứ ba có thể cho phép xem subdomain riêng. Ghi rõ quy tắc khi so sánh.

### Không coi referring domains là chỉ số chất lượng tuyệt đối

Nhiều domain độc lập có thể tăng độ đa dạng nguồn, nhưng một domain có liên quan và có độc giả thật có thể hữu ích hơn hàng trăm domain tự động hoặc không liên quan. Đếm domain chỉ là một phần của phân tích.

## 10. Phân loại nguồn liên kết theo loại website

Phân loại nguồn giúp hiểu website đang được nhắc đến trong hệ sinh thái nào.

### Báo chí và nhà xuất bản

Ví dụ báo điện tử, tạp chí ngành, website tin tức địa phương hoặc nhà xuất bản chuyên môn. Kiểm tra bài viết có nội dung biên tập thật, liên quan và đặt link trong ngữ cảnh hay không.

### Website ngành và hiệp hội

Ví dụ hiệp hội nghề nghiệp, tổ chức tiêu chuẩn, cộng đồng chuyên ngành hoặc trang tài nguyên ngành. Đây có thể là nguồn phù hợp khi doanh nghiệp có thành viên, nghiên cứu, hướng dẫn hoặc hoạt động được xác nhận.

### Đối tác, nhà cung cấp và khách hàng

Liên kết có thể xuất hiện trong trang đối tác, case study, danh sách nhà phân phối hoặc tài liệu triển khai. Cần phân biệt link thông tin hữu ích với trao đổi link có mục đích thao túng.

### Blog chuyên gia và website đánh giá

Kiểm tra tác giả, phương pháp đánh giá, trải nghiệm thực tế, đối tượng độc giả và tính độc lập. Không coi mọi bài review có link là biên tập độc lập; cần nhận diện tài trợ hoặc quan hệ thương mại.

### Danh bạ và trang listing

Danh bạ doanh nghiệp địa phương hoặc danh sách nhà cung cấp có thể giúp người dùng tìm dịch vụ. Đánh giá tính xác thực, kiểm duyệt, đối tượng sử dụng và giá trị thực. Một danh bạ chất lượng thấp được tạo chủ yếu để phát tán link không phải nguồn đáng ưu tiên.

### Diễn đàn và cộng đồng

Link trong câu trả lời hữu ích có thể dẫn người dùng đến tài liệu liên quan. Link spam trong chữ ký, hồ sơ hoặc bình luận không có giá trị ngữ cảnh có rủi ro cao.

### Mạng xã hội và nền tảng nội dung

Các nền tảng có thể tạo lượt truy cập, nhận diện và khám phá nội dung. Thuộc tính liên kết và cách nền tảng xử lý link có thể khác nhau; không đánh giá giá trị chỉ bằng việc link có được công cụ backlink ghi nhận hay không.

### Scraper, mirror và website tự động

Một số website sao chép nội dung hoặc tự động thu thập link. Cần xác định link có tạo traffic, có nội dung độc lập hay chỉ là bản sao. Không tự động coi mọi scraper link là nguyên nhân gây hại.

## 11. Đánh giá chất lượng và mức độ liên quan của nguồn

Không có một điểm số đơn lẻ có thể xác định backlink tốt hay xấu. Đánh giá nên kết hợp nhiều bằng chứng.

### Mức độ liên quan chủ đề

- Website có nói về cùng ngành hoặc chủ đề liên quan không?
- Trang nguồn có ngữ cảnh giải thích vì sao link hữu ích không?
- Người đọc của trang nguồn có thể quan tâm đến trang đích không?
- Link có nằm trong nội dung chính hay chỉ ở khu vực template?

Không yêu cầu nguồn phải cùng ngành tuyệt đối. Một báo tổng hợp, tổ chức giáo dục hoặc website dữ liệu có thể liên kết hợp lý đến tài nguyên ngoài ngành khi nội dung có liên quan.

### Tính biên tập và độc lập

Kiểm tra:

- Nội dung do người viết có trách nhiệm biên tập tạo ra không?
- Link được đặt vì giá trị thông tin hay vì hợp đồng mua link?
- Người viết có quyền chọn có đặt link hay không?
- Bài có ghi rõ tài trợ hoặc quan hệ thương mại khi cần không?
- Có nhiều bài cùng mẫu, cùng anchor và cùng mục tiêu phát tán link không?

### Chất lượng trang nguồn

- Nội dung có ích và có chủ đề rõ không?
- Trang có bị nhồi quảng cáo hoặc link đi không?
- Có dấu hiệu hacked content, spam tự động hoặc nội dung sao chép không?
- Trang có hoạt động phục vụ người đọc thật không?
- Liên kết có dễ tìm và có ngữ cảnh không?

### Độ tin cậy của website

Kiểm tra lịch sử, chủ đề, tác giả, thông tin liên hệ, chính sách biên tập và cách website vận hành. Không chỉ dựa vào Domain Rating, Domain Authority, Trust Flow hoặc Spam Score của bên thứ ba.

### Lượng truy cập giới thiệu

Nếu có analytics, xem liên kết có gửi người dùng thực tế không, họ có tương tác hoặc chuyển đổi không. Không phải backlink nào cũng cần tạo traffic lớn, nhưng dữ liệu referral có thể giúp hiểu giá trị của nguồn.

### Thuộc tính liên kết

Kiểm tra `rel`:

- Không có thuộc tính hạn chế: liên kết thông thường.
- `nofollow`: người xuất bản cho biết không muốn ngụ ý xác nhận theo cách thông thường.
- `sponsored`: liên kết có tính chất quảng cáo/tài trợ.
- `ugc`: liên kết trong nội dung do người dùng tạo.

Google xem các giá trị này là tín hiệu để hiểu loại liên kết. Không suy luận chất lượng tổng thể chỉ từ việc có hoặc không có `nofollow`.

## 12. Phân tích vị trí đặt link trên trang nguồn

Vị trí link ảnh hưởng đến khả năng người đọc nhận ra và sử dụng liên kết, đồng thời giúp hiểu cách link được tạo.

### Link biên tập trong nội dung chính

Liên kết nằm trong bài viết, nghiên cứu hoặc hướng dẫn và có câu giải thích phù hợp. Kiểm tra liệu nội dung nguồn có độc lập và link có phục vụ người đọc không.

### Link điều hướng

Ví dụ menu, trang đối tác hoặc danh sách tài nguyên. Link có thể được đặt để người dùng tìm đường đi, nhưng nếu phân phối sitewide trên nhiều trang chỉ nhằm tạo link thì cần xem chính sách và mục đích.

### Footer và sidebar

Một link trong footer có thể là thông tin doanh nghiệp, nhà phát triển hoặc đối tác. Nếu cùng anchor thương mại được lặp trên hàng trăm trang của nhiều website, cần điều tra nguồn gốc và mục đích.

### Bình luận và diễn đàn

Link trong câu trả lời có ích có thể giúp người dùng tìm tài liệu. Link tự quảng cáo, chữ ký nhồi từ khóa hoặc bình luận tự động có thể là dấu hiệu link spam.

### Hình ảnh và logo

Kiểm tra ảnh có thực sự đại diện cho thương hiệu hoặc tài nguyên đích không, alt có mô tả phù hợp không và người dùng có hiểu nơi link dẫn đến không.

### Redirect và tracking link

Một số website dùng URL trung gian để đo click. Ghi lại URL được đặt và đích cuối, kiểm tra redirect có hợp lệ, không cloaking và không đưa người dùng đến nội dung khác với mô tả.

## 13. Phân bố nguồn theo ngành, địa lý và ngôn ngữ

Một hồ sơ liên kết có thể được chia theo ngành, quốc gia, ngôn ngữ hoặc cộng đồng. Các lát cắt này giúp đánh giá mức độ hiện diện trong thị trường mục tiêu.

### Phân bố theo ngành

Nhóm nguồn theo lĩnh vực: báo chí, công nghệ, giáo dục, y tế, tài chính, bán lẻ, cộng đồng chuyên môn hoặc lĩnh vực khác. Ghi rõ quy tắc phân loại vì một website có thể bao phủ nhiều chủ đề.

### Phân bố theo quốc gia hoặc khu vực

Có thể dùng TLD, ngôn ngữ, thông tin doanh nghiệp và nội dung trang nguồn để phân loại sơ bộ. Không suy ra địa lý chỉ từ TLD: một domain `.com` có thể phục vụ nhiều quốc gia và một website `.de` có thể có độc giả quốc tế.

### Phân bố theo ngôn ngữ

Ngôn ngữ trang nguồn và ngôn ngữ anchor có thể khác nhau. Ví dụ một bài tiếng Việt có thể dùng tên sản phẩm tiếng Anh. Ghi nhận cả ngôn ngữ nội dung nguồn và ngôn ngữ anchor khi có thể.

### Phân bố theo loại nguồn

Phân nhóm báo chí, hiệp hội, đối tác, khách hàng, directory, blog, forum, UGC, mạng xã hội và nguồn tự động. Nhóm nào cũng cần được đánh giá theo chất lượng và mục đích, không theo định kiến.

### Không coi link từ quốc gia khác là xấu

Một website quốc tế có thể liên kết hợp lý đến doanh nghiệp ở Việt Nam. Địa lý của nguồn là một yếu tố bối cảnh, không phải tiêu chí độc lập để kết luận link tốt hoặc xấu.

## 14. Đánh giá mức độ đa dạng và tập trung của nguồn

Độ đa dạng cho biết backlink đến từ nhiều nguồn độc lập hay tập trung vào một số domain, hệ thống hoặc chiến dịch.

### Tỷ lệ backlink trên mỗi referring domain

Tính số backlinks chia cho số referring domains. Nếu tỷ lệ rất cao, kiểm tra xem có nhiều link sitewide, template hoặc link lặp từ một số nguồn không.

### Top-N domain concentration

Tính phần trăm backlink đến từ 5 hoặc 10 domain có số link cao nhất. Đây là chỉ số mô tả mức tập trung, không phải ngưỡng chất lượng.

### Phân biệt tập trung tự nhiên và bất thường

Một website có thể nhận nhiều link từ một đối tác lớn, một nền tảng cộng đồng hoặc một chiến dịch báo chí. Tập trung không tự động là xấu. Cần xem tính độc lập, vị trí link, thời gian và nội dung nguồn.

### Đa dạng không có nghĩa phải thu thập link từ mọi loại website

Không cần có backlink từ mọi ngành, quốc gia hoặc TLD. Nguồn liên quan và có người đọc thật quan trọng hơn việc làm cho biểu đồ trông đa dạng.

### Phân biệt nhiều domain với một mạng site

Một hệ thống có nhiều domain có thể cùng chủ sở hữu, cùng template và cùng mục đích phát link. Hãy kiểm tra nội dung, thông tin tổ chức, mẫu thiết kế, liên kết chéo và lịch sử trước khi coi đó là nhiều nguồn độc lập.

## 15. Theo dõi backlink mới, mất và biến động theo thời gian

Một ảnh chụp tại một thời điểm không cho biết hồ sơ liên kết đang thay đổi như thế nào.

### New links

Liên kết mới được công cụ phát hiện trong một khoảng thời gian. Kiểm tra:

- Ngày phát hiện và ngày xuất bản nếu có.
- Domain và trang nguồn.
- Anchor và target URL.
- Loại nội dung và vị trí link.
- Liên hệ với chiến dịch PR, nghiên cứu hoặc hoạt động đối tác.

Ngày công cụ phát hiện không nhất thiết là ngày link được tạo.

### Lost links

Liên kết mất có thể do:

- Trang nguồn bị xóa hoặc trả lỗi.
- Bài viết được cập nhật và bỏ link.
- Website nguồn thay đổi URL hoặc cấu trúc.
- Link bị thay bằng URL khác.
- Công cụ backlink không còn crawl được trang.

Không phải mọi link “lost” trong công cụ bên thứ ba đều đã thực sự biến mất. Mở trang nguồn hoặc kiểm tra response khi liên kết quan trọng.

### Link velocity

Link velocity mô tả tốc độ phát sinh hoặc mất liên kết theo thời gian. Spike có thể xuất hiện sau tin tức, ra mắt sản phẩm, nghiên cứu được trích dẫn hoặc một sự kiện viral. Spike tự thân không chứng minh thao túng.

### So sánh theo chu kỳ

So sánh theo tuần/tháng/quý tùy quy mô. Với website nhỏ, biến động vài link có thể tạo tỷ lệ lớn; cần đọc số tuyệt đối và bối cảnh.

### Đối chiếu hoạt động marketing

Ghi lại mốc PR, ra mắt sản phẩm, sự kiện, chương trình tài trợ và thay đổi domain. Điều này giúp giải thích biến động thay vì suy luận từ biểu đồ đơn lẻ.

## 16. Sử dụng Google Search Console Links report

Links report là nguồn first-party hữu ích để xem một phần liên kết mà Google biết đến. Có thể mở trong Search Console của property tương ứng.

### External links

Các bảng chính gồm:

- Top linked pages: các trang trên website nhận nhiều backlink.
- Top linking sites: các website liên kết đến property.
- Top linking text: các anchor text phổ biến trong liên kết ngoài.
- Top linking pages: các trang nguồn chứa liên kết đến website.

Từ Top linked pages có thể mở chi tiết các website và trang nguồn đang liên kết đến một URL cụ thể.

### Kiểm tra anchor text

Top linking text giúp xem văn bản liên kết phổ biến. Dùng nó để tìm anchor thương hiệu, URL, từ khóa, anchor chung hoặc văn bản rỗng. Báo cáo chỉ hiển thị các giá trị theo cách nhóm của Google, không thay thế kiểm tra ngữ cảnh trang nguồn.

### Kiểm tra nguồn và trang đích

Top linking sites giúp tìm domain có nhiều link; Top linking pages cho biết URL nguồn. Kết hợp hai bảng để xem một domain đang trỏ đến trang nào và bằng những trang nguồn nào.

### Giới hạn dữ liệu cần nhớ

- Báo cáo không phải danh sách đầy đủ mọi backlink.
- Dữ liệu có thể được nhóm theo canonical URL.
- Liên kết trùng có thể được gộp theo quy tắc của Google.
- Bảng có giới hạn số dòng hiển thị; nhiều bảng chỉ hiển thị mẫu tối đa 1.000 dòng.
- Một số lần xuất dữ liệu cho phép tải đến 100.000 dòng, tùy loại export.
- Domain được nhóm theo root domain; subdomain như `www` hoặc `m` có thể bị gộp.
- Dữ liệu có thể bao gồm link Google đã phát hiện trước đây nhưng hiện đã bị gỡ hoặc trang nguồn không còn tồn tại.
- Báo cáo không chỉ rõ thuộc tính `nofollow` của từng liên kết.
- Một số URL hoặc liên kết có thể bị bỏ qua do dữ liệu ẩn, chuẩn hóa hoặc giới hạn mẫu.

### Cách sử dụng phù hợp

1. Chọn đúng Search Console property.
2. Xuất các bảng cần thiết.
3. Lưu ngày xuất và loại báo cáo.
4. Chuẩn hóa URL và domain.
5. Ghép Top linked pages với Top linking sites/pages khi cần.
6. Mở trang nguồn để xác minh anchor và ngữ cảnh.
7. So sánh với dữ liệu công cụ khác nếu cần độ bao phủ lớn hơn.

### Không dùng Links report để khẳng định tổng số backlink chính xác

Nếu báo cáo hiển thị 2.000 link, không có nghĩa website chỉ có đúng 2.000 backlink. Hãy ghi “số link trong mẫu/báo cáo” thay vì “tổng backlink toàn bộ” nếu không có dữ liệu toàn diện.

## 17. Kết hợp công cụ backlink bên thứ ba

Các công cụ SEO có thể cung cấp chỉ số referring domains, backlinks, anchor, target URL, loại link, link mới/mất và ước lượng chất lượng domain.

### Mỗi công cụ có cơ sở dữ liệu riêng

Các công cụ có crawler, tần suất cập nhật, quy tắc chuẩn hóa và chỉ số riêng. Vì vậy:

- Số backlink giữa hai công cụ có thể khác nhau.
- Một công cụ có thể phát hiện link mà công cụ khác chưa có.
- Chỉ số authority hoặc toxicity không phải chỉ số chính thức của Google.
- Link được công cụ đánh dấu lost có thể vẫn tồn tại hoặc ngược lại.

### Không cộng số liệu của nhiều công cụ

Không lấy 10.000 link từ công cụ A cộng 8.000 link từ công cụ B thành 18.000 backlink. Có thể cùng một link xuất hiện trong cả hai tập dữ liệu. Hãy hợp nhất, chuẩn hóa và loại trùng nếu cần tạo tập chung.

### Dùng một nguồn nhất quán cho xu hướng

Để theo dõi tăng/giảm theo thời gian, ưu tiên cùng một công cụ và cùng thiết lập. Dùng nguồn khác để đối chiếu phạm vi, không ghép số liệu khác phương pháp mà không giải thích.

### Dữ liệu từ công cụ không thay thế kiểm tra thủ công

Một domain có chỉ số authority thấp vẫn có thể là hiệp hội nhỏ rất liên quan. Một domain có chỉ số cao vẫn có thể đặt link trong nội dung không liên quan hoặc quảng cáo. Mở trang nguồn để hiểu bối cảnh.

## 18. Chuẩn hóa dữ liệu trước khi phân tích

Backlink export từ nhiều nguồn thường có định dạng khác nhau. Cần chuẩn hóa trước khi tính tỷ lệ hoặc so sánh.

### Các trường dữ liệu đề xuất

| Trường | Mục đích |
|---|---|
| Source URL | URL trang chứa link. |
| Source root domain | Domain nguồn đã chuẩn hóa. |
| Source page title | Tiêu đề trang nguồn. |
| Source language/topic | Ngôn ngữ và chủ đề nguồn. |
| Link URL / target URL | URL được đặt trong href. |
| Final URL | URL cuối sau redirect. |
| Canonical URL | URL chuẩn được khai báo hoặc được công cụ chọn. |
| Anchor text | Văn bản neo. |
| Anchor category | Nhóm branded, generic, exact, partial... |
| Link type/rel | Follow, nofollow, sponsored, ugc hoặc không rõ. |
| Placement | Nội dung, footer, sidebar, bình luận, hình ảnh... |
| First seen | Ngày công cụ lần đầu phát hiện. |
| Last seen | Ngày công cụ gần nhất xác nhận. |
| Status | Active, lost, redirect, error hoặc unknown. |
| Evidence/notes | Ghi chú kiểm tra thủ công. |

### Chuẩn hóa URL

- Loại bỏ khoảng trắng thừa.
- Chuẩn hóa hostname và chữ thường ở phần domain.
- Giữ path và query khi chúng có ý nghĩa.
- Phân biệt URL nguồn với URL đích.
- Ghi nhận redirect thay vì âm thầm ghi đè URL gốc.
- Kiểm tra canonical riêng.

Không xóa mọi query parameter một cách máy móc; một số tham số có thể đại diện nội dung khác nhau. Khi tạo khóa chuẩn hóa, cần có quy tắc rõ.

### Chuẩn hóa domain

Ghi riêng hostname và root domain. Ví dụ `blog.example.com` có hostname là subdomain nhưng root domain là `example.com` theo cách nhóm phổ biến. Với các hệ thống nhiều domain hoặc public suffix đặc biệt, dùng thư viện hoặc quy tắc chuẩn hóa đáng tin cậy thay vì cắt hai nhãn cuối theo cách thủ công.

### Loại bỏ duplicate có kiểm soát

Có thể định nghĩa duplicate bằng cặp source URL + target URL, hoặc source page + target URL + anchor tùy mục tiêu. Đừng xóa các link khác nhau chỉ vì chúng cùng trỏ đến một trang; một trang có thể chứa nhiều liên kết có ngữ cảnh riêng.

### Lưu raw export

Giữ bản gốc không chỉnh sửa và tạo bản normalized riêng. Ghi ngày xuất, công cụ và quy tắc xử lý để có thể tái lập kết quả.

## 19. Các chỉ số mô tả phân bố

Chỉ số nên được dùng để mô tả hồ sơ và hỗ trợ ưu tiên, không phải biến thành điểm xếp hạng giả định.

### Số referring domains

`Referring domains = số root domains duy nhất có ít nhất một backlink trong tập dữ liệu.`

Ghi rõ cách xử lý subdomain và domain trùng.

### Backlinks trên mỗi referring domain

\[
\text{Links per referring domain} = \frac{\text{Total backlinks}}{\text{Unique referring domains}}
\]

Tỷ lệ cao có thể phản ánh sitewide links hoặc một nguồn gửi nhiều link. Cần xem phân bố theo domain thay vì chỉ đọc trung bình.

### Anchor category share

\[
\text{Anchor share} = \frac{\text{Links in anchor category}}{\text{Links with classifiable anchors}} \times 100\%
\]

Có thể tính thêm theo referring domains. Ghi rõ anchor rỗng hoặc không phân loại có nằm trong mẫu số hay không.

### Target page share

\[
\text{Target page share} = \frac{\text{Backlinks to target page/group}}{\text{Total backlinks}} \times 100\%
\]

Nên nhóm theo canonical URL hoặc loại trang nếu mục tiêu là đánh giá phân bố nội dung.

### Top-N source concentration

\[
\text{Top-N concentration} = \frac{\text{Backlinks from top N referring domains}}{\text{Total backlinks}} \times 100\%
\]

Đây là chỉ số tập trung. Không có một mức phần trăm nào tự động chứng minh hồ sơ tốt hoặc xấu.

### Referring domain coverage theo nhóm trang

Có thể đếm số domain độc lập trỏ đến mỗi nhóm trang để biết tài nguyên nào được nhiều nguồn tham chiếu. Không cộng một domain nhiều lần trong cùng nhóm nếu chỉ muốn đo số nguồn độc lập.

### New/lost referring domains

Theo dõi số domain mới được phát hiện và domain mất trong một khoảng thời gian. Ghi rõ đây là dữ liệu của công cụ nào và ngày phát hiện không nhất thiết là ngày tạo link.

### Referral value

Nếu có analytics, theo dõi sessions, engaged sessions, leads, transactions hoặc revenue đến từ nguồn referral. Không phải mọi backlink đều tạo traffic trực tiếp; chỉ số này bổ sung góc nhìn kinh doanh.

## 20. Nhận diện mẫu liên kết cần điều tra

Một số mẫu có thể gợi ý link scheme hoặc nguồn kém chất lượng. Cần xem xét tổng thể và xác minh cách liên kết được tạo.

### Anchor thương mại lặp lại

Nhiều nguồn không liên quan dùng cùng anchor exact match hoặc cụm bán hàng dài. Kiểm tra có phải do một chiến dịch mua link, guest post hàng loạt hoặc mạng website phân phối nội dung không.

### Link sitewide bất thường

Một anchor và target URL xuất hiện ở footer/sidebar/template trên nhiều trang. Xác minh đó là quan hệ nhà phát triển/đối tác hợp lệ hay link được phân phối để thao túng.

### Mạng website có mẫu giống nhau

Nhiều domain có giao diện, nội dung, thông tin liên hệ, anchor và lịch xuất bản tương tự. Có thể là mạng site hoặc hệ thống phân phối link. Kiểm tra ownership và mục đích trước khi kết luận.

### Link từ trang không liên quan

Một trang về chủ đề không liên quan có thể vẫn trích dẫn hợp lệ một nghiên cứu hoặc nguồn dữ liệu. Rủi ro cao hơn khi link không có ngữ cảnh, nằm trong danh sách spam hoặc nội dung được tạo chỉ để chứa link.

### Link từ directory thấp chất lượng

Một danh bạ được kiểm duyệt, có người dùng thật và thông tin chính xác khác với hàng nghìn directory tự động chỉ nhằm tạo link. Đánh giá chất lượng, mục đích và trải nghiệm.

### Link tự động và bình luận spam

Các chương trình tự động tạo bình luận, profile, forum signature hoặc trang bookmark có thể vi phạm chính sách link spam khi mục đích là thao túng xếp hạng.

### Spike không có hoạt động tương ứng

Nếu hàng nghìn link mới xuất hiện trong thời gian ngắn, kiểm tra nguồn, anchor, target và mẫu trang. Tuy nhiên, tin tức viral hoặc nội dung được chia sẻ rộng có thể tạo spike tự nhiên; không kết luận chỉ từ tốc độ.

### Link có trả phí hoặc tài trợ

Quảng cáo và tài trợ là hoạt động thương mại bình thường. Nếu liên kết được trả phí hoặc có quan hệ tài trợ, bên xuất bản cần sử dụng `rel="sponsored"` hoặc `nofollow` phù hợp để qualifier liên kết. Rủi ro phát sinh khi mua bán link nhằm thao túng thứ hạng và không khai báo thuộc tính phù hợp.

## 21. Chính sách Google về link spam và anchor text

Google định nghĩa link spam là việc tạo liên kết đến hoặc từ website chủ yếu nhằm thao túng thứ hạng tìm kiếm.

### Các ví dụ link spam được Google nêu

- Mua hoặc bán link để thao túng thứ hạng, gồm trao đổi tiền, hàng hóa hoặc dịch vụ lấy link.
- Trao đổi link quá mức hoặc tạo trang đối tác chỉ để cross-link.
- Dùng chương trình hoặc dịch vụ tự động tạo link.
- Yêu cầu đặt link như một điều kiện hợp đồng mà không cho bên xuất bản lựa chọn qualifier.
- Quảng cáo văn bản hoặc link trả phí không chặn tín hiệu xếp hạng phù hợp.
- Advertorial hoặc native advertising có link truyền tín hiệu xếp hạng.
- Anchor tối ưu từ khóa trong guest post hoặc press release phân phối trên nhiều website.
- Directory hoặc bookmark site chất lượng thấp.
- Widget có link ẩn, nhồi từ khóa hoặc phân phối trên nhiều website.
- Link được phân phối rộng trong footer hoặc template.
- Forum comment hoặc chữ ký chứa link tối ưu từ khóa.
- Nội dung giá trị thấp được tạo chủ yếu để thao túng tín hiệu liên kết.

### Không phải mọi link trả phí đều bị cấm

Google thừa nhận quảng cáo và tài trợ là một phần bình thường của web. Link quảng cáo/tài trợ cần được qualifier bằng `rel="sponsored"` hoặc `rel="nofollow"` phù hợp. Việc trả phí để quảng bá không đồng nghĩa với quyền mua tín hiệu xếp hạng.

### Anchor tối ưu không phải bằng chứng duy nhất

Một exact-match anchor có thể xuất hiện tự nhiên. Cần xem số lượng, nguồn, nội dung, vị trí, thời gian và cách tạo. Một mẫu lặp đồng loạt trên mạng site hoặc bài guest post có trả phí đáng được điều tra hơn một trích dẫn biên tập đơn lẻ.

### Link quality không thể rút gọn thành một chỉ số

Không có “spam score của Google” do các công cụ backlink bên thứ ba cung cấp. Các điểm DA, DR, Toxicity hoặc Spam Score là chỉ số riêng của nhà cung cấp. Chúng có thể hỗ trợ sàng lọc nhưng không thay thế chính sách Google hoặc kiểm tra bằng chứng.

## 22. Phân biệt link tự nhiên, link được kiểm soát và link có trả phí

Phân loại theo cách liên kết được tạo giúp xác định rủi ro và hành động phù hợp.

### Link biên tập tự nhiên

Một tác giả tự chọn trích dẫn tài nguyên vì nội dung hữu ích, dữ liệu hoặc chuyên môn. Chủ website đích không mua hoặc yêu cầu anchor tối ưu. Đây là loại liên kết mà chiến lược nội dung và PR có thể hướng tới thông qua việc tạo tài nguyên đáng tham chiếu.

### Link được kiểm soát bởi quan hệ đối tác

Ví dụ danh sách nhà phân phối, khách hàng triển khai, hiệp hội hoặc trang đối tác. Link cần có mục đích hữu ích, nội dung đúng và không trở thành trao đổi link quá mức chỉ nhằm thao túng.

### Link quảng cáo/tài trợ

Nếu link được đặt do thanh toán, tài trợ hoặc đổi lợi ích, cần qualifier phù hợp. Người dùng vẫn có thể truy cập và nhận giá trị từ link, nhưng không nên cố truyền tín hiệu xếp hạng như link biên tập tự nhiên.

### Guest post

Bài đóng góp chuyên môn có thể hữu ích cho độc giả. Rủi ro phát sinh khi bài được sản xuất hàng loạt chủ yếu để lấy link, dùng anchor tối ưu và phân phối trên nhiều website không liên quan. Đánh giá mục đích, chất lượng nội dung và thuộc tính link.

### PR và press release

Thông cáo báo chí có thể giúp truyền thông và được báo chí tham khảo. Phân phối hàng loạt thông cáo chứa anchor tối ưu nhằm tạo link có thể vi phạm chính sách. Hãy tập trung vào tin tức thật và qualifier link thương mại khi cần.

## 23. Xử lý backlink đáng ngờ theo mức độ bằng chứng

Không nên gỡ hoặc disavow link chỉ vì một công cụ bên thứ ba đánh dấu domain có điểm độc hại cao.

### Bước đầu: xác minh

- Mở trang nguồn.
- Kiểm tra link còn tồn tại không.
- Xem nội dung, anchor, target và vị trí.
- Xác định nguồn có phải website thật hay trang tự động.
- Kiểm tra link có trả phí hoặc do đội ngũ/agency tạo không.
- Đối chiếu với lịch sử chiến dịch và người phụ trách.

### Phân nhóm mức độ

| Nhóm | Bằng chứng | Hướng xử lý |
|---|---|---|
| Hợp lệ, có liên quan | Nội dung thật, ngữ cảnh rõ, nguồn phù hợp | Giữ và theo dõi. |
| Trung tính hoặc chưa rõ | Nguồn ít thông tin, link ít traffic, chưa xác minh | Ghi nhận, lấy thêm bằng chứng. |
| Có trả phí/tài trợ | Có hợp đồng, hóa đơn hoặc trao đổi lợi ích | Yêu cầu qualifier phù hợp hoặc gỡ nếu không cần. |
| Có dấu hiệu link scheme | Mẫu anchor, nguồn và cách tạo lặp lại nhằm thao túng | Điều tra phạm vi, dừng hoạt động và lập kế hoạch khắc phục. |
| Link độc hại/hacked | Trang bị xâm nhập, nội dung lừa đảo hoặc link chèn trái phép | Lưu bằng chứng, liên hệ chủ nguồn nếu phù hợp và đánh giá rủi ro. |

### Liên hệ gỡ link

Nếu link vi phạm do chiến dịch mà doanh nghiệp hoặc agency đã thực hiện, ưu tiên liên hệ chủ website để gỡ hoặc qualifier. Lưu ngày liên hệ, người nhận, URL nguồn, URL đích và kết quả.

### Không gửi yêu cầu gỡ hàng loạt thiếu căn cứ

Một email yêu cầu gỡ mọi link có điểm DA thấp hoặc spam score cao có thể làm mất liên kết hợp lệ và gây phiền cho nguồn. Chỉ liên hệ khi có lý do cụ thể.

## 24. Khi nào cần dùng Disavow Links Tool?

Disavow là công cụ nâng cao, không phải bước vệ sinh backlink định kỳ. Google cho biết trong đa số trường hợp họ có thể tự đánh giá link nào đáng tin cậy; phần lớn website không cần dùng công cụ này.

### Điều kiện Google nêu

Chỉ nên cân nhắc disavow khi đồng thời có:

1. Một số lượng đáng kể link spam, artificial hoặc chất lượng thấp trỏ đến website; và
2. Những link đó đã dẫn đến manual action hoặc có khả năng rõ ràng dẫn đến manual action.

Nếu có thể gỡ link vi phạm, nên cố gắng gỡ trước. Không tải toàn bộ backlink vào file disavow chỉ vì công cụ bên thứ ba đánh dấu chúng là toxic.

### Kiểm tra Manual Actions

Trong Search Console, xem báo cáo Manual Actions để xác định có hành động thủ công liên quan đến unnatural links hay không. Nếu có, đọc phạm vi và ví dụ trong thông báo, sau đó điều tra các chiến dịch đã tạo link.

### Không disavow link tự nhiên

Disavow nhầm link hợp lệ có thể làm mất tín hiệu tích cực. Không disavow chỉ vì domain mới, TLD lạ, ngôn ngữ khác, traffic thấp hoặc điểm authority thấp.

### Chuẩn bị danh sách

Nếu thực sự cần:

- Ghi URL trang nguồn hoặc `domain:example.com` theo trường hợp.
- Mỗi dòng một URL hoặc domain.
- Dùng file `.txt` UTF-8 hoặc ASCII.
- Kiểm tra cẩn thận phạm vi domain/subdomain.
- Giữ bản sao file đã gửi và nhật ký lý do.

Google nêu giới hạn định dạng và dung lượng trong tài liệu Disavow hiện hành; cần đọc lại hướng dẫn trước khi gửi.

### Theo dõi sau khi gửi

Việc Google xử lý danh sách có thể cần thời gian khi crawler truy cập và xử lý lại các trang. Các link đã disavow vẫn có thể tiếp tục xuất hiện trong Links report. Nếu đang xử lý manual action, cần gửi reconsideration request sau khi đã khắc phục và cung cấp bằng chứng.

### Không dùng disavow để giảm chỉ số bên thứ ba

Disavow không phải cách giảm Domain Spam Score, Toxicity Score hoặc điểm cảnh báo của công cụ backlink. Những chỉ số này không phải số liệu chính thức của Google.

## 25. So sánh hồ sơ liên kết với đối thủ

Phân tích đối thủ giúp hiểu nguồn nào trong ngành có thể tham chiếu nội dung và những nhóm trang nào thường nhận liên kết. Không dùng số liệu đối thủ làm mục tiêu phải sao chép.

### Chọn đối thủ đúng

Chọn website cạnh tranh cùng thị trường, cùng nhóm sản phẩm hoặc cùng ý định tìm kiếm. Phân biệt đối thủ kinh doanh với website đang cạnh tranh trong SERP hoặc có nội dung được tham chiếu.

### So sánh referring domains

So sánh số domain nguồn, nhóm ngành, mức độ liên quan và tốc độ thay đổi. Không kết luận đối thủ mạnh hơn chỉ vì có nhiều referring domains; cần xem chất lượng và tính độc lập.

### So sánh anchor text

Quan sát cách thương hiệu đối thủ được nhắc đến, nhóm anchor phổ biến và nguồn tạo ra anchor đó. Không đặt mục tiêu sao chép tỷ lệ exact-match hoặc branded của đối thủ.

### So sánh target pages

Xem đối thủ nhận link vào:

- Trang chủ.
- Category/product.
- Bài nghiên cứu hoặc hướng dẫn.
- Công cụ miễn phí.
- Trang địa phương.

Nếu đối thủ nhận nhiều link đến một tài nguyên cụ thể, tìm hiểu tài nguyên đó giải quyết nhu cầu gì và liệu doanh nghiệp có thể tạo phiên bản tốt hơn hoặc khác biệt không.

### Link intersect / link gap

Tìm domain đang liên kết đến nhiều đối thủ nhưng chưa liên kết đến website. Phân loại nguồn trước khi tiếp cận: báo chí, hiệp hội, đối tác, directory, blog hoặc nguồn không liên quan. Không tự động gửi email xin link đến toàn bộ danh sách.

### Biến dữ liệu thành cơ hội nội dung

Một nguồn link gap đáng giá khi có lý do biên tập hợp lý để họ tham chiếu tài nguyên của doanh nghiệp. Có thể là dữ liệu nghiên cứu mới, hướng dẫn kỹ thuật, công cụ, case study hoặc thông tin cập nhật.

## 26. Ưu tiên hành động từ kết quả audit

Không phải mọi phát hiện đều cần xử lý ngay. Xếp ưu tiên theo mức độ bằng chứng, phạm vi ảnh hưởng và khả năng khắc phục.

### Nhóm kỹ thuật

- Sửa redirect chain hoặc redirect sai đích.
- Khôi phục trang đích có giá trị nhưng trả lỗi ngoài ý muốn.
- Sửa canonical sai.
- Cập nhật URL trong internal links hoặc liên hệ nguồn link quan trọng.
- Bảo đảm trang đích có nội dung tương ứng với anchor.

### Nhóm nội dung

- Cải thiện tài nguyên được nhiều nguồn tham chiếu.
- Cập nhật nghiên cứu, số liệu hoặc hướng dẫn lỗi thời.
- Tạo nội dung giải quyết câu hỏi mà nguồn thường trích dẫn.
- Bổ sung thông tin tác giả, phương pháp hoặc bằng chứng khi phù hợp.

### Nhóm quan hệ và PR

- Duy trì quan hệ với nguồn có độc giả thật.
- Chia sẻ tài nguyên mới đến hiệp hội, chuyên gia hoặc nhà xuất bản phù hợp.
- Cập nhật thông tin doanh nghiệp trong danh bạ có giá trị.
- Theo dõi link từ đối tác và tài trợ để bảo đảm qualifier đúng.

### Nhóm rủi ro

- Dừng chiến dịch mua link hoặc tự động tạo link vi phạm.
- Kiểm tra hợp đồng với agency và nhà cung cấp link.
- Gỡ hoặc qualifier link có bằng chứng vi phạm.
- Xử lý manual action nếu có.
- Chỉ cân nhắc disavow khi đạt điều kiện Google nêu.

### Ma trận ưu tiên

| Phát hiện | Bằng chứng | Mức ưu tiên gợi ý | Hành động |
|---|---|---|---|
| Backlink quan trọng trỏ đến 404 | Trang nguồn thật, link còn hoạt động, có trang thay thế | Cao | Khôi phục/redirect đúng và liên hệ cập nhật link. |
| Canonical sai ở trang nhận link | Canonical trỏ nhầm URL | Cao | Sửa canonical và kiểm tra indexability. |
| Anchor exact match đơn lẻ trong bài chuyên môn | Ngữ cảnh tự nhiên | Thấp | Giữ, không cần xử lý. |
| Hàng loạt guest post trả phí với anchor tối ưu | Hợp đồng và mẫu bài lặp | Cao | Dừng chiến dịch, yêu cầu gỡ/qualifier và đánh giá manual action. |
| Nhiều link từ domain lạ nhưng không có bằng chứng thao túng | Chỉ có cảnh báo từ công cụ | Thấp/điều tra thêm | Xác minh, không vội disavow. |
| Trang hướng dẫn có nhiều link nhưng nội dung lỗi thời | Nguồn link liên quan, nội dung cũ | Trung bình/cao | Cập nhật tài nguyên và giữ URL ổn định nếu phù hợp. |

## 27. Ví dụ thực hành: phân tích hồ sơ backlink của một website ecommerce

### Bối cảnh giả định

Một website bán thiết bị gia dụng xuất dữ liệu backlink từ Search Console và một công cụ bên thứ ba. Sau chuẩn hóa sơ bộ, nhóm phân tích có tập dữ liệu minh họa sau:

| Chỉ số | Giá trị giả định |
|---|---:|
| Backlinks trong tập dữ liệu | 1.200 |
| Referring domains | 180 |
| Referring pages | 520 |
| Link từ 5 domain có số link cao nhất | 480 |
| Trang chủ nhận link | 420 |
| Trang danh mục nhận link | 360 |
| Bài hướng dẫn/nghiên cứu nhận link | 240 |
| Trang sản phẩm nhận link | 180 |

Phân bố anchor theo số link có thể phân loại:

| Nhóm anchor | Số link | Tỷ lệ |
|---|---:|---:|
| Branded | 600 | 50% |
| Naked URL | 180 | 15% |
| Generic | 240 | 20% |
| Partial match | 120 | 10% |
| Exact match | 60 | 5% |

Các số liệu trên hoàn toàn giả định để thực hành. Chúng không phải benchmark hoặc tỷ lệ anchor khuyến nghị cho website ecommerce.

### Phát hiện ban đầu

- Năm domain đầu tạo 480/1.200 link, tức 40% tổng link trong tập dữ liệu. Cần kiểm tra sitewide links hoặc quan hệ đối tác, không tự động kết luận xấu.
- Trang chủ nhận 35% link, category 30%, bài hướng dẫn 20% và product 15%. Cần xem số referring domains theo từng nhóm để hiểu độ tập trung thực sự.
- Branded chiếm một nửa link; điều này có thể phù hợp với một thương hiệu được nhắc đến trong báo chí/đối tác, nhưng cần xác minh nguồn.
- Exact match chiếm 5% trong mẫu. Không thể kết luận tỷ lệ này an toàn hay nguy hiểm nếu chưa xem từng anchor, nguồn và cách tạo.
- Một số backlink trỏ đến URL sản phẩm cũ đã redirect; cần kiểm tra đích cuối có đúng model thay thế không.

### Nhiệm vụ

1. Tính tỷ lệ link từ top 5 domain và giải thích ý nghĩa.
2. Phân biệt 1.200 backlinks với 180 referring domains và 520 referring pages.
3. Xác định dữ liệu nào cần mở trang nguồn để kiểm tra thủ công.
4. Đánh giá phân bố target pages và đề xuất cách tìm cơ hội cho trang sản phẩm.
5. Xác định những trường hợp exact-match anchor cần điều tra sâu.
6. Kiểm tra redirect của các URL sản phẩm cũ.
7. Xây dựng bảng phân loại nguồn theo ngành, địa lý, ngôn ngữ và loại website.
8. Đề xuất cách kiểm tra liệu 5 domain đầu là đối tác hợp lệ hay mạng link.
9. Xác định có đủ bằng chứng để dùng Disavow Links Tool hay chưa.
10. Đề xuất ba hành động ưu tiên dựa trên tác động và bằng chứng.

### Sản phẩm cần nộp

- Bảng anchor distribution theo link và referring domains.
- Bảng target-page distribution theo nhóm trang.
- Bảng nguồn liên kết và mức độ liên quan.
- Danh sách URL cần kiểm tra redirect/canonical/status.
- Danh sách phát hiện, bằng chứng và mức ưu tiên.
- Kế hoạch hành động và chỉ số theo dõi.

### Gợi ý tự đối chiếu

Top 5 domain chiếm 40% link cho thấy mức tập trung đáng kiểm tra, nhưng cần phân biệt sitewide links hợp lệ với mạng link thao túng. Tỷ lệ branded 50% và exact match 5% không thể được đánh giá bằng một ngưỡng cố định. Cần xem từng nguồn, ngữ cảnh, vị trí và cách tạo link. URL sản phẩm cũ nên redirect đến model thay thế chỉ khi thực sự tương đương; không đưa tất cả về trang chủ. Chưa đủ căn cứ dùng disavow nếu chỉ có một biểu đồ anchor và một số domain bị công cụ bên thứ ba cảnh báo.

## 28. Quy trình backlink audit từ đầu đến cuối

### Bước 1: Xác định mục tiêu và phạm vi

Chọn domain/property, thời gian, nhóm URL và câu hỏi cần trả lời.

### Bước 2: Thu thập dữ liệu

Xuất Links report từ Search Console và dữ liệu từ công cụ backlink phù hợp. Lưu bản raw, ngày và nguồn.

### Bước 3: Chuẩn hóa

Chuẩn hóa URL, hostname, root domain, trạng thái và khóa duplicate. Giữ lại dữ liệu gốc để đối chiếu.

### Bước 4: Phân loại anchor

Gán branded, URL, generic, exact, partial, image/empty và mixed theo quy tắc nhất quán.

### Bước 5: Phân tích trang đích

Nhóm theo URL canonical, loại trang và trạng thái. Kiểm tra redirect, canonical, noindex và nội dung đích.

### Bước 6: Phân tích nguồn

Nhóm referring domains/pages theo loại website, ngành, ngôn ngữ, địa lý, vị trí link và thuộc tính `rel`.

### Bước 7: Đánh giá chất lượng và ngữ cảnh

Mở các nguồn quan trọng hoặc bất thường, xác minh anchor, nội dung, chủ sở hữu và mục đích liên kết.

### Bước 8: Phân tích phân bố và xu hướng

Tính anchor share, target page share, top-domain concentration, new/lost links và referral value nếu có.

### Bước 9: Điều tra rủi ro

Đối chiếu link spam policy, lịch sử agency, chiến dịch mua link và Manual Actions. Phân biệt tín hiệu với bằng chứng.

### Bước 10: Ưu tiên và hành động

Sửa lỗi kỹ thuật, cải thiện tài nguyên, phát triển PR/quan hệ và xử lý link scheme theo mức độ bằng chứng. Chỉ cân nhắc disavow khi đạt điều kiện Google nêu.

### Bước 11: Lập baseline và theo dõi

Lưu snapshot, định nghĩa metric và lặp lại theo chu kỳ phù hợp. Không kỳ vọng mọi thay đổi backlink tạo biến động ranking có thể đo ngay.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Xác định mục tiêu và phạm vi audit] --> B[Thu thập GSC và công cụ backlink]
    B --> C[Lưu raw data và chuẩn hóa URL/domain]
    C --> D[Phân loại anchor text]
    C --> E[Nhóm target pages và kiểm tra status/canonical]
    C --> F[Phân nhóm referring domains/pages]
    D --> G[Đối chiếu anchor với ngữ cảnh]
    E --> H[Đánh giá phân bố trang đích]
    F --> I[Đánh giá nguồn và mức độ tập trung]
    G --> J[Tổng hợp bằng chứng]
    H --> J
    I --> J
    J --> K{Có dấu hiệu vi phạm rõ?}
    K -->|Không| L[Cải thiện nội dung, kỹ thuật và quan hệ nguồn]
    K -->|Có| M[Kiểm tra manual action và lịch sử chiến dịch]
    M --> N[Gỡ hoặc qualifier link vi phạm]
    N --> O{Đủ điều kiện disavow?}
    O -->|Có| P[Cân nhắc disavow thận trọng]
    O -->|Không| Q[Tiếp tục giám sát và lưu bằng chứng]
    L --> R[Theo dõi baseline và kết quả]
    P --> R
    Q --> R
```

## 29. Mẫu báo cáo backlink audit

Một báo cáo hữu ích nên tách số liệu, phát hiện, bằng chứng và hành động.

### Phần tổng quan

- Property/domain được audit.
- Ngày và khoảng thời gian dữ liệu.
- Công cụ và nguồn dữ liệu.
- Tổng backlink trong tập dữ liệu.
- Referring domains và referring pages.
- Giới hạn dữ liệu và quy tắc chuẩn hóa.

### Phần anchor text

| Nhóm | Links | Referring domains | Share | Ghi chú |
|---|---:|---:|---:|---|
| Branded |  |  |  |  |
| Naked URL |  |  |  |  |
| Generic |  |  |  |  |
| Exact match |  |  |  |  |
| Partial match |  |  |  |  |
| Image/empty |  |  |  |  |
| Other |  |  |  |  |

### Phần trang đích

| Nhóm trang | Links | Referring domains | Tỷ lệ | Vấn đề cần kiểm tra |
|---|---:|---:|---:|---|
| Home |  |  |  |  |
| Category/service |  |  |  |  |
| Product |  |  |  |  |
| Guide/research |  |  |  |  |
| Local pages |  |  |  |  |
| PDF/resources |  |  |  |  |
| Other |  |  |  |  |

### Phần nguồn liên kết

| Source group | Domains | Links | Relevance | Bằng chứng/ghi chú |
|---|---:|---:|---|---|
| Báo chí/Publisher |  |  |  |  |
| Industry/Association |  |  |  |  |
| Partner/Supplier |  |  |  |  |
| Blog/Review |  |  |  |  |
| Directory |  |  |  |  |
| Forum/UGC |  |  |  |  |
| Social/Platform |  |  |  |  |
| Other/Unknown |  |  |  |  |

### Phần phát hiện và hành động

| Finding | Evidence | Impact | Confidence | Priority | Owner | Next action |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

Không viết “toxic links = ranking penalty” nếu chưa có bằng chứng. Ghi rõ đây là tín hiệu từ công cụ, phát hiện thủ công hay manual action từ Google.

## 30. Những sai lầm thường gặp

- **Đếm backlink thay cho referring domains:** một domain sitewide có thể tạo hàng nghìn link. Báo cáo cả link, pages và domains.
- **Coi mọi exact-match anchor là xấu:** một anchor phù hợp có thể xuất hiện tự nhiên. Kiểm tra nguồn và cách tạo.
- **Đặt tỷ lệ anchor chuẩn cho mọi website:** ngành và thương hiệu khác nhau. So sánh theo bối cảnh và lịch sử.
- **Đánh giá anchor mà không đọc câu xung quanh:** bỏ qua ngữ cảnh và mục đích. Mở trang nguồn.
- **Chỉ xem anchor text mà không kiểm tra target:** anchor có thể mô tả đúng nhưng URL đã lỗi hoặc redirect sai. Kiểm tra URL cuối và canonical.
- **Coi một domain nhiều link là nhiều nguồn độc lập:** các link có thể đến từ cùng một site. Chuẩn hóa root domain.
- **Coi nhiều referring domains là chất lượng cao:** domain tự động hoặc không liên quan không tạo giá trị chỉ vì số lượng. Đánh giá nội dung và độc giả.
- **Coi domain authority là điểm Google:** DA/DR là metric bên thứ ba. Dùng như tín hiệu so sánh, không phải ranking factor chính thức.
- **Tin tuyệt đối vào toxic score:** công cụ dùng mô hình riêng. Xác minh từng nguồn trước khi xử lý.
- **Cộng dữ liệu của nhiều công cụ:** dễ đếm trùng. Hợp nhất và chuẩn hóa trước khi tổng hợp.
- **Coi Search Console Links là danh sách đầy đủ:** báo cáo là mẫu và có giới hạn. Ghi rõ phạm vi dữ liệu.
- **Coi link lost trong công cụ là chắc chắn đã mất:** crawler có thể không truy cập được. Kiểm tra trang nguồn.
- **Bỏ qua root domain/subdomain:** quy tắc nhóm khác nhau giữa công cụ. Ghi rõ cách chuẩn hóa.
- **Coi link từ quốc gia khác là xấu:** nguồn quốc tế vẫn có thể liên quan. Đọc nội dung và độc giả.
- **Coi mọi directory là spam:** directory có kiểm duyệt và người dùng thật có thể hữu ích. Đánh giá mục đích và chất lượng.
- **Coi spike backlink là thao túng:** PR hoặc nội dung viral cũng tạo spike. Đối chiếu sự kiện và nguồn.
- **Gỡ link chỉ vì anchor không đẹp:** có thể làm mất trích dẫn hợp lệ. Kiểm tra bằng chứng và quyền kiểm soát.
- **Disavow hàng loạt theo điểm toxic:** có thể loại nhầm link tốt. Chỉ dùng khi đạt điều kiện Google nêu.
- **Dùng link exchange quá mức:** trao đổi chỉ để thao túng có thể vi phạm link spam policy. Ưu tiên quan hệ và nội dung có giá trị.
- **Mua guest post với anchor tối ưu:** bài phân phối hàng loạt để lấy link có thể vi phạm chính sách. Đánh giá mục đích và qualifier.
- **Không qualifier link tài trợ:** link trả phí cần `sponsored` hoặc `nofollow` phù hợp. Kiểm tra hợp đồng và HTML.
- **Chỉ nhìn domain mà không xem linking page:** một domain tốt vẫn có thể có trang spam hoặc hacked. Mở trang nguồn cụ thể.
- **Chỉ nhìn target page mà không xem người dùng:** một trang nhận nhiều link vẫn có thể lỗi thời hoặc không hữu ích. Đánh giá chất lượng và conversion.

## 31. Checklist khảo sát anchor, trang đích và nguồn liên kết

### Phạm vi và dữ liệu

- [ ] Đã xác định domain/property và phạm vi subdomain.
- [ ] Đã ghi ngày, công cụ và khoảng thời gian.
- [ ] Đã lưu raw exports.
- [ ] Đã chuẩn hóa URL, hostname và root domain.
- [ ] Đã ghi giới hạn của từng nguồn dữ liệu.
- [ ] Đã loại duplicate theo quy tắc được mô tả.

### Anchor text

- [ ] Đã phân loại branded, naked URL, generic, exact, partial, image/empty và mixed.
- [ ] Đã tính theo links và referring domains.
- [ ] Đã ghi rõ mẫu số của tỷ lệ.
- [ ] Đã kiểm tra anchor trong ngữ cảnh trang nguồn.
- [ ] Đã kiểm tra sự phù hợp giữa anchor và target.
- [ ] Không áp đặt một tỷ lệ anchor chuẩn.

### Trang đích

- [ ] Đã nhóm target theo loại trang.
- [ ] Đã kiểm tra URL gốc và URL cuối sau redirect.
- [ ] Đã kiểm tra HTTP status.
- [ ] Đã kiểm tra canonical và indexability.
- [ ] Đã xác định link trỏ đến trang 404, noindex hoặc URL cũ.
- [ ] Đã kiểm tra phân bố theo links và referring domains.
- [ ] Đã xác định trang quan trọng chưa nhận nguồn tham chiếu.

### Nguồn liên kết

- [ ] Đã phân loại nguồn theo ngành và loại website.
- [ ] Đã xem xét địa lý và ngôn ngữ với ngữ cảnh phù hợp.
- [ ] Đã kiểm tra referring pages và root domains.
- [ ] Đã đánh giá tính liên quan, biên tập và độc lập.
- [ ] Đã kiểm tra link placement và thuộc tính `rel`.
- [ ] Đã kiểm tra top-domain concentration và sitewide patterns.
- [ ] Đã đối chiếu link mới/mất với hoạt động marketing.

### Rủi ro và hành động

- [ ] Đã đối chiếu Google link spam policy.
- [ ] Đã kiểm tra Manual Actions khi có dấu hiệu cần thiết.
- [ ] Đã phân biệt tín hiệu công cụ với bằng chứng vi phạm.
- [ ] Đã ưu tiên gỡ/qualifier link vi phạm có căn cứ.
- [ ] Chỉ cân nhắc disavow khi đạt điều kiện Google nêu.
- [ ] Có owner, thời hạn và bằng chứng cho từng hành động.
- [ ] Có baseline để theo dõi sau xử lý.

## 32. Tự kiểm tra kiến thức

1. Backlink, referring page và referring domain khác nhau như thế nào?
2. Anchor text có những nhóm phổ biến nào?
3. Vì sao không có tỷ lệ anchor lý tưởng cho mọi website?
4. Cần xem những yếu tố nào ngoài chuỗi anchor text?
5. Exact-match anchor đơn lẻ có đủ để kết luận link spam không?
6. Vì sao cần phân tích target URL cuối cùng sau redirect?
7. Canonical có thể ảnh hưởng cách nhóm dữ liệu backlink như thế nào?
8. Vì sao cần xem link count và referring-domain count cùng lúc?
9. Top-N source concentration mô tả điều gì?
10. Những loại website nguồn nào có thể xuất hiện trong hồ sơ backlink?
11. Làm thế nào đánh giá tính liên quan và tính biên tập của nguồn?
12. Google Search Console Links report có những giới hạn dữ liệu nào?
13. Vì sao không cộng số backlink từ nhiều công cụ mà chưa loại trùng?
14. Các mẫu link nào có thể cần điều tra theo link spam policy?
15. Link trả phí hoặc tài trợ cần được qualifier thế nào?
16. Khi nào nên cân nhắc Disavow Links Tool?
17. Vì sao không nên disavow chỉ theo Toxicity Score?
18. Làm thế nào so sánh link gap với đối thủ mà không sao chép chiến thuật link building?
19. Những KPI nào giúp hiểu giá trị referral ngoài số backlink?
20. Một báo cáo backlink audit tốt cần ghi rõ những giới hạn và bằng chứng nào?

Người học đạt yêu cầu khi có thể tạo báo cáo anchor, target page và source distribution có mẫu số rõ, kiểm tra ngữ cảnh và trạng thái URL, đánh giá nguồn bằng nhiều bằng chứng và đề xuất hành động phù hợp với chính sách Google.

## 33. Nguyên tắc áp dụng vào phân tích liên kết ngoài

Hãy khảo sát backlink qua ba lớp: anchor text, trang đích và nguồn liên kết. Phân loại anchor theo quy tắc nhất quán, nhưng luôn đọc câu xung quanh và trang nguồn. Không có tỷ lệ anchor chuẩn; một mẫu chỉ đáng lo khi kết hợp với nguồn không liên quan, nội dung tạo hàng loạt, vị trí link bất thường hoặc bằng chứng mua bán/trao đổi để thao túng.

Với trang đích, kiểm tra URL được liên kết, redirect, canonical, status và khả năng index. Phân tích phân bố theo nhóm trang và số referring domains để nhận ra nội dung được tham chiếu cũng như sự tập trung vào một số URL. Với nguồn, phân biệt backlinks, referring pages và referring domains; đánh giá ngành, ngôn ngữ, địa lý, nội dung, tính biên tập, vị trí link và thuộc tính `rel`.

Kết hợp Search Console với công cụ bên thứ ba nhưng ghi rõ giới hạn và không cộng dữ liệu chưa loại trùng. Google Links report chỉ là mẫu; các điểm authority/toxicity của nhà cung cấp không phải chỉ số chính thức của Google. Đối chiếu biến động với PR, đối tác, thay đổi website và lịch sử agency. Ưu tiên sửa URL đích, cải thiện tài nguyên và xử lý link scheme có bằng chứng. Chỉ cân nhắc disavow khi có số lượng đáng kể liên kết nhân tạo/chất lượng thấp cùng manual action hoặc nguy cơ rõ ràng theo hướng dẫn Google.

## 34. Tài liệu tham khảo

- Google Search Central, [Link best practices for Google](https://developers.google.com/search/docs/crawling-indexing/links-crawlable): liên kết có thể crawl, anchor text mô tả, ngắn gọn và phù hợp với ngữ cảnh.
- Google Search Central, [Spam policies for Google Web Search](https://developers.google.com/search/docs/essentials/spam-policies): định nghĩa link spam và các ví dụ như mua bán link, trao đổi quá mức, automation, advertorial, guest post, directory, widget, footer và forum spam.
- Google Search Console Help, [Links report](https://support.google.com/webmasters/answer/9049606): top linked pages, linking sites, linking text, linking pages, cách nhóm dữ liệu, export và giới hạn mẫu.
- Google Search Console Help, [Disavow links to your site](https://support.google.com/webmasters/answer/2648487): điều kiện sử dụng Disavow Links Tool, định dạng file và cảnh báo dùng thận trọng.
- Google Search Console Help, [Manual actions report](https://support.google.com/webmasters/answer/9044175): xử lý manual action liên quan đến unnatural links và quy trình khắc phục.
- Google Search Central, [SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide): cách sử dụng liên kết và văn bản liên kết hữu ích cho người dùng.
