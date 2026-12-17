## Lựa chọn ccTLD, tên miền chung, subdomain hoặc thư mục cho nhiều thị trường

Khi website mở rộng sang nhiều quốc gia hoặc ngôn ngữ, kiến trúc URL ảnh hưởng trực tiếp đến cách doanh nghiệp quản lý nội dung, định vị thị trường, phân quyền vận hành và giúp công cụ tìm kiếm nhận diện từng phiên bản. Có bốn lựa chọn thường gặp: dùng tên miền quốc gia riêng (ccTLD), dùng một tên miền chung (gTLD) với subdomain, dùng một tên miền chung với thư mục con, hoặc kết hợp các mô hình theo nhu cầu từng thị trường.

Không có cấu trúc nào tự động bảo đảm thứ hạng cao hơn. ccTLD tạo tín hiệu quốc gia rõ ràng nhưng thường cần nhiều hạ tầng và chi phí. Subdomain cho phép tách đội ngũ hoặc hệ thống theo thị trường. Thư mục con thường dễ quản lý tập trung trên cùng một host. Tên miền chung có thể phục vụ nhiều ngôn ngữ và quốc gia, nhưng cần URL riêng, nội dung bản địa hóa và tín hiệu định vị rõ ràng.

Bài học này giúp phân biệt website đa ngôn ngữ với website đa quốc gia, so sánh ccTLD, gTLD, subdomain và thư mục con, chọn kiến trúc theo chiến lược kinh doanh, thiết kế URL theo locale, triển khai hreflang và canonical, tổ chức nội dung bản địa hóa, tránh chuyển hướng theo IP gây cản trở crawl, lập kế hoạch migration và đo hiệu quả theo từng thị trường. Mục tiêu là chọn cấu trúc có thể duy trì lâu dài, phản ánh đúng thị trường phục vụ và giúp người dùng truy cập phiên bản phù hợp.

## 1. Phân biệt website đa ngôn ngữ và đa quốc gia

Hai khái niệm này liên quan nhưng không giống nhau:

- **Website đa ngôn ngữ (multilingual):** cung cấp nội dung bằng nhiều ngôn ngữ. Ví dụ một doanh nghiệp tại Canada có phiên bản tiếng Anh và tiếng Pháp.
- **Website đa quốc gia (multi-regional):** nhắm đến người dùng ở nhiều quốc gia hoặc khu vực. Ví dụ một cửa hàng bán hàng tại Việt Nam, Singapore và Australia.
- **Website vừa đa ngôn ngữ vừa đa quốc gia:** có nhiều thị trường và trong một thị trường có thể dùng nhiều ngôn ngữ. Ví dụ Canada có tiếng Anh và tiếng Pháp, còn Switzerland có tiếng Đức và tiếng Pháp.

Không nên mặc định một ngôn ngữ tương ứng với một quốc gia. Tiếng Anh được sử dụng tại Mỹ, Anh, Australia, Singapore và nhiều thị trường khác. Ngược lại, một quốc gia có thể có nhiều ngôn ngữ chính thức hoặc ngôn ngữ thương mại.

### 1.1. Ngôn ngữ và thị trường là hai trục riêng

Ví dụ:

| Phiên bản | Ngôn ngữ | Thị trường | Khác biệt có thể có |
|---|---|---|---|
| Việt Nam | Tiếng Việt | Việt Nam | VND, giao hàng nội địa, hỗ trợ tiếng Việt |
| Singapore | Tiếng Anh | Singapore | SGD, phương thức thanh toán và giao hàng Singapore |
| Australia | Tiếng Anh | Australia | AUD, chính sách thuế và vận chuyển Australia |
| Canada | Tiếng Anh | Canada | CAD, điều kiện giao hàng Canada |
| Canada | Tiếng Pháp | Canada | Nội dung tiếng Pháp, hỗ trợ và quy định địa phương |

Hai trang tiếng Anh cho Singapore và Australia có thể cần nội dung riêng dù cùng ngôn ngữ. Hai trang tiếng Anh và tiếng Pháp tại Canada có thể cùng nhắm một thị trường nhưng phục vụ nhóm ngôn ngữ khác nhau.

### 1.2. Xác định đơn vị cần định vị

Trước khi chọn domain architecture, hãy trả lời:

1. Doanh nghiệp đang mở rộng ngôn ngữ, quốc gia hay cả hai?
2. Mỗi phiên bản có khác nhau về giá, tiền tệ, sản phẩm, vận chuyển, pháp lý hoặc dịch vụ không?
3. Thị trường nào có đội ngũ nội dung, vận hành và hỗ trợ riêng?
4. Có cần tách hệ thống kỹ thuật hoặc dữ liệu theo quốc gia không?
5. Doanh nghiệp có đủ nguồn lực duy trì nhiều domain và nhiều bộ website không?

## 2. Các tín hiệu Google dùng để hiểu thị trường mục tiêu

Google có thể dùng nhiều tín hiệu để xác định trang hướng đến ngôn ngữ hoặc khu vực nào:

- ccTLD gắn với một quốc gia, ví dụ .vn hoặc .de.
- Hreflang thể hiện phiên bản ngôn ngữ/khu vực tương ứng.
- Địa chỉ, số điện thoại và thông tin doanh nghiệp địa phương.
- Ngôn ngữ, tiền tệ, đơn vị đo lường và nội dung phù hợp thị trường.
- Liên kết từ website địa phương.
- Vị trí máy chủ, dù đây không phải tín hiệu quyết định vì website có thể dùng CDN hoặc hạ tầng phân tán.

Tên miền hoặc thư mục chỉ là một phần của kiến trúc. Google cần truy cập được các URL phiên bản và hiểu mối quan hệ giữa chúng. Không nên kỳ vọng một tên miền .de tự động làm mọi nội dung trở nên tiếng Đức hoặc một thư mục /de/ tự động chứng minh trang phục vụ nước Đức.

### 2.1. ccTLD là tín hiệu quốc gia rõ

Tên miền cấp cao nhất theo mã quốc gia thường gắn với một nước cụ thể. Ví dụ:

- example.vn: Việt Nam.
- example.de: Đức.
- example.fr: Pháp.
- example.jp: Nhật Bản.

Một số ccTLD có điều kiện đăng ký hoặc yêu cầu hiện diện tại quốc gia đó. Ngoài ra, Google xem một số ccTLD mang tính thương hiệu hoặc phổ thông như .ai, .io, .co, .tv và .me là gTLD trong Search vì chúng thường được dùng với ý nghĩa chung hơn. Danh sách có thể thay đổi; cần kiểm tra tài liệu hiện hành trước khi xem một đuôi domain là tín hiệu địa lý.

### 2.2. gTLD không gắn mặc định với một quốc gia

Các tên miền như .com, .org và nhiều gTLD khác có thể phục vụ người dùng toàn cầu. Doanh nghiệp cần dùng URL theo locale, hreflang và tín hiệu địa phương để làm rõ thị trường mục tiêu.

### 2.3. Vị trí máy chủ không thay thế kiến trúc URL

Máy chủ gần người dùng có thể hỗ trợ tốc độ và là một tín hiệu địa lý, nhưng CDN và hạ tầng cloud khiến vị trí IP không phản ánh chính xác thị trường. Không chọn domain chỉ dựa trên nơi đặt máy chủ.

## 3. Bốn mô hình URL phổ biến

| Mô hình | Ví dụ | Đơn vị tách biệt |
|---|---|---|
| ccTLD riêng | example.vn, example.de | Domain và website theo quốc gia |
| gTLD + subdomain | vn.example.com, de.example.com | Host/subdomain theo ngôn ngữ hoặc thị trường |
| gTLD + thư mục con | example.com/vi-vn/, example.com/de-de/ | Đường dẫn trên cùng host |
| gTLD + thư mục ngôn ngữ | example.com/vi/, example.com/en/ | Đường dẫn theo ngôn ngữ, có thể dùng chung cho nhiều thị trường |

Ngoài ra, website có thể kết hợp nhiều mô hình, chẳng hạn dùng ccTLD cho thị trường trọng điểm và thư mục con cho ngôn ngữ phụ trong cùng quốc gia. Chỉ nên kết hợp khi có lý do vận hành rõ và đội ngũ đủ khả năng quản lý.

Không nên dùng URL parameter như example.com?loc=de làm cấu trúc chính cho từng thị trường. Google khuyến nghị URL riêng rõ ràng; phân đoạn theo query parameter khó quản lý, khó truyền đạt locale và dễ tạo nhiều biến thể URL.

## 4. ccTLD: tên miền quốc gia riêng

Ví dụ:

    https://example.vn/
    https://example.de/
    https://example.fr/

Mỗi domain đại diện một thị trường quốc gia. Đây là cách định vị trực quan với người dùng và công cụ tìm kiếm.

### 4.1. Ưu điểm

- Tín hiệu quốc gia rõ ràng.
- Người dùng dễ nhận biết website hướng đến quốc gia nào.
- Có thể xây dựng thương hiệu, nội dung và trải nghiệm riêng theo từng thị trường.
- Dễ tách hệ thống, đội ngũ, chính sách, đối tác và quy trình vận hành.
- Có thể phục vụ các yêu cầu pháp lý, dữ liệu hoặc thương mại riêng theo quốc gia.
- Không phụ thuộc vị trí máy chủ để tạo tín hiệu ccTLD.

### 4.2. Hạn chế

- Có thể phải mua và gia hạn nhiều domain.
- Một số ccTLD có giới hạn đăng ký, giấy tờ hoặc yêu cầu hiện diện địa phương.
- Cần quản lý DNS, SSL, hosting, bảo mật, Search Console và analytics cho từng domain.
- Nội dung, backlink và hoạt động marketing có thể phân tán theo domain.
- Cần kế hoạch migration riêng nếu đổi tên miền hoặc hợp nhất thị trường.
- Một ccTLD chỉ là tín hiệu mạnh cho quốc gia tương ứng; không phù hợp để dùng một domain cho nhiều nước như nhau.

### 4.3. Khi nào phù hợp?

ccTLD phù hợp khi doanh nghiệp:

- Có hiện diện thương mại thực sự tại quốc gia đó.
- Có đội ngũ hoặc đối tác địa phương đủ năng lực duy trì website.
- Có sản phẩm, giá, pháp lý, vận chuyển và hỗ trợ riêng.
- Muốn xây dựng thương hiệu địa phương lâu dài.
- Có ngân sách cho nhiều domain và nhiều hệ thống vận hành.

Không nên mua ccTLD chỉ để tạo cảm giác “SEO địa phương” nếu doanh nghiệp chưa phục vụ thị trường đó hoặc không thể duy trì nội dung và trải nghiệm phù hợp.

## 5. Tên miền chung (gTLD) làm nền tảng toàn cầu

Ví dụ:

    https://example.com/

Một gTLD như .com có thể làm nền tảng cho nhiều thị trường. Phần locale được thể hiện bằng subdomain hoặc thư mục con.

### 5.1. Ưu điểm

- Một thương hiệu domain chung, dễ nhận diện toàn cầu.
- Không cần đăng ký và gia hạn nhiều ccTLD.
- Có thể tập trung hạ tầng, quản trị và bảo mật.
- Dễ mở thêm ngôn ngữ hoặc thị trường theo một quy chuẩn URL.
- Dễ duy trì một bộ chính sách kỹ thuật và quy trình xuất bản chung.

### 5.2. Hạn chế

- Không có tín hiệu quốc gia mạnh như ccTLD.
- Phải làm rõ locale bằng URL, hreflang và nội dung địa phương.
- Nếu cấu trúc quá tập trung, các thị trường có thể khó tự chủ về công nghệ và xuất bản.
- Nếu nội dung chỉ dịch máy hoặc không thích nghi với thị trường, domain chung không giải quyết được vấn đề phù hợp.

gTLD là lựa chọn linh hoạt cho doanh nghiệp muốn mở rộng nhiều quốc gia mà vẫn duy trì một thương hiệu và nền tảng kỹ thuật thống nhất.

## 6. Subdomain trên gTLD

Ví dụ:

    https://vn.example.com/
    https://de.example.com/
    https://fr.example.com/

Subdomain tạo các host riêng dưới một domain gốc. Có thể dùng mã quốc gia, mã ngôn ngữ hoặc kết hợp ngôn ngữ-thị trường.

Ví dụ rõ hơn:

    https://vi-vn.example.com/
    https://en-sg.example.com/
    https://en-au.example.com/

### 6.1. Ưu điểm

- Dễ tách cấu hình server, CMS, deployment và nhóm vận hành.
- Có thể đặt các subdomain ở hạ tầng hoặc vị trí máy chủ khác nhau.
- Phù hợp khi từng thị trường cần trải nghiệm, danh mục hoặc hệ thống riêng.
- Có thể tách quyền truy cập và lịch xuất bản theo khu vực.
- Vẫn giữ được tên thương hiệu domain gốc.

### 6.2. Hạn chế

- Người dùng có thể không hiểu nhãn subdomain là ngôn ngữ hay quốc gia.
- Cần quản lý DNS, SSL, logging, monitoring và Search Console cho nhiều host.
- Có thể phát sinh nhiều bộ template, plugin hoặc cấu hình kỹ thuật.
- Liên kết nội bộ và hreflang xuyên host cần được quản lý nhất quán.
- Đội ngũ có thể tạo khác biệt không cần thiết về cấu trúc, tốc độ hoặc trải nghiệm giữa các subdomain.

### 6.3. Khi nào phù hợp?

Subdomain phù hợp khi các thị trường cần mức độ tự chủ kỹ thuật hoặc nội dung cao, chẳng hạn:

- Mỗi quốc gia dùng một CMS hoặc hệ thống thương mại khác nhau.
- Danh mục sản phẩm và quy trình bán hàng khác biệt lớn.
- Đội ngũ địa phương có quyền quản trị độc lập.
- Hạ tầng cần triển khai ở các môi trường riêng.

Không chọn subdomain chỉ vì nghĩ rằng nó sẽ tự động tăng hoặc giảm sức mạnh SEO. Google cần được cung cấp URL và hreflang rõ ràng; cấu trúc nên được chọn theo nhu cầu vận hành và khả năng quản trị.

## 7. Thư mục con trên gTLD

Ví dụ:

    https://example.com/vi-vn/
    https://example.com/en-sg/
    https://example.com/en-au/
    https://example.com/de-de/

Mọi phiên bản nằm trên cùng host, được phân chia theo đường dẫn.

### 7.1. Ưu điểm

- Dễ triển khai trên một website và một host.
- Thường ít tốn công vận hành hơn nhiều domain hoặc subdomain.
- Có thể dùng chung CMS, template, CDN, analytics và quy trình kỹ thuật.
- Dễ quản lý liên kết nội bộ và sitemap tập trung.
- Phù hợp khi nội dung, sản phẩm và hạ tầng dùng chung phần lớn.
- Có thể mở rộng thêm locale bằng cách thêm thư mục theo quy ước.

### 7.2. Hạn chế

- Các thị trường khó tách biệt hoàn toàn nếu cần hệ thống hoặc quy trình riêng.
- Một host hoặc cấu hình chung có thể ảnh hưởng nhiều thị trường khi triển khai lỗi.
- Cần quản lý quyền xuất bản và nội dung theo locale trong cùng CMS.
- Có thể khó phân biệt mã ngôn ngữ với mã thị trường nếu đường dẫn không rõ.

### 7.3. Khi nào phù hợp?

Thư mục con thường phù hợp khi doanh nghiệp muốn quản trị tập trung, dùng chung nền tảng và mở rộng từng thị trường theo một quy trình chuẩn. Đây thường là lựa chọn thực dụng khi bắt đầu quốc tế hóa và chưa có lý do mạnh để tách host hoặc domain.

## 8. So sánh ccTLD, subdomain và thư mục con

| Tiêu chí | ccTLD riêng | Subdomain trên gTLD | Thư mục con trên gTLD |
|---|---|---|---|
| Tín hiệu quốc gia | Rõ | Cần hreflang và tín hiệu khác | Cần hreflang và tín hiệu khác |
| Nhận diện với người dùng | Rõ theo quốc gia | Có thể mơ hồ | Có thể mơ hồ nếu slug không rõ |
| Hạ tầng | Nhiều domain/site | Tách host dễ hơn | Dùng chung host |
| Quản trị nội dung | Tách biệt | Có thể tách biệt | Tập trung |
| Chi phí vận hành | Thường cao hơn | Trung bình | Thường thấp hơn |
| Tự chủ theo thị trường | Cao | Cao | Thấp hơn nếu dùng chung CMS |
| Mở rộng ngôn ngữ | Cần thiết kế trong từng domain | Linh hoạt | Linh hoạt |
| Hợp nhất dữ liệu | Cần quy ước xuyên domain | Cần quy ước xuyên host | Thường đơn giản hơn |
| Phù hợp | Thị trường quốc gia trọng điểm | Thị trường cần hệ thống riêng | Nhiều locale dùng chung nền tảng |

Không có lựa chọn tốt nhất cho mọi doanh nghiệp. Cần cân nhắc tổng chi phí sở hữu, năng lực địa phương, số lượng thị trường, độ khác biệt nội dung và mức tự chủ cần thiết.

## 9. Chọn mã locale trong URL

URL nên thể hiện rõ trang dành cho ngôn ngữ hoặc thị trường nào. Có thể dùng:

- Chỉ ngôn ngữ: /en/, /vi/, /de/.
- Ngôn ngữ và thị trường: /en-us/, /en-gb/, /fr-ca/, /vi-vn/.
- Mã thị trường trong subdomain: en-us.example.com.
- ccTLD kết hợp thư mục ngôn ngữ: example.ca/en/, example.ca/fr/.

### 9.1. Khi nào dùng mã ngôn ngữ?

Dùng mã ngôn ngữ khi nội dung phục vụ người nói ngôn ngữ đó ở nhiều quốc gia và không có khác biệt khu vực đáng kể.

Ví dụ:

    https://example.com/en/

Trang tiếng Anh chung có thể phục vụ người đọc toàn cầu nếu giá, vận chuyển và dịch vụ không cần phân biệt theo quốc gia.

### 9.2. Khi nào dùng ngôn ngữ và quốc gia?

Dùng locale cụ thể khi cùng ngôn ngữ nhưng nội dung khác theo thị trường:

    /en-us/
    /en-gb/
    /en-au/

Khác biệt có thể gồm currency, giá, thuế, điều kiện giao hàng, bảo hành, sản phẩm, chính sách đổi trả hoặc từ vựng địa phương.

### 9.3. Không dùng mã quốc gia một mình trong hreflang

Hreflang cần mã ngôn ngữ và có thể kèm mã vùng. Ví dụ:

- en-US: tiếng Anh cho Mỹ.
- en-GB: tiếng Anh cho Anh.
- fr-CA: tiếng Pháp cho Canada.
- de-CH: tiếng Đức cho Switzerland.
- vi: tiếng Việt không giới hạn một quốc gia.

Không dùng US hoặc GB đơn lẻ làm giá trị hreflang vì phần đầu phải là mã ngôn ngữ. Mã ngôn ngữ theo ISO 639-1 và mã vùng theo ISO 3166-1 Alpha-2; hãy kiểm tra chuẩn và tài liệu Google khi triển khai.

## 10. Đừng nhầm ngôn ngữ với quốc gia trong cấu trúc domain

Ví dụ de.example.com có thể có nghĩa là tiếng Đức hoặc thị trường Đức. Nếu doanh nghiệp có nhiều thị trường nói tiếng Đức, nhãn này không đủ rõ.

Có thể dùng:

    de-de.example.com
    de-at.example.com
    de-ch.example.com

Hoặc:

    example.com/de-de/
    example.com/de-at/
    example.com/de-ch/

Tương tự, en có thể là tiếng Anh chung; en-US là tiếng Anh cho Mỹ; en-GB là tiếng Anh cho Anh. Quy ước cần được ghi lại để đội nội dung, kỹ thuật và analytics cùng hiểu.

## 11. Thiết kế cấu trúc URL nhất quán

Một cấu trúc tốt cần:

- Có quy tắc đặt locale nhất quán.
- Không thay đổi khi đổi tên chiến dịch hoặc CMS.
- Dễ mở rộng khi thêm quốc gia và ngôn ngữ.
- Có URL riêng cho từng phiên bản.
- Dễ ánh xạ trang tương đương giữa các locale.
- Không phụ thuộc cookie hoặc trạng thái trình duyệt.
- Hạn chế query parameter dùng để phân biệt ngôn ngữ.

Ví dụ:

    /vi-vn/products/model-a/
    /en-sg/products/model-a/
    /en-au/products/model-a/

Không nhất thiết mọi phiên bản phải có cùng slug. Có thể dịch slug nếu điều đó tự nhiên với người dùng và được quản lý bằng mapping. Tuy nhiên, cần tránh thay slug liên tục hoặc dùng URL khác nhau cho cùng một locale mà không có lý do.

### 11.1. Slug dịch theo ngôn ngữ

Ví dụ:

    /vi-vn/dich-vu/bao-tri-may/
    /en-sg/services/machine-maintenance/

Điều này giúp URL dễ hiểu với người dùng địa phương. Hệ thống cần một khóa nội dung nội bộ ổn định để liên kết hai URL tương đương trong CMS và tạo hreflang chính xác.

### 11.2. Chuẩn hóa URL

Quy định:

- HTTPS.
- Hostname chuẩn.
- Quy tắc dấu gạch chéo cuối.
- Chữ hoa/chữ thường trong path.
- Encoding UTF-8.
- Quy tắc dấu tiếng Việt và ký tự đặc biệt.
- Redirect từ URL cũ sang URL chuẩn.

Không để hai URL cùng locale và cùng nội dung tồn tại như hai trang độc lập nếu không có lý do rõ ràng.

## 12. Hreflang liên kết các phiên bản tương đương

Hreflang giúp Google hiểu các URL là phiên bản ngôn ngữ hoặc khu vực của cùng nội dung, từ đó có thể chọn phiên bản phù hợp hơn cho người tìm kiếm.

Hreflang không:

- Tự dịch nội dung.
- Thay thế nội dung bản địa hóa.
- Tự tạo index cho trang chưa được crawl.
- Thay thế canonical.
- Bảo đảm Google sẽ hiển thị đúng URL trong mọi truy vấn.
- Là tín hiệu để Google xác định ngôn ngữ trang; Google dùng nội dung hiển thị để nhận diện ngôn ngữ.

### 12.1. Mỗi phiên bản phải tự tham chiếu

Mỗi trang trong nhóm alternate cần liệt kê chính nó và các phiên bản còn lại. Các trang cần có liên kết hai chiều. Nếu trang A trỏ đến B nhưng B không trỏ lại A, Google có thể bỏ qua các annotations không đầy đủ.

### 12.2. Dùng URL đầy đủ

Hreflang phải dùng URL tuyệt đối có scheme và hostname:

    https://example.com/en-us/page/

Không dùng đường dẫn tương đối như /en-us/page/ hoặc URL thiếu scheme như //example.com/en-us/page/.

### 12.3. Chỉ liên kết trang tương đương

Một bài hướng dẫn tiếng Việt và bản tiếng Anh của cùng bài có thể là alternate. Trang chủ tiếng Việt không nên được gắn hreflang như phiên bản tương đương của một trang chi tiết sản phẩm tiếng Anh. Cần ánh xạ theo nội dung, không chỉ theo vị trí trong menu.

## 13. Ví dụ hreflang bằng HTML

Giả sử cùng một bài có ba phiên bản:

- Tiếng Việt tại Việt Nam.
- Tiếng Anh tại Singapore.
- Tiếng Anh tại Australia.

Đoạn HTML trong head của mỗi phiên bản có cùng tập liên kết:

    <link rel="alternate" hreflang="vi-VN"
          href="https://example.com/vi-vn/huong-dan/" />
    <link rel="alternate" hreflang="en-SG"
          href="https://example.com/en-sg/guide/" />
    <link rel="alternate" hreflang="en-AU"
          href="https://example.com/en-au/guide/" />
    <link rel="alternate" hreflang="x-default"
          href="https://example.com/language-selector/" />

Đoạn này phải xuất hiện trên từng trang trong nhóm, với URL đầy đủ và cùng danh sách alternate. Nếu một phiên bản không tồn tại hoặc không phải nội dung tương đương, không thêm nó vào nhóm chỉ để đủ danh sách.

## 14. Hreflang và x-default

x-default dùng cho URL dự phòng khi ngôn ngữ hoặc khu vực của người dùng không khớp với các phiên bản đã khai báo. Nó thường phù hợp với trang chọn ngôn ngữ/quốc gia.

Ví dụ:

    <link rel="alternate" hreflang="x-default"
          href="https://example.com/choose-region/" />

Trang x-default nên giúp người dùng chọn phiên bản phù hợp, thay vì là một trang rỗng hoặc một trang tự động chuyển hướng không thể truy cập.

Không cần gắn x-default vào mọi trang nếu không có trang dự phòng phù hợp. Hãy dùng khi có trải nghiệm fallback thực sự.

## 15. Ba cách triển khai hreflang

Google hỗ trợ ba phương thức tương đương:

1. HTML link elements trong head.
2. HTTP Link headers, hữu ích với PDF hoặc tài nguyên không phải HTML.
3. XML sitemap với phần mở rộng xhtml:link.

Không có lợi ích SEO mặc định khi triển khai cả ba cùng lúc. Dùng nhiều phương thức làm tăng độ phức tạp và nguy cơ sai lệch. Chọn phương thức đội kỹ thuật có thể duy trì và kiểm tra tốt nhất.

### 15.1. HTML

Phù hợp khi website render head theo từng trang và CMS có thể sinh alternate URLs.

### 15.2. HTTP headers

Phù hợp với file PDF hoặc tài nguyên không có head HTML. Header Link phải liệt kê các phiên bản tương ứng và nhất quán trên từng bản.

### 15.3. XML sitemap

Phù hợp khi website có rất nhiều URL và có hệ thống sinh sitemap tự động. Mỗi URL trong sitemap cần liệt kê các alternate, bao gồm chính nó.

## 16. Ví dụ hreflang trong XML sitemap

Ví dụ rút gọn cho một trang có hai phiên bản:

    <url>
      <loc>https://example.com/vi-vn/dich-vu/</loc>
      <xhtml:link rel="alternate" hreflang="vi-VN"
        href="https://example.com/vi-vn/dich-vu/" />
      <xhtml:link rel="alternate" hreflang="en-SG"
        href="https://example.com/en-sg/services/" />
    </url>
    <url>
      <loc>https://example.com/en-sg/services/</loc>
      <xhtml:link rel="alternate" hreflang="vi-VN"
        href="https://example.com/vi-vn/dich-vu/" />
      <xhtml:link rel="alternate" hreflang="en-SG"
        href="https://example.com/en-sg/services/" />
    </url>

Sitemap thực tế cần khai báo namespace xhtml và tuân thủ cấu trúc XML chuẩn. Các URL phải là phiên bản có thể crawl và index; không đưa URL redirect, noindex hoặc lỗi vào nhóm alternate.

## 17. Canonical và hreflang có nhiệm vụ khác nhau

Canonical chỉ định URL đại diện khi có nội dung trùng hoặc rất tương tự. Hreflang liên kết các phiên bản ngôn ngữ/khu vực tương đương.

Với các bản dịch thực sự khác ngôn ngữ:

- Mỗi trang thường nên có canonical trỏ về chính URL của nó.
- Hreflang liên kết các phiên bản tương đương.
- Không canonical tất cả ngôn ngữ về một bản tiếng Anh.

Nếu nhiều URL có nội dung gần như trùng nhau trong cùng một ngôn ngữ và khác biệt khu vực không đủ ý nghĩa, hãy chọn phiên bản ưu tiên bằng canonical và dùng hreflang để thể hiện mối quan hệ khu vực phù hợp. Không dùng canonical để hợp nhất những trang có nội dung hoặc mục đích khác nhau.

## 18. Ngôn ngữ phải rõ trong nội dung hiển thị

Google xác định ngôn ngữ chủ yếu dựa trên nội dung hiển thị. Thuộc tính lang trong HTML và mã ngôn ngữ trong URL hữu ích cho trình duyệt, công nghệ hỗ trợ và tổ chức website, nhưng không thay thế nội dung thực.

Thực hành:

- Mỗi trang nên có một ngôn ngữ chính rõ ràng.
- Dịch nội dung chính, không chỉ menu và footer.
- Tránh đặt hai bản dịch dài cạnh nhau trên cùng trang nếu không cần thiết.
- Dùng thuật ngữ tự nhiên của thị trường.
- Dịch title, heading, CTA, form và thông báo lỗi.
- Kiểm tra nội dung do người dùng tạo nếu trang có review hoặc forum.

Nếu phần lớn nội dung vẫn là tiếng Anh nhưng chỉ dịch menu sang tiếng Việt, trang không trở thành một bản tiếng Việt hoàn chỉnh.

## 19. Bản địa hóa vượt ra ngoài dịch thuật

Localization điều chỉnh trải nghiệm theo ngữ cảnh thị trường. Cần xem:

- Tiền tệ và cách hiển thị giá.
- Thuế, phí và hóa đơn.
- Phương thức thanh toán.
- Giao hàng, đổi trả và bảo hành.
- Đơn vị đo lường.
- Ngày, giờ, múi giờ và lịch nghỉ.
- Địa chỉ, số điện thoại và thông tin pháp lý.
- Sản phẩm hoặc dịch vụ có sẵn tại địa phương.
- Cách gọi tên, thuật ngữ và văn phong.
- Quy định quảng cáo, quyền riêng tư và dữ liệu.

Ví dụ, bản tiếng Anh cho Singapore và Australia không nên chỉ thay cờ quốc gia. Giá, currency, chính sách giao hàng, bảo hành và nội dung hỗ trợ cần phản ánh dịch vụ thật tại mỗi thị trường.

## 20. Nghiên cứu từ khóa theo từng thị trường

Không dịch nguyên từ khóa từ thị trường gốc rồi giả định người dùng ở nơi khác tìm giống nhau.

Nghiên cứu:

- Cách người địa phương diễn đạt nhu cầu.
- Thuật ngữ phổ biến và từ chuyên ngành.
- Cách viết tắt và cách viết biến thể.
- Tên sản phẩm và thương hiệu địa phương.
- Ý định tìm kiếm và hành trình mua.
- Mùa vụ và sự kiện tại quốc gia.
- Đối thủ trong kết quả tìm kiếm địa phương.

Ví dụ, một sản phẩm có thể được gọi bằng tên khác ở Anh và Mỹ. Người dùng có thể tìm theo đơn vị đo khác nhau, hoặc dùng từ “holiday” và “vacation” tùy thị trường.

Mỗi locale cần một bộ keyword mapping riêng, nhưng có thể dùng chung taxonomy chủ đề và product IDs để quản trị.

## 21. Tổ chức nội dung khi các thị trường có danh mục khác nhau

Không phải trang nào cũng cần bản dịch ở tất cả thị trường. Có thể:

- Nội dung toàn cầu dùng chung một phiên bản.
- Nội dung địa phương chỉ xuất hiện ở thị trường liên quan.
- Sản phẩm chỉ bán tại một số quốc gia.
- Bài hỗ trợ khác nhau theo chính sách bảo hành.
- Landing page theo sự kiện địa phương.

Hreflang chỉ nên liên kết các trang thực sự tương đương. Nếu một bài tiếng Việt không có bản dịch tiếng Anh, không cần tạo URL tiếng Anh rỗng chỉ để lấp cấu trúc.

### 21.1. Content coverage matrix

Lập ma trận:

| Content ID | vi-VN | en-SG | en-AU | de-DE |
|---|---|---|---|---|
| Product A | Có | Có | Có | Không |
| Shipping policy | Có | Có | Có | Có |
| Warranty guide | Có | Có | Có | Không |
| Local event | Có | Không | Có | Không |

Ma trận giúp xác định URL nào có alternate thật, URL nào cần bản dịch và URL nào chỉ phục vụ một thị trường.

## 22. Tránh tự động chuyển hướng theo IP hoặc ngôn ngữ trình duyệt

Google khuyến nghị tránh tự động chuyển người dùng từ một phiên bản sang phiên bản khác chỉ dựa trên IP hoặc suy đoán ngôn ngữ. Googlebot có thể không khám phá được mọi biến thể nếu website thay nội dung theo IP hoặc header Accept-Language.

Giải pháp tốt hơn:

- Hiển thị banner gợi ý thị trường hoặc ngôn ngữ phù hợp.
- Cung cấp bộ chọn quốc gia/ngôn ngữ rõ ràng.
- Cho phép người dùng tự chọn và lưu tùy chọn nếu phù hợp.
- Giữ URL phiên bản luôn truy cập trực tiếp.
- Không chặn người dùng hoặc crawler khỏi các phiên bản khác.

Nếu có chuyển hướng ở trang selector, cần bảo đảm có liên kết rõ đến mọi phiên bản và URL đích có thể truy cập trực tiếp. Không dùng IP như cơ chế duy nhất để phân phối locale.

## 23. Trang chọn quốc gia và ngôn ngữ

Trang selector có thể nằm ở domain gốc hoặc một URL riêng.

Nên cung cấp:

- Danh sách quốc gia/khu vực được phục vụ.
- Ngôn ngữ có sẵn tại từng thị trường.
- Liên kết trực tiếp đến từng phiên bản.
- Mô tả ngắn về phạm vi giao hàng hoặc dịch vụ.
- Tùy chọn thay đổi lựa chọn sau này.

Nếu trang selector là fallback cho người không khớp locale nào, có thể dùng hreflang x-default. Không gắn x-default đến trang chỉ có thông báo không phục vụ mà không đưa ra lựa chọn tiếp theo.

## 24. Thiết kế điều hướng xuyên locale

Người dùng có thể đến sai phiên bản từ kết quả tìm kiếm, liên kết cũ hoặc chia sẻ. Mỗi trang nên có cách chuyển ngôn ngữ/thị trường.

Gợi ý:

- Bộ chọn ngôn ngữ có nhãn bằng ngôn ngữ đích.
- Bộ chọn thị trường tách khỏi bộ chọn ngôn ngữ nếu cần.
- Giữ người dùng ở trang tương đương khi đổi locale nếu trang đó tồn tại.
- Nếu không có trang tương đương, đưa người dùng đến trang danh mục hoặc trang selector phù hợp.
- Không chuyển người dùng đến trang chủ của locale khác nếu có thể giữ ngữ cảnh.

Ví dụ, người dùng đang xem hướng dẫn Model A tại Việt Nam và đổi sang Singapore. Nếu bài tương đương tồn tại, đưa họ đến bản Singapore của chính bài đó.

## 25. Hạ tầng và phân quyền theo mô hình domain

Chọn cấu trúc cần xem xét cả vận hành:

| Yếu tố | ccTLD | Subdomain | Thư mục con |
|---|---|---|---|
| DNS/SSL | Quản lý nhiều domain | Quản lý nhiều host | Một host chính |
| CMS | Có thể nhiều hệ thống | Có thể tách hệ thống | Thường dùng chung |
| Deployment | Tách theo quốc gia | Tách theo host dễ hơn | Có thể dùng pipeline chung |
| Quyền biên tập | Tách biệt | Tách theo host/role | Tách theo locale/role trong CMS |
| Analytics | Cần cross-domain hoặc hợp nhất | Cần cấu hình host | Thường đơn giản hơn |
| Bảo mật | Nhiều domain cần giám sát | Nhiều subdomain cần giám sát | Phạm vi host tập trung |
| Khả năng rollback | Theo từng domain | Theo từng host | Có thể ảnh hưởng nhiều locale |

Đội SEO cần phối hợp với kỹ thuật, pháp lý, thương hiệu, vận hành địa phương và analytics trước khi chọn kiến trúc.

## 26. Quản lý Search Console và analytics

Với nhiều domain hoặc subdomain, hãy xác minh và quản lý đúng các property cần thiết trong Search Console. Domain property có thể bao quát các subdomain và protocol thuộc domain được xác minh; URL-prefix property phù hợp khi cần theo dõi một phần cụ thể.

Với thư mục con, có thể dùng domain property hoặc URL-prefix property theo nhu cầu báo cáo. Dù dùng loại nào, cần lưu quy ước locale để phân tích đúng.

Trong analytics:

- Ghi locale và market dưới dạng dimension rõ ràng.
- Ghi hostname và landing page.
- Tách currency và doanh thu theo thị trường.
- Kiểm tra cross-domain measurement nếu dùng nhiều ccTLD.
- Tránh đếm trùng session khi người dùng đi qua nhiều host.
- Không dùng hostname thay cho market nếu hostname không thể hiện chính xác thị trường.

## 27. Internal links và sitemap theo locale

Mỗi phiên bản cần có liên kết nội bộ phù hợp với ngôn ngữ và thị trường:

- Menu, footer và breadcrumb của locale.
- Trang danh mục và sản phẩm địa phương.
- Liên kết giữa nội dung hỗ trợ và sản phẩm có sẵn tại thị trường.
- Selector cho các phiên bản khác.

Sitemap nên chứa URL chuẩn, indexable và trả về trạng thái thành công. Nếu dùng sitemap extension cho hreflang, mỗi URL cần khai báo các alternate tương ứng và tự tham chiếu. Không đưa URL redirect, noindex hoặc lỗi vào sitemap.

Có thể tách sitemap theo locale hoặc loại nội dung để dễ giám sát, nhưng cần có sitemap index và quy trình cập nhật tự động khi thêm hoặc gỡ bản dịch.

## 28. Canonical, robots và indexability ở từng thị trường

Kiểm tra riêng từng phiên bản:

- URL trả về HTTP 200.
- Không bị robots.txt chặn ngoài ý muốn.
- Không có noindex ngoài dự kiến.
- Canonical trỏ đến URL phù hợp.
- Nội dung hiển thị đúng locale.
- Hreflang có đầy đủ và hai chiều.
- Internal links dẫn đến phiên bản tương ứng.
- Sitemap phản ánh đúng URL chuẩn.

Không giả định nếu bản tiếng Anh được index thì bản tiếng Việt cũng tự động được index. Mỗi URL cần có khả năng crawl, nội dung hữu ích và tín hiệu kỹ thuật đúng.

## 29. Tránh nội dung gần trùng giữa các thị trường

Hai trang cùng ngôn ngữ nhưng khác quốc gia có thể gần giống nhau. Ví dụ en-US và en-GB cùng mô tả một sản phẩm nhưng khác giá, chính sách, từ vựng và thông tin pháp lý.

Nếu khác biệt khu vực có ý nghĩa:

- Giữ URL riêng.
- Nêu rõ thị trường.
- Cập nhật currency, đơn vị, giao hàng và chính sách.
- Dùng hreflang đúng locale.
- Đảm bảo nội dung chính phản ánh đúng dịch vụ.

Nếu hai URL cùng ngôn ngữ thực chất trùng lặp và không có lý do địa phương, chọn phiên bản ưu tiên bằng canonical và tránh tạo nhiều trang gần như giống nhau. Google khuyến nghị xử lý nội dung trùng cùng ngôn ngữ bằng canonical và hreflang để giúp chọn phiên bản phù hợp.

## 30. Tên miền quốc gia và yêu cầu pháp lý/thương hiệu

Trước khi mua ccTLD:

- Kiểm tra điều kiện đăng ký và yêu cầu hiện diện.
- Xác minh quyền sở hữu và gia hạn domain.
- Kiểm tra thương hiệu và nhãn hiệu tại quốc gia.
- Xem xét yêu cầu lưu trữ hoặc xử lý dữ liệu nếu có.
- Kiểm tra quy định thương mại điện tử, thuế và thông tin doanh nghiệp.
- Xác định ai sở hữu domain nếu đối tác địa phương quản lý.
- Có kế hoạch chuyển giao nếu thay đổi đối tác hoặc rút khỏi thị trường.

Domain là tài sản dài hạn. Không để đối tác hoặc agency giữ quyền sở hữu duy nhất nếu doanh nghiệp cần kiểm soát thương hiệu và lịch sử website.

## 31. Chi phí tổng sở hữu (TCO) của kiến trúc quốc tế

So sánh không chỉ phí đăng ký domain:

| Hạng mục | Câu hỏi |
|---|---|
| Domain | Bao nhiêu domain, phí gia hạn và điều kiện đăng ký? |
| DNS/SSL | Có bao nhiêu host và chứng chỉ cần quản lý? |
| Hosting/CDN | Cần hạ tầng riêng hay dùng chung? |
| CMS | Có cần nhiều instance hoặc quyền biên tập riêng? |
| Content operations | Ai dịch, hiệu đính và cập nhật nội dung địa phương? |
| SEO operations | Ai quản lý hreflang, sitemap, canonical và Search Console? |
| Analytics | Có cần cross-domain và hợp nhất báo cáo? |
| Legal/compliance | Có chi phí kiểm duyệt và tuân thủ riêng? |
| Support | Có đội ngũ xử lý khách hàng theo ngôn ngữ và múi giờ? |
| Migration | Chi phí redirect, kiểm thử, giám sát và xử lý sự cố? |

Một cấu trúc rẻ để triển khai có thể tốn kém khi duy trì. Hãy dự toán chi phí ít nhất trong chu kỳ 2–3 năm và tính cả nhân lực địa phương.

## 32. Quyết định theo quy mô và mức khác biệt thị trường

| Tình huống | Cấu trúc có thể cân nhắc | Lý do |
|---|---|---|
| Mới mở thêm một ngôn ngữ, dùng chung sản phẩm và CMS | gTLD + thư mục con | Dễ triển khai và quản lý tập trung |
| Cùng tiếng Anh nhưng có giá và chính sách riêng theo quốc gia | gTLD + thư mục theo locale hoặc subdomain | Cần phân biệt en-US, en-GB, en-AU |
| Thị trường có đội ngũ và hệ thống thương mại riêng | Subdomain hoặc ccTLD | Tự chủ nội dung, kỹ thuật và vận hành |
| Thương hiệu đã có hiện diện mạnh tại quốc gia và ngân sách địa phương | ccTLD | Tín hiệu quốc gia và nhận diện địa phương rõ |
| Một quốc gia có nhiều ngôn ngữ | ccTLD + thư mục ngôn ngữ, hoặc gTLD + locale folders | Tách ngôn ngữ trong cùng thị trường |
| Thử nghiệm thị trường mới với nguồn lực hạn chế | gTLD + thư mục con | Dễ thử nghiệm và mở rộng |

Đây là định hướng, không phải luật. Cấu trúc cuối cùng cần được đánh giá theo thị trường, nội dung, công nghệ và nguồn lực thực tế.

## 33. Ví dụ thực hành: doanh nghiệp Việt Nam mở rộng sang Singapore và Australia

Một doanh nghiệp Việt Nam bán thiết bị gia dụng, hiện có website tiếng Việt tại Việt Nam. Doanh nghiệp muốn mở rộng sang Singapore và Australia. Cả hai thị trường dùng tiếng Anh trong website, nhưng giá, vận chuyển, bảo hành và sản phẩm có khác biệt.

### 33.1. Yêu cầu

- Website Việt Nam hiện có organic traffic và backlink.
- Singapore dùng SGD và đơn vị đo theo hệ thống phù hợp địa phương.
- Australia dùng AUD và có chính sách bảo hành riêng.
- CMS và đội kỹ thuật hiện tại có thể quản lý nhiều locale.
- Chưa có đội ngũ đủ lớn để vận hành nhiều domain độc lập.

### 33.2. Phương án

Có thể bắt đầu với:

    example.com/vi-vn/
    example.com/en-sg/
    example.com/en-au/

Lý do:

- Giữ nền tảng domain chung.
- Tách rõ ngôn ngữ và thị trường.
- Dùng chung CMS và hạ tầng.
- Có thể bổ sung đội ngũ địa phương dần.
- Dễ theo dõi hiệu quả theo locale.

### 33.3. Điều kiện triển khai

- Mỗi URL có nội dung bản địa hóa.
- Hreflang vi-VN, en-SG và en-AU liên kết các trang tương đương.
- Trang selector làm fallback x-default nếu phù hợp.
- Giá, currency, giao hàng và bảo hành đúng thị trường.
- Người dùng có thể đổi locale thủ công.
- Không redirect cưỡng bức theo IP.

## 34. Ví dụ thực hành: thương hiệu mở công ty con tại Đức

Một thương hiệu đã có hoạt động lớn tại Đức, có đội nội dung tiếng Đức, kho hàng, hỗ trợ khách hàng và chính sách pháp lý riêng. Thương hiệu muốn người dùng nhận diện rõ website địa phương.

Có thể cân nhắc:

    example.de

Ưu điểm là tín hiệu quốc gia và nhận diện rõ. Tuy nhiên, cần:

- Kiểm tra điều kiện đăng ký .de.
- Quản lý DNS, SSL, Search Console và analytics.
- Xây nội dung tiếng Đức và chính sách tại Đức.
- Kết nối hreflang với các phiên bản khác của website.
- Lập kế hoạch migration nếu nội dung hiện nằm trên example.com/de/.

Không chuyển domain chỉ vì kỳ vọng tăng thứ hạng. Cần có lợi ích thương hiệu, pháp lý và vận hành đủ lớn để bù chi phí migration và duy trì.

## 35. Migration từ một cấu trúc sang cấu trúc khác

Chuyển từ thư mục con sang ccTLD hoặc subdomain là thay đổi URL/site move. Rủi ro gồm mất traffic tạm thời, redirect sai, canonical lỗi, hreflang đứt và backlink không còn trỏ đến trang đúng.

### 35.1. Trước migration

- Lập danh sách URL hiện tại theo locale.
- Lập mapping URL cũ sang URL mới ở cấp trang.
- Giữ nguyên nội dung, title, metadata và cấu trúc quan trọng khi có thể.
- Xác định canonical và hreflang mới.
- Chuẩn bị DNS, SSL, hosting và Search Console.
- Kiểm tra robots.txt, sitemap và analytics.
- Chạy thử trên staging.

### 35.2. Khi migration

- Dùng redirect vĩnh viễn 301/308 từ URL cũ sang URL tương đương.
- Tránh redirect tất cả URL về trang chủ.
- Cập nhật internal links sang URL mới.
- Cập nhật canonical.
- Cập nhật hreflang hai chiều.
- Cập nhật sitemap và gửi lại trong Search Console.
- Kiểm tra trang đích trả 200 và có thể index.

### 35.3. Sau migration

- Theo dõi crawl errors, redirects và indexation.
- Kiểm tra URL Inspection trên mẫu trang quan trọng.
- Theo dõi clicks, impressions và queries theo locale.
- Kiểm tra backlink và referral links.
- Duy trì redirect đủ lâu để người dùng và crawler chuyển sang URL mới.
- Ghi nhận mọi thay đổi ngoài kế hoạch.

Không thay đổi domain, CMS, nội dung, cấu trúc URL và thiết kế cùng lúc nếu không cần thiết. Nhiều thay đổi lớn đồng thời khiến việc tìm nguyên nhân khi traffic biến động trở nên khó khăn.

## 36. Kiểm thử kiến trúc trước khi phát hành

Checklist kỹ thuật:

- [ ] Mỗi ngôn ngữ/thị trường có URL riêng.
- [ ] URL có cấu trúc nhất quán và ổn định.
- [ ] Không phụ thuộc cookie hoặc IP để Googlebot thấy phiên bản.
- [ ] Mỗi URL trả 200 và có thể crawl.
- [ ] Nội dung chính hiển thị bằng đúng ngôn ngữ.
- [ ] Canonical trỏ đúng phiên bản.
- [ ] Hreflang tự tham chiếu và hai chiều.
- [ ] Hreflang dùng mã ngôn ngữ/vùng hợp lệ.
- [ ] URL hreflang là URL tuyệt đối.
- [ ] x-default trỏ đến trang fallback thực sự hữu ích.
- [ ] Sitemap chứa URL chuẩn và alternate chính xác.
- [ ] Internal links dẫn đến locale phù hợp.
- [ ] Selector cho phép người dùng đổi ngôn ngữ/thị trường.
- [ ] Currency, giá, chính sách và thông tin địa phương chính xác.
- [ ] Search Console và analytics có thể phân tích từng locale.
- [ ] Redirect mapping hoàn chỉnh nếu có migration.

## 37. Đo lường hiệu quả theo thị trường

Không chỉ xem tổng organic traffic toàn domain. Hãy phân tích:

- Impressions và clicks theo URL/locale.
- Queries theo ngôn ngữ và quốc gia.
- CTR và average position theo thị trường.
- Organic sessions và landing pages.
- Conversion rate, revenue và lead quality.
- Tỷ lệ người dùng đổi locale.
- Tỷ lệ trang có alternate hợp lệ.
- Tỷ lệ lỗi hreflang, canonical và indexability.
- Tốc độ tải và lỗi kỹ thuật theo host/locale.

So sánh cùng kỳ và cùng nhóm trang. Một thị trường mới có thể tăng impressions nhưng chưa tạo doanh thu vì thương hiệu còn mới, nội dung chưa đủ sâu hoặc quy trình bán hàng chưa sẵn sàng.

### 37.1. Dashboard theo locale

| Dimension | Ví dụ |
|---|---|
| Market | VN, SG, AU, DE |
| Language | vi, en, de |
| Locale | vi-VN, en-SG, en-AU, de-DE |
| Host | www.example.com, de.example.com, example.de |
| URL group | Homepage, category, product, article, support |
| Organic performance | Impressions, clicks, CTR, position, sessions |
| Business outcome | Leads, orders, revenue, conversion |
| Technical health | Indexable URLs, hreflang errors, canonical errors, crawl issues |

Không dùng hostname làm đại diện thị trường nếu một host chứa nhiều locale. Cần lưu market và language thành dimension riêng.

## 38. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chọn ccTLD chỉ vì nghĩ chắc chắn tăng thứ hạng | Chi phí và migration không có lợi ích tương xứng | Chọn theo hiện diện thị trường và năng lực vận hành |
| Dùng một bản tiếng Anh cho mọi quốc gia dù giá/chính sách khác | Nội dung không đáp ứng ý định địa phương | Tách locale khi có khác biệt thực chất |
| Chỉ dịch menu và footer | Nội dung chính vẫn không đúng ngôn ngữ | Dịch và biên tập nội dung chính |
| Dùng subdomain nhưng không khai báo hreflang | Google khó hiểu quan hệ phiên bản | Tạo mapping alternate hai chiều |
| Hreflang thiếu self-reference hoặc return link | Annotation có thể bị bỏ qua | Sinh bộ alternate giống nhau trên mỗi trang |
| Dùng mã quốc gia một mình | Sai định dạng hreflang | Dùng mã ngôn ngữ và vùng hợp lệ |
| Canonical mọi locale về trang tiếng Anh | Các bản địa hóa có thể bị hợp nhất sai | Self-canonical cho các bản dịch khác biệt |
| Redirect theo IP bắt buộc | Cản trở người dùng và crawler truy cập phiên bản khác | Gợi ý và cho người dùng tự chọn |
| Dùng URL parameter để xác định locale | Khó phân đoạn và crawl | Dùng path hoặc host rõ ràng |
| Tạo mọi bản dịch dù không có nội dung tương đương | Trang mỏng hoặc hreflang sai quan hệ | Chỉ liên kết alternate tồn tại thật |
| Không bản địa hóa tiền tệ và chính sách | Người dùng mất niềm tin và giảm chuyển đổi | Đồng bộ nội dung thương mại theo thị trường |
| Migration không có mapping | 404, redirect sai và mất traffic | Lập mapping cấp URL và kiểm thử |
| Đo tổng traffic mà không tách locale | Không biết thị trường nào tăng hoặc giảm | Báo cáo theo market, language và URL |

## 39. Mẫu quyết định kiến trúc website quốc tế

| Trường | Nội dung cần ghi |
|---|---|
| Market | Quốc gia/khu vực mục tiêu |
| Languages | Ngôn ngữ được phục vụ |
| Business presence | Pháp nhân, kho, hỗ trợ, đối tác |
| Localization needs | Giá, currency, sản phẩm, thuế, giao hàng, pháp lý |
| Domain option | ccTLD, gTLD + subdomain hoặc gTLD + directory |
| URL pattern | Quy ước host/path và locale |
| Content ownership | Đội chịu trách nhiệm nội dung |
| Technical ownership | Đội quản lý CMS, DNS, hosting và deployment |
| Hreflang mapping | Nhóm URL tương đương và mã locale |
| Canonical policy | Quy tắc URL chuẩn |
| Analytics | Property, market dimension và attribution |
| TCO | Chi phí domain, hạ tầng, nội dung và vận hành |
| Migration | Redirect, sitemap, monitoring và rollback |
| Review date | Ngày đánh giá lại kiến trúc |

## 40. Kết luận

Chọn ccTLD, subdomain hay thư mục con là quyết định về định vị thị trường và cách tổ chức vận hành website quốc tế. ccTLD tạo tín hiệu quốc gia rõ và phù hợp với thị trường có hiện diện địa phương mạnh, nhưng làm tăng chi phí và yêu cầu quản trị nhiều domain. Subdomain cho phép tách host, hạ tầng và đội ngũ; thư mục con thường dễ quản lý tập trung khi nhiều locale dùng chung nền tảng. Với gTLD, doanh nghiệp cần làm rõ từng thị trường bằng URL riêng, hreflang, nội dung và tín hiệu địa phương. Hãy phân biệt ngôn ngữ với quốc gia, bản địa hóa giá và chính sách, tránh chuyển hướng cưỡng bức theo IP, giữ canonical đúng và tạo hreflang tự tham chiếu, hai chiều. Nếu đổi kiến trúc, lập mapping redirect cấp URL và theo dõi crawl, indexation, traffic và chuyển đổi theo từng locale. Cấu trúc tốt là cấu trúc phản ánh đúng thị trường, phục vụ người dùng và có thể duy trì bằng nguồn lực thực tế.

## 41. Tài liệu tham khảo chính thức

- Google Search Central — Managing multi-regional and multilingual sites: https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites
- Google Search Central — Tell Google about localized versions of your page: https://developers.google.com/search/docs/specialty/international/localized-versions
- Google Search Central — Site moves with URL changes: https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes
- Google Search Central — How to specify a canonical URL: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
- IANA — Root Zone Database: https://www.iana.org/domains/root/db
- ISO — Country codes: https://www.iso.org/iso-3166-country-codes.html
